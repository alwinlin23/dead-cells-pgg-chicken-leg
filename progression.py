"""Unlocks for the chicken leg's kill-based progression."""

# Each milestone grants one effect from each list, one normal roll and one level.
# After VIII-L, further levels continue to grant one normal roll each.
MILESTONES = (15, 40, 80, 140, 220, 320, 450)
REPEAT_KILLS = 100
KITCHEN_NOTES = (
    "刚下锅。厨师叫你翻面，没叫你翻滚。",
    "腌入味了。串上那位请排队。",
    "两面金黄。平底锅要求署名。",
    "盲盒蘸料。主厨也不知道放了什么。",
    "外壳酥脆。敲起来跟盾牌一个响。",
    "半血开饭。厨师把急救箱换成了饭盒。",
    "香飘十里。隔壁牢房的都走不动道了。",
    "PGG 三个字都炸焦了。老板说这是招牌。",
)
DESCRIPTION = "每次有效命中引发四波灾厄。灾厄击杀继续向周围传递。"
STARTING_AFFIXES = ("Legendary", "CascadingTomb")
LEGENDARY_AFFIXES = (
    "RootOnHit", "FireOnHit", "RandomEffect", "GlobalShieldOnKill",
    "HealMidLife", "DeathRoot", "GoldDamageBuff",
)
STAR_AFFIXES = (
    "HeavyStun", "PoisonCloudOnHit", "RunSpeedOnKill", "BleedOnHit",
    "MoreDamage", "PoisonOnHit", "IgnoreGlobalShield",
)
RANDOM_AFFIXES = (
    "FireDamage", "PoisonDamageWeap", "RootDamage", "DeathFreeze",
    "Grenade", "BleedDamage", "IceDamage", "ShockDamage",
)
