// Gemeinsames 3D-Studio: jedes Bild ist der Mittelwert aus vielen leicht versetzten Aufnahmen (Zeit, Linse, Licht, Bildpunkt).
// Daraus entstehen ohne Grafikkarte weiche Schatten, Bewegungsunschärfe, Tiefenschärfe und glatte Kanten. Alles hängt nur von t ab.
import * as THREE from './three.module.js';
export { THREE };
export const CFG = window.SZENE, W = 1080, H = 1920, FPS = 30;
export const c01 = x => Math.min(1, Math.max(0, x)), mix = (a, b, k) => a + (b - a) * k;
export const sm = (a, b, x) => { const q = c01((x - a) / (b - a)); return q * q * (3 - 2 * q); };
export const ss = x => { x = c01(x); return x * x * x * (x * (x * 6 - 15) + 10); };
export const spring = (x, d = 5.5, w = 11) => x <= 0 ? 0 : 1 - Math.exp(-d * x) * Math.cos(w * x);          // schießt leicht über und pendelt aus
export const rng = s => () => { s = (s + 0x6D2B79F5) | 0; let t = Math.imul(s ^ (s >>> 15), 1 | s); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
export const lin = h => new THREE.Color(h);                                                                     // three rechnet sRGB-Hexwerte selbst in Linear um
const halton = (i, b) => { let f = 1, r = 0; while (i > 0) { f /= b; r += f * (i % b); i = Math.floor(i / b); } return r; };
const disc = (u, v) => { const r = Math.sqrt(u), a = 6.283185 * v; return [r * Math.cos(a), r * Math.sin(a)]; };

const FS_VS = `varying vec2 vU; void main(){ vU=position.xy*.5+.5; gl_Position=vec4(position.xy,0.,1.); }`;
const pass = (fs, un, opt = {}) => new THREE.ShaderMaterial({ uniforms: un, vertexShader: FS_VS, fragmentShader: 'precision highp float; varying vec2 vU;\n' + fs, depthTest: false, depthWrite: false, ...opt });

export class Studio {
  constructor(o = {}) {
    Object.assign(this, { spp: CFG.spp || 16, shutter: .55, keyR: 1.5, dome: 0, exposure: 1, bloom: .25, bloomTh: 1., vignette: .35, grain: .012, bg: 0x000000 }, o);
    const r = this.r = new THREE.WebGLRenderer({ canvas: document.getElementById('c'), antialias: false, preserveDrawingBuffer: true });
    r.setSize(W, H, false); r.autoClear = false; r.outputColorSpace = THREE.LinearSRGBColorSpace; r.toneMapping = THREE.NoToneMapping;
    r.shadowMap.enabled = true; r.shadowMap.type = THREE.PCFShadowMap;
    this.scene = new THREE.Scene(); this.cam = new THREE.PerspectiveCamera(30, W / H, .5, 900);
    const rt = (k, d) => new THREE.WebGLRenderTarget(Math.round(W / k), Math.round(H / k), { type: THREE.HalfFloatType, depthBuffer: d, samples: 0 });
    this.one = rt(1, true); this.acc = rt(1, false); this.b = [rt(4), rt(4), rt(14), rt(14)];
    this.fsq = new THREE.Mesh(new THREE.PlaneGeometry(2, 2)); this.fsq.frustumCulled = false; this.ps = new THREE.Scene(); this.ps.add(this.fsq); this.co = new THREE.Camera();
    this.add = pass(`uniform sampler2D x; uniform float k; void main(){ vec3 c=texture2D(x,vU).rgb; if(!(c.r+c.g+c.b<1e4)) c=vec3(0.); gl_FragColor=vec4(min(c,vec3(24.))*k,1.); }`, { x: { value: null }, k: { value: 1 } },
      { transparent: true, blending: THREE.CustomBlending, blendEquation: THREE.AddEquation, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor });
    this.br = pass(`uniform sampler2D x; uniform vec2 px; uniform float th; void main(){ vec3 s=vec3(0.); for(int i=-1;i<=2;i++)for(int j=-1;j<=2;j++){ vec3 c=min(texture2D(x,vU+(vec2(i,j)-.5)*px).rgb,vec3(9.)); s+=c*smoothstep(th,th+.8,max(c.r,max(c.g,c.b))); } gl_FragColor=vec4(s/16.,1.); }`, { x: { value: null }, px: { value: new THREE.Vector2(1 / W, 1 / H) }, th: { value: this.bloomTh } });
    this.bl = pass(`uniform sampler2D x; uniform vec2 d; void main(){ vec3 s=texture2D(x,vU).rgb*.196; float w[4]; w[0]=.175; w[1]=.121; w[2]=.065; w[3]=.027; for(int i=0;i<4;i++){ vec2 o=d*(float(i)+1.)*1.35; s+=(texture2D(x,vU+o).rgb+texture2D(x,vU-o).rgb)*w[i]; } gl_FragColor=vec4(s,1.); }`, { x: { value: null }, d: { value: new THREE.Vector2() } });
    this.out = pass(`uniform sampler2D x,b0,b1; uniform float e,bl,vg,gr,sd;
      float h(vec2 p){ vec3 q=fract(vec3(p.xyx)*.1031); q+=dot(q,q.yzx+33.33); return fract((q.x+q.y)*q.z); }
      void main(){ vec3 c=texture2D(x,vU).rgb+(texture2D(b0,vU).rgb*.5+texture2D(b1,vU).rgb*.7)*bl; c*=e;
        vec2 q=(vU-.5)*vec2(.95,1.05); c*=1.-dot(q,q)*vg*2.;
        float m=max(c.r,max(c.g,c.b)), t=m<.62?m:.62+.38*(1.-exp(-(m-.62)/.55)); c*=t/max(m,1e-5); c=mix(c,vec3(t),smoothstep(1.2,5.,m)*.75);   // Lichter laufen weich aus, Farben bleiben
        c=pow(clamp(c,0.,1.),vec3(1./2.2)); c+=(h(gl_FragCoord.xy+sd)-.5)*gr; gl_FragColor=vec4(c,1.); }`,
      { x: { value: null }, b0: { value: null }, b1: { value: null }, e: { value: this.exposure }, bl: { value: this.bloom }, vg: { value: this.vignette }, gr: { value: this.grain }, sd: { value: 0 } });
    this.v = [new THREE.Vector3(), new THREE.Vector3(), new THREE.Vector3()];
  }
  blit(m, target) { this.fsq.material = m; this.r.setRenderTarget(target); this.r.render(this.ps, this.co); }
  // Hauptlicht mit weichem Schatten (Fläche: keyR) und Himmelskuppel (viele Richtungen → Schatten in Ecken und unter Papier)
  lights({ key = [10, 20, 20], target = [0, 0, 0], color = 0xffffff, power = 3, size = 20, map = 2048, dome = 0, domeColor = 0xffffff, domeUp = [0, 1, 0], far = 120, bias = -.0006 }) {
    const mk = (c, p) => { const l = new THREE.DirectionalLight(c, p); l.castShadow = true; l.shadow.mapSize.set(map, map); const s = l.shadow.camera; s.left = s.bottom = -size; s.right = s.top = size; s.near = .5; s.far = far; l.shadow.bias = bias; l.shadow.normalBias = .03; l.shadow.radius = 2; l.target.position.set(...target); this.scene.add(l, l.target); return l; };
    this.key = mk(color, power); this.kp = new THREE.Vector3(...key); this.kt = new THREE.Vector3(...target); this.kd = this.kp.distanceTo(this.kt);
    if (dome) { this.dm = mk(domeColor, dome); this.du = new THREE.Vector3(...domeUp).normalize(); }
  }
  camera(q, lens, ap) {       // q: {p:[x,y,z], t:[x,y,z], fov, roll, focus}
    const c = this.cam; c.fov = q.fov || 30; c.up.set(Math.sin(q.roll || 0), Math.cos(q.roll || 0), 0); c.position.set(...q.p); c.lookAt(...q.t); c.updateMatrixWorld(); c.updateProjectionMatrix();
    const e = c.projectionMatrix.elements, F = q.focus || c.position.distanceTo(this.v[0].set(...q.t)), [dx, dy] = lens;
    this.v[1].setFromMatrixColumn(c.matrixWorld, 0); this.v[2].setFromMatrixColumn(c.matrixWorld, 1); c.position.addScaledVector(this.v[1], dx * ap).addScaledVector(this.v[2], dy * ap); c.updateMatrixWorld();
    e[8] = -e[0] * dx * ap / F + (q.sx || 0); e[9] = -e[5] * dy * ap / F + (q.sy || 0); return c;
  }
  render(t) {
    const N = this.sppAt ? this.sppAt(t, this.spp) : this.spp, r = this.r; r.setRenderTarget(this.acc); r.setClearColor(0, 1); r.clear();
    for (let s = 0; s < N; s++) {
      const ts = t + ((((s * 7) % N) + .5) / N - .5) * this.shutter / FPS, q = this.update(ts, t);
      const lens = disc((s + .5) / N, halton(s + 1, 3)), c = this.camera(q, lens, q.ap ?? 0);
      c.projectionMatrix.elements[8] += (halton(s + 1, 2) - .5) * 2.4 / W; c.projectionMatrix.elements[9] += (halton(s + 1, 5) - .5) * 2.4 / H; c.projectionMatrixInverse.copy(c.projectionMatrix).invert();
      if (this.key) { const [a, b] = disc((((s * 5) % N) + .5) / N, halton(s + 1, 7)); this.key.position.copy(this.kp).add(this.v[0].set(a * this.keyR, b * this.keyR * .6, -a * this.keyR * .5)); }
      if (this.dm) { const u = (((s * 3) % N) + .5) / N, w = halton(s + 1, 2) * 6.283185, sn = Math.sqrt(u * .96), y = Math.sqrt(1 - u * .96), d = this.v[0].set(Math.cos(w) * sn, y, Math.sin(w) * sn); this._q ??= new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), this.du); d.applyQuaternion(this._q); this.dm.position.copy(this.kt).addScaledVector(d, this.kd); }
      r.setRenderTarget(this.one); r.setClearColor(this.bg, 1); r.clear(); r.render(this.scene, c);
      this.add.uniforms.x.value = this.one.texture; this.add.uniforms.k.value = 1 / N; this.blit(this.add, this.acc);
    }
    const [b0, b1, b2, b3] = this.b, blur = (a, b, n) => { for (let i = 0; i < n; i++) { this.bl.uniforms.x.value = a.texture; this.bl.uniforms.d.value.set(1 / a.width, 0); this.blit(this.bl, b); this.bl.uniforms.x.value = b.texture; this.bl.uniforms.d.value.set(0, 1 / a.height); this.blit(this.bl, a); } };
    this.br.uniforms.x.value = this.acc.texture; this.blit(this.br, b0); blur(b0, b1, 2); this.bl.uniforms.x.value = b0.texture; this.bl.uniforms.d.value.set(1 / b0.width, 0); this.blit(this.bl, b2); blur(b2, b3, 2);
    Object.assign(this.out.uniforms.x, { value: this.acc.texture }); this.out.uniforms.b0.value = b0.texture; this.out.uniforms.b1.value = b2.texture; this.out.uniforms.sd.value = Math.round(t * FPS) * 17.3 % 901; this.blit(this.out, null);
  }
  // Umgebung für Spiegelungen: Leuchtflächen [x, y, z, Breite, Höhe, Farbe, Stärke] in dunklem Raum
  env(boxes, amb = 0x0a0c12, k = 1) {
    const s = new THREE.Scene(); s.background = new THREE.Color(amb);
    for (const [x, y, z, w, h, c, p] of boxes) { const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ color: new THREE.Color(c).multiplyScalar(p), side: THREE.DoubleSide })); m.position.set(x, y, z); m.lookAt(0, 0, 0); s.add(m); }
    const g = new THREE.PMREMGenerator(this.r); this.scene.environment = g.fromScene(s, .03).texture; this.scene.environmentIntensity = k; g.dispose();
  }
}
export const loadImg = u => new Promise((ok, no) => { const i = new Image(); i.onload = () => ok(i); i.onerror = () => no(new Error('Bild fehlt: ' + u)); i.src = u; });
export function tex(canvas, aniso = 8) { const t = new THREE.CanvasTexture(canvas); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = aniso; t.generateMipmaps = true; t.minFilter = THREE.LinearMipmapLinearFilter; return t; }
export function canvas(w, h) { const c = document.createElement('canvas'); c.width = w; c.height = h; return [c, c.getContext('2d')]; }
// Foto ganz zeigen (nichts abgeschnitten), dahinter dasselbe Bild unscharf; fast passende Querformate füllen den Rahmen
export function photo(g, im, x, y, w, h) {
  const A = im.width / im.height, B = w / h; g.save(); g.beginPath(); g.rect(x, y, w, h); g.clip();
  const put = (k, f) => { const s = k ? Math.max(w / im.width, h / im.height) : Math.min(w / im.width, h / im.height), a = im.width * s * (f || 1), b = im.height * s * (f || 1); g.drawImage(im, x + (w - a) / 2, y + (h - b) / 2, a, b); };
  if (A / B > .8 && A / B < 1.5) put(true); else { g.filter = 'blur(34px) brightness(.6)'; put(true, 1.15); g.filter = 'none'; put(false); } g.restore();
}
