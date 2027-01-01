// Format „Drohnen-Show“: tausende Lichter über Main und Skyline formen „HEUTE“, dann je Event das Foto (mit Tiefe), Titel, Uhrzeit und Ort.
// Nutzt die Stadt-Engine der Kamerafahrt (map3d/city.js); die Drohnen spiegeln sich im Main. Anfang = Ende.
const S = window.SZENE, D = S.drohnen, T = S.T, LEN = .66, c01 = x => Math.min(1, Math.max(0, x));
const buf = new Float32Array(await (await fetch('drohnen.bin')).arrayBuffer());
window.cityExtra = ({ THREE, scene, scR, mat, ADD, U }) => {
  const g = new THREE.BufferGeometry(), n = D.n, pick = (j, o, c) => { const a = new Float32Array(n * c); for (let i = 0; i < n; i++) for (let q = 0; q < c; q++) a[i * c + q] = buf[(j * n + i) * 7 + o + q]; return a; };
  const P = [], C = []; for (let j = 0; j < D.k; j++) { P.push(new THREE.BufferAttribute(pick(j, 0, 3), 3)); const c = pick(j, 3, 3), s = pick(j, 6, 1), a = new Float32Array(n * 4); for (let i = 0; i < n; i++) { a.set(c.subarray(i * 3, i * 3 + 3), i * 4); a[i * 4 + 3] = s[i]; } C.push(new THREE.BufferAttribute(a, 4)); }
  let z = 9; const rnd = () => { z = (z + 0x6D2B79F5) | 0; let t = Math.imul(z ^ (z >>> 15), 1 | z); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  g.setAttribute('position', P[0]); g.setAttribute('h', new THREE.BufferAttribute(Float32Array.from({ length: n * 4 }, rnd), 4));
  const un = { uO: { value: new THREE.Vector3(...D.o) }, uR: { value: new THREE.Vector3(...D.r) }, uD: { value: new THREE.Vector3(...D.f) }, uS: { value: D.s }, uH: { value: D.hz }, uQ: { value: 1 }, uPx: { value: 1 }, uW: { value: 1 } };
  const vs = `attribute vec3 b; attribute vec4 ca; attribute vec4 cb; attribute vec4 h; uniform vec3 uO,uR,uD; uniform float uS,uH,uQ,uPx,uT,uW; varying vec3 vC;
    float ez(float x){ x=clamp(x,0.,1.); return x*x*x*(x*(x*6.-15.)+10.); }
    void main(){ float e=ez(uQ*1.42-h.x*.42), m=sin(3.14159265*e); vec3 p=mix(position,b,e)-vec3(540.,690.,0.);
      p.z+=m*(h.w-.5)*900.; float a=uW*m*(1.3+1.1*h.y), c=cos(a), s=sin(a), rr=1.+m*(.18+.55*h.z); p=vec3((p.x*c-p.z*s)*rr,p.y*(1.+.12*m)+m*(h.z-.5)*420.,(p.x*s+p.z*c)*rr);      // Wirbel um die Hochachse
      p.xy+=.35*sin(uT*vec2(2.1,1.7)+h.xy*6.28); p.y+=690.; p.x+=540.;
      vec3 w=uO+uR*(p.x-540.)*uS+vec3(0.,0.,1.)*(uH-p.y)*uS-uD*p.z*uS;
      vec4 k=mix(ca,cb,e); float l=max(k.r,max(k.g,k.b)); vC=k.rgb*(1.-.15*m)+vec3(.10,.13,.24)*m*step(.05,l); vC*=.92+.08*sin(uT*9.+h.z*50.);
      gl_Position=projectionMatrix*viewMatrix*vec4(w,1.); gl_PointSize=max(1.5,k.w*uS*2059./gl_Position.w*uPx*(1.0+.45*m)); if(l<.004&&m<.02) gl_Position=vec4(2.,2.,2.,1.); }`;
  const m = mat(vs, `varying vec3 vC; void main(){ float d=length(gl_PointCoord-.5)*2.; float q=exp(-d*d*1.7)*smoothstep(1.05,.7,d); gl_FragColor=vec4(vC*q*1.35,1.); }`, un, { ...ADD });
  for (const s of [scene, scR]) { const q = new THREE.Points(g, m); q.frustumCulled = false; q.renderOrder = 9; q.onBeforeRender = (r) => { const t = r.getRenderTarget(); un.uPx.value = t && t.width < 1000 ? .62 : 1; m.uniformsNeedUpdate = true; }; s.add(q); }
  let cur = -1; const head = document.getElementById('h');
  return t => {
    let j = 0; for (let k = 0; k < T.length; k++) if (t >= T[k] - .12) j = k; const u = (t - T[j] + .12) / LEN, to = j % D.k, from = (j - 1 + D.k) % D.k;
    if (cur !== j) { cur = j; un.uW.value = j % 2 ? 1 : -1; g.setAttribute('position', P[from]); g.setAttribute('b', P[to]); g.setAttribute('ca', C[from]); g.setAttribute('cb', C[to]); } un.uQ.value = c01(u);
    // Licht der Show auf Häusern, Main und Himmel
    const e = c01(u), A = D.farben[from], B = D.farben[to], c = A.map((v, i) => v * (1 - e) + B[i] * e), k = 1 + 1.2 * Math.sin(Math.PI * e); U.uGlow.value.set(...c.map(v => v * .030 * k));
    U.uFn.value = 3; for (let i = 0; i < 3; i++) { const x = (i - 1) * 330 * D.s; U.uF.value[i].set(D.o[0] + D.r[0] * x, D.o[1] + D.r[1] * x, D.o[2] + 560 * D.s, 190); U.uFc.value[i].set(...c.map(v => v * .55 * k)); }
    head.style.opacity = c01((t - T[1] - .15) / .25) * (1 - c01((t - T[T.length - 1] + .05) / .2));
  };
};
window.ready = (async () => { await document.fonts.ready; await import('./city.js'); while (!window.cityReady) await new Promise(r => setTimeout(r, 20)); await window.cityReady; window.seek = t => window.cityRender(t); window.seek(0); return true; })();
