// DB Stance Lab: PLATES in the 3D view. Finds where the car's plates sit, writes the plate text on them, and gives each a box to
// click. A place with no plate keeps its box. Nothing here touches the save: a click sends "dbsl-plate" with the side.
import * as THREE from 'three';

const V = () => new THREE.Vector3(), BIG = [0.1465, 0.0728], SMALL = [0.0957, 0.0532], SVG = 'http://www.w3.org/2000/svg';
const calm = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
const FONT = '"Bahnschrift Condensed", "Bahnschrift SemiCondensed", "Arial Narrow", "Roboto Condensed", Arial, sans-serif';

// Dark letters on a light plate, light ones on a dark plate: from the picture left and right of its emblem.
function ink(img) {
  try {
    const c = Object.assign(document.createElement('canvas'), {width: 32, height: 16}), x = c.getContext('2d', {willReadFrequently: true});
    x.drawImage(img, 0, 0, 32, 16);
    let n = 0, sum = 0;
    for (const at of [3, 22]) { const d = x.getImageData(at, 5, 7, 6).data; for (let i = 0; i < d.length; i += 4) { sum += 0.2126 * d[i] + 0.7152 * d[i + 1] + 0.0722 * d[i + 2]; n++; } }
    return sum / n > 105 ? ['#16202b', '#ffffff66'] : ['#f6f3ea', '#00000080'];
  } catch { return ['#16202b', '#ffffff66']; }
}
function write(c, text, [col, edge]) {
  const x = c.getContext('2d'), W = c.width, H = c.height, words = String(text || '').trim().split(/\s+/).filter(Boolean);
  x.clearRect(0, 0, W, H);
  x.font = `700 ${H * 0.58}px ${FONT}`; x.textAlign = 'center'; x.textBaseline = 'alphabetic';
  const put = (word, from, to) => {
    const cell = Math.min((to - from) / word.length, W * 0.118), x0 = (from + to) / 2 - cell * (word.length - 1) / 2;
    [...word].forEach((ch, i) => {
      x.save(); x.translate(x0 + cell * i, H * 0.725); x.scale(Math.min(1.15, cell * 0.88 / x.measureText(ch).width), 1);
      x.fillStyle = edge; x.fillText(ch, 2, 3); x.fillStyle = col; x.fillText(ch, 0, 0); x.restore();
    });
  };
  if (words.length > 1) { put(words[0], W * 0.045, W * 0.375); put(words[1], W * 0.625, W * 0.955); } else if (words[0]) put(words[0], W * 0.04, W * 0.96);
}

export class Plates {
  constructor(viewer) {
    this.v = viewer; this.spots = []; this.text = ''; this.on = true; this.hot = null; this.sel = null; this.raf = 0; this.after = null;
    this.svg = document.createElementNS(SVG, 'svg'); this.svg.classList.add('plate-hot');
    viewer.host.append(this.svg);
    const was = viewer.onChange;
    viewer.onChange = (...a) => { was?.(...a); this.place(); };
  }
  dispose() { cancelAnimationFrame(this.raf); this.svg.remove(); this.spots = []; }
  scan(car) {
    this.spots = []; this.svg.replaceChildren();
    const body = car?.children[0], at = new Map();
    body?.traverse(o => { const k = /^plate_([fr])$/.exec(o.name)?.[1]; if (k && !(at.get(k)?.art)) { const art = o.children.find(c => /^plate_/.test(c.userData.mmAsset || '')) || null; if (!at.has(k) || art) at.set(k, {node: o, art}); } });
    for (const [side, {node, art}] of at) {
      const small = !!art && (/7770ccf8$/.test(art.userData.mmAsset) || art.scale.x < 0.9);
      const box = document.createElementNS(SVG, 'polygon'), plus = document.createElementNS(SVG, 'path');
      this.svg.append(box, plus);
      this.spots.push({plate: true, side, node, art, half: small ? SMALL : BIG, box, plus, quad: null});
    }
    this.letters(); this.place();
  }
  setText(t) { t = String(t || '').trim().replace(/\s+/g, ' '); if (t === this.text) return; this.text = t; this.letters(); this.v.render(); }
  letters() {
    for (const s of this.spots) {
      if (!s.art) continue;
      if (!s.ink) {
        const real = /7770ccf8$/.test(s.art.userData.mmAsset), [w, h] = real ? SMALL : BIG;   // a scaled one brings its scale along
        let pic = null;
        s.art.traverse(o => { if (o.isMesh && /^plate_art/.test(o.material?.name || '')) pic = o.material.map?.image || pic; });
        const c = Object.assign(document.createElement('canvas'), {width: 512, height: 256}), map = new THREE.CanvasTexture(c);
        map.colorSpace = THREE.SRGBColorSpace; map.anisotropy = 8;
        const m = new THREE.Mesh(new THREE.PlaneGeometry(w * 2, h * 2), new THREE.MeshStandardMaterial({name: 'plate_text', map, transparent: true, depthWrite: false, roughness: 0.4, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2}));
        m.name = 'plate_text'; m.position.z = real ? 0.0032 : 0.0021;
        s.art.add(m); s.ink = ink(pic); s.c = c; s.map = map;
      }
      write(s.c, this.text, s.ink); s.map.needsUpdate = true;
    }
  }
  spot(side) { return this.spots.find(s => s.side === side) || null; }
  facing(s) {
    const p = s.node.getWorldPosition(V()), n = V().set(0, 0, 1).applyQuaternion(s.node.getWorldQuaternion(new THREE.Quaternion()));
    return {p, n, ok: this.v.camera.position.clone().sub(p).normalize().dot(n) > 0.12};
  }
  // The boxes over the picture, after every drawn frame.
  place() {
    const el = this.v.renderer?.domElement; if (!el || !this.spots.length) { this.after?.(null); return; }
    const W = el.clientWidth, H = el.clientHeight, cam = this.v.camera;
    this.svg.setAttribute('viewBox', `0 0 ${W} ${H}`);
    let at = null;
    for (const s of this.spots) {
      const f = this.facing(s);
      s.quad = null; s.dist = cam.position.distanceTo(f.p);
      if (this.on && f.ok) {
        const [hw, hh] = s.half, q = [[-hw, hh], [hw, hh], [hw, -hh], [-hw, -hh]].map(([x, y]) => { const p = s.node.localToWorld(V().set(x, y, 0.002)).project(cam); return p.z > 1 ? null : [(p.x + 1) * W / 2, (1 - p.y) * H / 2]; });
        if (q.every(Boolean)) s.quad = q;
      }
      s.box.style.display = s.quad ? '' : 'none'; s.plus.style.display = s.quad && !s.art ? '' : 'none';
      if (!s.quad) continue;
      s.box.setAttribute('points', s.quad.map(p => p.map(n => n.toFixed(1)).join()).join(' '));
      s.box.setAttribute('class', `${s.art ? '' : 'empty '}${this.hot === s || this.sel === s.side ? 'on' : ''}`);
      if (!s.art) {
        const [a, , c, d] = s.quad, mid = [(a[0] + c[0]) / 2, (a[1] + c[1]) / 2], k = 0.22 * Math.hypot(d[0] - a[0], d[1] - a[1]);
        s.plus.setAttribute('d', `M${mid[0] - k} ${mid[1]}h${2 * k}M${mid[0]} ${mid[1] - k}v${2 * k}`);
      }
      if (this.sel === s.side) { const xs = s.quad.map(p => p[0]), ys = s.quad.map(p => p[1]); at = {l: Math.min(...xs), r: Math.max(...xs), t: Math.min(...ys), b: Math.max(...ys), W, H}; }
    }
    this.after?.(at);
  }
  hit(x, y) {
    const r = this.v.renderer.domElement.getBoundingClientRect(); x -= r.left; y -= r.top;
    for (const s of this.spots) {
      if (!s.quad) continue;
      const cx = s.quad.reduce((a, p) => a + p[0], 0) / 4, cy = s.quad.reduce((a, p) => a + p[1], 0) / 4, xs = s.quad.map(p => p[0]), ys = s.quad.map(p => p[1]);
      // a far plate is still a fair target
      const kx = Math.max(1, 34 / (Math.max(...xs) - Math.min(...xs) || 1)), ky = Math.max(1, 20 / (Math.max(...ys) - Math.min(...ys) || 1)), q = s.quad.map(p => [cx + (p[0] - cx) * kx, cy + (p[1] - cy) * ky]);
      let inside = false;
      for (let i = 0, j = 3; i < 4; j = i++) if ((q[i][1] > y) !== (q[j][1] > y) && x < (q[j][0] - q[i][0]) * (y - q[i][1]) / (q[j][1] - q[i][1]) + q[i][0]) inside = !inside;
      if (!inside) continue;
      const h = this.v.mmTop(x + r.left, y + r.top, 'hit');
      if (!h || h.distance > s.dist - 0.2) return s;                   // nothing in front of it
    }
    return null;
  }
  glow(s) { if (this.hot === s) return; this.hot = s; this.place(); }
  // The camera goes up to a plate, and back.
  look(side) {
    const s = this.spot(side); if (!s) return;
    if (this.v.spin) this.v.setSpin(false, true);
    const {p, n} = this.facing(s), c = this.v.camera, t = this.v.controls.target;
    this.home ||= {p: c.position.clone(), t: t.clone()};
    n.y = 0; n.normalize();
    const right = V().crossVectors(V().set(0, 1, 0), n).normalize(), d = 2.1, w = 2 * d * Math.tan(c.fov * Math.PI / 360) * c.aspect;
    const aim = p.clone().addScaledVector(right, w * 0.09); aim.y -= w / c.aspect * 0.07;
    this.fly(aim.clone().addScaledVector(n, d).addScaledVector(right, -0.35).setY(Math.max(p.y + 0.32, 0.4)), aim);
  }
  back() { const h = this.home; this.home = null; if (h) this.fly(h.p, h.t); }
  fly(p, t) {
    cancelAnimationFrame(this.raf);
    const c = this.v.camera, k = this.v.controls, p0 = c.position.clone(), t0 = k.target.clone(), was = performance.now(), ms = calm() ? 1 : 650;
    const stop = () => { cancelAnimationFrame(this.raf); this.raf = 0; k.removeEventListener('start', stop); };
    const step = now => {
      if (!this.v.renderer) return;
      const a = Math.min(1, Math.max(0, (now - was) / ms)), e = a * a * (3 - 2 * a);
      k.target.lerpVectors(t0, t, e);
      // round the car, not through it
      const s0 = new THREE.Spherical().setFromVector3(p0.clone().sub(t0)), s1 = new THREE.Spherical().setFromVector3(p.clone().sub(t));
      let da = s1.theta - s0.theta; da = Math.atan2(Math.sin(da), Math.cos(da));
      const s = new THREE.Spherical(s0.radius + (s1.radius - s0.radius) * e + Math.sin(Math.PI * a) * Math.abs(da) * 0.5, s0.phi + (s1.phi - s0.phi) * e, s0.theta + da * e);
      c.position.copy(k.target).add(V().setFromSpherical(s));
      k.update(); this.v.render();
      if (a < 1) this.raf = requestAnimationFrame(step); else stop();
    };
    k.addEventListener('start', stop);
    this.raf = requestAnimationFrame(step);
  }
}
