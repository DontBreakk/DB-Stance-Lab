// DB Stance Lab: DOORS. Doors, hoods, trunks, hatchbacks and tailgates open in the 3D view; nothing here touches the save.
// The model says how: each panel hangs from its own hinge bone. A door turns about that bone's upright axis (the Vitello's leans
// 60 degrees, so its doors rise), a van's side door has its bone turned 4 to 9 degrees along the rail, and a hood or a trunk turns
// about the car's width. Which way and how far follow from where the panel lies from its hinge.
// Open angles are ours: the model pack does not hold the game's limits.
import * as THREE from 'three';

const PANEL = /^(door_[dp]side_[frm]|bonnet|boot|trunk|engine_cover)$/i;
const DEG = Math.PI / 180, X = new THREE.Vector3(1, 0, 0), UP = new THREE.Vector3(0, 1, 0);
const V = () => new THREE.Vector3(), Q = () => new THREE.Quaternion();
const calm = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
const shown = o => { for (let p = o; p; p = p.parent) if (!p.visible) return false; return true; };

// Much of a car's paint is one skinned mesh over all its panels: each point follows the bone that weighs most on it.
export const boneOf = (g, i) => { const w = g.attributes.skinWeight; let k = 0; for (let n = 1; n < 4; n++) if (w.getComponent(i, n) > w.getComponent(i, k)) k = n; return g.attributes.skinIndex.getComponent(i, k); };
const BOXES = new WeakMap();
// The room each bone's points take, in that bone's own space.
function boneBoxes(o) {
  const g = o.geometry;
  if (BOXES.has(g)) return BOXES.get(g);
  const out = new Map(), v = V(), mats = o.skeleton.boneInverses.map(m => m.clone().multiply(o.bindMatrix));
  for (let i = 0, n = g.attributes.position.count; i < n; i++) {
    const b = boneOf(g, i);
    if (!mats[b]) continue;
    if (!out.has(b)) out.set(b, new THREE.Box3());
    out.get(b).expandByPoint(v.fromBufferAttribute(g.attributes.position, i).applyMatrix4(mats[b]));
  }
  BOXES.set(g, out);
  return out;
}

// How a panel moves, in the body's own space (x across, y up, z forward).
function motion(name, axisY, tilt, hinge, box) {
  const c = box.getCenter(V()).sub(hinge), s = box.getSize(V());
  if ([s.x, s.y, s.z].sort((a, b) => b - a)[1] < 0.25 || box.distanceToPoint(hinge) > 0.6) return null;   // a trim piece, or no hinge of its own
  const door = /^door_/i.test(name), side = Math.sign(hinge.x || c.x) || 1;
  const toward = (axis, want, deg) => ({axis, angle: (V().crossVectors(axis, c).dot(want) < 0 ? -1 : 1) * deg * DEG});
  if (door && s.x > s.z) return toward(axisY, V().set(0, 0, Math.sign(hinge.z) || -1), 100);               // a van's rear doors
  if (door && (/_m$/i.test(name) || (tilt > 3 && tilt < 10))) return {slide: V().set(side * 0.16, 0, -s.z * 0.9)};
  if (door) return toward(axisY, V().set(side, 0.4, 0), 65);
  const out = Math.sign(hinge.z + c.z) || 1;
  if (Math.abs(c.x) > s.x * 0.3) return toward(UP, V().set(0, 0, out), 95);                                  // a rear door hinged at its side
  if (s.y > s.z && c.y > 0) return toward(X, V().set(0, 0, out), 88);                                        // a tailgate, hinged at the bottom
  const hood = /^bonnet$/i.test(name);
  return toward(X, V().set(0, 1, s.y > s.z ? out : 0), hood ? 48 : s.y > s.z ? 78 : 58);
}

export class Doors {
  constructor(viewer) {
    this.v = viewer; this.list = []; this.struts = []; this.want = new Set(); this.raf = 0; this.over = null; this.down = null;
    const el = this.el = viewer.renderer.domElement;
    this.tip = Object.assign(document.createElement('div'), {className: 'door-tip', hidden: true});
    viewer.host.append(this.tip);
    let last = 0, next = 0;
    this.on = {
      pointermove: e => {
        if (e.pointerType === 'touch') return;
        if (e.buttons) { this.hover(null); return; }
        clearTimeout(next);
        const go = () => { last = performance.now(); this.hover(this.at(e.clientX, e.clientY), e); };
        if (performance.now() - last > 50) go(); else next = setTimeout(go, 50);
      },
      pointerleave: () => { clearTimeout(next); this.hover(null); },
      pointerdown: e => { this.down = e.button === 0 && e.isPrimary ? [e.clientX, e.clientY] : null; },
      pointerup: e => {
        const d = this.down; this.down = null;
        if (!d || Math.hypot(e.clientX - d[0], e.clientY - d[1]) > 5) return;
        const p = this.at(e.clientX, e.clientY);
        if (p) { this.toggle(p); if (e.pointerType !== 'touch') this.hover(p, e); }
      },
    };
    for (const [k, f] of Object.entries(this.on)) el.addEventListener(k, f);
    this.stop = () => clearTimeout(next);
  }
  dispose() { this.stop(); cancelAnimationFrame(this.raf); for (const [k, f] of Object.entries(this.on)) this.el.removeEventListener(k, f); this.tip.remove(); }

  // Badges and trim that the game ties to one panel come out of the model files loose, without their bone: they stayed in the
  // air when the panel opened. A loose piece that lies on a panel of its own model hangs from that panel instead.
  adopt(car) {
    const want = this.want; this.want = new Set(); this.scan(car); this.want = want;
    const file = o => { while (o && !o.userData.sgRole) o = o.parent; return o; }, loose = [], v = V();
    car.traverse(o => { if (o.isMesh && !o.isSkinnedMesh && !o.userData.mmPrint && !o.name.includes('@') && shown(o)) loose.push(o); });
    for (const p of this.list) {
      const own = file(p.node), into = p.node.matrixWorld.clone().invert(), tris = []; let box = null;
      const mine = loose.filter(o => { if (file(o) !== own) return false; for (let q = o.parent; q; q = q.parent) if (this.list.some(x => x.node === q)) return false; return true; });
      if (!mine.length) continue;
      const add = (o, only) => {
        const g = o.geometry, ix = g.index, n = ix ? ix.count : g.attributes.position.count, bone = only != null && o.skeleton.boneInverses[only].clone().multiply(o.bindMatrix).premultiply(o.skeleton.bones[only].matrixWorld), m = (bone || o.matrixWorld).clone().premultiply(into);
        const at = i => V().fromBufferAttribute(g.attributes.position, i).applyMatrix4(m);
        for (let i = 0; i + 2 < n; i += 3) { const [a, b, c] = [0, 1, 2].map(k => ix ? ix.getX(i + k) : i + k); if (only == null || (boneOf(g, a) === only && boneOf(g, b) === only)) tris.push(new THREE.Triangle(at(a), at(b), at(c))); }
      };
      p.node.traverse(x => { if (x.isMesh && !x.isSkinnedMesh && x.geometry?.attributes?.position && shown(x)) add(x); });
      for (const o of this.skins) if (file(o) === own) for (const b of boneBoxes(o).keys()) { for (let q = o.skeleton.bones[b]; q; q = q.parent) if (q === p.node) { add(o, b); break; } }
      box = new THREE.Box3(); for (const t of tris) box.expandByPoint(t.a).expandByPoint(t.b).expandByPoint(t.c); box.expandByScalar(0.03);
      for (const o of mine) {
        const pos = o.geometry?.attributes?.position; if (!pos) continue;
        const m = o.matrixWorld.clone().premultiply(into), step = Math.max(1, Math.floor(pos.count / 24)), pts = [];
        for (let i = 0; i < pos.count; i += step) pts.push(V().fromBufferAttribute(pos, i).applyMatrix4(m));
        if (!pts.every(q => box.containsPoint(q))) continue;
        const on = pts.filter(q => tris.some(t => t.closestPointToPoint(q, v).distanceToSquared(q) < 0.0009)).length;
        if (on >= pts.length * 0.9) p.node.attach(o);
      }
    }
  }
  // A car was just put in the view, everything shut: find what opens, and open again what was open.
  scan(car) {
    cancelAnimationFrame(this.raf); this.raf = 0; this.list = []; this.struts = []; this.hover(null);
    const body = car?.children[0];
    if (!body) return;
    car.updateMatrixWorld(true);
    const inv = body.matrixWorld.clone().invert(), bq = body.getWorldQuaternion(Q()).invert(), one = new THREE.Box3(), m = new THREE.Matrix4();
    const skins = []; this.skins = [];
    body.traverse(o => {
      if (!o.isSkinnedMesh || !o.skeleton || !o.geometry?.attributes?.skinIndex || !shown(o)) return;
      this.skins.push(o);
      if (o.userData.mmPrint) return;
      for (const [b, box] of boneBoxes(o)) if (o.skeleton.bones[b]) skins.push([o.skeleton.bones[b], box]);
    });
    const under = (b, o) => { for (; b; b = b.parent) if (b === o) return true; return false; };
    const turn = o => bq.clone().multiply(o.getWorldQuaternion(Q()));
    body.traverse(o => {
      if (o.isMesh || !PANEL.test(o.name) || /^engine/i.test(o.parent.name)) return;   // a cover on the engine itself is no panel
      const box = new THREE.Box3();
      o.traverse(x => { if (!x.isMesh || x.isSkinnedMesh || !x.geometry || !shown(x)) return;
        if (!x.geometry.boundingBox) x.geometry.computeBoundingBox();
        box.union(one.copy(x.geometry.boundingBox).applyMatrix4(m.multiplyMatrices(inv, x.matrixWorld))); });
      for (const [b, bb] of skins) if (under(b, o)) box.union(one.copy(bb).applyMatrix4(m.multiplyMatrices(inv, b.matrixWorld)));
      if (box.isEmpty()) return;
      const q = turn(o), axis = UP.clone().applyQuaternion(q).normalize(), fwd = V().set(0, 0, 1).applyQuaternion(q);
      const mv = motion(o.name, axis, Math.abs(Math.atan2(fwd.x, fwd.z)) / DEG, V().setFromMatrixPosition(o.matrixWorld).applyMatrix4(inv), box);
      if (!mv) return;
      const pq = turn(o.parent);
      if (mv.slide) mv.slide.applyQuaternion(pq.clone().invert());
      const hinge = V().setFromMatrixPosition(o.matrixWorld).applyMatrix4(inv);
      this.list.push({hinge, box, cap: 1, node: o, name: o.name.toLowerCase(), mv, pq, q0: o.quaternion.clone(), p0: o.position.clone(), t: 0});
    });
    // Gas struts: each half keeps pointing at the other end.
    const by = new Map(); body.traverse(o => { if (/^strut_/i.test(o.name) && !by.has(o.name)) by.set(o.name, o); });
    for (const [n, o] of by) {
      const k = /^strut_(fe)?male_([a-z]+\d*)$/i.exec(n), to = k && by.get(`strut_${k[1] || ''}male_target_${k[2]}`);
      if (to) this.struts.push({o, to, q0: o.quaternion.clone(), d0: V().subVectors(to.getWorldPosition(V()), o.getWorldPosition(V())).applyQuaternion(o.parent.getWorldQuaternion(Q()).invert()).normalize()});
    }
    for (const p of this.list) if (this.want.has(p.name)) p.t = 1;
    this.limit(this.v.shop?.on ? this.v.shop.stands() : null);
    this.pose(); this.reach();
  }
  pose(shut = false) {
    for (const p of this.list) {
      const t = shut ? 0 : p.t, k = t * t * (3 - 2 * t);
      p.node.quaternion.copy(p.q0); p.node.position.copy(p.p0);
      if (!k) continue;
      if (p.mv.slide) { p.node.position.addScaledVector(p.mv.slide, k); continue; }
      const r = Q().setFromAxisAngle(p.mv.axis, p.mv.angle * p.cap * k);
      p.node.quaternion.copy(p.pq.clone().invert().multiply(r).multiply(p.pq).multiply(p.q0));
    }
    for (const s of this.struts) s.o.quaternion.copy(s.q0);
    this.v.vehicle?.root.updateMatrixWorld(true);
    if (!shut) for (const s of this.struts) {
      const d = V().subVectors(s.to.getWorldPosition(V()), s.o.getWorldPosition(V())).applyQuaternion(s.o.parent.getWorldQuaternion(Q()).invert()).normalize();
      if (d.dot(s.d0) < 0.99999) s.o.quaternion.copy(Q().setFromUnitVectors(s.d0, d).multiply(s.q0));
    }
  }
  // Side doors stop short of what stands beside the car: boxes in the world, or none.
  limit(boxes) {
    const body = this.v.vehicle?.root.children[0]; let changed = false;
    for (const p of this.list) {
      let cap = 1;
      if (boxes?.length && body && /^door_/.test(p.name) && !p.mv.slide) {
        const s = Math.sign(p.hinge.x) || 1, outer = Math.min(s * (s > 0 ? p.box.max.x : p.box.min.x), s * p.hinge.x + 0.12), pts = [];
        for (let i = 0; i <= 6; i++) for (const y of [p.box.min.y, p.box.max.y]) pts.push(V().set(s * outer, y, p.box.min.z + (p.box.max.z - p.box.min.z) * i / 6).sub(p.hinge));
        const clear = k => { const q = Q().setFromAxisAngle(p.mv.axis, p.mv.angle * k); return pts.every(x => { const w = body.localToWorld(x.clone().applyQuaternion(q).add(p.hinge)); return boxes.every(b => w.x < b.min.x - 0.04 || w.x > b.max.x + 0.04 || w.z < b.min.z - 0.04 || w.z > b.max.z + 0.04); }); };
        cap = 0.7; for (let k = 0.05; k <= 0.7; k += 0.025) if (!clear(k)) { cap = Math.max(0.2, k - 0.025); break; }
      }
      if (Math.abs(p.cap - cap) > 1e-3) { p.cap = cap; changed = true; }
    }
    if (changed && !this.held) { this.pose(); this.reach(); }
  }
  // Where the skinned panels are now, or the pointer would miss an open one.
  reach() { for (const o of this.skins || []) { o.skeleton.update(); o.computeBoundingBox(); o.computeBoundingSphere(); } }
  // Work that measures the car (wheel fit, decals, the floor) must see it shut.
  shut(fn) {
    if (this.held || !this.list.some(p => p.t)) return fn();
    this.held = true; this.pose(true); this.reach();
    try { return fn(); } finally { this.held = false; this.pose(); this.reach(); this.v.render(); }
  }
  at(x, y) {
    const up = this.v.shop?.hit(x, y); if (up) return up;   // the workshop lift's buttons
    if (this.v.handles?.claims(x, y)) return null;   // a wheel, or a part being set
    const s = this.v.plates?.hit(x, y); if (s) return s;
    if (!this.list.length) return null;
    const h = this.v.mmTop(x, y, 'hit');
    if (!h) return null;
    for (let o = h.object.isSkinnedMesh && h.face ? h.object.skeleton.bones[boneOf(h.object.geometry, h.face.a)] : h.object; o; o = o.parent) { const p = this.list.find(q => q.node === o); if (p) return p; }
    return null;
  }
  hover(p, e) {
    this.v.plates?.glow(p?.plate ? p : null); this.v.shop?.on && this.v.shop.glow(p?.lift || null);
    this.over = p; this.tip.hidden = !p; this.el.style.cursor = p ? 'pointer' : '';
    if (!p) return;
    this.tip.textContent = p.lift ? this.v.shop.tip(p.lift) : p.plate ? (p.art ? 'Click to edit the plate' : 'Click to add a plate') : this.want.has(p.name) ? 'Click to close' : 'Click to open';
    const r = this.v.host.getBoundingClientRect();
    this.tip.style.transform = `translate(${Math.min(e.clientX - r.left + 14, r.width - 110)}px, ${Math.min(e.clientY - r.top + 18, r.height - 34)}px)`;
  }
  toggle(p, on = !this.want.has(p.name)) { if (p.lift) { this.v.shop.press(p.lift); return; } if (p.plate) { this.v.host.dispatchEvent(new CustomEvent('dbsl-plate', {bubbles: true, detail: p.side})); return; } on ? this.want.add(p.name) : this.want.delete(p.name); this.move(); }
  get anyOpen() { return this.list.some(p => this.want.has(p.name)); }
  all(on = !this.anyOpen) { for (const p of this.list) on ? this.want.add(p.name) : this.want.delete(p.name); this.move(); }
  move() {
    this.v.host.dispatchEvent(new CustomEvent('dbsl-doors', {bubbles: true}));
    cancelAnimationFrame(this.raf);
    let was = performance.now();
    const step = now => {
      const d = calm() ? 1 : Math.max(0, now - was) / 550; was = now;
      let busy = false;
      for (const p of this.list) { const to = this.want.has(p.name) ? 1 : 0; if (p.t !== to) { p.t = to ? Math.min(1, p.t + d) : Math.max(0, p.t - d); busy ||= p.t !== to; } }
      this.pose(); this.v.render();
      this.raf = busy ? requestAnimationFrame(step) : 0;
      if (!busy) this.reach();
    };
    this.raf = requestAnimationFrame(step);
  }
}
