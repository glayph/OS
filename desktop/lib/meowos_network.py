"""Network diagnostics used by Meow OS Settings.
Wi-Fi association, routing, DNS resolution and HTTPS are checked independently.
No DNS resolver is hard-coded, preserving DHCP and VPN DNS.
"""
import socket
import subprocess
from urllib.parse import urlsplit

def _run(command, timeout=4):
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=timeout, check=False)
        return result.returncode, result.stdout.strip(), result.stderr.strip()
    except (OSError, subprocess.SubprocessError) as error:
        return 127, "", str(error)

def check_connectivity():
    import urllib.error          # here, not at the top: it is slow to load and every app start paid for it
    import urllib.request
    route, route_error, route_read = "", "", False
    for command in (["ip", "-4", "route", "show", "default"], ["ip", "-6", "route", "show", "default"]):
        code, output, error = _run(command, 3)
        route_read = route_read or code == 0
        if code == 0 and output:
            route = output
            break
        route_error = error or route_error
    code, nm_state, _ = _run(["nmcli", "-t", "networking", "connectivity", "check"], 4)
    dns_code, dns_output, _ = _run(["nmcli", "-g", "IP4.DNS,IP6.DNS", "device", "show"], 3)
    dns_servers = []
    if dns_code == 0:
        for line in dns_output.splitlines():
            for entry in line.split(" | "):
                value = entry.replace("\\:", ":").strip()
                if value and value not in dns_servers:
                    dns_servers.append(value)
    report = {"status": "limited", "message": "Could not verify internet access",
              "detail": "", "route": route,
              "dns_servers": dns_servers,
              "nm_connectivity": nm_state.lower() if code == 0 else "unknown"}
    if not route and route_read:
        # NetworkManager says "none" when nothing is connected at all.
        linked = report["nm_connectivity"] in ("full", "limited", "portal")
        report.update(status="no-route", message="Connected, but no default route" if linked else "Not connected",
                      detail="No IPv4 or IPv6 default route is configured.")
        return report
    # If `ip` itself failed, the route is unknown: fall back to NetworkManager state first.
    if not route and not route_read and report["nm_connectivity"] in ("none", "unknown"):
        report.update(status="no-route", message="Not connected",
                      detail="Could not read default route and NetworkManager reports no connection.")
        return report
    try:
        socket.getaddrinfo("example.com", 443, type=socket.SOCK_STREAM)
    except OSError as error:
        if not dns_servers:
            report.update(status="dns-failed", message="No DNS servers configured", detail=str(error))
        else:
            errno = getattr(error, "errno", None)
            if errno == socket.EAI_AGAIN:
                detail = "Temporary failure in name resolution."
            elif errno == socket.EAI_NONAME:
                detail = "Name or service not known."
            else:
                detail = str(error)
            report.update(status="dns-failed", message="Network connected, DNS is not working", detail=detail)
        return report
    request = urllib.request.Request("https://example.com/", headers={"User-Agent": "MeowOS-Network-Check/1.0"}, method="HEAD")
    try:
        response = urllib.request.urlopen(request, timeout=5)
    except urllib.error.HTTPError as error:
        response = error
    except Exception as error:
        report.update(status="https-failed", message="DNS works, but HTTPS is unreachable", detail=str(error))
        return report
    try:
        status = int(getattr(response, "status", getattr(response, "code", 0)) or 0)
        final_host = (urlsplit(response.geturl()).hostname or "").lower()
    finally:
        close = getattr(response, "close", None)
        if callable(close):
            close()
    if final_host and final_host != "example.com":
        report.update(status="portal", message="Wi-Fi sign-in may be required", detail=f"HTTPS redirected to {final_host}.")
        return report
    if not 200 <= status < 500:
        report.update(status="https-failed", message="DNS works, but HTTPS is unreachable", detail=f"HTTP {status}")
        return report
    report.update(status="online", message="Internet connection is working",
                  detail="Default route, DNS resolution and HTTPS request succeeded.")
    return report


# --- Wi-Fi (nmcli) -----------------------------------------------------------
# Every function takes the runner so that it can be tested without a radio.

def split_terse(line):
    """Split one line of `nmcli -t` output; ':' and '\\' inside values are backslash-escaped."""
    fields, current, escaped = [], "", False
    for char in line:
        if escaped:
            current, escaped = current + char, False
        elif char == "\\":
            escaped = True
        elif char == ":":
            fields.append(current)
            current = ""
        else:
            current += char
    fields.append(current)
    return fields


def parse_networks(output):
    """One entry per network name: the access point in use, otherwise the strongest."""
    best = {}
    for line in output.splitlines():
        fields = split_terse(line)
        if len(fields) != 4:
            continue
        if not fields[3]:
            fields[3] = "(Hidden network)"
        in_use, signal, security, ssid = fields
        entry = {"ssid": ssid, "active": in_use.strip() == "*",
                 "signal": int(signal) if signal.isdigit() else 0,
                 "security": "" if security in ("", "--") else security}
        other = best.get(ssid)
        if other is None or (entry["active"], entry["signal"]) > (other["active"], other["signal"]):
            best[ssid] = entry
    return sorted(best.values(), key=lambda n: (not n["active"], -n["signal"], n["ssid"].lower()))


def saved_profiles(run=_run):
    """{network name: profile id} for saved Wi-Fi connections (the two can differ)."""
    code, output, _ = run(["nmcli", "-t", "-f", "UUID,TYPE", "connection", "show"], 6)
    uuids = []
    for line in output.splitlines() if code == 0 else []:
        fields = split_terse(line)
        if len(fields) == 2 and fields[1] == "802-11-wireless":
            uuids.append(fields[0])
    saved = {}
    if not uuids:
        return saved
    if len(uuids) > 1:
        code_ssid, ssid_output, _ = run(["nmcli", "-g", "802-11-wireless.ssid", "connection", "show",
                                         "uuid", *uuids], 6)
        lines = ssid_output.splitlines() if code_ssid == 0 else []
        if len(lines) == len(uuids):
            for uuid, ssid in zip(uuids, lines):
                if ssid:
                    name = split_terse(ssid)[0] if "\\" in ssid else ssid
                    saved.setdefault(name, uuid)
            return saved
    for uuid in uuids:
        code_ssid, ssid, _ = run(["nmcli", "-g", "802-11-wireless.ssid", "connection", "show",
                                  "uuid", uuid], 4)
        if code_ssid == 0 and ssid:
            name = split_terse(ssid)[0] if "\\" in ssid else ssid
            saved.setdefault(name, uuid)
    return saved


def wifi_snapshot(rescan=False, run=_run):
    """Everything the Wi-Fi page shows, in one pass."""
    state = {"available": False, "enabled": False, "hardware": True, "networks": [], "saved": {}, "error": ""}
    code, output, error = run(["nmcli", "-t", "-f", "TYPE,STATE", "device"], 6)
    if code != 0:
        state["error"] = ("NetworkManager is not running." if code == 127 or not error else error)
        return state
    state["available"] = any(line.split(":")[0].strip().lower() == "wifi" for line in output.splitlines())
    if not state["available"]:
        return state
    rc, radio, err = run(["nmcli", "-t", "-f", "WIFI-HW,WIFI", "radio"], 4)
    if rc != 0:
        state["hardware"] = False
        state["enabled"] = False
        state["error"] = err or "Could not query Wi-Fi radio state."
        return state
    first_line = radio.splitlines()[0] if radio.splitlines() else ""
    flags = [part.strip().lower() for part in first_line.split(":")]
    state["hardware"] = bool(flags) and flags[0] != "disabled"
    state["enabled"] = bool(flags) and flags[-1] == "enabled"
    if state["enabled"]:
        code, output, error = run(["nmcli", "-t", "-f", "IN-USE,SIGNAL,SECURITY,SSID", "device", "wifi", "list",
                                   "--rescan", "yes" if rescan else "auto"], 25)
        if code == 0:
            state["networks"] = parse_networks(output)
            state["saved"] = saved_profiles(run)
        else:
            state["error"] = error
    return state


def ethernet_snapshot(run=_run):
    """List wired Ethernet interfaces with state and active connection name."""
    code, output, _ = run(["nmcli", "-t", "-f", "DEVICE,TYPE,STATE,CONNECTION", "device", "status"], 4)
    if code != 0:
        return []
    devices = []
    for line in output.splitlines():
        fields = split_terse(line)
        if len(fields) == 4 and fields[1] == "ethernet":
            devices.append({
                "device": fields[0],
                "state": fields[2],
                "connection": "" if fields[3] in ("", "--") else fields[3],
                "connected": fields[2] == "connected",
            })
    return devices


def airplane_status(run=_run):
    """True when both Wi-Fi and WWAN radios are disabled."""
    code, output, _ = run(["nmcli", "-t", "-f", "WIFI,WWAN", "radio", "all"], 4)
    if code != 0 or not output:
        return None
    fields = split_terse(output.splitlines()[0])
    if len(fields) < 1:
        return None
    return all(flag.strip().lower() == "disabled" for flag in fields if flag.strip())


def set_airplane(enabled, run=_run):
    """Enable or disable airplane mode via nmcli radio all."""
    state = "off" if enabled else "on"
    code, _, error = run(["nmcli", "radio", "all", state], 6)
    return code == 0, "" if code == 0 else (error or "Could not update radio state.")


def is_enterprise(security):
    return "802.1X" in security


def explain(error):
    """A short reason for a failed connection, from nmcli's message."""
    text = error.lower()
    if "secrets were required" in text or "802-11-wireless-security" in text or "password" in text:
        return "Wrong or missing password."
    if "no network with ssid" in text:
        return "The network is out of range."
    if "not authorized" in text or "insufficient privileges" in text:
        return "You are not allowed to change network settings."
    if "timeout" in text or "timed out" in text:
        return "The network did not answer in time."
    return error.strip().splitlines()[-1][:160] if error.strip() else "Could not connect."


def connect_wifi(ssid, password="", profile="", hidden=False, run=_run):
    """Join a network. Returns (ok, message). A failed first attempt leaves no broken profile."""
    if profile and not password:
        code, _, error = run(["nmcli", "-w", "30", "connection", "up", "uuid", profile], 40)
        return (code == 0, "" if code == 0 else explain(error))
    known = set(saved_profiles(run).values())
    command = ["nmcli", "-w", "30", "device", "wifi", "connect", ssid]
    if password:
        command += ["password", password]
    if hidden:
        command += ["hidden", "yes"]
    code, _, error = run(command, 40)
    if code == 0:
        if profile:
            after = saved_profiles(run).get(ssid)
            if after and after != profile:
                run(["nmcli", "connection", "delete", "uuid", profile], 10)
        return True, ""
    created = saved_profiles(run).get(ssid)
    if created and created not in known:
        run(["nmcli", "connection", "delete", "uuid", created], 10)
    return False, explain(error)
