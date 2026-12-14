#!/usr/bin/env python3
"""Read-only audit of a headless Mac server running Rex and Tailscale.

Compares this Mac against server.toml and prints one row per setting. It
changes no setting and writes no file. Three checks do more than read a value:

- It starts your login shell once to read its PATH. That runs your shell's
  startup files, the same as opening a terminal tab.
- It asks Rex to check its config file (rex config check), which loads
  ~/.config/rex/init.lua.
- It connects to ports 5900 and 22 on this Mac itself, to see whether
  Screen Sharing and Remote Login answer.
"""
from __future__ import annotations

import sys

# Checked before importing tomllib so that an old system Python explains
# itself instead of failing on an import error.
if sys.version_info < (3, 11):
    print("Needs Python 3.11 or later. Run it with: mise run audit", file=sys.stderr)
    sys.exit(2)

import json
import os
import plistlib
import pwd
import shutil
import socket
import subprocess
import tomllib
from pathlib import Path

CONFIG_PATH = Path(__file__).resolve().parent.parent / "server.toml"

PASS = "✅"
FAIL = "❌"
WARN = "⚠️ "
INFO = "ℹ️ "

GUIDE_STEPS = {
    1: "Shell and tools",
    3: "Power settings",
    4: "FileVault and automatic login",
    5: "Automatic updates",
    6: "Tailscale on the Mac",
    7: "Rex on the Mac",
    9: "Screen Sharing",
    10: "Privacy & Security permissions",
    11: "Agents and session restore",
    12: "Git authentication",
    14: "Reboot test",
}

USAGE = (
    "Usage: mise run audit\n"
    "It takes no options. It checks this Mac against server.toml and changes nothing."
)

POWER_LABELS = {
    "sleep": "System sleep",
    "displaysleep": "Display sleep",
    "disksleep": "Disk sleep",
    "autorestart": "Restart after power loss",
    "womp": "Wake for network",
    "powernap": "Power Nap",
}

UPDATE_KEYS = {
    "install_macos": ("AutomaticallyInstallMacOSUpdates", "Install macOS updates"),
    "install_security_updates": ("CriticalUpdateInstall", "Install security updates"),
    "install_system_files": ("ConfigDataInstall", "Install system data files"),
}

# None means any key with an integer value, since pmset has many settings.
SCHEMA = {
    "boot": {"filevault": bool},
    "power": None,
    "updates": {key: bool for key in UPDATE_KEYS},
    "sharing": {"remote_login": bool},
    "rex": {"only_my_account": bool},
}

# Rows in [power] and [updates] are optional; these decide how checks behave.
REQUIRED = [
    ("boot", "filevault"),
    ("sharing", "remote_login"),
    ("rex", "only_my_account"),
]

TAILSCALE_APP = "/Applications/Tailscale.app"
TAILSCALE_APP_BINARY = TAILSCALE_APP + "/Contents/MacOS/Tailscale"
REX_PLIST = "/Applications/Rex.app/Contents/Info.plist"
REX_BUNDLED = (
    "Library/Application Support/com.superlogical.rex/RexServer/Versions/Current/"
    "Rex Server.app/Contents/MacOS/rex"
)
PATH_PROBE = 'printf "\\n__PATH__%s\\n" "$PATH"'


def check_by_hand(config):
    if config["boot"]["filevault"]:
        reboot = "The reboot test passes once someone has unlocked the Mac (step 14)"
    else:
        reboot = "The reboot test passes with nobody touching the Mac (step 14)"
    return [
        'Rex, Settings, General, Startup: "Open Rex at login" is on (step 7)',
        "Rex, Settings, General, App Version: updates don't install on their own (step 7)",
        "git push works without a prompt, in a new Rex tab (step 12)",
        reboot,
    ]


def step(n):
    # A KeyError here means a message points at a step the guide doesn't have.
    GUIDE_STEPS[n]
    return f"step {n}"


class ConfigError(Exception):
    pass


class Mac:
    """Everything that touches the machine, so tests can swap in a fake."""

    def __init__(self):
        entry = pwd.getpwuid(os.getuid())
        self.user = entry.pw_name
        self.home = entry.pw_dir

    def run(self, argv, timeout=10, env=None):
        # stderr is dropped because warnings printed there would otherwise
        # end up inside the JSON and version strings the checks parse.
        try:
            done = subprocess.run(
                argv,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                errors="replace",
                timeout=timeout,
                env=env,
            )
        except subprocess.TimeoutExpired:
            return 124, ""
        except OSError:
            return 127, ""
        return done.returncode, done.stdout

    def which(self, name):
        return shutil.which(name)

    def exists(self, path):
        return os.path.exists(path)

    def is_dir(self, path):
        return os.path.isdir(path)

    def read_plist(self, path):
        # A damaged plist can raise more than the documented errors, and an
        # unreadable app should give a row, not a traceback.
        try:
            with open(path, "rb") as f:
                data = plistlib.load(f)
        except Exception:
            return None
        return data if isinstance(data, dict) else None

    def port_open(self, port):
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=2):
                return True
        except OSError:
            return False


def parse_config(text):
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as err:
        raise ConfigError(f"server.toml: {err}") from None
    for table, value in data.items():
        if table not in SCHEMA:
            if isinstance(value, dict):
                raise ConfigError(f"server.toml: unknown table [{table}]")
            raise ConfigError(f"server.toml: unknown key {table}")
        if not isinstance(value, dict):
            raise ConfigError(f"server.toml: [{table}] should be a table")
        keys = SCHEMA[table]
        for key, item in value.items():
            if keys is None:
                # bool is a subclass of int, and `sleep = true` is a mistake.
                if not isinstance(item, int) or isinstance(item, bool):
                    raise ConfigError(f"server.toml: [{table}] {key} should be a whole number")
                continue
            if key not in keys:
                raise ConfigError(f"server.toml: unknown key [{table}] {key}")
            if not isinstance(item, keys[key]):
                raise ConfigError(f"server.toml: [{table}] {key} should be true or false")
    for table, key in REQUIRED:
        if key not in data.get(table, {}):
            raise ConfigError(f"server.toml: missing key [{table}] {key}")
    return data


def load_config(path):
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise ConfigError(f"server.toml: not found at {path}") from None
    except (OSError, UnicodeDecodeError) as err:
        raise ConfigError(f"server.toml: can't read it ({err})") from None
    return parse_config(text)


def parse_json(text):
    try:
        value = json.loads(text)
    except ValueError:
        return None
    return value if isinstance(value, dict) else None


def no_dot(name):
    return name.rstrip(".") if isinstance(name, str) else ""


def shown_path(mac, path):
    return "~" + path[len(mac.home):] if path.startswith(mac.home + "/") else path


def key_expiry_row(label, expiry, fix):
    if not expiry:
        return (PASS, label, "Disabled")
    if isinstance(expiry, str):
        return (FAIL, label, f"Expires {expiry[:10]} ({fix})")
    return (WARN, label, "Couldn't read it")


def check_boot(mac, config):
    rows = []
    want_fv = config["boot"]["filevault"]
    _, out = mac.run(["fdesetup", "status"])
    # Checked first because the status line next to it can say On or Off.
    if "Decryption in progress" in out:
        fv = "decrypting"
    elif "FileVault is Off" in out:
        fv = "off"
    elif "FileVault is On" in out:
        fv = "on"
    else:
        fv = "unknown"
    if want_fv:
        if fv == "on":
            rows.append((PASS, "FileVault", "On (your choice: every reboot needs someone at the Mac)"))
        elif fv in ("off", "decrypting"):
            rows.append((FAIL, "FileVault", f"Off, server.toml wants it on ({step(4)})"))
        else:
            rows.append((WARN, "FileVault", "Couldn't read it"))
    else:
        if fv == "off":
            rows.append((PASS, "FileVault", "Off"))
        elif fv == "decrypting":
            rows.append((WARN, "FileVault", "Decrypting. Wait for it to finish"))
        elif fv == "on":
            rows.append((FAIL, "FileVault", "On. A reboot stops at the unlock screen until "
                                            f"someone types the password ({step(4)})"))
        else:
            rows.append((WARN, "FileVault", "Couldn't read it"))

    if want_fv:
        rows.append((INFO, "Automatic login", "Not available while FileVault is on"))
    else:
        code, out = mac.run(["defaults", "read", "/Library/Preferences/com.apple.loginwindow",
                             "autoLoginUser"])
        who = out.strip() if code == 0 else ""
        if not who:
            rows.append((FAIL, "Automatic login", f"Not set ({step(4)})"))
        elif who == mac.user:
            rows.append((PASS, "Automatic login", who))
        else:
            rows.append((FAIL, "Automatic login", f"Set to {who}, but you are {mac.user}. "
                                                  f"Rex and Tailscale start for the user who logs in ({step(4)})"))

    power = config.get("power", {})
    if power:
        code, out = mac.run(["pmset", "-g"])
        if code != 0:
            rows.append((WARN, "Power settings", "Couldn't read them"))
        else:
            current = {}
            for line in out.splitlines():
                tokens = line.split()
                if len(tokens) >= 2:
                    current.setdefault(tokens[0], tokens[1])
            for key, wanted in power.items():
                label = f"{POWER_LABELS[key]} ({key})" if key in POWER_LABELS else key
                value = current.get(key)
                if value is None:
                    rows.append((WARN, label, "pmset doesn't list it on this Mac"))
                elif value == str(wanted):
                    rows.append((PASS, label, value))
                else:
                    rows.append((FAIL, label, f"{value}, want {wanted} ({step(3)})"))

    for key, wanted in config.get("updates", {}).items():
        pref, label = UPDATE_KEYS[key]
        code, out = mac.run(["defaults", "read", "/Library/Preferences/com.apple.SoftwareUpdate", pref])
        # The key is absent until someone changes the setting, and macOS's
        # default differs between versions, so absent means unknown.
        value = out.strip() if code == 0 else ""
        if value not in ("0", "1"):
            rows.append((WARN, label, f"macOS hasn't recorded a choice. Set it in Software Update ({step(5)})"))
            continue
        on = value == "1"
        if on == wanted:
            rows.append((PASS, label, "On" if on else "Off"))
        else:
            rows.append((FAIL, label, f"On, want off ({step(5)})" if on else f"Off, want on ({step(5)})"))
    return rows


def check_tailscale(mac):
    """Returns the rows and the parsed status when Tailscale is running, which the Rex checks reuse."""
    rows = []
    on_path = mac.which("tailscale")
    binary = on_path
    if binary is None and mac.exists(TAILSCALE_APP_BINARY):
        binary = TAILSCALE_APP_BINARY
    if mac.is_dir(TAILSCALE_APP):
        if mac.is_dir(TAILSCALE_APP + "/Contents/_MASReceipt"):
            build = "app store"
            rows.append((WARN, "Tailscale app", "Mac App Store build (Standalone is recommended)"))
        else:
            build = "standalone"
            rows.append((PASS, "Tailscale app", "Standalone"))
        if on_path:
            rows.append((PASS, "tailscale command", shown_path(mac, on_path)))
        else:
            rows.append((FAIL, "tailscale command", f"Not on PATH (Tailscale Settings, CLI integration, {step(6)})"))
    elif binary:
        build = "command line"
        rows.append((PASS, "Tailscale app", f"Command line only ({binary})"))
    else:
        rows.append((FAIL, "Tailscale app", f"Not installed ({step(6)})"))
        return rows, None

    status = None
    if binary:
        # The app's own binary can open the app instead of answering when no
        # terminal is attached. TAILSCALE_BE_CLI=1 forces command-line mode.
        code, out = mac.run(["/usr/bin/env", "TAILSCALE_BE_CLI=1", binary, "status", "--json"])
        if code == 0:
            status = parse_json(out)
    running = False
    if status is None:
        rows.append((FAIL, "Tailscale state", f"Not running or not signed in ({step(6)})"))
    elif status.get("BackendState") != "Running":
        # A signed-out or stopped Tailscale has no key or certificates to report.
        rows.append((FAIL, "Tailscale state", f"{status.get('BackendState') or 'unknown'} ({step(6)})"))
    else:
        running = True
        me = status.get("Self")
        if isinstance(me, dict):
            ips = me.get("TailscaleIPs")
            ip = ips[0] if isinstance(ips, list) and ips else "?"
            rows.append((PASS, "Tailscale state", f"Running, {ip}, {no_dot(me.get('DNSName')) or '?'}"))
            rows.append(key_expiry_row("Key expiry (this Mac)", me.get("KeyExpiry"),
                                       f"disable it in the admin console, {step(6)}"))
        else:
            rows.append((PASS, "Tailscale state", "Running"))
            rows.append((WARN, "Key expiry (this Mac)", "Couldn't read it"))
        if status.get("CertDomains"):
            rows.append((PASS, "HTTPS certificates", "Enabled"))
        else:
            rows.append((FAIL, "HTTPS certificates", "Off. Rex's built-in Tailscale needs them "
                                                     f"(admin console, DNS page, {step(6)})"))
        tailnet = status.get("CurrentTailnet")
        magic = tailnet.get("MagicDNSEnabled") if isinstance(tailnet, dict) else None
        if magic is True:
            rows.append((PASS, "MagicDNS", "On"))
        elif magic is False:
            rows.append((FAIL, "MagicDNS", f"Off (admin console, DNS page, {step(6)})"))
        else:
            rows.append((WARN, "MagicDNS", "Couldn't read it"))

    # Only the Standalone build keeps this setting where defaults can read it.
    if build == "standalone":
        code, out = mac.run(["defaults", "read", "io.tailscale.ipn.macsys", "TailscaleStartOnLogin"])
        login = out.strip() if code == 0 else None
        if login == "1":
            rows.append((PASS, "Tailscale launches at login", "Yes"))
        elif login == "0":
            rows.append((FAIL, "Tailscale launches at login", f"No (turn it on in Tailscale's settings, {step(6)})"))
        else:
            rows.append((WARN, "Tailscale launches at login", "Couldn't read it. Check Tailscale's settings"))
    elif build == "app store":
        rows.append((WARN, "Tailscale launches at login",
                     "Can't be read for the App Store build. Check Tailscale's settings"))
    return rows, status if running else None


def check_rex(mac, config, ts_status):
    rows = []
    info = mac.read_plist(REX_PLIST)
    if info is None:
        rows.append((FAIL, "Rex app", f"Not installed ({step(7)})"))
    else:
        rows.append((PASS, "Rex app", str(info.get("CFBundleShortVersionString") or "installed")))

    rex = mac.which("rex")
    bundled = f"{mac.home}/{REX_BUNDLED}"
    if rex is None and mac.exists(bundled):
        rex = bundled
    if rex is None:
        rows.append((FAIL, "rex command", f"Not found ({step(7)})"))
        return rows
    rows.append((PASS, "rex command", shown_path(mac, rex)))

    def call(*args):
        # Without --autostart=false, rex starts a server when none is running.
        return mac.run([rex, "--autostart=false", *args])

    code, out = call("server", "status", "--json")
    server = parse_json(out) if code == 0 else None
    if server is None:
        rows.append((FAIL, "Rex server", f"Not running (open Rex, {step(7)})"))
    else:
        version = server.get("rex_version") or "?"
        count = server.get("session_count")
        count = "?" if count is None else count
        rows.append((PASS, "Rex server", f"Running, {version}, {count} session(s)"))
        rows.extend(check_rex_tailscale(server, config, ts_status))

        code, out = call("api", "call", "server.apple.privacy_status", "{}")
        answer = parse_json(out) if code == 0 else None
        services = (answer or {}).get("services")
        fda = None
        for service in services if isinstance(services, list) else []:
            if isinstance(service, dict) and service.get("service") == "full_disk_access":
                fda = service.get("status")
        if fda is None:
            rows.append((WARN, "Full Disk Access for Rex", "Couldn't read it"))
        elif fda == "granted":
            rows.append((PASS, "Full Disk Access for Rex", "Granted"))
        else:
            rows.append((FAIL, "Full Disk Access for Rex",
                         f"{fda} (in Rex: command palette, Grant System Permissions…, {step(10)})"))

    code, _ = call("config", "check")
    if code == 0:
        rows.append((PASS, "Rex config (init.lua)", "Loads cleanly"))
    else:
        rows.append((FAIL, "Rex config (init.lua)", "Has errors (in a Rex terminal: rex config check). "
                                                    f"Nothing resumes after a restart until it loads ({step(11)})"))

    code, out = call("skill", "status", "--json")
    skills = parse_json(out) if code == 0 else None
    harnesses = (skills or {}).get("harnesses")
    if not isinstance(harnesses, list):
        rows.append((WARN, "Agent integration", "Couldn't read it (in a Rex terminal: rex skill status)"))
        return rows
    detected = [h for h in harnesses if isinstance(h, dict) and h.get("detected") is True]

    def ready(harness):
        items = harness.get("items")
        # An items value that isn't a list can't show the setup is done.
        if not isinstance(items, list):
            return False
        return all(isinstance(item, dict) and item.get("state") in ("current", "unsupported")
                   for item in items)

    not_ready = [str(h.get("id") or "?") for h in detected if not ready(h)]
    if not detected:
        rows.append((INFO, "Agent integration", "No coding agents found on this Mac"))
    elif not_ready:
        rows.append((FAIL, "Agent integration",
                     f"Not set up for {', '.join(not_ready)} (in a Rex terminal: rex skill setup, {step(11)})"))
    else:
        rows.append((PASS, "Agent integration",
                     f"Set up for {', '.join(str(h.get('id') or '?') for h in detected)}"))
    return rows


def check_rex_tailscale(server, config, ts_status):
    rows = []
    ts = server.get("tailscale")
    ts = ts if isinstance(ts, dict) else {}
    if ts.get("state") != "running":
        rows.append((FAIL, "Built-in Tailscale", f"{ts.get('state') or 'Off'} (Rex Settings, Server, "
                                                 f"Tailscale: Serve over Tailscale, {step(7)})"))
        return rows
    dns_name = no_dot(ts.get("dns_name"))
    rows.append((PASS, "Built-in Tailscale", dns_name or "?"))

    https = ts.get("https")
    https = https if isinstance(https, dict) else {}
    if https.get("state") == "available":
        rows.append((PASS, "Rex address (HTTPS)", str(https.get("url"))))
    else:
        rows.append((FAIL, "Rex address (HTTPS)", f"Not ready ({https.get('state') or 'none'}, {step(7)})"))

    members = ts.get("allow_tailnet_members")
    if not isinstance(members, bool):
        rows.append((WARN, "Who can connect", "Couldn't read it"))
    elif config["rex"]["only_my_account"]:
        if members:
            rows.append((FAIL, "Who can connect", "Any tailnet member your access rules allow (Rex Settings, "
                                                  "Server, Tailscale: Limit access to your Tailscale account, "
                                                  f"{step(7)})"))
        else:
            rows.append((PASS, "Who can connect", "Only your Tailscale account"))
    else:
        if members:
            rows.append((PASS, "Who can connect", "Tailnet members your access rules allow (your choice)"))
        else:
            rows.append((FAIL, "Who can connect", "Only your Tailscale account, server.toml wants tailnet members "
                                                  f"({step(7)})"))

    # Rex's server joins the tailnet as its own device, with its own key.
    peers = (ts_status or {}).get("Peer")
    peer = None
    for candidate in peers.values() if isinstance(peers, dict) else []:
        if isinstance(candidate, dict) and dns_name and no_dot(candidate.get("DNSName")) == dns_name:
            peer = candidate
    if peer is None:
        rows.append((WARN, "Key expiry (Rex device)",
                     "Couldn't see the Rex device from Tailscale. Check it in the admin console"))
    else:
        rows.append(key_expiry_row("Key expiry (Rex device)", peer.get("KeyExpiry"),
                                   f"disable it for the Rex device too, {step(7)}"))
    return rows


def check_sharing(mac, config):
    rows = []
    if mac.port_open(5900):
        rows.append((PASS, "Screen Sharing", "Answers on port 5900"))
    else:
        rows.append((FAIL, "Screen Sharing", f"Off ({step(9)})"))
    # pgrep exits 0 when it finds the process, 1 when it doesn't, and
    # anything else when it couldn't look.
    code, _ = mac.run(["pgrep", "-x", "ARDAgent"])
    if code == 0:
        rows.append((FAIL, "Remote Management", f"On. It takes over from Screen Sharing, turn it off ({step(9)})"))
    elif code == 1:
        rows.append((PASS, "Remote Management", "Off"))
    else:
        rows.append((WARN, "Remote Management", "Couldn't read it"))
    ssh_on = mac.port_open(22)
    if config["sharing"]["remote_login"]:
        rows.append((PASS, "Remote Login (SSH)", "On (your choice)") if ssh_on
                    else (FAIL, "Remote Login (SSH)", "Off, server.toml wants it on"))
    else:
        rows.append((FAIL, "Remote Login (SSH)", "On, and nothing in the guide needs it. Turn it off in "
                                                 "Sharing, or set remote_login = true in server.toml") if ssh_on
                    else (PASS, "Remote Login (SSH)", "Off"))
    return rows


def check_shell(mac):
    """Returns the rows and whether the Command Line Tools are installed."""
    rows = []
    shell = None
    code, out = mac.run(["dscl", ".", "-read", f"/Users/{mac.user}", "UserShell"])
    if code == 0:
        for line in out.splitlines():
            if line.startswith("UserShell:"):
                shell = line.split(":", 1)[1].strip() or None
    if shell is None:
        rows.append((WARN, "Login shell", "Couldn't read it"))
    elif shell.rsplit("/", 1)[-1] == "bash":
        rows.append((PASS, "Login shell", shell))
    else:
        rows.append((WARN, "Login shell", f"{shell}. The guide's shell steps are written for bash ({step(1)})"))

    code, out = mac.run(["xcode-select", "-p"])
    clt = code == 0
    if clt:
        rows.append((PASS, "Command Line Tools", out.strip()))
    else:
        rows.append((FAIL, "Command Line Tools", f"Not installed (run: xcode-select --install, {step(1)})"))

    mise = mac.which("mise")
    if mise is None and mac.exists(f"{mac.home}/.local/bin/mise"):
        mise = f"{mac.home}/.local/bin/mise"
    if mise is None:
        rows.append((FAIL, "mise", f"Not installed ({step(1)})"))
        return rows, clt
    # Not `mise --version`: it checks the network for a newer release.
    rows.append((PASS, "mise", shown_path(mac, mise)))

    # Start the shell the way Rex does, with nothing inherited from the
    # `mise run` that started this audit, so PATH shows what Rex will see.
    shell = shell or "/bin/bash"
    env = {"HOME": mac.home, "USER": mac.user, "LOGNAME": mac.user, "SHELL": shell, "TERM": "dumb",
           "PATH": "/usr/bin:/bin:/usr/sbin:/sbin"}
    _, out = mac.run([shell, "-lc", PATH_PROBE], timeout=15, env=env)
    path = None
    for line in out.splitlines():
        if line.startswith("__PATH__"):
            path = line[len("__PATH__"):]
    if path is None:
        rows.append((WARN, "mise active in login shells", f"Couldn't start {shell}"))
    elif any("/mise/" in entry for entry in path.split(":")):
        rows.append((PASS, "mise active in login shells", "Yes"))
    else:
        rows.append((FAIL, "mise active in login shells",
                     f"No. Programs that Rex starts won't find tools installed with mise ({step(1)})"))
    return rows, clt


def check_git(mac, clt):
    rows = []
    git = mac.which("git")
    # Without the Command Line Tools, /usr/bin/git opens an install dialog.
    if git is None or (git == "/usr/bin/git" and not clt):
        rows.append((WARN, "git identity", "Needs the Command Line Tools"))
        return rows
    # git config exits 1 when the key isn't set, and other codes when it
    # couldn't read the config at all.
    name_code, name = mac.run([git, "config", "--global", "user.name"])
    email_code, email = mac.run([git, "config", "--global", "user.email"])
    if name_code not in (0, 1) or email_code not in (0, 1):
        rows.append((WARN, "git identity", "Couldn't read it"))
    elif name_code == 0 and email_code == 0 and name.strip() and email.strip():
        rows.append((PASS, "git identity", "Set"))
    else:
        rows.append((FAIL, "git identity", f"user.name / user.email not set ({step(12)})"))
    return rows


def check_display(mac):
    code, out = mac.run(["system_profiler", "SPDisplaysDataType", "-json"], timeout=20)
    data = parse_json(out) if code == 0 else None
    gpus = (data or {}).get("SPDisplaysDataType")
    if not isinstance(gpus, list):
        return [(WARN, "Display", "Couldn't read it")]
    rows = []
    for gpu in gpus:
        displays = gpu.get("spdisplays_ndrvs") if isinstance(gpu, dict) else None
        for display in displays if isinstance(displays, list) else []:
            if not isinstance(display, dict):
                continue
            size = str(display.get("_spdisplays_resolution") or display.get("_spdisplays_pixels")
                       or "size unknown")
            if display.get("spdisplays_main") == "spdisplays_yes":
                size += ", main display"
            rows.append((INFO, str(display.get("_name") or "Display"), size))
    if not rows:
        rows.append((INFO, "Display", f"None attached. Screen Sharing shows a stand-in screen ({step(9)})"))
    return rows


def header(mac):
    _, version = mac.run(["sw_vers", "-productVersion"])
    _, arch = mac.run(["uname", "-m"])
    return [
        "Headless Mac server audit (read-only)",
        f"macOS {version.strip() or '?'} on {arch.strip() or '?'}, user: {mac.user}",
        "Checked against server.toml",
    ]


def audit(mac, config):
    sections = [("Boot and power", check_boot(mac, config))]
    ts_rows, ts_status = check_tailscale(mac)
    sections.append(("Tailscale (this Mac's own device)", ts_rows))
    sections.append(("Rex", check_rex(mac, config, ts_status)))
    sections.append(("Sharing", check_sharing(mac, config)))
    shell_rows, clt = check_shell(mac)
    sections.append(("Shell and tools", shell_rows))
    sections.append(("Git", check_git(mac, clt)))
    sections.append(("Display", check_display(mac)))
    return sections


def render(head, sections, by_hand):
    lines = list(head)
    for title, rows in sections:
        lines += ["", f"== {title}"]
        lines += [f"{mark}  {label:<40} {detail}" for mark, label, detail in rows]
    lines += ["", "== Check by hand (the audit can't read these)"]
    lines += [f"{WARN}  {item}" for item in by_hand]
    lines.append("")
    failures = sum(1 for _, rows in sections for mark, _, _ in rows if mark == FAIL)
    warnings = sum(1 for _, rows in sections for mark, _, _ in rows if mark == WARN)
    if failures:
        lines.append(f"{failures} item(s) need fixing. See docs/SETUP_GUIDE.md.")
    elif warnings:
        lines.append(f"No {FAIL} items. Look at the {warnings} {WARN.strip()} row(s) above, "
                     f"then do the reboot test ({step(14)}).")
    else:
        lines.append(f"No {FAIL} items. Do the reboot test next ({step(14)}).")
    lines.append("This report shows your username and tailnet names. Remove them before you share it.")
    return "\n".join(lines)


def main(argv=None, mac=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv:
        print(USAGE, file=sys.stderr)
        return 2
    try:
        config = load_config(CONFIG_PATH)
    except ConfigError as err:
        print(err, file=sys.stderr)
        return 2
    mac = mac or Mac()
    print(render(header(mac), audit(mac, config), check_by_hand(config)))
    # Zero even with failures: they are in the report, and mise turns a
    # non-zero exit into an error message on top of it.
    return 0


if __name__ == "__main__":
    sys.exit(main())
