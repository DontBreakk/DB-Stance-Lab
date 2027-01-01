// DB Stance Lab: SUSPENSION in the 3D view. Nothing here touches the save.
// Susp: the body goes up and down on its suspension. The game hangs a wheel from arms and shocks whose joints come in pairs, each
// *_lookat_* bone pointing at its *_target_* bone. mmFitWheels only knows where a wheel ends up; here the mounts stay on the car
// and the arms, shocks and driveshafts turn to meet it.
// Xray: the see-through view. The paint turns to glass and the car's own suspension shows, in the colours of its handles.
import * as THREE from 'three';
import {boneOf} from './doors.js';

const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z), Q = () => new THREE.Quaternion(), M = () => new THREE.Matrix4();
const CORNERS = ['lf', 'rf', 'lr', 'rr'], KINDS = ['ride', 'camber', 'track'];
export const COLOUR = {ride: '#ff5a3c', lift: '#ff9d5c', camber: '#b79bff', track: '#5fe08a'};
const kindOf = n => /shock|spring|strut|leaf|air_?bag/i.test(n) ? 'ride' : /drive_?shaft|axle|steer|tie_|anti_roll|hub_|spacer_wheel|diff/i.test(n) ? 'track' : 'camber';
const under = (o, top) => { for (; o; o = o.parent) if (o === top) return true; return false; };

// The part of the suspension a wheel hangs from: the first thing below the chassis.
export function rootsOf(car) {
  const body = car.children[0], out = new Map();
  for (const c of CORNERS) {
    const w = car.getObjectByName('wheel_' + c);
    let top = w;
    while (top?.parent && top.parent !== body && !/^chassis$/.test(top.parent.name)) top = top.parent;
    if (w && top !== w) out.set(top, [...(out.get(top) || []), c]);
  }
  return out;
}

export class Susp {
  constructor(viewer) { this.v = viewer; this.ends = {}; }
  // car: wheels already where they belong. tops: suspension root -> how far mmFitWheels moved it down, metres.
  settle(car, tops) {
    this.ends = {};
    for (const [top, corners] of rootsOf(car)) {
      const by = new Map(); top.traverse(o => { if (o.name && !by.has(o.name)) by.set(o.name, o); });
      const h = tops.get(top) || 0;
      if (Math.abs(h) > 1e-5) this.hang(car, top, corners, by, h);
      for (const c of corners) {
        const a = by.get('shock_01_male_target_' + c) || by.get('shock_01_female_lookat_' + c), b = by.get('shock_01_female_target_' + c) || by.get('shock_01_male_lookat_' + c);
        if (a && b) this.ends[c] = [a, b];
      }
    }
    this.v.steer?.rebase();
  }
  hang(car, top, corners, by, h) {
    const drives = corners.map(c => by.get(`wheel_${c}_drive`)).filter(Boolean).filter((o, i, l) => !l.some(x => x !== o && under(o, x)));
    if (!drives.length) return;
    const down = (o, d) => { const p = car.worldToLocal(o.getWorldPosition(V())); p.y -= d; o.position.copy(o.parent.worldToLocal(car.localToWorld(p))); o.updateMatrixWorld(true); };
    const aim = (o, to) => V().subVectors(to.getWorldPosition(V()), o.getWorldPosition(V())).applyQuaternion(o.parent.getWorldQuaternion(Q()).invert());
    const hold = corners.map(c => by.get('link_mid_lookat_' + c) || by.get('camber_' + c) || by.get('wheel_' + c)?.parent).filter(Boolean).map(o => [o, o.matrixWorld.clone()]);
    const pairs = [];
    for (const [n, o] of by) {
      const to = /_lookat_/.test(n) && !/^link_mid/.test(n) && by.get(n.replace('_lookat_', '_target_'));
      if (!to || o === to || under(to, o)) continue;
      const d0 = aim(o, to); if (d0.length() < 0.02) continue;
      let deep = 0; for (let p = o; p !== top; p = p.parent) deep++;
      pairs.push({o, to, d0: d0.normalize(), q0: o.quaternion.clone(), deep, first: /^(link_|axle_)/.test(n)});
    }
    pairs.sort((a, b) => a.deep - b.deep);
    const mounts = corners.map(c => [by.get('shock_01_male_target_' + c), by.get('shock_01_female_target_' + c)]).filter(x => x[0] && x[1]);
    const gap = ([a, b]) => car.worldToLocal(a.getWorldPosition(V())).y - car.worldToLocal(b.getWorldPosition(V())).y, rest = mounts.map(gap);
    down(top, -h);
    for (const o of drives) down(o, h);
    const turn = first => { for (const p of pairs) if (p.first === first) { const d = aim(p.o, p.to); if (d.length() > 0.02) { p.o.quaternion.copy(Q().setFromUnitVectors(p.d0, d.normalize()).multiply(p.q0)); p.o.updateMatrixWorld(true); } } };
    turn(true);
    for (const [o, w] of hold) { M().copy(o.parent.matrixWorld).invert().multiply(w).decompose(o.position, o.quaternion, o.scale); o.updateMatrixWorld(true); }
    mounts.forEach((m, i) => { const g = gap(m), min = Math.min(rest[i], 0.26); if (rest[i] > 0 && g < min) down(m[0], g - min); });   // a very low car: the shock would turn over
    turn(false);
  }
  // Where a shock starts and ends, in the world: [top, bottom], or null on a car without one.
  shock(c) { const e = this.ends[c]; return e && e[0].parent ? e.map(o => o.getWorldPosition(V())) : null; }
}

/* ---------- see-through ---------- */
const ghost = (color, opacity) => new THREE.MeshStandardMaterial({color, opacity, transparent: true, depthWrite: false, roughness: 0.5, metalness: 0.2, envMapIntensity: 0.6});
const HIDE = new THREE.MeshBasicMaterial({visible: false});
class Helix extends THREE.Curve { getPoint(t, to = V()) { const a = t * Math.PI * 14; return to.set(Math.cos(a) * 0.055, t, Math.sin(a) * 0.055); } }
let shapes = null;
function springs() {
  if (shapes) return shapes;
  const pts = []; for (let i = 0; i <= 48; i++) { const t = i / 48; pts.push(new THREE.Vector2(i === 0 || i === 48 ? 0.03 : 0.06 + 0.014 * Math.abs(Math.sin(t * Math.PI * 3)), t)); }
  return (shapes = {coil: null, bag: new THREE.LatheGeometry(pts, 28), cup: new THREE.CylinderGeometry(0.066, 0.066, 1, 28).translate(0, 0.5, 0)});
}

export class Xray {
  constructor(viewer) {
    this.v = viewer; this.on = false; this.list = []; this.busy = 0; this.type = 'static'; this.sel = null; this.hot = null; this.cache = new WeakMap(); this.springs = null;
    this.shell = ghost('#aab4c6', 0.13); this.glass = ghost('#7d8aa0', 0.05); this.wheel = ghost('#8a919e', 0.16);
    this.mats = {}; for (const ax of ['f', 'r']) { this.mats[ax] = {}; for (const k of KINDS) this.mats[ax][k] = new THREE.MeshStandardMaterial({roughness: 0.42, metalness: 0.25, side: THREE.DoubleSide}); }
    this.light();
  }
  dispose() { this.clear(); for (const m of [this.shell, this.glass, this.wheel, ...Object.values(this.mats.f), ...Object.values(this.mats.r)]) m.dispose(); }
  set(on) { if (!!on === this.on) return; this.clear(); this.on = !!on; this.apply(); this.v.render(); }
  // Work on the car's materials and wheels must see the real ones.
  bare(fn) {
    if (this.busy || !this.on) return fn();
    this.busy++; this.clear();
    try { return fn(); } finally { this.busy--; this.apply(); }
  }
  async bareAsync(fn) { this.clear(); this.busy++; try { return await fn(); } finally { this.busy--; this.apply(); } }
  clear() {
    for (const [o, m, g, s] of this.list) { o.material = m; if (g) o.geometry = g; o.castShadow = s; }
    this.list = [];
    this.springs?.removeFromParent();
    if (this.springs) for (const o of this.springs.children) if (o.userData.own) o.geometry.dispose();
    this.springs = null;
  }
  apply() {
    const car = this.v.vehicle?.root;
    if (!this.on || this.busy || this.list.length || !car?.children[0]) return;
    const roots = [...rootsOf(car)].map(([top, cs]) => ({top, ax: cs[0][1]}));
    if (!roots.length) return;
    const place = new Map();   // bone -> 'f ride' and so on, or '' for the rest of the car
    const of = b => { if (!place.has(b)) { let r = ''; for (const x of roots) if (under(b, x.top)) r = `${x.ax} ${kindOf(b.name)}`; place.set(b, r); } return place.get(b); };
    const isPaint = m => !!m?.userData?.sgPaint || /#paint$/.test(m?.name || ''), isGlass = m => !!m?.userData?.sgGlass;
    const skinOf = o => { const l = [].concat(o.material), f = m => isPaint(m) ? this.shell : isGlass(m) ? this.glass : HIDE; return Array.isArray(o.material) ? l.map(f) : f(l[0]); };
    car.traverse(o => {
      if (!o.isMesh || !o.geometry) return;
      const was = [o, o.material, null, o.castShadow];
      if (o.isSkinnedMesh && o.geometry.attributes.skinIndex && !o.userData.mmPrint) {
        const g = this.split(o, of);
        if (g) { was[2] = o.geometry; o.geometry = g; const rest = [].concat(skinOf(o))[0]; o.material = [rest, ...['f', 'r'].flatMap(ax => KINDS.map(k => this.mats[ax][k]))]; }
        else o.material = skinOf(o);
      } else {
        let wheel = false, sus = '', hub = false;
        for (let p = o.parent; p && p !== car; p = p.parent) { if (/^wheel_[lr][fmr](_inr)?$/.test(p.name)) wheel = true; else if (/^(hub|spacer_wheel)_/.test(p.name)) hub = true; if (!sus && !wheel) sus = of(p); }
        if (wheel) o.material = this.wheel;
        else if (sus && !hub) { const [ax, k] = sus.split(' '); o.material = this.mats[ax][kindOf(o.name.split('@')[1] || o.parent.name) === 'ride' ? 'ride' : k]; }
        else if (sus) o.material = this.wheel;
        else o.material = skinOf(o);
      }
      if (o.material !== was[1]) { o.castShadow = false; this.list.push(was); }
    });
    this.coils(car);
    this.light();
  }
  // Much of a car is one skinned mesh over body and suspension: the same points, its triangles sorted by what they belong to.
  split(o, of) {
    const g0 = o.geometry; let g = this.cache.get(g0);
    if (g !== undefined) return g;
    const bones = o.skeleton.bones.map(of);
    if (!bones.some(Boolean)) { this.cache.set(g0, null); return null; }
    const ix = g0.index?.array, n = ix ? ix.length : g0.attributes.position.count, at = new Uint16Array(g0.attributes.position.count);
    for (let i = 0; i < at.length; i++) at[i] = boneOf(g0, i);
    const bins = Array.from({length: 7}, () => []), id = x => x ? 1 + (x[0] === 'r' ? 3 : 0) + KINDS.indexOf(x.slice(2)) : 0;
    for (let i = 0; i < n; i += 3) {
      const t = [0, 1, 2].map(k => ix ? ix[i + k] : i + k), k = t.map(v => id(bones[at[v]]));
      if (k[0] !== k[1] || k[0] !== k[2]) continue;   // a boot or a hose from the car to an arm
      if (k[0] % 3 === 1 && (at[t[0]] !== at[t[1]] || at[t[0]] !== at[t[2]])) continue;   // joins the two halves of a shock
      bins[k[0]].push(...t);
    }
    g = null;
    if (bins.slice(1).some(b => b.length)) {
      g = new THREE.BufferGeometry();
      for (const [k, a] of Object.entries(g0.attributes)) g.setAttribute(k, a);
      g.morphAttributes = g0.morphAttributes; g.morphTargetsRelative = g0.morphTargetsRelative; g.boundingBox = g0.boundingBox; g.boundingSphere = g0.boundingSphere;
      g.setIndex(new THREE.BufferAttribute(new Uint32Array(bins.flat()), 1));
      let s = 0; bins.forEach((b, i) => { if (b.length) g.addGroup(s, b.length, i); s += b.length; });
    }
    this.cache.set(g0, g);
    return g;
  }
  // What the suspension type puts on the shock: a coil spring, an air bag, or a coil with a cup on top. Drawn here: the game shows none.
  coils(car) {
    const body = car.children[0], S = springs(), grp = this.springs = new THREE.Group(), Y = V(0, 1, 0);
    for (const c of CORNERS) {
      const e = this.v.susp.shock(c); if (!e) continue;
      const [top, bot] = e.map(p => body.worldToLocal(p)), d = top.clone().sub(bot), L = d.length(); if (L < 0.08) continue;
      const lo = L * 0.3, hi = L * 0.96, cup = this.type === 'cups' ? Math.min(0.06, L * 0.16) : 0, q = Q().setFromUnitVectors(Y, d.clone().normalize()), m = this.mats[c[1]].ride;
      const put = (g, a, b, own) => { const x = new THREE.Mesh(g, m); x.position.copy(bot).addScaledVector(d, a / L); x.quaternion.copy(q); if (!own) x.scale.y = b - a; x.userData.own = !!own; grp.add(x); };
      if (this.type === 'air') put(S.bag, lo, hi);
      else { const h = new Helix(), len = hi - cup - lo; h.getPoint = (t, to = V()) => { const a = t * Math.PI * 14; return to.set(Math.cos(a) * 0.055, t * len, Math.sin(a) * 0.055); };
        put(new THREE.TubeGeometry(h, 160, 0.0075, 6), lo, hi, true); if (cup) put(S.cup, hi - cup, hi); }
    }
    body.add(grp);
  }
  // Gray until something is pointed at. sel: that pair ('f' or 'r'), hot: the handle under the pointer, or 'all' for a whole corner.
  light(sel = this.sel, hot = this.hot, type = this.type) {
    this.sel = sel; this.hot = hot;
    for (const ax of ['f', 'r']) for (const k of KINDS) {
      const m = this.mats[ax][k], lit = !!hot && (!sel || sel === ax) && (hot === 'all' || (hot === 'lift' ? 'ride' : hot) === k), c = new THREE.Color(lit ? COLOUR[k] : '#5b616d');
      m.color.copy(c); m.emissive.copy(c); m.emissiveIntensity = lit ? 0.45 : 0.06;
    }
    if (type !== this.type) { this.type = type; if (this.list.length) { this.clear(); this.apply(); } }
  }
}
