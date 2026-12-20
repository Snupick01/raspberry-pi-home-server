#!/usr/bin/env bash
# Restore only the Uptime Kuma bind mount. Keep the previous directory for rollback.
set -euo pipefail
PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
export LC_ALL=C
umask 077

fail() { echo "$*" >&2; exit 1; }
usage() { fail "Usage: sudo homelab-restore [ARCHIVE] or sudo homelab-restore --rollback restore.XXXXXXXXXX"; }
[[ $EUID == 0 ]] || fail "Run with sudo."
exec 9>>/run/lock/homelab-backup.lock
flock -n 9 || fail "A backup or restore is already running."

USER_HOME=$(getent passwd 1000 | cut -d: -f6) || fail "Could not find the Step 8 user."
app="$USER_HOME/uptime-kuma"
[[ $USER_HOME == /* && $USER_HOME != / && -d $app ]] ||
    fail "Check the home directory and the uptime-kuma folder from Step 8."
# The user owns the parent. Pin both directories so a rename or symlink
# substitution cannot redirect a privileged write to a different directory.
exec 8<"$app"
root=/proc/self/fd/8
live="$root/data"
[[ $(readlink "$root") == "$app" ]] || fail "Unexpected Uptime Kuma directory."
features=$(mv --help)
[[ $features == *--exchange* && $features == *--no-copy* ]] ||
    fail "This restore needs GNU mv with --exchange and --no-copy."

# Refuse links, including a dangling link where the data directory should be.
identity() {
    [[ -d $1 && ! -L $1 ]] && stat -c '%d:%i' -- "$1"
}
original=
if [[ -e $live || -L $live ]]; then
    original=$(identity "$live") || fail "Expected a real data directory."
fi

# Check the actual bind mount. Do not execute a Compose file from a backup as root.
format='{{.Id}} {{.State.Status}} {{range .Mounts}}{{if eq .Destination "/app/data"}}{{.Type}}:{{.Source}}{{end}}{{end}}'
info=$(docker inspect --type container --format "$format" uptime-kuma)
read -r id initial mount <<< "$info"
[[ $id =~ ^[0-9a-f]{64}$ && $mount == "bind:$app/data" ]] || fail "Unexpected Uptime Kuma mount."
case $initial in
    running|exited|created) ;;
    *) fail "Uptime Kuma is not in a stable state." ;;
esac

archive=
if [[ ${1-} == --rollback ]]; then
    [[ $# == 2 && $2 =~ ^restore\.[a-zA-Z0-9]{10}$ ]] || usage
    saved=$2
else
    (( $# <= 1 )) || usage
    if (( $# == 1 )); then
        archive=$1
        [[ -n $archive && $archive != -* ]] || usage
    else
        # Match the health check. Never fall back if the newest archive is bad.
        for file in "$USER_HOME"/backups/homelab-*.tar.gz; do
            if [[ ${file##*/} =~ ^homelab-[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{4}([0-9]{2})?\.tar\.gz$ ]]; then
                archive=$file
            fi
        done
    fi
    [[ -f $archive && ! -L $archive ]] || fail "No regular backup archive found."
    folder=$(mktemp -d -- "$root/restore.XXXXXXXXXX")
    saved=${folder##*/}
fi

[[ -d $root/$saved && ! -L $root/$saved ]] || fail "Not a saved restore folder."
exec 7<"$root/$saved"
stage=/proc/self/fd/7
[[ $(readlink "$stage") == "$app/$saved" && $(stat -Lc '%u:%a' -- "$stage") == "$EUID:700" ]] ||
    fail "Unsafe restore folder."
if [[ -n $archive ]]; then
    printf 'Checking %q\n' "$archive"
    mkdir -- "$stage/ready"
    if ! python3 -I "$(dirname -- "$0")/homelab-archive.py" stage "$archive" "$USER_HOME" "$stage/ready"; then
        rmdir -- "$stage/ready" 2>/dev/null || true
        if [[ $stage -ef $root/$saved ]]; then rmdir -- "$root/$saved" 2>/dev/null || true; fi
        fail "Backup validation failed. Uptime Kuma was left alone."
    fi
    mv --no-copy -nT -- "$stage/ready/data" "$stage/data"
    [[ ! -e $stage/ready/data ]] || fail "Cannot prepare restored data."
else
    [[ -d $stage/ready && ! -L $stage/ready ]] || fail "Not a saved restore folder."
fi

candidate=$(identity "$stage/data") || fail "Missing staged data directory."
[[ -s $stage/data/kuma.db && -f $stage/data/kuma.db && ! -L $stage/data/kuma.db ]] ||
    fail "Missing Uptime Kuma database."
[[ -z $original || ${candidate%%:*} == "${original%%:*}" ]] ||
    fail "The data and restore folders must be on the same filesystem."

state() { docker inspect --type container --format '{{.State.Status}}' "$id"; }
stopped() { local s; s=$(state) && [[ $s == exited || $s == created ]]; }
start() {
    local i health
    docker start "$id" >/dev/null || return 1
    for ((i = 0; i < 90; i++)); do
        health=$(docker inspect --type container --format \
            '{{if and .State.Running .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' "$id") || return 1
        case $health in
            healthy|running) return 0 ;;
            starting) sleep 1 ;;
            *) return 1 ;;
        esac
    done
    return 1
}

# Detect an interrupted exchange by inode, even if a signal arrived during mv.
recover() {
    trap - EXIT
    trap '' HUP INT TERM
    if [[ $(identity "$live") == "$candidate" ]]; then
        [[ -n $original ]] || fail "Restored data kept in place. There was no prior folder to put back."
        if ! stopped; then
            docker stop "$id" >/dev/null || fail "Could not stop Kuma. Previous data kept in $app/$saved/data."
        fi
        if ! stopped || [[ $(identity "$stage/data") != "$original" ]] ||
            ! mv --exchange --no-copy -T -- "$live" "$stage/data"; then
            fail "Could not roll back. Check $app/$saved/data and $app/data."
        fi
        echo "Put the previous data back. The other copy is in $app/$saved/data." >&2
    fi
    if [[ $initial == running ]] && stopped; then
        start || fail "Could not restart Uptime Kuma. Check Docker before retrying."
    fi
    exit 1
}

echo "Restore folder: $app/$saved"
[[ $(readlink "$stage") == "$app/$saved" ]] || fail "Restore folder moved."
[[ $(state) == "$initial" ]] || fail "Container state changed during restore preparation."
trap recover EXIT
trap 'exit 1' HUP INT TERM
if [[ $initial == running ]]; then docker stop "$id" >/dev/null; fi
stopped || fail "Could not confirm Uptime Kuma stopped."
[[ $(identity "$stage/data") == "$candidate" ]] || fail "Staged data changed."
if [[ -n $original ]]; then
    [[ $(identity "$live") == "$original" ]] || fail "Current data changed."
    mv --exchange --no-copy -T -- "$live" "$stage/data"
else
    mv --no-copy -nT -- "$stage/data" "$live"
fi
[[ $(identity "$live") == "$candidate" ]] || fail "Data was not installed."
if [[ $initial == running ]]; then start || fail "Restored Uptime Kuma did not start."; fi
trap - EXIT HUP INT TERM
echo "Restored Uptime Kuma data."
if [[ $initial != running ]]; then echo "Uptime Kuma was stopped and remains stopped."; fi
if [[ -n $original ]]; then
    echo "Previous data kept in $app/$saved/data"
    if [[ -s $stage/data/kuma.db ]]; then
        echo "To swap back: sudo homelab-restore --rollback $saved"
    fi
fi
