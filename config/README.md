# Config files

Copies of the real settings files from the server, so you can see exactly what was changed. Nothing secret goes in here: no keys, passwords, tokens or addresses.

| File | Lives on the Pi at | Step |
|---|---|---|
| [10-hardening.conf](10-hardening.conf) | `/etc/ssh/sshd_config.d/10-hardening.conf` | [Step 4 · Lock down SSH](../docs/04-secure-ssh.md) |
| [20auto-upgrades](20auto-upgrades) | `/etc/apt/apt.conf.d/20auto-upgrades` | [Step 6 · Automatic security updates](../docs/06-automatic-updates.md) |
| `root-crontab` | root's schedule (`sudo crontab -l`) | [Step 10 · Health check and backups](../docs/10-health-and-backups.md), where you save it here from the Pi |
