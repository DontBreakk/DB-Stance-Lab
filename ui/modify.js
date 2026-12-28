import {DEFAULT as STANCE0} from './stancefx.js';
import * as HQ from './hq.js';
import {CAL, calMount, calOpen, calToggle, devMode, expHash} from './calib.js';
import * as THUMBS from './rimthumbs.js';
import * as RIDE from './ride.js';
import {tip} from './tips.js';
THUMBS.setGate(() => !V.loading);
THUMBS.setRenderer(() => V.viewer?.renderer || null);
HQ.index().then(ok => { if (!ok) return window.dispatchEvent(new CustomEvent('dbsl-thumbs', {detail: {done: 0, total: -1}}));
  const words = [...HQ.HQ.files].map(f => /^rim_(\d+)\.glb$/.exec(f)?.[1]).filter(Boolean);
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

const slotInfo = sl => M.cat.slots[sl];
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
  if (suspNow() === 'static') return RIDE.heights(rideOpts(), 'static').map(v => ({w: null, v}));
  const ax = axOf(sl), x = rideNow(cur);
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
    const [pf, pr] = lifts || liftPair(), L = RIDE.nearLifts(o, hf, hr, pf, pr, !lifts && liftLinked());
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
const axleVal = (k, ax, get) => { if (k === 'ride') return rideNow(get)[ax]; const [all, f, r] = FIT[k].slots, own = get(ax === 'f' ? f : r); return Math.round((fitVal(k, own) + fitVal(k, get(all))) * 100) / 100; };   // the game adds the two up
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
function stanceHtml() {
  const t = suspNow(), tier = (k, b, sub) => `<button class="${t === k ? 'on' : ''}" data-st-type="${k}"><b>${b}</b><span>${sub}</span></button>`;
  return `<p class="saved-note"><span class="saved-tag">Written to the save</span> These are the game’s own tuning options. Everything here is possible in game; some combinations are blocked on purpose.</p>
    ${hasFit('ride') ? `<section class="axle"><h4><span${tip('susp')}>Suspension</span></h4><div class="susp">
      ${tier('static', 'Static', range('static'))}${tier('air', 'Air Lift', range('air'))}${tier('cups', 'Air cups', range('cups'))}</div>
</section>` : ''}
    ${fitHtml('ride')}${liftHtml()}${fitHtml('camber')}${fitHtml('track')}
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
  if (p == null) return REAR.includes(sl) ? 'Match front' : /^ride_height/.test(sl) ? 'Stock height' : /^wheel_camber/.test(sl) ? 'Stock camber' : /^wheel_spacing/.test(sl) ? 'Stock track' : /^(paint|respray|panel_colour)/.test(sl) ? 'Factory' : /^panel_/.test(sl) ? 'Body colour' : 'Stock';
  let n = M.cat.names[p];
  if (!n) { const i = M.cat.slots[sl]?.options.indexOf(p); return sl.startsWith('tyres') ? `Tire ${i + 1}` : 'Option ' + (i + 1); }
  return n.replace(/^(Sizing|Rear): /, '').replace(/ \(second size word\)$/, '').replace(/^Rear tyre from (.*) \([0-9a-f]{8}\)$/, '$1');
};
const GROUP_NAMES = {highend: 'High end', hotrod: 'Hot rod', offroad: 'Off-road', lowrider: 'Lowrider', donk: 'Donk', race: 'Race', street: 'Street', muscle: 'Muscle', suv: 'SUV', steel: 'Steel'};
const groupName = g => { if (/^motorbike_/.test(g || '')) return 'Bike ' + g.slice(10).replace(/_/g, ' ');
  const m = /^(?:uni_)?(?:(\d\d)_)?([a-z]+)$/.exec(g || ''); if (!m) return g; const w = GROUP_NAMES[m[2]] || m[2][0].toUpperCase() + m[2].slice(1); return m[1] ? `${m[1]}s ${w}` : w; };
const opts = sl => { const x = slotInfo(sl); if (!x) return []; return [...(x.nullable ? [null] : []), ...x.options]; };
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
export const tabOf = sl => /^(ride_height|wheel_camber|wheel_spacing)/.test(sl) ? 'Stance' : /^(rims|rim\d_|tyres|wheel_|size_rear|camber)/.test(sl) ? 'Wheels' : /^(paint|respray|panel_)/.test(sl) ? 'Respray' : VINYL.some(([, s]) => s.includes(sl)) ? 'Vinyl' : 'Body';
export async function catalogue(model) {
  if (CATS[model]) return CATS[model];
  const r = await api('/api/garage/mods?model=' + model);
  const slots = Object.fromEntries((r.models?.[model] || []).map(x => [x.slot, x]));
  const byName = {};
  for (const [h, g] of Object.entries(r.groups || {})) if (r.names?.[h]) byName[r.names[h]] = g;
  return (CATS[model] = {slots, names: r.names || {}, groups: r.groups || {}, byName, oem: r.oem || {}, treads: r.treads || null, treadFiles: r.treadFiles || {}, rimPaint: r.rimPaint || {}, palette: r.palette || []});
}

export async function open(guid) {
  const car = (D.S.garage?.vehicles || []).find(v => v.guid === guid);
  if (!car) return;
  M.car = car; M.draft = D.staged(car.guid); delete M.draft._stance; M.susp = null; M.liftPref = null; M.fac = null; M.pick = null; M.lib = false; M.newMats = []; M.paintOpen = null; M.cfg = null; M.prev = {}; M.airUp = false; M.split = {}; M.kbd = null; M.axle = null; M.wfilter = null; M.tyOpen = null; M.tyFam = null; M.tyMix = false; M.unlinked = REAR.some(sl => cur(sl) != null); M.group = {}; M.open = null;
  document.body.classList.add('modifying');
  root.hidden = false;
  root.innerHTML = `<header class="mod-top">
      <button class="mod-back" data-m="back">${ICON.back}Garage</button>
      <div class="mod-title"><b>${esc(car._name.custom || car._name.def)}</b><span>${car.plate ? `<span class="plate">${esc(car.plate)}</span>` : ''}${esc(car._where || '')}</span></div>
      <span class="grow"></span><span class="mod-count" id="mod-count"></span>
      <button class="mod-reset mod-cal${calOpen() ? ' on' : ''}" data-m="calib" title="Tune how the 3D view draws every car (nothing is written)"${devMode() ? '' : ' hidden'}>Calibrate</button>
      <button class="mod-reset" data-m="reset"${tip('resetCar')}>Reset car</button></header>
    <div class="mod-main"><div class="mod-view"><div class="mod-3d" id="mod3d"></div><div class="mod-note" id="mod-note"></div><aside class="mod-keys" id="mod-keys" aria-label="Keys"></aside></div>
      <aside class="mod-panel"><nav class="mod-tabs" id="mod-tabs"></nav><div class="mod-body" id="mod-body"><p class="empty">Loading the parts…</p></div>
        <footer class="mod-foot"><button class="confirm" data-m="confirm" id="mod-confirm"${tip('confirm')} disabled>Confirm to work order</button></footer></aside></div>`;
  calibMount();
  if (!car.modEdit || !car.mods) {
    document.getElementById('mod-body').innerHTML = `<p class="empty">This car’s parts can’t be read, so it can’t be modified.</p>`;
    renderTabs(); draw3d(); return;
  }
  try { await D.stockReady?.(car); M.cat = await catalogue(car.model); } catch (e) { document.getElementById('mod-body').innerHTML = `<p class="empty">${esc(e.message)}</p>`; return; }
  if (M.car !== car) return;
  render(); draw3d();
}
function close() {
  askDone(); root.hidden = true; root.innerHTML = ''; document.body.classList.remove('modifying');
  V.ctl?.abort(); V.hq = null; V.hqSig = V.hqLsig = ''; if (V.viewer) { V.viewer.dispose?.(); V.viewer = null; }
  M.car = null; D.renderTree();
}
function renderTabs() {
  const tabs = [['wheels', 'Wheels'], ['stance', 'Stance'], ['respray', 'Respray'], ['body', 'Body'], ['vinyl', 'Vinyl']];
  document.getElementById('mod-tabs').innerHTML = tabs.map(([k, l, soon]) =>
    `<button data-tab="${k}" class="${M.tab === k ? 'on' : ''}"${soon ? ' disabled title="Next build"' : ''}>${l}</button>`).join('');
}
function renderTop() {
  if (!M.car || !M.cat) return false;
  renderTabs(); legend(); renderStrip();
  const n = Object.keys(M.draft).length, d = dirty();
  document.getElementById('mod-count').textContent = d ? 'Not confirmed yet' : n ? `${n} change${n > 1 ? 's' : ''} on the work order` : '';
  const b = document.getElementById('mod-confirm'); b.disabled = !d;
  b.textContent = d && !n ? 'Confirm: take this car off the work order' : 'Confirm to work order';
  return true;
}
function render() {
  if (!renderTop()) return;
  const body = document.getElementById('mod-body'), y = body.scrollTop;
  body.innerHTML = M.cfg ? `<section class="axle">${cfgHtml()}</section>` : {wheels: wheelsHtml, stance: stanceHtml, respray: resprayHtml, body: bodyHtml, vinyl: vinylHtml}[M.tab]();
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
  if (!fams.includes(M.tyFam)) M.tyFam = null;
  const fam = (t, l) => `<button class="rail-b${M.tyFam === t ? ' on' : ''}" data-tyfam="${t || ''}">${l}</button>`;
  const mix = TREAD[sl].every(x => slotInfo(x) && opts(x).length > 1);
  return `<section class="axle tyres" data-tyres="${sl}"><svg width="0" height="0" aria-hidden="true"><filter id="relief" x="0" y="0" width="1" height="1" color-interpolation-filters="sRGB"><feColorMatrix values="1 1 0 0 -.78 1 1 0 0 -.78 1 1 0 0 -.76 0 0 0 1 0"/></filter></svg>
    <h4><span id="ty-title"${tip('tyres')}>${tyreTitle()}</span></h4>
    <div class="rail">${fam(null, 'All')}${fams.map(t => fam(t, t)).join('')}</div>
    ${fields.map(([x, label, key]) => { const open = M.tyOpen === x;
      return `<div class="ty-field${x in M.draft ? ' changed' : ''}" data-tyf="${x}"><span class="ty-l"><span${tip(key)}>${label}</span></span>
        <div class="ty-pick"><button class="ty-step" data-tystep="-1" data-sl="${x}" aria-label="Previous ${label.toLowerCase()}">‹</button><button class="ty-dd" data-tyopen="${x}" aria-expanded="${open}">${tyreHead(x)}</button><button class="ty-step" data-tystep="1" data-sl="${x}" aria-label="Next ${label.toLowerCase()}">›</button></div>
        ${open ? `<div class="ty-grid">${tyreList(x).map(p => `<button class="${p === cur(x) ? 'on' : ''}" data-typick="${p ?? ''}" data-sl="${x}">${surfPic(x, p)}<span>${esc(nameOf(x, p))}</span></button>`).join('')}</div>` : ''}</div>`; }).join('')}
    ${mix ? `<button class="ty-mix${M.tyMix ? ' on' : ''}" data-tymix aria-expanded="${!!M.tyMix}">${M.tyMix ? 'Back to whole tires' : 'Select different sidewall'}<em>Experimental</em></button>` : ''}
    <div id="ty-own">${tyreOwn(sl)}</div></section>`;
}
// A pick changes the fields where they stand: the open list keeps its place and is not drawn again.
function tyrePick(x, p) {
  if (p === base(x)) delete M.draft[x]; else M.draft[x] = p;
  if (TREAD[x] && M.cat.treads) treadPick(x);
  renderTop(); tyrePatch(); draw3d();
}
function tyrePatch() {
  const box = root.querySelector('[data-tyres]'); if (!box) return;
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
const axleNow = () => M.axle || (cur('rims_rear') ? 'front' : 'all');
const pickedWheel = () => rimIndex().canon(axleNow() === 'rear' ? (cur('rims_rear') ? rearMaps().toFront.get(cur('rims_rear')) ?? null : cur('rims')) : cur('rims'));
const frontSize = () => cur('wheel_rim_size_front') ? 'wheel_rim_size_front' : 'wheel_rim_size';   // a car's own front word goes over the whole-car one
const sizeSlot = () => axleNow() === 'rear' ? 'size_rear_test' : frontSize();
const tyreSlot = () => axleNow() === 'rear' ? 'tyres_rear' : 'tyres';
const wFilter = () => M.wfilter ?? ALL;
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
function wheelsHtml() {
  const all = opts('rims');
  if (!all.length) return '<p class="empty">This car takes no wheels from the shop</p>';
  const {list} = rimIndex(), count = g => list.filter(p => g === ALL || (g === OEM ? isOem(p) : styleOf(p) === g)).length;
  const chip = (g, label) => { const n = count(g); return n ? `<button class="rail-b${wFilter() === g && !M.q.wheels ? ' on' : ''}" data-wf="${esc(g)}">${label}<span class="n">${n}</span></button>` : ''; };
  const ts = tyreSlot();
  return `<section class="axle"><h4><span${tip('wheels')}>Wheels</span></h4>
      <input class="find" type="search" placeholder="Search wheels" data-find="wheels" value="${esc(M.q.wheels || '')}">
      <div class="rail">${chip(ALL, 'All')}${chip(OEM, 'OEM')}${STYLES.map(g => chip(g, g)).join('')}</div></section>
    ${slotInfo(ts) ? `${tyreHtml(ts)}` : ''}
    ${rimPaintHtml()}`;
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
      <p class="dim">Same on all four wheels: the game keeps one wheel paint per car.</p></div></section>`;
}
function setZones(kind, n) {
  for (const i of zoneSlots(zoneNow())) setSlot(`rim${i}_${kind}`, zoneOpt(`rim${i}_${kind}`, n || null));
  render(); draw3d();
}
function stripHead() {
  return `<b class="wname">${esc(nameOf('rims', pickedWheel())).toUpperCase()}</b>
      <span class="grow"></span><span class="wcount">${axleNow().toUpperCase()} · ${wheelList().length} wheels</span>`;
}
function stripHtml() {
  const list = wheelList(), picked = pickedWheel(), {oemNames} = rimIndex(), oem = M.cat.oem || {};
  const oemCar = Object.fromEntries(Object.entries(oem).map(([w, c]) => [rimName(w), c]));
  const isOem = p => p != null && oemNames.has(rimName(p));
  const card = p => `<button class="wcard${p === picked ? ' on' : ''}" data-wheel="${p ?? ''}" title="${esc(nameOf('rims', p))}${isOem(p) ? ' · stock on the ' + esc(oemCar[rimName(p)]) : ''}">
      ${p == null ? '<span class="wstock">STOCK</span>' : `<img data-rim="${parseInt(p, 16) >>> 0}" alt="">`}${isOem(p) ? '<i class="oem">OEM</i>' : ''}<span>${esc(nameOf('rims', p))}</span></button>`;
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
  const sl = sizeSlot(), one = x => cur(x) == null ? null : String(sizeNum(x, cur(x)));
  if (axleNow() === 'all' && one('size_rear_test')) return `${one(frontSize()) || 'STOCK'} / ${one('size_rear_test')}`;
  return one(sl) || (sl === 'size_rear_test' ? 'MATCH FRONT' : 'STOCK');
}
function renderStrip() {
  let el = document.getElementById('wstrip'), gb = document.getElementById('wgroup');
  const view = root.querySelector('.mod-view');
  if (M.tab !== 'wheels' || !M.cat || !opts('rims').length) { el?.remove(); gb?.remove(); return; }
  if (!gb) { gb = document.createElement('div'); gb.id = 'wgroup'; gb.className = 'wgroup'; view.append(gb); }
  gb.innerHTML = groupBoxHtml();
  if (!el) { el = document.createElement('div'); el.id = 'wstrip'; el.className = 'wstrip'; view.append(el); }
  const list = wheelList(), sig = `${wFilter()}|${M.q.wheels || ''}|${axleNow()}|${list.length}`;
  if (el.dataset.sig !== sig) { el.dataset.sig = sig; el.innerHTML = stripHtml(); THUMBS.observe(el.querySelector('#wrow')); }
  else {
    const picked = pickedWheel();
    el.querySelectorAll('.wcard').forEach(c => c.classList.toggle('on', (c.dataset.wheel || null) === picked));
    el.querySelector('.wstrip-h').innerHTML = stripHead();
  }
  gb.style.bottom = el.offsetHeight + 8 + 'px';
  const on = el.querySelector('.wcard.on'), row = el.querySelector('#wrow');
  if (on && row) { const l = on.offsetLeft, r = l + on.offsetWidth; if (l < row.scrollLeft) row.scrollLeft = l - 8; else if (r > row.scrollLeft + row.clientWidth) row.scrollLeft = r - row.clientWidth + 8; }
}

const BODY = [
  ['Front', ['bumper_f', 'splitter', 'grill', 'x_b32aea33', 'bullbars', 'skidplate', 'towing_front']],
  ['Sides', ['skirt_splitter', 'sidesteps', 'body_kit', 'wing_l', 'wing_r', 'mirrors']],
  ['Rear', ['bumper_r', 'diffuser', 'spoiler', 'exhaust', 'towing']],
  ['Hood and roof', ['bonnet', 'bonnet_catches', 'intakes', 'roof', 'roof_spoiler', 'roof_scoops', 'roof_attachments', 'aerials', 'aerial_mounts']],
  ['Truck bed', ['truckbed_accessories', 'spare_wheels', 'snorkel']],
  ['Lighting', ['light_tint_front', 'light_tint_rear', 'indicator_tint_front', 'indicator_tint_rear', 'exhaust_vfx']],
  ['Emissives', ['lights_front', 'lights_roof', 'lights_truckbed', 'x_a90bda68', 'lights_rims', 'lights_underglow', 'lights_interior']],
  ['Interior', ['seat_lf', 'seat_rf', 'steering', 'interior_rollcage']],
  ['Brakes', ['brakediscs', 'brakediscs_rear', 'calipers', 'calipers_rear']],
  ['Plate', ['plate_front_rear', 'plate_base', 'plate_position']],
  ['Performance', ['engine', 'transmission', 'boost']]];
const VINYL = [
  ['Livery', ['livery', 'x_1c85a733']],
  ['Windows', ['x_ae6293fd', 'x_574ac2cd', 'x_6ae72f96']]];
const SHOWN = new Set([...BODY, ...VINYL].flatMap(([, s]) => s));
const label = sl => slotInfo(sl).label.replace(/ \(shop\)$/, '');
function picker(sl) {
  const all = opts(sl);
  if (all.length <= 12) return pills(sl, all);
  const q = (M.q[sl] || '').toLowerCase();
  const shown = all.filter(p => !q || nameOf(sl, p).toLowerCase().includes(q))
    .sort((a, b) => (b == null) - (a == null) || nameOf(sl, a).localeCompare(nameOf(sl, b), undefined, {numeric: true}));
  return `<input class="find" type="search" placeholder="Search ${esc(label(sl).toLowerCase())}" data-find="${sl}" value="${esc(M.q[sl] || '')}">
    <div class="rims">${shown.map(p => `<button class="rim${p === cur(sl) ? ' on' : ''}${p === base(sl) ? ' was' : ''}" data-set="${sl}" data-v="${p ?? ''}">${esc(nameOf(sl, p))}</button>`).join('') || '<p class="dim">Nothing matches</p>'}</div>`;
}
const partRow = sl => {
  const open = M.open === sl, ch = sl in M.draft;
  return `<div class="part${open ? ' open' : ''}${ch ? ' changed' : ''}">
    <button class="part-h" data-part="${sl}"><span>${esc(label(sl))}${slotInfo(sl).untested ? ' <em class="dim" title="Not in this car\'s own mod list. Written as a word only; not tested in game.">untested</em>' : ''}</span><b>${esc(nameOf(sl, cur(sl)))}</b><i class="chev"></i></button>
    ${open ? `<div class="part-b">${picker(sl)}</div>` : ''}</div>`;
};
const isExp = sl => !!slotInfo(sl)?.experimental;  // experimental lights (garagelights): other cars' light parts
const sectionsHtml = (list, empty) => list.map(([title, slots]) => {
  const here = slots.filter(sl => slotInfo(sl) && !isExp(sl) && opts(sl).length);
  return here.length ? `<section class="axle"><h4>${title}</h4>${here.map(partRow).join('')}</section>` : '';
}).join('') || `<p class="empty">${empty}</p>`;
const bodyHtml = () => sectionsHtml(BODY, 'No body parts on this car') + (() => {
  const more = Object.keys(M.cat.slots).filter(sl => !SHOWN.has(sl) && !/^(rims|rim\d_|panel_|tyres|wheel_|size_rear|paint|respray|vb_|ride_height|rs_)/.test(sl)
    && !/^Hidden slot/.test(slotInfo(sl).label) && !isExp(sl) && opts(sl).length);
  return more.length ? `<section class="axle"><h4><span${tip('more')}>More</span></h4>${more.map(partRow).join('')}</section>` : '';
})() + (() => {
  const exp = expHash() ? Object.keys(M.cat.slots).filter(sl => isExp(sl) && opts(sl).length) : [];
  return exp.length ? `<section class="axle"><h4>Experimental lights</h4><p class="dim">Light parts from other cars' tuning lists, written to the save. Not tested in game and not shown in 3D.</p>${exp.map(partRow).join('')}</section>` : '';
})();
const vinylHtml = () => sectionsHtml(VINYL, 'No liveries or stickers on this car');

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
    ${M.lib ? libraryHtml() : ''}</section>` : '<section class="axle"><h4>Colours and materials</h4><p class="dim">No paintable parts on this car</p></section>';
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
    render(); document.getElementById('mod-body').scrollTop = 0; return; }
  if (M.tab !== 'respray') return;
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
    const keep = Object.fromEntries(Object.entries(M.draft).filter(([k]) => k.startsWith('_') && k !== '_stance'));
    if (Object.keys(keep).length !== Object.keys(M.draft).length) { M.draft = keep; M.unlinked = false; render(); draw3d(); } return; }
  if (t.dataset.m === 'link') {
    if (M.unlinked) { M.unlinked = false; for (const sl of REAR) { if (base(sl) == null) delete M.draft[sl]; else M.draft[sl] = null; } }
    else M.unlinked = true;
    render(); draw3d(); return;
  }
  if (t.dataset.tab) { M.tab = t.dataset.tab; M.open = null; M.cfg = null; render(); document.getElementById('mod-body').scrollTop = 0; return; }
  if (t.dataset.part) { M.open = M.open === t.dataset.part ? null : t.dataset.part; render(); return; }
  if (t.dataset.group) { M.group[t.dataset.sl] = t.dataset.group; M.q[t.dataset.sl] = ''; if (/^rims/.test(t.dataset.sl)) M.kbd = t.dataset.sl; render(); return; }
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
  if (t.dataset.liftStep) { liftStep(t.dataset.ax, +t.dataset.liftStep); return; }
  if ('liftLink' in t.dataset) { if (liftLinked()) M.split.lift = true; else { const L = liftList('both'), [lf] = liftPair(); M.split.lift = false; if (L.length) setLift('both', L.includes(lf) ? lf : L[0]); } render(); return; }
  if ('stLink' in t.dataset) { const s = stanceNow(); s.link = !s.link; if (!s.link) s.r = {...s.f}; setStance(s); }
  if ('stReset' in t.dataset) { for (const sl of FIT_SLOTS) delete M.draft[sl]; M.split = {}; M.susp = null; M.liftPref = null; setStance(structuredClone(STANCE0)); }
  if (t.dataset.step) { fitStep(t.dataset.fit, t.dataset.ax, +t.dataset.step); return; }
  if (t.dataset.axle) { M.axle = t.dataset.axle; render(); return; }
  if (t.dataset.zone) { M.zone = t.dataset.zone === 'all' ? 'all' : +t.dataset.zone; render(); return; }
  if ('rimc' in t.dataset) { setZones('colour', t.dataset.rimc); return; }
  if ('rimf' in t.dataset) { setZones('finish', t.dataset.rimf); return; }
  if (t.dataset.wf) { M.wfilter = t.dataset.wf; M.q.wheels = ''; render(); return; }
  if ('wheel' in t.dataset) { pickWheel(t.dataset.wheel || null); return; }
  if (t.dataset.rsize) { stepSize(+t.dataset.rsize); return; }
  if (t.dataset.roff) { fitStep('offset', {all: 'both', front: 'f', rear: 'r'}[axleNow()], +t.dataset.roff); return; }
  if (t.dataset.tyopen) { M.tyOpen = M.tyOpen === t.dataset.tyopen ? null : t.dataset.tyopen; render(); tyreShow(); return; }
  if ('tyfam' in t.dataset) { M.tyFam = t.dataset.tyfam || null; render(); tyreShow(); return; }
  if ('tymix' in t.dataset) { M.tyMix = !M.tyMix; M.tyOpen = null; render(); return; }
  if (t.dataset.tystep) { tyreStep(t.dataset.sl, +t.dataset.tystep); return; }
  if ('typick' in t.dataset) { tyrePick(t.dataset.sl, t.dataset.typick || null); return; }
  if (t.dataset.gstep) { fitStep(t.dataset.fit, {all: 'both', front: 'f', rear: 'r'}[axleNow()], +t.dataset.gstep); return; }
  if (t.dataset.fitLink) { toggleSplit(t.dataset.fitLink);
    setStance(stanceNow());
  }
});
root.addEventListener('change', e => { const s = e.target.closest('[data-sel]'); if (s) stage(s.dataset.sel, s.value || null); });
root.addEventListener('input', e => {
  const lf = e.target.closest('[data-lift]');
  if (lf) { const ax = lf.dataset.ax, L = liftList(ax)[+lf.value]; M.kbd = 'lift:' + ax; if (L != null) setLift(ax, L); root.querySelector(`[data-lift][data-ax="${ax}"]`)?.focus(); return; }
  const fd = e.target.closest('[data-fit]');
  if (fd) { M.kbd = `fit:${fd.dataset.fit}:${fd.dataset.ax}`; root.querySelectorAll('.slide.kbd').forEach(x => x.classList.remove('kbd')); fd.closest('.slide')?.classList.add('kbd'); legend();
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
const TABS = ['wheels', 'stance', 'respray', 'body', 'vinyl'];
window.addEventListener('keydown', e => {
  if (!M.car || !M.cat || e.ctrlKey || e.metaKey || e.altKey) return;
  if (e.target.closest?.('input:not([type=range]), textarea, select') || document.querySelector('.ask, .dlg:not([hidden]), .wo:not([hidden])')) return;
  if (/^[aA]$/.test(e.key) && M.tab === 'stance' && airy() && !e.target.closest?.('input:not([type=range])')) { airToggle(); return; }
  if (/^[1-5]$/.test(e.key) && !e.target.closest?.('input')) { M.tab = TABS[+e.key - 1]; M.open = null; render(); legend(); return; }
  if (M.tab === 'wheels' && /^(x|X)$/.test(e.key) && !e.target.closest?.('input')) { M.axle = AXLES[(AXLES.indexOf(axleNow()) + 1) % 3]; render(); return; }
  if (M.tab === 'wheels' && /^Arrow/.test(e.key) && !e.target.closest?.('input')) {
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
function legend() {
  const el = document.getElementById('mod-keys'); if (!el) return;
  const wheel = M.tab === 'wheels', fit = M.tab === 'stance' && /^(fit|lift):/.test(M.kbd || '');
  const row = (keys, what, on) => `<div class="kl-row${on ? ' on' : ''}"><span class="kl-keys">${keys.map(k => `<kbd>${k}</kbd>`).join('')}</span><span>${what}</span></div>`;
  const tab = {
    wheels: `<h5>Wheels</h5>${row(['←', '→'], 'Browse wheels', wheel)}${row(['↑', '↓'], 'Rim size', wheel)}${row(['X'], 'Wheel group', wheel)}`,
    stance: `<h5>Stance</h5>${fit ? '' : '<p>Click a slider first</p>'}${row(['←', '→'], 'One step', fit)}${row(['↑', '↓'], 'One step', fit)}${row(['−', '+'], 'Buttons beside each slider', true)}${airy() ? row(['A'], 'Air up / air out', true) : ''}`}[M.tab] || '';
  el.innerHTML = `${tab}<h5>Anywhere</h5>${row(['1', '–', '5'], 'Switch tab', true)}${row(['Esc'], 'Back to the garage', true)}${row(['Drag'], 'Turn the car', true)}${row(['Scroll'], 'Zoom', true)}`;
}
window.addEventListener('keydown', e => { if (e.key === 'Escape' && M.car && M.tab === 'wheels' && M.tyOpen) { M.tyOpen = null; render(); return; }
  if (e.key === 'Escape' && M.car && !document.querySelector('.overlay:not([hidden]), .wo:not([hidden])')) root.querySelector('[data-m=back]')?.click(); });

const V = {viewer: null, ctl: null, hq: null, hqSig: '', hqLsig: ''};
D.view3d = () => V.viewer;
D.modState = () => M;
const viewer = async () => { if (!V.viewer) { const mod = await import('./viewer3d.js'); V.viewer = new mod.Showroom(document.getElementById('mod3d'), {quality: 'web'}); } return V.viewer; };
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
    if (V.hqFsig === sp.fsig) return true;
  }
  V.ctl?.abort();
  const c = V.ctl = new AbortController(), first = !vw.loaded;
  if (first) note.textContent = 'Loading…';
  V.loading = true;
  try { await vw.loadHQ(sp, {signal: c.signal, keepView: !first, onProgress: (g, t) => { if (first && !c.signal.aborted && t) note.textContent = `Loading ${Math.round(100 * g / t)}%`; }}); } finally { V.loading = false; }
  if (c.signal.aborted) return true;
  vw.loaded = true; V.hqSig = sp.sig + car.guid; V.hqLsig = sp.lsig; V.hqFsig = sp.fsig;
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
window.addEventListener('resize', () => V.viewer?.resize?.());
