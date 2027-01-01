// DB Stance Lab: STEER. The front wheels at full lock in the 3D view; nothing here touches the save.
// Each front wheel hangs, with its hub, brake and caliper, from the car's own turning bone (wheel_turn_lf/rf, on every car and
// bike in the pack). It turns about that bone's axis nearest to upright, which already leans the way the car's steering does.
import * as THREE from 'three';

const V = () => new THREE.Vector3(), Q = () => new THREE.Quaternion(), UP = new THREE.Vector3(0, 1, 0);
const calm = () => matchMedia('(prefers-reduced-motion: reduce)').matches;

export class Steer {
  constructor(viewer) { this.v = viewer; this.list = []; this.rods = []; this.on = false; this.raw = [0]; this.span = 0; this.at = [0, 0]; this.raf = 0; this.tilt = null; }
  dispose() { cancelAnimationFrame(this.raf); }
  // A car was just put in the view, its wheels straight.
  scan(car) {
    cancelAnimationFrame(this.raf); this.raf = 0; this.list = []; this.rods = []; this.tilt = null;
    const body = car?.children[0];
    if (!body) return;
    car.updateMatrixWorld(true);
    const bq = body.getWorldQuaternion(Q()).invert(), by = new Map();
    body.traverse(o => { if (!by.has(o.name)) by.set(o.name, o); });
    for (const c of ['lf', 'rf']) {
      const o = by.get('wheel_turn_' + c);
      if (!o) continue;
      const q = bq.clone().multiply(o.getWorldQuaternion(Q()));
      let axis = null, best = 0;
      for (const a of [[1, 0, 0], [0, 1, 0], [0, 0, 1]]) { const l = new THREE.Vector3(...a), d = l.clone().applyQuaternion(q).dot(UP); if (Math.abs(d) > Math.abs(best)) { best = d; axis = l.multiplyScalar(Math.sign(d)); } }
      this.list.push({o, axis, k: c === 'lf' ? 0 : 1, q0: o.quaternion.clone(), p0: o.position.clone(), d: V()});
      const rod = by.get('steer_male_lookat_' + c), to = by.get('steer_male_target_' + c);   // the tie rod keeps pointing at the rack
      if (rod && to) this.rods.push({o: rod, to, q0: rod.quaternion.clone(), d0: this.aim(rod, to)});
    }
    const at = c => { const o = by.get('wheel_' + c); return o ? body.worldToLocal(o.getWorldPosition(V())) : null; };
    const lf = at('lf'), rf = at('rf'), lr = at('lr'), rr = at('rr');
    this.span = lf && rf && lr && rr ? lf.distanceTo(rf) / lf.clone().add(rf).distanceTo(lr.clone().add(rr)) * 2 : 0;
    this.at = [...this.want]; this.pose();
  }
  aim(o, to) { return V().subVectors(to.getWorldPosition(V()), o.getWorldPosition(V())).applyQuaternion(o.parent.getWorldQuaternion(Q()).invert()).normalize(); }
  // One angle is the inside wheel's. The outside one follows from the car's track over its wheelbase, as in the game: within
  // 0.4 degrees of all three cars measured there (Aleutian, Allander, Animus).
  get deg() {
    const [a, b] = this.raw;
    return b != null ? [a, b] : [a, a > 1 && a < 89 ? Math.atan(1 / (1 / Math.tan(a * Math.PI / 180) + this.span)) * 180 / Math.PI : a];
  }
  get want() { return this.on && this.list.length ? this.deg : [0, 0]; }
  pose(straight = false) {
    this.seat(true);
    const a = !straight && this.at.some(x => x);
    for (const p of this.list) p.o.quaternion.copy(p.q0).multiply(Q().setFromAxisAngle(p.axis, a ? this.at[p.k] * Math.PI / 180 : 0));
    for (const r of this.rods) r.o.quaternion.copy(r.q0);
    this.v.vehicle?.root.updateMatrixWorld(true);
    if (a) for (const r of this.rods) r.o.quaternion.copy(Q().setFromUnitVectors(r.d0, this.aim(r.o, r.to)).multiply(r.q0));
    if (a) { this.v.vehicle?.root.updateMatrixWorld(true); this.seat(); }
    this.v.doors.reach();
  }
  // A turned wheel leans, so its tire reaches lower than the straight one and lifts the front of the car. The body tips about
  // the rear tires by the mean of both sides; each wheel's suspension takes the rest. On the workshop lift the wheels hang free.
  // On top of that the game's caster jacks the front up: 4 to 5 mm at the lock of a Vectre (39 degrees on average), measured in the
  // owner's video of 31 Dec 2026. One car so far; Hash Lab's all-cars run reads the rest.
  get caster() { const s = d => Math.sin(d * Math.PI / 180) ** 2, l = this.at.filter(x => x); return l.length ? 0.0036 * l.reduce((a, d) => a + s(d), 0) / l.length / s(39) : 0; }
  seat(flat = false) {
    const car = this.v.vehicle?.root, body = car?.children[0], was = this.tilt; this.tilt = null;
    if (was && was.car === car) { car.rotation.x -= was.a; car.position.y -= was.y; car.position.z -= was.z; for (const p of this.list) { p.o.position.copy(p.p0); p.d.set(0, 0, 0); } car.updateMatrixWorld(true); }
    const free = Math.max(0, 1 - (this.v.shop?.off || 0) / 0.06);
    if (flat || this.held || !free || !body || !this.at.some(x => x)) return;
    const place = car.userData.mmPlace || {}, low = (c, n, p) => c.y - p.R * Math.sqrt(Math.max(0, 1 - n.y * n.y)) - p.W * 0.42 * Math.abs(n.y), got = [];
    for (const p of this.list) {
      const w = place[p.k ? 'rf' : 'lf'], m = this.turned(p.k ? 'rf' : 'lf'); if (!w || !m) { if (w) got.push({p, h: 0, z: body.localToWorld(V().set(w.x, w.y, w.z)).z}); continue; }
      const c = body.localToWorld(V().set(w.x, w.y, w.z)), n = V().set(Math.cos(w.cam), Math.sin(w.cam), 0).transformDirection(body.matrixWorld);
      got.push({p, h: low(c, n, w) - low(c.clone().applyMatrix4(m), n.clone().transformDirection(m), w), z: c.z});
    }
    const back = Object.entries(place).filter(([k]) => k[1] === 'r').map(([, w]) => body.localToWorld(V().set(w.x, w.y - w.R, w.z)));
    if (!got.length || !back.length) return;
    const mean = f => l => l.reduce((a, x) => a + f(x), 0) / l.length, h = mean(x => x.h)(got) + (got.length > 1 ? this.caster : 0), zf = mean(x => x.z)(got), zr = mean(x => x.z)(back), y0 = mean(x => x.y)(back);
    if (Math.abs(zr - zf) < 0.5) return;
    const a = Math.atan(h / (zr - zf)) * free, dy = car.position.y - y0, dz = car.position.z - zr, t = this.tilt = {car, a, y: dy * Math.cos(a) - dz * Math.sin(a) - dy, z: dy * Math.sin(a) + dz * Math.cos(a) - dz};
    car.rotation.x += t.a; car.position.y += t.y; car.position.z += t.z; car.updateMatrixWorld(true);
    for (const x of got) { const d = x.p.d.set(0, (x.h - h) * free, 0), P = x.p.o.parent, o = x.p.o.getWorldPosition(V()); x.p.o.position.copy(P.worldToLocal(o.add(d))); }
    car.updateMatrixWorld(true);
  }
  // How a front wheel's turn moves a point of the straight car, in the world; null while it is straight.
  turned(corner) {
    const p = this.list.find(x => corner?.startsWith(x.k ? 'rf' : 'lf')), a = p && !this.held ? this.at[p.k] : 0;
    if (!a) return null;
    const m = new THREE.Matrix4(), hinge = V().setFromMatrixPosition(p.o.matrixWorld), axis = p.axis.clone().applyQuaternion(p.o.getWorldQuaternion(Q())).normalize();
    return m.makeRotationAxis(axis, a * Math.PI / 180).setPosition(hinge.clone().sub(hinge.clone().sub(p.d).applyMatrix4(m)));
  }
  // The suspension moved while the wheels were straight: that is straight from now on.
  rebase() { for (const p of this.list) { p.q0.copy(p.o.quaternion); p.p0.copy(p.o.position); } for (const r of this.rods) { r.q0.copy(r.o.quaternion); r.d0.copy(this.aim(r.o, r.to)); } }
  // Work that measures the car (wheel fit, decals, the floor) must see the wheels straight.
  straight(fn) {
    if (this.held || !this.at.some(x => x)) return fn();
    this.held = true; this.pose(true);
    try { return fn(); } finally { this.held = false; this.pose(); this.v.render(); }
  }
  // deg: the inside wheel's angle, or the left and the right wheel's own, in a left turn.
  set(on, deg = this.raw) {
    deg = [deg].flat();
    if (on === this.on && `${deg}` === `${this.raw}`) return;
    this.on = on; this.raw = deg;
    cancelAnimationFrame(this.raf); this.raf = 0;
    if (!this.list.length || `${this.at}` === `${this.want}`) return;
    const from = this.at, to = this.want, t0 = performance.now(), ms = calm() ? 1 : 450;
    const step = now => {
      const t = Math.min(1, Math.max(0, (now - t0) / ms));
      this.at = from.map((x, i) => t < 1 ? x + (to[i] - x) * t * t * (3 - 2 * t) : to[i]); this.pose(); this.v.render();
      this.raf = t < 1 ? requestAnimationFrame(step) : 0;
    };
    this.raf = requestAnimationFrame(step);
  }
}
