---
version: 1
slug: "web-index-html"
primary_target: "web/index.html"
related_targets: []
---

# Surface: nexus-lab console (web/index.html)

Mode: Operate. Audience: the owner, on a phone in a dark bedroom or the Mac at the desk. Task: switch Eternal on and off and set brightness, white or colour; see the true state and the raw protocol; preview upcoming devices (Netgear extender) and discovered-device triage. User pins: "less of a dashboard, more terminal style with some nice three.js graphics."

## Direction contract

THESIS: a terminal in a dark bedroom, lit only by the lamp. A three.js room mirrors the real bulb's state, and that live colour is the interface's only accent. It refuses the smart-home tile grid.

OWN-WORLD: near-black ground #08090b, panes #0e1013, hairline rules #1f232a, ink #c8c2b4, dim annotations in a night-safe warm grey, and accent = the bulb's live colour (CSS var --live, updated from getPilot). One mono face at terminal density, standard controls (switch, range, buttons) dressed in mono. Offline devices drawn desaturated.

STORY: open it and see the room glowing the colour the real lamp is right now. Tap the switch (or type `eternal off`), and a packet flies from the Mac to the bulb, the room goes dark, and the signed reply prints.

FIRST VIEWPORT: a top bar (name, tab keys, live chip). Left 1fr: three.js low-poly bedroom with Mac, bulb and ghost extender nodes. Right 520px: devices list with power switches; the Eternal control block (brightness, white, colour swatches); a terminal log with an input line. Bottom status line. Below 900px: the scene shrinks to a 38vh band above the controls.

FORM: Lights-Out Terminal, position 5 of 7 on the round-2 grounded list. seed:dd96ae8329b3c151. Raises: Saville (only the live device decodes to colour), Star Atlas (night-vision amber, no glare), Variable Specimen (one slider continuously re-renders scene + readout), Warm App (≥44px touch targets).

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
