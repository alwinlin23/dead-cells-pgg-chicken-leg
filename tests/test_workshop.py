"""Check that the release includes the mod and the Workshop cover."""

from pathlib import Path
import sys
import unittest
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from build_workshop import build


class WorkshopPackageTests(unittest.TestCase):
    def test_download_contains_launcher_and_cover(self):
        with TemporaryDirectory() as tmp:
            _, release = build(Path(tmp))
            with ZipFile(release) as archive:
                self.assertIsNone(archive.testzip())
                self.assertIn('pgg-chicken-leg/launch.py', archive.namelist())
                self.assertIn('pgg-chicken-leg/workshop/preview.png', archive.namelist())
