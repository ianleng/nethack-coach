import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import install


class ShaTests(unittest.TestCase):
    def test_sha256_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "x.bin"
            path.write_bytes(b"hello")
            self.assertEqual(
                install.sha256_file(path),
                "2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824",
            )


class NetHackrcTests(unittest.TestCase):
    def test_creates_when_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            template = home / "template"
            template.write_text("OPTIONS=windowtype:tty\n")
            target = install.ensure_nethackrc(
                home=home, platform="darwin", template=template
            )
            self.assertEqual(target, home / ".nethackrc")
            self.assertEqual(target.read_text(), "OPTIONS=windowtype:tty\n")

    def test_windows_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            template = home / "template"
            template.write_text("x\n")
            target = install.ensure_nethackrc(
                home=home, platform="win32", template=template
            )
            self.assertEqual(target, home / "NetHack" / ".nethackrc")

    def test_does_not_overwrite_existing(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            target = home / ".nethackrc"
            target.write_text("mine\n")
            template = home / "template"
            template.write_text("new\n")
            install.ensure_nethackrc(home=home, platform="darwin", template=template)
            self.assertEqual(target.read_text(), "mine\n")


class ProgressTests(unittest.TestCase):
    def test_creates_from_template(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            target = install.ensure_progress(home)
            self.assertEqual(target, home / ".nethack-coach" / "progress.md")
            self.assertIn("NetHack Coach Progress", target.read_text())

    def test_does_not_overwrite_existing(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            target = home / ".nethack-coach" / "progress.md"
            target.parent.mkdir(parents=True)
            target.write_text("mine\n")
            install.ensure_progress(home)
            self.assertEqual(target.read_text(), "mine\n")


class ExtractTests(unittest.TestCase):
    def make_zip(self, base, entries):
        zip_path = base / "nethack.zip"
        with zipfile.ZipFile(zip_path, "w") as archive:
            for name, data in entries.items():
                archive.writestr(name, data)
        return zip_path

    def test_extracts_flat_zip(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            zip_path = self.make_zip(
                base, {"nethack.exe": "exe", "nethack.rc": "rc"}
            )
            target = base / "out"
            install.extract_windows_zip(zip_path, target)
            self.assertTrue((target / "nethack.exe").exists())

    def test_normalizes_single_top_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            zip_path = self.make_zip(
                base,
                {
                    "NetHack-5.0.0/nethack.exe": "exe",
                    "NetHack-5.0.0/nethack.rc": "rc",
                },
            )
            target = base / "out"
            install.extract_windows_zip(zip_path, target)
            self.assertTrue((target / "nethack.exe").exists())
            self.assertTrue((target / "nethack.rc").exists())


if __name__ == "__main__":
    unittest.main()
