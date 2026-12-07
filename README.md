# Raspberry Pi 5 home server

A beginner's step-by-step guide to a small, secure home server on a Raspberry Pi 5 running Debian 13. You don't need a monitor or keyboard: everything is done from a Windows PC.

![Raspberry Pi 5](https://img.shields.io/badge/Raspberry%20Pi-5-C51A4A?logo=raspberrypi&logoColor=white)
![Debian 13](https://img.shields.io/badge/Debian-13%20trixie-A81D33?logo=debian&logoColor=white)
![Made on Windows](https://img.shields.io/badge/guide%20for-Windows%20PC-0078D4)
![Status](https://img.shields.io/badge/status-all%2010%20steps%20tested-brightgreen)
[![Check scripts](https://github.com/Snupick01/raspberry-pi-home-server/actions/workflows/check-scripts.yml/badge.svg)](https://github.com/Snupick01/raspberry-pi-home-server/actions/workflows/check-scripts.yml)
![License: MIT](https://img.shields.io/badge/license-MIT-green)

Each step says whether a command runs on your PC or on the Pi, and shows the output you should get, so you can tell whether it worked.

---

## Why run a home server?

- Get a Telegram message when your home internet or router goes down. This guide sets that up.
- Run your own bots, scripts and scheduled jobs around the clock, without leaving your PC switched on.
- Host apps for your household with Docker, the same way as the dashboard in Step 8: for example an ad blocker for every device (Pi-hole), a password manager (Vaultwarden) or smart-home control (Home Assistant).
- Reach your home network from anywhere through Tailscale.
- Learn Linux, networking and Docker on a real machine. If you break something, write the card again and start over.

## What you'll build

- Raspberry Pi OS Lite (64-bit), Debian 13 "trixie" without a desktop, set up from the PC
- SSH that accepts keys only, with password and root login switched off
- A firewall that blocks everything coming in except SSH from your home network
- Automatic security updates
- Remote access from anywhere through Tailscale, without opening ports on your router
- Docker running Uptime Kuma, a monitoring dashboard that sends alerts to Telegram
- A nightly backup and a daily health check, with Telegram alerts and a tested restore

```mermaid
flowchart LR
    PC([Your PC or phone]) -- "SSH, keys only" --> TS{{Tailscale<br/>private network}}
    TS --> S
    subgraph S [Raspberry Pi 5 · Debian 13]
      FW[ufw firewall] --> SSH[OpenSSH]
      D[Docker] --> UK[Uptime Kuma<br/>dashboard]
      CRON[cron] --> B[nightly backup]
      CRON --> H[daily health check]
      H -- report --> UK
      UU[automatic security updates]
    end
    UK -- alerts --> TG([Telegram])
```

![The finished monitoring dashboard: router, internet and GitHub profile all up](screenshots/uptime-kuma-dashboard.png)

## The steps

| # | Step | Time |
|:-:|---|:-:|
| 1 | [Get ready: hardware and your SSH key](docs/01-get-ready.md) | 30 min |
| 2 | [Write the system to the card](docs/02-write-the-card.md) | 30 min |
| 3 | [First login and updates](docs/03-first-login.md) | 30 min |
| 4 | [Lock down SSH](docs/04-secure-ssh.md) | 15 min |
| 5 | [Firewall](docs/05-firewall.md) | 15 min |
| 6 | [Automatic security updates](docs/06-automatic-updates.md) | 10 min |
| 7 | [Remote access with Tailscale](docs/07-tailscale.md) | 20 min |
| 8 | [Docker and a monitoring dashboard](docs/08-docker-monitoring.md) | 1 h |
| 9 | [Keep your setup on GitHub](docs/09-github.md) | 20 min |
| 10 | [Health check and backups](docs/10-health-and-backups.md) | 1 h |

Do the steps in order. You can also stop early:

| Stop after | You have |
|:-:|---|
| Step 6 | A locked-down server that keeps itself updated, reachable from your home network |
| Step 7 | The same, reachable from anywhere |
| Step 8 | A monitoring dashboard with Telegram alerts |
| Step 10 | Nightly backups and a daily health check |

Stuck? See [Troubleshooting](docs/troubleshooting.md) for common errors and their fixes. If yours isn't there, [open an issue](../../issues) with the command you ran and the message you got.

## What you need

| | |
|---|---|
| **Board** | Raspberry Pi 5 (any RAM size; tested with 8 GB) |
| **Power** | The official 27 W USB-C power supply. A phone charger is often too weak. |
| **Storage** | A microSD card, 32 GB or more (tested with 64 GB), and a card reader for your PC |
| **Network** | A network cable to your router is best. Wi-Fi also works. |
| **Cooling** | Recommended, because the server runs all the time (Active Cooler or a case with a fan) |
| **PC** | Windows 10 or 11. The PC commands are for PowerShell; Step 1 has a short note for Mac users. |

## Before you start: how to read this guide

> [!IMPORTANT]
> **Check where you are before you type.** Some commands run on your **PC** and some on the **Pi**. The start of the line tells you which:
>
> | You see | You are on | Type commands marked |
> |---|---|---|
> | `PS C:\Users\you>` | your Windows PC (PowerShell) | **On your PC** |
> | `alex@homelab:~ $` | the Raspberry Pi | **On the Pi** |

- In this guide the user on the Pi is called `alex` and the Pi is called `homelab`. Use your own username wherever you see `alex`.
- Copy each command exactly, one box at a time, and compare the result with "What you should see".
- The part after the colon is the folder you're in: `alex@homelab:~/uptime-kuma $` is the `uptime-kuma` folder, and `~` is your home folder.
- In the terminal, Ctrl+C stops a command, the up arrow brings back the last one, and Tab completes names.

## About this guide

Written by [Sergey Budnik](https://github.com/Snupick01), with an AI assistant's help in drafting the pages. Every step was carried out and checked on a Raspberry Pi 5 before it was written up. The repository contains no keys, passwords, tokens or addresses.

## License

[MIT](LICENSE)
