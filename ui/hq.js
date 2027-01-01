// DB Stance Lab: HIGH-QUALITY CARS. The car model pack (engine/hqpack.py, served at mm-hq/) drawn by viewer3d.js
// Adapted from expcodes' Car Editor Studio in the Garage Development Build
import {CAL, calSig} from './calib.js';

export const HQ = {state: 'idle', cars: {}, files: new Set(), data: {}, paint: {}, rimZones: {}, labelRegions: {}, measured: null, steering: null};
export const J = s => { let h = 0; for (const ch of new TextEncoder().encode(String(s).toLowerCase())) { h = (h + ch) >>> 0; h = (h + (h << 10)) >>> 0; h = (h ^ (h >>> 6)) >>> 0; }
  h = (h + (h << 3)) >>> 0; h = (h ^ (h >>> 11)) >>> 0; return (h + (h << 15)) >>> 0; };
const slotCat = sl => /^x_[0-9a-f]{8}$/.test(sl) ? parseInt(sl.slice(2), 16) >>> 0 : J(sl);
const RIM_CAT = 1606258253, LAYER = {P: '7ed76b9f', S: '4c440679', T: 'a16130b6', Q: '70decfae', V: '13c5157c'};

export function index() {
  if (HQ.p) return HQ.p;
  const sg = fetch('steering.json', {cache: 'no-cache'}).then(r => (r.ok ? r.json() : null)).catch(() => null);
  const ms = fetch('measured.json', {cache: 'no-cache'}).then(r => (r.ok ? r.json() : null)).catch(() => null);
  const fw = fetch('fitwords.json', {cache: 'no-cache'}).then(r => (r.ok ? r.json() : null)).catch(() => null);
  const pw = fetch('paints.json', {cache: 'no-cache'}).then(r => (r.ok ? r.json() : null)).catch(() => null);
  HQ.p = fetch('mm-hq/index.json', {cache: 'no-cache'}).then(r => (r.ok ? r.json() : null)).then(async j => {
    HQ.measured = await ms; HQ.steering = await sg; HQ.paintWords = await pw; HQ.fitWords = await fw;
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

// Every plate design in both sizes, on every car. The pack has few of the motorcycle-size models: there the same artwork is drawn smaller.
const PLATE_CAT = 2721688626, PLATE_FRAME = 3860399160;
// The pack lists a plate only where the body itself has the place; on 48 cars one of the two is on a bumper or a tailgate.
export function platesIn(d, table, small = {}) {
  if (d.plates || !table?.length) return;
  d.plates = true;
  const geo = d.parts.partGeometry ||= {}, g = geo[PLATE_CAT] ||= {}, has = a => HQ.files.has(a + '.glb');
  for (const [w, e] of Object.entries(d.parts.partGeometry[PLATE_FRAME] || {})) {
    const p = e.pieces || [], only = Object.values(small).some(x => parseInt(x, 16) >>> 0 === +w);
    for (const m of only ? ['plate_r'] : ['plate_f', 'plate_r']) if (p.length && !p.some(q => q.mount === m)) p.push({...p[0], mount: m});
  }
  for (const [big, small, art] of table) {
    const b = `plate_${art}6c0162fc`, s = `plate_${art}7770ccf8`, bw = parseInt(big, 16) >>> 0, sw = parseInt(small, 16) >>> 0;
    if (!has(b)) continue;
    for (const w of [bw, sw]) d.optCat.set(w, PLATE_CAT);
    g[bw] = {pieces: ['plate_f', 'plate_r'].map(mount => ({asset: b, mount})), hide: g[bw]?.hide || []};
    if (!g[sw] || !has(s)) g[sw] = {pieces: [has(s) ? {asset: s, mount: 'plate_r'} : {asset: b, mount: 'plate_r', matrix: [0.6533, 0, 0, 0, 0, 0.7316, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]}], hide: []};
  }
}

export function words(d, recordHex, picks, savedHex = {}) {
  const fac = d.opts.factory || {};
  const list = recordHex?.length ? recordHex.map(h => parseInt(h, 16) >>> 0) : Object.values(fac).map(x => Number(x) >>> 0);
  for (const [sl, part] of Object.entries(picks || {})) {
    if (sl.startsWith('_')) continue;
    const cat = slotCat(sl), saved = savedHex[sl] ? parseInt(savedHex[sl], 16) >>> 0 : null;
    const hits = w => d.optCat.get(w) === cat || w === saved;
    const at = list.findIndex(hits);
    const put = part != null ? parseInt(part, 16) >>> 0 : !sl.startsWith('plate_') && fac[String(cat)] != null ? Number(fac[String(cat)]) >>> 0 : null;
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
// A spacing option carries two offsets; the second is only in its label (without one it is the same).
function wheelFx(d, c, w) {
  const n = /secondary offset ([-+]?[\d.]+)/.exec(String(d.parts.labels?.[String(w)] || ''));
  return rawWheelFx(d, c, w).map(x => x.property === 'spacing' ? {...x, second: n ? +n[1] : +x.value} : x);
}
function rawWheelFx(d, c, w) {
  const own = d.parts.partGeometry?.[String(c)]?.[String(w)]?.effects?.wheels || [];
  if (own.length) return own.map(x => ({...x}));
  const m = /^wheels\.fitment\.(.+?)(?:_([fr]))?$/.exec(d.catGroup.get(c) || ''), pr = m && FITP[m[1]];
  const n = pr && /[-+]?\d+(?:\.\d+)?/.exec(String(d.parts.labels?.[String(w)] || ''));
  return n && +n[0] ? [{axle: m[2] === 'f' ? 'front' : m[2] === 'r' ? 'rear' : 'both', property: pr, value: +n[0]}] : [];
}

// What the game was measured doing (Hash Lab's Measure page, turned into ui/measured.json by its measure_import.py).
// A curve is [[option value, how far the car really moved], ...]; past its ends it goes on as steep as it ended.
// An axle already running out of travel gives less with every cm: a Feroci got 3 cm more from -31 to -46 (19 Dec 2026). One that still
// followed in full at its end goes on in full; nothing past 30 cm was measured on those.
const past = (c, v, i, j) => { const s = Math.max(0, Math.min(1, (c[j][1] - c[i][1]) / (c[j][0] - c[i][0]))), d = v - c[i][0]; return c[i][1] + (s > 0.9 ? s * d : Math.sign(d) * s * 0.1 * (1 - Math.exp(-Math.abs(d) / 0.1))); };
export function curveAt(c, v) {
  if (!c?.length) return v;
  const n = c.length - 1, near = (i, d) => { let j = i; while (c[j + d] && Math.abs(c[j][0] - c[i][0]) < 0.03) j += d; return j; };
  if (!n) return c[0][1] + v - c[0][0];
  if (v < c[0][0]) return past(c, v, 0, near(0, 1));
  if (v > c[n][0]) return past(c, v, n, near(n, -1));
  if (v === c[0][0]) return c[0][1];
  for (let i = 1; i <= n; i++) if (v <= c[i][0]) { const [a, x] = c[i - 1], [b, y] = c[i]; return x + (y - x) * (v - a) / (b - a); }
  return c[n][1];
}
// A side effect of an option: none without a curve, no more of it past the curve's ends.
const sideAt = (c, v) => c?.length ? curveAt(c, Math.max(c[0][0], Math.min(c.at(-1)[0], v))) : 0;
// Where the game puts the wheels. Untouched, they are where the model has them (rest, track, camber per car if not).
// An option counts from the bare car. Ride height also pulls the wheels in and tips them, and a spacing's second offset
// counts on some suspensions only: known per suspension type (rigs, rigOf). Camber + leans the top in; it moves no centre.
// size: the car's own tyre radius, width and rim radius in the game (m).
const TWO_OFFSETS = /^(?!.*_truck$)/;       // every type seen so far but the trucks': swept, or cars that ship with a spacing word (Jugular, Riata rear)
const secondOf = type => HQ.measured?.rigs?.[type]?.second ?? (TWO_OFFSETS.test(type) ? 1 : 0);
// The real distance a spacing word moves a wheel on this car's axle ('f' or 'r'), in metres.
export function spacingOf(asset, ax, word) {
  const f = HQ.fitWords?.[String(word || '').toLowerCase()];
  return f?.[1] === 'spacing' ? f[2] + secondOf(HQ.measured?.rigOf?.[asset]?.[ax] || '') * f[3] : 0;
}
// Fitment words (hex) as the game adds them up: whole-car and axle slots together.
// Rim offset is the exception: a whole-car word replaces the axles' own (Hash Lab, 31 Dec 2026: +6 whole with -6 front and +6 rear read 6 on both).
const wordFx = ws => wholeOffset(ws.map(w => HQ.fitWords?.[w]).filter(f => f && f[1] !== 'rimRatio').map(([axle, property, value, second]) => ({axle, property, value, ...(second != null ? {second} : {})})));
const wholeOffset = l => l.some(x => x.property === 'rimOffset' && x.axle === 'both' && x.value) ? l.filter(x => x.property !== 'rimOffset' || x.axle === 'both') : l;

function fitMeasured(look, asset) {
  const all = CAL.measured && HQ.measured || null, me = all?.cars?.[asset] || null;
  if (me?.size) look.size = me.size;
  look.sink = {f: me?.sink?.f ?? 0.008, r: me?.sink?.r ?? 0.008};
  look.tracked = {f: me?.track?.f != null, r: me?.track?.r != null};   // the real track is known: no Flush to fender
  const add = [];
  for (const [ax, axle] of [['f', 'front'], ['r', 'rear']]) {
    const type = all?.rigOf?.[asset]?.[ax] || '', own = me?.curves || {}, rig = {...all?.rigs?.[type]}, mine = p => look.fx.filter(x => x.property === p && (x.axle === axle || x.axle === 'both'));
    const total = (p, k = 'value') => mine(p).reduce((n, x) => n + (+x[k] || 0), 0), ride = look.words[ax], cam = total('camber');
    for (const k of ['ride', 'rideShift', 'rideLean', 'camberShift']) if (own[k]?.[ax]?.length) rig[k] = own[k][ax];   // a car measured on its own: its own curves
    const fore = own.rideFore?.[ax] || rig.rideFore?.[ax];
    const h = (me?.rest?.[ax] ?? CAL.rideOffset / 100) + curveAt(rig.ride, ride);
    if (h) look.fit[ax].rideHeight = h; else delete look.fit[ax].rideHeight;
    add.push({axle, property: 'fore', value: sideAt(fore, ride)}, {axle, property: 'camber', value: cam}, {axle, property: 'camberShift', value: sideAt(rig.camberShift, cam)},
      {axle, property: 'lean', value: (me?.camber?.[ax] || 0) + sideAt(rig.rideLean, ride)},
      {axle, property: 'spacing', spacer: total('spacing') + secondOf(type) * total('spacing', 'second'), value: total('spacing') + secondOf(type) * total('spacing', 'second') + sideAt(rig.rideShift, ride) + (me?.track?.[ax] || 0)});
  }
  look.fx = [...look.fx.filter(x => x.property !== 'camber' && x.property !== 'spacing'), ...add];
}

function fit(look, stance, asset, fitWords) {
  const fitOf = ax => { const o = {}; for (const pr of ['rideHeight', 'camber', 'spacing', 'rimOffset', 'width', 'radius']) {
    const w = look.wheels[`${ax}:${pr}`] || look.wheels[`both:${pr}`]; if (w && Number.isFinite(+w.v)) o[pr] = +w.v; } return o; };   // options count from the bare car, not from its factory set
  look.fit = {f: fitOf('front'), r: fitOf('rear')};
  look.fx = Object.values(look.wheelFx || {}).flat().filter(x => x.property !== 'rideHeight');
  const byWord = !!(fitWords && HQ.fitWords);
  if (byWord) look.fx = [...look.fx.filter(x => x.property === 'rimRatio'), ...wordFx(fitWords)];
  if (stance) for (const [ax, axle] of [['f', 'front'], ['r', 'rear']]) {
    const s = stance[ax] || {};
    if (s.h) look.fit[ax].rideHeight = (look.fit[ax].rideHeight || 0) + s.h / 100;
    if (s.c && !byWord) look.fx.push({axle, property: 'camber', value: s.c * Math.PI / 180});
    if (s.t && !byWord) look.fx.push({axle, property: 'spacing', value: s.t / 100});
    if (s.w && !byWord) look.fx.push({axle, property: 'width', value: s.w / 100});
    if (s.p && !byWord) look.fx.push({axle, property: 'radius', value: s.p / 100});
  }
  look.words = {f: look.fit.f.rideHeight || 0, r: look.fit.r.rideHeight || 0};
  for (const ax of ['f', 'r']) { const h = look.words[ax] * CAL.rideScale + CAL.rideOffset / 100; if (h) look.fit[ax].rideHeight = h; else delete look.fit[ax].rideHeight; }
  fitMeasured(look, asset);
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

function lookOf(d, ws, asset, {paint, stance, fitWords}) {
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
  // the paint this car really has: its own colour words, one per layer, go over the catalogue's
  for (const k of ['P', 'S', 'T']) for (const w of ws) {
    const h = HQ.paintWords?.[k]?.[(w >>> 0).toString(16).padStart(8, '0')];
    if (h) { look.colours[LAYER[k]] = h; if (k === 'P') look.factoryP = h; } else if (h === '' && k === 'P') look.paintUnknown = true;
  }
  const pt = typeof paint === 'string' ? {P: paint} : paint || {}, hx = h => /^#[0-9a-f]{6}$/i.test(h || '') ? h.slice(1).toLowerCase() : null;
  look.colours[LAYER.P] = hx(pt.P) || look.factoryP;
  if (hx(pt.P)) look.paintUnknown = false;
  for (const k of ['S', 'T']) if (hx(pt[k])) look.colours[LAYER[k]] = hx(pt[k]);
  for (const k of ['P', 'S', 'T']) if (pt['f' + k]) look.finishes[LAYER[k]] = pt['f' + k];
  if (pt.wheel) { if (hx(pt.wheel.hex)) look.colours['1'] = hx(pt.wheel.hex); if (pt.wheel.fin) look.finishes['1'] = pt.wheel.fin; }
  look.bonePaint = {};
  (pt.panels || []).forEach((x, i) => { if (!hx(x.hex)) return; look.colours['panel' + i] = hx(x.hex); for (const b of x.bones) look.bonePaint[b] = 'panel' + i; });
  for (const [z, r] of Object.entries(pt.rims || {})) { if (hx(r.hex)) look.colours[z] = hx(r.hex); if (r.fin) look.finishes[z] = r.fin; }
  look.coats = {}; look.specs = {};
  const lt = lampTints(ws);
  if (lt) look.tints = lt;
  fit(look, stance, asset, fitWords);
  look.rimZones = HQ.rimZones || {};
  return look;
}

const DUALLY = new Set(['bison3800', 'moocher', 'sandkingxt', 'spritz']);
// Every tyre option's model. The pack lists each option on some cars only (rear ones on 8), but the models are the same for all.
const TYRE_OF = new Map(`
00fe6353:8f300c2a881cc669 0236e661:7028ef421858da5e 05381cfe:6937a08744b8f977 0757f1a8:a3069eb28439eda1 080cd216:927651a2128a1bd0
13aa41ed:192a9641dbbb4b2e 13e7e71f:a9f00fbc2d8659e3 14d06071:fd9c673d0ad7e0c5 14e82164:2b90d9a509799567 167b6d07:fe4641d57de9ea33
168c3d09:8956b2b285f4bd9a 16d23a84:c4c57efa06d2b994 16dd61c7:813e1d9422f4ec3c 18c4f848:458156af959e49bd 1b521fa9:afe8494c1f9e08ff
1be30c6f:7a0675574aafab5e 1c882215:73ef9a77bf639ef1 2235db34:8f300c2a881cc669 2346dfe9:2c9d010de889dbe4 259a7509:8f300c2a881cc669
273dd8e8:8cafc4a631989969 27d5569e:6937a08744b8f977 2840bfbc:0c38cc2a9a2eb864 285acc1b:a3069eb28439eda1 2de5c4d0:eb17e02b5efc01c3
2ef6707a:be0b1376eb18dfab 33ab00cf:b4377eaab6d4ccfa 33bc8b03:0cf2371ea2a1145b 35864086:871561dea17fb8ce 3e90c29f:1441546ba88d9f03
3fc4f01e:8fe6b6e52885b85b 4046e992:0b2eec11cde3652a 421e1400:e4919d3a04d61c00 49bf89e1:dfae0ab943cdae66 4b2d01f0:0cf2371ea2a1145b
4debbe5c:7c0907803a034867 501cf2ca:f631ce94e0c1c336 54fc39bc:7028ef421858da5e 56544852:a3069eb28439eda1 56da48e9:8f300c2a881cc669
592c0f9a:ce8d9e358a02305b 5bf4a4d8:be0b1376eb18dfab 5cd57743:be0e38db2ad691d1 63f59c43:2b90d9a509799567 64063b63:fd9c673d0ad7e0c5
667ae70e:570c73de4b577c7b 6abd5811:be0e38db2ad691d1 6b18069a:5cc45703a9bbc87b 6d37131e:a2901495a6366abd 72a04668:afe8494c1f9e08ff
786b0099:d4f9f7260cb34943 79ca7716:04c39852aac5cc5d 7edd9473:570c73de4b577c7b 7ef47217:c9bf00018a07e921 8705f01c:8956b2b285f4bd9a
89ff78f6:f5a19c3c088eafd7 8cc24139:7a2831ce38fc310b 8d7c31b0:a9f00fbc2d8659e3 8f161808:7015fa356f2395bc 93184c07:782647e978502471
9372083c:8f300c2a881cc669 949020c4:0b2eec11cde3652a 982f17ac:c9bf00018a07e921 99efa6cc:0c38cc2a9a2eb864 9bd3b884:a268a31fb0e131e9
9cd63c42:ff04f2c965ba49ec 9fdfdd32:f940187d50b15f69 a240ea58:8fe6b6e52885b85b a27f0d4b:f347a7dba40ca532 a2d9c794:7015fa356f2395bc
a311c6dd:f940187d50b15f69 a33ba191:8cafc4a631989969 a70104d4:813e1d9422f4ec3c a75ce792:73ef9a77bf639ef1 ad43cd58:f631ce94e0c1c336
ad823d7d:fe4641d57de9ea33 b10ff1e2:7a0675574aafab5e b20561ac:d4f9f7260cb34943 b2144570:a268a31fb0e131e9 b3445731:ce8d9e358a02305b
b3ebe131:a268a31fb0e131e9 ba16a6c8:ff04f2c965ba49ec bdffb90d:a2901495a6366abd c2a89517:5cc45703a9bbc87b c50b83f2:7c0907803a034867
c81d4e5b:1d9dd2075aa89af7 cab2980b:0475f183c3178f84 cb364a52:7a2831ce38fc310b cdcea2ce:eb17e02b5efc01c3 cf63d9bf:8f300c2a881cc669
d2059629:7c7b2aab74ed6342 d2d6d515:dfae0ab943cdae66 d3688fd7:1441546ba88d9f03 d651eac4:f5a19c3c088eafd7 d6665449:871561dea17fb8ce
d79b0f83:2c9d010de889dbe4 dc9945b2:458156af959e49bd dd204bd3:e4919d3a04d61c00 dffb3865:7c7b2aab74ed6342 e00aa295:04c39852aac5cc5d
e03b3294:0475f183c3178f84 e03cd06b:f347a7dba40ca532 e0560e62:c4c57efa06d2b994 e75ef7af:927651a2128a1bd0 ef62ccb8:782647e978502471
eff6a109:b4377eaab6d4ccfa f4b44ab0:8f300c2a881cc669 f5321b37:192a9641dbbb4b2e f9d1c0bf:1d9dd2075aa89af7 fedf09e7:8f300c2a881cc669
ff386b0f:458156af959e49bd`.trim().split(/\s+/).map(x => x.split(':')).map(([w, a]) => [parseInt(w, 16) >>> 0, 'tyre_' + a]));
export const tyreAsset = w => TYRE_OF.get(parseInt(w, 16) >>> 0) || null;
const BICYCLE = new Set([0x13aa41ed, 0x6d37131e, 0xe75ef7af, 0x35864086, 0xb3445731].map(w => TYRE_OF.get(w)));
const OFFROAD = new Set([0x9fdfdd32, 0x14d06071, 0xa70104d4, 0x33ab00cf].map(w => TYRE_OF.get(w)));   // tyres with a taller sidewall in the game
const TRUCK_RIMS = new Set(Array.from({length: 14}, (_, i) => J(`rim_truck_${String(i + 1).padStart(3, '0')}`)));
export function spec(asset, d, ws, opts = {}) {
  const geo = d.parts.partGeometry || {}, pieces = [], hidden = [], missing = [];
  const src = a => (HQ.files.has(a + '.glb') ? {url: `mm-hq/${a}.glb`, meshopt: true} : null);
  for (const w of ws) {
    const c = d.optCat.get(w), e = c != null ? geo[String(c)]?.[String(w)] : null;
    if (!e) continue;
    for (const p of e.pieces || []) { const s = src(p.asset); if (s) pieces.push({src: s, mount: p.mount, matrix: p.matrix || null, asset: p.asset, parentMount: p.parentMount || null}); else missing.push(p.asset); }
    // no model of this part at all: the car's own panel stays, or there would be a hole
    if (!e.pieces?.length || e.pieces.some(p => src(p.asset))) hidden.push(...(e.hide || []));
  }
  // A tyre this car has no entry for: any of its tyre entries tells where one goes. The rear slot's own goes over the rear wheels.
  const isTy = p => p.asset.startsWith('tyre_');
  const seat = [...Object.values(geo[String(J('tyres'))] || {}), ...Object.values(geo[String(J('tyres_rear'))] || {})].filter(e => e.pieces?.some(isTy));
  const put = (w, rear) => {
    const a = TYRE_OF.get(w), s = a && src(a); if (!s) return;
    const at = new Map(seat.flatMap(e => e.pieces.filter(isTy)).map(p => [p.mount, p]));
    // a few cars have no tyre entry at all: a plain seat, the wheel fit sizes the tyre anyway
    if (!at.size) for (const [m, s] of [['wheel_lf', 1], ['wheel_rf', -1], ['wheel_lr', 1], ['wheel_rr', -1]]) at.set(m, {mount: m, matrix: [0.45 * s, 0, 0, 0, 0, 0.6125, 0, 0, 0, 0, 0.6125 * s, 0, 0, 0, 0, 1]});
    for (const [mount, p] of at) {
      if (rear !== /_[lr]r$/.test(mount) && rear) continue;
      if (!rear && pieces.some(q => q.mount === mount && isTy(q))) continue;
      for (let i = pieces.length - 1; i >= 0; i--) if (pieces[i].mount === mount && isTy(pieces[i])) pieces.splice(i, 1);
      pieces.push({src: s, mount, matrix: p.matrix || null, asset: a, parentMount: p.parentMount || null});
      if (!hidden.includes(`${mount}_stock_tyre`)) hidden.push(`${mount}_stock_tyre`);
    }
  };
  const own = String(J('tyres'));
  if (opts.tyre != null && !geo[own]?.[String(opts.tyre)] && opts.tyre !== Number(d.opts.factory?.[own])) put(opts.tyre, false);
  if (opts.tyreRear != null) put(opts.tyreRear, true);
  const look = lookOf(d, ws, asset, opts);
  for (const [k, f] of Object.entries(opts.surf || {})) if (HQ.files.has(f)) (look.surf ||= {})[k] = f;
  // The rim: the axle's own size word, else the whole car's, else the car's own, as a share of the tyre radius, less what the tyre
  // takes: 0.05 road, 0.10 off-road, 0 bicycle (177 vehicles, 27 Dec 2026). A car measured at 0 keeps its whole ratio (owner's Tempesta).
  if (opts.fitWords && HQ.fitWords) {
    look.fx = look.fx.filter(x => x.property !== 'rimRatio');
    const size = axle => opts.fitWords.map(w => HQ.fitWords[w]).find(f => f?.[1] === 'rimRatio' && f[0] === axle)?.[2];
    for (const [axle, tyre] of [['front', opts.tyre], ['rear', opts.tyreRear ?? opts.tyre]]) {
      const v = size(axle) ?? size('both');
      const me = CAL.measured && HQ.measured?.cars?.[asset], asset_ = TYRE_OF.get(tyre);
      const less = me?.rimLess?.[axle[0]] === 0 || BICYCLE.has(asset_) ? 0 : OFFROAD.has(asset_) ? 0.1 : 0.05;
      if (v) look.fx.push({axle, property: 'rimRatio', value: v - less});
      else if (me?.size && less) look.fx.push({axle, property: 'rimRatioDelta', value: -less});
    }
  } else if (look.fx.some(x => x.property === 'rimRatio' && x.axle === 'both')) look.fx.push({axle: 'both', property: 'rimRatioDelta', value: -0.05});
  const fac = d.opts.factory || {}, front = look.rim != null && look.rim !== Number(fac[String(RIM_CAT)]) ? look.rim : null;
  const rear = opts.rimRear != null ? opts.rimRear : front;
  const addRim = (w, corners, flip = false) => { if (!HQ.files.has(`rim_${w}.glb`)) { missing.push(`rim_${w}`); return; }
    for (const c of corners) pieces.push({src: {url: `mm-hq/rim_${w}.glb`, meshopt: true}, mount: `wheel_${c}`, rim: c, asset: `rim_${w}`, rimWord: w, flip}); };
  if (front != null) addRim(front, ['lf', 'rf']);
  if (rear != null && DUALLY.has(asset)) { addRim(rear, ['lr', 'rr'], TRUCK_RIMS.has(rear)); addRim(rear, ['lr_inr', 'rr_inr']); }
  else if (rear != null) addRim(rear, ['lr', 'rr'], !!opts.rimRearFlip && opts.rimRear != null);
  const sig = pieces.map(p => `${p.asset}@${p.mount}`).join(',') + '|h:' + hidden.join(',')
    + '|d:' + look.decals.map(x => x.asset).join(',') + '|r:' + (look.rim ?? '') + '/' + (rear ?? '') + (opts.rimRearFlip ? 'f' : '');
  return {body: {url: `mm-hq/${asset}.glb`, meshopt: true}, pieces, hidden, look, missing, sig, fsig: JSON.stringify(look.fit) + JSON.stringify(look.fx) + JSON.stringify(look.sink || 0) + calSig(),
    lsig: ws.join('.') + '|' + JSON.stringify(look.colours)};
}
