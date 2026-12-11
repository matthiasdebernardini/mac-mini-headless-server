# Mac mini Headless Server

Turn a Mac mini (or any Apple silicon Mac) into a **24/7 headless home server** for remote development and autonomous AI coding agents, managed over **Tailscale** with **SSH + tmux**, with **Screen Sharing** as a GUI rescue hatch.

The goal: unplug the monitor and keyboard, and never get locked out by a reboot, a FileVault unlock screen, a surprise macOS update, or a privacy permission popup that nobody is there to click.

## What's in this repo

| File | What it is |
|---|---|
| [docs/SETUP_GUIDE.md](docs/SETUP_GUIDE.md) | The full step-by-step guide, from audit to reboot test, with explanations, trade-offs and troubleshooting |
| [AGENT_PROMPT.md](AGENT_PROMPT.md) | A copy-paste prompt for an AI coding agent (Claude Code, Codex, Antigravity, Cursor, etc.) to walk you through the setup safely |
| [scripts/audit.sh](scripts/audit.sh) | A **read-only** script that reports the current state of everything in the checklist |
| [configs/tmux.conf](configs/tmux.conf) | A sensible `~/.tmux.conf` for long-running agent sessions |
| [configs/050-hardening.conf](configs/050-hardening.conf) | An optional SSH hardening drop-in (key-only logins) |

## Quick checklist

Use this as a summary. Each item is explained in the [setup guide](docs/SETUP_GUIDE.md).

**Boot and power**
- [ ] FileVault off (or a deliberate plan for unlocking it remotely)
- [ ] Automatic login enabled for your user
- [ ] Never sleeps: `sleep 0`, `displaysleep 0`, `disksleep 0`
- [ ] Restarts after power loss: `autorestart 1`
- [ ] Power Nap off
- [ ] Automatic macOS update *installs* off

**Remote access**
- [ ] Tailscale installed, starts at login, logged in
- [ ] Tailscale key expiry disabled for this machine
- [ ] Friendly Tailscale machine name (for example `mini`)
- [ ] Remote Login (SSH) on, limited to your user, full disk access for remote users on
- [ ] SSH key login works from your laptop
- [ ] (Optional) Password SSH logins disabled
- [ ] Screen Sharing on, Remote Management off, VNC password set if you use non-Apple clients

**Developer environment**
- [ ] Xcode Command Line Tools
- [ ] Homebrew, on `PATH` for non-interactive SSH commands (`~/.zshenv`)
- [ ] tmux with a config
- [ ] Your terminal's terminfo installed on the server (Ghostty, kitty, WezTerm, etc.)
- [ ] Privacy & Security pre-grants: Developer Tools and Full Disk Access
- [ ] Git authentication that never prompts (GitHub CLI + a machine-specific SSH key)

**Headless display (optional)**
- [ ] A sensible screen size for Screen Sharing with no monitor attached (virtual display or HDMI dummy plug)

**Verification**
- [ ] `scripts/audit.sh` all green
- [ ] SSH, tmux and Screen Sharing tested from another device
- [ ] Reboot test passes with nobody touching the Mac
- [ ] Unplug the monitor and keyboard

## Quick start

On the Mac you're setting up:

```bash
git clone https://github.com/sskarz/mac-mini-headless-server.git
cd mac-mini-headless-server
bash scripts/audit.sh
```

Then follow [docs/SETUP_GUIDE.md](docs/SETUP_GUIDE.md), or paste [AGENT_PROMPT.md](AGENT_PROMPT.md) into your AI coding agent of choice running on that Mac.

## Security trade-offs, up front

This setup deliberately trades some security for availability:

- **FileVault off + automatic login** means anyone with physical access to the Mac has full access to your account. That is usually fine for a machine in your home; it is not fine for a laptop or a shared space.
- **Passphrase-free SSH key for git** means anything running as your user can push to your repositories. Use a key dedicated to this machine so you can revoke it alone.
- **Never expose SSH or VNC to the internet.** Everything here assumes access only over Tailscale (or your LAN).

Read the [Security](docs/SETUP_GUIDE.md#security-model-and-trade-offs) section before you start.

## Compatibility

Written for Apple silicon Macs on recent macOS (Sonoma 14 and later; tested on current releases). System Settings labels move around between macOS versions. If a path in the guide doesn't match exactly, search System Settings for the setting name.

## Contributing

Corrections and improvements are welcome. Open an issue or a pull request, especially if a System Settings path has changed in a newer macOS release.

## License

[MIT](LICENSE)
