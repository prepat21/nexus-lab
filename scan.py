"""Scan for nearby BLE devices and flag likely Philips Hue / Signify bulbs.

Usage: .venv/bin/python scan.py [seconds]
"""
import asyncio
import sys

from bleak import BleakScanner

# Signify (Philips Hue) identifiers
HUE_SERVICE_UUIDS = {
    "0000fe0f-0000-1000-8000-00805f9b34fb",  # Signify 16-bit service (advertised)
    "932c32bd-0000-47a2-835a-a8d455b859dd",  # Hue light control service
}
SIGNIFY_COMPANY_ID = 0x010F  # Signify Netherlands B.V.


def looks_like_hue(name, adv):
    uuids = {u.lower() for u in adv.service_uuids}
    return bool(
        uuids & HUE_SERVICE_UUIDS
        or SIGNIFY_COMPANY_ID in adv.manufacturer_data
        or (name and "hue" in name.lower())
    )


async def main(seconds: float):
    print(f"Scanning for {seconds:.0f}s...\n")
    found = await BleakScanner.discover(timeout=seconds, return_adv=True)
    rows = sorted(found.values(), key=lambda da: da[1].rssi, reverse=True)
    for device, adv in rows:
        name = adv.local_name or device.name or "?"
        tag = "  <-- HUE?" if looks_like_hue(name, adv) else ""
        print(f"{adv.rssi:>4} dBm  {device.address}  {name}{tag}")
        if tag or "-v" in sys.argv:
            print(f"          services: {adv.service_uuids}")
            print(f"          mfr: { {hex(k): v.hex() for k, v in adv.manufacturer_data.items()} }")
            print(f"          svc data: { {k: v.hex() for k, v in adv.service_data.items()} }")
    print(f"\n{len(rows)} devices")


if __name__ == "__main__":
    secs = next((float(a) for a in sys.argv[1:] if a.replace(".", "").isdigit()), 10)
    asyncio.run(main(secs))
