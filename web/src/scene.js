// The glass receipt. mount(canvas, {mode: "hero" | "call"}) returns {rows, glow, view}.
import * as T from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { Reflector } from "three/addons/objects/Reflector.js";
import { EffectComposer } from "three/addons/postprocessing/EffectComposer.js";
import { RenderPass } from "three/addons/postprocessing/RenderPass.js";
import { UnrealBloomPass } from "three/addons/postprocessing/UnrealBloomPass.js";
import { OutputPass } from "three/addons/postprocessing/OutputPass.js";
import { mergeVertices } from "three/addons/utils/BufferGeometryUtils.js";
import hand from "./right.glb";

const W = 1.9, H = 2.9, ROWS = 6, BLUE = new T.Color(0.16, 0.5, 1);
const NOISE = `float h21(vec2 p){p=fract(p*vec2(123.34,456.21));p+=dot(p,p+45.32);return fract(p.x*p.y);}
float vn(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h21(i),h21(i+vec2(1,0)),f.x),mix(h21(i+vec2(0,1)),h21(i+1.),f.x),f.y);}
float fbm(vec2 p){float a=.5,s=0.;for(int i=0;i<5;i++){s+=a*vn(p);p=p*2.03+17.;a*=.5;}return s;}`;

// A dark studio with long softboxes. Metal and glass are only as good as what they reflect.
function studio(renderer) {
  const s = new T.Scene(), box = (c, k, w, h, x, y, z) => { const m = new T.Mesh(new T.PlaneGeometry(w, h), new T.MeshBasicMaterial({ color: new T.Color(...c).multiplyScalar(k), side: T.DoubleSide })); m.position.set(x, y, z); m.lookAt(0, 0, 0); s.add(m); };
  s.background = new T.Color(0.004, 0.007, 0.013);
  box([1, 1, 1], 9, 9, 1.1, 0, 7, 2); box([0.75, 0.88, 1], 5, 1, 9, -8, 1, 3); box([0.75, 0.88, 1], 6, 0.7, 8, 8, 2, 2);
  box([0.1, 0.4, 1], 7, 5, 2.4, 0, -6, 1); box([0.1, 0.45, 1], 5, 2.5, 6, 5, 0, -7); box([0.6, 0.8, 1], 2.5, 7, 0.4, -2, 3, 8);
  const p = new T.PMREMGenerator(renderer), t = p.fromScene(s, 0.012).texture; p.dispose(); return t;
}

// Fine scratches and smudges, painted once by code.
function wear(size = 512) {
  const c = Object.assign(document.createElement("canvas"), { width: size, height: size }), x = c.getContext("2d"); let r = 7; const rnd = () => (r = (r * 16807) % 2147483647) / 2147483647;
  x.fillStyle = "#777"; x.fillRect(0, 0, size, size);
  for (let i = 0; i < 60; i++) { const a = rnd() * size, b = rnd() * size, q = 30 + rnd() * 90, g = x.createRadialGradient(a, b, 0, a, b, q); g.addColorStop(0, `rgba(${rnd() > 0.5 ? "255,255,255" : "0,0,0"},.10)`); g.addColorStop(1, "rgba(0,0,0,0)"); x.fillStyle = g; x.fillRect(0, 0, size, size); }
  for (let i = 0; i < 420; i++) { const a = rnd() * size, b = rnd() * size, l = 8 + rnd() * 60, d = rnd() * 6.28; x.strokeStyle = `rgba(255,255,255,${0.05 + rnd() * 0.16})`; x.lineWidth = 0.6; x.beginPath(); x.moveTo(a, b); x.lineTo(a + Math.cos(d) * l, b + Math.sin(d) * l); x.stroke(); }
  const t = new T.CanvasTexture(c); t.wrapS = t.wrapT = T.RepeatWrapping; t.anisotropy = 4; return t;
}

function receiptShape(w = W, h = H, r = 0.16, teeth = 9) {
  const s = new T.Shape(), x = w / 2, y = h / 2, t = w / teeth; s.moveTo(-x, -y); s.lineTo(-x, y - r); s.quadraticCurveTo(-x, y, -x + r, y); s.lineTo(x - r, y); s.quadraticCurveTo(x, y, x, y - r); s.lineTo(x, -y);
  for (let i = 0; i < teeth; i++) { s.lineTo(x - (i + 0.5) * t, -y + t * 0.62); s.lineTo(x - (i + 1) * t, -y); }
  return s;
}

function receipt(scratches) {
  const g = new T.Group(), shape = receiptShape();
  const body = new T.ExtrudeGeometry(shape, { depth: 0.16, bevelEnabled: true, bevelThickness: 0.05, bevelSize: 0.05, bevelSegments: 5, curveSegments: 14 }); body.translate(0, 0, -0.08);
  const glass = new T.Mesh(body, new T.MeshPhysicalMaterial({ color: 0xcfe4ff, metalness: 0, roughness: 0.13, roughnessMap: scratches, transmission: 1, thickness: 0.7, ior: 1.46, attenuationColor: new T.Color(0.1, 0.44, 1), attenuationDistance: 0.7, clearcoat: 0.35, clearcoatRoughness: 0.1, iridescence: 0.12, iridescenceIOR: 1.3, specularIntensity: 1, envMapIntensity: 0.35 }));
  body.attributes.uv.array.forEach((v, i, a) => (a[i] = v * 0.4)); glass.castShadow = true;
  // A lit sheet inside the glass: this is what the glass bends.
  const core = new T.Mesh(new T.ShapeGeometry(receiptShape(W * 0.9, H * 0.94, 0.1), 10), new T.ShaderMaterial({ uniforms: { glow: { value: 1 }, time: { value: 0 }, name: { value: null }, back: { value: new T.Matrix4() }, show: { value: 0 } }, side: T.DoubleSide,
    vertexShader: "varying vec2 p;varying vec3 v,w;void main(){p=position.xy;w=(modelMatrix*vec4(position,1.)).xyz;v=(inverse(modelMatrix)*vec4(cameraPosition,1.)).xyz-position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}",
    fragmentShader: NOISE + `varying vec2 p;varying vec3 v,w;uniform float glow,time,show;uniform sampler2D name;uniform mat4 back;void main(){vec2 d=-v.xy/max(v.z,.2);vec3 c=vec3(.002,.008,.03);
      for(int i=0;i<5;i++){float z=.12+.3*float(i);vec2 q=p+d*z;float m=fbm(q*(1.3+.35*float(i))+vec2(float(i)*7.+time*.03,-time*.05)),vein=pow(1.-abs(2.*m-1.),9.),e=smoothstep(.45,1.5,length(q*vec2(1.35,.8)));c+=(vec3(.004,.07,.28)*e*(.5+m)+vec3(.06,.38,1.)*vein*.34)*exp(-z*1.5)*.6;}
      // The letter behind the glass, found by following the view ray on to the sheet.
      if(show>0.){vec3 e=(back*vec4(cameraPosition,1.)).xyz,h=(back*vec4(w,1.)).xyz,r=h-e;vec2 q=(e-r*e.z/r.z).xy;q+=(fbm(p*2.2)-.5)*.02;vec2 t=vec2(q.x+.5,q.y*2.+.5);if(h.z>0.&&all(greaterThan(t,vec2(0.)))&&all(lessThan(t,vec2(1.))))c+=vec3(.16,.42,.95)*texture2D(name,t).a*show;}
      gl_FragColor=vec4(c*(.35+.75*glow),1.);}` }));
  core.position.z = -0.02;
  const canvas = Object.assign(document.createElement("canvas"), { width: 760, height: 1160 }), ink = new T.CanvasTexture(canvas); ink.anisotropy = 8; ink.colorSpace = T.NoColorSpace;
  const lit = new Float32Array(ROWS), print = new T.Mesh(new T.PlaneGeometry(W, H), new T.ShaderMaterial({ uniforms: { ink: { value: ink }, lit: { value: lit }, time: { value: 0 } }, transparent: true, depthWrite: false, blending: T.AdditiveBlending,
    vertexShader: "varying vec2 u;void main(){u=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}",
    fragmentShader: `varying vec2 u;uniform sampler2D ink;uniform float lit[${ROWS}];void main(){vec4 t=texture2D(ink,u);float y=(1.-u.y-.225)/.105;float l=1.;if(y>=0.&&y<${ROWS}.){int r=int(y);for(int i=0;i<${ROWS};i++)if(i==r)l=.16+1.1*lit[i];}
      vec3 blue=vec3(.62,.84,1.),amber=vec3(1.,.62,.18);gl_FragColor=vec4((blue*t.r+amber*t.g)*l,1.);}` }));
  print.position.z = 0.137; print.renderOrder = 3;
  const edge = new T.Mesh(new T.TubeGeometry(new T.CatmullRomCurve3(receiptShape(W + 0.08, H + 0.08).getSpacedPoints(420).map((q) => new T.Vector3(q.x, q.y, 0)), true, "catmullrom", 0.01), 900, 0.008, 6, true), new T.MeshBasicMaterial({ color: new T.Color(0.25, 0.75, 2.6) }));
  g.add(core, glass, print, edge);
  const want = new Float32Array(ROWS); let last = "";
  function rows(list, on = list.length) { // [{text, value, open}]: "open" means not proven, drawn in amber
    const k = JSON.stringify(list); list = list.slice(0, ROWS); want.fill(0); for (let i = 0; i < Math.min(on, list.length); i++) want[i] = 1; if (k === last) return; last = k;
    const x = canvas.getContext("2d"), f = '"Anek Devanagari","Nirmala UI",sans-serif'; x.fillStyle = "#000"; x.fillRect(0, 0, 760, 1160); x.textBaseline = "middle";
    x.fillStyle = "#f00"; x.font = `650 82px ${f}`; x.fillText("सबूत", 74, 136); x.fillRect(74, 224, 612, 3);
    list.forEach((r, i) => { const y = 1160 * (0.225 + 0.105 * (i + 0.5)); x.fillStyle = r.open ? "#0f0" : "#f00"; x.font = `450 40px ${f}`; x.textAlign = "left"; x.fillText(r.text, 74, y, 330); x.font = `650 44px ${f}`; x.textAlign = "right"; x.fillText(r.value || "", 686, y, 270); x.textAlign = "left"; x.globalAlpha = 0.35; x.fillRect(74, y + 58, 612, 2); x.globalAlpha = 1; });
    ink.needsUpdate = true;
  }
  return { g, core, rows, redraw() { const l = JSON.parse(last || "[]"), n = want.reduce((a, b) => a + b, 0); last = ""; rows(l, n); }, step(dt, t, glow) { for (let i = 0; i < ROWS; i++) lit[i] += (want[i] - lit[i]) * (1 - Math.exp(-dt * 5)); core.material.uniforms.time.value = t; core.material.uniforms.glow.value = glow; edge.material.color.setRGB(0.12 * glow, 0.4 * glow, 1.1 * glow); } };
}

// The name stands in the scene as a matte sheet, so glass and fingers pass in front of it and behind it.
function word() {
  const c = Object.assign(document.createElement("canvas"), { width: 2048, height: 1024 }), t = new T.CanvasTexture(c); t.anisotropy = 8; t.colorSpace = T.SRGBColorSpace;
  const draw = () => { const x = c.getContext("2d"); x.clearRect(0, 0, 2048, 1024); x.fillStyle = "#fff"; x.textAlign = "center"; let z = 1000; do { z -= 20; x.font = `800 ${z}px "Anek Devanagari","Nirmala UI",sans-serif`; } while (x.measureText("सबूत").width > 1980); const m = x.measureText("सबूत"); x.fillText("सबूत", 1024, 512 + (m.actualBoundingBoxAscent - m.actualBoundingBoxDescent) / 2); t.needsUpdate = true; }; draw();
  const m = new T.Mesh(new T.PlaneGeometry(1, 0.5), new T.MeshBasicMaterial({ map: t, color: 0xdde8f4, transparent: true, depthWrite: false })); m.renderOrder = 2; return { m, draw };
}

// Splits every triangle in four, then relaxes the surface. The second, negative pass keeps the fingers from thinning.
function refine(pos, tri, passes) {
  const P = Array.from(pos), F = [], mid = new Map(), half = (a, b) => { const k = a < b ? a * 1e6 + b : b * 1e6 + a; let i = mid.get(k); if (i === undefined) { i = P.length / 3; for (let c = 0; c < 3; c++) P.push((P[a * 3 + c] + P[b * 3 + c]) / 2); mid.set(k, i); } return i; };
  for (let i = 0; i < tri.length; i += 3) { const [a, b, c] = [tri[i], tri[i + 1], tri[i + 2]], x = half(a, b), y = half(b, c), z = half(c, a); F.push(a, x, z, x, b, y, z, y, c, x, y, z); }
  const n = P.length / 3; let A = new Float32Array(P), B = new Float32Array(n * 3); const deg = new Uint16Array(n); for (let i = 0; i < F.length; i += 3) for (const v of [F[i], F[i + 1], F[i + 2]]) deg[v] += 2;
  for (let k = 0; k < passes * 2; k++) { const l = k % 2 ? -0.53 : 0.5; B.fill(0); for (let i = 0; i < F.length; i += 3) for (let e = 0; e < 3; e++) { const a = F[i + e] * 3, b = F[i + ((e + 1) % 3)] * 3; for (let c = 0; c < 3; c++) { B[a + c] += A[b + c]; B[b + c] += A[a + c]; } } for (let v = 0; v < n; v++) for (let c = 0; c < 3; c++) B[v * 3 + c] = A[v * 3 + c] + l * (B[v * 3 + c] / deg[v] - A[v * 3 + c]); [A, B] = [B, A]; }
  return [A, F];
}

// The open hand model has 1,360 points. It is posed finger by finger, then subdivided until chrome reflects cleanly on it.
function poser(gltf) {
  let m; gltf.scene.traverse((o) => { if (o.isSkinnedMesh) m = o; });
  const names = m.skeleton.bones.map((b) => b.name), at = m.skeleton.boneInverses.map((i) => new T.Vector3().setFromMatrixPosition(i.clone().invert())), pos = m.geometry.attributes.position, si = m.geometry.attributes.skinIndex, sw = m.geometry.attributes.skinWeight;
  return (pose) => {
    const M = names.map(() => new T.Matrix4());
    for (const [finger, bends] of Object.entries(pose)) {
      const acc = new T.Matrix4(), chain = finger === "thumb" ? ["metacarpal", "phalanx-proximal", "phalanx-distal", "tip"] : ["phalanx-proximal", "phalanx-intermediate", "phalanx-distal", "tip"];
      chain.forEach((j, i) => { const b = names.indexOf(finger === "thumb" ? `thumb-${j}` : `${finger}-finger-${j}`), [curl = 0, spread = 0] = [].concat(bends[i] ?? 0), p = at[b];
        const r = new T.Matrix4().makeRotationZ(-curl).multiply(new T.Matrix4().makeRotationX(spread)); acc.multiply(new T.Matrix4().makeTranslation(p.x, p.y, p.z)).multiply(r).multiply(new T.Matrix4().makeTranslation(-p.x, -p.y, -p.z)); M[b].copy(acc); });
    }
    const out = new Float32Array(pos.count * 3), v = new T.Vector3(), q = new T.Vector3(), s = new T.Vector3();
    for (let i = 0; i < pos.count; i++) { v.fromBufferAttribute(pos, i); s.set(0, 0, 0); let w = 0; for (let k = 0; k < 4; k++) { const n = sw.getComponent(i, k); if (n) { w += n; s.addScaledVector(q.copy(v).applyMatrix4(M[si.getComponent(i, k)]), n); } } out.set([s.x / w, s.y / w, s.z / w], i * 3); }
    let g = new T.BufferGeometry(); g.setAttribute("position", new T.BufferAttribute(out, 3)); g.setIndex(m.geometry.index); g = mergeVertices(g, 1e-5);
let a = g.attributes.position.array, f = g.index.array; for (const n of [7, 9, 6]) [a, f] = refine(a, f, n);
    g = new T.BufferGeometry(); g.setAttribute("position", new T.BufferAttribute(a, 3)); g.setIndex(f); g.computeVertexNormals(); return g;
  };
}

function sleeve(metal, dark) {
  const g = new T.Group(), pts = []; let y = 0.052;
  const ring = (r0, r1, h) => { pts.push([r0 - 0.003, y], [r0, y + 0.002], [r1, y + h - 0.002], [r1 - 0.003, y + h]); y += h + 0.0035; };
  ring(0.034, 0.036, 0.012); ring(0.037, 0.038, 0.007); ring(0.036, 0.044, 0.085); ring(0.045, 0.046, 0.008); ring(0.0445, 0.056, 0.5);
  const lathe = (p, m) => { const x = new T.Mesh(new T.LatheGeometry(p.map(([a, b]) => new T.Vector2(a, b)), 72), m); x.position.set(0.039, 0, 0.009); x.scale.set(0.82, 1, 1); g.add(x); };
  lathe(pts, metal); lathe([[0.0, 0.058], [0.031, 0.06], [0.05, 0.6]], dark); return g;
}

function floor(res) {
  const f = new Reflector(new T.PlaneGeometry(60, 40), { textureWidth: res, textureHeight: res, clipBias: 0.002, multisample: 0, shader: { name: "WetTiles",
    uniforms: { color: { value: null }, tDiffuse: { value: null }, textureMatrix: { value: null }, time: { value: 0 }, glow: { value: 1 }, spot: { value: new T.Vector3() } },
    vertexShader: "uniform mat4 textureMatrix;varying vec4 q;varying vec3 w;void main(){q=textureMatrix*vec4(position,1.);w=(modelMatrix*vec4(position,1.)).xyz;gl_Position=projectionMatrix*viewMatrix*vec4(w,1.);}",
    fragmentShader: NOISE + `uniform sampler2D tDiffuse;uniform float time,glow;uniform vec3 spot;varying vec4 q;varying vec3 w;
      float caustic(vec2 p){float t=time*.35,c=1.;vec2 i=p;for(int n=0;n<4;n++){float k=t*(1.-3.5/float(n+1));i=p+vec2(cos(k-i.x)+sin(k+i.y),sin(k-i.y)+cos(k+i.x));c+=1./length(vec2(p.x/(sin(i.x+k)/.005),p.y/(cos(i.y+k)/.005)));}c/=4.;c=1.17-pow(c,1.4);return pow(clamp(c,0.,1.),8.);}
      void main(){vec2 p=w.xz/1.15,id=floor(p),f=abs(fract(p)-.5);float tone=h21(id),wide=fwidth(p.x)+fwidth(p.y),grout=smoothstep(.485-wide,.497,max(f.x,f.y));
        float damp=smoothstep(.32,.62,fbm(w.xz*.55+3.)),grain=fbm(w.xz*7.);vec2 tilt=(vec2(h21(id+3.),h21(id+9.))-.5)*.018,rip=(vec2(vn(w.xz*5.),vn(w.xz*5.+40.))-.5)*.03;
        vec3 V=normalize(cameraPosition-w);float fr=.05+.95*pow(1.-max(V.y,0.),5.);vec2 uv=q.xy/q.w+tilt+rip*(1.-damp*.6);
        float b=mix(.016,.004,damp);vec3 r=vec3(0.);for(int x=-2;x<=2;x++)for(int y=-2;y<=2;y++)r+=min(texture2D(tDiffuse,uv+vec2(x,y)*b*.6).rgb,vec3(3.));r/=25.;
        float d=length((w.xz-spot.xz)*vec2(1.,.8)),fall=exp(-d*d*.16);vec3 base=vec3(.006,.009,.015)*(.55+.9*tone)*(.6+.8*grain);
        vec3 c=base+r*(fr*.9+.16)*mix(.5,1.,damp)*(1.-grout*.85)+vec3(.05,.32,1.)*fall*glow*(.09+1.5*caustic(w.xz*2.2))*(1.-grout*.6);
        gl_FragColor=vec4(c,exp(-max(length(w.xz-cameraPosition.xz)-7.,0.)*.2));}` } });
  f.material.transparent = true;
  f.rotation.x = -Math.PI / 2; return f;
}

// Light scattered by haze between the eye and the receipt: the integral along each view ray, not a painted glow.
const haze = () => new T.Mesh(new T.PlaneGeometry(2, 2), new T.ShaderMaterial({ depthTest: false, depthWrite: false, uniforms: { inv: { value: new T.Matrix4() }, eye: { value: new T.Vector3() }, lamp: { value: new T.Vector3() }, time: { value: 0 }, glow: { value: 1 } },
  vertexShader: "varying vec2 p;void main(){p=position.xy;gl_Position=vec4(p,1.,1.);}",
  fragmentShader: NOISE + `varying vec2 p;uniform mat4 inv;uniform vec3 eye,lamp;uniform float time,glow;void main(){vec4 f=inv*vec4(p,1.,1.);vec3 r=normalize(f.xyz/f.w-eye),q=eye-lamp;float b=dot(r,q),s=1./sqrt(max(dot(q,q)-b*b,.35)),l=s*(atan((30.+b)*s)-atan(b*s));
    float n=.62+.75*fbm(r.xy*5.+vec2(time*.012,0.));vec3 c=vec3(.0025,.004,.008)+vec3(.012,.085,.36)*l*l*.045*n*glow+vec3(.02,.05,.1)*l*.035*n;c+=(h21(gl_FragCoord.xy)-.5)/500.;gl_FragColor=vec4(max(c,0.),1.);}` }));

function motes(n) {
  const g = new T.BufferGeometry(), s = new Float32Array(n * 4); for (let i = 0; i < s.length; i++) s[i] = Math.random(); g.setAttribute("position", new T.BufferAttribute(new Float32Array(n * 3), 3)); g.setAttribute("s", new T.BufferAttribute(s, 4));
  const p = new T.Points(g, new T.ShaderMaterial({ transparent: true, depthWrite: false, blending: T.AdditiveBlending, uniforms: { time: { value: 0 }, px: { value: 1 }, a: { value: new T.Vector3() }, b: { value: new T.Vector3() }, on: { value: 1 } },
    vertexShader: `attribute vec4 s;uniform float time,px;uniform vec3 a,b;varying float k;void main(){float t=fract(s.x+time*(.035+.04*s.y));vec3 q=mix(a,b,t);float open=sin(t*3.1416);q+=(s.yzw-.5)*vec3(1.3,1.5,1.1)*open*(.35+s.z)+vec3(0.,sin(time*.6+s.w*20.)*.08,0.);k=open*(.35+.65*sin(time*(1.+s.y*2.)+s.z*30.)*.5+.3);vec4 v=viewMatrix*vec4(q,1.);gl_Position=projectionMatrix*v;gl_PointSize=px*(8.+26.*s.w*s.w)/-v.z;}`,
    fragmentShader: "varying float k;uniform float on;void main(){float d=length(gl_PointCoord-.5);gl_FragColor=vec4(vec3(.22,.62,1.)*exp(-d*d*22.)*k*on*1.3,1.);}" })); p.frustumCulled = false; return p;
}

export async function mount(canvas, { mode = "hero", still = false } = {}) {
  const hero = mode === "hero", renderer = new T.WebGLRenderer({ canvas, antialias: false, powerPreference: "high-performance" });
  renderer.toneMapping = T.ACESFilmicToneMapping; renderer.toneMappingExposure = 1; renderer.shadowMap.enabled = hero; renderer.shadowMap.type = T.PCFShadowMap;
  const scene = new T.Scene(), cam = new T.PerspectiveCamera(30, 1, 0.1, 80), scratches = wear(); scene.environment = studio(renderer);
  const air = haze(); air.renderOrder = -1; air.frustumCulled = false; scene.add(air);
  const slip = receipt(scratches), rig = new T.Group(); rig.add(slip.g); scene.add(rig);
  const lamp = new T.PointLight(BLUE, 7, 9, 1.8); rig.add(lamp); lamp.position.set(0, 0, -0.7);
  let ground, dots, giver, taker, name;
  if (hero) {
    const key = new T.SpotLight(0xdceaff, 55, 22, 0.5, 0.9, 1.7); key.position.set(-3.5, 7.5, 5); key.target = rig; key.castShadow = true; key.shadow.mapSize.set(1024, 1024); key.shadow.radius = 7; key.shadow.bias = -0.0004; scene.add(key);
    ground = floor(512); ground.position.y = -2.9; scene.add(ground); dots = motes(60); scene.add(dots); name = word(); scene.add(name.m);
    const metal = new T.MeshPhysicalMaterial({ color: 0xb9c3d0, metalness: 1, roughness: 0.3, clearcoat: 0.25, clearcoatRoughness: 0.2, envMapIntensity: 0.5, side: T.DoubleSide }), dark = new T.MeshStandardMaterial({ color: 0x05070b, metalness: 0.6, roughness: 0.5, side: T.DoubleSide });
    // The hand has no texture coordinates, so wear is projected from three sides.
    metal.onBeforeCompile = (s) => { s.uniforms.wearMap = { value: scratches }; s.vertexShader = s.vertexShader.replace("#include <common>", "#include <common>\nvarying vec3 oP,oN;").replace("#include <begin_vertex>", "#include <begin_vertex>\noP=position;oN=normal;");
      s.fragmentShader = s.fragmentShader.replace("#include <common>", "#include <common>\nvarying vec3 oP,oN;uniform sampler2D wearMap;").replace("#include <roughnessmap_fragment>", "vec3 tw=pow(abs(normalize(oN)),vec3(4.));tw/=tw.x+tw.y+tw.z;float wr=texture2D(wearMap,oP.yz*9.).g*tw.x+texture2D(wearMap,oP.xz*9.).g*tw.y+texture2D(wearMap,oP.xy*9.).g*tw.z;float roughnessFactor=roughness*(.35+1.5*wr);"); };
    const gltf = await new GLTFLoader().parseAsync(hand.buffer.slice(hand.byteOffset, hand.byteOffset + hand.byteLength), ""), pose = poser(gltf);
    const make = (p, basis) => { const g = new T.Group(), i = new T.Group(), m = new T.Mesh(pose(p), metal); m.castShadow = m.receiveShadow = true; i.add(m, sleeve(metal, dark)); i.matrixAutoUpdate = false; i.matrix.copy(basis).scale(new T.Vector3(19, 19, 19)); g.add(i); scene.add(g); return g; };
    const X = new T.Vector3(1, 0, 0), Y = new T.Vector3(0, 1, 0), Z = new T.Vector3(0, 0, 1), n = (v) => v.clone().negate();
    giver = make({ index: [0.12, 0.2, 0.14], middle: [0.2, 0.28, 0.2], ring: [0.32, 0.38, 0.25], pinky: [0.42, 0.42, 0.3], thumb: [[0, 0.1], [0.05, 0.1], [0.1, 0.05]] }, new T.Matrix4().makeBasis(n(Y), n(X), n(Z)));
    taker = make({ index: [0.02, 0.12, 0.08], middle: [0.42, 0.55, 0.35], ring: [0.62, 0.75, 0.45], pinky: [0.72, 0.8, 0.5], thumb: [[0.1, 0.15], [0.25, 0.1], [0.25, 0]] }, new T.Matrix4().makeBasis(Y, X, n(Z)));
  }
  const target = new T.WebGLRenderTarget(4, 4, { type: T.HalfFloatType, samples: 4 }), fx = new EffectComposer(renderer, target), bloom = new UnrealBloomPass(new T.Vector2(4, 4), 0.1, 0.4, 1.3);
  fx.addPass(new RenderPass(scene, cam)); fx.addPass(bloom); fx.addPass(new OutputPass());
  let held = 0, stop = false, w = 0, h = 0, cap = hero ? 1.5 : 1.25, view = 0, eased = 0, power = 1, eGlow = 1, live = true, seen = true, last = 0, slow = 0, count = 0; const mouse = new T.Vector2(), soft = new T.Vector2();
  function size() { w = canvas.clientWidth || 1; h = canvas.clientHeight || 1; const d = Math.min(devicePixelRatio, cap); renderer.setPixelRatio(d); renderer.setSize(w, h, false); fx.setPixelRatio(d); fx.setSize(w, h); cam.aspect = w / h; cam.updateProjectionMatrix(); if (dots) dots.material.uniforms.px.value = d * h / 560; }
  function place(t) {
    const tall = w / h < 0.9, k = eased, mix = T.MathUtils.lerp;
    if (hero) {
      cam.position.set(soft.x * 0.35, 0.35 + soft.y * 0.2, tall ? 13 : 9.6); cam.lookAt(0, tall ? -0.4 : -0.1, 0);
      const x = tall ? 0.15 : mix(0.1, 2.15, k), y = tall ? mix(1.0, 1.5, k) : mix(0.2, 0.12, k); rig.position.set(x, y + Math.sin(t * 0.7) * 0.05, 0); rig.rotation.set(-0.06 + Math.sin(t * 0.5) * 0.02, mix(-0.62, -0.24, k) + soft.x * 0.1 + Math.sin(t * 0.35) * 0.04, mix(0.1, 0.02, k)); rig.scale.setScalar(tall ? mix(0.52, 0.8, k) : mix(0.74, 1.12, k));
      const g = tall ? 0.5 : 0.84, half = Math.tan(Math.PI / 12) * cam.position.z * cam.aspect; giver.scale.setScalar(g); taker.scale.setScalar(g);
      giver.position.set(x - 1.75 * g - k * 3, y - 2.72 * g - k * 4 + Math.sin(t * 0.7 + 0.6) * 0.04, 0.12); giver.rotation.set(0.1, 0.62, 0.9);
      taker.position.set(x + 2.95 * g + k * 5, y + 0.5 * g + k * 3 + Math.sin(t * 0.7 + 2) * 0.04, 0.05); taker.rotation.set(0.35, -0.3, 0.14);
      name.m.scale.setScalar(Math.min(6.9, half * 1.86)); name.m.position.set(0, tall ? 0.95 : 0.22, 0); name.m.rotation.y = 0.06 + soft.x * 0.04; name.m.material.opacity = Math.max(0, 1 - k * 1.8); name.m.visible = k < 0.56; name.m.updateMatrixWorld(); const c = slip.core.material.uniforms; c.name.value = name.m.material.map; c.back.value.copy(name.m.matrixWorld).invert(); c.show.value = name.m.material.opacity;
      dots.material.uniforms.a.value.set(giver.position.x + 1.4, giver.position.y + 1.7, 0.6); dots.material.uniforms.b.value.set(taker.position.x - 1.9, taker.position.y - 0.3, 0.4); dots.material.uniforms.on.value = 1 - k; ground.material.uniforms.spot.value.copy(rig.position);
    } else { cam.position.set(0, 0, Math.max(6.7, 4.6 / cam.aspect)); cam.lookAt(0, 0, 0); rig.position.y = Math.sin(t * 0.7) * 0.03; rig.rotation.set(Math.sin(t * 0.5) * 0.03, -0.16 + soft.x * 0.22 + Math.sin(t * 0.4) * 0.05, 0.015); }
  }
  function frame(now) {
    if (!live) return; if (!still) requestAnimationFrame(frame); if (!seen || document.hidden || (stop && now - held > 1500)) { last = 0; return; }
    const dt = last ? Math.min((now - last) / 1000, 0.1) : 0.016, t = still ? 3 : now / 1000; last = now;
    if (!still && ++count > 40) { slow = slow * 0.95 + dt * 0.05; if (slow > 0.03 && cap > 0.6) { cap = Math.max(0.6, cap - 0.2); size(); count = 0; slow = 0; } } // weak graphics: fewer pixels instead of fewer frames
    if (canvas.clientWidth !== w || canvas.clientHeight !== h) size();
    eased = still ? view : eased + (view - eased) * (1 - Math.exp(-dt * 3.2)); eGlow = still ? power : eGlow + (power - eGlow) * (1 - Math.exp(-dt * 9)); soft.lerp(mouse, 1 - Math.exp(-dt * 3));
    place(t); slip.step(still ? 9 : dt, t, eGlow); lamp.intensity = 7 * eGlow; cam.updateMatrixWorld();
    const a = air.material.uniforms; a.inv.value.copy(cam.matrixWorld).multiply(cam.projectionMatrixInverse); a.eye.value.copy(cam.position); a.lamp.value.copy(rig.position).z -= 0.9; a.time.value = t; a.glow.value = eGlow;
    if (hero) { ground.material.uniforms.time.value = t; ground.material.uniforms.glow.value = eGlow; dots.material.uniforms.time.value = t; }
    fx.render();
  }
  if (!still) addEventListener("pointermove", (e) => mouse.set((e.clientX / innerWidth) * 2 - 1, 1 - (e.clientY / innerHeight) * 2), { passive: true });
  new IntersectionObserver(([e]) => (seen = e.isIntersecting)).observe(canvas);
  canvas.addEventListener("webglcontextlost", () => { live = false; canvas.dispatchEvent(new Event("gone")); });
  size(); slip.rows([]); document.fonts.load('650 40px "Anek Devanagari"', "सबूत A₹").then(() => { slip.redraw(); name?.draw(); if (still) requestAnimationFrame(frame); });
  requestAnimationFrame(frame);
  const again = () => still && requestAnimationFrame(frame);
  if (still) new ResizeObserver(again).observe(canvas);
  const wake = () => { held = performance.now(); again(); };
  return { pause: (v) => { stop = v; held = 0; }, rows: (l, n) => { slip.rows(l, n); wake(); }, glow: (v) => { power = v; again(); }, view: (v) => { if (v !== view) held = performance.now(); view = v; again(); }, info: () => ({ cap, slow, ...renderer.info.render }) };
}
