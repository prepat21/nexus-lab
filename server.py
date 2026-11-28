"""nexus-lab local server: serves the dashboard and a small JSON API over device adapters.

  python3 server.py            # http://localhost:8420 (also reachable from phones on the LAN)
  python3 server.py --port 9000 --host 127.0.0.1

API
  GET  /api/devices                  all devices with live state
  POST /api/devices/<id>/pilot       {"state": bool, "dimming": 10-100, "temp": K, "r","g","b", "sceneId"}
"""
import argparse
import json
import socket
import time
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import wiz

ROOT = Path(__file__).parent
STATIC = ROOT / "web"

# Device registry. Each device names its adapter; adding a device type means adding an adapter.
# Your addresses live in nexus.config.json (gitignored); the example file is the fallback.
_cfg_path = ROOT / "nexus.config.json"
if not _cfg_path.exists():
    print("note: nexus.config.json not found, using nexus.config.example.json (copy it and edit the IPs)")
    _cfg_path = ROOT / "nexus.config.example.json"
DEVICES = json.loads(_cfg_path.read_text())["devices"]

# Merge real traits from the WiZ export when present (gitignored; no secrets in it).
try:
    _export = {d["mac_address"]: d for d in json.loads((ROOT / "devices.json").read_text())["devices"]}
except (OSError, ValueError, KeyError):
    _export = {}

ALLOWED = {"state": bool, "dimming": int, "temp": int, "r": int, "g": int, "b": int, "sceneId": int}
LIMITS = {"dimming": (10, 100), "temp": (2200, 6500), "r": (0, 255), "g": (0, 255), "b": (0, 255),
          "sceneId": (1, 35)}


def wiz_read(dev):
    t0 = time.monotonic()
    reply = wiz.send(dev["ip"], "getPilot", retries=2)
    ms = round((time.monotonic() - t0) * 1000)
    res = reply.get("result", {})
    traits = _export.get(res.get("mac", ""), {}).get("traits", {})
    return {"online": True, "latency_ms": ms, "pilot": res, "traits": traits,
            "fw": _export.get(res.get("mac", ""), {}).get("fw_version"), "raw": reply}


def myq_read(dev):
    """The opener's unauthenticated info page: identity and link health only. It carries no door state."""
    t0 = time.monotonic()
    with urllib.request.urlopen(f"http://{dev['ip']}/", timeout=1.5) as r:
        info = json.loads(r.read())
    return {"online": True, "latency_ms": round((time.monotonic() - t0) * 1000),
            "model": info.get("Model Number"), "rssi": info.get("RSSI"),
            "internet": info.get("Internet Connected") == "Yes",
            "powered": info.get("Powered Time"), "connected": info.get("Connected Time"),
            "ssid": info.get("SSID"), "channel": info.get("Wi-Fi Channel"),
            "door": None}   # unknown by design: Security+ 3.0 exposes no local door state


def device_view(dev_id):
    dev = DEVICES[dev_id]
    out = {"id": dev_id, **{k: v for k, v in dev.items()}}
    if dev["adapter"] == "wiz":
        try:
            out.update(wiz_read(dev))
        except (TimeoutError, OSError) as e:
            out.update(online=False, error=str(e))
    elif dev["adapter"] == "myq":
        try:
            out.update(myq_read(dev))
        except (OSError, ValueError) as e:
            out.update(online=False, error=str(e))
    else:
        out.update(online=None)
    return out


def clean_pilot(body):
    params = {}
    for k, typ in ALLOWED.items():
        if k in body:
            v = typ(body[k])
            if k in LIMITS:
                lo, hi = LIMITS[k]
                v = max(lo, min(hi, v))
            params[k] = v
    if not params:
        raise ValueError("no supported fields")
    return params


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(STATIC), **kw)

    def end_headers(self):
        if not self.path.startswith("/api/"):
            self.send_header("Cache-Control", "no-cache")   # always revalidate local edits
        super().end_headers()

    def log_message(self, fmt, *args):
        if args and "/api/" in str(args[0]):
            super().log_message(fmt, *args)

    def _json(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/api/devices":
            ip = lan_ip()
            return self._json(200, {"devices": [device_view(d) for d in DEVICES], "ts": time.time(),
                                    "host": {"ip": ip, "subnet": ip.rsplit(".", 1)[0] + ".0/24"}})
        return super().do_GET()

    def do_POST(self):
        parts = self.path.strip("/").split("/")
        if len(parts) == 4 and parts[:2] == ["api", "devices"] and parts[3] == "pilot":
            dev = DEVICES.get(parts[2])
            if not dev or dev["adapter"] != "wiz":
                return self._json(404, {"error": "unknown or uncontrollable device"})
            try:
                n = int(self.headers.get("Content-Length", 0))
                params = clean_pilot(json.loads(self.rfile.read(n) or b"{}"))
                reply = wiz.send(dev["ip"], "setPilot", params)
            except (ValueError, TypeError) as e:
                return self._json(400, {"error": str(e)})
            except (TimeoutError, OSError) as e:
                return self._json(504, {"error": str(e)})
            if "error" in reply:
                return self._json(502, {"error": reply["error"].get("message"), "raw": reply})
            return self._json(200, {"sent": params, "raw": reply, "device": device_view(parts[2])})
        return self._json(404, {"error": "not found"})


def lan_ip():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("8.8.8.8", 53))      # UDP connect sends nothing; it just picks the LAN interface
            return s.getsockname()[0]
        except OSError:
            return "127.0.0.1"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=8420)
    a = ap.parse_args()
    if "eternal" in DEVICES and not wiz.os.environ.get("WIZ_KEY"):
        print("warning: WIZ_KEY not set; bulb writes will fail on firmware 1.34+")
    print(f"nexus-lab on http://localhost:{a.port}  ·  phone: http://{lan_ip()}:{a.port}")
    ThreadingHTTPServer((a.host, a.port), Handler).serve_forever()
