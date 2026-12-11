# Setting Up a Mac mini as a Headless Home Server

A complete guide to running a Mac mini (or any Apple silicon Mac) 24/7 without a monitor or keyboard, for remote development and autonomous AI coding agents.

You'll end up with:

- A Mac that **boots straight back to a working, reachable state** after a reboot or power cut.
- **SSH + tmux** for daily work, so sessions and agents keep running when your connection drops.
- **Screen Sharing** for the rare times you need the GUI.
- **Tailscale** so you can reach it securely from anywhere, without opening ports on your router.
- A dev environment where **agents don't get stuck** on password prompts, permission popups or missing tools.

> **Placeholders used in this guide**
> - `<user>`: your macOS short username (run `whoami`)
> - `<server>`: the Tailscale machine name you choose for the Mac (for example `mini`)
> - `<tailscale-ip>`: the Mac's Tailscale IPv4 address (starts with `100.`)
> - "your laptop": the computer you'll connect *from*

---

## Contents

0. [Before you start](#0-before-you-start)
1. [Audit the current state](#1-audit-the-current-state)
2. [Power settings](#2-power-settings)
3. [FileVault and automatic login](#3-filevault-and-automatic-login)
4. [Automatic updates](#4-automatic-updates)
5. [Tailscale](#5-tailscale)
6. [Remote Login (SSH)](#6-remote-login-ssh)
7. [SSH keys and hardening](#7-ssh-keys-and-hardening)
8. [Screen Sharing](#8-screen-sharing)
9. [Developer tools: CLT, Homebrew, tmux](#9-developer-tools-clt-homebrew-tmux)
10. [Shell PATH for non-interactive SSH](#10-shell-path-for-non-interactive-ssh)
11. [Terminal compatibility (terminfo)](#11-terminal-compatibility-terminfo)
12. [Privacy & Security pre-grants](#12-privacy--security-pre-grants)
13. [Git authentication](#13-git-authentication)
14. [Headless display size](#14-headless-display-size)
15. [Final verification and reboot test](#15-final-verification-and-reboot-test)
16. [Daily use](#16-daily-use)
17. [Troubleshooting](#17-troubleshooting)
18. [Maintenance](#18-maintenance)
19. [Security model and trade-offs](#security-model-and-trade-offs)
20. [Undoing everything](#20-undoing-everything)

---

## 0. Before you start

**You need:**

- The Mac, with a monitor, keyboard and mouse attached **for the duration of setup**. Don't unplug them until the reboot test in step 15 passes.
- An administrator account on the Mac, and its password.
- A second computer ("your laptop") to test from.
- A free [Tailscale](https://tailscale.com) account (or another way to reach the Mac; this guide assumes Tailscale).
- Ideally a wired Ethernet connection for the Mac.

**Decide up front:**

| Decision | Recommended | Why |
|---|---|---|
| FileVault | Off | With FileVault on, a rebooted Mac waits at an unlock screen before macOS (and Tailscale) starts. See [step 3](#3-filevault-and-automatic-login) for alternatives. |
| Automatic login | On | Tailscale's GUI app, and anything else that runs per-user, only starts once a user is logged in. |
| SSH logins | Keys only | Password logins are the most common way SSH gets attacked. |
| Screen Sharing mode | Standard | Works over any connection. High Performance needs a fast, low-latency link. |

**Golden rule:** keep a second way in before changing anything that could lock you out. For SSH changes, keep an existing SSH session open and keep Screen Sharing working (or keep the monitor attached).

---

## 1. Audit the current state

Run the read-only audit script from this repo on the Mac:

```bash
bash scripts/audit.sh
```

Or run the individual checks by hand:

```bash
fdesetup status                                              # FileVault
defaults read /Library/Preferences/com.apple.loginwindow autoLoginUser   # Automatic login
pmset -g                                                     # Power and sleep
defaults read /Library/Preferences/com.apple.SoftwareUpdate  # Automatic updates
nc -z -G 2 127.0.0.1 22   && echo "SSH on"                   # Remote Login
nc -z -G 2 127.0.0.1 5900 && echo "Screen Sharing on"        # Screen Sharing
xcode-select -p                                              # Command Line Tools
brew --version                                               # Homebrew
tmux -V                                                      # tmux
```

Keep the output; you'll compare against it in step 15.

---

## 2. Power settings

The Mac must never sleep, and must turn itself back on after a power cut.

```bash
sudo pmset -a sleep 0 displaysleep 0 disksleep 0 autorestart 1 womp 1 powernap 0
```

| Setting | Value | Meaning |
|---|---|---|
| `sleep` | 0 | Never put the system to sleep |
| `displaysleep` | 0 | Never turn off the display (avoids some headless display quirks) |
| `disksleep` | 0 | Never spin down or sleep disks |
| `autorestart` | 1 | Turn back on automatically after a power failure |
| `womp` | 1 | Wake for network access |
| `powernap` | 0 | Disable Power Nap (unneeded background wake behavior on a server) |

Verify:

```bash
pmset -g | grep -E ' (sleep|displaysleep|disksleep|autorestart|womp|powernap) '
```

You may see `sleep 0 (sleep prevented by …)`. That's fine; it lists apps that are also holding the Mac awake.

> **Tip:** if you ever test `autorestart` by cutting power, leave it unplugged for at least 10 seconds before plugging it back in.

---

## 3. FileVault and automatic login

### Why this matters

With FileVault on, a Mac that reboots stops at a pre-boot unlock screen. macOS hasn't started yet, so nothing else has either: no Tailscale, no SSH over Tailscale, no Screen Sharing. If you're not physically there, you're locked out.

Even with FileVault off, Tailscale's standard macOS app (and other per-user apps) only starts when a user logs in. Automatic login fixes that.

### Option A (recommended for a home server): FileVault off, automatic login on

1. **System Settings → Privacy & Security → FileVault → Turn Off…** and enter your password.
   - Decryption runs in the background and can take a while. Keep the Mac powered on.
   - Check progress with `fdesetup status`. It will say "Decryption in progress" and then "FileVault is Off."
2. Once decryption finishes: **System Settings → Users & Groups → Automatically log in as → `<user>`**, and enter your password.
   - This option is greyed out while FileVault is on or still decrypting.

Verify:

```bash
fdesetup status                                                          # FileVault is Off.
defaults read /Library/Preferences/com.apple.loginwindow autoLoginUser   # <user>
```

### Option B: keep FileVault on

If physical theft is a real risk for you, keep FileVault on and accept that **a reboot needs someone to unlock it**. Alternatives:

- Recent macOS releases can unlock FileVault over SSH at boot when Remote Login is enabled. This only works on your **local network**, because Tailscale isn't running yet at that point. Check Apple's documentation for your macOS version.
- `sudo fdesetup authrestart` performs a single planned reboot that skips the unlock screen. It doesn't help with unplanned reboots or power cuts.

The rest of this guide assumes Option A.

---

## 4. Automatic updates

Automatic macOS updates can restart the Mac in the middle of an agent's work.

**System Settings → General → Software Update → ⓘ next to "Automatic Updates":**

| Option | Recommended |
|---|---|
| Check for updates | On |
| Download new updates when available | On (downloading doesn't restart) |
| Install macOS updates | **Off** |
| Install application updates from the App Store | **Off** |
| Install Security Responses and system files | **Off** (these can also restart the Mac; install them yourself regularly) |

Verify:

```bash
defaults read /Library/Preferences/com.apple.SoftwareUpdate | grep -iE 'AutomaticallyInstallMacOSUpdates|CriticalUpdateInstall|ConfigDataInstall'
```

All three should be `0`.

> You are now responsible for installing updates. See [Maintenance](#18-maintenance).

---

## 5. Tailscale

Tailscale gives the Mac a private address that your other devices can reach from anywhere, without port forwarding.

### Which version to install

Tailscale ships three macOS variants:

| Variant | Notes |
|---|---|
| **Standalone** (download from tailscale.com) | **Recommended.** Full-featured, updated directly by Tailscale. Starts at user login. |
| Mac App Store | Works, but more sandboxed; generally less suited to server use. |
| Open-source `tailscaled` (for example via Homebrew) | CLI only, runs as a system daemon before login. Fewer features; for advanced users. |

To see which one you have:

```bash
ls /Applications/Tailscale.app/Contents/_MASReceipt 2>/dev/null && echo "App Store build" || echo "Not the App Store build"
```

### Setup

1. Install the Standalone app and log in.
2. In the Tailscale menu bar icon → **Settings**, make sure it **launches at login**.
3. **Disable key expiry** for this machine, otherwise it will drop off your tailnet every few months until someone logs in again: [Tailscale admin console](https://login.tailscale.com/admin/machines) → **Machines** → your Mac → **⋯** → **Disable key expiry**.
4. **Give it a short name** so you can type `ssh <server>` instead of an IP. Either rename it in the admin console (**⋯ → Edit machine name**), or from the Mac:

   ```bash
   # The Standalone app's CLI lives inside the app bundle
   /Applications/Tailscale.app/Contents/MacOS/Tailscale set --hostname=<server>
   ```

   With MagicDNS on (the default), devices on your tailnet can then reach it as `<server>` or `<server>.<your-tailnet>.ts.net`.

Verify:

```bash
/Applications/Tailscale.app/Contents/MacOS/Tailscale status --self --peers=false
/Applications/Tailscale.app/Contents/MacOS/Tailscale ip -4
```

> **Tip:** in the Tailscale app's settings you can install the `tailscale` command-line tool onto your `PATH`, so you can just type `tailscale status`.

---

## 6. Remote Login (SSH)

**System Settings → General → Sharing → Remote Login → On → ⓘ:**

- **Allow full disk access for remote users: On.** Without it, commands run over SSH can't read many folders (Desktop, Documents, Mail data, etc.) and fail with "Operation not permitted".
- **Allow access for: Only these users → `<user>`.**

Verify on the Mac:

```bash
nc -z -G 2 127.0.0.1 22 && echo "SSH is on"
```

And from your laptop (it will ask for the Mac's password this one time):

```bash
ssh <user>@<server>
```

---

## 7. SSH keys and hardening

### 7.1 Set up key login (run on your laptop)

If you don't already have a key:

```bash
ls ~/.ssh/id_ed25519.pub || ssh-keygen -t ed25519 -C "my-laptop"
```

Copy it to the Mac:

```bash
ssh-copy-id <user>@<server>
```

Test. This should log in **without a password**:

```bash
ssh <user>@<server> 'echo key login OK'
```

> On Windows without `ssh-copy-id`, append the contents of your `id_ed25519.pub` to `~/.ssh/authorized_keys` on the Mac, and make sure the permissions are `700` for `~/.ssh` and `600` for `authorized_keys`.

### 7.2 Add a shortcut (on your laptop)

Add to `~/.ssh/config`:

```
Host <server>
  HostName <server>
  User <user>
  ServerAliveInterval 30
  ServerAliveCountMax 4
```

Now `ssh <server>` is enough.

### 7.3 Optional: key-only logins

**Only do this after key login works**, and keep an SSH session open while you do it.

Copy [`configs/050-hardening.conf`](../configs/050-hardening.conf) to the Mac, edit `AllowUsers` to your username, then:

```bash
sudo cp configs/050-hardening.conf /etc/ssh/sshd_config.d/050-hardening.conf
sudo sshd -t        # no output means the config is valid
```

Why `050-`? macOS's main config includes every file in `/etc/ssh/sshd_config.d/` in alphabetical order, and **sshd uses the first value it reads** for each setting. Apple ships `100-macos.conf`, so your file must sort before it to take effect.

macOS starts a fresh `sshd` for each connection, so there's nothing to restart. Test from your laptop in a **new** terminal window:

```bash
ssh <server> 'echo still works'
# This one should FAIL with "Permission denied (publickey)":
ssh -o PubkeyAuthentication=no -o PreferredAuthentications=password,keyboard-interactive <server>
```

If something goes wrong, remove the file (from the Mac's own keyboard or over Screen Sharing):

```bash
sudo rm /etc/ssh/sshd_config.d/050-hardening.conf
```

> **Don't forward your laptop's SSH agent** (`ssh -A`) to the server for git. Anyone with access to the server could use your laptop's keys while you're connected, and agents lose git access when you disconnect. Use a key that belongs to the server instead ([step 13](#13-git-authentication)).

---

## 8. Screen Sharing

**System Settings → General → Sharing → Screen Sharing → On → ⓘ:**

- If you'll connect from Windows or Linux: turn on **"VNC viewers may control screen with password"** and set a password. VNC only uses the first 8 characters.
- Make sure **Remote Management is off**. When it's on, it takes over from Screen Sharing.

Connect from a Mac:

```bash
open vnc://<server>
```

From Windows or Linux, point any VNC viewer at `<server>:5900` (use the full `<server>.<tailnet>.ts.net` name if the short name doesn't resolve).

**Standard vs High Performance:** use **Standard**. It works over any connection, including from outside your home. High Performance needs both Macs on Apple silicon and a fast, low-latency link; it's nice on a home LAN but more likely to stutter remotely. You can switch under **View** in the Screen Sharing app.

---

## 9. Developer tools: CLT, Homebrew, tmux

### Xcode Command Line Tools

```bash
xcode-select -p || xcode-select --install
```

`--install` opens a GUI dialog, so do it while you have the screen.

### Homebrew

Install from [brew.sh](https://brew.sh), then follow the "Next steps" it prints to add it to your shell.

### tmux

```bash
brew install tmux
cp configs/tmux.conf ~/.tmux.conf
```

[`configs/tmux.conf`](../configs/tmux.conf) turns on mouse support, keeps 100,000 lines of scrollback, numbers windows from 1, and uses a login shell in each pane.

Check it loads cleanly:

```bash
tmux -f ~/.tmux.conf -L test new -d && tmux -L test kill-server && echo OK
```

**Why tmux matters:** if your SSH connection drops, anything running in it dies. Inside tmux, it keeps running and you can reattach later. Always start long-running work and agents inside tmux.

---

## 10. Shell PATH for non-interactive SSH

A common surprise: `ssh <server>` then `tmux` works, but `ssh <server> 'tmux …'` says **"command not found"**.

That's because a command passed directly to `ssh` runs in a non-login, non-interactive zsh, which only reads `~/.zshenv`. Homebrew's installer adds itself to `~/.zprofile`, which that shell skips.

Fix, on the Mac:

```bash
cat >> ~/.zshenv <<'EOF'
# Homebrew on PATH for all zsh shells, including non-interactive SSH commands
eval "$(/opt/homebrew/bin/brew shellenv zsh)"
EOF
```

Verify (this simulates the same kind of shell):

```bash
zsh -c 'command -v tmux'
```

> On Intel Macs Homebrew lives in `/usr/local`, which is usually already on the default `PATH`.

---

## 11. Terminal compatibility (terminfo)

If tmux or other full-screen programs fail over SSH with **"missing or unsuitable terminal: xterm-ghostty"** (or `xterm-kitty`, `wezterm`, etc.), the server doesn't know your laptop's terminal type.

Copy your terminal's definition from your laptop to the server (run on the **laptop**, inside that terminal):

```bash
infocmp -x "$TERM" | ssh <server> -- tic -x -
```

This installs it into `~/.terminfo` on the server, for your user only, no `sudo` needed.

Terminal-specific alternatives:

- **Ghostty:** add `shell-integration-features = ssh-terminfo` to `~/.config/ghostty/config` to do this automatically for every host.
- **kitty:** use `kitten ssh <server>`, which copies terminfo automatically.

Inside tmux, the terminal type becomes `tmux-256color`, which macOS already includes.

---

## 12. Privacy & Security pre-grants

macOS asks for permission (TCC prompts) the first time a program touches protected data or debugs other processes. On a headless machine, nobody is there to click **Allow**, so agents hang or fail.

Pre-grant what you can, in **System Settings → Privacy & Security**:

| List | Add | Why |
|---|---|---|
| **Developer Tools** | Terminal (and any other terminal app you use locally) | Lets compiled binaries and debuggers run without Gatekeeper/TCC delays |
| **Full Disk Access** | Terminal (and any other terminal app) | Lets local terminal sessions read protected folders |
| **Developer Tools** and **Full Disk Access** | `/usr/libexec/sshd-keygen-wrapper` | **Commands run over SSH get their permissions through this file**, not through Terminal |

To add `sshd-keygen-wrapper`: click **+**, press **⌘⇧G**, type `/usr/libexec/sshd-keygen-wrapper`, press Enter, then turn it on.

Some prompts (for example Automation, Camera, Screen Recording) can only be approved when they first appear. If an agent needs one, trigger it once while you have Screen Sharing open and approve it there.

---

## 13. Git authentication

The key requirement: **git must never stop to ask for anything** (password, passphrase, browser click), because agents run it unattended.

Recommended: the GitHub CLI plus an SSH key that belongs only to the server.

```bash
brew install gh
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

Then connect git's HTTPS logins to `gh` too (this prints nothing when it works):

```bash
gh auth setup-git
```

Also set your git identity if you haven't:

```bash
git config --global user.name "Your Name"
git config --global user.email "you@example.com"   # or your GitHub noreply address
```

Verify, including from a detached tmux session (which is how agents run):

```bash
gh auth status
ssh -T git@github.com            # "Hi <name>! You've successfully authenticated…"
tmux new -d -s t 'gh auth status > /tmp/t.out 2>&1; ssh -o BatchMode=yes -T git@github.com >> /tmp/t.out 2>&1'
sleep 5; cat /tmp/t.out; rm /tmp/t.out
```

**Where credentials live:** when there's no GUI keychain prompt available, `gh` may store its token in `~/.config/gh/hosts.yml`. Together with the passphrase-free key, that means anything running as your user can use your GitHub access.

**If the server is ever compromised:** on GitHub, delete its key under **Settings → SSH and GPG keys**, and revoke **GitHub CLI** under **Settings → Applications → Authorized OAuth Apps**. Your other machines aren't affected.

For GitLab or other hosts, the same idea applies: a dedicated passphrase-free SSH key for this machine, added to your account.

---

## 14. Headless display size

Screen Sharing shows whatever display the Mac is drawing:

- **With a monitor attached**, you get that monitor's shape. An ultrawide monitor looks very wide and awkward on a laptop screen.
- **With no monitor attached**, macOS creates a stand-in display, but its size isn't predictable or adjustable.

Options:

| Option | Notes |
|---|---|
| **Do nothing** | Fine if the default looks OK to you once the monitor is unplugged. |
| **HDMI dummy plug** (cheap hardware) | Pretends to be a monitor, so the Mac always sees a screen. Pick one that supports the resolutions you want. Most predictable option. |
| **Virtual display app** such as [BetterDisplay](https://github.com/waydabber/BetterDisplay) | Creates a virtual screen at any size, for example 16:10 to match a MacBook. Software only. |

### Lessons learned with virtual displays

If you use a virtual display **while a physical monitor is also attached**, be careful:

- **Don't extend** (two separate displays). macOS gives each display its own desktop, so over Screen Sharing you may land on an empty "Desktop 2" while your apps sit on the physical screen. If you make the virtual screen the main display, the menu bar, Dock and new windows move to a screen nobody can physically see.
- **Don't hardware-mirror the physical monitor to the virtual screen** unless the monitor supports that exact resolution and refresh rate. Otherwise the physical monitor can go blank ("no signal").

**Safe pattern:** use the virtual screen **only when no physical monitor is attached**. Turn it on after you unplug the monitor, and turn it off before you plug one back in. With BetterDisplay this can be done over SSH:

```bash
betterdisplaycli get -identifiers                    # find your virtual screen's tagID
betterdisplaycli set -tagID=<id> -connected=on       # after unplugging the monitor
betterdisplaycli set -tagID=<id> -connected=off      # before plugging it back in
```

If the screen layout ever gets confusing, SSH keeps working regardless, so you can always turn the virtual screen off remotely.

---

## 15. Final verification and reboot test

### Re-run the audit

```bash
bash scripts/audit.sh
```

Everything should be green.

### Test from your laptop

```bash
ssh -t <server> 'tmux new -A -s main'   # detach with Ctrl-b then d
open vnc://<server>                      # or a VNC viewer on Windows/Linux
```

### Reboot test

Keep the monitor attached so you can see what happens.

```bash
ssh -t <server> sudo reboot
```

Wait about two minutes, then:

```bash
ssh <server> uptime            # should show it was up for only a few minutes
open vnc://<server>            # should show the desktop, already logged in
```

If both work **without anyone touching the Mac**, unplug the monitor and keyboard. You're done.

If it doesn't come back:

| What you see on the monitor | Cause |
|---|---|
| FileVault unlock screen | FileVault is still on ([step 3](#3-filevault-and-automatic-login)) |
| Login window | Automatic login isn't set ([step 3](#3-filevault-and-automatic-login)) |
| Desktop, but unreachable | Tailscale isn't launching at login, or is logged out ([step 5](#5-tailscale)) |

---

## 16. Daily use

| Task | Command (from your laptop) |
|---|---|
| Start or rejoin your main session | `ssh -t <server> 'tmux new -A -s main'` |
| Detach, leaving everything running | `Ctrl-b` then `d` |
| List sessions | `ssh <server> tmux ls` |
| New window / split | `Ctrl-b c`, `Ctrl-b \|`, `Ctrl-b -` (with the provided config) |
| GUI | `open vnc://<server>` |
| Reboot | `ssh -t <server> sudo reboot` |

Run each agent in its own tmux window or session so you can attach and check on it anytime.

---

## 17. Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `command not found` for Homebrew tools in `ssh <server> 'cmd'` | Non-interactive shells don't read `~/.zprofile`. See [step 10](#10-shell-path-for-non-interactive-ssh). |
| `missing or unsuitable terminal: xterm-…` | The server doesn't know your terminal type. See [step 11](#11-terminal-compatibility-terminfo). |
| `Operation not permitted` over SSH | Turn on "Allow full disk access for remote users" ([step 6](#6-remote-login-ssh)) and pre-grant `sshd-keygen-wrapper` ([step 12](#12-privacy--security-pre-grants)). |
| A tool hangs with no output | It's probably waiting on a GUI permission prompt. Open Screen Sharing and look for a dialog. |
| `Permission denied (publickey)` after hardening | Your key isn't in `~/.ssh/authorized_keys`, or permissions are wrong (`700` folder, `600` file). Fix via Screen Sharing, or remove the hardening file. |
| Git asks for a password or passphrase | Use a passphrase-free machine key and `gh auth setup-git` ([step 13](#13-git-authentication)). |
| `gh auth login` stuck at "Press Enter…" | Press Enter. It only polls for approval after that. |
| Errors about a locked keychain over SSH | Prefer SSH-key-based git over HTTPS + Keychain. Automatic login normally unlocks the login keychain. |
| Short name `<server>` doesn't resolve | Use the full MagicDNS name `<server>.<tailnet>.ts.net`, or check that Tailscale DNS is enabled on the client. |
| Mac doesn't come back after a power cut | Check `pmset -g` shows `autorestart 1`. Leave it unplugged 10+ seconds when testing. |
| Physical monitor blank after display changes | Turn off any virtual display or mirroring over SSH ([step 14](#14-headless-display-size)), or replug the monitor. |

---

## 18. Maintenance

- **Updates:** about once a month, open Screen Sharing → System Settings → General → Software Update, install updates when no agents are running, then re-run the reboot test.
- **Homebrew:** `brew update && brew upgrade`.
- **Audit:** re-run `scripts/audit.sh` after macOS updates. Major updates occasionally reset sharing, update or power settings.
- **Tailscale:** the Standalone app updates itself; check the admin console occasionally to confirm key expiry is still disabled.
- **Disk space:** agents and build caches grow. Check with `df -h` and `du -sh ~/Library/Caches/* | sort -h | tail`.

---

## Security model and trade-offs

This setup prioritizes availability. Be honest with yourself about what you're accepting:

| Choice | Risk | Mitigation |
|---|---|---|
| FileVault off | Someone who steals the Mac can read the disk | Keep it somewhere physically secure; keep secrets in a password manager, not plain files |
| Automatic login | Anyone at the keyboard is logged in as you | Same as above; optionally require a password after the screen saver starts |
| Passphrase-free git key | Anything running as your user can push to your repos | Dedicated key per machine; revoke it alone if needed; consider fine-grained tokens or deploy keys for agents |
| Agents with broad access | An agent mistake can affect your account | Run agents with the narrowest permissions your tools allow; review before pushing to important branches |

Always:

- **Never port-forward SSH (22) or VNC (5900) on your router.** Reach the Mac only through Tailscale or your LAN.
- Consider [Tailscale ACLs](https://tailscale.com/kb/1018/acls) so only your own devices can reach the server.
- Keep the macOS firewall on (**System Settings → Network → Firewall**). Remote Login and Screen Sharing are allowed automatically.
- Keep up with updates, since automatic installs are off.

---

## 20. Undoing everything

| To undo | Do this |
|---|---|
| Power settings | `sudo pmset -a sleep 1 displaysleep 10 disksleep 10 autorestart 0 powernap 1` (or your preferred values) |
| FileVault / automatic login | Turn automatic login off in Users & Groups, then turn FileVault on in Privacy & Security |
| Automatic updates | Turn the options back on in Software Update |
| SSH hardening | `sudo rm /etc/ssh/sshd_config.d/050-hardening.conf` |
| Remote Login / Screen Sharing | Turn them off in General → Sharing |
| Git credentials | `gh auth logout`, delete the key on GitHub, remove `~/.ssh/id_ed25519*` |
| Tailscale | Log out in the app and remove the machine in the admin console |
