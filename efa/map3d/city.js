// Frankfurt in 3D: Kamerafahrt durch das amtliche LoD2-Modell zur blauen Stunde.
// Alles hängt nur von t ab (window.cityRender(t)), damit jedes Bild reproduzierbar ist.
import * as THREE from './three.module.js';

const CFG = window.CITY, W = CFG.w || 1080, H = CFG.h || 1920, FAR = 26000;
const col = h => new THREE.Color(h).convertSRGBToLinear();
const ACC = col(CFG.accent || '#E1251B');

// ---------- gemeinsame GLSL-Bausteine ----------
const COMMON = `
precision highp float;
uniform float uT; uniform vec3 uCam; uniform vec4 uV; uniform vec3 uAcc; uniform vec2 uWest;
uniform float uFog; uniform float uNight; uniform vec3 uGlow; uniform vec4 uF[6]; uniform vec3 uFc[6]; uniform int uFn;   // Silvester: Nacht, Himmelsleuchten, Licht der Raketen
uniform vec4 uB[8]; uniform int uBn; uniform float uBs;   // Einschläge im Einstieg: x, y, Sekunden seit Einschlag, Stärke
float sq(float x){return x*x;}
float h11(float p){p=fract(p*.1031);p*=p+33.33;p*=p+p;return fract(p);}
float h21(vec2 p){vec3 q=fract(vec3(p.xyx)*.1031);q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);}
float noise(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h21(i),h21(i+vec2(1,0)),f.x),mix(h21(i+vec2(0,1)),h21(i+vec2(1,1)),f.x),f.y);}
vec3 sky(vec3 d){
  float e=clamp(d.z,0.,1.), w=max(dot(normalize(d.xy+1e-5),uWest),0.);
  vec3 hor=mix(vec3(.060,.085,.230),vec3(.62,.235,.115),pow(w,2.2)*.85);
  vec3 mid=mix(vec3(.030,.048,.155),vec3(.135,.075,.170),pow(w,1.5)*.8);
  vec3 top=vec3(.008,.014,.055);
  if(uNight>0.){ hor=mix(hor,vec3(.030,.034,.085)+vec3(.075,.034,.030)*pow(w,1.6),uNight); mid=mix(mid,vec3(.012,.017,.055),uNight); top=mix(top,vec3(.003,.005,.020),uNight); }
  vec3 c=mix(hor,mid,smoothstep(0.,.13,e)); return mix(c,top,smoothstep(.10,.62,e))+uGlow*exp(-e*5.);
}
vec4 finish(vec3 c,vec3 w){
  vec3 r=w-uCam; float d=length(r); vec3 v=r/d;
  float f=1.-exp(-pow(max(d-500.,0.)/(6900.*uFog),1.5)); f*=exp(-max(w.z,0.)/900.);
  c=clamp(c,0.,40.); if(!(c.r+c.g+c.b<130.)) c=vec3(0.);
  return vec4(mix(c,sky(normalize(vec3(v.xy,.015))),clamp(f,0.,1.)),d/${FAR.toFixed(1)});
}
// Richtung einer Wand, grob gerundet: Rundungsfehler aus dFdx verschieben sonst je Bild und Kamera die Fenster (jedes Haus leuchtet immer gleich)
vec2 wall(vec3 n){ return normalize(floor(normalize(vec2(-n.y,n.x))*16.+.5)); }
// Zufall je Fenster, ganzzahlig: in jedem Browser und auf jedem Rechner exakt gleich
float hw(vec2 i,float s,int k){ uvec3 v=uvec3(ivec3(int(i.x)+8192,int(i.y)+8192,int(s*255.+.5)*8+k))*1664525u+1013904223u; v.x+=v.y*v.z; v.y+=v.z*v.x; v.z+=v.x*v.y; v^=v>>16u; v.x+=v.y*v.z; return float(v.x>>8u)/16777216.; }
vec3 venueLight(vec3 w,vec3 n){ // rotes Licht der markierten Venue auf Straßen und Nachbarhäusern
  vec3 s=vec3(0.);
  for(int i=0;i<8;i++){ if(i>=uBn) break; vec4 b=uB[i]; float d=length(w.xy-b.xy)/uBs, q=min(b.z/1.1,1.);
    s+=uAcc*b.w*(.55+.45*n.z)*(.95*exp(-d*d*1.6)*(1.+2.*exp(-b.z*7.))+1.5*exp(-sq((d-.3-4.2*q)/(.22+.3*q)))*(1.-q)*(1.-q)); }
  for(int i=0;i<6;i++){ if(i>=uFn) break; vec3 q=uF[i].xyz-w; float d=length(q); s+=uFc[i]*(.35+.65*max(dot(n,q/d),0.))/(1.+sq(d/uF[i].w)*2.2); }
  if(uV.w<=0.) return s;
  vec3 r=vec3(uV.xy-w.xy,12.-w.z); float d=length(r);
  float k=max(dot(n,r/d)*.6+.4,0.); k*=exp(-max(w.z-20.,0.)/45.); return s+uAcc*uV.w*k*(.55*exp(-d*d/(uV.z*uV.z*3.2))+.16*exp(-d/(uV.z*2.2)));
}`;
const U = { uT: { value: 0 }, uCam: { value: new THREE.Vector3() }, uV: { value: new THREE.Vector4(0, 0, 100, 0) }, uAcc: { value: new THREE.Vector3(ACC.r, ACC.g, ACC.b) },
            uWest: { value: new THREE.Vector2(-.88, -.47).normalize() },
            uB: { value: Array.from({ length: 8 }, () => new THREE.Vector4()) }, uBn: { value: 0 }, uFog: { value: 1 }, uNight: { value: CFG.night || 0 }, uGlow: { value: new THREE.Vector3() }, uFn: { value: 0 },
            uF: { value: Array.from({ length: 6 }, () => new THREE.Vector4(0, 0, 0, 1)) }, uFc: { value: Array.from({ length: 6 }, () => new THREE.Vector3()) }, uBs: { value: CFG.wave || 150 } };
const mat = (vs, fs, extra = {}, opt = {}) => new THREE.ShaderMaterial({ uniforms: { ...U, ...extra }, vertexShader: vs, fragmentShader: COMMON + fs, ...opt });
const ADD = { transparent: true, blending: THREE.CustomBlending, blendEquation: THREE.AddEquation, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, blendSrcAlpha: THREE.ZeroFactor, blendDstAlpha: THREE.OneFactor, depthWrite: false };

const buildingMat = mat(`
attribute vec4 p; varying vec3 vW; varying vec3 vL; flat varying vec2 vI;
void main(){ vec4 w=modelMatrix*vec4(p.xyz,1.); vW=w.xyz; vL=p.xyz*.1; float q=p.w; vI=vec2(mod(q,256.)/255.,floor(q/256.)); gl_Position=projectionMatrix*viewMatrix*w; }`, `
varying vec3 vW; varying vec3 vL; flat varying vec2 vI;   // vL: Ort in der Kachel – genauer als Weltkoordinaten, damit Fenster nicht springen
void main(){
  vec3 n=normalize(cross(dFdx(vL),dFdy(vL))); if(dot(n,uCam-vW)<0.) n=-n;
  float s=vI.x, us=vI.y; vec3 c;
  vec3 amb=vec3(.036,.052,.125)*(.55+.45*n.z);
  float west=max(dot(n.xy,uWest),0.)*(1.-abs(n.z)*.4);
  vec3 lightc=amb*(1.-.35*uNight)+vec3(.30,.125,.075)*west*.55*(1.-.85*uNight);
  if(abs(n.z)>.35){                                        // Dach
    vec3 alb=us<.5?mix(vec3(.62,.36,.30),vec3(.42,.44,.52),step(.45,fract(s*7.3))):mix(vec3(.50,.53,.60),vec3(.70,.70,.72),fract(s*5.1));
    float g=noise(vW.xy*.35)*.25+.85; c=alb*lightc*1.5*g;
    if(us>3.5&&us<4.5){ c=vec3(.10,.085,.07)+vec3(1.,.55,.22)*.17; }   // Brücke: beleuchtete Fahrbahn
  } else {                                                 // Wand mit Fenstern
    vec3 alb=mix(vec3(.46,.44,.46),vec3(.72,.66,.60),fract(s*3.7)); c=alb*lightc;
    vec2 tg=wall(n); float u=dot(vL.xy,tg);
    float off=step(.5,us)*step(us,1.5), pub=step(2.5,us)*step(us,3.5), ind=step(1.5,us)*step(us,2.5), res=step(us,.5);
    vec2 sz=off>.5?vec2(mix(1.6,3.2,fract(s*11.)),3.7):(res>.5?vec2(2.7,3.05):vec2(4.4,4.6));
    vec2 q=vec2(u,vW.z-.6)/sz, id=floor(q), f=fract(q);
    vec2 fr=off>.5?vec2(.86,.62):(res>.5?vec2(.44,.52):vec2(.62,.6));
    vec2 fw=max(fwidth(q),1e-4);
    vec2 a=smoothstep((1.-fr)*.5-fw*.5,(1.-fr)*.5+fw*.5,f)*(1.-smoothstep((1.+fr)*.5-fw*.5,(1.+fr)*.5+fw*.5,f));
    float r=hw(id,s,0), floorOn=hw(vec2(0.,id.y),s,1);
    float pl=res*.23+off*mix(.07,.55,step(.62,floorOn))+pub*.26+ind*.05;
    float on=step(r,pl), br=.18+.95*pow(hw(id,s,2),1.6);
    float avg=fr.x*fr.y*pl*.85, fade=smoothstep(.34,.95,max(fw.x,fw.y));
    float e=mix(a.x*a.y*on*br,avg,fade);
    vec3 warm=mix(vec3(1.,.56,.21),vec3(1.,.74,.42),hw(id,s,3)), cool=mix(vec3(1.,.83,.60),vec3(.72,.86,1.),fract(s*23.));
    vec3 wc=mix(warm,cool,off*.8);
    c=mix(c,c*.45+vec3(.012,.018,.04),a.x*a.y*(1.-fade)*.8);
    c+=wc*e*(res*.95+off*.80+pub*1.0+ind*.8)*(1.-step(3.5,us));
    c+=vec3(1.,.50,.19)*exp(-vW.z/7.)*.085*(alb+.3);        // Straßenlicht am Sockel
    if(us>4.5){ float k=smoothstep(214.,222.,vW.z)*(1.-smoothstep(238.,246.,vW.z)); c+=vec3(1.,.05,.42)*(k*.9+.10*smoothstep(120.,214.,vW.z)*(1.-step(246.,vW.z))); }  // Europaturm
    if(us>3.5&&us<4.5) c+=vec3(1.,.55,.22)*.10;
  }
  c+=venueLight(vW,n)*.55;
  gl_FragColor=finish(c,vW);
}`);

const VS_G = `attribute vec2 p; varying vec3 vW; void main(){ vW=vec3(p,0.); gl_Position=projectionMatrix*viewMatrix*vec4(vW,1.); }`;
const GND = { depthTest: false, depthWrite: false, side: THREE.DoubleSide };
const baseMat = mat(VS_G, `varying vec3 vW; void main(){ float n=noise(vW.xy*.02)*.5+noise(vW.xy*.11)*.5; float m=noise(vW.xy*.006+3.); vec3 c=vec3(.030,.027,.029)*(.6+.8*n)+vec3(1.,.5,.2)*.016*smoothstep(.35,.8,m); c+=venueLight(vW,vec3(0,0,1))*.55; gl_FragColor=finish(c,vW);} `, {}, { side: THREE.DoubleSide, depthTest: false, depthWrite: true });
const greenMat = mat(VS_G, `varying vec3 vW; void main(){ float n=noise(vW.xy*.09)*.6+noise(vW.xy*.31)*.4; vec3 c=mix(vec3(.007,.017,.016),vec3(.018,.040,.026),smoothstep(.3,.75,n)); c+=venueLight(vW,vec3(0,0,1))*.4; gl_FragColor=finish(c,vW);} `, {}, GND);
const reflRT = new THREE.WebGLRenderTarget(W / 2, H / 2, { type: THREE.HalfFloatType });
const waterMat = mat(VS_G, `varying vec3 vW; uniform sampler2D uR; uniform mat4 uVP2;
void main(){
  float d=length(vW-uCam), k=smoothstep(5000.,300.,d);
  vec2 q=vW.xy*.10+vec2(uT*.35,uT*.2); float a=noise(q)-.5, b=noise(q*2.7+9.)-.5;
  vec4 v=uVP2*vec4(vW,1.); vec2 uv=v.xy/v.w*.5+.5; vec2 o=vec2(a*.010+b*.006,(a+b)*.030)*k;
  vec3 r=vec3(0.); for(int i=0;i<5;i++){ float j=float(i)-2.; r+=texture2D(uR,clamp(uv+o+vec2(0.,j*.0045),.002,.998)).rgb; } r*=.2;
  vec3 vd=normalize(uCam-vW); float fr=mix(.42,.95,pow(1.-clamp(vd.z,0.,1.),2.2));
  vec3 c=vec3(.006,.013,.035)+r*fr*vec3(.85,.92,1.05); c+=venueLight(vW,vec3(0,0,1))*.35;
  gl_FragColor=finish(c,vW);
}`, { uR: { value: reflRT.texture }, uVP2: { value: new THREE.Matrix4() } }, GND);
const roadMat = mat(`attribute vec2 p; attribute vec4 q; varying vec3 vW; varying vec2 vQ; flat varying vec2 vC;
void main(){ vW=vec3(p,0.); vQ=q.xy; vC=q.zw; gl_Position=projectionMatrix*viewMatrix*vec4(vW,1.); }`, `
varying vec3 vW; varying vec2 vQ; flat varying vec2 vC;
void main(){
  float cl=mod(vC.x,8.), ow=step(8.,vC.x), s=vQ.x, x=vQ.y, d=length(vW-uCam); vec3 c;
  if(cl>3.5){ c=vec3(.030,.034,.048)+vec3(.05,.055,.075)*(1.-smoothstep(.25,.45,abs(abs(x)-.62))); }
  else {
    float big=step(.5,cl), k=cl<.5?.30:(cl<1.5?.55:(cl<2.5?.95:.80));
    float px=length(vec2(dFdx(s),dFdy(s)));
    float l=abs(fract(s/30.+vC.y)-.5)*30., pool=.20+exp(-sq((15.-l)/6.))*.95; pool=mix(pool,.95,smoothstep(1.2,5.,px));
    c=vec3(.020,.021,.027)+vec3(1.,.50,.185)*pool*k*.34;
    c+=vec3(.5)*.10*big*(1.-smoothstep(.02,.05,abs(x)))*step(.5,fract(s/9.))*(1.-smoothstep(1.,4.,px));
    float lw=max(.9,px*.7); c+=vec3(1.,.62,.28)*2.4*exp(-sq((15.-l)/lw))*smoothstep(.72,.95,abs(x))*min(1.,1.6/lw)*(cl<.5?.55:1.)*(1.-smoothstep(1.6,4.5,px));   // Laternen
    if(big>.5){                                             // Autos: weiße Scheinwerfer, rote Rücklichter
      vec2 dx=dFdx(vW.xy),dy=dFdy(vW.xy); float sx=dFdx(s),sy=dFdy(s),det=dx.x*dy.y-dx.y*dy.x;
      vec2 g=vec2(sx*dy.y-sy*dx.y,sy*dx.x-sx*dy.x)*(det<0.?-1.:1.)+1e-9;
      float dir=ow>.5?1.:(x<0.?1.:-1.), lane=ow>.5?floor((x+1.)*1.):(x<0.?0.:1.);
      float sp=mix(38.,24.,cl/3.), v=(cl>2.5?24.:12.), ss=s-dir*v*uT+vC.y*613.+lane*91.; float id=floor(ss/sp);
      float r=h21(vec2(id,vC.y*97.+lane*3.)), pos=(fract(ss/sp)-.5)*sp+(r-.5)*sp*.5;
      float cx=ow>.5?abs(fract((x+1.))-.5)*2.:abs(abs(x)-.5)*2.;
      float hw=max(3.2,px*1.1), on=step(r,.72)*exp(-sq(pos/hw))*exp(-sq(cx/.55));
      float toward=dot(normalize(g)*dir,normalize(uCam.xy-vW.xy));
      vec3 cc=mix(vec3(1.7,.10,.05),vec3(1.6,1.45,1.15),smoothstep(-.25,.25,toward)); c+=cc*on*1.35*min(1.,3.2/hw*1.5);
    }
  }
  c+=venueLight(vW,vec3(0,0,1))*.55;
  gl_FragColor=finish(c,vW);
}`, {}, GND);
const skyMat = mat(`varying vec3 vD; void main(){ vD=position; gl_Position=projectionMatrix*viewMatrix*vec4(cameraPosition+position*20000.,1.); }`,
  `varying vec3 vD; void main(){ vec3 d=normalize(vD); d.z=abs(d.z); gl_FragColor=vec4(sky(d),1.); }`, {}, { side: THREE.BackSide, depthTest: false, depthWrite: false });
const treeMat = mat(`uniform vec3 uCam; attribute vec3 tr; varying vec3 vW; varying vec3 vN; varying float vS; void main(){ float s=tr.z*(1.-smoothstep(3000.,4000.,distance(tr.xy,uCam.xy))); vN=position; vS=fract(tr.x*.137+tr.y*.071); vW=vec3(tr.xy,s*.62)+position*vec3(s*.36,s*.36,s*.42); gl_Position=projectionMatrix*viewMatrix*vec4(vW,1.); }`, `
varying vec3 vW; varying vec3 vN; varying float vS; void main(){ vec3 n=normalize(vN); float g=noise(vW.xy*1.3+vW.z)*.6+.6; vec3 alb=mix(vec3(.10,.16,.10),vec3(.17,.17,.09),vS)*g;
  vec3 c=alb*(vec3(.036,.052,.125)*(1.1+.9*n.z)+vec3(.30,.125,.075)*max(dot(n.xy,uWest),0.)*.8)+alb*vec3(1.,.50,.19)*exp(-vW.z/5.)*.55; c+=venueLight(vW,n)*.35; gl_FragColor=finish(c,vW); }`);
// markierte Venue
const mkVenue = (uH, uO) => mat(`varying vec3 vW; uniform vec2 uO; varying vec3 vL; void main(){ vW=position; vL=vec3(position.xy-uO,position.z); gl_Position=projectionMatrix*viewMatrix*vec4(vW,1.); gl_Position.z-=.00002*gl_Position.w; }`, `
varying vec3 vW; varying vec3 vL; uniform vec4 uH; // x Höhe, y Fortschritt (0..1), z Puls, w Ferne (0 nah, 1 weit weg: ohne grelle Fenster und Kanten)
void main(){
  vec3 n=normalize(cross(dFdx(vL),dFdy(vL))); if(dot(n,uCam-vW)<0.) n=-n;
  float z=vW.z/max(uH.x,1.), lim=uH.y*1.5; float on=step(z,lim);
  float scan=exp(-sq((z-lim)*9.))*step(uH.y,.999);
  float side=.62+.38*abs(dot(n,normalize(uCam-vW)));
  vec3 c=(uAcc*(abs(n.z)>.35?1.55:1.0)+vec3(.05,.0,.0))*side*(1.+.20*uH.z);
  if(abs(n.z)<.35){ vec2 tg=wall(n); vec2 q=vec2(dot(vL.xy,tg)/3.4,(vW.z-.5)/3.6), f=fract(q), fw=max(fwidth(q),1e-4);
    float a=(smoothstep(.2,.2+fw.x,f.x)-smoothstep(.8,.8+fw.x,f.x))*(smoothstep(.22,.22+fw.y,f.y)-smoothstep(.75,.75+fw.y,f.y));
    a=mix(a,.32,smoothstep(.4,1.,max(fw.x,fw.y))); c=mix(c,vec3(2.2,1.35,.85),a*step(hw(floor(q),0.,4),.55)*.85*(1.-.85*uH.w)); }
  c=mix(vec3(.03,.035,.07),c,on)+(uAcc*2.+.8)*scan;
  gl_FragColor=finish(c,vW);
}`, { uH, uO }, { side: THREE.DoubleSide });
const EDGE_VS = `attribute vec3 b; attribute vec2 k; uniform vec2 uPx; uniform float uWd; varying float vZ; varying vec3 vW;
void main(){ vW=mix(position,b,k.x); vZ=vW.z; vec4 A=projectionMatrix*viewMatrix*vec4(position,1.),B=projectionMatrix*viewMatrix*vec4(b,1.);
  vec2 d=normalize((B.xy/B.w-A.xy/A.w)*uPx+1e-6); gl_Position=mix(A,B,k.x); gl_Position.xy+=vec2(-d.y,d.x)*k.y*uWd/uPx*2.*gl_Position.w*.5; gl_Position.z-=.0002*gl_Position.w; }`;
const edge = (uH, o) => mat(EDGE_VS, `varying float vZ; varying vec3 vW; uniform vec4 uH; uniform float uAl; void main(){ float on=step(vZ/max(uH.x,1.),uH.y*1.5); gl_FragColor=vec4((vec3(1.,.62,.50)*1.5+uAcc)*on*uAl*(1.-.85*uH.w),1.); }`,
  { uH, uPx: { value: new THREE.Vector2(W, H) }, uWd: { value: 3.0 }, uAl: { value: o.al } }, { ...ADD, side: THREE.DoubleSide, depthTest: o.dt });
// Lichtstrahl: schießt vom Himmel auf die Venue, bleibt als Säule stehen (immer mindestens ein paar Pixel breit)
const mkBeam = un => mat(`attribute vec2 k; uniform vec4 uP; varying vec2 vK; varying float vZ;
void main(){ vK=k; vZ=k.y*uP.z; vec3 w=vec3(uP.xy,vZ); vec3 q=vec3(cameraPosition.xy-uP.xy,0.); vec3 r=normalize(vec3(-q.y,q.x,0.)); float d=-(viewMatrix*vec4(w,1.)).z;
  w+=r*k.x*max(18.,34.*d/2059.); gl_Position=projectionMatrix*viewMatrix*vec4(w,1.); }`, `
varying vec2 vK; varying float vZ; uniform vec4 uP; uniform vec2 uL; // uP.w Fall 0..1, uL.x Helligkeit, uL.y Blitz
void main(){ float s=vK.x, H=uP.z, q=uP.w, zh=H*(1.-q)*(1.-q), up=max(1.-vK.y,0.);
  float core=exp(-sq(s*9.)), glow=exp(-sq(s*3.0))*(1.-abs(s)), on=smoothstep(zh-H*.004,zh+H*.004,vZ);
  float flow=.78+.22*noise(vec2(vZ/(H*.035)-uT*5.,3.)), fall=q<1.?exp(-(vZ-zh)/(H*.30)):1.;
  vec3 c=(vec3(1.7,1.25,1.1)*core*(.75+uL.y)+uAcc*1.9*glow*(1.+uL.y*.8))*pow(up,1.25)*flow*on*fall;
  if(q<1.) c+=vec3(3.,2.,1.6)*exp(-sq((vZ-zh)/(H*.018)))*exp(-sq(s*4.));
  gl_FragColor=vec4(c*uL.x,1.); }`, un, { ...ADD, side: THREE.DoubleSide });
const beamGeo = new THREE.BufferGeometry(); beamGeo.setAttribute('position', new THREE.Float32BufferAttribute(new Float32Array(18), 3)); beamGeo.setAttribute('k', new THREE.Float32BufferAttribute([-1, 0, 1, 0, 1, 1, -1, 0, 1, 1, -1, 1], 2));
const ringMat = mat(`varying vec3 vW; varying vec2 vP; uniform vec4 uC; void main(){ vP=position.xy; vW=vec3(uC.xy+position.xy*uC.z*6.,.5); gl_Position=projectionMatrix*viewMatrix*vec4(vW,1.); }`, `
varying vec3 vW; varying vec2 vP; uniform vec4 uC; void main(){ float r=length(vP)*6., t=uC.w; vec3 c=vec3(0.);
  for(int i=0;i<3;i++){ float q=fract(t*.55+float(i)/3.); float R=1.+q*3.2; c+=uAcc*exp(-sq((r-R)/.055))*(1.-q)*(1.-q)*1.1; }
  c+=(uAcc*1.3+.10)*exp(-sq((r-1.12)/.022)); gl_FragColor=vec4(c*smoothstep(0.,.35,t),1.); }`, { uC: { value: new THREE.Vector4() } }, { ...ADD, side: THREE.DoubleSide });
// Flugwarnlichter auf Hochhäusern
const lampMat = mat(`attribute float r; uniform float uS; varying float vR; void main(){ vR=r; gl_Position=projectionMatrix*viewMatrix*vec4(position,1.); gl_PointSize=clamp(uS*5200./gl_Position.w,2.,20.); }`,
  `varying float vR; void main(){ float d=length(gl_PointCoord-.5)*2.; float b=.35+.65*smoothstep(.2,1.,sin(uT*3.6+vR*6.283)); gl_FragColor=vec4(vec3(2.6,.12,.07)*exp(-d*d*5.)*b,1.); }`, { uS: { value: 1 } }, ADD);

// Feuerwerk: jeder Funke ist ein Lichtstrich von seiner Stelle jetzt bis kurz davor; alles nur aus uT berechnet
const FIRE_VS = `attribute vec2 k; attribute vec4 c; attribute vec4 d; attribute vec4 q; attribute vec4 m; varying vec3 vC; varying vec2 vK; varying float vI; varying float vT;
float sq(float x){return x*x;} uniform float uT; uniform vec2 uPx; float hh(float p){p=fract(p*.1031);p*=p+33.33;p*=p+p;return fract(p);}
// c: Zündort + Zeit, d: Richtung/Versatz + Art (0 Funke, 1 Steigen, 2 Blitz), q: Farbe + Radius, m: Lebensdauer, Fall, Schweif, Zufall
vec3 at(float a){ float s=1.-exp(-a*3.4); return c.xyz+d.xyz*q.w*s-vec3(0.,0.,m.y*q.w*a*a); }
void main(){
  float a=uT-c.w; vK=k; vC=q.rgb; vI=0.; vT=0.; gl_Position=vec4(2.,2.,2.,1.);
  if(d.w>1.5){                                              // Blitz und leuchtender Rauch
    if(a<0.||a>1.6) return; vec4 p=projectionMatrix*viewMatrix*vec4(c.xyz,1.); if(p.w<30.) return;
    float r=q.w*(.55+.6*min(a*3.,1.)); p.xy+=k*r*vec2(projectionMatrix[0][0],projectionMatrix[1][1]); gl_Position=p; vI=1.35*exp(-a*9.)+.18*exp(-a*1.9); vT=2.; return; }
  vec3 A,B;
  if(d.w>.5){ float s=1.+a/m.x; if(s<0.||s>1.) return; float s0=max(0.,s-.16); vec3 g=vec3(c.xy+d.xy,0.);   // Rakete steigt
    A=mix(g,c.xyz,1.-sq(1.-s)); B=mix(g,c.xyz,1.-sq(1.-s0)); vI=1.1; vC=vec3(1.,.66,.30); }
  else { if(a<0.||a>m.x) return; A=at(a); B=at(max(0.,a-m.z)); float u=a/m.x; vI=(1.-smoothstep(.55,1.,u))*(2.6*exp(-a*2.2)+1.25);
    vC=mix(vec3(1.,.95,.85)*1.25,q.rgb,smoothstep(0.,.22,a)); if(m.w>1.) vI*=mix(1.,q.w<1.5?.65+.7*hh(m.w+floor(uT*15.)):step(.45,hh(m.w+floor(uT*24.)))*1.9,smoothstep(.25,.5,u)); }
  vec4 P=projectionMatrix*viewMatrix*vec4(A,1.),Q=projectionMatrix*viewMatrix*vec4(B,1.); if(min(P.w,Q.w)<25.){ vI=0.; return; }
  vec2 dir=(P.xy/P.w-Q.xy/Q.w)*uPx; float L=length(dir); dir=L>1e-3?dir/L:vec2(0.,1.); float wd=max(2.3,(d.w>.5?1.6:1.15)*2059./P.w)*(.35+.65*k.x); if(q.w<1.5&&d.w<.5){ wd=5.2; vI*=1.35; }   // q.w = 1: Funken der Jahreszahl, dicker
  vec4 r=mix(Q,P,k.x); r.xy+=(vec2(-dir.y,dir.x)*k.y+dir*(k.x*2.-1.)*.6)*wd/uPx*2.*r.w; gl_Position=r; vI*=min(1.,3000./P.w+.35); }`;
const fireMat = mat(FIRE_VS, `varying vec3 vC; varying vec2 vK; varying float vI; varying float vT;
void main(){ if(vT>1.){ float r=length(vK); gl_FragColor=vec4(vC*vI*sq(max(0.,1.-r))*1.3,1.); return; } float s=1.-abs(vK.y); gl_FragColor=vec4(vC*vI*2.1*s*(.10+.90*vK.x*vK.x),1.); }`,
  { uPx: { value: new THREE.Vector2(W, H) } }, { ...ADD, side: THREE.DoubleSide });
function fireworks(list) {
  const N = list.reduce((s, r) => s + r.n + 2, 0), K = [[0, -1], [0, 1], [1, -1], [1, -1], [0, 1], [1, 1]];
  const at = { k: [2], c: [4], d: [4], q: [4], m: [4] }; for (const n in at) at[n].push(new Float32Array(N * 6 * at[n][0])); let i = 0;
  const put = (c, d, q, m, corners) => { for (let j = 0; j < 6; j++, i++) { at.k[1].set(corners ? [K[j][0] * 2 - 1, K[j][1]] : K[j], i * 2); at.c[1].set(c, i * 4); at.d[1].set(d, i * 4); at.q[1].set(q, i * 4); at.m[1].set(m, i * 4); } };
  for (const r of list) {
    let z = r.s; const rnd = () => { z = (z + 0x6D2B79F5) | 0; let t = Math.imul(z ^ (z >>> 15), 1 | z); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
    const c = [...r.p, r.t], big = r.r > 70 || r.k === 'digit', R = r.k === 'digit' ? 70 : r.r;
    put(c, [0, 0, 0, 2], [...r.c, R * 1.5], [1.6, 0, 0, 0], true);
    put(c, [(rnd() - .5) * 40, (rnd() - .5) * 40, 0, 1], [1, .7, .3, 1], [r.up, 0, 0, 0]);
    const ax = [rnd() - .5, rnd() - .5, rnd() * .6 + .3], al = Math.hypot(...ax), u = ax.map(v => v / al), e1 = [u[1], -u[0], 0], l1 = Math.hypot(...e1) || 1; e1.forEach((v, j) => e1[j] = v / l1);
    const e2 = [u[1] * e1[2] - u[2] * e1[1], u[2] * e1[0] - u[0] * e1[2], u[0] * e1[1] - u[1] * e1[0]];
    for (let j = 0; j < r.n; j++) {
      let d, q = [...r.c, r.r], m = [big ? 1.5 + rnd() * .5 : .9 + rnd() * .4, .085, big ? .16 : .10, 0];
      if (r.k === 'digit') { d = r.g[j]; q = [...r.c, 1]; m = [r.l * (1 + rnd() * .1), 1.2, .05, 2 + rnd() * 900]; }
      else {
        const y = 1 - 2 * (j + .5) / r.n, a = j * 2.39996 + rnd() * .35, h = Math.sqrt(1 - y * y), v = .93 + rnd() * .14; d = [h * Math.cos(a) * v, h * Math.sin(a) * v, y * v];
        if (r.k === 'ring') { const b = j / r.n * 6.2832; d = u.map((_, x) => e1[x] * Math.cos(b) + e2[x] * Math.sin(b)); }
        if (r.k === 'willow') { m = [2.3 + rnd() * .7, .15, .50, 0]; d = d.map(x => x * (.55 + rnd() * .4)); }
        if (r.k === 'chrys') { m[2] = .34; if (j % 3 === 0) { q = [...r.c2, r.r]; d = d.map(x => x * .52); } }
        if (r.k === 'crackle') m[3] = 2 + rnd() * 900;
      }
      put(c, [...d, 0], q, m);
    }
  }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(i * 3), 3)); for (const n in at) g.setAttribute(n, new THREE.BufferAttribute(at[n][1], at[n][0]));
  for (const s of [scene, scR]) { const q = new THREE.Mesh(g, fireMat); q.frustumCulled = false; q.renderOrder = 8; s.add(q); }
}

// ---------- Nachbearbeitung ----------
const fsq = new THREE.Mesh(new THREE.PlaneGeometry(2, 2)); fsq.frustumCulled = false;
const FS_VS = `varying vec2 vU; void main(){ vU=position.xy*.5+.5; gl_Position=vec4(position.xy,0.,1.); }`;
const pass = (fs, un) => new THREE.ShaderMaterial({ uniforms: un, vertexShader: FS_VS, fragmentShader: 'precision highp float; varying vec2 vU;\n' + fs, depthTest: false, depthWrite: false });
// Überblick (tausende winzige Häuser): 4-fach-Glättung. Danach FXAA an den Kanten, halb so teuer; gewechselt wird im Sturzflug.
const mainRT = n => new THREE.WebGLRenderTarget(W, H, { type: THREE.HalfFloatType, samples: n }), RT4 = mainRT(CFG.msaa ?? 4), RT0 = mainRT(CFG.msaa ?? 0);
const rt = (k) => new THREE.WebGLRenderTarget(Math.round(W / k), Math.round(H / k), { type: THREE.HalfFloatType, depthBuffer: false });
const mbRT = rt(1), b1 = rt(4), b1b = rt(4), b2 = rt(12), b2b = rt(12);
const mbPass = pass(`uniform sampler2D tex; uniform mat4 uIV,uPV; uniform vec3 uC; uniform float uK;
void main(){ vec4 c=texture2D(tex,vU); vec4 q=uIV*vec4(vU*2.-1.,1.,1.); vec3 dir=normalize(q.xyz/q.w-uC); float d=max(c.a,.0002)*${FAR.toFixed(1)};
  vec4 p=uPV*vec4(uC+dir*d,1.); vec2 v=(vU-(p.xy/p.w*.5+.5))*uK; float L=length(v); if(L>.09) v*=.09/L;
  if(L<.0012){ gl_FragColor=c; return; }
  float j=fract(52.9829189*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715)))); vec3 s=vec3(0.); for(int i=0;i<12;i++){ s+=min(texture2D(tex,vU+v*((float(i)+j)/12.-.5)).rgb,vec3(6.)); } gl_FragColor=vec4(s/12.,c.a); }`,
  { tex: { value: null }, uIV: { value: new THREE.Matrix4() }, uPV: { value: new THREE.Matrix4() }, uC: { value: new THREE.Vector3() }, uK: { value: CFG.blur ?? .42 } });
const brPass = pass(`uniform sampler2D tex; uniform vec2 px; uniform float th; void main(){ vec3 s=vec3(0.); for(int i=-1;i<=2;i++)for(int j=-1;j<=2;j++){ vec3 c=min(texture2D(tex,vU+(vec2(i,j)-.5)*px).rgb,vec3(5.)); s+=c*smoothstep(th,th+.55,max(c.r,max(c.g,c.b))); } gl_FragColor=vec4(s/16.,1.); }`, { tex: { value: null }, px: { value: new THREE.Vector2(1 / W, 1 / H) }, th: { value: .55 } });
const blPass = pass(`uniform sampler2D tex; uniform vec2 d; void main(){ vec3 s=texture2D(tex,vU).rgb*.196; float w[4]; w[0]=.175; w[1]=.121; w[2]=.065; w[3]=.027; for(int i=0;i<4;i++){ vec2 o=d*(float(i)+1.)*1.35; s+=(texture2D(tex,vU+o).rgb+texture2D(tex,vU-o).rgb)*w[i]; } gl_FragColor=vec4(s,1.); }`, { tex: { value: null }, d: { value: new THREE.Vector2() } });
const outPass = pass(`uniform sampler2D tex,ba,bb; uniform float uE;
void main(){ vec3 c=texture2D(tex,vU).rgb+texture2D(ba,vU).rgb*.50+texture2D(bb,vU).rgb*.55; c*=uE;
  c=(c*(2.51*c+.03))/(c*(2.43*c+.59)+.14); float l=dot(c,vec3(.2126,.7152,.0722)); c=mix(vec3(l),c,1.12);
  vec2 q=(vU-.5)*vec2(.9,1.); c*=1.-dot(q,q)*.62; c=pow(clamp(c,0.,1.),vec3(1./2.2)); gl_FragColor=vec4(c,1.); }`, { tex: { value: null }, ba: { value: null }, bb: { value: null }, uE: { value: CFG.exposure || .80 } });

// Kantenglättung im fertigen Bild (FXAA): halb so teuer wie 4-fach-Abtastung (msaa).
// Nur an Tiefensprüngen (Gebäudekanten) – sonst bekommen kleine helle Fenster x-förmige Artefakte.
const fxRT = new THREE.WebGLRenderTarget(W, H, { depthBuffer: false });
const fxPass = pass(`uniform sampler2D tex,dep; uniform vec2 px; float D(float x,float y){ return texture2D(dep,vU+vec2(x,y)*px).a; } float L(vec3 c){ return dot(c,vec3(.299,.587,.114)); }
void main(){ vec3 M=texture2D(tex,vU).rgb; float d0=D(0.,0.), e=max(abs(D(1.,0.)+D(-1.,0.)-2.*d0),abs(D(0.,1.)+D(0.,-1.)-2.*d0)); if(e<d0*.012){ gl_FragColor=vec4(M,1.); return; }
  float nw=L(texture2D(tex,vU+vec2(-1.,-1.)*px).rgb),ne=L(texture2D(tex,vU+vec2(1.,-1.)*px).rgb),sw=L(texture2D(tex,vU+vec2(-1.,1.)*px).rgb),se=L(texture2D(tex,vU+vec2(1.,1.)*px).rgb),m=L(M);
  float lo=min(m,min(min(nw,ne),min(sw,se))),hi=max(m,max(max(nw,ne),max(sw,se))); if(hi-lo<max(.03,hi*.10)){ gl_FragColor=vec4(M,1.); return; }
  vec2 d=vec2(-((nw+ne)-(sw+se)),(nw+sw)-(ne+se)); float q=max((nw+ne+sw+se)*.03125,.0078); d=clamp(d/(min(abs(d.x),abs(d.y))+q),-4.,4.)*px;
  vec3 a=.5*(texture2D(tex,vU+d*(1./3.-.5)).rgb+texture2D(tex,vU+d*(2./3.-.5)).rgb), b=a*.5+.25*(texture2D(tex,vU-d*.5).rgb+texture2D(tex,vU+d*.5).rgb); float lb=L(b); gl_FragColor=vec4(lb<lo||lb>hi?a:b,1.); }`, { tex: { value: null }, dep: { value: null }, px: { value: new THREE.Vector2(1 / W, 1 / H) } });

// ---------- Laden ----------
const renderer = new THREE.WebGLRenderer({ canvas: document.getElementById('city'), antialias: false, preserveDrawingBuffer: true, powerPreference: 'high-performance' });
renderer.setSize(W, H, false); renderer.autoClear = false; renderer.info.autoReset = false; renderer.outputColorSpace = THREE.LinearSRGBColorSpace;
const scene = new THREE.Scene(), scR = new THREE.Scene(), scP = new THREE.Scene(); scP.add(fsq);
const cam = new THREE.PerspectiveCamera(CFG.fov, W / H, 8, FAR), camR = cam.clone(), camP = cam.clone(), camO = new THREE.Camera();
const get = async (u, t) => (await fetch(u))[t]();
const tiles = [], trees = []; let venues = [], extra = null;

async function load() {
  const [cj, cb, gj, gb] = await Promise.all([get('city.json', 'json'), get('city.bin', 'arrayBuffer'), get('ground.json', 'json'), get('ground.bin', 'arrayBuffer')]);
  const sky = new THREE.Mesh(new THREE.SphereGeometry(1, 32, 24), skyMat); sky.frustumCulled = false; sky.renderOrder = -10; scene.add(sky);
  const skyR = sky.clone(); scR.add(skyR);
  const base = new THREE.BufferGeometry(); base.setAttribute('p', new THREE.BufferAttribute(new Float32Array([-4e4, -4e4, 4e4, -4e4, 4e4, 4e4, -4e4, -4e4, 4e4, 4e4, -4e4, 4e4]), 2));
  base.setDrawRange(0, 6); const bm = new THREE.Mesh(base, baseMat); bm.frustumCulled = false; bm.renderOrder = -9; scene.add(bm);
  for (const [name, m, ro] of [['green', greenMat, -8], ['water', waterMat, -7], ['roads', roadMat, -6]]) {
    const g = gj[name], a = new Float32Array(gb, g.o, g.n * g.c), ib = new THREE.InterleavedBuffer(a, g.c);
    for (const [o, n, x0, y0, x1, y1] of g.tiles) {
      const geo = new THREE.BufferGeometry(); geo.setAttribute('p', new THREE.InterleavedBufferAttribute(ib, 2, 0)); if (g.c > 2) geo.setAttribute('q', new THREE.InterleavedBufferAttribute(ib, 4, 2));
      geo.setDrawRange(o, n); geo.boundingSphere = new THREE.Sphere(new THREE.Vector3((x0 + x1) / 2, (y0 + y1) / 2, 0), Math.hypot(x1 - x0, y1 - y0) / 2);
      const q = new THREE.Mesh(geo, m); q.renderOrder = ro; scene.add(q); if (name === 'water') q.userData.water = true;
    }
  }
  for (const t of cj.tiles) {
    const pa = new THREE.BufferAttribute(new Int16Array(cb, t.o, t.v * 4), 4), ix = new THREE.BufferAttribute(new Uint32Array(cb, t.o + t.v * 8, t.i), 1);
    const geo = new THREE.BufferGeometry(); geo.setAttribute('p', pa); geo.setIndex(ix);
    geo.boundingSphere = new THREE.Sphere(new THREE.Vector3(0, 0, t.h * 5), Math.hypot(7600, 7600, t.h * 5));
    const m = new THREE.Mesh(geo, buildingMat); m.position.set(t.x, t.y, 0); m.scale.setScalar(.1); m.matrixAutoUpdate = false; m.updateMatrix(); m.updateMatrixWorld(); m.renderOrder = 1;
    scene.add(m);
    const g2 = new THREE.BufferGeometry(); g2.setAttribute('p', pa); g2.setIndex(ix); g2.boundingSphere = geo.boundingSphere; g2.setDrawRange(0, t.lod[2]);
    const m2 = new THREE.Mesh(g2, buildingMat); m2.matrixAutoUpdate = false; m2.matrix.copy(m.matrix); m2.matrixWorld.copy(m.matrix); scR.add(m2);
    tiles.push({ m, m2, t });
  }
  const tj = await get('trees.json', 'json').catch(() => null);
  if (tj) { const ti = new Int16Array(await get('trees.bin', 'arrayBuffer')), ta = Float32Array.from(ti, v => v * .5), ico = new THREE.IcosahedronGeometry(1, 0);
    for (const [o, n, cx, cy] of tj) { const g = new THREE.InstancedBufferGeometry(); g.setAttribute('position', ico.attributes.position); g.setAttribute('tr', new THREE.InstancedBufferAttribute(ta.subarray(o * 3, (o + n) * 3), 3)); g.instanceCount = n;
      g.boundingSphere = new THREE.Sphere(new THREE.Vector3(cx, cy, 5), 370); const q = new THREE.Mesh(g, treeMat); q.renderOrder = 1; scene.add(q); trees.push([q, cx, cy, n]); } }
  venues = CFG.venues.map(v => {      // Gebäude der Venue als eigenes Netz + Kanten
    const pos = []; for (const [ti, i0, n] of v.parts) { const { t } = tiles[ti], P = new Int16Array(cb, t.o, t.v * 4), I = new Uint32Array(cb, t.o + t.v * 8, t.i);
      for (let k = i0; k < i0 + n; k++) { const j = I[k] * 4; pos.push(P[j] * .1 + t.x, P[j + 1] * .1 + t.y, P[j + 2] * .1); } }
    const grp = new THREE.Group(); grp.visible = false; scene.add(grp);
    const uH = { value: new THREE.Vector4(v.h, 0, 0, 0) };
    const ring = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), ringMat); ring.frustumCulled = false; ring.renderOrder = 3; grp.add(ring);
    let beam = null; if (v.tb != null) { const un = { uP: { value: new THREE.Vector4(v.ax ?? v.x, v.ay ?? v.y, CFG.beamH || 2500, 0) }, uL: { value: new THREE.Vector2() } }; beam = new THREE.Mesh(beamGeo, mkBeam(un)); beam.userData.un = un; beam.visible = false; beam.frustumCulled = false; beam.renderOrder = 7; scene.add(beam); }
    if (pos.length) {
      const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
      const mm = new THREE.Mesh(g, mkVenue(uH, { value: new THREE.Vector2(v.x, v.y) })); mm.frustumCulled = false; mm.renderOrder = 2; grp.add(mm);
      const e = new THREE.EdgesGeometry(g, 28).attributes.position.array, A = [], B = [], K = [];
      for (let i = 0; i < e.length; i += 6) for (const [x, y] of [[0, -1], [0, 1], [1, -1], [1, -1], [0, 1], [1, 1]]) { A.push(e[i], e[i + 1], e[i + 2]); B.push(e[i + 3], e[i + 4], e[i + 5]); K.push(x, y); }
      const eg = new THREE.BufferGeometry(); eg.setAttribute('position', new THREE.Float32BufferAttribute(A, 3)); eg.setAttribute('b', new THREE.Float32BufferAttribute(B, 3)); eg.setAttribute('k', new THREE.Float32BufferAttribute(K, 2));
      for (const mt of [edge(uH, { al: .75, dt: true }), edge(uH, { al: .05, dt: false })]) { const q = new THREE.Mesh(eg, mt); q.frustumCulled = false; q.renderOrder = 5; grp.add(q); }
    }
    return { ...v, grp, ring, beam, uH };
  });
  const lp = new THREE.BufferGeometry(); lp.setAttribute('position', new THREE.Float32BufferAttribute(CFG.lamps.flat(), 3)); lp.setAttribute('r', new THREE.Float32BufferAttribute(CFG.lamps.map((_, i) => (i * .37) % 1), 1));
  if (CFG.fire) fireworks(CFG.fire);
  const pts = new THREE.Points(lp, lampMat); pts.frustumCulled = false; pts.renderOrder = 6; scene.add(pts);
  if (window.cityExtra) extra = window.cityExtra({ THREE, scene, scR, mat, ADD, U });      // Zusatz-Szene (efa/szenen3d), in den Karten-Reels ungenutzt
}

// ---------- Kamera: vorberechnete Fahrt (je Bild Position + Ziel) ----------
function camAt(t, c) {
  const F = CFG.path, k = Math.min(Math.max(t * CFG.fps, 0), F.length - 1.0001), i = Math.floor(k), f = k - i, a = F[i], b = F[i + 1] || a, l = j => a[j] + (b[j] - a[j]) * f;
  c.up.set(0, 0, 1); c.position.set(l(0), l(1), l(2)); c.lookAt(l(3), l(4), l(5)); c.updateMatrixWorld();
  c.updateProjectionMatrix(); c.projectionMatrix.elements[9] = CFG.shift; c.projectionMatrixInverse.copy(c.projectionMatrix).invert();
  return [l(3), l(4), l(5)];
}
const blit = (m, target) => { fsq.material = m; renderer.setRenderTarget(target); renderer.render(scP, camO); };
const v3 = new THREE.Vector3(), fr = new THREE.Frustum(), pm = new THREE.Matrix4();
window.cityStats = {};

window.cityRender = function (t) {
  const tg = camAt(t, cam); U.uT.value = t; U.uCam.value.copy(cam.position);
  // aktive Venue
  const c01 = x => Math.min(1, Math.max(0, x)), sm = (a, b, x) => { const q = c01((x - a) / (b - a)); return q * q * (3 - 2 * q); };
  let act = null, nb = 0; for (const v of venues) {
    const here = t >= v.t0 && t < v.t1, lit = v.tb != null && t >= v.tb && t < v.t1; v.grp.visible = here || lit; v.ring.visible = here; if (here) act = v;
    const on = lit ? c01((t - v.tb) / .3) : c01((t - v.t0) / v.rise); v.uH.value.set(v.h, 1 - Math.pow(1 - on, 3), .5 + .5 * Math.sin((t - v.t0) * 5), sm(900, 2200, Math.hypot(v.x - cam.position.x, v.y - cam.position.y, cam.position.z)));
    if (!v.beam) continue;                                  // Einschlag; danach leiser als Wegweiser, bis die Kamera ankommt
    const s = t - v.tb, gone = sm(v.t0 - .25, v.t0 + .25, t), L = (1 + 1.6 * Math.exp(-Math.max(s, 0) * 6)) * (1 - .62 * sm(CFG.ovEnd, CFG.ovEnd + .9, t)) * (1 - gone);
    v.beam.visible = s > -CFG.fall && gone < 1; v.beam.userData.un.uP.value.w = c01(1 + s / CFG.fall); v.beam.userData.un.uL.value.set(L, s > 0 ? Math.exp(-s * 7) : 0);
    const wl = s > 0 ? 1 - sm(CFG.ovEnd, CFG.ovEnd + .8, t) : 0; if (wl > 0 && nb < 8) U.uB.value[nb++].set(v.x, v.y, s, wl);
  }
  U.uBn.value = nb; U.uFog.value = 1 + 2.2 * (1 - sm(CFG.ovEnd - .2, CFG.ovEnd + .8, t));   // Überblick: klare Luft
  if (act) {
    const on = Math.min(1, Math.max(0, (t - act.t0) / act.rise)), off = Math.min(1, Math.max(0, (act.t1 - t) / .3)), e = 1 - Math.pow(1 - on, 3);
    U.uV.value.set(act.x, act.y, Math.max(26, act.r), e * off * 1.0); ringMat.uniforms.uC.value.set(act.x, act.y, Math.max(16, act.r), t - act.t0);
  } else U.uV.value.w = 0;
  if (CFG.fire) {                                           // die hellsten Raketen beleuchten Stadt und Himmel
    const L = []; let g = [0, 0, 0];
    for (const r of CFG.fire) { const a = t - r.t; if (a < 0 || a > 2.2) continue; const R = r.k === 'digit' ? 90 : r.r, d = Math.hypot(r.p[0] - cam.position.x, r.p[1] - cam.position.y, r.p[2] - cam.position.z), e = (1.5 * Math.exp(-a * 6) + .75 * Math.exp(-a * 1.7)) * Math.min(1, R / 90);
      L.push([e / (1 + (d / 2500) ** 2), r, e, R]); for (let j = 0; j < 3; j++) g[j] += r.c[j] * e * .010 / (1 + (d / 3000) ** 2); }
    L.sort((a, b) => b[0] - a[0]); U.uFn.value = Math.min(6, L.length); L.slice(0, 6).forEach(([, r, e, R], i) => { U.uF.value[i].set(...r.p, Math.max(120, R * 1.7)); U.uFc.value[i].set(...r.c.map(v => v * e * .55)); });
    U.uGlow.value.set(...g.map(v => Math.min(v, .10)));
  }
  if (extra) extra(t, cam);
  // Die Karte ist immer vollständig (Carl, 30.12.2026): alle Gebäude in jeder Entfernung, nichts verschwindet oder taucht beim Anflug auf.
  // Nur Bäume enden dort, wo sie kaum einen Bildpunkt groß sind (ab 3 km), und das weich.
  for (const { m, m2, t: ti } of tiles) { const d = Math.hypot(ti.x - cam.position.x, ti.y - cam.position.y, cam.position.z) - 700; m.visible = d < 24000; m2.visible = d < 6000; }
  for (const [q, cx, cy] of trees) q.visible = Math.hypot(cx - cam.position.x, cy - cam.position.y, cam.position.z) - 350 < 4200;
  renderer.info.reset();
  // Spiegelung im Main
  pm.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse); fr.setFromProjectionMatrix(pm);
  let water = false; scene.children.forEach(o => { if (o.userData.water && fr.intersectsSphere(o.geometry.boundingSphere)) water = true; });
  if (water && CFG.reflect !== false) {
    camR.fov = cam.fov; camR.position.set(cam.position.x, cam.position.y, -cam.position.z); camR.up.set(0, 0, -1); camR.lookAt(tg[0], tg[1], -tg[2]); camR.updateMatrixWorld();
    camR.updateProjectionMatrix(); camR.projectionMatrix.elements[9] = CFG.shift; camR.projectionMatrixInverse.copy(camR.projectionMatrix).invert();
    waterMat.uniforms.uVP2.value.multiplyMatrices(camR.projectionMatrix, camR.matrixWorldInverse);
    renderer.setRenderTarget(reflRT); renderer.setClearColor(0x050914, 1); renderer.clear(); renderer.render(scR, camR);
  }
  const fine = t < CFG.ovEnd + .3, main = fine ? RT4 : RT0, fxaa = CFG.fxaa ?? (!fine && CFG.msaa == null);
  renderer.setRenderTarget(main); renderer.setClearColor(0x0a1024, 1); renderer.clear(); renderer.render(scene, cam);
  window.cityStats = { tris: renderer.info.render.triangles, calls: renderer.info.render.calls, water };
  // Bewegungsunschärfe aus der Kamerabewegung
  camAt(t - 1 / CFG.fps, camP); mbPass.uniforms.tex.value = main.texture; mbPass.uniforms.uC.value.copy(cam.position);
  mbPass.uniforms.uIV.value.copy(pm).invert(); mbPass.uniforms.uPV.value.multiplyMatrices(camP.projectionMatrix, camP.matrixWorldInverse); blit(mbPass, mbRT);
  brPass.uniforms.tex.value = mbRT.texture; blit(brPass, b1);
  const blur = (a, b, n) => { for (let i = 0; i < n; i++) { blPass.uniforms.tex.value = a.texture; blPass.uniforms.d.value.set(1 / a.width, 0); blit(blPass, b); blPass.uniforms.tex.value = b.texture; blPass.uniforms.d.value.set(0, 1 / a.height); blit(blPass, a); } };
  blur(b1, b1b, 1); blPass.uniforms.tex.value = b1.texture; blPass.uniforms.d.value.set(1 / b1.width, 0); blit(blPass, b2); blur(b2, b2b, 2);
  outPass.uniforms.tex.value = mbRT.texture; outPass.uniforms.ba.value = b1.texture; outPass.uniforms.bb.value = b2.texture; blit(outPass, fxaa ? fxRT : null);
  if (fxaa) { fxPass.uniforms.tex.value = fxRT.texture; fxPass.uniforms.dep.value = mbRT.texture; blit(fxPass, null); }
  // Ankerpunkte der Venues im Bild (für Strich und Schild)
  const P = (x, y, z) => { v3.set(x, y, z).applyMatrix4(cam.matrixWorldInverse); const b = v3.z > -1; v3.applyMatrix4(cam.projectionMatrix); return [(v3.x * .5 + .5) * W, (.5 - v3.y * .5) * H, b]; };
  return venues.map(v => ({ top: P(v.ax ?? v.x, v.ay ?? v.y, v.h), low: v.box ? Math.max(...[[0, 1], [2, 1], [2, 3], [0, 3]].map(([a, b]) => P(v.box[a], v.box[b], 0)[1])) : P(v.x, v.y, 0)[1] + 20 }));
};
window.cityReady = load().then(() => { window.cityRender(0); renderer.getContext().finish(); return true; });
