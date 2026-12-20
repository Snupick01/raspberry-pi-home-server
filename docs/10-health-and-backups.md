# Step 10 · Health check and backups

**Time:** 1 hour · **Where:** the Pi and Uptime Kuma in your browser

**Goal:** a backup every night, a health check every morning, and a Telegram message when something is wrong. You'll also **test a restore**, because a backup you've never restored is only a hope.

---

## How it works

| When | Script | What it does |
|---|---|---|
| Every day at 03:30 | **Backup** | Stops Uptime Kuma for a few seconds and saves it, plus the settings from Steps 4–6, to `~/backups`. Keeps about a week. |
| Every day at 09:00 | **Health check** | Checks the disk, services, firewall, Docker, the last backup and the Pi's temperature, then reports to Uptime Kuma |

If the report lists a problem, or no report arrives for 25 hours, Uptime Kuma sends you a Telegram message, like the monitors from Step 8.

The [scripts](../scripts/) use the SQLite setup from Step 8. This protects your Kuma monitors, history and settings. Other Docker apps need their own backups.

## 1. Install the scripts

**On the Pi**, outside the scheduled backup and health checks, run these lines in order. Stop if a command fails.

```bash
cd ~/raspberry-pi-home-server && git pull --ff-only
python3 -c 'import sqlite3, tarfile'
mv --help | grep -- --exchange
sudo install -m 644 scripts/homelab-archive.py /usr/local/sbin/homelab-archive.py
sudo install -m 755 scripts/backup.sh /usr/local/sbin/homelab-backup
sudo install -m 755 scripts/health-check.sh /usr/local/sbin/homelab-health
sudo install -m 755 scripts/restore.sh /usr/local/sbin/homelab-restore
```

The Python check should finish silently. The next command should show `--exchange`, the [Debian 13 option](https://manpages.debian.org/trixie/coreutils/mv.1.en.html) that swaps two directories in one operation. These scripts assume your Pi user has ID 1000, the container is named `uptime-kuma` and it uses `~/uptime-kuma/data`.

> [!NOTE]
> **Updating an existing setup?** A Git pull alone leaves the installed scripts unchanged. Install all four files above, then check a new backup and run the health check. Your current cron entries and push URL keep working. Skip the restore exercise on an active server unless you intend to revert its data. Skip the schedule setup if the jobs already exist.

## 2. Make a backup

```bash
sudo homelab-backup
```

The script briefly stops a running Uptime Kuma to copy its files. It restarts Kuma before testing the compressed archive, required files and SQLite database. A container that was already stopped stays stopped. A backup and a restore cannot run at the same time.

**Example output**

```
2026-12-03 04:26:03 backup written: /home/alex/backups/homelab-2026-12-03-042603.tar.gz (48K)
```

List your files, then use the exact filename printed on your Pi in place of the example.

```bash
ls -l ~/backups
tar -tzf ~/backups/homelab-2026-12-03-042603.tar.gz | head -20
```

Look for `compose.yaml`, `data/db-config.json` and `data/kuma.db` under your user's `uptime-kuma` folder. System settings such as the SSH and firewall configuration are also saved when present. Keep the file private (`-rw-------`). It can contain your Telegram token and push URL.

A backup gets its final name only after the checks pass. On failure, check the error and fix the cause before trying again. An unfinished run can leave a hidden `.homelab-backup-incomplete` marker. The health check warns about it even if yesterday's backup is still fresh. A successful run clears it.

Automatic cleanup keeps about a week of archives and at least one earlier verified copy, even after a long break. If no earlier copy passes verification, cleanup waits until a later run.

## 3. Test a restore

> [!IMPORTANT]
> A restore takes the dashboard back to the time of the backup, including monitor settings and history. Use your own trusted backups from this Pi. Allow room for another copy of the data. Keep the current dashboard open so you can check the result.

**a. In Uptime Kuma** add a monitor after making the backup. Choose **+ Add New Monitor** → **HTTP(s)**, name it `Restore test`, enter `https://example.com` and click **Save**.

**b. On the Pi**, restore the newest backup by filename.

```bash
sudo homelab-restore
```

This checks the archive and prepares a separate copy before stopping Kuma. Only the dashboard's data is restored. The Compose file and system settings stay in place. If a running Kuma fails to restart with the new data, the script tries to put the previous folder back and restart it. Read any errors before retrying.

**c. Save the rollback command** printed when there was a previous database. The folder name is different each time. Your output might look like this.

```
Previous data kept in /home/alex/uptime-kuma/restore.a1B2c3D4e5/data
To swap back: sudo homelab-restore --rollback restore.a1B2c3D4e5
```

**d. Refresh the dashboard.** The `Restore test` monitor should be gone. Your earlier monitors and history should be there. If anything looks wrong, run the exact rollback command you saved. It swaps the folders again and keeps both copies. If Kuma was stopped before the restore, start it with `sudo docker start uptime-kuma` when you are ready.

Saved restore folders take up disk space. They are excluded from new backups and automatic cleanup. Keep them until you've checked the dashboard and have another verified backup. See [Troubleshooting](troubleshooting.md#backups) to choose an older archive.

## 4. Run the health check

```bash
sudo homelab-health
```

**What you should see:**

```
Health check: 2026-12-03 04:30 on homelab
Running for: 4 hours, 45 minutes
Disk: 13% used
Memory: 533Mi used of 7.9Gi
Failed services: none
Firewall: active
Updates waiting: 0
Container uptime-kuma: Up 29 seconds (healthy)
Last backup: homelab-2026-12-03-042603.tar.gz, 0 h ago
Temperature: 48.8 °C
Throttled: 0x0

Result: All OK
```

| It warns when | Because |
|---|---|
| The card is at least 80% full | A full card stops programs and backups |
| A service has failed | Something that should be running isn't |
| The firewall is off | Step 5 no longer protects you |
| Uptime Kuma is missing or a Compose service is stopped, paused, unhealthy or still starting after a 30-second recheck | The dashboard may be down |
| The latest backup is missing, invalid, unfinished or at least 26 hours old | Recovery may be out of date or impossible |
| The Pi reaches 75 °C, or `Throttled` isn't `0x0` | Check cooling and the power supply |

If Docker or the service manager cannot be queried, the check reports a problem. Some Compose apps run a database migration once and then exit. A successful migration is expected when a running service in the same project explicitly depends on its completion. A failed migration still triggers an alert.

**Optional for other apps.** Uptime Kuma is always required. To catch other Compose containers that disappear entirely, put their exact names in `/etc/homelab/required-containers`, one per line. Use `sudo docker ps --format '{{.Names}}'` to see the running names. Only list containers that should stay running. Use `sudoedit /etc/homelab/required-containers` after creating the settings folder in section 5.

The command returns a nonzero exit code for a problem or a failed push. If you see a delivery failure, check the local log and the dashboard. The report cannot reach Telegram through a stopped Kuma.

## 5. Let Uptime Kuma watch the reports

**In Uptime Kuma:** **+ Add New Monitor**

| Field | Value |
|---|---|
| **Monitor Type** | Push |
| **Friendly Name** | `Daily health check` |
| **Heartbeat Interval** | `90000` (25 hours) |
| **Retries** | `0` |
| **Notifications** (right) | Your Telegram bot switched on. It's on already if you ticked *Default enabled* in Step 8. |

![Uptime Kuma: a Push monitor named Daily health check, every 90000 seconds, with Telegram switched on](../screenshots/uptime-kuma-push-monitor.png)

Click the **copy button** next to the **Push URL**, then **Save**.

> [!CAUTION]
> The push URL works like a password: anyone who has it can send fake reports. Keep it private, like the bot token.

**On the Pi**, save the URL where only root can read it:

```bash
sudo install -d -m 700 /etc/homelab
read -rp "Paste the push URL: " url && echo "$url" | sudo sh -c 'umask 077; cat > /etc/homelab/health-push-url'
```

At `Paste the push URL:`, right-click to paste, then press **Enter**. Pasting at a prompt keeps the URL out of your command history.

Run the check again:

```bash
sudo homelab-health
```

**What you should see:** the same report, now ending in

```
Result: All OK
Sent to Uptime Kuma: up
```

…and `Daily health check` turns green in Uptime Kuma.

## 6. Run both every day

**On the Pi**, check that the clock uses your time zone, because the schedule follows it:

```bash
timedatectl | grep "Time zone"
```

**What you should see:** your own zone, for example `Time zone: Europe/Prague (CET, +0100)`. It comes from the Localisation page in Step 2.

Root's schedule should be empty so far (`no crontab for root`):

```bash
sudo crontab -l
```

Only continue if root has no scheduled jobs. The next command replaces root's schedule. If jobs already exist, use `sudo crontab -e` to add just the two missing entries from the example below and preserve the rest.

```bash
printf '%s\n' '# Raspberry Pi home server (Step 10)' '30 3 * * * /usr/local/sbin/homelab-backup >> /var/log/homelab-backup.log 2>&1' '0 9 * * * /usr/local/sbin/homelab-health > /var/log/homelab-health.log 2>&1' | sudo crontab -
sudo crontab -l
```

**What you should see:**

```
# Raspberry Pi home server (Step 10)
30 3 * * * /usr/local/sbin/homelab-backup >> /var/log/homelab-backup.log 2>&1
0 9 * * * /usr/local/sbin/homelab-health > /var/log/homelab-health.log 2>&1
```

The first five fields are **minute, hour, day of month, month, weekday**, and `*` means "every". So `30 3 * * *` is 03:30 every day. The backup adds a line to its log each night, and the health log holds the latest report. After the first run at 09:00, read it with:

```bash
cat /var/log/homelab-health.log
```

## 7. Save the schedule on GitHub

Keep just the two homelab jobs in your repository, next to the other settings in [config/](../config/). Check the file before committing it and leave out any private jobs or credentials.

```bash
cd ~/raspberry-pi-home-server
sudo crontab -l | grep -E '/usr/local/sbin/homelab-(backup|health) ' > config/root-crontab
cat config/root-crontab
git status
git add config/root-crontab
git commit -m "Add the schedule for the backup and health check"
git push
```

| Command | What it does |
|---|---|
| `git status` | Shows what changed. `config/root-crontab` appears in red as a new file. |
| `git add` | Picks the file for the next save point |
| `git commit` | Makes the save point, with a short message saying what changed |
| `git push` | Uploads it to GitHub |

**What you should see** at the end:

```
To github.com:<your-username>/raspberry-pi-home-server.git
   1a2b3c4..5d6e7f8  main -> main
```

On GitHub, the change appears at the top of the repository, under your name.

## ✅ Check

- [ ] `ls -l ~/backups` shows a backup, `-rw-------`, owned by you
- [ ] The restore test worked: `Restore test` disappeared and your monitors came back
- [ ] `sudo homelab-health` ends with `Result: All OK` and `Sent to Uptime Kuma: up`
- [ ] `Daily health check` is green in Uptime Kuma
- [ ] `sudo crontab -l` shows the two jobs
- [ ] `config/root-crontab` is on GitHub

> [!NOTE]
> **What this doesn't cover.** The backups are on the same card as the system, so they protect you from mistakes and broken updates, not from a dead card: now and then, copy the newest one to your PC. And Uptime Kuma runs on the Pi itself, so if the whole Pi is off, there's nothing left to send you a message.

This is the last step. If something stops working later, start with [Troubleshooting](troubleshooting.md).

---

[← Step 9](09-github.md) · [Overview](../README.md)
