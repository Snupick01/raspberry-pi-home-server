# Step 9 · Keep your setup on GitHub

**Time:** 20 minutes · **Where:** the Pi and the GitHub website

**Goal:** get this guide's files onto the Pi with **Git**, so the Pi can download updates with one command and, from Step 10 on, save its own changes back to GitHub.

---

## What Git and GitHub are

**Git** keeps the history of a folder: every saved change, who made it and when. **GitHub** keeps a copy of that folder online. The Pi gets its own copy, and the two stay in step:

| Command | Direction | What it does |
|---|---|---|
| `git clone` | GitHub → Pi | Downloads the whole folder the first time |
| `git pull` | GitHub → Pi | Downloads new changes |
| `git push` | Pi → GitHub | Uploads changes made on the Pi |

## 1. Your own copy on GitHub

You need a repository of your own that the Pi can save to. The easiest way is to **fork** this one: click **Fork** at the top right of this repository's page, then **Create fork**. It is copied to your account as `<your-username>/raspberry-pi-home-server`.

## 2. A key for this repository only

The Pi needs a key to log in to GitHub. It gets its **own** key, which GitHub only accepts for this one repository: a **deploy key**. Your PC's key stays on your PC, and if the Pi were ever stolen, the thief could reach this repository and nothing else.

**On the Pi:**

```bash
ssh-keygen -t ed25519 -C "homelab deploy key" -f ~/.ssh/github_homelab -N ""
cat ~/.ssh/github_homelab.pub
```

**What you should see:** one line that starts with `ssh-ed25519` and ends with `homelab deploy key`. Copy it. It's the public half, so it's safe to paste into GitHub.

> [!NOTE]
> `-N ""` means the key has no passphrase, so scripts on the Pi can use it without you typing anything. That's why it's limited to one repository.

## 3. Add the key on GitHub

On **your** repository's page: **Settings** → **Deploy keys** → **Add deploy key**

| Field | What to enter |
|---|---|
| **Title** | `homelab pi` |
| **Key** | the line you copied |
| **Allow write access** | ✅ tick it, so the Pi can upload changes |

Click **Add key**.

## 4. Tell the Pi to use it

**On the Pi** (one line, as in Step 4):

```bash
printf '%s\n' 'Host github.com' '    IdentityFile ~/.ssh/github_homelab' '    IdentitiesOnly yes' >> ~/.ssh/config && chmod 600 ~/.ssh/config
```

Test it:

```bash
ssh -T git@github.com
```

The first time, it asks about GitHub's identity:

```
The authenticity of host 'github.com (140.82.…)' can't be established.
ED25519 key fingerprint is SHA256:+DiY3wvvV6TuJJhbpZisF/zLDA0zPMSvHdkr4UvCOqU.
```

Type `yes` only if the fingerprint is exactly the one above. GitHub publishes it on its [SSH key fingerprints page](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/githubs-ssh-key-fingerprints). **What you should see** next:

```
Hi <your-username>/raspberry-pi-home-server! You've successfully authenticated, but GitHub does not provide shell access.
```

The repository's name after `Hi` shows that the key works for that repository only.

## 5. Your name on the changes you save

**On the Pi**, with your own name and GitHub address:

```bash
git config --global user.name "Your Name"
git config --global user.email "12345678+your-username@users.noreply.github.com"
```

> [!TIP]
> Use GitHub's private **noreply** address, not your real email, because every change you save shows it publicly. Find yours on GitHub: your picture (top right) → **Settings** → **Emails** → under *Keep my email addresses private*.

## 6. Download the repository to the Pi

**On the Pi**, with your username:

```bash
git clone git@github.com:<your-username>/raspberry-pi-home-server.git ~/raspberry-pi-home-server
cd ~/raspberry-pi-home-server && ls
```

**What you should see:**

```
Cloning into '/home/alex/raspberry-pi-home-server'...
…
Resolving deltas: 100% (…), done.
config  docs  LICENSE  README.md  screenshots  scripts  uptime-kuma
```

The prompt now ends in `~/raspberry-pi-home-server $`, the folder you're in.

## 7. Get updates

Whenever the repository changes on GitHub, for example after you edit a file on the website, bring the changes to the Pi:

```bash
cd ~/raspberry-pi-home-server && git pull
```

**What you should see:** `Already up to date.` if nothing changed, or a list of the changed files:

```
Updating 246eed2..a129c81
Fast-forward
 README.md                 | 14 +++++---------
 docs/01-get-ready.md      |  2 +-
 …
```

Saving changes **from** the Pi (`git add`, `git commit`, `git push`) comes in Step 10, with the first file the Pi creates.

## ✅ Check

- [ ] `ssh -T git@github.com` says `Hi <your-username>/raspberry-pi-home-server!`
- [ ] `ls ~/raspberry-pi-home-server` shows `config`, `docs`, `README.md` and the rest
- [ ] `git pull` in that folder says `Already up to date.`

---

[← Step 8](08-docker-monitoring.md) · [Overview](../README.md) · **Next: [Step 10 · Health check and backups →](10-health-and-backups.md)**
