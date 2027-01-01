// Format „Pop-up-Buch“: Frankfurt aus Papier. Jede Seite klappt ein Event auf: Foto-Karte, Titel in 3D-Buchstaben und davor die echte Location
// (amtliches Gebäudemodell) auf der gedruckten Karte ihrer Umgebung. Beim Umblättern falten sich alle Teile zwischen die Seiten, wie im echten Buch.
import { THREE, Studio, CFG, c01, mix, sm, ss, spring, rng, lin, loadImg, tex, canvas } from './studio.js';
const RED = '#E1251B', INK = '#1C1C1E', CREAM = '#F6EFE0', T = CFG.T, EV = CFG.events, n = EV.length + 1, [PW, L] = CFG.page, PSI = 1.69, up = s => s.toUpperCase();
const st = new Studio({ exposure: 1.62, shutter: .42, bloom: .06, bloomTh: 1.1, vignette: .30, keyR: 3.2, bg: 0xb5170f, grain: .016 });
const S = st.scene, paper = (o = {}) => new THREE.MeshStandardMaterial({ roughness: .93, metalness: 0, side: THREE.DoubleSide, flatShading: true, ...o });
let DATA; const spreads = [];

// ---------- Falten: alles steht in Ruhelage (x, Höhe, Tiefe) und wird in den Winkel zwischen zwei Seiten gedrückt ----------
class Pop {          // ein Netz, das mitfaltet
  constructor(pos, mat, uv, idx) { const g = this.geo = new THREE.BufferGeometry(); this.b = Float32Array.from(pos); this.p = new Float32Array(this.b.length); g.setAttribute('position', new THREE.BufferAttribute(this.p, 3)); if (uv) g.setAttribute('uv', new THREE.BufferAttribute(Float32Array.from(uv), 2)); if (idx) g.setIndex(idx); g.setAttribute('normal', new THREE.BufferAttribute(new Float32Array(this.b.length).fill(.577), 3)); this.m = new THREE.Mesh(g, mat); this.m.frustumCulled = false; this.m.castShadow = this.m.receiveShadow = true; S.add(this.m); }
  set(lo, hi, wob) { const { b, p } = this; for (let i = 0; i < b.length; i += 3) { const y = b[i + 1], z = b[i + 2] + y * wob, r = Math.hypot(y, z), a = c01(Math.atan2(y, z) / PSI), l = lo(r), q = l + (hi(r) - l) * a; p[i] = b[i]; p[i + 1] = r * Math.sin(q); p[i + 2] = r * Math.cos(q); } this.geo.attributes.position.needsUpdate = true; }
}
class Page {         // biegsame Seite
  constructor(map, wall, off) { this.off = off; const g = this.geo = new THREE.PlaneGeometry(PW, L, 1, 30), u = g.attributes.uv; this.r = []; for (let i = 0; i < u.count; i++) { const v = u.getY(i); this.r.push(wall ? v * L : (1 - v) * L); } this.m = new THREE.Mesh(g, paper({ map, flatShading: false, side: THREE.DoubleSide })); this.m.frustumCulled = false; this.m.castShadow = this.m.receiveShadow = true; S.add(this.m); }
  set(f) { const p = this.geo.attributes.position; for (let i = 0; i < p.count; i++) { const r = this.r[i], a = f(r); p.setY(i, r * Math.sin(a) + Math.cos(a) * this.off); p.setZ(i, r * Math.cos(a) - Math.sin(a) * this.off); } p.needsUpdate = true; this.geo.computeVertexNormals(); }
}

// ---------- Bausteine ----------
function letters(text, cap, depth) {           // 3D-Buchstaben, Ursprung links unten; liefert Dreiecke und Breite
  const F = DATA.font, k = cap / F.cap, pos = []; let x = 0;
  for (const ch of text) { const g = F.g[ch]; if (!g) { x += F.upm * .3; continue; } const sp = new THREE.ShapePath();
    for (const [op, a] of g.c) { if (op === 'moveTo') sp.moveTo(...a[0]); else if (op === 'lineTo') sp.lineTo(...a[0]); else if (op === 'qCurveTo') { let c = a; for (let i = 0; i < c.length - 1; i++) { const p = c[i], q = i === c.length - 2 ? c[i + 1] : [(c[i][0] + c[i + 1][0]) / 2, (c[i][1] + c[i + 1][1]) / 2]; sp.quadraticCurveTo(...p, ...q); } } else if (op === 'curveTo') sp.bezierCurveTo(...a[0], ...a[1], ...a[2]); }
    if (g.c.length) { let sh = sp.toShapes(false); const geo = new THREE.ExtrudeGeometry(sh, { depth: depth / k, bevelEnabled: false, curveSegments: 6 }).toNonIndexed(), p = geo.attributes.position.array; for (let i = 0; i < p.length; i += 3) pos.push((p[i] + x) * k, p[i + 1] * k, p[i + 2] * k); }
    x += g.w; }
  return [pos, x * k];
}
function lines(text, w, h) {                     // ein- oder zweizeilig, was größer wird
  const width = s => [...s].reduce((a, c) => a + (DATA.font.g[c]?.w ?? 300), 0) / DATA.font.cap, W = text.split(' '), opts = [[text]]; for (let i = 1; i < W.length; i++) opts.push([W.slice(0, i).join(' '), W.slice(i).join(' ')]);
  return opts.map(o => ({ o, cap: Math.min(w / Math.max(...o.map(width)), h / (o.length * 1.22 - .22)) })).sort((a, b) => b.cap - a.cap)[0];
}
const move = (p, f) => { const o = new Array(p.length); for (let i = 0; i < p.length; i += 3) [o[i], o[i + 1], o[i + 2]] = f(p[i], p[i + 1], p[i + 2]); return o; };
const quadUV = [0, 0, 1, 0, 1, 1, 0, 0, 1, 1, 0, 1];
function card(w, h, map, at, rot = 0, mat) {     // stehende Papierkarte mit Dicke, at(x, y) → Punkt im Raum
  const c = Math.cos(rot), s = Math.sin(rot), q = (x, y) => at(x * c - y * s, x * s + y * c), N = 6, pos = [], uv = [];
  for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) for (const [a, b] of [[0, 0], [1, 0], [1, 1], [0, 0], [1, 1], [0, 1]]) { const u = (i + a) / N, v = (j + b) / N; pos.push(...q((u - .5) * w, (v - .5) * h)); uv.push(u, v); }
  return new Pop(pos, mat || paper({ map, flatShading: false }), uv);
}
function slab(w, h, d, at, color) {             // Papierstreifen als Quader hinter Karten (Steg zur Seite)
  const b = new THREE.BoxGeometry(w, h, d).toNonIndexed().attributes.position.array; return new Pop(move(b, at), paper({ color }));
}
const wallPt = (x, y, off) => [x, y * Math.sin(PSI) + off * Math.cos(PSI) * -1, y * Math.cos(PSI) + off * Math.sin(PSI)];   // Punkt vor der Rückwand

function wallArt(i) {                            // bedruckte Rückseite
  const [c, g] = canvas(1200, 1380), R = rng(i + 5), tint = ['#F3D9A6', '#F2C9B8', '#CFDDE6', '#D9CDE6'][i % 4]; g.fillStyle = CREAM; g.fillRect(0, 0, 1200, 1380); g.fillStyle = tint; g.beginPath(); g.roundRect(44, 44, 1112, 1292, 30); g.fill();
  g.save(); g.clip(); g.globalAlpha = .33; g.fillStyle = '#fff'; for (let k = 0; k < 24; k++) { g.beginPath(); g.moveTo(600, 980); const a = k / 24 * 6.2832; g.lineTo(600 + Math.cos(a) * 1600, 980 + Math.sin(a) * 1600); g.lineTo(600 + Math.cos(a + .131) * 1600, 980 + Math.sin(a + .131) * 1600); g.fill(); } g.restore();
  if (i) { g.fillStyle = INK; g.font = '48px AB'; g.textAlign = 'left'; g.textBaseline = 'middle'; g.fillText(up(CFG.wort) + ' IN FRANKFURT', 92, 108); g.textAlign = 'right'; g.font = '700 42px SG'; g.fillText(CFG.tagKurz, 1108, 110); }
  return tex(c);
}
function label(text, fg, bg, size = 78, pad = 46) { const [c0, g0] = canvas(8, 8); g0.font = size + 'px AB'; const w = Math.ceil(g0.measureText(text).width + pad * 2), h = Math.round(size * 1.62), [c, g] = canvas(w, h); g.fillStyle = bg; g.fillRect(0, 0, w, h); g.fillStyle = fg; g.font = size + 'px AB'; g.textAlign = 'center'; g.textBaseline = 'alphabetic'; g.fillText(text, w / 2, h / 2 + size * .36); return [tex(c), w / h]; }

function town(pg, i) {
  const f = (x, y, z) => [x, z, L / 2 - y]; const P = [];
  P.push(new Pop(move(pg.near, f), paper({ color: i ? 0xfffaf0 : 0xfdf6e8 }))); if (pg.star.length) P.push(new Pop(move(pg.star, f), paper({ color: 0xf0301f }))); return P;
}
function cloud(x, y, off, s, col = 0xffffff) { const sh = new THREE.Shape(); sh.moveTo(-1.1, 0); sh.absarc(-.7, .28, .42, Math.PI * 1.25, Math.PI * .5, true); sh.absarc(-.05, .55, .58, Math.PI * .9, Math.PI * .15, true); sh.absarc(.68, .3, .4, Math.PI * .55, -Math.PI * .4, true); sh.lineTo(-1.1, 0); const p = new THREE.ExtrudeGeometry(sh, { depth: .07, bevelEnabled: false, curveSegments: 10 }).toNonIndexed().attributes.position.array; return new Pop(move(p, (a, b, c) => wallPt(x + a * s, y + b * s, off + c)), paper({ color: col })); }

async function build() {
  await Promise.all(['48px AB', '700 42px SG'].map(f => document.fonts.load(f))); DATA = await (await fetch('buch.json')).json();
  const ims = await Promise.all(EV.map(e => loadImg(e.photo))), maps = await Promise.all(DATA.pages.map((_, i) => loadImg(`karte${i}.jpg`)));
  st.env([[0, 30, 10, 40, 30, '#fff4e4', 2.2], [-30, 10, 20, 20, 30, '#ffe6c8', 1.4], [30, 8, 18, 20, 30, '#dfe9ff', 1.2]], 0x6a5a50, .42);
  st.lights({ key: [-13, 24, 21], target: [0, 3, 2], color: 0xfff0d8, power: 2.5, size: 15, map: 2048, dome: 1.15, domeColor: 0xe8efff, domeUp: [0, .8, .6], far: 80, bias: -.0012 });
  // Tisch und Buchdeckel
  const table = new THREE.Mesh(new THREE.PlaneGeometry(400, 400), new THREE.MeshStandardMaterial({ color: 0xa8160e, roughness: .8 })); table.rotation.x = -Math.PI / 2; table.position.y = -.62; table.receiveShadow = true; S.add(table);
  const cover = new THREE.MeshStandardMaterial({ color: 0x8e120c, roughness: .55 }), edge = new THREE.MeshStandardMaterial({ color: 0xe9dcc2, roughness: .9 });
  const bx = (w, h, d, m, f) => { const q = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), m); f(q); q.castShadow = q.receiveShadow = true; S.add(q); return q; };
  bx(PW + .5, .2, L + .3, cover, q => q.position.set(0, -.5, L / 2)); bx(PW, .36, L, edge, q => q.position.set(0, -.20, L / 2 + .02));
  const wg = new THREE.Group(); wg.rotation.x = -(Math.PI / 2 - (Math.PI - PSI)) * 1 * -1; S.add(wg);
  for (const [w, h, d, m, z] of [[PW + .5, L + .3, .2, cover, -.46], [PW, L, .32, edge, -.19]]) { const q = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), m); q.position.set(0, h / 2, z); q.castShadow = q.receiveShadow = true; wg.add(q); }
  wg.rotation.x = -(PSI - Math.PI / 2);
  for (let i = 0; i < n; i++) {
    const s = { pops: town(DATA.pages[i], i) }, e = EV[i - 1]; const [mc, mg] = canvas(1400, Math.round(1400 * L / PW)); mg.drawImage(maps[i], 0, 0, mc.width, mc.height); mg.strokeStyle = CREAM; mg.lineWidth = 56; mg.strokeRect(0, 0, mc.width, mc.height);
    s.floor = [tex(mc), wallArt(i)];
    const title = (text, w, h, x0, place, color, d, center) => { const q = lines(text, w, h); q.o.forEach((l, k) => { const [p, lw] = letters(l, q.cap, d); const ox = center ? -lw / 2 : x0, oy = (q.o.length - 1 - k) * q.cap * 1.22; s.pops.push(new Pop(move(p, (x, y, z) => place(x + ox, y + oy, z)), paper({ color }))); }); return q; };
    if (!i) {
      const h = title(up(CFG.wort), 8.8, 2.3, 0, (x, y, z) => wallPt(x, y + 7.5, .55 + z), RED, .42, true); title(up(CFG.zeile), 8.6, .9, 0, (x, y, z) => wallPt(x, y + 6.15, .42 + z), INK, .26, true);
      const [lt, la] = label(CFG.tag, '#fff', INK, 70); s.pops.push(card(.72 * la, .72, lt, (x, y) => wallPt(x, y + 10.55, .35), -.03));
      s.pops.push(cloud(-3.5, 9.9, .8, .95), cloud(3.6, 5.1, 1.1, .85), cloud(-3.9, 5.3, .9, .6));
    } else {
      // Foto-Karte
      const im = ims[i - 1], A = im.width / im.height, w = Math.min(8.9, 5.9 * A), h = w / A, rot = [.0, -.022, .026, -.02][i % 4], cx = A > 1.35 ? 0 : -1.25, cy = 7.05 - (A > 1.35 ? .15 : 0), b = .17; const [pc, g] = canvas(1400, Math.round(1400 * (h + 2 * b) / (w + 2 * b))); g.fillStyle = '#fffdf8'; g.fillRect(0, 0, pc.width, pc.height); const px = 1400 / (w + 2 * b); g.drawImage(im, b * px, b * px, w * px, h * px);
      if (!/Veranstalter/.test(e.credit)) { g.font = '500 24px SG'; const cw = g.measureText(e.credit).width; g.fillStyle = 'rgba(0,0,0,.45)'; g.fillRect(pc.width - b * px - cw - 26, pc.height - b * px - 42, cw + 26, 42); g.fillStyle = '#fff'; g.textAlign = 'right'; g.textBaseline = 'middle'; g.fillText(e.credit, pc.width - b * px - 13, pc.height - b * px - 20); }
      s.pops.push(card(w + 2 * b, h + 2 * b, tex(pc), (x, y) => wallPt(cx + x, cy + y, .75), rot), slab(w * .4, h * .4, .6, (x, y, z) => wallPt(cx + x, cy + y, .32 + z), 0xfffdf8));
      // Uhrzeit und Preis als Anhänger
      const [tt, ta] = label(e.time, '#fff', RED, 120, 44), [pt, pa] = label(e.price, INK, '#F4E04D', 64, 40), tx = A > 1.35 ? 2.75 : 2.95, ty = A > 1.35 ? 4.35 : 8.35;
      s.pops.push(card(1.45 * ta, 1.45, tt, (x, y) => wallPt(tx + x, ty + y, 1.25), .05), card(.84 * pa, .84, pt, (x, y) => wallPt(tx + .1 + x, ty - 1.22 + y, 1.45), -.04));
      // Titel vorn auf der Seite, leicht zurückgelehnt
      title(up(e.title), 9.3, 1.25, 0, (x, y, z) => [x, y * .97 + z * .2 + .02, 9.0 - y * .30 + z], RED, .34, true);
      // Fähnchen an der Location
      const top = DATA.pages[i].h + .95, [vt, va] = label(up(e.venue), '#fff', INK, 74, 40); s.pops.push(card(.78 * va, .78, vt, (x, y) => [x, top + y, L / 2 - .75], 0), slab(.07, 1.2, .07, (x, y, z) => [x, top - .85 + y, L / 2 - .85 + z], INK));
    }
    spreads.push(s);
  }
  // feste Seiten: je Aufschlag Boden + Wand, dazu die umblätternde Seite (vorn = alter Boden, hinten = neue Wand)
  for (let i = 0; i < n; i++) { const s = spreads[i]; s.F = new Page(s.floor[0], false, .012); s.B = new Page(s.floor[1], true, .012); s.TF = new Page(s.floor[0], false, .03); s.TB = new Page(s.floor[1], true, -.005); }
}

// ---------- Ablauf ----------
const FLIP = .46, flipAt = j => T[j] - .19;            // Umblättern: liegt auf dem Takt auf
function pose(t) {                                        // [Nummer des Aufschlags, Blätter-Fortschritt 0..1 zum nächsten, Zeit seit dem Aufklappen]
  for (let j = T.length - 1; j >= 0; j--) { const u = (t - flipAt(j)) / FLIP; if (u >= 1) return [j % n, 0, (t - flipAt(j) - FLIP)]; if (u >= 0) return [(j - 1 + n) % n, u, 0]; } return [n - 1, 0, 1];
}
st.update = t => {
  const [i, u, age] = pose(t), nx = (i + 1) % n, e = u < .5 ? 3.2 * u * u * (1 + .5 * u) * .625 * 1 : 1 - Math.pow(1 - u, 2.2) * 1.15, k = c01(u > 0 ? (u < .5 ? 2 * u * u : 1 - 2 * (1 - u) * (1 - u)) : 0), th = k * PSI, curl = r => th - Math.sin(Math.PI * k) * .55 * Math.sin(r / L * 2.2) * (r / L);
  spreads.forEach((s, q) => { const turning = u > 0, cur = q === i, nxt = turning && q === nx; for (const p of s.pops) p.m.visible = cur || nxt;
    s.F.m.visible = turning ? nxt : cur; s.B.m.visible = cur; s.TF.m.visible = turning && cur; s.TB.m.visible = nxt;
    if (s.F.m.visible && !s.f0) { s.F.set(() => 0); s.B.set(() => PSI); s.f0 = 1; } if (s.B.m.visible && !s.f1) { s.F.set(() => 0); s.B.set(() => PSI); s.f1 = 1; }
    if (s.TF.m.visible) s.TF.set(curl); if (nxt) s.TB.set(curl);
    const wob = cur && !turning ? .085 * Math.exp(-age * 7.5) * Math.sin(age * 27 + .4) : 0, key = cur ? (turning ? 'a' + u : 'w' + wob.toFixed(5)) : 'n' + u; if ((cur || nxt) && s.key !== key) { s.key = key; for (const p of s.pops) cur ? p.set(turning ? r => curl(r) + .02 : () => 0, () => PSI, wob) : p.set(() => 0, r => Math.max(0, curl(r) - .01), .10 * Math.sin(Math.PI * k)); } });
  let a = 0; const A = [-.10, .12, -.12, .11, -.10]; A.forEach((v, j) => { const q = ss(c01((t - T[j] + .22) / .7)); a = j ? mix(a, v, q) : v; }); a += Math.sin(t / 5 * Math.PI * 2) * .02;
  const hold = (t - 2.5) * .0, d = 48.5 - 1.4 * Math.sin((t / 5) * Math.PI * 2 - 1.2), pit = .44 + .05 * Math.sin(t / 5 * Math.PI * 2);
  return { p: [Math.sin(a) * Math.cos(pit) * d, 2.7 + Math.sin(pit) * d, 2 + Math.cos(a) * Math.cos(pit) * d], t: [0, 2.7, 2], fov: 29, roll: a * .04, ap: .30, focus: d - 2 };
};
st.sppAt = (t, n_) => pose(t)[1] > 0 ? Math.round(n_ * 1.7) : n_;      // beim Umblättern mehr Aufnahmen: saubere Bewegungsunschärfe
window.seek = t => { st.render(t); st.r.getContext().finish(); };
window.ready = (async () => { await document.fonts.ready; await build(); window.seek(.5); return true; })();
