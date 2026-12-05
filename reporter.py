#!/usr/bin/env python3
"""Lightweight roaming-safe network counter reporter for GLPI devices.

Reports raw rx/tx bytes to the home NUC (192.168.0.202:8104) every 2 seconds ONLY
when on the home 192.168.0.1 LAN and the NUC responds with service=="home-net-clock".
When away at college or offline, backs off silently with zero traffic inflation.
"""

import argparse
import json
import os
import platform
import re
import socket
import subprocess
import time
import urllib.request

DEFAULT_TARGET = "http://192.168.0.202:8104"
HOME_GATEWAY_IP = "192.168.0.1"

_CACHED_IFACE = {"ts": 0.0, "iface": "", "gw_ok": True}


def get_macos_route_info():
    now = time.time()
    if _CACHED_IFACE["iface"] and now - _CACHED_IFACE["ts"] < 15.0:
        return _CACHED_IFACE["iface"], _CACHED_IFACE["gw_ok"]
    out = subprocess.check_output(["route", "-n", "get", "default"], text=True, timeout=1.5)
    iface = "en0"
    gw = ""
    for line in out.splitlines():
        line = line.strip()
        if line.startswith("interface:"):
            iface = line.split(":", 1)[1].strip()
        elif line.startswith("gateway:"):
            gw = line.split(":", 1)[1].strip()
    gw_ok = (gw == HOME_GATEWAY_IP)
    _CACHED_IFACE["iface"] = iface
    _CACHED_IFACE["gw_ok"] = gw_ok
    _CACHED_IFACE["ts"] = now
    return iface, gw_ok


def read_macos_bytes():
    iface, gw_ok = get_macos_route_info()
    if not gw_ok:
        return None
    out = subprocess.check_output(["netstat", "-ibn", "-I", iface], text=True, timeout=1.5)
    lines = [l for l in out.splitlines() if l.strip()]
    if len(lines) < 2:
        return None
    headers = lines[0].split()
    try:
        ib_idx = headers.index("Ibytes")
        ob_idx = headers.index("Obytes")
    except ValueError:
        return None
    for line in lines[1:]:
        cols = line.split()
        if len(cols) > max(ib_idx, ob_idx) and "<Link#" in line:
            return iface, int(cols[ib_idx]), int(cols[ob_idx])
    return None


def get_linux_route_info():
    now = time.time()
    if _CACHED_IFACE["iface"] and now - _CACHED_IFACE["ts"] < 15.0:
        return _CACHED_IFACE["iface"], _CACHED_IFACE["gw_ok"]
    iface = "eth0"
    gw_ok = False
    with open("/proc/net/route", "r", encoding="utf-8") as f:
        next(f, None)
        for line in f:
            cols = line.split()
            if len(cols) >= 3 and cols[1] == "00000000":
                iface = cols[0]
                # 192.168.0.1 in little-endian hex on x86/arm64 is 0100A8C0
                gw_hex = cols[2].upper()
                gw_ok = gw_hex in ("0100A8C0", "C0A80001")
                break
    _CACHED_IFACE["iface"] = iface
    _CACHED_IFACE["gw_ok"] = gw_ok
    _CACHED_IFACE["ts"] = now
    return iface, gw_ok


def read_linux_bytes():
    iface, gw_ok = get_linux_route_info()
    if not gw_ok:
        return None
    with open(f"/sys/class/net/{iface}/statistics/rx_bytes", "r", encoding="utf-8") as f:
        rx = int(f.read().strip())
    with open(f"/sys/class/net/{iface}/statistics/tx_bytes", "r", encoding="utf-8") as f:
        tx = int(f.read().strip())
    return iface, rx, tx


def read_windows_bytes():
    out = subprocess.check_output(["netstat", "-e"], text=True, timeout=2.0)
    for line in out.splitlines():
        if line.strip().lower().startswith("bytes"):
            nums = re.findall(r"\d+", line)
            if len(nums) >= 2:
                return "net", int(nums[0]), int(nums[1])
    return None


def read_counters():
    system = platform.system()
    if system == "Darwin":
        return read_macos_bytes()
    if system == "Linux":
        return read_linux_bytes()
    if system == "Windows":
        return read_windows_bytes()
    return None


def send_report(target_url, host_name, iface, rx, tx):
    body = json.dumps({
        "host": host_name,
        "iface": iface,
        "rx_bytes": rx,
        "tx_bytes": tx,
    }).encode("utf-8")
    req = urllib.request.Request(
        target_url.rstrip("/") + "/api/report",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=1.0) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        return data.get("service") == "home-net-clock"


def main():
    parser = argparse.ArgumentParser(description="GLPI NetClock telemetry reporter")
    parser.add_argument("--target", default=DEFAULT_TARGET, help="NetClock LAN URL")
    parser.add_argument("--name", default=os.environ.get("NETCLOCK_HOST") or socket.gethostname(), help="Device name")
    parser.add_argument("--once", action="store_true", help="Send one report and exit")
    args = parser.parse_args()

    while True:
        try:
            counters = read_counters()
            if counters is None:
                if args.once:
                    return
                time.sleep(10.0)
                continue

            iface, rx, tx = counters
            ok = send_report(args.target, args.name, iface, rx, tx)
            if args.once:
                print("ok" if ok else "failed")
                return
            time.sleep(2.0 if ok else 10.0)
        except Exception:
            if args.once:
                return
            time.sleep(10.0)


if __name__ == "__main__":
    main()
