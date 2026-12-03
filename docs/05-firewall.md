# Step 5 · Firewall

**Time:** 15 minutes · **Where:** the Pi

**Goal:** block every connection coming into the Pi, except SSH from your own home network.

---

## What a firewall does

A firewall checks every connection that tries to come **in** and lets it through only if it matches one of your rules. Everything else is dropped.

Each service on the Pi listens on a numbered **port**; SSH uses port 22. Your router already keeps the internet out, so the Pi's firewall is for everything else: other devices on your Wi-Fi, such as phones, TVs and guests' laptops, and any service you install later and forget about. The plan is to block everything coming in, then allow SSH from your home network only.

The tool is **ufw** ("Uncomplicated Firewall"), an easy front end to the firewall built into Linux. You installed it in [Step 3](03-first-login.md).

## 1. Check your network first

You found your home network in [Step 3](03-first-login.md#7-find-your-home-network), for example `192.168.1.0/24`. Now make sure the PC you're logged in from is inside it.

**On the Pi:**

```bash
echo $SSH_CLIENT
```

**What you should see:** your PC's address first, e.g. `192.168.1.23 51234 22`. It must start with the same three numbers as your home network (`192.168.1.` in this example). If it starts with `fe80:` instead, your PC came in over IPv6 inside your home network. That's fine: the second SSH rule below covers it.

> [!CAUTION]
> If it doesn't match, **stop here**. The rule below would lock your PC out.

## 2. Write the rules and switch it on

Run these one at a time, in this order. Replace `192.168.1.0/24` with **your** home network. The SSH rules have to be in place before `enable`, or switching the firewall on would cut you off.

```bash
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow from 192.168.1.0/24 to any port 22 proto tcp comment 'SSH from home network'
sudo ufw allow from fe80::/10 to any port 22 proto tcp comment 'SSH from home network (IPv6)'
sudo ufw enable
```

| Command | In plain words |
|---|---|
| `default deny incoming` | Block everything coming in. Nobody may start a connection *to* the Pi. |
| `default allow outgoing` | The Pi may still go out, for updates or GitHub. Replies to its own requests come back in automatically. |
| `allow from 192.168.1.0/24 … port 22` | One exception: SSH, but only from devices on your home network. `/24` means every address that starts with the same three numbers. |
| `allow from fe80::/10 … port 22` | The same exception for IPv6 addresses that only exist inside your home network. Windows sometimes reaches `homelab.local` this way, and this rule stops that from locking you out. |
| `enable` | Switch the firewall on, now and after every restart. |

`enable` warns `Command may disrupt existing ssh connections. Proceed with operation (y|n)?`. Type `y`.

**What you should see:**

```
Default incoming policy changed to 'deny'
(be sure to update your rules accordingly)
Default outgoing policy changed to 'allow'
(be sure to update your rules accordingly)
Rules updated
Rules updated (v6)
Command may disrupt existing ssh connections. Proceed with operation (y|n)? y
Firewall is active and enabled on system startup
```

## 3. Check the rules

```bash
sudo ufw status verbose
```

**What you should see:**

```
Status: active
Logging: on (low)
Default: deny (incoming), allow (outgoing), disabled (routed)
New profiles: skip

To                         Action      From
--                         ------      ----
22/tcp                     ALLOW IN    192.168.1.0/24             # SSH from home network
22/tcp                     ALLOW IN    fe80::/10                  # SSH from home network (IPv6)
```

- `Logging: on (low)` means blocked attempts are written to the system log.
- `disabled (routed)` means the Pi doesn't pass traffic on to other devices.

## 4. Test from your PC

**Keep the Pi window open.** In a **new** PowerShell window:

```powershell
ssh homelab
```

It should log you in as before.

<details>
<summary><b>If you're locked out</b></summary>

Connect a monitor (micro-HDMI) and a keyboard to the Pi, log in there, and switch the firewall off:

```bash
sudo ufw disable
```

Then check your home network with `ip -br a` and start this step again.

</details>

## ✅ Check

- [ ] `sudo ufw status verbose` shows `Status: active` and your two SSH rules
- [ ] `ssh homelab` from a new window still works

---

[← Step 4](04-secure-ssh.md) · [Overview](../README.md) · **Next: [Step 6 · Automatic security updates →](06-automatic-updates.md)**
