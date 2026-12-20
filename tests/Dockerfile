FROM debian:trixie-slim
RUN apt-get update && apt-get install -y --no-install-recommends \
      python3 procps util-linux && mkdir -p /run/lock /home/alex/uptime-kuma/data \
    && echo 'alex:x:1000:1000::/home/alex:/bin/bash' >> /etc/passwd
COPY scripts/ /src/
RUN install -m 644 /src/homelab-archive.py /usr/local/sbin/ \
    && install -m 755 /src/backup.sh /usr/local/sbin/homelab-backup \
    && install -m 755 /src/health-check.sh /usr/local/sbin/homelab-health \
    && install -m 755 /src/restore.sh /usr/local/sbin/homelab-restore
COPY tests/recovery-drill.sh /drill.sh
CMD ["bash", "/drill.sh"]
