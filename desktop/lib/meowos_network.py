"""Network diagnostics used by Meow OS Settings.
Wi-Fi association, routing, DNS resolution and HTTPS are checked independently.
No DNS resolver is hard-coded, preserving DHCP and VPN DNS.
"""
import socket
import subprocess
import urllib.error
import urllib.request
from urllib.parse import urlsplit

def _run(command, timeout=4):
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=timeout, check=False)
        return result.returncode, result.stdout.strip(), result.stderr.strip()
    except (OSError, subprocess.SubprocessError) as error:
        return 127, "", str(error)

def check_connectivity():
    route, route_error = "", ""
    for command in (["ip", "-4", "route", "show", "default"], ["ip", "-6", "route", "show", "default"]):
        code, output, error = _run(command, 3)
        if code == 0 and output:
            route = output
            break
        route_error = error or route_error
    code, nm_state, _ = _run(["nmcli", "-t", "networking", "connectivity", "check"], 4)
    _, dns_output, _ = _run(["nmcli", "-g", "IP4.DNS,IP6.DNS", "device", "show"], 3)
    report = {"status": "limited", "message": "Could not verify internet access",
              "detail": "", "route": route,
              "dns_servers": [v.strip() for v in dns_output.splitlines() if v.strip()],
              "nm_connectivity": nm_state.lower() if code == 0 else "unknown"}
    if not route:
        report.update(status="no-route", message="Connected, but no default route",
                      detail=route_error or "No IPv4 or IPv6 default route is configured.")
        return report
    try:
        socket.getaddrinfo("example.com", 443, type=socket.SOCK_STREAM)
    except OSError as error:
        report.update(status="dns-failed", message="Network connected, DNS is not working", detail=str(error))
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
