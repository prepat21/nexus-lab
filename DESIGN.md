---
name: nexus-lab
description: A terminal in a dark bedroom, lit only by the lamp it controls.
colors:
  live: "#f3a35c"
  live-text: "#f3a35c"
  night-ground: "#08090b"
  pane: "#0c0e11"
  rule: "#1f232a"
  ink: "#c8c2b4"
  dim: "#8a8478"
  faint: "#847e73"
  log-ink: "#9b958a"
  hair: "#4a4f57"
  off: "#3a3f47"
  track: "#1b1f25"
  room-hairline: "#3a3d44"
  ok: "#9cc59a"
  err: "#ef6f61"
typography:
  body:
    fontFamily: "JB Mono, ui-monospace, Menlo, monospace"
    fontSize: "13px"
    fontWeight: 400
    lineHeight: 1.55
    fontFeature: "\"tnum\" 1"
  title:
    fontFamily: "JB Mono, ui-monospace, Menlo, monospace"
    fontSize: "13px"
    fontWeight: 700
    lineHeight: 1.55
  label:
    fontFamily: "JB Mono, ui-monospace, Menlo, monospace"
    fontSize: "12px"
    fontWeight: 500
    lineHeight: 1.55
    letterSpacing: "0.1em"
  annotation:
    fontFamily: "JB Mono, ui-monospace, Menlo, monospace"
    fontSize: "12px"
    fontWeight: 400
    lineHeight: 1.55
rounded:
  none: "0px"
  focus: "2px"
  bar: "3px"
  pill: "14px"
  round: "50%"
spacing:
  xs: "8px"
  sm: "10px"
  md: "14px"
  lg: "16px"
  gutter: "20px"
  target: "44px"
  row: "48px"
components:
  device-row:
    textColor: "{colors.ink}"
    height: "48px"
  device-row-offline:
    textColor: "{colors.faint}"
    height: "48px"
  switch-track:
    backgroundColor: "{colors.track}"
    rounded: "{rounded.pill}"
    width: "52px"
    height: "28px"
  switch-track-on:
    backgroundColor: "{colors.live}"
    rounded: "{rounded.pill}"
  switch-thumb:
    backgroundColor: "{colors.hair}"
    rounded: "{rounded.round}"
    size: "22px"
  switch-thumb-on:
    backgroundColor: "{colors.night-ground}"
    rounded: "{rounded.round}"
    size: "22px"
  range-track:
    backgroundColor: "{colors.track}"
    rounded: "{rounded.bar}"
    height: "6px"
  range-thumb:
    backgroundColor: "{colors.ink}"
    rounded: "{rounded.round}"
    size: "18px"
  colour-swatch:
    rounded: "{rounded.round}"
    size: "28px"
  section-header:
    textColor: "{colors.dim}"
    typography: "{typography.label}"
  terminal-log:
    textColor: "{colors.log-ink}"
    typography: "{typography.body}"
  terminal-prompt:
    textColor: "{colors.live-text}"
    typography: "{typography.body}"
    height: "48px"
    padding: "0 20px"
  status-line:
    backgroundColor: "{colors.night-ground}"
    textColor: "{colors.dim}"
    typography: "{typography.annotation}"
    height: "30px"
    padding: "0 20px"
  live-chip:
    textColor: "{colors.live-text}"
    typography: "{typography.body}"
---

# Design System: nexus-lab

## Overview

**Creative North Star: "The Lights-Out Terminal"**

nexus-lab is a terminal in a dark bedroom, lit only by the lamp. The page is near-black, a single monospace face at terminal density, hairline-ruled panes, and one three.js room that mirrors the real bulb. The only colour the interface owns is the bulb's own: whatever the lamp is emitting right now becomes the accent, and when the lamp is off the accent goes out with it. Everything else is warm night-safe grey on black, so a phone opened in bed does not glare.

The density is a console's, not a dashboard's. Information arrives as rows, readouts and log lines, not tiles or cards. Protocol truth (IPs, RSSI in dBm, signed/unsigned writes, raw `getPilot` JSON) is shown as plain text in the same face as everything else, because for this owner the wire is the content. Placeholder and unconnected devices are drawn desaturated and labelled as such, never decorated into looking live.

The layout is a fixed frame: a 44px top bar, a scene that fills the remaining width, a 520px control pane, and a 30px status line. Below 900px the scene becomes a 38vh band above the controls.

**Key Characteristics:**
- One accent, and it is data: `--live` is the bulb's real colour, rewritten by app.js on every state change.
- One face (JetBrains Mono variable, self-hosted as "JB Mono"), tabular numerals everywhere.
- Flat panes separated by 1px hairlines; no shadows, no cards.
- A low-poly three.js room with hairline edges, lit by the lamp itself.
- Standard controls (checkbox switch, range, buttons) dressed in mono, each with a 44px touch target.
- The off state dims the room and desaturates the colour controls.

## Colors

Black-and-bone terminal neutrals with one borrowed light: the bulb's.

### Primary
- **Live Lamp** (`live`, default amber shown in frontmatter): the bulb's actual colour, set on `:root` by app.js from `getPilot` (RGB, colour temperature converted from Kelvin, or the scene's colour). Fills the on-switch track, the brightness range fill, the live status dot and its 22% halo, text selection, and the lamp's emissive and point light in the room. When the bulb is off it becomes the Off Slate value, so the accent visibly goes dark.
- **Live Lamp, Legible** (`live-text`): the same colour lifted toward white in 12% steps until it reaches 4.5:1 against the pane. Used for every text and outline use of the accent: the live chip, the bulb's scene tag, the prompt, the caret, `.p` log lines, and focus rings. When the bulb is off it falls back to the Dim value.

### Neutral
- **Night Ground** (`night-ground`): page and three.js scene background and fog colour; also the browser theme colour.
- **Control Pane** (`pane`): the right-hand control column, one step up from the ground.
- **Hairline Rule** (`rule`): every 1px pane divider, section divider and the dashed rules between discovered devices.
- **Bone Ink** (`ink`): primary text, range thumbs, the selected-swatch ring (11:1 on ground).
- **Warm Dim** (`dim`): section headers, secondary annotations, top-bar keys, status line (5.3:1 on ground).
- **Warm Faint** (`faint`): the quietest text (offline device rows, ghost scene tags, the legend, placeholders, key brackets), held at 4.8:1 on the pane.
- **Log Ink** (`log-ink`): default terminal output text, between Bone Ink and Warm Dim.
- **Steel Hair** (`hair`): non-text strokes only: the switch thumb at rest, scrollbar thumbs, the wireframe ghost of an unconnected device. Never used for text (2.4:1).
- **Off Slate** (`off`): the dot of a device with no adapter, and the value `--live` takes when the lamp is off.
- **Track** (`track`): unfilled switch and range tracks.
- **Room Hairline** (`room-hairline`): the EdgesGeometry lines drawn on every solid mesh in the three.js room (at 70% opacity).

### Status
- **Signal Green** (`ok`): successful replies in the log, and the returning packet bead in the room.
- **Fault Red** (`err`): failed writes in the log, the "unreachable" device suffix, status-line errors.

### Named Rules
**The Borrowed Light Rule.** The interface has no brand accent of its own. The only chromatic UI colour is `--live`, and its value comes from the device. Never hard-code an accent hex into a component; reference `--live` for fills and `--live-text` for text and outlines.

**The Lift-Don't-Swap Rule.** When the live colour is too dark to read as text, lift the same hue toward white until it reaches 4.5:1 on the pane; never substitute a different colour.

**The Lights-Out Rule.** When the lamp is off, the accent goes to Off Slate, the halo is removed, and the colour swatches and white-temperature track drop to 40% opacity at 55% saturation until hovered or focused. Nothing bright stays lit in a dark room.

The six swatch colours and the white-temperature gradient (warm 2200K amber to cool 6500K blue-white) are device-colour data shown as controls, not palette tokens.

## Typography

**Display Font:** none
**Body Font:** JB Mono, the self-hosted JetBrains Mono variable font (weights 100 to 800), falling back to ui-monospace and Menlo
**Label/Mono Font:** the same face

**Character:** One monospace face at terminal density. Hierarchy comes from weight, letter-spacing, case and the three warm greys, never from size jumps.

### Hierarchy
- **Title** (700, 13px, 1.55): the "nexus-lab" wordmark in the top bar only.
- **Body** (400, 13px, 1.55, tabular numerals): device rows, control labels, readouts, log output, the prompt line.
- **Label** (500, 12px, 0.1em, uppercase): pane section headers (devices, eternal, log, discovered). The right-hand meta in the same header row drops back to 0.04em, lowercase.
- **Annotation** (400, 12px): scene tags, the orbit legend, the status line, footnotes. Scene tags drop to 11px when the scene is narrow.

### Named Rules
**The One Face Rule.** Every glyph on the page is JB Mono. Hierarchy is built from weight (400/500/700), uppercase tracking on section headers, and the ink, dim and faint greys. No second family and no display size.

**The Tabular Rule.** Numerals are always tabular (`font-variant-numeric: tabular-nums` on the body), so readouts like `100%`, `2700K` and `-84 dBm` do not jitter as they update.

**The Bracketed Key Rule.** Navigation is drawn as keyboard keys: the number is a `<kbd>` with literal `[` `]` brackets in Warm Faint, followed by the section name.

## Layout

The page is a full-height three-row grid with no page scroll: a 44px top bar, the main area, and a 30px status line (28px on phones). The main area is two columns: the scene fills the remaining width, and the control pane is fixed at 520px and scrolls internally. The top bar is a three-column grid (brand, centred section keys, live chip pushed right).

The 20px gutter is the horizontal inset for the top bar, every pane section, the prompt line and the status line. Pane sections pad 16px top and 18px bottom and end with a hairline rule. Rows inside a section are grids with a 14px gap and a 44px minimum height (48px for device rows and the prompt). A control row is label (96px), control (flexible), readout (64px, right-aligned). Swatches sit 8px apart.

The log section grows to fill leftover pane height, with its output capped at 8.5 lines and scrolling inside; the prompt line bleeds to the pane edges with its own top rule.

Below 900px: the section keys hide, the main area becomes a single column with the scene as a 38vh band above the controls, the control columns tighten to 84px / flexible / 56px, the status line keeps only reply, latency and signing, and discovered rows wrap their metadata onto a second line.

**The 44px Rule.** Every interactive target is at least 44px in its touch dimension. When the visible control is smaller (28px swatches, a 28px switch track), an invisible hit area pads it out.

## Elevation & Depth

The 2D interface is completely flat: no box shadows on panes, rows or controls. Depth is carried by tone (ground to pane, one step) and by 1px hairline rules. The only shadow-like treatments are state rings: the live dot's 3px halo at 22% of the live colour when the lamp is on, and the selected swatch's double ring (2px ground gap, then 1px Bone Ink).

All real depth lives in the three.js room: low-poly boxes in dark warm materials (roughness 0.92, no metalness), each outlined with Room Hairline edges, lit by a dim cool moonlight and hemisphere light plus the lamp's point light in the live colour. Fog in the ground colour fades the far edges into the page. The Mac carries a faint cool screen glow. Devices without an adapter are drawn as Steel Hair wireframes at 55% opacity.

### Named Rules
**The Lamp Is the Light Rule.** The room is lit by the bulb. Lamp colour and intensity follow the real device state, eased over time, and the room goes dark when the bulb is off. No decorative lighting tracks anything else.

**The Flat Pane Rule.** No shadows in the 2D interface. Separation is a 1px rule or a one-step tonal change, never elevation.

## Shapes

Panes and sections are square-cornered rectangles divided by 1px hairlines. Discovered-device rows use a dashed hairline to read as a provisional list. Round forms are reserved for things that represent a device or a value: status dots (9px circles), switch tracks (fully rounded, 14px radius) with round thumbs, round range thumbs on 3px-radius bars, and 28px circular colour swatches (the custom picker is a conic hue wheel). Focus rings are a 1px outline in Live Lamp, Legible, offset 3px, with a 2px radius.

## Components

### Device Row
Character: a line in a device table, not a card.
- **Structure:** status dot, name with dim protocol and IP suffix, right-aligned tabular RSSI, power switch, on a 12px / flexible / auto / auto grid, 48px tall.
- **Live device:** dot in the live colour; the name in Bone Ink.
- **Offline / no adapter:** the whole row in Warm Faint, an Off Slate dot, a disabled switch at 45% opacity, and an explanatory title. Unreachable devices append "· unreachable" in Fault Red.

### Power Switch
- **Shape:** a native checkbox with `role="switch"`, restyled as a 52×28px fully rounded track with a 22px round thumb, inside a 44px hit area.
- **Off:** Track fill, Steel Hair thumb.
- **On:** the track fills with the live colour; the thumb slides 24px and turns Night Ground.
- **Busy:** the track pulses (opacity to 55% over 1s) while a power write is in flight.
- **Focus:** 1px Live Lamp, Legible outline, offset 3px. Motion 220ms on the house ease.

### Range Controls
- **Brightness:** a 6px bar, filled with the live colour up to the current value over Track; 18px Bone Ink thumb with a 3px ground-coloured ring; 44px tall hit area; readout right-aligned in tabular Bone Ink.
- **White temperature:** the same control with its track painted as the 2200K to 6500K gradient. Its readout drops to Warm Faint when the bulb is not in white mode.
- **Disabled:** 40% opacity until the first state read arrives.

### Colour Swatches
- **Shape:** 28px circles with an invisible 8px hit-area pad (44px total).
- **Hover:** scale to 1.12 over 180ms.
- **Selected:** `aria-pressed="true"`, drawn with a 2px ground gap and 1px Bone Ink ring.
- **Custom:** a conic hue wheel wrapping a hidden native colour input.

### Terminal Log and Prompt
Character: a real command line, not a feed.
- **Output:** Log Ink, wrapping, capped at 8.5 lines with internal scroll. Line roles: echoed commands in Bone Ink, prompts in Live Lamp, Legible, successes in Signal Green, failures in Fault Red, raw JSON in Warm Dim. New lines fade and rise 3px over 250ms.
- **Prompt:** `nexus@bedroom $` in Live Lamp, Legible, then a borderless input in Bone Ink with a live-coloured caret and a Warm Faint placeholder. A full-bleed hairline sits above it; 48px tall.

### Section Header
- **Style:** Label type in Warm Dim on the left; a lowercase meta note on the right (count, "signed · hmac", "snapshot · not live yet"). 10px below the header.

### Top Bar and Status Line
- **Top bar:** bold wordmark plus a dim room name; centred bracketed keys in Warm Dim that brighten to Bone Ink on hover (200ms); a live chip on the right with the live dot and a plain-text state ("eternal · relax · 100%") in Live Lamp, Legible.
- **Status line:** 12px Warm Dim facts separated by 26px gaps (lan, adapters, last reply, latency, signing); errors switch to Fault Red.

### The Room (signature)
A three.js low-poly bedroom drawn at the left: walls, floor, bed, nightstand lamp, desk and Mac, every mesh outlined in Room Hairline. HTML tags in Annotation type float over their 3D anchors and push upward to avoid overlapping; the bulb's tag is in Live Lamp, Legible, and an unconnected device's tag is in Warm Faint. Drag to orbit. Each write sends a packet: a four-bead trail of shrinking, fading spheres along an arc from the Mac to the bulb over 520ms (ease-out cubic), and the reply returns as a Signal Green bead. The scene only renders while something is moving.

## Do's and Don'ts

### Do:
- **Do** take every accent from `--live` (fills) and `--live-text` (text, outlines, caret), and let app.js own their values.
- **Do** lift a dark live colour toward white until it reaches 4.5:1 on the pane, rather than swapping it for another colour.
- **Do** dim and desaturate bright controls when the lamp is off (opacity 0.4, saturate 0.55) and bring them back on hover or focus.
- **Do** separate regions with 1px Hairline Rule lines and a single tonal step (ground to pane).
- **Do** keep every interactive target at least 44px, padding small visible controls with an invisible hit area.
- **Do** show protocol truth (IPs, dBm, signing, raw JSON) in the same mono body text as everything else, with tabular numerals.
- **Do** draw devices without an adapter in Warm Faint, Off Slate and Steel Hair wireframe, and label them "no adapter", "snapshot" or "not live yet".
- **Do** use the house ease `cubic-bezier(.16, 1, .3, 1)` at 180 to 250ms for UI state, and drop all animation under `prefers-reduced-motion`.

### Don't:
- **Don't** introduce a fixed brand accent or a second chromatic UI colour; Signal Green and Fault Red are for status only.
- **Don't** build smart-home tiles or cards; devices are rows, controls are rows, the log is a terminal.
- **Don't** add a second typeface or a display size; hierarchy is weight, case and grey.
- **Don't** add drop shadows to panes or controls; the only rings are the live-dot halo and the selected-swatch ring.
- **Don't** use Steel Hair for text.
- **Don't** light the room with anything that does not follow the real lamp.
