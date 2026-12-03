#!/usr/bin/env python3
"""Verify hit gating and the four native Doom timers without a running scene."""

import math
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from check_native import DONE, NativeCheck
from chicken_leg import DOOM_PULSES, FIRST_DOOM_WAVE, ITEM, mod_boot
from hashlink import Label, call
from launch import DEFAULT_GAME, prepare_runtime
from resources import build_overlay


def test_fixture(boot):
    hit = next(fn for fn in boot.edits if fn.id == 21568)
    outcome, damage = hit.reg(383, 6)
    # Supply a resolved attack result. The production guard still calls the
    # game's AttackData.isSuccess and checks the enemy's native Mob type.
    hit.insert(0, ("new", 6), ("enum_alloc", outcome, 0), ("set", 6, 14, outcome),
               ("field", 8, 1, 51), ("sfloat", damage, 8), ("set", 6, 1, damage), ("jump", Label(37)))
    hit.insert(217, ("null", 33), ("jump", Label(389)))  # Scene-dependent enemy scan.

    schedule = next(fn for fn in boot.edits if fn.id == 21565)
    schedule.before.clear()
    schedule.ops[:] = (("dyn", 27, 1), call(17, 5883, 27), call(4, 6412, 17), ("ret", 4))

    stone = next(fn for fn in boot.edits if fn.id == 21541)
    # The fixture supplies the entity's cooldown object. Keep the real timer
    # creation and wave-depth normalization after skipping its scene setup.
    stone.insert(16, ("set_this", 134, 13), ("jump", Label(90)))
    stone.insert(147, ("ret", 17))


def check(game):
    game = game.resolve()
    boot = mod_boot((game / "hlboot.dat").read_bytes())
    test_fixture(boot)
    probe = NativeCheck(boot)
    probe.load()
    mob, entity, stone, level, cd, callback, opt_float, phase, cooldowns, data, instance = probe.fn.reg(
        446, 171, 8187, 134, 316, 317, 695, 191, 97, 9, 5057,
    )
    probe.create_item(ITEM)
    probe.emit(call(13, 4902, 12, 6), ("new", mob), ("new", entity), ("null", phase))
    probe.print_text("HIT")
    probe.emit(boot.integer(3, 100), ("set", mob, 51, 3), call(0, 21568, 13, mob, phase))
    probe.print_text("MISS")
    probe.emit(boot.integer(3, 0), ("set", mob, 51, 3), call(0, 21568, 13, mob, phase))
    probe.print_text("PROP")
    probe.emit(boot.integer(3, 100), ("set", entity, 51, 3), call(0, 21568, 13, entity, phase))
    probe.print_text("STOCK")
    probe.create_item("Tombstone")
    probe.emit(call(13, 4902, 12, 6), ("set", mob, 51, 3), call(0, 21568, 13, mob, phase))
    probe.print_text("TIMERS")
    for wave in (*range(FIRST_DOOM_WAVE, FIRST_DOOM_WAVE - DOOM_PULSES, -1), 1):
        probe.emit(("new", stone), ("new", cd), boot.integer(3, 60), ("sfloat", 17, 3), ("null", callback),
                   call(0, 1913, cd, 17, callback), ("set", stone, 20, cd), ("null", level),
                   ("null", opt_float), ("null", 11), boot.integer(3, wave), ("ref", phase, 3),
                   call(0, 21541, stone, level, 3, 3, 6, 12, 3, 3, mob, opt_float, phase, 11),
                   ("field", cooldowns, cd, 3), boot.integer(3, 1426063360),
                   call(data, 339, cooldowns, 3), ("cast", instance, data), ("field", 17, instance, 1))
        probe.print_value(17)
        probe.emit(("field", 3, stone, 134))  # The four direct waves keep the original cascade depth.
        probe.print_value(3)
    probe.finish()
    with TemporaryDirectory(prefix="pgg-doom-") as temporary:
        root = Path(temporary)
        prepare_runtime(game, root, boot.build(), build_overlay(game))
        native = subprocess.run([str(game / "deadcells")], cwd=root, capture_output=True, text=True, timeout=45)
    lines = native.stdout.splitlines()
    if native.returncode != 0 or not lines or lines[-1] != DONE:
        raise RuntimeError((native.stdout + native.stderr)[-5000:])
    hit_data = lines[lines.index("HIT") + 1:lines.index("TIMERS")]
    expected = [str(FIRST_DOOM_WAVE - i) for i in range(DOOM_PULSES)] + ["MISS", "PROP", "STOCK"]
    if hit_data != expected:
        raise RuntimeError(f"The game scheduled unexpected waves: {hit_data}")
    timer_data = lines[lines.index("TIMERS") + 1:-1]
    expected_frames = [12 + 6 * i for i in range(DOOM_PULSES)] + [12]
    if (len(timer_data) != len(expected_frames) * 2
            or any(not math.isclose(float(actual), expected, abs_tol=0.0011)
                   for actual, expected in zip(timer_data[::2], expected_frames))
            or list(map(int, timer_data[1::2])) != [0] * DOOM_PULSES + [1]):
        raise RuntimeError(f"The native Doom timers or chain depth were wrong: {timer_data}")
    print("One successful enemy hit scheduled 4 native Doom timers at 0.2, 0.3, 0.4 and 0.5 seconds.")


if __name__ == "__main__":
    check(Path(sys.argv[1]).expanduser() if len(sys.argv) > 1 else DEFAULT_GAME)
