import * as THREE from "three";

/* ---------------------------------------------------------------- state */
const DEVICE = "eternal";
const $ = (s) => document.querySelector(s);
const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;

let pilot = null;        // last known getPilot result (optimistic edits applied)
let lastRaw = null;      // last raw protocol reply
let inflight = 0;
let lastReplyAt = 0;

const SCENES = {
  1: ["ocean", [40, 110, 255]], 2: ["romance", [255, 60, 120]], 3: ["sunset", [255, 110, 40]],
  4: ["party", [200, 40, 255]], 5: ["fireplace", [255, 90, 20]], 6: ["cozy", [255, 140, 60]],
  7: ["forest", [40, 200, 80]], 8: ["pastel colors", [190, 160, 255]], 9: ["wake up", 3000],
  10: ["bedtime", 2400], 11: ["warm white", 2700], 12: ["daylight", 4200], 13: ["cool white", 6500],
  14: ["night light", [255, 110, 30]], 15: ["focus", 4500], 16: ["relax", 2700], 17: ["true colors", 4000],
  18: ["tv time", 3000], 19: ["plantgrowth", [210, 60, 255]], 20: ["spring", [120, 230, 120]],
  21: ["summer", [255, 200, 60]], 22: ["fall", [255, 120, 30]], 23: ["deep dive", [20, 70, 220]],
  24: ["jungle", [30, 190, 90]], 25: ["mojito", [80, 230, 160]], 26: ["club", [255, 0, 160]],
  27: ["christmas", [255, 30, 30]], 28: ["halloween", [255, 110, 0]], 29: ["candlelight", 2200],
  30: ["golden white", 2700], 31: ["pulse", 3500], 32: ["steampunk", [255, 120, 40]],
};
const NAMED = { red: [255, 30, 20], amber: [255, 120, 40], orange: [255, 110, 20], magenta: [255, 0, 140],
  pink: [255, 80, 160], violet: [120, 40, 255], purple: [150, 40, 255], blue: [30, 90, 255],
  cyan: [0, 200, 255], green: [0, 200, 120], white: 4000, warm: 2700, cool: 6500 };

/* kelvin → rgb (Tanner Helland approximation) */
function kelvinToRgb(k) {
  const t = k / 100;
  const r = t <= 66 ? 255 : 329.698727446 * Math.pow(t - 60, -0.1332047592);
  const g = t <= 66 ? 99.4708025861 * Math.log(t) - 161.1195681661 : 288.1221695283 * Math.pow(t - 60, -0.0755148492);
  const b = t >= 66 ? 255 : t <= 19 ? 0 : 138.5177312231 * Math.log(t - 10) - 305.0447927307;
  return [r, g, b].map((v) => Math.max(0, Math.min(255, Math.round(v))));
}
function pilotRgb(p) {
  if (!p) return [138, 132, 120];
  if (p.r !== undefined && p.g !== undefined && p.b !== undefined && (p.r + p.g + p.b) > 0) return [p.r, p.g, p.b];
  if (p.temp) return kelvinToRgb(p.temp);
  const s = SCENES[p.sceneId];
  if (s) return Array.isArray(s[1]) ? s[1] : kelvinToRgb(s[1]);
  return kelvinToRgb(2700);
}
const hex = (rgb) => "#" + rgb.map((v) => v.toString(16).padStart(2, "0")).join("");
function lum([r, g, b]) {
  const f = (c) => { c /= 255; return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4); };
  return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
}
/* lift a colour toward white until it reads at 4.5:1 on the pane */
function readable(rgb) {
  const bg = lum([12, 14, 17]);
  let c = rgb.slice();
  for (let i = 0; i < 20 && (lum(c) + 0.05) / (bg + 0.05) < 4.5; i++) c = c.map((v) => Math.round(v + (255 - v) * 0.12));
  return c;
}
function describe(p) {
  if (!p) return "unknown";
  if (!p.state) return "off";
  const parts = [];
  if (p.r !== undefined && (p.r + p.g + p.b) > 0) parts.push(hex([p.r, p.g, p.b]));
  else if (p.temp) parts.push(`${p.temp}K`);
  else if (SCENES[p.sceneId]) parts.push(SCENES[p.sceneId][0]);
  if (p.dimming !== undefined) parts.push(`${p.dimming}%`);
  return parts.join(" · ");
}

/* ---------------------------------------------------------------- three.js room */
const canvas = $("#gl");
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: "low-power" });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.outputColorSpace = THREE.SRGBColorSpace;

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x08090b);
scene.fog = new THREE.Fog(0x08090b, 16, 30);
const camera = new THREE.PerspectiveCamera(38, 1, 0.1, 60);

const hairline = new THREE.LineBasicMaterial({ color: 0x3a3d44, transparent: true, opacity: 0.7 });
const mat = (color, o = {}) => new THREE.MeshStandardMaterial({ color, roughness: 0.92, metalness: 0, ...o });
function box(w, h, d, m, x, y, z, parent = scene) {
  const mesh = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), m);
  mesh.position.set(x, y, z); mesh.castShadow = mesh.receiveShadow = true;
  if (!m.wireframe) mesh.add(new THREE.LineSegments(new THREE.EdgesGeometry(mesh.geometry), hairline));
  parent.add(mesh); return mesh;
}

// shell: floor + two walls, cut away toward the viewer
const W = 6, D = 5, H = 2.8;
box(W, 0.1, D, mat(0x2a261f), 0, -0.05, 0);
box(W, H, 0.1, mat(0x24262c), 0, H / 2, -D / 2);
box(0.1, H, D, mat(0x202228), -W / 2, H / 2, 0);
// skirting hairlines
const edge = new THREE.LineBasicMaterial({ color: 0x2a2d33 });
const edges = new THREE.BufferGeometry().setFromPoints([
  new THREE.Vector3(W / 2, 0.002, -D / 2 + 0.05), new THREE.Vector3(-W / 2 + 0.05, 0.002, -D / 2 + 0.05),
  new THREE.Vector3(-W / 2 + 0.05, 0.002, D / 2),
]);
scene.add(new THREE.Line(edges, edge));

// bed against the back wall
box(1.9, 0.32, 2.4, mat(0x2b241b), -1.35, 0.16, -1.2);
box(1.8, 0.2, 2.2, mat(0x3a3a3e), -1.35, 0.42, -1.2);
box(1.82, 0.08, 1.4, mat(0x2a3140), -1.35, 0.55, -0.75);
box(0.65, 0.14, 0.38, mat(0x4a4a50), -1.75, 0.6, -2.1);
box(0.65, 0.14, 0.38, mat(0x4a4a50), -0.95, 0.6, -2.1);
box(1.9, 1.0, 0.08, mat(0x241e17), -1.35, 0.5, -2.42);

// nightstand + lamp
box(0.55, 0.55, 0.5, mat(0x241e17), 0.0, 0.275, -2.1);
const lamp = new THREE.Group(); lamp.position.set(0.0, 0.55, -2.1); scene.add(lamp);
const base = new THREE.Mesh(new THREE.CylinderGeometry(0.1, 0.13, 0.05, 24), mat(0x2d2f34, { metalness: 0.4, roughness: 0.5 }));
base.position.y = 0.025; base.castShadow = true; lamp.add(base);
const stem = new THREE.Mesh(new THREE.CylinderGeometry(0.012, 0.012, 0.42, 8), mat(0x2d2f34, { metalness: 0.4 }));
stem.position.y = 0.26; lamp.add(stem);
const bulbMat = new THREE.MeshStandardMaterial({ color: 0x111111, emissive: 0xf3a35c, emissiveIntensity: 2 });
const bulb = new THREE.Mesh(new THREE.SphereGeometry(0.075, 24, 16), bulbMat);
bulb.position.y = 0.52; lamp.add(bulb);
const shadeMat = new THREE.MeshStandardMaterial({ color: 0x2a2620, side: THREE.DoubleSide, emissive: 0xf3a35c, emissiveIntensity: 0.25, roughness: 1 });
const shade = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.26, 0.28, 32, 1, true), shadeMat);
shade.position.y = 0.55; lamp.add(shade);
const lampLight = new THREE.PointLight(0xf3a35c, 6, 9, 1.6);
lampLight.position.set(0, 0.5, 0); lampLight.castShadow = true;
lampLight.shadow.mapSize.set(1024, 1024); lampLight.shadow.bias = -0.004; lampLight.shadow.normalBias = 0.03;
lamp.add(lampLight);

// desk + this mac on the left wall
box(0.7, 0.06, 1.5, mat(0x241e17), -2.6, 0.74, 1.1);
box(0.05, 0.74, 0.05, mat(0x1d1a15), -2.9, 0.37, 0.4); box(0.05, 0.74, 0.05, mat(0x1d1a15), -2.3, 0.37, 0.4);
box(0.05, 0.74, 0.05, mat(0x1d1a15), -2.9, 0.37, 1.8); box(0.05, 0.74, 0.05, mat(0x1d1a15), -2.3, 0.37, 1.8);
const mac = new THREE.Group(); mac.position.set(-2.55, 0.77, 1.1); scene.add(mac);
box(0.34, 0.015, 0.48, mat(0x55585e, { metalness: 0.6, roughness: 0.4 }), 0, 0.008, 0, mac);
const screen = box(0.015, 0.32, 0.48, new THREE.MeshStandardMaterial({ color: 0x0a0c10, emissive: 0x8fa6c8, emissiveIntensity: 0.35 }), -0.16, 0.17, 0, mac);
screen.rotation.z = -0.18;
const macGlow = new THREE.PointLight(0x7d93b8, 0.6, 2.2, 2); macGlow.position.set(0.1, 0.25, 0); mac.add(macGlow);

// netgear extender: plugged into the back wall, drawn as a ghost (no adapter yet)
const ghost = new THREE.MeshBasicMaterial({ color: 0x4a4f57, wireframe: true, transparent: true, opacity: 0.55 });
const ext = box(0.22, 0.3, 0.07, ghost, 1.9, 0.45, -2.4); ext.castShadow = false;

// garage: a second room in front of the bedroom. The opener is real (read-only); the door is drawn
// as an outline because Security+ 3.0 exposes no door state locally, so open/closed stays unknown.
const GZ = 5, GX = -1;                                   // garage centre
box(4, 0.1, 4, mat(0x1d1c1a), GX, -0.05, GZ);           // slab
box(0.1, 2.4, 4, mat(0x1c1e22), GX - 2, 1.2, GZ);      // side wall
box(0.4, 2.4, 0.12, mat(0x1c1e22), GX - 1.8, 1.2, GZ + 2);   // door jambs + header
box(0.4, 2.4, 0.12, mat(0x1c1e22), GX + 1.8, 1.2, GZ + 2);
box(4, 0.4, 0.12, mat(0x1c1e22), GX, 2.2, GZ + 2);
const doorLines = new THREE.LineBasicMaterial({ color: 0x847e73, transparent: true, opacity: 0.55 });
for (let i = 0; i < 4; i++) {                            // four sectional panels, outline only
  const panel = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.BoxGeometry(3.2, 0.48, 0.04)), doorLines);
  panel.position.set(GX, 0.26 + i * 0.5, GZ + 2); scene.add(panel);
}
const opener = new THREE.Group(); opener.position.set(GX, 2.15, GZ - 0.4); scene.add(opener);
box(0.5, 0.2, 0.7, mat(0x3a3c40, { metalness: 0.3, roughness: 0.6 }), 0, 0, 0, opener);
box(0.06, 0.05, 2.2, mat(0x2d2f34, { metalness: 0.5 }), 0, 0.02, 1.4, opener);       // rail to the door
const openerLed = new THREE.Mesh(new THREE.SphereGeometry(0.03, 10, 8), new THREE.MeshBasicMaterial({ color: 0x3a3f47 }));
openerLed.position.set(0, -0.11, -0.2); opener.add(openerLed);

// moonlight from the cut-away side so the room reads when the lamp is off
const hemi = new THREE.HemisphereLight(0x3a4a6a, 0x0a0a0a, 1.8); scene.add(hemi);
const moon = new THREE.DirectionalLight(0x6a7ea6, 1.5); moon.position.set(4, 6, 5); scene.add(moon);

// anchors for the html tags
const anchors = {
  mac: () => mac.localToWorld(new THREE.Vector3(-0.16, 0.5, 0)),
  bulb: () => lamp.localToWorld(new THREE.Vector3(0, 0.86, 0)),
  ext: () => ext.position.clone().add(new THREE.Vector3(0, 0.3, 0)),
  garage: () => opener.localToWorld(new THREE.Vector3(0, 0.35, 0)),
};
const tags = [...document.querySelectorAll(".tag")];

/* packets: a lit bead travelling the LAN arc between the mac and the bulb */
const packets = [];
const packetGeo = new THREE.SphereGeometry(0.035, 12, 8);
function arc(from, to) {
  const mid = from.clone().lerp(to, 0.5); mid.y += 1.1;
  return new THREE.QuadraticBezierCurve3(from, mid, to);
}
function sendPacket(dir = "out", color) {
  const a = mac.localToWorld(new THREE.Vector3(-0.1, 0.3, 0)), b = lamp.localToWorld(new THREE.Vector3(0, 0.52, 0));
  const curve = dir === "out" ? arc(a, b) : arc(b, a);
  const m = new THREE.MeshBasicMaterial({ color: color ?? 0xc8c2b4, transparent: true });
  const trail = [0, 1, 2, 3].map((i) => {
    const s = new THREE.Mesh(packetGeo, m.clone()); s.scale.setScalar(1 - i * 0.2); s.material.opacity = 1 - i * 0.22;
    scene.add(s); return s;
  });
  packets.push({ curve, trail, t0: performance.now(), dur: reduceMotion ? 1 : 520 });
  wake();
}

/* light transitions */
const cur = { color: new THREE.Color(0xf3a35c), power: 0 };
const target = { color: new THREE.Color(0xf3a35c), power: 0 };
function applyLight(p) {
  const rgb = pilotRgb(p);
  target.color.setRGB(rgb[0] / 255, rgb[1] / 255, rgb[2] / 255, THREE.SRGBColorSpace);
  target.power = p && p.state ? (p.dimming ?? 100) / 100 : 0;
  if (reduceMotion) { cur.color.copy(target.color); cur.power = target.power; }
  wake();
}
function stepLight(dt) {
  const k = 1 - Math.exp(-dt / 90);
  cur.color.lerp(target.color, k);
  cur.power += (target.power - cur.power) * k;
  lampLight.color.copy(cur.color);
  lampLight.intensity = 0.2 + cur.power * 14;
  if (cur.power < 0.01) lampLight.intensity = 0;
  bulbMat.emissive.copy(cur.color);
  bulbMat.emissiveIntensity = 0.05 + cur.power * 3;
  shadeMat.emissive.copy(cur.color);
  shadeMat.emissiveIntensity = cur.power * 0.35;
  hemi.intensity = 1.8 - cur.power * 1.2;
  moon.intensity = 1.5 - cur.power * 1.1;
  return Math.abs(target.power - cur.power) > 0.002 ||
    Math.abs(cur.color.r - target.color.r) + Math.abs(cur.color.g - target.color.g) + Math.abs(cur.color.b - target.color.b) > 0.003;
}

/* orbit (drag) */
const orbit = { theta: 0.98, phi: 0.98, r: 16, tx: -0.2, ty: 0.2, tz: 2.1 };
function placeCamera() {
  const { theta, phi, r } = orbit;
  camera.position.set(orbit.tx + r * Math.sin(phi) * Math.sin(theta), orbit.ty + r * Math.cos(phi), orbit.tz + r * Math.sin(phi) * Math.cos(theta));
  camera.lookAt(orbit.tx, orbit.ty, orbit.tz);
}
let drag = null;
canvas.addEventListener("pointerdown", (e) => { drag = { x: e.clientX, y: e.clientY }; canvas.setPointerCapture(e.pointerId); });
canvas.addEventListener("pointermove", (e) => {
  if (!drag) return;
  orbit.theta = Math.max(0.05, Math.min(1.55, orbit.theta - (e.clientX - drag.x) * 0.006));
  orbit.phi = Math.max(0.55, Math.min(1.35, orbit.phi - (e.clientY - drag.y) * 0.004));
  drag = { x: e.clientX, y: e.clientY }; wake();
});
canvas.addEventListener("pointerup", () => (drag = null));
canvas.addEventListener("wheel", (e) => { e.preventDefault(); orbit.r = Math.max(8, Math.min(22, orbit.r + e.deltaY * 0.004)); wake(); }, { passive: false });

function resize() {
  const r = canvas.parentElement.getBoundingClientRect();
  renderer.setSize(r.width, r.height, false);
  camera.aspect = r.width / Math.max(1, r.height);
  // narrow frames pull back so the whole room stays in shot
  orbit.r = camera.aspect < 1.1 ? 21 : 16;
  camera.updateProjectionMatrix(); wake();
}
new ResizeObserver(resize).observe(canvas.parentElement);

/* labels sit centred above their object, clamped to the frame, and pushed apart when they collide */
function placeTags() {
  const rect = canvas.getBoundingClientRect();
  canvas.parentElement.classList.toggle("small", rect.width < 500);
  const boxes = tags.map((el) => {
    const v = anchors[el.dataset.anchor]().project(camera);
    const w = el.offsetWidth, h = el.offsetHeight;
    let x = ((v.x + 1) / 2) * rect.width - w / 2;
    x = Math.max(8, Math.min(rect.width - w - 8, x));
    return { el, x, y: ((1 - v.y) / 2) * rect.height - h - 6, w, h };
  }).sort((a, b) => b.y - a.y);           // lowest first; higher labels yield upward
  for (let i = 0; i < boxes.length; i++) {
    for (let j = 0; j < i; j++) {
      const a = boxes[j], b = boxes[i];
      const overlapX = a.x < b.x + b.w && b.x < a.x + a.w;
      if (overlapX && b.y + b.h + 2 > a.y && b.y < a.y + a.h) b.y = a.y - b.h - 2;
    }
  }
  boxes.forEach((b) => (b.el.style.transform = `translate(${Math.round(b.x)}px, ${Math.round(b.y)}px)`));
}

let awake = false, last = performance.now();
function wake() { if (!awake) { awake = true; last = performance.now(); requestAnimationFrame(frame); } }
function frame(now) {
  const dt = Math.max(0, Math.min(64, now - last)); last = now;
  let busy = stepLight(dt);
  for (let i = packets.length - 1; i >= 0; i--) {
    const p = packets[i], t = (now - p.t0) / p.dur;
    p.trail.forEach((s, j) => { const u = Math.max(0, Math.min(1, t - j * 0.05)); s.position.copy(p.curve.getPoint(1 - Math.pow(1 - u, 3))); });
    if (t > 1.2) { p.trail.forEach((s) => { scene.remove(s); s.material.dispose(); }); packets.splice(i, 1); }
    busy = true;
  }
  placeCamera();
  renderer.render(scene, camera);
  placeTags();
  if (busy || drag) requestAnimationFrame(frame); else awake = false;
}

/* ---------------------------------------------------------------- ui binding */
const power = $("#power"), dim = $("#dim"), temp = $("#temp"), custom = $("#custom");
const swatches = [...document.querySelectorAll(".sw[data-rgb]")];
const controls = [power, dim, temp, custom, ...swatches];

function paintAccent(p) {
  const on = p && p.state;
  const rgb = on ? pilotRgb(p) : [58, 63, 71];
  document.documentElement.style.setProperty("--live", hex(rgb));
  document.documentElement.style.setProperty("--live-text", hex(on ? readable(rgb) : [138, 132, 120]));
  document.body.classList.toggle("is-on", !!on);
  $("meta[name=theme-color]").content = "#08090b";
}
function render(p, { fromUser = false } = {}) {
  pilot = p;
  paintAccent(p);
  applyLight(p);
  $("#chip-text").textContent = `eternal · ${describe(p)}`;
  if (!p) return;
  controls.forEach((c) => (c.disabled = false));
  power.checked = !!p.state;
  if (!fromUser || document.activeElement !== dim) dim.value = p.dimming ?? dim.value;
  if (p.temp && (!fromUser || document.activeElement !== temp)) temp.value = p.temp;
  syncReadouts();
  const rgbActive = p.r !== undefined && (p.r + p.g + p.b) > 0 ? `${p.r},${p.g},${p.b}` : null;
  swatches.forEach((s) => s.setAttribute("aria-pressed", String(s.dataset.rgb === rgbActive)));
}
function syncReadouts() {
  $("#dim-out").textContent = `${dim.value}%`;
  dim.style.setProperty("--fill", `${((dim.value - 10) / 90) * 100}%`);
  const usingTemp = pilot && pilot.temp;
  $("#temp-out").textContent = usingTemp ? `${temp.value}K` : `${temp.value}K`;
  $("#temp-out").classList.toggle("dim", !usingTemp);
}
function deviceMeta(d) {
  $("#eternal-ip").textContent = d.ip ? "." + d.ip.split(".").pop() : "—";
  $("#eternal-rssi").textContent = d.pilot?.rssi ? `${d.pilot.rssi} dBm` : "—";
  $("#dev-eternal").classList.toggle("unreachable", d.online === false);
  if (d.latency_ms !== undefined) $("#st-lat").textContent = `${d.latency_ms} ms`;
  lastReplyAt = Date.now();
}

const octet = (ip) => (ip ? "." + ip.split(".").pop() : "—");
const ipOf = (id) => devices.find((x) => x.id === id)?.ip ?? "—";
let devices = [];
function hostMeta(data) {
  devices = data.devices;
  $("#tag-host").textContent = octet(data.host?.ip);
  $("#st-lan").textContent = `lan ${data.host?.subnet ?? "—"}`;
  $("#tag-eternal").textContent = octet(ipOf("eternal"));
  $("#tag-garage").textContent = octet(ipOf("garage"));
  $("#garage-ip").textContent = octet(ipOf("garage"));
}
let garage = null;
function garageMeta(g) {
  garage = g || null;
  const on = !!(g && g.online);
  $("#garage-dot").classList.toggle("on", on);
  $("#dev-garage").classList.toggle("unreachable", g ? g.online === false : false);
  $("#garage-rssi").textContent = on && g.rssi ? `${g.rssi} dBm` : "—";
  openerLed.material.color.set(on ? 0x9cc59a : 0x3a3f47);
  wake();
}

/* ---------------------------------------------------------------- api */
async function refresh() {
  if (inflight) return;
  try {
    const res = await fetch("/api/devices", { cache: "no-store" });
    const data = await res.json();
    hostMeta(data);
    garageMeta(data.devices.find((x) => x.id === "garage"));
    const d = data.devices.find((x) => x.id === DEVICE);
    if (!d || d.online === false) throw new Error(d?.error || "bulb did not answer");
    if (inflight) return;
    lastRaw = d.raw; deviceMeta(d); render(d.pilot);
    setStatus(null);
  } catch (e) {
    setStatus(e.message);
  }
}
function setStatus(err) {
  const el = $("#st-reply");
  el.classList.toggle("err", !!err);
  el.textContent = err ? `error · ${err}` : `last reply ${ago(lastReplyAt)}`;
  if (err) { $("#chip-text").textContent = "eternal · unreachable"; $("#dev-eternal").classList.add("unreachable"); }
}
const ago = (t) => (!t ? "—" : `${Math.max(0, Math.round((Date.now() - t) / 1000))}s ago`);

async function setPilot(params, { quiet = false } = {}) {
  const before = pilot;
  const optimistic = { ...pilot, ...params };
  if ("r" in params) { delete optimistic.temp; delete optimistic.sceneId; }
  if ("temp" in params) { delete optimistic.r; delete optimistic.g; delete optimistic.b; delete optimistic.sceneId; }
  if ("sceneId" in params) { delete optimistic.r; delete optimistic.g; delete optimistic.b; delete optimistic.temp; }
  if (!("state" in params)) optimistic.state = true;   // any light change also turns it on
  render(optimistic, { fromUser: true });
  sendPacket("out", new THREE.Color(...pilotRgb(optimistic).map((v) => v / 255)));
  inflight++; power.parentElement.classList.toggle("busy", "state" in params);
  const t0 = performance.now();
  try {
    const res = await fetch(`/api/devices/${DEVICE}/pilot`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(params) });
    const data = await res.json();
    const ms = Math.round(performance.now() - t0);
    if (!res.ok) throw Object.assign(new Error(data.error || res.statusText), { raw: data.raw });
    sendPacket("in", 0x9cc59a);
    lastRaw = data.raw;
    if (!quiet) log([["ok", `→ setPilot ${JSON.stringify(params)}  ok ${ms}ms`]]);
    if (data.device?.pilot) { deviceMeta(data.device); render(data.device.pilot); }
    setStatus(null);
  } catch (e) {
    render(before);
    log([["err", `→ setPilot ${JSON.stringify(params)}  failed: ${e.message}`]]);
    if (e.raw) lastRaw = e.raw;
  } finally {
    inflight--; power.parentElement.classList.remove("busy");
  }
}
function throttle(fn, ms) {
  let t = 0, timer = null, lastArgs;
  return (...a) => {
    lastArgs = a; const now = Date.now();
    if (now - t >= ms) { t = now; fn(...a); }
    else { clearTimeout(timer); timer = setTimeout(() => { t = Date.now(); fn(...lastArgs); }, ms - (now - t)); }
  };
}

power.addEventListener("change", () => setPilot({ state: power.checked }));
const sendDim = throttle((v) => setPilot({ dimming: v }, { quiet: true }), 220);
dim.addEventListener("input", () => {
  syncReadouts();
  applyLight({ ...pilot, state: true, dimming: +dim.value });   // scene follows the finger
  sendDim(+dim.value);
});
dim.addEventListener("change", () => log([["ok", `→ setPilot {"dimming":${dim.value}}`]]));
const sendTemp = throttle((v) => setPilot({ temp: v }, { quiet: true }), 220);
temp.addEventListener("input", () => {
  syncReadouts();
  const p = { ...pilot, state: true, temp: +temp.value }; delete p.r; delete p.sceneId;
  applyLight(p); paintAccent(p);
  sendTemp(+temp.value);
});
temp.addEventListener("change", () => log([["ok", `→ setPilot {"temp":${temp.value}}`]]));
swatches.forEach((s) => s.addEventListener("click", () => {
  const [r, g, b] = s.dataset.rgb.split(",").map(Number);
  setPilot({ r, g, b });
}));
const sendCustom = throttle((r, g, b) => setPilot({ r, g, b }, { quiet: true }), 250);
custom.addEventListener("input", () => {
  const n = parseInt(custom.value.slice(1), 16);
  sendCustom((n >> 16) & 255, (n >> 8) & 255, n & 255);
});

/* ---------------------------------------------------------------- terminal */
const out = $("#out"), cmd = $("#cmd");
const history = []; let hIdx = 0;
function log(lines) {
  for (const [cls, text] of lines) {
    const div = document.createElement("div");
    if (cls === "cmd") { div.innerHTML = `<span class="p">$</span> <span class="c"></span>`; div.lastChild.textContent = text; }
    else { div.className = cls; div.textContent = text; }
    out.appendChild(div);
  }
  while (out.children.length > 200) out.firstChild.remove();
  out.scrollTop = out.scrollHeight;
}
const HELP = [
  "eternal                 show state",
  "eternal on | off | toggle",
  "eternal dim <10-100>",
  "eternal temp <2200-6500>",
  "eternal color <name|#hex>  e.g. red, violet, #ff8800",
  "eternal rgb <r> <g> <b>",
  "eternal scene <1-32|name>  e.g. relax, candlelight",
  "garage                  opener status (read-only)",
  "ls                      list devices",
  "raw                     last raw protocol reply",
  "clear",
  "(you can drop 'eternal': just type `off` or `dim 40`)",
];
function parseColor(s) {
  if (/^#?[0-9a-f]{6}$/i.test(s)) { const n = parseInt(s.replace("#", ""), 16); return { r: n >> 16 & 255, g: n >> 8 & 255, b: n & 255 }; }
  const v = NAMED[s]; if (v === undefined) return null;
  return Array.isArray(v) ? { r: v[0], g: v[1], b: v[2] } : { temp: v };
}
function run(line) {
  const words = line.trim().toLowerCase().split(/\s+/).filter(Boolean);
  if (!words.length) return;
  log([["cmd", line.trim()]]);
  if (words[0] === "eternal") words.shift();
  const [verb, ...args] = words;
  const n = (i) => Number(args[i]);
  switch (verb) {
    case undefined: case "status": return log([["raw", `eternal  ${describe(pilot)}  rssi ${pilot?.rssi ?? "—"} dBm`]]);
    case "help": case "?": return log(HELP.map((h) => ["raw", h]));
    case "clear": out.replaceChildren(); return;
    case "ls": case "devices": return log([
      ["raw", `eternal      wiz   ${ipOf("eternal").padEnd(16)} ${describe(pilot)}`],
      ["raw", `garage       myq   ${ipOf("garage").padEnd(16)} ${garage?.online ? `online · ${garage.rssi} dBm · door n/a` : "unreachable"}`],
      ["raw", "netgear-ext  —     unknown          no adapter yet"]]);
    case "raw": return log([["raw", lastRaw ? JSON.stringify(lastRaw, null, 1) : "nothing yet"]]);
    case "on": return setPilot({ state: true });
    case "off": return setPilot({ state: false });
    case "toggle": return setPilot({ state: !(pilot && pilot.state) });
    case "dim": case "brightness": return n(0) >= 10 && n(0) <= 100 ? setPilot({ dimming: Math.round(n(0)) }) : log([["err", "dim takes 10-100"]]);
    case "temp": case "white": return n(0) >= 2200 && n(0) <= 6500 ? setPilot({ temp: Math.round(n(0)) }) : log([["err", "temp takes 2200-6500 (kelvin)"]]);
    case "rgb": return args.length === 3 && args.every((a) => +a >= 0 && +a <= 255) ? setPilot({ r: n(0), g: n(1), b: n(2) }) : log([["err", "rgb takes three values 0-255"]]);
    case "color": case "colour": { const c = parseColor(args[0] || ""); return c ? setPilot(c) : log([["err", `unknown colour '${args[0] ?? ""}'. Try red, amber, violet, blue, green, warm, cool or #rrggbb`]]); }
    case "scene": {
      const id = +args[0] || Number(Object.keys(SCENES).find((k) => SCENES[k][0] === args.join(" ")));
      return SCENES[id] ? setPilot({ sceneId: id }) : log([["err", "unknown scene. Try relax, candlelight, ocean, or 1-32"]]);
    }
    case "garage": {
      if (args[0] === "open" || args[0] === "close") return log([["err", "can't: this opener (B4310, Security+ 3.0) has no local control, and myQ blocks third-party cloud access"]]);
      if (!garage) return log([["err", "no reply from the garage opener yet"]]);
      if (!garage.online) return log([["err", `garage opener unreachable: ${garage.error}`]]);
      return log([
        ["raw", `garage   ${garage.model} · myq · ${ipOf("garage")} · ${garage.rssi} dBm · ch ${garage.channel}`],
        ["raw", `         powered ${garage.powered} · cloud ${garage.internet ? "connected" : "offline"} ${garage.connected}`],
        ["raw", "         door state: not exposed locally (Security+ 3.0)"]]);
    }
    case "netgear-ext": case "extender": return log([["err", "no adapter yet: the extender's local API is still unexplored"]]);
    default: return log([["err", `unknown command '${verb}'. Type help`]]);
  }
}
$("#cmd-form").addEventListener("submit", (e) => {
  e.preventDefault();
  const v = cmd.value; if (!v.trim()) return;
  history.push(v); hIdx = history.length; cmd.value = ""; run(v);
});
cmd.addEventListener("keydown", (e) => {
  if (e.key === "ArrowUp" && hIdx > 0) { cmd.value = history[--hIdx]; e.preventDefault(); }
  if (e.key === "ArrowDown") { hIdx = Math.min(history.length, hIdx + 1); cmd.value = history[hIdx] ?? ""; e.preventDefault(); }
});
document.addEventListener("keydown", (e) => {
  if (e.target.matches("input, textarea") || e.metaKey || e.ctrlKey || e.altKey) return;
  const map = { 1: "#room", 2: "#devices", 3: "#discover", 4: "#log" };
  if (map[e.key]) { document.querySelector(map[e.key]).scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth", block: "start" }); if (e.key === "4") cmd.focus(); }
  if (e.key === "/") { e.preventDefault(); cmd.focus(); }
});

/* ---------------------------------------------------------------- boot */
log([["raw", "nexus-lab console · type help"]]);
resize(); wake();
refresh().then(() => { if (lastRaw) log([["cmd", "eternal"], ["raw", JSON.stringify(lastRaw.result ?? lastRaw).replace(/,"/g, ', "')]]); });
setInterval(() => { if (!document.hidden) refresh(); }, 4000);
setInterval(() => { if (lastReplyAt && !$("#st-reply").classList.contains("err")) setStatus(null); }, 1000);
document.addEventListener("visibilitychange", () => { if (!document.hidden) refresh(); });
