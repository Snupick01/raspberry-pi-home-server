#!/usr/bin/env bash
# Daily health check of the home server. Prints a short report and, once a push
# address is saved in /etc/homelab/health-push-url, reports to Uptime Kuma:
# "up" when everything is fine, "down" with the problems listed, so Telegram
# tells you. If the check stops running, Uptime Kuma notices that too.
# Installed as /usr/local/sbin/homelab-health and run by root's cron (Step 10).
set -u
PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin

DISK_WARN=80        # warn when the card is fuller than this (%)
TEMP_WARN=75        # warn when the chip is hotter than this (°C)
BACKUP_MAX_AGE=26   # warn when the newest backup is older than this (hours)
PUSH_FILE=/etc/homelab/health-push-url

USER_HOME=$(getent passwd 1000 | cut -d: -f6)
problems=()

echo "Health check: $(date '+%F %H:%M') on $(hostname)"
echo "Running for: $(uptime -p | sed 's/^up //')"

disk=$(df --output=pcent / | tail -n 1 | tr -dc '0-9')
echo "Disk: ${disk}% used"
if [ "$disk" -ge "$DISK_WARN" ]; then problems+=("disk ${disk}% full"); fi

free -h | awk 'NR==2 {print "Memory: " $3 " used of " $2}'

failed=$(systemctl --failed --no-legend --plain | awk '{print $1}' | paste -sd ' ' -)
echo "Failed services: ${failed:-none}"
if [ -n "$failed" ]; then problems+=("failed services: $failed"); fi

firewall=$(ufw status | head -n 1)
echo "Firewall: ${firewall#Status: }"
if [ "$firewall" != "Status: active" ]; then problems+=("firewall is off"); fi

echo "Updates waiting: $(apt list --upgradable 2>/dev/null | grep -c upgradable)"

if command -v docker >/dev/null 2>&1; then
  while read -r name status; do
    echo "Container $name: $status"
    case "$status" in
      Up*unhealthy*) problems+=("$name unhealthy") ;;
      Up*) ;;
      *) problems+=("$name not running") ;;
    esac
  done < <(docker ps --all --filter label=com.docker.compose.project --format '{{.Names}} {{.Status}}')
fi

newest=$(find "$USER_HOME/backups" -maxdepth 1 -name 'homelab-*.tar.gz' 2>/dev/null | sort | tail -n 1)
if [ -z "$newest" ]; then
  echo "Last backup: none"
  problems+=("no backup found")
else
  age=$(( ($(date +%s) - $(stat -c %Y "$newest")) / 3600 ))
  echo "Last backup: $(basename "$newest"), $age h ago"
  if [ "$age" -ge "$BACKUP_MAX_AGE" ]; then problems+=("last backup is $age h old"); fi
fi

# Raspberry Pi only. throttled=0x0 means the Pi has never been slowed down
# by heat or a weak power supply since it started.
if command -v vcgencmd >/dev/null 2>&1; then
  temp=$(vcgencmd measure_temp | tr -dc '0-9.')
  echo "Temperature: $temp °C"
  if [ "${temp%.*}" -ge "$TEMP_WARN" ]; then problems+=("hot: $temp °C"); fi
  throttled=$(vcgencmd get_throttled | cut -d= -f2)
  echo "Throttled: $throttled"
  if [ "$throttled" != "0x0" ]; then problems+=("throttled $throttled: check power and cooling"); fi
fi

echo
if [ ${#problems[@]} -eq 0 ]; then
  status=up; msg="All OK"
else
  status=down; msg=$(printf '%s; ' "${problems[@]}"); msg=${msg%; }
fi
echo "Result: $msg"

# Report to Uptime Kuma on the Pi itself. Only the code at the end of the
# push URL is used, so it works whichever address Uptime Kuma showed you.
if [ -r "$PUSH_FILE" ]; then
  code=$(head -n 1 "$PUSH_FILE"); code=${code##*/api/push/}; code=${code%%\?*}
  if curl -fsS -m 10 -o /dev/null -G "http://127.0.0.1:3001/api/push/$code" \
       --data-urlencode "status=$status" --data-urlencode "msg=$msg"; then
    echo "Sent to Uptime Kuma: $status"
  else
    echo "Could not reach Uptime Kuma"
  fi
fi
