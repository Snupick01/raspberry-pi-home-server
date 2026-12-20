#!/usr/bin/env bash
# Only in the disposable Debian image in tests/Dockerfile. No Docker socket or network.
set -euo pipefail
[[ -f /.dockerenv && $0 == /drill.sh && ! -S /var/run/docker.sock ]] || exit 1
cd /home/alex/uptime-kuma
printf 'services: {}\n' > compose.yaml
printf '{"type":"sqlite"}\n' > data/db-config.json
python3 - <<'PY'
import sqlite3
with sqlite3.connect("data/kuma.db") as db:
    db.execute("CREATE TABLE monitor (name TEXT)")
    db.execute("INSERT INTO monitor VALUES ('router')")
PY

# Substitute only the services unavailable in a container. Use the actual installed
# scripts with Debian's tar, gzip, SQLite, flock and atomic directory exchange.
echo running > /run/kuma
printf '#!/bin/sh\necho Status: active\n' > /usr/local/bin/ufw
printf '#!/bin/sh\nexit 0\n' > /usr/local/bin/systemctl
cat > /usr/local/bin/docker <<'SH'
#!/bin/bash
set -eu
case "$1" in
    inspect)
        case "$5" in
            *Mounts*) printf '%064d %s bind:/home/alex/uptime-kuma/data\n' 1 "$(cat /run/kuma)" ;;
            *Labels*) echo 'example|migrate|exited|0|false|ok' ;;
            *Health*) [[ $(cat /run/kuma) == running ]] && echo healthy ;;
            *) cat /run/kuma ;;
        esac ;;
    stop) echo exited > /run/kuma ;;
    start) echo running > /run/kuma ;;
    ps)
        [[ $(cat /run/kuma) == running ]]
        if [[ $* == *com.docker.compose.depends_on* ]]; then
            echo 'db:service_healthy:false,migrate:service_completed_successfully:false'
            exit 0
        fi
        echo '123456789012 uptime-kuma Up 2 minutes (healthy)'
        echo '234567890123 example-migrate-1 Exited (0) 2 minutes ago' ;;
    *) exit 1 ;;
esac
SH
chmod 755 /usr/local/bin/{ufw,systemctl,docker}

echo before > data/version
homelab-backup
archives=(../backups/homelab-*.tar.gz)
[[ ${#archives[@]} == 1 && -s ${archives[0]} ]]
[[ $(stat -c '%u:%a' "${archives[0]}") == 1000:600 ]]
homelab-health
echo after > data/version
homelab-restore
saved=(restore.??????????)
[[ $(cat data/version) == before && $(cat "${saved[0]}/data/version") == after ]]
homelab-restore --rollback "${saved[0]}"
[[ $(cat data/version) == after && $(cat "${saved[0]}/data/version") == before ]]

# A newer broken archive must neither conceal a bad backup nor change live data.
head -c 100 "${archives[0]}" > ../backups/homelab-2099-12-31-235959.tar.gz
if homelab-health || homelab-restore; then exit 1; fi
[[ $(cat data/version) == after && $(cat /run/kuma) == running ]]
homelab-restore "${archives[0]}"
[[ $(cat data/version) == before && $(cat /run/kuma) == running ]]
