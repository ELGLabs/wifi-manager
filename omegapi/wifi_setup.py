#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-only
"""Debian port of Onion's wifi-setup and wifi-manager command interface."""

import argparse
import base64
import getpass
import json
import os
import re
import subprocess
import sys
from pathlib import Path

OMEGA = "/usr/local/sbin/omega"
VERSION = "0.6.0"
MODIFY = {"add", "edit", "set", "clear", "remove", "priority", "enable", "disable"}


def call(*args, request=None):
    result = subprocess.run(
        [OMEGA, "wifi", *args],
        input=json.dumps(request) if request is not None else None,
        capture_output=True,
        text=True,
        timeout=38 if request else 1700,
    )
    if result.returncode:
        raise ValueError(
            result.stderr.strip().splitlines()[-1]
            if result.stderr.strip()
            else "Wi-Fi command failed"
        )
    return result.stdout


def manage(req):
    return json.loads(call("manage", request=req))


def choose(title, options):
    print(title)
    for i, value in enumerate(options, 1):
        print(f"{i}) {value}")
    print("q) Exit")
    selected = input("Selection: ").strip()
    if selected.lower() == "q":
        raise SystemExit(0)
    if not selected.isdecimal() or not 1 <= int(selected) <= len(options):
        raise ValueError("Invalid selection")
    return int(selected) - 1


def interactive():
    print("Onion Omega Wifi Setup")
    choice = choose(
        "Select from the following",
        ["Scan for Wifi networks", "Type network info", "List configured networks"],
    )
    if choice == 2:
        return dict(action="list", role="station")
    if choice == 0:
        networks = manage({"action": "scan"})["results"]
        networks = [item for item in networks if item["encryption"] == "psk2"]
        if not networks:
            raise ValueError("No compatible WPA2 networks found")
        labels = [f"{item['ssid']}  ({item['signal']} dBm)" for item in networks]
        ssid = networks[choose("Select Wifi network", labels)]["ssid"]
    else:
        ssid = input("SSID: ")
    return dict(
        action="set",
        role="station",
        ssid=ssid,
        password=getpass.getpass("WPA2 passphrase: "),
    )


def parser():
    p = argparse.ArgumentParser(
        prog="wifisetup", allow_abbrev=False, description=__doc__
    )
    p.add_argument(
        "action",
        nargs="?",
        choices=[
            "add",
            "edit",
            "remove",
            "priority",
            "enable",
            "disable",
            "info",
            "list",
            "clear",
            "scan",
            "status",
            "apply",
        ],
    )
    p.add_argument(
        "-ap", "-accesspoint", action="store_true", help="Configure the board's AP"
    )
    p.add_argument("-ssid")
    p.add_argument(
        "-bssid", "--bssid", help="Select one router radio or use auto to allow roaming"
    )
    p.add_argument("-encr", "-auth", default="psk2", metavar="psk2")
    secret = p.add_mutually_exclusive_group()
    secret.add_argument(
        "-password", help="Legacy form, visible in history. Prefer the prompt."
    )
    secret.add_argument("--password-stdin", action="store_true")
    p.add_argument("-move", choices=["up", "down", "top", "bottom"])
    p.add_argument("-channel", type=int, choices=range(1, 12))
    p.add_argument("-ip", dest="address", help="Local AP address, e.g. 192.168.9.1")
    p.add_argument(
        "-hidden", choices=("0", "1"), help="Hide (1) or broadcast (0) the AP name"
    )
    p.add_argument("-j", "-json", "--json", action="store_true")
    p.add_argument("-v", action="store_true")
    p.add_argument(
        "-b64", action="store_true", help="Decode SSID and password arguments"
    )
    p.add_argument(
        "--no-reload", action="store_true", help="Stage changes until wifi reload"
    )
    p.add_argument("--version", action="version", version=VERSION)
    return p


def request(o):
    if o.encr.lower() not in ("psk2", "wpa2", "wpa2-psk"):
        raise ValueError("Use WPA2-PSK (psk2). WEP and open APs are not supported.")
    action = o.action or ("set" if o.ssid else None)
    if action is None:
        if o.json or o.ap:
            raise ValueError("Choose an action")
        return interactive()
    if o.b64:
        for field in ("ssid", "password", "bssid"):
            value = getattr(o, field)
            if value is not None:
                setattr(o, field, base64.b64decode(value, validate=True).decode())
    if (
        action in ("add", "edit", "priority", "remove", "info", "enable", "disable")
        and not o.ssid
        and not (o.ap and action in ("edit", "info"))
    ):
        raise ValueError("Specify -ssid")
    if action == "priority" and not o.move:
        raise ValueError("Specify -move")
    if o.channel is not None and not o.ap:
        raise ValueError("-channel is an AP setting")
    req = dict(action=action, role="ap" if o.ap else "station")
    if o.bssid is not None:
        if o.ap or action not in ("set", "edit", "add"):
            raise ValueError("Use -bssid with a station configuration")
        value = o.bssid.lower()
        if value == "auto":
            req["bssid"] = None
        elif (
            re.fullmatch(r"(?:[a-f0-9]{2}:){5}[a-f0-9]{2}", value)
            and not int(value[:2], 16) & 1
            and value != "00:00:00:00:00:00"
        ):
            req["bssid"] = value
        else:
            raise ValueError("Expected a unicast BSSID or auto")
    if o.address is not None:
        if not o.ap or action not in ("set", "edit", "add"):
            raise ValueError("Use -ip with an AP configuration")
        req["address"] = o.address
    if o.hidden is not None:
        if not o.ap or action not in ("set", "edit", "add"):
            raise ValueError("Use -hidden with an AP configuration")
        req["hidden"] = o.hidden == "1"
    if o.ap and action in ("enable", "disable"):
        raise ValueError("Use UART for AP shutdown")
    for key in ("ssid", "channel", "move"):
        if getattr(o, key) is not None:
            req[key] = getattr(o, key)
    if action in ("add", "edit", "set"):
        if o.password_stdin:
            if sys.stdin.isatty():
                raise ValueError("Use a pipe with --password-stdin")
            o.password = sys.stdin.readline(128).rstrip("\r\n")
        if (
            o.password is None
            and o.channel is None
            and o.hidden is None
            and o.address is None
            and not (action == "edit" and o.bssid is not None)
        ):
            if o.json or not sys.stdin.isatty():
                raise ValueError("Supply the passphrase through --password-stdin")
            o.password = getpass.getpass("WPA2 passphrase: ")
        if o.password is not None:
            req["password"] = o.password
    return req


def reload_wifi():
    # Detach the command from the SSH connection that it will cycle.
    with open("/run/omega-wifi-reload.log", "wb") as log:
        subprocess.Popen(
            [OMEGA, "wifi", "reload"],
            start_new_session=True,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=log,
        )


def wifi(argv):
    p = argparse.ArgumentParser(
        prog=Path(sys.argv[0]).name, description="Control OmegaPI Wi-Fi services"
    )
    p.add_argument(
        "action",
        nargs="?",
        default="reload",
        choices=("up", "down", "reload", "restart", "status", "scan", "list"),
    )
    p.add_argument("-j", action="store_true")
    o = p.parse_args(argv)
    if o.action == "down":
        return subprocess.call([OMEGA, "wifi", "disconnect"])
    if o.action in ("up", "restart", "reload"):
        return subprocess.call([OMEGA, "wifi", "reload"])
    if o.action == "status" and not o.j:
        return subprocess.call([OMEGA, "wifi", "status"])
    print(json.dumps(manage(dict(action=o.action)), indent=2))
    return 0


def main(argv):
    if Path(sys.argv[0]).name in ("wifi", "wifimanager", "wifi-manager"):
        return wifi(argv)
    opts = parser().parse_args(argv)
    req = request(opts)
    if req["action"] == "apply":
        return wifi(["reload"])
    data = manage(req)
    if req["action"] in MODIFY:
        if opts.no_reload or (opts.ap and req["action"] in ("remove", "clear")):
            data["status"] = (
                "Saved. Run wifi reload to apply. Use serial to disable the AP."
            )
        else:
            data["status"] = "Saved. Wi-Fi will restart. Reconnect to the board."
            reload_wifi()
    print(json.dumps(data, indent=None if opts.json else 2))
    return 0


if __name__ == "__main__":
    os.umask(0o077)
    try:
        sys.exit(main(sys.argv[1:]))
    except (ValueError, OSError, EOFError, subprocess.SubprocessError) as exc:
        msg = str(exc) if isinstance(exc, ValueError) else "Wi-Fi operation failed"
        print(
            json.dumps({"success": False, "error": msg}),
            file=sys.stdout
            if any(flag in sys.argv for flag in ("-j", "-json", "--json"))
            else sys.stderr,
        )
        sys.exit(1)
