#!/usr/bin/env python3
"""Tests for audit.py against stand-in command output. Touches nothing on this Mac."""
from __future__ import annotations

import contextlib
import io
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import audit  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
HOME = "/Users/mini"
REX = f"{HOME}/{audit.REX_BUNDLED}"
TS = audit.TAILSCALE_APP_BINARY
TS_PATH = "/usr/local/bin/tailscale"
MISE = f"{HOME}/.local/bin/mise"
GIT = "/usr/bin/git"

CONFIG = """
[boot]
filevault = false

[power]
sleep = 0
displaysleep = 0
disksleep = 0
autorestart = 1
womp = 1
powernap = 0

[updates]
install_macos = false
install_security_updates = true
install_system_files = true

[sharing]
remote_login = false

[rex]
only_my_account = true
"""

PMSET = """System-wide power settings:
Currently in use:
 standby              1
 Sleep On Power Button 1
 autorestart          1
 powernap             0
 disksleep            0
 sleep                0 (sleep prevented by powerd)
 displaysleep         0
 womp                 1
"""

TS_STATUS = {
    "BackendState": "Running",
    "Self": {"DNSName": "mini.tail1234.ts.net.", "TailscaleIPs": ["100.64.0.1"]},
    "Peer": {"nodekey:aaaa": {"DNSName": "mini-rex.tail1234.ts.net."}},
    "CertDomains": ["mini.tail1234.ts.net"],
    "CurrentTailnet": {"Name": "admin@example.com", "MagicDNSEnabled": True},
}

REX_STATUS = {
    "rex_version": "0.1.0-preview.25",
    "session_count": 3,
    "tailscale": {
        "state": "running",
        "dns_name": "mini-rex.tail1234.ts.net",
        "allow_tailnet_members": False,
        "https": {"state": "available", "url": "https://mini-rex.tail1234.ts.net"},
    },
}

SKILLS = {
    "scope": "user",
    "harnesses": [
        {"id": "claude", "detected": True,
         "items": [{"kind": "skill", "state": "current"}, {"kind": "hook", "state": "current"}]},
        {"id": "pi", "detected": True,
         "items": [{"kind": "skill", "state": "current"}, {"kind": "hook", "state": "unsupported"}]},
        {"id": "codex", "detected": False, "items": [{"kind": "skill", "state": "missing"}]},
    ],
}

PRIVACY = {"services": [{"service": "full_disk_access", "status": "granted"}], "responsible_path": REX}

DISPLAYS = {
    "SPDisplaysDataType": [{
        "_name": "Apple M4", "sppci_model": "Apple M4",
        "spdisplays_ndrvs": [{"_name": "Color LCD", "_spdisplays_resolution": "1728 x 1117 @ 120.00Hz",
                              "_spdisplays_pixels": "3456 x 2234", "spdisplays_main": "spdisplays_yes"}],
    }]
}

CLEAN_ENV = {"HOME": HOME, "USER": "mini", "LOGNAME": "mini", "SHELL": "/bin/bash", "TERM": "dumb",
             "PATH": "/usr/bin:/bin:/usr/sbin:/sbin"}
PROBE = ("/bin/bash", "-lc", audit.PATH_PROBE)
LOGIN_USER = ("defaults", "read", "/Library/Preferences/com.apple.loginwindow", "autoLoginUser")
TS_LOGIN = ("defaults", "read", "io.tailscale.ipn.macsys", "TailscaleStartOnLogin")
GIT_NAME = (GIT, "config", "--global", "user.name")
GIT_EMAIL = (GIT, "config", "--global", "user.email")


def ts_status_cmd(binary=TS_PATH):
    return ("/usr/bin/env", "TAILSCALE_BE_CLI=1", binary, "status", "--json")


def update_cmd(pref):
    return ("defaults", "read", "/Library/Preferences/com.apple.SoftwareUpdate", pref)


def rex_cmd(*args):
    return (REX, "--autostart=false", *args)


def healthy_commands():
    return {
        ("sw_vers", "-productVersion"): (0, "26.1\n"),
        ("uname", "-m"): (0, "arm64\n"),
        ("fdesetup", "status"): (0, "FileVault is Off.\n"),
        LOGIN_USER: (0, "mini\n"),
        ("pmset", "-g"): (0, PMSET),
        update_cmd("AutomaticallyInstallMacOSUpdates"): (0, "0\n"),
        update_cmd("CriticalUpdateInstall"): (0, "1\n"),
        update_cmd("ConfigDataInstall"): (0, "1\n"),
        ts_status_cmd(): (0, json.dumps(TS_STATUS)),
        TS_LOGIN: (0, "1\n"),
        rex_cmd("server", "status", "--json"): (0, json.dumps(REX_STATUS)),
        rex_cmd("api", "call", "server.apple.privacy_status", "{}"): (0, json.dumps(PRIVACY)),
        rex_cmd("config", "check"): (0, "ok\n"),
        rex_cmd("skill", "status", "--json"): (0, json.dumps(SKILLS)),
        ("pgrep", "-x", "ARDAgent"): (1, ""),
        ("dscl", ".", "-read", "/Users/mini", "UserShell"): (0, "UserShell: /bin/bash\n"),
        ("xcode-select", "-p"): (0, "/Library/Developer/CommandLineTools\n"),
        PROBE: (0, f"\n__PATH__{HOME}/.local/share/mise/installs/python/3.14.11/bin:/usr/bin:/bin\n"),
        GIT_NAME: (0, "Mini Admin\n"),
        GIT_EMAIL: (0, "admin@example.com\n"),
        ("system_profiler", "SPDisplaysDataType", "-json"): (0, json.dumps(DISPLAYS)),
    }


class FakeMac:
    """Answers from canned tables and fails loudly on any command it wasn't given."""

    def __init__(self):
        self.user = "mini"
        self.home = HOME
        self.commands = healthy_commands()
        self.paths = {"tailscale": TS_PATH, "rex": None, "mise": MISE, "git": GIT}
        self.files = {TS, REX}
        self.dirs = {audit.TAILSCALE_APP}
        self.plists = {audit.REX_PLIST: {"CFBundleShortVersionString": "1.0.0"}}
        self.ports = {5900}
        self.calls = []

    def run(self, argv, timeout=10, env=None):
        key = tuple(argv)
        self.calls.append((key, timeout, env))
        if key not in self.commands:
            raise AssertionError(f"unexpected command: {key}")
        return self.commands[key]

    def which(self, name):
        return self.paths.get(name)

    def exists(self, path):
        return path in self.files

    def is_dir(self, path):
        return path in self.dirs

    def read_plist(self, path):
        return self.plists.get(path)

    def port_open(self, port):
        return port in self.ports

    def ran(self, program):
        return [argv for argv, _, _ in self.calls if Path(argv[0]).name == program]


def config(**changes):
    data = audit.parse_config(CONFIG)
    for dotted, value in changes.items():
        table, key = dotted.split("__")
        data[table][key] = value
    return data


def run_audit(mac=None, cfg=None):
    mac = mac or FakeMac()
    sections = audit.audit(mac, cfg or config())
    rows = {label: (mark, detail) for _, section in sections for mark, label, detail in section}
    return sections, rows, mac


def marks(sections):
    return [mark for _, rows in sections for mark, _, _ in rows]


def report(mac=None, cfg=None):
    mac = mac or FakeMac()
    cfg = cfg or config()
    return audit.render(audit.header(mac), audit.audit(mac, cfg), audit.check_by_hand(cfg))


class Healthy(unittest.TestCase):
    def test_no_failures(self):
        sections, rows, _ = run_audit()
        self.assertEqual(set(marks(sections)) - {audit.PASS, audit.INFO}, set(), rows)

    def test_report_footer(self):
        text = report()
        self.assertIn("macOS 26.1 on arm64, user: mini", text)
        self.assertIn("No ❌ items. Do the reboot test next (step 14).", text)
        self.assertIn("⚠️   The reboot test passes with nobody touching the Mac (step 14)", text)
        self.assertTrue(text.endswith("Remove them before you share it."))

    def test_footer_counts_failures(self):
        mac = FakeMac()
        mac.commands[("fdesetup", "status")] = (0, "FileVault is On.\n")
        self.assertIn("\n1 item(s) need fixing. See docs/SETUP_GUIDE.md.\n", report(mac))

    def test_footer_with_warnings_only(self):
        mac = FakeMac()
        mac.commands[("pgrep", "-x", "ARDAgent")] = (124, "")
        self.assertIn("\nNo ❌ items. Look at the 1 ⚠️ row(s) above, then do the reboot test (step 14).\n",
                      report(mac))

    def test_check_by_hand_follows_filevault(self):
        self.assertEqual(audit.check_by_hand(config()), [
            'Rex, Settings, General, Startup: "Open Rex at login" is on (step 7)',
            "Rex, Settings, General, App Version: updates don't install on their own (step 7)",
            "git push works without a prompt, in a new Rex tab (step 12)",
            "The reboot test passes with nobody touching the Mac (step 14)",
        ])
        self.assertEqual(audit.check_by_hand(config(boot__filevault=True))[-1],
                         "The reboot test passes once someone has unlocked the Mac (step 14)")

    def test_every_rex_call_disables_autostart(self):
        _, _, mac = run_audit()
        rex_calls = mac.ran("rex")
        self.assertGreaterEqual(len(rex_calls), 4)
        for argv in rex_calls:
            self.assertEqual(argv[1], "--autostart=false", argv)

    def test_no_network_commands(self):
        _, _, mac = run_audit()
        self.assertEqual(mac.ran("gh"), [])
        self.assertEqual(mac.ran("ssh"), [])
        self.assertEqual([argv for argv, _, _ in mac.calls if "--version" in argv], [])

    def test_row_format(self):
        line = audit.render([], [("S", [(audit.WARN, "Label", "detail")])], []).splitlines()[2]
        self.assertEqual(line, "⚠️   Label" + " " * 36 + "detail")


class BootAndPower(unittest.TestCase):
    def test_filevault_on_but_wanted_off(self):
        mac = FakeMac()
        mac.commands[("fdesetup", "status")] = (0, "FileVault is On.\n")
        _, rows, _ = run_audit(mac)
        self.assertEqual(rows["FileVault"][0], audit.FAIL)
        self.assertIn("step 4", rows["FileVault"][1])

    def test_filevault_on_and_wanted_on(self):
        mac = FakeMac()
        mac.commands[("fdesetup", "status")] = (0, "FileVault is On.\n")
        del mac.commands[LOGIN_USER]
        _, rows, _ = run_audit(mac, config(boot__filevault=True))
        self.assertEqual(rows["FileVault"][0], audit.PASS)
        self.assertEqual(rows["Automatic login"], (audit.INFO, "Not available while FileVault is on"))

    def test_filevault_off_but_wanted_on(self):
        mac = FakeMac()
        del mac.commands[LOGIN_USER]
        _, rows, _ = run_audit(mac, config(boot__filevault=True))
        self.assertEqual(rows["FileVault"], (audit.FAIL, "Off, server.toml wants it on (step 4)"))

    def test_filevault_decrypting(self):
        for state in ("On", "Off"):
            mac = FakeMac()
            mac.commands[("fdesetup", "status")] = (
                0, f"FileVault is {state}.\nDecryption in progress: Percent completed = 40\n")
            _, rows, _ = run_audit(mac)
            self.assertEqual(rows["FileVault"], (audit.WARN, "Decrypting. Wait for it to finish"))

    def test_automatic_login_other_user(self):
        mac = FakeMac()
        mac.commands[LOGIN_USER] = (0, "guest\n")
        _, rows, _ = run_audit(mac)
        self.assertEqual(rows["Automatic login"][0], audit.FAIL)
        self.assertIn("Set to guest, but you are mini", rows["Automatic login"][1])
        self.assertTrue(rows["Automatic login"][1].endswith(" (step 4)"))

    def test_automatic_login_not_set(self):
        mac = FakeMac()
        mac.commands[LOGIN_USER] = (1, "")
        _, rows, _ = run_audit(mac)
        self.assertEqual(rows["Automatic login"], (audit.FAIL, "Not set (step 4)"))

    def test_wrong_pmset_value(self):
        mac = FakeMac()
        mac.commands[("pmset", "-g")] = (0, PMSET.replace("sleep                0", "sleep                1"))
        _, rows, _ = run_audit(mac)
        self.assertEqual(rows["System sleep (sleep)"], (audit.FAIL, "1, want 0 (step 3)"))
        self.assertEqual(rows["Display sleep (displaysleep)"][0], audit.PASS)

    def test_pmset_key_absent(self):
        mac = FakeMac()
        mac.commands[("pmset", "-g")] = (0, PMSET.replace(" autorestart          1\n", ""))
        _, rows, _ = run_audit(mac)
        self.assertEqual(rows["Restart after power loss (autorestart)"],
                         (audit.WARN, "pmset doesn't list it on this Mac"))

    def test_pmset_fails(self):
        mac = FakeMac()
        mac.commands[("pmset", "-g")] = (1, "")
        sections, rows, _ = run_audit(mac)
        self.assertEqual(rows["Power settings"], (audit.WARN, "Couldn't read them"))
        self.assertFalse([label for _, label, _ in sections[0][1] if "(" in label], rows)

    def test_power_rows_follow_file_order(self):
        sections, _, _ = run_audit()
        labels = [label for _, label, _ in sections[0][1]][2:8]
        self.assertEqual([label.split("(")[1].rstrip(")") for label in labels],
                         ["sleep", "displaysleep", "disksleep", "autorestart", "womp", "powernap"])

    def test_updates_three_states(self):
        unknown = (audit.WARN, "macOS hasn't recorded a choice. Set it in Software Update (step 5)")
        cases = [
            (True, (0, "1\n"), (audit.PASS, "On")),
            (True, (0, "0\n"), (audit.FAIL, "Off, want on (step 5)")),
            (True, (1, ""), unknown),
            (False, (0, "1\n"), (audit.FAIL, "On, want off (step 5)")),
            (False, (0, "0\n"), (audit.PASS, "Off")),
            (False, (1, ""), unknown),
            (False, (0, "\n"), unknown),
        ]
        for wanted, answer, expected in cases:
            mac = FakeMac()
            mac.commands[update_cmd("AutomaticallyInstallMacOSUpdates")] = answer
            _, rows, _ = run_audit(mac, config(updates__install_macos=wanted))
            self.assertEqual(rows["Install macOS updates"], expected, (wanted, answer))

    def test_update_labels(self):
        _, rows, _ = run_audit()
        self.assertEqual(rows["Install security updates"], (audit.PASS, "On"))
        self.assertEqual(rows["Install system data files"], (audit.PASS, "On"))


class Tailscale(unittest.TestCase):
    def set_status(self, mac, **changes):
        status = json.loads(json.dumps(TS_STATUS))
        status.update(changes)
        mac.commands[ts_status_cmd()] = (0, json.dumps(status))

    def test_healthy_state(self):
        _, rows, mac = run_audit()
        self.assertEqual(rows["Tailscale state"], (audit.PASS, "Running, 100.64.0.1, mini.tail1234.ts.net"))
        self.assertEqual(rows["Tailscale app"], (audit.PASS, "Standalone"))
        self.assertEqual(rows["tailscale command"], (audit.PASS, TS_PATH))
        self.assertEqual(rows["Key expiry (this Mac)"], (audit.PASS, "Disabled"))
        self.assertEqual(rows["MagicDNS"], (audit.PASS, "On"))

    def test_status_runs_in_command_line_mode(self):
        _, _, mac = run_audit()
        status_calls = [argv for argv, _, _ in mac.calls if "status" in argv and "--json" in argv
                        and TS_PATH in argv]
        self.assertEqual(status_calls, [("/usr/bin/env", "TAILSCALE_BE_CLI=1", TS_PATH, "status", "--json")])

    def test_rows_in_order(self):
        sections, _, _ = run_audit()
        self.assertEqual([label for _, label, _ in sections[1][1]], [
            "Tailscale app", "tailscale command", "Tailscale state", "Key expiry (this Mac)",
            "HTTPS certificates", "MagicDNS", "Tailscale launches at login"])

    def test_command_not_on_path_falls_back_to_app_binary(self):
        mac = FakeMac()
        mac.paths["tailscale"] = None
        mac.commands[ts_status_cmd(TS)] = mac.commands.pop(ts_status_cmd())
        _, rows, _ = run_audit(mac)
        self.assertEqual(rows["tailscale command"],
                         (audit.FAIL, "Not on PATH (Tailscale Settings, CLI integration, step 6)"))
        self.assertEqual(rows["Tailscale state"][0], audit.PASS)

    def test_app_store_build(self):
        mac = FakeMac()
        mac.dirs.add(audit.TAILSCALE_APP + "/Contents/_MASReceipt")
        del mac.commands[TS_LOGIN]
        _, rows, _ = run_audit(mac)
        self.assertEqual(rows["Tailscale app"][0], audit.WARN)
        self.assertEqual(rows["Tailscale launches at login"],
                         (audit.WARN, "Can't be read for the App Store build. Check Tailscale's settings"))
        self.assertEqual([argv for argv in mac.ran("defaults") if "TailscaleStartOnLogin" in argv], [])

    def test_command_line_only(self):
        mac = FakeMac()
        mac.dirs.clear()
        del mac.commands[TS_LOGIN]
        _, rows, _ = run_audit(mac)
        self.assertEqual(rows["Tailscale app"], (audit.PASS, f"Command line only ({TS_PATH})"))
        self.assertNotIn("tailscale command", rows)
        self.assertNotIn("Tailscale launches at login", rows)

    def test_standalone_reads_only_its_own_domain(self):
        for answer, expected in (((0, "0\n"), audit.FAIL), ((1, ""), audit.WARN)):
            mac = FakeMac()
            mac.commands[TS_LOGIN] = answer
            _, rows, _ = run_audit(mac)
            self.assertEqual(rows["Tailscale launches at login"][0], expected)
            self.assertEqual([argv for argv in mac.ran("defaults") if "TailscaleStartOnLogin" in argv],
                             [TS_LOGIN])

    def test_not_installed(self):
        mac = FakeMac()
        mac.dirs.clear()
        mac.files.discard(TS)
        mac.paths["tailscale"] = None
        sections, rows, _ = run_audit(mac)
        self.assertEqual(rows["Tailscale app"], (audit.FAIL, "Not installed (step 6)"))
        self.assertEqual(len(sections[1][1]), 1)

    def test_status_fails(self):
        mac = FakeMac()
        mac.commands[ts_status_cmd()] = (1, "")
        _, rows, _ = run_audit(mac)
        self.assertEqual(rows["Tailscale state"], (audit.FAIL, "Not running or not signed in (step 6)"))
        self.assertNotIn("Key expiry (this Mac)", rows)
        self.assertNotIn("HTTPS certificates", rows)
        self.assertIn("Tailscale launches at login", rows)
        self.assertEqual(rows["Key expiry (Rex device)"][0], audit.WARN)

    def test_status_must_be_whole_json(self):
        mac = FakeMac()
        mac.commands[ts_status_cmd()] = (0, "Warning: client version mismatch\n" + json.dumps(TS_STATUS))
        _, rows, _ = run_audit(mac)
        self.assertEqual(rows["Tailscale state"], (audit.FAIL, "Not running or not signed in (step 6)"))

    def test_not_running_states(self):
        for state in ("NeedsLogin", "Stopped"):
            status = json.loads(json.dumps(TS_STATUS))
            status["BackendState"] = state
            # Stale peer data with a key expiry must not decide the Rex device row.
            status["Peer"]["nodekey:aaaa"]["KeyExpiry"] = "2027-06-01T00:00:00Z"
            mac = FakeMac()
            mac.commands[ts_status_cmd()] = (0, json.dumps(status))
            _, rows, _ = run_audit(mac)
            self.assertEqual(rows["Tailscale state"], (audit.FAIL, f"{state} (step 6)"))
            for label in ("Key expiry (this Mac)", "HTTPS certificates", "MagicDNS"):
                self.assertNotIn(label, rows)
            self.assertEqual(rows["Key expiry (Rex device)"],
                             (audit.WARN, "Couldn't see the Rex device from Tailscale. Check it in the admin console"))

    def test_no_https_certificates(self):
        for certs in (None, []):
            mac = FakeMac()
            self.set_status(mac, CertDomains=certs)
            _, rows, _ = run_audit(mac)
            self.assertEqual(rows["HTTPS certificates"][0], audit.FAIL)

    def test_mac_key_expiry_set(self):
        status = json.loads(json.dumps(TS_STATUS))
        status["Self"]["KeyExpiry"] = "2027-06-01T00:00:00Z"
        mac = FakeMac()
        mac.commands[ts_status_cmd()] = (0, json.dumps(status))
        _, rows, _ = run_audit(mac)
        self.assertEqual(rows["Key expiry (this Mac)"],
                         (audit.FAIL, "Expires 2027-06-01 (disable it in the admin console, step 6)"))

    def test_magicdns(self):
        cases = [
            ({"MagicDNSEnabled": False}, (audit.FAIL, "Off (admin console, DNS page, step 6)")),
            ({}, (audit.WARN, "Couldn't read it")),
            (None, (audit.WARN, "Couldn't read it")),
            ("tailnet", (audit.WARN, "Couldn't read it")),
        ]
        for tailnet, expected in cases:
            mac = FakeMac()
            self.set_status(mac, CurrentTailnet=tailnet)
            _, rows, _ = run_audit(mac)
            self.assertEqual(rows["MagicDNS"], expected, tailnet)

    def test_self_not_a_dict(self):
        mac = FakeMac()
        self.set_status(mac, Self="mini")
        _, rows, _ = run_audit(mac)
        self.assertEqual(rows["Tailscale state"], (audit.PASS, "Running"))
        self.assertEqual(rows["Key expiry (this Mac)"], (audit.WARN, "Couldn't read it"))


class Rex(unittest.TestCase):
    DEPENDENT = ["Built-in Tailscale", "Rex address (HTTPS)", "Who can connect",
                 "Key expiry (Rex device)", "Full Disk Access for Rex"]

    def set_rex(self, mac, **tailscale):
        status = json.loads(json.dumps(REX_STATUS))
        status["tailscale"].update(tailscale)
        mac.commands[rex_cmd("server", "status", "--json")] = (0, json.dumps(status))

    def set_skills(self, mac, skills):
        mac.commands[rex_cmd("skill", "status", "--json")] = (0, json.dumps(skills))

    def test_healthy(self):
        _, rows, _ = run_audit()
        self.assertEqual(rows["Rex app"], (audit.PASS, "1.0.0"))
        self.assertEqual(rows["Rex server"], (audit.PASS, "Running, 0.1.0-preview.25, 3 session(s)"))
        self.assertEqual(rows["rex command"][1], "~/" + audit.REX_BUNDLED)
        self.assertEqual(rows["Agent integration"], (audit.PASS, "Set up for claude, pi"))
        self.assertEqual(rows["Key expiry (Rex device)"], (audit.PASS, "Disabled"))

    def test_rex_on_path(self):
        path = "/usr/local/bin/rex"
        mac = FakeMac()
        mac.paths["rex"] = path
        mac.files.discard(REX)
        mac.commands = {((path,) + key[1:] if key[0] == REX else key): value
                        for key, value in mac.commands.items()}
        _, rows, _ = run_audit(mac)
        self.assertEqual(rows["rex command"], (audit.PASS, path))
        self.assertEqual(rows["Rex server"][0], audit.PASS)

    def test_server_down(self):
        mac = FakeMac()
        mac.commands[rex_cmd("server", "status", "--json")] = (1, "")
        del mac.commands[rex_cmd("api", "call", "server.apple.privacy_status", "{}")]
        _, rows, _ = run_audit(mac)
        self.assertEqual(rows["Rex server"], (audit.FAIL, "Not running (open Rex, step 7)"))
        for label in self.DEPENDENT:
            self.assertNotIn(label, rows)
        self.assertIn("Rex config (init.lua)", rows)

    def test_rex_not_found(self):
        mac = FakeMac()
        mac.files.discard(REX)
        sections, rows, _ = run_audit(mac)
        self.assertEqual(rows["rex command"], (audit.FAIL, "Not found (step 7)"))
        self.assertEqual(mac.ran("rex"), [])
        self.assertEqual(len(sections[2][1]), 2)

    def test_rex_tailscale_off(self):
        mac = FakeMac()
        status = dict(REX_STATUS)
        del status["tailscale"]
        mac.commands[rex_cmd("server", "status", "--json")] = (0, json.dumps(status))
        _, rows, _ = run_audit(mac)
        self.assertEqual(rows["Built-in Tailscale"][0], audit.FAIL)
        self.assertTrue(rows["Built-in Tailscale"][1].startswith("Off (Rex Settings"))
        for label in ("Rex address (HTTPS)", "Who can connect", "Key expiry (Rex device)"):
            self.assertNotIn(label, rows)
        self.assertEqual(rows["Full Disk Access for Rex"][0], audit.PASS)

    def test_https_not_ready(self):
        mac = FakeMac()
        self.set_rex(mac, https={"state": "pending"})
        _, rows, _ = run_audit(mac)
        self.assertEqual(rows["Rex address (HTTPS)"], (audit.FAIL, "Not ready (pending, step 7)"))

    def test_https_not_a_dict(self):
        mac = FakeMac()
        self.set_rex(mac, https="available")
        _, rows, _ = run_audit(mac)
        self.assertEqual(rows["Rex address (HTTPS)"], (audit.FAIL, "Not ready (none, step 7)"))

    def test_tailnet_members_allowed(self):
        mac = FakeMac()
        self.set_rex(mac, allow_tailnet_members=True)
        _, rows, _ = run_audit(mac)
        self.assertEqual(rows["Who can connect"][0], audit.FAIL)
        self.assertTrue(rows["Who can connect"][1].endswith(", step 7)"))
        mac = FakeMac()
        self.set_rex(mac, allow_tailnet_members=True)
        _, rows, _ = run_audit(mac, config(rex__only_my_account=False))
        self.assertEqual(rows["Who can connect"],
                         (audit.PASS, "Tailnet members your access rules allow (your choice)"))

    def test_only_my_account_but_members_wanted(self):
        _, rows, _ = run_audit(cfg=config(rex__only_my_account=False))
        self.assertEqual(rows["Who can connect"],
                         (audit.FAIL, "Only your Tailscale account, server.toml wants tailnet members (step 7)"))

    def test_who_can_connect_unreadable(self):
        mac = FakeMac()
        self.set_rex(mac, allow_tailnet_members=None)
        _, rows, _ = run_audit(mac)
        self.assertEqual(rows["Who can connect"], (audit.WARN, "Couldn't read it"))

    def test_rex_device_key_expiry_set(self):
        status = json.loads(json.dumps(TS_STATUS))
        status["Peer"]["nodekey:aaaa"]["KeyExpiry"] = "2027-06-01T00:00:00Z"
        mac = FakeMac()
        mac.commands[ts_status_cmd()] = (0, json.dumps(status))
        _, rows, _ = run_audit(mac)
        self.assertEqual(rows["Key expiry (Rex device)"],
                         (audit.FAIL, "Expires 2027-06-01 (disable it for the Rex device too, step 7)"))

    def test_rex_device_not_among_peers(self):
        peer_lists = (None, {"nodekey:bbbb": {"DNSName": "laptop.tail1234.ts.net."}},
                      [{"DNSName": "mini-rex.tail1234.ts.net."}], {"nodekey:cccc": "mini-rex"})
        for peers in peer_lists:
            mac = FakeMac()
            mac.commands[ts_status_cmd()] = (0, json.dumps(dict(TS_STATUS, Peer=peers)))
            _, rows, _ = run_audit(mac)
            self.assertEqual(rows["Key expiry (Rex device)"][0], audit.WARN, peers)

    def test_full_disk_access_denied(self):
        mac = FakeMac()
        answer = {"services": [{"service": "full_disk_access", "status": "denied"}]}
        mac.commands[rex_cmd("api", "call", "server.apple.privacy_status", "{}")] = (0, json.dumps(answer))
        _, rows, _ = run_audit(mac)
        self.assertEqual(rows["Full Disk Access for Rex"][0], audit.FAIL)
        self.assertIn("denied", rows["Full Disk Access for Rex"][1])
        self.assertIn("step 10", rows["Full Disk Access for Rex"][1])

    def test_full_disk_access_unreadable(self):
        for answer in ((1, ""), (0, json.dumps({"services": "full_disk_access"}))):
            mac = FakeMac()
            mac.commands[rex_cmd("api", "call", "server.apple.privacy_status", "{}")] = answer
            _, rows, _ = run_audit(mac)
            self.assertEqual(rows["Full Disk Access for Rex"], (audit.WARN, "Couldn't read it"))

    def test_config_errors(self):
        mac = FakeMac()
        mac.commands[rex_cmd("config", "check")] = (1, "")
        _, rows, _ = run_audit(mac)
        self.assertEqual(rows["Rex config (init.lua)"],
                         (audit.FAIL, "Has errors (in a Rex terminal: rex config check). "
                                      "Nothing resumes after a restart until it loads (step 11)"))

    def test_agent_hook_missing(self):
        skills = json.loads(json.dumps(SKILLS))
        skills["harnesses"][0]["items"][1]["state"] = "missing"
        mac = FakeMac()
        self.set_skills(mac, skills)
        _, rows, _ = run_audit(mac)
        self.assertEqual(rows["Agent integration"],
                         (audit.FAIL, "Not set up for claude (in a Rex terminal: rex skill setup, step 11)"))

    def test_agent_status_unreadable(self):
        mac = FakeMac()
        mac.commands[rex_cmd("skill", "status", "--json")] = (1, "")
        _, rows, _ = run_audit(mac)
        self.assertEqual(rows["Agent integration"],
                         (audit.WARN, "Couldn't read it (in a Rex terminal: rex skill status)"))

    def test_odd_harness_shapes(self):
        mac = FakeMac()
        self.set_skills(mac, {"harnesses": [
            "claude",
            {"id": None, "detected": True, "items": [{"state": "missing"}]},
            {"id": "pi", "detected": True, "items": ["skill"]},
            {"id": 7, "detected": True, "items": "current"},
        ]})
        _, rows, _ = run_audit(mac)
        self.assertEqual(rows["Agent integration"],
                         (audit.FAIL, "Not set up for ?, pi, 7 (in a Rex terminal: rex skill setup, step 11)"))

    def test_no_agents_detected(self):
        mac = FakeMac()
        self.set_skills(mac, {"harnesses": []})
        _, rows, _ = run_audit(mac)
        self.assertEqual(rows["Agent integration"][0], audit.INFO)


class Sharing(unittest.TestCase):
    def test_screen_sharing_on(self):
        _, rows, _ = run_audit()
        self.assertEqual(rows["Screen Sharing"], (audit.PASS, "Answers on port 5900"))

    def test_screen_sharing_off(self):
        mac = FakeMac()
        mac.ports.clear()
        _, rows, _ = run_audit(mac)
        self.assertEqual(rows["Screen Sharing"], (audit.FAIL, "Off (step 9)"))

    def test_remote_management_on(self):
        mac = FakeMac()
        mac.commands[("pgrep", "-x", "ARDAgent")] = (0, "512\n")
        _, rows, _ = run_audit(mac)
        self.assertEqual(rows["Remote Management"],
                         (audit.FAIL, "On. It takes over from Screen Sharing, turn it off (step 9)"))

    def test_remote_management_unreadable(self):
        mac = FakeMac()
        mac.commands[("pgrep", "-x", "ARDAgent")] = (124, "")
        _, rows, _ = run_audit(mac)
        self.assertEqual(rows["Remote Management"], (audit.WARN, "Couldn't read it"))

    def test_remote_login_on_unwanted(self):
        mac = FakeMac()
        mac.ports.add(22)
        _, rows, _ = run_audit(mac)
        self.assertEqual(rows["Remote Login (SSH)"][0], audit.FAIL)

    def test_remote_login_on_wanted(self):
        mac = FakeMac()
        mac.ports.add(22)
        _, rows, _ = run_audit(mac, config(sharing__remote_login=True))
        self.assertEqual(rows["Remote Login (SSH)"], (audit.PASS, "On (your choice)"))

    def test_remote_login_off_but_wanted(self):
        _, rows, _ = run_audit(cfg=config(sharing__remote_login=True))
        self.assertEqual(rows["Remote Login (SSH)"], (audit.FAIL, "Off, server.toml wants it on"))


class ShellAndTools(unittest.TestCase):
    def test_probe_gets_clean_environment(self):
        _, rows, mac = run_audit()
        probes = [(timeout, env) for argv, timeout, env in mac.calls if argv == PROBE]
        self.assertEqual(probes, [(15, CLEAN_ENV)])
        self.assertEqual(rows["mise active in login shells"], (audit.PASS, "Yes"))

    def test_probe_without_mise_on_path(self):
        mac = FakeMac()
        mac.commands[PROBE] = (0, "some motd\n__PATH__/usr/bin:/bin:/usr/sbin:/sbin\n")
        _, rows, _ = run_audit(mac)
        self.assertEqual(rows["mise active in login shells"],
                         (audit.FAIL, "No. Programs that Rex starts won't find tools installed with mise (step 1)"))

    def test_probe_without_output(self):
        for answer in ((0, ""), (124, "")):
            mac = FakeMac()
            mac.commands[PROBE] = answer
            _, rows, _ = run_audit(mac)
            self.assertEqual(rows["mise active in login shells"], (audit.WARN, "Couldn't start /bin/bash"))

    def test_probe_uses_the_users_shell(self):
        mac = FakeMac()
        mac.commands[("dscl", ".", "-read", "/Users/mini", "UserShell")] = (0, "UserShell: /bin/zsh\n")
        mac.commands[("/bin/zsh", "-lc", audit.PATH_PROBE)] = (0, "\n__PATH__/usr/bin\n")
        _, rows, _ = run_audit(mac)
        self.assertEqual(rows["Login shell"][0], audit.WARN)
        env = [env for argv, _, env in mac.calls if argv[0] == "/bin/zsh"][0]
        self.assertEqual(env["SHELL"], "/bin/zsh")

    def test_dscl_fails(self):
        mac = FakeMac()
        mac.commands[("dscl", ".", "-read", "/Users/mini", "UserShell")] = (1, "")
        _, rows, _ = run_audit(mac)
        self.assertEqual(rows["Login shell"], (audit.WARN, "Couldn't read it"))
        self.assertEqual(rows["mise active in login shells"], (audit.PASS, "Yes"))

    def test_mise_on_path(self):
        mac = FakeMac()
        mac.paths["mise"] = "/usr/local/bin/mise"
        _, rows, _ = run_audit(mac)
        self.assertEqual(rows["mise"], (audit.PASS, "/usr/local/bin/mise"))

    def test_mise_in_local_bin_when_not_on_path(self):
        mac = FakeMac()
        mac.paths["mise"] = None
        mac.files.add(MISE)
        _, rows, _ = run_audit(mac)
        self.assertEqual(rows["mise"], (audit.PASS, "~/.local/bin/mise"))
        self.assertEqual(mac.ran("mise"), [])

    def test_mise_missing(self):
        mac = FakeMac()
        mac.paths["mise"] = None
        _, rows, _ = run_audit(mac)
        self.assertEqual(rows["mise"], (audit.FAIL, "Not installed (step 1)"))
        self.assertNotIn("mise active in login shells", rows)

    def test_command_line_tools_missing_never_runs_git(self):
        mac = FakeMac()
        mac.commands[("xcode-select", "-p")] = (2, "")
        _, rows, _ = run_audit(mac)
        self.assertEqual(rows["Command Line Tools"][0], audit.FAIL)
        self.assertEqual(rows["git identity"], (audit.WARN, "Needs the Command Line Tools"))
        self.assertEqual(mac.ran("git"), [])


class Git(unittest.TestCase):
    def test_identity_set(self):
        _, rows, _ = run_audit()
        self.assertEqual(rows["git identity"], (audit.PASS, "Set"))

    def test_identity_not_set(self):
        for answer in ((1, ""), (0, "\n")):
            mac = FakeMac()
            mac.commands[GIT_EMAIL] = answer
            _, rows, _ = run_audit(mac)
            self.assertEqual(rows["git identity"], (audit.FAIL, "user.name / user.email not set (step 12)"))

    def test_identity_unreadable(self):
        mac = FakeMac()
        mac.commands[GIT_NAME] = (128, "")
        _, rows, _ = run_audit(mac)
        self.assertEqual(rows["git identity"], (audit.WARN, "Couldn't read it"))


class Display(unittest.TestCase):
    def test_present(self):
        _, rows, _ = run_audit()
        self.assertEqual(rows["Color LCD"], (audit.INFO, "1728 x 1117 @ 120.00Hz, main display"))

    def test_absent(self):
        mac = FakeMac()
        mac.commands[("system_profiler", "SPDisplaysDataType", "-json")] = (
            0, json.dumps({"SPDisplaysDataType": [{"_name": "Apple M4"}]}))
        _, rows, _ = run_audit(mac)
        self.assertEqual(rows["Display"][0], audit.INFO)
        self.assertIn("None attached", rows["Display"][1])

    def test_odd_entries_are_skipped(self):
        data = json.loads(json.dumps(DISPLAYS))
        data["SPDisplaysDataType"][0]["spdisplays_ndrvs"].insert(0, None)
        data["SPDisplaysDataType"] += [None, "gpu", {"spdisplays_ndrvs": "Color LCD"}]
        mac = FakeMac()
        mac.commands[("system_profiler", "SPDisplaysDataType", "-json")] = (0, json.dumps(data))
        _, rows, _ = run_audit(mac)
        self.assertEqual(rows["Color LCD"], (audit.INFO, "1728 x 1117 @ 120.00Hz, main display"))

    def test_unparseable(self):
        mac = FakeMac()
        mac.commands[("system_profiler", "SPDisplaysDataType", "-json")] = (0, "Graphics/Displays:\n")
        _, rows, _ = run_audit(mac)
        self.assertEqual(rows["Display"], (audit.WARN, "Couldn't read it"))


class FakePath:
    def __init__(self, text):
        self.text = text

    def read_text(self, encoding=None):
        if self.text is None:
            raise FileNotFoundError(2, "No such file")
        return self.text


class Config(unittest.TestCase):
    def main_with(self, text):
        saved = audit.CONFIG_PATH
        audit.CONFIG_PATH = FakePath(text)
        err = io.StringIO()
        try:
            with contextlib.redirect_stderr(err):
                code = audit.main([], mac=FakeMac())
        finally:
            audit.CONFIG_PATH = saved
        return code, err.getvalue().strip()

    def test_repo_config_is_valid(self):
        audit.load_config(audit.CONFIG_PATH)

    def test_unknown_table(self):
        self.assertEqual(self.main_with(CONFIG + "\n[extras]\nx = 1\n"),
                         (2, "server.toml: unknown table [extras]"))

    def test_old_git_table_is_unknown(self):
        self.assertEqual(self.main_with(CONFIG + "\n[git]\ngithub = true\n"),
                         (2, "server.toml: unknown table [git]"))

    def test_unknown_key(self):
        self.assertEqual(self.main_with(CONFIG.replace("remote_login = false", "remote_login = false\nfoo = 1")),
                         (2, "server.toml: unknown key [sharing] foo"))

    def test_missing_required_key(self):
        self.assertEqual(self.main_with(CONFIG.replace("only_my_account = true", "")),
                         (2, "server.toml: missing key [rex] only_my_account"))

    def test_known_table_as_plain_value(self):
        text = "sharing = 1\n" + CONFIG.replace("[sharing]\nremote_login = false\n", "")
        self.assertEqual(self.main_with(text), (2, "server.toml: [sharing] should be a table"))

    def test_top_level_plain_value(self):
        self.assertEqual(self.main_with("extra = 1\n" + CONFIG), (2, "server.toml: unknown key extra"))

    def test_power_and_updates_are_optional(self):
        text = CONFIG[:CONFIG.index("[power]")] + CONFIG[CONFIG.index("[sharing]"):]
        cfg = audit.parse_config(text)
        mac = FakeMac()
        # FakeMac raises if the audit still runs these.
        del mac.commands[("pmset", "-g")]
        for pref in ("AutomaticallyInstallMacOSUpdates", "CriticalUpdateInstall", "ConfigDataInstall"):
            del mac.commands[update_cmd(pref)]
        sections, _, _ = run_audit(mac, cfg)
        self.assertEqual([label for _, label, _ in sections[0][1]], ["FileVault", "Automatic login"])

    def test_any_integer_power_key_is_allowed(self):
        data = audit.parse_config(CONFIG.replace("powernap = 0", "powernap = 0\nstandby = 0"))
        self.assertEqual(data["power"]["standby"], 0)

    def test_wrong_type(self):
        code, message = self.main_with(CONFIG.replace("filevault = false", 'filevault = "no"'))
        self.assertEqual(code, 2)
        self.assertIn("[boot] filevault", message)
        code, message = self.main_with(CONFIG.replace("sleep = 0", "sleep = true"))
        self.assertEqual(code, 2)
        self.assertIn("[power] sleep", message)

    def test_syntax_error(self):
        code, message = self.main_with(CONFIG + "\n[boot\n")
        self.assertEqual(code, 2)
        self.assertTrue(message.startswith("server.toml: "))
        self.assertEqual(len(message.splitlines()), 1)

    def test_missing_file(self):
        code, message = self.main_with(None)
        self.assertEqual(code, 2)
        self.assertIn("not found", message)

    def test_arguments_print_usage(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(audit.main(["--help"], mac=FakeMac()), 2)
        self.assertEqual(len(err.getvalue().strip().splitlines()), 2)

    def test_main_exits_zero_with_failures(self):
        mac = FakeMac()
        mac.ports.clear()
        saved = audit.CONFIG_PATH
        audit.CONFIG_PATH = FakePath(CONFIG)
        out = io.StringIO()
        try:
            with contextlib.redirect_stdout(out):
                self.assertEqual(audit.main([], mac=mac), 0)
        finally:
            audit.CONFIG_PATH = saved
        self.assertIn("1 item(s) need fixing", out.getvalue())


class RealMac(unittest.TestCase):
    """The real Mac class, with harmless commands only."""

    def test_run_returns_stdout(self):
        self.assertEqual(audit.Mac().run(["/bin/echo", "hi"]), (0, "hi\n"))

    def test_run_missing_program(self):
        self.assertEqual(audit.Mac().run(["/nonexistent/audit-test-program"])[0], 127)

    def test_run_timeout(self):
        self.assertEqual(audit.Mac().run(["/bin/sleep", "5"], timeout=0.2)[0], 124)

    def test_run_drops_stderr(self):
        self.assertEqual(audit.Mac().run(["/bin/sh", "-c", "echo out; echo err >&2"]), (0, "out\n"))

    def test_read_plist_missing_file(self):
        self.assertIsNone(audit.Mac().read_plist("/nonexistent/audit-test/Info.plist"))


class Guide(unittest.TestCase):
    def test_step_rejects_unknown_number(self):
        with self.assertRaises(KeyError):
            audit.step(99)

    def test_steps_match_guide_headings(self):
        lines = {line.strip() for line in (REPO / "docs" / "SETUP_GUIDE.md").read_text(encoding="utf-8").splitlines()}
        missing = [f"## {n}. {title}" for n, title in audit.GUIDE_STEPS.items() if f"## {n}. {title}" not in lines]
        self.assertEqual(missing, [])


if __name__ == "__main__":
    unittest.main()
