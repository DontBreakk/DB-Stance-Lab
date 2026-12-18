import * as THREE from 'three';

const CORNER = /@wheel_([lr])([fmr])/;
const AIRED_OUT = -12;

export const DEFAULT = {type: 'static', link: true, aired: false, f: {h: 0, c: 0, t: 0}, r: {h: 0, c: 0, t: 0}};

function prepare(root) {
  root.updateMatrixWorld(true);
  const all = [];
  root.traverse(o => { if (o.isMesh) all.push(o); });
  const set = new Set(all), meshes = all.filter(m => { for (let p = m.parent; p && p !== root; p = p.parent) if (set.has(p)) return false; return true; });
  const inWheel = o => { for (let p = o; p && p !== root; p = p.parent) if (p.userData.sgRole === 'wheel') return true; return false; };
  const centre = m => new THREE.Box3().setFromObject(m, true).getCenter(new THREE.Vector3());
  const corners = {};
  for (const m of meshes) { const k = CORNER.exec(m.name); if (k) (corners[k[1] + (k[2] === 'f' ? 'f' : 'r')] ||= []).push(centre(m)); }
  const avg = list => list?.length ? list.reduce((a, v) => a.add(v), new THREE.Vector3()).multiplyScalar(1 / list.length) : null;
  const lf = avg(corners.lf), rf = avg(corners.rf), lr = avg(corners.lr), rr = avg(corners.rr);
  const up = new THREE.Vector3(0, 1, 0);
  let lat = lf && rf ? lf.clone().sub(rf).setY(0).normalize() : new THREE.Vector3(1, 0, 0);
  const frontC = lf && rf ? lf.clone().add(rf).multiplyScalar(.5) : null, rearC = lr && rr ? lr.clone().add(rr).multiplyScalar(.5) : null;
  let fwd = frontC && rearC ? frontC.clone().sub(rearC).setY(0).normalize() : new THREE.Vector3().crossVectors(up, lat).normalize();
  const mid = frontC && rearC ? frontC.clone().add(rearC).multiplyScalar(.5) : new THREE.Box3().setFromObject(root, true).getCenter(new THREE.Vector3());
  const base = frontC && rearC ? frontC.distanceTo(rearC) : 2.6;
  const k = -Math.sign(new THREE.Vector3().crossVectors(fwd, up).dot(lat)) || 1;
  const items = meshes.map(m => {
    const c = centre(m), wheel = CORNER.test(m.name) || inWheel(m), d = c.clone().sub(mid);
    return {m, c, wheel, left: d.dot(lat) > 0, front: d.dot(fwd) > 0, s: THREE.MathUtils.clamp(d.dot(fwd) / base + .5, 0, 1), orig: m.matrixWorld.clone()};
  });
  return {items, lat, fwd, up, k, cur: {fh: 0, rh: 0, fc: 0, rc: 0, ft: 0, rt: 0}, raf: 0};
}

const targets = st => {
  const f = st.f, r = st.link ? st.f : st.r, out = st.type === 'air' && st.aired;
  return {fh: out ? AIRED_OUT : f.h, rh: out ? AIRED_OUT : r.h, fc: f.c, rc: r.c, ft: f.t, rt: r.t};
};

function place(S, v) {
  const T = new THREE.Matrix4(), R = new THREE.Matrix4(), M = new THREE.Matrix4(), inv = new THREE.Matrix4();
  for (const it of S.items) {
    if (it.wheel) {
      const c = (it.front ? v.fc : v.rc) * Math.PI / 180, t = (it.front ? v.ft : v.rt) / 100, side = it.left ? 1 : -1;
      const off = S.lat.clone().multiplyScalar(side * t), at = it.c.clone().add(off);
      R.makeRotationAxis(S.fwd, side * S.k * c);
      M.makeTranslation(at.x, at.y, at.z).multiply(R).multiply(T.makeTranslation(-at.x, -at.y, -at.z)).multiply(new THREE.Matrix4().makeTranslation(off.x, off.y, off.z)).multiply(it.orig);
    } else {
      const h = (v.rh + (v.fh - v.rh) * it.s) / 100;
      M.makeTranslation(0, h, 0).multiply(it.orig);
    }
    inv.copy(it.m.parent.matrixWorld).invert();
    M.premultiply(inv).decompose(it.m.position, it.m.quaternion, it.m.scale);
  }
}

export function applyStance(viewer, st, {instant = false} = {}) {
  const root = viewer?.vehicle?.root;
  if (!root || !viewer.renderer) return;
  const S = root.userData.stance ||= prepare(root);
  const goal = targets({...DEFAULT, ...st});
  cancelAnimationFrame(S.raf);
  const step = () => {
    let moving = false;
    for (const k in goal) {
      const d = goal[k] - S.cur[k];
      if (instant || Math.abs(d) < .02) S.cur[k] = goal[k]; else { S.cur[k] += d * .18; moving = true; }
    }
    place(S, S.cur);
    root.updateMatrixWorld(true);
    viewer.render();
    if (moving) S.raf = requestAnimationFrame(step);
  };
  step();
}
