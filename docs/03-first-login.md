# Step 3 · First login and updates

**Time:** 30 minutes · **Where:** your PC, then the Pi

**Goal:** log into the Pi from your PC, update it, install the tools used in this guide, and check that the Pi is healthy. At the end, shorten the login to `ssh homelab`.

---

## 1. Log in

**On your PC (PowerShell):**

```powershell
ssh alex@homelab.local
```

1. The first time, it asks `Are you sure you want to continue connecting (yes/no/[fingerprint])?`. Type `yes` and press Enter. Your PC remembers the Pi from now on.
2. It asks for the **passphrase of your key** (from Step 1).

**What you should see:** a welcome text from Debian, ending with

```
alex@homelab:~ $
```

You are now **on the Pi**. Everything you type goes to the Pi until you type `exit`.

> [!TIP]
> If it says `Could not resolve hostname`, wait two minutes and try again. If it still fails, open your router's page (often `192.168.1.1` or `192.168.0.1`), find **homelab** in the list of connected devices, and use its address instead: `ssh alex@192.168.1.50`.

If it says `Permission denied (publickey)`, see [Troubleshooting](troubleshooting.md#permission-denied-publickey-on-the-first-login).

## 2. Check the system

**On the Pi:**

```bash
cat /etc/os-release
```

**What you should see:** a line `PRETTY_NAME="Debian GNU/Linux 13 (trixie)"`.

## 3. Update everything

```bash
sudo apt update && sudo apt full-upgrade -y
```

- `sudo` runs a command as administrator. If it asks for a password, type **the password you set in Imager**, not your key passphrase. Nothing appears while you type.
- The first update takes 5–15 minutes.
- If a blue screen asks about a configuration file, press **Enter** to keep the default.

## 4. Install the tools used in this guide

```bash
sudo apt install -y git curl nano htop ufw fastfetch unattended-upgrades apt-listchanges
```

## 5. Restart

```bash
sudo reboot
```

The connection closes. Wait two minutes, then log in again with `ssh alex@homelab.local`.

## 6. Check that the Pi is healthy

```bash
vcgencmd measure_temp
vcgencmd get_throttled
fastfetch
```

**What you should see:**

| Command | Good result | What it means |
|---|---|---|
| `vcgencmd measure_temp` | under about 60 at rest, for example `temp=47.7'C` | Cooling is fine |
| `vcgencmd get_throttled` | `throttled=0x0` | The Pi has never been slowed down by heat or a weak power supply |
| `fastfetch` | `OS: Debian GNU/Linux 13 (trixie) aarch64`, `Host: Raspberry Pi 5` | A summary of the system |

## 7. Find your home network

You'll need this for the firewall in Step 5.

```bash
ip -br a
```

Look for the line that has an address: `eth0` is the cable, `wlan0` is Wi-Fi. **What you should see** (your numbers will differ):

```
lo               UNKNOWN        127.0.0.1/8 ::1/128
eth0             UP             192.168.1.50/24 fe80::…/64
wlan0            DOWN
```

An address like `192.168.1.50/24` means your home network is `192.168.1.0/24`: the same numbers, with the last one replaced by `0`.

> [!NOTE]
> If you plugged in a cable but only `wlan0` has an address, the Pi is on Wi-Fi. That works, but a cable is more reliable for a server.

## 8. Make logging in quicker

Typing the passphrase every time gets old. Windows can remember your key for you, and a short name saves typing the address.

**On your PC.** Type `exit` first if you are still on the Pi.

1. Turn on Windows' key manager. This needs PowerShell **as administrator** (right-click PowerShell → *Run as administrator*):

   ```powershell
   Get-Service ssh-agent | Set-Service -StartupType Automatic
   Start-Service ssh-agent
   ```

2. Give it your key. You type the passphrase one last time:

   ```powershell
   ssh-add $env:USERPROFILE\.ssh\id_ed25519
   ```

   **What you should see:** `Identity added`.

3. Give the Pi a short name. This is one line; replace `alex` with your username:

   ```powershell
   Add-Content -Path $env:USERPROFILE\.ssh\config -Value "Host homelab`n    HostName homelab.local`n    User alex"
   ```

From now on, you log in with:

```powershell
ssh homelab
```

> [!WARNING]
> With the key manager on, anyone who can use your Windows account can also log into the Pi. Keep a password or PIN on your Windows login.

## ✅ Check

- [ ] `cat /etc/os-release` shows Debian 13 (trixie)
- [ ] `vcgencmd get_throttled` shows `throttled=0x0`
- [ ] You know your home network, e.g. `192.168.1.0/24`
- [ ] `ssh homelab` logs you in without a passphrase

---

[← Step 2](02-write-the-card.md) · [Overview](../README.md) · **Next: [Step 4 · Lock down SSH →](04-secure-ssh.md)**
