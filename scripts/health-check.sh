#!/usr/bin/env bash
# Daily home server report, run by root's cron. Send all problems together, even
# if a check fails. Return nonzero for an unhealthy server or a failed push.
set -uo pipefail
PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
export LC_ALL=C

DISK_WARN=80
TEMP_WARN=75
BACKUP_MAX_AGE=26  # hours
PUSH_FILE=/etc/homelab/health-push-url
REQUIRED_FILE=/etc/homelab/required-containers
problems=()

echo "Health check: $(date '+%F %H:%M') on $(hostname)"
echo "Running for: $(uptime -p | sed 's/^up //')"

if disk=$(df --output=pcent / | tail -n 1 | tr -dc '0-9') && [[ $disk =~ ^[0-9]+$ ]]; then
  echo "Disk: ${disk}% used"
  if (( disk >= DISK_WARN )); then problems+=("disk ${disk}% full"); fi
else
  problems+=("could not check disk space")
fi

free -h | awk 'NR==2 {print "Memory: " $3 " used of " $2}' || problems+=("could not check memory")

if failed=$(systemctl --failed --no-legend --plain --no-pager | awk '{print $1}' | paste -sd ' ' -); then
  echo "Failed services: ${failed:-none}"
  if [[ -n $failed ]]; then problems+=("failed services: $failed"); fi
else
  problems+=("could not check system services")
fi

if firewall=$(ufw status); then
  firewall=${firewall%%$'\n'*}
  echo "Firewall: ${firewall#Status: }"
  if [[ $firewall != "Status: active" ]]; then problems+=("firewall is off"); fi
else
  problems+=("could not check the firewall")
fi

if updates=$(apt list --upgradable 2>/dev/null | awk '/upgradable/ {n++} END {print n+0}'); then
  echo "Updates waiting: $updates"
else
  problems+=("could not check available updates")
fi

# Names cannot contain spaces, so the surrounding spaces enforce exact matches
# without using names as array subscripts. The guide always requires uptime-kuma.
required=(uptime-kuma)
load_required_containers() {
  local names expected
  [[ -e $REQUIRED_FILE || -L $REQUIRED_FILE ]] || return 0
  # Treat the optional file strictly as data. Never print an invalid line.
  if [[ ! -f $REQUIRED_FILE || ! -r $REQUIRED_FILE || -L $REQUIRED_FILE ]] ||
     ! names=$(awk '
       { sub(/\r$/, ""); sub(/[[:space:]]+#.*/, "") }
       NF == 0 || $1 ~ /^#/ { next }
       NF != 1 || $1 !~ /^[A-Za-z0-9][A-Za-z0-9_.-]+$/ { exit 1 }
       { print $1 }
     ' "$REQUIRED_FILE"); then
    problems+=("could not read required-containers or it contains an invalid name")
    return
  fi
  while read -r expected; do
    if [[ -n $expected && " ${required[*]} " != *" $expected "* ]]; then
      required+=("$expected")
    fi
  done <<< "$names"
}
load_required_containers

# A successful migrate job may stay stopped only when a running service in
# the same Compose project explicitly depends on its successful completion.
check_exited_container() {
  local id=$1 name=$2 state project labels line
  local format='{{index .Config.Labels "com.docker.compose.project"}}|{{index .Config.Labels "com.docker.compose.service"}}'
  format+='|{{.State.Status}}|{{.State.ExitCode}}|{{.State.OOMKilled}}|{{if .State.Error}}error{{else}}ok{{end}}'
  if [[ " ${required[*]} " == *" $name "* ]]; then
    problems+=("$name not running")
    return
  fi
  if ! state=$(docker inspect --type container --format "$format" "$id"); then
    problems+=("could not inspect $name")
    return
  fi
  project=${state%%|*}
  if [[ $project =~ ^[a-z0-9][a-z0-9_-]*$ && $state == "$project|migrate|exited|0|false|ok" ]]; then
    if ! labels=$(docker ps --filter status=running --filter "label=com.docker.compose.project=$project" \
        --format '{{.Label "com.docker.compose.depends_on"}}'); then
      problems+=("could not check dependencies for $name")
      return
    fi
    while IFS= read -r line; do
      if [[ $line =~ (^|,)migrate:service_completed_successfully(:[^,]*)?(,|$) ]]; then
        return
      fi
    done <<< "$labels"
  fi
  problems+=("$name not running")
}

list_containers() {
  local snapshot
  local options=(--all --filter label=com.docker.compose.project --format '{{.ID}} {{.Names}} {{.Status}}')
  snapshot=$(docker ps "${options[@]}") || return 1
  if [[ $snapshot == *'(health: starting)'* ]]; then
    # Give all services one shared startup grace period after a restart.
    sleep 30 || return 1
    docker ps "${options[@]}"
  else
    printf '%s\n' "$snapshot"
  fi
}

if ! command -v docker >/dev/null 2>&1; then
  problems+=("Docker is not installed")
elif containers=$(list_containers); then
  listed=" "
  while read -r id name state; do
    [[ -n $id ]] || continue
    listed+="$name "
    echo "Container $name: $state"
    case "$state" in
      Up*unhealthy*) problems+=("$name unhealthy") ;;
      Up*'health: starting'*) problems+=("$name still starting") ;;
      Up*[Pp]aused*) problems+=("$name paused") ;;
      Up*) ;;
      Exited*) check_exited_container "$id" "$name" ;;
      *) problems+=("$name not running") ;;
    esac
  done <<< "$containers"
  for expected in "${required[@]}"; do
    if [[ $listed != *" $expected "* ]]; then problems+=("$expected is missing"); fi
  done
else
  problems+=("could not list containers, check the Docker daemon")
fi

check_backup() {
  local USER_HOME dir file newest='' modified now age
  if ! USER_HOME=$(getent passwd 1000 | cut -d: -f6) || [[ $USER_HOME != /* || $USER_HOME == / ]]; then
    problems+=("could not find the backup user's home")
    return
  fi
  dir="$USER_HOME/backups"
  if [[ -e "$dir/.homelab-backup-incomplete" || -L "$dir/.homelab-backup-incomplete" ]]; then
    problems+=("last backup incomplete or still running")
  fi
  # The last timestamp in C sort order wins. Accept the old minute timestamps
  # and the new second timestamps. Never fall back to an older, readable copy.
  for file in "$dir"/homelab-*.tar.gz; do
    if [[ ${file##*/} =~ ^homelab-[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{4}([0-9]{2})?\.tar\.gz$ ]]; then
      newest=$file
    fi
  done
  if [[ -z $newest ]]; then
    echo "Last backup: none"
    problems+=("no backup found")
  elif ! python3 -I "$(dirname -- "$0")/homelab-archive.py" check "$newest" "$USER_HOME"; then
    problems+=("last backup failed verification")
  elif ! modified=$(stat -c %Y -- "$newest") || ! now=$(date +%s) ||
       [[ ! $modified =~ ^[0-9]+$ || ! $now =~ ^[0-9]+$ ]]; then
    problems+=("could not check the backup age")
  elif (( modified > now )); then
    problems+=("last backup timestamp is in the future")
  else
    age=$(( (now - modified) / 3600 ))
    echo "Last backup: ${newest##*/}, $age h ago"
    if (( age >= BACKUP_MAX_AGE )); then problems+=("last backup is $age h old"); fi
  fi
}
check_backup

# Raspberry Pi only. 0x0 means no heat or power throttling since startup.
if command -v vcgencmd >/dev/null 2>&1; then
  if temp=$(vcgencmd measure_temp | tr -dc '0-9.') && [[ $temp =~ ^[0-9]+(\.[0-9]+)?$ ]]; then
    echo "Temperature: $temp °C"
    if (( ${temp%.*} >= TEMP_WARN )); then problems+=("hot: $temp °C"); fi
  else
    problems+=("could not check temperature")
  fi
  if throttled=$(vcgencmd get_throttled | cut -d= -f2); then
    echo "Throttled: $throttled"
    if [[ $throttled != 0x0 ]]; then problems+=("throttled $throttled: check power and cooling"); fi
  else
    problems+=("could not check power and cooling")
  fi
fi

# Ignore the saved host and query. Pass the private code on stdin, never in the
# process list, and require Kuma to acknowledge the push.
push_report() {
  local url code
  [[ -f $PUSH_FILE && -r $PUSH_FILE ]] || return 1
  url=$(head -n 1 "$PUSH_FILE") || return 1
  code=${url##*/api/push/}
  code=${code%%\?*}
  [[ $code =~ ^[a-zA-Z0-9_-]+$ ]] || return 1
  printf 'url = "http://127.0.0.1:3001/api/push/%s"\n' "$code" |
    curl -q --config - --noproxy '*' -fs -m 10 -G \
      --data-urlencode "status=$1" --data-urlencode "msg=$2" |
    python3 -I -c 'import json, sys; sys.exit(json.load(sys.stdin).get("ok") is not True)' 2>/dev/null
}

echo
status=up
msg="All OK"
if (( ${#problems[@]} )); then
  status=down
  msg=$(printf '%s; ' "${problems[@]}")
  msg=${msg%; }
fi
sent=false
if [[ -e $PUSH_FILE || -L $PUSH_FILE ]]; then
  if push_report "$status" "$msg"; then
    sent=true
  else
    if [[ $status == up ]]; then msg=''; else msg="$msg; "; fi
    msg+="could not send the report to Uptime Kuma"
    status=down
  fi
fi
echo "Result: $msg"
if [[ $sent == true ]]; then echo "Sent to Uptime Kuma: $status"; fi
[[ $status == up ]]
