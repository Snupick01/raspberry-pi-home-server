# Scripts

[Step 10](../docs/10-health-and-backups.md) covers installation and a restore drill on Debian 13. Install the helper alongside the three commands in `/usr/local/sbin`. Run the commands with `sudo`. Only the first two are scheduled.

| Source | Installed name | Purpose |
|---|---|---|
| [backup.sh](backup.sh) | `homelab-backup` | Make a private archive, restart Kuma if needed, verify the copy and only then publish it and prune old files. |
| [health-check.sh](health-check.sh) | `homelab-health` | Check the host, Compose services and newest backup. Return nonzero on any problem or delivery failure. |
| [restore.sh](restore.sh) | `homelab-restore` | Restore the latest or a selected archive. Keep the previous data for `--rollback`. |
| [homelab-archive.py](homelab-archive.py) | `homelab-archive.py` | Check the gzip stream, tar structure, required Kuma files and SQLite database. Stage only dashboard data for a restore. |

This setup uses the Step 8 SQLite container and the home directory of UID 1000. Backup and restore use the same lock. Directory exchange requires GNU `mv --exchange --no-copy` and a filesystem that supports it. The health check can read both the previous minute-based names and the new second-based names.

The health check always expects `uptime-kuma`. List other required Compose container names in `/etc/homelab/required-containers`, one per line. A non-required `migrate` service can exit successfully if a running service in its project declares the `service_completed_successfully` dependency. An inspection error, failed exit or missing dependency triggers a warning.

## Tests

Run `python3 -B -m unittest discover -s tests -v` on Linux. Tests use temporary directories and substitutes for host services. The [workflow](../.github/workflows/check-scripts.yml) also runs Bash syntax checks, ShellCheck and an isolated Debian 13 recovery drill. Reproduce the drill from the repository root with

```bash
docker build -t homelab-test -f tests/Dockerfile .
docker run --rm --network none homelab-test
```

The drill runs the installed commands with synthetic monitor data and a simulated Docker service. It does not need the host Docker socket, dashboard credentials or a real backup. A separate CI step checks real Docker labels using two disposable services defined in [tests/compose.yaml](../tests/compose.yaml).
