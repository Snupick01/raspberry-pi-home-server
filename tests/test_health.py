"""Run a private copy of the scheduled health check with an isolated command path."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


HEALTH = Path(__file__).resolve().parents[1] / "scripts" / "health-check.sh"
KUMA = "beef00000001 uptime-kuma Up 23 hours (healthy)"
MIGRATION = "beef00000002 sample-app-migrate-1 Exited (0) 3 days ago"
WEB = "beef00000003 sample-app-web-1 Up 1 day"
GOOD_INSPECT = "sample-app|migrate|exited|0|false|ok"
TOKEN = "fixture-code_123"


class HealthTest(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.backups = self.root / "home" / "backups"
        self.backups.mkdir(parents=True)
        self.archive = self.backups / "homelab-2026-12-19-0330.tar.gz"
        self.archive.write_text("good")
        self.required = self.root / "required-containers"
        self.push = self.root / "health-push-url"
        self.push.write_text(f"https://example.invalid/api/push/{TOKEN}?status=unused\n")
        self.sent = self.root / "sent"

        # Never inherit the production PATH or push file. If either constant changes
        # unexpectedly, fail the test before executing any shell code.
        source = HEALTH.read_text(encoding="utf-8")
        for setting, replacement in (
            ("PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin", "PATH=$PWD/bin"),
            ("PUSH_FILE=/etc/homelab/health-push-url", "PUSH_FILE=$PWD/health-push-url"),
            ("REQUIRED_FILE=/etc/homelab/required-containers", "REQUIRED_FILE=$PWD/required-containers"),
        ):
            self.assertEqual(source.count(setting), 1)
            source = source.replace(setting, replacement)
        (self.root / "health").write_text(source, encoding="utf-8", newline="\n")

        # Only allow ordinary text filters. No installed daemon, host probe or
        # network tool can be used, even when a stub is deliberately removed.
        for utility in ("awk", "cut", "dirname", "head", "paste", "sed", "tail", "tr"):
            self.stub(utility, f'exec /usr/bin/{utility} "$@"')
        self.stub("date", "echo 1800000000")
        self.stub("sleep", '[[ $1 == 30 ]] && : > waited')
        self.stub("hostname", "echo homelab")
        self.stub("uptime", "echo 'up 3 days'")
        self.stub("df", 'echo "${DISK:-20}%"')
        self.stub("free", "printf 'header\\nMem: 8Gi 2Gi\\n'")
        self.stub("apt", "echo 'Listing...'")
        self.stub("ufw", 'echo "Status: ${FIREWALL:-active}"')
        self.stub("systemctl", 'echo "$FAILED_UNITS"; exit "$SYSTEMCTL_EXIT"')
        self.stub("getent", 'echo "pi:x:1000:1000::$PWD/home:/bin/bash"')
        self.stub("stat", 'echo "$MTIME"; exit "$STAT_EXIT"')
        self.stub("vcgencmd", """
            case "$1" in
                measure_temp) echo "temp=${PI_TEMP:-50.1}'C" ;;
                get_throttled) echo "throttled=${THROTTLED:-0x0}" ;;
                *) exit 11 ;;
            esac
        """)
        self.stub("docker", """
            case "$1" in
                ps)
                    if [[ "$*" == *status=running* ]]; then
                        [[ "$*" == *com.docker.compose.depends_on* ]] || exit 19
                        if [[ "$*" == *"label=com.docker.compose.project=sample-app "* ]]; then
                            printf '%s\\n' "$DEPENDENCIES"
                        fi
                        exit "$PEER_EXIT"
                    fi
                    [[ "$*" == *--all* && "$*" == *com.docker.compose.project* ]] || exit 12
                    if [[ -f waited ]]; then
                        echo "$AFTER_START"
                        exit "$RETRY_EXIT"
                    fi
                    printf '%s\\n' "$CONTAINERS"
                    exit "$DOCKER_EXIT" ;;
                inspect)
                    [[ "${!#}" == beef00000002 && "$*" == *State.ExitCode* ]] || exit 13
                    echo "$INSPECTION"
                    exit "$INSPECT_EXIT" ;;
                *) exit 14 ;;
            esac
        """)
        self.stub("python3", """
            [[ $1 == -I ]] || exit 15
            if [[ $2 == -c ]]; then exec "$INTERPRETER" "$@"; fi
            [[ $2 == ./homelab-archive.py && $3 == check && $5 == "$PWD/home" ]] || exit 16
            [[ -f $4 && $(<"$4") == good ]]
        """)
        self.stub("curl", r"""
            [[ "$*" == *"--config -"* && "$*" != *"fixture-code"* ]] || exit 17
            read -r line
            [[ $line == 'url = "http://127.0.0.1:3001/api/push/fixture-code_123"' ]] || exit 18
            printf '%s\n' "$@" >sent
            echo "$RESPONSE"
            exit "$CURL_EXIT"
        """)

    def stub(self, name, body):
        path = self.bin / name
        path.write_text("#!/bin/bash\nset -u\n" + body + "\n", newline="\n")
        path.chmod(0o700)

    def check(self, expected, *, push=True, **changes):
        self.sent.unlink(missing_ok=True)
        (self.root / "waited").unlink(missing_ok=True)
        env = dict(
            os.environ,
            INTERPRETER=Path(sys.executable).as_posix(),
            CONTAINERS=KUMA,
            AFTER_START=KUMA,
            RETRY_EXIT="0",
            DOCKER_EXIT="0",
            INSPECTION=GOOD_INSPECT,
            INSPECT_EXIT="0",
            DEPENDENCIES="db:service_healthy\ncache:service_started,migrate:service_completed_successfully:false:1,db:service_healthy",
            PEER_EXIT="0",
            MTIME="1799996400",
            STAT_EXIT="0",
            FAILED_UNITS="",
            SYSTEMCTL_EXIT="0",
            RESPONSE='{"ok":true}',
            CURL_EXIT="0",
        )
        env.update(changes)
        run = subprocess.run(
            [shutil.which("bash") or "bash", "health"],
            cwd=self.root, env=env, capture_output=True, timeout=20, encoding="utf-8",
        )
        report = run.stdout + run.stderr
        self.assertNotIn(TOKEN, report)
        self.assertEqual(run.returncode, 0 if expected == "up" else 1, report)
        if expected == "up":
            self.assertIn("Result: All OK", report)
        else:
            self.assertNotIn("Result: All OK", report)
        if push:
            self.assertTrue(self.sent.exists(), report)
            args = self.sent.read_text().splitlines()
            self.assertIn(f"status={expected}", args)
            self.assertNotIn(TOKEN, str(args))
            self.assertIn(f"Sent to Uptime Kuma: {expected}", report)
            message = report.split("Result: ", 1)[1].splitlines()[0]
            self.assertIn(f"msg={message}", args)
        else:
            self.assertNotIn("Sent to Uptime Kuma", report)
        return report

    def test_standard_install_and_optional_push(self):
        self.check("up")
        self.push.unlink()
        self.check("up", push=False)
        self.assertFalse(self.sent.exists())

    def test_migration_must_be_the_right_job_and_successful(self):
        services = KUMA + "\n" + MIGRATION + "\n" + WEB
        self.check("up", CONTAINERS=services)
        for state in (
            GOOD_INSPECT.replace("sample-app", "another"),
            GOOD_INSPECT.replace("migrate", "worker"),
            GOOD_INSPECT.replace("exited", "dead"),
            GOOD_INSPECT.replace("|0|", "|2|"),
            GOOD_INSPECT.replace("false", "true"),
            GOOD_INSPECT.replace("|ok", "|error"),
            "",
        ):
            with self.subTest(state=state):
                report = self.check("down", CONTAINERS=services, INSPECTION=state)
                self.assertIn("sample-app-migrate-1 not running", report)
        report = self.check("down", CONTAINERS=services, INSPECT_EXIT="1")
        self.assertIn("could not inspect", report)

    def test_only_a_declared_migration_can_stay_stopped(self):
        services = KUMA + "\n" + MIGRATION + "\n" + WEB
        self.check("up", CONTAINERS=services, DEPENDENCIES="migrate:service_completed_successfully")
        for deps in ("", "migrate:service_started", "old-migrate:service_completed_successfully",
                     "migrate:service_completed_successfully_extra"):
            with self.subTest(deps=deps):
                report = self.check("down", CONTAINERS=services, DEPENDENCIES=deps)
                self.assertIn("sample-app-migrate-1 not running", report)
        report = self.check("down", CONTAINERS=services, PEER_EXIT="1")
        self.assertIn("could not check dependencies", report)
        self.required.write_text("sample-app-migrate-1\n")
        report = self.check("down", CONTAINERS=services)
        self.assertIn("sample-app-migrate-1 not running", report)

    def test_other_exits_and_bad_container_states(self):
        for state in ("Exited (0)", "Up 3 days (unhealthy)", "Up 1 hour (Paused)", "Restarting"):
            with self.subTest(state=state):
                self.check("down", CONTAINERS=f"{KUMA}\n123abc sample-app-other-1 {state}")
        self.check("down", CONTAINERS=KUMA.replace("(healthy)", "(unhealthy)"))

    def test_kuma_required_even_if_optional_stack_is_healthy(self):
        for services in ("", MIGRATION):
            report = self.check("down", CONTAINERS=services)
            self.assertIn("uptime-kuma is missing", report)

    def test_startup_gets_one_retry_and_must_become_healthy(self):
        starting = KUMA.replace("(healthy)", "(health: starting)")
        self.check("up", CONTAINERS=starting)
        self.assertTrue((self.root / "waited").exists())
        report = self.check("down", CONTAINERS=starting, AFTER_START=starting)
        self.assertIn("uptime-kuma still starting", report)
        report = self.check("down", CONTAINERS=starting, RETRY_EXIT="1")
        self.assertIn("Docker daemon", report)

    def test_exact_required_names_and_comments(self):
        services = KUMA + "\nabc123 pi.web-1 Up 1 hour\nca1234 Pi_cache Up 1 hour"
        self.required.write_bytes(b"  # Optional services\r\n\npi.web-1  # web\r\nPi_cache")
        self.check("up", CONTAINERS=services)
        self.required.write_text("pi.web-1\npi.web\npi.web\npi_cache\n")
        report = self.check("down", CONTAINERS=services)
        self.assertEqual(report.count("pi.web is missing"), 1)
        self.assertIn("pi_cache is missing", report)
        # Custom names never replace the default.
        self.required.write_text("pi.web-1\n")
        report = self.check("down", CONTAINERS="abc123 pi.web-1 Up 1 hour")
        self.assertIn("uptime-kuma is missing", report)

    def test_invalid_or_unreadable_required_names_fail_safely(self):
        for invalid in ("two names", "*", "pi[$(>injected)]", "name; >injected"):
            with self.subTest(invalid=invalid):
                self.required.write_text("uptime-kuma\n" + invalid)
                report = self.check("down")
                self.assertIn("invalid name", report)
                self.assertNotIn(invalid, report)
                self.assertFalse((self.root / "injected").exists())
        self.required.unlink()
        self.required.mkdir()  # never a readable list, including when tests run as root
        self.assertIn("could not read required-containers", self.check("down"))

    def test_missing_docker_and_failed_checks_with_partial_output(self):
        report = self.check("down", DOCKER_EXIT="1", SYSTEMCTL_EXIT="1")
        self.assertIn("Docker daemon", report)
        self.assertIn("could not check system services", report)
        self.assertNotIn("Failed services: none", report)
        (self.bin / "docker").unlink()
        self.assertIn("Docker is not installed", self.check("down"))

    def test_existing_alerts_are_combined(self):
        report = self.check(
            "down", FAILED_UNITS="sample.service loaded failed", DISK="80",
            FIREWALL="inactive", PI_TEMP="75.0", THROTTLED="0x1",
        )
        for phrase in ("failed services: sample.service", "disk 80%", "firewall is off",
                       "hot: 75.0", "throttled 0x1"):
            self.assertIn(phrase, report)

    def test_only_the_newest_archive_counts(self):
        newest = self.backups / "homelab-2026-12-19-033001.tar.gz"
        newest.write_text("broken")
        self.assertIn("failed verification", self.check("down"))
        newest.write_text("good")
        self.assertIn(newest.name, self.check("up"))
        (self.backups / ".homelab-backup-incomplete").touch()
        self.assertIn("backup incomplete", self.check("down"))

    def test_backup_age_boundary_stat_failure_and_missing_copy(self):
        self.check("up", MTIME=str(1800000000 - 26 * 3600 + 1))
        report = self.check("down", MTIME=str(1800000000 - 26 * 3600))
        self.assertIn("26 h old", report)
        self.assertIn("future", self.check("down", MTIME="1800000001"))
        self.assertIn("backup age", self.check("down", STAT_EXIT="1"))
        self.archive.unlink()
        self.assertIn("no backup found", self.check("down"))

    def test_unacknowledged_push_failure_and_invalid_address(self):
        for changes in ({"CURL_EXIT": "7"}, {"RESPONSE": '{"ok":false}'}, {"RESPONSE": "oops"}):
            with self.subTest(changes=changes):
                report = self.check("down", push=False, **changes)
                self.assertIn("could not send the report", report)
        self.push.write_text('https://example.invalid/api/push/invalid"token')
        self.check("down", push=False)
        self.assertFalse(self.sent.exists())
