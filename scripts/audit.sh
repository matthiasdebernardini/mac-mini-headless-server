#!/usr/bin/env bash
# Read-only audit for a headless Mac server.
# Changes nothing and needs no sudo. Usage: bash scripts/audit.sh
#
# Output: ✅ ready, ❌ needs fixing, ⚠️ check manually.
# Note: the report includes this machine's Tailscale IP and username.
# Remove those before sharing the output publicly.

set -u

PASS="✅"; FAIL="❌"; WARN="⚠️ "
fails=0

row() { printf "%s  %-40s %s\n" "$1" "$2" "$3"; [ "$1" = "$FAIL" ] && fails=$((fails + 1)); return 0; }
section() { printf "\n== %s\n" "$1"; }

pm() { pmset -g 2>/dev/null | awk -v k="$1" '$1 == k { print $2; exit }'; }
port_open() { nc -z -G 2 127.0.0.1 "$1" >/dev/null 2>&1; }

echo "Headless Mac server audit (read-only)"
echo "macOS $(sw_vers -productVersion 2>/dev/null) on $(uname -m), user: $(whoami)"

# ---------------------------------------------------------------- Boot & power
section "Boot and power"

fv=$(fdesetup status 2>/dev/null)
case "$fv" in
  *"is Off"*)  row "$PASS" "FileVault" "Off" ;;
  *"Decryption in progress"*) row "$WARN" "FileVault" "Decrypting, wait for it to finish" ;;
  *)           row "$FAIL" "FileVault" "${fv:-unknown} (reboots will stop at the unlock screen)" ;;
esac

al=$(defaults read /Library/Preferences/com.apple.loginwindow autoLoginUser 2>/dev/null)
if [ -n "$al" ]; then row "$PASS" "Automatic login" "$al"
else row "$FAIL" "Automatic login" "Not set"; fi

check_pm() { # key wanted description
  local v; v=$(pm "$1")
  if [ "$v" = "$2" ]; then row "$PASS" "$3 ($1)" "$v"
  else row "$FAIL" "$3 ($1)" "${v:-missing}, want $2"; fi
}
check_pm sleep        0 "Never sleep"
check_pm displaysleep 0 "Display never sleeps"
check_pm disksleep    0 "Disks never sleep"
check_pm autorestart  1 "Restart after power loss"
check_pm womp         1 "Wake for network"
check_pm powernap     0 "Power Nap off"

su=/Library/Preferences/com.apple.SoftwareUpdate
check_upd() { # key description
  local v; v=$(defaults read "$su" "$1" 2>/dev/null)
  if [ "$v" = "0" ]; then row "$PASS" "$2" "Off"
  else row "$FAIL" "$2" "${v:-default (on)}"; fi
}
check_upd AutomaticallyInstallMacOSUpdates "Auto-install macOS updates"
check_upd CriticalUpdateInstall            "Auto-install security responses"
check_upd ConfigDataInstall                "Auto-install system data files"

# ---------------------------------------------------------------- Remote access
section "Remote access"

if port_open 22; then row "$PASS" "Remote Login (SSH)" "Listening on port 22"
else row "$FAIL" "Remote Login (SSH)" "Not listening"; fi

if port_open 5900; then row "$PASS" "Screen Sharing" "Listening on port 5900"
else row "$FAIL" "Screen Sharing" "Not listening"; fi

if pgrep -x ARDAgent >/dev/null 2>&1; then row "$WARN" "Remote Management" "ARDAgent running, turn Remote Management off"
else row "$PASS" "Remote Management" "Off"; fi

if [ -s "$HOME/.ssh/authorized_keys" ]; then
  n=$(grep -cE '^(ssh-|ecdsa-|sk-)' "$HOME/.ssh/authorized_keys")
  row "$PASS" "SSH authorized_keys" "$n key(s)"
else row "$FAIL" "SSH authorized_keys" "Empty or missing"; fi

perm=$(stat -f %Lp "$HOME/.ssh" 2>/dev/null)
[ -n "$perm" ] && { [ "$perm" = "700" ] && row "$PASS" "~/.ssh permissions" "700" || row "$FAIL" "~/.ssh permissions" "$perm, want 700"; }

hard=$(grep -lsE '^\s*PasswordAuthentication\s+no' /etc/ssh/sshd_config.d/*.conf 2>/dev/null | head -1)
if [ -n "$hard" ]; then row "$PASS" "SSH key-only logins" "$(basename "$hard")"
else row "$WARN" "SSH key-only logins" "Not configured (optional)"; fi

# Tailscale
TS=""
if command -v tailscale >/dev/null 2>&1; then TS=$(command -v tailscale)
elif [ -x /Applications/Tailscale.app/Contents/MacOS/Tailscale ]; then TS=/Applications/Tailscale.app/Contents/MacOS/Tailscale; fi

if [ -d /Applications/Tailscale.app ]; then
  if [ -d /Applications/Tailscale.app/Contents/_MASReceipt ]; then variant="Mac App Store"; else variant="Standalone"; fi
  row "$PASS" "Tailscale app" "$variant"
elif [ -n "$TS" ]; then row "$PASS" "Tailscale" "CLI ($TS)"
else row "$FAIL" "Tailscale" "Not installed"; fi

if [ -n "$TS" ]; then
  json=$("$TS" status --json 2>/dev/null)
  if [ -n "$json" ]; then
    echo "$json" | /usr/bin/python3 -c '
import json, sys
s = json.load(sys.stdin)
me = s.get("Self", {})
state = s.get("BackendState", "?")
ip = (me.get("TailscaleIPs") or ["?"])[0]
name = (me.get("DNSName") or "?").rstrip(".")
exp = me.get("KeyExpiry")
mark = "\u2705" if state == "Running" else "\u274c"
print("%s  %-40s %s, %s, %s" % (mark, "Tailscale state", state, ip, name))
if exp:
    print("%s  %-40s %s" % ("\u26a0\ufe0f ", "Tailscale key expiry", "expires " + exp + " (disable it in the admin console)"))
else:
    print("%s  %-40s %s" % ("\u2705", "Tailscale key expiry", "Disabled"))
' 2>/dev/null || row "$WARN" "Tailscale status" "Could not read status"
  else row "$FAIL" "Tailscale status" "Not running or not logged in"; fi
fi

li=$(osascript -e 'tell application "System Events" to get the name of every login item' 2>/dev/null)
case "$li" in
  *Tailscale*) row "$PASS" "Tailscale launches at login" "Yes" ;;
  "") row "$WARN" "Tailscale launches at login" "Couldn't read login items, check Tailscale settings" ;;
  *)  row "$WARN" "Tailscale launches at login" "Not in login items, check Tailscale settings" ;;
esac

# ---------------------------------------------------------------- Dev tools
section "Developer tools"

if xcode-select -p >/dev/null 2>&1; then row "$PASS" "Command Line Tools" "$(xcode-select -p)"
else row "$FAIL" "Command Line Tools" "Not installed (xcode-select --install)"; fi

BREW=$(command -v brew || ls /opt/homebrew/bin/brew /usr/local/bin/brew 2>/dev/null | head -1)
if [ -n "$BREW" ]; then row "$PASS" "Homebrew" "$("$BREW" --version 2>/dev/null | head -1)"
else row "$FAIL" "Homebrew" "Not installed"; fi

TMUX_BIN=$(command -v tmux || ls /opt/homebrew/bin/tmux /usr/local/bin/tmux 2>/dev/null | head -1)
if [ -n "$TMUX_BIN" ]; then row "$PASS" "tmux" "$("$TMUX_BIN" -V)"
else row "$FAIL" "tmux" "Not installed (brew install tmux)"; fi

[ -f "$HOME/.tmux.conf" ] && row "$PASS" "~/.tmux.conf" "Present" || row "$WARN" "~/.tmux.conf" "Missing (see configs/tmux.conf)"

# Simulate a non-interactive SSH command shell: only ~/.zshenv is read.
if env -i HOME="$HOME" PATH=/usr/bin:/bin:/usr/sbin:/sbin /bin/zsh -c 'command -v tmux' >/dev/null 2>&1; then
  row "$PASS" "tmux on PATH for 'ssh host cmd'" "Yes"
else row "$FAIL" "tmux on PATH for 'ssh host cmd'" "No, add brew shellenv to ~/.zshenv"; fi

# ---------------------------------------------------------------- Git
section "Git"

gn=$(git config --global user.name 2>/dev/null); ge=$(git config --global user.email 2>/dev/null)
if [ -n "$gn" ] && [ -n "$ge" ]; then row "$PASS" "git identity" "Set"
else row "$WARN" "git identity" "user.name / user.email not set"; fi

if command -v gh >/dev/null 2>&1; then
  if gh auth status >/dev/null 2>&1; then row "$PASS" "GitHub CLI" "Logged in"
  else row "$WARN" "GitHub CLI" "Installed, not logged in"; fi
else row "$WARN" "GitHub CLI" "Not installed (optional)"; fi

gh_ssh=$(ssh -o BatchMode=yes -o ConnectTimeout=5 -o StrictHostKeyChecking=accept-new -T git@github.com 2>&1)
case "$gh_ssh" in
  *"successfully authenticated"*) row "$PASS" "GitHub over SSH, no prompts" "Works" ;;
  *) row "$WARN" "GitHub over SSH, no prompts" "Not working (skip if you don't use GitHub)" ;;
esac

# ---------------------------------------------------------------- Display
section "Display"
system_profiler SPDisplaysDataType 2>/dev/null | awk '
  /^ {8}[^ ].*:$/ && seen { name=$0; sub(/^ +/, "", name); sub(/:$/, "", name) }
  /Displays:/ { seen=1 }
  /UI Looks like:/ && name { sub(/^ +UI Looks like: /, ""); printf "ℹ️   %-40s %s\n", name, $0 }
'

# ---------------------------------------------------------------- Manual checks
section "Check manually (can't be read without admin rights)"
echo "⚠️   Remote Login: \"Allow full disk access for remote users\" is on"
echo "⚠️   Privacy & Security → Developer Tools and Full Disk Access include your terminal"
echo "     and /usr/libexec/sshd-keygen-wrapper"
echo "⚠️   Reboot test passes with nobody touching the Mac"

echo
if [ "$fails" -eq 0 ]; then echo "No ❌ items. Run the reboot test next."
else echo "$fails item(s) need fixing. See docs/SETUP_GUIDE.md."; fi
