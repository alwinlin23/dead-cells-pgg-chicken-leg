#!/usr/bin/env python3
"""Build the SteamCMD upload directory and standalone source release."""

import argparse
from io import BytesIO
import json
from pathlib import Path
import re
from struct import unpack_from
from tempfile import NamedTemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from hashlink import BUILD
from progression import MILESTONES, REPEAT_KILLS
from resources import make_pak


ROOT = Path(__file__).resolve().parent
PREVIEW = ROOT / "workshop/preview.png"
IDENTITY_FILE = ROOT / "workshop/publishedfileid.txt"
REPO_URL = "https://github.com/alwinlin23/dead-cells-pgg-chicken-leg"
TITLE = "PGG的鸡腿 | PGG's Chicken Leg (macOS)"
SOURCE_FILES = (
    "README.md", "launch.py", "chicken_leg.py", "progression.py", "resources.py", "hashlink.py",
    "build_workshop.py", "tests/check_doom.py", "tests/check_native.py", "tests/test_workshop.py",
)


def description():
    thresholds = " / ".join(map(str, MILESTONES))
    return f"""[h2]PGG的鸡腿 · macOS Steam 版[/h2]
牢房今天加餐。出生后往右走一格，捡起鸡腿，给第一只怪来一下。墓碑要等到连招末段，这把鸡腿命中就连上四波灾厄。鸡皮还没凉，隔壁牢房已经开始上菜了。

鸡腿有墓碑四倍的攻击距离和攻击速度。开局 I-L 只有墓碑的连锁灾厄，在装备说明里可以查看击杀进度和后厨火候。累计击杀 {thresholds} 时各升一级，每次多一条其他装备的传奇词条、一条星级词条和一条随机普通词条。七组拿齐后，每 {REPEAT_KILLS} 杀继续升级并加一条随机普通词条。

[h3]怎么开[/h3]
需要 macOS、Python 3.9 或更新版本和《死亡细胞》Steam 版 35.9（构建 {BUILD}）。订阅后在 Steam 库目录打开 [code]steamapps/workshop/content/588650/本页面的物品编号[/code]。在这个目录运行 [code]python3 launch.py --steam-launch-option[/code]，将输出的整行粘贴到《死亡细胞》属性 → 通用 → 启动选项，再从 Steam 启动游戏。开普通模式即可在出生点捡到。模组使用独立本地存档。在游戏内勾选工坊条目本身不会启动鸡腿的成长逻辑。

[h2]PGG's Chicken Leg · macOS Steam edition[/h2]
Today's prison ration is one tile to the right of spawn. Swing it with four times Tombstone's reach and attack speed. Every successful hit calls in four waves of Doom. Pick it up at I-L with Cascading Tomb and check the tooltip to see how dinner's cooking.

Earn one extra legendary affix, one star affix and one random normal affix at each milestone: {thresholds} kills. Once all seven pairs are unlocked, earn another level and random normal affix every {REPEAT_KILLS} kills.

[h3]How to play[/h3]
Requires macOS, Python 3.9+ and Dead Cells 35.9 on Steam (build {BUILD}). Subscribe, then open [code]steamapps/workshop/content/588650/this item's numeric ID[/code] in your Steam library. Run [code]python3 launch.py --steam-launch-option[/code] there. Paste the printed line in Dead Cells → Properties → General → Launch Options, then press Play and start a Normal Mode run. The launcher uses its own local save. Selecting the Workshop entry in-game alone cannot start the mod.

[url={REPO_URL}]源代码和安装说明 / Source and setup[/url]"""


def current_item_id(manifest):
    canonical = None
    if IDENTITY_FILE.exists():
        canonical = IDENTITY_FILE.read_text(encoding="ascii").strip()
        if not re.fullmatch(r"[1-9][0-9]*", canonical):
            raise ValueError("Invalid publishedfileid.txt")
    local = "0"
    if manifest.exists():
        found = re.search(r'"publishedfileid"\s+"([0-9]+)"', manifest.read_text(encoding="utf-8"))
        if not found:
            raise ValueError("Can't read the existing Workshop ID. Check the previous manifest before rebuilding.")
        local = found.group(1)
    if canonical and local not in ("0", canonical):
        raise ValueError("The local manifest and publishedfileid.txt identify different Workshop items.")
    return canonical or local


def atomic_write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        staged = Path(temp.name)
        try:
            temp.write(data)
            temp.close()
            staged.replace(path)
        finally:
            staged.unlink(missing_ok=True)


def build(dist, preview=PREVIEW):
    dist = dist.resolve()
    manifest = dist / "workshop/workshop.vdf"
    content = manifest.parent / "content"
    published = current_item_id(manifest)

    artwork = preview.read_bytes()
    if not artwork.startswith(b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR") or len(artwork) < 33:
        raise ValueError("Workshop preview must be a PNG.")
    width, height = unpack_from(">II", artwork, 16)
    if width != height or not width or len(artwork) >= 1024 * 1024:
        raise ValueError("Workshop preview must be square and under 1 MiB.")

    source = {name: (ROOT / name).read_bytes() for name in SOURCE_FILES}
    source["workshop/preview.png"] = artwork
    if IDENTITY_FILE.exists():
        source["workshop/publishedfileid.txt"] = IDENTITY_FILE.read_bytes()

    # The in-game entry mounts a harmless, original resource. The launcher builds
    # the gameplay overlay against the subscriber's own copy of the game.
    settings = {"category": "Gameplay", "name": "PGG的鸡腿 (macOS launcher / 需启动器)", "visibility": "Public"}
    instructions = b"Start with python3 launch.py --steam-launch-option. See README.md for setup.\n"
    upload = {
        **source,
        "settings.json": (json.dumps(settings, ensure_ascii=False) + "\n").encode("utf-8"),
        "res.pak": make_pak(b"", {"pgg-chicken-leg/launcher.txt": instructions}),
    }
    directories = {Path(relative).parent.as_posix() for relative in upload}
    for path in content.rglob("*"):
        name = path.relative_to(content).as_posix()
        allowed = directories if path.is_dir() else upload
        if path.is_symlink() or name not in allowed:
            raise ValueError(f"Unexpected file in the upload directory: {name}")
    if content.is_symlink():
        raise ValueError("The upload directory must not be a symlink.")

    fields = {
        "appid": "588650", "publishedfileid": published, "contentfolder": str(content),
        "previewfile": str(preview.resolve()), "visibility": "0", "title": TITLE,
        "description": description(),
        "changenote": "鸡腿后厨开张：按击杀提升火候 / A growing drumstick with four waves of Doom per hit.",
    }
    if len(fields["description"].encode("utf-8")) >= 8000:
        raise ValueError("The Workshop description must fit in 8000 UTF-8 bytes.")

    def quote(value):
        return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'

    vdf = ["\"workshopitem\"", "{", *(f"\t{quote(k)}\t{quote(v)}" for k, v in fields.items()), "}", ""]
    # Fixed file order, mode and timestamps keep rebuilt release archives identical.
    buffer = BytesIO()
    with ZipFile(buffer, "w") as archive:
        for name, data in sorted(source.items()):
            member = ZipInfo("pgg-chicken-leg/" + name)
            member.create_system = 3
            member.external_attr = 0o100644 << 16
            archive.writestr(member, data, compress_type=ZIP_DEFLATED, compresslevel=9)

    for name, data in upload.items():
        atomic_write(content / name, data)
    release = dist / "PGG-Chicken-Leg.zip"
    atomic_write(release, buffer.getvalue())
    atomic_write(manifest, "\n".join(vdf).encode("utf-8"))
    return manifest, release


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    try:
        outputs = build(args.output.expanduser())
    except (OSError, ValueError) as error:
        parser.exit(1, f"Build failed: {error}\n")
    print(*outputs, sep="\n")
