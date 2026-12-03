"""Exercise what a subscriber downloads and what the publisher uploads."""

import json
from pathlib import Path
import shlex
import subprocess
import sys
import unittest
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from build_workshop import build
from resources import png, read_pak


class WorkshopPackageTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.preview = self.base / "cover.png"
        self.preview.write_bytes(png([bytes([0, 0, 0, 255])]))
        self.dist = self.base / "dist"

    def test_subscriber_can_run_launcher_and_upload_has_no_game_or_save_data(self):
        manifest, release = build(self.dist, self.preview)
        content = manifest.parent / "content"
        self.assertEqual(json.loads((content / "settings.json").read_text())["category"], "Gameplay")
        _, rows = read_pak(content / "res.pak", ["pgg-chicken-leg/launcher.txt"])
        self.assertIn(b"launch.py", rows["pgg-chicken-leg/launcher.txt"])
        self.assertEqual(
            {p.relative_to(content).as_posix() for p in content.rglob("*") if p.is_file()},
            {"launch.py", "chicken_leg.py", "progression.py", "hashlink.py", "resources.py",
             "README.md", "settings.json", "res.pak", "tests/check_native.py", "tests/check_doom.py",
             "build_workshop.py", "workshop/preview.png", "tests/test_workshop.py"}
            | ({"workshop/publishedfileid.txt"} if (ROOT / "workshop/publishedfileid.txt").exists() else set()),
        )
        result = subprocess.run([sys.executable, "-B", str(content / "launch.py"), "--help"],
                                capture_output=True, text=True, check=True)
        self.assertIn("--steam-launch-option", result.stdout)
        saved_run = self.base / "old chicken run"
        command = subprocess.check_output(
            [sys.executable, "-B", str(content / "launch.py"), "--runtime-dir",
             str(saved_run), "--steam-launch-option"], text=True)
        self.assertEqual(shlex.split(command)[2:], ["--runtime-dir", str(saved_run.resolve()), "--steam", "%command%"])
        metadata = manifest.read_text()
        identity_file = ROOT / "workshop/publishedfileid.txt"
        identity = identity_file.read_text().strip() if identity_file.exists() else "0"
        self.assertIn(f'"publishedfileid"\t"{identity}"', metadata)
        self.assertIn('"visibility"\t"0"', metadata)
        self.assertIn(str(self.preview), metadata)
        self.assertIn("macOS", metadata)
        with ZipFile(release) as package:
            self.assertIsNone(package.testzip())
            self.assertIn("pgg-chicken-leg/workshop/preview.png", package.namelist())
            self.assertNotIn("pgg-chicken-leg/workshop.vdf", package.namelist())
        before = release.read_bytes()
        manifest.write_text(metadata.replace('"publishedfileid"\t"0"', '"publishedfileid"\t"12345"'))
        build(self.dist, self.preview)
        self.assertIn(f'"publishedfileid"\t"{identity if identity != "0" else "12345"}"', manifest.read_text())
        self.assertEqual(before, release.read_bytes())

    def test_untracked_and_symlinked_files_never_enter_upload(self):
        content = self.dist / "workshop" / "content"
        (content / "tests").mkdir(parents=True)
        stray = content / "tests/save.dat"
        stray.write_text("private save data")
        with self.assertRaises(ValueError):
            build(self.dist, self.preview)
        stray.unlink()
        (content / "launch.py").symlink_to(self.preview)
        with self.assertRaises(ValueError):
            build(self.dist, self.preview)


if __name__ == "__main__":
    unittest.main()
