# Step 2 · Write the system to the card

**Time:** 30 minutes · **Where:** your PC

**Goal:** put **Raspberry Pi OS Lite (64-bit)** on the microSD card, already set up with your user, your network and your SSH key. The Pi will be ready to log into the first time it starts.

> [!NOTE]
> **Why Raspberry Pi OS Lite and not plain Debian?** Raspberry Pi OS *is* Debian 13 underneath, plus the Pi 5's own kernel and drivers, which plain Debian doesn't fully support yet. "Lite" means no desktop. A server doesn't need one, and less software means fewer things to attack.

---

## 1. Install Raspberry Pi Imager

Download it from [raspberrypi.com/software](https://www.raspberrypi.com/software/), install it and open it. These steps were written with **Imager v2.0.3**.

## 2. Choose the device, the system and the card

1. **Device:** Raspberry Pi 5
2. **Operating system:** *Raspberry Pi OS (other)* → **Raspberry Pi OS Lite (64-bit)**
3. **Storage:** your microSD card

> [!WARNING]
> Check the size shown under **Storage**. It must be your card, not a USB stick or another drive. Everything on it will be erased.

## 3. Customise the settings

Imager then goes through the **Customisation** pages. Fill them in like this:

| Page | What to enter |
|---|---|
| **Hostname** | `homelab` (the Pi's name on your network) |
| **Localisation** | Your time zone (for example *Europe/Prague*) and keyboard layout |
| **User** | A username in **lowercase**, e.g. `alex`, and a strong password. You'll need this password later for admin commands, so save it in a password manager. |
| **Wi-Fi** | Optional if you use a cable, but a good backup. Leave **Hidden SSID** unticked unless your router hides its network name. If there's a country field, choose yours. |
| **Remote access** | Turn on **Enable SSH** → choose **Use public key authentication** → paste the `ssh-ed25519 …` line from Step 1 (or click **Browse** and pick `id_ed25519.pub`) |
| **Raspberry Pi Connect** | Leave it off |

> [!IMPORTANT]
> **On the Remote access page, check that it says "1 SSH key configured"** before you click Next. Click **SHOW** and check that the line ends with `my-pc`, the name you gave the key in Step 1.
>
> ![Imager's SSH page showing "1 SSH key configured"](../screenshots/imager-ssh-key.png)

## 4. Write the card

Click through to **Writing** and confirm that the card will be erased. Imager writes the card and then checks it, which takes a few minutes.

> [!CAUTION]
> While Imager is writing, **Windows may offer to format the card**, or say it *can't* format it. Click **Cancel**, **Close** or **OK**, never **Format disk**. Windows can't read the Linux part of the card, and formatting would wipe it.
>
> ![Windows saying it can't format the card](../screenshots/windows-format-warning.png)

Wait until Imager says it is **done**.

## 5. Start the Pi

1. Put the card into the slot on the **underside** of the Pi, with the metal contacts facing the board.
2. Plug in the **network cable** if you use one.
3. Plug in the **power last**. A red light comes on and a green one flickers.
4. **Wait a full 5 minutes.** On its first start the Pi creates your user, installs your key and may restart by itself. Don't unplug it.

## ✅ Check

- [ ] Imager showed **1 SSH key configured** and finished writing
- [ ] The Pi has been on for 5 minutes

---

[← Step 1](01-get-ready.md) · [Overview](../README.md) · **Next: [Step 3 · First login and updates →](03-first-login.md)**
