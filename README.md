# Mac mini Headless Server, with Rex and Tailscale

Turn a Mac mini (or any Apple silicon Mac) into a **24/7 headless home server** for remote development and autonomous AI coding agents. You work in **[Rex](https://www.superlogical.com/rex/docs/what-is-rex)**, a terminal whose sessions live on the server, reach it over **Tailscale**, and keep **Screen Sharing** as a GUI rescue hatch.

The goal: unplug the monitor and keyboard, and never get locked out by a reboot, a FileVault unlock screen, a surprise macOS update, or a permission popup that nobody is there to click.

This is a variant of [sskarz/mac-mini-headless-server](https://github.com/sskarz/mac-mini-headless-server) by Sanskar Thapa, which uses SSH + tmux. Use that one if you connect from Linux: Rex has apps for Mac, iPhone and iPad, a Windows app in alpha, and no Linux app yet.

## What you get

| | SSH + tmux | Rex + Tailscale (this guide) |
|---|---|---|
| Sessions survive a **reboot** | No | Yes: tabs, panes and history come back, and Claude Code resumes its conversation |
| Login | SSH keys you copy to the server | Your Tailscale account. Nothing to copy. |
| Ways in | SSH and Screen Sharing, through one Tailscale device | Rex and Screen Sharing, through **two separate** Tailscale devices, so one can fix the other |
| From a phone | An SSH app | Rex for iPhone and iPad |
| Seeing which agent needs you | Attach and look | Each tab shows working, waiting, finished or failed |

It assumes **bash** as the login shell and **[mise](https://mise.jdx.dev)** for installing tools at pinned versions.

## Quick start

Open [docs/SETUP_GUIDE.md](docs/SETUP_GUIDE.md) and start at step 0, on the Mac you're setting up, with a monitor attached. Step 1 installs git and mise and gets this repo onto the Mac, so there is nothing to clone first.

From step 2 on, one command reports where the Mac stands. It changes no setting:

```bash
mise run audit
```

If you'd rather be walked through it, [AGENT_PROMPT.md](AGENT_PROMPT.md) is a prompt for an AI coding agent. It needs step 1 done by hand first.

## What's in this repo

| File | What it is |
|---|---|
| [docs/SETUP_GUIDE.md](docs/SETUP_GUIDE.md) | The step-by-step guide, from a fresh Mac to the reboot test |
| [server.toml](server.toml) | What the server should look like: the guide's choices, in one readable file |
| [scripts/audit.py](scripts/audit.py) | A **read-only** check of the Mac against `server.toml` |
| [scripts/test_audit.py](scripts/test_audit.py) | Tests for the audit (`mise run test`) |
| [mise.toml](mise.toml) | Pins the Python the scripts run on, and names the two commands |
| [configs/tailscale-policy.hujson](configs/tailscale-policy.hujson) | Example Tailscale access rules for a tailnet you share with other people |
| [AGENT_PROMPT.md](AGENT_PROMPT.md) | A prompt that has an AI coding agent walk you through the guide safely |

Configuration is TOML wherever the tool allows it. Two files can't be: Tailscale only reads its access rules as HuJSON, and Rex's config is Lua.

## Security trade-offs, up front

This setup deliberately trades some security for availability. The two big ones: **FileVault is off and the Mac logs in by itself**, so anyone who can touch it has your account, and **your Tailscale account is the login**, so whoever controls that account can run anything on the server as you. That is usually fine for a machine in your home. It is not fine for a laptop or a shared space.

Read the full list in the [Security](docs/SETUP_GUIDE.md#18-security-model-and-trade-offs) section before you start.

## Compatibility

For Apple silicon Macs on **macOS 15 or later**, which Rex requires (iOS 26 or later for the iPhone and iPad app). Rex, Tailscale and mise all change quickly: the setting names and commands here were checked against Rex for Mac 1.0.0 (its server reports 0.1.0-preview.25), Tailscale 1.106 and mise 2026.11 in December 2026. If a path in the guide doesn't match exactly, search the app's settings for the setting name, and trust `rex --help` over this guide.

## License

[MIT](LICENSE)
