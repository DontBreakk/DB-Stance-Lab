// DB Stance Lab: HIGH-QUALITY CARS. The car model pack (engine/hqpack.py, served at mm-hq/) drawn by viewer3d.js
// Adapted from expcodes' Car Editor Studio in the Garage Development Build
import {CAL, calSig} from './calib.js';

export const HQ = {state: 'idle', cars: {}, files: new Set(), data: {}, paint: {}, rimZones: {}, labelRegions: {}};
export const J = s => { let h = 0; for (const ch of new TextEncoder().encode(String(s).toLowerCase())) { h = (h + ch) >>> 0; h = (h + (h << 10)) >>> 0; h = (h ^ (h >>> 6)) >>> 0; }
  h = (h + (h << 3)) >>> 0; h = (h ^ (h >>> 11)) >>> 0; return (h + (h << 15)) >>> 0; };
const slotCat = sl => /^x_[0-9a-f]{8}$/.test(sl) ? parseInt(sl.slice(2), 16) >>> 0 : J(sl);
const RIM_CAT = 1606258253, LAYER = {P: '7ed76b9f', S: '4c440679', T: 'a16130b6', Q: '70decfae', V: '13c5157c'};

export function index() {
  if (HQ.p) return HQ.p;
  HQ.p = fetch('mm-hq/index.json', {cache: 'no-cache'}).then(r => (r.ok ? r.json() : null)).then(j => {
    if (!j?.cars) { HQ.state = 'none'; return false; }
    Object.assign(HQ, {cars: j.cars, files: new Set(j.files || []), paint: j.paint || {}, rimZones: j.rimZones || {}, labelRegions: j.labelRegions || {}, state: 'ok'});
    return true;
  }).catch(() => { HQ.state = 'none'; return false; });
  return HQ.p;
}
export const assetOf = model => HQ.cars[String(model || '').toLowerCase()] || null;

export function data(asset) {
  if (!HQ.data[asset]) HQ.data[asset] = Promise.all([`mm-hq/${asset}.opts.json`, `mm-hq/${asset}_parts.opts.json`]
    .map(u => fetch(u).then(r => (r.ok ? r.json() : Promise.reject(new Error('mm-hq ' + r.status)))))).then(([opts, parts]) => {
    const optCat = new Map(), catGroup = new Map();
    for (const c of opts.categories || []) { catGroup.set(c.id >>> 0, c.group || ''); for (const o of c.options || []) if (!optCat.has(o >>> 0)) optCat.set(o >>> 0, c.id >>> 0); }
    return {opts, parts, optCat, catGroup};
  });
  return HQ.data[asset];
}

export function words(d, recordHex, picks, savedHex = {}) {
  const fac = d.opts.factory || {};
  const list = recordHex?.length ? recordHex.map(h => parseInt(h, 16) >>> 0) : Object.values(fac).map(x => Number(x) >>> 0);
  for (const [sl, part] of Object.entries(picks || {})) {
    if (sl.startsWith('_')) continue;
    const cat = slotCat(sl), saved = savedHex[sl] ? parseInt(savedHex[sl], 16) >>> 0 : null;
    const hits = w => d.optCat.get(w) === cat || w === saved;
    const at = list.findIndex(hits);
    const put = part != null ? parseInt(part, 16) >>> 0 : fac[String(cat)] != null ? Number(fac[String(cat)]) >>> 0 : null;
    for (let k = list.length - 1; k >= 0; k--) if (hits(list[k])) list.splice(k, 1);
    if (put != null) list.splice(at >= 0 ? at : list.length, 0, put);
  }
  return list;
}

const FIN = [[/24k gold|\bgold\b/i, 'c9a43a', 0.2, 1], [/satin chrome/i, 'b4b8be', 0.3, 1], [/chrome/i, 'e2e5ea', 0.04, 1],
  [/plain steel|brushed|steel/i, '8c8f93', 0.38, 1], [/aluminium|aluminum/i, 'a7aaae', 0.3, 1], [/carbon/i, '1d1d20', 0.32, 0.15],
  [/shiny black plastic/i, '0d0d0d', 0.22, 0], [/black plastic/i, '151515', 0.62, 0], [/satin black/i, '121212', 0.45, 0.1], [/matte black/i, '121212', 0.8, 0]];
function fin(label) {
  const t = String(label || ''), hex = /#([0-9a-f]{6})\b/i.exec(t);
  if (hex) return {hex: hex[1].toLowerCase(), f: null};
  for (const [re, h, r, m] of FIN) if (re.test(t)) return {hex: h, f: [r, m]};
  return null;
}
function regs(d) {
  if (d.regs) return d.regs;
  const byCat = new Map(), claimed = new Set(), zoned = new Set(), label = new Map((d.opts.categories || []).map(c => [c.id >>> 0, String(c.label || '')]));
  for (const [cid, opts] of Object.entries(d.parts.partGeometry || {})) for (const e of Object.values(opts || {})) {
    const fx = e?.effects || {};
    for (const src of [fx.cabinPaint, fx.wheelPaint, fx.wheelSurface]) {
      if (!src) continue;
      for (const r of Object.keys(src.slots || {})) zoned.add(r);
      const rs = Object.keys(src.regions || {});
      if (rs.length) { if (!byCat.has(cid)) byCat.set(cid, rs); for (const r of rs) claimed.add(r); }
    }
    for (const zm of Object.values(fx.partZoneMaps || {})) for (const r of Object.keys(zm?.slots || {})) zoned.add(r);
  }
  return (d.regs = {byCat, claimed, zoned, label});
}
const FITP = {tyre_width: 'width', tyre_size: 'radius', wheel_spacing: 'spacing', camber: 'camber', rim_offset: 'rimOffset'};
function wheelFx(d, c, w) {
  const own = d.parts.partGeometry?.[String(c)]?.[String(w)]?.effects?.wheels || [];
  if (own.length) return own.map(x => ({...x}));
  const m = /^wheels\.fitment\.(.+?)(?:_([fr]))?$/.exec(d.catGroup.get(c) || ''), pr = m && FITP[m[1]];
  const n = pr && /[-+]?\d+(?:\.\d+)?/.exec(String(d.parts.labels?.[String(w)] || ''));
  return n && +n[0] ? [{axle: m[2] === 'f' ? 'front' : m[2] === 'r' ? 'rear' : 'both', property: pr, value: +n[0]}] : [];
}

function fit(look, stance) {
  const fitOf = ax => { const o = {}; for (const pr of ['rideHeight', 'camber', 'spacing', 'rimOffset', 'width', 'radius']) {
    const w = look.wheels[`${ax}:${pr}`] || look.wheels[`both:${pr}`]; if (w && Number.isFinite(+w.v)) o[pr] = +w.v - (+w.f || 0); } return o; };
  look.fit = {f: fitOf('front'), r: fitOf('rear')};
  look.fx = Object.values(look.wheelFx || {}).flat().filter(x => x.property !== 'rideHeight');
  if (stance) for (const [ax, axle] of [['f', 'front'], ['r', 'rear']]) {
    const s = stance[ax] || {};
    if (s.h) look.fit[ax].rideHeight = (look.fit[ax].rideHeight || 0) + s.h / 100;
    if (s.c) look.fx.push({axle, property: 'camber', value: s.c * Math.PI / 180});
    if (s.t) look.fx.push({axle, property: 'spacing', value: s.t / 100});
    if (s.w) look.fx.push({axle, property: 'width', value: s.w / 100});
    if (s.p) look.fx.push({axle, property: 'radius', value: s.p / 100});
  }
  for (const ax of ['f', 'r']) { const h = (look.fit[ax].rideHeight || 0) * CAL.rideScale + CAL.rideOffset / 100; if (h) look.fit[ax].rideHeight = h; else delete look.fit[ax].rideHeight; }
}

const SMOKE = p => { const v = Math.round(255 * (1 - p)).toString(16).padStart(2, '0'); return v + v + v; };
const LAMP_TINT = {
  lf: {'60c13f50': SMOKE(.1), '808b0177': SMOKE(.3), '4c177b88': SMOKE(.5), 'b576d0dd': SMOKE(.7), '094b7189': SMOKE(.9), '7cbe8f76': '5c8cff', '1696f267': '4fe3ff',
    'cdd1ee8d': '62ff6e', 'bc710f8a': 'ffa040', '8019a39f': 'ff70d2', 'f1a7326b': 'a860ff', '701cdf46': 'ff4a3a', '87781935': 'fff0a0'},
  lr: {'46439b70': SMOKE(.1), '24de9186': SMOKE(.3), '174ff8a9': SMOKE(.5), '758f0146': SMOKE(.7), 'ee04746f': SMOKE(.9), '6d956233': 'ff4a3a', '3da95474': 'ffa040',
    '85d43c26': 'ff70d2', '50bee929': 'a860ff', 'aced1616': '4fe3ff', '9ee476b4': '62ff6e'},
  // indicator tints (front if, rear ir): transmission 98..63%, then the game's own colour per option
  if: {'8e58abd0': SMOKE(.02), '7231f5b3': SMOKE(.1), '4da807bc': SMOKE(.2), '7023e483': SMOKE(.29), '8e3122cd': SMOKE(.37), '6b67bfce': 'd3e8ff',
    '9be0fd10': 'e5ffff', '587d2bd8': 'dcffd8', '8e3a7586': 'ffff19', 'fd418471': 'ffebca', 'a541695b': 'ffd5ca', '619d791b': 'ffcaec', '6ca41845': 'f4caff'},
  ir: {'6f0c1df1': SMOKE(.02), '5bac716a': SMOKE(.1), '68260ba5': SMOKE(.2), 'abef5466': SMOKE(.29), 'd191a1ee': SMOKE(.37), '9eb4c60d': 'd3e8ff',
    '59803541': 'e5ffff', '4d64a41c': 'dcffd8', '9ece0de0': 'ffff19', 'ad04da35': 'ffebca', 'c3b5e57d': 'ffd5ca', '990dafd3': 'ffcaec', '0efa82fc': 'f4caff'}};
function lampTints(ws) {
  const t = {};
  for (const w of ws) { const h = (w >>> 0).toString(16).padStart(8, '0'); for (const k of ['lf', 'lr', 'if', 'ir']) if (LAMP_TINT[k][h]) t[k] = LAMP_TINT[k][h]; }
  return Object.keys(t).length ? t : null;
}

function lookOf(d, ws, asset, {paint, stance}) {
  const geo = d.parts.partGeometry || {}, labels = d.parts.labels || {}, R = regs(d);
  const look = {zones: {}, partZones: {}, regions: {}, colours: {}, finishes: {}, meshPaint: {}, meshKeys: {}, wheels: {}, wheelFx: {}, decals: [], rim: null, rimR: null};
  const catRegions = c => R.byCat.get(String(c)) || (HQ.labelRegions?.[R.label.get(c >>> 0)] || []).filter(r => R.zoned.has(r) && !R.claimed.has(r));
  for (const w of ws) {
    const c = d.optCat.get(w);
    if (c == null) continue;
    if (c === RIM_CAT) { look.rim = w; continue; }
    const e = geo[String(c)]?.[String(w)], fx = e?.effects || {};
    let coloured = false;
    for (const src of [fx.cabinPaint, fx.wheelPaint, fx.wheelSurface]) {
      if (!src) continue;
      for (const [r, zs] of Object.entries(src.slots || {})) for (const z of zs) look.zones[z] = r;
      Object.assign(look.regions, src.regions || {});
      for (const [k, h] of Object.entries(src.colours || {})) { look.colours[k] = String(h).toLowerCase(); coloured = true; }
      Object.assign(look.finishes, src.finishes || {});
      if (src.regions) coloured = true;
    }
    for (const [n, sp] of Object.entries(fx.wheelSurface?.specular || {})) {
      const hx = /#([0-9a-f]{6})/i.exec(String(labels[String(w)] || ''))?.[1] || sp?.high_spec;
      if (/^[0-9a-f]{6}$/i.test(hx || '')) { look.colours[n] = hx.toLowerCase(); coloured = true; }
    }
    Object.assign(look.meshPaint, fx.paint || {});
    for (const [k, f] of Object.entries(fx.tyreSurfaces || {})) if (/^(rear_)?(sidewall|tread)$/.test(k) && HQ.files.has(f)) (look.surf ||= {})[k] = f;
    for (const [a, zm] of Object.entries(fx.partZoneMaps || {})) if (zm?.slots) look.partZones[a] = zm.slots;
    const wf = wheelFx(d, c, w);
    if (wf.length) { look.wheelFx[c] = wf; for (const x of wf) look.wheels[`${x.axle}:${x.property}`] = {v: x.value, f: x.factory}; }
    const grp = d.catGroup.get(c) || '';
    if (grp !== 'livery.liveries.patterns') for (const x of fx.decals || []) if (HQ.files.has(x.asset)) look.decals[grp === 'livery.liveries.body_livery' ? 'unshift' : 'push']({...x, group: grp});
    if (!coloured) {
      const t = String(labels[String(w)] || ''), f = fin(t);
      let k = null;
      if (f) { k = 'w' + w; look.colours[k] = f.hex; if (f.f) look.finishes[k] = f.f; }
      else if (/secondary body paint/i.test(t)) k = LAYER.S;
      else if (/tertiary body paint/i.test(t)) k = LAYER.T;
      else if (/primary body paint|·\s*painted\s*$|^painted$/i.test(t)) k = LAYER.P;
      const rs = k ? catRegions(c) : [];
      for (const r of rs) look.regions[r] = k;
      if (k && !rs.length && /^body\.roof/.test(grp) && /roof material/i.test(R.label.get(c >>> 0) || '')) look.meshKeys.roof = k;
    }
  }
  const fp = HQ.paint?.[asset] || {};
  for (const [k, h] of Object.entries(fp)) if (h && LAYER[k]) look.colours[LAYER[k]] = h;
  look.factoryP = fp.P || 'c8c8c8';
  const pt = typeof paint === 'string' ? {P: paint} : paint || {}, hx = h => /^#[0-9a-f]{6}$/i.test(h || '') ? h.slice(1).toLowerCase() : null;
  look.colours[LAYER.P] = hx(pt.P) || look.factoryP;
  for (const k of ['S', 'T']) if (hx(pt[k])) look.colours[LAYER[k]] = hx(pt[k]);
  for (const k of ['P', 'S', 'T']) if (pt['f' + k]) look.finishes[LAYER[k]] = pt['f' + k];
  if (pt.wheel) { if (hx(pt.wheel.hex)) look.colours['1'] = hx(pt.wheel.hex); if (pt.wheel.fin) look.finishes['1'] = pt.wheel.fin; }
  look.bonePaint = {};
  (pt.panels || []).forEach((x, i) => { if (!hx(x.hex)) return; look.colours['panel' + i] = hx(x.hex); for (const b of x.bones) look.bonePaint[b] = 'panel' + i; });
  for (const [z, r] of Object.entries(pt.rims || {})) { if (hx(r.hex)) look.colours[z] = hx(r.hex); if (r.fin) look.finishes[z] = r.fin; }
  look.coats = {}; look.specs = {};
  const lt = lampTints(ws);
  if (lt) look.tints = lt;
  fit(look, stance);
  look.rimZones = HQ.rimZones || {};
  return look;
}

const DUALLY = new Set(['bison3800', 'moocher', 'sandkingxt', 'spritz']);
const TRUCK_RIMS = new Set(Array.from({length: 14}, (_, i) => J(`rim_truck_${String(i + 1).padStart(3, '0')}`)));
export function spec(asset, d, ws, opts = {}) {
  const geo = d.parts.partGeometry || {}, pieces = [], hidden = [], missing = [];
  const src = a => (HQ.files.has(a + '.glb') ? {url: `mm-hq/${a}.glb`, meshopt: true} : null);
  for (const w of ws) {
    const c = d.optCat.get(w), e = c != null ? geo[String(c)]?.[String(w)] : null;
    if (!e) continue;
    for (const p of e.pieces || []) { const s = src(p.asset); if (s) pieces.push({src: s, mount: p.mount, matrix: p.matrix || null, asset: p.asset, parentMount: p.parentMount || null}); else missing.push(p.asset); }
    hidden.push(...(e.hide || []));
  }
  const look = lookOf(d, ws, asset, opts);
  const ts = pieces.filter(p => /^tyre_/.test(p.asset) && p.matrix).map(p => Math.hypot(p.matrix[4], p.matrix[5], p.matrix[6]));
  if (ts.length) look.tyreScale = ts.reduce((a, b) => a + b, 0) / ts.length;
  if (opts.rearSize != null) {
    const rr = (d.parts.partGeometry?.[String(J('wheel_rim_size'))]?.[String(opts.rearSize)]?.effects?.wheels || []).find(x => x.property === 'rimRatio');
    if (rr) { for (const x of look.fx) if (x.property === 'rimRatio' && x.axle === 'both') x.axle = 'front'; look.fx.push({...rr, axle: 'rear'}); }
  }
  const fac = d.opts.factory || {}, front = look.rim != null && look.rim !== Number(fac[String(RIM_CAT)]) ? look.rim : null;
  const rear = opts.rimRear != null ? opts.rimRear : front;
  const addRim = (w, corners, flip = false) => { if (!HQ.files.has(`rim_${w}.glb`)) { missing.push(`rim_${w}`); return; }
    for (const c of corners) pieces.push({src: {url: `mm-hq/rim_${w}.glb`, meshopt: true}, mount: `wheel_${c}`, rim: c, asset: `rim_${w}`, rimWord: w, flip}); };
  if (front != null) addRim(front, ['lf', 'rf']);
  if (rear != null && DUALLY.has(asset)) { addRim(rear, ['lr', 'rr'], TRUCK_RIMS.has(rear)); addRim(rear, ['lr_inr', 'rr_inr']); }
  else if (rear != null) addRim(rear, ['lr', 'rr'], !!opts.rimRearFlip && opts.rimRear != null);
  const sig = pieces.map(p => `${p.asset}@${p.mount}`).join(',') + '|h:' + hidden.join(',')
    + '|d:' + look.decals.map(x => x.asset).join(',') + '|r:' + (look.rim ?? '') + '/' + (rear ?? '') + (opts.rimRearFlip ? 'f' : '');
  return {body: {url: `mm-hq/${asset}.glb`, meshopt: true}, pieces, hidden, look, missing, sig, fsig: JSON.stringify(look.fit) + JSON.stringify(look.fx) + calSig(),
    lsig: ws.join('.') + '|' + JSON.stringify(look.colours)};
}
