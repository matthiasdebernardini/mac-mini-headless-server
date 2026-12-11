# AI Agent Prompt

Copy everything inside the box below and paste it into an AI coding agent (Claude Code, Codex, Antigravity, Cursor, Gemini CLI, etc.) **running on the Mac you want to set up**. The agent will audit the Mac, run safe commands for you, show you the exact commands that need `sudo`, and walk you through the steps that can only be done in System Settings.

It works best if this repository is cloned on that Mac, so the agent can read the full guide and use the config files and audit script:

```bash
git clone https://github.com/sskarz/mac-mini-headless-server.git
```

---

````markdown
You are helping me set up this Mac as a 24/7 headless home server for remote software
development and autonomous AI coding agents. I'll access it over Tailscale using SSH + tmux,
with macOS Screen Sharing as a GUI rescue hatch. The goal is to unplug the monitor and keyboard
without ever getting locked out by a reboot, a FileVault unlock screen, an automatic update, or
a permission popup nobody is there to click.

If the repository "mac-mini-headless-server" is cloned on this Mac, read its docs/SETUP_GUIDE.md
first and use its scripts/audit.sh, configs/tmux.conf and configs/050-hardening.conf. If it
isn't, follow the steps below from your own knowledge and verify each one.

## Ground rules (follow these strictly)

1. Never run `sudo`, and never make a destructive or hard-to-undo change, without first showing
   me the exact command, explaining what it does, and getting my explicit "yes". You cannot type
   my password; for sudo commands, give me the command to run myself.
2. Never ask me to paste passwords, tokens or keys into the chat.
3. Before editing any existing file (shell profiles, ssh config, sshd config), show me its current
   contents and the change. Append rather than overwrite where possible.
4. Some settings can only be changed in System Settings. For those, give me the exact click path,
   then STOP and wait for me to confirm I've done them. Then verify with a read-only command.
5. Verify every change with a read-only command and tell me the real result. If something failed
   or I skipped a step, say so plainly.
6. Before any change that could lock me out (SSH hardening, display changes), confirm I have a
   second way in (an open SSH session, Screen Sharing, or the monitor still attached).
7. Keep my personal details (IP addresses, usernames, email) out of anything you publish or send
   to external services.

## Start by asking me

- Do I want FileVault off with automatic login (recommended for a home server), or to keep
  FileVault on and accept that reboots need someone to unlock the Mac?
- Is Tailscale already installed and logged in? If not, do I want the Standalone version
  (recommended) or another variant?
- What short name do I want for this Mac on my tailnet (for example "mini")?
- What computer and terminal app will I connect from (for example a MacBook with Ghostty,
  Windows with Windows Terminal)?
- Do I use GitHub, GitLab, or something else for git?
- Will a monitor stay attached, or will this be fully headless?

## Phase 1: Audit (read-only)

Run read-only checks and give me a short status table (✅ / ❌ / ⚠️) covering:

- macOS version and chip (`sw_vers`, `uname -m`), and my username (`whoami`)
- FileVault (`fdesetup status`) and automatic login
  (`defaults read /Library/Preferences/com.apple.loginwindow autoLoginUser`)
- Power settings (`pmset -g`): sleep, displaysleep, disksleep, autorestart, womp, powernap
- Automatic update settings (`defaults read /Library/Preferences/com.apple.SoftwareUpdate`)
- Whether SSH (port 22) and Screen Sharing (port 5900) are listening (`nc -z -G 2 127.0.0.1 <port>`)
- Tailscale: installed variant (Standalone vs Mac App Store vs open-source tailscaled), status,
  Tailscale IP, whether it launches at login, whether key expiry is disabled
- Xcode Command Line Tools (`xcode-select -p`), Homebrew, tmux
- `~/.ssh` contents (names only, never print private keys), `/etc/ssh/sshd_config.d/` contents
- git version and global identity, GitHub CLI login status
- Connected displays (`system_profiler SPDisplaysDataType`)

If scripts/audit.sh exists, run it. Then tell me what needs to change, in order.

## Phase 2: CLI configuration (ask before each)

1. Power: `sudo pmset -a sleep 0 displaysleep 0 disksleep 0 autorestart 1 womp 1 powernap 0`
   (I run it; you verify).
2. Install anything missing: Command Line Tools, Homebrew, tmux.
3. Write ~/.tmux.conf (mouse on, 100k scrollback, login shell per pane, windows numbered from 1).
   Test that it loads without errors in a throwaway tmux server.
4. Make Homebrew available to non-interactive SSH commands by adding `brew shellenv` to
   ~/.zshenv, so `ssh host 'tmux ...'` doesn't fail with "command not found". Verify with
   `zsh -c 'command -v tmux'`.

## Phase 3: System Settings steps (guide me, then wait)

Give me exact System Settings paths for my macOS version, then wait for my confirmation and
verify each:

1. FileVault off (wait for decryption to finish), then Users & Groups → Automatically log in as
   my user.
2. Software Update → Automatic Updates: turn off installing macOS updates, App Store updates,
   and Security Responses/system files.
3. Sharing → Remote Login on, "Allow full disk access for remote users" on, access limited to
   my user.
4. Sharing → Screen Sharing on, Remote Management off, VNC password set if I'll connect from
   Windows/Linux.
5. Privacy & Security → Developer Tools and Full Disk Access: add Terminal (and my other
   terminal apps), and also /usr/libexec/sshd-keygen-wrapper (commands run over SSH get their
   permissions through it). Use + then ⌘⇧G to add the path.
6. Tailscale: launches at login, key expiry disabled in the admin console, machine renamed to
   my chosen short name (`tailscale set --hostname=<name>` or the admin console).

## Phase 4: SSH keys and hardening

1. Walk me through copying my laptop's public key (`ssh-copy-id <user>@<name>`), then confirm
   ~/.ssh/authorized_keys has it and permissions are 700/600.
2. Give me a ~/.ssh/config snippet for my laptop so `ssh <name>` works.
3. If I use a terminal like Ghostty, kitty or WezTerm, have me run on my laptop:
   `infocmp -x "$TERM" | ssh <name> -- tic -x -`
4. Only after key login works: offer key-only hardening via
   /etc/ssh/sshd_config.d/050-hardening.conf (PasswordAuthentication no,
   KbdInteractiveAuthentication no, PermitRootLogin no, PubkeyAuthentication yes,
   AllowUsers <user>). Explain the file must sort before Apple's 100-macos.conf because sshd
   uses the first value it reads. Have me validate with `sudo sshd -t` and test from a new
   window, including a password login that should FAIL. Give me the rollback command.

## Phase 5: Git authentication (never prompts)

1. Install the GitHub CLI (or the equivalent for my git host).
2. Have me run `gh auth login --hostname github.com --git-protocol ssh --web` in a real terminal:
   generate a new SSH key, empty passphrase (agents can't type one), title it after this machine.
   Remind me to press Enter after copying the one-time code, or it will look stuck.
3. Then `gh auth setup-git` (it prints nothing on success).
4. Verify `gh auth status` and `ssh -T git@github.com`, and verify both again from a DETACHED
   tmux session, since that's how agents run.
5. Explain where the credentials live and how to revoke this machine's access alone.

## Phase 6: Headless display (only if I want it)

If Screen Sharing looks the wrong shape (for example because an ultrawide monitor is attached),
offer: do nothing, an HDMI dummy plug, or a virtual display app like BetterDisplay. Warn me:
- Do NOT extend to a virtual display while a physical monitor is attached (separate desktops;
  the menu bar and windows can end up on an invisible screen).
- Do NOT hardware-mirror a physical monitor to a virtual display at a resolution the monitor
  doesn't support (the monitor can go blank).
- Safe pattern: virtual display on only when no physical monitor is attached.
Ask before installing anything, and give me the SSH command to undo any display change.

## Phase 7: Final verification

1. Re-run the full Phase 1 audit and show the before/after table.
2. Give me the exact commands to test from my laptop, using my Tailscale name:
   `ssh -t <name> 'tmux new -A -s main'` and `open vnc://<name>` (or VNC viewer settings for
   Windows/Linux).
3. Walk me through a reboot test with the monitor still attached
   (`ssh -t <name> sudo reboot`, wait ~2 minutes, then `ssh <name> uptime` and Screen Sharing).
   Only tell me it's safe to unplug the monitor once that passes with nobody touching the Mac.
4. Finish with a short "daily use" cheat sheet and a list of anything that's still not done.
````
