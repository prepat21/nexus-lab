# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

Delegated ("use impeccable"): one static HTML/CSS/JS page served by a small Python stdlib
server (`server.py`) that drives devices through local adapters such as `wiz.py`. There are no
build tools and nothing to install. It runs on the Mac and is reachable from any device on the
home Wi-Fi.

## Users

One person, the owner and tinkerer, in their own bedroom. They use phones and laptops about
equally: a phone from bed or the doorway, the Mac at the desk. The jobs are quick control
(lights on/off, brightness, colour) and watching or exploring what is on the home network.

## Product Purpose

nexus-lab is a local control plane for one bedroom's devices: a Philips WiZ bulb today, with a
Netgear Wi-Fi extender and others to come. It exists to explore networking and to use AI to
find and bridge devices that don't normally talk to each other. Success means one place to see
and control every device, working locally without vendor clouds.

## Positioning

It controls devices over their own local protocols (for example WiZ UDP with HMAC-signed
writes), not vendor apps or clouds. It also exposes the protocol-level truth that consumer apps
hide.

## Operating Context

- Home LAN 192.168.254.0/24, with the server on the Mac.
- The owner keeps using the vendor apps (WiZ phone app) side by side. nexus-lab does not
  replace them.

## Capabilities and Constraints

- Working: WiZ bulb "Eternal" at 192.168.254.190 (RGB, tunable white 2200–6500K, dimming
  10–100, scenes). Reads are unsigned. Writes need the home `udp_signing_key` from `.env`.
- Not yet integrated: Netgear Wi-Fi extender (local API unknown); BLE scanning exists
  (`scan.py`) but no device uses it.
- AI discovery is a direction, not a feature. Nothing is implemented.
- Undecided: authentication for the dashboard (currently LAN-only, no login).

## Brand Commitments

The name is "nexus-lab". No other brand assets exist.

## Evidence on Hand

- Real device data: `devices.json` (WiZ export: rooms, devices, traits) and live `getPilot`
  state.
- `data/ble-scan-2026-11-23.json`: one real BLE scan snapshot (`scan.py`): MyQ-65D, IDW25 and two
  unnamed advertisers. Vendor names beyond the manufacturer IDs are guesses and are marked "?".
- Absent: no real Netgear data and no live discovery yet. The UI must label these as snapshot or
  placeholder, never as live.

## Product Principles

1. **Local first**: control goes over the LAN protocol, and the cloud is never required.
2. **Show the wire**: IPs, MACs, signal, firmware and protocol details are features for this
   user, not clutter.
3. **Honest state**: show what the device actually reports, and mark placeholders and
   unconnected devices clearly.
4. **One adapter per device**: each device type plugs in behind a common shape, so adding the
   extender doesn't mean a redesign.
