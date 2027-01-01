import {DEFAULT as STANCE0} from './stancefx.js';
import * as HQ from './hq.js';
import {CAL, calMount, calOpen, calToggle, devMode, expHash, legacy, shopImages} from './calib.js';
import {Handles, P as HP, END, other} from './handles.js';
import * as THUMBS from './rimthumbs.js';
import * as RIDE from './ride.js';
import {tip} from './tips.js';
import {plateEditor} from './plateedit.js';
import {plateErr} from './actions.js';
THUMBS.setGate(() => !V.loading);
THUMBS.setShop(shopImages, f => HQ.HQ.files.has(f));
THUMBS.setRenderer(() => V.viewer?.renderer || null);
// A tire's picture: its shape with its own tread and sidewall. '' when the pack has no model of it.
const tyrePic = (cat, w) => { const f = x => x && HQ.HQ.files.has(cat.treadFiles[x]) ? cat.treadFiles[x] : '', a = HQ.tyreAsset(w), [t, s] = cat.treads?.[w] || []; return a && HQ.HQ.files.has(a + '.glb') ? `t:${a}|${f(t)}|${f(s)}` : ''; };
HQ.index().then(async ok => { if (!ok) return window.dispatchEvent(new CustomEvent('dbsl-thumbs', {detail: {done: 0, total: -1}}));
  const shop = shopImages(), our = (id, f) => !shop ? id : HQ.HQ.files.has(f) ? '' : 's:' + id;   // with the shop's pictures on, only the ones it lacks
  const words = [...HQ.HQ.files].map(f => /^rim_(\d+)\.glb$/.exec(f)?.[1]).filter(Boolean).map(w => our(w, `shop_rim_${w}.webp`)).filter(Boolean);
  const c = await catalogue('00000000').catch(() => null);   // the tires' treads and sidewalls are the same list for every car
  if (c?.treads) words.push(...Object.keys(c.treads).map(w => { const id = tyrePic(c, w); return id && our(id, `shop_tire_${w.toLowerCase()}.webp`); }).filter(Boolean));
  THUMBS.warm(words, () => window.dispatchEvent(new CustomEvent('dbsl-thumbs', {detail: THUMBS.WARM}))); });

const D = window.DBSL, {esc, api, toast} = D;
const root = document.getElementById('modify');
const M = {car: null, cat: null, tab: 'wheels', unlinked: false, group: {}, q: {}, open: null, draft: {}};
const TREAD = {tyres: ['tyres_tread', 'tyres_wall'], tyres_rear: ['tyres_tread_rear', 'tyres_wall_rear']};
const REAR = ['rims_rear', 'size_rear_test', 'tyres_rear', ...TREAD.tyres_rear], FRONT = ['rims', 'wheel_rim_size', 'wheel_rim_size_front', 'tyres'];
const FINISH_ORDER = ['respray_ext_bumper_f', 'respray_ext_bumper_r', 'respray_ext_bonnet', 'respray_ext_roof', 'respray_ext_mirrors',
  'respray_ext_spoiler_body', 'respray_ext_trim1', 'respray_ext_bedliner', 'respray_wheel_brake_caliper', 'respray_eng_exh_tips', 'respray_int_stitching'];
const SWATCH = {Sapphire: '#1f3f95', Licorice: '#141418', 'FR36 original (name unknown)': '#dcd9d0'};
const PAINT_FIN = {Gloss: [0.14, 0.05], 'Solid metallic': [0.3, 0.55]};
const WHEEL_COL = {'Ice White': '#eeeeea'}, WHEEL_FIN = {Gloss: [0.22, 0.6], Anodized: [0.32, 0.85], 'Matte Solid': [0.78, 0.15]};
const ICON = {
  link: '<svg viewBox="0 0 24 24"><path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/></svg>',
  unlink: '<svg viewBox="0 0 24 24"><path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7M4 4l3 3M17 17l3 3"/></svg>',
  back: '<svg viewBox="0 0 24 24"><path d="M15 5l-7 7 7 7"/></svg>'};

const slotInfo = sl => M.cat?.slots[sl];
const base = sl => { const s = D.sent(M.car.guid), m = M.car.mods?.slots?.[sl]; return sl in s ? s[sl] : m?.parts || (m?.part ?? null); };
const same = (a, b) => JSON.stringify(a ?? null) === JSON.stringify(b ?? null);
const cur = sl => sl in M.draft ? M.draft[sl] : base(sl);
const dirty = () => M.car && JSON.stringify(sorted(M.draft)) !== JSON.stringify(sorted(D.staged(M.car.guid)));
const sorted = o => Object.fromEntries(Object.entries(o).sort());
const FIT = {
  ride: {title: 'Ride height', slots: ['ride_height', 'ride_height_front', 'ride_height_rear'], none: 'Stock height',
    val: n => { const m = /(Lowered|Raised) (\d+) cm/.exec(n); return m ? (m[1] === 'Lowered' ? -m[2] : +m[2]) : 0; }, txt: v => `${v > 0 ? '+' : '−'}${Math.abs(v)} cm`},
  camber: {title: 'Camber', slots: ['wheel_camber', 'wheel_camber_front', 'wheel_camber_rear'], none: 'Stock camber',
    val: n => { const m = /Camber ([-+]?\d+(?:\.\d+)?)°/.exec(n); return m ? +m[1] : 0; }, txt: v => `${v > 0 ? '+' : '−'}${Math.abs(v).toFixed(1)}°`},
  track: {title: 'Track width', slots: ['wheel_spacing', 'wheel_spacing_front', 'wheel_spacing_rear'], none: 'Stock track',
    val: n => { const m = /Track ([-+]?\d+(?:\.\d+)?) cm/.exec(n); return m ? +m[1] : 0; }, txt: v => `${v > 0 ? '+' : '−'}${Math.abs(v)} cm`},
  offset: {title: 'Rim offset', slots: ['wheel_rim_offset', 'wheel_rim_offset_front', 'wheel_rim_offset_rear'], none: 'Stock',
    val: n => { const m = /Rim offset ([-+]?\d+) cm/.exec(n); return m ? +m[1] : 0; }, txt: v => `${v > 0 ? '+' : '−'}${Math.abs(v)} cm`},
  width: {title: 'Tire width', slots: ['wheel_width', 'wheel_width_front', 'wheel_width_rear'], none: 'Stock',
    val: n => { const m = /Tire width ([-+]?\d+(?:\.\d+)?) cm/.exec(n); return m ? +m[1] : 0; }, txt: v => `${v > 0 ? '+' : '−'}${Math.abs(v).toFixed(1)} cm`},
  profile: {title: 'Tire profile', slots: ['wheel_size', 'wheel_size_front', 'wheel_size_rear'], none: 'Stock',
    val: n => { const m = /Profile ([-+]?\d+(?:\.\d+)?) cm/.exec(n); return m ? +m[1] : 0; }, txt: v => `${v > 0 ? '+' : '−'}${Math.abs(v).toFixed(1)} cm`}};
const FIT_SLOTS = Object.values(FIT).flatMap(f => f.slots);
const fitVal = (k, p) => (p ? FIT[k].val((M.cat?.names[p]) || '') : 0);
const wordName = p => (p && M.cat?.names[p]) || '';
const rideNow = get => RIDE.rideOf(wordName, get);
let optsMemo = null;
const rideOpts = () => { RIDE.setMode(suspNow()); return (optsMemo?.cat === M.cat ? optsMemo : (optsMemo = {cat: M.cat, o: RIDE.optionsOf(wordName, sl => slotInfo(sl)?.options || [])})).o; };
const suspNow = () => M.susp || RIDE.tierOf(rideNow(cur));
const airy = () => suspNow() !== 'static';
const axOf = sl => sl === FIT.ride.slots[1] ? 'f' : sl === FIT.ride.slots[2] ? 'r' : 'both';
const liftPair = () => { const x = rideNow(cur), cups = suspNow() === 'cups'; return x.air ? (cups ? [x.lf, x.lr] : [x.lf || x.lr, x.lr || x.lf]) : M.liftPref || (cups ? [0, 0] : [1, 1]); };
const liftLinked = () => { const [a, b] = liftPair(); return !M.split.lift && a === b; };
const fitList = (k, sl) => {
  if (k !== 'ride') return [{w: null, v: 0}, ...(slotInfo(sl)?.options || []).map(w => ({w, v: fitVal(k, w)}))].sort((a, b) => a.v - b.v);
  const ax = axOf(sl), x = rideNow(cur);
  if (suspNow() === 'static') { const all = RIDE.heights(rideOpts(), 'static'), l = ax === 'both' ? all : RIDE.heightsAt(rideOpts(), ax, x.f, x.r, 0, 0).filter(v => v >= all[0] && v <= all.at(-1)); return (l.length ? l : all).map(v => ({w: null, v})); }   // one end: what fits with the other where it is
  if (suspNow() === 'cups') { const [lf, lr] = liftPair(), l = RIDE.heightsAt(rideOpts(), ax, x.f, x.r, lf, lr);  // the lifts stay
    return (l.length ? l : [ax === 'r' ? x.r : x.f]).map(v => ({w: null, v})); }
  return RIDE.airHeights(rideOpts(), ax, ax === 'f' ? x.r : x.f).map(v => ({w: null, v}));
};
// Spacing: what the game really moves the wheel, both of the word's offsets (most cars), not the first one alone.
const trackCm = (w, ax) => { const a = HQ.HQ.state === 'ok' && HQ.assetOf(M.car.model); return a ? Math.round(HQ.spacingOf(a, ax, w) * 100) : null; };
const trackNow = ax => { const [all, f, r] = FIT.track.slots, a = trackCm(cur(all), ax), b = trackCm(cur(ax === 'r' ? r : f), ax); return a == null || !(a + b) ? null : FIT.track.txt(a + b); };
function trackText(x, ax) {
  const f = trackCm(x.w, 'f'), r = trackCm(x.w, 'r'), t = v => v ? FIT.track.txt(v) : FIT.track.none;
  return f == null || !x.w ? null : ax === 'both' && f !== r ? `${t(f)} front · ${t(r)} rear` : t(ax === 'r' ? r : f);
}
const fitText = (k, x, ax = 'f') => { if (k === 'track') { const t = trackText(x, ax); if (t) return t; }
  if (!(k === 'ride' && airy())) return !x.v ? FIT[k].none : FIT[k].txt(x.v);
  const L = liftPair()[ax === 'r' ? 1 : 0], d = x.v + L; if (!L) return `${x.v ? FIT.ride.txt(x.v) : 'Stock'} · static, no air`; return `${FIT.ride.txt(x.v)} parked · ${d ? FIT.ride.txt(d) : 'stock'} driving`; };
function rideSet(hf, hr, lifts) {
  const o = rideOpts(), [all, f, r] = FIT.ride.slots;
  let w = null;
  if (airy()) {
    const [pf, pr] = lifts || liftPair(), L = (!lifts && liftLinked() && RIDE.nearLifts(o, hf, hr, pf, pr, true)) || RIDE.nearLifts(o, hf, hr, pf, pr, false);   // a height only split lifts reach still counts
    w = L && RIDE.airWords(o, hf, hr, L[0], L[1])[0];
  }
  w ||= RIDE.solve(o, suspNow(), RIDE.lifts(o)[0], hf, hr);
  if (!w) return;
  setSlot(all, w.all); setSlot(f, w.f); setSlot(r, w.r);
}
function setLift(ax, L) {
  const x = rideNow(cur), [lf, lr] = liftPair(), pair = ax === 'both' ? [L, L] : RIDE.pairFor(rideOpts(), ax, x.f, x.r, L, ax === 'f' ? lr : lf) || (ax === 'f' ? [L, lr] : [lf, L]);
  if (ax !== 'both') M.split.lift = true;
  M.liftPref = pair;
  // Owner, 19 Dec 2026: air cups lift front or rear on its own. A pair lifted alone parks at least its lift below the
  // static pair (air words start at -5), so if it does not fit here only that pair drops, by the smallest step.
  const o = rideOpts(); let h = [x.f, x.r];
  if (!RIDE.airWords(o, x.f, x.r, ...pair).length) {
    if (ax === 'both') h = RIDE.nearHeights(o, x.f, x.r, ...pair) || h;
    else { const l = RIDE.heightsAt(o, ax, x.f, x.r, ...pair), now = ax === 'f' ? x.f : x.r;
      if (!l.length) { render(); return; }
      const v = l.reduce((b, v) => Math.abs(v - now) < Math.abs(b - now) ? v : b, l[0]); h = ax === 'f' ? [v, x.r] : [x.f, v]; }
  }
  if (h[0] !== h[1]) M.split.ride = true;
  rideSet(h[0], h[1], pair); setStance(stanceNow());
}
const liftList = ax => { const x = rideNow(cur), [lf, lr] = liftPair(), o = rideOpts(); return (suspNow() === 'cups' && ax !== 'both' ? RIDE.liftsFor(o, ax, x.f, x.r, ax === 'f' ? lr : lf) : RIDE.liftsAt(o, ax, x.f, x.r, ax === 'f' ? lr : lf)).filter(L => L || ax !== 'both' || suspNow() === 'cups'); };  // cups: 0 (static) is a lift too, linked or not
const liftTxt = L => L ? `+${L} cm` : 'Static';
function liftStep(ax, d) {
  const ls = liftList(ax), L = liftPair()[ax === 'r' ? 1 : 0], i = ls.indexOf(L), n = Math.max(0, Math.min(ls.length - 1, (i < 0 ? 0 : i) + d));
  M.kbd = 'lift:' + ax; if (ls[n] !== L) setLift(ax, ls[n]); else render();
}
function fitRide() {
  if (!hasFit('ride')) return;
  const x = rideNow(cur), list = suspNow() === 'air' ? fitList('ride') : RIDE.heights(rideOpts(), 'static').map(v => ({v}));
  if (list.length) rideSet(nearest(list, x.f).v, nearest(list, x.r).v);
}
const hasFit = k => FIT[k].slots.every(slotInfo) && (k !== 'ride' || RIDE.heights(rideOpts(), 'static').length > 1);
const axleVal = (k, ax, get) => { if (k === 'ride') return rideNow(get)[ax]; const [all, f, r] = FIT[k].slots, own = get(ax === 'f' ? f : r); if (k === 'offset' && fitVal(k, get(all))) return fitVal(k, get(all));   // here the whole car's goes over the axle's
  return Math.round((fitVal(k, own) + fitVal(k, get(all))) * 100) / 100; };   // the game adds the two up
const fitLinked = k => k === 'ride' ? !M.split.ride && rideNow(cur).f === rideNow(cur).r && (suspNow() !== 'cups' || liftPair()[0] === liftPair()[1]) : !M.split[k] && !cur(FIT[k].slots[1]) && !cur(FIT[k].slots[2]);
function setSlot(sl, val) { if (same(val, base(sl))) delete M.draft[sl]; else M.draft[sl] = val; }
function setFit(k, ax, v) {
  if (k === 'ride') { const x = rideNow(cur); if (ax !== 'both') M.split.ride = true; rideSet(ax === 'r' ? x.f : v, ax === 'f' ? x.r : v); return; }
  const [all, f, r] = FIT[k].slots;
  if (ax === 'both') { setSlot(all, fitList(k, all).find(x => x.v === v)?.w ?? null); setSlot(f, null); setSlot(r, null); }
  else {
    const was = cur(all), other = ax === 'f' ? r : f;
    if (was) setSlot(other, nearest(fitList(k, other), axleVal(k, ax === 'f' ? 'r' : 'f', cur)).w);
    setSlot(all, null); const sl = ax === 'f' ? f : r; setSlot(sl, fitList(k, sl).find(x => x.v === v)?.w ?? null);
  }
}
const nearest = (list, v) => list.reduce((a, x) => Math.abs(x.v - v) < Math.abs(a.v - v) ? x : a, list[0]);
function toggleSplit(k) {
  if (k === 'ride') { if (fitLinked(k)) M.split.ride = true; else { M.split.ride = false; setFit(k, 'both', nearest(fitList(k), rideNow(cur).f).v); } return; }
  const [all, f, r] = FIT[k].slots;
  if (fitLinked(k)) { const vf = axleVal(k, 'f', cur), vr = axleVal(k, 'r', cur); M.split[k] = true; setSlot(all, null);
    setSlot(f, nearest(fitList(k, f), vf).w); setSlot(r, nearest(fitList(k, r), vr).w); }
  else { M.split[k] = false; setFit(k, 'both', nearest(fitList(k, all), axleVal(k, 'f', cur)).v); }
}
const facw = sl => (CAL.rideFactory && M.fac?.[sl]) || null;
const FAC_GROUP = {ride_height: 'performance.suspension.ride', ride_height_front: 'performance.suspension.ride_f', ride_height_rear: 'performance.suspension.ride_r',
  wheel_camber: 'wheels.fitment.camber', wheel_camber_front: 'wheels.fitment.camber_f', wheel_camber_rear: 'wheels.fitment.camber_r',
  wheel_spacing: 'wheels.fitment.wheel_spacing', wheel_spacing_front: 'wheels.fitment.wheel_spacing_f', wheel_spacing_rear: 'wheels.fitment.wheel_spacing_r',
  wheel_rim_offset: 'wheels.fitment.rim_offset', wheel_rim_offset_front: 'wheels.fitment.rim_offset_f', wheel_rim_offset_rear: 'wheels.fitment.rim_offset_r',
  wheel_width: 'wheels.fitment.tyre_width', wheel_width_front: 'wheels.fitment.tyre_width_f', wheel_width_rear: 'wheels.fitment.tyre_width_r',
  wheel_size: 'wheels.fitment.tyre_size', wheel_size_front: 'wheels.fitment.tyre_size_f', wheel_size_rear: 'wheels.fitment.tyre_size_r'};
const STANCE_GROUP = new Set(Object.values(FAC_GROUP));
function factoryStance(d) {
  const fac = d.opts.factory || {}, byGroup = new Map((d.opts.categories || []).map(c => [c.group, c.id >>> 0]));
  return Object.fromEntries(Object.entries(FAC_GROUP).map(([sl, g]) => { const w = fac[String(byGroup.get(g))];
    return [sl, w != null ? (Number(w) >>> 0).toString(16).padStart(8, '0') : null]; }));
}
const stanceNow = () => { const s = cur('_stance'), o = s ? {...STANCE0, ...s, f: {...STANCE0.f, ...s.f}, r: {...STANCE0.r, ...s.r}} : structuredClone(STANCE0);
  if (M.cat) for (const ax of ['f', 'r']) {
    if (hasFit('ride')) o[ax].h = axleVal('ride', ax, cur) - axleVal('ride', ax, facw);
    if (hasFit('camber')) o[ax].c = -(axleVal('camber', ax, cur) - axleVal('camber', ax, facw));
    if (hasFit('track')) o[ax].t = axleVal('track', ax, cur) - axleVal('track', ax, facw);
    if (hasFit('width')) o[ax].w = axleVal('width', ax, cur) - axleVal('width', ax, facw);
    if (hasFit('profile')) o[ax].p = axleVal('profile', ax, cur) - axleVal('profile', ax, facw);
  }
  if (M.cat && M.airUp && airy()) for (const ax of ['f', 'r']) {
    o[ax].h += rideNow(cur)['l' + ax];
  }
  if (M.cat && !M.airUp && airy() && CAL.airDrop) for (const ax of ['f', 'r']) o[ax].h += CAL.airDrop;
  o.link = false;
  return o; };
function setStance(s, redraw = true) {
  delete M.draft._stance;
  stanceChanged();
  if (redraw) render();
  else { const n = Object.keys(M.draft).length, d = dirty(); document.getElementById('mod-count').textContent = d ? 'Not confirmed yet' : n ? `${n} change${n > 1 ? 's' : ''} on the work order` : ''; document.getElementById('mod-confirm').disabled = !d; }
}
function fitSlider(k, label, ax, list, v) {
  const i = list.indexOf(nearest(list, v)), id = `fit:${k}:${ax}`;
  return `<div class="slide${M.kbd === id ? ' kbd' : ''}"><span>${label}</span><b id="fit-${k}-${ax}">${k === 'track' && ax !== 'both' && trackNow(ax) || fitText(k, list[i], ax)}</b>
    <div class="stepper"><button class="step-b" data-step="-1" data-fit="${k}" data-ax="${ax}" aria-label="${label}: one step down"${i ? '' : ' disabled'}>−</button>
    <input type="range" min="0" max="${list.length - 1}" step="1" value="${i}" data-fit="${k}" data-ax="${ax}" aria-label="${label}">
    <button class="step-b" data-step="1" data-fit="${k}" data-ax="${ax}" aria-label="${label}: one step up"${i < list.length - 1 ? '' : ' disabled'}>+</button></div></div>`;
}
function fitStep(k, ax, d) {
  if (ax === 'both' && !fitLinked(k)) { fitStep(k, 'f', d); fitStep(k, 'r', d); M.kbd = `fit:${k}:${ax}`; return; }
  const [all, f, r] = FIT[k].slots, list = fitList(k, ax === 'both' ? all : ax === 'f' ? f : r);
  const now = ax === 'both' ? (k === 'ride' ? axleVal(k, 'f', cur) : fitVal(k, cur(all))) : axleVal(k, ax, cur);
  const i = list.indexOf(nearest(list, now)), n = Math.max(0, Math.min(list.length - 1, i + d));
  if (n === i) return;
  M.kbd = `fit:${k}:${ax}`;
  setFit(k, ax, list[n].v); setStance(stanceNow(), true);
}
// Owner, 27 Dec 2026: from about 19 cm up, the game leaves the wheels hanging above the ground.
const FLOAT_CM = 19;
const floatAxles = () => { const x = rideNow(cur), l = airy() ? liftPair() : [0, 0]; return [x.f + l[0] >= FLOAT_CM && 'front', x.r + l[1] >= FLOAT_CM && 'rear'].filter(Boolean); };
const floatHtml = () => { const a = floatAxles(); return `<div id="float-note">${a.length ? `<p class="warn-note"><b>Wheels may float in game</b>From about +${FLOAT_CM} cm, the ${a.join(' and ')} wheels can hang above the ground. This view can’t show it.</p>` : ''}</div>`; };
function fitHtml(k) {
  if (!hasFit(k)) return '';
  const linked = fitLinked(k), [all, f, r] = FIT[k].slots;
  return `<section class="axle ride"><h4><span${tip(k)}>${FIT[k].title}</span></h4>
    ${linked ? fitSlider(k, 'Front and rear', 'both', fitList(k, all), axleVal(k, 'f', cur))
      : fitSlider(k, 'Front', 'f', fitList(k, f), axleVal(k, 'f', cur)) + fitSlider(k, 'Rear', 'r', fitList(k, r), axleVal(k, 'r', cur))}
    <button class="axle-link${linked ? ' on' : ''}" data-fit-link="${k}"${tip('link')}>${linked ? ICON.link + 'Rear matches front' : ICON.unlink + 'Rear set on its own'}</button>${k === 'ride' ? floatHtml() : ''}</section>`;
}
const range = t => { rideOpts(); const o = optsMemo.o; RIDE.setMode(t === 'static' ? 'static' : 'air');
  let l = t === 'static' ? RIDE.heights(o, 'static') : RIDE.airHeights(o, 'both');
  if (t === 'cups') { RIDE.setMode('cups'); const lo = RIDE.cupsLow(o); RIDE.setMode('static'); const s = RIDE.heights(o, 'static'); l = [lo, s.at(-1)]; }  // static floor, a lifted pair drops by its lift more
  RIDE.setMode(suspNow()); if (!l.length) return '';
  const cm = v => `${v < 0 ? '−' : '+'}${Math.abs(v)}`;
  return `${cm(l[0])} to ${cm(l.at(-1))} cm`; };
function liftSlider(label, ax) {
  const ls = liftList(ax), L = liftPair()[ax === 'r' ? 1 : 0], i = Math.max(0, ls.indexOf(L)), id = 'lift:' + ax;
  return `<div class="slide${M.kbd === id ? ' kbd' : ''}"><span>${label}</span><b>${liftTxt(L)}${ls.length > 1 ? ` · ${liftTxt(ls[0])} to ${liftTxt(ls.at(-1))} here` : ' · the only lift here'}</b>
    <div class="stepper"><button class="step-b" data-lift-step="-1" data-ax="${ax}" aria-label="${label}: one step down"${i ? '' : ' disabled'}>−</button>
    <input type="range" min="0" max="${Math.max(0, ls.length - 1)}" step="1" value="${i}" data-lift data-ax="${ax}" aria-label="${label}"${ls.length > 1 ? '' : ' disabled'}>
    <button class="step-b" data-lift-step="1" data-ax="${ax}" aria-label="${label}: one step up"${i < ls.length - 1 ? '' : ' disabled'}>+</button></div></div>`;
}
function liftHtml() {
  if (!hasFit('ride') || !airy()) return '';
  const linked = liftLinked();
  return `<section class="axle ride" id="lift-box"><h4><span${tip('lift')}>Lift range</span></h4>
    ${linked ? liftSlider('Front and rear', 'both') : liftSlider('Front', 'f') + liftSlider('Rear', 'r')}
    <button class="axle-link${linked ? ' on' : ''}" data-lift-link${tip('link')}>${linked ? ICON.link + 'Rear matches front' : ICON.unlink + 'Rear set on its own'}</button>
    <div class="air-row"><button class="air-btn${M.airUp ? ' on' : ''}" data-st-air${tip('airUp')}>${M.airUp ? 'Air out' : 'Air up'}</button>
      <span class="dim">Showing the ${M.airUp ? 'driving' : 'parked'} height · A</span></div>
    ${suspNow() === 'cups' ? '<p class="dim">Air cups: static down to −8 cm. A lifted pair can park lower by its lift; lifting one pair alone drops it just enough to fit.</p>' : ''}</section>`;
}
// The two kits set the angle themselves (0.95 and 1.31 radians in the game's lists), so they are drawn exactly.
const STEER = 'x_4c41a65e', STOCK_DEG = 40;   // 40 is ours, for a car Hash Lab's steering test has not measured (ui/steering.json)
const steerDeg = p => +(/(\d+)°/.exec(p ? nameOf(STEER, p) : '') || [])[1] || null;
const ownDeg = () => HQ.HQ.steering?.cars?.[HQ.assetOf(M.car.model)] ?? null;   // one angle, or [left, right] wheel in a left turn
const lockNow = () => steerDeg(cur(STEER)) || ownDeg() || STOCK_DEG;
const canTurn = () => !!V.viewer?.loaded && V.viewer.steer.list.length > 0;
function turnWheels(on = !V.viewer.steer.on) { if (!canTurn()) return; V.viewer.steer.set(on, lockNow()); tools(); if (M.tab === 'stance') render(); }
function steerHtml() {
  if (!slotInfo(STEER)) return '';
  const now = cur(STEER), own = now && !steerDeg(now) ? now : base(STEER) && !steerDeg(base(STEER)) ? base(STEER) : null, on = !!V.viewer?.steer.on, deg = steerDeg(now), mine = ownDeg(), own_ = mine && Math.round(Math.max(...[mine].flat()));
  const list = [own, ...slotInfo(STEER).options.filter(steerDeg).sort((a, b) => steerDeg(a) - steerDeg(b))];
  return `<section class="axle${STEER in M.draft ? ' changed' : ''}"><h4><span${tip('steer')}>Steering angle</span>${slotInfo(STEER).untested ? ' <em class="dim" title="Not in this car’s own mod list. Written as a word only; not tested in game.">untested</em>' : ''}</h4>
    <div class="susp steer">${list.map(p => `<button class="${p === now || (!deg && p === own) ? 'on' : ''}" data-steer="${p ?? ''}"><b>${steerDeg(p) ? steerDeg(p) + '°' : own_ ? `Stock ${own_}°` : 'Stock'}</b></button>`).join('')}</div>
    <div class="air-row"><button class="air-btn${on ? ' on' : ''}" data-st-turn${tip('turned')}>${on ? 'Straighten wheels' : 'Turn wheels'}</button>
      <span class="dim">${on ? deg || own_ ? `Showing full lock, ${deg || own_}°` : `Showing about ${STOCK_DEG}°: this car’s stock angle isn’t known` : 'Shows full lock in 3D'} · T</span></div></section>`;
}
// ---------- 3D handles (owner, 29 Dec 2026): click a part on the car, drag its arrows. Front and rear are picked on their own.
// Every step comes from the lists above, which are the game's own for this car; a handle has no numbers of its own.
const at3 = () => M.at || 'f', AXI = {f: 1, r: 2};
const sizeOf = ax => ax === 'r' ? 'size_rear_test' : slotInfo('wheel_rim_size_front') ? 'wheel_rim_size_front' : 'wheel_rim_size';
const has3 = (k, ax = at3()) => k === 'size' ? !!slotInfo(sizeOf(ax)) : k === 'lift' ? hasFit('ride') && airy() : hasFit(k);
const keys3 = part => M.cat ? Object.keys(HP).filter(k => HP[k].part === part && has3(k)) : [];
const ratioOf = (sl, w) => HQ.HQ.fitWords?.[w]?.[2] ?? Math.round((0.63 + 0.01 * sizeNum(sl, w)) * 100) / 100;
function sizeRows(ax) {   // the car's own rim sits among the numbered sizes where it belongs
  const sl = sizeOf(ax), own = HQ.HQ.measured?.cars?.[HQ.assetOf(M.car.model)]?.size?.[ax], stock = own?.rim ? own.rim / own.r : 0.7;
  return [{w: null, v: stock - 1e-6}, ...slotInfo(sl).options.map(w => ({w, v: ratioOf(sl, w)}))].sort((a, b) => a.v - b.v);
}
const wholeSize = () => slotInfo('wheel_rim_size') ? cur('wheel_rim_size') : null;
const sizeWord = ax => cur(sizeOf(ax)) ?? (wholeSize() ? slotInfo(sizeOf(ax)).options.find(w => sizeNum(sizeOf(ax), w) === sizeNum('wheel_rim_size', wholeSize())) ?? null : null);
function ownSizes() { if (!wholeSize() || sizeOf('f') === 'wheel_rim_size') return; const w = {f: sizeWord('f'), r: sizeWord('r')}; if (!w.f || !w.r) return;   // 18 cars have a size of their own with no number: it stays under the pair's own word
  setSlot('wheel_rim_size', null); for (const ax of ['f', 'r']) setSlot(sizeOf(ax), w[ax]); }
const list3 = (k, ax) => k === 'size' ? sizeRows(ax).map(x => x.v) : k === 'lift' ? liftList(ax) : [...new Set(fitList(k, FIT[k].slots[AXI[ax]]).map(x => x.v))];
const val3 = (k, ax) => k === 'size' ? sizeRows(ax).find(x => x.w === sizeWord(ax))?.v ?? 0 : k === 'lift' ? liftPair()[ax === 'r' ? 1 : 0] : axleVal(k, ax, cur);
const nearV = (l, v) => l.reduce((b, x) => Math.abs(x - v) < Math.abs(b - v) ? x : b, l[0]);
const stock3 = (k, ax) => k === 'size' ? sizeRows(ax).find(x => x.w == null).v : nearV(list3(k, ax), 0);
const place3 = ax => V.viewer?.loaded ? V.viewer.handles?.at(ax) : null;
function text3(k, ax, full) {
  const p = full && place3(ax), dia = r => p ? ` · Ø ${(r * 200).toFixed(1)} cm` : '', v = val3(k, ax);
  if (k === 'size') { const w = sizeWord(ax); return (w ? 'Size ' + sizeNum(sizeOf(ax), w) : 'Stock') + dia(p?.rim); }
  if (k === 'lift') return liftTxt(v);
  return (k === 'track' && trackNow(ax) || (v ? FIT[k].txt(v) : 'Stock')) + (k === 'profile' ? dia(p?.R) : '');
}
const sgnCm = v => v ? FIT.ride.txt(v) : 'at stock';
const GAP_CM = 20;   // further apart than any car we measured in game
function note3(k, ax, lim) {
  const v = val3(k, ax), p = ['width', 'track', 'camber'].includes(k) ? V.viewer?.handles?.poke(ax) : null;
  if (p != null) return Math.abs(p) < 0.5 ? 'Tire top flush with fender' : `Tire top ${Math.abs(p).toFixed(1)} cm ${p > 0 ? 'past' : 'inside'} fender`;
  if (k === 'lift') return v ? `Driving ${sgnCm(axleVal('ride', ax, cur) + v)}` : 'No air on this pair';
  if (k === 'ride' && v + (airy() ? val3('lift', ax) : 0) >= FLOAT_CM) return 'Wheels may float in game';
  if (k === 'ride' && lim) { const all = RIDE.heights(rideOpts(), 'static'); if (suspNow() === 'static' && v > all[0] && v < all.at(-1)) return `Move the ${END[other(ax)].toLowerCase()} to go further`; }
  if (k === 'ride' && Math.abs(v - val3('ride', other(ax))) >= GAP_CM) return 'Big front/rear gap: may sit differently in game';
  if (k === 'ride' && airy()) return `Driving ${sgnCm(v + val3('lift', ax))}`;
  return lim ? 'As far as it goes' : '';
}
function set3(k, ax, v) {
  if (k === 'size') { ownSizes(); setSlot(sizeOf(ax), sizeRows(ax).find(x => x.v === v)?.w ?? null); }
  else if (k === 'lift') { setLift(ax, v); return; }
  else { if (k !== 'ride') M.split[k] = true; setFit(k, ax, v); }
  delete M.draft._stance; draw3d(); patch3();
}
function step3(k, d) {
  if (!keys3(M.part).includes(k)) return;
  const ax = at3(), l = list3(k, ax), i = l.indexOf(nearV(l, val3(k, ax))), n = Math.max(0, Math.min(l.length - 1, i + d));
  if (k === 'lift' || k === 'ride') M.airUp = k === 'lift';
  const h = V.viewer?.handles; if (h) h.key = k;
  if (n !== i) set3(k, ax, l[n]); render(); draw3d();
}
// The same thing on the other axle, found by its name in the game's lists.
const twin = (from, to, w) => w == null ? null : opts(to).find(p => p != null && nameOf(to, p) === nameOf(from, w)) ?? null;
const stockWord = sl => slotInfo(sl)?.stock?.[0] ?? null;
const rearOf = w => w == null ? null : rearMaps().toRear.get(w) ?? null;
const follows = what => D.toast(`The rear ${what} follow the front: the game has no rear version of this one. Pick a rear one to split them.`);
// An empty rear slot wears what the front has. Before the front changes, the rear gets its own.
function pinWheels() { if (cur('rims_rear') || !slotInfo('rims_rear')) return; const r = rearOf(cur('rims') ?? stockWord('rims')); if (r) setSlot('rims_rear', r); else follows('wheels'); }
function pinTyres() {
  if (cur('tyres_rear') || !slotInfo('tyres_rear')) return;
  const w = cur('tyres') ?? stockWord('tyres'), r = twin('tyres', 'tyres_rear', w); if (!r) { follows('tires'); return; }
  const surf = TREAD.tyres.map((x, i) => slotInfo(x) && slotInfo(TREAD.tyres_rear[i]) ? twin(x, TREAD.tyres_rear[i], cur(x)) : null);
  setSlot('tyres_rear', r); treadSet('tyres_rear'); surf.forEach((s, i) => { if (s) setSlot(TREAD.tyres_rear[i], s); });
}
const KEYS3 = {wheels: ['size', 'offset', 'width', 'profile'], stance: ['camber', 'track', 'ride', 'lift']};
const rimAt = ax => rimIndex().canon(ax === 'r' && cur('rims_rear') ? rearMaps().toFront.get(cur('rims_rear')) ?? cur('rims_rear') : cur('rims'));
const tyreAt = ax => { const sl = ax === 'r' && cur('tyres_rear') ? 'tyres_rear' : 'tyres', w = cur(sl) ?? stockWord('tyres'); return [w == null ? '' : nameOf(sl, w), ...TREAD[sl].map(x => slotInfo(x) && cur(x) ? nameOf(x, cur(x)) : '')].join('|'); };
const same3 = () => { const st = M.tab === 'stance'; return KEYS3[st ? 'stance' : 'wheels'].filter(k => has3(k, 'f') && has3(k, 'r')).every(k => Math.abs(val3(k, 'f') - val3(k, 'r')) < 1e-3) && (st || rimAt('f') === rimAt('r') && tyreAt('f') === tyreAt('r')); };
const snap3 = () => ({draft: structuredClone(M.draft), susp: M.susp, liftPref: M.liftPref, split: {...M.split}});
const mark3 = was => { M.undo = {was, now: JSON.stringify(sorted(M.draft))}; render(); draw3d(); };
function copy3() {
  const was = snap3(), ax = at3(), o = other(ax);
  if (M.tab === 'stance') {
    for (const k of ['camber', 'track']) if (hasFit(k)) { M.split[k] = true; setFit(k, ax, nearV(list3(k, ax), val3(k, o))); }
    if (hasFit('ride')) { const h = axleVal('ride', o, cur), L = liftPair()[o === 'r' ? 1 : 0]; rideSet(h, h, [L, L]); }
  } else {
    if (ax === 'r') { for (const sl of ['rims_rear', 'tyres_rear', ...TREAD.tyres_rear]) if (slotInfo(sl)) setSlot(sl, null); }
    else {
      if (cur('rims_rear')) setSlot('rims', rearMaps().toFront.get(cur('rims_rear')) ?? cur('rims'));
      if (cur('tyres_rear')) { setSlot('tyres', twin('tyres_rear', 'tyres', cur('tyres_rear')) ?? cur('tyres')); TREAD.tyres.forEach((x, i) => { if (slotInfo(x)) setSlot(x, twin(TREAD.tyres_rear[i], x, cur(TREAD.tyres_rear[i]))); }); }
    }
    for (const k of KEYS3.wheels) if (has3(k, ax)) { if (k === 'size') { ownSizes(); const w = sizeWord(o); setSlot(sizeOf(ax), w == null ? null : slotInfo(sizeOf(ax)).options.find(x => sizeNum(sizeOf(ax), x) === sizeNum(sizeOf(o), w)) ?? null); } else { M.split[k] = true; setFit(k, ax, nearV(list3(k, ax), val3(k, o))); } }
  }
  mark3(was);
}
function stockPair3() {
  const was = snap3(), ax = at3(), rear = ax === 'r';
  if (M.tab === 'stance') for (const k of ['camber', 'track', 'ride']) { if (hasFit(k)) { if (k !== 'ride') M.split[k] = true; setFit(k, ax, stock3(k, ax)); } }
  else {
    for (const k of KEYS3.wheels) if (has3(k, ax)) { if (k === 'size') { ownSizes(); setSlot(sizeOf(ax), null); } else { M.split[k] = true; setFit(k, ax, 0); } }
    if (!rear) { pinWheels(); setSlot('rims', null); if (slotInfo('tyres')) { pinTyres(); setSlot('tyres', null); for (const x of TREAD.tyres) if (slotInfo(x)) setSlot(x, null); } }
    else { setSlot('rims_rear', cur('rims') ? rearOf(stockWord('rims')) : null); if (slotInfo('tyres_rear')) { setSlot('tyres_rear', cur('tyres') ? twin('tyres', 'tyres_rear', stockWord('tyres')) : null); if (cur('tyres_rear')) treadSet('tyres_rear'); else for (const x of TREAD.tyres_rear) if (slotInfo(x)) setSlot(x, null); } }
  }
  mark3(was);
}
function undo3() { const u = M.undo?.was; if (!u) return; M.draft = u.draft; M.susp = u.susp; M.liftPref = u.liftPref; M.split = u.split; M.undo = null; render(); draw3d(); }
const pick3 = (part, ax = at3(), move) => { const v = V.viewer; if (v?.loaded && v.handles) v.handles.choose(part, ax, move); else { M.part = part; M.at = ax; render(); } };
function goTab(t) {
  if (t === M.tab) return;
  M.tab = t; M.open = null; M.cfg = null;
  if (M.part && !legacy()) pick3(t === 'stance' && keys3('susp').length ? 'susp' : t === 'wheels' ? 'rim' : null); else render();
}
const API3 = {on: () => !legacy() && !!M.cat && !!M.car && /^(wheels|stance)$/.test(M.tab) && !!V.viewer?.loaded && !PE.isOpen && !calOpen(), tab: () => M.tab,
  keys: keys3, list: list3, val: val3, stock: stock3, text: text3, note: note3, set: set3,
  grab: k => { const up = k === 'lift' ? true : k === 'ride' ? false : M.airUp; if (up !== M.airUp) { M.airUp = up; draw3d(); } }, drop: () => render(),
  picked: (part, ax) => { M.part = part; M.at = ax; render(); }, hot: k => root.querySelectorAll('.h3-val').forEach(b => b.classList.toggle('hot', b.dataset.h3k === (k || V.viewer?.handles?.key))),
  pad: () => !legacy() && M.tab === 'wheels' ? document.getElementById('wstrip')?.offsetHeight || 0 : 0};
function patch3() {   // while a handle is held only the numbers change
  root.querySelectorAll('.h3-val').forEach(b => { b.querySelector('b').textContent = text3(b.dataset.h3k, at3()); });
  const n = document.getElementById('mod-count'); if (n) n.textContent = dirty() ? 'Not confirmed yet' : '';
}
function head3(st) {
  const ax = at3(), sel = !!M.part, seg = (attr, list, on) => `<div class="h3-seg">${list.map(([k, n]) => `<button data-${attr}="${k}" class="${on === k ? 'on' : ''}" aria-pressed="${on === k}">${n}</button>`).join('')}</div>`;
  if (M.undo && M.undo.now !== JSON.stringify(sorted(M.draft))) M.undo = null;
  const axes = seg('h3ax', [['f', st ? 'Front suspension' : 'Front wheels'], ['r', st ? 'Rear suspension' : 'Rear wheels']], sel ? ax : '');
  if (!sel) return `<section class="axle h3">${axes}<p class="dim h3-hint">${st ? 'Click the front or rear wheel on the car to set its suspension.' : 'Click a rim or a tire on the car.'}</p></section>`;
  const eq = same3(), o = END[other(ax)].toLowerCase(), hot = V.viewer?.handles?.hot || V.viewer?.handles?.key;
  return `<section class="axle h3">${axes}${st ? '' : seg('h3part', [['rim', 'Rim'], ['tire', 'Tire']], M.part)}
    <div class="h3-vals">${keys3(M.part).map(k => { const l = list3(k, ax), v = nearV(l, val3(k, ax)); return `<div class="h3-val${hot === k ? ' hot' : ''}" data-h3k="${k}" style="--c:${HP[k].c}"><i></i><span${tip({size: 'rimSize', lift: 'lift'}[k] || k)}>${HP[k].name}</span>
      <button data-h3s="-1" aria-label="${HP[k].name} down"${v === l[0] ? ' disabled' : ''}>−</button><b>${text3(k, ax)}</b><button data-h3s="1" aria-label="${HP[k].name} up"${v === l.at(-1) ? ' disabled' : ''}>+</button></div>`; }).join('')}</div>
    <div class="h3-acts"><button data-h3copy${eq ? ' disabled' : ''}>${eq ? `Same as ${o}` : `Copy from ${o}`}</button><button data-h3stock>Stock</button>${M.undo ? '<button data-h3undo>Undo</button>' : ''}</div></section>`;
}
const RELIEF = '<svg width="0" height="0" aria-hidden="true" style="position:absolute"><filter id="relief" x="0" y="0" width="1" height="1" color-interpolation-filters="sRGB"><feColorMatrix values="1 1 0 0 -.78 1 1 0 0 -.78 1 1 0 0 -.76 0 0 0 1 0"/></filter></svg>';
const TYP = [['tyre', 'Whole tire'], ['tread', 'Tread'], ['wall', 'Sidewall']];
const tireOn = () => !legacy() && M.tab === 'wheels' && M.part === 'tire' && !!slotInfo(tyreSlot());
const tireX = () => { const sl = tyreSlot(), x = {tread: TREAD[sl][0], wall: TREAD[sl][1]}[M.typ]; return x && slotInfo(x) ? x : sl; };
function wheels3Html() {
  if (!opts('rims').length) return '<p class="empty">This car takes no wheels from the shop</p>';
  let pick = '';
  if (tireOn()) {
    const x = tireX(), sl = tyreSlot(), fams = TYRE_GROUPS.map(([t]) => t).filter((t, i) => opts(x).some(p => p != null && tyreFam(nameOf(x, p)) === i)); tyFamFit(fams);
    pick = `<section class="axle"><h4><span${tip(x === sl ? 'tyres' : M.typ)}>${END[at3()]} tire</span></h4><div class="h3-seg">${TYP.filter(([k], i) => !i || slotInfo(TREAD[sl][i - 1])).map(([k, n]) => `<button data-typ="${k}" class="${(M.typ || 'tyre') === k ? 'on' : ''}">${n}</button>`).join('')}</div>
      ${tyFamPick(fams)}<div id="ty-own">${tyreOwn(sl)}</div></section>`;
  } else if (M.part) pick = wheelFind();   // first which wheels, then which design
  return head3(false) + pick;
}
const suspBox = () => { const t = suspNow(), tier = (k, b, sub) => `<button class="${t === k ? 'on' : ''}" data-st-type="${k}"><b>${b}</b><span>${sub}</span></button>`;
  return hasFit('ride') ? `<section class="axle"><h4><span${tip('susp')}>Suspension</span><small>whole car</small></h4><div class="susp">
      ${tier('static', 'Static', range('static'))}${tier('air', 'Air Lift', range('air'))}${tier('cups', 'Air cups', range('cups'))}</div>${airy() && !legacy() ? `<div class="air-row"><button class="air-btn${M.airUp ? ' on' : ''}" data-st-air${tip('airUp')}>${M.airUp ? 'Air out' : 'Air up'}</button>
      <span class="dim">Showing the ${M.airUp ? 'driving' : 'parked'} height · A</span></div>` : ''}</section>` : ''; };
const stance3Html = () => `${keys3('susp').length ? head3(true) : ''}${suspBox()}${floatHtml()}${steerHtml()}<button class="mod-reset st-reset" data-st-reset${tip('resetStance')}>Reset stance</button>`;
function strip3() {   // the row under the car, for tires: whole ones close up, or treads and sidewalls on their own
  const x = tireX(), list = tyreList(x), now = cur(x), sl = tyreSlot(), whole = x === sl;
  const pic = p => { if (p == null) return `<span class="wstock">${sl === 'tyres_rear' ? 'MATCH FRONT' : 'STOCK'}</span>`; if (!whole) return surfPic(x, p);
    const id = tyrePic(M.cat, p); return id ? `<img data-rim="${id}" data-shop="shop_tire_${p.toLowerCase()}.webp" alt="">` : surfPic(x, p); };
  return {sig: `t|${x}|${M.tyFam || ''}|${list.length}`, now, head: `<b class="wname">${esc(nameOf(x, now)).toUpperCase()}</b><span class="grow"></span><span class="wcount">${END[at3()].toUpperCase()} · ${list.length} ${whole ? 'tires' : x === TREAD[sl][0] ? 'treads' : 'sidewalls'}</span>`,
    html: () => `<div class="wrow${whole ? '' : ' surf'}" id="wrow">${list.map(p => `<button class="wcard" data-sl="${x}" data-typick="${p ?? ''}" title="${esc(nameOf(x, p))}">${pic(p)}<span>${esc(nameOf(x, p))}</span></button>`).join('')}</div>`};
}
const XKEY = 'dbsl.xray', seeThrough = () => { try { return localStorage.getItem(XKEY) === '1'; } catch { return false; } };
const canSee = () => M.tab === 'stance' && !!V.viewer?.loaded && Object.keys(V.viewer.susp.ends).length > 0;
function see(on = seeThrough()) { try { on ? localStorage.setItem(XKEY, '1') : localStorage.removeItem(XKEY); } catch {} const x = V.viewer?.xray; if (!x || !M.cat) return; if (hasFit('ride')) x.light(undefined, undefined, suspNow()); x.set(on && canSee()); }
window.addEventListener('dbsl-shopimg', () => { const el = document.getElementById('wstrip'); if (el) { delete el.dataset.sig; renderStrip(); } });
window.addEventListener('dbsl-controls', () => { if (!M.car) return; if (legacy() && M.part) { pick3(null); } M.axle = null; render(); draw3d(); });
function stanceHtml() {
  return `<p class="saved-note"><span class="saved-tag">Written to the save</span> These are the game’s own tuning options. Everything here is possible in game; some combinations are blocked on purpose.</p>
    ${suspBox()}
    ${fitHtml('ride')}${liftHtml()}${fitHtml('camber')}${fitHtml('track')}${steerHtml()}
    <button class="mod-reset st-reset" data-st-reset${tip('resetStance')}>Reset stance</button>`;
}

// The game keeps a tyre's tread and sidewall apart from its shape: a tyre picked here brings its own along.
const treadSet = sl => TREAD[sl].forEach((x, i) => { if (slotInfo(x)) setSlot(x, M.cat.treads[cur(sl)]?.[i] ?? null); });
const treadOff = sl => { const w = M.cat.treads?.[cur(sl)]; return !!w && TREAD[sl].some((x, i) => w[i] && slotInfo(x) && cur(x) !== w[i]); };
function treadPick(sl) {
  if (sl in M.draft) treadSet(sl); else for (const x of TREAD[sl]) delete M.draft[x];
  if (sl === 'tyres' && cur('tyres_rear') && !TREAD.tyres_rear.some(x => cur(x))) treadSet('tyres_rear');   // or the rear would wear the front's
}
function stage(sl, val) {
  if (val === base(sl)) delete M.draft[sl]; else M.draft[sl] = val;
  if (TREAD[sl] && M.cat.treads) treadPick(sl);
  render(); draw3d();
}
export const nameWith = (cat, sl, p) => { const M = {cat};
  if (p == null) return M.cat.slots[sl]?.stockName ? M.cat.slots[sl].stockName : REAR.includes(sl) ? 'Match front' : /^ride_height/.test(sl) ? 'Stock height' : /^wheel_camber/.test(sl) ? 'Stock camber' : /^wheel_spacing/.test(sl) ? 'Stock track' : /^(paint|respray|panel_colour)/.test(sl) ? 'Factory' : /^panel_/.test(sl) ? 'Body colour' : 'Stock';
  let n = M.cat.names[p];
  if (!n) { const i = M.cat.slots[sl]?.options.indexOf(p); return sl.startsWith('tyres') ? `Tire ${i + 1}` : i < 0 ? 'Its own' : 'Option ' + (i + 1); }
  return n.replace(/^(Sizing|Rear): /, '').replace(/ \(second size word\)$/, '').replace(/^Rear tyre from (.*) \([0-9a-f]{8}\)$/, '$1');
};
const GROUP_NAMES = {highend: 'High end', hotrod: 'Hot rod', offroad: 'Off-road', lowrider: 'Lowrider', donk: 'Donk', race: 'Race', street: 'Street', muscle: 'Muscle', suv: 'SUV', steel: 'Steel'};
const groupName = g => { if (/^motorbike_/.test(g || '')) return 'Bike ' + g.slice(10).replace(/_/g, ' ');
  const m = /^(?:uni_)?(?:(\d\d)_)?([a-z]+)$/.exec(g || ''); if (!m) return g; const w = GROUP_NAMES[m[2]] || m[2][0].toUpperCase() + m[2].slice(1); return m[1] ? `${m[1]}s ${w}` : w; };
const opts = sl => { const x = slotInfo(sl); if (!x || (sl === 'drivetrain' && !M.car.mods?.slots?.drivetrain)) return []; const own = FILED[sl] ? base(sl) : null;   // the car's own part stays on the list, or it could not be put back
  return [...(x.nullable ? [null] : []), ...(own && !x.options.includes(own) ? [own] : []), ...x.options]; };
const sizeNum = (sl, p) => +(/\d+/.exec(nameOf(sl, p)) || [999])[0];
const rimGroup = p => {
  if (p == null) return 'Stock';
  if (M.cat.groups[p]) return M.cat.groups[p];
  const n = nameOf('rims_rear', p);
  return M.cat.byName[n] || 'Other';
};

const CATS = {};
export const nameOf = (sl, p) => nameWith(M.cat, sl, p);
export const labelWith = (cat, sl) => (cat.slots[sl]?.label || sl).replace(/ \(shop\)$/, '');
// Slots the engine files under a tab itself (garagemore): slot -> [tab, section]
const FILED = {}, TAB_NAMES = {stance: 'Stance', tuning: 'Tuning', wheels: 'Wheels', respray: 'Respray', body: 'Body', vinyl: 'Vinyl'};
const TUNING = [['Power', ['engine', 'boost', 'induction']], ['Drivetrain', ['drivetrain', 'transmission']]];
export const tabOf = sl => FILED[sl] ? TAB_NAMES[FILED[sl][0]] : TUNING.some(([, s]) => s.includes(sl)) ? 'Tuning' : /^(ride_height|wheel_camber|wheel_spacing)/.test(sl) ? 'Stance' : /^(rims|rim\d_|tyres|wheel_|size_rear|camber)/.test(sl) ? 'Wheels' : /^(paint|respray|panel_)/.test(sl) ? 'Respray' : VINYL.some(([, s]) => s.includes(sl)) ? 'Vinyl' : 'Body';
export async function catalogue(model) {
  if (CATS[model]) return CATS[model];
  const r = await api('/api/garage/mods?model=' + model);
  const slots = Object.fromEntries((r.models?.[model] || []).map(x => [x.slot, x]));
  for (const x of Object.values(slots)) if (x.tab) FILED[x.slot] = [x.tab, x.sect];
  const byName = {};
  for (const [h, g] of Object.entries(r.groups || {})) if (r.names?.[h]) byName[r.names[h]] = g;
  return (CATS[model] = {slots, names: r.names || {}, groups: r.groups || {}, byName, oem: r.oem || {}, treads: r.treads || null, treadFiles: r.treadFiles || {}, rimPaint: r.rimPaint || {}, palette: r.palette || [], fx: r.fx || {}, hex: r.hex || {}, plates: r.plates || [], frameSmall: r.frameSmall || {}});
}

export async function open(guid) {
  const car = (D.S.garage?.vehicles || []).find(v => v.guid === guid);
  if (!car) return;
  PE.close(false);
  M.car = car; M.cat = null; M.draft = D.staged(car.guid); delete M.draft._stance; M.susp = null; M.liftPref = null; M.fac = null; M.pick = null; M.lib = false; M.newMats = []; M.paintOpen = null; M.cfg = null; M.prev = {}; M.airUp = false; M.split = {}; M.kbd = null; M.axle = null; M.wfilter = null; M.tyOpen = null; M.tyFam = undefined; M.tyMix = false; M.part = null; M.at = 'f'; M.undo = null; M.typ = 'tyre'; M.unlinked = REAR.some(sl => cur(sl) != null); M.group = {}; M.open = null;
  document.body.classList.add('modifying');
  root.hidden = false;
  root.innerHTML = `<header class="mod-top">
      <button class="mod-back" data-m="back">${ICON.back}Garage</button>
      <div class="mod-title"><b>${esc(car._name.custom || car._name.def)}</b><span>${car.plate ? `<span class="plate">${esc(car.plate)}</span>` : ''}${esc(car._where || '')}</span></div>
      <span class="grow"></span><span class="mod-count" id="mod-count"></span>
      <button class="mod-reset mod-cal${calOpen() ? ' on' : ''}" data-m="calib" title="Tune how the 3D view draws every car (nothing is written)"${devMode() ? '' : ' hidden'}>Calibrate</button>
      <button class="mod-reset" data-m="reset"${tip('resetCar')}>Reset car</button></header>
    <div class="mod-main"><div class="mod-view"><div class="mod-3d" id="mod3d"></div><div class="mod-tools" id="mod-tools" hidden></div><div class="mod-note" id="mod-note"></div></div>
      <aside class="mod-panel"><nav class="mod-tabs" id="mod-tabs"></nav><div class="mod-body" id="mod-body"><p class="empty">Loading the parts…</p></div>
        <footer class="mod-foot"><button class="confirm" data-m="confirm" id="mod-confirm"${tip('confirm')} disabled>Confirm to work order</button></footer></aside></div>`;
  calibMount();
  if (!car.modEdit || !car.mods) {
    document.getElementById('mod-body').innerHTML = `<p class="empty">This car’s parts can’t be read, so it can’t be modified.</p>`;
    draw3d(); return;
  }
  try { await D.stockReady?.(car); M.cat = await catalogue(car.model); } catch (e) { document.getElementById('mod-body').innerHTML = `<p class="empty">${esc(e.message)}</p>`; return; }
  if (M.car !== car) return;
  render(); draw3d(); guide(true);
}
function close() {
  PE.close(false); askDone(); root.hidden = true; root.innerHTML = ''; document.body.classList.remove('modifying');
  V.ctl?.abort(); V.hq = null; V.hqSig = V.hqLsig = ''; if (V.viewer) { V.viewer.handles?.dispose(); V.viewer.dispose?.(); V.viewer = null; }
  M.car = null; D.renderTree();
}
function renderTabs() {
  const tabs = [['wheels', 'Wheels'], ['stance', 'Stance'], ['tuning', 'Tuning'], ['respray', 'Respray'], ['body', 'Body'], ['vinyl', 'Vinyl']];
  document.getElementById('mod-tabs').innerHTML = tabs.map(([k, l, soon]) =>
    `<button data-tab="${k}" class="${M.tab === k ? 'on' : ''}"${soon ? ' disabled title="Next build"' : ''}>${l}</button>`).join('');
}
function renderTop() {
  if (!M.car || !M.cat) return false;
  renderTabs(); renderStrip(); PE.draw(); see(); tools(); V.viewer?.loaded && V.viewer.render();
  const n = Object.keys(M.draft).length, d = dirty();
  document.getElementById('mod-count').textContent = d ? 'Not confirmed yet' : n ? `${n} change${n > 1 ? 's' : ''} on the work order` : '';
  const b = document.getElementById('mod-confirm'); b.disabled = !d;
  b.textContent = d && !n ? 'Confirm: take this car off the work order' : 'Confirm to work order';
  return true;
}
function render() {
  if (!renderTop()) return;
  const body = document.getElementById('mod-body'), y = body.scrollTop;
  body.innerHTML = M.cfg ? `<section class="axle">${cfgHtml()}</section>` : {wheels: () => (legacy() ? wheelsHtml() : wheels3Html()) + filedHtml('wheels'), stance: () => legacy() ? stanceHtml() : stance3Html(), tuning: tuningHtml, respray: resprayHtml, body: bodyHtml, vinyl: vinylHtml}[M.tab]();
  body.scrollTop = y;
}

const pills = (sl, list) => `<div class="pills">${list.map(p => `<button class="pill${p === cur(sl) ? ' on' : ''}" data-set="${sl}" data-v="${p ?? ''}">${esc(nameOf(sl, p))}</button>`).join('')}</div>`;
// tyre types, by what they are for
const TYRE_GROUPS = [['Road', /^(Street|Low profile|Muscle|Vintage|Lowrider)/], ['Track and drift', /^(Track|Race|Rally|Drift|Drag)/],
  ['Off-road', /^(Off-road|Mud|Monster)/], ['Heavy', /^(Truck|Dump|Tractor|Aircraft)/], ['Quad', /^Quad/], ['Bike', /^Bi(ke|cycle)/], ['Other', /./]];
const tyreFam = n => TYRE_GROUPS.findIndex(([, re]) => re.test(n));
// One field per thing a tyre is made of: [slot, label, help]. Markings would be one more line in the mixed list.
const tyreFields = sl => (M.tyMix ? [[TREAD[sl][1], 'Sidewall', 'wall'], [TREAD[sl][0], 'Tread', 'tread']] : [[sl, 'Tire', 'tyres']]).filter(([x]) => slotInfo(x) && opts(x).length > 1);
const surfPic = (x, p) => { const w = TREAD[x] ? M.cat.treads?.[p]?.[1] : p, f = w && M.cat.treadFiles[w];   // a tyre shows its own sidewall
  return f && HQ.HQ.files.has(f) ? `<img src="mm-hq/${f}" alt="">` : '<i></i>'; };
function tyreList(x) {   // what the category leaves; a design the game lists twice shows once
  const seen = new Set(), now = cur(x), n = p => nameOf(x, p), rank = p => p == null ? -1 : tyreFam(n(p));
  return opts(x).filter(p => { if (p == null || p === now) return true;
    if (M.tyFam && TYRE_GROUPS[tyreFam(n(p))][0] !== M.tyFam) return false;
    const f = !TREAD[x] && M.cat.treadFiles[p]; if (f && (seen.has(f) || f === M.cat.treadFiles[now])) return false; seen.add(f); return true;
  }).sort((a, b) => rank(a) - rank(b) || n(a).localeCompare(n(b), undefined, {numeric: true}));
}
const tyreHead = x => `${surfPic(x, cur(x))}<b>${esc(nameOf(x, cur(x)))}</b><svg class="ty-arrow" viewBox="0 0 24 24"><path d="M6 9l6 6 6-6"/></svg>`;
const tyreOwn = sl => treadOff(sl) ? `<button class="axle-link" data-tread="${sl}">Use ${esc(nameOf(sl, cur(sl)))}’s own tread and sidewall</button>` : '';
const tyreTitle = () => axleNow() === 'rear' ? 'Rear tires' : cur('tyres_rear') ? 'Front tires' : 'Tires';
function tyreHtml(sl) {
  const fields = tyreFields(sl), fams = TYRE_GROUPS.map(([t]) => t).filter((t, i) => fields.some(([x]) => opts(x).some(p => p != null && tyreFam(nameOf(x, p)) === i)));
  tyFamFit(fams);
  const mix = TREAD[sl].every(x => slotInfo(x) && opts(x).length > 1);
  return `<section class="axle tyres" data-tyres="${sl}"><svg width="0" height="0" aria-hidden="true"><filter id="relief" x="0" y="0" width="1" height="1" color-interpolation-filters="sRGB"><feColorMatrix values="1 1 0 0 -.78 1 1 0 0 -.78 1 1 0 0 -.76 0 0 0 1 0"/></filter></svg>
    <h4><span id="ty-title"${tip('tyres')}>${tyreTitle()}</span></h4>
    ${tyFamPick(fams)}
    ${fields.map(([x, label, key]) => { const open = M.tyOpen === x;
      return `<div class="ty-field${x in M.draft ? ' changed' : ''}" data-tyf="${x}"><span class="ty-l"><span${tip(key)}>${label}</span></span>
        <div class="ty-pick"><button class="ty-step" data-tystep="-1" data-sl="${x}" aria-label="Previous ${label.toLowerCase()}">‹</button><button class="ty-dd" data-tyopen="${x}" aria-expanded="${open}">${tyreHead(x)}</button><button class="ty-step" data-tystep="1" data-sl="${x}" aria-label="Next ${label.toLowerCase()}">›</button></div>
        ${open ? `<div class="ty-grid">${tyreList(x).map(p => `<button class="${p === cur(x) ? 'on' : ''}" data-typick="${p ?? ''}" data-sl="${x}">${surfPic(x, p)}<span>${esc(nameOf(x, p))}</span></button>`).join('')}</div>` : ''}</div>`; }).join('')}
    ${mix ? `<button class="ty-mix${M.tyMix ? ' on' : ''}" data-tymix aria-expanded="${!!M.tyMix}">${M.tyMix ? 'Back to whole tires' : 'Select different sidewall'}<em>Experimental</em></button>` : ''}
    <div id="ty-own">${tyreOwn(sl)}</div></section>`;
}
// A pick changes the fields where they stand: the open list keeps its place and is not drawn again.
function tyrePick(x, p) {
  if (!legacy() && (x === 'tyres' || TREAD.tyres.includes(x))) pinTyres();
  if (p === base(x)) delete M.draft[x]; else M.draft[x] = p;
  if (TREAD[x] && M.cat.treads) treadPick(x);
  renderTop(); tyrePatch(); draw3d();
}
function tyrePatch() {
  const box = root.querySelector('[data-tyres]'), own = document.getElementById('ty-own'); if (!box) { if (own) own.innerHTML = tyreOwn(tyreSlot()); return; }
  document.getElementById('ty-title').textContent = tyreTitle();
  document.getElementById('ty-own').innerHTML = tyreOwn(box.dataset.tyres);
  box.querySelectorAll('[data-tyf]').forEach(f => { const x = f.dataset.tyf, now = cur(x);
    f.classList.toggle('changed', x in M.draft); f.querySelector('.ty-dd').innerHTML = tyreHead(x);
    f.querySelectorAll('[data-typick]').forEach(b => b.classList.toggle('on', (b.dataset.typick || null) === now)); });
  tyreShow();
}
function tyreShow() {   // the picked one stays in sight; only the list scrolls
  const g = root.querySelector('.ty-grid'), on = g?.querySelector('.on'); if (!on) return;
  const a = on.offsetTop - g.offsetTop, b = a + on.offsetHeight;
  if (a < g.scrollTop) g.scrollTop = a - 6; else if (b > g.scrollTop + g.clientHeight) g.scrollTop = b - g.clientHeight + 6;
}
function tyreStep(x, d) {
  const l = tyreList(x), i = l.indexOf(cur(x)); if (l.length < 2) return;
  let n = (i + d + l.length) % l.length;
  if (M.tyFam && i >= 0 && l[n] !== null) for (let k = 0; k < l.length && TYRE_GROUPS[tyreFam(nameOf(x, l[n]))][0] !== M.tyFam; k++) { n = (n + d + l.length) % l.length; if (l[n] == null) break; }
  tyrePick(x, l[n]);
}
const sizes = sl => opts(sl).sort((a, b) => (a != null) - (b != null) || sizeNum(sl, a) - sizeNum(sl, b));
const field = (label, sl, inner) => `<div class="field${sl in M.draft ? ' changed' : ''}${M.kbd === sl ? ' kbd' : ''}"><div class="field-h"><span>${label}</span><b>${esc(nameOf(sl, cur(sl)))}</b></div>${inner}</div>`;
const ALL = '__all', OEM = '__oem', AXLES = ['all', 'front', 'rear'];
const rimName = w => String(M.cat.names[w] || w);
const rank = w => { const g = rimGroup(w); return g === 'Other' || g === 'Stock' ? 2 : /^(uni_)?\d\d_/.test(g) ? 1 : 0; };
function rimIndex() {
  if (M.cat.rimIdx) return M.cat.rimIdx;
  const keep = new Map(), oemNames = new Set(Object.keys(M.cat.oem || {}).map(rimName));
  for (const w of slotInfo('rims')?.options || []) { const n = rimName(w), k = keep.get(n); if (k == null || rank(w) < rank(k)) keep.set(n, w); }
  const canon = w => (w == null ? null : keep.get(rimName(w)) ?? w);
  return (M.cat.rimIdx = {list: [...keep.values()], canon, oemNames});
}
function rearMaps() {
  if (M.cat.rear) return M.cat.rear;
  const toRear = new Map(), toFront = new Map(), {canon} = rimIndex(), byName = new Map(rimIndex().list.map(w => [rimName(w), w]));
  for (const r of slotInfo('rims_rear')?.options || []) {
    const f = byName.get(String(M.cat.names[r] || '').replace(/^Rear: /, '').replace(/ \([0-9a-f]{8}\)$/, ''));
    if (f && !toRear.has(f)) { toRear.set(f, r); toFront.set(r, f); }
  }
  return (M.cat.rear = {toRear: {get: w => toRear.get(canon(w)), has: w => toRear.has(canon(w))}, toFront});
}
const axleNow = () => !legacy() ? (at3() === 'r' ? 'rear' : 'front') : M.axle || (cur('rims_rear') ? 'front' : 'all');
const pickedWheel = () => rimIndex().canon(axleNow() === 'rear' ? (cur('rims_rear') ? rearMaps().toFront.get(cur('rims_rear')) ?? null : cur('rims')) : cur('rims'));
const frontSize = () => cur('wheel_rim_size_front') ? 'wheel_rim_size_front' : 'wheel_rim_size';   // a car's own front word goes over the whole-car one
const sizeSlot = () => axleNow() === 'rear' ? 'size_rear_test' : frontSize();
const tyreSlot = () => axleNow() === 'rear' ? 'tyres_rear' : 'tyres';
// A bike or a quad opens on the wheels and tires made for it.
const ownKind = () => { const k = styleOf(stockWord('rims')); return k === 'Bike' || k === 'Quad' ? k : null; };
const wFilter = () => M.wfilter ?? ownKind() ?? ALL;
const catPick = (attr, now, list) => `<select class="cat-sel" data-pick="${attr}" aria-label="Category">${list.map(([v, l, n]) => `<option value="${esc(v)}"${v === now ? ' selected' : ''}>${l}${n == null ? '' : ` (${n})`}</option>`).join('')}</select>`;
const tyFamFit = fams => { if (M.tyFam === undefined) M.tyFam = ownKind(); if (!fams.includes(M.tyFam)) M.tyFam = null; };
const tyFamPick = fams => catPick('tyfam', M.tyFam || '', [['', 'All types'], ...fams.map(t => [t, t])]);
const STYLES = ['Street', 'Sport', 'Muscle', 'Classic', 'Off-road', 'Truck', 'Lowrider', 'Donk', 'Luxury', 'Bike', 'Quad', 'Other'];
const STYLE_OF = {street: 'Street', race: 'Sport', muscle: 'Muscle', hotrod: 'Muscle', retro: 'Classic',
  motorbike_street: 'Bike', motorbike_scooter: 'Bike', motorbike_bicycle: 'Bike', motorbike_sports: 'Bike', motorbike_classic: 'Bike', motorbike_custom: 'Bike',
  offroad: 'Off-road', motorbike_offroad: 'Bike', quad: 'Quad', truck: 'Truck', industrial: 'Truck', uni_steel: 'Truck', serv911: 'Truck',
  lowrider: 'Lowrider', donk: 'Donk', highend: 'Luxury'};
const styleOf = p => { const g = rimGroup(p); return /^uni_\d\d_/.test(g) ? OEM : STYLE_OF[g] || 'Other'; };
const isOem = p => p != null && (rimIndex().oemNames.has(rimName(p)) || /^uni_\d\d_/.test(rimGroup(p)));
function wheelList() {
  const {list: all, oemNames} = rimIndex(), g = wFilter(), q = (M.q.wheels || '').toLowerCase(), rear = axleNow() === 'rear' ? rearMaps().toRear : null;
  return [null, ...all].filter(p => (q ? nameOf('rims', p).toLowerCase().includes(q) : g === ALL || (g === OEM ? p == null || isOem(p) : p == null || styleOf(p) === g))
      && (!rear || p == null || rear.has(p)))
    .sort((a, b) => (a == null) - (b == null) ? (a == null ? -1 : 1) : nameOf('rims', a).localeCompare(nameOf('rims', b)));
}
function pickWheel(w) {
  const ax = axleNow(), rm = rearMaps();
  if (!legacy()) { if (ax === 'front') { pinWheels(); setSlot('rims', w); } else setSlot('rims_rear', w == null ? null : rm.toRear.get(w) ?? null); if (!M.part) pick3('rim'); else render(); draw3d(); return; }
  if (ax === 'all') { setSlot('rims', w); setSlot('rims_rear', null); }
  else if (ax === 'front') {
    if (!cur('rims_rear') && cur('rims')) { const r = rm.toRear.get(cur('rims')); if (r) setSlot('rims_rear', r); else D.toast('This rear wheel has no rear version: the rear follows the front'); }
    setSlot('rims', w);
  } else setSlot('rims_rear', w == null ? null : rm.toRear.get(w) ?? null);
  render(); draw3d();
}
function stepWheel(d) {
  const list = wheelList(); if (!list.length) return;
  const i = list.indexOf(pickedWheel()), n = i < 0 ? 0 : (i + d + list.length) % list.length;
  pickWheel(list[n]);
}
function stepSize(d) {
  if (axleNow() === 'all' && cur('size_rear_test') != null && slotInfo('size_rear_test')) {
    const one = (sl, x) => { const by = sizes(sl).filter(p => p != null).sort((a, b) => sizeNum(sl, a) - sizeNum(sl, b));
      const n = sizeNum(sl, cur(sl)) + x; return by.find(p => sizeNum(sl, p) === n) || null; };
    const fs = frontSize(), f = cur(fs) ? one(fs, d) : null, r = one('size_rear_test', d);
    if (f && r) { setSlot(fs, f); setSlot('size_rear_test', r); render(); draw3d(); }
    return;
  }
  const sl = sizeSlot(); if (!slotInfo(sl)) return;
  const list = sizes(sl);
  if (sl === 'size_rear_test' && cur(sl) == null && cur('wheel_rim_size')) {
    const f = sizeNum('wheel_rim_size', cur('wheel_rim_size')), by = list.filter(x => x != null).sort((a, b) => sizeNum(sl, a) - sizeNum(sl, b));
    const next = d > 0 ? by.find(x => sizeNum(sl, x) > f) : [...by].reverse().find(x => sizeNum(sl, x) < f);
    if (next) stage(sl, next);
    return;
  }
  const i = list.indexOf(cur(sl)), n = Math.max(0, Math.min(list.length - 1, (i < 0 ? 0 : i) + d));
  stage(sl, list[n]);
}
function axleDiagram() {
  const ax = axleNow(), on = c => ax === 'all' || (ax === 'front') === (c[0] === 'f');
  const wheel = (x, y, c) => `<rect x="${x}" y="${y}" width="14" height="26" rx="4" class="${on(c) ? 'ad-on' : 'ad-off'}"/>`;
  return `<div class="axle-pick"><svg viewBox="0 0 90 130" class="axle-svg" aria-hidden="true">
      <path d="M45 8c-14 0-20 8-20 18v78c0 10 6 18 20 18s20-8 20-18V26c0-10-6-18-20-18z" class="ad-body"/>
      <line x1="16" y1="32" x2="74" y2="32" class="ad-axle"/><line x1="16" y1="98" x2="74" y2="98" class="ad-axle"/>
      ${wheel(6, 19, 'fl')}${wheel(70, 19, 'fr')}${wheel(6, 85, 'rl')}${wheel(70, 85, 'rr')}
      <circle cx="45" cy="65" r="13" class="ad-key"/><text x="45" y="70" class="ad-x">X</text></svg>
    <div class="axle-btns">${AXLES.map(a => `<button class="${ax === a ? 'on' : ''}" data-axle="${a}">${a.toUpperCase()}</button>`).join('')}
      <span class="dim">X switches</span></div></div>`;
}
function groupBoxHtml() {
  const ax = {all: 'both', front: 'f', rear: 'r'}[axleNow()];
  const tyre = k => { if (!hasFit(k)) return ''; const v = axleVal(k, ax === 'r' ? 'r' : 'f', cur);
    return `<div class="gb-row"><span${tip(k)}>${FIT[k].title}</span><button data-gstep="-1" data-fit="${k}" aria-label="${FIT[k].title} down">−</button>
      <b>${v ? FIT[k].txt(v) : FIT[k].none}</b><button data-gstep="1" data-fit="${k}" aria-label="${FIT[k].title} up">+</button></div>`; };
  return `<h5><span${tip('group')}>Wheel group</span></h5>${axleDiagram()}<div class="gb-tyres">${slotInfo(sizeSlot()) ? stepBox('rimSize', 'Rim size', esc(sizeText()), 'data-rsize', sizeEdge(-1), sizeEdge(1)) : ''}${offsetBox()}${tyre('width')}${tyre('profile')}</div>`;
}
function wheelFind() {
  const {list} = rimIndex(), count = g => list.filter(p => g === ALL || (g === OEM ? isOem(p) : styleOf(p) === g)).length;
  const cats = [[ALL, 'All wheels'], [OEM, 'OEM'], ...STYLES.map(g => [g, g])].map(([g, l]) => [g, l, count(g)]).filter(([, , n]) => n);
  return `<section class="axle"><h4><span${tip('wheels')}>Wheels</span></h4>
      <input class="find" type="search" placeholder="Search wheels" data-find="wheels" value="${esc(M.q.wheels || '')}">
      ${catPick('wf', M.q.wheels ? ALL : wFilter(), cats)}</section>`;
}
function wheelsHtml() {
  if (!opts('rims').length) return '<p class="empty">This car takes no wheels from the shop</p>';
  const ts = tyreSlot();
  return `${wheelFind()}
    ${slotInfo(ts) ? `${tyreHtml(ts)}` : ''}`;
}
const ZONES = [1, 2, 3];
const zoneNow = () => M.zone || 'all';
const zoneSlots = z => (z === 'all' ? ZONES : [z]).filter(i => slotInfo(`rim${i}_colour`));
const plainName = n => String(n || '').replace(/ #[0-9A-F]{6}$/i, '');
const zoneOpt = (sl, n) => n == null ? null : slotInfo(sl)?.options.find(p => M.cat.names[p] === n) ?? null;
function zoneShown(kind) {
  const ns = zoneSlots(zoneNow()).map(i => { const p = cur(`rim${i}_${kind}`); return p == null ? null : M.cat.names[p]; });
  return ns.every(n => n === ns[0]) ? ns[0] : '';
}
const TIRE_COL = 'x_f3bd038d';
function rimPaintHtml() {
  if (!zoneSlots('all').length) return '';
  const z = zoneNow(), rp = M.cat.rimPaint || {}, col = zoneShown('colour'), fin = zoneShown('finish');
  const changed = zoneSlots('all').some(i => `rim${i}_colour` in M.draft || `rim${i}_finish` in M.draft);
  const tab = k => `<button class="${z === k ? 'on' : ''}" data-zone="${k}">${k === 'all' ? 'All zones' : 'Rim ' + k}</button>`;
  const hx = col ? rp[slotInfo(`rim${z === 'all' ? 1 : z}_colour`).options.find(p => M.cat.names[p] === col)]?.hex : null;
  const shown = col == null ? 'Stock' : col === '' ? 'Mixed' : plainName(col);
  return `<section class="axle"><h4><span${tip('wheelPaint')}>Wheel paint</span></h4>
    <div class="field${changed ? ' changed' : ''}"><div class="zone-tabs">${['all', ...ZONES].filter(k => k === 'all' || slotInfo(`rim${k}_colour`)).map(tab).join('')}</div>
      <button class="wp-open" data-cfopen="z${z}"><i class="cg-sw${hx ? '' : ' none'}" style="${hx ? 'background:#' + hx : ''}"></i>
        <span><b>${esc(shown)}</b><small>${esc(fin == null ? 'Stock finish' : fin === '' ? 'Mixed finishes' : fin)}</small></span><em>Change</em></button>
      <p class="dim">Same on all four wheels: the game keeps one wheel paint per car.</p></div>${opts(TIRE_COL).length > 1 ? partRow(TIRE_COL) : ''}</section>`;
}
function setZones(kind, n) {
  for (const i of zoneSlots(zoneNow())) setSlot(`rim${i}_${kind}`, zoneOpt(`rim${i}_${kind}`, n || null));
  render(); draw3d();
}
const nullWheel = p => p == null && !legacy() && at3() === 'r' ? 'Match front' : nameOf('rims', p);
function stripHead() {
  return `<b class="wname">${esc(nullWheel(pickedWheel())).toUpperCase()}</b>
      <span class="grow"></span><span class="wcount">${axleNow().toUpperCase()} · ${wheelList().length} wheels</span>`;
}
function stripHtml() {
  const list = wheelList(), picked = pickedWheel(), {oemNames} = rimIndex(), oem = M.cat.oem || {};
  const oemCar = Object.fromEntries(Object.entries(oem).map(([w, c]) => [rimName(w), c]));
  const isOem = p => p != null && oemNames.has(rimName(p));
  const card = p => `<button class="wcard${p === picked ? ' on' : ''}" data-wheel="${p ?? ''}" title="${esc(nameOf('rims', p))}${isOem(p) ? ' · stock on the ' + esc(oemCar[rimName(p)]) : ''}">
      ${p == null ? `<span class="wstock">${esc(nullWheel(p)).toUpperCase()}</span>` : `<img data-rim="${parseInt(p, 16) >>> 0}" alt="">`}${isOem(p) ? '<i class="oem">OEM</i>' : ''}<span>${esc(nullWheel(p))}</span></button>`;
  return `<div class="wstrip-h">${stripHead()}</div>
    <div class="wrow" id="wrow">${list.map(card).join('')}</div>`;
}
const stepBox = (key, label, val, attr, lo, hi, extra) => `<div class="gb-row"><span${tip(key, extra)}>${label}</span><button ${attr}="-1" aria-label="${label} down"${lo ? ' disabled' : ''}>−</button><b>${val}</b><button ${attr}="1" aria-label="${label} up"${hi ? ' disabled' : ''}>+</button></div>`;
function sizeEdge(d) {   // nothing further that way: the button greys out
  const sl = sizeSlot(), l = sizes(sl), i = l.indexOf(cur(sl));
  if (axleNow() === 'all' && cur('size_rear_test') != null || sl === 'size_rear_test' && cur(sl) == null) return false;
  return d < 0 ? i <= 0 : i === l.length - 1;
}
function offsetBox() {
  if (!hasFit('offset')) return '';
  const all = axleNow() === 'all', ax = axleNow() === 'rear' ? 'r' : 'f', f = axleVal('offset', 'f', cur), r = axleVal('offset', 'r', cur);
  const v = ax === 'r' ? r : f, txt = x => x ? FIT.offset.txt(x) : FIT.offset.none, list = fitList('offset', FIT.offset.slots[ax === 'r' ? 2 : 1]);
  const shown = all && f !== r ? [f, r] : [v], edge = d => shown.every(x => d < 0 ? x <= list[0].v : x >= list.at(-1).v);
  // the game counts the step in the wheel's own width: say what it comes to on this car
  const w = HQ.HQ.measured?.cars?.[HQ.assetOf(M.car.model)]?.size?.[ax]?.w, real = w && v ? Math.abs(v) * 2 * Math.max(.04, w + axleVal('width', ax, cur) / 100) : 0;
  return stepBox('offset', 'Rim offset', shown.length > 1 ? shown.map(x => x ? FIT.offset.txt(x).replace(' cm', '') : '0').join(' / ') + ' cm' : txt(v), 'data-roff', edge(-1), edge(1), real ? `On this car the ${ax === 'r' ? 'rear' : 'front'} rim moves ${real.toFixed(1)} cm ${v > 0 ? 'out' : 'in'}, because the game scales it with the tire width.` : '');
}
function sizeText() {
  const sl = sizeSlot(), one = x => cur(x) == null ? null : /^Rim /.test(nameOf(x, cur(x))) ? sizeNum(x, cur(x)) + '%' : String(sizeNum(x, cur(x)));
  if (axleNow() === 'all' && one('size_rear_test')) return `${one(frontSize()) || 'STOCK'} / ${one('size_rear_test')}`;
  return one(sl) || (sl === 'size_rear_test' ? 'MATCH FRONT' : 'STOCK');
}
function renderStrip() {
  let el = document.getElementById('wstrip'), gb = document.getElementById('wgroup');
  const view = root.querySelector('.mod-view');
  if (M.tab !== 'wheels' || !M.cat || !opts('rims').length || !legacy() && !M.part) { el?.remove(); gb?.remove(); return; }
  if (!legacy()) { gb?.remove(); gb = null; } else { if (!gb) { gb = document.createElement('div'); gb.id = 'wgroup'; gb.className = 'wgroup'; view.append(gb); }
  gb.innerHTML = groupBoxHtml(); }
  if (!el) { el = document.createElement('div'); el.id = 'wstrip'; el.className = 'wstrip'; view.append(el); }
  const ty = tireOn() ? strip3() : null, list = ty ? [] : wheelList(), sig = ty?.sig || `${wFilter()}|${M.q.wheels || ''}|${axleNow()}|${list.length}`;
  if (ty) {
    if (el.dataset.sig !== sig) { el.dataset.sig = sig; el.innerHTML = `${RELIEF}<div class="wstrip-h"></div>${ty.html()}`; THUMBS.observe(el.querySelector('#wrow')); }
    el.querySelectorAll('.wcard').forEach(c => c.classList.toggle('on', (c.dataset.typick || null) === ty.now)); el.querySelector('.wstrip-h').innerHTML = ty.head;
  } else
  if (el.dataset.sig !== sig) { el.dataset.sig = sig; el.innerHTML = stripHtml(); THUMBS.observe(el.querySelector('#wrow')); }
  else {
    const picked = pickedWheel();
    el.querySelectorAll('.wcard').forEach(c => c.classList.toggle('on', (c.dataset.wheel || null) === picked));
    el.querySelector('.wstrip-h').innerHTML = stripHead();
  }
  if (gb) gb.style.bottom = el.offsetHeight + 8 + 'px';
  const on = el.querySelector('.wcard.on'), row = el.querySelector('#wrow');
  if (on && row) { const l = on.offsetLeft, r = l + on.offsetWidth; if (l < row.scrollLeft) row.scrollLeft = l - 8; else if (r > row.scrollLeft + row.clientWidth) row.scrollLeft = r - row.clientWidth + 8; }
}

const BODY = [
  ['Front', ['bumper_f', 'splitter', 'grill', 'x_b32aea33', 'bullbars', 'skidplate', 'towing_front']],
  ['Sides', ['skirt_splitter', 'sidesteps', 'body_kit', 'wing_l', 'wing_r', 'mirrors']],
  ['Rear', ['bumper_r', 'diffuser', 'spoiler', 'towing']],
  ['Exhaust', ['exhaust', 'exhaust_vfx']],
  ['Engine', ['intakes']],
  ['Hood and roof', ['bonnet', 'bonnet_catches', 'roof', 'roof_spoiler', 'roof_scoops', 'roof_attachments', 'aerials', 'aerial_mounts']],
  ['Truck bed', ['truckbed_accessories', 'spare_wheels', 'snorkel']],
  ['Lighting', ['light_tint_front', 'light_tint_rear', 'indicator_tint_front', 'indicator_tint_rear']],
  ['Emissives', ['lights_front', 'lights_roof', 'lights_truckbed', 'x_a90bda68', 'lights_rims', 'lights_underglow', 'lights_interior']],
  ['Interior', ['seat_lf', 'seat_rf', 'steering', 'interior_rollcage']],
  ['Brakes', ['brakediscs', 'brakediscs_rear', 'calipers', 'calipers_rear']],
  ['Plate', ['plate_front_rear', 'plate_base', 'plate_position']]];
const VINYL = [
  ['Livery', ['livery', 'x_1c85a733']],
  ['Windows', ['x_ae6293fd', 'x_574ac2cd', 'x_6ae72f96']]];
const SHOWN = new Set([...[...BODY, ...VINYL, ...TUNING].flatMap(([, s]) => s), 'x_f3bd038d']);
const label = sl => slotInfo(sl).label.replace(/ \(shop\)$/, '');
const dot = p => M.cat.hex[p] ? `<i class="dot" style="background:#${M.cat.hex[p]}"></i>` : '';
const fxHtml = sl => { const t = M.cat.fx[cur(sl)]; return t && t.toLowerCase() !== nameOf(sl, cur(sl)).toLowerCase() ? `<p class="dim fx">${esc(t[0].toUpperCase() + t.slice(1))}</p>` : ''; };
function picker(sl) {
  const all = opts(sl);
  if (all.length <= 12) return pills(sl, all) + fxHtml(sl);
  const q = (M.q[sl] || '').toLowerCase();
  const shown = all.filter(p => !q || nameOf(sl, p).toLowerCase().includes(q))
    .sort((a, b) => (b == null) - (a == null) || nameOf(sl, a).localeCompare(nameOf(sl, b), undefined, {numeric: true}));
  return `<input class="find" type="search" placeholder="Search ${esc(label(sl).toLowerCase())}" data-find="${sl}" value="${esc(M.q[sl] || '')}">
    <div class="rims">${shown.map(p => `<button class="rim${p === cur(sl) ? ' on' : ''}${p === base(sl) ? ' was' : ''}" data-set="${sl}" data-v="${p ?? ''}">${dot(p)}${esc(nameOf(sl, p))}</button>`).join('') || '<p class="dim">Nothing matches</p>'}</div>${fxHtml(sl)}`;
}
const partRow = sl => {
  const open = M.open === sl, ch = sl in M.draft;
  return `<div class="part${open ? ' open' : ''}${ch ? ' changed' : ''}">
    <button class="part-h" data-part="${sl}"><span>${esc(label(sl))}${slotInfo(sl).untested ? ` <em class="dim" title="${sl === 'drivetrain' || sl === TIRE_COL ? 'Tried in game on one other car only.' : 'Not in this car’s own mod list. Written as a word only; not tested in game.'}">untested</em>` : ''}</span><b>${esc(nameOf(sl, cur(sl)))}</b><i class="chev"></i></button>
    ${open ? `<div class="part-b">${picker(sl)}</div>` : ''}</div>`;
};
const isExp = sl => !!slotInfo(sl)?.experimental;  // experimental lights (garagelights): other cars' light parts
// A tab's own sections, then what the engine files under it: into the section of that name, else a new one.
const filedIn = tab => { const m = new Map(); for (const sl of Object.keys(M.cat.slots)) { const f = FILED[sl]; if (f?.[0] === tab && !SHOWN.has(sl)) m.set(f[1], [...(m.get(f[1]) || []), sl]); } return m; };
const withFiled = (tab, list) => { const m = filedIn(tab), out = list.map(([t, s]) => { const more = m.get(t) || []; m.delete(t); return [t, [...s, ...more]]; }); return [...out, ...m]; };
const sectionsHtml = (list, empty) => list.map(([title, slots]) => {
  const here = slots.filter(sl => slotInfo(sl) && !isExp(sl) && opts(sl).length);
  return here.length ? `<section class="axle"><h4>${title}</h4>${here.map(partRow).join('')}</section>` : '';
}).join('') || (empty ? `<p class="empty">${empty}</p>` : '');
const filedHtml = tab => sectionsHtml(withFiled(tab, []));
// Tuning: four rows of stages, the rarer options, and the drive type last (owner, 29 Dec 2026).
const STAGES = [['engine', 'Engine', 'engineStage'], ['transmission', 'Transmission', 'transStage'], ['induction', 'Induction', 'induction'], ['boost', 'Nitrous', 'nitrous']];
const numWord = {turbo: 1, torque: 2, super: 3};
function stageName(sl, p) {
  if (p == null) return 'Stock';
  const n = nameOf(sl, p), m = /(?:Stage|Level) (\d)$/.exec(n);
  if (m) return m[1];
  const fx = M.cat.fx[p] || '', t = /turbo torque ([\d.]+)/.exec(fx), q = /torque \+(\d+)%/.exec(fx);
  if (/^Turbo/.test(n) && t) return `Turbo ${+t[1] >= 0.4 ? 'L' : +t[1] >= 0.1 ? 'M' : 'S'}`;
  if (/^Torque \+0/.test(n) && q) return `Intake +${q[1]}%`;
  return n.replace(/ (Boost|Upgrade)$/, '');
}
const stageSize = (sl, p) => { const n = stageName(sl, p), fx = M.cat.fx[p] || ''; return p == null ? -1 : /^\d$/.test(n) ? +n : (/^Turbo/.test(n) ? numWord.turbo : /^Intake/.test(n) ? numWord.torque : numWord.super) * 1000 + 100 * (+(/turbo torque ([\d.]+)/.exec(fx) || [])[1] || 0) + (+(/torque \+(\d+)%/.exec(fx) || [])[1] || 0); };
function stagesHtml() {
  const rows = STAGES.filter(([sl]) => slotInfo(sl) && opts(sl).length > 1);
  return rows.length ? `<section class="axle stages">${rows.map(([sl, l, t]) => {
    const all = [...opts(sl)].sort((a, b) => stageSize(sl, a) - stageSize(sl, b)), at = all.indexOf(cur(sl)), num = all.every(p => p == null || /^\d$/.test(stageName(sl, p)));
    const fx = M.cat.fx[cur(sl)] || '';
    return `<div class="stg${sl in M.draft ? ' changed' : ''}"><div class="stg-h"><span${tip(t)}>${l}</span><b>${esc(cur(sl) == null ? 'Stock' : num ? `Stage ${stageName(sl, cur(sl))}` : stageName(sl, cur(sl)))}</b></div>
      <div class="stg-b${num ? ' num' : ''}">${all.map((p, i) => `<button data-set="${sl}" data-v="${p ?? ''}" class="${p === cur(sl) ? 'on' : num && i < at && i ? 'under' : ''}" aria-pressed="${p === cur(sl)}">${esc(stageName(sl, p))}</button>`).join('')}</div>
      <p class="stg-fx">${esc(fx ? fx[0].toUpperCase() + fx.slice(1) : cur(sl) == null ? 'As it left the factory' : '')}</p></div>`; }).join('')}</section>` : '';
}
// The drive a set gives, 0 (rear) to 100 (front), from its name.
const shareOf = n => /RWD/.test(n) ? 0 : /FWD/.test(n) ? 100 : +(/AWD ([\d.]+)%/.exec(n) || [])[1];
const driveSets = () => opts('drivetrain').map(w => ({w, s: shareOf(nameOf('drivetrain', w))})).filter(x => x.s >= 0).sort((a, b) => a.s - b.s);
const drivePoor = w => w != null && !!slotInfo('drivetrain')?.far?.includes(w);   // another kind of car: offered with a warning
const driveKind = s => s === 0 ? 'rwd' : s === 100 ? 'fwd' : 'awd';
const driveNums = w => { const m = /like the (.+): ([\d,]+) kg, ([\d,]+) Nm, (\d+)/.exec(M.cat.fx[w ?? String(M.car.model).toLowerCase()] || ''); return m && {from: m[1], n: m.slice(2).map(x => +x.replace(/,/g, ''))}; };
const AXLES3 = k => `<svg viewBox="0 0 40 58" aria-hidden="true"><path d="M20 12v34M8 12h24M8 46h24"/>${[[4, 5, 'f'], [32, 5, 'f'], [4, 39, 'r'], [32, 39, 'r']].map(([x, y, a]) => `<rect x="${x}" y="${y}" width="5" height="14" rx="2" class="${k === 'awd' || k[0] === a ? 'go' : ''}"/>`).join('')}</svg>`;
function driveInfo() {
  const w = cur('drivetrain'), a = driveNums(null), b = driveNums(w);
  if (w == null) return '<p class="stg-fx">The car’s own handling</p>';
  if (!a || !b) return '';
  return `<div class="drv-n">${['Weight', 'Torque', 'Top speed'].map((l, i) => { const p = Math.round((b.n[i] / a.n[i] - 1) * 100); return `<div><span>${l}</span><b class="${i && p ? p > 0 ? 'up' : 'dn' : ''}">${p > 0 ? '+' : p < 0 ? '−' : ''}${Math.abs(p)}%</b><small>${b.n[i].toLocaleString('en-US')} ${['kg', 'Nm', 'km/h'][i]}</small></div>`; }).join('')}</div>
    <p class="stg-fx">Handling from the ${esc(b.from)}. <em class="exp">Experimental</em> tried in game on one other car only.</p>${drivePoor(w) ? '<p class="drv-w"><b>Poor match.</b> That is a very different vehicle, so this one may drive badly or sit at another height.</p>' : ''}`;
}
const driveNone = t => `<section class="axle drv"><h4><span${tip('driveType')}>Drive type</span></h4><p class="dim">${t}</p></section>`;
function driveHtml() {
  if (!slotInfo('drivetrain')) return ownKind() === 'Bike' ? '' : driveNone('Not available: the game has no other handling that fits this vehicle.');
  if (!M.car.mods?.slots?.drivetrain) return driveNone('Not available for this car: it is a special version (an edition or police car) or it isn’t parked in a garage.');
  const all = driveSets(); if (all.length < 2) return '';
  const now = all.find(x => x.w === cur('drivetrain')) || all.find(x => x.w == null), k = driveKind(now.s), own = driveKind(all.find(x => x.w == null)?.s ?? -1), awd = all.filter(x => driveKind(x.s) === 'awd');
  return `<section class="axle drv${'drivetrain' in M.draft ? ' changed' : ''}"><h4><span${tip('driveType')}>Drive type</span></h4>
    <div class="drv-b" role="group" aria-label="Drive type">${[['rwd', 'RWD', 'Rear'], ['awd', 'AWD', 'All four'], ['fwd', 'FWD', 'Front']].map(([t, l, sub]) => { const of = all.filter(x => driveKind(x.s) === t), ok = of.length, poor = ok && of.every(x => drivePoor(x.w));
      return `<button data-drv="${t}" class="${t === k ? 'on' : ''}" aria-pressed="${t === k}"${ok ? '' : ' disabled title="No electric car in the game has it"'}>${AXLES3(t)}<span><b>${l}</b><small${poor ? ' class="poor"' : ''}>${t === own ? 'Stock' : poor ? 'Poor match' : sub}</small></span></button>`; }).join('')}</div>
    ${k === 'awd' ? `<div class="drv-s"><div class="drv-l"><span>Rear <b id="drv-r">${100 - now.s}%</b></span><span><b id="drv-f">${now.s}%</b> Front</span></div>
      <div class="drv-t"><i class="end"></i><i class="end r"></i>${awd.map(x => `<i class="stop${x.w == null ? ' own' : ''}" style="left:${x.s}%"></i>`).join('')}<input type="range" min="0" max="100" step="0.5" value="${now.s}" data-drive aria-label="Power to the front wheels" aria-valuetext="${now.s}% front"${awd.length < 2 ? ' disabled' : ''}></div>
      <p class="drv-e"><span>RWD</span><span>${awd.length < 2 ? 'Only one split fits this car' : 'Stops where the game has a split'}</span><span>FWD</span></p></div>` : ''}
    <div id="drv-info">${driveInfo()}</div></section>`;
}
function driveTo(x, full = true) {
  if (!x) return;
  setSlot('drivetrain', x.w); if (driveKind(x.s) === 'awd') M.awd = x.s;
  if (full) { render(); return; }
  renderTop();
  document.getElementById('drv-r').textContent = 100 - x.s + '%'; document.getElementById('drv-f').textContent = x.s + '%'; document.getElementById('drv-info').innerHTML = driveInfo();
}
const nearDrive = (list, s) => list.reduce((a, x) => Math.abs(x.s - s) < Math.abs(a.s - s) ? x : a, list[0]);
const tuningHtml = () => { const st = new Set([...STAGES.map(x => x[0]), 'drivetrain']);
  const html = driveHtml() + stagesHtml() + sectionsHtml(withFiled('tuning', TUNING).map(([t, s]) => [t === 'Power' ? 'More power' : t, s.filter(x => !st.has(x))]));
  return html ? html + '<p class="dim">Numbers come from the game’s own files. Not shown in 3D.</p>' : '<p class="empty">Nothing to tune on this car</p>'; };
// The painted details: one group at a time, there are over a hundred.
function detailsHtml() {
  const groups = [...filedIn('respray')].filter(([, s]) => s.some(sl => opts(sl).length > 1));
  if (!groups.length) return '';
  const order = ['Trim', 'Wheels', 'Engine', 'Chassis', 'Interior', 'Textiles'];
  groups.sort((a, b) => order.indexOf(a[0]) - order.indexOf(b[0]));
  const on = groups.find(([t]) => t === M.detail) || groups[0];
  return `<section class="axle"><h4><span${tip('details')}>Details</span></h4>
    <div class="pills dt-tabs">${groups.map(([t, s]) => { const n = s.filter(sl => sl in M.draft).length; return `<button class="pill${t === on[0] ? ' on' : ''}" data-detail="${t}">${t}${n ? ` · ${n}` : ''}</button>`; }).join('')}</div>
    ${on[1].filter(sl => opts(sl).length > 1).map(partRow).join('')}</section>`;
}
// The plate is edited on the car itself; the rows stay for a car with no 3D model.
const canPlate = () => !!(V.viewer?.loaded && V.viewer.plates.spots.length && slotInfo('plate_front_rear') && opts('plate_front_rear').length > 1);
const bodyHtml = () => sectionsHtml(withFiled('body', canPlate() ? BODY.filter(([t]) => t !== 'Plate') : BODY), 'No body parts on this car') + (canPlate() ? `<section class="axle"><h4>Plate</h4><button class="axle-link${['plate_front_rear', 'plate_base', '_plate'].some(k => k in M.draft) ? ' on' : ''}" data-look="plate">Edit the plate on the car</button></section>` : '') + (() => {
  const more = Object.keys(M.cat.slots).filter(sl => !SHOWN.has(sl) && !FILED[sl] && !/^(rims|rim\d_|panel_|tyres|wheel_|size_rear|paint|respray|vb_|ride_height|rs_)/.test(sl)
    && !/^Hidden slot/.test(slotInfo(sl).label) && !isExp(sl) && opts(sl).length);
  return more.length ? `<section class="axle"><h4><span${tip('more')}>More</span></h4>${more.map(partRow).join('')}</section>` : '';
})() + (() => {
  const exp = expHash() ? Object.keys(M.cat.slots).filter(sl => isExp(sl) && opts(sl).length) : [];
  return exp.length ? `<section class="axle"><h4>Experimental lights</h4><p class="dim">Light parts from other cars' tuning lists, written to the save. Not tested in game and not shown in 3D.</p>${exp.map(partRow).join('')}</section>` : '';
})();
const vinylHtml = () => sectionsHtml(withFiled('vinyl', VINYL), 'No liveries or stickers on this car');

const RS_FIRST = ['rs_body', 'rs_e68e11f7', 'rs_6de8311a', 'rs_8de64860'];
const SIDES = {'v:df_d': ['panel_doors_front', 'Driver door', 'rs_e68e11f7', 'Left door'], 'v:df_p': ['panel_doors_front', 'Passenger door', 'rs_e68e11f7', 'Right door'],
  'v:dr_d': ['panel_doors_rear', 'Driver rear door', 'rs_e68e11f7', 'Left rear door'], 'v:dr_p': ['panel_doors_rear', 'Passenger rear door', 'rs_e68e11f7', 'Right rear door'],
  'v:wl': ['panel_wing_l', 'Left fender', 'rs_6de8311a', 'Left fender'], 'v:wr': ['panel_wing_r', 'Right fender', 'rs_6de8311a', 'Right fender']};
const REPL = {'Replacement A': 'panel_colour_a', 'Replacement B': 'panel_colour_b'};
const isV = sl => sl.startsWith('v:');
const has = sl => !!slotInfo(sl);
function partsOf() {
  const rs = Object.keys(M.cat.slots).filter(sl => sl.startsWith('rs_') && (cur(sl) != null || base(sl) != null || opts(sl).some(p => p != null)));
  const first = RS_FIRST.filter(sl => rs.includes(sl)), rest = rs.filter(sl => !RS_FIRST.includes(sl)).sort((a, b) => partLabel(a).localeCompare(partLabel(b)));
  const shop = FINISH_ORDER.filter(sl => has(sl) && opts(sl).length > 1);
  const sides = Object.keys(SIDES).filter(v => has(SIDES[v][0]) && (sideOpt(v, 'A') !== undefined || sideOpt(v, 'B') !== undefined));
  const sided = new Set(sides.map(v => SIDES[v][2]));
  return [...first.filter(sl => !sided.has(sl)), ...sides, ...shop, ...rest];
}
const partLabel = sl => isV(sl) ? SIDES[sl][3] : slotInfo(sl).label.replace(/ (finish|respray)$/i, '').replace(/^Respray /, '');
const sideOpt = (v, x) => { const [sl, lab] = SIDES[v]; return slotInfo(sl)?.options.find(p => M.cat.names[p] === `${lab} · Colour ${x}`) ?? (String(M.cat.names[cur(sl)] || '').startsWith(`${lab} · Colour ${x}`) ? cur(sl) : undefined); };
const matName = (sl, p) => { if (p == null) return 'Factory'; const n = String(M.cat.names[p] || ''); return n ? n.replace(/ \(untested\)$/, '') : 'Unnamed'; };
const wordFor = (sl, mat) => mat === 'Factory' ? null : opts(sl).find(p => p != null && matName(sl, p) === mat);
function cardOf(sl) {
  if (!isV(sl)) return matName(sl, cur(sl));
  const [slot, lab, parent] = SIDES[sl], n = String(M.cat.names[cur(slot)] || '');
  const m = n.startsWith(lab + ' · ') && /Colour ([AB])/.exec(n); if (m) return 'Replacement ' + m[1];
  return has(parent) ? cardOf(parent) : 'Color 1';
}
function fits(sl, mat) {
  if (isV(sl)) { const parent = SIDES[sl][2]; return REPL[mat] ? sideOpt(sl, mat.slice(-1)) !== undefined : has(parent) ? fits(parent, mat) : mat === 'Color 1'; }
  if (REPL[mat]) return false;
  return mat === 'Factory' ? !!slotInfo(sl).nullable : mat !== 'Unnamed' && wordFor(sl, mat) !== undefined;
}
const PAINTS = ['Color 1', 'Color 2', 'Color 3'];
const paintCards = () => [...PAINTS, ...Object.keys(REPL).filter(m => has(REPL[m]))];
const FAMS = [['Carbon', /Carbon/], ['Gold', /Gold/], ['Anodized', /^Anodized/], ['Metal', /Chrome|Steel|Galvan|Metal|Titan|Alumin|Brass|Copper/],
  ['Plastic', /Plastic|Satin Black|Coated/], ['Colour', /./]];
const famOf = n => (FAMS.find(([, re]) => re.test(n)) || ['Colour'])[0];
const HUE = {black: '#161616', white: '#ececea', gray: '#8a8a8a', grey: '#8a8a8a', red: '#b01515', orange: '#e06a12', yellow: '#e8c21a', lime: '#8fd11d',
  green: '#2f8a2f', 'dark green': '#1d4d24', blue: '#1f5fc4', purple: '#6a32b0', violet: '#7d4fd0', pink: '#e2559b', 'hot pink': '#ff3c9a', beige: '#cdbb94',
  brown: '#6b4a2b', wine: '#5e1420', maroon: '#5a1010', taupe: '#8b7d6b', cream: '#efe6cf'};
const METAL = {Chrome: '#d9dde2', 'Satin Chrome': '#b9bec4', 'Stainless Steel': '#a9adb2', 'Plain Steel': '#8f949a', 'Black Steel': '#3c3f43', Galvanized: '#a4aaa6',
  'Galvanized Black': '#2e302f', 'Galvanized Steel': '#9aa19c', 'Black Metal': '#26282a', Titanium: '#8a8d8f', Aluminum: '#c3c6c9', Brass: '#b5a04a', Copper: '#b8703f'};
function swatchOf(n) {
  if (/Carbon/.test(n)) return `repeating-linear-gradient(45deg,#1b1b1b 0 3px,#333 3px 6px)`;
  if (/Rose Gold/.test(n)) return '#c98f7a';
  if (/Gold/.test(n)) return /12K/.test(n) ? '#c9a85a' : /18K/.test(n) ? '#d4ad4b' : /22K/.test(n) ? '#ddb440' : '#e6bb35';
  if (METAL[n]) return METAL[n];
  const a = /^Anodized (.+)$/.exec(n); if (a) return HUE[a[1].toLowerCase()] || '#777';
  if (/Shiny Black Plastic/.test(n)) return '#0d0d0d';
  if (/Plastic|Satin Black|Coated/.test(n)) return '#1e1e1e';
  const c = HUE[n.replace(/^Gloss /, '').toLowerCase()]; return c || '#777';
}
const TYPES = ['Black', 'Grey', 'White', 'Red', 'Orange', 'Brown', 'Yellow', 'Green', 'Blue', 'Purple', 'Pink'];
function typeOf(hx) {
  const [r, g, b] = [0, 2, 4].map(i => parseInt(hx.slice(i, i + 2), 16) / 255), mx = Math.max(r, g, b), mn = Math.min(r, g, b), l = (mx + mn) / 2;
  const s = mx === mn ? 0 : (mx - mn) / (1 - Math.abs(2 * l - 1));
  if (l < 0.1 || (s < 0.15 && l < 0.2)) return 'Black';
  if (s < 0.14) return l > 0.82 ? 'White' : 'Grey';
  let hue = mx === r ? ((g - b) / (mx - mn)) % 6 : mx === g ? (b - r) / (mx - mn) + 2 : (r - g) / (mx - mn) + 4; hue = (hue * 60 + 360) % 360;
  if ((hue < 45 || hue > 340) && l < 0.42 && s < 0.65 && hue > 10 && hue < 45) return 'Brown';
  if (hue < 12 || hue >= 340) return 'Red';
  if (hue < 42) return l < 0.4 || (s < 0.5 && l < 0.75) ? 'Brown' : 'Orange';
  if (hue < 70) return s < 0.45 && l > 0.55 ? 'White' : l < 0.35 ? 'Brown' : 'Yellow';
  if (hue < 170) return 'Green';
  if (hue < 255) return 'Blue';
  if (hue < 290) return 'Purple';
  return 'Pink';
}
const FIN_GROUPS = [['Gloss', /^(Gloss|Smooth Gloss)$/], ['Metallic', /Metallic/], ['Matte and satin', /^Solid (Matte|Satin)$/], ['Glitter', /Glitter/],
  ['Pearl and flip', /Pearl|Flip/], ['Metal', /Chrome|Brushed/], ['Colour shift', /Colour shift/]];
const finGroup = n => (FIN_GROUPS.find(([, re]) => re.test(n)) || ['Other'])[0];
const FIN_LOOK = n => /Smooth Gloss/.test(n) ? [0.06, 0.05] : /^Gloss$/.test(n) ? [0.12, 0.05] : /Premium Metallic/.test(n) ? [0.2, 0.7] : /Matte Metallic/.test(n) ? [0.72, 0.5]
  : /Satin Metallic/.test(n) ? [0.45, 0.55] : /Metallic/.test(n) ? [0.3, 0.55] : /Solid Matte/.test(n) ? [0.85, 0] : /Solid Satin/.test(n) ? [0.5, 0.05]
  : /Chrome/.test(n) ? [0.03, 1] : /Brushed/.test(n) ? [0.35, 0.9] : /Glitter|Flip|Pearl|shift/.test(n) ? [0.18, 0.6] : null;
function cfgOf(c) {
  if (c.kind === 'paint') {
    const sl = 'paint_ch' + c.i, fin = 'paint_fin' + c.i, mine = has(sl) ? opts(sl).filter(p => p != null && !/^TEST/i.test(nameOf(sl, p))) : [];
    return {title: 'Colour ' + c.i, col: has(sl) ? [sl] : [], fin: has(fin) ? [fin] : [], cols: mine.map(p => ({p, name: nameOf(sl, p).replace(/ \(name unknown\)/, ''), hex: (SWATCH[nameOf(sl, p)] || '#777').slice(1)})), pre: c.i};
  }
  if (c.kind === 'repl') { const sl = REPL[c.m]; return {title: c.m.replace('Replacement', 'Replacement colour'), col: [sl], fin: [], cols: opts(sl).filter(p => p != null).map(p => ({p, name: M.cat.names[p], hex: M.cat.rimPaint[p]?.hex || '777777'}))}; }
  const zs = c.zone === 'all' ? ZONES.filter(i => has(`rim${i}_colour`)) : [c.zone];
  return {title: c.zone === 'all' ? 'Wheel paint · all zones' : 'Wheel paint · rim ' + c.zone, col: zs.map(i => `rim${i}_colour`), fin: zs.map(i => `rim${i}_finish`),
    cols: (slotInfo(`rim${zs[0]}_colour`)?.options || []).map(p => ({p, name: M.cat.names[p], hex: M.cat.rimPaint[p]?.hex || '777777'}))};
}
const nameIn = (sl, n) => slotInfo(sl)?.options.find(p => M.cat.names[p] === n);
function shared(sls) { const ns = sls.map(sl => cur(sl) == null ? null : M.cat.names[cur(sl)]); return ns.every(n => n === ns[0]) ? ns[0] : ''; }
function cfgHtml() {
  const c = cfgOf(M.cfg), curName = shared(c.col), curFin = shared(c.fin), pv = c.pre && M.prev?.[c.pre];
  const save = new Map(c.cols.map(x => [x.name, x]));
  const pal = c.pre ? (M.cat.palette || []).filter(([n]) => !save.has(n)).map(([n, hx]) => ({p: null, name: n, hex: hx})) : [];
  const all = [...c.cols, ...pal], by = {}; for (const x of all) (by[typeOf(x.hex)] ||= []).push(x);
  const t = M.cfgType && by[M.cfgType] ? M.cfgType : TYPES.find(k => by[k]?.some(x => x.name === curName)) || TYPES.find(k => by[k]);
  const sw = x => `<button class="cf-sw${x.name === curName && !pv ? ' on' : ''}${x.p == null ? ' pv' : ''}${pv && pv === x.hex ? ' on' : ''}" data-cfc="${x.p ?? ''}" data-hex="${x.hex}" title="${esc(x.name)}${x.p == null ? ' (preview only)' : ''}" style="background:#${x.hex}"></button>`;
  const fins = c.fin.length ? opts(c.fin[0]).filter(p => p != null) : [];
  const fgrp = [...FIN_GROUPS.map(([g]) => g), 'Other'].map(g => [g, fins.filter(p => finGroup(M.cat.names[p]) === g)]).filter(([, l]) => l.length);
  const shown = pv ? (M.cat.palette || []).find(([, hx]) => hx === pv)?.[0] + ' (preview)' : curName == null ? 'Factory' : curName === '' ? 'Mixed' : curName;
  return `<div class="cf"><div class="cf-h"><button class="cf-back" data-cf="close" aria-label="Back">${ICON.back}</button><b>${esc(c.title)}</b>
      <span class="cf-now"><i style="background:#${pv || all.find(x => x.name === curName)?.hex || '444'}"></i>${esc(shown)}${curFin ? ' · ' + esc(curFin) : ''}</span></div>
    ${fgrp.length ? `<div class="cf-sec"><h5>Finish</h5>${fgrp.map(([g, l]) => `<div class="cf-fg"><span>${g}</span><div class="pills">${l.map(p => `<button class="pill${M.cat.names[p] === curFin ? ' on' : ''}" data-cff="${esc(M.cat.names[p])}">${esc(M.cat.names[p].replace('Colour shift ', 'Film '))}</button>`).join('')}</div></div>`).join('')}</div>` : ''}
    <div class="cf-sec"><h5>Colour</h5>
      <div class="cf-types">${TYPES.filter(k => by[k]).map(k => `<button class="${k === t ? 'on' : ''}" data-cft="${k}"><i style="background:#${by[k][Math.floor(by[k].length / 2)].hex}"></i>${k}</button>`).join('')}</div>
      <div class="cf-grid">${(by[t] || []).sort((a, b) => lum(a.hex) - lum(b.hex)).map(sw).join('')}</div>
      ${c.pre && !c.col.length ? '<p class="dim">This car’s body colour words aren’t mapped yet: colours show on the 3D car only.</p>' : pal.length ? '<p class="dim">Dashed swatches preview on the 3D car only: their save words aren’t mapped yet.</p>' : ''}
      ${pv ? '<p class="warn-s">Preview only, not saved.</p>' : ''}</div></div>`;
}
const lum = hx => { const [r, g, b] = [0, 2, 4].map(i => parseInt(hx.slice(i, i + 2), 16)); return 0.3 * r + 0.59 * g + 0.11 * b; };
function cfgPickColour(p, hex) {
  const c = cfgOf(M.cfg);
  if (!p) { if (c.pre) { (M.prev ||= {})[c.pre] = hex; render(); draw3d(); } return; }
  const n = M.cat.names[p];
  if (c.pre) delete M.prev?.[c.pre];
  for (const sl of c.col) setSlot(sl, nameIn(sl, n) ?? null);
  render(); draw3d();
}
function cfgPickFinish(n) { for (const sl of cfgOf(M.cfg).fin) setSlot(sl, nameIn(sl, n) ?? null); render(); draw3d(); }
function groupsNow() {
  const parts = partsOf(), by = new Map();
  for (const m of [...paintCards(), ...(M.newMats || [])]) by.set(m, []);
  for (const sl of parts) { const m = cardOf(sl); if (!by.has(m)) by.set(m, []); by.get(m).push(sl); }
  const pc = paintCards(), famRank = m => pc.includes(m) ? -1 : m === 'Factory' ? 98 : m === 'Unnamed' ? 99 : FAMS.findIndex(([f]) => f === famOf(m));
  return [...by.entries()].sort((a, b) => famRank(a[0]) - famRank(b[0]) || pc.indexOf(a[0]) - pc.indexOf(b[0]) || a[0].localeCompare(b[0]));
}
function cardSwatch(mat) {
  const pi = PAINTS.indexOf(mat) + 1;
  if (pi) { if (M.prev?.[pi]) return '#' + M.prev[pi]; const n = has('paint_ch' + pi) ? nameOf('paint_ch' + pi, cur('paint_ch' + pi)) : ''; return SWATCH[n] || null; }
  if (REPL[mat]) { const p = cur(REPL[mat]); return p && M.cat.rimPaint[p]?.hex ? '#' + M.cat.rimPaint[p].hex : null; }
  return mat === 'Factory' || mat === 'Unnamed' ? null : swatchOf(mat);
}
function groupCard([mat, sls]) {
  const pi = PAINTS.indexOf(mat) + 1, rp = REPL[mat], pick = M.pick, nofit = pick && !sls.includes(pick) && !fits(pick, mat);
  const changed = sls.some(sl => (isV(sl) ? SIDES[sl][0] : sl) in M.draft) || (pi && ('paint_ch' + pi in M.draft || 'paint_fin' + pi in M.draft)) || (rp && rp in M.draft);
  const sub = pi ? [M.prev?.[pi] ? 'Preview colour' : has('paint_ch' + pi) ? nameOf('paint_ch' + pi, cur('paint_ch' + pi)).replace(/ \(name unknown\)/, '') : 'Factory colour',
      has('paint_fin' + pi) ? nameOf('paint_fin' + pi, cur('paint_fin' + pi)) : ''].filter(Boolean).join(' · ')
    : rp ? nameOf(rp, cur(rp)) : mat === 'Factory' ? 'As the car was built' : famOf(mat);
  const bg = cardSwatch(mat), edit = pi || rp;
  const head = `<div class="cg-h">${edit ? `<button class="cg-sw btn${bg ? '' : ' none'}" style="${bg ? 'background:' + bg : ''}" data-cfopen="${pi ? 'p' + pi : esc(mat)}" title="Choose colour and finish"><i>✎</i></button>` : `<i class="cg-sw${bg ? '' : ' none'}" style="${bg ? 'background:' + bg : ''}"></i>`}
      <span><b>${esc(pi ? 'Colour ' + pi : rp ? mat.replace('Replacement', 'Replacement colour') : mat === 'Unnamed' ? 'Other finish' : mat)}</b><small>${esc(sub)}</small></span></div>`;
  return `<div class="cg${changed ? ' changed' : ''}${nofit ? ' nofit' : ''}${pick && !nofit && !sls.includes(pick) ? ' canfit' : ''}" data-drop="${esc(mat)}">${head}
    <div class="cg-chips">${sls.map(sl => `<button class="chip-p${isV(sl) ? ' side' : ''}${sl === pick ? ' on' : ''}${(isV(sl) ? SIDES[sl][0] : sl) in M.draft ? ' moved' : ''}" draggable="true" data-chip="${sl}">${esc(partLabel(sl))}</button>`).join('') || `<span class="cg-empty">${pick ? 'Click to move it here' : 'Drag parts here'}</span>`}</div></div>`;
}
function libraryHtml() {
  const all = new Set(); for (const sl of new Set(partsOf().map(x => isV(x) ? SIDES[x][2] : x).filter(has))) for (const p of opts(sl)) if (p != null) { const n = matName(sl, p); if (n !== 'Unnamed' && !/^Unknown|^Factory finish/.test(n) && !PAINTS.includes(n)) all.add(n); }
  const pick = M.pick, ok = n => !pick || fits(pick, n), L = M.libOpt ||= {cf: 'Gloss', big: false, tex: 'Polished'};
  const tile = (n, label) => n && all.has(n) ? `<button class="lt${ok(n) ? '' : ' nofit'}" data-mat="${esc(n)}" title="${esc(n)}"><i style="background:${swatchOf(n)}"></i><span>${esc(label || n)}</span></button>` : '';
  const sw = (k, vals) => `<span class="lsw">${vals.map(v => `<button class="${L[k] === v ? 'on' : ''}" data-lopt="${k}" data-v="${v}">${v === true ? 'Large' : v === false ? 'Normal' : v}</button>`).join('')}</span>`;
  const fam = f => [...all].filter(n => famOf(n) === f).sort();
  const sect = (title, ctl, tiles) => tiles.trim() ? `<div class="lf"><div class="lf-h">${title}${ctl}</div><div class="lts">${tiles}</div></div>` : '';
  const carb = fam('Carbon'), cname = w => carb.find(n => (L.big === /^Large/.test(n)) && (L.cf === 'Gloss' ? /Gloss/.test(n) : /Dry|Matte/.test(n))
    && (w === 'Classic' ? !/Twill|Plain|Forged/.test(n) : new RegExp(w).test(n))) || (w === 'Classic' ? carb.find(n => /Carbon fibre/.test(n)) : undefined);
  const carbon = ['Twill', 'Plain', 'Forged', 'Classic'].map(w => tile(cname(w), w === 'Classic' ? 'Carbon' : w)).join('');
  const gold = fam('Gold'), gname = k => gold.find(n => n.startsWith(k) && (k === '18K Rose' || (L.tex === 'Polished' ? !/Brushed|Turned/.test(n) && !/Rose/.test(n) : n.includes(L.tex))));
  const golds = ['12K', '18K', '22K', '24K', '18K Rose'].map(k => tile(gname(k), k === '18K Rose' ? 'Rose' : k)).join('');
  return `<div class="lib"><div class="lib-h"><b>${pick ? 'Material for ' + esc(partLabel(pick)) : 'Add a material'}</b><button class="lib-x" data-lib="0" aria-label="Close">×</button></div>
    ${sect('Carbon', sw('cf', ['Gloss', 'Matte']) + sw('big', [false, true]), carbon)}
    ${sect('Metal', '', fam('Metal').map(n => tile(n)).join(''))}
    ${sect('Gold', sw('tex', ['Polished', 'Brushed', 'Turned']), golds)}
    ${sect('Anodized', '', fam('Anodized').map(n => tile(n, n.replace(/^Anodized /, ''))).join(''))}
    ${sect('Plastic', '', fam('Plastic').map(n => tile(n, n.replace(/ Plastic$/, ''))).join(''))}
    ${sect('Colour', '', fam('Colour').map(n => tile(n)).join(''))}</div>`;
}
function resprayHtml() {
  if (M.cfg) return `<section class="axle">${cfgHtml()}</section>`;
  const parts = partsOf();
  return parts.length ? `<section class="axle"><h4><span${tip('paint')}>Colours and materials</span></h4>
    <p class="dim cg-tip">${M.pick ? `Moving ${esc(partLabel(M.pick))}: click a card or a material. Click it again to cancel.` : 'Drag a part to another card, or click it and then the card. ✎ sets a colour and its finish.'}</p>
    <div class="cgs">${groupsNow().map(groupCard).join('')}
    <button class="cg-add" data-lib="1"><i>+</i>${M.pick ? 'More materials for this part' : 'Add material'}</button></div>
    ${M.lib ? libraryHtml() : ''}</section>${rimPaintHtml()}${detailsHtml()}` : '<section class="axle"><h4>Colours and materials</h4><p class="dim">No paintable parts on this car</p></section>' + rimPaintHtml() + detailsHtml();
}
function movePart(sl, mat) {
  if (!fits(sl, mat)) return toast(`The ${partLabel(sl).toLowerCase()} doesn’t come in ${mat.toLowerCase()}`);
  if (isV(sl)) {
    const [slot, lab] = SIDES[sl], now = String(M.cat.names[cur(slot)] || '');
    if (REPL[mat]) {
      const other = Object.entries(SIDES).find(([v, [s2, l2]]) => v !== sl && s2 === slot && now.startsWith(l2 + ' · '));
      if (other) toast(`One ${/rear/.test(lab) ? 'rear door' : /fender/.test(lab) ? 'fender' : 'front door'} at a time: the ${other[1][1].toLowerCase()} goes back`);
      setSlot(slot, sideOpt(sl, mat.slice(-1)));
    } else {
      if (now.startsWith(lab + ' · ')) setSlot(slot, null);
      const parent = SIDES[sl][2];
      if (has(parent) && cardOf(parent) !== mat) {
        setSlot(parent, wordFor(parent, mat) ?? null);
        toast(/fender/i.test(lab) ? 'Both fenders share one material: both moved' : 'The doors share one material: all moved');
      }
    }
  } else setSlot(sl, wordFor(sl, mat) ?? null);
  M.pick = null;
  if (M.newMats) M.newMats = M.newMats.filter(m => m !== mat);
  render(); draw3d();
}

const PANEL_COLS = [['panel_colour_a', 'Colour A'], ['panel_colour_b', 'Colour B']];
const PANEL_PARTS = ['panel_doors_front', 'panel_doors_rear', 'panel_wing_l', 'panel_wing_r'];
function panelsHtml() {
  const cols = PANEL_COLS.filter(([sl]) => slotInfo(sl)), parts = PANEL_PARTS.filter(sl => slotInfo(sl) && opts(sl).length > 1);
  if (!cols.length && !parts.length) return '';
  const rp = M.cat.rimPaint || {};
  const grid = sl => `<div class="rsws"><button class="rsw stock${cur(sl) == null ? ' on' : ''}" data-set="${sl}" data-v="" title="Factory">×</button>${
    slotInfo(sl).options.map(p => `<button class="rsw${p === cur(sl) ? ' on' : ''}" data-set="${sl}" data-v="${p}" title="${esc(nameOf(sl, p))}" style="background:#${rp[p]?.hex || '777'}"></button>`).join('')}</div>`;
  return `<section class="axle"><h4><span${tip('panels')}>Panels</span></h4>
    ${cols.map(([sl, lab]) => `<div class="field${sl in M.draft ? ' changed' : ''}"><div class="field-h"><span>Replacement ${lab}</span><b>${esc(nameOf(sl, cur(sl)))}</b></div>${grid(sl)}</div>`).join('')}
    ${parts.map(sl => field(label(sl), sl, pills(sl, opts(sl)))).join('')}
    <p class="dim">Driver side is the left. Matched on a PS5 with a Dubsta.</p></section>`;
}

root.addEventListener('click', e => {
  const cf = e.target.closest('[data-cfopen],[data-cf],[data-cfc],[data-cff],[data-cft]');
  if (cf) { e.stopImmediatePropagation(); const d = cf.dataset;
    if (d.cfopen) { M.cfg = /^p\d$/.test(d.cfopen) ? {kind: 'paint', i: +d.cfopen[1]} : /^z/.test(d.cfopen) ? {kind: 'rim', zone: d.cfopen === 'zall' ? 'all' : +d.cfopen.slice(1)} : {kind: 'repl', m: d.cfopen}; M.cfgType = null; M.pick = null; }
    else if (d.cf === 'close') M.cfg = null;
    else if ('cfc' in d) return cfgPickColour(d.cfc || null, d.hex);
    else if (d.cff) return cfgPickFinish(d.cff);
    else if (d.cft) M.cfgType = d.cft;
    if (d.cfopen) M.cfTop = document.getElementById('mod-body').scrollTop;
    render(); document.getElementById('mod-body').scrollTop = d.cf === 'close' ? M.cfTop || 0 : 0; return; }
  if (M.tab !== 'respray') return;
  const dt = e.target.closest('[data-detail]');
  if (dt) { e.stopImmediatePropagation(); M.detail = dt.dataset.detail; M.open = null; render(); return; }
  const chip = e.target.closest('[data-chip]');
  if (chip) { e.stopImmediatePropagation(); M.pick = M.pick === chip.dataset.chip ? null : chip.dataset.chip; render(); return; }
  const ph = e.target.closest('[data-paint]');
  if (ph && !M.pick) { e.stopImmediatePropagation(); M.paintOpen = M.paintOpen === +ph.dataset.paint ? null : +ph.dataset.paint; render(); return; }
  const lo = e.target.closest('[data-lopt]');
  if (lo) { e.stopImmediatePropagation(); const v = lo.dataset.v; M.libOpt[lo.dataset.lopt] = v === 'true' ? true : v === 'false' ? false : v; render(); return; }
  const lib = e.target.closest('[data-lib]');
  if (lib) { e.stopImmediatePropagation(); M.lib = lib.dataset.lib === '1'; render(); return; }
  const mt = e.target.closest('[data-mat]');
  if (mt) { e.stopImmediatePropagation(); const m = mt.dataset.mat;
    if (M.pick) { M.lib = false; return movePart(M.pick, m); }
    M.newMats = [...new Set([...(M.newMats || []), m])]; M.lib = false; render(); return; }
  const card = e.target.closest('[data-drop]');
  if (card && M.pick && !e.target.closest('button:not([data-chip])')) { e.stopImmediatePropagation(); movePart(M.pick, card.dataset.drop); }
}, true);
root.addEventListener('dragstart', e => { const c = e.target.closest?.('[data-chip]'); if (!c) return;
  M.drag = c.dataset.chip; e.dataTransfer.setData('text/plain', M.drag); e.dataTransfer.effectAllowed = 'move';
  root.querySelectorAll('[data-drop]').forEach(d => d.classList.toggle('nofit', !fits(M.drag, d.dataset.drop) && d.dataset.drop !== matName(M.drag, cur(M.drag)))); });
root.addEventListener('dragend', () => { M.drag = null; root.querySelectorAll('.cg.nofit, .cg.over').forEach(d => d.classList.remove('nofit', 'over')); });
root.addEventListener('dragover', e => { const d = e.target.closest?.('[data-drop]'); if (!d || !M.drag || d.classList.contains('nofit')) return; e.preventDefault(); d.classList.add('over'); });
root.addEventListener('dragleave', e => { const d = e.target.closest?.('[data-drop]'); if (d && !d.contains(e.relatedTarget)) d.classList.remove('over'); });
root.addEventListener('drop', e => { const d = e.target.closest?.('[data-drop]'); if (!d || !M.drag) return; e.preventDefault(); const sl = M.drag; M.drag = null; movePart(sl, d.dataset.drop); });
root.addEventListener('click', e => {
  const t = e.target.closest('button'); if (!t) return;
  if (t.dataset.m === 'back') { if (!dirty() || confirm('Leave without confirming? Picks since the last confirm are dropped.')) close(); return; }
  if (t.dataset.m === 'confirm') { D.setStaged(M.car.guid, M.draft); M.draft = D.staged(M.car.guid); render();
    if (Object.keys(M.draft).length) askNext(); else D.toast('Taken off the work order'); return; }
  if (t.dataset.m === 'view') { askDone(); close(); window.dispatchEvent(new CustomEvent('dbsl-workorder')); return; }
  if (t.dataset.m === 'keep') { askDone(); return; }
  if (t.dataset.m === 'calib') { calToggle(); t.classList.toggle('on', calOpen()); calibMount(); return; }
  if (t.dataset.m === 'reset') {
    const keep = Object.fromEntries(Object.entries(M.draft).filter(([k]) => k.startsWith('_') && k !== '_stance' && k !== '_plate'));
    if (D.staged(M.car.guid)._plate) keep._plate = D.staged(M.car.guid)._plate;
    if (Object.keys(keep).length !== Object.keys(M.draft).length) { M.draft = keep; M.unlinked = false; PE.close(); plateTag(); render(); draw3d(); } return; }
  if (t.dataset.m === 'link') {
    if (M.unlinked) { M.unlinked = false; for (const sl of REAR) { if (base(sl) == null) delete M.draft[sl]; else M.draft[sl] = null; } }
    else M.unlinked = true;
    render(); draw3d(); return;
  }
  if (t.dataset.h3ax) { pick3(M.part || (M.tab === 'stance' ? 'susp' : 'rim'), t.dataset.h3ax); return; }
  if (t.dataset.h3part) { pick3(t.dataset.h3part); return; }
  if (t.dataset.h3s) { step3(t.parentNode.dataset.h3k, +t.dataset.h3s); return; }
  if ('h3copy' in t.dataset) { copy3(); return; }
  if ('h3stock' in t.dataset) { stockPair3(); return; }
  if ('h3undo' in t.dataset) { undo3(); return; }
  if (t.dataset.typ) { M.typ = t.dataset.typ; M.tyFam = undefined; render(); return; }
  if (t.dataset.tab) { goTab(t.dataset.tab); document.getElementById('mod-body').scrollTop = 0; return; }
  if (t.dataset.part) { M.open = M.open === t.dataset.part ? null : t.dataset.part; render(); return; }
  if (t.dataset.group) { M.group[t.dataset.sl] = t.dataset.group; M.q[t.dataset.sl] = ''; if (/^rims/.test(t.dataset.sl)) M.kbd = t.dataset.sl; render(); return; }
  if (t.dataset.drv) { const l = driveSets().filter(x => driveKind(x.s) === t.dataset.drv); driveTo(l.find(x => x.w == null) || nearDrive(l, M.awd ?? 35)); return; }
  if (t.dataset.tread) { treadSet(t.dataset.tread); render(); draw3d(); return; }
  if (t.dataset.set) { if (/^rims/.test(t.dataset.set)) M.kbd = t.dataset.set; stage(t.dataset.set, t.dataset.v || null); }
  if (t.dataset.stType) {
    // Owner, 19 Dec 2026: a tier switch starts from the setpoint of the last work order (or the save), never from blended edits.
    for (const sl of FIT.ride.slots) delete M.draft[sl];
    M.susp = t.dataset.stType; M.liftPref = null; M.split.lift = M.susp === 'cups'; M.split.ride = false;
    const x = rideNow(cur); if (x.f !== x.r) M.split.ride = true;
    if (RIDE.tierOf(x) !== M.susp) fitRide();
    setStance(stanceNow()); }
  if ('stAir' in t.dataset) { airToggle(); return; }
  if ('stTurn' in t.dataset) { turnWheels(); return; }
  if ('steer' in t.dataset) { setSlot(STEER, t.dataset.steer || null); render(); draw3d(); turnWheels(true); return; }
  if (t.dataset.liftStep) { liftStep(t.dataset.ax, +t.dataset.liftStep); return; }
  if ('liftLink' in t.dataset) { if (liftLinked()) M.split.lift = true; else { const L = liftList('both'), [lf] = liftPair(); M.split.lift = false; if (L.length) setLift('both', L.includes(lf) ? lf : L[0]); } render(); return; }
  if ('stLink' in t.dataset) { const s = stanceNow(); s.link = !s.link; if (!s.link) s.r = {...s.f}; setStance(s); }
  if ('stReset' in t.dataset) { for (const sl of [...FIT_SLOTS, STEER]) delete M.draft[sl]; M.split = {}; M.susp = null; M.liftPref = null; setStance(structuredClone(STANCE0)); }
  if (t.dataset.step) { fitStep(t.dataset.fit, t.dataset.ax, +t.dataset.step); return; }
  if (t.dataset.axle) { M.axle = t.dataset.axle; render(); return; }
  if (t.dataset.zone) { M.zone = t.dataset.zone === 'all' ? 'all' : +t.dataset.zone; render(); return; }
  if ('rimc' in t.dataset) { setZones('colour', t.dataset.rimc); return; }
  if ('rimf' in t.dataset) { setZones('finish', t.dataset.rimf); return; }
  if ('wheel' in t.dataset) { pickWheel(t.dataset.wheel || null); return; }
  if (t.dataset.rsize) { stepSize(+t.dataset.rsize); return; }
  if (t.dataset.roff) { fitStep('offset', {all: 'both', front: 'f', rear: 'r'}[axleNow()], +t.dataset.roff); return; }
  if (t.dataset.tyopen) { M.tyOpen = M.tyOpen === t.dataset.tyopen ? null : t.dataset.tyopen; render(); tyreShow(); return; }
  if ('tymix' in t.dataset) { M.tyMix = !M.tyMix; M.tyOpen = null; render(); return; }
  if (t.dataset.tystep) { tyreStep(t.dataset.sl, +t.dataset.tystep); return; }
  if ('typick' in t.dataset) { tyrePick(t.dataset.sl, t.dataset.typick || null); return; }
  if (t.dataset.gstep) { fitStep(t.dataset.fit, {all: 'both', front: 'f', rear: 'r'}[axleNow()], +t.dataset.gstep); return; }
  if (t.dataset.fitLink) { toggleSplit(t.dataset.fitLink);
    setStance(stanceNow());
  }
});
root.addEventListener('keydown', e => { const r = e.target.closest?.('[data-drive]'); if (!r || !/^(Arrow|Page|Home|End)/.test(e.key)) return;
  e.preventDefault(); e.stopPropagation(); const l = driveSets().filter(x => driveKind(x.s) === 'awd'), i = l.findIndex(x => x.w === cur('drivetrain')), up = /Right|Up/.test(e.key);
  const x = e.key === 'Home' ? l[0] : e.key === 'End' ? l.at(-1) : l[Math.max(0, Math.min(l.length - 1, i + (up ? 1 : -1)))]; r.value = x.s; driveTo(x, false); });
root.addEventListener('change', e => { if (e.target.closest('[data-drive]')) return;
  const c = e.target.closest('[data-pick]');
  if (c) { if (c.dataset.pick === 'wf') { M.wfilter = c.value; M.q.wheels = ''; render(); } else { M.tyFam = c.value || null; render(); tyreShow(); } root.querySelector(`[data-pick="${c.dataset.pick}"]`)?.focus(); return; }
  const s = e.target.closest('[data-sel]'); if (s) stage(s.dataset.sel, s.value || null); });
root.addEventListener('input', e => {
  const dr = e.target.closest('[data-drive]');
  if (dr) { const x = nearDrive(driveSets().filter(y => driveKind(y.s) === 'awd'), +dr.value); dr.value = x.s; dr.setAttribute('aria-valuetext', x.s + '% front'); if (x.w !== cur('drivetrain')) driveTo(x, false); return; }
  const lf = e.target.closest('[data-lift]');
  if (lf) { const ax = lf.dataset.ax, L = liftList(ax)[+lf.value]; M.kbd = 'lift:' + ax; if (L != null) setLift(ax, L); root.querySelector(`[data-lift][data-ax="${ax}"]`)?.focus(); return; }
  const fd = e.target.closest('[data-fit]');
  if (fd) { M.kbd = `fit:${fd.dataset.fit}:${fd.dataset.ax}`; root.querySelectorAll('.slide.kbd').forEach(x => x.classList.remove('kbd')); fd.closest('.slide')?.classList.add('kbd');
    const k = fd.dataset.fit, ax = fd.dataset.ax, [all, f, r] = FIT[k].slots, list = fitList(k, ax === 'both' ? all : ax === 'f' ? f : r), x = list[+fd.value];
    setFit(k, ax, x.v); document.getElementById(`fit-${k}-${ax}`).textContent = fitText(k, x, ax);
    const lb = k === 'ride' && document.getElementById('lift-box'); if (lb) lb.outerHTML = liftHtml();
    const fn = k === 'ride' && document.getElementById('float-note'); if (fn) fn.outerHTML = floatHtml();
    setStance(stanceNow(), false); return; }
  const f = e.target.closest('[data-find]'); if (!f) return;
  M.q[f.dataset.find] = f.value; render();
  const again = root.querySelector(`[data-find="${f.dataset.find}"]`); again.focus(); again.setSelectionRange(f.value.length, f.value.length);
});
function askNext() {
  askDone();
  const p = document.createElement('div');
  p.className = 'ask'; p.id = 'mod-ask';
  p.innerHTML = `<div class="ask-card" role="dialog" aria-label="Added to the work order"><h3>Added to the work order</h3>
    <div class="ask-btns"><button class="ask-view" data-m="view">View work orders now</button>
    <button class="ask-keep" data-m="keep"><i></i><span>Continue customizing</span></button></div></div>`;
  root.append(p);
  p.querySelector('.ask-keep i').addEventListener('animationend', askDone);
  p.addEventListener('click', e => { if (e.target === p) askDone(); });
}
function askDone() { document.getElementById('mod-ask')?.remove(); }
window.addEventListener('dbsl-modify', e => open(e.detail));
const TABS = ['wheels', 'stance', 'tuning', 'respray', 'body', 'vinyl'];
window.addEventListener('keydown', e => {
  if (!M.car || !M.cat || e.ctrlKey || e.metaKey || e.altKey) return;
  if (e.target.closest?.('input:not([type=range]), textarea, select') || document.querySelector('.ask, .dlg:not([hidden]), .wo:not([hidden])')) return;
  if (/^[oOuU]$/.test(e.key) && !e.repeat && !document.querySelector('.overlay:not([hidden])')) { look(/o/i.test(e.key) ? 'doors' : 'under'); return; }
  if (/^[tT]$/.test(e.key) && !e.repeat && !document.querySelector('.overlay:not([hidden])')) { if (canTurn()) turnWheels(); return; }
  if (/^[aA]$/.test(e.key) && M.tab === 'stance' && airy() && !e.target.closest?.('input:not([type=range])')) { airToggle(); return; }
  if (/^[1-6]$/.test(e.key) && !e.target.closest?.('input')) { goTab(TABS[+e.key - 1]); return; }
  if (/^[sS]$/.test(e.key) && !e.repeat && canSee()) { see(!seeThrough()); tools(); return; }
  if (!legacy() && /^(wheels|stance)$/.test(M.tab) && !e.target.closest?.('input, select')) {
    if (/^[xX]$/.test(e.key) && M.part) { pick3(M.part, other(at3())); return; }
    const d = {ArrowUp: 1, ArrowRight: 1, ArrowDown: -1, ArrowLeft: -1}[e.key], h = V.viewer?.handles, k = h && (h.hot || h.key); if (!d) return;
    e.preventDefault();
    if (M.tab === 'wheels' && /Left|Right/.test(e.key)) { if (tireOn()) tyreStep(tireX(), d); else if (M.part) stepWheel(d); } else if (M.part && k) step3(k, d);
    else if (M.part) step3({rim: 'size', tire: 'profile', susp: 'ride'}[M.part], d);
    return;
  }
  if (M.tab === 'wheels' && /^(x|X)$/.test(e.key) && !e.target.closest?.('input')) { M.axle = AXLES[(AXLES.indexOf(axleNow()) + 1) % 3]; render(); return; }
  if (M.tab === 'wheels' && /^Arrow/.test(e.key) && !e.target.closest?.('input, select')) {
    e.preventDefault();
    if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') stepWheel(e.key === 'ArrowRight' ? 1 : -1); else stepSize(e.key === 'ArrowUp' ? 1 : -1);
    return;
  }
  if (!/^Arrow(Left|Right|Up|Down)$/.test(e.key) || !M.kbd) return;
  if (e.target.matches?.('input[type=range]')) return;
  const up = e.key === 'ArrowUp' || e.key === 'ArrowRight';
  if (M.tab === 'stance' && M.kbd.startsWith('lift:')) { e.preventDefault(); liftStep(M.kbd.slice(5), up ? 1 : -1); return; }
  if (M.tab === 'stance' && M.kbd.startsWith('fit:')) { e.preventDefault(); const [, k, ax] = M.kbd.split(':'); fitStep(k, ax, up ? 1 : -1); return; }
});
function airToggle() { M.airUp = !M.airUp; stanceChanged(); render(); }
// How the editor works: shown when a car is opened, until the player says not to.
const GKEY = 'dbsl.guide', guideOff = () => { try { return localStorage.getItem(GKEY) === 'off'; } catch { return false; } };
function guide(auto) {
  if (auto && guideOff() || document.getElementById('mod-guide')) return;
  const d3 = !legacy(), el = Object.assign(document.createElement('div'), {id: 'mod-guide', className: 'dlg'});
  const step = (n, t, x) => `<li><i>${n}</i><div><b>${t}</b><span>${x}</span></div></li>`, k = (...x) => x.map(y => `<kbd>${y}</kbd>`).join(''), row = (keys, what) => `<div>${keys}<span>${what}</span></div>`;
  el.innerHTML = `<div class="dlg-card guide" role="dialog" aria-modal="true" aria-labelledby="guide-t"><h3 id="guide-t">How to customize your car</h3>
    <ol>${step(1, 'Pick a tab', 'Wheels, Stance, Tuning, Respray, Body or Vinyl.')}
      ${d3 ? step(2, 'Click the part on the car', 'On Wheels: a front or rear rim or tire. On Stance: a front or rear wheel.') + step(3, 'Drag the arrows', 'Or use − and + in the panel. Double-click an arrow for stock.')
      : step(2, 'Pick front, rear or all', 'Wheels and Stance can be set per pair.') + step(3, 'Move the sliders', 'Or use − and + beside them.')}
      ${step(4, 'Confirm to work order', 'Your save changes only when you apply the work order.')}</ol>
    <h5>Look around</h5><div class="guide-k">${row(k('Drag'), 'Turn the car')}${row(k('Scroll'), 'Zoom')}${row(k('Click'), 'Open a door')}${row(k('O'), 'All doors')}${row(k('U'), 'Underside')}${row(k('T'), 'Turn the wheels')}${row(k('S'), 'See-through (Stance)')}${row(k('A'), 'Air up or out (Stance)')}${row(k('←', '→'), d3 ? 'Next wheel or tire' : 'Next wheel')}${row(k('X'), d3 ? 'Front or rear' : 'Wheel group')}${row(k('1', '–', '6'), 'Switch tab')}${row(k('Esc'), 'Back')}</div>
    <div class="dlg-btns"><button class="left" data-guide="off">Don’t show again</button><button class="primary" data-guide="close">Close</button></div></div>`;
  root.append(el); el.querySelector('.primary').focus();
}
function guideClose(off) { if (off) try { localStorage.setItem(GKEY, 'off'); } catch {} document.getElementById('mod-guide')?.remove(); }
root.addEventListener('click', e => { const b = e.target.closest('[data-guide]'); if (b?.dataset.guide === 'open') { b.blur(); guide(); } else if (b) guideClose(b.dataset.guide === 'off'); else if (e.target.id === 'mod-guide') guideClose(); });
window.addEventListener('keydown', e => { if (!document.getElementById('mod-guide')) return; if (e.key === 'Escape') { e.preventDefault(); guideClose(); } if (!/^(Tab|Enter| )$/.test(e.key)) e.stopImmediatePropagation(); }, true);
window.addEventListener('keydown', e => { if (e.key === 'Escape' && M.car && M.part && !legacy() && !document.querySelector('.overlay:not([hidden]), .dlg:not([hidden]), .wo:not([hidden]), .ask')) { pick3(null); return; }
  if (e.key === 'Escape' && M.car && M.tab === 'wheels' && M.tyOpen) { M.tyOpen = null; render(); return; }
  if (e.key === 'Escape' && M.car && !document.querySelector('.overlay:not([hidden]), .wo:not([hidden])')) root.querySelector('[data-m=back]')?.click(); });

const V = {viewer: null, ctl: null, hq: null, hqSig: '', hqLsig: ''};
D.view3d = () => V.viewer;
D.modState = () => M;
const viewer = async () => { if (!V.viewer) { const mod = await import('./viewer3d.js'); V.viewer = new mod.Showroom(document.getElementById('mod3d'), {quality: 'web'}); V.viewer.handles = new Handles(V.viewer, API3); } return V.viewer; };
// Looking only: doors and the underside never touch the work order.
function tools() {
  const el = document.getElementById('mod-tools'), v = V.viewer; if (!el) return;
  el.hidden = !v?.loaded;
  if (el.hidden) return;
  el.innerHTML = `${canSee() ? `<button data-look="see" class="${seeThrough() ? 'on' : ''}"${tip('see')} aria-pressed="${seeThrough()}">See-through</button>` : ''}${v.doors.list.length ? `<button data-look="doors" class="${v.doors.anyOpen ? 'on' : ''}">${v.doors.anyOpen ? 'Close all' : 'Open all'}</button>` : ''}<button data-look="under" class="${v.under ? 'on' : ''}">Underside</button>${canPlate() ? `<button data-look="plate" class="${PE.isOpen ? 'on' : ''}">Plate</button>` : ''}${canTurn() ? `<button data-look="turn" class="${v.steer.on ? 'on' : ''}">Turn wheels</button>` : ''}<button data-guide="open" title="How to customize your car" aria-label="Help">?</button>`;
}
// The angle on the car changed some other way (a reset, a kit): wheels already turned follow it.
function turnSync() { plateSync(); const s = V.viewer?.steer; if (s) s.set(s.on, lockNow()); }
function look(what) { const v = V.viewer; if (!v?.loaded) return; if (what === 'see') { see(!seeThrough()); return tools(); } if (what === 'plate') { if (PE.isOpen) PE.close(); else if (canPlate()) { if (M.part) pick3(null, at3(), false); PE.open('r'); } return tools(); } if (what === 'turn') return turnWheels(); if (what === 'doors') v.doors.all(); else v.setUnder(!v.under); tools(); }
// Plate text: the work order's, else the car's own.
const tidy = t => String(t || '').replace(/\s+/g, ' ').trim();
const plateSaved = () => { const s = D.sent(M.car.guid); return tidy(s._plate ?? (M.car._rep || M.car._addOf ? '' : M.car._plate0 ?? M.car.plate)); };
const plateNow = () => tidy(M.draft._plate ?? plateSaved());
const PE = plateEditor({root, esc, viewer: () => V.viewer, cat: () => M.cat, slot: sl => slotInfo(sl), opts: sl => opts(sl), cur: sl => cur(sl), name: (sl, w) => nameOf(sl, w), check: plateErr,
  set: (sl, w) => setSlot(sl, w), changed: () => { render(); draw3d(); }, done: () => tools(), text: () => plateNow(), saved: () => plateSaved(), canText: () => !!(M.car.plateEdit || M.car._rep || M.car._addOf),
  setText: t => { if (!t || t === plateSaved()) delete M.draft._plate; else M.draft._plate = t; plateTag(); renderTop(); }});
function plateTag() { const el = root.querySelector('.mod-title .plate'); if (el) el.textContent = plateNow(); }
function plateSync() { const P = V.viewer?.plates; if (!P || !M.cat) return; P.on = canPlate(); P.setText(PE.typing || plateNow()); P.place(); }
root.addEventListener('dbsl-plate', e => { if (canPlate()) { PE.open(e.detail); tools(); } });
window.addEventListener('keydown', e => { if (e.key === 'Escape' && PE.isOpen && !document.querySelector('.dlg:not([hidden]), .wo:not([hidden])')) { e.stopImmediatePropagation(); PE.close(); tools(); } }, true);
// A value in the panel points at its handle, and lights its parts, like the handle itself.
root.addEventListener('pointerover', e => { const h = V.viewer?.handles; if (e.pointerType === 'touch' || !h || h.drag || !M.part) return; const k = e.target.closest?.('.h3-val')?.dataset.h3k || null; if (e.target.tagName !== 'CANVAS' && k !== h.hot) h.setHot(k); });
root.addEventListener('dbsl-doors', tools);
root.addEventListener('click', e => { const b = e.target.closest('[data-look]'); if (b) { look(b.dataset.look); b.blur(); } });
const paintOf = staged => {
  const at = sl => { const p = sl in staged ? staged[sl] : base(sl); return p && M.cat ? M.cat.names[p] || '' : ''; }, o = {};
  [['P', 1], ['S', 2], ['T', 3]].forEach(([k, i]) => { const h = M.prev?.[i] ? '#' + M.prev[i] : SWATCH[at('paint_ch' + i)], f = FIN_LOOK(at('paint_fin' + i));
    if (h) o[k] = h; if (f) o['f' + k] = f; });
  const rp = M.cat?.rimPaint || {}, pick = sl => { const p = sl in staged ? staged[sl] : base(sl); return p == null ? null : rp[p] || null; };
  if (slotInfo('rim1_colour')) {
    o.rims = {};
    for (const i of ZONES) { const c = pick(`rim${i}_colour`), f = pick(`rim${i}_finish`);
      o.rims[i] = {hex: c?.hex ? '#' + c.hex : null, fin: f ? f.fin || WHEEL_FIN[f.name] || null : null}; }
  } else {
    const wc = WHEEL_COL[at('wheel_colour')], wf = at('wheel_finish');
    if (wc || wf) o.wheel = {hex: wc || (wf === 'Anodized' ? '#9a7b45' : null), fin: WHEEL_FIN[wf] || null};
  }
  const col = {a: pick('panel_colour_a')?.hex, b: pick('panel_colour_b')?.hex};
  o.panels = PANEL_PARTS.map(pick).filter(x => x?.panel && col[x.col]).map(x => ({bones: x.panel, hex: '#' + col[x.col]}));
  return o;
};
let hqTimer = 0;
window.addEventListener('dbsl-exphash', () => render());
window.addEventListener('dbsl-devmode', () => { const b = root.querySelector('[data-m=calib]'); if (b) { b.hidden = !devMode(); b.classList.toggle('on', calOpen()); } calibMount(); });
function calibMount() {
  const host = root.querySelector('.mod-view');
  if (!host || !M.car) return;
  const cars = (D.S.garage?.vehicles || []).filter(v => v.guid).map(v => ({guid: v.guid, name: v._name?.custom || v._name?.def || v.label, plate: (v.plate || '').replace(/\s+/g, ' ')}));
  calMount(host, {esc, cars, guid: M.car.guid, viewer: () => V.viewer,
    redraw: () => draw3d(),
    open: guid => { if (guid === M.car?.guid) return; if (dirty() && !confirm('Leave this car without confirming? Picks since the last confirm are dropped.')) { calibMount(); return; } close(); open(guid); }});
}
function stanceChanged() { clearTimeout(hqTimer); hqTimer = setTimeout(draw3d, 120); }
// The fitment words the car ends up with, one per slot, as the game reads them.
function fitWordsNow(car, d) {
  const out = [], T = HQ.HQ.fitWords || {}, slots = [...FIT_SLOTS.filter(s => !s.startsWith('ride_')), 'wheel_rim_size', 'wheel_rim_size_front', 'size_rear_test'];
  const fac = car.mods?.words?.length ? [] : Object.values(d.opts.factory || {}).map(x => (Number(x) >>> 0).toString(16).padStart(8, '0')).filter(w => T[w]);
  for (const sl of slots) {
    const w = cur(sl);
    if (w && sl === 'size_rear_test') { const v = Math.round((0.63 + 0.01 * sizeNum(sl, w)) * 100) / 100, r = Object.keys(T).find(k => T[k][0] === 'rear' && T[k][1] === 'rimRatio' && T[k][2] === v); if (r) out.push(r); }
    else if (w) out.push(w);
  }
  return out.concat(fac);
}
async function drawHQ(car, staged, note) {
  if (!await HQ.index()) return false;
  const asset = HQ.assetOf(car.model);
  if (!asset) return false;
  const d = await HQ.data(asset);
  if (M.car !== car) return true;
  HQ.platesIn(d, M.cat?.plates, M.cat?.frameSmall);
  const saved = Object.fromEntries(Object.entries(car.mods?.slots || {}).map(([sl, x]) => [sl, x?.part]));
  const picks = Object.fromEntries(Object.entries(staged).filter(([k]) => !/^(ride_height|wheel_camber|wheel_spacing|wheel_rim_offset|wheel_width|wheel_size|rims_rear|tyres_rear$|size_rear_test)/.test(k)));
  M.fac = factoryStance(d);
  const ws = HQ.words(d, car.mods?.words, picks, saved).filter(w => !STANCE_GROUP.has(d.catGroup.get(d.optCat.get(w)) || ''));
  const rr = 'rims_rear' in staged ? staged.rims_rear : base('rims_rear');
  let rimRear = null, rimRearFlip = false;
  if (rr) { const w = parseInt(rr, 16) >>> 0, nm = String(M.cat?.names[rr] || '').replace(/^Rear: /, '').replace(/ \([0-9a-f]{8}\)$/, '');
    const fw = (M.cat?.slots.rims?.options || []).find(o => M.cat.names[o] === nm);
    rimRear = HQ.HQ.files.has(`rim_${w}.glb`) ? w : fw ? parseInt(fw, 16) >>> 0 : null;
    rimRearFlip = !HQ.HQ.files.has(`rim_${w}.glb`) && !!fw && /^Truck \d\d$/.test(nm); }
  const st = stanceNow();
  const num = x => x ? parseInt(x, 16) >>> 0 : null, now = sl => num(sl in staged ? staged[sl] : base(sl)), was = num(base('tyres_rear'));
  if ('tyres_rear' in staged && was != null && ws.includes(was)) ws.splice(ws.indexOf(was), 1);
  // the rear tread words are in no car's own list in the model pack: name the pictures here
  const surf = {};
  for (const [sl, k] of [['tyres_tread', 'tread'], ['tyres_wall', 'sidewall'], ['tyres_tread_rear', 'rear_tread'], ['tyres_wall_rear', 'rear_sidewall']]) {
    const f = M.cat?.treadFiles[sl in staged ? staged[sl] : base(sl)]; if (f) surf[k] = f; }
  const sp = HQ.spec(asset, d, ws, {surf, fitWords: fitWordsNow(car, d), paint: paintOf(staged), rimRear, rimRearFlip, tyre: now('tyres'), tyreRear: now('tyres_rear'), stance: {f: {...st.f}, r: {...st.r}}});
  const vw = await viewer();
  V.hq = asset; V.lastSpec = sp; D.hqSpec = () => V.lastSpec; D.hqViewer = () => vw;
  if (vw.loaded && V.hqSig === sp.sig + car.guid) {
    if (V.hqFsig !== sp.fsig && vw.mmRefit(sp.look)) V.hqFsig = sp.fsig;
    if (V.hqLsig !== sp.lsig) { V.hqLsig = sp.lsig; vw.mmRelook(sp.look); }
    if (V.hqFsig === sp.fsig) { turnSync(); return true; }
  }
  V.ctl?.abort();
  const c = V.ctl = new AbortController(), first = !vw.loaded;
  if (first) note.textContent = 'Loading…';
  V.loading = true;
  try { await vw.loadHQ(sp, {signal: c.signal, keepView: !first, onProgress: (g, t) => { if (first && !c.signal.aborted && t) note.textContent = `Loading ${Math.round(100 * g / t)}%`; }}); } finally { V.loading = false; }
  if (c.signal.aborted) return true;
  vw.loaded = true; see(); tools(); turnSync(); V.hqSig = sp.sig + car.guid; V.hqLsig = sp.lsig; V.hqFsig = sp.fsig;
  note.textContent = [sp.missing.length ? `${sp.missing.length} part${sp.missing.length > 1 ? 's' : ''} not in the model pack` : '', sp.look.paintUnknown ? 'Paint colour is a guess' : ''].filter(Boolean).join(' · ');
  return true;
}
let drawAsk = 0;
function draw3d() { if (!drawAsk) drawAsk = requestAnimationFrame(() => { drawAsk = 0; draw3dNow(); }); }
async function draw3dNow(retry = true) {
  const car = M.car, note = document.getElementById('mod-note');
  if (!car || !note) return;
  const staged = {...D.sent(car.guid), ...M.draft};
  delete staged._stance;
  try {
    if (await drawHQ(car, staged, note)) return;
    V.hq = null;
    if (HQ.HQ.state === 'none' && retry) { HQ.HQ.p = null; setTimeout(() => M.car === car && draw3dNow(false), 400); return; }
    note.textContent = HQ.HQ.state === 'none' ? '3D unavailable: no model pack found' : 'No 3D model of this car yet';
  } catch (e) {
    if (e?.name === 'AbortError' || M.car !== car) return;
    console.warn('3D model', e);
    if (retry) { setTimeout(() => M.car === car && draw3dNow(false), 400); return; }
    note.textContent = '3D unavailable: ' + (e?.message || e);
  }
}
// In the workshop, engine parts are looked at with the hood open.
root.addEventListener('click', e => {
  const s = V.viewer?.shop, b = s?.on && e.target.closest?.('[data-set], [data-tab], [data-detail]'); if (!b) return;
  if (/^(engine|induction|boost)$/.test(b.dataset.set || '') || b.dataset.detail === 'Engine') s.focus('engine'); else if (b.dataset.tab || b.dataset.detail) s.focus(null);
});
window.addEventListener('resize', () => V.viewer?.resize?.());
