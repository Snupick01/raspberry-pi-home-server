"""Exercise the installed restore command entirely inside a temporary homelab."""

import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
import unittest


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"

# Only the disposable container state below is changed. Reject calls for other IDs.
DOCKER = r"""#!/bin/bash
set -eu
case "$1" in
    inspect)
        if [[ $* == *".Mounts"* ]]; then
            [[ ${!#} == uptime-kuma ]]
            echo "$ID $(cat state) bind:${MOUNT:-$APP/data}"
        else
            [[ ${!#} == "$ID" ]]
            if [[ $* == *".Health"* && -f unhealthy && ! -f recovered ]]; then
                echo unhealthy
            else
                cat state
            fi
        fi ;;
    stop)
        [[ $2 == "$ID" ]]
        echo stop >> calls
        [[ ${FAIL:-} != stop ]] || exit 1
        echo exited > state ;;
    start)
        [[ $2 == "$ID" ]]
        echo start >> calls
        if [[ ! -e attempted ]]; then
            touch attempted
            [[ ${FAIL:-} != start ]] || exit 1
            if [[ ${FAIL:-} == health ]]; then touch unhealthy; fi
        else
            touch recovered
        fi
        echo running > state ;;
    *) exit 2 ;;
esac
"""

# Ubuntu 24.04 lacks GNU mv --exchange. Use the same Linux rename syscall
# in that test environment, without copying files across filesystems.
MV = r"""#!/usr/bin/env python3
import ctypes
import os
import sys

if sys.argv[1:] == ["--help"]:
    print("--exchange --no-copy")
else:
    flags = {("--exchange", "--no-copy", "-T", "--"): 2, ("--no-copy", "-nT", "--"): 1}
    action = flags[tuple(sys.argv[1:-2])]
    old, new = map(os.fsencode, sys.argv[-2:])
    if ctypes.CDLL(None).renameat2(-100, old, -100, new, action):
        sys.exit(1)
"""


@unittest.skipUnless(sys.platform == "linux", "Linux filesystem and flock required")
class RestoreTest(unittest.TestCase):
    def setUp(self):
        sandbox = tempfile.TemporaryDirectory()
        self.addCleanup(sandbox.cleanup)
        self.root = Path(sandbox.name)
        self.home = self.root / "home"
        self.app = self.home / "uptime-kuma"
        self.data = self.app / "data"
        self.data.mkdir(parents=True)
        (self.data / "kuma.db").write_bytes(b"current")
        self.backups = self.home / "backups"
        self.backups.mkdir()
        self.calls = self.root / "calls"
        self.calls.touch()
        self.state = self.root / "state"
        self.state.write_text("running")
        self.lock = self.root / "lock"
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.install("getent", '#!/bin/bash\necho "pi:x:1000:1000::$PI_HOME:/bin/bash"\n')
        self.install("docker", DOCKER)
        if "--exchange" not in subprocess.check_output(["mv", "--help"], text=True):
            self.install("mv", MV)
        shutil.copyfile(SCRIPTS / "homelab-archive.py", self.bin / "homelab-archive.py")
        script = (SCRIPTS / "restore.sh").read_text()
        if os.geteuid() != 0:
            script = script.replace("[[ $EUID == 0 ]]", "true")
        script = script.replace("/run/lock/homelab-backup.lock", '"$FIXTURE_LOCK"')
        script, count = re.subn(r"^PATH=.*$", 'PATH="$FIXTURE_BIN:/usr/bin:/bin"', script, flags=re.M)
        self.assertEqual(count, 1)
        self.assertIn('exec 9>>"$FIXTURE_LOCK"', script)
        self.command = self.install("homelab-restore", script)

    def install(self, name, text):
        path = self.bin / name
        path.write_text(text)
        path.chmod(0o755)
        return path

    def archive(self, path, label):
        # A real, small archive for the sibling validator, including unrelated
        # settings that must never be restored by this command.
        source = self.root / "source"
        source.mkdir(exist_ok=True)
        db = sqlite3.connect(source / "kuma.db")
        try:
            db.execute("CREATE TABLE IF NOT EXISTS monitor (name TEXT)")
            db.commit()
        finally:
            db.close()
        (source / "db-config.json").write_text('{"type":"sqlite"}')
        (source / "label").write_text(label)
        (source / "compose.yaml").write_text("never run this")
        name = str(self.app).lstrip("/")
        with tarfile.open(path, "w:gz") as tar:
            for entry in ("db-config.json", "kuma.db", "label"):
                tar.add(source / entry, f"{name}/data/{entry}")
            tar.add(source / "compose.yaml", f"{name}/compose.yaml")
        return path

    def run_restore(self, *args, ok=True, **extra):
        env = dict(PATH="/usr/bin:/bin", FIXTURE_BIN=str(self.bin), FIXTURE_LOCK=str(self.lock),
                   APP=str(self.app), PI_HOME=str(self.home), ID="c" * 64, **extra)
        result = subprocess.run([self.command, *args], env=env, cwd=self.root,
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode == 0, ok, result.stdout + result.stderr)
        return result.stdout

    def test_latest_archive_and_manual_rollback_preserve_both_directories(self):
        self.archive(self.backups / "homelab-2026-12-01-0330.tar.gz", "old")
        newest = self.archive(self.backups / "homelab-2026-12-01-033001.tar.gz", "latest")
        os.utime(newest, (10, 10))  # Choose by timestamp in name even after a copy.
        existing = self.app / "data.before-restore"
        existing.mkdir()
        before = self.data.stat().st_ino
        output = self.run_restore()
        saved = re.search(r"--rollback (restore\.[a-zA-Z0-9]{10})", output)[1]
        previous = self.app / saved / "data"
        self.assertEqual(previous.stat().st_ino, before)
        self.assertEqual((self.data / "label").read_text(), "latest")
        self.assertFalse((self.app / "compose.yaml").exists())
        self.run_restore("--rollback", saved)
        self.assertEqual(self.data.stat().st_ino, before)
        self.assertEqual((previous / "label").read_text(), "latest")
        self.assertTrue(existing.is_dir())
        self.assertEqual(self.calls.read_text().split(), ["stop", "start"] * 2)

    def test_explicit_archive_missing_data_and_stopped_service(self):
        archive = self.archive(self.root / "PC copy.tar.gz", "recovered")
        self.data.rename(self.app / "earlier")
        self.state.write_text("exited")
        self.run_restore(archive.name)
        self.assertEqual((self.data / "label").read_text(), "recovered")
        self.assertEqual(self.calls.read_text(), "")

    def test_reject_invalid_backup_or_rollback_before_stop(self):
        self.run_restore(ok=False)
        self.archive(self.backups / "homelab-2026-12-01-0330.tar.gz", "old")
        archive = self.backups / "homelab-2026-12-02-0330.tar.gz"
        archive.write_bytes(b"not an archive")
        self.run_restore(ok=False)
        self.run_restore("--rollback", "../restore.1234567890", ok=False)
        (self.app / "restore.1234567890").symlink_to(self.root)
        self.run_restore("--rollback", "restore.1234567890", ok=False)
        self.assertEqual(self.calls.read_text(), "")
        self.assertEqual((self.data / "kuma.db").read_bytes(), b"current")

    def test_lock_wrong_mount_and_data_link_prevent_stop(self):
        import fcntl
        self.archive(self.backups / "homelab-2026-12-01-0330.tar.gz", "new")
        with self.lock.open("w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            self.run_restore(ok=False)
        self.run_restore(ok=False, MOUNT="/other/data")
        self.data.rename(self.app / "real")
        self.data.symlink_to(self.app / "real")
        self.run_restore(ok=False)
        self.assertEqual(self.calls.read_text(), "")

    def test_stop_failure_leaves_the_running_copy_alone(self):
        self.archive(self.backups / "homelab-2026-12-01-0330.tar.gz", "new")
        self.run_restore(ok=False, FAIL="stop")
        self.assertEqual((self.data / "kuma.db").read_bytes(), b"current")
        self.assertEqual(self.calls.read_text().split(), ["stop"])

    def check_recovery(self, failure, calls):
        self.archive(self.backups / "homelab-2026-12-01-0330.tar.gz", "new")
        before = self.data.stat().st_ino
        self.run_restore(ok=False, FAIL=failure)
        self.assertEqual(self.data.stat().st_ino, before)
        [retained] = self.app.glob("restore.*/data/label")
        self.assertEqual(retained.read_text(), "new")
        self.assertEqual(self.state.read_text().strip(), "running")
        self.assertEqual(self.calls.read_text().split(), calls)

    def test_failed_start_automatically_reverts(self):
        self.check_recovery("start", ["stop", "start", "start"])

    def test_unhealthy_restore_stops_before_reverting(self):
        self.check_recovery("health", ["stop", "start", "stop", "start"])
