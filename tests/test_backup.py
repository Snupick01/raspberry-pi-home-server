"""Run a private copy of the nightly script with no Docker, users or system settings."""

import os
import shutil
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
import textwrap
import unittest
from contextlib import closing
from pathlib import Path


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
STAMP = "2026-12-20-033000"


@unittest.skipUnless(sys.platform.startswith("linux"), "uses Linux flock and GNU tar")
class BackupTests(unittest.TestCase):
    def stub(self, name, script):
        path = self.bin / name
        path.write_text("#!/bin/bash\nset -eu\n" + textwrap.dedent(script))
        path.chmod(0o700)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.home = self.root / "home/pi"
        self.app = self.home / "uptime-kuma"
        self.data = self.app / "data"
        self.data.mkdir(parents=True)
        self.dest = self.home / "backups"
        self.dest.mkdir()
        self.marker = self.dest / ".homelab-backup-incomplete"
        self.archive = self.dest / f"homelab-{STAMP}.tar.gz"
        self.old = self.dest / "homelab-2025-01-01-0315.tar.gz"
        self.old.write_bytes(b"last good backup")
        os.utime(self.old, (0, 0))
        self.state = self.root / "state"
        self.state.write_text("running")
        self.log = self.root / "events"
        self.log.touch()
        (self.root / "stamp").write_text(STAMP)
        (self.app / "compose.yaml").write_text("services: {}\n")
        (self.data / "db-config.json").write_text('{"type":"sqlite"}')
        with closing(sqlite3.connect(self.data / "kuma.db")) as db:
            db.execute("CREATE TABLE monitor (id INTEGER PRIMARY KEY)")
            db.commit()

        # Keep the real tar and archive check, but confine every input to this fixture.
        script = (SCRIPTS / "backup.sh").read_text()
        substitutions = {
            "PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin":
                'PATH="$FIXTURE/bin:/usr/bin:/bin"\necho "$BASHPID" > "$FIXTURE/pid"',
            "/run/lock/homelab-backup.lock": '"$FIXTURE/lock"',
            'if [[ -e /$path ]]; then paths+=("$path"); fi':
                'if [[ -e "$FIXTURE/$path" ]]; then paths+=("${FIXTURE#/}/$path"); fi',
        }
        for original, replacement in substitutions.items():
            self.assertEqual(script.count(original), 1)
            script = script.replace(original, replacement)
        self.script = self.root / "homelab-backup"
        self.script.write_text(script)
        shutil.copy(SCRIPTS / "homelab-archive.py", self.root)

        self.stub("getent", """
            [[ "$*" == "passwd 1000" ]]
            echo "pi:x:1000:1200:pi:$FIXTURE/home/pi:/bin/bash"
        """)
        self.stub("chown", """
            [[ $1 == 1000:1200 ]]
            echo "chown $1" >> "$FIXTURE/events"
        """)
        self.stub("date", """
            if [[ $1 == +%F-%H%M%S ]]; then cat "$FIXTURE/stamp"; else echo now; fi
        """)
        self.stub("sleep", """
            [[ $1 == 1 ]]
            if [[ $FAIL != stalled ]]; then echo 2026-12-20-033001 > "$FIXTURE/stamp"; fi
        """)
        self.stub("docker", r"""
            [[ $PWD == "$FIXTURE/home/pi/backups" && -f .homelab-backup-incomplete ]]
            id=$(printf 'a%.0s' {1..64})
            if [[ $1 == inspect && $6 == uptime-kuma ]]; then
                [[ $5 == *'/app/data'* ]]
                mount="$FIXTURE/home/pi/uptime-kuma/data"
                if [[ $FAIL == mount ]]; then mount=/wrong; fi
                echo "$id $(cat "$FIXTURE/state") bind:$mount"
                exit 0
            fi
            [[ ${!#} == "$id" ]]
            case "$1" in
                inspect) cat "$FIXTURE/state" ;;
                stop)
                    echo stop >> "$FIXTURE/events"
                    [[ $FAIL != stop ]] || exit 1
                    echo exited > "$FIXTURE/state"
                    [[ $FAIL != partial ]] || exit 1
                    if [[ $FAIL == interrupt ]]; then
                        [[ $PPID == "$(cat "$FIXTURE/pid")" ]]
                        kill -TERM "$PPID"
                    fi ;;
                start)
                    echo start >> "$FIXTURE/events"
                    [[ $FAIL != restart ]] || exit 1
                    if [[ $FAIL != down ]]; then echo running > "$FIXTURE/state"; fi ;;
                *) exit 2 ;;
            esac
        """)
        self.stub("tar", r"""
            [[ $1 == --hard-dereference && $2 == -czf && $4 == -C && $5 == / && $6 == -- ]]
            for arg in "${@:7}"; do [[ $arg == "${FIXTURE#/}/"* && $arg != *../* ]]; done
            [[ $(cat "$FIXTURE/state") == exited ]]
            echo copy >> "$FIXTURE/events"
            if [[ $FAIL == tar ]]; then echo partial > "$3"; exit 1; fi
            /usr/bin/tar "$@"
            [[ $(stat -c %a "$3") == 600 ]]
            if [[ $FAIL == corrupt ]]; then truncate -s -8 "$3"; fi
        """)
        self.stub("python3", r"""
            [[ $1 == -I && $2 == "$FIXTURE/homelab-archive.py" && $3 == check ]]
            [[ $5 == "$FIXTURE/home/pi" && $(stat -c %a "$4") == 600 ]]
            [[ -f .homelab-backup-incomplete ]]
            if [[ $4 == homelab-* ]]; then
                echo predecessor >> "$FIXTURE/events"
            else
                echo verify >> "$FIXTURE/events"
            fi
            exec "$PYTHON" "$@"
        """)
        self.stub("ln", r"""
            [[ $PWD == "$FIXTURE/home/pi/backups" && $1 == -T && $4 == homelab-*.tar.gz ]]
            if [[ $FAIL == race ]]; then echo winner > "$4"; fi
            exec /usr/bin/ln "$@"
        """)
        self.stub("find", """
            [[ $PWD == "$FIXTURE/home/pi/backups" && $1 == . ]]
            if [[ ${!#} == -delete ]]; then echo prune >> "$FIXTURE/events"; fi
            exec /usr/bin/find "$@"
        """)

    def backup(self, failure="", *, success=False):
        result = subprocess.run(
            ["/bin/bash", str(self.script)], cwd=self.root, timeout=15,
            env={"FIXTURE": str(self.root), "TMPDIR": str(self.root),
                 "PYTHON": sys.executable, "FAIL": failure},
            text=True, capture_output=True,
        )
        self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)
        self.assertEqual(list(self.dest.glob(".homelab-backup.*")), [])
        self.assertEqual(self.marker.exists(), not success)
        if not success:
            self.assertEqual(self.old.read_bytes(), b"last good backup")
            self.assertNotIn("prune", self.log.read_text())
            self.assertNotIn("backup written", result.stdout)
        return result

    def test_only_verified_private_archive_is_published_then_old_names_pruned(self):
        self.marker.touch()
        previous = self.dest / "homelab-2025-02-01-0315.tar.gz"
        with tarfile.open(previous, "w:gz") as archive:
            archive.add(self.app, arcname=str(self.app).lstrip("/"))
        previous.chmod(0o600)
        os.utime(previous, (1, 1))
        broken = self.dest / "homelab-2025-03-01-0315.tar.gz"
        broken.write_bytes(b"partial")
        broken.chmod(0o600)
        os.utime(broken, (2, 2))
        (self.app / "data.before-restore").mkdir()
        (self.app / "data.before-restore/private").write_text("excluded")
        (self.data / "upload").write_text("image")
        os.link(self.data / "upload", self.data / "another")
        optional = self.root / "etc/homelab"
        optional.mkdir(parents=True)
        (optional / "health.conf").write_text("fixture")
        unrelated = self.dest / "homelab-other.tar.gz"
        unrelated.touch()
        os.utime(unrelated, (0, 0))
        self.backup(success=True)
        self.assertTrue(previous.is_file())
        self.assertFalse(broken.exists())
        self.assertFalse(self.old.exists())
        self.assertTrue(unrelated.exists())
        self.assertEqual(self.archive.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.dest.stat().st_mode & 0o777, 0o700)
        self.assertEqual(self.log.read_text().splitlines(),
                         ["chown 1000:1200", "stop", "copy", "start", "verify",
                          "chown 1000:1200", "predecessor", "predecessor", "prune"])
        with tarfile.open(self.archive) as tar:
            self.assertIn(str(optional / "health.conf").lstrip("/"), tar.getnames())
            self.assertNotIn("before-restore", str(tar.getnames()))
            for upload in ("upload", "another"):
                self.assertTrue(tar.getmember(str(self.data / upload).lstrip("/")).isfile())

    def test_defer_pruning_without_a_verified_predecessor(self):
        self.old.chmod(0o600)
        self.backup(success=True)
        self.assertTrue(self.old.is_file())
        self.assertTrue(self.archive.is_file())
        self.assertNotIn("prune", self.log.read_text())

    def test_existing_name_never_overwritten(self):
        self.archive.write_bytes(b"first")
        self.backup(success=True)
        self.assertEqual(self.archive.read_bytes(), b"first")
        self.assertTrue((self.dest / "homelab-2026-12-20-033001.tar.gz").is_file())

    def test_clock_stall_and_publication_race_fail_closed(self):
        self.archive.write_bytes(b"first")
        self.backup("stalled")
        self.assertEqual(self.archive.read_bytes(), b"first")
        self.archive.unlink()
        self.backup("race")
        self.assertEqual(self.archive.read_bytes(), b"winner\n")

    def test_failure_does_not_publish_or_prune(self):
        for failure in ("stop", "partial", "interrupt", "tar", "corrupt", "mount"):
            with self.subTest(failure=failure):
                self.log.write_text("")
                result = self.backup(failure)
                self.assertFalse(self.archive.exists())
                self.assertEqual(self.state.read_text().strip(), "running")
                self.assertEqual(self.log.read_text().splitlines().count("start"),
                                 0 if failure in ("stop", "mount") else 1)
                if failure == "interrupt":
                    self.assertEqual(result.returncode, 143)
                if failure == "corrupt":
                    self.assertIn("verify", self.log.read_text())

    def test_restart_failure_or_false_success_is_visible(self):
        for failure in ("restart", "down"):
            with self.subTest(failure=failure):
                self.state.write_text("running")
                result = self.backup(failure)
                self.assertIn("Recovery failed", result.stderr)
                self.assertFalse(self.archive.exists())

    def test_stopped_container_stays_stopped(self):
        self.state.write_text("exited")
        self.backup(success=True)
        self.assertEqual(self.state.read_text(), "exited")
        self.assertNotIn("stop", self.log.read_text())
        self.assertNotIn("start", self.log.read_text())

    def test_missing_or_symlinked_inputs_fail_before_stop(self):
        for path in (self.app / "compose.yaml", self.data / "kuma.db",
                     self.data / "db-config.json"):
            with self.subTest(path=path):
                data = path.read_bytes()
                path.unlink()
                self.backup()
                path.symlink_to(self.old)
                self.backup()
                path.unlink()
                path.write_bytes(data)
                self.assertNotIn("stop", self.log.read_text())

    def test_shared_lock_does_not_touch_the_active_job(self):
        import fcntl

        with (self.root / "lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.marker.write_text("active")
            result = self.backup()
        self.assertIn("another backup or restore", result.stderr)
        self.assertEqual(self.marker.read_text(), "active")
        self.assertEqual(self.log.read_text(), "")
