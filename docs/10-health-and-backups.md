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

Both scripts are in this repository: [scripts/](../scripts/).

## 1. Install the scripts

**On the Pi:**

```bash
cd ~/raspberry-pi-home-server && git pull
sudo install -m 755 scripts/backup.sh /usr/local/sbin/homelab-backup
sudo install -m 755 scripts/health-check.sh /usr/local/sbin/homelab-health
```

This copies the scripts to the system's program folder, owned by root. Root will run them every day, so only an admin should be able to change them.

> [!NOTE]
> The scripts find your user by themselves: on Raspberry Pi OS, the user you made in Imager is always user number 1000.

## 2. Make a backup

```bash
sudo homelab-backup
```

**What you should see:** Uptime Kuma stops for a few seconds and starts again.

```
[+] stop 1/1
 ✔ Container uptime-kuma Stopped                                   4.4s
2026-12-03 04:26:03 backup written: /home/alex/backups/homelab-2026-12-03-0426.tar.gz (48K)
[+] start 1/1
 ✔ Container uptime-kuma Started                                   0.2s
```

Look at the file and what's inside it:

```bash
ls -l ~/backups
tar -tzf ~/backups/homelab-*.tar.gz | head -20
```

**What you should see:**

```
-rw------- 1 alex alex 49035 Dec  3 04:26 homelab-2026-12-03-0426.tar.gz
home/alex/uptime-kuma/
home/alex/uptime-kuma/data/
home/alex/uptime-kuma/data/kuma.db
…
etc/ssh/sshd_config.d/10-hardening.conf
…
etc/ufw/user.rules
…
```

- `-rw-------` means only you can read the file. That matters, because Uptime Kuma's database holds your Telegram bot token.
- `kuma.db` holds your monitors and settings. The `etc/…` lines are the SSH and firewall settings.

## 3. Test a restore

You'll make a change **after** the backup, restore the backup, and check that the change is gone.

**a. In Uptime Kuma:** **+ Add New Monitor** → **HTTP(s)**, name `Restore test`, URL `https://example.com` → **Save**. You now have one more monitor than the backup knows about.

**b. On the Pi, one line at a time:**

```bash
cd ~/uptime-kuma
latest=$(ls ~/backups/homelab-*.tar.gz | tail -n 1) && echo "$latest"
sudo docker compose stop
sudo mv data data.before-restore
sudo tar -xzf "$latest" -C / "home/$USER/uptime-kuma/data"
sudo docker compose start
sudo ls data
```

| Line | What it does |
|---|---|
| `latest=…` | Finds your newest backup and shows its name |
| `stop` | Stops Uptime Kuma |
| `mv` | Moves the current data aside, so nothing is lost if the restore goes wrong |
| `tar -xzf … -C /` | Puts only the Uptime Kuma data from the backup back where it came from |
| `start` | Starts Uptime Kuma again |

**What you should see** after the last line: `db-config.json  docker-tls  kuma.db  screenshots  upload`

**c. Refresh the dashboard.** `Restore test` is **gone**, and your other monitors are there with their history.

> [!CAUTION]
> **If the dashboard looks wrong at this point,** put back the data you moved aside, and keep `data.before-restore`:
>
> ```bash
> sudo docker compose stop
> sudo rm -r data && sudo mv data.before-restore data
> sudo docker compose start
> ```
>
> Once `data.before-restore` is deleted, the backup is your only copy. To restore it then, follow [Troubleshooting → Uptime Kuma shows its first-time setup page](troubleshooting.md#uptime-kuma-shows-its-first-time-setup-page-and-the-monitors-are-gone).

**d. Only when the dashboard looks right,** delete the data you moved aside:

```bash
sudo rm -r data.before-restore
```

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
Last backup: homelab-2026-12-03-0426.tar.gz, 0 h ago
Temperature: 48.8 °C
Throttled: 0x0

Result: All OK
```

| It warns when | Because |
|---|---|
| The card is more than 80% full | A full card stops programs and backups |
| A service has failed | Something that should be running isn't |
| The firewall is off | Step 5 no longer protects you |
| A container isn't running or is unhealthy | The dashboard may be down |
| The last backup is more than 26 hours old | The nightly backup didn't run |
| The Pi is hotter than 75 °C, or `Throttled` isn't `0x0` | The Pi slowed itself down because of heat or a weak power supply |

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

Add the two jobs (one line), then show them:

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

The schedule now exists only on the Pi. Keep a copy in your repository, next to the other settings in [config/](../config/). This is your first change made **on the Pi** and sent to GitHub:

```bash
cd ~/raspberry-pi-home-server
sudo crontab -l > config/root-crontab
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
