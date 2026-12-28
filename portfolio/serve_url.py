"""Read-only selection of local HTTP reverse proxies from Tailscale Serve."""
import json
import re
import sys
from urllib.parse import urlsplit


def urls(status, port):
    result = set()
    for authority, web in status.get("Web", {}).items():
        if not re.fullmatch(r"[a-zA-Z0-9.-]+:[0-9]{1,5}", authority):
            continue
        host, listener = authority.split(":")
        tcp = status.get("TCP", {}).get(listener, {})
        if tcp.get("HTTPS") is True:
            scheme, default = "https", "443"
        elif tcp.get("HTTP") is True:
            scheme, default = "http", "80"
        else:
            continue
        for path, handler in web.get("Handlers", {}).items():
            if not re.fullmatch(r"/[a-zA-Z0-9._~/-]*", path) or ".." in path:
                continue
            target = urlsplit(handler.get("Proxy", ""))
            if (target.scheme == "http" and target.hostname in ("localhost", "127.0.0.1", "::1")
                    and target.port == port and target.path in ("", "/")
                    and not (target.username or target.password or target.query or target.fragment)):
                result.add(f"{scheme}://{host if listener == default else authority}{path}")
    return sorted(result)


if __name__ == "__main__":
    try:
        for url in urls(json.load(sys.stdin), int(sys.argv[1])):
            print(url)
    except (ValueError, TypeError, AttributeError):
        sys.exit("Configuration Serve non reconnue.")
