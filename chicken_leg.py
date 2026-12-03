"""Gameplay changes for PGG's Chicken Leg on Dead Cells 35.9."""

from hashlink import Boot, Label, call
from progression import (
    DESCRIPTION, KITCHEN_NOTES, LEGENDARY_AFFIXES, MILESTONES, RANDOM_AFFIXES,
    REPEAT_KILLS, STAR_AFFIXES, STARTING_AFFIXES,
)


ITEM = "PggChickenLeg"
NAME = "PGG的鸡腿"
ICON_PATH = "pggChickenLeg.png"
OVERLAY_PATH = "pgg-chicken-leg.pak"
REACH = 4
SPEED = 4
DOOM_PULSES = 4
FIRST_DOOM_WAVE = -100
# The native save schema already serializes this integer. This melee weapon
# has no ammo, so its ammo field carries the per-item kill count.
KILLS_FIELD = 6


def is_chicken_leg(boot, fn, item, result):
    """Read the item ID from the Weapon enum variant of InventItem.kind."""
    kind, tag, zero, item_id, expected, raw = fn.reg(84, 3, 3, 13, 13, 8)
    done = Label(f"is-item-{result}-{kind}")
    return (
        ("bool", result, 0), ("if_null", item, done), ("field", kind, item, 0),
        ("if_null", kind, done), ("enum_index", tag, kind), boot.integer(zero, 0),
        ("if_ne", tag, zero, done), ("enum_field", item_id, kind, 0, 0),
        *boot.string(expected, raw, tag, ITEM), ("if_ne", item_id, expected, done),
        ("bool", result, 1), done,
    )


def weapon_guard(boot, fn, field=1):
    item, selected = fn.reg(83, 7)
    return selected, (("get_this", item, field), *is_chicken_leg(boot, fn, item, selected))


def patch_factory(boot):
    # The usual factory checks the melee group, then chooses a class by item ID.
    fn = boot.function(0xDC9B5A, 0xDCBEA6, 1592, 136)
    original_dispatch = Label("original factory cases")
    fn.insert(117, *boot.string(8, 14, 7, ITEM), ("if_ne", 9, 8, original_dispatch),
              ("new", 150), call(2, 21572, 150, 0, 1), ("ret", 150), original_dispatch)


def patch_affixes(boot):
    fn = boot.function(0xB3764B, 0xB37B0F, 1113, 40)  # ItemGen.generateStats
    selected, buffer, length, force, force_ref = fn.reg(7, 8, 3, 7, 111)
    original = Label("ordinary item stats")
    regenerate = Label("new item or no earned progress")
    fn.insert(21, *is_chicken_leg(boot, fn, 1, selected), ("if_false", selected, regenerate),
              ("field", length, 1, KILLS_FIELD), boot.integer(23, 0),
              ("if_le", length, 23, regenerate), ("ret", 14), regenerate)
    # At op 27 the game's normal generator has just reset the affix list.
    ops = [*is_chicken_leg(boot, fn, 1, selected), ("if_false", selected, original),
           boot.integer(length, 0), ("set", 1, KILLS_FIELD, length),
           boot.integer(length, 1), call(length, 474, 1, length),
           ("bool", force, 1), ("ref", force_ref, force)]
    for affix in STARTING_AFFIXES:
        ops.extend((*boot.string(21, buffer, length, affix), call(15, 503, 1, 21, force_ref)))
    fn.insert(27, *ops, ("ret", force), original)


def next_repeat_threshold(boot, level, threshold, temp):
    # The first repeat is VIII → IX, at 450 + 100. Use the saved level to
    # protect rewards earned on the faster curve by existing players.
    return (boot.integer(temp, len(MILESTONES)), ("sub", threshold, level, temp),
            boot.integer(temp, REPEAT_KILLS), ("mul", threshold, threshold, temp),
            boot.integer(temp, MILESTONES[-1]), ("add", threshold, threshold, temp))


def patch_progression(boot):
    # Wrap the final death callback. Revivals, damage to an already-dead mob,
    # and kills credited to a different item never alter this item's progress.
    fn = boot.function(0x1D157B, 0x1D192F, 31, 1417)  # Entity.applyAttackResult
    item, mob_class, selected, kills, threshold, level, affix, buffer, length, result, force, force_ref = fn.reg(
        83, 966, 7, 3, 3, 3, 13, 8, 3, 83, 7, 111,
    )
    source_weapon, = fn.reg(322)
    old_on_die = fn.ops[225]
    fn.ops[225] = ("nop",)
    done, grow, roll, add = map(Label, ("end xp", "increase level", "roll normal", "add normal"))
    got_item = Label("item credited to the attack")
    ops = [("field", item, 1, 9), ("if_not_null", item, got_item),
           ("field", source_weapon, 1, 8), ("if_null", source_weapon, got_item),
           ("field", item, source_weapon, 1), got_item, old_on_die, ("field", selected, 0, 122),
           ("if_false", selected, done), ("global", mob_class, 397), call(selected, 6007, 0, mob_class),
           ("if_false", selected, done), *is_chicken_leg(boot, fn, item, selected),
           ("if_false", selected, done), ("field", kills, item, KILLS_FIELD), boot.integer(threshold, 0),
           ("if_ge", kills, threshold, Label("increase kill count")), ("mov", kills, threshold),
           Label("increase kill count"), ("incr", kills),
           ("set", item, KILLS_FIELD, kills), ("bool", force, 1), ("ref", force_ref, force),
           call(level, 472, item)]
    for rank, (milestone, legendary, star) in enumerate(zip(MILESTONES, LEGENDARY_AFFIXES, STAR_AFFIXES), 1):
        next_rank = Label(f"after rank {rank}")
        ops.extend((boot.integer(length, rank), ("if_ne", level, length, next_rank),
                    boot.integer(threshold, milestone), ("if_lt", kills, threshold, done)))
        for key in (legendary, star):
            ops.extend((*boot.string(affix, buffer, length, key), call(result, 503, item, affix, force_ref)))
        ops.extend((("jump", grow), next_rank))
    ops.extend((*next_repeat_threshold(boot, level, threshold, length), ("if_lt", kills, threshold, done)))

    # Roll without repeats while the eight effects are available. Subsequent
    # levels may add another stack from the same pool, without a slot limit.
    choices = [Label(f"random {key}") for key in RANDOM_AFFIXES]
    pool_size, position, attempts, first = fn.reg(3, 3, 3, 3)
    check_roll, next_choice = Label("check roll"), Label("next roll")
    ops.extend((grow, ("incr", level), call(level, 474, item, level),
                boot.integer(pool_size, len(choices)), call(first, 6316, pool_size),
                ("mov", position, first), boot.integer(attempts, 0), roll, ("label",),
                ("switch", position, *choices, check_roll)))
    for key, choice in zip(RANDOM_AFFIXES, choices):
        ops.extend((choice, *boot.string(affix, buffer, length, key), ("jump", check_roll)))
    ops.extend((check_roll, call(selected, 506, item, affix), ("if_false", selected, add),
                ("if_ge", attempts, pool_size, add), ("incr", attempts), ("incr", position),
                ("if_lt", position, pool_size, next_choice), boot.integer(position, 0),
                next_choice, ("jump", roll), add, call(result, 503, item, affix, force_ref), done))
    fn.insert(225, *ops)

    # Let kills control this item's level and affixes. The forge's normal
    # reroll or refinement can clear them midway through a run.
    fn = boot.function(0xD8E687, 0xD8E6A5, 258, 230)  # InventItem.canBeForged
    stock = Label("vanilla forge options")
    fn.insert(0, *is_chicken_leg(boot, fn, 0, 1), ("if_false", 1, stock),
              ("bool", 1, 0), ("ret", 1), stock)

    fn = boot.function(0xD8F1AA, 0xD8F3F1, 258, 293)  # InventItem.refillAmmo
    selected, = fn.reg(7)
    fn.insert(0, *is_chicken_leg(boot, fn, 0, selected), ("if_false", selected, Label("ordinary refill")),
              ("ret", 2), Label("ordinary refill"))

    fn = boot.function(0xDFA2EC, 0xDFA5AB, 1608, 211)  # HeroWeaponsManager.refillAllAmmo
    selected, = fn.reg(7)
    fn.insert(17, *is_chicken_leg(boot, fn, 10, selected), ("if_true", selected, Label(178)))


def patch_progress_display(boot):
    fn = boot.function(0xD92A75, 0xD936D2, 258, 658)  # InventItem.getGameplayDesc
    selected, kills, remaining, threshold, level, buffer, length, desc, text, value = fn.reg(
        7, 3, 3, 3, 3, 8, 3, 13, 13, 9,
    )
    stock, display, count = map(Label, ("stock description", "show xp", "read count"))
    def description(note):
        return boot.string(desc, buffer, length, f"{DESCRIPTION}\n{note}\n鸡腿击杀 ")

    ops = [*is_chicken_leg(boot, fn, 0, selected), ("if_false", selected, stock),
           ("field", kills, 0, KILLS_FIELD), boot.integer(threshold, 0),
           ("if_ge", kills, threshold, count), ("mov", kills, threshold), count, call(level, 472, 0)]
    for rank, (milestone, note) in enumerate(zip(MILESTONES, KITCHEN_NOTES), 1):
        next_rank = Label(f"after description {rank}")
        ops.extend((boot.integer(length, rank), ("if_ne", level, length, next_rank),
                    boot.integer(threshold, milestone), *description(note), ("jump", display), next_rank))
    ops.extend((*next_repeat_threshold(boot, level, threshold, length), *description(KITCHEN_NOTES[-1]),
                display, ("sub", remaining, threshold, kills),
                ("dyn", value, kills), call(text, 5883, value), call(desc, 20, desc, text),
                *boot.string(text, buffer, length, "  ·  再杀 "), call(desc, 20, desc, text),
                ("dyn", value, remaining), call(text, 5883, value), call(desc, 20, desc, text),
                *boot.string(text, buffer, length, " 只升级"), call(desc, 20, desc, text),
                ("ret", desc), stock))
    fn.insert(0, *ops)


def patch_starter(boot):
    fn = boot.function(0x43A4C5, 0x43A598, 256, 1166)  # Hero.wakeup
    level_map, infos, buffer, game, item, gen, drop, item_list, item_level, opt_int, opt_bool, user, x = fn.reg(
        135, 137, 8, 146, 83, 2809, 2179, 37, 82, 191, 111, 152, 3,
    )
    done = Label("starter drop complete")
    fn.insert(38, ("field", level_map, 1, 16), ("if_null", level_map, done),
              ("field", infos, level_map, 9), ("if_null", infos, done), ("field", 6, infos, 11),
              *boot.string(8, buffer, 9, "PrisonStart"), ("if_ne", 6, 8, done),
              ("field", game, 1, 17), ("if_null", game, done),
              call(5, 625, game), ("if_true", 5, done),  # no Daily Challenge starter
              *boot.string(8, buffer, 9, ITEM), boot.integer(9, 1), ("dyn", item_level, 9),
              call(item, 552, 8, item_level),
              boot.integer(9, 1_000_000), call(9, 6316, 9), ("bool", 5, 0),
              ("new", gen), call(4, 15610, gen, 9, 5),
              ("null", opt_int), ("null", opt_bool), ("null", user), ("null", item_list),
              call(5, 15596, gen, item, user, opt_int, opt_bool, opt_bool, opt_bool, opt_int, item_list),
              ("if_false", 5, done), ("new", drop), ("bool", 5, 1),
              boot.integer(x, 1), ("add", x, 2, x),  # One floor tile to the right of the wake point.
              call(4, 10015, drop, 1, x, 3, item, 5, opt_bool),
              call(4, 9982, drop), call(4, 9999, drop), done)


def patch_animation(boot):
    fn = boot.function(0x1ACDF1, 0x1ACED4, 3, 864)  # Assets.getItem
    id_string, raw, length, resource, image = fn.reg(13, 8, 3, 4432, 4477)
    stock = Label("use stock icon sheet")
    fn.insert(0, *boot.string(id_string, raw, length, ITEM), ("if_ne", 0, id_string, stock),
              *boot.string(id_string, raw, length, ICON_PATH), call(resource, 5994, id_string),
              call(image, 5990, resource), call(1, 5972, image), ("ret", 1), stock)

    # Tombstone's third strike has a special charge pose and movement. The chicken
    # leg uses the standard attack animation handler on each of the three strikes.
    fn = boot.function(0xEBC239, 0xEBC2F9, 1793, 114)  # Tombstone.initSkill
    selected, guard = weapon_guard(boot, fn)
    fn.insert(1, *guard, ("if_true", selected, Label(31)))

    fn = boot.function(0xEBC93C, 0xEBCA81, 1793, 161)  # Tombstone.dynOnAttackAnim
    selected, guard = weapon_guard(boot, fn)
    original = Label("Tombstone uses the randomized stone sprites")
    fn.insert(0, *guard, ("if_false", selected, original),
              call(3, 1872, 0, 1, 2), ("ret", 3), original)

    fn = boot.function(0xEBB4F0, 0xEBBAAE, 1793, 36)  # Tombstone.onExecute
    selected, guard = weapon_guard(boot, fn)
    original = Label("Tombstone final strike")
    fn.insert(1, *guard, ("if_false", selected, original), ("ret", 1), original)


def patch_doom(boot):
    fn = boot.function(0xEBC2F9, 0xEBC93C, 1793, 131)  # Tombstone.hitFromWeapon
    selected, guard = weapon_guard(boot, fn)
    original = Label("Tombstone's final-hit kill condition")
    fn.insert(37, *guard, ("if_false", selected, original),
              call(9, 1814, 6), ("if_false", 9, Label(391)),  # Real attack result.
              ("global", 16, 397), call(9, 6007, 1, 16), ("if_false", 9, Label(391)),
              ("jump", Label(217)), original)
    # The original splash skips its dead center target. A living direct hit can
    # receive Doom in addition to nearby opponents in the native scan.
    fn.insert(312, ("if_true", selected, Label(313)))
    vanilla_splash = Label("stock splash")
    waves = [("if_false", selected, vanilla_splash)]
    for wave in range(DOOM_PULSES):
        waves.extend((boot.integer(8, FIRST_DOOM_WAVE - wave), call(4, 21565, 0, 8, 33)))
    fn.insert(389, *waves, ("ret", 4), vanilla_splash)

    fn = boot.function(0xEBBAAE, 0xEBBEA7, 1793, 77)  # Tombstone.doGlas
    selected, guard = weapon_guard(boot, fn)
    wave, minimum, direct = fn.reg(3, 3, 7)
    normal = Label("native cascade depth")
    fn.insert(0, *guard, ("bool", direct, 0), ("if_false", selected, normal),
              boot.integer(minimum, FIRST_DOOM_WAVE), ("if_gt", 1, minimum, normal),
              ("mov", wave, 1), boot.integer(1, 0), ("bool", direct, 1), normal)
    fn.insert(93, ("if_true", direct, Label(94)))  # Each direct hit can reserve four separate Doom entities.
    fn.insert(118, ("if_false", direct, Label("build original chain argument")), ("mov", 24, wave),
              Label("build original chain argument"))
    fn.insert(192, ("if_false", direct, Label("play Doom sound")),
              ("if_lt", wave, minimum, Label(232)), Label("play Doom sound"))
    fn.insert(226, ("if_true", selected, Label(232)))  # Keep the chicken leg's combo at full speed.

    fn = boot.function(0x4E4487, 0x4E4839, 288, 7)  # TombstoneEntity constructor
    wave_index, first_wave, delay = fn.reg(3, 3, 6)
    keep_native_depth = Label("native or cascade-created stone")
    fn.insert(8, boot.integer(wave_index, 0), boot.integer(first_wave, FIRST_DOOM_WAVE),
              ("if_gt", 13, first_wave, keep_native_depth), ("sub", wave_index, first_wave, 13),
              boot.integer(13, 0), keep_native_depth)
    # Start each native Doom 0.1s after the previous one. Its chain depth and
    # native damage use the same values as an ordinary direct Doom.
    fn.insert(99, ("sfloat", delay, wave_index), ("float", 25, 13),
              ("mul", delay, delay, 25), ("add", 21, 21, delay))
    fn.insert(161, ("add", 21, 21, delay))  # Extend the native protection window by the same amount.


def patch_save_isolation(boot):
    # Same independent-save setup used by this project's local All Legend mod.
    replacements = (
        (0x1A93CC, 0x1A950E, 0, 72, (("ret", 3),)),  # Achievements.setAchievement
        (0xD554C0, 0xD554E6, 1512, 62, (("bool", 0, 0), ("ret", 0))),  # Cloud.isEnabled
        (0xD554E6, 0xD554FE, 1512, 66, (("bool", 0, 0), ("ret", 0))),  # Cloud.isEnabledForApp
        (0xD554FE, 0xD5551B, 1512, 74, (("ret", 1),)),  # Cloud.enable
        (0xD662C7, 0xD6633E, 1556, 132, (("null", 0), ("ret", 0))),  # File.getSteamCloudStatus
    )
    for start, end, file, line, ops in replacements:
        fn = boot.function(start, end, file, line)
        fn.ops[:] = ops


def mod_boot(data):
    boot = Boot(data)
    init_res = boot.function(0x1B842D, 0x1B8647, 13, 130)
    init_res.insert(87, *boot.string(3, 15, 13, OVERLAY_PATH), call(0, 6375, 11, 3))
    patch_factory(boot)
    patch_affixes(boot)
    patch_progression(boot)
    patch_progress_display(boot)
    patch_starter(boot)
    patch_animation(boot)
    patch_doom(boot)
    patch_save_isolation(boot)
    return boot
