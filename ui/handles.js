// DB Stance Lab: 3D HANDLES. Click a rim, a tire or a suspension corner on the car, then drag its arrows.
// This file only draws and listens. What a step is, what is allowed and what gets saved is modify.js's (the api), which reads the
// game's own lists: a handle stops where the list stops.
import * as THREE from 'three';
import {COLOUR} from './susp.js';

const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z), clamp = (v, a, b) => Math.max(a, Math.min(b, v)), N = x => x.toFixed(1);
const calm = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
const esc = s => String(s).replace(/[&<>"]/g, c => `&#${c.charCodeAt(0)};`);
export const END = {f: 'Front', r: 'Rear'}, other = ax => ax === 'f' ? 'r' : 'f';
export const PART = {rim: {name: 'rim', c: '#ffb02e', tab: 'wheels'}, tire: {name: 'tire', c: '#4cc9f0', tab: 'wheels'}, susp: {name: 'suspension', c: COLOUR.ride, tab: 'stance'}};
export const P = {
  size: {part: 'rim', c: '#ffb02e', name: 'Rim size', twin: true}, offset: {part: 'rim', c: '#ffb02e', name: 'Rim offset'},
  width: {part: 'tire', c: '#4cc9f0', name: 'Tire width'}, profile: {part: 'tire', c: '#4cc9f0', name: 'Tire profile', twin: true},
  ride: {part: 'susp', c: COLOUR.ride, name: 'Ride height'}, lift: {part: 'susp', c: COLOUR.lift, name: 'Air lift'},
  camber: {part: 'susp', c: COLOUR.camber, name: 'Camber'}, track: {part: 'susp', c: COLOUR.track, name: 'Track width'}};
const VIEW = {rim: [0.74, 0.16, 0.62, 2.05], tire: [0.62, 0.13, 0.78, 2.15], susp: [0.5, 0.2, 0.84, 2.9]};
const DR = 92, DA = 7.5 * Math.PI / 180;   // the camber dial: radius on screen, angle per step
const ends = k => P[k].twin ? [1, -1] : [1], fwd = ax => ax === 'f' ? 1 : -1;
const headAt = (x, y, dx, dy, c, m = 1) => `<path d="M${N(x + dx * 11 * m)} ${N(y + dy * 11 * m)}L${N(x - dy * 7)} ${N(y + dx * 7)}L${N(x + dy * 7)} ${N(y - dx * 7)}Z" style="fill:${c}"/>`;
const arc = (cx, cy, r, a, b) => { const q = t => `${N(cx + Math.sin(t) * r)} ${N(cy - Math.cos(t) * r)}`; return `M${q(a)}A${r} ${r} 0 ${Math.abs(b - a) > Math.PI ? 1 : 0} ${b > a ? 1 : 0} ${q(b)}`; };

export class Handles {
  // api: on() tab() keys(part) list(k,ax) val(k,ax) stock(k,ax) text(k,ax,full) note(k,ax,limit) set(k,ax,v) grab(k) drop() picked() hot(k) pad()
  constructor(viewer, api) {
    this.v = viewer; this.api = api; this.part = null; this.ax = 'f'; this.over = null; this.hot = null; this.key = null; this.drag = null; this.fly = 0; this.back = null; this.chips = [];
    const el = this.el = viewer.renderer.domElement, host = this.host = viewer.host;
    this.svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); this.svg.classList.add('giz'); this.svg.setAttribute('aria-hidden', 'true'); host.append(this.svg);
    this.glows = new THREE.Group(); this.glows.name = 'handles-glow'; viewer.scene.add(this.glows);
    const draw = viewer.draw; viewer.draw = (...a) => { this.frame(); draw.apply(viewer, a); this.paint(); };
    let down = null, last = 0;
    const xy = e => { const r = el.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
    this.ears = [
      ['pointerdown', e => {
        if (e.button || !e.isPrimary || !this.ready) { down = null; return; }
        const [x, y] = xy(e), h = this.hit(x, y); down = [x, y];
        if (!h) return;
        e.stopImmediatePropagation(); el.setPointerCapture(e.pointerId); this.halt(); this.grab(h, x, y);
      }],
      ['pointermove', e => {
        if (this.drag) { e.stopImmediatePropagation(); this.pull(...xy(e)); return; }
        if (e.buttons || e.pointerType === 'touch' || !this.ready || performance.now() - last < 30) return;
        last = performance.now(); this.point(...xy(e));
      }],
      ['pointerup', e => {
        if (this.drag) { e.stopImmediatePropagation(); viewer.doors.down = null; this.drop(); if (e.pointerType !== 'touch') this.point(...xy(e)); return; }
        if (!down || !this.ready) return;
        const [x, y] = xy(e); if (Math.hypot(x - down[0], y - down[1]) > 5) return;
        if (viewer.shop?.hit(e.clientX, e.clientY)) return;
        const p = this.pick(x, y);
        if (p || this.part) { viewer.doors.down = null; this.choose(p?.part || null, p?.ax); }
      }],
      ['pointercancel', () => { if (this.drag) this.drop(); }],
      ['pointerleave', () => { if (!this.drag && (this.hot || this.over)) { this.over = null; this.host.classList.remove('giz-grab', 'giz-point'); this.setHot(null); } }],
      ['dblclick', e => { const h = this.ready && this.hit(...xy(e)); if (h) { this.api.set(h.k, this.ax, this.api.stock(h.k, this.ax)); this.api.drop(); } }]];
    for (const [n, f] of this.ears) el.addEventListener(n, f, true);
    this.stop = () => this.halt(); viewer.controls.addEventListener('start', this.stop);
  }
  dispose() { for (const [n, f] of this.ears) this.el.removeEventListener(n, f, true); this.v.controls?.removeEventListener('start', this.stop); this.halt(); this.svg.remove(); this.glows.removeFromParent(); for (const m of Object.values(this.glowMat || {})) m.dispose(); }
  get car() { return this.v.vehicle?.root; }
  get place() { return this.car?.userData.mmPlace || {}; }
  get ready() { return this.api.on() && !!this.car && !!this.at('f'); }
  claims(x, y) { return this.ready && (!!this.part || !!this.hit(x, y) || !!this.pick(x, y)); }

  /* wheel space -> world. o = outward from the wheel's middle, on the side you see; y, z in the wheel's own plane */
  get body() { return this.car.children[0]; }
  get side() { return this.body.worldToLocal(this.v.camera.position.clone()).x < 0 ? -1 : 1; }
  at(ax) { const s = this.side, l = Object.entries(this.place).filter(([c]) => c.length === 2 && c[1] === ax).map(x => x[1]); return l.find(p => p.side === s) || l[0] || null; }
  corner(ax) { return Object.keys(this.place).find(c => this.place[c] === this.at(ax)); }
  world(p, o, y, z) { const s = p.side || this.side, cs = Math.cos(p.cam), sn = Math.sin(p.cam), x = s * o; return this.spin(p, this.body.localToWorld(V(p.x + x * cs - y * sn, p.y + x * sn + y * cs, p.z + z))); }
  // a front wheel that is steered takes its handles along
  spin(p, v, way = false) { const m = this.v.steer.turned(Object.keys(this.place).find(c => this.place[c] === p)); return !m ? v : way ? v.transformDirection(m) : v.applyMatrix4(m); }
  dir(x, y, z) { return V(x, y, z).transformDirection(this.body.matrixWorld); }
  out(p) { return this.spin(p, this.dir(p.side || this.side, 0, 0), true); }
  face(p) { return this.world(p, 1, 0, 0).sub(this.world(p, 0, 0, 0)); }
  top(ax) { const s = this.v.susp.shock(this.corner(ax)); const p = this.at(ax); return s ? s[0] : this.body.localToWorld(V(p.x - (p.side || this.side) * p.W * 0.6, p.y + p.R + 0.06, p.z)); }
  spot(k, ax, e = 1) {   // where a handle starts and which way it points
    const p = this.at(ax), w = (o, y, z) => this.world(p, o, y, z), spoke = (y, z) => w(0, y, z).sub(w(0, 0, 0));
    if (k === 'size') { const y = 0.62 * e, z = -0.785 * fwd(ax) * e; return {p: w(p.W / 2, p.rim * y, p.rim * z), a: spoke(y, z), len: 0.15}; }
    if (k === 'profile') { const y = 0.5 * e, z = 0.866 * fwd(ax) * e; return {p: w(p.W * 0.45, p.R * y, p.R * z), a: spoke(y, z), len: 0.15}; }
    if (k === 'offset') return {p: w(p.W * 0.32 + p.off, 0, 0), a: this.face(p), len: 0.3};
    if (k === 'width') { const r = (p.R + p.rim) / 2; return {p: w(p.W * 0.52, -r * 0.8, r * 0.6 * fwd(ax)), a: this.face(p), len: 0.2}; }
    if (k === 'track') return {p: w(p.W / 2 + 0.02, -p.R * 0.8, 0), a: this.out(p), len: 0.24};
    const up = this.dir(0, 1, 0), t = this.top(ax);
    return k === 'lift' ? {p: t.addScaledVector(this.out(p), -0.24), a: up, len: 0.2} : {p: t.addScaledVector(up, 0.03), a: up, len: 0.2};
  }
  w2(p) { const q = p.clone().project(this.v.camera); return [(q.x + 1) / 2 * this.W, (1 - q.y) / 2 * this.H, q.z]; }
  ray(k, ax, e = 1) {
    if (k === 'camber') { const p = this.at(ax), c = this.world(p, p.W / 2, 0, 0), h = this.w2(c), o = this.w2(c.clone().addScaledVector(this.out(p), 0.2)); return {x: h[0], y: h[1], dx: Math.sign(o[0] - h[0]) || 1, dy: 0, m: 300, L: 0, dial: true}; }
    const h = this.spot(k, ax, e), a = this.w2(h.p), b = this.w2(h.p.clone().addScaledVector(h.a, 0.1)); let dx = b[0] - a[0], dy = b[1] - a[1];
    const l = Math.hypot(dx, dy), m = l / 0.1; if (l < 3) { dx = 0; dy = -1; } else { dx /= l; dy /= l; }
    return {x: a[0], y: a[1], dx, dy, m: Math.max(m, 30), L: Math.max(62, h.len * m)};
  }
  get shown() { return !this.part ? [] : this.drag ? [this.drag.k] : this.api.keys(this.part); }

  /* ---------- picking ---------- */
  pick(x, y) {
    const cam = this.v.camera, rc = new THREE.Raycaster(), plane = new THREE.Plane(), st = this.api.tab() === 'stance', open = this.v.xray.on; let best = null;
    this.size(); rc.setFromCamera(new THREE.Vector2(x / this.W * 2 - 1, 1 - y / this.H * 2), cam);
    for (const ax of ['f', 'r']) {
      const p = this.at(ax); if (!p) continue;
      const n = this.face(p), o = this.world(p, p.W / 2, 0, 0), q = V(); if (n.dot(cam.position.clone().sub(o)) <= 0) continue;
      plane.setFromNormalAndCoplanarPoint(n, o); let part = null, d = 0;
      if (rc.ray.intersectPlane(plane, q)) { const r = q.distanceTo(o); d = q.distanceTo(cam.position); part = r < p.rim ? 'rim' : r < p.R ? 'tire' : st && open && r < p.R + 0.3 && q.y > o.y - 0.1 ? 'susp' : null; }
      if (part !== 'rim' && part !== 'tire') {   // the tread, seen from the front or the back
        const c = this.world(p, 0, 0, 0), z = this.spin(p, this.dir(0, 0, 1), true), s = Math.sign(cam.position.clone().sub(c).dot(z)) || 1, q2 = V();
        plane.setFromNormalAndCoplanarPoint(z, c.clone().addScaledVector(z, p.R * 0.85 * s));
        if (rc.ray.intersectPlane(plane, q2)) { const u = q2.clone().sub(c); if (Math.abs(u.dot(this.out(p))) < p.W / 2 && Math.abs(u.y) < p.R * 0.55) { part = 'tire'; d = q2.distanceTo(cam.position); } }
      }
      if (part && st) part = this.api.keys('susp').length ? 'susp' : null;
      if (part && (!best || d < best.d)) best = {part, ax, d};
    }
    if (best && !open) { const r = this.el.getBoundingClientRect(), h = this.v.mmTop(x + r.left, y + r.top, 'hit'); if (h && h.distance < best.d - 0.12) return null; }   // the body is in the way
    return best;
  }
  hit(x, y) {
    if (!this.part || !this.at(this.ax)) return null;
    let b = null, bd = 20;
    for (const k of this.shown) for (const e of ends(k)) {
      const r = this.ray(k, this.ax, e); let d;
      if (r.dial) { const l = this.api.list('camber', this.ax), i = this.near(l, this.api.val('camber', this.ax)), dc = Math.hypot(x - r.x, y - r.y), a = this.turn(l, i, r); let t = Math.atan2(x - r.x, r.y - y) - a; t = Math.atan2(Math.sin(t), Math.cos(t)); d = Math.min(Math.max(0, dc - 14), Math.abs(t) < 0.8 ? Math.abs(dc - DR) : 99); }
      else { const t = clamp((x - r.x) * r.dx + (y - r.y) * r.dy, 0, r.L + 14); d = Math.hypot(x - r.x - r.dx * t, y - r.y - r.dy * t); }
      if (d < bd) { bd = d; b = {k, e}; }
    }
    return b;
  }
  near(l, v) { let b = 0; l.forEach((x, i) => { if (Math.abs(x - v) < Math.abs(l[b] - v)) b = i; }); return b; }
  turn(l, i, r) { const mid = this.near(l, 0); return (i - mid) * Math.min(DA, 1.5 / Math.max(mid, l.length - 1 - mid, 1)) * r.dx; }
  point(x, y) {
    const h = this.hit(x, y), p = h ? null : this.pick(x, y), was = this.over;
    this.host.classList.toggle('giz-grab', !!h); this.host.classList.toggle('giz-point', !h && !!p);
    this.over = p; if ((h?.k || null) !== this.hot) this.setHot(h?.k || null); else if (was?.part !== p?.part || was?.ax !== p?.ax) this.setHot(null);
  }
  setHot(k) { this.hot = k; const o = this.over?.part === 'susp'; this.v.xray.light(o ? this.over.ax : this.part === 'susp' ? this.ax : null, o ? 'all' : this.drag?.k || k); this.api.hot(k); this.v.render(); }

  /* ---------- dragging ---------- */
  grab({k, e}, x, y) {
    this.api.grab(k); const ax = this.ax, r = this.ray(k, ax, e), list = this.api.list(k, ax); if (!list.length) return;
    const i0 = this.near(list, this.api.val(k, ax)), stp = k === 'size' ? this.at(ax).R * 0.01 : Math.abs(list.at(-1) - list[0]) / Math.max(1, list.length - 1) / 100;
    this.drag = {k, e, list, x0: x, y0: y, x: r.dial ? x : r.x + r.dx * r.L / 2, y: r.dial ? y : r.y + r.dy * r.L / 2, dx: r.dx, dy: r.dy, gap: r.dial ? 13 : clamp(stp * r.m, list.length > 40 ? 9 : 13, 34), i0, i: i0, t: 0, ghost: {...this.at(ax)}};
    this.key = k; this.over = null; this.host.classList.add('giz-held'); this.setHot(k);
  }
  pull(x, y) {
    const D = this.drag, n = D.list.length; D.t = clamp((x - D.x0) * D.dx + (y - D.y0) * D.dy, -D.i0 * D.gap, (n - 1 - D.i0) * D.gap);
    const i = Math.round(D.i0 + D.t / D.gap); if (i !== D.i) { D.i = i; this.api.set(D.k, this.ax, D.list[i]); } this.paint();
  }
  drop() { this.drag = null; this.host.classList.remove('giz-held', 'giz-grab'); this.api.drop(); this.setHot(this.key); }

  /* ---------- picking a part, and the camera ---------- */
  choose(part, ax = this.ax, move = true) {
    const was = this.part, same = part === was && ax === this.ax; this.part = part; this.ax = ax; this.key = this.hot = this.over = null; this.host.classList.remove('giz-grab', 'giz-point');
    if (part) { if (this.v.spin) this.v.setSpin(false); if (this.v.steer.on && !(was && ax === this.wax)) this.v.steer.set(false); this.wax = ax; if (this.v.under) this.v.setUnder(false); }
    this.api.picked(part, ax);   // first: the row under the car comes with it, and the view makes room for that
    if (move && !same) { if (part) this.look(part, ax); else if (was) this.home(); }
    this.v.xray.light(part === 'susp' ? ax : null, null); this.v.render();
  }
  look(part, ax = this.ax) {
    const p = this.at(ax), c = this.v.controls; if (!p) return;
    this.back ||= {t: c.target.clone(), p: this.v.camera.position.clone()}; this.size();
    const [x, y, z, d0] = VIEW[part], s = this.side, asp = this.W / this.H, pad = Math.min(this.api.pad(), this.H * 0.5), free = (this.H - pad) / this.H;
    const d = d0 * clamp(p.R / 0.32, 0.85, 1.7) * (asp < 1.1 ? Math.min(1.7, 1.1 / asp) : 1) * (free < 1 ? 1 / Math.max(free, 0.62) * 0.92 : 1);
    const t = part === 'susp' ? this.body.localToWorld(V(p.x - (p.side || s) * 0.06, p.y + p.R * 0.45, p.z)) : this.world(p, 0, 0, 0);
    const at = t.clone().add(this.dir(s * x, y, z * fwd(ax)).multiplyScalar(d));
    this.go(t, at);
  }
  home() { const b = this.back; this.back = null; if (b) this.go(b.t, b.p); }
  halt() { cancelAnimationFrame(this.fly); this.fly = 0; }
  go(t, p) {
    this.halt(); const c = this.v.controls, cam = this.v.camera, t0 = c.target.clone(), p0 = cam.position.clone(), s = performance.now(), ms = calm() ? 1 : 600, d0 = p0.distanceTo(t0), d1 = p.distanceTo(t);
    c.minDistance = Math.min(c.minDistance, d1 * 0.4);
    const step = () => {
      if (!this.v.renderer) return;
      const u = clamp((performance.now() - s) / ms, 0, 1), k = 1 - (1 - u) ** 3;
      c.target.lerpVectors(t0, t, k); cam.position.lerpVectors(p0, p, k).sub(c.target).setLength(d0 * (1 - k) + d1 * k).add(c.target); c.update(); this.v.render();
      this.fly = u < 1 ? requestAnimationFrame(step) : 0;
    };
    this.fly = requestAnimationFrame(step);
  }

  /* ---------- drawing ---------- */
  // The row of wheels covers the bottom of the view: the picture moves up by half of it, so the car sits in what is left.
  frame() {
    this.size(); const y = Math.round(Math.min(this.api.pad(), this.H * 0.5) / 2) / this.H;
    if (y !== (this.v.lift || 0)) { this.v.lift = y; this.v.lifted(); }
    this.glow(); this.lamp();
  }
  // Close up, a soft lamp beside the camera shines on what you are looking at, and only there.
  lamp() {
    const L = this.v.spot, cam = this.v.camera, p = this.ready && this.part && this.at(this.ax), t = p ? this.world(p, 0, 0, 0) : this.v.controls.target, d = cam.position.distanceTo(t);
    const far = this.v.home ? Math.min(6.5, this.v.home.position.distanceTo(this.v.home.target)) : 6.5, u = this.car ? clamp((far * 0.8 - d) / (far * 0.3), 0, 1) : 0; L.intensity = 5 * u * u * (3 - 2 * u); if (!u) return;
    const side = V(1, 0, 0).applyQuaternion(cam.quaternion), up = V(0, 1, 0).applyQuaternion(cam.quaternion);
    L.position.copy(cam.position).addScaledVector(side, -0.35 * d).addScaledVector(up, 0.4 * d); L.target.position.copy(t); L.target.updateMatrixWorld();
    L.angle = Math.min(0.7, Math.atan((p ? p.R * 1.9 : 0.8) / L.position.distanceTo(t)));
  }
  // The rim or tire pair under the pointer glows: its own shapes drawn once more in the part's colour. The car itself is not touched.
  glow() {
    const h = this.ready && !this.drag && this.over, on = h && PART[h.part].tab === 'wheels' && !(h.part === this.part && h.ax === this.ax), list = [];
    if (on) for (const c of Object.keys(this.place).filter(c => c[1] === h.ax || (h.ax === 'r' && c[1] === 'm'))) {
      const w = this.car.getObjectByName(`wheel_${c}`); if (!w) continue;
      w.updateWorldMatrix(true, true);
      const walk = (o, rim) => {
        if (!o.visible) return;
        rim ||= o.name === `wheel_${c}_stock_rim` || !!o.userData.mmSwapRim;
        if (o.isMesh && o.geometry && (/tyre|tire|rubber|tread|sidewall/i.test(o.name) ? 'tire' : rim ? 'rim' : '') === h.part) list.push(o);
        for (const k of o.children) walk(k, rim);
      };
      walk(w, false);
    }
    this.glows.clear(); if (!list.length) return;
    const m = (this.glowMat ||= {})[h.part] ||= new THREE.MeshBasicMaterial({color: PART[h.part].c, transparent: true, opacity: 0.42, depthWrite: false, toneMapped: false, side: THREE.DoubleSide, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -2});
    for (const o of list) {
      const x = o.isSkinnedMesh ? new THREE.SkinnedMesh(o.geometry, m) : new THREE.Mesh(o.geometry, m);
      if (o.isSkinnedMesh) x.bind(o.skeleton, o.bindMatrix);
      x.matrixAutoUpdate = false; x.matrix.copy(o.matrixWorld); x.frustumCulled = false; this.glows.add(x);
    }
  }
  size() { const w = this.host.clientWidth || 1, h = this.host.clientHeight || 1; if (w !== this.W || h !== this.H) { this.W = w; this.H = h; this.svg.setAttribute('viewBox', `0 0 ${w} ${h}`); } }
  chip(x, y, name, v, c, big, note) {
    const w = Math.max(name.length * (big ? 7 : 6.3), v.length * (big ? 12 : 7.6), (note || '').length * 6.4) + 24, h = big ? (note ? 74 : 56) : 38;
    y = clamp(y - h / 2, 62, Math.max(62, this.H - h - 14 - this.api.pad()));
    x = clamp(x - w / 2, 8, this.W - w - 8);
    for (const q of this.chips) if (x < q[0] + q[2] + 6 && x + w + 6 > q[0] && y < q[1] + q[3] + 6 && y + h + 6 > q[1]) y = y + h / 2 < q[1] + q[3] / 2 ? q[1] - h - 6 : q[1] + q[3] + 6;
    this.chips.push([x, y, w, h]);
    return `<g transform="translate(${N(x)} ${N(y)})"><rect width="${N(w)}" height="${h}" rx="8" class="cp" style="stroke:${c}"/><text x="${N(w / 2)}" y="${big ? 18 : 15}" class="cn">${esc(name)}</text><text x="${N(w / 2)}" y="${big ? 42 : 30}" class="cv${big ? ' big' : ''}" style="fill:${c}">${esc(v)}</text>${note ? `<text x="${N(w / 2)}" y="62" class="cn">${esc(note)}</text>` : ''}</g>`;
  }
  line(a, b, cls, st = '') { a = this.w2(a); b = this.w2(b); return `<path d="M${N(a[0])} ${N(a[1])}L${N(b[0])} ${N(b[1])}" class="${cls}" style="${st}"/>`; }
  loop(p, r, cls, st = '') { let d = ''; for (let i = 0; i <= 48; i++) { const t = i / 48 * Math.PI * 2, q = this.w2(this.world(p, p.W / 2, Math.cos(t) * r, Math.sin(t) * r)); d += (i ? 'L' : 'M') + N(q[0]) + ' ' + N(q[1]); } return `<path d="${d}" class="${cls}" style="${st}"/>`; }
  outline(part, p, c, cls) { return part === 'rim' ? this.loop(p, p.rim, cls, `stroke:${c}`) : part === 'tire' ? this.loop(p, p.R, cls, `stroke:${c}`) + this.loop(p, p.rim, cls + ' thin', `stroke:${c}`) : this.loop(p, p.R, cls + ' thin', `stroke:${c}`); }
  // How far the tire's top sits past the fender, cm; null where the car has no fender over it.
  poke(ax) { const p = this.at(ax); if (!p?.lip || !p.side) return null; return (p.side * this.body.worldToLocal(this.world(p, p.W * 0.52, p.R * 0.93, 0)).x - p.lip) * 100; }
  dial(ax, D) {
    const c = P.camber.c, r = this.ray('camber', ax), l = this.api.list('camber', ax), i = this.near(l, this.api.val('camber', ax)), pos = D ? D.i0 + D.t / D.gap : i, th = q => this.turn(l, q, r), hot = this.hot === 'camber' || this.key === 'camber' || D, lim = D && (i === 0 || i === l.length - 1), col = lim ? '#ff5d5d' : c, a = th(pos); let s = '';
    if (D) { s += `<path d="${arc(r.x, r.y, DR, th(0), th(l.length - 1))}" class="gr"/>`; l.forEach((v, j) => { const t = th(j), h = v === 0 ? 13 : j === i ? 11 : 6, sx = Math.sin(t), cy = -Math.cos(t); s += `<path d="M${N(r.x + sx * (DR - h))} ${N(r.y + cy * (DR - h))}L${N(r.x + sx * (DR + h))} ${N(r.y + cy * (DR + h))}" class="tick" style="stroke:${v === 0 ? '#fff' : j === i ? c : '#aab0bd'};stroke-width:${v === 0 || j === i ? 3 : 1.5}"/>`; }); }
    else { const w = 0.62; s += `<path d="${arc(r.x, r.y, DR, a - w, a + w)}" class="ha"/><path d="${arc(r.x, r.y, DR, a - w, a + w)}" class="hb" style="stroke:${c};stroke-width:${hot ? 5 : 3}"/>`; for (const g of [-1, 1]) { const t = a + w * g; s += headAt(r.x + Math.sin(t) * DR, r.y - Math.cos(t) * DR, Math.cos(t) * g, Math.sin(t) * g, c); } }
    s += `<path d="M${N(r.x)} ${N(r.y)}L${N(r.x + Math.sin(a) * DR)} ${N(r.y - Math.cos(a) * DR)}" class="hb" style="stroke:${col};stroke-width:2.5"/><circle cx="${N(r.x)}" cy="${N(r.y)}" r="${hot ? 14 : 12}" class="kn" style="fill:${col}"/><path d="M${N(r.x - 6)} ${N(r.y)}h12M${N(r.x)} ${N(r.y - 6)}v12" style="stroke:#0c0d10;stroke-width:2"/>`;
    return s + this.chip(r.x, r.y - DR - (D ? 66 : 34), 'Camber', this.api.text('camber', ax, true), col, !!D, D ? this.api.note('camber', ax, lim) : '');
  }
  handle(k, ax) {
    const c = P[k].c, hot = this.hot === k || this.key === k, D = this.drag?.k === k ? this.drag : null; let s = '';
    const dim = D || hot || !(this.hot || this.key) ? 1 : 0.35;
    if (k === 'camber') return `<g style="opacity:${dim}">${this.dial(ax, D)}</g>`;
    if (P[k].twin) { const a = this.spot(k, ax, 1).p, b = this.spot(k, ax, -1).p; s += this.line(a, b, 'dia', `stroke:${c}`) + this.line(a, b, 'dia2', `stroke:${c}`); }
    if (D) {   // the rail: one tick for every step the game has, the thumb under the pointer
      const l = D.list, i = this.near(l, this.api.val(k, ax)), n = l.length, st = this.api.stock(k, ax), g = D.gap, {dx, dy} = D, px = -dy, py = dx, pos = D.i0 + D.t / g, tx = D.x + dx * D.t, ty = D.y + dy * D.t;
      const a = Math.max(-D.i0, pos - D.i0 - 11), b = Math.min(n - 1 - D.i0, pos - D.i0 + 11);
      s += `<path d="M${N(D.x + dx * a * g)} ${N(D.y + dy * a * g)}L${N(D.x + dx * b * g)} ${N(D.y + dy * b * g)}" class="gr"/>`;
      for (let j = 0; j < n; j++) { const f = 1 - Math.abs(j - pos) / 12; if (f <= 0) continue; const t = (j - D.i0) * g, z = l[j] === st, on = j === i, h = z ? 13 : on ? 11 : 6, X = D.x + dx * t, Y = D.y + dy * t;
        s += `<path d="M${N(X - px * h)} ${N(Y - py * h)}L${N(X + px * h)} ${N(Y + py * h)}" class="tick" style="stroke:${z ? '#fff' : on ? c : '#aab0bd'};opacity:${f.toFixed(2)};stroke-width:${z || on ? 3 : 1.5}"/>`; }
      const lim = n > 1 && (i === 0 || i === n - 1), col = lim ? '#ff5d5d' : c;
      if (P[k].twin) { const q = this.ray(k, ax, -D.e); s += headAt(q.x + q.dx * 6, q.y + q.dy * 6, q.dx, q.dy, col, 1.3); }
      const flat = Math.abs(dx) > 0.7;
      return s + `<circle cx="${N(tx)}" cy="${N(ty)}" r="13" class="kn" style="fill:${col}"/>` + this.chip(tx + (flat ? 0 : (tx > this.W / 2 ? -1 : 1) * 150), ty - (flat ? 96 : 0), P[k].name, this.api.text(k, ax, true), col, true, this.api.note(k, ax, lim));
    }
    for (const e of ends(k)) { const r = this.ray(k, ax, e), x2 = r.x + r.dx * r.L, y2 = r.y + r.dy * r.L, l = `M${N(r.x)} ${N(r.y)}L${N(x2)} ${N(y2)}`;
      s += `<path d="${l}" class="ha"/><path d="${l}" class="hb" style="stroke:${c};stroke-width:${hot ? 5 : 3}"/>${headAt(x2, y2, r.dx, r.dy, c)}<circle cx="${N(r.x)}" cy="${N(r.y)}" r="${hot ? 6 : 4.5}" style="fill:#0c0d10;stroke:${c};stroke-width:2.5"/><circle cx="${N((r.x + x2) / 2)}" cy="${N((r.y + y2) / 2)}" r="${hot ? 11 : 8.5}" style="fill:${c}" class="kn"/>`;
      if (e === 1) { const ex = x2 + r.dx * 20, ey = y2 + r.dy * 20, flat = Math.abs(r.dx) > 0.35; s += k === 'width' ? this.chip((r.x + x2) / 2, Math.max(r.y, y2) + 38, P[k].name, this.api.text(k, ax, true), c, false) : this.chip(ex + (flat ? Math.sign(r.dx) * 60 : 0), ey + (flat ? 0 : Math.sign(r.dy) * 20), P[k].name, this.api.text(k, ax, true), c, false); } }
    return `<g style="opacity:${dim}">${s}</g>`;
  }
  paint() {
    if (!this.car || !this.v.renderer) return;
    let s = ''; this.size(); this.chips = [];
    if (this.api.on() && this.at('f')) {
      this.v.camera.updateMatrixWorld(); const ax = this.ax, h = this.over, D = this.drag;
      if (h && !D && !(h.part === this.part && h.ax === ax) && this.at(h.ax)) { const c = PART[h.part].c, p = this.at(h.ax), t = `${END[h.ax]} ${PART[h.part].name}`, w = t.length * 7.4 + 24, q = this.w2(this.world(p, p.W / 2, h.part === 'susp' ? p.R + 0.12 : h.part === 'tire' ? -(p.R + p.rim) / 2 : 0, 0));
        s += this.outline(h.part, p, c, 'ho') + `<g class="tag"><rect x="${N(q[0] - w / 2)}" y="${N(q[1] - 14)}" width="${N(w)}" height="28" rx="14" style="fill:${c}"/><text x="${N(q[0])}" y="${N(q[1] + 5)}">${t}</text></g>`; }
      if (this.part && this.at(ax)) s += this.marks(ax, D) + this.shown.slice().sort((a, b) => (a === this.hot) - (b === this.hot)).map(k => this.handle(k, ax)).join('');
    }
    if (s !== this.was) this.svg.innerHTML = this.was = s;
  }
  marks(ax, D) {
    const p = this.at(ax), c = PART[this.part].c, k = D?.k || this.hot || this.key; let s = this.part === 'susp' ? this.loop(p, p.R, 'fend') : this.outline(this.part, p, c, 'sel');
    if (D) s += this.loop(D.ghost, D.ghost.R, 'ghost') + (this.part === 'susp' ? '' : this.loop(D.ghost, D.ghost.rim, 'ghost'));
    if (['width', 'track', 'camber'].includes(k) && p.lip) { const x = (p.side || 1) * p.lip, w = y => this.body.localToWorld(V(x, y, p.z)), lo = w(p.y - p.R); s += this.line(lo, w(p.y + p.R + 0.25), 'fend'); const q = this.w2(lo); s += `<text x="${N(q[0])}" y="${N(q[1] + 16)}" class="ft">Fender line</text>`; }
    if (k === 'camber') { const m = this.world(p, p.W / 2, 0, 0), up = this.dir(0, 1, 0); for (const e of [1, -1]) { const t = this.world(p, p.W / 2, p.R * e, 0), u = m.clone().addScaledVector(up, p.R * e), [A, B, C] = [m, t, u].map(q => this.w2(q)); s += `<path d="M${N(A[0])} ${N(A[1])}L${N(B[0])} ${N(B[1])}L${N(C[0])} ${N(C[1])}Z" style="fill:${P.camber.c};opacity:.28"/>` + this.line(m, u, 'fend') + this.line(m, t, 'gl', `stroke:${P.camber.c}`); } }
    if (k === 'track' && p.side) { const w = (x, z) => this.body.localToWorld(V(x, p.y - p.R + 0.01, p.z + z)); s += this.line(w(-p.x, 0), w(p.x, 0), 'dia2', `stroke:${P.track.c}`); for (const x of [-p.x, p.x]) s += this.line(w(x, -0.08), w(x, 0.08), 'gl', `stroke:${P.track.c}`); }
    if (k === 'width') { const r = (p.R + p.rim) / 2; s += this.line(this.world(p, -p.W / 2, -r * 0.8, r * 0.6 * fwd(ax)), this.world(p, p.W / 2, -r * 0.8, r * 0.6 * fwd(ax)), 'gl', `stroke:${P.width.c}`); }
    return s;
  }
}
