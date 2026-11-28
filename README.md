# nexus-lab

**A terminal for your bedroom.** It's a local control plane for smart-home devices. It talks to each device in its own protocol on your LAN, with no vendor cloud and no hub.

![nexus-lab console: a three.js model of the room lit by the real bulb, with a terminal pane for devices, controls and a command line](docs/console.png)

The 3D lamp is lit by the real bulb. Its colour and brightness come from the bulb's live state, and that colour is the interface's only accent. Turn the light off from the console, the WiZ app or the wall switch, and the room goes dark here too.

## What it does

| Device | Status | How |
|---|---|---|
| **Philips WiZ** RGB bulb | ✅ full control: power, brightness, white 2200–6500 K, colour, scenes | JSON-RPC over UDP 38899. Writes are HMAC-signed on firmware 1.34+ ([details](#wiz-firmware-134-signed-writes)) |
| **Chamberlain myQ** garage opener | 👁 read-only: online, Wi-Fi signal, uptime, cloud link | The opener's unauthenticated info page over HTTP. No door state ([why](#why-the-garage-door-is-read-only)) |
| **Netgear** Wi-Fi extender | ⏳ placeholder | Adapter not written yet |
| Nearby **BLE** devices | 📸 snapshot | `scan.py` results, shown as "discovered" |

The console has:
- **A three.js room** (bedroom and garage) that you can drag to orbit. Labels show each device's address.
- **Standard controls**: switches, sliders and swatches, all with ≥44 px touch targets, so it works from a phone in bed.
- **A command line** with history (↑/↓). Type `help`, `eternal off`, `dim 40`, `color violet`, `scene candlelight`, `garage`, `ls`, or `raw` to see the bulb's last signed reply.

## Quick start

Python 3.10+ only, with no dependencies. three.js and the font are vendored, so it works offline.

```sh
git clone https://github.com/prepat21/nexus-lab && cd nexus-lab
cp nexus.config.example.json nexus.config.json   # put your devices' LAN IPs in here
python3 wiz.py discover                          # finds WiZ bulbs by broadcast
python3 server.py                                # → http://localhost:8420
```

To use it from your phone, open `http://<your-computer's-LAN-IP>:8420` on the same Wi-Fi. The server prints the address when it starts.

> [!WARNING]
> The server listens on all interfaces and has **no login**, so anyone on your Wi-Fi can change your lights. Run `python3 server.py --host 127.0.0.1` to keep it on your computer only.

### WiZ firmware 1.34+: signed writes

Newer WiZ firmware has a per-home setting under **WiZ app → Settings → Security → Local communication**:

- **All controls**: plain `setPilot` works and no key is needed.
- **Only verified controls**: unsigned writes fail with a misleading `-32602 Invalid params`. You need the home's signing key:
  1. In the WiZ app, go to **Settings → Integrations → Local integrations → Get the link**. The link is valid for 15 minutes.
  2. The link downloads a JSON file. The link itself is not the key: the key is the file's 32-hex-character `udp_signing_key`.
  3. Put `WIZ_KEY=<that key>` in `.env`, which is gitignored. `wiz.py` and the server load it automatically.

The signature format, worked out from the bulb's replies:

```jsonc
{ "method": "setPilot", "env": "pro",
  "params": { "state": true, "sigTs": 1795493598 },             // sigTs = unix time; stale ones are rejected
  "hmac": "base64( HMAC-SHA256( hex-decoded key, compact params JSON ) )" }
```

A wrong key returns `-32605 Security error`, which at least confirms the format is right. Reads (`getPilot`, `getSystemConfig`, …) are never signed.

## How it works

```mermaid
flowchart LR
  B[browser<br/>web/ · three.js] -- "GET /api/devices<br/>POST /api/devices/:id/pilot" --> S[server.py<br/>stdlib HTTP]
  S -- "UDP 38899 · signed JSON-RPC" --> W[WiZ bulb]
  S -- "HTTP GET / (info JSON)" --> M[myQ opener]
  S -. "adapter: TODO" .-> N[Netgear extender]
```

- **`server.py`** serves `web/` and a small JSON API. Each device in `nexus.config.json` names an *adapter* (`wiz`, `myq`, …). Adding a device type means adding an adapter, not redesigning the page.
- **`web/`** is plain HTML, CSS and an ES module, with no build step. It polls every 4 s, applies changes optimistically, and rolls back if the device refuses.
- The visual direction ("Lights-Out Terminal") and its rules are written down in [`DESIGN.md`](DESIGN.md) and [`PRODUCT.md`](PRODUCT.md).

## Findings along the way

### Why the garage door is read-only

The opener is a Chamberlain **B4310**, which uses **Security+ 3.0**. None of the usual routes work:
- It opens only TCP 80, and that serves an info page (model, serial, RSSI, uptime) with **no door state**.
- It talks to the cloud only, over mTLS MQTT.
- It has no HomeKit or Matter.
- Chamberlain blocks third-party access to the myQ cloud, apart from approved partners.
- [ratgdo](https://paulwieland.github.io/ratgdo/) doesn't support Security+ 3.0.

So the console shows what is real, and draws the door as an outline. Getting real door state would take an add-on tilt or Matter sensor.

### WiZ SpaceSense (Wi-Fi motion sensing)

SpaceSense needs **two or more WiZ lights in a room**, and it has no local occupancy API. It shows up locally only as a side effect: after you send `registration`, the bulb pushes `syncPilot` messages to UDP 38900. When SpaceSense acts on a light, the push has `src: "wfsens"` (someone came in) or `src: "intl"` (the room-empty action). Manual changes show as `udp`, `ios2` or `andr2`.

`sense.py` is an unverified experiment that scores a single bulb's RSSI jitter as a crude motion signal. It isn't wired into the UI until a walk test proves it works.

## Other tools in here

| File | What |
|---|---|
| `wiz.py` | WiZ CLI: `discover`, `state`, `on`/`off`, `dim`, `rgb`, `temp`, `info`, `raw '<json>'`. |
| `scan.py` | BLE scanner (needs `pip install bleak`) that flags Philips Hue/Signify bulbs. |
| `sense.py` | RSSI-jitter motion experiment: `python3 sense.py <bulb-ip>`. |
| `mag.py` | Network remote for Infomir MAG set-top boxes (TCP 40611; protocol from [magic-remote](https://github.com/rgerganov/magic-remote)). Not tested yet. |
| `dashcam.py` | Records a Veement V300 dashcam's Wi-Fi preview to MP4 clips (ffmpeg), and optionally uploads a session to a private Cloudflare R2 bucket with `wrangler`. |

## Credits & licenses

- Code: [MIT](LICENSE).
- [three.js](https://threejs.org) r170 (MIT): [`web/vendor/LICENSE-three.txt`](web/vendor/LICENSE-three.txt).
- [JetBrains Mono](https://www.jetbrains.com/lp/mono/) (SIL OFL 1.1): [`web/fonts/OFL.txt`](web/fonts/OFL.txt).
- The WiZ local-protocol details build on [pywizlight](https://github.com/sbidy/pywizlight) and the Home Assistant community.

Not affiliated with Signify (WiZ), Chamberlain or Netgear.
