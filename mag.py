"""Talk to an Infomir MAG set-top box (MAG520w3) over its network remote (TCP 40611).

  python3 mag.py find                     # sweep the /24 for boxes with the remote port open
  python3 mag.py pair <ip>                # box shows a 6-digit code on the TV; saves it to .env
  python3 mag.py key up up ok             # send one or more keys (see `keys`)
  python3 mag.py text 'star trek'         # type text into the focused field
  python3 mag.py ping
  python3 mag.py keys                     # list key names

Needs Settings > System settings > Remote control = ON on the box.

Protocol (reverse-engineered by xakcop.com/post/magic-remote, github.com/rgerganov/magic-remote):
  frame   = 00 00 00 01 <len> 00 | 32-byte ASCII command | JSON body
  body    = plaintext for pairing-req / connect-req, AES-128-CFB (128-bit segments) otherwise
  key     = SHA1(pairing_code + fixed salt)[:16], fixed IV
The pairing code is the shared secret, so .env holds it (MAG_CODE). Stdlib only: the AES below is a
small pure-Python block encrypt, which is all CFB needs; messages are tens of bytes.
"""
import json
import os
import secrets
import socket
import sys
import hashlib

PORT = 40611
ENV = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
SALT = bytes([8, 56, 154, 132, 29, 181, 211, 74])
IV = bytes([18, 111, 241, 33, 102, 71, 144, 109, 192, 233, 6, 153, 180, 99, 222, 101])
DESCR = "nexus-lab"

KEYS = {
    "up": 189, "down": 190, "left": 191, "right": 171, "ok": 172,
    "home": 141, "back": 143, "info": 157, "tv": 138, "power": 140,
    "vol+": 146, "vol-": 147, "mute": 176, "ch+": 188, "ch-": 145,
    "play": 139, "rew": 150, "ff": 144,
    "red": 178, "green": 177, "yellow": 185, "blue": 186,
    **{str(d): 128 + d for d in range(10)},
}


# ---------------------------------------------------------------- AES-128 (encrypt direction only)
def _xt(a):
    return ((a << 1) ^ 0x1B) & 0xFF if a & 0x80 else a << 1


def _sbox():
    # brute-force GF(2^8) inverses once at import, then the affine transform
    def mul(a, b):
        r = 0
        while b:
            if b & 1:
                r ^= a
            a, b = _xt(a), b >> 1
        return r
    inverse = [0] * 256
    for a in range(1, 256):
        for b in range(1, 256):
            if mul(a, b) == 1:
                inverse[a] = b
                break
    box = []
    for x in range(256):
        s = q = inverse[x]
        for _ in range(4):
            q = ((q << 1) | (q >> 7)) & 0xFF
            s ^= q
        box.append(s ^ 0x63)
    return box


SBOX = _sbox()


def _expand(key):
    w = [list(key[i:i + 4]) for i in range(0, 16, 4)]
    rcon = 1
    for i in range(4, 44):
        t = list(w[i - 1])
        if i % 4 == 0:
            t = [SBOX[b] for b in t[1:] + t[:1]]
            t[0] ^= rcon
            rcon = _xt(rcon)
        w.append([a ^ b for a, b in zip(w[i - 4], t)])
    return [sum(w[r * 4:r * 4 + 4], []) for r in range(11)]


def _encrypt_block(rk, block):
    s = [b ^ k for b, k in zip(block, rk[0])]
    for rnd in range(1, 11):
        s = [SBOX[b] for b in s]
        s = [s[(i + 4 * (i % 4)) % 16] for i in range(16)]          # ShiftRows (column-major)
        if rnd != 10:
            out = []
            for c in range(4):
                a = s[4 * c:4 * c + 4]
                t = a[0] ^ a[1] ^ a[2] ^ a[3]
                out += [a[i] ^ t ^ _xt(a[i] ^ a[(i + 1) % 4]) for i in range(4)]
            s = out
        s = [b ^ k for b, k in zip(s, rk[rnd])]
    return bytes(s)


def _cfb(code, data, decrypt=False):
    rk = _expand(hashlib.sha1(code.encode() + SALT).digest()[:16])
    out, prev = bytearray(), IV
    for i in range(0, len(data), 16):
        chunk = data[i:i + 16]
        ks = _encrypt_block(rk, prev)
        res = bytes(a ^ b for a, b in zip(chunk, ks))
        out += res
        prev = (chunk if decrypt else res).ljust(16, b"\0")
    return bytes(out)


# ---------------------------------------------------------------- framing
# The 32-byte command fields, verbatim from the reference client. Mostly the name repeated, but not
# always (the keyboard one ends "...keyms"), so don't generate them.
CMDS = {
    "pairing-req": "pairing-reqpairing-reqpairing-re",
    "pairing-complete-req": "pairing-complete-reqpairing-comp",
    "connect-req": "connect-reqconnect-reqconnect-re",
    "ping-req": "ping-reqping-reqping-reqping-req",
    "rc-code-req": "rc-code-reqrc-code-reqrc-code-re",
    "msg-rc-kb-key-req": "msg-rc-kb-key-reqmsg-rc-kb-keyms",
}
assert all(len(v) == 32 for v in CMDS.values())
PLAIN = {"pairing-req", "connect-req"}


def frame(name, body, code):
    raw = json.dumps(body, separators=(",", ":")).encode()
    if name not in PLAIN:
        raw = _cfb(code, raw)
    msg = bytearray(b"\x00\x00\x00\x01\x00\x00") + CMDS[name].encode() + raw
    if len(msg) > 255:
        raise ValueError("message too long for the 1-byte length field")
    msg[4] = len(msg)
    return bytes(msg)


def parse(data, code):
    """Split a reply into (command, body). Body is decrypted JSON when it decodes, else hex."""
    cmd, body = data[6:38].decode("ascii", "replace"), data[38:]
    for raw in (_cfb(code, body, decrypt=True) if code else None, body):
        if raw is None:
            continue
        try:
            return cmd, json.loads(raw)
        except ValueError:
            pass
    return cmd, {"undecoded": body.hex()}


# ---------------------------------------------------------------- config
def load_env():
    cfg = {}
    if os.path.exists(ENV):
        for line in open(ENV):
            k, _, v = line.strip().partition("=")
            if k.startswith("MAG_") and v:
                cfg[k] = v
    cfg.update({k: v for k, v in os.environ.items() if k.startswith("MAG_")})
    return cfg


def save_env(updates):
    lines = [l for l in (open(ENV).read().splitlines() if os.path.exists(ENV) else [])
             if l.partition("=")[0] not in updates]
    lines += [f"{k}={v}" for k, v in updates.items()]
    fd = os.open(ENV, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write("\n".join(lines) + "\n")


# ---------------------------------------------------------------- client
class Box:
    def __init__(self, ip=None, code=None, dev_id=None, timeout=3.0):
        cfg = load_env()
        self.ip = ip or cfg.get("MAG_IP")
        self.code = code or cfg.get("MAG_CODE")
        self.dev_id = dev_id or cfg.get("MAG_DEV_ID")
        self.timeout = timeout
        self.sock = None
        if not self.ip:
            raise SystemExit("no box IP: run `mag.py find`, then `mag.py pair <ip>`")

    def _id(self):
        return {"dev_id": self.dev_id, "dev_descr": DESCR}

    def _send(self, name, body, expect_reply=True):
        self.sock.sendall(frame(name, body, self.code))
        if not expect_reply:
            return None
        return parse(self.sock.recv(4096), self.code)

    def __enter__(self):
        if not (self.code and self.dev_id):
            raise SystemExit("not paired: run `mag.py pair <ip>` first")
        self.sock = socket.create_connection((self.ip, PORT), timeout=self.timeout)
        self.replies = [self._send("connect-req", self._id())]
        self.replies.append(self._send("ping-req", {"dev_id": self.dev_id}))
        return self

    def __exit__(self, *exc):
        self.sock.close()

    def key(self, name):
        rc = KEYS[name] if name in KEYS else int(name)
        self._send("rc-code-req", {**self._id(), "rc_code": rc}, expect_reply=False)
        return self._send("ping-req", {"dev_id": self.dev_id})

    def char(self, c):
        o = ord(c)
        self._send("msg-rc-kb-key-req", {**self._id(), "kb_key_code": o, "meta": 0, "ucode": o},
                   expect_reply=False)


def pair(ip):
    dev_id = secrets.token_hex(8)
    with socket.create_connection((ip, PORT), timeout=5) as s:
        s.sendall(frame("pairing-req", {"dev_id": dev_id, "dev_descr": DESCR}, None))
        code = input("Enter the 6-digit code shown on the TV: ").strip()
        if not (len(code) == 6 and code.isdigit()):
            raise SystemExit("the code must be 6 digits")
        s.sendall(frame("pairing-complete-req", {"dev_id": dev_id, "dev_descr": DESCR}, code))
        s.settimeout(5)
        reply = parse(s.recv(4096), code)
    print("reply:", reply)
    if "undecoded" in reply[1]:
        raise SystemExit("reply did not decrypt: wrong code? (nothing saved)")
    save_env({"MAG_IP": ip, "MAG_CODE": code, "MAG_DEV_ID": dev_id})
    print("paired; saved MAG_IP, MAG_CODE, MAG_DEV_ID to .env")


def find(prefix=None, port=PORT):
    import concurrent.futures as cf
    if prefix is None:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))
            prefix = s.getsockname()[0].rsplit(".", 1)[0]

    def probe(i):
        try:
            socket.create_connection((f"{prefix}.{i}", port), timeout=0.8).close()
            return f"{prefix}.{i}"
        except OSError:
            return None
    with cf.ThreadPoolExecutor(254) as ex:
        return [ip for ip in ex.map(probe, range(1, 255)) if ip]


def main(argv):
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__)
        return
    cmd, args = argv[0], argv[1:]
    if cmd == "find":
        hits = find()
        print("\n".join(hits) if hits else f"no host answers on TCP {PORT}. Is Remote control ON?")
    elif cmd == "pair":
        pair(args[0])
    elif cmd == "keys":
        print("  ".join(KEYS))
    elif cmd == "ping":
        with Box() as b:
            print(b.replies)
    elif cmd == "key":
        bad = [k for k in args if k not in KEYS and not k.isdigit()]
        if bad or not args:
            raise SystemExit(f"unknown key(s) {bad}. Try: mag.py keys")
        with Box() as b:
            for k in args:
                print(k, b.key(k))
    elif cmd == "text":
        with Box() as b:
            for c in " ".join(args):
                b.char(c)
        print("sent", len(" ".join(args)), "chars")
    else:
        raise SystemExit(f"unknown command {cmd!r}; see mag.py --help")


if __name__ == "__main__":
    main(sys.argv[1:])
