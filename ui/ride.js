export const SLOTS = ['ride_height', 'ride_height_front', 'ride_height_rear'];
export const cmOf = n => { const m = /(Lowered|Raised) (\d+) cm/.exec(n || ''); return m ? (m[1] === 'Lowered' ? -m[2] : +m[2]) : 0; };
export const liftOf = n => +(/air lift \+(\d+) cm/.exec(n || '') || [0, 0])[1];

export function rideOf(name, get) {
  const [a, f, r] = SLOTS.map(sl => name(get(sl)));
  const lf = liftOf(a) + liftOf(f), lr = liftOf(a) + liftOf(r);
  return {f: cmOf(a) + cmOf(f), r: cmOf(a) + cmOf(r), lf, lr, air: !!(lf || lr), lift: liftOf(a) || Math.max(lf, lr)};
}
export function optionsOf(name, list) {
  return Object.fromEntries(['all', 'f', 'r'].map((k, i) => [k, [{w: null, v: 0, l: 0},
    ...list(SLOTS[i]).map(w => ({w, v: cmOf(name(w)), l: liftOf(name(w))}))]]));
}
const wholes = (o, type, lift) => o.all.filter(x => type === 'air' ? x.l === lift : !x.l);
export const lifts = o => [...new Set(o.all.map(x => x.l).filter(Boolean))].sort((a, b) => a - b);
export function heights(o, type, lift) {
  const ws = wholes(o, type, lift), as = o.f.filter(x => !x.l), top = Math.max(...o.all.filter(x => !x.l).map(x => x.v));
  const set = new Set(); for (const w of ws) for (const a of as) set.add(w.v + a.v);
  return [...set].filter(v => type === 'air' ? v < 0 : v <= top).sort((a, b) => a - b);
}
export function solve(o, type, lift, hf, hr) {
  const pick = (list, h) => list.reduce((b, x) => {
    const k = [Math.abs(h - x.v), x.w ? 1 : 0, Math.abs(x.v)], kb = [Math.abs(h - b.v), b.w ? 1 : 0, Math.abs(b.v)];
    return k[0] < kb[0] || (k[0] === kb[0] && (k[1] < kb[1] || (k[1] === kb[1] && k[2] < kb[2]))) ? x : b; });
  let best = null, bk = null;
  for (const w of wholes(o, type, lift)) {
    const f = pick(o.f.filter(x => !x.l).map(x => ({...x, v: x.v + w.v})), hf), r = pick(o.r.filter(x => !x.l).map(x => ({...x, v: x.v + w.v})), hr);
    const k = [Math.abs(hf - f.v) + Math.abs(hr - r.v), !!w.w + !!f.w + !!r.w, Math.abs(w.v) + Math.abs(f.v - w.v) + Math.abs(r.v - w.v)];
    if (!bk || k[0] < bk[0] || (k[0] === bk[0] && (k[1] < bk[1] || (k[1] === bk[1] && k[2] < bk[2])))) { best = {all: w.w, f: f.w, r: r.w}; bk = k; }
  }
  return best;
}
const cm = v => `${v > 0 ? '+' : '−'}${Math.abs(v)} cm`;
export function describe(x) {
  const h = x.f === x.r ? cm(x.f) : `front ${cm(x.f)} / rear ${cm(x.r)}`;
  return x.air ? `Air, ${h} parked, lift +${x.lift} cm` : x.f || x.r ? `Static, ${h}` : 'Stock height';
}

export const airLifts = o => [...new Set([...o.all, ...o.f, ...o.r].map(x => x.l).filter(Boolean))].sort((a, b) => a - b);
const idx = new WeakMap();
const val = (list, v, l) => { let m = idx.get(list); if (!m) { m = new Map(list.map(x => [x.v + '|' + x.l, x])); idx.set(list, m); } return m.get(v + '|' + l); };
export function airWords(o, hf, hr, lf, lr) {
  const out = [];
  if (lf === lr) for (const w of o.all) if (w.l === lf) {
    const f = val(o.f, hf - w.v, 0), r = val(o.r, hr - w.v, 0);
    if (f && r) out.push({all: w.w, f: f.w, r: r.w, n: !!w.w + !!f.w + !!r.w, s: Math.abs(w.v) + Math.abs(f.v) + Math.abs(r.v)});
  }
  for (const w of o.all) if (!w.l) {
    const f = val(o.f, hf - w.v, lf), r = val(o.r, hr - w.v, lr);
    if (f && r) out.push({all: w.w, f: f.w, r: r.w, n: !!w.w + !!f.w + !!r.w, s: Math.abs(w.v) + Math.abs(f.v) + Math.abs(r.v)});
  }
  return out.sort((a, b) => a.n - b.n || a.s - b.s);
}
const ok = (o, hf, hr, lf, lr) => airWords(o, hf, hr, lf, lr).length > 0;
const LOW = -40;
export function airHeights(o, ax, hOther) {
  const L = airLifts(o), hs = [];
  for (let h = -1; h >= LOW; h--) {
    const [hf, hr] = ax === 'both' ? [h, h] : ax === 'f' ? [h, hOther] : [hOther, h];
    if (L.some(a => L.some(b => ok(o, hf, hr, a, b)))) hs.push(h);
  }
  return hs.sort((a, b) => a - b);
}
export function liftsAt(o, ax, hf, hr, lOther) {
  return airLifts(o).filter(L => ax === 'both' ? ok(o, hf, hr, L, L) : ax === 'f' ? ok(o, hf, hr, L, lOther) : ok(o, hf, hr, lOther, L));
}
export function nearLifts(o, hf, hr, lf, lr, linked) {
  if (ok(o, hf, hr, lf, lr)) return [lf, lr];
  const L = airLifts(o); let best = null, bk = Infinity;
  for (const a of L) for (const b of L) {
    if (linked && a !== b) continue;
    const k = Math.abs(a - lf) + Math.abs(b - lr) + (a !== b ? 0.5 : 0);
    if (k < bk && ok(o, hf, hr, a, b)) { best = [a, b]; bk = k; }
  }
  return best;
}
