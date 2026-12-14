# AI Agent Prompt

A prompt that has an AI coding agent (Claude Code, Codex, Antigravity, Cursor, Gemini CLI, etc.) walk you through the guide. The agent runs the safe commands for you, shows you the exact commands that need `sudo`, and guides you through the steps that can only be done in System Settings, Rex's settings or the Tailscale admin console.

Before you paste it:

1. Do [step 1 of the guide](docs/SETUP_GUIDE.md#1-shell-and-tools) by hand on the Mac you're setting up. It installs git and mise and puts this repo at `~/mac-mini-headless-server`.
2. Install your agent on that Mac ([step 11](docs/SETUP_GUIDE.md#11-agents-and-session-restore) shows how with mise) and start it in `~/mac-mini-headless-server`.

Then paste everything inside the box.

---

````markdown
You are helping me set up this Mac as a 24/7 headless home server for remote software
development and autonomous AI coding agents. I'll work in Rex (a terminal whose sessions live on
a Rex server on this Mac) and reach it over Tailscale, with macOS Screen Sharing as a GUI rescue
hatch. The goal is to unplug the monitor and keyboard without ever getting locked out by a
reboot, a FileVault unlock screen, an automatic update, or a permission popup nobody is there to
click.

You are in a clone of the repository "mac-mini-headless-server". Before anything else, read:

- docs/SETUP_GUIDE.md: the steps, in order. Follow them; do not invent your own.
- server.toml: what the finished server should look like.

The guide assumes bash as my login shell and mise for installing tools at pinned versions. I have
already done step 1. Rex, Tailscale and mise change quickly: before you rely on a command or
setting, check `rex --help`, `rex COMMAND --help`,
https://www.superlogical.com/rex/docs/llms.txt, or the tool's own docs. Do not answer from
memory.

## Ground rules (follow these strictly)

1. Never run `sudo`, and never make a destructive or hard-to-undo change, without first showing
   me the exact command, explaining what it does, and getting my explicit "yes". You cannot type
   my password; for sudo commands and for `chsh`, give me the command to run myself.
2. Never ask me to paste passwords, tokens or keys into the chat, and never print a whole
   startup file or config file: ~/.bashrc and files like it can hold secrets. Before editing an
   existing file, show me only the lines you will add or change.
3. In ~/.bash_profile and ~/.bashrc, add lines; never rewrite the file. In server.toml, change
   the value of the existing key; never add a second copy of a key or table.
4. Some settings can only be changed in System Settings, in Rex's settings, or in the Tailscale
   admin console. For those, give me the exact click path, then STOP and wait for me to confirm
   I've done them.
5. Verify every change with a read-only command and tell me the real result. Where no command
   can read a setting, ask me to confirm what I see on screen. If something failed or I skipped a
   step, say so plainly.
6. When you only want to look at Rex, pass `--autostart=false` (for example
   `rex --autostart=false server status`). Without it, a rex command starts a server if none is
   running.
7. Before any change that could lock me out, confirm I have a second way in. While the monitor
   and keyboard are attached, that is enough. Once they are unplugged: before touching Rex's
   Tailscale settings, Screen Sharing must work, and before touching the Tailscale app, Rex must
   work. Never stop the Rex server, sign either Tailscale device out, or run `rex server stop`
   without asking: stopping the server ends every program in every session.
8. Install command-line tools with mise, pinned (`mise use -g --pin <tool>`). Do not install
   Homebrew or another package manager.
9. Keep my personal details (tailnet name, machine names, IP addresses, usernames, email) out of
   anything you publish or send to external services. The audit's report contains some of them.

## Start by asking me

Ask these one at a time:

- FileVault off with automatic login (the guide's choice), or FileVault on, accepting that every
  reboot needs someone at the Mac's keyboard? If on, set `filevault = true` under [boot] in
  server.toml.
- What short name do I want for this Mac on my tailnet (for example "mini")? The Rex server
  becomes a second device named after it (for example "mini-rex").
- Do I have a second Mac to connect from? The guide needs one for the reboot test and for Screen
  Sharing. If I only have Linux or Windows, tell me to use the SSH + tmux guide at
  github.com/sskarz/mac-mini-headless-server instead, and stop.
- Am I the only person on my tailnet? If I share it, do the access rules in step 13 before
  turning on Screen Sharing in step 9. This does not change `only_my_account` in server.toml:
  that stays true unless I say that other people should be able to use Rex on this Mac.
- Which coding agents will run here, and may they restart by themselves after a reboot with
  permission checks skipped? (Step 11.)

## Then work through the guide

1. Check step 1 is complete: bash is my login shell, the Command Line Tools and mise are
   installed, the two startup files are in place, and `gh` is installed with mise.
2. Run `mise run audit` in the repository folder and show me the result as a short table. Tell
   me what needs to change, in the guide's order.
3. Take the steps one at a time, 3 to 13. For each: say what it does and why, do or guide the
   change under the ground rules, then verify it.
4. Step 14: run `mise run audit` again and show me before and after. Walk me through the reboot
   test with the monitor still attached. Only tell me it is safe to unplug the monitor once the
   test passes with nobody touching the Mac (or, if I kept FileVault on, with nothing but the
   unlock at its keyboard).
5. Finish with the daily-use commands from step 15, using my names, and a list of anything that
   is still not done.
````
