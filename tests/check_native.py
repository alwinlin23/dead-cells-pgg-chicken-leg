#!/usr/bin/env python3
"""Exercise the resource and progression hooks in the installed Dead Cells engine."""

import math
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from chicken_leg import ICON_PATH, ITEM, KILLS_FIELD, NAME, REACH, mod_boot
from hashlink import Label, call
from launch import DEFAULT_GAME, prepare_runtime
from progression import KITCHEN_NOTES, LEGENDARY_AFFIXES, MILESTONES, RANDOM_AFFIXES, REPEAT_KILLS, STAR_AFFIXES, STARTING_AFFIXES
from resources import FX_NAMES, build_overlay


CHECKPOINTS = (*MILESTONES, *(MILESTONES[-1] + i * REPEAT_KILLS for i in range(1, 5)))
DONE = "PGG NATIVE CHECKS PASSED"


class NativeCheck:
    def __init__(self, boot):
        self.boot = boot
        self.fn = boot.function(0x1B8241, 0x1B83F6, 13, 61)  # Boot.main
        self.fn.ops.clear()
        self.fn.registers[:] = (
            0, 13, 8, 3, 111, 7, 83, 82, 2809, 152, 191, 37, 323, 322,
            485, 11, 9, 6, 1126, 1130, 48, 137, 13, 1091, 189, 68, 13,
            533, 4590, 125, 87, 185, 196, 191, 197, 3,
        )

    def emit(self, *operations):
        self.fn.insert(0, *operations)

    def string(self, value):
        self.emit(*self.boot.string(1, 2, 3, value))

    def print_text(self, value):
        self.string(value)
        self.emit(call(0, 6412, 1))

    def print_value(self, value):
        self.emit(("dyn", 16, value), call(1, 5883, 16), call(0, 6412, 1))

    def load(self):
        self.emit(call(0, 6249), call(0, 6250))  # initLogSystem, initRes
        self.string("data.cdb")
        self.emit(("null", 4), call(0, 5939, 1, 4),
                  ("global", 18, 492), ("new", 19), ("set", 18, 5, 19),
                  ("new", 20), call(0, 303, 20), ("set", 19, 35, 20), ("new", 12))

    def create_item(self, name):
        self.string(name)
        self.emit(("null", 7), call(6, 552, 1, 7))

    def starter(self, name="fresh"):
        self.create_item(ITEM)
        self.emit(self.boot.integer(3, 7), ("bool", 5, 0), ("new", 8), call(0, 15610, 8, 3, 5))
        for reg in (4, 9, 10, 11):
            self.emit(("null", reg))
        ok = Label(f"generated starter {name}")
        self.emit(call(5, 15596, 8, 6, 9, 10, 4, 4, 4, 10, 11), ("if_true", 5, ok),
                  self.boot.integer(3, 1), call(0, 6449, 3), ok)

    def snapshot(self, marker):
        self.print_text(marker)
        self.emit(("field", 3, 6, KILLS_FIELD))
        self.print_value(3)
        self.emit(call(3, 472, 6))
        self.print_value(3)
        self.emit(("field", 11, 6, 4))  # InventItem.affixes
        self.string(",")
        self.emit(call(1, 49, 11, 1), call(0, 6412, 1))
        self.emit(("null", 7), call(1, 518, 6, 7), call(0, 6412, 1))

    def opening_room(self, level_id):
        self.print_text(f"ROOM {level_id}")
        level, level_map, game, infos, sheets, table = self.fn.reg(134, 135, 146, 137, 1194, 1200)
        self.emit(("new", level), ("new", level_map), ("new", game),
                  ("set", level, 16, level_map), ("set", level, 17, game),
                  ("global", sheets, 658), ("field", table, sheets, 16), ("field", 20, table, 4))
        self.string(level_id)
        self.emit(call(16, 295, 20, 1), ("virtual", infos, 16), ("set", level_map, 9, infos),
                  self.boot.integer(3, 12), self.boot.integer(35, 18), call(0, 1984, 12, level, 3, 35))

    def progression(self):
        self.starter()
        self.snapshot("STARTER")
        victim, attack = self.fn.reg(446, 321)
        self.emit(call(13, 4902, 12, 6), ("new", victim), ("new", attack),
                  ("set", attack, 8, 13), self.boot.integer(3, 100), ("set", victim, 51, 3),
                  call(0, 852, victim, attack))  # Still alive, so no count.
        self.snapshot("LIVING TARGET")
        self.fight(0, sorted((*CHECKPOINTS, *(step - 1 for step in CHECKPOINTS))), "KILLS")
        self.emit(call(0, 493, 6), call(0, 475, 6))  # Refill and reload preserve XP.
        self.snapshot("RELOAD")

    def fight(self, current, checkpoints, name):
        source, victim, attack, counter, stop, two, parity, zero = self.fn.reg(83, 446, 321, 3, 3, 3, 3, 3)
        self.emit(("mov", source, 6), call(13, 4902, 12, 6), ("new", attack),
                  self.boot.integer(counter, current), self.boot.integer(two, 2), self.boot.integer(zero, 0))
        for checkpoint in checkpoints:
            fight, by_weapon, hit = (Label(f"{name} {checkpoint} {event}") for event in ("fight", "by weapon", "hit"))
            self.emit(self.boot.integer(stop, checkpoint), fight, ("label",), ("new", victim),
                      ("incr", counter), ("smod", parity, counter, two), ("if_ne", parity, zero, by_weapon),
                      ("set", attack, 9, source), ("null", 13), ("set", attack, 8, 13),
                      ("jump", hit), by_weapon, call(13, 4902, 12, source), ("null", 6),
                      ("set", attack, 9, 6), ("set", attack, 8, 13), hit,
                      call(0, 852, victim, attack), call(0, 852, victim, attack),
                      ("if_lt", counter, stop, fight), ("mov", 6, source))
            self.snapshot(f"{name} {checkpoint}")

    def old_save(self, kills, label):
        # Earlier saves have the same native item and affixes at fewer kills.
        self.emit(self.boot.integer(3, kills), ("set", 6, KILLS_FIELD, 3))
        self.saved_progression(label)

    def saved_progression(self, marker="SAVED AND LOADED"):
        serializer, loader, item_ref, data, item_class = self.fn.reg(96, 96, 93, 61, 80)
        self.emit(("new", serializer), call(0, 352, serializer), call(0, 280, serializer),
                  ("virtual", item_ref, 6), call(0, 277, serializer, item_ref),
                  ("null", 33), call(data, 281, serializer, 33),
                  ("new", loader), call(0, 352, loader), call(0, 282, loader, data, 33),
                  ("global", item_class, 63), ("field", 3, item_class, 9),
                  call(16, 279, loader, item_class, 3), ("safe_cast", 6, 16), call(0, 283, loader))
        self.snapshot(marker)

    def weapon(self, name):
        self.print_text(f"WEAPON {name}")
        self.create_item(name)
        self.emit(call(13, 4902, 12, 6), ("field", 11, 13, 10), ("field", 15, 11, 1))
        for strike in range(3):
            self.emit(self.boot.integer(3, strike), ("array", 16, 15, 3), ("cast", 14, 16))
            for field in range(1, 5):
                self.emit(("field", 17, 14, field))
                self.print_value(17)

    def visuals(self):
        self.print_text("ART")
        self.string(ITEM)
        self.emit(call(32, 5848, 1), ("null_check", 32), ("field", 34, 32, 0),
                  ("field", 1, 34, 3), call(0, 6412, 1))  # resolved HUD icon's texture
        self.emit(("global", 1, 498), ("null", 25), ("null", 11),
                  call(24, 5886, 1, 25, 11, 11), ("global", 23, 475), ("set", 23, 13, 24))
        self.create_item(ITEM)
        self.emit(call(13, 4902, 12, 6), ("new", 27))
        for cycle in range(3):
            self.emit(self.boot.integer(3, cycle), call(3, 1830, 13, 3), call(28, 1828, 13),
                      ("null", 29), ("null", 30), ("null", 26), ("null", 33), ("float", 17, 3),
                      call(31, 3751, 27, 29, 28, 17, 30, 30, 26, 33, 33), ("null_check", 31),
                      ("field", 1, 31, 28), call(0, 6412, 1))  # resolved sprite group

    def finish(self):
        self.print_text(DONE)
        self.emit(self.boot.integer(3, 0), call(0, 6449, 3), ("ret", 0))


def check(game):
    game = game.resolve()
    boot = mod_boot((game / "hlboot.dat").read_bytes())
    overlay = build_overlay(game)
    # Decode the PNG dimensions and retain the original renderer's tile math.
    # The headless fixture does not have a GPU texture manager.
    texture = boot.function(0xAF027A, 0xAF03B1, 1063, 348)
    texture.ops[:] = (*texture.ops[:30], ("new", 2), ("set", 2, 4, 4), ("set", 2, 5, 6),
                      *texture.ops[54:57], ("set", 2, 3, 22), ("set_this", 1, 2), ("ret", 2))
    # Supply the life after damage. Run the real death gating and progression
    # code, with only the scene-dependent onDie callback replaced.
    lethal = next(fn for fn in boot.edits if fn.id == 852)
    lethal.insert(0, ("jump", Label(220)))
    callback = lethal.before[225].index(("this", 2, 66))
    lethal.before[225][callback:callback + 1] = (("bool", 7, 1), ("set_this", 122, 7))
    # Supply the opening room and capture the real ItemDrop arguments. Display
    # registration is scene-dependent, so bypass it in this fixture only.
    wakeup = next(fn for fn in boot.edits if fn.id == 1984)
    wakeup.insert(0, ("jump", Label(38)))
    drop = boot.function(0x604B05, 0x6058CF, 91, 7)
    label, rank, dyn, void = drop.reg(13, 3, 9, 0)
    drop.ops[:] = (("dyn", dyn, 2), call(label, 5883, dyn), call(void, 6412, label),
                   ("dyn", dyn, 3), call(label, 5883, dyn), call(void, 6412, label),
                   call(rank, 472, 4), ("dyn", dyn, rank), call(label, 5883, dyn), call(void, 6412, label),
                   ("ret", void))
    for start, end, line in ((0x605EE2, 0x605FB5, 128), (0x60A7E8, 0x60B00F, 423)):
        method = boot.function(start, end, 91, line)
        method.ops[:] = (("ret", 1),)
    probe = NativeCheck(boot)
    probe.load()
    probe.opening_room("PrisonStart")
    probe.opening_room("T_SewerShort")
    probe.progression()
    probe.saved_progression()
    probe.old_save(255, "LEGACY XII")
    probe.fight(255, (450, 550, 949, 950), "LEGACY XII KILLS")
    probe.starter("old save")
    probe.fight(0, (40,), "MAKE LEGACY III")
    probe.old_save(12, "LEGACY III")
    probe.fight(12, (15, 40, 79, 80), "LEGACY III KILLS")
    probe.weapon("Tombstone")
    probe.weapon(ITEM)
    probe.visuals()
    probe.finish()
    with TemporaryDirectory(prefix="pgg-native-") as tmp:
        root = Path(tmp)
        prepare_runtime(game, root, boot.build(), overlay)
        result = subprocess.run([str(game / "deadcells")], cwd=root, capture_output=True, text=True, timeout=45)
        lines = result.stdout.splitlines()
        if result.returncode != 0 or not lines or lines[-1] != DONE:
            raise RuntimeError((result.stdout + result.stderr)[-5000:])
    def record(label, count):
        index = lines.index(label)
        values = lines[index + 1:index + 1 + count]
        if len(values) != count:
            raise RuntimeError(f"Incomplete output for {label}: {values}")
        return values

    def compare_stage(label, kills, steps, next_kills):
        count, level, record_affixes, _, note, display = record(label, 6)
        fixed_count = min(steps, len(MILESTONES))
        expected = {*STARTING_AFFIXES, *LEGENDARY_AFFIXES[:fixed_count], *STAR_AFFIXES[:fixed_count]}
        affixes = record_affixes.split(",")
        random = [affix for affix in affixes if affix not in expected]
        if (int(count) != kills or int(level) != steps + 1 or set(affixes) - set(random) != expected
                or len(affixes) != len(expected) + steps
                or len(random) != steps or not set(random) <= set(RANDOM_AFFIXES)
                or len(set(random[:len(RANDOM_AFFIXES)])) != min(steps, len(RANDOM_AFFIXES))
                or note != KITCHEN_NOTES[fixed_count] or f"鸡腿击杀 {kills}  ·  再杀 {next_kills} 只升级" != display):
            raise RuntimeError(f"Wrong state at {label}: {count}, {level}, {affixes}, {note}, {display}")

    if record("ROOM PrisonStart", 5) != ["13", "18", "1", "ROOM T_SewerShort", "STARTER"]:
        raise RuntimeError("The level-I starter drop was not one tile to the right of the prison spawn.")
    compare_stage("STARTER", 0, 0, 15)
    compare_stage("LIVING TARGET", 0, 0, MILESTONES[0])
    for steps, (kills, following) in enumerate(zip(CHECKPOINTS, (*CHECKPOINTS[1:], CHECKPOINTS[-1] + REPEAT_KILLS)), 1):
        compare_stage(f"KILLS {kills - 1}", kills - 1, steps - 1, 1)
        compare_stage(f"KILLS {kills}", kills, steps, following - kills)
    for name in ("RELOAD", "SAVED AND LOADED"):
        compare_stage(name, CHECKPOINTS[-1], len(CHECKPOINTS), REPEAT_KILLS)
    compare_stage("LEGACY XII", 255, 11, 695)
    for kills in (450, 550, 949):
        compare_stage(f"LEGACY XII KILLS {kills}", kills, 11, 950 - kills)
    compare_stage("LEGACY XII KILLS 950", 950, 12, 100)
    compare_stage("LEGACY III", 12, 2, 68)
    for kills in (15, 40, 79):
        compare_stage(f"LEGACY III KILLS {kills}", kills, 2, 80 - kills)
    compare_stage("LEGACY III KILLS 80", 80, 3, 60)
    base = record("WEAPON Tombstone", 12)
    modified = record(f"WEAPON {ITEM}", 12)
    if any(not math.isclose(float(new), float(old) * REACH, rel_tol=1e-9, abs_tol=1e-9)
           for old, new in zip(base, modified)):
        raise RuntimeError(f"Wrong native hitboxes: {base} → {modified}")
    if record("ART", 4) != [ICON_PATH, *FX_NAMES]:
        raise RuntimeError("The native renderer did not resolve every chicken leg sprite.")
    print(f"{NAME} passed the starter, {CHECKPOINTS[-1]} kills, old saves through 950 kills, "
          f"stage descriptions, {REACH}× hitboxes, and native sprite checks.")


if __name__ == "__main__":
    check(Path(sys.argv[1]).expanduser() if len(sys.argv) > 1 else DEFAULT_GAME)
