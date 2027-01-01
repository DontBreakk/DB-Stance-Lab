// Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
// The 3D viewer behind View in 3D, the Wardrobe's 3D outfit editor and the garage. app.js imports it only when a 3D
// view first opens. It uses three.js 0.170.0 (ui/vendor/three, MIT, unmodified) through the page's import map, and
// meshoptimizer's reference decoder (ui/vendor/meshoptimizer, MIT, unmodified: plain JavaScript, no WASM and no worker,
// so the page's Content-Security-Policy stays as it is) for the Save Garage assets' EXT_meshopt_compression.
import * as THREE from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {RoomEnvironment} from 'three/addons/environments/RoomEnvironment.js';
import {LineSegments2} from 'three/addons/lines/LineSegments2.js';
import {LineSegmentsGeometry} from 'three/addons/lines/LineSegmentsGeometry.js';
import {LineMaterial} from 'three/addons/lines/LineMaterial.js';
import {MeshoptDecoder} from './vendor/meshoptimizer/meshopt_decoder_reference.js';
import {CAL, scenery} from './calib.js';
import {Doors} from './doors.js';
import {Steer} from './steer.js';
import {Susp, Xray} from './susp.js';
import {Plates} from './plates.js';

export const MAX_BYTES = 64 << 20;
const OK_REQUIRED = new Set(['EXT_texture_webp', 'KHR_mesh_quantization', 'KHR_texture_transform',
  'KHR_materials_emissive_strength', 'KHR_materials_specular', 'KHR_materials_ior', 'KHR_materials_unlit',
  'KHR_materials_clearcoat', 'KHR_materials_sheen', 'KHR_materials_transmission', 'KHR_materials_volume',
  'KHR_materials_iridescence', 'KHR_materials_anisotropy', 'KHR_materials_dispersion',
  'KHR_materials_diffuse_transmission', 'KHR_materials_variants']);
const NEEDS_DECODER = ['KHR_draco_mesh_compression', 'EXT_meshopt_compression', 'KHR_meshopt_compression',
  'KHR_texture_basisu', 'EXT_texture_avif'];
const DECODED = new Set(['EXT_meshopt_compression']);

// How far each point of every rim follows the rim offset: mesh name -> one byte a point (tools/rimbend.mjs).
let rimBend = null, rimBendWait = null;
const loadRimBend = () => rimBendWait ||= (async () => {
  try {
    const r = await fetch('rimbend.gz', {cache: 'no-cache'});
    if (!r.ok) throw new Error('HTTP ' + r.status);
    const b = await new Response(r.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer(), n = new DataView(b).getUint32(0, true), m = new Map();
    let at = 4 + n;
    for (const [name, count] of JSON.parse(new TextDecoder().decode(new Uint8Array(b, 4, n)))) { m.set(name, new Uint8Array(b, at, count)); at += count; }
    rimBend = m;
  } catch (e) { rimBendWait = null; console.warn('rimbend.gz: ' + e.message); }
})();

export class ModelError extends Error {
  constructor(code, detail) { super(detail || code); this.code = code; }
}

export function checkGlb(buf, {meshopt = false} = {}) {
  const bad = why => { throw new ModelError('bad', why); };
  if (!(buf instanceof ArrayBuffer) || buf.byteLength < 28) bad('too short');
  const v = new DataView(buf);
  if (v.getUint32(0, true) !== 0x46546c67 || v.getUint32(4, true) !== 2 || v.getUint32(8, true) !== buf.byteLength) bad('not glTF 2.0');
  const len = v.getUint32(12, true);
  if (v.getUint32(16, true) !== 0x4e4f534a || 20 + len > buf.byteLength) bad('no JSON chunk');
  let j;
  try { j = JSON.parse(new TextDecoder('utf-8', {fatal: true}).decode(new Uint8Array(buf, 20, len))); } catch { bad('JSON chunk'); }
  if (!j || typeof j !== 'object' || !String(j.asset?.version || '').startsWith('2.')) bad('asset version');
  const used = new Set([...(j.extensionsUsed || []), ...(j.extensionsRequired || [])]);
  const decoded = x => meshopt && DECODED.has(x);
  if (NEEDS_DECODER.some(x => used.has(x) && !decoded(x))) bad('needs a decoder');
  if ((j.extensionsRequired || []).some(x => !OK_REQUIRED.has(x) && !decoded(x))) bad('required extension');
  for (const k of ['buffers', 'images']) for (const x of j[k] || []) if (!x || typeof x !== 'object' || 'uri' in x) bad(`${k} with a URI`);
  for (const x of j.images || []) if (!('bufferView' in x)) bad('image outside the file');
  return true;
}

const CACHE_BYTES = 48 << 20, cache = new Map();
let cached = 0;
function remember(key, buf) {
  if (buf.byteLength > CACHE_BYTES / 4) return;
  if (cache.has(key)) { cached -= cache.get(key).byteLength; cache.delete(key); }
  cache.set(key, buf); cached += buf.byteLength;
  for (const [k, b] of cache) { if (cached <= CACHE_BYTES) break; cache.delete(k); cached -= b.byteLength; }
}
export function forget() { cache.clear(); cached = 0; }

export async function fetchModel(src, opts = {}) {
  if (src instanceof ArrayBuffer) return src;
  const key = new URL(src.url, location.href).href, hit = cache.get(key);
  if (hit) { cache.delete(key); cache.set(key, hit); opts.onProgress?.(hit.byteLength, hit.byteLength); return hit; }
  const buf = await download(src, opts);
  remember(key, buf);
  return buf;
}
async function download(src, {onProgress, signal} = {}) {
  const url = new URL(src.url, location.href);
  const same = url.origin === location.origin;
  let r;
  try {
    r = await fetch(url.href, {credentials: same ? 'same-origin' : 'omit', referrerPolicy: 'no-referrer', mode: same ? 'same-origin' : 'cors', signal});
  } catch (e) {
    if (e?.name === 'AbortError') throw e;
    throw new ModelError('offline', String(e?.message || e));
  }
  if (!r.ok) {
    let code = '';
    try { code = (await r.json()).error || ''; } catch {  }
    throw new ModelError(code === 'models3d_off' ? 'off' : r.status === 404 || code === 'models3d_unknown' ? 'none'
      : code === 'models3d_bad' ? 'bad' : code === 'models3d_too_large' ? 'large' : 'offline', `HTTP ${r.status}`);
  }
  const total = Number(r.headers.get('Content-Length')) || src.size || 0;
  if (total > MAX_BYTES) throw new ModelError('large');
  if (!r.body || !onProgress) return r.arrayBuffer();
  const reader = r.body.getReader(), parts = [];
  let got = 0;
  for (;;) {
    const {done, value} = await reader.read();
    if (done) break;
    got += value.byteLength;
    if (got > MAX_BYTES) { reader.cancel(); throw new ModelError('large'); }
    parts.push(value);
    onProgress(got, total);
  }
  const out = new Uint8Array(got);
  let at = 0;
  for (const p of parts) { out.set(p, at); at += p.byteLength; }
  return out.buffer;
}

function disposeGeometry(g) {
  if (g.userData?.sgShell) { g.attributes = {}; g.morphAttributes = {}; g.dispose(); return; }
  if (!g.userData?.sgCached) g.dispose();
}
export const disposeTree = root => root?.traverse(o => {
  if (o.geometry) disposeGeometry(o.geometry);
  for (const m of [].concat(o.material || [])) {
    for (const v of Object.values(m)) if (v && v.isTexture && !v.userData?.sgCached) v.dispose();
    m.dispose();
  }
});
export function shareTree(root) {
  root?.traverse(o => {
    if (o.geometry) o.geometry.userData.sgCached = true;
    for (const m of [].concat(o.material || [])) for (const v of Object.values(m)) if (v && v.isTexture) v.userData.sgCached = true;
  });
  return root;
}
export function shareGeometry(root) {
  root?.traverse(o => {
    if (!o.isMesh || !o.geometry || o.geometry.userData?.sgShell || o.geometry.isInstancedBufferGeometry) return;
    const a = o.geometry, g = new THREE.BufferGeometry();
    if (a.index) g.setIndex(new THREE.BufferAttribute(a.index.array.slice(), 1));
    for (const [k, v] of Object.entries(a.attributes)) g.setAttribute(k, v);
    g.morphAttributes = a.morphAttributes; g.morphTargetsRelative = a.morphTargetsRelative;
    for (const x of a.groups) g.addGroup(x.start, x.count, x.materialIndex);
    g.boundingBox = a.boundingBox; g.boundingSphere = a.boundingSphere;
    g.userData = {sgShell: true};
    o.geometry = g;
  });
  return root;
}
const sceneCache = new Map(), SCENE_MAX = 160;
const boxCache = new Map();
function keepScene(key, obj) {
  obj.traverse(o => {
    if (o.geometry) { o.geometry.userData.sgCached = true; }
    for (const m of [].concat(o.material || [])) for (const v of Object.values(m)) if (v && v.isTexture) v.userData.sgCached = true;
  });
  sceneCache.set(key, obj);
  while (sceneCache.size > SCENE_MAX) {
    const [k, old] = sceneCache.entries().next().value;
    sceneCache.delete(k);
    old.traverse(o => { if (o.geometry) { delete o.geometry.userData.sgCached; o.geometry.dispose(); } for (const m of [].concat(o.material || [])) for (const v of Object.values(m)) if (v && v.isTexture) { delete v.userData.sgCached; v.dispose(); } });
  }
}
export function copyScene(obj) {
  const c = obj.clone(true);
  c.traverse(o => { if (o.material) o.material = Array.isArray(o.material) ? o.material.map(m => m.clone()) : o.material.clone(); });
  const map = new Map(), a = [], b = [];
  obj.traverse(o => a.push(o));
  c.traverse(o => b.push(o));
  if (a.length === b.length) a.forEach((o, i) => map.set(o, b[i]));
  for (const o of b) if (o.isSkinnedMesh && o.skeleton) {
    const bones = o.skeleton.bones.map(x => map.get(x) || x);
    if (bones.some((x, i) => x !== o.skeleton.bones[i])) o.bind(new THREE.Skeleton(bones, o.skeleton.boneInverses), o.bindMatrix);
  }
  return c;
}
const meshesOf = root => { const out = []; root?.traverse(o => { if (o.isMesh) out.push(o); }); return out; };
const matName = m => String(m?.name || '');
function ownMaterials(root) {
  for (const o of meshesOf(root)) {
    if (o.userData.sgOwn) continue;
    o.material = Array.isArray(o.material) ? o.material.map(m => m.clone()) : o.material.clone();
    for (const m of [].concat(o.material)) if (m.color) m.userData.sgBase = m.color.clone();
    o.userData.sgOwn = true;
  }
}
function colourOf(rgb) {
  if (rgb == null || rgb === '') return null;
  const c = new THREE.Color();
  if (Array.isArray(rgb)) c.setRGB(rgb[0] / 255, rgb[1] / 255, rgb[2] / 255, THREE.SRGBColorSpace);
  else if (/^#[0-9a-f]{6}$/i.test(String(rgb))) c.set(String(rgb));
  else throw new ModelError('bad', 'colour');
  return c;
}
function tintTree(root, rgb, test = () => true) {
  const c = colourOf(rgb);
  ownMaterials(root);
  for (const o of meshesOf(root)) for (const m of [].concat(o.material)) {
    if (!m.color || !test(matName(m))) continue;
    m.color.copy(c || m.userData.sgBase || new THREE.Color(1, 1, 1));
    m.needsUpdate = true;
  }
}

export function lowEnd() {
  const c = typeof navigator !== 'undefined' ? navigator.connection : null;
  return !!(c && (c.saveData || /(?:^|-)(?:2g|3g)$/.test(String(c.effectiveType || ''))))
    || (typeof matchMedia === 'function' && matchMedia('(max-width: 720px), (pointer: coarse)').matches);
}

function gpuName(gl) {
  try {
    const x = gl.getExtension('WEBGL_debug_renderer_info');
    return String(gl.getParameter(x ? x.UNMASKED_RENDERER_WEBGL : gl.RENDERER) || '');
  } catch { return ''; }
}
export function shrinkTexture(tex, max) {
  const im = tex?.image, w = im?.naturalWidth || im?.width || 0, h = im?.naturalHeight || im?.height || 0;
  if (!w || !h || Math.max(w, h) <= max || typeof document === 'undefined') return false;
  const k = max / Math.max(w, h), c = document.createElement('canvas');
  c.width = Math.max(1, Math.round(w * k)); c.height = Math.max(1, Math.round(h * k));
  try { c.getContext('2d').drawImage(im, 0, 0, c.width, c.height); } catch { return false; }
  tex.image = c;
  tex.needsUpdate = true;
  return true;
}

let backdropsOf = () => null;
let guardOf = () => () => {};
export function setGuard(f) { guardOf = typeof f === 'function' ? f : () => () => {}; }
const SIMPLE_TEX = 512;
const Q3 = () => (typeof window !== 'undefined' && window.SGQuality3D) || null;
export function setBackdrops(get) { backdropsOf = typeof get === 'function' ? get : () => get || null; }
const BD_PREF = 'sg.backdrop';
function bdPref() { try { return localStorage.getItem(BD_PREF) || ''; } catch { return ''; } }
function bdSetPref(v) { try { localStorage.setItem(BD_PREF, v); } catch {  } }
const saveData = () => !!(typeof navigator !== 'undefined' && navigator.connection?.saveData);
export function simpleBackground() { const p = bdPref(); return p === '1' || p === 'auto' || (!p && saveData()); }
const BD_KIND = 'sg.backdrop.kind';
let bdKindDefault = 'room';
export function backdropPicked() { try { const k = localStorage.getItem(BD_KIND); return k === 'hall' || k === 'room'; } catch { return false; } }
export function backdropStyle() { try { if (!backdropPicked()) return bdKindDefault; return localStorage.getItem(BD_KIND) === 'hall' ? 'hall' : 'room'; } catch { return bdKindDefault; } }
export function setBackdropDefault(v) { const was = backdropStyle(); bdKindDefault = v === 'hall' ? 'hall' : 'room'; return backdropStyle() !== was; }
export function setBackdropStyle(v) { try { localStorage.setItem(BD_KIND, v === 'hall' ? 'hall' : 'room'); } catch {  } }
const BD_LOOK = {
  wardrobe: {bg: 0x0c0806, env: 0.38, key: [0xffe6cc, 2.3], fill: [0xffd9b0, 0.5], rim: [0xffcf9a, 1.9], lamps: 3, lamp: 2.2, tone: 0.78},
  garage: {bg: 0x0a0b0d, env: 0.62, key: [0xffffff, 1.25], fill: [0xe4ecff, 0.35], rim: [0xd2deff, 0.8], lamps: 2, lamp: 6, tone: 0.82},
};
const HALL_LOOK = {bg: 0x08090a, env: 1.7, key: [0xfff8ee, 1.5], fill: [0xffffff, 0.55], rim: [0xf2f5ff, 0.8], lamps: 0, lamp: 0, tone: 1};
const BODY_FLOOR = -1.03;

function maskBits(mask) {
  const out = new Uint8Array(256);
  if (typeof mask !== 'string' || !/^[0-9a-f]{1,64}$/i.test(mask)) return out;
  for (let n = 1; n < 256; n++) {
    const bit = n - 1, i = bit >> 2;
    if (i < mask.length && (parseInt(mask[mask.length - 1 - i], 16) >> (bit & 3)) & 1) out[n] = 1;
  }
  return out;
}
const sameRest = (a, b) => a.position.distanceTo(b.position) < 1e-3 && a.scale.distanceTo(b.scale) < 1e-3
  && Math.abs(a.quaternion.dot(b.quaternion)) > 0.99999;
const HIGHLIGHT = new THREE.Color(0.22, 0.42, 1);

export class Viewer {
  constructor(host, {onChange, view = [0.55, 0.28, 1], quality, spin = false, lights = 'studio', floor = true, backdrop, hair = null, onDemand = false, onTick = null, backdropButton = true, backdropAuto = true} = {}) {
    this.host = host;
    this.hairMaker = typeof hair === 'function' ? hair : null;
    this.onDemand = !!onDemand;
    this.onTick = typeof onTick === 'function' ? onTick : null;
    this.bdOwnButton = backdropButton !== false;
    this.bdAuto = backdropAuto !== false;
    this.bdWanted = false;
    this.drawRaf = 0;
    this.frameInfo = {ms: 0, calls: 0, triangles: 0, at: 0, frames: 0};
    this.view = new THREE.Vector3(...view).normalize();
    this.onChange = onChange || (() => {});
    this.quality = quality === 'simple' || quality === 'web' ? quality : quality !== 'hd' && lowEnd() ? 'web' : 'hd';
    let renderer;
    try {
      renderer = new THREE.WebGLRenderer({antialias: this.quality !== 'simple', alpha: true, powerPreference: this.quality === 'hd' ? 'default' : 'low-power'});
    } catch (e) { throw new ModelError('webgl', String(e?.message || e)); }
    if (!renderer.getContext()) throw new ModelError('webgl');
    this.gpu = gpuName(renderer.getContext());
    this.software = !!Q3()?.softwareGpu(this.gpu);
    if (this.software && this.quality === 'web' && !Q3()?.picked()) this.quality = 'simple';
    this.lost = false;
    renderer.debug.checkShaderErrors = false;   // the check waits for each shader in turn
    this.onLost = e => {
      e.preventDefault();
      if (this.disposing || this.lost) return;
      this.lost = true;
      cancelAnimationFrame(this.raf); this.raf = 0;
      if (this.bd) { this.bd.job++; cancelAnimationFrame(this.bd.timer); }
      try { host.dispatchEvent(new CustomEvent('sg-3d-lost', {bubbles: true, detail: {quality: this.quality}})); } catch {  }
    };
    renderer.domElement.addEventListener('webglcontextlost', this.onLost);
    renderer.setPixelRatio(this.mmRatio());
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.0;
    renderer.shadowMap.enabled = floor;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    renderer.domElement.setAttribute('aria-hidden', 'true');
    renderer.domElement.tabIndex = -1;
    host.append(renderer.domElement);
    this.renderer = renderer;
    this.anisotropy = this.quality === 'simple' ? 1 : Math.min(renderer.capabilities.getMaxAnisotropy?.() || 1, this.quality === 'hd' ? 8 : 4);
    this.scene = new THREE.Scene();
    const pmrem = new THREE.PMREMGenerator(renderer);
    const room = new RoomEnvironment();
    this.envMap = pmrem.fromScene(room, 0.04).texture;
    room.traverse(o => { o.geometry?.dispose(); o.material?.dispose?.(); });
    pmrem.dispose();
    this.scene.environment = this.envMap;
    this.camera = new THREE.PerspectiveCamera(30, 1, 0.01, 1000);
    this.lights = new THREE.Group();
    this.key = new THREE.DirectionalLight(0xfff4e8, 2.2);
    this.key.position.set(2.2, 4.2, 3.2);
    this.key.castShadow = floor;
    const sm = {hd: 2048, web: 1024, simple: 512}[this.quality];
    this.key.shadow.mapSize.set(sm, sm);
    this.key.shadow.bias = -0.0004;
    this.key.shadow.normalBias = 0.02;
    this.key.shadow.radius = 4;
    this.fill = new THREE.DirectionalLight(0xdfe8ff, 0.7); this.fill.position.set(-3.5, 1.6, 2);
    this.rim = new THREE.DirectionalLight(0xc8d6ff, 1.4); this.rim.position.set(-1.5, 3, -4);
    this.lights.add(this.key, this.key.target, this.fill, this.rim);
    this.scene.add(this.lights);
    this.ground = null;
    if (floor) {
      this.ground = new THREE.Mesh(new THREE.CircleGeometry(1, 64), new THREE.ShadowMaterial({opacity: 0.32}));
      this.ground.rotation.x = -Math.PI / 2;
      this.ground.receiveShadow = true;
      this.ground.visible = false;
      this.scene.add(this.ground);
    }
    this.setLights(lights, false);
    this.root = new THREE.Group();
    this.scene.add(this.root);
    this.controls = new OrbitControls(this.camera, renderer.domElement);
    this.controls.enableDamping = false;
    this.controls.enablePan = false;
    this.controls.autoRotateSpeed = 1.6;
    this.controls.addEventListener('change', () => this.render());
    const manager = new THREE.LoadingManager();
    manager.setURLModifier(u => (/^(blob|data):/.test(u) ? u : 'data:,'));
    this.loader = new GLTFLoader(manager);
    this.loader.setMeshoptDecoder(MeshoptDecoder);
    this.loader.register(parser => { parser.textureLoader = new THREE.TextureLoader(parser.options.manager); return {name: 'sg_img'}; });
    this.slots = new Map();
    this.base = null;
    this.vehicle = null;
    this.parts = new Map();
    this.lit = null;
    this.home = null;
    this.raf = 0;
    this.ro = new ResizeObserver(() => this.resize());
    this.ro.observe(host);
    this.resize();
    if (spin) this.setSpin(true);
    this.bdInit(backdrop === undefined ? (floor ? 'wardrobe' : null) : backdrop);
  }

  async parse(buf, {meshopt = false} = {}) {
    checkGlb(buf, {meshopt});
    const gltf = await new Promise((res, rej) => this.loader.parse(buf, '', res, e => rej(new ModelError('bad', String(e?.message || e)))));
    return this.prepare(gltf.scene);
  }
  async open(src, opts) { return this.parse(await fetchModel(src, opts), {meshopt: !!src?.meshopt}); }
  async openKept(src, opts = {}) {
    if (src instanceof ArrayBuffer || !src?.url) return this.open(src, opts);
    const key = new URL(src.url, location.href).href + (src.meshopt ? '#m' : '');
    let t = sceneCache.get(key);
    if (t) { sceneCache.delete(key); sceneCache.set(key, t); opts.onProgress?.(src.size || 1, src.size || 1); }
    else {
      let p = this.sgPending?.get(key);
      if (!p) { (this.sgPending ||= new Map()).set(key, p = this.open(src, opts).finally(() => this.sgPending.delete(key))); }
      t = await p;
      if (!sceneCache.has(key)) keepScene(key, t);
      t = sceneCache.get(key) || t;
    }
    return copyScene(t);
  }
  prepare(obj) {
    const lines = [];
    obj.traverse(o => { if ((o.isLineSegments || o.isLine) && !o.isLineSegments2) lines.push(o); });
    for (const o of lines) {
      if (this.hairMaker) {
        const made = this.hairMaker(o);
        if (made === false) continue;
        if (made) { made.name ||= o.name; o.parent.add(made); o.parent.remove(o); continue; }
      }
      const g = o.geometry, pos = g.getAttribute('position'), col = g.getAttribute('color');
      if (!pos) continue;
      const idx = g.index ? g.index.array : null, n = idx ? idx.length : pos.count;
      const seg = o.isLineSegments ? n - (n % 2) : Math.max(0, (n - 1) * 2);
      const at = k => (idx ? idx[k] : k), order = i => (o.isLineSegments ? at(i) : at((i >> 1) + (i & 1)));
      const P = new Float32Array(seg * 3), C = new Float32Array(seg * 3);
      for (let i = 0; i < seg; i++) {
        const v = order(i);
        P[i * 3] = pos.getX(v); P[i * 3 + 1] = pos.getY(v); P[i * 3 + 2] = pos.getZ(v);
        if (col) { C[i * 3] = col.getX(v); C[i * 3 + 1] = col.getY(v); C[i * 3 + 2] = col.getZ(v); }
      }
      let len = 0;
      for (let i = 0; i + 1 < seg; i += 2) len += Math.hypot(P[i * 3 + 3] - P[i * 3], P[i * 3 + 4] - P[i * 3 + 1], P[i * 3 + 5] - P[i * 3 + 2]);
      len /= Math.max(1, seg / 2);
      const lg = new LineSegmentsGeometry();
      lg.setPositions(P);
      if (col) lg.setColors(C);
      const mat = new LineMaterial({color: col ? 0xffffff : 0x2a1a10, vertexColors: !!col, worldUnits: true,
        linewidth: /lash/i.test(o.name) ? 0.00025 : /brow/i.test(o.name) ? 0.0004
          : Math.max(0.00025, Math.min(this.quality === 'hd' ? 0.0011 : 0.0016, len * 0.12)), alphaToCoverage: false});
      mat.resolution.set(Math.max(1, this.host.clientWidth), Math.max(1, this.host.clientHeight));
      const ribbon = new LineSegments2(lg, mat);
      ribbon.name = o.name;
      ribbon.position.copy(o.position); ribbon.quaternion.copy(o.quaternion); ribbon.scale.copy(o.scale);
      o.parent.add(ribbon);
      o.parent.remove(o);
      g.dispose(); [].concat(o.material || []).forEach(m => m.dispose());
    }
    const small = new Set();
    obj.traverse(o => {
      if (o.isMesh) {
        o.castShadow = true;
        o.receiveShadow = true;
        for (const m of [].concat(o.material || [])) {
          if (this.quality === 'simple') for (const v of Object.values(m)) if (v?.isTexture && !small.has(v)) { small.add(v); shrinkTexture(v, SIMPLE_TEX); }
          for (const k of ['map', 'normalMap', 'roughnessMap', 'metalnessMap', 'aoMap', 'specularIntensityMap', 'specularColorMap']) if (m[k]) m[k].anisotropy = this.anisotropy;
          if ('envMapIntensity' in m) m.envMapIntensity = 1;
        }
      }
    });
    return obj;
  }

  clear() {
    for (const c of [...this.root.children]) { this.root.remove(c); disposeTree(c); }
    this.slots.clear(); this.parts.clear(); this.pieces?.clear();
    this.base = null; this.vehicle = null; this.lit = null; this.mmHov = null;
  }

  async show(src, opts) {
    const obj = await this.open(src, opts);
    this.clear();
    this.root.add(obj);
    this.frame();
    return obj;
  }

  async loadBase(src, {meshLayers = {}, ...opts} = {}) {
    return this.useBase(await this.open(src, opts), {meshLayers});
  }
  useBase(obj, {meshLayers = {}} = {}) {
    this.clear();
    const bones = new Map(), rest = new Map();
    obj.traverse(o => {
      if (!o.isBone || bones.has(o.name)) return;
      bones.set(o.name, o);
      rest.set(o.name, [o.position.clone(), o.quaternion.clone(), o.scale.clone()]);
    });
    for (const o of meshesOf(obj)) {
      const k = Object.keys(meshLayers).find(g => o.name.startsWith(g));
      if (k) o.userData.sgLayer = meshLayers[k];
    }
    this.root.add(obj);
    this.base = {root: obj, bones, rest, pose: null, stance: null};
    this.frame();
    return obj;
  }
  hideBase(test) {
    if (!this.base) return 0;
    let n = 0;
    for (const o of meshesOf(this.base.root)) {
      const hide = [].concat(o.material).some(m => test(matName(m)));
      o.userData.sgHidden = hide;
      o.visible = !hide;
      n += hide ? 1 : 0;
    }
    this.render();
    return n;
  }
  bindToBase(obj) {
    if (!this.base) return false;
    const skinned = meshesOf(obj).filter(o => o.isSkinnedMesh);
    if (!skinned.length) return false;
    const B = this.base.bones, root = B.get('SKEL_ROOT') || this.base.root, mine = new Map(), grafted = [];
    const pick = b => {
      if (mine.has(b)) return mine.get(b);
      const shared = B.get(b.name);
      if (b.name === 'SKEL_ROOT' && shared) { mine.set(b, shared); return shared; }
      const up = b.parent && !b.parent.isScene && b.parent !== obj && b.parent.parent ? b.parent : null;
      const par = up ? pick(up) : null;
      if (shared && (!par || (sameRest(shared, b) && par === shared.parent))) { mine.set(b, shared); return shared; }
      const nb = new THREE.Bone();
      nb.name = b.name;
      nb.position.copy(b.position); nb.quaternion.copy(b.quaternion); nb.scale.copy(b.scale);
      nb.userData.sgRest = [nb.position.clone(), nb.quaternion.clone(), nb.scale.clone()];
      (par || root).add(nb);
      grafted.push(nb);
      mine.set(b, nb);
      return nb;
    };
    for (const o of skinned) {
      const bones = o.skeleton.bones.map(pick);
      o.bind(new THREE.Skeleton(bones, o.skeleton.boneInverses.map(m => m.clone())), o.bindMatrix);
    }
    obj.userData.sgGrafted = grafted;
    if (this.base.pose || this.base.stance) this.poseGrafted(grafted, this.base.pose?.bones || {});
    return true;
  }
  poseGrafted(list, pose) {
    const rest = this.base.rest, q = new THREE.Quaternion(), st = this.base.stance?.bones || {};
    for (const b of list) {
      const [p0, q0, s0] = b.userData.sgRest || [];
      if (!p0) continue;
      b.position.copy(p0); b.quaternion.copy(q0); b.scale.copy(s0);
      const x = pose[b.name], r = rest.get(b.name);
      if (x && r) {
        if (Array.isArray(x.t) && x.t.length === 3) b.position.add(new THREE.Vector3().fromArray(x.t).sub(r[0]));
        if (Array.isArray(x.r) && x.r.length === 4) b.quaternion.premultiply(q.fromArray(x.r).normalize().multiply(r[1].clone().invert()));
        if (Array.isArray(x.s) && x.s.length === 3) b.scale.multiply(new THREE.Vector3().fromArray(x.s).divide(r[2]));
      }
      const y = st[b.name];
      if (y && Array.isArray(y.r) && y.r.length === 4) b.quaternion.multiply(q.fromArray(y.r).normalize());
    }
  }
  async setSlot(slot, src, {tint = null, layer = '', hides = [], defer = false, ...opts} = {}) {
    const obj = await this.open(src, opts);
    if (opts.signal?.aborted) { disposeTree(obj); throw new DOMException('aborted', 'AbortError'); }
    return this.putSlot(slot, obj, {tint, layer, hides, defer});
  }
  putSlot(slot, obj, {tint = null, layer = '', hides = [], defer = false} = {}) {
    this.removeSlot(slot, false);
    const bound = this.bindToBase(obj);
    (bound ? this.base.root : this.root).add(obj);
    for (const o of meshesOf(obj)) o.userData.sgLayer = typeof layer === 'string' ? layer : '';
    this.slots.set(slot, {root: obj, tint: null, bound, layer, hides: Array.isArray(hides) ? hides : []});
    if (tint != null) this.setTint(slot, tint, false);
    if (this.lit === slot) this.highlight(slot, false);
    if (defer) return obj;
    if (this.base) this.cull();
    if (!this.base && this.slots.size === 1) this.frame(); else this.render();
    return obj;
  }
  removeSlot(slot, draw = true) {
    const s = this.slots.get(slot);
    if (!s) return false;
    s.root.parent?.remove(s.root);
    for (const b of s.root.userData.sgGrafted || []) b.parent?.remove(b);
    disposeTree(s.root);
    this.slots.delete(slot);
    if (draw) { if (this.base) this.cull(); this.render(); }
    return true;
  }
  renameSlot(from, to) {
    const s = this.slots.get(from);
    if (!s || from === to) return false;
    this.removeSlot(to, false);
    this.slots.delete(from);
    this.slots.set(to, s);
    if (this.lit === from) this.lit = to;
    return true;
  }
  replaceBase(obj, {meshLayers = {}} = {}) {
    if (!this.base) return null;
    const old = meshesOf(this.base.root).filter(o => !this.isSlotMesh(o));
    const fresh = meshesOf(obj);
    for (const o of fresh) {
      const k = Object.keys(meshLayers).find(g => o.name.startsWith(g));
      o.userData.sgLayer = k ? meshLayers[k] : '';
      const was = old.find(x => x.name === o.name);
      if (was) o.userData.sgHidden = was.userData.sgHidden;
    }
    const wrap = new THREE.Group();
    for (const o of fresh) wrap.add(o);
    this.bindToBase(wrap);
    for (const o of fresh) this.base.root.add(o);
    obj.traverse(o => { if (o.isMesh && !fresh.includes(o)) disposeTree(o); });
    return {fresh, old};
  }
  isSlotMesh(o) {
    for (let p = o; p && p !== this.base?.root; p = p.parent) for (const s of this.slots.values()) if (s.root === p) return true;
    return false;
  }
  dropMeshes(list = []) {
    for (const o of list) { o.parent?.remove(o); disposeTree(o); }
    if (this.base) this.cull(false);
    this.render();
  }
  setTier(q) {
    if (!this.renderer || (q !== 'web' && q !== 'hd') || this.quality === 'simple' || this.quality === q) return false;
    this.quality = q;
    this.renderer.setPixelRatio(this.mmRatio());
    this.anisotropy = Math.min(this.renderer.capabilities.getMaxAnisotropy?.() || 1, q === 'hd' ? 8 : 4);
    const sm = q === 'hd' ? 2048 : 1024;
    this.key.shadow.mapSize.set(sm, sm);
    this.key.shadow.map?.dispose(); this.key.shadow.map = null;
    this.resize();
    return true;
  }
  cull(draw = true) {
    const owners = [{root: this.base?.root, base: true}, ...[...this.slots.entries()].filter(([, s]) => !s.hidden).map(([k, s]) => ({...s, key: k}))];
    for (const own of owners) {
      if (!own.root) continue;
      for (const o of meshesOf(own.root)) {
        const g = o.geometry, layer = o.userData.sgLayer;
        if (!g.index) continue;
        const U = g.userData;
        if (!U.sgAll) U.sgAll = g.index.array.slice();
        const all = U.sgAll, keep = g.index.array, reg = g.getAttribute('color_1');
        const masks = layer && reg ? owners.filter(x => x !== own).flatMap(x => (x.hides || []).filter(h => Array.isArray(h) && h[0] === layer).map(h => h[1])) : [];
        const cov = o.userData.sgCover instanceof Uint8Array && o.userData.sgCover.length === (g.getAttribute('position')?.count ?? -1) ? o.userData.sgCover : null;
        o.visible = o.userData.sgHidden !== true;
        if (!masks.length && !cov) {
          if (U.sgCount != null) { keep.set(all); g.index.needsUpdate = true; g.setDrawRange(0, Infinity); U.sgCount = null; }
          continue;
        }
        const hide = new Uint8Array(256);
        for (const m of masks) { const b = maskBits(m); for (let n = 1; n < 256; n++) hide[n] |= b[n]; }
        const r = reg ? i => Math.round(reg.getX(i) * 255) : () => 0;
        let k = 0, byMask = 0;
        for (let t = 0; t < all.length; t += 3) {
          const a = all[t], b = all[t + 1], c = all[t + 2];
          if (masks.length && hide[r(a)] && hide[r(b)] && hide[r(c)]) { byMask++; continue; }
          if (cov && cov[a] && cov[b] && cov[c]) continue;
          keep[k++] = a; keep[k++] = b; keep[k++] = c;
        }
        g.index.needsUpdate = true;
        g.setDrawRange(0, k);
        U.sgCount = k;
        if (!own.base && (all.length / 3 - byMask) * 3 < all.length * 0.5) o.visible = false;
      }
    }
    if (draw) this.render();
  }
  setTint(slot, rgb, draw = true) {
    const s = this.slots.get(slot);
    if (!s) return false;
    tintTree(s.root, rgb);
    s.tint = rgb ?? null;
    if (draw) this.render();
    return true;
  }
  setPose(pose, draw = true) {
    if (!this.base) return false;
    this.base.pose = pose || null;
    this.posed();
    if (draw) this.render();
    return true;
  }
  setStance(stance, draw = true) {
    if (!this.base) return false;
    this.base.stance = stance && typeof stance.bones === 'object' ? stance : null;
    this.posed();
    if (draw) this.render();
    return true;
  }
  posed() {
    const {bones, rest, pose, stance} = this.base, list = pose && typeof pose.bones === 'object' ? pose.bones : {};
    for (const [name, b] of bones) { const r = rest.get(name); b.position.copy(r[0]); b.quaternion.copy(r[1]); b.scale.copy(r[2]); }
    const num = v => Array.isArray(v) && v.every(Number.isFinite);
    for (const [name, x] of Object.entries(list)) {
      const b = bones.get(name);
      if (!b || !x) continue;
      if (num(x.t) && x.t.length === 3) b.position.fromArray(x.t);
      if (num(x.r) && x.r.length === 4) b.quaternion.fromArray(x.r).normalize();
      if (num(x.s) && x.s.length === 3) b.scale.fromArray(x.s);
    }
    const q = new THREE.Quaternion();
    for (const [name, x] of Object.entries(stance?.bones || {})) {
      const b = bones.get(name);
      if (!b || !x) continue;
      if (num(x.r) && x.r.length === 4) b.quaternion.multiply(q.fromArray(x.r).normalize());
      if (num(x.t) && x.t.length === 3) b.position.add(new THREE.Vector3().fromArray(x.t));
    }
    for (const sl of this.slots.values()) this.poseGrafted(sl.root.userData.sgGrafted || [], list);
  }
  setHidden(slot, hidden, draw = true) {
    const s = this.slots.get(slot);
    if (!s || !!s.hidden === !!hidden) return false;
    s.hidden = !!hidden;
    s.root.visible = !hidden;
    if (this.base) this.cull(false);
    if (draw) this.render();
    return true;
  }
  preset(name) {
    if (name === 'reset' || !this.base || !this.home) { this.reset(); return; }
    this.base.root.updateMatrixWorld(true);
    const at = n => { const b = this.base.bones.get(n); return b ? b.getWorldPosition(new THREE.Vector3()) : null; };
    const far = this.home.position.distanceTo(this.home.target), c = this.home.target.clone();
    const dirs = {front: [0, 0.08, 1], back: [0, 0.08, -1], left: [1, 0.08, 0], right: [-1, 0.08, 0]};
    let target = c, dir = dirs[name], dist = far;
    const close = {face: [['SKEL_Head'], 0.22, [0.15, 0.05, 1]], torso: [['SKEL_Spine3', 'SKEL_Spine2'], 0.5, [0.2, 0.05, 1]],
      legs: [['SKEL_L_Calf', 'SKEL_R_Calf'], 0.62, [0.2, 0.05, 1]], feet: [['SKEL_L_Foot', 'SKEL_R_Foot'], 0.34, [0.3, 0.35, 1]],
      hands: [['SKEL_R_Hand'], 0.3, [-0.55, 0.15, 1]]}[name];
    if (close) {
      const ps = close[0].map(at).filter(Boolean);
      if (!ps.length) return;
      target = ps.reduce((a, p) => a.add(p), new THREE.Vector3()).divideScalar(ps.length);
      if (name === 'legs' || name === 'feet') { const l = at('SKEL_L_Foot'), r = at('SKEL_R_Foot'); if (l && r) target.x = (l.x + r.x) / 2; }
      dist = far * close[1];
      dir = close[2];
    }
    if (!dir) return;
    this.controls.target.copy(target);
    this.camera.position.copy(target).addScaledVector(new THREE.Vector3(...dir).normalize(), Math.max(dist, this.controls.minDistance));
    this.controls.update();
  }
  highlight(slot, draw = true) {
    for (const [k, s] of this.slots) {
      const on = k === slot;
      ownMaterials(s.root);
      for (const o of meshesOf(s.root)) for (const m of [].concat(o.material)) {
        if (!m.emissive) continue;
        if (!m.userData.sgEmissive) m.userData.sgEmissive = [m.emissive.clone(), m.emissiveIntensity];
        if (on) { m.emissive.copy(HIGHLIGHT); m.emissiveIntensity = 0.7; }
        else { m.emissive.copy(m.userData.sgEmissive[0]); m.emissiveIntensity = m.userData.sgEmissive[1]; }
      }
    }
    this.lit = this.slots.has(slot) ? slot : null;
    if (draw) this.render();
    return this.lit != null;
  }

  async loadVehicle(src, {paint = [], ...opts} = {}) {
    const obj = await this.open(src, opts);
    const keep = this.vehicle?.colour ?? null;
    this.clear();
    this.root.add(obj);
    this.vehicle = {root: obj, paint: paint.filter(p => typeof p === 'string' && p), colour: null};
    if (keep != null) this.setPaint(keep, false);
    this.frame();
    return obj;
  }
  async setConfig(src, opts) {
    if (!this.vehicle) throw new ModelError('none');
    const {paint, colour} = this.vehicle, parts = [...this.parts.keys()];
    const obj = await this.open(src, opts);
    this.root.remove(this.vehicle.root); disposeTree(this.vehicle.root);
    for (const k of parts) this.setPart(k, null);
    this.root.add(obj);
    this.vehicle = {root: obj, paint, colour: null};
    if (colour != null) this.setPaint(colour, false);
    this.render();
    return obj;
  }
  async setPart(name, src, opts) {
    const old = this.parts.get(name);
    if (old) { old.parent?.remove(old); disposeTree(old); this.parts.delete(name); }
    if (src == null) { this.render(); return null; }
    const obj = await this.open(src, opts);
    (this.vehicle?.root || this.root).add(obj);
    this.parts.set(name, obj);
    if (this.vehicle?.colour != null) tintTree(obj, this.vehicle.colour, n => this.vehicle.paint.some(p => n.includes(p)));
    this.render();
    return obj;
  }
  setPaint(rgb, draw = true) {
    if (!this.vehicle || !this.vehicle.paint.length) return false;
    const test = n => this.vehicle.paint.some(p => n.includes(p));
    tintTree(this.vehicle.root, rgb, test);
    for (const p of this.parts.values()) tintTree(p, rgb, test);
    this.vehicle.colour = rgb ?? null;
    if (draw) this.render();
    return true;
  }

  async setPieces(files = [], {signal, onProgress} = {}) {
    const P = this.pieces ||= new Map();
    const want = new Set(files.map(f => f.key));
    const add = files.filter(f => P.get(f.key)?.userData.sgUrl !== f.src.url);
    const got = add.map(() => 0), total = add.reduce((a, f) => a + (f.src.size || 0), 0);
    const res = await Promise.allSettled(add.map((f, i) => this.openKept(f.src, {signal, onProgress: g => { got[i] = g; onProgress?.(got.reduce((a, b) => a + b, 0), total); }})));
    const bad = res.find(r => r.status === 'rejected');
    if (bad || signal?.aborted) {
      for (const r of res) if (r.status === 'fulfilled') disposeTree(r.value);
      throw signal?.aborted ? new DOMException('aborted', 'AbortError') : bad.reason;
    }
    const first = !P.size;
    for (const [k, o] of [...P]) if (!want.has(k) || add.some(f => f.key === k)) { o.parent?.remove(o); disposeTree(o); P.delete(k); }
    add.forEach((f, i) => { const o = res[i].value; o.userData.sgUrl = f.src.url; o.userData.sgPiece = f.key; this.root.add(o); P.set(f.key, o); });
    if (first) this.frame(); else this.render();
    return P.size;
  }


  setLights(mode, draw = true) {
    this.lightMode = mode === 'room' ? 'room' : 'studio';
    const studio = this.lightMode === 'studio';
    this.fill.visible = this.rim.visible = studio;
    this.key.intensity = studio ? 2.2 : 0.9;
    this.scene.environmentIntensity = studio ? 0.7 : 1.15;
    if (this.bd?.on) this.bdLook(true, true);
    if (draw) this.render();
  }
  setSpin(on) {
    this.controls.autoRotate = !!on;
    cancelAnimationFrame(this.raf);
    this.raf = 0;
    if (!on) return;
    let last = performance.now();
    const tick = now => {
      if (!this.renderer || !this.controls.autoRotate) return;
      this.controls.update((now - last) / 1000);
      last = now;
      this.raf = requestAnimationFrame(tick);
    };
    this.raf = requestAnimationFrame(tick);
  }
  frame() {
    this.root.updateMatrixWorld(true);
    const box = new THREE.Box3(), one = new THREE.Box3(), from = this.base?.root || this.root;
    from.traverseVisible(o => { if (o.isMesh && o.geometry && !o.userData.sgRef) { one.makeEmpty(); one.expandByObject(o, true); box.union(one); } });
    if (box.isEmpty()) box.setFromObject(from, true);
    if (box.isEmpty()) { this.render(); return; }
    const size = box.getSize(new THREE.Vector3()), centre = box.getCenter(new THREE.Vector3());
    const r = Math.max(size.length() / 2, 0.05);
    const fov = THREE.MathUtils.degToRad(this.camera.fov);
    const tall = size.y > Math.max(size.x, size.z) * 1.2;
    const t = Math.tan(fov / 2);
    const dist = tall ? Math.max(size.y * 0.54 / t, size.x * 0.54 / (t * this.camera.aspect)) + size.z / 2
      : r / Math.sin(Math.min(fov, fov * this.camera.aspect) / 2) * 1.05;
    this.controls.target.copy(centre);
    this.camera.near = Math.max(dist / 200, 0.005);
    this.camera.far = dist * 20;
    this.camera.updateProjectionMatrix();
    this.camera.position.copy(centre).addScaledVector(this.view, dist);
    this.controls.minDistance = dist * 0.12;
    this.controls.maxDistance = dist * 4;
    this.controls.update();
    this.home = {target: centre.clone(), position: this.camera.position.clone()};
    if (this.ground) {
      this.ground.position.set(centre.x, box.min.y - 0.002, centre.z);
      this.ground.scale.setScalar(Math.max(size.x, size.z) * 1.6 + 0.4);
      this.ground.visible = true;
      const k = this.key, sc = k.shadow.camera, ext = Math.max(size.x, size.y, size.z) * 0.75;
      k.target.position.copy(centre);
      k.position.copy(centre).add(new THREE.Vector3(2.2, 4.2, 3.2).normalize().multiplyScalar(ext * 4));
      sc.left = sc.bottom = -ext; sc.right = sc.top = ext;
      sc.near = ext * 0.5; sc.far = ext * 8;
      sc.updateProjectionMatrix();
    }
    this.bdSchedule();
    this.render();
  }
  reset() {
    if (!this.home) return;
    this.controls.target.copy(this.home.target);
    this.camera.position.copy(this.home.position);
    this.controls.update();
  }
  rotate(dx, dy = 0) {
    const off = this.camera.position.clone().sub(this.controls.target);
    const s = new THREE.Spherical().setFromVector3(off);
    s.theta -= dx;
    s.phi = THREE.MathUtils.clamp(s.phi - dy, 0.05, Math.PI - 0.05);
    off.setFromSpherical(s);
    this.camera.position.copy(this.controls.target).add(off);
    this.controls.update();
  }
  zoom(f) {
    const off = this.camera.position.clone().sub(this.controls.target);
    const d = THREE.MathUtils.clamp(off.length() * f, this.controls.minDistance, this.controls.maxDistance);
    this.camera.position.copy(this.controls.target).add(off.setLength(d));
    this.controls.update();
  }
  mmRatio() { return this.quality === 'simple' ? 1 : Math.min(window.devicePixelRatio || 1, this.quality === 'hd' && !lowEnd() ? 2 : 1.5); }
  resize() {
    if (!this.renderer) return;
    const w = Math.max(1, this.host.clientWidth), h = Math.max(1, this.host.clientHeight);
    this.renderer.setPixelRatio(this.mmRatio());
    this.renderer.setSize(w, h, false);
    this.root.traverse(o => { if (o.isLineSegments2) o.material.resolution.set(w, h); });
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    this.bd?.btn?.classList.toggle('is-compact', w < 760);
    this.render();
  }
  bdInit(kind) {
    this.bd = {kind: BD_LOOK[kind] ? kind : null, root: null, chunks: [], lamps: [], on: false, state: 'idle', job: 0, btn: null,
      saved: null, colours: [this.key.color.clone(), this.fill.color.clone(), this.rim.color.clone()], timer: 0};
  }
  get bdL() { return BD_LOOK[this.bd?.kind] || BD_LOOK.garage; }
  get bdSrc() {
    if (!this.bd?.kind) return null;
    let all = null;
    try { all = backdropsOf(); } catch { all = null; }
    const s = all?.[this.bd.kind];
    return s && typeof s.url === 'string' ? s : null;
  }
  bdButton() {
    if (!this.bdOwnButton || !this.bd?.kind || !this.host || !this.bdSrc) return;
    let b = this.bd.btn;
    if (!b) {
      b = this.bd.btn = document.createElement('button');
      b.type = 'button';
      b.className = 'bd3-toggle';
      b.title = 'Show a plain background instead of the game’s room';
      const box = document.createElement('span'); box.className = 'bd3-box'; box.setAttribute('aria-hidden', 'true');
      const NS = 'http://www.w3.org/2000/svg', svg = document.createElementNS(NS, 'svg'), path = document.createElementNS(NS, 'path');
      svg.setAttribute('viewBox', '0 0 24 24'); svg.setAttribute('class', 'bd3-icon'); svg.setAttribute('aria-hidden', 'true');
      path.setAttribute('d', 'M4 5h16v14H4zM4 16l5-5 4 4 2-2 5 5');
      svg.append(path);
      const txt = document.createElement('span'); txt.className = 'bd3-label'; txt.textContent = 'Simple background';
      b.append(box, svg, txt);
      b.addEventListener('click', () => this.setSimple(!simpleBackground(), true));
      this.host.append(b);
    }
    b.setAttribute('aria-pressed', String(simpleBackground()));
    b.classList.toggle('is-compact', this.host.clientWidth < 760);
    b.classList.toggle('is-loading', this.bd.state === 'loading');
    b.hidden = this.bd.state === 'failed' || this.quality === 'simple';
  }
  setSimple(simple, byUser = false) {
    if (!this.bd?.kind) return;
    this.bdWanted = !simple;
    if (byUser) bdSetPref(simple ? '1' : '0');
    if (simple) this.bdShow(false);
    else if (this.bd.root) this.bdShow(true);
    else if (this.bd.state !== 'loading') { this.bd.state = 'idle'; this.bdSync(); }
    this.bdButton();
    this.render();
  }
  bdSchedule() {
    if (!this.bd?.kind || this.bd.queued) return;
    this.bd.queued = true;
    queueMicrotask(() => { this.bd.queued = false; this.bdSync(); });
  }
  bdSync() {
    if (!this.bd?.kind || !this.renderer) return;
    this.bdButton();
    if (this.quality === 'simple' || this.lost || simpleBackground() || !this.bdSrc || (!this.bdAuto && !this.bdWanted)) { if (this.bd.on) { this.bdShow(false); this.render(); } return; }
    if (this.bd.root) {
      this.bdPlace();
      if (this.bd.on) { this.bd.saved.far = this.controls.maxDistance; this.bdLook(true); } else this.bdShow(true);
      this.render();
      return;
    }
    if (this.bd.state !== 'idle') return;
    this.bd.state = 'loading';
    const job = ++this.bd.job;
    const later = typeof requestIdleCallback === 'function' ? f => requestIdleCallback(f, {timeout: 1500}) : f => setTimeout(f, 300);
    later(() => this.bdLoad(job));
  }
  async bdLoad(job) {
    const src = this.bdSrc;
    let done = () => {};
    try {
      if (!src) throw new ModelError('none');
      if (job !== this.bd.job || !this.renderer) return;
      try { done = (await guardOf('backdrop', this.quality)) || done; } catch {  }
      if (job !== this.bd.job || !this.renderer) return;
      const obj = await this.parse(await fetchModel(src), {meshopt: true});
      if (job !== this.bd.job || !this.renderer) { disposeTree(obj); return; }
      this.bdAdopt(obj);
      this.bd.state = 'ready';
      if (simpleBackground()) { this.bdButton(); return; }
      this.bdPlace();
      this.bdShow(true);
      this.render();
      this.bdButton();
      this.bdCheckSpeed();
      if (typeof requestAnimationFrame === 'function') requestAnimationFrame(() => requestAnimationFrame(() => done()));
      else done();
    } catch {
      done();
      if (job === this.bd.job) { this.bd.state = 'failed'; this.bdButton(); }
    } finally {
      if (job !== this.bd.job || !this.renderer) done();
    }
  }
  bdAdopt(obj) {
    const L = this.bdL, root = new THREE.Group();
    root.name = 'backdrop';
    root.add(obj);
    obj.updateMatrixWorld(true);
    const chunks = [], tone = new THREE.Color(L.tone, L.tone, L.tone);
    let ceil = Infinity;
    obj.traverse(o => {
      if (!o.isMesh) return;
      o.castShadow = false; o.receiveShadow = false;
      rgbOnly(o.geometry);
      for (const m of [].concat(o.material)) {
        if (m.color) m.color.multiply(tone);
        if ('envMapIntensity' in m) m.envMapIntensity = 0.6;
        if (m.emissive && m.emissiveMap) m.emissiveIntensity = 1.4;
      }
      let n = ''; for (let p = o; p && !/^bd_/.test(n); p = p.parent) n = p.name || '';
      const box = new THREE.Box3().setFromObject(o, true), c = box.getCenter(new THREE.Vector3());
      const kind = /^bd_floor/.test(n) ? 'floor' : /^bd_ceil/.test(n) ? 'ceil' : 'slice';
      if (kind === 'ceil') ceil = Math.min(ceil, box.min.y);
      const dx = Math.max(box.min.x, 0, -box.max.x), dz = Math.max(box.min.z, 0, -box.max.z);
      chunks.push({o, kind, az: Math.atan2(c.x, c.z), r0: Math.hypot(dx, dz)});
    });
    this.bd.ceil = ceil;
    const lamps = (this.bdSrc?.lights || []).slice(0, this.quality === 'hd' ? L.lamps : 0);
    this.bd.lamps = lamps.map(l => {
      const p = new THREE.PointLight(new THREE.Color(l.colour || '#ffd2a0'), L.lamp, 6, 2);
      p.position.fromArray(l.p);
      root.add(p);
      return p;
    });
    root.visible = false;
    this.scene.add(root);
    this.bd.root = root; this.bd.chunks = chunks;
  }
  bdPlace() {
    const r = this.bd.root;
    if (!r) return;
    this.root.updateMatrixWorld(true);
    const subject = this.base?.root || this.vehicle?.root || this.root, box = new THREE.Box3().setFromObject(subject, true);
    if (box.isEmpty()) return;
    const c = box.getCenter(new THREE.Vector3());
    let y = box.min.y;
    if (!this.base && !this.vehicle && this.bd.kind === 'wardrobe') y = Math.min(y, BODY_FLOOR);
    r.position.set(c.x, y, c.z);
    r.rotation.set(0, this.view.z >= 0 ? 0 : Math.PI, 0);
    r.updateMatrixWorld(true);
  }
  bdShow(on) {
    const B = this.bd;
    if (!B.root) { B.on = false; return; }
    B.on = !!on;
    B.root.visible = B.on;
    this.bdLook(B.on);
    this.onBackdrop?.(B.on);
  }
  bdLook(on, base = false) {
    const B = this.bd, L = this.bdL, c = this.controls;
    if (on) {
      if (!B.saved || base) B.saved = {bg: B.saved?.bg ?? this.scene.background, env: this.scene.environmentIntensity,
        key: this.key.intensity, fill: this.fill.intensity, rim: this.rim.intensity, fillOn: this.fill.visible, rimOn: this.rim.visible,
        polar: B.saved?.polar ?? c.maxPolarAngle, far: B.saved?.far ?? c.maxDistance};
      this.scene.background = new THREE.Color(L.bg);
      this.scene.environmentIntensity = L.env;
      this.key.color.setHex(L.key[0]); this.key.intensity = L.key[1];
      this.fill.color.setHex(L.fill[0]); this.fill.intensity = L.fill[1]; this.fill.visible = true;
      this.rim.color.setHex(L.rim[0]); this.rim.intensity = L.rim[1]; this.rim.visible = true;
      c.maxPolarAngle = Math.min(B.saved.polar, Math.PI / 2 - 0.04);
      if (this.home) c.maxDistance = Math.min(B.saved.far, Math.max(this.home.position.distanceTo(this.home.target) * 1.6, 4));
    } else if (B.saved) {
      const S = B.saved;
      this.scene.background = S.bg;
      this.scene.environmentIntensity = S.env;
      [this.key, this.fill, this.rim].forEach((l, i) => l.color.copy(B.colours[i]));
      this.key.intensity = S.key; this.fill.intensity = S.fill; this.rim.intensity = S.rim;
      this.fill.visible = S.fillOn; this.rim.visible = S.rimOn;
      c.maxPolarAngle = S.polar; c.maxDistance = S.far;
      B.saved = null;
    }
  }
  bdCull() {
    const B = this.bd, r = B.root;
    if (!r?.visible) return;
    const p = r.worldToLocal(this.camera.position.clone()), az = Math.atan2(p.x, p.z), lim = THREE.MathUtils.degToRad(62);
    for (const ch of B.chunks) {
      if (ch.kind === 'floor') continue;
      if (ch.kind === 'ceil') { ch.o.visible = p.y < B.ceil - 0.05; continue; }
      let d = Math.abs(ch.az - az) % (Math.PI * 2);
      if (d > Math.PI) d = Math.PI * 2 - d;
      ch.o.visible = !(d < lim && ch.r0 < Math.hypot(p.x, p.z) + 0.5);
    }
  }
  bdCheckSpeed() {
    if (bdPref() || !lowEnd() || typeof requestAnimationFrame !== 'function') return;
    const times = [];
    let last = 0;
    const step = now => {
      if (!this.renderer || !this.bd.on) return;
      if (last) times.push(now - last);
      last = now;
      this.render();
      if (times.length < 8) { this.bd.timer = requestAnimationFrame(step); return; }
      times.sort((a, b) => a - b);
      if (times[4] > 45) { bdSetPref('auto'); this.setSimple(true); }
    };
    this.bd.timer = requestAnimationFrame(step);
  }
  bdDispose() {
    const B = this.bd;
    if (!B) return;
    B.job++;
    cancelAnimationFrame(B.timer);
    B.btn?.remove(); B.btn = null;
    if (B.root) { this.scene.remove(B.root); disposeTree(B.root); B.lamps.forEach(l => l.dispose?.()); }
    B.root = null; B.chunks = []; B.lamps = []; B.on = false;
  }
  render() {
    if (!this.renderer || this.lost) return;
    this.changedAt = typeof performance !== 'undefined' ? performance.now() : Date.now();
    // One picture a frame, however many things moved: the camera, the lift and a door each asked for their own.
    if (this.onDemand || (this.gather && typeof requestAnimationFrame === 'function' && document.visibilityState !== 'hidden')) { this.dirty = true; this.wake(); return; }
    this.draw();
  }
  // Reasons not to draw for a moment; the last picture stays on screen.
  get hold() { return !!this.holds?.size; }
  pause(why, on) { this.holds ||= new Set(); if (on) { this.holds.add(why); return; } if (this.holds.delete(why) && !this.hold) this.render(); }
  // New parts bring new shaders. They are built in the background; drawing at once would stop the whole page until they are done.
  async shaders() {
    if (!this.renderer || this.lost || this.hold || !this.vehicle) return;
    const n = this.shaderRun = (this.shaderRun || 0) + 1; this.pause('shaders', true);
    try { await Promise.race([this.renderer.compileAsync(this.scene, this.camera), new Promise(r => setTimeout(r, 6000))]); } catch {} finally { if (n === this.shaderRun) this.pause('shaders', false); }
  }
  // A busy computer (the game running next to the app): how long a moving picture really takes, smoothed. Then it moves at
  // plain resolution with fewer finishing passes, and is sharp again once it stands still.
  pace(now) { const d = now - (this.paceAt || 0); this.paceAt = now; if (d < 250 && d > 0) this.gap = (this.gap ?? 16) * 0.85 + d * 0.15; }
  get slow() { return (this.gap || 0) > 26; }
  sharp(on) { const full = this.mmRatio(), want = on ? full : Math.min(full, 1); if (this.renderer.getPixelRatio() !== want && (on || full > 1)) this.renderer.setPixelRatio(want); }
  wake() {
    if (this.drawRaf || !this.renderer || this.lost || typeof requestAnimationFrame !== 'function') return;
    this.drawRaf = requestAnimationFrame(now => {
      if (!this.renderer || this.lost) { this.drawRaf = 0; return; }
      if (this.dirty) this.pace(now);
      let more = false;
      try { more = !!this.onTick?.(now); } catch (e) { console.error('3D view:', e); }
      this.drawRaf = 0;
      if (this.dirty) { this.dirty = false; this.draw(); }
      if (more) this.wake();
    });
  }
  draw() {
    if (!this.renderer || this.lost || this.hold) return;
    this.sharp(!this.slow);
    if (this.bd?.on) this.bdCull();
    this.shop?.frame();
    const t0 = performance.now();
    let hooked = null;
    try { hooked = this.drawHook?.(this.renderer, this.scene, this.camera) || null; } catch (e) { console.error('3D view:', e); hooked = null; }
    if (!hooked) this.renderer.render(this.scene, this.camera);
    const f = this.frameInfo, info = hooked || this.renderer.info?.render;
    f.ms = performance.now() - t0; f.at = t0; f.frames++;
    if (info) { f.calls = info.calls; f.triangles = info.triangles; }
    this.onChange();
    this.aaKick(!hooked && !this.onDemand);
  }
  // The picture moved up by `lift` (a share of its height), for a row over the bottom of the view.
  // setViewOffset also sets the camera's aspect from the size it is given, so that size needs the view's own shape.
  lifted() { const w = this.camera.aspect * 1000; if (this.lift) this.camera.setViewOffset(w, 1000, 0, this.lift * 1000, w, 1000); else this.camera.clearViewOffset(); }
  aaKick(go = true) {
    const A = this.aa ||= {n: 0, timer: 0, raf: 0, off: false};
    clearTimeout(A.timer); A.timer = 0;
    if (A.raf) cancelAnimationFrame(A.raf);
    A.raf = 0; A.n = 0;
    if (!go || A.off || this.quality === 'simple' || this.raf || typeof requestAnimationFrame !== 'function') return;
    A.timer = setTimeout(() => { A.timer = 0; if (this.slow && this.mmRatio() > 1 && !this.hold) { this.sharp(true); this.renderer.render(this.scene, this.camera); } A.raf = requestAnimationFrame(() => this.aaStep()); }, this.slow ? 220 : 90);
  }
  aaStep() {
    const A = this.aa, r = this.renderer;
    if (!A) return;
    A.raf = 0;
    if (!r || this.lost || A.off || this.hold || this.disposing || document.visibilityState === 'hidden') return;
    const N = this.slow ? 4 : this.quality === 'hd' ? 16 : 8;
    const halton = (i, b) => { let f = 1, x = 0; while (i > 0) { f /= b; x += f * (i % b); i = Math.floor(i / b); } return x; };
    const cam = this.camera, shadowAuto = r.shadowMap.autoUpdate, autoClear = r.autoClear;
    try {
      const size = r.getDrawingBufferSize(new THREE.Vector2()), W = size.x, H = size.y;
      if (!A.rt || A.rt.width !== W || A.rt.height !== H) {
        A.rt?.dispose(); A.acc?.dispose();
        A.rt = new THREE.WebGLRenderTarget(W, H, {type: THREE.HalfFloatType, samples: this.quality === 'hd' && r.getPixelRatio() <= (window.devicePixelRatio || 1) * 1.2 ? 4 : 0, depthBuffer: true});
        A.rt.isXRRenderTarget = true;
        A.rt.texture.colorSpace = THREE.SRGBColorSpace;
        A.acc = new THREE.WebGLRenderTarget(W, H, {type: THREE.HalfFloatType, depthBuffer: false});
        A.n = 0;
      }
      if (!A.mat) {
        A.mat = new THREE.ShaderMaterial({uniforms: {t: {value: null}, k: {value: 1}}, depthTest: false, depthWrite: false, toneMapped: false, premultipliedAlpha: true,
          vertexShader: ['varying vec2 vUv;', 'void main() { vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }'].join(' '),
          fragmentShader: ['uniform sampler2D t;', 'uniform float k;', 'varying vec2 vUv;', 'void main() { gl_FragColor = texture2D(t, vUv) * k; }'].join(' ')});
        A.quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), A.mat);
        A.quad.frustumCulled = false;
        A.quadCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
      }
      const colour = r.getClearColor(new THREE.Color()), alpha = r.getClearAlpha();
      for (let k = 0; k < (this.slow ? 1 : 2) && A.n < N; k++, A.n++) {
        cam.setViewOffset(W, H, halton(A.n + 1, 2) - 0.5, halton(A.n + 1, 3) - 0.5 + (this.lift || 0) * H, W, H);
        r.shadowMap.autoUpdate = false;
        r.setRenderTarget(A.rt);
        r.render(this.scene, cam);
        r.setRenderTarget(A.acc);
        if (A.n === 0) { r.setClearColor(0x000000, 0); r.clear(); r.setClearColor(colour, alpha); }
        r.autoClear = false;
        A.mat.uniforms.t.value = A.rt.texture; A.mat.uniforms.k.value = 1 / N; A.mat.blending = THREE.AdditiveBlending;
        r.render(A.quad, A.quadCam);
        r.autoClear = autoClear;
      }
      this.lifted();
      r.shadowMap.autoUpdate = shadowAuto;
      A.mat.uniforms.t.value = A.acc.texture; A.mat.uniforms.k.value = N / A.n; A.mat.blending = THREE.NoBlending;
      r.setRenderTarget(null);
      r.render(A.quad, A.quadCam);
    } catch (e) {
      A.off = true;
      try { this.lifted(); r.shadowMap.autoUpdate = shadowAuto; r.autoClear = autoClear; r.setRenderTarget(null); r.render(this.scene, cam); } catch {  }
      return;
    }
    if (A.n < N) A.raf = requestAnimationFrame(() => this.aaStep());
  }
  aaDispose() {
    const A = this.aa;
    if (!A) return;
    clearTimeout(A.timer);
    if (A.raf) cancelAnimationFrame(A.raf);
    A.rt?.dispose(); A.acc?.dispose(); A.mat?.dispose(); A.quad?.geometry.dispose();
    this.aa = null;
  }
  stats() { return {...this.frameInfo}; }
  studioEnv() {
    if (this.studioMap || !this.renderer) return this.studioMap || null;
    const pmrem = new THREE.PMREMGenerator(this.renderer), room = studioRoom();
    this.studioMap = pmrem.fromScene(room, 0.02).texture;
    room.traverse(o => { o.geometry?.dispose(); o.material?.dispose?.(); });
    pmrem.dispose();
    return this.studioMap;
  }
  dispose() {
    cancelAnimationFrame(this.raf);
    if (this.drawRaf) { cancelAnimationFrame(this.drawRaf); this.drawRaf = 0; }
    this.studioMap?.dispose(); this.studioMap = null;
    this.aaDispose();
    this.bdDispose();
    this.ro?.disconnect();
    this.controls?.dispose();
    this.clear();
    this.envMap?.dispose();
    if (this.ground) { this.ground.geometry.dispose(); this.ground.material.dispose(); }
    this.key?.shadow?.map?.dispose();
    if (this.renderer) {
      this.disposing = true;
      this.renderer.domElement.removeEventListener('webglcontextlost', this.onLost);
      this.renderer.dispose();
      if (!this.lost) this.renderer.forceContextLoss();
      this.renderer.domElement.remove();
    }
    this.renderer = null;
  }
}

export const STUDIO_PANELS = Object.freeze([
  {az: -42, el: 28, w: 1.7, h: 2.1, c: [1, 0.98, 0.95], i: 7},
  {az: 55, el: 8, w: 2.6, h: 2.2, c: [0.86, 0.92, 1], i: 1.7},
  {az: -135, el: 18, w: 0.55, h: 2.4, c: [0.7, 0.82, 1], i: 4.5},
  {az: 138, el: 16, w: 0.55, h: 2.4, c: [1, 0.8, 0.68], i: 3.8},
  {az: 0, el: 78, w: 1.6, h: 1.6, c: [1, 1, 1], i: 1.6},
]);
function studioRoom() {
  const scene = new THREE.Scene();
  const box = new THREE.Mesh(new THREE.BoxGeometry(12, 8, 12), new THREE.MeshBasicMaterial({color: new THREE.Color(0.03, 0.032, 0.038), side: THREE.BackSide}));
  box.position.y = 2.5;
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(12, 12), new THREE.MeshBasicMaterial({color: new THREE.Color(0.05, 0.05, 0.055)}));
  floor.rotation.x = -Math.PI / 2; floor.position.y = -1.4;
  scene.add(box, floor);
  for (const p of STUDIO_PANELS) {
    const a = THREE.MathUtils.degToRad(p.az), e = THREE.MathUtils.degToRad(p.el), d = 4.2;
    const m = new THREE.Mesh(new THREE.PlaneGeometry(p.w, p.h), new THREE.MeshBasicMaterial({color: new THREE.Color(...p.c).multiplyScalar(p.i), side: THREE.DoubleSide}));
    m.position.set(Math.sin(a) * Math.cos(e) * d, Math.sin(e) * d, Math.cos(a) * Math.cos(e) * d);
    m.lookAt(0, 0, 0);
    scene.add(m);
  }
  return scene;
}

const REDUCED = () => typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches;
const GLASS = /glass|window|windscreen|screen_[fr]/i;
const SIREN = /siren|lightbar|light_bar|beacon|#siren|#light|emissive/i;
const LAMP = /#lamp|#siren/;
const mmTintKind = name => {
  const n = String(name || '').split('@')[1] || '';
  if (!n || /^headlightcase/.test(n)) return null;
  if (/^windscreen_r/.test(n)) return 'rw';
  if (/^windscreen/.test(n)) return 'ws';
  if (/^window(_quarter)?_[lr]f/.test(n)) return 'fs';
  if (/^window/.test(n)) return 'rs';
  if (/^(headlight|foglight|extralight|drlight(_glass)?_[lrm]f)/.test(n)) return 'lf';
  if (/^(taillight|brakelight|reversinglight|drlight(_glass)?_[lrm]r)/.test(n)) return 'lr';
  if (/^indicator(_glass)?_[lr][fm]/.test(n)) return 'if';
  if (/^indicator(_glass)?_[lr]r/.test(n)) return 'ir';
  return null;
};
const shaderOf = n => (/shader\d+_([0-9a-f]{8})/.exec(n) || [])[1] || '';

function radial(stops) {
  const c = document.createElement('canvas'); c.width = c.height = 128;
  const g = c.getContext('2d'), r = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  for (const [at, col] of stops) r.addColorStop(at, col);
  g.fillStyle = r; g.fillRect(0, 0, 128, 128);
  return new THREE.CanvasTexture(c);
}
const contactShadow = () => Object.assign(radial([[0, 'rgba(0,0,0,0.62)'], [0.55, 'rgba(0,0,0,0.3)'], [1, 'rgba(0,0,0,0)']]), {colorSpace: THREE.SRGBColorSpace});
const gridTile = () => {   // one metre: four squares
  const N = 256, cv = Object.assign(document.createElement('canvas'), {width: N, height: N}), g = cv.getContext('2d');
  g.fillStyle = '#343842'; g.fillRect(0, 0, N, N);
  g.fillStyle = '#474c59'; for (const i of [0, N / 2]) { g.fillRect(i, 0, 2, N); g.fillRect(0, i, N, 2); }
  const t = new THREE.CanvasTexture(cv); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; return t;
};
const floorFade = () => radial([[0, '#fff'], [0.45, '#fff'], [1, '#000']]);
function rgbOnly(geo) {
  const a = geo?.attributes?.color;
  if (!a || a.itemSize !== 4) return;
  const out = new a.array.constructor(a.count * 3);
  for (let i = 0; i < a.count; i++) { out[i * 3] = a.array[i * 4]; out[i * 3 + 1] = a.array[i * 4 + 1]; out[i * 3 + 2] = a.array[i * 4 + 2]; }
  geo.setAttribute('color', new THREE.BufferAttribute(out, 3, a.normalized));
}

export function unattached(car, margin = 0.15) {
  car.updateMatrixWorld(true);
  const body = new THREE.Box3(), out = [];
  for (const o of car.children) if (o.userData.sgRole === 'body') body.union(new THREE.Box3().setFromObject(o, true));
  if (body.isEmpty()) return out;
  body.expandByScalar(margin);
  for (const o of car.children) {
    if (['body', 'wheel', 'decal'].includes(o.userData.sgRole) || o.userData.sgForeign) continue;
    const b = new THREE.Box3().setFromObject(o, true);
    if (!b.isEmpty() && !b.intersectsBox(body)) out.push(o);
  }
  return out;
}

function isForeign(o) {
  for (let x = o; x; x = x.parent) if (x.userData?.sgForeign) return true;
  return false;
}
export function fitForeign(car) {
  car.updateMatrixWorld(true);
  const own = new Map();
  for (const c of car.children) if (!c.userData.sgForeign) c.traverse(o => { if (o.isBone && o.name && !own.has(o.name)) own.set(o.name, o); });
  const inv = new THREE.Matrix4(), m = new THREE.Matrix4();
  const origin = own.get('chassis')?.matrixWorld || car.matrixWorld;
  let lost = 0;
  const mounts = root => {
    const used = new Set();
    root.traverse(o => {
      if (o.isSkinnedMesh && o.skeleton && o.geometry?.attributes?.skinIndex) {
        const si = o.geometry.attributes.skinIndex, sw = o.geometry.attributes.skinWeight;
        const seen = new Set();
        for (let i = 0; i < si.count; i++) for (let k = 0; k < 4; k++) if (!sw || sw.getComponent(i, k) > 0.01) seen.add(si.getComponent(i, k));
        for (const k of seen) if (o.skeleton.bones[k]) used.add(o.skeleton.bones[k]);
      } else if (o.isMesh) { for (let q = o.parent; q && q !== root.parent; q = q.parent) if (q.isBone) { used.add(q); break; } }
    });
    const top = new Set();
    for (const b of used) { let under = false; for (let q = b.parent; q && q !== root.parent; q = q.parent) if (used.has(q)) { under = true; break; } if (!under) top.add(b); }
    return top;
  };
  const walk = (o, hit, top) => {
    const t = o.isBone ? own.get(o.name) || (top.has(o) ? origin : null) : null;
    if (t) {
      m.copy(inv.copy(o.parent.matrixWorld).invert()).multiply(t.isObject3D ? t.matrixWorld : t);
      m.decompose(o.position, o.quaternion, o.scale);
      o.updateMatrixWorld(true);
      hit.n++;
    }
    for (const c of o.children) walk(c, hit, top);
  };
  for (const c of car.children) {
    if (!c.userData.sgForeign) continue;
    const hit = {n: 0};
    walk(c, hit, mounts(c));
    if (!hit.n) lost++;
    else c.traverse(o => { if (o.isSkinnedMesh) { o.computeBoundingBox(); o.computeBoundingSphere(); } });
  }
  return lost;
}

const HALL_SRC = {url: 'built:hall', lights: []};
const MM_FLAKE = `if (vMmFx.z > 0.5) {
  float mmCell = 0.0011 * vMmFx.z;
  vec3 mmQf = floor(vMmPos / mmCell);
  vec3 mmRf = fract(sin(vec3(dot(mmQf, vec3(127.1, 311.7, 74.7)), dot(mmQf, vec3(269.5, 183.3, 246.1)), dot(mmQf, vec3(113.5, 271.9, 124.6)))) * 43758.5453) - 0.5;
  float mmPx = max(length(dFdx(vMmPos)), length(dFdy(vMmPos)));
  float mmSee = clamp(mmCell / max(mmPx, 0.000001), 0.25, 1.0);
  normal = normalize(normal + mmRf * (0.16 + 0.07 * vMmFx.z) * mmSee);
}
`;
const MM_COAT = `#ifdef USE_CLEARCOAT
if (vMmFx.x >= 0.0) {
  material.clearcoat = clamp(vMmFx.x, 0.0, 1.0);
  material.clearcoatRoughness = clamp(vMmFx.y, 0.0525, 1.0);
}
#endif
if (vMmSpec.x >= 0.0) {
  float mmEdge = pow(1.0 - clamp(dot(normalize(normal), normalize(vViewPosition)), 0.0, 1.0), 2.3);
  float mmPearl = clamp(vMmFx.w * 0.26 * mmEdge, 0.0, 0.8);
  material.specularColor = mix(material.specularColor, vMmSpec, clamp(metalnessFactor * 0.3 + mmPearl, 0.0, 1.0));
  material.diffuseColor = mix(material.diffuseColor, vMmSpec * (1.0 - metalnessFactor * 0.5), mmPearl);
}
`;
const MM_CARBON = `if (vMmFin.z > 0.5) {
  vec3 mmA = abs(vMmNrm);
  vec2 mmC = (mmA.x > mmA.y && mmA.x > mmA.z) ? vMmPos.zy : (mmA.y > mmA.z ? vMmPos.xz : vMmPos.xy);
  float mmT = floor(vMmFin.z + 0.01);
  vec2 mmQ = mmC * (fract(vMmFin.z) > 0.25 ? (mmT > 1.5 && mmT < 2.5 ? 56.0 : 70.0) : 140.0);
  float mmW = max(length(dFdx(mmQ)), length(dFdy(mmQ)));
  float mmVis = 1.0 - smoothstep(0.1, 0.28, mmW);
  float mmV;
  if (mmT > 2.5) {
    vec2 mmG = mmQ * 0.3, mmI = floor(mmG), mmFr = fract(mmG), mmId = vec2(0.0);
    float mmBest = 9.0, mmNext = 9.0;
    for (int mmJ = -1; mmJ <= 1; mmJ++) for (int mmK = -1; mmK <= 1; mmK++) {
      vec2 mmO = vec2(float(mmK), float(mmJ)), mmCid = mmI + mmO;
      vec2 mmP = fract(sin(vec2(dot(mmCid, vec2(127.1, 311.7)), dot(mmCid, vec2(269.5, 183.3)))) * 43758.5453);
      float mmAn = fract(sin(dot(mmCid, vec2(74.7, 173.3))) * 43758.5453) * 3.14159;
      vec2 mmDv = mmO + mmP - mmFr, mmR = vec2(cos(mmAn) * mmDv.x + sin(mmAn) * mmDv.y, cos(mmAn) * mmDv.y - sin(mmAn) * mmDv.x);
      float mmDs = length(mmR * vec2(0.8, 1.9));
      if (mmDs < mmBest) { mmNext = mmBest; mmBest = mmDs; mmId = mmCid; } else if (mmDs < mmNext) mmNext = mmDs;
    }
    float mmH = fract(sin(dot(mmId, vec2(74.7, 173.3))) * 43758.5453) * 3.14159, mmH2 = fract(sin(dot(mmId, vec2(41.3, 289.1))) * 43758.5453);
    float mmFib = 0.8 + 0.2 * sin(dot(mmG, vec2(cos(mmH), sin(mmH))) * 55.0);
    mmV = (0.06 + 0.94 * mmH2 * mmH2) * mmFib * (0.35 + 0.65 * smoothstep(0.0, 0.07, mmNext - mmBest));
  } else {
    vec2 mmI = floor(mmQ), mmF = fract(mmQ);
    float mmM = mmT > 1.5 ? mod(mmI.x + mmI.y, 2.0) : step(2.0, mod(mmI.x + mmI.y, 4.0));
    float mmTow = sin((mmM > 0.5 ? mmF.x : mmF.y) * 3.14159);
    mmV = mmM > 0.5 ? 0.35 + 0.65 * mmTow : 0.05 + 0.25 * mmTow;
  }
  mmCarb = mix(0.4, mmV, mmVis);
  diffuseColor.rgb = mix(vec3(0.004), vec3(mmT > 2.5 ? 0.11 : 0.055), mmCarb);
}`;
export function mmPrintXf(sx, sy, ox, oy, rot) {
  const a = rot * Math.PI / 180, c = Math.cos(a), s = Math.sin(a), cx = 0.5 - ox, cy = 0.5 - oy;
  return [sx * c, sx * s, 0.5 - sx * (c * cx + s * cy), -sy * s, sy * c, 0.5 - sy * (-s * cx + c * cy)];
}
export function mmPrintTris(index, count, zone, uv, zones, sx, sy, ox, oy, rot) {
  if (!sx || !sy) return [];
  const a = rot * Math.PI / 180, c = Math.cos(a), s = Math.sin(a), cx = 0.5 - ox, cy = 0.5 - oy;
  const ex = (Math.abs(c / sx) + Math.abs(s / sy)) / 2, ey = (Math.abs(s / sx) + Math.abs(c / sy)) / 2;
  const Z = new Set(zones || []), out = [], n = index ? index.length : count;
  for (let t = 0; t + 2 < n; t += 3) {
    const i = index ? index[t] : t, j = index ? index[t + 1] : t + 1, k = index ? index[t + 2] : t + 2;
    if (zone && !(Z.has(zone(i)) && Z.has(zone(j)) && Z.has(zone(k)))) continue;
    const u0 = uv.getX(i), u1 = uv.getX(j), u2 = uv.getX(k), v0 = uv.getY(i), v1 = uv.getY(j), v2 = uv.getY(k);
    if (Math.max(u0, u1, u2) < cx - ex || Math.min(u0, u1, u2) > cx + ex || Math.max(v0, v1, v2) < cy - ey || Math.min(v0, v1, v2) > cy + ey) continue;
    if (Math.abs((u1 - u0) * (v2 - v0) - (u2 - u0) * (v1 - v0)) < 1e-12) continue;
    out.push(i, j, k);
  }
  return out;
}
const MM_PRINT_FRAG = `vec2 mmQ = (mmPrXf * vec3(vMmPrUv, 1.0)).xy;
if (mmQ.x < 0.0 || mmQ.x >= 1.0 || mmQ.y < 0.0 || mmQ.y >= 1.0) discard;
vec4 mmPx = texture2D(mmPrTex, mmQ);
if (mmPrKind > 0.5) diffuseColor = mmPx;
else {
  float mmM1 = mmPx.r * mmPrT[0].a, mmM2 = mmPx.g * mmPrT[1].a, mmM3 = mmPx.b * mmPrT[2].a;
  float mmAl = 1.0 - (1.0 - mmM1) * (1.0 - mmM2) * (1.0 - mmM3);
  vec3 mmCo = mmPrT[0].rgb * mmM1 * (1.0 - mmM2) * (1.0 - mmM3) + mmPrT[1].rgb * mmM2 * (1.0 - mmM3) + mmPrT[2].rgb * mmM3;
  diffuseColor = vec4(mmAl > 0.0 ? mmCo / mmAl : vec3(0.0), mmAl);
}
if (diffuseColor.a < 0.004) discard;`;
function garageRoom(aniso = 1, texSize = 1024) {
  let seed = 20261209;
  const rnd = () => { seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
  const tex = (w, h, draw, rx = 1, ry = 1) => {
    const c = document.createElement('canvas'); c.width = w; c.height = h;
    draw(c.getContext('2d'), w, h);
    const t = new THREE.CanvasTexture(c);
    t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(rx, ry); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = aniso;
    return t;
  };
  const X = 11, Z = 13, H = 6.2, TILE = 5.5, FLOOR = 70;
  const concrete = tex(texSize, texSize, (g, w, h) => {
    g.fillStyle = '#6f7275'; g.fillRect(0, 0, w, h);
    const blot = (x, y, r, col) => { for (const ox of [-w, 0, w]) for (const oy of [-h, 0, h]) {
      const q = g.createRadialGradient(x + ox, y + oy, 0, x + ox, y + oy, r); q.addColorStop(0, col); q.addColorStop(1, 'rgba(0,0,0,0)');
      g.fillStyle = q; g.fillRect(x + ox - r, y + oy - r, r * 2, r * 2); } };
    for (let i = 0; i < 180; i++) blot(rnd() * w, rnd() * h, w * (0.04 + rnd() * 0.2), rnd() < 0.5 ? 'rgba(255,255,255,0.05)' : 'rgba(0,0,0,0.07)');
    for (let i = 0; i < 9; i++) blot(rnd() * w, rnd() * h, w * (0.015 + rnd() * 0.05), 'rgba(20,18,15,0.22)');
    const im = g.getImageData(0, 0, w, h), d = im.data;
    for (let i = 0; i < d.length; i += 4) { const n = (rnd() - 0.5) * 18; d[i] += n; d[i + 1] += n; d[i + 2] += n; }
    g.putImageData(im, 0, 0);
    const j = Math.max(2, Math.round(w / 340));
    g.fillStyle = 'rgba(0,0,0,0.5)'; g.fillRect(0, 0, w, j); g.fillRect(0, 0, j, h);
    g.fillStyle = 'rgba(255,255,255,0.1)'; g.fillRect(0, j, w, 1); g.fillRect(j, 0, 1, h);
  }, FLOOR / TILE, FLOOR / TILE);
  const ribs = tex(512, 64, (g, w, h) => {
    for (let k = 0; k < 8; k++) { const x = k * w / 8, q = g.createLinearGradient(x, 0, x + w / 8, 0);
      q.addColorStop(0, '#7f8388'); q.addColorStop(0.45, '#a3a7ac'); q.addColorStop(0.8, '#8a8e93'); q.addColorStop(1, '#5d6064');
      g.fillStyle = q; g.fillRect(x, 0, w / 8 + 1, h); }
  });
  const slats = tex(64, 64, (g, w, h) => { const q = g.createLinearGradient(0, 0, 0, h);
    q.addColorStop(0, '#3b3e42'); q.addColorStop(0.12, '#8d9196'); q.addColorStop(0.7, '#74787d'); q.addColorStop(1, '#2c2e31');
    g.fillStyle = q; g.fillRect(0, 0, w, h); });
  const hazard = tex(256, 256, (g, w, h) => { g.fillStyle = '#d9a514'; g.fillRect(0, 0, w, h); g.fillStyle = '#17181a';
    for (let k = -2; k < 4; k++) { g.beginPath(); g.moveTo(k * w / 2, h); g.lineTo(k * w / 2 + w / 4, h); g.lineTo(k * w / 2 + w / 4 + w, 0); g.lineTo(k * w / 2 + w, 0); g.fill(); } });
  const std = o => new THREE.MeshStandardMaterial(o);
  const M = {
    floor: std({map: concrete, roughness: 0.42, metalness: 0}),
    clad: std({map: ribs, roughness: 0.55, metalness: 0.35}),
    band: std({color: 0x3b3f45, roughness: 0.7, metalness: 0}),
    stripe: std({color: 0x9c1f1f, roughness: 0.5, metalness: 0}),
    steel: std({color: 0x1d2024, roughness: 0.5, metalness: 0.6}),
    ceil: std({color: 0x1b1e22, roughness: 0.9, metalness: 0}),
    door: std({map: slats, roughness: 0.45, metalness: 0.6}),
    hazard: std({map: hazard, roughness: 0.6, metalness: 0}),
    lamp: std({color: 0x000000, emissive: 0xfff6e8, emissiveIntensity: 16, roughness: 1, metalness: 0}),
    red: std({color: 0xa11d1d, roughness: 0.38, metalness: 0.4}),
    rubber: std({color: 0x0e0e0f, roughness: 0.92, metalness: 0}),
    blue: std({color: 0x1d477c, roughness: 0.45, metalness: 0.5}),
    bench: std({color: 0x34373b, roughness: 0.6, metalness: 0.3}),
  };
  const root = new THREE.Group(); root.name = 'garage_room';
  const grp = (n, to = root) => { const g = new THREE.Group(); g.name = n; to.add(g); return g; };
  const put = (to, geo, mat, x, y, z) => { const m = new THREE.Mesh(geo, mat); m.position.set(x, y, z); to.add(m); return m; };
  const box = (to, mat, w, h, d, x, y, z) => put(to, new THREE.BoxGeometry(w, h, d), mat, x, y, z);
  const fl = put(grp('bd_floor'), new THREE.PlaneGeometry(FLOOR, FLOOR), M.floor, 0, 0, 0); fl.rotation.x = -Math.PI / 2;
  const cg = grp('bd_ceil');
  const ce = put(cg, new THREE.PlaneGeometry(X * 2, Z * 2), M.ceil, 0, H, 0); ce.rotation.x = Math.PI / 2;
  for (let z = -Z + 1.6; z < Z; z += 3.25) box(cg, M.steel, X * 2, 0.26, 0.14, 0, H - 0.3, z);
  for (const z of [-9.6, -4.8, 0, 4.8, 9.6]) for (const x of [-6.4, 0, 6.4]) {
    box(cg, M.lamp, 2.7, 0.05, 0.3, x, H - 0.95, z);
    box(cg, M.steel, 2.8, 0.1, 0.4, x, H - 0.87, z);
  }
  const wall = (len, x, z, ry, doors) => {
    const g = grp('bd_wall'); g.position.set(x, 0, z); g.rotation.y = ry;
    const clad = M.clad.clone(); clad.map = ribs.clone(); clad.map.repeat.set(len / 1.6, 1); clad.map.needsUpdate = true;
    put(g, new THREE.PlaneGeometry(len, H - 1.2), clad, 0, 1.2 + (H - 1.2) / 2, 0);
    put(g, new THREE.PlaneGeometry(len, 1.2), M.band, 0, 0.6, 0);
    put(g, new THREE.PlaneGeometry(len, 0.16), M.stripe, 0, 1.3, 0.004);
    for (let c = -len / 2 + TILE / 2; c < len / 2; c += TILE) {
      if (doors && Math.abs(Math.abs(c) - 2.75) < 0.1) continue;
      box(g, M.steel, 0.3, H, 0.3, c, H / 2, 0.15);
      box(g, M.hazard, 0.32, 0.9, 0.32, c, 0.45, 0.15);
    }
    if (doors) for (const dx of [-5.5, 5.5]) {
      const dm = M.door.clone(); dm.map = slats.clone(); dm.map.repeat.set(1, 38); dm.map.needsUpdate = true;
      put(g, new THREE.PlaneGeometry(4.4, 3.8), dm, dx, 1.9, 0.02);
      box(g, M.steel, 0.16, 3.96, 0.2, dx - 2.28, 1.98, 0.08); box(g, M.steel, 0.16, 3.96, 0.2, dx + 2.28, 1.98, 0.08);
      box(g, M.steel, 4.72, 0.4, 0.34, dx, 4.0, 0.15);
      box(g, M.hazard, 4.4, 0.12, 0.04, dx, 0.06, 0.04);
    }
    return g;
  };
  wall(X * 2, 0, -Z, 0, true); wall(X * 2, 0, Z, Math.PI, true);
  wall(Z * 2, -X, 0, Math.PI / 2, false); wall(Z * 2, X, 0, -Math.PI / 2, false);
  const pg = grp('props');
  for (const z of [-7.2, -5.8, 6.4]) { box(pg, M.red, 0.62, 0.98, 1.25, -X + 0.55, 0.49, z); box(pg, M.steel, 0.66, 0.05, 1.29, -X + 0.55, 1.0, z); }
  box(pg, M.bench, 0.85, 0.06, 3.2, -X + 0.6, 0.92, 1.4); for (const z of [-0.1, 2.9]) box(pg, M.steel, 0.75, 0.9, 0.08, -X + 0.6, 0.45, z);
  const drum = new THREE.CylinderGeometry(0.29, 0.29, 0.88, 28), tyre = new THREE.CylinderGeometry(0.34, 0.34, 0.23, 32);
  for (const z of [1.2, 1.9, 2.6]) put(pg, drum, z === 1.9 ? M.red : M.blue, X - 0.6, 0.44, z);
  for (const [z, n] of [[-6.6, 5], [-5.8, 4], [-5.0, 5], [7.4, 3]]) for (let k = 0; k < n; k++) put(pg, tyre, M.rubber, X - 0.7, 0.115 + k * 0.235, z);
  return root;
}

export class Showroom extends Viewer {
  constructor(host, {quality = 'web', spin, ...o} = {}) {
    super(host, {view: [-0.62, 0.28, -1], backdrop: 'garage', ...o, quality, floor: false});
    this.gather = true;
    const r = this.renderer;
    r.toneMapping = THREE.NeutralToneMapping || THREE.ACESFilmicToneMapping;
    r.toneMappingExposure = 1.0;
    r.shadowMap.type = THREE.PCFSoftShadowMap;
    this.setLights('studio', false);
    this.key.intensity = 1.1; this.fill.intensity = 0.3; this.rim.intensity = 0.55;
    this.scene.environmentIntensity = 0.9;
    this.floor = new THREE.Group();
    this.scene.add(this.floor);
    this.shadowTex = contactShadow();
    this.fadeTex = floorFade();
    this.spot = new THREE.SpotLight(0xffffff, 0, 0, 0.4, 0.9, 0);   // on the part you are close to: Handles.lamp
    this.scene.add(this.spot, this.spot.target);
    this.quality = this.quality === 'hd' && quality === 'hd' ? 'hd' : this.quality === 'simple' ? 'simple' : 'web';
    this.spin = !REDUCED();
    this.sirens = {on: false, pattern: 'patrol', audio: 'off', ac: null, osc: null, lfo: null, gain: null, meshes: [], lights: [], t0: 0};
    this.mirror = null;
    this.raf = 0;
    this.controls.autoRotateSpeed = 1.2;
    this.controls.addEventListener('start', () => { if (this.spin) this.setSpin(false, true); });
    this.vis = () => {
      const ac = this.sirens.ac;
      if (ac) { if (document.visibilityState === 'hidden') ac.suspend().catch(() => {}); else if (this.sirens.osc) ac.resume().catch(() => {}); }
      this.tick();
    };
    document.addEventListener('visibilitychange', this.vis);
    this.onBackdrop = on => { for (const c of this.floor.children) if (c.userData.sgDisc) c.visible = !on; };
    this.setQuality(this.quality);
    this.doors = new Doors(this); this.steer = new Steer(this); this.plates = new Plates(this); this.susp = new Susp(this); this.xray = new Xray(this);
    for (const k of ['stage', 'mmFrameHQ', 'mmRefit', 'mmApplyLook']) { const f = this[k]; this[k] = (...a) => this.level(() => this.xray.bare(() => this.steer.straight(() => this.doors.shut(() => f.apply(this, a))))); }
    for (const o of [this.doors, this.steer]) { const f = o.pose; o.pose = (...a) => { f.apply(o, a); this.shop?.dirty(); }; }
    this.onScenery = () => { this.shopBad = false; this.shopSync(); }; window.addEventListener('dbsl-scenery', this.onScenery);
    for (const k of ['loadHQ', 'loadVehicle', 'loadAssembly']) { const f = this[k]; this[k] = async (...a) => { try { const r = await this.xray.bareAsync(() => f.apply(this, a)); this.shaders(); return r; } catch (e) { if (e?.name !== 'AbortError') this.shopCover(false); throw e; } }; }
    if (scenery() === 'workshop' && this.quality !== 'simple') this.shopSync(true);
  }
  // Experimental scenery: the workshop with its lift (workshop.js), loaded when it is first wanted.
  level(fn) { return this.shop ? this.shop.level(fn) : fn(); }
  get weak() { return this.quality !== 'hd' && lowEnd(); }
  // Opening a car with the scenery on: nothing shows until the workshop can (owner, 31 Dec 2026). The room is built while the car loads.
  shopCover(on) {
    if (!on) { const c = this.cover; if (!c) return; this.cover = null; c.classList.add('go'); setTimeout(() => c.remove(), 260); this.pause('cover', false); return; }
    if (this.cover || this.vehicle) return;
    this.cover = Object.assign(document.createElement('div'), {className: 'shop-cover', textContent: 'Opening the workshop…'}); this.host.append(this.cover); this.pause('cover', true);
  }
  async shopSync(ahead) {
    const on = scenery() === 'workshop' && this.quality !== 'simple' && !this.lost && !!this.vehicle && !!this.carBox && (!this.under || !!this.shop?.under);
    if (this.shop && on && !this.shop.warmed) { const s = this.shop; try { await s.warm(() => this.level(() => this.shopSync())); } finally { this.shopCover(false); } if (this.shop && this.renderer) this.level(() => this.shopSync()); return; }
    if ((!on && !ahead) || this.shop) { if (!this.shop && this.vehicle) this.shopCover(false); if (this.shop) { if (on && !this.shop.on) this.shop.show(true); if (on) this.shop.placed(this.vehicle.root, ...this.carBox); else this.shop.show(false); this.render(); } return; }
    if (this.shopWait || this.shopBad) return;
    if (ahead) this.shopCover(true);
    this.shopWait = true; const wait = this.cover || Object.assign(document.createElement('div'), {className: 'shop-wait', textContent: 'Building the workshop…'}); if (!wait.isConnected) this.host.append(wait);
    try { const {Workshop} = await import('./workshop.js'), s = new Workshop(this); if (!this.renderer) return; await s.build(); if (this.renderer) this.shop = s; else s.dispose(); }
    catch (e) { this.shopBad = true; console.warn('Workshop', e); wait.textContent = 'The workshop could not be loaded'; await new Promise(r => setTimeout(r, 3000)); }
    finally { if (this.shopBad) this.shopCover(false); if (wait !== this.cover && !wait.classList.contains('go')) wait.remove(); this.shopWait = false; }
    if (this.shop && this.renderer) await this.shopSync();
  }
  // The underside: the floor and the room go, light comes from below, and the camera may go under the car.
  setUnder(on) {
    if (!!on === !!this.under) return;
    if (this.shop?.on && (this.shop.can || this.shop.under)) { this.shop.setUnder(on, !this.handles?.part); return; }
    if (on && this.shop?.on) this.shop.show(false);   // nothing for the lift to hold: a motorcycle
    const c = this.controls, off = this.camera.position.clone().sub(c.target), s = new THREE.Spherical().setFromVector3(off);
    this.under = !!on;
    this.floor.visible = !on;
    if (on) {
      if (this.bd?.on) this.bdShow(false);
      if (!this.belly) {
        this.belly = new THREE.Group();
        for (const [x, y, z, i] of [[1.5, -3, 2.5, 1.1], [-2, -2, -2, 0.6]]) { const l = new THREE.DirectionalLight(0xffffff, i); l.position.set(x, y, z); this.belly.add(l); }
        this.scene.add(this.belly);
      }
      this.phiUp = s.phi; this.rUp = s.radius; this.doors.hover(null);
    }
    this.belly.visible = !!on;
    c.maxPolarAngle = Math.PI;
    const to = on ? 2.35 : Math.min(this.phiUp ?? 1.3, 1.5), from = s.phi, r0 = s.radius, r1 = on ? r0 * 1.2 : this.rUp ?? r0, t0 = performance.now(), ms = REDUCED() ? 1 : 600;
    const end = () => { cancelAnimationFrame(this.swing); c.removeEventListener('start', stop); if (!this.under && this.renderer) { this.bdSync(); this.shopSync(); } };
    const stop = () => { if (!this.under) return; end(); };
    const step = now => {
      if (!this.renderer) return;
      const k = Math.min(1, (now - t0) / ms), e = k * k * (3 - 2 * k), at = new THREE.Spherical().setFromVector3(this.camera.position.clone().sub(c.target));
      at.phi = from + (to - from) * e; at.radius = r0 + (r1 - r0) * e;
      this.camera.position.copy(c.target).add(new THREE.Vector3().setFromSpherical(at));
      c.update(); this.render();
      if (k < 1) this.swing = requestAnimationFrame(step); else end();
    };
    cancelAnimationFrame(this.swing);
    c.addEventListener('start', stop);
    this.swing = requestAnimationFrame(step);
  }
  bdShow(on) { super.bdShow(on && !this.under); }

  get bdSrc() { return this.bd?.kind === 'garage' && backdropStyle() === 'hall' ? HALL_SRC : super.bdSrc; }
  get bdL() { return this.bdSrc === HALL_SRC ? HALL_LOOK : super.bdL; }
  async bdLoad(job) {
    if (this.bdSrc !== HALL_SRC) return super.bdLoad(job);
    let done = () => {}, drawn = false;
    try {
      if (job !== this.bd.job || !this.renderer) return;
      try { done = (await guardOf('backdrop', this.quality)) || done; } catch {  }
      if (job !== this.bd.job || !this.renderer) return;
      const hd = this.quality === 'hd', room = garageRoom(hd ? this.anisotropy : Math.min(this.anisotropy, 4), hd && !this.phone ? 2048 : 1024);
      const sc = new THREE.Scene(), pm = new THREE.PMREMGenerator(this.renderer);
      room.position.y = -1.1; sc.add(room, new THREE.AmbientLight(0xffffff, 2.4));
      this.bd.env = pm.fromScene(sc, 0.02, 0.1, 120).texture;
      pm.dispose(); sc.remove(room); room.position.y = 0;
      if (job !== this.bd.job || !this.renderer) { disposeTree(room); return; }
      this.bdAdopt(room);
      this.bd.state = 'ready';
      if (simpleBackground()) { this.bdButton(); return; }
      this.bdPlace(); this.bdShow(true); this.render(); this.bdButton(); this.bdCheckSpeed();
      drawn = true;
      if (typeof requestAnimationFrame === 'function') requestAnimationFrame(() => requestAnimationFrame(() => done()));
      else done();
    } catch { if (job === this.bd.job) { this.bd.state = 'failed'; this.bdButton(); } }
    finally { if (!drawn) done(); }
  }
  bdLook(on, base) {
    super.bdLook(on, base);
    this.scene.environment = on && this.bd.env ? this.bd.env : this.envMap;
  }
  bdPlace() {
    super.bdPlace();
    const r = this.bd.root, car = this.vehicle?.root;
    if (!r || !car || this.bdSrc !== HALL_SRC) return;
    const size = new THREE.Box3().setFromObject(car, true).getSize(new THREE.Vector3());
    r.scale.setScalar(Math.max(1, Math.max(size.x, size.z) / 13, size.y / 4.6));
    r.updateMatrixWorld(true);
  }
  bdDispose() { this.bd?.env?.dispose(); if (this.bd) this.bd.env = null; super.bdDispose(); }
  setBackdropStyle(v) {
    setBackdropStyle(v);
    this.bdReload();
  }
  bdReload() {
    const B = this.bd;
    if (!B?.kind || !this.renderer) return;
    if (B.on) this.bdShow(false);
    B.job++;
    if (B.root) { this.scene.remove(B.root); disposeTree(B.root); B.lamps.forEach(l => l.dispose?.()); }
    B.env?.dispose(); B.env = null;
    B.root = null; B.chunks = []; B.lamps = []; B.state = 'idle';
    this.scene.environment = this.envMap;
    this.bdSync();
    this.render();
  }
  get phone() { return typeof matchMedia === 'function' && matchMedia('(pointer: coarse)').matches; }
  mmRatio() {
    const dpr = window.devicePixelRatio || 1;
    if (this.quality === 'simple') return 1;
    if (this.quality !== 'hd' || this.phone || lowEnd()) return Math.min(dpr, this.quality === 'hd' && !this.phone && !lowEnd() ? 2 : 1.5);
    const w = Math.max(1, this.host?.clientWidth || 1), h = Math.max(1, this.host?.clientHeight || 1);
    return Math.max(Math.min(dpr, 2), Math.min(dpr * 1.5, 3, Math.sqrt(9e6 / (w * h))));
  }
  setQuality(q) {
    this.quality = q === 'hd' ? 'hd' : q === 'simple' || (this.software && !Q3()?.picked()) ? 'simple' : 'web';
    if (this.lost) return;
    this.renderer.setPixelRatio(this.mmRatio());
    this.renderer.shadowMap.enabled = this.quality === 'hd';
    if (this.key) {
      this.key.castShadow = this.quality === 'hd';
      this.key.shadow.mapSize.set(2048, 2048);
      this.key.shadow.bias = -0.0003;
      this.key.shadow.radius = 6;
    }
    this.renderer.shadowMap.needsUpdate = true;
    if (this.vehicle) this.filter(this.vehicle.root);
    this.stage();
    this.resize();
    if (this.vehicle) this.bdSync();
  }
  filter(root) {
    const a = this.quality === 'hd' && !this.phone ? this.anisotropy : 1;
    root.traverse(o => { if (o.isMesh) for (const m of [].concat(o.material)) for (const v of Object.values(m)) if (v?.isTexture && v.anisotropy !== a) { v.anisotropy = a; v.needsUpdate = true; } });
  }

  async loadAssembly({files = [], hidden = [], paint = null} = {}, {onProgress, signal, keepView = false} = {}) {
    if (!files.length) throw new ModelError('none');
    const got = new Array(files.length).fill(0), size = files.map(f => f.src.size || 0), total = size.reduce((a, b) => a + b, 0);
    const prog = () => onProgress?.(got.reduce((a, b) => a + b, 0), total);
    const objs = new Array(files.length);
    let next = 0;
    const worker = async () => {
      while (next < files.length) {
        const i = next++;
        objs[i] = await this.openKept(files[i].src, {signal, onProgress: g => { got[i] = g; prog(); }});
        if (signal?.aborted) throw new DOMException('aborted', 'AbortError');
      }
    };
    try { await Promise.all(Array.from({length: Math.min(4, files.length)}, worker)); await this.fitForeign(files, objs, signal); }
    catch (e) { for (const o of objs) if (o) disposeTree(o); throw e; }
    const car = new THREE.Group();
    car.name = 'vehicle';
    objs.forEach((o, i) => { o.userData.sgSiren = !!files[i].siren; o.userData.sgRole = files[i].role || (i ? 'part' : 'body');
      o.userData.sgForeign = !!(files[i].foreign || files[i].fit); o.userData.sgRef = !!files[i].ref; o.userData.mm = files[i].mm || null; car.add(o); });
    const hide = new Set(hidden.map(n => THREE.PropertyBinding.sanitizeNodeName(String(n))));
    if (hide.size) car.traverse(o => { if (hide.has(o.name) && !isForeign(o)) o.visible = false; });
    fitForeign(car);
    for (const o of unattached(car)) if (!o.userData.sgForeign) o.visible = false;
    for (const o of car.children) if (o.userData.sgRef) o.visible = false;
    const view = keepView && this.vehicle ? {t: this.controls.target.clone(), p: this.camera.position.clone(), home: this.home} : null;
    this.setSirens(false);
    const oldKids = [...this.root.children];
    for (const c of oldKids) this.root.remove(c);
    this.clear();
    this.root.add(car);
    this.vehicle = {root: car, paint: ['#paint'], colour: null};
    this.dress(car);
    this.filter(car);
    if (paint != null) this.setPaint(Array.isArray(paint) ? '#' + new THREE.Color().setRGB(...paint, THREE.LinearSRGBColorSpace).getHexString() : paint, false);
    if (view) {
      this.controls.target.copy(view.t); this.camera.position.copy(view.p); this.home = view.home; this.controls.update();
    } else this.frame();
    this.stage();
    this.findSirens();
    this.tick();
    for (const c of oldKids) disposeTree(c);
    return car;
  }
  async loadHQ({body, pieces = [], hidden = [], paint = null, look = null, extras = [], extrasRef = []} = {}, {onProgress, signal, keepView = false, wide = false} = {}) {
    if (!body) throw new ModelError('none');
    const srcs = [body, ...pieces.map(p => p.src)];
    const got = new Array(srcs.length).fill(0), total = srcs.reduce((a, s) => a + (s.size || 0), 0);
    const objs = new Array(srcs.length);
    let next = 0;
    const worker = async () => {
      while (next < srcs.length) {
        const i = next++;
        try { objs[i] = await this.openKept(srcs[i], {signal, onProgress: g => { got[i] = g; onProgress?.(got.reduce((a, b) => a + b, 0), total); }}); }
        catch (e) { if (!i || e?.name === 'AbortError') throw e; objs[i] = null; }
        if (signal?.aborted) throw new DOMException('aborted', 'AbortError');
      }
    };
    try { await Promise.all(Array.from({length: Math.min(6, srcs.length)}, worker)); }
    catch (e) { for (const o of objs) if (o) disposeTree(o); throw e; }
    objs.forEach((o, i) => { const m = o && /^mm-hq\/([^/?#]+\.glb)$/.exec(String(srcs[i]?.url || '')); if (m) o.userData.mmFile = m[1]; });
    for (let i = 0; i < pieces.length; i++) {
      const p = pieces[i], o = objs[i + 1];
      if (!p.skin || !o) continue;
      let sk = null;
      try { sk = await this.openKept(p.skin, {signal}); }
      catch (e) { if (e?.name === 'AbortError') { for (const x of objs) if (x) disposeTree(x); throw e; } }
      const from = new Map();
      sk?.traverse(x => { if (x.isMesh) for (const m of [].concat(x.material)) if (m?.name && !from.has(m.name) && Object.values(m).some(v => v && v.isTexture)) from.set(m.name, m); });
      let put = 0;
      o.traverse(x => { if (x.isMesh) for (const m of [].concat(x.material)) { const s = from.get(m?.name); if (!s) continue; for (const [k, v] of Object.entries(s)) if (v && v.isTexture) m[k] = v; m.needsUpdate = true; put++; } });
      if (sk) disposeTree(sk);
      if (!put) { disposeTree(o); objs[i + 1] = null; }
      if (signal?.aborted) { for (const x of objs) if (x) disposeTree(x); throw new DOMException('aborted', 'AbortError'); }
    }
    const car = new THREE.Group(), b = objs[0];
    car.name = 'vehicle';
    b.userData.sgRole = 'body';
    car.add(b);
    const nodes = new Map();
    b.traverse(o => { if (o.name && !nodes.has(o.name)) nodes.set(o.name, o); });
    const order = pieces.map((p, i) => i).sort((x, y) => (pieces[x].parentMount ? 1 : 0) - (pieces[y].parentMount ? 1 : 0));
    const sane = n => THREE.PropertyBinding.sanitizeNodeName(String(n || ''));
    const onBody = i => !!nodes.get(sane(pieces[i].mount));
    const altKey = p => `${p.asset || ''}|${p.from || ''}|${p.grp || ''}`;
    const placed = new Set(pieces.map((p, i) => (onBody(i) ? altKey(p) : null)).filter(Boolean));
    const fitted = [];
    const inParts = (name, self) => { for (const f of fitted) if (f !== self) { const n = f.getObjectByName(name); if (n && n !== f) return n; } return null; };
    order.sort((x, y) => (onBody(x) ? 0 : 1) - (onBody(y) ? 0 : 1) || (pieces[x].parentMount ? 1 : 0) - (pieces[y].parentMount ? 1 : 0));
    order.forEach(i => {
      const p = pieces[i], o = objs[i + 1];
      if (!o) return;
      o.userData.sgRole = 'part';
      if (p.asset) o.userData.mmAsset = p.asset;
      if (p.rim) o.userData.mmRim = p.rim;
      if (p.rimWord != null) o.userData.mmRimWord = p.rimWord;
      if (p.flip) o.userData.mmFlip = true;
      if (p.from) o.userData.mmHq = {from: p.from, grp: p.grp || ''};
      let at = nodes.get(THREE.PropertyBinding.sanitizeNodeName(String(p.mount || '')));
      if (p.parentMount?.assets?.length) {
        const bone = THREE.PropertyBinding.sanitizeNodeName(String(p.parentMount.bone || p.mount || ''));
        pieces.forEach((h, k) => {
          const ho = objs[k + 1];
          if (at?.userData?.mmHost || !ho || k === i || !p.parentMount.assets.some(a => h.asset === a || String(h.asset || '').startsWith(a + '_'))) return;
          const n = ho.getObjectByName(bone);
          if (n) { at = n; at.userData.mmHost = true; o.userData.mmOnHost = true; }
        });
      }
      if (Array.isArray(p.matrix) && p.matrix.length === 16) new THREE.Matrix4().fromArray(p.matrix).decompose(o.position, o.quaternion, o.scale);
      if (!at && (p.donor || p.origin || /^plate_[fr]$/.test(p.mount || ''))) at = inParts(sane(p.mount), o);
      if (!at && (p.donor || p.origin) && placed.has(altKey(p))) { disposeTree(o); objs[i + 1] = null; return; }
      if (at) { at.add(o); fitted.push(o); if (p.donor || p.origin) placed.add(altKey(p)); }
      else if (p.donor || p.origin) { (nodes.get('chassis') || b).add(o); fitted.push(o); o.userData.mmNoMount = String(p.mount || ''); }
      else { b.add(o); o.visible = false; }
    });
    const hide = new Set(hidden.map(n => THREE.PropertyBinding.sanitizeNodeName(String(n))));
    if (hide.size) b.traverse(o => { if (hide.has(o.name) && (o.userData.sgRole || '') !== 'part') o.visible = false; });
    if (look?.hideAt?.length) { const at = new Set(look.hideAt); b.traverse(o => { if (o.isMesh && at.has(o.name.split('@')[1]) && (o.userData.sgRole || '') !== 'part') o.visible = false; }); }
    if (look?.off?.length) { const off = new Set(look.off); b.traverse(o => { if (off.has(o.isMesh ? o.name.split('@')[1] : o.name)) o.visible = false; }); }
    if (look?.rimZones) await this.mmLoadRimZones(b, look, signal);
    await loadRimBend();
    if (extras.length) {
      try { await this.mmAddLooks(car, b, extras, extrasRef, signal); }
      catch (e) { if (e?.name === 'AbortError' || signal?.aborted) { disposeTree(car); throw e; } }
    }
    car.traverse(o => { if (o.isMesh) for (const m of [].concat(o.material)) if (m && /^paint_P/.test(m.name || '') && !m.name.endsWith('#paint')) m.name += '#paint'; });
    const view = keepView && this.vehicle ? {t: this.controls.target.clone(), p: this.camera.position.clone(), home: this.home} : null;
    this.setSirens(false);
    const oldKids = [...this.root.children];
    for (const c of oldKids) this.root.remove(c);
    this.clear();
    car.rotation.y = Math.PI;
    this.root.add(car);
    this.vehicle = {root: car, paint: ['#paint'], colour: null};
    this.dress(car);
    this.filter(car);
    this.mmLookState = null;
    this.mmFitRims(car);
    this.doors.adopt(car);
    this.mmSnapFit(car);
    this.mmFitWheels(car, look);
    this.mmNeon(car, look);
    if (look) this.mmApplyLook(look, false);
    else if (paint != null) this.setPaint(paint, false);
    if (view) { this.controls.target.copy(view.t); this.camera.position.copy(view.p); this.home = view.home; this.controls.update(); }
    else {
      this.resize();
      this.mmFrameHQ(car, wide);
      const t0 = this.controls.target.clone(), d0 = this.camera.position.distanceTo(t0);
      requestAnimationFrame(() => requestAnimationFrame(() => {
        if (this.vehicle?.root !== car || this.controls.target.distanceTo(t0) > 1e-4 || Math.abs(this.camera.position.distanceTo(t0) - d0) > 1e-3) return;
        this.mmFrameHQ(car, wide); this.stage(); this.render();
      }));
    }
    this.stage();
    this.findSirens();
    this.doors.scan(car); this.steer.scan(car); this.plates.scan(car);
    this.tick();
    for (const c of oldKids) disposeTree(c);
    return car;
  }
  async mmAddLooks(car, body, extras, ref, signal) {
    const files = [...ref.map(src => ({src, role: 'body'})), ...extras.filter(x => x.fit?.kind === 'part')];
    if (files.length === ref.length) return;
    const objs = [];
    try {
      for (const f of files) {
        let o = null;
        try { o = await this.openKept(f.src, {signal}); } catch (e) { if (e?.name === 'AbortError') throw e; }
        if (signal?.aborted) throw new DOMException('aborted', 'AbortError');
        objs.push(o);
      }
      const got = files.map((f, i) => i).filter(i => objs[i]);
      await this.fitForeign(got.map(i => files[i]), got.map(i => objs[i]), signal);
    } catch (e) { for (const o of objs) if (o) disposeTree(o); throw e; }
    const holder = new THREE.Group();
    holder.name = 'mm_looks';
    objs.forEach((o, i) => {
      if (!o) return;
      const x = files[i];
      o.userData.sgRole = x.fit ? 'part' : 'body'; o.userData.sgForeign = !!x.fit; o.userData.sgSiren = !!x.siren;
      if (x.fit) o.userData.mmHq = {from: x.mm?.from || '', grp: `${x.mm?.from || ''}:${parseInt(x.mm?.w || '0', 16) >>> 0}:look`};
      holder.add(o);
    });
    fitForeign(holder);
    const inPart = o => { for (let q = o; q && q !== body; q = q.parent) if (q.userData.sgRole === 'part') return true; return false; };
    body.updateMatrixWorld(true);
    body.traverse(o => { if (o.isSkinnedMesh) o.skeleton.update(); });
    const hb = new THREE.Box3(), rb = new THREE.Box3(), one = new THREE.Box3();
    body.traverse(o => { if (o.isMesh && o.geometry && this.mmShown(o, body) && !inPart(o)) { one.makeEmpty(); one.expandByObject(o, true); hb.union(one); } });
    objs.forEach((o, i) => { if (o && !files[i].fit) { rb.union(new THREE.Box3().setFromObject(o, true)); holder.remove(o); disposeTree(o); } });
    if (!hb.isEmpty() && !rb.isEmpty()) {
      const hc = hb.getCenter(new THREE.Vector3()), rc = rb.getCenter(new THREE.Vector3());
      const d = new THREE.Vector3(-hc.x - rc.x, hb.min.y - rb.min.y, -hc.z - rc.z);
      this.mmLooksOff = d.clone();
      if (d.length() > 0.25) holder.children.forEach(o => o.position.add(d));
    }
    holder.traverse(m => { if (m.isSkinnedMesh) { m.computeBoundingBox(); m.computeBoundingSphere(); } });
    holder.rotation.y = Math.PI;
    car.add(holder);
  }
  async mmFitDonor(body, pieces, objs, nodes, signal) {
    const inPart = (o, root) => { for (let q = o; q && q !== root; q = q.parent) if (q.userData.sgRole === 'part') return true; return false; };
    const boxOf = root => {
      root.updateMatrixWorld(true);
      root.traverse(o => { if (o.isSkinnedMesh) o.skeleton.update(); });
      const box = new THREE.Box3(), one = new THREE.Box3();
      root.traverse(o => { if (o.isMesh && o.geometry && !inPart(o, root)) { one.makeEmpty(); one.expandByObject(o, true); box.union(one); } });
      return box;
    };
    const groups = new Map();
    pieces.forEach((p, i) => { if (p.donor && objs[i]) { const k = p.grp || String(i); if (!groups.has(k)) groups.set(k, {p, os: []}); groups.get(k).os.push(objs[i]); } });
    const mine = boxOf(body), donors = new Map();
    for (const {p, os} of groups.values()) {
      if (!donors.has(p.donor.url)) {
        let d = null;
        try { d = await this.openKept(p.donor, {signal}); } catch (e) { if (e?.name === 'AbortError') throw e; }
        const dn = new Map();
        d?.traverse(x => { if (x.name && !dn.has(x.name)) dn.set(x.name, x); });
        donors.set(p.donor.url, d ? {box: boxOf(d), nodes: dn, root: d} : null);
      }
      const D = donors.get(p.donor.url);
      if (!D || D.box.isEmpty() || mine.isEmpty()) continue;
      const key = THREE.PropertyBinding.sanitizeNodeName(String(p.mount || ''));
      const tm = nodes.get(key), dm = D.nodes.get(key);
      body.updateMatrixWorld(true);
      const now = new THREE.Box3();
      for (const o of os) now.union(new THREE.Box3().setFromObject(o, true));
      if (now.isEmpty()) continue;
      const tw = tm ? tm.getWorldPosition(new THREE.Vector3()) : new THREE.Vector3(), dw = dm ? dm.getWorldPosition(new THREE.Vector3()) : new THREE.Vector3();
      const c = now.getCenter(new THREE.Vector3()).add(dw).sub(tw), want = new THREE.Vector3();
      for (const k of ['x', 'y', 'z']) {
        const dMin = D.box.min[k], dMax = D.box.max[k], dMid = (dMin + dMax) / 2, size = dMax - dMin || 1;
        const tMin = mine.min[k], tMax = mine.max[k];
        if (Math.abs(c[k] - dMid) < size * 0.2) want[k] = tMin + (c[k] - dMin) / size * (tMax - tMin);
        else if (c[k] > dMid) want[k] = tMax - (dMax - c[k]);
        else want[k] = tMin + (c[k] - dMin);
      }
      const dMidY = (D.box.min.y + D.box.max.y) / 2;
      if (c.y > dMidY) {
        const gapD = this.mmDown(D.root, c.x, c.z, D.box.max.y + 1, null);
        const hitT = this.mmDown(body, want.x, want.z, mine.max.y + 1, o => this.mmShown(o, body));
        if (gapD != null && hitT != null) {
          const bottom = now.min.y + dw.y - tw.y, half = c.y - bottom;
          want.y = hitT + (bottom - gapD) + half;
        }
      }
      const shift = want.sub(now.getCenter(new THREE.Vector3()));
      for (const o of os) {
        const at = o.getWorldPosition(new THREE.Vector3());
        o.position.copy(o.parent.worldToLocal(at.add(shift)));
        o.visible = true;
        o.userData.mmFitted = true;
      }
    }
    for (const D of donors.values()) if (D?.root) disposeTree(D.root);
  }
  mmDown(root, x, z, top, keep) {
    const meshes = [];
    root.traverse(o => { if (o.isMesh && (!keep || keep(o))) { for (let q = o; q && q !== root; q = q.parent) if (q.userData.sgRole === 'part') return; meshes.push(o); } });
    const ray = new THREE.Raycaster(new THREE.Vector3(x, top, z), new THREE.Vector3(0, -1, 0));
    const hit = ray.intersectObjects(meshes, false)[0];
    return hit ? hit.point.y : null;
  }
  mmShown(o, root) { for (let q = o; q && q !== root; q = q.parent) if (!q.visible) return false; return true; }
  mmFrameHQ(car, wide) {
    car.updateMatrixWorld(true);
    car.traverse(o => { if (o.isSkinnedMesh) o.skeleton.update(); });
    this.frame();
    if (wide) {
      const off = this.camera.position.clone().sub(this.controls.target).multiplyScalar(1.02);
      this.camera.position.copy(this.controls.target).add(off);
      this.controls.update();
      this.home = {target: this.controls.target.clone(), position: this.camera.position.clone()};
    }
    const far = Math.max(this.controls.maxDistance, this.home.position.distanceTo(this.home.target) * 1.6);
    this.controls.maxDistance = far;
    if (this.bd?.saved) this.bd.saved.far = far;
  }
  async mmLoadRimZones(root, look, signal) {
    const want = [];
    const zn = o => look.rimZones[o.name] ? o.name : look.rimZones[o.userData?.name] ? o.userData.name : o.name.replace(/_\d+$/, '');
    root.traverse(o => { if (o.isMesh && look.rimZones[zn(o)]) want.push(o); });
    this.mmRimFiles ||= new Map();
    for (const o of want) {
      const f = look.rimZones[zn(o)];
      if (!this.mmRimFiles.has(f)) this.mmRimFiles.set(f, fetch('mm-hq/' + f, {signal, cache: 'no-cache'}).then(r => r.ok ? r.json() : null).catch(() => null));
      const d = await this.mmRimFiles.get(f);
      if (signal?.aborted) throw new DOMException('aborted', 'AbortError');
      const b64 = d?.meshes?.[zn(o)];
      if (!b64) continue;
      const bin = atob(b64), z = new Uint8Array(bin.length);
      for (let i = 0; i < bin.length; i++) z[i] = bin.charCodeAt(i);
      if (z.length !== o.geometry.getAttribute('position').count) continue;
      let rw = look.rim;
      for (let q = o; q; q = q.parent) if (q.userData?.mmRimWord != null) { rw = q.userData.mmRimWord; break; }
      const pick = d.byComponent?.[String(rw)] ?? 0;
      o.userData.mmRimZ = z;
      o.userData.mmRimRegions = (d.regions || [])[pick] || (d.regions || [])[0] || {};
    }
  }
  mmSnapFit(car) {
    const nodes = [];
    car.traverse(o => nodes.push([o, o.position.clone(), o.quaternion.clone(), o.scale.clone(), o.matrix.clone(), o.matrixAutoUpdate]));
    this.mmFitSnap = {car, nodes};
  }
  mmRefit(look) {
    const S = this.mmFitSnap, car = this.vehicle?.root;
    if (!S || S.car !== car || !look) return false;
    // The paint sits on the shape shown now (a bent rim is a copy): the clean shape takes it along, or it would come back black.
    car.traverse(o => { const g = o.userData.mmGeo0; if (g && o.geometry !== g) for (const k of ['color', 'mmFin', 'mmFx', 'mmSpec', 'mmDec', 'mmUv']) { const a = o.geometry.getAttribute(k); if (a) g.setAttribute(k, a); } });
    for (const [o, p, q, sc, m, auto] of S.nodes) { o.position.copy(p); o.quaternion.copy(q); o.scale.copy(sc); o.matrix.copy(m); o.matrixAutoUpdate = auto; }
    car.traverse(o => { const g = o.userData.mmGeo0; if (g && o.geometry !== g) { o.geometry.dispose(); o.geometry = g; } });
    car.updateMatrixWorld(true);
    this.mmFitWheels(car, look);
    if (this.mmLookState) this.mmLookState = {...this.mmLookState, fit: look.fit, fx: look.fx, sink: look.sink, size: look.size, tracked: look.tracked};
    this.render();
    return true;
  }
  mmRelook(look) {
    if (!this.vehicle?.root || !look) return;
    this.mmApplyLook(look, true);
  }
  mmApplyLook(look, draw = true) {
    const car = this.vehicle?.root;
    if (!car || !look) return;
    this.mmLookState = look;
    this.mmLookRoot = car;
    const LAYER = {P: '7ed76b9f', S: '4c440679', T: 'a16130b6', Q: '70decfae', V: '13c5157c'};
    const lin = {}, colOf = k => {
      if (!k) return null;
      if (!(k in lin)) { const h = look.colours[k]; lin[k] = /^[0-9a-f]{6}$/i.test(h || '') ? new THREE.Color('#' + h) : null; }
      return lin[k];
    };
    const slin = {}, specOf = k => {
      if (!k || !look.specs) return null;
      if (!(k in slin)) { const h = look.specs[k]; slin[k] = /^[0-9a-f]{6}$/i.test(h || '') ? new THREE.Color('#' + h) : null; }
      return slin[k];
    };
    const inv = {};
    const zonesOf = asset => {
      if (!asset || !look.partZones?.[asset]) return look.zones;
      if (!inv[asset]) { inv[asset] = {...look.zones}; for (const [r, zs] of Object.entries(look.partZones[asset])) for (const z of zs) inv[asset][z] = r; }
      return inv[asset];
    };
    const dec = (look.decals || []).find(x => x?.asset && Array.isArray(x.layout));
    const decZones = new Set(dec ? dec.layout[6] || [] : []);
    if (dec && this.mmDecUrl !== dec.asset) {
      this.mmDecUrl = dec.asset;
      this.mmDecTex?.dispose();
      this.mmDecTex = new THREE.TextureLoader().load('mm-hq/' + dec.asset, () => this.render());
      this.mmDecTex.flipY = false;
      this.mmDecTex.colorSpace = THREE.SRGBColorSpace;
    }
    const decXf = dec ? [Number(dec.layout[1]) || 1, Number(dec.layout[2]) || 1, Number(dec.layout[3]) || 0, Number(dec.layout[4]) || 0] : [1, 1, 0, 0];
    car.traverse(o => {
      if (!o.isMesh || !o.geometry) return;
      let asset = null, role = '';
      for (let p = o; p; p = p.parent) { asset ||= p.userData.mmAsset || null; role ||= p.userData.sgRole || ''; }
      const mats = [].concat(o.material);
      const layerOf = m => { const x = /^paint_([pstqv])/i.exec(matName(m)); return x ? LAYER[x[1].toUpperCase()] : null; };
      const meshLayer = LAYER[look.meshPaint?.[o.name]] || null;
      const meshKey = (role === 'body' && look.meshKeys?.[o.name.split('@')[1] || '']) || null;
      const z = o.geometry.getAttribute('_color_24'), zw = z?.itemSize === 4;
      let bp = null;
      if (look.bonePaint) for (let q = o; q && !bp; q = q.parent) { const b = String(q.name || '').split('@')[1]; if (b) bp = look.bonePaint[b] || look.bonePaint[b.replace(/_\d+$/, '')] || null; if (b) break; }
      const rz = o.userData.mmRimZ, rimKey = rz ? new Array(256).fill('1') : null;
      if (rz) {
        const best = new Array(256).fill(Infinity);
        for (const [r, zs] of Object.entries(o.userData.mmRimRegions || {})) {
          const k = look.regions[r];
          if (k == null) continue;
          for (const zi of zs) if (zs.length < best[zi]) { best[zi] = zs.length; rimKey[zi] = k; }
        }
      }
      if (!z && !rz && mats.some(m => /^rim/.test(matName(m))) && colOf('1')) {
        for (const m of mats) if (m?.isMeshStandardMaterial && /^rim/.test(matName(m))) { m.color.copy(colOf('1')); m.metalness = 0.35; m.roughness = 0.28; m.needsUpdate = true; }
        return;
      }
      if (!z && !rz && !mats.some(layerOf) && !meshLayer) return;
      if (!o.userData.mmOwnGeo) { o.geometry = o.geometry.clone(); o.userData.mmOwnGeo = true; }
      const g = o.geometry, n = g.getAttribute('position').count;
      const groups = g.groups.length ? g.groups : [{start: 0, count: g.index ? g.index.count : n, materialIndex: 0}];
      const vm = new Int16Array(n).fill(0);
      if (g.groups.length) for (const gr of groups) for (let i = gr.start; i < gr.start + gr.count; i++) vm[g.index ? g.index.getX(i) : i] = gr.materialIndex || 0;
      const zones = zonesOf(asset);
      const cols = new Float32Array(n * 3), fin = new Float32Array(n * 3), decw = new Float32Array(n), fxs = new Float32Array(n * 4), spc = new Float32Array(n * 3);
      for (const m of mats) if (m && !m.userData.mmBase) m.userData.mmBase = m.color ? m.color.clone() : new THREE.Color(1, 1, 1);
      for (let i = 0; i < n; i++) {
        const m = mats[vm[i]] || mats[0];
        let key = null;
        if (rz) key = rimKey[rz[i]];
        else if (z) {
          const zi = Math.round((zw ? z.getW(i) : z.getZ(i)) * 255), region = zones[zi];
          key = region ? look.regions[region] ?? null : meshKey;
          if (role === 'body' && decZones.has(zi)) decw[i] = 1;
        }
        if (key == null) key = layerOf(m) || meshLayer;
        if (bp && key === LAYER.P) key = bp;
        let c = colOf(key) || colOf(look.regions[key]);
        if (!c) c = layerOf(m) ? colOf(layerOf(m)) : null;
        c ||= m?.userData.mmBase || new THREE.Color(1, 1, 1);
        cols[i * 3] = c.r; cols[i * 3 + 1] = c.g; cols[i * 3 + 2] = c.b;
        const f = look.finishes?.[key];
        fin[i * 3] = Array.isArray(f) && Number.isFinite(f[0]) ? f[0] : -1;
        fin[i * 3 + 1] = Array.isArray(f) && Number.isFinite(f[1]) ? f[1] : -1;
        fin[i * 3 + 2] = Array.isArray(f) && Number.isFinite(f[2]) ? f[2] : 0;
        const cf = look.coats?.[key], sp = specOf(key);
        fxs[i * 4] = Array.isArray(cf) ? cf[0] : -1; fxs[i * 4 + 1] = Array.isArray(cf) ? cf[1] : 0; fxs[i * 4 + 2] = Array.isArray(cf) ? cf[2] : 0; fxs[i * 4 + 3] = Array.isArray(cf) ? cf[3] : 0;
        spc[i * 3] = sp ? sp.r : -1; spc[i * 3 + 1] = sp ? sp.g : 0; spc[i * 3 + 2] = sp ? sp.b : 0;
      }
      g.setAttribute('color', new THREE.BufferAttribute(cols, 3));
      g.setAttribute('mmFin', new THREE.BufferAttribute(fin, 3));
      g.setAttribute('mmFx', new THREE.BufferAttribute(fxs, 4));
      g.setAttribute('mmSpec', new THREE.BufferAttribute(spc, 3));
      g.setAttribute('mmDec', new THREE.BufferAttribute(decw, 1));
      const uvd = g.getAttribute('uv2') || g.getAttribute('uv1') || g.getAttribute('uv');
      g.setAttribute('mmUv', uvd || new THREE.BufferAttribute(new Float32Array(n * 2), 2));
      for (const m of mats) {
        if (!m || !m.isMeshStandardMaterial) continue;
        m.vertexColors = true;
        m.color?.setRGB(1, 1, 1);
        const U = m.userData.mmU ||= {mmDecTex: {value: null}, mmDecOn: {value: 0}, mmDecXf: {value: new THREE.Vector4(1, 1, 0, 0)}};
        U.mmDecTex.value = dec ? this.mmDecTex : null;
        U.mmDecOn.value = dec && uvd ? 1 : 0;
        U.mmDecXf.value.set(...decXf);
        if (!m.userData.mmFinPatched) {
          const prev = m.onBeforeCompile, prevKey = m.customProgramCacheKey?.bind(m);
          m.onBeforeCompile = (sh, r) => {
            prev?.call(m, sh, r);
            Object.assign(sh.uniforms, U);
            sh.vertexShader = 'attribute vec3 mmFin;\nattribute vec4 mmFx;\nattribute vec3 mmSpec;\nattribute float mmDec;\nattribute vec2 mmUv;\nvarying vec4 vMmFx;\nvarying vec3 vMmSpec;\nvarying vec3 vMmFin;\nvarying float vMmDec;\nvarying vec2 vMmUv;\nvarying vec3 vMmPos;\nvarying vec3 vMmNrm;\n'
              + sh.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\nvMmFin = mmFin; vMmFx = mmFx; vMmSpec = mmSpec; vMmDec = mmDec; vMmUv = mmUv; vMmPos = position; vMmNrm = normal;');
            sh.fragmentShader = 'varying vec3 vMmFin;\nvarying vec4 vMmFx;\nvarying vec3 vMmSpec;\nvarying float vMmDec;\nvarying vec2 vMmUv;\nvarying vec3 vMmPos;\nvarying vec3 vMmNrm;\nuniform sampler2D mmDecTex;\nuniform float mmDecOn;\nuniform vec4 mmDecXf;\nfloat mmCarb = -1.0;\n' + sh.fragmentShader
              .replace('#include <color_fragment>', '#include <color_fragment>\nif (mmDecOn > 0.5 && vMmDec > 0.5) { vec4 dl = texture2D(mmDecTex, vMmUv * mmDecXf.xy + mmDecXf.zw); diffuseColor.rgb = mix(diffuseColor.rgb, dl.rgb, dl.a); }\n' + MM_CARBON)
              .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\nif (vMmFin.x >= 0.0) roughnessFactor = vMmFin.x;\nif (mmCarb >= 0.0) roughnessFactor = clamp(roughnessFactor + (0.4 - mmCarb) * 0.14, 0.05, 1.0);')
              .replace('#include <metalnessmap_fragment>', '#include <metalnessmap_fragment>\nif (vMmFin.y >= 0.0) metalnessFactor = vMmFin.y;')
              .replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\n' + MM_FLAKE)
              .replace('#include <lights_physical_fragment>', '#include <lights_physical_fragment>\n' + MM_COAT);
          };
          m.customProgramCacheKey = () => (prevKey ? prevKey() : '') + '|mm-fin6';
          m.userData.mmFinPatched = true;
        }
        m.needsUpdate = true;
      }
    });
    this.mmTints();
    this.mmSurf();
    this.mmPrints();
    if (draw) this.render();
  }
  mmSurf() {
    const car = this.vehicle?.root;
    if (!car) return;
    const s = (this.mmLookRoot === car && this.mmLookState?.surf) || null, cache = (this.mmSurfTex ||= new Map());
    const tex = (file, like) => {
      if (!/^surface_[0-9a-f]{16}_[0-9a-f]{8}\.webp$/.test(file || '')) return null;
      if (!cache.has(file)) {
        const t = new THREE.TextureLoader().load('mm-hq/' + file, () => this.render(), undefined, () => { cache.set(file, null); this.mmSurf(); this.render(); });
        t.flipY = false; t.wrapS = t.wrapT = THREE.RepeatWrapping; t.colorSpace = THREE.NoColorSpace; t.anisotropy = 8;
        if (like) { t.repeat.copy(like.repeat); t.offset.copy(like.offset); t.channel = like.channel; }
        cache.set(file, t);
      }
      return cache.get(file);
    };
    car.traverse(o => {
      if (!o.isMesh) return;
      let kind = /^(sidewall|tread|rubber)/.exec(o.name.split('@')[1] || '')?.[1];
      if (kind === 'rubber') {   // some tyre models have no tread piece: their rubber is the tread, laid out like the sidewall
        const near = o.parent?.children || [], wall = near.find(q => q.isMesh && /@sidewall/.test(q.name));
        if (near.some(q => /@tread/.test(q.name)) || !wall || !/^tyre_/.test(o.name)) return;
        const like = [].concat(wall.material)[0], src = like?.userData.mmSurf0 || like?.normalMap;
        for (const m of [].concat(o.material)) if (m && src && m.userData.mmSurf0 === undefined) { m.userData.mmSurf0 = null; m.userData.mmSurfLike = src; m.normalScale?.copy(like.normalScale); }
        kind = 'tread';
      }
      if (!kind) return;
      let p = o, rear = false;
      while (p && p !== car) { const m = /^wheel_[lr]([frm])/.exec(p.name || ''); if (m) { rear = m[1] !== 'f'; break; } p = p.parent; }
      const file = (rear && s?.['rear_' + kind]) || s?.[kind] || null;
      for (const m of [].concat(o.material)) {
        if (!m || matName(m) !== 'tyre' || (!m.normalMap && !m.userData.mmSurf0 && !m.userData.mmSurfLike)) continue;
        if (m.userData.mmSurf0 === undefined) m.userData.mmSurf0 = m.normalMap;
        const want = (file && tex(file, m.userData.mmSurf0 || m.userData.mmSurfLike)) || m.userData.mmSurf0;
        if (m.normalMap !== want) { m.normalMap = want; m.needsUpdate = true; }
      }
    });
  }
  async mmLiveryCover(items) {
    const car = this.vehicle?.root;
    if (!car || !Array.isArray(items)) return null;
    const meshes = [];
    let tyres = false, total = 0;
    car.traverse(o => {
      if (!o.isMesh || !o.geometry || o.userData.mmPrint) return;
      let role = '', wheel = false;
      for (let q = o; q && q !== car; q = q.parent) { role ||= q.userData.sgRole || ''; if (/^wheel_[lr][frm]/.test(q.name || '')) wheel = true; }
      if (role === 'decal') return;
      const mats = [].concat(o.material);
      if (mats.some(m => matName(m) === 'tyre')) { tyres = true; return; }
      if (wheel) return;
      const g = o.geometry, n = g.getAttribute('position')?.count || 0;
      if (!n) return;
      meshes.push({g, n, body: role === 'body', glass: mats.some(m => matName(m) === 'glass')});
      total += n;
    });
    if (!total) return null;
    const step = Math.max(1, Math.floor(total / 6000));
    const zoneOf = (a, ch) => {
      if (!a) return null;
      const f = a.normalized ? 255 : 1, get = ch === 'w' ? (a.itemSize === 4 ? i => a.getW(i) : i => a.getZ(i)) : i => a.getX(i);
      const z = new Uint8Array(a.count);
      for (let i = 0; i < a.count; i++) z[i] = Math.round(get(i) * f);
      return z;
    };
    for (const m of meshes) {
      const c24 = m.g.getAttribute('_color_24'), c25 = m.g.getAttribute('_color_25');
      m.zd = m.body ? zoneOf(c24, 'w') : null;
      m.zp = m.glass ? (c24?.itemSize === 4 ? zoneOf(c24, 'x') : null) : (c25?.itemSize === 4 ? zoneOf(c25, 'w') : null);
      m.uv = [m.g.getAttribute('uv'), m.g.getAttribute('uv1'), m.g.getAttribute('uv2'), m.g.getAttribute('uv3')];
    }
    const N = meshes.reduce((n, m) => n + Math.ceil(m.n / step), 0);
    const pics = this.mmCoverPics ||= new Map();
    const pic = file => {
      if (!/^[a-z0-9_]+\.(webp|png)$/.test(file || '')) return Promise.resolve(null);
      if (!pics.has(file)) pics.set(file, new Promise(done => {
        const im = new Image();
        im.onload = () => {
          try {
            const c = document.createElement('canvas'); c.width = c.height = 64;
            const x = c.getContext('2d', {willReadFrequently: true});
            x.drawImage(im, 0, 0, 64, 64);
            done(x.getImageData(0, 0, 64, 64).data);
          } catch { done(null); }
        };
        im.onerror = () => done(null);
        im.src = 'mm-hq/' + file;
      }));
      return pics.get(file);
    };
    const at = (px, u, v) => (Math.min(63, Math.max(0, Math.floor(v * 64))) * 64 + Math.min(63, Math.max(0, Math.floor(u * 64)))) * 4;
    const out = {};
    for (const it of items) {
      if (car !== this.vehicle?.root) return null;
      let hit = 0, tyre = 0;
      if (it.d) {
        const px = await pic(it.d.asset), Z = new Set(it.d.z || []), [sx, sy, ox, oy] = it.d.xf || [1, 1, 0, 0];
        if (px) for (const m of meshes) {
          const uv = m.uv[2] || m.uv[1] || m.uv[0];
          if (!m.zd || !uv) continue;
          for (let i = 0; i < m.n; i += step) if (Z.has(m.zd[i]) && px[at(px, uv.getX(i) * sx + ox, uv.getY(i) * sy + oy) + 3] > 40) hit++;
        }
      } else {
        const seen = new Map();
        for (const p of it.p || []) {
          if (!Array.isArray(p.m) || p.m.length !== 5 || p.on !== 'b') continue;
          const sign = !p.uv && (p.z || []).length > 0 && p.z.every(z => z >= 216 && z <= 227) && p.m[0] === 1 && p.m[1] === 1 && !p.m[2] && !p.m[3] && !p.m[4];
          if (sign && tyres) tyre = 1;
          const px = await pic(p.img);
          if (!px) continue;
          const xf = mmPrintXf(...p.m), Z = new Set(p.z || []), on = p.k ? (j => px[j + 3] > 40) : (j => Math.max(p.t?.[0] ? px[j] * p.t[0][1] : 0, p.t?.[1] ? px[j + 1] * p.t[1][1] : 0, p.t?.[2] ? px[j + 2] * p.t[2][1] : 0) > 40);
          meshes.forEach((m, mi) => {
            const uv = m.uv[p.uv || 0];
            if (!m.zp || !uv || uv.itemSize !== 2) return;
            for (let i = 0; i < m.n; i += step) {
              if (!Z.has(m.zp[i])) continue;
              const u = uv.getX(i), v = uv.getY(i), qx = xf[0] * u + xf[1] * v + xf[2], qy = xf[3] * u + xf[4] * v + xf[5];
              if (qx < 0 || qx >= 1 || qy < 0 || qy >= 1 || !on(at(px, qx, qy))) continue;
              const k = mi * 1e7 + i;
              if (!seen.has(k)) { seen.set(k, 1); hit++; }
            }
          });
        }
      }
      out[it.id] = [N ? hit / N : 0, tyre];
    }
    return out;
  }
  mmPrints() {
    const car = this.vehicle?.root;
    if (!car) return;
    const list = (this.mmLookRoot === car && this.mmLookState?.prints) || [], key = JSON.stringify(list);
    if (car.userData.mmPrKey === key) return;
    for (const o of car.userData.mmPrMeshes || []) { o.parent?.remove(o); o.geometry.dispose(); o.material.dispose(); }
    car.userData.mmPrKey = key;
    car.userData.mmPrMeshes = [];
    if (!list.length) return;
    const isSign = p => p.on === 'b' && !p.uv && (p.z || []).length > 0 && p.z.every(z => z >= 216 && z <= 227)
      && p.m[0] === 1 && p.m[1] === 1 && !p.m[2] && !p.m[3] && !p.m[4];
    const tzWant = !!this.mmLookState?.tyreZones && list.some(p => p.on === 't' || (Array.isArray(p.m) && p.m.length === 5 && isSign(p)));
    if (tzWant && this.mmTzFiles === undefined) {
      if (!this.mmTzLoad) {
        this.mmTzLoad = fetch('mm-hq/tyrezones.json', {cache: 'no-store'}).then(r => (r.ok ? r.json() : null)).catch(() => null).then(j => {
          this.mmTzFiles = j && j.v === 1 && j.files && typeof j.files === 'object' ? j.files : null;
          const c = this.vehicle?.root;
          if (c) { c.userData.mmPrKey = null; this.mmPrints(); this.render(); }
        });
      }
      car.userData.mmPrKey = key + '|tz';
      return;
    }
    const tzFiles = tzWant ? this.mmTzFiles : null;
    const TZ = {sidewall: 227, tread: 226, rubber: 63}, meshes = [];
    car.traverse(o => {
      if (!o.isMesh || !o.geometry || o.userData.mmPrint) return;
      let role = '', wheel = false;
      for (let q = o; q && q !== car; q = q.parent) { role ||= q.userData.sgRole || ''; if (/^wheel_[lr][frm]/.test(q.name || '')) wheel = true; }
      if (role === 'decal') return;
      const mats = [].concat(o.material);
      const tyre = mats.some(m => matName(m) === 'tyre');
      meshes.push({o, wheel, tyre, glass: mats.some(m => matName(m) === 'glass'), kind: /^(sidewall|tread|rubber)/.exec(o.name.split('@')[1] || '')?.[1] || null, m0: mats[0],
        tz: tyre && tzFiles ? this.mmTyreZonesOf(o, car, tzFiles) : null});
    });
    const zc = this.mmPrZones ||= new WeakMap();
    const zonesOf = (g, glass) => {
      let e = zc.get(g);
      if (!e) zc.set(g, e = {});
      const k = glass ? 'g' : 'b';
      if (!(k in e)) {
        const a = g.getAttribute(glass ? '_color_24' : '_color_25');
        if (!a || a.itemSize !== 4) e[k] = null;
        else {
          const z = new Uint8Array(a.count), f = a.normalized ? 255 : 1;
          for (let i = 0; i < a.count; i++) z[i] = Math.round((glass ? a.getX(i) : a.getW(i)) * f);
          e[k] = z;
        }
      }
      return e[k];
    };
    list.forEach((p, pi) => {
      const tex = this.mmPrTexOf(p.img, p.k);
      if (!tex || !Array.isArray(p.m) || p.m.length !== 5) return;
      const xf = mmPrintXf(...p.m);
      const tint = [0, 1, 2].map(i => {
        const x = p.t?.[i], c = x && /^[0-9a-f]{6}$/i.test(x[0] || '') ? new THREE.Color('#' + x[0]) : null;
        return new THREE.Vector4(c ? c.r : 0, c ? c.g : 0, c ? c.b : 0, c ? Math.min(1, Math.max(0, +x[1] || 0)) : 0);
      });
      const sign = isSign(p);
      for (const {o, wheel, tyre, glass, kind, m0, tz} of meshes) {
        let zone = null, zs = p.z;
        if (p.on === 't' && tyre && tz) zone = tz;
        else if (p.on === 't') { if (!tyre || !kind || !(p.z || []).includes(TZ[kind])) continue; }
        else if (sign && tyre && tz) { zone = tz; zs = [227]; }
        else if (sign && tyre) { if (kind !== 'sidewall') continue; }
        else {
          if (wheel || tyre) continue;
          zone = zonesOf(o.geometry, glass);
          if (!zone) continue;
        }
        const g0 = o.geometry, uv = g0.getAttribute(p.uv ? 'uv' + p.uv : 'uv');
        if (!uv || uv.itemSize !== 2) continue;
        const tris = mmPrintTris(g0.index ? g0.index.array : null, g0.getAttribute('position').count, zone ? (i => zone[i]) : null, uv, zs, ...p.m);
        if (!tris.length) continue;
        const g = new THREE.BufferGeometry();
        const d0 = g.dispose.bind(g);
        g.dispose = () => { for (const k of Object.keys(g.attributes)) g.deleteAttribute(k); d0(); };
        for (const a of ['position', 'normal', 'skinIndex', 'skinWeight']) { const x = g0.getAttribute(a); if (x) g.setAttribute(a, x); }
        g.setAttribute('mmPrUv', uv);
        g.setIndex(tris);
        if (g0.boundingSphere) g.boundingSphere = g0.boundingSphere.clone();
        const mat = new THREE.MeshStandardMaterial({color: 0xffffff, roughness: Number.isFinite(m0?.roughness) ? m0.roughness : 0.5, metalness: Number.isFinite(m0?.metalness) ? m0.metalness : 0,
          side: m0?.side ?? THREE.FrontSide, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2,
          blending: THREE.CustomBlending, blendSrc: THREE.SrcAlphaFactor, blendDst: THREE.OneMinusSrcAlphaFactor, blendSrcAlpha: THREE.OneFactor, blendDstAlpha: THREE.OneMinusSrcAlphaFactor});
        mat.name = 'mm_print';
        const U = {mmPrTex: {value: tex}, mmPrXf: {value: new THREE.Matrix3().set(...xf, 0, 0, 1)}, mmPrKind: {value: p.k ? 1 : 0}, mmPrT: {value: tint}};
        mat.onBeforeCompile = sh => {
          Object.assign(sh.uniforms, U);
          sh.vertexShader = 'attribute vec2 mmPrUv;\nvarying vec2 vMmPrUv;\n' + sh.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\nvMmPrUv = mmPrUv;');
          sh.fragmentShader = 'uniform sampler2D mmPrTex;\nuniform mat3 mmPrXf;\nuniform float mmPrKind;\nuniform vec4 mmPrT[3];\nvarying vec2 vMmPrUv;\n'
            + sh.fragmentShader.replace('#include <map_fragment>', MM_PRINT_FRAG);
        };
        mat.customProgramCacheKey = () => 'mm-print-1';
        const x = o.isSkinnedMesh ? new THREE.SkinnedMesh(g, mat) : new THREE.Mesh(g, mat);
        if (o.isSkinnedMesh) { x.bind(o.skeleton, o.bindMatrix); x.bindMode = o.bindMode; }
        x.name = 'mm_print';
        x.userData.mmPrint = true;
        x.renderOrder = (glass ? 30 : 8) + 0.01 * pi;
        x.frustumCulled = o.frustumCulled;
        x.receiveShadow = o.receiveShadow;
        x.castShadow = false;
        o.add(x);
        car.userData.mmPrMeshes.push(x);
      }
    });
  }
  mmTyreZonesOf(o, car, files) {
    let file = null;
    for (let q = o; q && !file; q = q === car ? null : q.parent) file = q.userData.mmFile || null;
    const per = file && files[file];
    if (!per) return null;
    const g = o.geometry, zc = this.mmPrZones ||= new WeakMap();
    let e = zc.get(g);
    if (!e) zc.set(g, e = {});
    if (!('t' in e)) {
      const nm = [o.userData.name, o.name, o.name.replace(/_\d+$/, '')].find(n => n && typeof per[n] === 'string');
      let z = null;
      if (nm) {
        try {
          const bin = atob(per[nm]);
          z = new Uint8Array(bin.length);
          for (let i = 0; i < bin.length; i++) z[i] = bin.charCodeAt(i);
        } catch { z = null; }
      }
      e.t = z && z.length === g.getAttribute('position')?.count ? z : null;
    }
    return e.t;
  }
  mmPrTexOf(file, kind) {
    if (!/^(tyremask|airprint)_[0-9a-f]{16}\.png$/.test(file || '')) return null;
    const cache = this.mmPrTex ||= new Map(), k = file + (kind ? '|c' : '|m');
    if (!cache.has(k)) {
      const t = new THREE.TextureLoader().load('mm-hq/' + file, () => this.render(), undefined, () => { cache.set(k, null); });
      t.flipY = false;
      t.wrapS = t.wrapT = THREE.ClampToEdgeWrapping;
      t.colorSpace = kind ? THREE.SRGBColorSpace : THREE.NoColorSpace;
      t.anisotropy = 8;
      cache.set(k, t);
    }
    return cache.get(k);
  }
  mmTints() {
    const car = this.vehicle?.root;
    if (!car) return;
    const t = (this.mmLookRoot === car && this.mmLookState?.tints) || null;
    const frac = h => (/^[0-9a-f]{6}$/i.test(h || '') ? [0, 2, 4].map(i => parseInt(h.slice(i, i + 2), 16) / 255) : null);
    car.traverse(o => {
      if (!o.isMesh) return;
      const kind = mmTintKind(o.name) || mmTintKind(o.parent?.name);
      if (!kind) return;
      const T = frac(t?.[kind]);
      for (const m of [].concat(o.material)) {
        if (!m?.color) continue;
        const g = m.userData.sgGlass, lamp = !g && kind.length === 2 && 'li'.includes(kind[0]) && /^light_/.test(matName(m));
        if (!g && !lamp) continue;
        const b0 = m.userData.mmTint0;
        if (!T) {
          if (!b0) continue;
          m.color.copy(b0.color); m.opacity = b0.opacity; if (b0.emissive) m.emissive.copy(b0.emissive);
          m.blending = THREE.NormalBlending; m.userData.mmTinted = false; m.needsUpdate = true;
          continue;
        }
        const b = b0 || (m.userData.mmTint0 = {color: m.color.clone(), opacity: g ? g.opacity : m.opacity, emissive: m.emissive ? (m.userData.mmBulb0?.e || m.emissive).clone() : null});
        if (g) {
          const clear = 1 - b.opacity;
          Object.assign(m, {blending: THREE.CustomBlending, blendEquation: THREE.AddEquation, blendSrc: THREE.SrcAlphaFactor, blendDst: THREE.ConstantColorFactor,
            blendSrcAlpha: THREE.OneFactor, blendDstAlpha: THREE.OneMinusSrcAlphaFactor});
          m.blendColor.setRGB(clear * T[0], clear * T[1], clear * T[2]);
          m.opacity = 1 - clear * (T[0] + T[1] + T[2]) / 3;
        } else {
          m.color.copy(b.color); m.color.r *= T[0]; m.color.g *= T[1]; m.color.b *= T[2];
          if (b.emissive) { m.emissive.copy(b.emissive); m.emissive.r *= T[0]; m.emissive.g *= T[1]; m.emissive.b *= T[2]; }
        }
        m.userData.mmTinted = true;
        m.needsUpdate = true;
      }
    });
    const bulb = /^[0-9a-f]{6}$/i.test(t?.bulb || '') ? t.bulb : null, film = frac(t?.lf) || [1, 1, 1];
    car.traverse(o => {
      if (!o.isMesh || !/^headlight(?!case)/.test(o.name.split('@')[1] || '')) return;
      for (const m of [].concat(o.material)) {
        const lens = matName(m) === 'lamp_lens';
        if (!m?.emissive || (!lens && matName(m) !== 'light_head')) continue;
        const b0 = m.userData.mmBulb0 || (bulb ? (m.userData.mmBulb0 = {e: m.emissive.clone(), i: m.emissiveIntensity}) : null);
        if (!b0) continue;
        if (bulb) { m.emissive.setHex(parseInt(bulb, 16)); m.emissive.r *= film[0]; m.emissive.g *= film[1]; m.emissive.b *= film[2]; m.emissiveIntensity = lens ? 0.5 : 6; }
        else { m.emissive.copy(b0.e); m.emissiveIntensity = b0.i; delete m.userData.mmBulb0; }
        m.needsUpdate = true;
      }
    });
  }
  mmNeon(car, look) {
    const n = look?.tints?.neon;
    car.userData.mmNeon = null;
    if (!n) return;
    car.updateMatrixWorld(true);
    const at = name => { let b = null; car.traverse(o => { if (!b && o.name === name) b = o; }); return b ? car.worldToLocal(b.getWorldPosition(new THREE.Vector3())) : null; };
    const pl = at('neon_l'), pr = at('neon_r'), pf = at('neon_f'), pb = at('neon_b');
    const len = pf && pb ? Math.abs(pf.z - pb.z) : 3.8, wid = pl && pr ? Math.abs(pl.x - pr.x) : 1.3;
    const lamps = [];
    for (const [p, col, along, L] of [[pl, n.side, 'z', len * 0.5], [pr, n.side, 'z', len * 0.5], [pf, n.front, 'x', wid * 0.75], [pb, n.back, 'x', wid * 0.75]]) {
      if (p && /^[0-9a-f]{6}$/i.test(col || '')) lamps.push({p, col, along, L});
    }
    if (!lamps.length) return;
    const g = new THREE.Group();
    g.name = 'mm_neon';
    for (const t of lamps) {
      const li = new THREE.PointLight(new THREE.Color('#' + t.col), 0.35, 2.2, 2);
      li.position.copy(t.p);
      g.add(li);
    }
    car.add(g);
    car.userData.mmNeon = lamps;
  }
  mmNeonPool(car, lamps, y, c, size) {
    const seg = [], col = [];
    for (const t of lamps.slice(0, 4)) {
      const h = t.L / 2, a = t.p.clone(), b = t.p.clone();
      if (t.along === 'z') { a.z -= h; b.z += h; } else { a.x -= h; b.x += h; }
      car.localToWorld(a); car.localToWorld(b);
      seg.push(new THREE.Vector4(a.x, a.z, b.x, b.z)); col.push(new THREE.Color('#' + t.col));
    }
    while (seg.length < 4) { seg.push(new THREE.Vector4(0, 0, 0, 0)); col.push(new THREE.Color(0, 0, 0)); }
    const mat = new THREE.ShaderMaterial({uniforms: {uSeg: {value: seg}, uCol: {value: col}}, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
      vertexShader: ['varying vec2 vW;', 'void main() { vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xz; gl_Position = projectionMatrix * viewMatrix * w; }'].join('\n'),
      fragmentShader: ['uniform vec4 uSeg[4];', 'uniform vec3 uCol[4];', 'varying vec2 vW;',
        'float dseg(vec2 p, vec2 a, vec2 b) { vec2 pa = p - a, ba = b - a; float h = clamp(dot(pa, ba) / max(dot(ba, ba), 0.000001), 0.0, 1.0); return length(pa - ba * h); }',
        'void main() {', '  vec3 c = vec3(0.0);',
        '  for (int i = 0; i < 4; i++) { float d = dseg(vW, uSeg[i].xy, uSeg[i].zw); float k = 0.07 / (0.07 + d * d); c += uCol[i] * (k * k * 0.9 + k * 0.25); }',
        '  gl_FragColor = vec4(c, 1.0);', '  #include <tonemapping_fragment>', '  #include <colorspace_fragment>', '}'].join('\n')});
    const m = new THREE.Mesh(new THREE.PlaneGeometry(size.x + 5, size.z + 5), mat);
    m.rotation.x = -Math.PI / 2; m.position.set(c.x, y, c.z); m.renderOrder = 2;
    return m;
  }
  mmFaceStockRims(car, body) {
    car.updateMatrixWorld(true);
    const inv = new THREE.Matrix4().copy(body.matrixWorld).invert();
    const xOf = o => o ? new THREE.Vector3().setFromMatrixPosition(o.matrixWorld).applyMatrix4(inv).x : null;
    for (const corner of ['lf', 'rf', 'lr', 'rr', 'lm', 'rm']) {
      const r = car.getObjectByName(`wheel_${corner}_stock_rim`), other = (corner[0] === 'l' ? 'r' : 'l') + corner.slice(1);
      if (!r || r.userData.mmFaced) continue;
      const a = xOf(car.getObjectByName(`wheel_${corner}`)), b = xOf(car.getObjectByName(`wheel_${other}`));
      if (a == null || b == null || Math.abs(a - b) < 0.3) continue;
      let link = null;
      r.traverse(o => { if (!link && o.userData?.hash === '92d5b7f1' && o.userData?.bone_index === 0) link = o; });
      if (!link) continue;
      const ax = new THREE.Vector3().setFromMatrixColumn(link.matrixWorld, 0).transformDirection(inv);
      r.userData.mmFaced = true;
      if (ax.x * Math.sign(a - b) < 0) { r.rotateY(Math.PI); r.updateMatrixWorld(true); }
    }
  }
  mmDuals(car, rims) {
    for (const c of ['lr', 'rr']) {
      const inr = car.getObjectByName(`wheel_${c}_inr`);
      if (!inr || inr.userData.mmDual) continue;
      inr.userData.mmDual = true;
      const own = rims.some(r => r.userData.mmRim === `${c}_inr`);
      for (const k of own ? ['tyre'] : ['tyre', 'rim']) {
        const src = car.getObjectByName(`wheel_${c}_stock_${k}`);
        if (!src) continue;
        const cp = src.clone(true);
        cp.name = `wheel_${c}_inr_stock_${k}`; cp.visible = true;
        cp.position.copy(src.position); cp.quaternion.copy(src.quaternion); cp.scale.copy(src.scale);
        inr.add(cp);
      }
    }
  }
  mmFitRims(car) {
    const rims = [];
    car.traverse(o => { if (o.userData.mmRim) rims.push(o); });
    const body = car.children[0];
    if (!body) return;
    this.mmFaceStockRims(car, body);
    this.mmDuals(car, rims);
    if (!rims.length) return;
    for (const r of rims) {
      const corner = r.userData.mmRim, inner = corner.endsWith('_inr'), stock = car.getObjectByName(`wheel_${corner.replace('_inr', '')}_stock_rim`);
      let mounts = null;
      r.traverse(o => { mounts ||= o.userData?.rim_mounts || null; });
      const q = mounts?.[`wheel_${corner}`];
      if (stock) { if (!inner) r.position.copy(stock.position); r.quaternion.copy(stock.quaternion); r.scale.copy(stock.scale); if (!inner) stock.visible = false; }
      if (Array.isArray(q) && q.length === 4 && q.every(Number.isFinite)) r.quaternion.fromArray(q).normalize();
      r.userData.mmSwapRim = true;
    }
    car.updateMatrixWorld(true);
    const inv = new THREE.Matrix4().copy(body.matrixWorld).invert();
    const xOf = o => o ? new THREE.Vector3().setFromMatrixPosition(o.matrixWorld).applyMatrix4(inv).x : null;
    for (const r of rims) {
      const corner = r.userData.mmRim, other = (corner[0] === 'l' ? 'r' : 'l') + corner.slice(1);
      const a = xOf(car.getObjectByName(`wheel_${corner}`)), b = xOf(car.getObjectByName(`wheel_${other}`));
      if (a == null || b == null || Math.abs(a - b) < 0.3) continue;
      let link = null;
      r.traverse(o => { if (!link && o.userData?.hash === '92d5b7f1' && o.userData?.bone_index === 0) link = o; });
      const ax = new THREE.Vector3().setFromMatrixColumn((link || r).matrixWorld, 0).transformDirection(inv);
      if (ax.x * Math.sign(a - b) < 0) { r.scale.x *= -1; r.updateMatrixWorld(true); }
      if (r.userData.mmFlip) { r.rotateY(Math.PI); r.updateMatrixWorld(true); }
    }
  }
  mmInsets(car, body, wheels, shown, isTyre) {
    const out = {}, inv = new THREE.Matrix4().copy(body.matrixWorld).invert(), p = new THREE.Vector3(), m = new THREE.Matrix4();
    const under = o => { for (let q = o; q && q !== car; q = q.parent) if (/^wheel_[lr][fmr]/.test(q.name)) return true; return false; };
    const each = (o, fn) => { const at = o.geometry?.attributes?.position; if (!at) return; m.multiplyMatrices(inv, o.matrixWorld);
      const step = at.count > 60000 ? 2 : 1;
      for (let i = 0; i < at.count; i += step) { if (o.getVertexPosition) o.getVertexPosition(i, p); else p.fromBufferAttribute(at, i); fn(p.applyMatrix4(m)); } };
    const tyres = wheels.map(({c, w}) => {
      const swapped = w.children.some(o => o.userData.mmSwapRim);
      const b = new THREE.Box3(), pts = [];
      w.traverse(o => { if (o.isMesh && shown(o, w) && isTyre(o)) each(o, q => { b.expandByPoint(q); pts.push(q.x, q.y); }); });
      if (b.isEmpty()) return null;
      const C = b.getCenter(new THREE.Vector3()), R = (b.max.y - b.min.y) / 2, side = Math.sign(C.x);
      if (Math.abs(C.x) < 0.05 || !(R > 0.05)) return null;
      let face = 0;
      for (let i = 0; i < pts.length; i += 2) if (Math.abs(pts[i + 1] - C.y) < 0.04) face = Math.max(face, side * pts[i]);
      return {c, C, R, side, face, lip: 0, lipTop: 0, swapped};
    }).filter(Boolean);
    if (!tyres.length) return out;
    car.traverse(o => {
      if (!o.isMesh || !shown(o, car) || under(o)) return;
      each(o, q => { for (const t of tyres) {
        if (Math.sign(q.x) !== t.side) continue;
        const dz = Math.abs(q.z - t.C.z);
        if (dz < t.R * 0.5 && q.y > t.C.y + t.R * 0.6 && q.y < t.C.y + t.R + 0.1) t.lip = Math.max(t.lip, t.side * q.x);
        if (dz < t.R * 0.3 && q.y > t.C.y + t.R * 0.6 && q.y < t.C.y + t.R + 0.15) t.lipTop = Math.max(t.lipTop, t.side * q.x);
      } });
    });
    for (const t of tyres) if (t.lipTop) out[t.c] = {d: Math.max(0, Math.min(t.lip - t.face, 0.1)), lipTop: t.lipTop, swapped: t.swapped};
    return out;
  }
  // Where a tyre model sits on its rim: the radius of its opening (r) and of its widest point (bulge), metres; how far out its edge is (x, wheel units).
  mmBead(w, ws) {
    const inv = new THREE.Matrix4().copy(w.matrixWorld).invert(), m = new THREE.Matrix4(), p = new THREE.Vector3(), pts = [];
    let bead = Infinity, x = 0, wide = 0, bulge = Infinity;
    w.traverse(o => {
      if (!o.isMesh || !/tyre|tire|rubber|tread|sidewall/i.test(o.name)) return;
      for (let q = o; q && q !== w; q = q.parent) if (!q.visible) return;
      const at = (o.userData.mmGeo0 || o.geometry)?.attributes?.position;
      if (!at) return;
      m.multiplyMatrices(inv, o.matrixWorld);
      for (let i = 0; i < at.count; i++) { p.fromBufferAttribute(at, i).applyMatrix4(m); const r = Math.hypot(p.y, p.z); pts.push(r, Math.abs(p.x)); if (r < bead) bead = r; if (Math.abs(p.x) > wide) wide = Math.abs(p.x); }
    });
    for (let i = 0; i < pts.length; i += 2) {
      if (pts[i] < bead * 1.03 && pts[i + 1] > x) x = pts[i + 1];
      if (pts[i + 1] > wide * 0.985 && pts[i] < bulge) bulge = pts[i];
    }
    return Number.isFinite(bead) && bead > 0.05 ? {r: bead * Math.abs(ws.y), bulge: bulge * Math.abs(ws.y), x} : {r: 0, bulge: 0, x: 0};
  }
  // Rim offset, as the game does it (Hash Lab's Rim shape test, 29 Dec 2026: 64 wheels, 0.00 mm off): one bone slides along the
  // axle by offset x 2 x width and each point of the rim goes with it by its own weight. tools/rimbend.mjs takes the weights
  // from the game's models. A rim without them gets the usual shape: all the way at the hub, nothing from 57% of its radius out.
  mmSlideSpokes(rims, inv, pos, side, dx) {
    const p = new THREE.Vector3(), parts = [];
    let R = 0;
    for (const r of rims) r.traverse(o => {
      if (!o.isMesh || o.isSkinnedMesh || !o.geometry?.attributes?.position) return;
      const g0 = o.userData.mmGeo0 ||= o.geometry, at = g0.attributes.position, mt = new THREE.Matrix4().multiplyMatrices(inv, o.matrixWorld);
      const w = rimBend && [o.name, o.userData.name, o.name.replace(/_\d+$/, '')].map(n => rimBend.get(n)).find(b => b?.length === at.count);
      let rad = null;
      if (!w) {
        rad = new Float32Array(at.count);
        for (let i = 0; i < at.count; i++) { p.fromBufferAttribute(at, i).applyMatrix4(mt); rad[i] = Math.hypot(p.y - pos.y, p.z - pos.z); R = Math.max(R, rad[i]); }
      }
      o.userData.mmBent = !!w;
      parts.push({o, g0, mt, w, rad});
    });
    for (const {o, g0, mt, w, rad} of parts) {
      const g = o.geometry = g0.clone(), src = g0.attributes.position, at = new THREE.Float32BufferAttribute(src.count * 3, 3), back = mt.clone().invert();
      g.setAttribute('position', at);
      for (let i = 0; i < at.count; i++) {
        let k = w ? w[i] / 255 : Math.max(0, Math.min(1, (0.57 - rad[i] / R) / 0.2));
        if (!w) k *= k * (3 - 2 * k);
        p.fromBufferAttribute(src, i);
        if (k) { p.applyMatrix4(mt); p.x += side * dx * k; p.applyMatrix4(back); }
        at.setXYZ(i, p.x, p.y, p.z);
      }
      g.computeBoundingBox(); g.computeBoundingSphere();
    }
  }
  mmFitWheels(car, look) {
    const fit = look?.fit || {}, fx = Array.isArray(look?.fx) ? look.fx : [];
    const body = car.children[0];
    if (!body) return;
    car.updateMatrixWorld(true);
    const V = () => new THREE.Vector3(), M = () => new THREE.Matrix4();
    const wheels = ['lf', 'rf', 'lm', 'rm', 'lr', 'rr', 'lr_inr', 'rr_inr'].map(c => ({c, w: car.getObjectByName(`wheel_${c}`)})).filter(x => x.w);
    if (!wheels.length) return;
    const inCar = p => car.worldToLocal(p.clone());
    const shown = (o, top) => { for (let p = o; p && p !== top; p = p.parent) if (!p.visible) return false; return true; };
    const isTyre = o => /tyre|tire|rubber|tread|sidewall/i.test(o.name);
    const inStage = p => car.parent.worldToLocal(p.clone());
    const camberDrop = {}, sink = {};
    const bottoms = () => wheels.map(({c, w}) => {
      w.updateMatrixWorld(true);
      const b = new THREE.Box3();
      w.traverse(o => { if (o.isMesh && shown(o, w) && isTyre(o)) b.expandByObject(o, true); });
      if (b.isEmpty()) b.setFromObject(w, true);
      const lo = inStage(b.min), hi = inStage(b.max);
      return {c, y: Math.min(lo.y, hi.y) + (camberDrop[c] || 0) + (sink[c] || 0), z: (lo.z + hi.z) / 2};
    });
    const ground = Math.min(...bottoms().map(x => x.y));
    for (const {c} of wheels) sink[c] = look?.sink?.[c[1] === 'f' ? 'f' : 'r'] || 0;   // measured: how far the loaded tyre squashes
    const shift = (o, off) => { const wp = o.getWorldPosition(V()); const tp = car.localToWorld(inCar(wp).add(off)); o.position.copy(o.parent.worldToLocal(tp)); o.updateMatrixWorld(true); };
    const moved = new Map(), place = car.userData.mmPlace = {};
    for (const {c, w} of wheels) {
      const f = fit[c[1] === 'f' ? 'f' : 'r'] || {};
      if (!f.rideHeight) continue;
      let top = w;
      while (top.parent && top.parent !== body && !/^chassis$/.test(top.parent.name)) top = top.parent;
      if (top === w || moved.has(top)) { if (top === w) shift(w, new THREE.Vector3(0, -f.rideHeight, 0)); continue; }
      moved.set(top, f.rideHeight);
      shift(top, new THREE.Vector3(0, -f.rideHeight, 0));
    }
    car.updateMatrixWorld(true);
    const inv = M().copy(body.matrixWorld).invert();
    const put = (node, m) => {
      if (node.matrixAutoUpdate) node.updateMatrix();
      const P = M().multiplyMatrices(inv, node.parent.matrixWorld);
      node.matrix.premultiply(M().copy(P).invert().multiply(m).multiply(P));
      node.matrixAutoUpdate = false;
      node.updateMatrixWorld(true);
    };
    // Metres per model unit across a wheel's tyre; 0 when it is not one of the game's unit tyres (0.15-0.45 to each side, 0.5-1.2 high).
    const modelScale = w => {
      let k = 0;
      w.traverse(o => {
        if (k || !o.isMesh || !isTyre(o) || !shown(o, w) || !/^tyre_/.test(o.name) || !o.geometry) return;
        if (!o.geometry.boundingBox) o.geometry.computeBoundingBox();
        const b = o.geometry.boundingBox, x = Math.max(b.max.x, -b.min.x), r = Math.max(b.max.y, b.max.z);
        if (x > 0.14 && x < 0.46 && r > 0.45 && r < 1.25) k = Math.abs(o.getWorldScale(V()).x);
      });
      return k;
    };
    const wheelHasTyre = w => { let y = false; w.traverse(o => { if (o.isMesh && isTyre(o)) y = true; }); return y; };
    const boxIn = (frame, roots, test, hiddenToo) => {
      const fi = M().copy(frame.matrixWorld).invert(), b = new THREE.Box3(), t = new THREE.Box3();
      for (const root of roots) root.traverse(o => {
        if (!o.isMesh || !o.geometry || (!hiddenToo && !shown(o, frame)) || (test && !test(o))) return;
        if (!o.geometry.boundingBox) o.geometry.computeBoundingBox();
        b.union(t.copy(o.geometry.boundingBox).applyMatrix4(M().multiplyMatrices(fi, o.matrixWorld)));
      });
      return b;
    };
    const within = (o, top) => { for (let p = o.parent; p; p = p.parent) if (p === top) return true; return false; };
    const carried = (c, w) => {
      const all = ['hub_', 'brakedisc_', 'brakedisc_guard_', 'caliper_'].map(n => car.getObjectByName(n + c)).filter(o => o && !within(o, w) && !within(w, o));
      return all.filter(o => !all.some(x => x !== o && within(o, x)));
    };
    const inset = car.userData.mmInset ||= this.mmInsets(car, body, wheels, shown, isTyre);
    for (const {c, w} of wheels) {
      const axle = c[1] === 'f' ? 'front' : 'rear', mine = fx.filter(x => x && (x.axle === 'both' || x.axle === axle) && Number.isFinite(+x.value));
      const tuck = CAL.flush && !look?.tracked?.[c[1] === 'f' ? 'f' : 'r'] && inset[c] && (inset[c].swapped || CAL.flushStock) ? inset[c] : null;
      if (!mine.length && !tuck && !CAL.track && CAL.tyreWidth === 1 && CAL.tyreRadius === 1 && CAL.rimScale === 1 && !wheelHasTyre(w)) continue;
      const ws = w.getWorldScale(V());
      let tb = boxIn(w, [w], isTyre);
      if (tb.isEmpty()) tb = boxIn(w, [w]);
      if (tb.isEmpty()) continue;
      const ts = tb.getSize(V()), w0 = ts.x * Math.abs(ws.x), r0 = Math.max(ts.y, ts.z) / 2 * Math.abs(ws.y);
      if (!(w0 > 0.01 && r0 > 0.02)) continue;
      const rims = w.children.filter(o => o.visible && (o.name === `wheel_${c}_stock_rim` || o.userData.mmSwapRim));
      const rb = rims.length ? boxIn(w, rims) : new THREE.Box3();
      const rim0 = rb.isEmpty() ? 0 : Math.max(rb.max.y - rb.min.y, rb.max.z - rb.min.z) / 2 * Math.abs(ws.y);
      // The game's own rule (Hash Lab, 27 Dec 2026): a wheel is drawn from three numbers, whatever tyre is on it. Tyre radius
      // and width are the car's stock ones plus the options in metres; the rim is a share of the tyre radius, 0.70 with no option.
      const bike = Math.abs(V().setFromMatrixPosition(w.matrixWorld).applyMatrix4(inv).x) < 0.02, own = look?.size?.[c[1] === 'f' ? 'f' : 'r'];
      const stockT = car.getObjectByName(`wheel_${c}_stock_tyre`) || car.getObjectByName(`wheel_${c.slice(0, 2)}_stock_tyre`);
      const sb = stockT ? boxIn(stockT.parent, [stockT], isTyre, true) : new THREE.Box3(), ss = sb.isEmpty() ? ts : sb.getSize(V());
      const wS = ss.x * Math.abs(ws.x), rS = Math.max(ss.y, ss.z) / 2 * Math.abs(ws.y);
      let width = own?.w || wS * (bike ? 1 : 0.985), radius = own?.r || rS * (bike ? 1 : 0.96);   // not measured: the pack's stock tyres are that much too big
      let spacing = 0, fore = 0, camber = 0, lean = 0, rimOffset = 0, spacer = 0, shiftC = null, ratioD = 0, ratio = null, ratioOwn = false;
      for (const x of mine) if (x.abs) { if (x.property === 'width') width = +x.value; else if (x.property === 'radius') radius = +x.value; }
      for (const x of mine) {
        const v = +x.value;
        switch (x.property) {
          case 'width': if (!x.abs) width += v; break;
          case 'radius': if (!x.abs) radius += v; break;
          case 'spacing': spacing += v; spacer += x.spacer ?? v; break;   // spacer: the part that stands between hub and wheel
          case 'fore': fore += v; break;   // ride height also moves a wheel along the car
          case 'camber': camber += v; break;
          case 'lean': lean += v; break;   // measured lean: its centre is already in the spacing
          case 'camberShift': shiftC = (shiftC || 0) + v; break;
          case 'rimOffset': rimOffset -= v; break;   // the game's plus tucks the spokes in, ours brings them out
          case 'rimRatioDelta': ratioD += v; break;
          case 'rimRatio': if (v > 0.1 && (x.axle !== 'both' || !ratioOwn)) { ratio = v; ratioOwn = x.axle !== 'both'; } break;   // the axle's own goes over the whole car's
        }
      }
      camber *= CAL.camberScale;
      width = Math.max(0.04, width * CAL.tyreWidth); radius = Math.max(0.05, radius * CAL.tyreRadius);
      ratio ??= own?.rim ? own.rim / own.r : bike && rim0 ? rim0 / r0 : 0.7;
      const rimR = Math.max(0.04, Math.min((ratio + ratioD) * CAL.rimScale, 0.99) * radius);
      // The game's own wheel code (27 Dec 2026): every tyre and rim model is drawn 2 x width across its unit, so each tyre's bulge stands out past the width.
      const across = modelScale(w);
      const kr = radius / r0, kx = across ? 2 * width / across : width / (w0 > wS * 1.25 ? w0 : wS);
      const rs = rim0 ? rimR / kr / rim0 : 1;                           // the wheel's own scale (kr) comes on top
      const pos = V().setFromMatrixPosition(w.matrixWorld).applyMatrix4(inv), side = Math.abs(pos.x) < 0.02 ? 0 : Math.sign(pos.x);
      const T = (x, y, z) => M().makeTranslation(x, y, z);
      // Game code: the rim gets the tyre's own width scale, so nothing is narrowed for the game's unit wheels. Others stay behind the tyre's edge.
      const seatOf = rim0 ? this.mmBead(w, ws) : null, bead = seatOf?.r || 0, lip = rb.isEmpty() ? 0 : Math.max(rb.max.x, -rb.min.x);
      const rx = !across && !bike && lip && seatOf?.x ? Math.min(1, seatOf.x * 0.97 / lip) : 1;
      if (rs !== 1 || rx !== 1) {
        const m = T(pos.x, pos.y, pos.z).multiply(M().makeScale(rx, rs, rs)).multiply(T(-pos.x, -pos.y, -pos.z));
        for (const r of rims) put(r, m);
      }
      if (side && rimOffset) this.mmSlideSpokes(rims, inv, pos, side, rimOffset * 2 * width / kx);
      // Game code (0xaff260): the tyre's inner edge scales with the rim (99% of its radius), its tread stays. A rim smaller than
      // the opening draws only the inner lip in, a dark groove; a bigger one pushes the sidewall out.
      const share = rimR / kr, small = share * 0.99 < bead, bulge = seatOf?.bulge || bead;
      const seat = small ? share * 0.99 : Math.min(Math.max(bead, share * 0.99), r0 * 0.985), upTo = small && bulge > bead * 1.01 ? bulge : r0;
      if (bead && bead < r0 * 0.985 && Math.abs(seat - bead) > 1e-4) {
        const p = V(), q = V(), slope = (upTo - seat) / (upTo - bead);
        const to = x => x >= upTo ? x : x > bead ? seat + (x - bead) * slope : x * seat / bead, rate = x => x >= upTo ? 1 : x > bead ? slope : seat / bead;
        w.traverse(o => {
          if (!o.isMesh || o.isSkinnedMesh || !isTyre(o) || !shown(o, w) || !o.geometry?.attributes?.position) return;
          o.userData.mmGeo0 ||= o.geometry;
          const g = o.geometry = o.userData.mmGeo0.clone(), at = g.attributes.position, nt = g.attributes.normal;
          const mt = M().multiplyMatrices(inv, o.matrixWorld), from = M().copy(mt).invert();
          const nTo = new THREE.Matrix3().getNormalMatrix(mt), nFrom = new THREE.Matrix3().getNormalMatrix(from);
          for (let i = 0; i < at.count; i++) {
            p.fromBufferAttribute(at, i).applyMatrix4(mt);
            const y = p.y - pos.y, z = p.z - pos.z, r = Math.hypot(y, z);
            if (r < 1e-6) continue;
            const k = to(r) / r, uy = y / r, uz = z / r;
            p.y = pos.y + y * k; p.z = pos.z + z * k;
            p.applyMatrix4(from);
            at.setXYZ(i, p.x, p.y, p.z);
            if (nt) {
              q.fromBufferAttribute(nt, i).applyMatrix3(nTo);
              const nr = q.y * uy + q.z * uz, ty = q.y - nr * uy, tz = q.z - nr * uz, a = nr / rate(r);
              q.y = a * uy + ty / k; q.z = a * uz + tz / k;
              q.applyMatrix3(nFrom).normalize();
              nt.setXYZ(i, q.x, q.y, q.z);
            }
          }
          at.needsUpdate = true; if (nt) nt.needsUpdate = true;
          g.computeBoundingBox(); g.computeBoundingSphere();
        });
      }
      const pivot = CAL.camberPivot * radius * Math.sin(camber);
      camber += lean;
      if (camber) camberDrop[c] = Math.max(0, width / 2 * Math.sin(Math.abs(camber)) - radius * (1 - Math.cos(camber)));
      spacing += CAL.track / 100 + (shiftC ?? pivot);
      if (kx !== 1 || kr !== 1 || spacing || camber || fore) {
        put(w, T(side * spacing, 0, fore).multiply(T(pos.x, pos.y, pos.z)).multiply(M().makeRotationZ(side * camber))
          .multiply(M().makeScale(kx, kr, kr)).multiply(T(-pos.x, -pos.y, -pos.z)));
        const sp = spacing || fore ? car.getObjectByName(`spacer_wheel_${c}`) : null;
        if (sp) { let under = false; for (let q = sp.parent; q; q = q.parent) if (q === w) { under = true; break; } if (!under) put(sp, T(side * spacing, 0, fore)); }
        // Hub, disc and caliper ride on the wheel's own axle (Hash Lab, 31 Dec 2026): they lean and move with it, only a spacer parts them.
        for (const o of carried(c, w)) put(o, T(side * spacing, 0, fore).multiply(T(pos.x, pos.y, pos.z)).multiply(M().makeRotationZ(side * camber)).multiply(T(-pos.x - side * spacer, -pos.y, -pos.z)));
      }
      const at = place[c] = {x: pos.x + side * spacing, y: pos.y, z: pos.z + fore, side, cam: side * camber, R: radius, W: width, rim: rimR, off: rimOffset * 2 * width, lip: inset[c]?.lipTop || 0};
      w.updateMatrixWorld(true);
      if (tuck && side) {
        const fi = M().copy(body.matrixWorld).invert(), p = V(), m = M();
        let top = -Infinity;
        w.traverse(o => {
          if (!o.isMesh || !isTyre(o) || !shown(o, w)) return;
          const at = o.geometry?.attributes?.position; if (!at) return;
          m.multiplyMatrices(fi, o.matrixWorld);
          for (let i = 0; i < at.count; i++) { p.fromBufferAttribute(at, i).applyMatrix4(m);
            if (p.y > pos.y + 0.85 * radius && Math.abs(p.z - pos.z) < 0.3 * radius) top = Math.max(top, side * p.x); }
        });
        if (Number.isFinite(top)) {
          const d = Math.max(-0.1, Math.min(0.12, (tuck.lipTop - CAL.tuck / 100 - top) * CAL.flush));
          if (Math.abs(d) > 0.001) {
            put(w, T(side * d, 0, 0)); at.x += side * d;
            for (const o of carried(c, w)) put(o, T(side * d, 0, 0));
            const sp = car.getObjectByName(`spacer_wheel_${c}`);
            if (sp) { let under = false; for (let q = sp.parent; q; q = q.parent) if (q === w) { under = true; break; } if (!under) put(sp, T(side * d, 0, 0)); }
          }
        }
      }
    }
    const bt = bottoms(), fr = bt.filter(x => x.c[1] === 'f'), rr = bt.filter(x => x.c[1] !== 'f');
    if (fr.length && rr.length) {
      const yf = Math.min(...fr.map(x => x.y)), yr = Math.min(...rr.map(x => x.y));
      const zf = fr.reduce((a, x) => a + x.z, 0) / fr.length, zr = rr.reduce((a, x) => a + x.z, 0) / rr.length;
      if (Math.abs(zf - zr) > 0.1) {
        const slope = (yf - yr) / (zf - zr);
        car.rotation.x += Math.atan(slope);
        car.updateMatrixWorld(true);
      }
    }
    const now = Math.min(...bottoms().map(x => x.y));
    car.position.y += ground - now;
    car.userData.mmRoad = ground - car.position.y;   // where the road is, from the car's origin: a loaded tire sinks a little into it
    car.updateMatrixWorld(true);
    this.susp?.settle(car, moved);
  }
  async fitForeign(files, objs, signal) {
    if (!files.some(f => f.fit || f.ref)) return;
    const V = () => new THREE.Vector3(), box = o => { o.updateMatrixWorld(true); return new THREE.Box3().setFromObject(o, true); };
    const tb = new THREE.Box3();
    objs.forEach((o, i) => { if (files[i].role === 'body' && !files[i].fit) tb.union(box(o)); });
    const corner = n => (/@wheel_([lr][fmr])/.exec(n || '') || [])[1];
    const tw = {};
    objs.forEach((o, i) => { if (files[i].role === 'wheel' && !files[i].fit) { o.updateMatrixWorld(true); o.traverse(m => { const c = m.isMesh && corner(m.name); if (c && !tw[c]) tw[c] = new THREE.Box3().setFromObject(m, true).getCenter(V()); }); } });
    const boxes = new Map(), shift = new Map();
    for (const f of files) {
      if (!f.fit?.body?.length || boxes.has(f.fit.key) || f.fit.kind === 'wheel') continue;
      const b = new THREE.Box3();
      const bk = f.fit.body.map(x => x?.url || '').join('|');
      if (boxCache.has(bk)) { boxes.set(f.fit.key, boxCache.get(bk).clone()); continue; }
      for (const src of f.fit.body) { const o = await this.openKept(src, {signal}); b.union(box(o)); disposeTree(o); }
      boxCache.set(bk, b.clone());
      boxes.set(f.fit.key, b);
    }
    let ground = Infinity, low = Infinity;
    objs.forEach((o, i) => { if (files[i].role === 'wheel' && !files[i].fit) ground = Math.min(ground, box(o).min.y); });
    objs.forEach((o, i) => {
      const f = files[i];
      if (f.ref) { o.visible = false; o.userData.sgRef = true; return; }
      if (!f.fit) return;
      if (f.fit.kind === 'wheel') {
        if (!Object.keys(tw).length) return;
        o.updateMatrixWorld(true);
        o.traverse(m => {
          const c = m.isMesh && corner(m.name), to = c && (tw[c] || tw[c[0] + (c[1] === 'm' ? 'r' : c[1])]);
          if (!to) return;
          const at = new THREE.Box3().setFromObject(m, true).getCenter(V());
          const wp = m.getWorldPosition(V()).add(to.clone().sub(at));
          m.position.copy(m.parent.worldToLocal(wp)); m.updateMatrixWorld(true);
        });
        low = Math.min(low, box(o).min.y);
        return;
      }
      const db = boxes.get(f.fit.key);
      if (!db || db.isEmpty() || tb.isEmpty()) return;
      const ds = db.getSize(V()), ts = tb.getSize(V());
      if (f.fit.kind === 'scale') {
        const k = new THREE.Vector3(ts.x / (ds.x || 1), ts.y / (ds.y || 1), ts.z / (ds.z || 1));
        o.scale.multiply(k); o.position.copy(tb.min.clone().sub(db.min.clone().multiply(k)));
        return;
      }
      let boned = false;
      o.traverse(x => { if (x.isBone) boned = true; });
      if (boned) return;
      let sh = shift.get(f.fit.group);
      if (!sh) {
        const gb = new THREE.Box3();
        objs.forEach((x, j) => { if (files[j].fit?.group === f.fit.group && files[j].fit.kind === 'part') gb.union(box(x)); });
        const c = gb.getCenter(V());
        const to = tb.min.clone().add(c.clone().sub(db.min).divide(new THREE.Vector3(ds.x || 1, ds.y || 1, ds.z || 1)).multiply(ts));
        sh = to.sub(c); shift.set(f.fit.group, sh);
      }
      o.position.add(sh);
    });
    if (Number.isFinite(ground) && Number.isFinite(low) && ground - low > 0.02) for (const o of objs) o.position.y += ground - low;
  }
  frame() {
    super.frame();
    const box = new THREE.Box3().setFromObject(this.root, true);
    if (box.isEmpty()) return;
    const size = box.getSize(new THREE.Vector3()), fov = THREE.MathUtils.degToRad(this.camera.fov);
    const need = Math.max(size.y * 0.5 / Math.tan(fov / 2), Math.max(size.x, size.z) * 0.5 / Math.tan(Math.atan(Math.tan(fov / 2) * this.camera.aspect))) * 1.12;
    const off = this.camera.position.clone().sub(this.controls.target).setLength(Math.max(need, size.length() * 0.5));
    this.camera.position.copy(this.controls.target).add(off);
    this.controls.update();
    this.home = {target: this.controls.target.clone(), position: this.camera.position.clone()};
    this.render();
  }
  async show(src, o) { return this.loadVehicle(src, o); }
  async loadVehicle(src, o) { const r = await super.loadVehicle(src, o); this.dress(this.vehicle.root); this.filter(this.vehicle.root); this.stage(); this.findSirens(); this.tick(); return r; }

  dress(root) {
    const count = {};
    root.traverse(o => {
      if (!o.isMesh) return;
      let role = ''; for (let p = o; p && !role; p = p.parent) role = p.userData.sgRole || '';
      if (role === 'body') for (const m of [].concat(o.material)) if (matName(m).endsWith('#paint')) count[shaderOf(matName(m))] = (count[shaderOf(matName(m))] || 0) + 1;
    });
    const top = Math.max(0, ...Object.values(count)), primary = new Set(Object.keys(count).filter(k => count[k] === top));
    for (const o of meshesOf(root)) {
      let role = ''; for (let p = o; p && !role; p = p.parent) role = p.userData.sgRole || '';
      rgbOnly(o.geometry);
      const glassy = GLASS.test(o.name);
      const swap = m => {
        if (!m || !m.isMeshStandardMaterial) return m;
        const n = matName(m), cut = m.alphaTest > 0 && !m.transparent;
        if (n.endsWith('#paint') && role !== 'decal' && (!primary.size || primary.has(shaderOf(n)) || !shaderOf(n))) {
          const p = new THREE.MeshPhysicalMaterial();
          THREE.MeshStandardMaterial.prototype.copy.call(p, m);
          Object.assign(p, {metalness: 0.35, roughness: 0.42, specularIntensity: 0.3, clearcoat: 1, clearcoatRoughness: 0.035, envMapIntensity: 1, side: THREE.FrontSide});
          const im = p.map?.image;
          if (im && Math.min(im.width || 0, im.height || 0) <= 32 && Math.max(im.width || 0, im.height || 0) >= 128) p.map = null;
          p.userData.sgPaint = true;
          m.dispose();
          return p;
        }
        const c = m.clone();
        c.side = cut ? THREE.DoubleSide : THREE.FrontSide;
        if (role === 'decal') {
          Object.assign(c, {transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -4, side: THREE.FrontSide});
          if (c.isMeshPhysicalMaterial || 'clearcoat' in c) Object.assign(c, {clearcoat: 1, clearcoatRoughness: 0.03});
        } else if ((m.transparent && !LAMP.test(n)) || glassy) {
          Object.assign(c, {transparent: true, opacity: Math.min(c.opacity, 0.35), roughness: 0.02, metalness: 0, envMapIntensity: 1.2, depthWrite: false});
          if (!c.map) c.color.set(0x20262c);
          c.userData.sgGlass = {opacity: c.opacity, colour: c.color.clone()};
          const before = c.onBeforeCompile, key0 = c.customProgramCacheKey?.bind(c);
          c.onBeforeCompile = (sh, r) => {
            before?.call(c, sh, r);
            sh.fragmentShader = sh.fragmentShader.replace('#include <opaque_fragment>',
              'diffuseColor.a = clamp(max(diffuseColor.a, dot(reflectedLight.directSpecular + reflectedLight.indirectSpecular, vec3(0.3333)) * 1.8), 0.0, 1.0);\n#include <opaque_fragment>');
          };
          c.customProgramCacheKey = () => (key0 ? key0() : '') + '|sg-glass';
        } else if (m.transparent) {
          Object.assign(c, {opacity: Math.min(c.opacity, 0.7), roughness: 0.05, depthWrite: false});
        } else if (c.metalness >= 0.75) {
          Object.assign(c, {metalness: 1, roughness: Math.min(c.roughness, 0.15), envMapIntensity: 1.1});
        } else if (role === 'wheel' && c.roughness >= 0.7) {
          Object.assign(c, {metalness: 0, roughness: 0.92, envMapIntensity: 0.4});
        } else c.envMapIntensity = 0.9;
        m.dispose();
        return c;
      };
      o.material = Array.isArray(o.material) ? o.material.map(swap) : swap(o.material);
      for (const m of [].concat(o.material)) if (m.color) m.userData.sgBase = m.color.clone();
      o.userData.sgOwn = true;
      o.castShadow = role !== 'decal';
      o.receiveShadow = false;
      if (role === 'decal') o.renderOrder = 2;
    }
  }

  // The ground the car stands on: half-metre squares fading out, and a dark patch where each tire meets it.
  road(car, c, size, y) {
    const r = Math.max(size.x, size.z) * 1.5, flat = (g, m, x, z, h, order) => { const o = new THREE.Mesh(g, m); o.rotation.x = -Math.PI / 2; o.position.set(x, h, z); o.renderOrder = order; this.floor.add(o); return o; };
    const map = (this.gridTex ||= gridTile()).clone(); map.repeat.set(r * 2, r * 2); map.needsUpdate = true;
    const m = new THREE.MeshBasicMaterial({map, alphaMap: this.fadeTex, transparent: true, depthWrite: false, toneMapped: false}); m.addEventListener('dispose', () => map.dispose());
    const f = flat(new THREE.CircleGeometry(r, 64), m, c.x, c.z, y, -2);
    f.userData.sgDisc = true; f.visible = !this.bd?.on && !this.shop?.on; f.name = 'road';
    for (const p of Object.values(car.userData.mmPlace || {})) {
      const at = car.children[0].localToWorld(new THREE.Vector3(p.x, p.y, p.z));
      flat(new THREE.PlaneGeometry(p.W * 2.1, p.R * 1.7), new THREE.MeshBasicMaterial({color: 0x000000, alphaMap: this.patchTex ||= radial([[0, '#fff'], [0.35, '#999'], [1, '#000']]), transparent: true, opacity: 0.85, depthWrite: false, toneMapped: false}), at.x, at.z, y + 0.005, 1);
    }
  }

  stage() {
    for (const c of [...this.floor.children]) { this.floor.remove(c); if (c !== this.mirror) { c.geometry?.dispose(); c.material?.dispose(); } }
    this.mirror = null;
    const car = this.vehicle?.root;
    if (!car) { this.render(); return; }
    car.updateMatrixWorld(true);
    const box = new THREE.Box3().setFromObject(car, true);
    if (box.isEmpty()) return;
    const size = box.getSize(new THREE.Vector3()), c = box.getCenter(new THREE.Vector3());
    const y = Number.isFinite(car.userData.mmRoad) ? car.parent.localToWorld(car.position.clone().setY(car.position.y + car.userData.mmRoad)).y : box.min.y;
    this.road(car, c, size, y);
    this.carBox = [box, y];
    const blob = new THREE.Mesh(new THREE.PlaneGeometry(size.x * 1.5, size.z * 1.25),
      new THREE.MeshBasicMaterial({map: this.shadowTex, transparent: true, depthWrite: false, toneMapped: false}));
    blob.rotation.x = -Math.PI / 2; blob.position.set(c.x, y + 0.004, c.z); blob.renderOrder = 1;
    this.floor.add(blob);
    if (car.userData.mmNeon?.length) this.floor.add(this.mmNeonPool(car, car.userData.mmNeon, y + 0.003, c, size));
    if (this.key) {
      this.key.position.set(c.x + size.z * 0.5, y + size.z * 1.8, c.z + size.z * 0.8);
      this.key.target.position.copy(c);
      this.key.target.updateMatrixWorld();
    }
    if (this.quality === 'hd') {
      const r = Math.max(size.x, size.z) * 1.5;
      const shade = new THREE.Mesh(new THREE.CircleGeometry(r, 64), new THREE.ShadowMaterial({opacity: 0.45, depthWrite: false}));
      shade.rotation.x = -Math.PI / 2; shade.position.set(c.x, y + 0.002, c.z); shade.receiveShadow = true; shade.renderOrder = 1;
      this.floor.add(shade);
      if (this.key) {
        const s = this.key.shadow.camera, e = Math.max(size.x, size.z) * 0.9;
        Object.assign(s, {left: -e, right: e, top: e, bottom: -e, near: 0.1, far: size.z * 6});
        s.updateProjectionMatrix();
      }
    }
    this.bdSchedule();
    this.shopSync();
    this.render();
  }

  findSirens() {
    const car = this.vehicle?.root, S = this.sirens;
    for (const l of S.lights) { l.parent?.remove(l); l.dispose?.(); }
    S.meshes = []; S.lights = [];
    if (!car) return;
    car.updateMatrixWorld(true);
    const cbox = new THREE.Box3().setFromObject(car, true), cx = cbox.getCenter(new THREE.Vector3()).x;
    car.traverse(o => {
      if (!o.isMesh || !o.visible) return;
      let fileSiren = false;
      for (let p = o; p && p !== car; p = p.parent) if (p.userData.sgSiren) fileSiren = true;
      const mats = [].concat(o.material);
      const lamp = mats.some(m => m.transparent || (m.emissive && m.emissive.getHex() !== 0) || SIREN.test(matName(m))) || SIREN.test(o.name);
      if (!(fileSiren && lamp) && !SIREN.test(o.name) && !mats.some(m => SIREN.test(matName(m)))) return;
      const b = new THREE.Box3().setFromObject(o, true), x = b.getCenter(new THREE.Vector3()).x;
      for (const m of mats) if (m.emissive) m.userData.sgEmissive = {c: m.emissive.clone(), i: m.emissiveIntensity};
      S.meshes.push({o, side: x < cx ? 0 : 1});
    });
    if (S.meshes.length) {
      const top = cbox.max.y + 0.15, c = cbox.getCenter(new THREE.Vector3()), w = (cbox.max.x - cbox.min.x) * 0.3;
      for (const [col, dx] of [[0xff2020, -w], [0x2050ff, w]]) {
        const l = new THREE.PointLight(col, 0, (cbox.max.z - cbox.min.z) * 1.4, 2);
        l.position.set(c.x + dx, top, c.z);
        this.root.add(l); S.lights.push(l);
      }
    }
    if (S.on) this.setSirens(true);
  }
  get hasSirens() { return this.sirens.meshes.length > 0; }
  setSirens(on) {
    const S = this.sirens;
    S.on = !!on && S.meshes.length > 0;
    S.t0 = performance.now();
    this.lightUp(S.on ? 0 : -1);
    if (!S.on) this.setSirenAudio('off');
    this.tick();
    return S.on;
  }
  setSirenPattern(pattern) {
    const ok = ['patrol', 'amber', 'steady'];
    this.sirens.pattern = ok.includes(pattern) ? pattern : 'patrol';
    this.sirens.t0 = performance.now();
    if (this.sirens.on) { this.lightUp(0); this.tick(); }
    return this.sirens.pattern;
  }
  setSirenAudio(mode) {
    const S = this.sirens;
    const ok = ['off', 'wail', 'yelp'];
    const m = ok.includes(mode) && S.on ? mode : 'off';
    if (S.osc) { try { S.osc.stop(); S.osc.disconnect(); } catch {} S.osc = null; }
    if (S.lfo) { try { S.lfo.stop(); S.lfo.disconnect(); } catch {} S.lfo = null; }
    if (S.gain) { try { S.gain.disconnect(); } catch {} S.gain = null; }
    S.audio = m;
    const AC = window.AudioContext || window.webkitAudioContext;
    if (m === 'off' || !AC) { S.audio = 'off'; return 'off'; }
    try {
      if (!S.ac) S.ac = new AC();
      if (S.ac.state === 'suspended') S.ac.resume().catch(() => {});
      const osc = S.ac.createOscillator(), lfo = S.ac.createOscillator(), lfoGain = S.ac.createGain();
      const filter = S.ac.createBiquadFilter(), gain = S.ac.createGain();
      osc.type = 'sawtooth';
      filter.type = 'bandpass'; filter.frequency.value = 1150; filter.Q.value = 1.6;
      const cfg = m === 'wail' ? {base: 950, span: 380, rate: 0.28, wave: 'sine'} : {base: 1050, span: 420, rate: 2.6, wave: 'sine'};
      osc.frequency.value = cfg.base;
      lfo.type = cfg.wave; lfo.frequency.value = cfg.rate; lfoGain.gain.value = cfg.span;
      gain.gain.value = 0.045;
      lfo.connect(lfoGain); lfoGain.connect(osc.frequency);
      osc.connect(filter); filter.connect(gain); gain.connect(S.ac.destination);
      osc.start(); lfo.start();
      S.osc = osc; S.lfo = lfo; S.gain = gain;
    } catch { S.audio = 'off'; }
    return S.audio;
  }
  lightUp(phase) {
    const S = this.sirens, pat = S.pattern || 'patrol', steady = REDUCED() || pat === 'steady';
    const colors = pat === 'amber' ? [0xff9800, 0xffd166] : [0xff2020, 0x2050ff];
    for (const {o, side} of S.meshes) for (const m of [].concat(o.material)) {
      if (!m.emissive) continue;
      if (phase === -1) { const e = m.userData.sgEmissive; if (e) { m.emissive.copy(e.c); m.emissiveIntensity = e.i; } continue; }
      const lit = steady || (phase % 2) === side;
      m.emissive.set(colors[side]);
      m.emissiveIntensity = lit ? 6 : 0.15;
    }
    S.lights.forEach((l, i) => {
      if (phase < 0) { l.intensity = 0; return; }
      l.color.set(colors[i]);
      l.intensity = (steady || (phase % 2) === i) ? 4 : 0;
    });
  }
  setSpin(on, byUser = false) {
    this.spin = !!on;
    this.controls.autoRotate = this.spin;
    if (byUser) this.host.dispatchEvent(new CustomEvent('sg-spin', {detail: this.spin}));
    this.tick();
  }
  tick() {
    const moving = this.renderer && !this.lost && (this.spin || (this.sirens.on && !REDUCED() && this.sirens.pattern !== 'steady')) && document.visibilityState !== 'hidden';
    this.controls.autoRotate = !!this.spin;
    if (!moving) { if (this.raf) cancelAnimationFrame(this.raf); this.raf = 0; this.render(); return; }
    if (this.raf) return;
    const step = () => {
      this.raf = 0;
      if (!this.renderer) return;
      if (this.sirens.on && !REDUCED()) this.lightUp(Math.floor((performance.now() - this.sirens.t0) / 160) % 4 < 2 ? 0 : 1);
      const drawn = this.frameInfo.frames;
      this.controls.update();
      if (this.frameInfo.frames === drawn) this.render();
      if ((this.spin || (this.sirens.on && !REDUCED() && this.sirens.pattern !== 'steady')) && document.visibilityState !== 'hidden') this.raf = requestAnimationFrame(step);
    };
    this.raf = requestAnimationFrame(step);
  }
  mmSolo(on) {
    const car = this.vehicle?.root;
    this.mmSoloOn = !!on;
    if (!car) return;
    let hq = false;
    car.traverse(o => { if (o.userData.mmHq) hq = true; });
    if (hq || car.children.some(o => o.userData.mmSoloHq)) {
      car.traverse(o => {
        if (!o.isMesh || this.mmHqOf(o)) return;
        if (on && o.userData.mmVis === undefined) { o.userData.mmVis = o.visible; o.userData.mmSoloHq = true; }
        if (o.userData.mmVis !== undefined) { o.visible = on ? false : o.userData.mmVis; if (!on) delete o.userData.mmVis; }
      });
      this.render();
      return;
    }
    for (const o of car.children) {
      if (o.userData.sgForeign) continue;
      if (o.userData.mmVis === undefined) o.userData.mmVis = o.visible;
      o.visible = on ? false : o.userData.mmVis;
    }
    this.render();
  }
  mmHqOf(o) { for (let p = o; p; p = p.parent) if (p.userData?.mmHq) return p; return null; }
  mmPick(x, y) {
    const raw = this.mmTop(x, y, true), piece = raw && this.mmHqOf(raw);
    if (piece) return {hq: piece.userData.mmHq};
    const o = this.mmTop(x, y);
    if (!o) return null;
    if (o.userData.sgForeign) return {mm: o.userData.mm};
    return {own: true};
  }
  mmHover(x, y) {
    const raw = x == null ? null : this.mmTop(x, y, true), piece = raw && this.mmHqOf(raw);
    let o = piece || (x == null ? null : this.mmTop(x, y));
    if (o && !piece && !o.userData.sgForeign) o = null;
    if (o === this.mmHov) return;
    const off = this.mmHov;
    if (off) off.traverse(m => { for (const mt of [].concat(m.material || [])) if (mt.userData.mmE) { mt.emissive.copy(mt.userData.mmE); mt.emissiveIntensity = mt.userData.mmI; delete mt.userData.mmE; } });
    this.mmHov = o;
    if (o) o.traverse(m => { if (!m.isMesh) return; for (const mt of [].concat(m.material || [])) if (mt.emissive && !mt.userData.mmE) { mt.userData.mmE = mt.emissive.clone(); mt.userData.mmI = mt.emissiveIntensity; mt.emissive.set(0xffc400); mt.emissiveIntensity = 0.85; } });
    this.render();
  }
  mmTop(x, y, raw) {
    const car = this.vehicle?.root;
    if (!car) return null;
    const r = this.renderer.domElement.getBoundingClientRect();
    if (!r.width || !r.height) return null;
    const ray = new THREE.Raycaster();
    ray.setFromCamera(new THREE.Vector2(((x - r.left) / r.width) * 2 - 1, -((y - r.top) / r.height) * 2 + 1), this.camera);
    const shown = o => { for (let p = o; p; p = p.parent) if (!p.visible) return false; return true; };
    car.updateMatrixWorld(true);
    const cand = [], bx = new THREE.Box3(), at = new THREE.Vector3();
    car.traverse(o => {
      if (!o.isMesh || !o.geometry) return;
      if (!o.geometry.boundingBox) o.geometry.computeBoundingBox();
      bx.copy((o.isSkinnedMesh && o.boundingBox) || o.geometry.boundingBox).applyMatrix4(o.matrixWorld);
      const p = ray.ray.intersectBox(bx, at);
      if (p) cand.push({o, d: p.distanceTo(ray.ray.origin)});
    });
    cand.sort((a, b) => a.d - b.d);
    let best = null;
    for (const c of cand) {
      if (best && c.d > best.distance) break;
      if (!shown(c.o)) continue;
      const h = ray.intersectObject(c.o, false)[0];
      if (h && (!best || h.distance < best.distance)) best = h;
    }
    if (!best) return null;
    if (raw === 'hit') return best;
    let o = best.object;
    if (raw) return o;
    while (o && o.parent !== car) o = o.parent;
    return o || null;
  }
  setWindowTint(level = 0, draw = true) {
    if (!this.vehicle) return;
    const k = [0, 0.3, 0.55, 0.75, 0.9][Math.max(0, Math.min(4, level | 0))];
    this.vehicle.root.traverse(o => {
      if (!o.isMesh) return;
      for (const m of [].concat(o.material)) {
        const g = m.userData.sgGlass;
        if (!g || m.userData.mmTinted) continue;
        m.opacity = g.opacity + (0.97 - g.opacity) * k;
        m.color.copy(g.colour).lerp(new THREE.Color(0x050608), k);
      }
    });
    if (draw) this.render();
  }
  setPaint(rgb, draw = true) {
    if (!this.vehicle) return false;
    if (this.mmLookState && this.mmLookRoot === this.vehicle.root) {
      const L = this.mmLookState, c0 = colourOf(rgb);
      L.colours['7ed76b9f'] = c0 ? c0.getHexString(THREE.SRGBColorSpace) : L.factoryP || L.colours['7ed76b9f'];
      this.mmApplyLook(L, draw);
      this.vehicle.colour = rgb ?? null;
      return true;
    }
    const c = colourOf(rgb);
    let n = 0;
    this.vehicle.root.traverse(o => {
      if (!o.isMesh) return;
      for (const m of [].concat(o.material)) if (m.userData.sgPaint) { m.color.copy(c || m.userData.sgBase || new THREE.Color(1, 1, 1)); n++; }
    });
    this.vehicle.colour = rgb ?? null;
    if (draw) this.render();
    return n > 0;
  }
  clear() {
    if (this.sirens) this.setSirenAudio('off');
    if (this.mirror) { this.floor.remove(this.mirror); this.mirror = null; }
    for (const l of this.sirens?.lights || []) l.parent?.remove(l);
    if (this.sirens) { this.sirens.meshes = []; this.sirens.lights = []; }
    super.clear();
  }
  dispose() {
    this.setSirenAudio('off');
    if (this.sirens?.ac) { this.sirens.ac.close().catch(() => {}); this.sirens.ac = null; }
    if (this.raf) cancelAnimationFrame(this.raf);
    this.raf = 0;
    document.removeEventListener('visibilitychange', this.vis);
    this.xray.dispose(); this.doors.dispose(); this.steer.dispose(); this.plates.dispose(); cancelAnimationFrame(this.swing);
    window.removeEventListener('dbsl-scenery', this.onScenery); this.shop?.dispose(); this.shop = null;
    this.clear();
    for (const c of [...this.floor.children]) { this.floor.remove(c); c.geometry?.dispose(); c.material?.dispose(); }
    this.shadowTex?.dispose(); this.fadeTex?.dispose();
    for (const t of this.mmPrTex?.values() || []) t?.dispose();
    super.dispose();
  }
}

export class Thumbs {
  constructor(size = 96) {
    this.cache = new Map(); this.chain = Promise.resolve();
    const r = this.renderer = new THREE.WebGLRenderer({antialias: true, alpha: true, preserveDrawingBuffer: true, powerPreference: 'low-power'});
    r.setPixelRatio(1); r.setSize(size, size, false);
    r.outputColorSpace = THREE.SRGBColorSpace; r.toneMapping = THREE.ACESFilmicToneMapping;
    this.scene = new THREE.Scene();
    const pm = new THREE.PMREMGenerator(r), room = new RoomEnvironment();
    this.scene.environment = pm.fromScene(room, 0.04).texture;
    room.traverse(o => { o.geometry?.dispose(); o.material?.dispose?.(); }); pm.dispose();
    const k = new THREE.DirectionalLight(0xffffff, 2); k.position.set(2, 4, -3);
    this.scene.add(k, new THREE.AmbientLight(0xffffff, 0.5));
    this.camera = new THREE.PerspectiveCamera(30, 1, 0.001, 100);
    const manager = new THREE.LoadingManager();
    manager.setURLModifier(u => (/^(blob|data):/.test(u) ? u : 'data:,'));
    this.loader = new GLTFLoader(manager);
    this.loader.setMeshoptDecoder(MeshoptDecoder);
    this.loader.register(parser => { parser.textureLoader = new THREE.TextureLoader(parser.options.manager); return {name: 'sg_img'}; });
  }
  shot(key, srcs) {
    if (this.cache.has(key)) return this.cache.get(key);
    const p = this.chain = this.chain.then(() => this.draw(srcs)).catch(() => null);
    this.cache.set(key, p);
    return p;
  }
  async draw(srcs) {
    const g = new THREE.Group();
    try {
      for (const s of srcs) {
        const buf = await fetchModel(s);
        checkGlb(buf, {meshopt: !!s.meshopt});
        const gl = await new Promise((res, rej) => this.loader.parse(buf, '', res, rej));
        g.add(gl.scene);
      }
      let wheel = false;
      g.traverse(o => { if (o.isMesh && /@wheel_/.test(o.name)) wheel = true; });
      if (wheel) g.traverse(o => { if (o.isMesh && /@wheel_/.test(o.name) && !/@wheel_lf/.test(o.name)) o.visible = false; });
      g.traverse(o => { if (o.isMesh) for (const m of [].concat(o.material)) if (/#paint$/.test(m?.name || '') && m.color) m.color.set('#9aa3ad'); });
      g.updateMatrixWorld(true);
      const box = new THREE.Box3();
      g.traverse(o => { if (o.isMesh && o.visible) box.expandByObject(o, true); });
      if (box.isEmpty()) return null;
      const c = box.getCenter(new THREE.Vector3()), rad = Math.max(box.getSize(new THREE.Vector3()).length() / 2, 0.02);
      const dir = new THREE.Vector3(wheel ? -1 : -0.75, 0.45, wheel ? -0.15 : -1).normalize();
      this.camera.near = rad / 50; this.camera.far = rad * 50; this.camera.updateProjectionMatrix();
      this.camera.position.copy(c).addScaledVector(dir, rad / Math.sin(THREE.MathUtils.degToRad(15)) * 1.05);
      this.camera.lookAt(c);
      this.scene.add(g);
      this.renderer.render(this.scene, this.camera);
      return this.renderer.domElement.toDataURL('image/png');
    } finally { this.scene.remove(g); disposeTree(g); }
  }
}
