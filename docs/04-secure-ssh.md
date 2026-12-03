# Step 4 · Lock down SSH

**Time:** 15 minutes · **Where:** the Pi, plus a test from your PC

**Goal:** make sure only your key can log in. Passwords are switched off for SSH and nobody can log in as `root`, the Pi's built-in administrator account. Imager already set up key login; this step writes it down explicitly and proves it works.

---

## 1. Write the settings file

**On the Pi**, paste this as **one line**. It creates the file with four lines in it:

```bash
printf '%s\n' '# Keys only: no passwords, no root login' 'PasswordAuthentication no' 'KbdInteractiveAuthentication no' 'PermitRootLogin no' | sudo tee /etc/ssh/sshd_config.d/10-hardening.conf
```

Check the file:

```bash
cat /etc/ssh/sshd_config.d/10-hardening.conf
```

**What you should see:** four separate lines:

```
# Keys only: no passwords, no root login
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin no
```

> [!TIP]
> **Why not edit the file in nano?** You can, but pasting several lines into nano can join them into one line. The Pi then treats the whole line as a comment, because it starts with `#`. The `printf` command above avoids that. Note that the folder is `sshd_config.d`, with an **underscore**.

## 2. Check and apply

```bash
sudo sshd -t && sudo systemctl reload ssh
```

**What you should see:** nothing. No output means the settings are valid and have been applied.

## 3. Test from your PC

> [!IMPORTANT]
> **Keep the window that's logged into the Pi open.** If something is wrong, you can still fix it from there.

Open a **new** PowerShell window **on your PC**:

1. Check that your key still works:

   ```powershell
   ssh alex@homelab.local
   ```

   It should log you in as before. Type `exit` to come back to the PC.

   If it asks `The authenticity of host … can't be established`, check the fingerprint first. See [Troubleshooting](troubleshooting.md#ssh-asks-about-the-authenticity-of-host-again).

2. Check that passwords are refused:

   ```powershell
   ssh -o PubkeyAuthentication=no alex@homelab.local
   ```

   **What you should see:** `Permission denied (publickey).` Without the key, there is no way in.

## 4. Confirm the settings the Pi is really using

**On the Pi:**

```bash
sudo sshd -T | grep -E "^(passwordauthentication|kbdinteractiveauthentication|permitrootlogin) "
```

**What you should see:**

```
permitrootlogin no
passwordauthentication no
kbdinteractiveauthentication no
```

The file is also saved in this repository: [config/10-hardening.conf](../config/10-hardening.conf).

<details>
<summary><b>If you ever lock yourself out</b></summary>

Connect a monitor (micro-HDMI) and a keyboard to the Pi and log in there with your username and password. These SSH settings don't affect logging in at the Pi itself. Then undo the change:

```bash
sudo rm /etc/ssh/sshd_config.d/10-hardening.conf
sudo systemctl reload ssh
```

</details>

## ✅ Check

- [ ] `ssh alex@homelab.local` still logs you in with your key
- [ ] `ssh -o PubkeyAuthentication=no …` says `Permission denied (publickey)`
- [ ] `sshd -T` shows `no` for all three settings

---

[← Step 3](03-first-login.md) · [Overview](../README.md) · **Next: [Step 5 · Firewall →](05-firewall.md)**
