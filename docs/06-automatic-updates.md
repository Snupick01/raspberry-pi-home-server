# Step 6 · Automatic security updates

**Time:** 10 minutes · **Where:** the Pi

**Goal:** the Pi installs Debian's security updates by itself every day, and you know the one thing to do by hand each month.

---

## Why

Most break-ins use security holes that already have a fix. A server that updates itself closes them within a day, even when you forget it exists. The tool is **unattended-upgrades**, which you installed in [Step 3](03-first-login.md).

## 1. Switch it on

**On the Pi:**

```bash
sudo dpkg-reconfigure -plow unattended-upgrades
```

A blue screen asks whether to download and install stable updates automatically. Choose **Yes** and press Enter.

## 2. Check the setting

```bash
cat /etc/apt/apt.conf.d/20auto-upgrades
```

**What you should see:** both lines ending in `"1";`

```
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
```

The first line refreshes the list of available updates every day. The second installs the security ones every day.

## 3. Test run

This shows what it *would* install, without installing anything:

```bash
sudo unattended-upgrade --dry-run --debug 2>&1 | tail -n 15
```

**What you should see:** on a freshly updated Pi, the last line is

```
upgrade result: True No packages found that can be upgraded unattended and no pending auto-removals
```

You installed everything in Step 3, so there's nothing to do yet.

> [!NOTE]
> The long `Applying pin -32768 …` lines are normal. They show it **skipping** everything except Debian's security updates. It installs only those by itself, which is the safe choice.

## 4. See when it runs

```bash
systemctl list-timers 'apt-daily*'
```

**What you should see:** two timers with their next run times.

```
NEXT                        LEFT     …  UNIT                     ACTIVATES
Thu 2026-12-03 04:27:34 CET 4h 40min …  apt-daily.timer          apt-daily.service
Thu 2026-12-03 06:57:07 CET 7h       …  apt-daily-upgrade.timer  apt-daily-upgrade.service
```

- `apt-daily` downloads the list of updates.
- `apt-daily-upgrade` installs them.

Both run every day at a slightly random time, so millions of computers don't all hit the servers at once.

> [!TIP]
> If the list opens in a viewer and the bottom line says `(END)`, press **`q`** to get back to the prompt.

## 5. The monthly update (by hand)

> [!IMPORTANT]
> Automatic updates cover **Debian's security updates**. The Pi's **own kernel and firmware** come from the Raspberry Pi repository, so update everything by hand once a month and restart. Put a monthly reminder in your calendar now:
>
> ```bash
> sudo apt update && sudo apt full-upgrade -y && sudo reboot
> ```

The restart closes your connection (`client_loop: send disconnect: Connection reset`). Wait two minutes before logging in again. If you try too early, you'll get `Could not resolve hostname`, because the Pi hasn't announced its name on the network yet.

## ✅ Check

- [ ] `20auto-upgrades` shows both lines ending in `"1";`
- [ ] The dry run ends with `upgrade result: True`
- [ ] `list-timers` shows `apt-daily` and `apt-daily-upgrade`
- [ ] A monthly reminder for the full update is in your calendar

---

[← Step 5](05-firewall.md) · [Overview](../README.md) · **Next: [Step 7 · Remote access with Tailscale →](07-tailscale.md)**
