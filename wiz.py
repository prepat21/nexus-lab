"""Talk to Philips WiZ bulbs over the local network (UDP 38899, JSON).

  python wiz.py discover
  python wiz.py <ip> state
  python wiz.py <ip> on | off
  python wiz.py <ip> dim <10-100>
  python wiz.py <ip> rgb <r> <g> <b>
  python wiz.py <ip> temp <2200-6500>
  python wiz.py <ip> raw '<json>'

Firmware 1.34+ may require signed writes ("Only verified controls" in the WiZ app).
Set WIZ_KEY to the home's udp_signing_key (32 hex chars, from WiZ app >
Settings > Integrations > Local integrations export) and writes are signed.
"""
import base64
import hashlib
import hmac
import json
import os
import socket
import sys
import time

PORT = 38899


def _load_env(path=os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")):
    key = os.environ.get("WIZ_KEY", "")
    if key and not (len(key) == 32 and all(c in "0123456789abcdefABCDEF" for c in key)):
        print("warning: ignoring malformed WIZ_KEY from environment", file=sys.stderr)
        del os.environ["WIZ_KEY"]
    if os.path.exists(path):
        for line in open(path):
            k, _, v = line.strip().partition("=")
            if k and v and not k.startswith("#"):
                os.environ.setdefault(k, v)


_load_env()


def _sock(timeout=1.0):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    s.settimeout(timeout)
    return s


def build(method, params=None, key=None):
    """Build a request; sign set* methods when a key is given."""
    params = dict(params or {})
    req = {"method": method, "params": params}
    if key and method.startswith("set"):
        params["sigTs"] = int(time.time())
        body = json.dumps(params, separators=(",", ":")).encode()
        mac = hmac.new(bytes.fromhex(key), body, hashlib.sha256).digest()
        req = {"method": method, "env": "pro", "params": params,
               "hmac": base64.b64encode(mac).decode()}
    return json.dumps(req, separators=(",", ":")).encode()


def send(ip, method, params=None, retries=3, key=None):
    msg = build(method, params, key or os.environ.get("WIZ_KEY"))
    with _sock() as s:
        for _ in range(retries):  # UDP: just resend on loss
            s.sendto(msg, (ip, PORT))
            try:
                data, _ = s.recvfrom(4096)
                return json.loads(data)
            except socket.timeout:
                continue
    raise TimeoutError(f"no reply from {ip}")


def discover(broadcast="255.255.255.255", seconds=3.0):
    msg = json.dumps({"method": "getPilot", "params": {}}).encode()
    found = {}
    with _sock(timeout=0.3) as s:
        end = time.time() + seconds
        while time.time() < end:
            s.sendto(msg, (broadcast, PORT))
            try:
                while True:
                    data, (ip, _) = s.recvfrom(4096)
                    found[ip] = json.loads(data).get("result", {})
            except socket.timeout:
                pass
    return found


def main(argv):
    if not argv or argv[0] == "discover":
        bulbs = discover(*argv[1:2])
        for ip, r in bulbs.items():
            print(ip, json.dumps(r))
        print(f"{len(bulbs)} bulb(s)")
        return
    ip, cmd, *rest = argv
    if cmd == "state":
        out = send(ip, "getPilot")
    elif cmd in ("on", "off"):
        out = send(ip, "setPilot", {"state": cmd == "on"})
    elif cmd == "dim":
        out = send(ip, "setPilot", {"dimming": int(rest[0])})
    elif cmd == "rgb":
        r, g, b = map(int, rest)
        out = send(ip, "setPilot", {"r": r, "g": g, "b": b})
    elif cmd == "temp":
        out = send(ip, "setPilot", {"temp": int(rest[0])})
    elif cmd == "info":
        out = {m: send(ip, m) for m in ("getSystemConfig", "getModelConfig")}
    elif cmd == "raw":
        q = json.loads(rest[0])
        out = send(ip, q["method"], q.get("params"))
    else:
        sys.exit(__doc__)
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main(sys.argv[1:])
