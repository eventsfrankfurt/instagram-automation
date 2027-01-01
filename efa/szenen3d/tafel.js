// Format „Anzeigetafel“: Fallblatt-Tafel im Hauptbahnhof. Foto-Wand, Uhrzeit, Titel und Ort klappen Blatt für Blatt auf das nächste Event um,
// die Bahnhofsuhr springt auf die Startzeit. Anfang = Ende, das Video läuft als Schleife.
import { THREE, Studio, CFG, W, H, c01, mix, sm, ss, spring, rng, lin, loadImg, tex, canvas, photo } from './studio.js';
const RED = '#E1251B', INK = '#141518', CREAM = '#F4F1EA', T = CFG.T, EV = CFG.events, END = CFG.end;
const st = new Studio({ exposure: 1.0, bloom: .22, bloomTh: .95, vignette: .42, keyR: 2.6, bg: 0x05070d });
const S = st.scene;

// ---------- Inhalte: Zeilen und Foto-Wand je Zustand (0 = Auftakt, 1 … n = Events) ----------
const COLS = 15, PC = 10, PR = 6, PS = 1.5, up = s => s.toUpperCase();
const TC = Math.min(18, Math.max(13, ...EV.map(e => e.title.length)));
const padR = (s, n) => up(s).slice(0, n).padEnd(n), padL = (s, n) => up(s).slice(0, n).padStart(n);
const info = e => padR(e.time, 5) + ' ' + padL(e.price.replace(' €', '€'), 9);
const TEXT = [[padR('', COLS), padR('in Frankfurt?', TC), padR(CFG.tagKurz, COLS)], ...EV.map(e => [info(e), padR(e.title, TC), padR(e.venue, COLS)])];
const CH = ' ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÜÉÈ0123456789:,.€&?!-–/+\'';
const MIXC = 'ABCDEFGHIKLMNOPRSTUVWXYZ0123456789';

function letters() {          // Buchstaben-Atlas: dunkle und rote Blätter
  const cw = 128, ch = 212, nx = 16, ny = Math.ceil(CH.length / nx) * 2, [c, g] = canvas(nx * cw, ny * ch), rows = ny / 2;
  for (let v = 0; v < 2; v++) for (let i = 0; i < CH.length; i++) {
    const x = (i % nx) * cw, y = (Math.floor(i / nx) + v * rows) * ch; g.fillStyle = v ? RED : '#1b1c20'; g.fillRect(x, y, cw, ch);
    g.fillStyle = v ? '#fff' : CREAM; g.textAlign = 'center'; g.textBaseline = 'alphabetic'; g.font = '156px AB'; const w = g.measureText(CH[i]).width, k = Math.min(1, 112 / w);
    g.save(); g.translate(x + cw / 2, y + 163); g.scale(k, 1.06); g.fillText(CH[i], 0, 0); g.restore();
  }
  const uv = (ch_, v) => { const i = Math.max(0, CH.indexOf(ch_)), x = i % nx, y = Math.floor(i / nx) + v * rows; return [x / nx, 1 - (y + 1) / ny, 1 / nx, 1 / ny]; };
  return [tex(c, 4), uv];
}
function wall(ims) {          // Foto-Wand-Atlas 2 × 2
  const w = 1500, h = 900, [c, g] = canvas(w * 2, h * Math.ceil((ims.length + 1) / 2));
  g.fillStyle = RED; g.fillRect(0, 0, w, h); g.fillStyle = '#fff'; g.textAlign = 'center'; g.textBaseline = 'alphabetic';
  const line = (s, y, max, size) => { g.font = size + 'px AB'; const k = max / g.measureText(s).width; g.font = size * Math.min(1, k) + 'px AB'; g.fillText(s, w / 2, y); };
  line('WAS GEHT', 420, 1300, 330); line(up(CFG.wort) + '?', 780, 1300, 390);
  ims.forEach((im, i) => photo(g, im, ((i + 1) % 2) * w, Math.floor((i + 1) / 2) * h, w, h));
  const ny = c.height / h, uv = (s, q) => { const x = (s % 2) * PC + q % PC, y = Math.floor(s / 2) * PR + Math.floor(q / PC); return [x / (2 * PC), 1 - (y + 1) / (ny * PR), 1 / (2 * PC), 1 / (ny * PR)]; };
  return [tex(c, 4), uv];
}

// ---------- Fallblatt: eine Hälfte als Körper mit runden Ecken; Scharnier bei y = 0 ----------
function half(w, h2, r = .09, th = .035) {
  const n = w > 1.3 ? .016 : .045 * w, o = [[-w / 2 + n, .012], [-w / 2 + n, h2 * .13], [-w / 2, h2 * .13]];
  for (let i = 0; i <= 4; i++) { const a = Math.PI - i / 4 * Math.PI / 2; o.push([-w / 2 + r + Math.cos(a) * r, h2 - r + Math.sin(a) * r]); }
  const R = o.map(([x, y]) => [-x, y]).reverse(), L = [...o, ...R], m = L.length, P = [], N = [], UV = [], I = [];
  for (const sd of [1, -1]) { const b = P.length; for (const [x, y] of L) { P.push([x, y, sd * th / 2]); N.push([0, 0, sd]); UV.push([x / w + .5, y / (2 * h2), sd]); } for (let i = 1; i < m - 1; i++) I.push(...(sd > 0 ? [b, b + i + 1, b + i] : [b, b + i, b + i + 1])); }
  for (let i = 0; i < m; i++) { const a = L[i], q = L[(i + 1) % m], d = Math.hypot(q[0] - a[0], q[1] - a[1]) || 1, nx = -(q[1] - a[1]) / d, ny = (q[0] - a[0]) / d, b = P.length; for (const [p, z] of [[a, 1], [q, 1], [q, -1], [a, -1]]) { P.push([p[0], p[1], z * th / 2]); N.push([nx, ny, 0]); UV.push([.02, .5, 0]); } I.push(b, b + 2, b + 1, b, b + 3, b + 2); }
  // Dreiecke so drehen, dass sie zur Normalen passen
  for (let i = 0; i < I.length; i += 3) { const [a, b, c] = [P[I[i]], P[I[i + 1]], P[I[i + 2]]], u = b.map((v, k) => v - a[k]), v = c.map((q, k) => q - a[k]), x = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]], n_ = N[I[i]]; if (x[0] * n_[0] + x[1] * n_[1] + x[2] * n_[2] < 0) [I[i + 1], I[i + 2]] = [I[i + 2], I[i + 1]]; }
  return { P, N, UV, I };
}
const D = .078;                       // Sekunden je Blatt
class Flaps {
  constructor(cells, map, uv, glow = 0) {     // cells: {x, y, w, h, seq: je Übergang [Start, [Inhalte …]]}
    this.cells = cells; this.uv = uv; const memo = {}; let v = 0, n = 0;
    for (const c of cells) { c.g = memo[c.w + '|' + c.h] ??= half(c.w, c.h / 2, c.w > 1.3 ? .05 : .09); v += c.g.P.length * 3; n += c.g.I.length * 3; }
    const g = this.geo = new THREE.BufferGeometry(); this.p = new Float32Array(v * 3); this.n = new Float32Array(v * 3); this.t = new Float32Array(v * 2); const ix = new Uint32Array(n); let o = 0, k = 0;
    for (const c of cells) for (let j = 0; j < 3; j++) { for (const i of c.g.I) ix[k++] = i + o; o += c.g.P.length; }
    g.setAttribute('position', new THREE.BufferAttribute(this.p, 3)); g.setAttribute('normal', new THREE.BufferAttribute(this.n, 3)); g.setAttribute('uv', new THREE.BufferAttribute(this.t, 2)); g.setIndex(new THREE.BufferAttribute(ix, 1));
    this.mesh = new THREE.Mesh(g, new THREE.MeshPhysicalMaterial({ map, roughness: .42, metalness: 0, clearcoat: .35, clearcoatRoughness: .3, emissive: 0xffffff, emissiveMap: map, emissiveIntensity: glow })); this.mesh.frustumCulled = false; this.mesh.castShadow = this.mesh.receiveShadow = true; S.add(this.mesh);
  }
  update(t) {
    let o = 0; const { p, n, t: uvs } = this;
    for (const c of this.cells) {
      let q = c.seq[0]; for (const s of c.seq) if (t >= s[0]) q = s;
      const u = (t - q[0]) / D, L = q[1], k = Math.floor(u), last = L.length - 1, done = k >= last, A = L[done ? last : Math.max(0, k)], B = L[done ? last : Math.max(0, k) + 1] ?? A, f = done ? 1 : c01(u - k);
      let phi = Math.PI * Math.pow(f, 1.7); if (done) { const z = (u - last) * D; phi = Math.PI - .34 * Math.exp(-z * 16) * Math.abs(Math.sin(z * 34)); }   // letztes Blatt federt nach
      for (const [ph, F, K, z] of [[0, B, B, -.05], [Math.PI, A, done ? B : A, -.05], [phi, A, B, 0]]) {
        const cs = Math.cos(ph), sn = Math.sin(ph), uf = this.uv(F[0], F[1]), ub = this.uv(K[0], K[1]), G = c.g;
        for (let i = 0; i < G.P.length; i++, o++) {
          const a = G.P[i], b = G.N[i], e = G.UV[i]; p[o * 3] = c.x + a[0]; p[o * 3 + 1] = c.y + a[1] * cs - a[2] * sn; p[o * 3 + 2] = z + a[1] * sn + a[2] * cs;
          n[o * 3] = b[0]; n[o * 3 + 1] = b[1] * cs - b[2] * sn; n[o * 3 + 2] = b[1] * sn + b[2] * cs;
          const r = e[2] < 0 ? ub : uf; uvs[o * 2] = r[0] + r[2] * e[0]; uvs[o * 2 + 1] = r[1] + r[3] * (e[2] < 0 ? .5 - e[1] : .5 + e[1]);
        }
      }
    }
    for (const k of ['position', 'normal', 'uv']) this.geo.attributes[k].needsUpdate = true;
  }
}

// ---------- Aufbau ----------
const PY = 4.95, ROWS = [{ y: -1.05, h: 1.72 }, { y: -3.12, h: 2.16 }, { y: -5.2, h: 1.72 }];     // Mitte der Foto-Wand, Textzeilen
const clicks = [];                    // für den Ton: Zeitpunkt jedes umschlagenden Blatts
function buildCells() {
  const ph = [], tx = [], R = rng(7), n = EV.length + 1;
  const order = j => j % n;
  for (let q = 0; q < PC * PR; q++) {
    const cx = q % PC, cy = Math.floor(q / PC), seq = [];
    T.forEach((t0, j) => { const a = order(j - 1 + n), b = order(j), wave = j % 2 ? cx / PC : 1 - cx / PC, s = t0 + wave * .17 + cy * .016 + R() * .05, L = [[a, q]], k = 2 + Math.floor(R() * 2); for (let i = 0; i < k; i++) L.push([Math.floor(R() * n), Math.floor(R() * PC * PR)]); L.push([b, q]); seq.push([s, L]); });
    ph.push({ x: (cx - (PC - 1) / 2) * PS, y: PY + ((PR - 1) / 2 - cy) * PS, w: PS - .045, h: PS - .045, seq });
  }
  ROWS.forEach((row, r) => { const N = r === 1 ? TC : COLS, p = 15 / N;
    for (let i = 0; i < N; i++) { const seq = [];
      T.forEach((t0, j) => { const a = order(j - 1 + n), b = order(j), red = s => (r === 0 && s > 0 && i < 5) || (r === 1 && s === 0) ? 1 : 0, s = t0 + i * .009 + r * .03 + R() * .04, k = 2 + Math.floor(R() * 2), A = TEXT[a][r][i], B = TEXT[b][r][i], L = [[A, red(a)]]; if (A !== ' ' || B !== ' ') for (let m = 0; m < k; m++) L.push([MIXC[Math.floor(R() * MIXC.length)], red(b)]); L.push([B, red(b)]); seq.push([s, L]); });
      tx.push({ x: (i - (N - 1) / 2) * p, y: row.y, w: p - .07, h: row.h, seq }); } });
  for (const c of [...ph, ...tx]) for (const [s, L] of c.seq) if (s < END) for (let i = 1; i < L.length; i++) clicks.push([+(s + i * D).toFixed(4), +((c.x + 7.5) / 15).toFixed(3)]);
  return [ph, tx];
}
function rbox(w, h, d, r, mat, bev = .05) {
  const s = new THREE.Shape(), x = -w / 2, y = -h / 2; s.moveTo(x + r, y); s.lineTo(x + w - r, y); s.absarc(x + w - r, y + r, r, -Math.PI / 2, 0); s.lineTo(x + w, y + h - r); s.absarc(x + w - r, y + h - r, r, 0, Math.PI / 2); s.lineTo(x + r, y + h); s.absarc(x + r, y + h - r, r, Math.PI / 2, Math.PI); s.lineTo(x, y + r); s.absarc(x + r, y + r, r, Math.PI, 1.5 * Math.PI);
  const g = new THREE.ExtrudeGeometry(s, { depth: d, bevelEnabled: true, bevelSize: bev, bevelThickness: bev, bevelSegments: 3, curveSegments: 8 }), m = new THREE.Mesh(g, mat); m.castShadow = m.receiveShadow = true; return m;
}
let photoF, textF, hands = [];
async function build() {
  await Promise.all(['156px AB', '700 60px SG'].map(f => document.fonts.load(f)));
  const ims = await Promise.all(EV.map(e => loadImg(e.photo))), [pc, tc] = buildCells();
  photoF = new Flaps(pc, ...wall(ims), .34); textF = new Flaps(tc, ...letters(), .10);
  st.env([[0, 40, 18, 60, 14, '#cfe0ff', 5], [-45, 8, 22, 12, 46, '#ffd2a0', 5], [45, 4, 25, 8, 40, '#9fc0ff', 3], [0, -40, 30, 60, 10, '#ff9a5a', .8]], 0x10141f, .55);
  st.lights({ key: [-9, 20, 30], target: [0, 1, 0], color: 0xfff0dc, power: 2.5, size: 15, map: 2048, far: 80 });
  const metal = new THREE.MeshStandardMaterial({ color: 0xa9adb5, metalness: 1, roughness: .28 }), dark = new THREE.MeshStandardMaterial({ color: 0x0b0c0f, metalness: .2, roughness: .55 });
  const top = PY + PR * PS / 2 + .35, bot = ROWS[2].y - ROWS[2].h / 2 - .4, cy = (top + bot) / 2, hh = top - bot;
  const back = rbox(15.5, hh, .5, .12, dark); back.position.set(0, cy, -.78); S.add(back);
  for (const [x, y, w, h] of [[0, top + .18, 16.5, .42], [0, bot - .18, 16.5, .42], [-8.02, cy, .42, hh + .78], [8.02, cy, .42, hh + .78]]) { const m = rbox(w, h, 1.1, .1, metal, .07); m.position.set(x, y, -.8); S.add(m); }
  for (const y of [PY - PR * PS / 2 - .06, (ROWS[0].y + ROWS[1].y) / 2 + .1, (ROWS[1].y + ROWS[2].y) / 2 - .1]) { const m = rbox(15.3, .035, .12, .01, metal, .01); m.position.set(0, y, -.1); S.add(m); }
  // Schild über der Tafel
  const [sc, g] = canvas(1560, 560); g.fillStyle = RED; g.fillRect(0, 0, 1560, 560); g.strokeStyle = '#fff'; g.lineWidth = 12; g.beginPath(); g.roundRect(28, 28, 1504, 504, 34); g.stroke(); g.fillStyle = '#fff'; g.textBaseline = 'alphabetic'; g.font = '262px AB'; const k = Math.min(1, 1380 / g.measureText(up(CFG.wort)).width); g.save(); g.translate(88, 312); g.scale(k, 1); g.fillText(up(CFG.wort), 0, 0); g.restore(); g.font = '700 92px SG'; g.fillText(CFG.tag, 92, 446);
  const sw = 10.1, sh = sw * 560 / 1560, sign = new THREE.Group(), body = rbox(sw, sh, .34, .22, new THREE.MeshPhysicalMaterial({ color: RED, roughness: .22, clearcoat: 1, clearcoatRoughness: .08 })); sign.add(body);
  const face = new THREE.Mesh(new THREE.PlaneGeometry(sw - .1, sh - .1), new THREE.MeshPhysicalMaterial({ map: tex(sc), roughness: .22, clearcoat: 1, clearcoatRoughness: .08 })); face.position.z = .395; face.receiveShadow = true; sign.add(face);
  sign.position.set(-2.95 - .25, top + .75 + sh / 2, -.5); S.add(sign);
  for (const x of [-7, 1, 6.9]) { const m = new THREE.Mesh(new THREE.CylinderGeometry(.11, .11, 30, 12), metal); m.position.set(x, top + 15, -.55); S.add(m); }
  // Uhr
  const cl = new THREE.Group(), R = 2.35, [cc, q] = canvas(1024, 1024); q.fillStyle = '#fbfaf6'; q.fillRect(0, 0, 1024, 1024); q.translate(512, 512); q.fillStyle = '#111';
  for (let i = 0; i < 60; i++) { q.save(); q.rotate(i / 60 * Math.PI * 2); i % 5 ? q.fillRect(-6, -478, 12, 46) : q.fillRect(-17, -478, 34, 122); q.restore(); }
  const ring = new THREE.Mesh(new THREE.TorusGeometry(R, .17, 20, 72), metal); ring.position.z = .22; const can = new THREE.Mesh(new THREE.CylinderGeometry(R, R, .7, 72), dark); can.rotation.x = Math.PI / 2; can.position.z = -.18;
  const dial = new THREE.Mesh(new THREE.CircleGeometry(R - .06, 72), new THREE.MeshStandardMaterial({ map: tex(cc), roughness: .5, emissive: 0xffffff, emissiveMap: tex(cc), emissiveIntensity: .30 })); dial.position.z = .2; dial.receiveShadow = true; cl.add(ring, can, dial);
  for (const [w, l, b, z, c] of [[.25, 1.28, .34, .30, 0x101114], [.18, 1.88, .42, .38, 0x101114]]) { const m = new THREE.Mesh(new THREE.BoxGeometry(w, l + b, .05), new THREE.MeshStandardMaterial({ color: c, roughness: .5 })); m.geometry.translate(0, (l - b) / 2, 0); m.position.z = z; m.castShadow = true; cl.add(m); hands.push(m); }
  const pin = new THREE.Mesh(new THREE.CylinderGeometry(.16, .16, .12, 24), new THREE.MeshStandardMaterial({ color: RED, roughness: .3 })); pin.rotation.x = Math.PI / 2; pin.position.z = .44; cl.add(pin);
  cl.position.set(5.25, top + .75 + 2.3, .35); cl.children.forEach(m => m.castShadow = true); S.add(cl);
  hall(); window.KLICKS = clicks;
}

// ---------- Bahnhofshalle: einmal stark unscharf vorab gerendert ----------
function hall() {
  const s = new THREE.Scene(); s.background = lin(0x0a1024); const r = st.r, c = new THREE.PerspectiveCamera(50, W / H, 1, 900), R = 40, y0 = -17, rd = rng(3);
  const glow = (h, k) => new THREE.MeshBasicMaterial({ color: lin(h).multiplyScalar(k) }), steel = new THREE.MeshLambertMaterial({ color: 0x2c3550 });
  s.add(new THREE.HemisphereLight(0x5a70c0, 0xff9a50, 1.1));
  // Glasdach: Abendhimmel hinter Sprossen
  const roof = new THREE.Mesh(new THREE.CylinderGeometry(R + 1.5, R + 1.5, 330, 72, 1, true), new THREE.ShaderMaterial({ side: THREE.BackSide, vertexShader: 'varying vec3 p; void main(){ p=position; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }',
    fragmentShader: `varying vec3 p; void main(){ float a=atan(p.x,-p.z), h=abs(a)/1.57; vec3 c=mix(vec3(.10,.20,.78),vec3(1.5,.46,.26),smoothstep(.15,.95,h)); c*=mix(1.,1.5,smoothstep(0.,330.,165.-p.y)); vec2 g=abs(fract(vec2(a*11.,p.y/5.6))-.5); c*=smoothstep(.5,.42,g.x)*smoothstep(.5,.44,g.y); gl_FragColor=vec4(c*.62,1.); }` }));
  roof.rotation.x = Math.PI / 2; roof.position.set(0, y0, -150); s.add(roof);
  for (let z = -14; z > -300; z -= 16) { const m = new THREE.Mesh(new THREE.TorusGeometry(R, 1.0, 6, 60, Math.PI), steel); m.position.set(0, y0, z); s.add(m); for (const x of [-26, -9, 9, 26]) { const b = new THREE.Mesh(new THREE.SphereGeometry(.62, 10, 8), glow(0xffc07a, 26)); b.position.set(x, y0 + 27 - Math.abs(x) * .25, z - 6); s.add(b); } }
  const end = new THREE.Mesh(new THREE.CircleGeometry(R, 60, 0, Math.PI), glow(0xff9a58, 1.6)); end.position.set(0, y0, -300); s.add(end);
  const fl = new THREE.Mesh(new THREE.PlaneGeometry(120, 340), new THREE.MeshLambertMaterial({ color: 0x1c2438 })); fl.rotation.x = -Math.PI / 2; fl.position.set(0, y0, -130); s.add(fl);
  for (const x of [-17, 17]) { const b = new THREE.Mesh(new THREE.BoxGeometry(8, 9, 300), new THREE.MeshLambertMaterial({ color: 0xc81f18 })); b.position.set(x, y0 + 5, -170); s.add(b); for (let z = -24; z > -310; z -= 8) { const w = new THREE.Mesh(new THREE.BoxGeometry(8.2, 2.6, 5.4), glow(0xffdca8, 3.4)); w.position.set(x, y0 + 6.6, z); s.add(w); } }
  for (const x of [-9, 9]) { const l = new THREE.Mesh(new THREE.BoxGeometry(.5, .1, 300), glow(0xffe2b8, 2.0)); l.position.set(x, y0 + .1, -150); s.add(l); }
  for (let i = 0; i < 46; i++) { const b = new THREE.Mesh(new THREE.SphereGeometry(.22 + rd() * .25, 8, 6), glow([0xffb060, 0xffd9a0, 0xff4030, 0x7fb0ff, 0xffffff][Math.floor(rd() * 5)], 16 + rd() * 22)); b.position.set((rd() - .5) * 26, y0 + 1 + rd() * 9, -8 - rd() * 120); s.add(b); }
  const N = 220, w = 810, h = 1440, one = new THREE.WebGLRenderTarget(w, h, { type: THREE.HalfFloatType }), acc = new THREE.WebGLRenderTarget(w, h, { type: THREE.FloatType, depthBuffer: false });
  r.shadowMap.enabled = false; r.setRenderTarget(acc); r.setClearColor(0, 1); r.clear();
  for (let i = 0; i < N; i++) { const q = Math.sqrt((i + .5) / N), a = i * 2.399963, ap = 1.15, F = 58; c.position.set(Math.cos(a) * q * ap, .4 + Math.sin(a) * q * ap, 60); c.updateMatrixWorld(); c.updateProjectionMatrix(); const e = c.projectionMatrix.elements; e[8] = -e[0] * Math.cos(a) * q * ap / F; e[9] = -e[5] * Math.sin(a) * q * ap / F; c.projectionMatrixInverse.copy(c.projectionMatrix).invert();
    r.setRenderTarget(one); r.clear(); r.render(s, c); st.add.uniforms.x.value = one.texture; st.add.uniforms.k.value = 1 / N; st.blit(st.add, acc); }
  r.shadowMap.enabled = true; const d = 60 + 60, vh = 2 * d * Math.tan(25 * Math.PI / 180), bg = new THREE.Mesh(new THREE.PlaneGeometry(vh * W / H, vh), new THREE.MeshBasicMaterial({ map: acc.texture })); bg.position.set(0, .4, -60); S.add(bg);
}

// ---------- Kamera und Uhr ----------
const clock = [12, ...EV.map(e => { const [h, m] = e.time.split(':').map(Number); return h + m / 60; }), 24];
function hour(t) { let v = clock[0]; for (let j = 1; j < T.length; j++) { const u = (t - T[j]) / .5; if (u > 0) v = mix(clock[j - 1], clock[j], u >= 1 ? 1 : ss(u)); } return v; }
st.update = t => {
  photoF.update(t); textF.update(t); const h = hour(t); hands[0].rotation.z = -h / 12 * Math.PI * 2; hands[1].rotation.z = -h * Math.PI * 2;
  // nah an den klappenden Blättern starten, zurück zur ganzen Tafel, je Event ein Schwenk; am Ende wieder hinein (Schleife)
  const near = t < 2 ? 1 - ss(c01((t + .16) / .86)) : ss(c01((t - 4.68) / .50)) * .93 , k = near;
  let a = 0; const A = [-.10, .17, -.17, .15, -.10]; for (let j = 1; j < T.length; j++) { const u = ss(c01((t - T[j] + .12) / .62)); a = j === 1 ? mix(A[0], A[1], u) : mix(a, A[j], u); }
  const drift = (t - 2.5) * .006, th = a + drift, d = mix(60.5 - Math.sin(c01((t - .6) / 4) * Math.PI) * 1.3, 17, k), tx = mix(0, -3.0, k), ty = mix(2.2, -1.9, k);
  return { p: [tx + Math.sin(th - k * .42) * d, ty + mix(-1.0, -5.5, k), Math.cos(th - k * .42) * d], t: [tx, ty, 0], fov: 30, roll: -a * .05 + k * .06, ap: mix(.10, .22, k), focus: Math.hypot(d, 2), sy: 0 };
};
window.seek = t => { st.render(t); st.r.getContext().finish(); };
window.ready = (async () => { await document.fonts.ready; await build(); window.seek(0); return true; })();
