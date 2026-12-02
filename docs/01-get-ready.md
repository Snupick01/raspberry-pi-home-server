# Step 1 · Get ready: hardware and your SSH key

**Time:** 30 minutes · **Where:** your PC

**Goal:** have the hardware ready and create the **SSH key** your PC will use to log into the Pi.

---

## 1. Check the hardware

- Raspberry Pi 5, with cooling if you have it
- The official **27 W USB-C** power supply (5 V, 5 A)
- A **microSD card**, 32 GB or more, and a card reader for your PC
- A **network cable** to your router (best), or your Wi-Fi name and password

> [!WARNING]
> Writing the system **erases the whole card**. If the Pi's card already holds a project you want to keep, use a different card.

The Pi 5 has Wi-Fi and Bluetooth built in, so you don't need a USB Wi-Fi stick.

## 2. Create your SSH key (on your PC)

An SSH key is a pair of files:

- the **private key** stays on your PC and is never shared;
- the **public key** goes onto the Pi.

When you log in, the Pi checks that your PC holds the private key that matches. Nobody can log in by guessing a password, because there isn't one to guess.

Open **PowerShell** (Start menu → type `PowerShell` → Enter). Normal PowerShell is enough; it doesn't need to be "as administrator". Then type:

```powershell
ssh-keygen -t ed25519 -C "my-pc"
```

It asks three questions. Answer them like this:

| It asks | You do |
|---|---|
| `Enter file in which to save the key` | Just press **Enter**. This saves the key in the normal place. |
| `Enter passphrase` | Type a **new passphrase** and press Enter. Nothing appears while you type, which is normal. |
| `Enter same passphrase again` | Type it again |

> [!CAUTION]
> The **first** question is about the file name, not the passphrase. If you type your passphrase there, see [Common problems → the key file has the passphrase as its name](common-problems.md#the-key-file-has-the-passphrase-as-its-name).

The passphrase protects the key if someone ever copies the file from your PC. Use one you don't use anywhere else. Step 3 shows how to make Windows remember it, so you don't have to type it every time.

## 3. Show the public key

```powershell
Get-Content $env:USERPROFILE\.ssh\id_ed25519.pub
```

**What you should see:** one long line that starts with `ssh-ed25519` and ends with `my-pc`. Leave this window open, because you'll copy this line in Step 2.

> [!NOTE]
> **On a Mac:** use Terminal, the same `ssh-keygen` command, and `cat ~/.ssh/id_ed25519.pub`.

> [!IMPORTANT]
> Only ever copy the file that ends in **`.pub`**. The other one (`id_ed25519`, without `.pub`) is your private key. Never send it to anyone or upload it anywhere.

## ✅ Check

- [ ] You have the power supply, the card and a way to connect to the network
- [ ] `Get-Content …\id_ed25519.pub` shows one line starting with `ssh-ed25519`

---

[← Overview](../README.md) · **Next: [Step 2 · Write the system to the card →](02-write-the-card.md)**
