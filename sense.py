"""Wi-Fi disturbance sensing from a single WiZ bulb.

Two signals, both local:

1. RSSI jitter. The bulb reports the strength of its own Wi-Fi link in every getPilot reply.
   A body moving near the bulb or across its path to the router changes that link. We poll
   ~10x/s and compare short-window variation with the quiet-room baseline. This measures
   *how much* the link is disturbed, never *where*: one bulb gives one number.

2. SpaceSense pushes. When WiZ's own motion sensing (needs 2+ WiZ lights in a room) acts on a
   light, the bulb pushes syncPilot with src "wfsens" (occupied) or "intl" (vacancy action) to
   clients that sent `registration`. We register and record those as first-class events.

Run standalone for a walk test:  python3 sense.py <bulb-ip>   (prints a live score bar)
"""
import collections
import json
import socket
import statistics
import threading
import time

PORT = 38899
PUSH_PORT = 38900
MOTION_SOURCES = {"wfsens": "spacesense: occupied", "intl": "spacesense: vacancy action", "pir": "pir sensor"}


def _lan_ip(peer):
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.connect((peer, 1))
        return s.getsockname()[0]


class Sensor:
    def __init__(self, ip, hz=10.0, window_s=1.5, baseline_s=45.0):
        self.ip, self.period = ip, 1.0 / hz
        self.window_s, self.baseline_s = window_s, baseline_s
        self.samples = collections.deque(maxlen=int(hz * 120))     # (t, rssi)
        self.events = collections.deque(maxlen=50)                  # dicts
        self.lock = threading.Lock()
        self.score = 0.0
        self.moving = False
        self._moving_since = None
        self.push_ok = False
        self.last_push = None
        self.push_src = None

    # ---------------------------------------------------------------- threads
    def start(self):
        for target in (self._poll, self._pushes):
            threading.Thread(target=target, daemon=True).start()
        return self

    def _poll(self):
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.settimeout(0.25)
        msg = json.dumps({"method": "getPilot", "params": {}}).encode()
        while True:
            t0 = time.time()
            try:
                sock.sendto(msg, (self.ip, PORT))
                rssi = json.loads(sock.recvfrom(4096)[0])["result"]["rssi"]
                with self.lock:
                    self.samples.append((t0, rssi))
                    self._update(t0)
            except (OSError, ValueError, KeyError):
                pass
            time.sleep(max(0.0, self.period - (time.time() - t0)))

    def _pushes(self):
        try:
            lis = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            lis.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            lis.bind(("0.0.0.0", PUSH_PORT))
            lis.settimeout(1.0)
            me = _lan_ip(self.ip)
        except OSError:
            return                                  # port taken: RSSI sensing still works
        reg = json.dumps({"method": "registration", "id": 1,
                          "params": {"phoneIp": me, "phoneMac": "a1b2c3d4e5f6", "register": True}}).encode()
        tx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        next_reg = 0.0
        while True:
            if time.time() >= next_reg:              # registrations lapse; refresh every 20 s
                tx.sendto(reg, (self.ip, PORT))
                next_reg = time.time() + 20
            try:
                data, _ = lis.recvfrom(8192)
                p = json.loads(data).get("params", {})
            except (OSError, ValueError):
                continue
            with self.lock:
                self.push_ok, self.last_push, self.push_src = True, time.time(), p.get("src")
                if p.get("src") in MOTION_SOURCES:
                    self.events.append({"t": time.time(), "kind": p["src"],
                                        "text": MOTION_SOURCES[p["src"]], "state": p.get("state")})

    # ---------------------------------------------------------------- scoring
    def _update(self, now):
        recent = [r for t, r in self.samples if now - t <= self.window_s]
        base = [r for t, r in self.samples if now - t <= self.baseline_s]
        if len(recent) < 6 or len(base) < 30:
            return
        # baseline noise: robust spread of the long window, floored so 1 dB quantisation doesn't explode it
        med = statistics.median(base)
        mad = statistics.median(abs(r - med) for r in base) * 1.4826
        sigma_b = max(0.7, mad)
        sigma_s = statistics.pstdev(recent)
        shift = abs(statistics.fmean(recent) - med)
        z = max(sigma_s / sigma_b, shift / sigma_b)
        raw = min(1.0, max(0.0, (z - 1.3) / 2.2))
        self.score = self.score * 0.6 + raw * 0.4                 # light smoothing
        was = self.moving
        if self.score > 0.35:
            self._moving_since = self._moving_since or now
            self.moving = now - self._moving_since > 0.4
        elif self.score < 0.2:
            self._moving_since, self.moving = None, False
        if self.moving and not was:
            self.events.append({"t": now, "kind": "rssi", "text": f"link disturbed · score {self.score:.2f}"})

    # ---------------------------------------------------------------- view
    def snapshot(self, seconds=15):
        with self.lock:
            now = time.time()
            hist = [[round(t - now, 2), r] for t, r in self.samples if now - t <= seconds]
            base = [r for t, r in self.samples if now - t <= self.baseline_s]
            return {
                "score": round(self.score, 3),
                "moving": self.moving,
                "rssi": self.samples[-1][1] if self.samples else None,
                "baseline": statistics.median(base) if base else None,
                "rate_hz": round(len(hist) / seconds, 1) if hist else 0,
                "history": hist,
                "events": [dict(e, ago=round(now - e["t"], 1)) for e in list(self.events)[-12:]],
                "pushes": {"ok": self.push_ok, "last_src": self.push_src,
                           "ago": round(now - self.last_push, 1) if self.last_push else None},
            }


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        sys.exit("usage: python3 sense.py <bulb-ip>")
    s = Sensor(sys.argv[1]).start()
    print("calibrating 5 s: stay still…")
    time.sleep(5)
    while True:
        snap = s.snapshot(2)
        bar = "#" * int(snap["score"] * 40)
        print(f"\r{snap['rssi']} dBm  score {snap['score']:.2f} {'MOVING' if snap['moving'] else '      '} |{bar:<40}|", end="", flush=True)
        time.sleep(0.2)
