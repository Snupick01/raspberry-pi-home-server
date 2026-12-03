# Step 8 · Docker and a monitoring dashboard

**Time:** 1 hour · **Where:** the Pi, your browser and Telegram

**Goal:** run **Uptime Kuma**, a dashboard that checks every minute whether your router, the internet and a website are up, and sends you a **Telegram message** when something goes down.

---

## What Docker is

Docker runs programs in **containers**. A container is a sealed box with the program and everything it needs, kept separate from the rest of the system. Installing, updating or removing a program is one command, and it can't make a mess of the Pi. Most companies run their software this way.

## 1. Install Docker

**On the Pi**, paste these **one at a time**. They install Docker from Docker's official source, which is the version Docker recommends.

```bash
sudo apt install -y ca-certificates curl
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/debian/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/debian $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | sudo tee /etc/apt/sources.list.d/docker.list
sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
```

| Line | What it does |
|---|---|
| 1–2 | Get the tools for secure downloads, and make a folder for trusted signing keys |
| 3–4 | Download Docker's signing key, which proves the packages really come from Docker, and make it readable |
| 5 | Add Docker's software source. It fills in your Pi's type (`arm64`) and Debian version (`trixie`) by itself |
| 6–7 | Refresh the package list and install Docker |

**Test it:**

```bash
sudo docker run hello-world
```

**What you should see:** a few download lines, then

```
Hello from Docker!
This message shows that your installation appears to be working correctly.
```

…and further down, `(arm64v8)`: Docker picked the version for the Pi's chip by itself.

> [!NOTE]
> This guide keeps typing `sudo docker` on purpose. The common shortcut, adding your user to the `docker` group, quietly gives that user full admin rights over the Pi.

## 2. Describe the dashboard in a compose file

A **compose file** says which program to run and how. Make a folder and write the file (one line, as in Step 4):

```bash
mkdir -p ~/uptime-kuma && cd ~/uptime-kuma
printf '%s\n' 'services:' '  uptime-kuma:' '    image: louislam/uptime-kuma:2' '    container_name: uptime-kuma' '    restart: unless-stopped' '    ports:' '      - "127.0.0.1:3001:3001"' '    volumes:' '      - ./data:/app/data' > compose.yaml
cat compose.yaml
```

**What you should see:**

```yaml
services:
  uptime-kuma:
    image: louislam/uptime-kuma:2
    container_name: uptime-kuma
    restart: unless-stopped
    ports:
      - "127.0.0.1:3001:3001"
    volumes:
      - ./data:/app/data
```

It says:
- run Uptime Kuma, version 2;
- start it again after a crash or a restart;
- make it reachable on door 3001, **only from the Pi itself**;
- keep its data in the `data` folder.

A copy is in this repository: [uptime-kuma/compose.yaml](../uptime-kuma/compose.yaml).

> [!IMPORTANT]
> **Why `127.0.0.1`?** Docker opens its ports *around* the ufw firewall from [Step 5](05-firewall.md). Written as just `"3001:3001"`, the dashboard would be open to every device on your home network, whatever ufw says. With `127.0.0.1` it only answers on the Pi itself, and you reach it safely through Tailscale in section 4.

## 3. Start it

```bash
sudo docker compose up -d
sudo docker compose ps
```

The first start downloads the program, which takes a few minutes. **What you should see** after about a minute:

```
NAME          IMAGE                    …   STATUS                    PORTS
uptime-kuma   louislam/uptime-kuma:2   …   Up 12 seconds (healthy)   127.0.0.1:3001->3001/tcp
```

`127.0.0.1:3001->3001/tcp` confirms it's reachable only from the Pi. Check that it answers:

```bash
curl -sI http://127.0.0.1:3001 | head -n 1
```

**What you should see:** `HTTP/1.1 302 Found`. It's answering and pointing you to its setup page.

## 4. Open it from your PC through Tailscale

```bash
sudo tailscale serve --bg 3001
```

The first time, it says:

```
Serve is not enabled on your tailnet.
To enable, visit:
         https://login.tailscale.com/f/serve?node=…
```

Ctrl+click the link and look at the two boxes:

| Box | Choice |
|---|---|
| **HTTPS certificates** | ✅ Keep it ticked. It's required, and gives the dashboard a proper `https://` address. |
| **Tailscale Funnel** | ❌ **Untick it.** Funnel would put the dashboard on the public internet. |

Click **Enable HTTPS**, then run `sudo tailscale serve --bg 3001` again. **What you should see:**

```
Available within your tailnet:

https://homelab.<your-tailnet>.ts.net/
|-- proxy http://127.0.0.1:3001

Serve started and running in the background.
```

Open that address in your browser on the PC, with Tailscale switched on. If it asks which database to use, choose **SQLite**. Then create the **admin account** with a strong password, and save it in your password manager.

> [!NOTE]
> With HTTPS on, the device's `…ts.net` name is written to a public certificate log. That's normal for any HTTPS site, and nobody outside your Tailscale account can reach it. Still, keep the address out of GitHub and screenshots.

## 5. Add the monitors

Click **+ Add New Monitor**. You only need 3–4 fields; leave the rest as they are, then press **Save** at the bottom.

| Monitor Type | Friendly Name | URL / Hostname | Retries |
|---|---|---|---|
| **Ping** | Router | your router's address (see below) | `2` |
| **Ping** | Internet | `1.1.1.1` | `2` |
| **HTTP(s)** | GitHub profile | `https://github.com/<your-username>` | `2` |

To find your router's address, run this **on the Pi**:

```bash
ip route | grep default
```

```
default via 192.168.1.1 dev eth0 proto dhcp src 192.168.1.50 metric 100
```

The address after **`via`** is the router.

**Retries `2`** means it only alerts after three failed checks in a row, so a one-second hiccup doesn't wake you up.

**What you should see** after a few minutes: three green monitors.

![Uptime Kuma dashboard with three green monitors](../screenshots/uptime-kuma-dashboard.png)

## 6. Telegram alerts

1. **In Telegram:**
   - Open **@BotFather**, send `/newbot`, give it a name and a username ending in `bot`.
   - Copy the **token** it gives you.
2. Open **your new bot** and press **Start**. It can only send you messages after you've written to it.
3. **In Uptime Kuma:** avatar (top right) → **Settings** → **Notifications** → **Setup Notification**.
   - **Notification Type:** Telegram
   - **Bot Token:** paste it
   - **Chat ID:** click **Auto Get**. If nothing appears, send the bot another message and try again. As a fallback, **@userinfobot** in Telegram tells you your Id.
   - Tick **Default enabled** and **Apply on all existing monitors**
   - **Test**: a message arrives in Telegram. Then **Save**.

> [!CAUTION]
> **The bot token is a password.** Anyone who has it can send messages as your bot. It stays inside Uptime Kuma: never in GitHub, a screenshot or a chat.

## 7. Test a real alert

1. **+ Add New Monitor** → **HTTP(s)**, name `Test alert`, URL `https://example.invalid`, Retries `0` → **Save**.
2. That address can't exist, so within a minute the monitor turns red and Telegram sends a **Down** message.
3. Open the `Test alert` monitor and press **Delete**.

## ✅ Check

- [ ] `sudo docker compose ps` shows `(healthy)` and `127.0.0.1:3001`
- [ ] The dashboard opens at your `https://homelab.….ts.net/` address
- [ ] Router, Internet and GitHub profile are green
- [ ] The test alert arrived in Telegram, and the test monitor is deleted

---

[← Step 7](07-tailscale.md) · [Overview](../README.md) · **Next: [Step 9 · Keep your setup on GitHub →](09-github.md)**
