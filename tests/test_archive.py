"""Use real SQLite, tar and gzip data. No Docker or root privileges needed."""

import gzip
import io
import json
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

HELPER = Path(__file__).resolve().parents[1] / "scripts" / "homelab-archive.py"
PREFIX = "home/alex/uptime-kuma/"


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.archive = self.root / "homelab-2026-01-01-0330.tar.gz"
        self.stage = self.root / "stage"
        self.stage.mkdir(mode=0o700)
        db = self.root / "fixture.db"
        with closing(sqlite3.connect(db)) as conn:
            conn.execute("CREATE TABLE monitor (name TEXT)")
            conn.execute("INSERT INTO monitor VALUES ('router')")
            conn.commit()
        self.files = {
            PREFIX + "compose.yaml": b"services: {}\n",
            PREFIX + "data/kuma.db": db.read_bytes(),
            PREFIX + "data/db-config.json": json.dumps({"type": "sqlite"}).encode(),
            PREFIX + "data/upload/my file.txt": b"attachment",
            PREFIX + "data.before-restore/old": b"old",
            "etc/homelab/settings": b"unrelated",
        }

    def pack(self, extra=None):
        with tarfile.open(self.archive, "w:gz", format=tarfile.GNU_FORMAT) as tar:
            for directory in ("data", "data/upload", "data/screenshots"):
                info = tarfile.TarInfo(PREFIX + directory)
                info.type = tarfile.DIRTYPE
                tar.addfile(info)
            for name, content in self.files.items():
                info = tarfile.TarInfo(name)
                info.size = len(content)
                tar.addfile(info, io.BytesIO(content))
            if extra:
                tar.addfile(extra)

    def run_helper(self, action="stage", success=False):
        cmd = [sys.executable, "-I", str(HELPER), action, str(self.archive), "/home/alex"]
        if action == "stage":
            cmd.append(str(self.stage))
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode == 0, success, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        if action == "check" or not success:
            self.assertEqual(list(self.stage.iterdir()), [])

    def test_check_and_restore_only_data(self):
        self.pack()
        self.run_helper("check", True)
        self.run_helper("stage", True)
        data = self.stage / "data"
        self.assertEqual(list(self.stage.iterdir()), [data])
        self.assertTrue((data / "screenshots").is_dir())
        self.assertEqual((data / "upload/my file.txt").read_bytes(), b"attachment")
        with closing(sqlite3.connect(data / "kuma.db")) as db:
            self.assertEqual(db.execute("SELECT name FROM monitor").fetchall(), [("router",)])

    def test_missing_required_members(self):
        for filename in ("compose.yaml", "data/kuma.db", "data/db-config.json"):
            with self.subTest(filename=filename):
                content = self.files.pop(PREFIX + filename)
                self.pack()
                self.run_helper("check")
                self.run_helper()
                self.files[PREFIX + filename] = content

    def test_invalid_database_settings_and_empty_files(self):
        for filename, payload in (("data/kuma.db", b"garbage"),
                                  ("data/db-config.json", b"{bad"),
                                  ("data/db-config.json", b"{}"),
                                  ("data/db-config.json", b'{"type":"mariadb"}'),
                                  ("compose.yaml", b"")):
            with self.subTest(filename=filename):
                original = self.files[PREFIX + filename]
                self.files[PREFIX + filename] = payload
                self.pack()
                self.run_helper("check")
                self.run_helper()
                self.files[PREFIX + filename] = original

    def test_valid_unrelated_sqlite_database_cannot_replace_kuma(self):
        db = self.root / "other.db"
        with closing(sqlite3.connect(db)) as conn:
            conn.execute("CREATE TABLE unrelated (id INTEGER)")
        self.files[PREFIX + "data/kuma.db"] = db.read_bytes()
        self.pack()
        self.run_helper("check")
        self.run_helper()

    @unittest.skipIf(sys.platform == "win32", "Linux symlink semantics")
    def test_refuse_archive_symlink(self):
        self.pack()
        renamed = self.archive.rename(self.root / "other.tar.gz")
        self.archive.symlink_to(renamed)
        self.run_helper("check")
        self.run_helper()

    def test_bad_footer_truncated_tar_and_empty_file(self):
        self.pack()
        good = self.archive.read_bytes()
        corrupt = bytearray(good)
        corrupt[-8] ^= 1
        for bad in (b"", good[:-4], corrupt, gzip.compress(gzip.decompress(good)[:2048])):
            with self.subTest(length=len(bad)):
                self.archive.write_bytes(bad)
                self.run_helper("check")
                self.run_helper()

    def test_links_duplicates_and_unsafe_paths(self):
        for kind, name in ((tarfile.SYMTYPE, "link"), (tarfile.LNKTYPE, "hardlink"),
                           (tarfile.FIFOTYPE, "fifo"), (tarfile.REGTYPE, "../../escaped"),
                           (tarfile.REGTYPE, "upload/my file.txt")):
            with self.subTest(kind=kind, name=name):
                info = tarfile.TarInfo(PREFIX + "data/" + name)
                info.type = kind
                info.linkname = "../outside"
                self.pack(info)
                self.run_helper()
                self.assertFalse((self.root / "escaped").exists())

    def test_check_and_stage_both_reject_conflicting_paths_in_either_order(self):
        names = [PREFIX + "data/icon", PREFIX + "data/icon/file.png"]
        for order in (names, names[::-1]):
            with self.subTest(order=order):
                for name in order:
                    self.files[name] = b"content"
                self.pack()
                self.run_helper("check")
                self.run_helper("stage")
                for name in order:
                    del self.files[name]

    def test_refuse_nonempty_staging_area(self):
        self.pack()
        target = self.stage / "data"
        target.write_text("live")
        result = subprocess.run([sys.executable, "-I", str(HELPER), "stage",
                                 str(self.archive), "/home/alex", str(self.stage)],
                                capture_output=True, timeout=15)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(target.read_text(), "live")


if __name__ == "__main__":
    unittest.main()
