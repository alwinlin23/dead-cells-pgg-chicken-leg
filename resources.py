"""Build the local resource overlay against the player's installed game."""

from copy import deepcopy
import json
import math
from struct import pack, unpack_from
from zlib import adler32, compress, crc32

from chicken_leg import ICON_PATH, ITEM, NAME, REACH, SPEED
from progression import DESCRIPTION, LEGENDARY_AFFIXES, RANDOM_AFFIXES, STAR_AFFIXES


FX_ATLAS = "atlas/fxWeapon.atlas"
FX_PAGE = "pggChickenSwing.png"
FX_NAMES = ("fxPggChickenA", "fxPggChickenB", "fxPggChickenC")

# Original 24-pixel sprite. The ivory end is the grip for all three swings.
DRUMSTICK = (
    ".......................",
    "..............oooo.....",
    "............oohhhhoo...",
    "...........ohhgggghdo..",
    "..........ohgggggghhdo.",
    "..........oaggagggaddo.",
    ".........ohgaaagghaddo.",
    ".........ohgggagahaddo.",
    "........ohhggaaaaddco..",
    "........ohaaaaaddccco..",
    ".......oagggaaddccco...",
    ".......ohgaaaddccoo....",
    "......owohddcccoo......",
    ".....owwwodccoo........",
    "...ooswwwoooo..........",
    "..owwswwo..............",
    "..owswso...............",
    "..oosswo...............",
    "...owswo...............",
    "...oswo................",
    "....oo.................",
    ".......................",
    ".......................",
    ".......................",
)
PALETTE = {
    ".": (0, 0, 0, 0), "o": (48, 24, 33, 255), "c": (107, 40, 39, 255),
    "d": (153, 57, 37, 255), "a": (204, 93, 37, 255), "g": (244, 150, 59, 255),
    "h": (255, 203, 108, 255), "s": (189, 156, 129, 255), "w": (255, 231, 182, 255),
}


def read_pak(path, wanted):
    """Read selected resources using the archive directory and verify each checksum."""
    wanted = set(wanted)
    with path.open("rb") as source:
        magic, header_end, payload_size = unpack_from("<4sII", source.read(12))
        minimum_header = 80 if magic == b"PAK\1" else 16
        if magic not in (b"PAK\0", b"PAK\1") or not minimum_header < header_end < 64 * 1024 * 1024:
            raise ValueError("无法识别游戏的 PAK 文件。")
        stamp = source.read(64) if magic == b"PAK\1" else b""
        directory = source.read(header_end - source.tell())
        if not directory.endswith(b"DATA"):
            raise ValueError("游戏 PAK 的目录不完整。")
        offset = 0
        matches = {}

        def entry(parent):
            nonlocal offset
            length = directory[offset]
            name_end = offset + 1 + length
            name = directory[offset + 1:name_end].decode("utf-8")
            kind = directory[name_end]
            offset = name_end + 1
            resource = parent + name
            if kind == 1:
                children, = unpack_from("<I", directory, offset)
                offset += 4
                for _ in range(children):
                    entry(resource + "/" if resource else "")
            elif kind == 0:
                if resource in wanted:
                    matches[resource] = unpack_from("<III", directory, offset)
                offset += 12
            else:
                raise ValueError("游戏 PAK 包含未知的资源类型。")

        entry("")
        if offset != len(directory) - 4 or wanted != matches.keys():
            raise ValueError(f"游戏 PAK 缺失所需资源 {sorted(wanted - matches.keys())}")
        resources = {}
        for name, (start, size, checksum) in matches.items():
            if start + size > payload_size:
                raise ValueError(f"游戏 PAK 中的资源越界 {name}")
            source.seek(header_end + start)
            data = source.read(size)
            if len(data) != size or adler32(data) != checksum:
                raise ValueError(f"游戏 PAK 中的资源校验失败 {name}")
            resources[name] = data
    return stamp, resources


def make_pak(stamp, resources):
    root = {}
    payload = bytearray()
    for relative_path, contents in sorted(resources.items()):
        folders = relative_path.split("/")
        directory = root
        for folder in folders[:-1]:
            directory = directory.setdefault(folder, {})
        directory[folders[-1]] = pack("<III", len(payload), len(contents), adler32(contents))
        payload.extend(contents)

    def entries(tree):
        header = bytearray(pack("<I", len(tree)))
        for name, child in tree.items():
            name = name.encode("utf-8")
            header.extend(bytes([len(name)]) + name)
            if isinstance(child, dict):
                header += b"\1" + entries(child)
            else:
                header += b"\0" + child
        return header

    index = stamp + b"\0\1" + entries(root) + b"DATA"
    magic = b"PAK\1" if stamp else b"PAK\0"
    return pack("<4sII", magic, 12 + len(index), len(payload)) + index + payload


def chicken_database(original):
    database = json.loads(original)
    sheets = {sheet["name"]: sheet for sheet in database["sheets"]}
    items, weapons = sheets["item"], sheets["weapon"]
    affixes = {row["id"]: row for row in sheets["affix"]["lines"]}
    if any(affixes[key]["group"] != 4 for key in LEGENDARY_AFFIXES):
        raise ValueError("本机游戏的传奇词条定义已改变。")
    if any(affixes[key]["group"] != 3 for key in STAR_AFFIXES):
        raise ValueError("本机游戏的星级词条定义已改变。")
    if any(affixes[key]["group"] != 2 or affixes[key]["chance"] <= 0 for key in RANDOM_AFFIXES):
        raise ValueError("本机游戏的随机词条定义已改变。")

    tombstone = next(row for row in items["lines"] if row["id"] == "Tombstone")
    item = deepcopy(tombstone)
    item.update(id=ITEM, name=NAME, gameplayDesc=DESCRIPTION,
                ambiantDesc="刚出炉。趁热抡。", cellCost=0, droppable=False,
                icon={"x": 0, "y": 0, "size": 24, "file": ICON_PATH},
                legendAffixes=deepcopy(tombstone["legendAffixes"]))
    if any(row["id"] == ITEM for row in items["lines"]):
        raise ValueError(f"游戏数据已经存在装备 {ITEM}。")
    melee_end = items["separators"][item["group"] + 1]
    items["lines"].insert(melee_end, item)
    items["separators"] = [boundary + (boundary >= melee_end) for boundary in items["separators"]]

    weapon = deepcopy(next(row for row in weapons["lines"] if row["item"] == "Tombstone"))
    weapon["item"] = ITEM
    doom_radius = weapon["strikeChain"][-1]["props"]["range"]
    for strike, hero_anim, effect in zip(weapon["strikeChain"], ("atkPunchA", "atkPunchB", "atkPunchC"), FX_NAMES):
        area = strike["area"]
        for dimension in ("width", "height", "offsetCaseX", "offsetCaseY"):
            area[dimension] *= REACH
        for timer in ("charge", "coolDown", "lockCtrlAfter", "earlyCombo"):
            if timer in strike:
                strike[timer] /= SPEED
        strike["hitFrame"] = (strike["hitFrame"] + SPEED // 2) // SPEED
        strike["animSpd"] = strike.get("animSpd", 1) * SPEED
        # Only the melee hitbox grows. The inherited Doom radius is separate.
        strike["props"]["range"] = doom_radius
        strike["animId"] = hero_anim
        strike["fxId"] = effect
        strike["fxProps"] = {"fxScale": [2.25, 2.25]}
    weapons["lines"].append(weapon)
    return json.dumps(database, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def png(rows):
    def chunk(tag, payload):
        return pack(">I", len(payload)) + tag + payload + pack(">I", crc32(tag + payload))

    header = pack(">IIBBBBB", len(rows[0]) // 4, len(rows), 8, 6, 0, 0, 0)
    filtered = b"".join(b"\0" + row for row in rows)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", compress(filtered, 9)) + chunk(b"IEND", b"")


def chicken_art(atlas):
    if not atlas.startswith(b"BATL") or not atlas.endswith(b"\0\0"):
        raise ValueError("无法识别武器特效图集。")
    icon = tuple(bytes(channel for pixel in row.ljust(24, ".") for channel in PALETTE[pixel]) for row in DRUMSTICK)
    width, height = 88, 72
    frames = (
        ((32, 27, -52), (43, 27, -18), (54, 30, 18), (60, 32, 38)),
        ((34, 29, 45), (46, 33, 18), (54, 31, -9), (59, 24, -44)),
        ((39, 23, -64), (47, 28, -19), (56, 35, 24), (61, 38, 45)),
    )
    atlas = bytearray(atlas[:-1])  # Retain the last stock page's terminator.
    page = FX_PAGE.encode("utf-8")
    atlas.extend(bytes([len(page)]) + page)
    rows = []
    for group, poses in zip(FX_NAMES, frames):
        for number, (grip_x, grip_y, degrees) in enumerate(poses):
            frame = f"{group}/{group}_{number:04d}".encode("utf-8")
            atlas.extend(bytes([len(frame)]) + frame)
            atlas.extend(pack("<9H", 0, 0, len(rows), width, height, 0, 0, width, height))
            angle = math.radians(degrees)
            cosine, sine = math.cos(angle), math.sin(angle)
            for y in range(height):
                row = bytearray()
                for x in range(width):
                    dx, dy = x - grip_x, y - grip_y
                    sx = round((dx * cosine + dy * sine) / 1.4 + 5)
                    sy = round((-dx * sine + dy * cosine) / 1.4 + 17)
                    row.extend(icon[sy][4 * sx:4 * sx + 4] if 0 <= sx < 24 and 0 <= sy < 24 else b"\0" * 4)
                rows.append(bytes(row))
    atlas.extend(b"\0\0")
    return {ICON_PATH: png(icon), FX_ATLAS: bytes(atlas), f"atlas/{FX_PAGE}": png(rows)}


def build_overlay(game):
    stamp, original = read_pak(game / "res.pak", ("data.cdb", FX_ATLAS))
    resources = chicken_art(original[FX_ATLAS])
    resources["data.cdb"] = chicken_database(original["data.cdb"])
    return make_pak(stamp, resources)
