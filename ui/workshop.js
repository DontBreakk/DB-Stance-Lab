// DB Stance Lab: WORKSHOP. Experimental scenery: the car stands in a small workshop on a two-post lift (owner, 31 Dec 2026).
// The room itself is workshoproom.js; its furniture is in workshop.gz. The lift measures the car's underside, swings its arms
// in and raises cup extensions, so the arms clear the side skirts. Nothing here touches the save.
import * as THREE from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {MeshoptDecoder} from './vendor/meshoptimizer/meshopt_decoder_reference.js';
import {garage, lights, SIZE, LOOK, LIFT} from './workshoproom.js';

const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z), clamp = THREE.MathUtils.clamp, ease = (a, b, x) => THREE.MathUtils.smootherstep(x, a, b);
const calm = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
const WALLS = {bd_wall_back: [0, 1, SIZE.Z], bd_wall_front: [0, -1, SIZE.Z], bd_wall_left: [1, 0, SIZE.X], bd_wall_right: [-1, 0, SIZE.X]};
const LED0 = new THREE.Color(.05, .055, .06), LED1 = new THREE.Color(3.2, 3.5, 3.9), OUT = .68, IN = .74, EYE = .24;

/* ---------- the room, built once and kept while the page is open ---------- */
let roomWait = null;
const room = () => roomWait ||= (async () => {
  const res = await fetch('workshop.gz', {cache: 'no-cache'}); if (!res.ok) throw new Error('workshop.gz: HTTP ' + res.status);
  const b = await new Response(res.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer(), n = new DataView(b).getUint32(0, true), file = new Map(), url = new Map(); let at = 4 + n;
  for (const [name, size] of JSON.parse(new TextDecoder().decode(new Uint8Array(b, 4, n)))) { file.set(name, b.slice(at, at + size)); at += size; }
  const link = name => { if (!url.has(name)) url.set(name, URL.createObjectURL(new Blob([file.get(name)], {type: name.endsWith('.jpg') ? 'image/jpeg' : 'image/webp'}))); return url.get(name); };
  const man = new THREE.LoadingManager(); man.setURLModifier(u => { const m = /([^/]+\.webp)$/.exec(u); return m && file.has('t/' + m[1]) ? link('t/' + m[1]) : /^(blob|data):/.test(u) ? u : 'data:,'; });
  const L = new GLTFLoader(man); L.setMeshoptDecoder(MeshoptDecoder); L.register(p => { p.textureLoader = new THREE.TextureLoader(p.options.manager); return {name: 'sg_img'}; }); await MeshoptDecoder.ready;
  const loadProp = async name => {
    const s = (await L.parseAsync(file.get(`p/${name}.glb`), '')).scene, parts = [], box = new THREE.Box3(), v = V(), q = V(), nm = new THREE.Matrix3(); s.updateMatrixWorld(true);
    s.traverse(o => { if (!o.isMesh) return; const g0 = o.geometry, {position: p, normal: nn, uv: u, color: c} = g0.attributes, P = new Float32Array(p.count * 3), N = new Float32Array(p.count * 3), U = new Float32Array(p.count * 2), C = o.material.vertexColors && c ? new Float32Array(p.count * 3) : null; nm.getNormalMatrix(o.matrixWorld);
      for (let i = 0; i < p.count; i++) { v.fromBufferAttribute(p, i); if (o.isSkinnedMesh) o.applyBoneTransform(i, v); if (!isFinite(v.x + v.y + v.z)) v.fromBufferAttribute(p, i); v.applyMatrix4(o.matrixWorld).toArray(P, i * 3); box.expandByPoint(v);
        if (nn) q.fromBufferAttribute(nn, i).applyMatrix3(nm).normalize().toArray(N, i * 3); if (!isFinite(N[i * 3])) N.set([0, 1, 0], i * 3); if (u) { U[i * 2] = u.getX(i); U[i * 2 + 1] = u.getY(i); } if (C) { C[i * 3] = c.getX(i); C[i * 3 + 1] = c.getY(i); C[i * 3 + 2] = c.getZ(i); } }
      const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(P, 3)); g.setAttribute('normal', new THREE.BufferAttribute(N, 3)); g.setAttribute('uv', new THREE.BufferAttribute(U, 2)); if (C) g.setAttribute('color', new THREE.BufferAttribute(C, 3)); g.setIndex(g0.index); if (!nn) g.computeVertexNormals();
      const m = o.material; m.envMapIntensity = .8; for (const t of [m.map, m.normalMap]) if (t) t.anisotropy = 4; parts.push({geo: g, mat: m}); });
    return {parts, box};
  };
  const picture = async k => { const im = new Image(); im.src = link(k.startsWith('ph_') ? k + '.jpg' : `st/${k.slice(3)}.webp`); await im.decode(); return im; };
  const G = await garage({loadProp, picture}); for (const u of url.values()) URL.revokeObjectURL(u);
  return G;
})().catch(e => { roomWait = null; throw e; });

/* ---------- the lift's own controls: red goes up, green comes down ---------- */
function arrow(color, down) {
  const c = document.createElement('canvas'); c.width = c.height = 128; const g = c.getContext('2d');
  g.fillStyle = color; g.fillRect(0, 0, 128, 128); g.fillStyle = '#fff'; g.translate(64, 64); if (down) g.rotate(Math.PI); g.beginPath(); g.moveTo(0, -42); g.lineTo(40, 4); g.lineTo(16, 4); g.lineTo(16, 42); g.lineTo(-16, 42); g.lineTo(-16, 4); g.lineTo(-40, 4); g.closePath(); g.fill();
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4; return t;
}

export class Workshop {
  constructor(viewer) {
    this.v = viewer; this.on = false; this.under = false; this.pos = 0; this.want = 0; this.vel = 0; this.off = 0; this.shift = 0; this.raf = 0; this.fade = {l: 1, r: 1}; this.fit = null; this.car = null; this.fly = null; this.eng = null; this.hot = null; this.k = 1;
    this.stop = () => { this.fly = null; }; viewer.controls.addEventListener('start', this.stop);
  }
  async build() {
    const G = this.G = await room(), v = this.v, fancy = !v.weak; if (!v.renderer) return;
    this.root = new THREE.Group(); this.root.name = 'workshop'; this.root.visible = false; this.LG = lights(G.lamps, fancy); this.LG.traverse(o => { if (o.isSpotLight) o.castShadow = fancy; }); this.root.add(G.root, this.LG);
    this.engLamp = new THREE.PointLight(0xf4f7ff, 0, 3.2, 1.5); this.root.add(this.engLamp);
    const by = n => G.root.getObjectByName(n); this.ups = ['lift_up', 'lift_up_l', 'lift_up_r'].map(by); this.posts = {l: [...by('lift_post_l').children, ...by('lift_up_l').children], r: [...by('lift_post_r').children, ...by('lift_up_r').children]};
    for (const o of [...this.posts.l, ...this.posts.r]) if (o.material !== this.G.led && !o.material.transparent) { o.material.transparent = true; o.material.needsUpdate = true; }   // from the start: switching it later builds the shader again, a hitch of 0.2 s and more
    G.root.traverse(o => { if (o.isMesh && o.material.side === THREE.DoubleSide) o.material.forceSinglePass = true; });   // else three.js sets such a material up again twice a picture
    this.makeArms(); this.makeButtons(); this.env = await this.mirror(); if (!v.renderer) return; this.pose();
    v.scene.add(this.root);
  }
  // Reflections: the room as it is, without a car.
  async mirror() {
    const r = this.v.renderer, sc = new THREE.Scene(), pm = new THREE.PMREMGenerator(r), was = [this.root.visible, r.shadowMap.enabled], cones = this.LG.children.filter(o => o.name === 'cone'), swap = [];
    sc.background = new THREE.Color(LOOK.back); sc.add(this.root); this.root.visible = true; this.root.position.y = -1.1; r.shadowMap.enabled = !this.v.weak; r.shadowMap.needsUpdate = true; for (const o of cones) o.visible = false;
    this.root.traverse(o => { const m = o.material; if (!o.isMesh || !m.isMeshStandardMaterial) return; swap.push([o, m]); o.material = new THREE.MeshLambertMaterial({map: m.map, color: m.color, vertexColors: m.vertexColors, alphaTest: m.alphaTest, transparent: m.transparent, opacity: m.opacity, side: THREE.DoubleSide}); });
    // its shaders in the background first, for the kind of picture fromScene draws
    const flat = new THREE.WebGLRenderTarget(4, 4, {type: THREE.HalfFloatType}), tone = r.toneMapping, before = r.shadowMap.enabled; r.toneMapping = THREE.NoToneMapping; r.setRenderTarget(flat);
    const ready = r.compileAsync(sc, new THREE.PerspectiveCamera(90, 1, .1, 40)); r.setRenderTarget(null); r.toneMapping = tone; r.shadowMap.enabled = was[1];
    try { await ready; } catch {} flat.dispose(); if (!this.v.renderer) return null; r.shadowMap.enabled = before; r.shadowMap.needsUpdate = true;
    const t = pm.fromScene(sc, .015, .1, 40); for (const [o, m] of swap) { o.material.dispose(); o.material = m; } for (const o of cones) o.visible = true;
    this.root.position.y = 0; sc.remove(this.root); [this.root.visible, r.shadowMap.enabled] = was; pm.dispose(); return t;
  }
  makeArms() {
    const M = this.G.mats, mk = (g, m, x = 0, y = 0, z = 0) => { const o = new THREE.Mesh(g, m); o.position.set(x, y, z); o.castShadow = o.receiveShadow = true; return o; }, cyl = (a, b, h, n = 20) => new THREE.CylinderGeometry(a, b, h, n), box = (...a) => new THREE.BoxGeometry(...a);
    this.own = new THREE.Group(); this.root.add(this.own);
    this.arms = [-1, 1].flatMap(s => [0, 1].map(e => { const k = e ? 1 : -1, g = new THREE.Group(), slide = new THREE.Group(), cup = new THREE.Group(); g.position.set(s * LIFT.PIVOT, 0, LIFT.Z + k * .1);
      g.add(mk(cyl(.034, .034, .13), M.steel, 0, .075), mk(box(OUT, .05, .1), M.arm, OUT / 2, .037), slide); slide.add(mk(box(IN, .036, .07), M.arm, -IN / 2, .037), mk(cyl(.058, .058, .044, 24), M.arm, 0, .038));
      const tube = mk(cyl(.036, .036, 1), M.steel), rod = mk(cyl(.024, .024, 1, 16), M.chrome), ring = mk(cyl(.043, .043, .012), M.arm); cup.add(mk(cyl(.06, .046, .014, 24), M.arm, 0, -.013), mk(cyl(.056, .056, .01, 24), M.rubber, 0, -.005)); slide.add(tube, rod, ring, cup); this.own.add(g); return {s, e, k, g, slide, tube, rod, ring, cup}; }));
  }
  makeButtons() {
    const case_ = new THREE.MeshStandardMaterial({color: 0x15171a, roughness: .55, metalness: .3}), face = {up: arrow('#d3221c'), down: arrow('#1c9a3f', true)}; this.keys = {}; this.btns = [];
    for (const k of ['up', 'down']) this.keys[k] = new THREE.MeshStandardMaterial({map: face[k], emissive: 0xffffff, emissiveMap: face[k], emissiveIntensity: .55, roughness: .4});
    for (const k of [-1, 1]) {   // on the right post as you face the car, front and back (owner, 31 Dec 2026)
      const g = new THREE.Group(); g.position.set(-LIFT.POST, 1.1, LIFT.Z + k * .18); if (k < 0) g.rotation.y = Math.PI;
      const c = new THREE.Mesh(new THREE.BoxGeometry(.2, .37, .05), case_); c.castShadow = true; g.add(c);
      for (const [n, y] of [['up', .085], ['down', -.085]]) { const b = new THREE.Mesh(new THREE.BoxGeometry(.145, .145, .03), [case_, case_, case_, case_, this.keys[n], case_]); b.position.set(0, y, .035); b.userData.lift = n; g.add(b); this.btns.push(b); }
      this.own.add(g);
    }
  }

  /* ---------- on and off ---------- */
  show(on) {
    const v = this.v, r = v.renderer, c = v.controls; on = !!on; if (!on && !this.on) return;
    if (on) {
      if (!this.was) this.was = {tone: r.toneMapping, exp: r.toneMappingExposure, sh: r.shadowMap.enabled, auto: r.shadowMap.autoUpdate, bg: v.scene.background, fog: v.scene.fog, env: v.scene.environment, ei: v.scene.environmentIntensity, polar: c.maxPolarAngle, far: c.maxDistance};
      r.toneMapping = THREE.ACESFilmicToneMapping; r.toneMappingExposure = 1.12; r.shadowMap.enabled = !v.weak; r.shadowMap.autoUpdate = false;
      v.scene.background = new THREE.Color(LOOK.back); v.scene.fog = new THREE.FogExp2(LOOK.fog, LOOK.fogD); v.scene.environment = this.env.texture; v.scene.environmentIntensity = LOOK.env;
    } else {
      this.halt(); this.unfocus(false); this.under = false; this.pos = this.want = this.vel = 0; this.raise(0); const w = this.was; this.was = null; r.toneMapping = w.tone; r.toneMappingExposure = w.exp; r.shadowMap.enabled = w.sh; r.shadowMap.autoUpdate = w.auto;
      Object.assign(v.scene, {background: w.bg, fog: w.fog, environment: w.env, environmentIntensity: w.ei}); c.maxPolarAngle = w.polar; c.maxDistance = w.far; v.camera.near = Math.max(.02, c.getDistance() / 200); v.camera.updateProjectionMatrix();
    }
    this.on = on; this.root.visible = on; for (const l of [v.key, v.fill, v.rim]) l.visible = !on; if (!on) v.doors.limit(null); this.floors(); this.dirty(); v.render();
  }
  // Everything goes to the graphics card once, behind the loading note: a wall seen for the first time while turning the car
  // stopped the picture for up to a second.
  async warm(show) {
    const v = this.v, r = v.renderer; if (this.warmed || !r) return; this.warmed = true; v.pause('warm', true);
    try {
      show(); if (!this.on) return; await r.compileAsync(v.scene, v.camera); if (!v.renderer) return;
      const tex = new Set(); this.root.traverse(o => { if (o.isMesh) for (const t of Object.values(o.material)) if (t?.isTexture) tex.add(t); });
      let t0 = performance.now(); for (const t of tex) { r.initTexture(t); if (performance.now() - t0 > 12) { await new Promise(ok => setTimeout(ok)); if (!v.renderer) return; t0 = performance.now(); } }
      const all = []; this.root.traverse(o => { all.push([o, o.visible, o.frustumCulled]); if (o.isMesh) o.frustumCulled = false; if (!o.isLight) o.visible = true; });
      r.render(v.scene, v.camera); for (const [o, s, f] of all) { o.visible = s; o.frustumCulled = f; }
    } finally { if (v.renderer) this.dirty(); v.pause('warm', false); }
  }
  floors() { const f = this.v.floor; f.visible = !this.v.under && (!this.on || this.off < .02); for (const o of f.children) if (o.name === 'road') o.visible = !this.on; }
  // The car stands (again) on the floor at height y, its size as measured: the room goes around it.
  placed(car, box, y) {
    const size = box.getSize(V()), c = box.getCenter(V()), k = clamp(Math.max(size.x / 2.75, size.z / 6.6, size.y / 2.9), 1, 1.6), moved = car !== this.car || Math.hypot(this.root.position.x - c.x, this.root.position.z + LIFT.Z * this.k - c.z) > .25 || k !== this.k;
    this.car = car; if (moved) { this.k = k; this.root.scale.setScalar(k); this.root.position.set(c.x, 0, c.z - LIFT.Z * k); } this.root.position.y = y; this.root.updateMatrixWorld(true);
    const lo = this.root.worldToLocal(box.min.clone()), hi = this.root.worldToLocal(box.max.clone()); this.box = new THREE.Box3(lo, hi);
    car.traverse(o => { if (o.isMesh && [].concat(o.material).some(m => m?.transparent)) o.castShadow = false; });
    this.v.controls.maxDistance = Math.max(9.5 * k, (this.v.home ? this.v.home.position.distanceTo(this.v.home.target) : 0) * 1.25);
    clearTimeout(this.again); if (this.pos || this.want) this.again = setTimeout(() => { if (this.on) { this.fit = null; this.pose(); this.v.render(); } }, 350); else this.fit = null;
    this.v.doors.limit(this.stands());
    if (!this.seen) { this.seen = true; this.start(); }
    this.floors(); this.dirty();
  }
  // What a door can hit: each post from the sill up, in the world.
  stands() {
    this.standBoxes ||= ['l', 'r'].map(s => { const b = new THREE.Box3(), p = V(), m = new THREE.Matrix4(), inv = this.root.matrixWorld.clone().invert();
      for (const o of this.posts[s]) { const at = o.geometry.attributes.position; m.multiplyMatrices(inv, o.matrixWorld); for (let i = 0; i < at.count; i++) { p.fromBufferAttribute(at, i).applyMatrix4(m); if (p.y > .35 && p.y < 2.2) b.expandByPoint(p); } } return b; });
    return this.standBoxes.map(b => b.clone().applyMatrix4(this.root.matrixWorld));
  }
  // The first look: from standing height, close enough for the car to fill the room's picture.
  start() { const c = this.v.controls, cam = this.v.camera, d = cam.position.clone().sub(c.target), l = Math.max(d.length() * .72, (this.box.max.z - this.box.min.z) * this.k * 2); d.y = 0; d.setLength(l * .985); d.y = l * .17; cam.position.copy(c.target).add(d); this.v.home = {target: c.target.clone(), position: cam.position.clone()}; c.update(); }
  dirty() { if (this.on) this.v.renderer.shadowMap.needsUpdate = true; }
  // Work that measures the car must see it on the floor.
  level(fn) { const h = this.off; if (!h || this.held) return fn(); this.held = true; this.raise(0, true); try { return fn(); } finally { this.held = false; this.raise(h, true); } }
  raise(h, quiet) { const car = this.v.vehicle?.root; if (car !== this.hung) { this.hung = car; this.off = 0; } const d = h - this.off;   // a car just put in the view stands on the floor
    this.off = h; if (!car || !d) return; car.position.y += d; car.updateMatrixWorld(true); if (this.v.steer.at.some(x => x)) this.v.steer.seat(); if (!quiet) this.follow(d); }
  // The eye stays where it is and looks after the car; close to a part, it goes along.
  follow(d) { const c = this.v.controls, part = this.v.handles?.part; if (part) { this.v.camera.position.y += d; c.target.y += d; const b = this.v.handles.back; if (b) b.t.y += d * .6; return; } this.shift += d * .6; if (!this.fly) c.target.y += d * .6; }

  /* ---------- fitting the lift ---------- */
  get can() { return !!this.box && this.box.max.x - this.box.min.x > 1.2 && !!this.measure()?.ok; }
  // Underside of the car as a height map (2 cm), then the best four spots to lift from: the frame rail of a truck, or the floor
  // just inside the skirts. Whatever hangs lower on the way to the post says how long the cup extensions must be.
  measure() { return this.fit ||= this.level(() => this.v.doors.shut(() => this.v.steer.straight(() => this.v.xray.bare(() => this.scan())))); }
  scan() {
    const S = .02, X0 = -1.5, Z0 = LIFT.Z - 1.5, W = 150, M = new Float32Array(W * W).fill(9), a = V(), inv = this.root.matrixWorld.clone().invert(), m = new THREE.Matrix4(), top = this.box.max.y;
    const dot = (x, y, z) => { const i = (x - X0) / S | 0, j = (z - Z0) / S | 0; if (i >= 0 && j >= 0 && i < W && j < W && y < M[j * W + i]) M[j * W + i] = y; };
    const see = o => { if (!o.visible || o.userData.sgRef) return; if (o.isMesh && !o.isLineSegments2 && o.geometry?.attributes.position) mesh(o); o.children.forEach(see); };
    const mesh = o => { const p = o.geometry.attributes.position, ix = o.geometry.index, n = ix ? ix.count : p.count, P = new Float32Array(p.count * 3); m.multiplyMatrices(inv, o.matrixWorld); if (o.isSkinnedMesh) o.skeleton.update();
      for (let i = 0; i < p.count; i++) o.getVertexPosition(i, a).applyMatrix4(m).toArray(P, i * 3);
      const I = ix ? ix.array : null; for (let i = 0; i + 2 < n; i += 3) { const A = (I ? I[i] : i) * 3, B = (I ? I[i + 1] : i + 1) * 3, C = (I ? I[i + 2] : i + 2) * 3, ax = P[A], ay = P[A + 1], az = P[A + 2], bx = P[B] - ax, by = P[B + 1] - ay, bz = P[B + 2] - az, cx = P[C] - ax, cy = P[C + 1] - ay, cz = P[C + 2] - az; if (ay > 1.1 && ay + by > 1.1 && ay + cy > 1.1) continue;
        const e = Math.min(150, Math.ceil(Math.sqrt(Math.max(bx * bx + bz * bz, cx * cx + cz * cz, (bx - cx) ** 2 + (bz - cz) ** 2)) / S * 1.4)) || 1; for (let u = 0; u <= e; u++) for (let w = 0; w <= e - u; w++) { const f = u / e, g = w / e; dot(ax + bx * f + cx * g, ay + by * f + cy * g, az + bz * f + cz * g); } } };
    see(this.car);
    const h = (x, z) => { const i = (x - X0) / S | 0, j = (z - Z0) / S | 0; return i >= 0 && j >= 0 && i < W && j < W ? M[j * W + i] : 9; };
    const patch = (x, z) => { let lo = 9, hi = 0; for (let i = -1; i <= 1; i++) for (let j = -2; j <= 2; j++) { const y = h(x + i * S, z + j * S); lo = Math.min(lo, y); hi = Math.max(hi, y); } return [lo, hi]; };
    const at = Object.values(this.car.userData.mmPlace || {}).map(p => p.z), wb = at.length ? (Math.max(...at) - Math.min(...at)) / this.k : 2.6, like = Math.min(.98, wb * .27); let ok = true;
    // at each end the best spot for every 3 cm of height, then the two ends that go together: about level with each other
    const spots = [-1, 1].map(k => { const by = new Map(); for (let dz = .45; dz <= 1.05; dz += .05) for (let x = .44; x <= .77; x += .02) { const z = LIFT.Z + k * dz, [l0, h0] = patch(-x, z), [l1, h1] = patch(x, z); if (h0 > 1.1 || h1 > 1.1) continue; const y = Math.min(l0, l1), b = Math.round(y / .03), cost = Math.max(l0, l1) * 2 - x * .6 + Math.abs(dz - like) * .3 + (h0 - l0 + h1 - l1) * 6 + Math.abs(l0 - l1) * 6; if (!(by.get(b)?.cost <= cost)) by.set(b, {cost, x, z, y}); } if (!by.size) { ok = false; by.set(0, {cost: 0, x: .7, z: LIFT.Z + k * like, y: .16}); } return [...by.values()]; });
    let ends = null, least = 1e9; for (const a of spots[0]) for (const b of spots[1]) { const c = a.cost + b.cost + Math.max(0, Math.abs(a.y - b.y) - .05) * 8; if (c < least) { least = c; ends = [a, b]; } }
    let low = 9; for (const [i, k] of [[0, -1], [1, 1]]) for (const s of [-1, 1]) { const q = ends[i], px = s * LIFT.PIVOT, pz = LIFT.Z + k * .1, dx = px - s * q.x, dz = pz - q.z, l = Math.hypot(dx, dz); for (let t = .09; t < l; t += .01) for (let w = -.06; w <= .061; w += .02) low = Math.min(low, h(s * q.x + dx * t / l - dz / l * w, q.z + dz * t / l + dx / l * w)); }
    const base = Math.min(ends[0].y, ends[1].y), ext = Math.max(.08, base - low + .02), gap = base - ext - LIFT.ARM;   // how far the arms go up before the cups touch
    return {ok, ends: ends.map(q => ({...q, ext: ext + q.y - base})), low, gap, rise: Math.max(.3, Math.min(LIFT.RISE, LIFT.HEAD - top))};
  }
  pose() {
    const p = this.pos, f = p || this.want ? this.measure() : this.fit || {ends: [0, 1].map(e => ({x: .7, z: LIFT.Z + (e ? .75 : -.75), ext: .08})), gap: 0, rise: 0}, sw = ease(0, .24, p), ex = ease(.24, .36, p), up = p <= .36 ? 0 : (p - .36) / .64, free = Math.max(0, f.gap), y = Math.min(0, f.gap) * sw + up * (f.rise + free);
    for (const o of this.ups) o.position.y = Math.max(0, y);
    for (const a of this.arms) { const q = f.ends[a.e], dx = a.s * (q.x - LIFT.PIVOT), dz = q.z - a.g.position.z, l = Math.hypot(dx, dz), A = Math.atan2(-dz, dx), P0 = -a.k * Math.PI / 2; a.g.rotation.y = P0 + Math.atan2(Math.sin(A - P0), Math.cos(A - P0)) * sw; a.g.position.y = y; a.slide.position.x = OUT + .06 + (l - OUT - .06) * sw;
      const e = Math.max(.014, q.ext * ex), T = LIFT.ARM - .002; a.tube.scale.y = Math.max(.004, e * .56); a.tube.position.y = T + e * .28; a.rod.scale.y = e; a.rod.position.y = T + e / 2; a.ring.position.y = T + e * .56; a.ring.visible = e > .05; a.cup.position.y = T + e + .002; }
    this.raise(Math.max(0, up * (f.rise + free) - free) * this.k);
    const g = THREE.MathUtils.smoothstep(p, .3, .6); this.G.led.color.copy(LED0).lerp(LED1, g); for (const l of this.LG.under) l.intensity = 3.4 * g;
    for (const k of ['up', 'down']) this.keys[k].emissiveIntensity = (k === 'up' ? this.want && p < 1 : !this.want && p > 0) ? 1.6 : k === this.hot ? 1.1 : .55;
    this.floors(); this.dirty();
  }

  /* ---------- the buttons ---------- */
  hit(x, y) {
    if (!this.on || !this.btns) return null; const el = this.v.renderer.domElement.getBoundingClientRect(), ray = new THREE.Raycaster(); if (!el.width) return null;
    ray.setFromCamera(new THREE.Vector2((x - el.left) / el.width * 2 - 1, 1 - (y - el.top) / el.height * 2), this.v.camera); const h = ray.intersectObjects(this.btns, false)[0]; if (!h) return null;
    if (V(0, 0, 1).transformDirection(h.object.matrixWorld).dot(ray.ray.direction) > 0) return null; const car = this.v.mmTop(x, y, 'hit'); if (car && car.distance < h.distance) return null;
    return {lift: h.object.userData.lift, name: 'lift'};
  }
  tip(k) { return !this.can ? 'This one doesn’t fit the lift' : k === 'up' ? 'Raise the car' : 'Lower the car'; }
  glow(k) { if (k === this.hot) return; this.hot = k; this.pose(); this.v.render(); }
  press(k) { if (!this.can) return; this.want = k === 'up' ? 1 : 0; if (!this.want && this.under) this.setUnder(false); this.kick(); }

  /* ---------- views: under the car, and the engine ---------- */
  look(p, t, back = true) { const c = this.v.controls, cam = this.v.camera; if (this.v.spin) this.v.setSpin(false); this.v.handles?.halt(); this.v.doors.hover(null); if (back) this.back ||= {p: cam.position.clone(), t: c.target.clone().setY(c.target.y - this.shift)}; this.fly = {p0: cam.position.clone(), t0: c.target.clone().setY(c.target.y - this.shift), p1: p, t1: t, s: performance.now()}; this.kick(); }
  home() { const b = this.back; this.back = null; if (b) this.look(b.p, b.t, false); }
  setUnder(on, move = true) {
    this.under = this.v.under = !!on; this.v.host.dispatchEvent(new CustomEvent('dbsl-doors', {bubbles: true}));
    if (on) { this.unfocus(false); this.want = 1; const b = this.box, s = this.root.localToWorld(V(-1.05, .42, b.min.z - 2.1)), t = this.root.localToWorld(V(.1, .55, LIFT.Z)); this.look(s, t); }
    else { this.want = 0; if (move) this.home(); else this.back = null; } this.kick();
  }
  focus(what) {
    if (what !== 'engine') return this.unfocus(); if (this.eng || !this.on || !this.car) return;
    const e = this.car.getObjectByName('engineblock') || this.car.getObjectByName('engine'); if (!e) return; const p = e.getWorldPosition(V()), body = this.box.getCenter(V()), mid = this.root.localToWorld(body);
    const end = p.z < mid.z ? -1 : 1, lids = this.v.doors.list.filter(d => /^(bonnet|boot|trunk|engine_cover)$/.test(d.name) && Math.sign(d.node.getWorldPosition(V()).z - mid.z) === end), lid = lids.find(d => d.name === 'engine_cover') || lids[0], hinge = lid ? lid.node.getWorldPosition(V()) : V(0, p.y + .5, 0);
    if (this.under) this.setUnder(false, false); this.eng = {lid, ours: !!lid && !this.v.doors.want.has(lid.name)}; if (this.eng.ours) this.v.doors.toggle(lid, true);
    const tip = this.root.localToWorld(V(0, 0, end < 0 ? this.box.min.z : this.box.max.z)).z, lift = this.shift; this.look(V(mid.x - .95, hinge.y + 1.02, tip + end * .75), V(mid.x + .02, p.y + (hinge.y - p.y) * .42 - lift, p.z - end * .1));
    this.engLamp.position.copy(this.root.worldToLocal(V(mid.x, hinge.y + .28, p.z - end * .15))); this.engLamp.intensity = 3.2; this.v.render();
  }
  unfocus(move = true) { const e = this.eng; if (!e) return; this.eng = null; this.engLamp.intensity = 0; if (e.ours && this.v.doors.want.has(e.lid.name)) this.v.doors.toggle(e.lid, false); if (move) this.home(); else this.back = null; this.v.render(); }

  /* ---------- moving ---------- */
  halt() { cancelAnimationFrame(this.raf); this.raf = 0; this.fly = null; clearTimeout(this.again); }
  kick() { if (this.raf) return; this.last = performance.now(); const step = () => { this.raf = 0; if (!this.v.renderer || !this.on) return; const now = performance.now(), ms = now - this.last, dt = Math.min(.05, ms / 1000); this.last = now; this.speed(ms); if (this.step(dt, now)) this.raf = requestAnimationFrame(step); }; this.raf = requestAnimationFrame(step); }
  // Too slow for the lamps' shadows and haze: go on without them.
  speed(ms) { if (this.lite || ms > 250) return; const T = this.times ||= []; T.push(ms); if (T.length < 24) return; T.sort((a, b) => a - b); const mid = T[12]; this.times = null; if (mid < 55) return; this.lite = true; for (const o of this.LG.children) { if (o.isSpotLight) o.castShadow = false; if (o.name === 'cone') o.visible = false; } }
  step(dt, now) {
    let busy = false; const c = this.v.controls;
    if (this.pos !== this.want || this.vel) { const d = this.want - this.pos, m = Math.min(.34, Math.sqrt(1.6 * Math.abs(d)) + .02) * Math.sign(d); this.vel += clamp(m - this.vel, -.9 * dt, .9 * dt); this.pos += this.vel * dt; if (calm() || Math.abs(this.want - this.pos) < .003 || (this.want - this.pos) * d < 0) { this.pos = this.want; this.vel = 0; } this.pos = clamp(this.pos, 0, 1); this.pose(); busy = true; }
    const f = this.fly; if (f) { const k = calm() ? 1 : clamp((now - f.s) / 900, 0, 1), e = k * k * (3 - 2 * k); this.v.camera.position.lerpVectors(f.p0, f.p1, e); c.target.lerpVectors(f.t0, f.t1, e); c.target.y += this.shift; c.minDistance = Math.min(c.minDistance, .5); if (k === 1) this.fly = null; busy = true; }
    for (const k of ['l', 'r']) { const t = this.blocked(k) ? .13 : 1; if (this.fade[k] === t) continue; busy = true; let a = this.fade[k] + clamp(t - this.fade[k], -3 * dt, 3 * dt); if (Math.abs(a - t) < .01) a = t; this.fade[k] = a;
      for (const o of this.posts[k]) { if (o.material === this.G.led) { o.visible = a > .5; continue; } const m = o.material; m.depthWrite = a === 1; m.opacity = a; } }
    if (busy) { c.update(); this.v.render(); } return busy;
  }
  // A post between the eye and the car, with the car down, turns see-through.
  blocked(k) {
    const s = k === 'l' ? 1 : -1, b = this.box; if (this.pos >= .3 || !b) return false; const e = this.eye();
    return [-.17, .17].some(q => { const o = [e.x, e.z], d = [s * LIFT.POST - e.x, LIFT.Z + q - e.z], lo = [b.min.x, b.min.z], hi = [b.max.x, b.max.z]; let a = 1, z = 99; for (const i of [0, 1]) { if (Math.abs(d[i]) < 1e-6) { if (o[i] < lo[i] || o[i] > hi[i]) return false; continue; } const p = (lo[i] - o[i]) / d[i], r = (hi[i] - o[i]) / d[i]; a = Math.max(a, Math.min(p, r)); z = Math.min(z, Math.max(p, r)); } return a < z; });
  }
  eye() { return this.root.worldToLocal(this.v.camera.position.clone()); }
  // Before every picture: walls and roof between the eye and the car step aside, the eye stays over the floor, and what stands
  // between the eye and the wheel being set is cut away.
  frame() {
    if (!this.on) return; const v = this.v, cam = v.camera, c = v.controls, e = this.eye();
    for (const g of this.G.root.children) { const n = WALLS[g.name]; if (n) g.visible = e.x * n[0] + e.z * n[1] < n[2] - .75; if (g.name === 'bd_ceil') g.visible = e.y < 3.2; }
    const d = cam.position.distanceTo(c.target), part = v.handles?.part, near = part && !this.fly && d < 3.6 ? Math.min(1.1, d * (part === 'susp' ? .3 : .5)) : Math.max(.03, d / 200);
    if (Math.abs(near - cam.near) > .004) { cam.near = near; cam.updateProjectionMatrix(); v.lifted(); }
    c.maxPolarAngle = Math.acos(clamp((this.root.position.y + EYE - c.target.y) / Math.max(.1, d), -1, 1));
    if (!this.raf && ['l', 'r'].some(k => this.fade[k] !== (this.blocked(k) ? .13 : 1))) this.kick();
  }
  dispose() {
    this.halt(); this.v.controls?.removeEventListener('start', this.stop); if (!this.root) return; this.root.removeFromParent(); this.env?.dispose();
    this.own?.traverse(o => o.geometry?.dispose()); for (const m of Object.values(this.keys || {})) { m.map.dispose(); m.dispose(); } this.LG.traverse(o => { o.geometry?.dispose(); o.material?.dispose(); if (o.isLight) o.dispose?.(); });
    this.G.root.traverse(o => { if (!o.isMesh) return; o.geometry.dispose(); for (const t of Object.values(o.material)) if (t?.isTexture) t.dispose(); o.material.dispose(); }); this.G.root.removeFromParent();   // off this view's graphics memory; the room stays for the next car
  }
}
