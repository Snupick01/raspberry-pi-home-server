# Step 7 · Remote access with Tailscale

**Time:** 20 minutes · **Where:** your PC, the Pi and the Tailscale website

**Goal:** reach the Pi from anywhere (a café, work, your phone) **without opening any port on your router**.

---

## How it works

**Tailscale** builds a private network between your own devices, wherever they are. Each device gets a private address that starts with `100.` and can talk to your other devices as if they were at home. Nobody outside your account can see them. It's built on WireGuard, a standard VPN, and it's free for personal use.

```mermaid
flowchart LR
    PC([Your PC, anywhere]) -- "encrypted" --> T{{Your Tailscale network}}
    Phone([Your phone]) --> T
    T --> Pi[Raspberry Pi<br/>at home]
```

## 1. Create a Tailscale account

Go to [tailscale.com](https://tailscale.com) → *Get started* and sign in with GitHub, Google or Microsoft.

## 2. Install Tailscale on your PC

Download **Tailscale for Windows** from [tailscale.com/download](https://tailscale.com/download), install it, and sign in with the **same account**. A Tailscale icon appears next to the clock.

## 3. Install Tailscale on the Pi

**On the Pi:**

```bash
curl -fsSL https://tailscale.com/install.sh | sh
```

This downloads Tailscale's official install script, adds their software source and installs it.

**What you should see** at the end:

```
Installation complete! Log in to start using Tailscale by running:

sudo tailscale up
```

Then connect the Pi to your account:

```bash
sudo tailscale up
```

It prints a login link (`https://login.tailscale.com/a/…`).
1. **Ctrl+click** it, or copy it into your browser.
2. Sign in and click **Connect**.

The Pi's window then says `Success.`

Check that both devices are on your private network:

```bash
tailscale status
```

**What you should see:** `homelab` and your PC, each with a `100.x.y.z` address.

> [!CAUTION]
> Keep your Tailscale addresses, your tailnet name (Tailscale's name for your private network; it ends in `.ts.net`) and the login link out of GitHub, screenshots and chats. The same goes for every password, token and private URL later in this guide.

## 4. Turn off key expiry for the Pi

By default, Tailscale makes each device log in again after about six months. A server should stay connected, so:

[login.tailscale.com/admin/machines](https://login.tailscale.com/admin/machines) → the **⋯** next to `homelab` → **Disable key expiry**

**What you should see:** an **Expiry disabled** label under `homelab`.

![Tailscale's Machines page: homelab shows "Expiry disabled", the PC doesn't](../screenshots/tailscale-key-expiry.png)

> [!TIP]
> Do this for the Pi only. On your PC, leave key expiry on: if the PC is ever lost or stolen, its access runs out by itself.

## 5. Let your Tailscale devices through the firewall

**On the Pi:**

```bash
sudo ufw allow in on tailscale0 comment 'Tailscale (my own devices)'
sudo ufw status verbose
```

**What you should see:** your two home-network SSH rules from [Step 5](05-firewall.md), plus:

```
Anywhere on tailscale0     ALLOW IN    Anywhere                   # Tailscale (my own devices)
Anywhere (v6) on tailscale0 ALLOW IN    Anywhere (v6)              # Tailscale (my own devices)
```

`tailscale0` is Tailscale's network connection on the Pi. Only devices signed into **your** Tailscale account can come in through it.

## 6. A name for logging in remotely

`ssh homelab` (from [Step 3](03-first-login.md#8-make-logging-in-quicker)) uses your home network. Add a second name that goes through Tailscale.

**On your PC (PowerShell).** Type `exit` first if you're still on the Pi. This is one line; replace `alex` with your username:

```powershell
Add-Content -Path $env:USERPROFILE\.ssh\config -Value "`nHost homelab-remote`n    HostName homelab`n    User alex"
```

Check that the file now has **two** blocks:

```powershell
Get-Content $env:USERPROFILE\.ssh\config
```

```
Host homelab
    HostName homelab.local
    User alex

Host homelab-remote
    HostName homelab
    User alex
```

## 7. Test it

**On your PC:**

```powershell
ssh homelab-remote
```

The first time, it asks about the host:

```
The authenticity of host 'homelab (100.x.y.z)' can't be established.
ED25519 key fingerprint is SHA256:…
This host key is known by the following other names/addresses:
    C:\Users\you/.ssh/known_hosts:1: homelab.local
```

It's the same Pi (ssh recognises its key from `homelab.local`), reached through Tailscale. Type `yes`.

**The real test:** connect your PC to your **phone's hotspot**, so you're outside your home network, and run `ssh homelab-remote` again. If it logs you in, you can reach the Pi from anywhere.

<details>
<summary><b>Other ways to reach the Pi remotely (not tested in this guide)</b></summary>

| Option | Good for | Watch out |
|---|---|---|
| **Raspberry Pi Connect** (Raspberry Pi's own service) | The easiest: a terminal for the Pi in your web browser | Terminal only; it can't open the dashboard from Step 8 |
| **Chrome Remote Desktop or Windows Remote Desktop to your home PC**, then `ssh homelab` from there | If you already use remote desktop | Your PC must stay switched on |
| **A desktop on the Pi** for remote desktop | Not recommended | Lite has no desktop. Adding one costs memory and adds software to keep updated. |
| **Opening port 22 on your router** | Not recommended | Puts your SSH on the internet, where bots try to log in all day |

</details>

## ✅ Check

- [ ] `tailscale status` shows `homelab` and your PC
- [ ] Key expiry is disabled for `homelab`
- [ ] `sudo ufw status verbose` shows the `tailscale0` rules
- [ ] `ssh homelab-remote` works, including from your phone's hotspot

---

[← Step 6](06-automatic-updates.md) · [Overview](../README.md) · **Next: [Step 8 · Docker and a monitoring dashboard →](08-docker-monitoring.md)**
