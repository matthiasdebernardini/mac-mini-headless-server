# Setting Up a Mac mini as a Headless Home Server with Rex and Tailscale

A guide to running a Mac mini (or any Apple silicon Mac) 24/7 without a monitor or keyboard, for remote development and autonomous AI coding agents.

You'll end up with:

- A Mac that **boots straight back to a working, reachable state** after a reboot or power cut.
- **[Rex](https://www.superlogical.com/rex/docs/what-is-rex)** for daily work. Your terminals run on a Rex server on the Mac, so sessions and agents keep running when your laptop disconnects, and they **come back after a reboot**.
- **Tailscale as the way in from anywhere, and as the login for Rex.** Nothing forwarded on your router, and no keys to hand out.
- **Screen Sharing** for the rare times you need the GUI (the graphical desktop).
- **bash and [mise](https://mise.jdx.dev)** underneath: every tool is installed at a pinned version and listed in one TOML file, and agents get the same `PATH` you do.

> **Placeholders used in this guide**
> - `<user>`: your macOS short username (run `whoami`)
> - `<server>`: the Tailscale name you choose for the Mac itself (for example `mini`)
> - `<server>-rex`: the Tailscale name of the Rex server on that Mac (for example `mini-rex`)
> - `<tailnet>`: your tailnet's DNS name, the part before `.ts.net` (for example `tail1234`)
> - "your laptop": the Mac you'll connect *from*
>
> Replace each placeholder, angle brackets included, before you run a command.

---

## Contents

0. [Before you start](#0-before-you-start)
1. [Shell and tools](#1-shell-and-tools)
2. [Audit the Mac](#2-audit-the-mac)
3. [Power settings](#3-power-settings)
4. [FileVault and automatic login](#4-filevault-and-automatic-login)
5. [Automatic updates](#5-automatic-updates)
6. [Tailscale on the Mac](#6-tailscale-on-the-mac)
7. [Rex on the Mac](#7-rex-on-the-mac)
8. [Connect from your laptop and phone](#8-connect-from-your-laptop-and-phone)
9. [Screen Sharing](#9-screen-sharing)
10. [Privacy & Security permissions](#10-privacy--security-permissions)
11. [Agents and session restore](#11-agents-and-session-restore)
12. [Git authentication](#12-git-authentication)
13. [More from Tailscale](#13-more-from-tailscale)
14. [Reboot test](#14-reboot-test)
15. [Daily use](#15-daily-use)
16. [Troubleshooting](#16-troubleshooting)
17. [Maintenance](#17-maintenance)
18. [Security model and trade-offs](#18-security-model-and-trade-offs)

---

## 0. Before you start

### How the pieces fit

The Mac ends up as **two separate devices on your tailnet**:

| Tailnet device | Runs in | Used for |
|---|---|---|
| `<server>` | The Tailscale app | Screen Sharing, Tailscale Serve, Taildrop |
| `<server>-rex` | The Rex server (Tailscale is built into Rex) | Your terminals and agents |

They sign in separately and fail separately. If the Tailscale app breaks, Rex still gets you in to fix it. If Rex breaks, Screen Sharing still gets you in to fix it. That is the reason this guide sets up both.

Rex checks **who you are on the tailnet** before it lets you in: by default only the Tailscale account that signed the Rex server in can connect. That replaces SSH keys.

### You need

- The Mac, running **macOS 15 or later** (Rex needs it), with a monitor, keyboard and mouse attached **for the duration of setup**. Don't unplug them until the reboot test in step 14 passes.
- An administrator account on the Mac, and its password.
- **A second Mac** to connect from, also on macOS 15 or later. The reboot test and the Screen Sharing rescue hatch need one. An iPhone or iPad (iOS 26 or later) works as an extra way in to Rex, not as the only one. The Rex app for Windows is in alpha and there is no Linux app yet, so if your laptop runs Linux, use the [SSH + tmux guide this one is based on](https://github.com/sskarz/mac-mini-headless-server).
- A [Tailscale](https://tailscale.com) account where you are an admin. On a free personal tailnet you are. On someone else's tailnet, you need their admin for the key-expiry, DNS and access-rule steps.
- Ideally a wired Ethernet connection for the Mac.

### The choices this guide makes

These are written down in [`server.toml`](../server.toml), and the audit in step 2 checks the Mac against that file. If you want a different choice, change it there.

| Choice | This guide | Why |
|---|---|---|
| FileVault (the login password guarding the disk) | Off | With it on, a rebooted Mac waits at an unlock screen before macOS, Tailscale and Rex start. See [step 4](#4-filevault-and-automatic-login). |
| Automatic login | On | The Tailscale app and Rex both start when a user logs in, not before. |
| Automatic updates | macOS updates off, background security updates on | A macOS update restarts the Mac. The security ones don't. See [step 5](#5-automatic-updates). |
| Who can reach Rex | Only your Tailscale account | A connection to Rex can run anything as you. |
| Remote Login (SSH) | Off | Rex and Screen Sharing already give you two independent ways in. |

Two more things are assumed throughout and are not settings in that file: **bash** is the login shell, and **mise** installs every command-line tool at a pinned version ([step 1](#1-shell-and-tools)).

> **Sharing your tailnet with other people?** By default everyone on a tailnet can reach every device on it. Do the access rules in [step 13](#13-more-from-tailscale) before you turn on Screen Sharing in step 9.

**Golden rule:** keep a second way in before changing anything that could lock you out. During setup that is the attached monitor and keyboard. Once they are unplugged: before you touch Rex's Tailscale settings, have Screen Sharing working, and before you touch the Tailscale app, have Rex working.

---

## 1. Shell and tools

Do this at the Mac, in the Terminal app.

### Make bash the login shell

```bash
chsh -s /bin/bash
```

It asks for your password. Close the Terminal window and open a new one, then check:

```bash
dscl . -read "/Users/$(whoami)" UserShell     # UserShell: /bin/bash
```

macOS ships bash 3.2, and everything in this guide works with it. Don't install a newer bash with mise: mise's own docs warn against managing shells that way.

### Install the Xcode Command Line Tools

They provide `git` and the compilers.

```bash
xcode-select -p || xcode-select --install
```

`--install` opens a dialog on the screen. Wait for it to finish.

### Install mise

[mise](https://mise.jdx.dev) installs developer tools at exact versions and records them in a TOML file.

```bash
curl -fsSL https://mise.run | sh
```

It puts one program at `~/.local/bin/mise`.

### Write the two startup files

Run this **once**, on a Mac that has neither file yet:

```bash
echo 'source "$HOME/.bashrc"' >> ~/.bash_profile

cat >> ~/.bashrc <<'EOF'
export BASH_SILENCE_DEPRECATION_WARNING=1    # stops macOS's "the default shell is now zsh" notice
export PATH="$HOME/.local/bin:$PATH"
eval "$(mise activate bash)"
EOF
```

Why two files: every Rex tab is a login shell, and Rex starts programs for scripts and agents through a login shell too. Of your own files, a login bash reads only `~/.bash_profile`. That file hands over to `~/.bashrc`, which is where installers add their lines. The result is one `PATH` for you, for `rex run`, and for an agent that Rex restarts after a reboot.

> **If the Mac already has startup files**, add those lines by hand instead, each one once:
> - Keep the three `~/.bashrc` lines above any line that stops early in non-interactive shells (`[[ $- != *i* ]] && return`). Programs that Rex starts for scripts are not interactive.
> - bash stops reading `~/.profile` and `~/.bash_login` once `~/.bash_profile` exists. Move their lines into `~/.bashrc`.

Open a new Terminal window and check:

```bash
mise --version
```

### Get this repo

```bash
cd ~
git clone https://github.com/matthiasdebernardini/mac-mini-headless-server.git
cd ~/mac-mini-headless-server
```

Later steps assume it is at `~/mac-mini-headless-server`.

### Install tools with mise, pinned

Install every command-line tool the server needs like this:

```bash
mise use -g --pin gh        # the GitHub CLI, used in step 12
```

`-g` makes it available everywhere, and `--pin` writes the exact version. The list lives in `~/.config/mise/config.toml`:

```toml
[tools]
gh = "2.107.0"
```

That file is the record of what is installed on the server. Nothing in it changes until you upgrade on purpose ([Maintenance](#17-maintenance)).

Three things stay outside mise: `git` and `ssh` come with the Command Line Tools, the `tailscale` and `rex` commands come with their apps, and mise updates itself with `mise self-update`. The `mise.toml` in this repo is separate from your list: it only pins the Python that the audit runs on.

---

## 2. Audit the Mac

```bash
cd ~/mac-mini-headless-server
mise run audit
```

The first run downloads the Python version pinned in this repo's [`mise.toml`](../mise.toml) into mise's own folder. The audit then prints one row for each setting. **It changes no setting and writes no file**, so run it as often as you like.

```
== Boot and power
✅  FileVault                                Off
❌  Automatic login                          Not set (step 4)
```

| Mark | Meaning |
|---|---|
| ✅ | Matches `server.toml` |
| ❌ | Needs fixing |
| ⚠️ | The audit couldn't tell. Look yourself. |
| ℹ️ | For information |

On a fresh Mac most rows are ❌. Work through the steps, and run it again at the end.

The audit compares the Mac with [`server.toml`](../server.toml). That file is short and commented; read it once. The report shows your username and tailnet names, so remove those before you share it.

Three checks do more than read a value: the audit starts your login shell once to see its `PATH`, asks Rex to check its config file, and connects to ports 5900 and 22 on the Mac itself to see whether Screen Sharing and Remote Login answer.

---

## 3. Power settings

The Mac must never sleep, and must turn itself back on after a power cut.

```bash
sudo pmset -a sleep 0 displaysleep 0 disksleep 0 autorestart 1 womp 1 powernap 0
```

| Setting | Value | Meaning |
|---|---|---|
| `sleep` | 0 | Never put the system to sleep |
| `displaysleep` | 0 | Never turn off the display (avoids some headless display quirks) |
| `disksleep` | 0 | Never sleep the disks |
| `autorestart` | 1 | Turn back on automatically after a power failure |
| `womp` | 1 | Wake for network access |
| `powernap` | 0 | No Power Nap (background wake-ups a server doesn't need) |

Verify:

```bash
pmset -g | grep -E ' (sleep|displaysleep|disksleep|autorestart|womp|powernap) '
```

You may see `sleep 0 (sleep prevented by …)`. That's fine; it lists apps that are also holding the Mac awake.

> If you ever test `autorestart` by cutting power, leave the Mac unplugged for at least 10 seconds.

---

## 4. FileVault and automatic login

With FileVault on, a Mac that reboots stops at an unlock screen. macOS hasn't started yet, so nothing else has either: no Tailscale, no Rex, no Screen Sharing. If you're not physically there, you're locked out.

Even with FileVault off, the Tailscale app and Rex only start when a user logs in. Automatic login fixes that.

1. **System Settings → Privacy & Security → FileVault → Turn Off…** and enter your password. On Apple silicon this takes a moment. Check with `fdesetup status` until it says "FileVault is Off."
2. **System Settings → Users & Groups → Automatically log in as → `<user>`**, and enter your password.
   - The option is greyed out while FileVault is on, and also when the account logs in with its Apple Account password. In that case [give the account a password of its own](https://support.apple.com/guide/mac-help/mchlp1550/mac) first.

Verify:

```bash
fdesetup status                                                          # FileVault is Off.
defaults read /Library/Preferences/com.apple.loginwindow autoLoginUser   # your username
```

### If you keep FileVault on

If theft of the Mac is a real risk for you, keep FileVault on and set `filevault = true` in `server.toml`. Then **every reboot needs someone at the Mac's keyboard**, and the reboot test in step 14 only passes after they have unlocked it. Where `fdesetup supportsauthrestart` says `true`, `sudo fdesetup authrestart` does one planned reboot that skips the unlock screen; it doesn't help with power cuts. The rest of this guide assumes FileVault is off.

---

## 5. Automatic updates

An automatic macOS update can restart the Mac in the middle of an agent's work. Background security updates are different: Apple [says](https://support.apple.com/en-us/101591) they don't restart the Mac, so they stay on.

**System Settings → General → Software Update → ⓘ next to "Automatic Updates":**

| Option | Set to |
|---|---|
| Download new updates when available | On (downloading doesn't restart) |
| Install macOS updates | **Off** |
| Install Security Responses and system files | On |

The last one is called "Install system data files and security updates" on some macOS versions. On macOS 26 and later there is one more switch to leave on: **Privacy & Security → Background Security Improvements → Automatically Install**. If your macOS also lists "Install application updates from the App Store" here, turn it off.

Verify:

```bash
defaults read /Library/Preferences/com.apple.SoftwareUpdate | grep -iE 'AutomaticallyInstallMacOSUpdates|CriticalUpdateInstall|ConfigDataInstall'
```

`AutomaticallyInstallMacOSUpdates` should be `0` and the other two `1`. A setting you have never changed may not be listed. The audit then shows ⚠️ for it, and the switch in System Settings is the answer.

> You are now the one who installs macOS updates. See [Maintenance](#17-maintenance).

---

## 6. Tailscale on the Mac

Tailscale gives the Mac a private name that your other devices can reach from anywhere, without port forwarding. This step sets up the Mac's **own** tailnet device, `<server>`. Rex adds a second one in step 7.

1. Install the **Standalone** app from [tailscale.com/download](https://tailscale.com/download), not the Mac App Store one. Tailscale recommends it. It starts when a user logs in, not before, which is why automatic login is on.
   - macOS blocks its network extension at first. Allow it: **System Settings → General → Login Items & Extensions → Network Extensions → ⓘ**, turn on Tailscale, and choose **Allow** when asked to add a VPN configuration.
   - Then log in to your tailnet from the Tailscale menu bar icon.
2. In the Tailscale menu bar icon → **Settings**, make sure it **launches at login**.
3. Put the `tailscale` command on your `PATH`: **Settings → CLI integration → Show me how → Install Now**. It installs a launcher at `/usr/local/bin/tailscale`.
4. **Give the Mac a short name:**

   ```bash
   tailscale set --hostname=<server>
   ```

5. **Disable key expiry** for this machine. A new device's key expires after 180 days, and an expired device drops off your tailnet until someone logs in again at the Mac. In the [admin console](https://login.tailscale.com/admin/machines): **Machines** → your Mac → **⋯** → **Disable key expiry**.
6. On the admin console's **DNS** page, turn on **MagicDNS**, then under **HTTPS Certificates** choose **Enable HTTPS**. MagicDNS gives you names instead of IP addresses. Rex's built-in Tailscale needs the certificates, and so does Tailscale Serve.

   > Enabling HTTPS publishes your machine names and tailnet name in a public certificate log. Don't put anything sensitive in a machine name.

Verify:

```bash
tailscale status --self --peers=false
defaults read io.tailscale.ipn.macsys TailscaleStartOnLogin    # 1
```

If the second command says the setting doesn't exist, look at the switch in Tailscale's Settings window instead.

---

## 7. Rex on the Mac

Rex comes in two parts. The **Rex server** runs your shells and the programs in them, keeps each terminal's screen and history, and keeps running when no app is connected. The **Rex app** shows what's running on a server. On a Mac, the app starts the server for you.

1. Install **Rex for Mac** from the [Rex installation page](https://www.superlogical.com/rex/docs/installation) and open it. A new tab should show a bash prompt.
2. **Settings (⌘,) → General → Startup → Open Rex at login: On.** After a reboot this is what starts the Rex server and turns its Tailscale back on. Without it, the Mac comes back with Screen Sharing but no Rex.
3. **Settings → Server → Tailscale:**
   - **Preferred Hostname:** `<server>-rex`.
   - **Serve over Tailscale: On**, then **Sign in to Tailscale** in the browser, with the same Tailscale account your other devices use.
   - **Limit access to your Tailscale account: On** (the default). Only that account can connect.
4. **Disable key expiry for `<server>-rex` as well.** It is a separate device in the admin console's **Machines** list with its own 180-day key. This is the step people miss: everything works for six months, then Rex goes quiet.
5. **Settings → General → App Version → Update Channel → ⓘ:** turn off installing updates on their own. An update that restarts the server ends the programs in your sessions (see [step 11](#11-agents-and-session-restore) for what comes back). Update by hand when nothing is running.
6. Copy the server's address for later: **Settings → Server → Pair from Another Device → Remote Address**. It looks like `https://<server>-rex.<tailnet>.ts.net`.

> **Don't tag the Rex device.** A tagged device has no owner, so Rex can't limit access to "your account" and you'd have to let in every tailnet member your access rules allow.

Verify, in a Rex terminal on the Mac:

```bash
rex server status
```

Look for these two lines:

```
tailscale: running · <server>-rex.<tailnet>.ts.net
  https: https://<server>-rex.<tailnet>.ts.net
```

The `rex` command is on `PATH` inside Rex terminals. If `tailscale:` shows a sign-in link instead, open it and finish signing in.

> When you only want to look at Rex from a script, pass `--autostart=false` (`rex --autostart=false server status`). Without it, a `rex` command starts a server if none is running.

---

## 8. Connect from your laptop and phone

Every device you connect from must be on the same tailnet, signed in to the **same Tailscale account** that signed the Rex server in.

### From a Mac

1. Install the Tailscale app and Rex for Mac on your laptop, and log in to Tailscale there.
2. In Rex, open the command palette (**⌘⇧P**) → **Add Remote Host…** and enter the address you copied in step 7, `https://<server>-rex.<tailnet>.ts.net`.

The server's sessions now appear in your laptop's Rex next to your local ones. Open a tab there and you have a shell on the server.

Scripts and agents on your laptop reach the server by a saved label. Set that up in a **local** Rex tab on your laptop, not in a tab on the server. (The `rex` command is on `PATH` only inside Rex terminals.)

```bash
rex hosts                  # is the server already listed? Then use that label below.
rex hosts add <server> https://<server>-rex.<tailnet>.ts.net     # if it isn't
rex hosts check            # shows whether it answers
rex -S <server> ls         # lists the sessions on the server
```

### From an iPhone or iPad

1. Install **Rex** from the App Store.
2. In Rex on the phone: **Settings → Tailscale** and sign in. Rex for iOS has Tailscale built in, so the phone doesn't need the Tailscale app.
3. On the server, show the address as a QR code and scan it with the phone: **Settings → Server → Pair from Another Device**, or in a Rex terminal:

   ```bash
   rex server tailscale pair
   ```

   That code holds only the server's tailnet address, not a credential. The phone still has to be on your tailnet as you.

> Rex's docs also describe a second kind of pairing that goes through Rex's own relays instead of Tailscale. This guide doesn't use it. See [Security](#18-security-model-and-trade-offs) if you want to rule it out.

---

## 9. Screen Sharing

Screen Sharing is the GUI rescue hatch. You reach it through the Mac's own Tailscale device, so it works when Rex doesn't. Unlike Rex, it also answers on your home network (port 5900), protected by your macOS password.

In **System Settings → General → Sharing**:

1. Make sure **Remote Management is off**. When it's on, it takes over from Screen Sharing.
2. Turn **Screen Sharing** on, then click **ⓘ**:
   - **Allow access for: Only these users**, with your account in the list.
   - Leave **"VNC viewers may control screen with password"** off. It adds an older sign-in with its own short password, which only third-party viewers need. A Mac signs in with your macOS account.

Connect from your laptop:

```bash
open vnc://<server>
```

If the short name doesn't resolve, use the full one: `<server>.<tailnet>.ts.net`.

In the Screen Sharing app, use **Standard** mode. **High Performance** needs a fast, low-latency link and stutters from outside your home.

### Screen size with no monitor

With no monitor attached, macOS draws a stand-in display whose size you can't choose. If it looks fine once the monitor is unplugged, do nothing. If it doesn't, an **HDMI dummy plug** is the predictable fix: the Mac believes a monitor is attached. A virtual display app such as [BetterDisplay](https://github.com/waydabber/BetterDisplay) also works, but use its virtual screen only while no real monitor is attached. Mixing the two can leave windows on a screen nobody can see, or blank the real monitor.

---

## 10. Privacy & Security permissions

macOS asks for permission the first time a program touches protected data or debugs other processes. (Apple calls this system TCC: Transparency, Consent and Control.) On a headless machine, nobody is there to click **Allow**, so agents hang or fail.

Every shell and program in a Rex terminal belongs to the Rex server, so macOS decides their permissions by one app: **Rex Server**.

**Full Disk Access.** In Rex: command palette (**⌘⇧P**) → **Grant System Permissions…**. It shows up in System Settings as **Rex Server**. Everything started from a Rex terminal can then read protected folders (Desktop, Documents and so on) without a popup. That includes everything your agents run, so this is a real grant: it is the price of nobody being there to click.

Verify, in a Rex terminal:

```bash
rex api call server.apple.privacy_status '{}'
```

`full_disk_access` should say `granted`.

**Developer Tools (optional).** With it on, programs started from Rex skip macOS's check of newly built or downloaded binaries, so builds and tests start faster. The trade-off is that macOS no longer vets what your agents run. Skip it unless builds feel slow. To turn it on: **System Settings → Privacy & Security → Developer Tools → Rex Server**. If it isn't listed, add it with **+**, then **⌘⇧G** and the `Rex Server.app` folder inside the `responsible_path` that the command above prints.

Some prompts (for example Automation, Camera, Screen Recording) can only be approved when they first appear. If an agent needs one, trigger it once while you have Screen Sharing open and approve it there.

---

## 11. Agents and session restore

### Install your agents with mise

Where mise's registry has an agent, install it the same pinned way as every other tool:

```bash
mise registry | grep -E '^(claude|codex) '     # is it there?
mise use -g --pin claude                       # Claude Code
```

An agent installed another way works too, as long as its folder is on `PATH` in `~/.bashrc` ([step 1](#1-shell-and-tools)).

### Teach your agents to use Rex

On the server, in a Rex terminal:

```bash
rex skill setup
```

It finds the coding agents installed on the Mac and gives each one a skill, so the agent can open tabs, run commands beside itself and read their output. Where the agent supports hooks, it also adds one, so the agent knows which Rex session and pane it is in. It is safe to run again after you install another agent.

Two agents need a nudge before the hook runs: **Claude Code** runs no hooks until you trust the folder it starts in, and **Codex** asks you to approve the hook with `/hooks`.

### What survives what

| Event | What happens to your work |
|---|---|
| Your laptop sleeps or loses its connection | Nothing. Everything keeps running on the server. |
| The Rex app on the server quits | Nothing. The server keeps running. |
| The Rex server restarts, or the Mac reboots | Every session, tab and pane comes back with its history. Programs that can resume start again where they left off. Everything else comes back as a shell in the same directory. |

Which agents resume by themselves, according to the Rex docs at the time of writing:

| Program | Resumes |
|---|---|
| Claude Code | Yes, in the same conversation, once `rex skill setup` has run |
| Pi | Yes, from its first release after 1.6.1 |
| Codex, OpenCode, Gemini CLI, Copilot CLI, Crush | Not yet |

Things to know about a resumed Claude Code:

- It starts with the environment of a new terminal. A variable you exported by hand before starting it is gone.
- A one-shot run (`claude -p`) has no session and is not resumed.
- Rex stores the command it will run again, with its flags, in plain text under `~/Library/Application Support/rex`, readable only by your account. A secret passed as a flag is stored there too.

### Decide what a reboot may restart

Rex's built-in rule keeps Claude Code's flags on resume, including `--dangerously-skip-permissions` and `--permission-mode`. On an unattended server, decide that on purpose. Rex's config file is `~/.config/rex/init.lua` (Lua is the format Rex reads; there is no TOML option). Create the folder first:

```bash
mkdir -p ~/.config/rex
```

Then put the rules you want in `~/.config/rex/init.lua`:

```lua
-- Bring Claude Code back, but with its permission checks on again.
rex.set("resume.trust.claude.flags.--dangerously-skip-permissions", "drop")
rex.set("resume.trust.claude.flags.--permission-mode", "drop")

-- Or only resume Claude Code inside one directory tree.
rex.set("resume.trust.claude.dir", "~/code")
```

Check the file and load it, in a Rex terminal:

```bash
rex config check      # lists the rules in force, exits 1 on an error
rex config reload
```

> A broken `init.lua` turns resuming off: Rex trusts nothing until the file loads in full. Run `rex config check` after every edit.

---

## 12. Git authentication

The requirement: **git must never stop to ask for anything** (password, passphrase, browser click), because agents run it unattended.

This uses the GitHub CLI (`gh`, installed in step 1) plus an SSH key that belongs only to the server. In a Rex terminal on the server:

```bash
gh auth login --hostname github.com --git-protocol ssh --web
```

Answer the prompts:

| Prompt | Answer |
|---|---|
| Generate a new SSH key to add to your GitHub account? | **Yes** |
| Passphrase | **Leave empty** (a passphrase would block unattended use) |
| Title for your SSH key | A name for this machine, e.g. `<server>` |
| One-time code | Copy the code, **press Enter**, and approve it at `github.com/login/device` on any device |

> `gh` only starts checking for your approval after you press Enter. If it looks stuck at "Press Enter to open github.com…", press Enter.

Then finish the setup, with your own name and email in the last two lines:

```bash
gh auth setup-git                                   # git's HTTPS logins go through gh too. Prints nothing.
ssh -T git@github.com                               # once, by hand
git config --global user.name "Your Name"
git config --global user.email "you@example.com"    # or your GitHub noreply address
```

The first time, `ssh` shows GitHub's host key and asks whether to continue. Compare it with [GitHub's published fingerprints](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/githubs-ssh-key-fingerprints), then type `yes`. An agent can't answer that question, so answer it now.

`gh auth setup-git` stores the location of the `gh` it was run with. **Run it again after every `gh` upgrade**, or git's HTTPS logins break once mise removes the old version.

Verify in a **new** Rex tab, the kind of terminal your agents run in:

```bash
gh auth status
ssh -o BatchMode=yes -T git@github.com     # "Hi <name>! You've successfully authenticated…"
```

The `ssh` line ends with exit status 1 even when it works, because GitHub gives no shell. Read the message.

**Where credentials live:** `gh` keeps its token in the macOS keychain, or in `~/.config/gh/hosts.yml` when it can't reach the keychain. Together with the passphrase-free key, that means anything running as your user can use your GitHub access.

**If the server is ever compromised:** on GitHub, delete its key under **Settings → SSH and GPG keys**. That cuts off this machine's git access and nothing else. To kill its `gh` token as well, revoke **GitHub CLI** under **Settings → Applications → Authorized OAuth Apps**. That signs `gh` out on **every** machine you use, so run `gh auth login` again on the others.

If you don't use GitHub, do the same thing for your host: a passphrase-free SSH key that belongs to this machine alone.

---

## 13. More from Tailscale

All optional. Each one replaces something you would otherwise open a port or copy a key for.

### Show a dev server to your other devices (Tailscale Serve)

An agent starts a web app on port 3000 on the server. To open it from your laptop or phone, over HTTPS, inside your tailnet only, run this on the server:

```bash
tailscale serve --bg 3000      # now at https://<server>.<tailnet>.ts.net
tailscale serve status
tailscale serve reset          # turns off everything Serve is sharing on this Mac
```

From Tailscale 1.106.5, Serve on the Standalone app shares ports only, not Unix sockets or file paths.

To reach a port from your laptop alone, without changing anything on the server, use **Forward Port…** in Rex's command palette.

`tailscale funnel` does the same as Serve but for the **whole internet**. Don't use it unless that is what you mean.

### Move files (Taildrop)

From your laptop, which needs the `tailscale` command too (the same CLI integration setting as in step 6):

```bash
tailscale file cp notes.pdf <server>:      # the trailing colon is required
```

Files land in `~/Downloads` on the server. Taildrop is the **Send Files** setting in the admin console, which has to be on for the tailnet. `rex cp notes.pdf <server>:Documents/`, run in a Rex tab on your laptop, does the same through Rex and lets you pick the folder.

### Use your home connection when you travel (exit node)

On the server: Tailscale menu → **Exit Node → Run Exit Node**. Then approve it in the admin console: **Machines** → your Mac → **⋯ → Edit route settings → Use as exit node**. Your other devices can now route their traffic through home. (With the access rules below in place, that needs the exit-node rule in the same file.)

### Lock down a shared tailnet (access rules)

If you are the only person on your tailnet, the default rules are enough. If you share it with family or a team, do this **before** you turn on Screen Sharing. [`configs/tailscale-policy.hujson`](../configs/tailscale-policy.hujson) is a starting point: each person can reach their own devices and nobody else's. (Tailscale reads its policy only as HuJSON, which is JSON with comments.)

Tailscale's rules only ever add access, so this works **only if it replaces the default allow-everything rule**, under **Access controls** in the admin console. That rule sits under `"grants"` on a new tailnet and under `"acls"` on an older one; the file shows both forms. Adding the new rule next to it changes nothing. Keep any other rules you depend on, and read each one: they all add access. You can't lock yourself out of the Mac this way for good: the policy is edited in the admin console, not on the Mac.

Rex's own check sits on top of that: even someone your rules let through is refused unless they are the account that owns the Rex device. Screen Sharing has no such check beyond your macOS password, so the rules matter most for the Mac's own device.

---

## 14. Reboot test

### Run the audit again

On the server:

```bash
cd ~/mac-mini-headless-server
mise run audit
```

There should be no ❌ rows. Look at each ⚠️ row, and do the items under "Check by hand" at the end of the report.

### Test from your laptop

In a local Rex tab on your laptop:

```bash
rex hosts check              # <server> answers
rex -S <server> ls           # your sessions on the server
open vnc://<server>          # the desktop
```

### Reboot

Keep the monitor attached so you can see what happens. First leave something recognizable running: a Rex tab on the server sitting in a project directory, and a Claude Code conversation if you use it.

Then, in a Rex terminal on the server:

```bash
sudo reboot
```

Wait about two minutes, then from your laptop:

```bash
rex hosts check              # <server> answers again
rex -S <server> ls           # the same sessions as before the reboot
open vnc://<server>          # the desktop, already logged in
```

Open the session in Rex. The tab should be back in its directory with its history, and Claude Code back in its conversation. Run `uptime` there to confirm the Mac really restarted.

If all of that works **without anyone touching the Mac**, unplug the monitor and keyboard. You're done. (If you kept FileVault on, someone unlocks the Mac at its keyboard first, every time.)

If it doesn't come back:

| What you see | Cause |
|---|---|
| FileVault unlock screen on the monitor | FileVault is still on ([step 4](#4-filevault-and-automatic-login)) |
| Login window on the monitor | Automatic login isn't set ([step 4](#4-filevault-and-automatic-login)) |
| Screen Sharing works, Rex doesn't | Rex didn't open at login, or its Tailscale is off or signed out ([step 7](#7-rex-on-the-mac)) |
| Rex works, Screen Sharing doesn't | The Tailscale app isn't launching at login, or is logged out ([step 6](#6-tailscale-on-the-mac)) |
| Sessions are back but an agent isn't | That program doesn't resume, or isn't on `PATH` ([step 11](#11-agents-and-session-restore)) |

---

## 15. Daily use

In the Rex app on your laptop, the server's sessions sit next to your local ones. Open one and work. Close the laptop when you're done; nothing on the server stops.

The same things from the command line, for scripts and for agents on your laptop. Run them in a Rex tab on your laptop:

| Task | Command (from your laptop) |
|---|---|
| List sessions on the server | `rex -S <server> ls` |
| Create a session for a project | `rex -S <server> new myproject --json` |
| Start an agent in a new tab | `rex -S <server> run -s <session> --label agent -- sh -c 'cd ~/code/myproject && exec claude'` |
| List the panes in a session | `rex -S <server> block ls -s <session>` |
| Read a pane without opening it | `rex -S <server> capture -s <session> -b <block> --trim \| tail -n 50` |
| Copy a file to the server | `rex cp report.pdf <server>:Documents/` |
| Open a dev server running there | `tailscale serve --bg 3000` on the server, or **Forward Port…** in Rex |
| GUI | `open vnc://<server>` |
| Reboot | `sudo reboot` in a Rex terminal on the server |

`<session>` is the ID that `new` and `ls` print, and `<block>` is a pane's ID from `block ls`. A terminal on another machine starts in the home directory, which is why the agent example changes directory first.

Run each agent in its own tab or session. Rex shows on each tab whether its program is working, waiting on you, finished or failed, so you can see which agent needs you without opening them one by one.

---

## 16. Troubleshooting

| Symptom | Cause and fix |
|---|---|
| Rex can't reach the server, Screen Sharing can | Open Screen Sharing, open Rex on the server, and check **Settings → Server → Tailscale**. Serving is off, the device is signed out, or its key expired. |
| It worked for months, then Rex stopped answering | The `<server>-rex` key expired. Sign in again over Screen Sharing, then disable key expiry for that device ([step 7](#7-rex-on-the-mac)). |
| "Connection refused" or a certificate error for `https://<server>-rex…` | HTTPS certificates aren't enabled for the tailnet ([step 6](#6-tailscale-on-the-mac)), or the certificate isn't ready yet. Check **Settings → Server → Pair from Another Device**. |
| You are refused although you are on the tailnet | Your device is signed in to a different Tailscale account than the one that owns the Rex device. |
| A tool works in Terminal but a Rex tab or `rex run` says "command not found" | Its `PATH` line isn't in `~/.bashrc`, `~/.bash_profile` doesn't hand over to `~/.bashrc`, or the line sits below one that stops non-interactive shells ([step 1](#1-shell-and-tools)). The audit's "mise active in login shells" row checks this. |
| `rex: command not found` in a Rex terminal | A startup file replaced `PATH` instead of adding to it. Put this at the end of `~/.bashrc`: `[ -n "$REX_BIN_DIR" ] && export PATH="$REX_BIN_DIR:$PATH"` |
| `Operation not permitted` in a Rex terminal | Full Disk Access isn't granted ([step 10](#10-privacy--security-permissions)). |
| A tool hangs with no output | It's probably waiting on a GUI permission prompt. Open Screen Sharing and look for a dialog. |
| After a reboot the tab is back but the agent isn't | The agent doesn't resume, wasn't trusted by a rule, was upgraded since it started, or `init.lua` has an error. Run `rex config check` ([step 11](#11-agents-and-session-restore)). |
| Git asks for a password or passphrase, or about a host key | Finish every command in [step 12](#12-git-authentication), including the one-time `ssh -T git@github.com`. |
| `gh auth login` stuck at "Press Enter…" | Press Enter. It only polls for approval after that. |
| Short name `<server>` doesn't resolve | Use the full MagicDNS name `<server>.<tailnet>.ts.net`, or check that Tailscale DNS is enabled on the client. |
| Mac doesn't come back after a power cut | Check `pmset -g` shows `autorestart 1`. Leave it unplugged 10+ seconds when testing. |

---

## 17. Maintenance

- **macOS updates:** about once a month, open Screen Sharing → System Settings → General → Software Update, install updates when no agents are running, then repeat the reboot test.
- **Audit:** run `mise run audit` in `~/mac-mini-headless-server` after every macOS update. Major updates occasionally reset sharing, update or power settings.
- **Tools:** `mise outdated --global --bump` lists what has a newer release. `mise upgrade --global --bump` installs them and moves the pins in `~/.config/mise/config.toml`; add a name to upgrade one tool, as in `mise upgrade --global --bump gh`. `--global` keeps mise from also rewriting a `mise.toml` in the folder you happen to be in. `mise self-update` updates mise itself.
  - After a `gh` upgrade, run `gh auth setup-git` again ([step 12](#12-git-authentication)).
  - Upgrade an agent when none of its conversations needs to come back after a restart. Rex can restart a program from the exact file it was started from, and an upgrade removes the old one.
- **Rex updates:** install them from **Settings → General → App Version** when nothing important is running. If the app offers to restart the server, sessions are restored but only programs that can resume come back.
- **Tailscale:** the Standalone app updates itself. The audit reports key expiry for **both** devices. If it can't see the Rex device, check the admin console.
- **Disk space:** agents and build caches grow. Check with `df -h` and `du -sh ~/Library/Caches/* | sort -h | tail`.

---

## 18. Security model and trade-offs

This setup prioritizes availability. Be honest with yourself about what you're accepting:

| Choice | Risk | Mitigation |
|---|---|---|
| FileVault off | Someone who steals the Mac can read the disk | Keep it somewhere physically secure; keep secrets in a password manager, not plain files |
| Automatic login | Anyone at the keyboard is logged in as you | Same as above; optionally require a password after the screen saver starts |
| Your Tailscale account is the login for Rex | Anyone who takes over that account, or an unlocked device signed in to it, can run anything on the server as you | Protect the Tailscale account with a strong sign-in and two-factor authentication; remove lost devices from the admin console straight away |
| Key expiry disabled on both devices | A stolen server stays on your tailnet until you remove it | Remove both devices from the admin console if the Mac is lost |
| Passphrase-free git key | Anything running as your user can push to your repos | A key for this machine alone, so you can revoke it alone; consider fine-grained tokens or deploy keys for agents |
| Agents resume after a reboot | An agent restarts unattended with the flags it had | Drop its skip-permissions flags on resume, or limit resuming to one directory ([step 11](#11-agents-and-session-restore)) |
| Full Disk Access for Rex Server | Everything an agent runs can read every file in your account | Keep secrets in a password manager; run agents with the narrowest permissions your tools allow |
| Agents with broad access | An agent mistake can affect your account | Review before pushing to important branches |

Always:

- **Reach the Mac from outside only through Tailscale.** Never port-forward anything to it on your router, and never start Rex with a plain network listener (`--allow-anonymous`): Rex can't tell those callers apart, so every one of them has full access.
- **Know what answers on your home network.** Rex listens only on the tailnet. Screen Sharing (port 5900) also answers to any device on your home network, behind your macOS password. Keep the server off guest and shared Wi-Fi.
- Keep **Limit access to your Tailscale account** on in Rex.
- **Relay pairing is a separate door.** Rex's docs describe pairing a device through Rex's own relays, without Tailscale. This guide never turns it on. To make sure nobody does, an administrator can switch it off with `allow_pairing: false` in a Rex [device policy](https://www.superlogical.com/rex/docs/server/device-policy).
- **The macOS firewall is off on a new Mac**, and nothing in this guide needs it. If you turn it on (**System Settings → Network → Firewall**) to limit what other devices on your home network can reach, do it before the reboot test in step 14, so the test proves that Rex and Screen Sharing still answer.
- Install macOS updates yourself, since that automatic install is off.

### Retiring the server

Most steps are undone where you did them. These are the ones that leave something behind:

- **Tailscale:** remove **both** devices, `<server>` and `<server>-rex`, in the admin console.
- **Git:** `gh auth logout` on the server, and delete the server's key on GitHub.
- **Rex:** `rex skill remove` takes the skill and hook back out of your agents. `rex server stop --discard` ends every program and forgets every saved session.
- **Disk:** turn automatic login off, then turn FileVault back on.
