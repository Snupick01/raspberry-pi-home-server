#!/usr/bin/env bash
# Root's nightly backup. Only a verified archive may become a restore candidate.
set -euo pipefail
PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
umask 077

die() { printf 'Backup failed: %s\n' "$*" >&2; exit 1; }

# Shared with restore. A competing job must not alter the active job's marker.
exec 9>>/run/lock/homelab-backup.lock
flock -n 9 || die "another backup or restore is running"

KEEP_DAYS=7
HELPER=$(cd -- "$(dirname -- "$0")" && pwd -P)/homelab-archive.py
account=$(getent passwd 1000) || die "cannot find the Pi user"
IFS=: read -r _ _ uid gid _ USER_HOME _ <<< "$account"
[[ $uid == 1000 && $gid =~ ^[0-9]+$ && $USER_HOME == /* && $USER_HOME != / ]] ||
  die "invalid Pi user or home directory"

DEST="$USER_HOME/backups"
if [[ ! -e $DEST ]]; then mkdir -m 700 -- "$DEST"; fi
# Pin the working directory. Never chmod, chown or prune through a symlink.
cd -P -- "$DEST"
[[ $PWD == "$DEST" ]] || die "unsafe backup directory"
chmod 700 .
chown "$uid:$gid" .

MARKER=.homelab-backup-incomplete
# The Pi user owns the parent directory. Pin the private staging directory so
# renaming or substituting a link there cannot redirect root's writes or chown.
stage_name=$(mktemp -d .homelab-backup.XXXXXXXXXX)
exec 8<"$stage_name"
stage=/proc/self/fd/8
[[ $(readlink "$stage") == "$DEST/$stage_name" && -O $stage ]] ||
  die "unsafe staging directory"
temp_file="$stage/archive.tar.gz"
restart=no
container_id=

state() {
  docker inspect --type container --format '{{.State.Status}}' "$container_id"
}

resume_kuma() {
  if [[ $restart == no ]]; then return 0; fi
  # A signal or a nonzero exit during 'stop' does not tell us whether it stopped.
  if [[ $restart == check ]]; then
    case "$(state)" in
      running) restart=no; return 0 ;;
      exited) ;;
      *) echo "Recovery failed: cannot confirm Uptime Kuma's state" >&2; return 1 ;;
    esac
  fi
  restart=check
  if ! docker start "$container_id" >/dev/null || [[ $(state) != running ]]; then
    restart=no  # report the failed attempt instead of repeating it at exit
    echo "Recovery failed: Uptime Kuma did not restart, check Docker immediately" >&2
    return 1
  fi
  restart=no
}

finish() {
  local result=$?
  trap - EXIT
  trap '' HUP INT TERM
  resume_kuma || result=1
  rm -f -- "$stage/incomplete" "$temp_file" || result=1
  if [[ ! $stage -ef $stage_name ]] || ! rmdir -- "$stage_name"; then
    echo "Cleanup failed: check the private backup folder $stage_name" >&2
    result=1
  fi
  if (( result == 0 )); then rm -- "$MARKER" || result=1; fi
  exit "$result"
}
trap finish EXIT
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 143' TERM

# Replace any stale marker without following a link in the user's directory.
: > "$stage/incomplete"
mv -fT -- "$stage/incomplete" "$MARKER"
KUMA="$USER_HOME/uptime-kuma"
[[ -d $KUMA && ! -L $KUMA && -d $KUMA/data && ! -L $KUMA/data ]] ||
  die "missing or unsafe Uptime Kuma directory"
for required in "$KUMA/compose.yaml" "$KUMA/data/kuma.db" "$KUMA/data/db-config.json"; do
  [[ -f $required && -s $required && ! -L $required ]] || die "missing or unsafe $required"
done
[[ -f $HELPER ]] || die "missing archive checker"

# Keep old restore copies outside the backup. System settings are optional.
paths=("${KUMA#/}/compose.yaml" "${KUMA#/}/data")
for path in etc/ssh/sshd_config.d etc/ufw etc/apt/apt.conf.d/20auto-upgrades \
            etc/homelab var/spool/cron/crontabs; do
  if [[ -e /$path ]]; then paths+=("$path"); fi
done

# Use the exact container ID throughout, without executing the user's Compose file.
format='{{.Id}} {{.State.Status}} {{range .Mounts}}{{if eq .Destination "/app/data"}}{{.Type}}:{{.Source}}{{end}}{{end}}'
info=$(docker inspect --type container --format "$format" uptime-kuma)
read -r container_id status mount <<< "$info"
[[ $container_id =~ ^[0-9a-f]{64}$ && $mount == "bind:$KUMA/data" ]] ||
  die "unexpected Uptime Kuma container or mount"
case "$status" in
  running)
    restart=check
    docker stop "$container_id" >/dev/null
    [[ $(state) == exited ]] || die "Uptime Kuma did not stop cleanly"
    restart=yes
    ;;
  exited|created) ;;  # already stopped, leave it that way
  *) die "cannot safely back up Uptime Kuma in its current state" ;;
esac

tar --hard-dereference -czf "$temp_file" -C / -- "${paths[@]}"
# Minimize downtime. A failed recovery leaves the marker and the last good backup.
resume_kuma
python3 -I "$HELPER" check "$temp_file" "$USER_HOME"
chmod 600 -- "$temp_file"
chown "$uid:$gid" -- "$temp_file"

# A hard link publishes the complete file atomically and never replaces an existing
# name. On same-second collisions wait for a fresh timestamp, even if the clock stalls.
for attempt in 1 2 3; do
  file="homelab-$(date +%F-%H%M%S).tar.gz"
  if [[ ! -e $file && ! -L $file ]]; then break; fi
  if (( attempt == 3 )); then die "backup name already exists"; fi
  sleep 1
done
ln -T -- "$temp_file" "$file"

# After a long gap, every previous copy might be older than KEEP_DAYS.
# Keep one independently verified predecessor, or defer pruning altogether.
pattern='homelab-[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{4}([0-9]{2})?\.tar\.gz'
expired=(. -maxdepth 1 -regextype posix-extended -type f -regex "./$pattern"
         ! -samefile "$file" -mtime +"$KEEP_DAYS")
old=$(find "${expired[@]}" -print -quit)
if [[ -n $old ]]; then
  candidates=(homelab-*.tar.gz)
  for ((i=${#candidates[@]}-1; i>=0; i--)); do
    prior=${candidates[i]}
    [[ $prior =~ ^$pattern$ && -f $prior && ! -L $prior && ! $prior -ef $file ]] || continue
    if python3 -I "$HELPER" check "$prior" "$USER_HOME"; then
      find "${expired[@]}" ! -samefile "$prior" -delete
      break
    fi
  done
fi
echo "$(date '+%F %T') backup written: $DEST/$file ($(du -h "$file" | cut -f1))"
