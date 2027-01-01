// Starter workshop: the room is modelled here, the furniture is the game's own props. Everything is joined by wall and
// material, so the whole place is a few hundred draws at most.
import * as THREE from 'three';
export const SIZE = {X: 3, Z: 4.15, H: 3.5, TOP: 4.9};
/** The two-post lift: posts at x +-POST, how far it goes up at most, the highest a roof may go, where the arms turn, top of an arm on the floor. */
export const LIFT = {POST: 1.68, Z: -.15, RISE: 1.68, HEAD: 3.42, PIVOT: 1.47, ARM: .062};
export async function garage({loadProp, picture, aniso = 8, progress = () => {}}) {
  const {X, Z, H} = SIZE, root = new THREE.Group(); root.name = 'workshop';
  let seed = 7; const rnd = () => { seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
  const canvas = (w, h, f) => { const c = document.createElement('canvas'); c.width = w; c.height = h; f(c.getContext('2d'), w, h); return c; };
  const tex = (c, srgb = true, rx = 1, ry = 1) => { const t = new THREE.CanvasTexture(c); t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace; t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(rx, ry); t.anisotropy = aniso; return t; };
  const std = o => new THREE.MeshStandardMaterial({roughness: .7, metalness: 0, ...o});

  // ---- joining: buckets[side][material] -> one mesh
  const buckets = new Map(), mv = new THREE.Vector3();
  const add = (side, mat, geo, mx) => {
    if (!buckets.has(side)) buckets.set(side, new Map());
    const b = buckets.get(side); if (!b.has(mat)) b.set(mat, []); b.get(mat).push([geo, mx]);
  };
  const flush = () => {
    let draws = 0, tris = 0;
    for (const [side, mats] of buckets) { const g = new THREE.Group(); g.name = side; root.add(g);
      for (const [mat, list] of mats) {
        let nv = 0, ni = 0; for (const [q] of list) { nv += q.attributes.position.count; ni += q.index ? q.index.count : q.attributes.position.count; }
        const P = new Float32Array(nv * 3), N = new Float32Array(nv * 3), U = new Float32Array(nv * 2), C = mat.vertexColors ? new Float32Array(nv * 3).fill(1) : null, I = nv > 65535 ? new Uint32Array(ni) : new Uint16Array(ni);
        let v = 0, w = 0;
        for (const [q, mx] of list) { const p = q.attributes.position, n = q.attributes.normal, u = q.attributes.uv, c = q.attributes.color, nm = new THREE.Matrix3().getNormalMatrix(mx), flip = mx.determinant() < 0;
          for (let i = 0; i < p.count; i++) { mv.fromBufferAttribute(p, i).applyMatrix4(mx).toArray(P, (v + i) * 3); mv.fromBufferAttribute(n, i).applyMatrix3(nm); if (!(mv.lengthSq() > 1e-12)) mv.set(0, 1, 0); mv.normalize().toArray(N, (v + i) * 3); if (u) { U[(v + i) * 2] = u.getX(i); U[(v + i) * 2 + 1] = u.getY(i); } if (C && c) { C[(v + i) * 3] = c.getX(i); C[(v + i) * 3 + 1] = c.getY(i); C[(v + i) * 3 + 2] = c.getZ(i); } }
          const k = q.index ? q.index.count : p.count; for (let i = 0; i < k; i += 3) { const a = [0, 1, 2].map(j => v + (q.index ? q.index.getX(i + j) : i + j)); if (flip) a.reverse(); I.set(a, w); w += 3; }
          v += p.count; }
        const o = new THREE.BufferGeometry(); o.setAttribute('position', new THREE.BufferAttribute(P, 3)); o.setAttribute('normal', new THREE.BufferAttribute(N, 3)); o.setAttribute('uv', new THREE.BufferAttribute(U, 2)); if (C) o.setAttribute('color', new THREE.BufferAttribute(C, 3)); o.setIndex(new THREE.BufferAttribute(I, 1));
        const m = new THREE.Mesh(o, mat); m.castShadow = !mat.userData.flat && !mat.transparent; m.receiveShadow = true; m.renderOrder = mat.userData.order || 0; g.add(m); draws++; tris += ni / 3;
      } }
    return {draws, tris};
  };
  // ---- shapes of my own
  const T = (x, y, z, rx = 0, ry = 0, rz = 0, s = 1) => new THREE.Matrix4().compose(new THREE.Vector3(x, y, z), new THREE.Quaternion().setFromEuler(new THREE.Euler(rx, ry, rz, 'YXZ')), Array.isArray(s) ? new THREE.Vector3(...s) : new THREE.Vector3(s, s, s));
  const box = (side, m, w, h, d, x, y, z, rx, ry, rz) => add(side, m, new THREE.BoxGeometry(w, h, d), T(x, y, z, rx, ry, rz));
  const cyl = (side, m, r, h, x, y, z, rx, ry, rz, r2 = r, n = 20) => add(side, m, new THREE.CylinderGeometry(r2, r, h, n), T(x, y, z, rx, ry, rz));
  const rod = (side, m, a, b, r, n = 8, base = new THREE.Matrix4()) => { const A = new THREE.Vector3(...a), B = new THREE.Vector3(...b), d = B.clone().sub(A), l = d.length(); add(side, m, new THREE.CylinderGeometry(r, r, l, n), base.clone().multiply(new THREE.Matrix4().compose(A.add(B).multiplyScalar(.5), new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), d.normalize()), new THREE.Vector3(1, 1, 1)))); };
  const plane = (side, m, w, h, x, y, z, rx, ry, rz) => { const g = new THREE.PlaneGeometry(w, h); add(side, m, g, T(x, y, z, rx, ry, rz)); };
  const tube = (side, m, pts, r, seg = 80) => add(side, m, new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts.map(p => new THREE.Vector3(...p))), seg, r, 7), new THREE.Matrix4());

  // ---- the game's props
  const props = new Map(), tinted = new Map();
  const mats = (m, tint, dull) => { if (tint == null && !dull) return m; const k = m.uuid + tint + dull; if (!tinted.has(k)) { const c = m.clone(); if (tint != null) c.color.setHex(tint); if (dull) c.color.multiplyScalar(dull); tinted.set(k, c); } return tinted.get(k); };
  const want = new Set();
  const jobs = [];
  /** at: x, z of the middle; y of the underside. o: ry turn, y, s scale, tint, rx/rz tilt, only: tint only these materials */
  const put = (side, name, x, z, o = {}) => { want.add(name); jobs.push(() => {
    const p = props.get(name); if (!p) return;
    const c = p.box.getCenter(new THREE.Vector3()), lift = o.mid ? c.y : p.box.min.y;
    const mx = T(x, o.y || 0, z, o.rx, o.ry, o.rz, o.s ?? 1).multiply(new THREE.Matrix4().makeTranslation(-c.x, -lift, -c.z));
    p.parts.forEach((q, i) => add(side, Array.isArray(o.paint) ? o.paint[i] : o.paint && (!o.only || o.only.includes(i)) ? o.paint : mats(q.mat, o.only && !o.only.includes(i) ? null : o.tint, o.dull), q.geo, mx));
    if (o.shade !== 0 && !o.y && !o.rx && !o.rz) { const s = p.box.getSize(new THREE.Vector3()), k = [].concat(o.s ?? 1); blob(x, z, s.x * k[0] + .28, s.z * (k[2] ?? k[0]) + .28, o.ry || 0, o.shade ?? .75); }
  }); };
  // soft dark patch where something meets the floor
  const blobTex = tex(canvas(64, 64, (g, w) => { const im = g.createImageData(w, w); for (let y = 0; y < w; y++) for (let x = 0; x < w; x++) { const f = v => { const e = Math.min(v, 1 - v) * 4.2; return Math.min(1, e * e * (3 - 2 * Math.min(1, e))); }; im.data[(y * w + x) * 4 + 3] = 255 * Math.max(0, f((x + .5) / w) * f((y + .5) / w)); } g.putImageData(im, 0, 0); }));
  const blobMats = new Map();
  const blob = (x, z, w, d, ry, a) => { const k = a.toFixed(1); if (!blobMats.has(k)) { const m = new THREE.MeshBasicMaterial({map: blobTex, color: 0, transparent: true, opacity: +k * .8, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2}); m.userData = {flat: 1, order: 1}; blobMats.set(k, m); } plane('bd_floor', blobMats.get(k), w, d, x, .004, z, -Math.PI / 2, 0, ry); };

  // ---- surfaces
  const FW = 2048, m2p = FW / (X * 2), FH = Math.round(m2p * Z * 2);
  const wear = canvas(FW, FH, (g, w, h) => {
    g.fillStyle = '#514f4a'; g.fillRect(0, 0, w, h);
    const blot = (x, y, r, c) => { const q = g.createRadialGradient(x, y, 0, x, y, r); q.addColorStop(0, c); q.addColorStop(1, 'rgba(0,0,0,0)'); g.fillStyle = q; g.fillRect(x - r, y - r, r * 2, r * 2); };
    for (let i = 0; i < 260; i++) blot(rnd() * w, rnd() * h, 60 + rnd() * 330, rnd() < .5 ? 'rgba(170,166,155,.07)' : 'rgba(12,12,11,.12)');
    // the bay is painted on in red, as in the picture; worn through where cars roll
    const px = x => (x + X) * m2p, pz = z => (z + Z) * m2p, line = (x, z, a, b) => g.fillRect(px(x), pz(z), a * m2p, b * m2p);
    g.fillStyle = 'rgba(116,42,36,.62)'; line(-1.4, -4.15, .08, 6.85); line(1.32, -4.15, .08, 6.85); line(-1.4, 2.7, 2.8, .08);
    for (const s of [-1, 1]) for (let i = 0; i < 6; i++) { g.save(); g.translate(px(s * 3.3), pz(-1.6 + i * .001)); g.restore(); }
    // bare concrete showing
    for (let i = 0; i < 2600; i++) { const t = rnd() < .55, x = t ? px((rnd() < .5 ? -1 : 1) * .78 + (rnd() - .5) * .5) : rnd() * w, y = t ? rnd() * h * .72 : rnd() * h, n = 9 + rnd() * 9 | 0, rr = 1 + Math.pow(rnd(), 5) * 24; g.fillStyle = `rgba(${132 + rnd() * 20},${130 + rnd() * 18},${122 + rnd() * 16},${.05 + rnd() * .15})`; g.beginPath(); for (let k = 0; k < n; k++) { const a = k / n * 6.28, r = rr * (.35 + rnd() * .9); g.lineTo(x + Math.cos(a) * r, y + Math.sin(a) * r * 1.4); } g.fill(); }
    // tire marks and oil
    for (const s of [-.78, .78]) for (let k = 0; k < 5; k++) { g.strokeStyle = `rgba(12,13,12,${.07 + rnd() * .08})`; g.lineWidth = 34 + rnd() * 16; g.beginPath(); g.moveTo(px(s + (rnd() - .5) * .3), 0); g.bezierCurveTo(px(s + (rnd() - .5) * .3), h * .3, px(s + (rnd() - .5) * .1), h * .5, px(s), h * (.66 + rnd() * .06)); g.stroke(); }
    for (let i = 0; i < 16; i++) blot(px((rnd() - .5) * 2.4), pz(-2 + rnd() * 4.4), 14 + rnd() * 80, 'rgba(8,8,6,.42)');
    for (let i = 0; i < 40; i++) blot(rnd() * w, rnd() * h, 6 + rnd() * 26, 'rgba(8,8,6,.35)');
    for (let i = 0; i < 90; i++) { const x = px((rnd() - .5) * 3.2), y = pz(-2.6 + rnd() * 5.4), r = 12 + Math.pow(rnd(), 3) * 60; for (let k = 0; k < 4; k++) blot(x + (rnd() - .5) * r, y + (rnd() - .5) * r * .7, r * (.5 + rnd() * .5), 'rgba(16,14,10,.2)'); }
    // joints and cracks
    g.strokeStyle = 'rgba(8,10,8,.55)'; g.lineWidth = 4; for (const z of [-1.55, 1.45]) { g.beginPath(); g.moveTo(0, pz(z)); g.lineTo(w, pz(z)); g.stroke(); } g.beginPath(); g.moveTo(px(.04), 0); g.lineTo(px(.04), h); g.stroke();
    g.lineWidth = 1.6; g.strokeStyle = 'rgba(8,10,8,.6)'; for (let i = 0; i < 14; i++) { let x = rnd() * w, y = rnd() * h, a = rnd() * 6.28; g.beginPath(); g.moveTo(x, y); for (let k = 0; k < 26; k++) { a += (rnd() - .5) * .9; x += Math.cos(a) * 14; y += Math.sin(a) * 14; g.lineTo(x, y); } g.stroke(); }
    const im = g.getImageData(0, 0, w, h), d = im.data; for (let i = 0; i < d.length; i += 4) { const n = (rnd() - .5) * 15; d[i] += n; d[i + 1] += n; d[i + 2] += n; } g.putImageData(im, 0, 0);
  });
  const rough = canvas(512, 512, (g, w, h) => { g.fillStyle = 'rgb(0,120,0)'; g.fillRect(0, 0, w, h); for (let i = 0; i < 260; i++) { const x = rnd() * w, y = rnd() * h, r = 12 + rnd() * 70, q = g.createRadialGradient(x, y, 0, x, y, r), v = rnd() < .5 ? 190 : 70; q.addColorStop(0, `rgba(0,${v},0,.3)`); q.addColorStop(1, `rgba(0,${v},0,0)`); g.fillStyle = q; g.fillRect(0, 0, w, h); } });
  // corrugated sheet: 5 ribs in a meter; dirt runs down from the bolts
  const sheet = (base, stain) => canvas(1024, 1024, (g, w, h) => { const n = 10; for (let k = 0; k < n; k++) { const x = k * w / n, q = g.createLinearGradient(x, 0, x + w / n, 0); const s = (v, a) => q.addColorStop(v, a); s(0, `rgba(0,0,0,.42)`); s(.1, 'rgba(0,0,0,.1)'); s(.25, 'rgba(255,255,255,.12)'); s(.55, 'rgba(255,255,255,.03)'); s(.7, 'rgba(0,0,0,.12)'); s(.85, 'rgba(0,0,0,.45)'); s(1, 'rgba(0,0,0,.42)'); g.fillStyle = base; g.fillRect(x, 0, w / n + 1, h); g.fillStyle = q; g.fillRect(x, 0, w / n + 1, h); }
    for (let i = 0; i < 150; i++) { const x = rnd() * w, y = rnd() * h * .8, l = 60 + rnd() * 340, q = g.createLinearGradient(0, y, 0, y + l); q.addColorStop(0, stain); q.addColorStop(1, 'rgba(0,0,0,0)'); g.fillStyle = q; g.fillRect(x, y, 2 + rnd() * 9, l); }
    for (const y of [40, 540]) for (let k = 0; k < n; k++) { g.fillStyle = 'rgba(20,18,15,.8)'; g.beginPath(); g.arc((k + .4) * w / n, y, 4, 0, 7); g.fill(); }
    g.fillStyle = 'rgba(0,0,0,.35)'; g.fillRect(0, 510, w, 5); });
  const ribBump = canvas(256, 8, (g, w, h) => { for (let x = 0; x < w; x++) { const v = (x / w * 10) % 1, k = v < .12 ? v / .12 : v < .62 ? 1 : v < .74 ? 1 - (v - .62) / .12 : 0; g.fillStyle = `rgb(${k * 255},${k * 255},${k * 255})`; g.fillRect(x, 0, 1, h); } });
  const clad = (w, h, c) => { const m = std({map: tex(c, true, w / 2, h / 2), bumpMap: tex(ribBump, false, w / 2, 1), bumpScale: 3.2, roughness: .62, metalness: .25}); m.userData.flat = 1; return m; };
  const beige = sheet('#5d5f5a', 'rgba(40,30,20,.2)');
  const M = {
    floor: std({map: tex(wear), roughnessMap: tex(rough, false, 2, 2), roughness: 1, color: 0xffffff}),
    dado: std({color: 0x2c3534, roughness: .75}), sill: std({color: 0x23282a, roughness: .6, metalness: .3}),
    steel: std({color: 0x34383a, roughness: .55, metalness: .5}), dark: std({color: 0x17191b, roughness: .6, metalness: .4}), roof: std({map: tex(sheet('#34363a', 'rgba(60,36,20,.2)'), true, X, Z), roughness: .85}),
    rust: std({color: 0x5a3526, roughness: .8, metalness: .2}), white: std({color: 0xd9dad6, roughness: .5}), red: std({color: 0xa81e1b, roughness: .42, metalness: .2}), blue: std({color: 0x1f4694, roughness: .5, metalness: .15}), alu: std({color: 0xb4b9bd, roughness: .32, metalness: .85}),
    rubber: std({color: 0x121213, roughness: .92}), yellow: std({color: 0xd8a41a, roughness: .55}), hose: std({color: 0xc65a18, roughness: .6}), chrome: std({color: 0xdfe3e6, roughness: .16, metalness: 1}), black: std({color: 0x0c0d0e, roughness: .5}), card: std({color: 0x9c7a52, roughness: .9}),
    seat: std({color: 0xe0a800, roughness: .7, metalness: 0, envMapIntensity: .5}), gel: std({color: 0xe4e4e0, roughness: .22, metalness: .05}), hood: std({color: 0xa3201c, roughness: .28, metalness: .15, side: THREE.DoubleSide}), disc: std({color: 0x8d9194, roughness: .35, metalness: .8}), tread: std({color: 0x1b1b1c, roughness: .9}),
    post: std({color: 0x173f96, roughness: .36, metalness: .25}), arm: std({color: 0xd9ab12, roughness: .45, metalness: .15}), led: new THREE.MeshBasicMaterial({color: 0x2a2c2e}),
    bulb: new THREE.MeshBasicMaterial({color: new THREE.Color(7, 7.1, 7.4)}), tubeOn: new THREE.MeshBasicMaterial({color: new THREE.Color(1.1, 1.2, 1.3)}),
  };
  const grain = (base, n) => canvas(512, 128, (g, w, h) => { g.fillStyle = base; g.fillRect(0, 0, w, h); for (let i = 0; i < n; i++) { const y = rnd() * h; g.strokeStyle = rnd() < .5 ? `rgba(60,34,14,${.06 + rnd() * .2})` : `rgba(255,220,170,${rnd() * .1})`; g.lineWidth = .6 + rnd() * 2; g.beginPath(); g.moveTo(0, y); g.bezierCurveTo(w * .3, y + (rnd() - .5) * 14, w * .6, y + (rnd() - .5) * 14, w, y); g.stroke(); } for (let i = 0; i < 5; i++) { g.fillStyle = 'rgba(50,26,10,.6)'; g.beginPath(); g.ellipse(rnd() * w, rnd() * h, 7, 4, 0, 0, 7); g.fill(); } });
  M.wood = std({map: tex(grain('#9a7448', 160)), roughness: .85});
  M.floor.userData.flat = M.roof.userData.flat = M.dado.userData.flat = M.bulb.userData.flat = M.tubeOn.userData.flat = 1;
  plane('bd_floor', M.floor, X * 2, Z * 2, 0, 0, 0, -Math.PI / 2);
  // the yard outside, so there is ground past the floor when a wall steps aside
  { const yard = std({map: tex(canvas(512, 512, (g, w, h) => { g.fillStyle = '#3b3a37'; g.fillRect(0, 0, w, h); for (let i = 0; i < 9000; i++) { const v = 30 + rnd() * 60; g.fillStyle = `rgba(${v},${v},${v * .95},.35)`; g.fillRect(rnd() * w, rnd() * h, 1 + rnd() * 2, 1 + rnd() * 2); } }), true, 14, 14), roughness: .95, color: 0x8a8a88}); yard.userData.flat = 1; plane('bd_yard', yard, 40, 40, 0, -.02, 0, -Math.PI / 2); }
  // roof with flat steel trusses
  const {TOP} = SIZE, SL = Math.hypot(X + .1, TOP - H), RA = Math.atan2(TOP - H, X);
  const beam = (side, m, a, b, w, h) => { const A = new THREE.Vector3(...a), d = new THREE.Vector3(...b).sub(A), l = d.length(); const g = new THREE.BoxGeometry(l, h, w), u = g.attributes.uv; for (let i = 0; i < u.count; i++) u.setX(i, u.getX(i) * l / 1.2); add(side, m, g, new THREE.Matrix4().compose(A.addScaledVector(d, .5), new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(1, 0, 0), d.normalize()), new THREE.Vector3(1, 1, 1))); };
  for (const s of [-1, 1]) { plane('bd_ceil', M.roof, SL, Z * 2, s * X / 2, (H + TOP) / 2 + .1, 0, Math.PI / 2, s * -RA, 0);
    for (const k of [.12, .37, .62, .87]) beam('bd_ceil', M.wood, [s * X * k, TOP + .05 - (TOP - H) * k, -Z], [s * X * k, TOP + .05 - (TOP - H) * k, Z], .045, .09); }
  for (const z of [-3.95, -2.75, -1.15, 1.0, 2.75, 3.95]) { const y0 = H + .06, W4 = [.045, .14];
    beam('bd_ceil', M.wood, [-X, y0, z], [X, y0, z], ...W4); for (const s of [-1, 1]) { beam('bd_ceil', M.wood, [s * X, H + .04, z], [0, TOP - .06, z], ...W4); beam('bd_ceil', M.wood, [s * X * .5, y0, z + .045], [s * X * .5, (H + TOP) / 2 - .04, z + .045], .045, .09); beam('bd_ceil', M.wood, [s * X * .5, y0, z + .045], [0, TOP - .1, z + .045], .045, .09); box('bd_ceil', M.alu, .2, .11, .006, s * X * .5, y0, z - .026); }
    beam('bd_ceil', M.wood, [0, y0, z], [0, TOP - .1, z], .045, .09); box('bd_ceil', M.alu, .22, .11, .006, 0, y0, z - .026); }

  // ---- walls. Each is built facing +z, then turned into place.
  const W = {back: T(0, 0, Z, 0, Math.PI), front: T(0, 0, -Z), left: T(X, 0, 0, 0, -Math.PI / 2), right: T(-X, 0, 0, 0, Math.PI / 2)};
  const inWall = (side, f) => { const keep = buckets.get('tmp'); buckets.delete('tmp'); f(); const t = buckets.get('tmp'); buckets.delete('tmp'); if (keep) buckets.set('tmp', keep); for (const [m, l] of t || []) for (const [g, mx] of l) add('bd_wall_' + side, m, g, W[side].clone().multiply(mx)); };
  const glass = tex(canvas(256, 256, (g, w, h) => { const q = g.createLinearGradient(0, 0, 0, h); q.addColorStop(0, '#cfe0e2'); q.addColorStop(1, '#8fa5a6'); g.fillStyle = q; g.fillRect(0, 0, w, h); for (let x = 0; x < w; x += 8) { g.fillStyle = 'rgba(20,40,40,.28)'; g.fillRect(x, 0, 3, h); g.fillStyle = 'rgba(255,255,255,.2)'; g.fillRect(x + 4, 0, 2, h); } for (let i = 0; i < 40; i++) { g.fillStyle = `rgba(40,45,30,${rnd() * .22})`; g.fillRect(rnd() * w, h * (.4 + rnd() * .6), 2 + rnd() * 5, h); } }));
  const pane = new THREE.MeshBasicMaterial({map: glass, color: new THREE.Color(.3, .31, .29)}); pane.userData.flat = 1;
  const windows = xs => xs.forEach(x => { plane('tmp', pane, 1.7, .56, x, 2.66, .03); for (const e of [-.85, -.283, .283, .85]) box('tmp', M.sill, .045, .62, .07, x + e, 2.66, .04); for (const y of [2.36, 2.96]) box('tmp', M.sill, 1.78, .05, .09, x, y, .045); });
  const wall = (side, len, more, holes) => inWall(side, () => {
    if (!holes) { plane('tmp', clad(len, H - 1, beige), len, H - 1, 0, 1 + (H - 1) / 2, 0); plane('tmp', M.dado, len, 1, 0, .5, 0); }
    else { const [a, b, t] = holes; for (const [x0, x1] of [[-len / 2, a], [b, len / 2]]) { const w = x1 - x0; plane('tmp', clad(w, H - 1, beige), w, H - 1, (x0 + x1) / 2, 1 + (H - 1) / 2, 0); plane('tmp', M.dado, w, 1, (x0 + x1) / 2, .5, 0); } plane('tmp', clad(b - a, H - t, beige), b - a, H - t, (a + b) / 2, (H + t) / 2, 0); }
    for (const x of side === 'back' ? [-X, -1.95, 0, 1.95, X] : [-2, -1, 0, 1, 2].map(i => i * len / 4)) { if (holes && x > holes[0] - .1 && x < holes[1] + .1) continue; box('tmp', M.wood, .09, H, .12, x, H / 2, .06); }
    if (side === 'back' || side === 'front') { const g = new THREE.ShapeGeometry(new THREE.Shape([new THREE.Vector2(-len / 2, H - .01), new THREE.Vector2(len / 2, H - .01), new THREE.Vector2(0, TOP)])); const m = clad(2, 2, beige); add('tmp', m, g, T(0, 0, 0)); }
    else beam('tmp', M.wood, [-len / 2, H - .05, .06], [len / 2, H - .05, .06], .12, .1);
    if (!holes) box('tmp', M.sill, len, .06, .05, 0, 1, .025);
    more?.();
  });

  // pictures on paper, cloth and vinyl
  const pic = {}; await Promise.all(['a', 'b', 'c', 'd', 'e', 'f'].map(async k => { pic[k] = await picture('ph_' + k); }));
  const st = {}; await Promise.all([1,6,12,13,19,21,25,26,27,29,34,36,39,61,71,82,87,94,103,126,135,142,144,150,162,177,190,213,222,236,245,248,266,279,284,298,309,310].map(async k => { st[k] = await picture('st_' + k); }));
  const print = (c, o = {}) => { const m = std({map: tex(c), roughness: .55, ...o}); m.userData.flat = 1; return m; };
  const frame = (x, y, w, h, c, wood = M.black) => { box('tmp', wood, w + .07, h + .07, .03, x, y, .137); plane('tmp', print(c, {roughness: .25}), w, h, x, y, .155); };
  const grade = (im, top, bottom, o = {}) => canvas(768, 512, (g, w, h) => {      // a photo of a car, printed as a poster
    const q = g.createLinearGradient(0, 0, 0, h * .75); q.addColorStop(0, top); q.addColorStop(1, bottom); 
    g.filter = o.filter || 'none'; g.drawImage(im, 0, 0, w, h); g.filter = 'none'; g.globalCompositeOperation = 'lighten'; g.fillStyle = q; g.fillRect(0, 0, w, h); g.globalCompositeOperation = 'source-over';
    if (o.text) { g.fillStyle = o.ink || '#fff'; g.font = 'italic 900 66px Arial, sans-serif'; g.fillText(o.text, 28, h - 34); } if (o.edge) { g.strokeStyle = '#f2f0e8'; g.lineWidth = 34; g.strokeRect(0, 0, w, h); }
  });
  const slap = (g, k, x, y, w, rot = 0, bg, pad = .1) => { const im = st[k]; if (!im) return; const h = w * im.height / im.width; g.save(); g.translate(x, y); g.rotate(rot); if (bg) { g.fillStyle = bg; g.fillRect(-w * (.5 + pad), -h / 2 - w * pad, w * (1 + pad * 2), h + w * pad * 2); } g.drawImage(im, -w / 2, -h / 2, w, h); g.restore(); };
  const stickers = canvas(1024, 640, (g, w, h) => { g.fillStyle = '#1f4694'; g.fillRect(0, 0, w, h);
    const L = [[135,150,90,250,-.03,'#111'],[61,390,70,230,.02,'#17181a'],[94,620,80,220,-.04,'#fff'],[245,820,110,130,.05],[103,930,240,130,-.06],[177,110,220,190,.04,'#1a1a1a'],[71,310,200,150,-.02,'#fff'],[309,500,190,210,.03,'#fff'],[310,700,240,130,.1],[248,210,350,220,-.05,'#f4f0e6'],[39,440,310,210,.02,'#0f0f10'],[87,640,370,200,-.03,'#f6f6f4'],[150,830,380,105,.04],[144,90,460,170,.03],[162,330,440,230,.05,'#101113'],[213,560,470,220,-.04,'#fff'],[190,770,520,200,.03,'#c9281e'],[222,960,500,110,-.05],[236,130,560,200,-.03,'#fff'],[266,380,560,230,.02,'#f7e9c8'],[25,600,570,180,-.02,'#b3261e'],[298,930,390,190,.02,'#22252b'],[126,960,70,110,0],[27,520,590,190,.03,'#1c2e6b']];
    for (const s of L) slap(g, s[0], s[1], s[2], s[3], s[4], s[5]); });
  const flag = canvas(1024, 512, (g, w, h) => { g.fillStyle = '#15171b'; g.fillRect(0, 0, w, h); g.fillStyle = '#ff4b2e'; g.fillRect(0, h - 74, w, 18); g.fillRect(0, h - 44, w, 8); g.fillStyle = '#f4f2ec'; g.textAlign = 'center'; g.font = 'italic 900 178px "Arial Black", Arial, sans-serif'; g.fillText('DB STANCE', w / 2, 232, w - 90); g.font = '900 112px "Arial Black", Arial, sans-serif'; g.fillStyle = '#ff4b2e'; g.fillText('LAB', w / 2, 362); g.fillStyle = 'rgba(255,255,255,.7)'; g.font = '700 34px "Yu Gothic","Meiryo",sans-serif'; g.fillText('ワークショップ', w / 2 + 300, 352);
    for (let x = 0; x < w; x++) { const v = Math.sin(x / 61) * .5 + Math.sin(x / 23 + 1) * .22; g.fillStyle = v > 0 ? `rgba(255,255,255,${v * .09})` : `rgba(0,0,0,${-v * .3})`; g.fillRect(x, 0, 1, h); } });
  const cloth = (c, w, h, x, y, z, sag = .05) => { const g = new THREE.PlaneGeometry(w, h, 40, 14), p = g.attributes.position; for (let i = 0; i < p.count; i++) { const u = p.getX(i) / w + .5, v = .5 - p.getY(i) / h; p.setZ(i, Math.sin(u * 17) * .012 * (.3 + v) + Math.sin(u * 5 + v * 2) * .02); p.setY(i, p.getY(i) - Math.sin(u * Math.PI) * sag); } g.computeVertexNormals(); add('tmp', print(c, {roughness: .85, side: THREE.DoubleSide}), g, T(x, y, z)); for (const s of [-1, 1]) cyl('tmp', M.alu, .012, .03, x + s * (w / 2 - .03), y + h / 2 - .03, z + .01, Math.PI / 2); };

  // back wall, what the first view looks at
  const hand = '"Segoe Print","Ink Free","Comic Sans MS",cursive', board = canvas(768, 512, (g, w, h) => { g.fillStyle = '#e9ebea'; g.fillRect(0, 0, w, h); for (let i = 0; i < 26; i++) { g.strokeStyle = `rgba(60,80,120,${rnd() * .05})`; g.lineWidth = 20 + rnd() * 40; g.beginPath(); g.moveTo(rnd() * w, rnd() * h); g.lineTo(rnd() * w, rnd() * h); g.stroke(); } g.fillStyle = '#b3241d'; g.font = '700 58px ' + hand; g.fillText('TO DO', 40, 80); g.fillStyle = '#1d2f6e'; g.font = '44px ' + hand; ['oil + filter', 'rear coilovers', 'camber -8 (!!)', 'roll fenders', 'find 10mm socket'].forEach((t, i) => { g.fillText(t, 100, 160 + i * 72); g.strokeStyle = '#1d2f6e'; g.lineWidth = 4; g.strokeRect(46, 128 + i * 72, 32, 32); if (i < 2) { g.strokeStyle = '#2c7a3c'; g.lineWidth = 7; g.beginPath(); g.moveTo(48, 144 + i * 72); g.lineTo(62, 158 + i * 72); g.lineTo(88, 118 + i * 72); g.stroke(); } }); g.strokeStyle = '#222'; g.lineWidth = 5; g.beginPath(); g.moveTo(500, 200); g.bezierCurveTo(530, 130, 640, 130, 690, 200); g.lineTo(735, 215); g.lineTo(735, 250); g.lineTo(480, 250); g.lineTo(480, 210); g.closePath(); g.stroke(); for (const x of [530, 690]) { g.beginPath(); g.arc(x, 252, 24, 0, 7); g.stroke(); } });
  const outlet = (x, y) => { box('tmp', M.alu, .075, .12, .045, x, y, .14); box('tmp', M.white, .05, .09, .008, x, y, .165); rod('tmp', M.alu, [x, y + .06, .14], [x, H, .14], .011, 6); };
  wall('back', X * 2, () => { windows([-1.0]); outlet(.02, 1.15);
    cloth(flag, 1.7, .85, 1.95, 2.5, .13);
    frame(-2.45, 2.25, .78, .52, grade(pic.a, '#26323a', '#5b4636', {filter: 'brightness(1.5)'})); });
  wall('left', Z * 2, () => { windows([-2.9, 1.0]); outlet(.08, 1.2);
    frame(-.72, 2.42, .84, .56, grade(pic.b, '#2b3b52', '#a0725a', {filter: 'brightness(1.7) saturate(1.3)'})); frame(.3, 1.72, .66, .44, grade(pic.c, '#333', '#777', {filter: 'grayscale(1) brightness(1.7)'})); frame(-.35, 1.62, .54, .36, grade(pic.e, '#6b2430', '#c46a3e', {filter: 'brightness(1.5)'}));
  });
  wall('right', Z * 2, () => { windows([-1.04]); frame(-2.35, 1.72, .9, .6, board, M.alu); outlet(-1.05, 1.15);
    box('tmp', M.sill, 1.02, 2.14, .06, 2.62, 1.07, .04); box('tmp', M.blue, .9, 2.02, .06, 2.62, 1.02, .06); plane('tmp', print(stickers, {roughness: .4}), .78, .4875, 2.62, 1.45, .095); for (const y of [1.18, 1.72]) box('tmp', M.alu, .82, .03, .02, 2.62, y, .1); box('tmp', M.alu, .74, .16, .01, 2.62, .2, .095); cyl('tmp', M.chrome, .03, .05, 2.97, 1.02, .12, Math.PI / 2); box('tmp', M.chrome, .13, .025, .025, 2.92, 1.02, .15);
    frame(.95, 2.3, .84, .56, grade(pic.d, '#1d3a3a', '#5a8a72', {filter: 'brightness(1.6)'})); frame(.0, 2.1, .6, .4, grade(pic.f, '#444', '#999', {filter: 'grayscale(1) brightness(1.8)', edge: 1}));
  });
  const slats = canvas(64, 1024, (g, w, h) => { for (let i = 0; i < 32; i++) { const y = i * h / 32, q = g.createLinearGradient(0, y, 0, y + h / 32); q.addColorStop(0, '#2b2e30'); q.addColorStop(.15, '#a5a9a7'); q.addColorStop(.7, '#8a8f8d'); q.addColorStop(1, '#3a3d3f'); g.fillStyle = q; g.fillRect(0, y, w, h / 32 + 1); } });
  const DW = 1.45, DH = 2.55;
  wall('front', X * 2, () => { const d = std({map: tex(slats), roughness: .5, metalness: .45}); d.userData.flat = 1; plane('tmp', d, DW * 2, DH, 0, DH / 2, -.06); for (const s of [-1, 1]) box('tmp', M.steel, .14, DH + .1, .16, s * (DW + .05), DH / 2, .04); box('tmp', M.steel, DW * 2 + .3, .42, .4, 0, DH + .2, .16); box('tmp', M.rubber, DW * 2, .07, .06, 0, .035, -.03); 
    for (const s of [-1, 1]) for (let i = 0; i < 5; i++) box('tmp', i % 2 ? M.black : M.yellow, .15, .2, .17, s * (DW + .05), .1 + i * .2, .042); }, [-DW, DW, DH]);

  // ---- hanging lamps
  const lamps = [[-1.9, -2.75], [1.9, -2.75], [-1.9, 2.75], [1.9, 2.75]].map(([x, z]) => ({x, y: 3.0, z}));
  for (const l of lamps) { put('bd_ceil', 'light_pendant_mtl_01c', l.x, l.z, {y: l.y - .03, shade: 0}); add('bd_ceil', M.bulb, new THREE.SphereGeometry(.075, 16, 12), T(l.x, l.y + .06, l.z)); rod('bd_ceil', M.black, [l.x, l.y + .2, l.z], [l.x, H + .02, l.z], .008, 6); }

  // ================= furniture. back wall: z = +5.7, facing -z
  const B = 'bd_wall_back', L = 'bd_wall_left', R = 'bd_wall_right', F = 'bd_wall_front', P = Math.PI, C = 'bd_mid';
  const bz = d => Z - .16 - d / 2;
  // tool chest with its top box
  put(B, 'tool_trolley_01a', 2.35, bz(.49), {ry: P, dull: .72}); put(B, 'tool_topchest_01c', 2.35, bz(.5), {ry: P, y: 1.08, s: [.86, .8, .62], shade: 0, dull: .72});
  put(B, 'toolbox_02a_anim', 2.62, bz(.42), {ry: P + .12, y: 1.49, s: .8}); put(B, 'spraypaint_01a', 2.1, bz(.4), {y: 1.49}); put(B, 'spraypaint_01a', 1.98, bz(.46), {y: 1.49, tint: 0xd0604a});
  // workbench
  put(B, 'workbench_wood_03a', .9, bz(.7), {ry: P, s: [1.16, 1, 1]}); put(B, 'tool_pegboard_01a', 1.0, Z - .1, {ry: P, y: 1.2, s: [1.2, .95, 1]}); 
  put(B, 'light_utility_fluoro_02a', 1.0, Z - .34, {y: 2.18}); box(B, M.tubeOn, 1.1, .02, .1, 1.0, 2.165, Z - .34);
  put(B, 'tool_bench_vice_01a', 1.42, bz(.95), {ry: P, y: .9}); put(B, 'tool_bench_grinder_01a', 1.05, bz(.42), {ry: P, y: .9}); put(B, 'toolbox_03a', .12, bz(.45), {ry: P + .3, y: .9});
  put(B, 'tool_impact_driver_01a', .52, bz(.9), {rx: P / 2, ry: .7, y: .95, mid: 1}); put(B, 'radio_alarm_01a', .55, bz(.35), {ry: P - .15, y: .9, s: 1.4}); put(B, 'cup_mug_01a', .78, bz(.75), {y: .9, tint: 0xb03a2a}); put(B, 'cs_rag_cleaning_01a', .28, bz(.95), {ry: .4, y: .9, tint: 0x9d2f28}); put(B, 'magazine_auto_01a', .82, bz(1.05), {ry: 2.7, y: .9}); put(B, 'tool_ratchet_01a', .62, bz(1.12), {rx: P / 2, ry: 1.2, y: .915, mid: 1});
  put(B, 'box_cardboard_15a', 1.2, bz(.6), {ry: 1.5, y: .22, s: .8}); put(B, 'auto_oil_kinetline_01a', .5, bz(.5), {ry: P, y: .22}); put(B, 'auto_oil_oilio_01a', .22, bz(.5), {ry: P + .2, y: .22, s: .85});
  put(B, 'chair_stool_14a', .3, 3.22, {ry: .5});
  // shelf of oils and boxes
  const shelf = (side, x, z, ry, goods) => { put(side, 'shelf_metal_01a', x, z, {ry}); for (const [n, dx, lv, o = {}] of goods) put(side, n, x + Math.cos(ry) * dx, z - Math.sin(ry) * dx, {y: [.13, .67, 1.21, 1.75, 2.0][lv] , ...o, ry: ry + (o.ry || 0)}); };
  shelf(B, -.95, bz(.49), P, [['auto_oil_kinetline_01a', -.55, 2], ['auto_oil_kinetline_01a', -.3, 2, {ry: .1}], ['auto_oil_greasenation_02a', -.08, 2], ['auto_oil_greasenation_02a', .06, 2], ['auto_oil_greasenation_02a', .2, 2, {ry: .2}], ['auto_oil_oilio_01a', .48, 2], ['box_cardboard_14a', -.42, 1, {s: .9}], ['toolbox_02a_anim', .3, 1, {s: .9}], ['crate_plastic_11a', -.32, 0, {}], ['auto_mod_brakedisc_01a', .3, 0, {paint: M.disc}], ['auto_mod_brakedisc_01a', .3, 0, {y: .19, paint: M.disc}], ['auto_mod_brakedisc_01a', .32, 0, {y: .25, ry: .4, paint: M.disc}], ['box_cardboard_13b', -.35, 3, {s: .85, ry: P / 2}], ['box_cardboard_04a', .32, 3, {s: .85, ry: P / 2 + .1}]]);
  // corner: the big crate with a racing seat on top (owner, 31 Dec 2026)
  put(B, 'crate_wood_06a', -2.3, 3.42, {ry: P}); put(B, 'box_cardboard_13b', -2.72, 3.75, {ry: 1.7, y: 1.3, s: .6}); put(B, 'cmn_seat_lf_race_03', -2.16, 3.28, {ry: .42, y: 1.3, paint: [M.black, M.black, M.seat]});
  put(B, 'crate_plastic_02a', -.75, 3.22, {ry: 1.62}); put(B, 'crate_plastic_02a', -.77, 3.22, {ry: 1.56, y: .22, shade: 0});
  // ================= left wall, facing -x
  const lx = d => X - .16 - d / 2, QL = -P / 2, QR = P / 2;
  shelf(L, lx(.49), 2.4, QL, [['box_cardboard_03a', -.4, 3, {s: .7}], ['auto_mod_coilspring_01a', -.52, 2, {tint: 0xd86a1c}], ['auto_mod_coilspring_01a', -.28, 2, {tint: 0xd86a1c}], ['auto_mod_siliconepipe_01a', .25, 2, {}], ['auto_mod_sw_01a', .32, 2, {y: 1.3, rx: -1.2, mid: 1}], ['crate_plastic_11a', .3, 1], ['tool_impactbox_03a', -.35, 1, {}], ['crate_wood_08a', -.3, 0, {ry: 1.57, s: .75}], ['box_cardboard_15a', .36, 0, {ry: 1.57, s: .6}]]);
  put(L, 'fridge_wyman_scrapyard_01a', lx(.7), 1.15, {ry: QL}); put(L, 'speaker_portable_01a', lx(.75), 1.02, {ry: QL + .3, y: .84}); put(L, 'magazine_pile_01a', lx(.6), 1.32, {ry: 1, y: .84, s: .85});
  put(L, 'tool_broom_02a', X - .16, .48, {ry: QL, rx: -.08});
  put(L, 'shelf_tyres_02a', lx(.86), -1.3, {ry: QL, dull: .85, paint: M.tread, only: [1]});
  put(L, 'lowrider_tyre_new_01b', 2.58, -2.5, {ry: .3}); put(L, 'car_wheel_hub_01a', 2.2, -2.3, {ry: -1.2, rx: -.25, y: .02}); put(L, 'barrel_metal_arrow_01a', 2.62, -3.72, {ry: 1.2, dull: .85});
  put(L, 'engine_hoist_02a', 2.0, -3.15, {ry: QL - .25});
  // ================= right wall, facing +x
  const rx = d => -X + .16 + d / 2;
  put(R, 'tool_drawer_pinstripes_01a', rx(.6), 2.2, {ry: QR, dull: .7}); put(R, 'tool_socket_set_01a', rx(.6), 2.0, {ry: QR + .2, y: .91}); put(R, 'laptop_01a', rx(.6), 2.45, {ry: QR - .2, y: .91});
  put(R, 'tool_press_02a', rx(.7), 1.12, {ry: QR, dull: .8});
  put(R, 'elegy_bonnet_03', rx(.3), -.85, {rx: -1.38, ry: QR, y: .655, mid: 1, paint: M.hood}); blob(rx(.3), -.85, .6, 1.6, 0, .8);
  put(R, 'extinguisher_01a', rx(.1), -1.85, {ry: QR, y: .75}); put(R, 'electricbox_24a', -X + .1, -3.45, {ry: QR, y: 1.5, s: .8}); put(R, 'clock_wall_01a', -X + .06, -1.85, {ry: QR, y: 2.05});
  put(R, 'compressor_03a', -2.45, -3.62, {ry: QR, dull: .9});
  // front wall
  put(F, 'roadcone_01a', -1.78, -3.85, {ry: .2, s: .7}); put(F, 'roadcone_01a', -1.78, -3.85, {ry: .5, s: .7, y: .1, shade: 0}); put(F, 'door_rollerswitch_01a', 1.75, -Z + .05, {y: 1.25});

  // ================= round the car: stands, creeper, tool cart, light
  const stand = (x, z, ry, up = .1) => { const m = T(x, 0, z, 0, ry), q = (mat, g, k) => add(C, mat, g, m.clone().multiply(k)); for (const [a, b] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) { const A = [a * .105, .012, b * .105], T2 = [a * .03, .265, b * .03]; rod(C, M.red, A, T2, .014, 6, m); q(M.red, new THREE.BoxGeometry(.055, .012, .055), T(a * .105, .006, b * .105)); } for (const [a, b] of [[0, -1], [0, 1]]) rod(C, M.red, [-.085, .06, b * .085], [.085, .06, b * .085], .008, 6, m); for (const a of [-1, 1]) rod(C, M.red, [a * .085, .06, -.085], [a * .085, .06, .085], .008, 6, m);
    q(M.red, new THREE.BoxGeometry(.075, .1, .075), T(0, .275, 0)); q(M.alu, new THREE.BoxGeometry(.034, .26, .026), T(0, .27 + up, 0)); for (let i = 0; i < 6; i++) q(M.steel, new THREE.BoxGeometry(.008, .012, .028), T(.019, .33 + i * .022, 0)); q(M.dark, new THREE.BoxGeometry(.11, .018, .045), T(0, .405 + up, 0)); for (const s of [-1, 1]) q(M.dark, new THREE.BoxGeometry(.018, .032, .045), T(s * .048, .422 + up, 0)); rod(C, M.dark, [.03, .3, .03], [.14, .25, .06], .007, 6, m); blob(x, z, .38, .38, ry, .8); };
  stand(-2.35, -1.3, .3); stand(-2.5, -.95, 1.0, .02); stand(1.75, 1.5, .1); stand(2.02, 1.75, .8, .05);
  put(C, 'car_creeper_01a', 1.64, -1.5, {ry: .06, dull: .8}); put(C, 'tool_trolley_02a', 1.78, 2.6, {ry: 1.62, dull: .9}); put(C, 'worklight_01c', -2.0, 2.45, {ry: 2.6});
  put(C, 'tool_air_impact_driver_01a', -2.3, -.6, {rz: P / 2, ry: 1.1, y: .05, mid: 1});
  { const coil = []; for (let i = 0; i <= 70; i++) { const a = i / 70 * 6.28 * 3.6, r = .17 + i * .0009; coil.push([-2.35 + Math.cos(a) * r, .012 + i * .0007, -2.85 + Math.sin(a) * r]); } tube(C, M.hose, [[-2.45, .5, -3.4], [-2.3, .15, -3.25], [-2.2, .02, -3.1], ...coil], .009, 420); }
  tube(C, M.black, [[-2.0, .5, 2.45], [-1.98, .05, 2.67], [-1.7, .01, 2.9], [-1.55, .01, 3.0], [-1.1, .01, 3.2], [-.1, .01, 3.3], [-.12, .05, 4.0], [-.12, .35, 4.1]], .006, 90);

  // drip tray under the engine, out of sight until the car goes up
  box(C, M.dark, .62, .012, .46, .05, .012, -1.45, 0, .12); for (const [w, d, x, z] of [[.62, .02, 0, .22], [.62, .02, 0, -.22], [.02, .46, .3, 0], [.02, .46, -.3, 0]]) add(C, M.dark, new THREE.BoxGeometry(w, .05, d), T(.05, 0, -1.45, 0, .12).multiply(T(x, .03, z)));
  put(C, 'cs_rag_cleaning_01a', .5, -1.2, {ry: .7, tint: 0x9d2f28}); put(C, 'bucket_03a', -2.05, 2.75, {ry: .4});

  // ================= the two-post lift. Posts stay, 'lift_up' (carriages, arms, pads) rides up and down
  { const {POST, Z: LZ} = LIFT, PH = 3.75;
    const label = canvas(128, 768, (g, w, h) => { g.fillStyle = '#173f96'; g.fillRect(0, 0, w, h); g.fillStyle = '#f2f3f4'; g.textAlign = 'center'; g.font = '900 148px Arial, sans-serif'; g.translate(w / 2, h / 2); g.rotate(-Math.PI / 2); g.textBaseline = 'middle'; g.fillText('BendPak', 0, 8, h - 60); });
    const warn = canvas(128, 192, (g, w, h) => { g.fillStyle = '#e8c21a'; g.fillRect(0, 0, w, h); g.fillStyle = '#111'; g.fillRect(8, 8, w - 16, 44); g.fillStyle = '#e8c21a'; g.font = '900 25px Arial'; g.textAlign = 'center'; g.fillText('CAUTION', w / 2, 40); g.fillStyle = '#111'; for (let i = 0; i < 8; i++) g.fillRect(16, 66 + i * 14, w - 32 - (i * 37 % 40), 5); });
    const rate = canvas(256, 96, (g, w, h) => { g.fillStyle = '#f2f2ee'; g.fillRect(0, 0, w, h); g.fillStyle = '#b3201c'; g.font = '900 44px Arial'; g.textAlign = 'center'; g.fillText('9,000 LB', w / 2, 46); g.fillStyle = '#222'; g.font = '700 24px Arial'; g.fillText('MAX CAPACITY', w / 2, 80); });
    const LB = print(label, {roughness: .4}), WN = print(warn), RT = print(rate);
    for (const s of [-1, 1]) { const S = s < 0 ? 'lift_post_r' : 'lift_post_l', x = s * POST, U = 'lift_up';
      // column: a C of folded steel, open to the car
      box(S, M.post, .012, PH, .3, x + s * .13, PH / 2, LZ); for (const k of [-1, 1]) { box(S, M.post, .25, PH, .012, x, PH / 2, LZ + k * .15); box(S, M.post, .012, PH, .07, x - s * .12, PH / 2, LZ + k * .118); }
      box(S, M.post, .5, .018, .48, x + s * .02, .009, LZ); for (const a of [-1, 1]) for (const b of [-1, 1]) { cyl(S, M.alu, .016, .03, x + s * .02 + a * .2, .032, LZ + b * .2, 0, 0, 0, .016, 6); rod(S, M.post, [x + s * .02 + a * .13, .02, LZ + b * .2], [x + s * .02 + a * .1, .2, LZ + b * .155], .008, 5); }
      box(S, M.post, .3, .22, .34, x, PH + .06, LZ); rod(S, M.chrome, [x, .1, LZ], [x, 2.2, LZ], .03, 14); rod(S, M.dark, [x + s * .06, .05, LZ - .07], [x + s * .06, PH, LZ - .07], .009, 6);
      plane(S, LB, .2, 1.2, x, 3.0, LZ - .157, 0, Math.PI, 0); plane(S, LB, .2, 1.2, x, 3.0, LZ + .157); plane(S, WN, .13, .195, x, 1.42, LZ - .157, 0, Math.PI, 0); plane(S, RT, .2, .075, x, 1.95, LZ - .157, 0, Math.PI, 0); plane(S, WN, .13, .195, x, 1.42, LZ + .157);
      for (const k of [-1, 1]) { box(S, M.alu, .012, .8, .03, x - s * .128, 1.0, LZ + k * .118); box(S, M.led, .008, .76, .018, x - s * .137, 1.0, LZ + k * .118); }   // work light strips
      // carriage and its two arms
      box(s < 0 ? 'lift_up_r' : 'lift_up_l', M.dark, .15, .62, .2, x - s * .03, .36, LZ); box(U, M.arm, .1, .1, .3, x - s * .2, .085, LZ);
    }
    // cross beam with the hoses, power unit on one post
    box('lift_top', M.post, POST * 2, .13, .11, 0, PH + .1, LZ); rod('lift_top', M.dark, [-POST, PH + .02, LZ + .075], [POST, PH + .02, LZ + .075], .012, 6); rod('lift_top', M.rubber, [-1.1, PH - .09, LZ], [1.1, PH - .09, LZ], .022, 8); for (const k of [-1, 1]) rod('lift_top', M.dark, [k * 1.1, PH - .09, LZ], [k * 1.1, PH + .06, LZ], .006, 5);
    { const S = 'lift_post_l', x = POST + .24; box(S, M.steel, .02, .4, .2, POST + .145, 1.5, LZ); cyl(S, M.dark, .085, .24, x, 1.68, LZ); cyl(S, M.dark, .07, .03, x, 1.815, LZ); box(S, M.dark, .16, .3, .2, x, 1.38, LZ); box(S, M.white, .09, .11, .05, x, 1.68, LZ - .1); cyl(S, M.red, .016, .02, x, 1.7, LZ - .13, Math.PI / 2); rod(S, M.steel, [x, 1.52, LZ - .08], [x - .02, 1.62, LZ - .24], .008, 6); cyl(S, M.black, .014, .04, x - .02, 1.63, LZ - .25); tube(S, M.black, [[x, 1.55, LZ + .1], [x + .02, 1.9, LZ + .16], [x - .1, 2.6, LZ + .17], [POST + .1, PH + .05, LZ + .1]], .009, 40); tube(S, M.black, [[x, 1.8, LZ], [x + .1, 2.1, LZ], [x + .2, 2.9, LZ + .02], [x + .3, 3.2, LZ + .1]], .006, 40); }
    blob(-POST, LZ, .85, .8, 0, .8); blob(POST, LZ, .85, .8, 0, .8); }

  let n = 0; const list = [...want]; await Promise.all(list.map(async k => { try { props.set(k, await loadProp(k)); } catch (e) { console.warn('prop', k, e.message); } progress(++n / list.length); }));
  jobs.forEach(f => f());
  const stat = flush();
  // muted colors, as everything looks under old lamps
  const muted = new Set(); root.traverse(o => { const m = o.material; if (!m || muted.has(m) || !m.isMeshStandardMaterial || m === M.seat) return; muted.add(m); m.onBeforeCompile = s => { s.fragmentShader = s.fragmentShader.replace('#include <color_fragment>', '#include <color_fragment>\n diffuseColor.rgb = mix(vec3(dot(diffuseColor.rgb, vec3(.2126, .7152, .0722))), diffuseColor.rgb, .7) * .92;'); }; m.needsUpdate = true; });
  // each post fades on its own when it stands before the car
  for (const k of ['lift_post_l', 'lift_post_r', 'lift_up_l', 'lift_up_r']) root.getObjectByName(k).children.forEach(o => { const c = o.material.clone(); c.onBeforeCompile = o.material.onBeforeCompile; o.material = o.material === M.led ? o.material : c; });
  return {root, lamps, stat, names: list, led: M.led, mats: M};
}
/** Lights of the room: cool white lamps in a dark hall, each with a hazy beam. fancy: shadows and haze (HD). */
export const LOOK = {lamp: 0xfbf6ee, power: [21, 19, 19, 22], sky: 0x99a19c, ground: 0x3a3732, fill: .95, haze: .11, fog: 0x1c1d1d, fogD: .034, back: 0x0c0d0d, env: 1};
export function lights(lamps, fancy = true) {
  const g = new THREE.Group(); g.name = 'workshop_lights';
  lamps.forEach((l, i) => { const s = new THREE.SpotLight(LOOK.lamp, LOOK.power[i], 11, 1.24, 1, 1.6); s.position.set(l.x, l.y, l.z); s.target.position.set(l.x * .62, 0, l.z * .86); s.castShadow = fancy; s.shadow.mapSize.set(1024, 1024); s.shadow.bias = -.0006; s.shadow.normalBias = .02; s.shadow.radius = 6; s.shadow.camera.near = .15; s.shadow.camera.far = 9; g.add(s, s.target); });
  g.add(new THREE.HemisphereLight(LOOK.sky, LOOK.ground, LOOK.fill));
  const bench = new THREE.PointLight(0xdfe8f2, .9, 3.2, 1.8); bench.position.set(1.2, 2.15, 3.6); g.add(bench);
  const corner = new THREE.PointLight(0xf0ece4, 1.5, 4.5, 1.7); corner.position.set(-1.9, 2.4, 2.5); g.add(corner);
  // work light strips on the posts: on when the car is up
  g.under = [-1, 1].map(s => { const p = new THREE.PointLight(0xeaf1ff, 0, 5, 1.5); p.position.set(s * 1.4, .75, LIFT.Z); g.add(p); return p; });
  if (fancy) {   // the haze under a lamp: the light met along the eye's way through the beam
    const TOP = .17, LOW = 1.75, LEN = 2.0, m = new THREE.ShaderMaterial({transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, uniforms: {k: {value: LOOK.haze}},
      vertexShader: 'varying vec3 p,e;void main(){p=position;e=(inverse(modelMatrix)*vec4(cameraPosition,1.)).xyz;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
      fragmentShader: `uniform float k;varying vec3 p,e;const float L=${LEN.toFixed(3)},A=${TOP.toFixed(3)},B=${LOW.toFixed(3)};
void main(){vec3 d=normalize(p-e);float s=0.,h=.13,o=fract(sin(dot(gl_FragCoord.xy,vec2(12.9898,78.233)))*43758.5453);
for(int i=0;i<34;i++){vec3 q=p+d*h*(float(i)+o);float t=.5-q.y/L;if(t<0.||t>1.)continue;float r=length(q.xz)/mix(A,B,t);if(r>1.)continue;float a=1.-r*r;s+=h*a*a*a*pow(1.-t,2.2)/(.1+t*1.3);}
gl_FragColor=vec4(vec3(.97,.97,1.)*s*k,1.);
#include <colorspace_fragment>
}`});
    for (const l of lamps) { const o = new THREE.Mesh(new THREE.CylinderGeometry(TOP, LOW, LEN, 48, 1, false), m); o.position.set(l.x, l.y + .02 - LEN / 2, l.z); o.name = 'cone'; o.renderOrder = 5; g.add(o); } }
  return g;
}
