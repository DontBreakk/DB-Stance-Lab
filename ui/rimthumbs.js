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
function own() {
  if (R) return R;
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = SIZE;
  const r = new THREE.WebGLRenderer({canvas, antialias: true, alpha: true, preserveDrawingBuffer: true, powerPreference: 'low-power'});
  r.setPixelRatio(1); r.setSize(SIZE, SIZE, false);
  return (R = r);
}
const SRGB = new Uint8ClampedArray(256).map((_, i) => { const v = i / 255; return 255 * (v <= 0.0031308 ? 12.92 * v : 1.055 * v ** (1 / 2.4) - 0.055); });
let rt = null, pic = null;
function shoot(r, scene, cam) {
  rt ||= new THREE.WebGLRenderTarget(SIZE, SIZE, {samples: 4});
  const prev = r.getRenderTarget(), cc = r.getClearColor(new THREE.Color()), ca = r.getClearAlpha();
  const px = new Uint8Array(SIZE * SIZE * 4);
  try {
    r.setRenderTarget(rt); r.setClearColor(0x000000, 0); r.clear(); r.render(scene, cam);
    r.readRenderTargetPixels(rt, 0, 0, SIZE, SIZE, px);
  } finally { r.setRenderTarget(prev); r.setClearColor(cc, ca); }
  pic ||= Object.assign(document.createElement('canvas'), {width: SIZE, height: SIZE});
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
async function draw(word) {
  const {scene, cam, loader} = kit();
  const gltf = await loader.loadAsync(`mm-hq/rim_${word}.glb`);
  const obj = gltf.scene;
  const box = new THREE.Box3().setFromObject(obj), c = box.getCenter(new THREE.Vector3()), s = box.getSize(new THREE.Vector3());
  obj.position.sub(c);
  const rad = Math.max(s.y, s.z) / 2 || 0.3, d = rad / Math.tan(THREE.MathUtils.degToRad(15)) * 1.12;
  cam.position.set(d * 0.82, d * 0.16, d * 0.55); cam.lookAt(0, 0, 0);
  scene.add(obj);
  try { return await shoot(shared() || own(), scene, cam); }
  finally {
    scene.remove(obj);
    obj.traverse(o => { if (o.isMesh) { o.geometry.dispose(); for (const m of [].concat(o.material)) { for (const v of Object.values(m)) if (v?.isTexture) v.dispose(); m.dispose(); } } });
  }
}
async function pump() {
  if (busy) return;
  busy = true;
  while (queue.length) {
    while (!gate()) await new Promise(ok => setTimeout(ok, 400));
    await new Promise(ok => requestAnimationFrame(ok));
    const word = queue.shift(), key = VER + word;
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
export function thumb(word) {
  word = String(word >>> 0);
  if (urls.has(word)) return Promise.resolve(urls.get(word));
  return new Promise(ok => {
    if (!waiting.has(word)) { waiting.set(word, []); queue.push(word); }
    waiting.get(word).push(ok);
    pump();
  });
}
export const WARM = {done: 0, total: 0};
export function warm(words, progress) {
  const list = [...new Set(words.map(w => String(w >>> 0)))];
  WARM.total = list.length; WARM.done = 0;
  for (const w of list) thumb(+w).finally(() => { WARM.done++; progress?.(WARM.done, WARM.total); });
}
let io = null;
export function observe(el) {
  io ||= new IntersectionObserver(es => {
    for (const e of es) {
      if (!e.isIntersecting) continue;
      io.unobserve(e.target);
      const img = e.target, w = img.dataset.rim;
      if (urls.has(String(+w >>> 0))) { const u = urls.get(String(+w >>> 0)); if (u) img.src = u; else img.classList.add('none'); continue; }
      thumb(+w).then(u => { if (u) img.src = u; else img.classList.add('none'); });
    }
  }, {rootMargin: '0px 300px'});
  el.querySelectorAll('img[data-rim]').forEach(img => {
    const u = urls.get(String(+img.dataset.rim >>> 0));
    if (u) img.src = u; else io.observe(img);
  });
}
