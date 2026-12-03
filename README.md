# PGG的鸡腿

**Steam Deck / Windows**　下载 `PGG-Chicken-Leg-DCCM.zip`。已装好 DCCM 的玩家，把 `PggChickenLeg` 解压到游戏目录的 `coremod/mods/`，重启并开普通新局。Steam Deck 首次需要启用 Proton 并安装 DCCM。[下载试玩版和中英文安装说明 / Download and Steam Deck setup](https://github.com/alwinlin23/dead-cells-pgg-chicken-leg/releases/tag/dccm-v1.0.0-preview.1)

囚者牢房今天加餐。出生点右边那只鸡腿先别吃，拿它敲一下僵尸，数数地上冒出来几波墓碑。

[Steam 创意工坊 / Steam Workshop](https://steamcommunity.com/sharedfiles/filedetails/?id=3849918108)

![鸡腿上的 PGG 焦印](workshop/preview.png)

在囚者牢房开一局普通模式，出生点右侧一格就能捡到这把鸡腿。它从 **I-L** 起步，只带墓碑的**连锁灾厄**。每局的击杀和升级跟着那把装备走，退出再继续也能保留。

保留墓碑的三段攻击和生存属性。三段的命中范围都是墓碑的四倍。蓄力和收招缩到四分之一，命中帧按游戏的整数帧取整。鸡腿有自己的图标和三段挥击动画。

每次有效命中敌人时，原生灾厄会以 0.1 秒为间隔排队四次。命中的敌人只要还活着，也在灾厄范围内。附近能被灾厄选中的敌人会一起中招。目标先死时，后续灾厄会跳过它。死于灾厄的敌人仍会触发墓碑原来的传奇连锁。

## 击杀成长

直接击杀、灾厄击杀和仍带有这把鸡腿来源的词条击杀都会计数。游戏只归因到角色的持续伤害，例如部分中毒或燃烧跳伤，无法归到这把武器。翻开物品栏就能看累计击杀、距升级还差几杀，还有厨师按火候留的一句批注。

| 累计击杀 | 等级 | 新增传奇词条 | 新增星级词条 |
| ---: | --- | --- | --- |
| 0 | I-L | 连锁灾厄（墓碑） | |
| 15 | II-L | 命中定身（吸血鬼杀手） | 命中眩晕 |
| 40 | III-L | 命中点燃（平底锅） | 命中释放毒云 |
| 80 | IV-L | 命中施加随机效果（Killing Deck） | 击杀后移速提升 |
| 140 | V-L | 击杀后获得短时护盾（大剑） | 命中附加流血 |
| 220 | VI-L | 半血以下近战吸血（Frantic Sword） | 伤害提升 15% |
| 320 | VII-L | 击杀定住附近敌人（Seismic Strike） | 命中附加中毒 |
| 450 | VIII-L | 持有金币提高伤害（贪婪盾） | 无视全局护盾 |

从 II-L 起，每级还会加一条普通随机词条。450 杀以后，每多 100 杀照样升一级并加一条。随机池包括燃烧增伤、中毒增伤、定身增伤、流血增伤、冰冻增伤、触电增伤、击杀冰冻附近敌人和额外手雷。八种效果先各出现一次，池抽完后允许重复，追加数量没有单独上限。重复效果由游戏原有逻辑结算。

从旧版继续一局时，已拿到的等级、词条和真实击杀数都会保留。举例来说，旧版 115 杀的 VIII-L 鸡腿仍是 VIII-L，下次升级在累计 550 杀。

鸡腿通过击杀升级，专属成长词条会留在装备上。锻造商的重铸和精炼对它关闭。

## 启动

适用《死亡细胞》35.9，**macOS Steam 构建 `23762174`**，需要 Python 3.9 或更新版本。Windows 与 Steam Deck 暂无适配包。

1. 打开并登录 Steam。通过创意工坊订阅的玩家，等下载结束后在自己的 Steam 库里找到 `steamapps/workshop/content/588650/` 下含本模组 `launch.py` 的目录。通过 GitHub 下载 ZIP 的玩家先解压。
2. 在含 `launch.py` 的目录打开终端，运行下面的命令。订阅版也要用这个启动器，武器逻辑会在本机加载。
3. 开一局普通模式，在出生点右侧一格拾取鸡腿。

```bash
python3 launch.py
```

如果需要让 Steam 启动游戏，先运行 `python3 launch.py --steam-launch-option`，再将输出填入《死亡细胞》的 Steam 启动选项。

退出鸡腿模组后，清空为它填写的 Steam 启动选项，即可照常启动原版。模组存档独立保存，Steam 云存档和成就在这个启动器中关闭。

| 下载方式 | 模组存档目录 |
| --- | --- |
| 创意工坊 | `~/Library/Application Support/Dead Cells PGG Chicken Leg/save` |
| 手动解压 | 启动器旁的 `.pgg-chicken-leg-runtime/save` |

`--game-dir` 可以指定其他 Steam 库里的游戏目录。换下载方式时，`--runtime-dir` 可指向原有运行目录（即包含 `save` 的那一级）以接着玩。

## 本地验证

```bash
python3 launch.py --check
python3 tests/check_native.py
python3 tests/check_doom.py
```

测试在临时运行目录调用本机游戏引擎，覆盖开局掉落坐标、三段范围、图标和挥击资源、击杀升级和保存恢复，以及有效命中与四个灾厄计时器。

## English

Pick up the drumstick one tile to the right of your spawn in Prisoners’ Quarters. It swings with four times Tombstone’s reach and attack speed. Land a hit and four waves of Doom go off in succession. Kills from the weapon and its attributed effects season the drumstick with more affixes. The inventory tooltip includes kill progress and the cook’s tasting notes in Chinese.

Start at I-L with Cascading Tomb. At **15, 40, 80, 140, 220, 320 and 450** kills, gain a level, another legendary effect, a starred affix and a random ordinary affix. From VIII-L onward, gain another level and a random ordinary affix every **100** kills. Returning players keep the kills, levels and affixes already earned on that weapon.

**macOS Steam build 23762174 only.** Open Steam and sign in. In the extracted ZIP or Steam Workshop download folder containing `launch.py`, run `python3 launch.py` with Python 3.9+. Start a Normal Mode run. If you prefer launching from Steam, run `python3 launch.py --steam-launch-option` and paste its output into the game's Launch Options. Clear those options to return to vanilla. The mod uses its own local save with Steam Cloud and achievements disabled.
