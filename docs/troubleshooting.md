# Troubleshooting

Common errors you may meet in this guide, and how to fix them. If yours isn't here, the error message's **last line** usually says what went wrong.

**Jump to:**
[SSH key](#creating-the-ssh-key) · [Writing the card](#writing-the-card) · [Logging in](#logging-in) · [Tailscale and the dashboard](#tailscale-and-the-dashboard) · [Backups](#backups) · [Typing commands](#typing-commands)

---

## Creating the SSH key

### The key file has the passphrase as its name

`ssh-keygen` asks for the **file name first** and the passphrase second. If you type your passphrase at `Enter file in which to save the key`, it creates two files named after your passphrase.

**Fix (on your PC):** list them, then delete both. Replace `YOURPHRASE` with what you typed.

```powershell
Get-ChildItem 'YOURPHRASE*'
Remove-Item -LiteralPath 'YOURPHRASE', 'YOURPHRASE.pub'
```

Then run `ssh-keygen` again: press **Enter** at the file question and set a **new** passphrase. The old one has been on your screen, so don't use it.

### `Saving key "…" failed: No such file or directory`

You pasted a command while `ssh-keygen` was still waiting for an answer, so it took the command as a file name. Run `ssh-keygen` again and answer its three questions before you type anything else.

## Writing the card

### Windows wants to format the card

While Imager writes the card, or right after, Windows may say *"You need to format the disk"*, *"You do not have sufficient rights to perform this operation"* or *"Windows can't format G"*.

**Fix:** click **Cancel**, **Close** or **OK** (never **Format disk**), and let Imager finish. Windows can't read the Linux part of the card, so it offers to format it. Formatting would erase what Imager just wrote.

## Logging in

### `Permission denied (publickey)` on the first login

If it fails **without asking for your passphrase**, the Pi didn't accept the key your PC offered.

1. **Check which key your PC offers (on your PC):**

   ```powershell
   ssh -v alex@homelab.local 2>&1 | Select-String "attempt|Offering|identity|Authentications"
   ```

   `Offering public key: …id_ed25519` means your PC is sending the key, so the problem is on the Pi's side.
2. **Check that it's the key you gave Imager:**

   ```powershell
   ssh-keygen -lf $env:USERPROFILE\.ssh\id_ed25519.pub
   ```

   On Imager's Remote access page, click **SHOW** and compare the end of the line.
3. **Check the username:** it must be exactly what you typed in Imager, in lowercase.
4. **Wait longer:** on the first start, the Pi installs your key a few minutes after SSH is already answering.

**What usually fixes it:** writing the card again in Imager with the same settings, checking that the SSH page said **1 SSH key configured**, and waiting a full 5 minutes before logging in.

### `WARNING: REMOTE HOST IDENTIFICATION HAS CHANGED!` after rewriting the card

A freshly written card gives the Pi a new identity, and your PC still remembers the old one. **On your PC**, forget the old one:

```powershell
ssh-keygen -R homelab.local
```

Then log in again and type `yes` to the new fingerprint.

### SSH asks about the authenticity of host again

```
The authenticity of host 'homelab.local (192.168.1.50)' can't be established.
ED25519 key fingerprint is SHA256:…
```

Before you type `yes`, make sure it's really your Pi. **On the Pi** (in a window that is already logged in), run:

```bash
ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

If the `SHA256:…` matches what your PC shows, type `yes`. If it doesn't match, type `no` and find out what is answering at that address.

### `Could not resolve hostname homelab-remote`

The short name isn't in your SSH settings yet, so ssh tried to look it up as a real address. On your PC, check with `Get-Content $env:USERPROFILE\.ssh\config`. If the `Host homelab-remote` block is missing, add it as in [Step 7](07-tailscale.md#6-a-name-for-logging-in-remotely). Make sure you run that line in PowerShell on the PC, not on the Pi.

### `Could not resolve hostname homelab.local`

The Pi isn't on the network yet (for example, it is still restarting), or your network doesn't pass on `.local` names. Wait two minutes and try again. Otherwise, use the Pi's address from your router's device list: `ssh alex@192.168.1.50`.

## Tailscale and the dashboard

### `Serve is not enabled on your tailnet`

Expected the first time you run `tailscale serve`. Open the link it prints, keep **HTTPS certificates** ticked, **untick Tailscale Funnel** (Funnel would make the dashboard public), click **Enable HTTPS**, and run the command again.

### Uptime Kuma's **Auto Get** finds no Chat ID

The bot can only see your chat after you've written to it. Open your bot in Telegram, press **Start** or send `hi`, then click **Auto Get** again. As a fallback, **@userinfobot** in Telegram tells you your ID; paste that number.

### The dashboard address doesn't open ("This site can't be reached")

`https://homelab.<your-tailnet>.ts.net/` only works when **both** the device you're browsing on and the Pi are connected to Tailscale. The small code under the browser's message tells you where to look:

| Code | What it means | Check |
|---|---|---|
| `DNS_PROBE_FINISHED_NXDOMAIN` | This device isn't on Tailscale | 1 |
| `ERR_CONNECTION_TIMED_OUT` | The Pi is off, or its Tailscale isn't connected | 2 |
| `ERR_CONNECTION_REFUSED` | The Pi is reachable, but the dashboard isn't being served | 3 |

Start with your own device. Most of the time the problem is there, not on the Pi.

**1. Your PC.** Click the Tailscale icon next to the clock: it should say **Connected**. Then, in PowerShell:

```powershell
tailscale status
```

If it prints this, the Windows app got stuck while starting, for example after the PC woke from sleep or after a Windows update:

```
# Health check:
#     - Tailscale is starting. Please wait.

unexpected state: NoState
```

Restart it in an **Admin** PowerShell (right-click **Start** → **Terminal (Admin)**):

```powershell
Restart-Service Tailscale
```

Wait 10 seconds and run `tailscale status` again. You should see your PC and `homelab`. If it still says it's starting, restart the PC. If it asks you to log in, click the Tailscale icon → **Log in** and use the same account as before.

> If PowerShell says `'tailscale' is not recognized`, run `& "C:\Program Files\Tailscale\tailscale.exe" status` instead. On a phone, open the Tailscale app and switch it on.

**2. The Pi.** If `homelab` shows as `offline` in the list, check its power and network cable. At home you can still log in without Tailscale, with `ssh homelab`. Then, **on the Pi**:

```bash
tailscale status
```

If it says Tailscale is starting or stopped, restart it:

```bash
sudo systemctl restart tailscaled
sleep 10; tailscale status
```

If it prints a login link instead, run `sudo tailscale up`, open the link and sign in with the same account.

**3. The dashboard.** **On the Pi**:

```bash
tailscale serve status
cd ~/uptime-kuma && sudo docker compose ps
```

**What you should see:** `https://homelab.<your-tailnet>.ts.net/` with `proxy http://127.0.0.1:3001` under it, and `uptime-kuma` with `Up … (healthy)`. If `tailscale serve status` shows nothing, run `sudo tailscale serve --bg 3001` again ([Step 8](08-docker-monitoring.md)). If the container isn't running, start it with `sudo docker compose up -d`.

## Backups

### Uptime Kuma shows its first-time setup page, and the monitors are gone

Leave the setup page alone. Check that you have the Step 8 container, enough free space for a second copy, and a backup from this Pi. If you have an older version of the scripts, [install all four files](10-health-and-backups.md#1-install-the-scripts) first. Avoid making a new backup of an empty dashboard.

```bash
sudo docker inspect --format '{{.State.Status}}' uptime-kuma
df -h ~/uptime-kuma
ls -l ~/backups
```

If the container is missing, check the [Step 8 setup](08-docker-monitoring.md) before going further. If this happened immediately after a restore, use the exact rollback command printed by that restore to return to the previous copy.

Otherwise, choose an archive from before the problem started. Replace the filename below with your own.

```bash
sudo homelab-restore ~/backups/homelab-2026-12-03-042603.tar.gz
```

The script verifies the archive, prepares the new data in a separate folder and keeps the existing data for rollback. It leaves a previously stopped container stopped. If needed, start it with `sudo docker start uptime-kuma`. Save the rollback command, refresh the dashboard and check your monitors and their history. The [restore exercise](10-health-and-backups.md#3-test-a-restore) shows what to expect.

### The latest backup failed verification

The health check and restore use the newest timestamp in the filename, including older backups with four time digits. They stop on a bad archive so you can choose an earlier one yourself. To check a specific file without changing the dashboard, replace the example filename and run

```bash
python3 -I /usr/local/sbin/homelab-archive.py check ~/backups/homelab-2026-12-03-042603.tar.gz "$HOME"
```

A successful check finishes silently. If the last backup was incomplete, inspect `/var/log/homelab-backup.log` and check free space. Make sure Uptime Kuma is running and shows your expected data before retrying `sudo homelab-backup`. Do not delete the previous archives to clear the warning.

## Typing commands

### `-bash: syntax error near unexpected token '('`

A line from a **"What you should see"** box was pasted as a command. Those boxes show what the Pi prints, not what to type. Nothing has changed; carry on with the next command.

### `grep : The term 'grep' is not recognized` / `-bash: Get-Service: command not found`

The command was typed on the wrong machine. Linux commands only work on the Pi, and PowerShell commands only on the PC. Check the start of the line:

| You see | You are on |
|---|---|
| `PS C:\…>` | your Windows PC |
| `alex@homelab:~ $` | the Pi |

Use `ssh homelab` (or `ssh alex@homelab.local`) to go to the Pi, and `exit` to come back.

### The screen fills with `y` and won't stop

You typed `yes` on the Pi instead of answering a question on the PC. `yes` is a real Linux command: it prints `y` forever. Press **Ctrl+C**. If the window doesn't react, close it. Nothing on the Pi has changed.

### The output ends with `(END)` and the prompt doesn't come back

Some commands, such as `systemctl` and `journalctl`, show long output in a viewer called `less`. Press **`q`** to leave it. Arrow keys and Space scroll, and `/word` searches.

### nano joins pasted lines into one line

Pasting several lines into `nano` can join them into one long line. Either paste one line at a time, or write the file with a single `printf … | sudo tee …` command, as in [Step 4](04-secure-ssh.md).

### `Error writing …: No such file or directory` in nano

There is a typo in the folder name. For example, `sshd+config.d` should be `sshd_config.d`, with an underscore (Shift and the minus key). Leave nano without saving (**Ctrl+X**, then **N**) and open the right path.

---

[← Overview](../README.md)
