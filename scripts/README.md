# Scripts

Used in [Step 10 · Health check and backups](../docs/10-health-and-backups.md). Both run as root, from root's schedule (cron).

| Script | Installed on the Pi as | What it does |
|---|---|---|
| [backup.sh](backup.sh) | `/usr/local/sbin/homelab-backup` | Every night: saves Uptime Kuma and the settings from this guide to `~/backups`, keeps about a week |
| [health-check.sh](health-check.sh) | `/usr/local/sbin/homelab-health` | Every morning: checks disk, services, firewall, containers, the last backup and the Pi's temperature, and reports to Uptime Kuma, which alerts you in Telegram |
