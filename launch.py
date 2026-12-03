#!/usr/bin/env python3
"""Launch PGG's Chicken Leg with an independent save on macOS Steam."""

import argparse
import fcntl
import os
from pathlib import Path
import platform
import shlex
import subprocess
import sys
from tempfile import NamedTemporaryFile
from struct import error as StructError

from chicken_leg import NAME, OVERLAY_PATH, mod_boot
from hashlink import BUILD
from resources import build_overlay


ROOT = Path(__file__).resolve().parent
APP_ID = "588650"
DEFAULT_GAME = Path.home() / "Library/Application Support/Steam/steamapps/common/Dead Cells"
RUNTIME_MARKER = ".pgg-chicken-leg"


def default_runtime(launcher_dir):
    # Steam can remove the entire subscription directory on unsubscribe.
    if any(parent.parts[-3:] == ("workshop", "content", APP_ID)
           for parent in launcher_dir.parents):
        return Path.home() / "Library/Application Support/Dead Cells PGG Chicken Leg"
    return launcher_dir / ".pgg-chicken-leg-runtime"


def write_local(path, data):
    if path.is_file() and not path.is_symlink() and path.read_bytes() == data:
        return
    with NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        staged = Path(temp.name)
        try:
            temp.write(data)
            temp.close()
            staged.replace(path)
        finally:
            staged.unlink(missing_ok=True)


def prepare_runtime(game, runtime, boot, overlay):
    marker = runtime / RUNTIME_MARKER
    markers = b"PGG Chicken Leg runtime\n"
    if marker.exists() or marker.is_symlink():
        if marker.is_symlink() or marker.read_bytes() != markers:
            raise ValueError("无法确认这个独立运行目录属于鸡腿模组。")
    elif any(entry.name != "session.lock" for entry in runtime.iterdir()):
        raise ValueError("这个目录已有其他数据，请选择空的独立运行目录。")
    else:
        write_local(marker, markers)
    for name in ("save", "logs"):
        path = runtime / name
        if path.is_symlink():
            raise ValueError(f"独立运行目录中的 {name} 不能是软链接。")
        path.mkdir(exist_ok=True)
    for asset in game.iterdir():
        if asset.suffix not in {".pak", ".hdll", ".dylib"} and asset.name != "lang":
            continue
        if asset.name == OVERLAY_PATH:
            continue
        link = runtime / asset.name
        if link.is_symlink() and link.resolve() == asset.resolve():
            continue
        if link.exists() or link.is_symlink():
            raise ValueError(f"独立运行目录里已有 {link.name}，请选择一个空目录。")
        link.symlink_to(asset, target_is_directory=asset.is_dir())
    write_local(runtime / "hlboot.dat", boot)
    write_local(runtime / OVERLAY_PATH, overlay)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game-dir", type=Path, default=DEFAULT_GAME)
    parser.add_argument("--runtime-dir", type=Path)
    parser.add_argument("--check", action="store_true", help="验证本机游戏构建及资源包")
    parser.add_argument("--prepare", action="store_true", help="准备独立运行目录并退出")
    parser.add_argument("--steam-launch-option", action="store_true", help="输出可填入 Steam 的启动选项")
    parser.add_argument("--steam", nargs=argparse.REMAINDER, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.steam_launch_option:
        command = [sys.executable, str(Path(__file__).resolve())]
        if args.runtime_dir is not None:
            command.extend(["--runtime-dir", str(args.runtime_dir.expanduser().resolve())])
        print(f"{shlex.join(command)} --steam %command%")
        return 0
    try:
        if platform.system() != "Darwin":
            raise ValueError("当前版本支持 macOS Steam 版。")
        steam_executable = Path(args.steam[0]).resolve() if args.steam else None
        game = steam_executable.parent if steam_executable else args.game_dir.expanduser().resolve()
        runtime = (args.runtime_dir or default_runtime(ROOT)).expanduser().resolve()
        if game == runtime or game in runtime.parents:
            raise ValueError("请选择 Steam 游戏目录之外的运行目录。")
        if not (game / "deadcells").is_file():
            raise ValueError(f"找不到 Steam 游戏安装文件 {game}")
        executable = mod_boot((game / "hlboot.dat").read_bytes()).build()
        overlay = build_overlay(game)
        if args.check:
            print(f"{NAME}通过本地资源检查，Steam 构建 {BUILD}。")
            return 0
        runtime.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd = os.open(runtime / "session.lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "r+b") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise ValueError("这个运行目录已经有一个模组实例在运行。") from None
            prepare_runtime(game, runtime, executable, overlay)
            if args.prepare:
                print(runtime)
                return 0
            env = {**os.environ, "SteamAppId": APP_ID, "SteamGameId": APP_ID}
            command = [str(steam_executable or game / "deadcells"), *(args.steam[1:] if args.steam else ())]
            return subprocess.call(command, cwd=runtime, env=env)
    except (OSError, ValueError, KeyError, IndexError, StructError) as error:
        print(f"{NAME}　{error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
