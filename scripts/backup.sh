#!/usr/bin/env bash
# Daily backup of the home server: Uptime Kuma (monitors, settings, history)
# and the system settings changed in this guide. Keeps about a week of backups.
# Installed as /usr/local/sbin/homelab-backup and run by root's cron (Step 10).
set -euo pipefail
PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin

KEEP_DAYS=7
USER_NAME=$(getent passwd 1000 | cut -d: -f1)   # the user made in Raspberry Pi Imager
USER_HOME=$(getent passwd 1000 | cut -d: -f6)
DEST="$USER_HOME/backups"
FILE="$DEST/homelab-$(date +%F-%H%M).tar.gz"   # date and time, so a backup never overwrites another
COMPOSE="$USER_HOME/uptime-kuma/compose.yaml"

# What to back up (paths from /). Anything that doesn't exist is skipped.
WANT=(
  "${USER_HOME#/}/uptime-kuma"         # Step 8: compose file and all Uptime Kuma data
  etc/ssh/sshd_config.d                # Step 4: SSH settings
  etc/ufw                              # Step 5: firewall rules
  etc/apt/apt.conf.d/20auto-upgrades   # Step 6: automatic updates
  etc/homelab                          # Step 10: health check settings
  var/spool/cron/crontabs              # Step 10: the schedule
)
PATHS=()
for p in "${WANT[@]}"; do
  if [ -e "/$p" ]; then PATHS+=("$p"); fi
done

install -d -m 700 -o "$USER_NAME" -g "$USER_NAME" "$DEST"

# Stop Uptime Kuma for a few seconds so its database is copied in a clean state.
# The trap starts it again even if the backup fails.
if [ -f "$COMPOSE" ]; then
  docker compose -f "$COMPOSE" stop
  trap 'docker compose -f "$COMPOSE" start' EXIT
fi

tar -czf "$FILE" -C / "${PATHS[@]}"
chown "$USER_NAME:$USER_NAME" "$FILE"
chmod 600 "$FILE"   # it contains the Telegram bot token: only you can read it

# Delete backups older than KEEP_DAYS days.
find "$DEST" -name 'homelab-*.tar.gz' -mtime +"$KEEP_DAYS" -delete

echo "$(date '+%F %T') backup written: $FILE ($(du -h "$FILE" | cut -f1))"
