import * as THREE from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {MeshoptDecoder} from './vendor/meshoptimizer/meshopt_decoder_reference.js';

const SIZE = 160, VER = 'rim-v3-';
let gate = () => true;
export function setGate(f) { gate = f; }
const urls = new Map(), waiting = new Map();
let R = null, db = null, busy = false;
const queue = [];

function store() {
  if (db) return db;
  db = new Promise(ok => {
    const r = indexedDB.open('dbsl-thumbs', 1);
    r.onupgradeneeded = () => r.result.createObjectStore('t');
    r.onsuccess = () => ok(r.result);
    r.onerror = () => ok(null);
  });
  return db;
}
async function getCached(key) {
  const d = await store(); if (!d) return null;
  return new Promise(ok => { const q = d.transaction('t').objectStore('t').get(key); q.onsuccess = () => ok(q.result || null); q.onerror = () => ok(null); });
}
async function putCached(key, blob) {
  const d = await store(); if (!d) return;
  d.transaction('t', 'readwrite').objectStore('t').put(blob, key);
}
let K = null;
function kit() {
  if (K) return K;
  const scene = new THREE.Scene();
  scene.add(new THREE.HemisphereLight(0xffffff, 0x30343c, 1.6));
  const key = new THREE.DirectionalLight(0xffffff, 1.8); key.position.set(3, 2, 2); scene.add(key);
  const rim = new THREE.DirectionalLight(0xbfd8ff, 0.9); rim.position.set(-2, 1, -3); scene.add(rim);
  const cam = new THREE.PerspectiveCamera(30, 1, 0.01, 50);
  const loader = new GLTFLoader(); loader.setMeshoptDecoder(MeshoptDecoder);
  return (K = {scene, cam, loader});
}
let shared = () => null;
export function setRenderer(f) { shared = f; }
function own() {   // only until the car view has a renderer
  if (R) return R;
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = SIZE;
  const r = new THREE.WebGLRenderer({canvas, antialias: true, alpha: true, preserveDrawingBuffer: true, powerPreference: 'low-power'});
  r.setPixelRatio(1); r.setSize(SIZE, SIZE, false);
  return (R = r);
}
const SRGB = new Uint8ClampedArray(256).map((_, i) => { const v = i / 255; return 255 * (v <= 0.0031308 ? 12.92 * v : 1.055 * v ** (1 / 2.4) - 0.055); });
const RT = new Map();
let pic = null;
function shoot(r, scene, cam, SIZE = 160) {
  if (!RT.has(SIZE)) RT.set(SIZE, new THREE.WebGLRenderTarget(SIZE, SIZE, {samples: 4}));
  const rt = RT.get(SIZE);
  const prev = r.getRenderTarget(), cc = r.getClearColor(new THREE.Color()), ca = r.getClearAlpha();
  const px = new Uint8Array(SIZE * SIZE * 4);
  try {
    r.setRenderTarget(rt); r.setClearColor(0x000000, 0); r.clear(); r.render(scene, cam);
    r.readRenderTargetPixels(rt, 0, 0, SIZE, SIZE, px);
  } finally { r.setRenderTarget(prev); r.setClearColor(cc, ca); }
  pic ||= document.createElement('canvas'); pic.width = pic.height = SIZE;
  const ctx = pic.getContext('2d'), img = ctx.createImageData(SIZE, SIZE), d = img.data;
  for (let y = 0; y < SIZE; y++) for (let x = 0; x < SIZE; x++) {
    const i = ((SIZE - 1 - y) * SIZE + x) * 4, o = (y * SIZE + x) * 4, a = px[i + 3];
    if (!a) continue;
    const k = 255 / a;
    d[o] = SRGB[Math.min(255, px[i] * k) | 0]; d[o + 1] = SRGB[Math.min(255, px[i + 1] * k) | 0]; d[o + 2] = SRGB[Math.min(255, px[i + 2] * k) | 0]; d[o + 3] = a;
  }
  ctx.putImageData(img, 0, 0);
  return new Promise(ok => pic.toBlob(ok, 'image/webp', 0.86));
}
// A tire, close up on its tread and shoulder: id is t:<model>|<tread picture>|<sidewall picture>.
const tx = new Map();
const picture = f => { if (!tx.has(f) && tx.size > 11) tx.delete(tx.keys().next().value); if (!tx.has(f)) tx.set(f, new THREE.TextureLoader().loadAsync('mm-hq/' + f).then(t => { t.flipY = false; t.wrapS = t.wrapT = THREE.RepeatWrapping; t.colorSpace = THREE.NoColorSpace; t.anisotropy = 8; return t; }).catch(() => null)); return tx.get(f); };
// The same view as the game's shop pictures, for the ones the pack has no shop picture of. Solved from the shop pictures
// themselves (31 Dec 2026): every wheel fills the same box of its 256 x 256 picture, trucks and industrial a bigger one.
const SHOP = {size: 240, rim: {yaw: 25, pitch: 0, fov: 6.3, wide: 1.03}, box: [25, 31, 232, 222], big: [16, 21, 240, 235], tire: {yaw: 64.7, pitch: 4.9, fov: 13.8, x: -0.303, y: 0.492, zoom: 2.615, wide: 0.793}};
const D2R = Math.PI / 180, dirOf = v => new THREE.Vector3(Math.cos(v.yaw * D2R) * Math.cos(v.pitch * D2R), Math.sin(v.pitch * D2R), Math.sin(v.yaw * D2R) * Math.cos(v.pitch * D2R));
function shopFrame(cam, obj, box) {   // the wheel's outline onto that box
  cam.updateMatrixWorld(true); cam.updateProjectionMatrix(); obj.updateMatrixWorld(true);
  const M = cam.projectionMatrix.clone().multiply(cam.matrixWorldInverse), v = new THREE.Vector3(), a = [9, 9, -9, -9];
  obj.traverse(o => { if (!o.isMesh) return; const p = o.geometry.attributes.position; for (let i = 0; i < p.count; i += 3) { v.fromBufferAttribute(p, i).applyMatrix4(o.matrixWorld).applyMatrix4(M);
    a[0] = Math.min(a[0], v.x); a[1] = Math.min(a[1], v.y); a[2] = Math.max(a[2], v.x); a[3] = Math.max(a[3], v.y); } });
  const b = [box[0] / 128 - 1, 1 - box[3] / 128, box[2] / 128 - 1, 1 - box[1] / 128], sx = (b[2] - b[0]) / (a[2] - a[0]), sy = (b[3] - b[1]) / (a[3] - a[1]);
  cam.projectionMatrix.premultiply(new THREE.Matrix4().makeScale(sx, sy, 1).setPosition((b[0] + b[2] - sx * (a[0] + a[2])) / 2, (b[1] + b[3] - sy * (a[1] + a[3])) / 2, 0));
  cam.projectionMatrixInverse.copy(cam.projectionMatrix).invert();
}
async function drawTire(id, shop) {
  const [a, tread, wall] = id.slice(2).split('|'), {scene, cam, loader} = kit(), obj = (await loader.loadAsync(`mm-hq/${a}.glb`)).scene, hasTread = [];
  obj.traverse(o => { if (o.isMesh && /@tread/.test(o.name)) hasTread.push(o); });
  const wallMap = []; obj.traverse(o => { if (o.isMesh && /@sidewall/.test(o.name)) wallMap.push(o.material.normalMap); });
  const box = new THREE.Box3().setFromObject(obj), c = box.getCenter(new THREE.Vector3()), s = box.getSize(new THREE.Vector3()), R = Math.max(s.y, s.z) / 2 || 0.5, made = [];
  for (const o of (() => { const l = []; obj.traverse(x => x.isMesh && l.push(x)); return l; })()) {
    const kind = /@(sidewall|tread|rubber)/.exec(o.name)?.[1], f = kind === 'sidewall' ? wall : kind === 'tread' || !hasTread.length ? tread : '', like = o.material.normalMap || wallMap[0];
    let t = f && like ? await picture(f) : null;
    if (t) { t = t.clone(); t.repeat.copy(like.repeat); t.offset.copy(like.offset); t.channel = like.channel; t.needsUpdate = true; made.push(t); }
    o.material = new THREE.MeshStandardMaterial({color: shop ? '#3a3635' : '#565b66', roughness: shop ? 0.68 : 0.5, metalness: 0.05, normalMap: t || o.material.normalMap || null, side: THREE.DoubleSide}); o.material.normalScale.set(2.4, 2.4);
  }
  const g = new THREE.Group(), v = SHOP.tire, fov = cam.fov; obj.position.sub(c); g.add(obj); g.scale.set((shop ? v.wide : 0.42) / (s.x / R) / R, 1 / R, 1 / R);   // every tire to one size: only the pattern differs
  if (shop) {
    const hub = new THREE.Mesh(new THREE.CircleGeometry(0.72, 48), new THREE.MeshBasicMaterial({color: '#141315'})); hub.rotation.y = Math.PI / 2; hub.scale.set(R, R, 1); hub.position.x = s.x * 0.2; g.add(hub); made.push(hub.geometry, hub.material);   // the dark wheel in it
    const d = dirOf(v), at = new THREE.Vector3(Math.sin(v.yaw * D2R) * v.x, v.y, -Math.cos(v.yaw * D2R) * v.x).addScaledVector(d, 0.6);
    cam.fov = v.fov; cam.position.copy(at).addScaledVector(d, 1 / v.zoom / Math.tan(v.fov * D2R / 2) + 1); cam.lookAt(at); cam.updateProjectionMatrix();
  } else { cam.position.set(1.25, 0.72, 2.45); cam.lookAt(0.02, 0.2, 0.74); cam.fov = 21; cam.far = 2.75; cam.updateProjectionMatrix(); }   // the far side of the tire is cut away
  const lamp = new THREE.DirectionalLight(0xffffff, 2.6); lamp.position.set(-2.2, 2.6, 1.2); scene.add(g, lamp);
  try { return await shoot(shared() || own(), scene, cam, shop ? SHOP.size : SIZE); }
  finally { cam.fov = fov; cam.far = 50; cam.updateProjectionMatrix(); scene.remove(g, lamp); obj.traverse(o => { if (o.isMesh) { o.geometry.dispose(); o.material.dispose(); } }); for (const t of made) t.dispose(); }
}
async function draw(word) {
  const shop = word.startsWith('s:'); if (shop) word = word.slice(2);
  if (word.startsWith('t:')) return drawTire(word, shop);
  const {scene, cam, loader} = kit();
  const gltf = await loader.loadAsync(`mm-hq/rim_${word}.glb`);
  const obj = gltf.scene;
  const box = new THREE.Box3().setFromObject(obj), c = box.getCenter(new THREE.Vector3()), s = box.getSize(new THREE.Vector3());
  obj.position.sub(c);
  const rad = Math.max(s.y, s.z) / 2 || 0.3, d = rad / Math.tan(THREE.MathUtils.degToRad(15)) * 1.12;
  const fov = cam.fov, lamps = [], g = new THREE.Group(); g.add(obj);
  if (shop) {
    const v = SHOP.rim; let big = false; obj.traverse(o => { big ||= /rim_(truck|industrial|\w*train)/.test(o.name); });
    g.scale.set(v.wide * rad / s.x, 1, 1); cam.fov = v.fov; cam.position.copy(dirOf(v)).multiplyScalar(rad * 1.15 / Math.tan(v.fov * D2R / 2)); cam.lookAt(0, 0, 0);
    obj.traverse(o => { if (o.isMesh) o.material = [].concat(o.material).map(m => new THREE.MeshStandardMaterial({color: big ? '#b4b7c4' : '#b3b1a9', roughness: 0.36, metalness: 0.5, normalMap: m.normalMap || null, side: THREE.DoubleSide}))[0]; });
    lamps.push(new THREE.DirectionalLight('#fffaf0', 2.6), new THREE.DirectionalLight('#c9a8d8', 0.6)); lamps[0].position.set(3, 3, -2); lamps[1].position.set(-1, 0, 3); scene.add(...lamps);
    shopFrame(cam, g, big ? SHOP.big : SHOP.box);
  } else { cam.position.set(d * 0.82, d * 0.16, d * 0.55); cam.lookAt(0, 0, 0); }
  scene.add(g);
  try { return await shoot(shared() || own(), scene, cam, shop ? SHOP.size : SIZE); }
  finally {
    cam.fov = fov; cam.updateProjectionMatrix(); scene.remove(g, ...lamps);
    obj.traverse(o => { if (o.isMesh) { o.geometry.dispose(); for (const m of [].concat(o.material)) { for (const v of Object.values(m)) if (v?.isTexture) v.dispose(); m.dispose(); } } });
  }
}
async function pump() {
  if (busy) return;
  busy = true;
  while (queue.length) {
    while (!gate()) await new Promise(ok => setTimeout(ok, 400));
    await new Promise(ok => requestAnimationFrame(ok));
    const word = queue.shift(), key = (word.startsWith('s:') ? 'shop-v1-' : word.startsWith('t:') ? 'tire-v2-' : VER) + word;
    try {
      let blob = await getCached(key);
      if (!blob) { blob = await draw(word); if (blob) putCached(key, blob); }
      const url = blob ? URL.createObjectURL(blob) : '';
      urls.set(word, url);
      for (const f of waiting.get(word) || []) f(url);
    } catch (e) { console.warn('rim picture', word, e); for (const f of waiting.get(word) || []) f(''); }
    waiting.delete(word);
  }
  busy = false;
}
const idOf = w => /^[ts]:/.test(w) ? String(w) : String(+w >>> 0);
export function thumb(word, now) {
  word = idOf(word);
  if (urls.has(word)) return Promise.resolve(urls.get(word));
  return new Promise(ok => {
    if (!waiting.has(word)) { waiting.set(word, []); now ? queue.unshift(word) : queue.push(word); }
    else if (now) { const i = queue.indexOf(word); if (i > 0) queue.unshift(...queue.splice(i, 1)); }   // on screen: it goes first
    waiting.get(word).push(ok);
    pump();
  });
}
export const WARM = {done: 0, total: 0};
export function warm(words, progress) {
  const list = [...new Set(words.map(idOf))];
  WARM.total = list.length; WARM.done = 0;
  for (const w of list) thumb(w).finally(() => { WARM.done++; progress?.(WARM.done, WARM.total); });
}
// The game's own shop picture instead, when Settings asks for it and the pack has one: shop_rim_<number> or an img's data-shop.
// Without one, our own picture is drawn in the shop's view (an id with s: in front).
let shopOn = () => false, shopHas = () => false;
export function setShop(on, has) { shopOn = on; shopHas = has; }
const picId = img => (shopOn() ? 's:' : '') + idOf(img.dataset.rim);
const shopPic = img => { if (!shopOn()) return ''; const f = img.dataset.shop || `shop_rim_${idOf(img.dataset.rim)}.webp`; return shopHas(f) ? 'mm-hq/' + f : ''; };
let io = null;
export function observe(el) {
  io ||= new IntersectionObserver(es => {
    for (const e of es) {
      if (!e.isIntersecting) continue;
      io.unobserve(e.target);
      const img = e.target, w = picId(img);
      if (urls.has(w)) { const u = urls.get(w); if (u) img.src = u; else img.classList.add('none'); continue; }
      thumb(w, true).then(u => { if (u) img.src = u; else img.classList.add('none'); });
    }
  }, {rootMargin: '0px 300px'});
  el.querySelectorAll('img[data-rim]').forEach(img => {
    const s = shopPic(img);
    if (s) { img.loading = 'lazy'; img.classList.add('shop'); img.src = s; return; }
    const u = urls.get(picId(img));
    if (u) img.src = u; else io.observe(img);
  });
}
