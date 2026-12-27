export const SLOTS = ['ride_height', 'ride_height_front', 'ride_height_rear'];
export const cmOf = n => { const m = /(Lowered|Raised) (\d+) cm/.exec(n || ''); return m ? (m[1] === 'Lowered' ? -m[2] : +m[2]) : 0; };
export const liftOf = n => +(/air lift \+(\d+) cm/.exec(n || '') || [0, 0])[1];

// One word per slot (19 Dec 2026, game-written slot 6): when the game spawns a car it keeps only the FIRST ride word of
// each slot and drops the rest (Vectre, Dubsta, Feroci front -4 -3 -> -4; Bison 1800 rear -11 -10 -9 +13 -> -11).
// Layers still add: whole car + front/rear.
export const STACK = 1, STACK_ALL = 1, STATIC_END = 1;
const many = p => p == null ? [] : Array.isArray(p) ? p.slice(0, 1) : [p];  // the game applies only the first word
export const pack = ws => !ws.length ? null : ws.length === 1 ? ws[0] : ws;
export function rideOf(name, get) {
  const [a, f, r] = SLOTS.map(sl => many(get(sl)).map(name)), sum = (l, fn) => l.reduce((t, n) => t + fn(n), 0);
  const la = sum(a, liftOf), lf = la + sum(f, liftOf), lr = la + sum(r, liftOf), ca = sum(a, cmOf);
  return {f: ca + sum(f, cmOf), r: ca + sum(r, cmOf), lf, lr, air: !!(lf || lr), lift: Math.max(lf, lr)};
}
export function optionsOf(name, list) {
  return Object.fromEntries(['all', 'f', 'r'].map((k, i) => [k, [{w: null, v: 0, l: 0},
    ...list(SLOTS[i]).map(w => ({w, v: cmOf(name(w)), l: liftOf(name(w))}))]]));
}
const cm = v => `${v > 0 ? '+' : '−'}${Math.abs(v)} cm`;
export function describe(x) {
  const h = x.f === x.r ? cm(x.f) : `front ${cm(x.f)} / rear ${cm(x.r)}`;
  const t = x.lf && x.lr ? 'Air Lift' : 'Air cups';
  if (x.air && x.lf !== x.lr) { const ax = l => l ? `+${l} cm` : 'static'; return `${t}, ${h} parked, lift front ${ax(x.lf)} / rear ${ax(x.lr)}`; }
  return x.air ? `${t}, ${h} parked, lift +${x.lift} cm` : x.f || x.r ? `Static, ${h}` : 'Stock height';
}

// Each end's height is the whole-car word plus that end's word; heights and lifts add (tested in game, 19 Dec 2026).
// Three tiers (owner, 19 Dec 2026):
//   static - no air words.
//   air    - both ends on air (lift +1 minimum each); whole-car and end air lifts stack (up to +15).
//   cups   - air cups (owner, 19 Dec 2026): a static pair keeps the static floor (-8..+60); a lifted pair goes as low as
//            air allows. A lift never moves the parked height: only lifts that fit at the current heights are offered,
//            and the ride list is the heights that fit the current lifts (the other pair held).
export let MODE = 'static';
let X = false, Z = false;  // X: whole-car + end air lifts stack; Z: an end may stay static
export function setMode(m) {
  m = m === 'air' || m === 'cups' ? m : 'static';
  if (m === MODE) return;
  MODE = m; X = m !== 'static'; Z = m === 'cups'; memo = new WeakMap();
}
export const tierOf = x => !x.air ? 'static' : x.lf && x.lr ? 'air' : 'cups';
let memo = new WeakMap();
export const LOW = -60, TOP = 60, LMAX = 30;
const SV = 90;
// Best word set per slot for each (height, lift, air words) sum: fewest words, then smallest values. Words are distinct.
function combos(list, max = STACK, maxStatic = max) {
  const best = new Map([['0|0|0|0', {ws: [], v: 0, l: 0, a: 0, n: 0, s: 0, st: 0}]]);
  for (const x of list) {
    if (!x.w) continue;
    for (const c of [...best.values()]) {
      if (c.n >= max || (!x.l && c.st >= maxStatic)) continue;
      const v = c.v + x.v, l = c.l + x.l, a = Math.min(2, c.a + !!x.l);
      if (Math.abs(v) > SV || l > LMAX) continue;
      const st = c.st + !x.l, k = `${v}|${l}|${a}|${st}`, n = c.n + 1, s = c.s + Math.abs(x.v), o = best.get(k);
      if (!o || n < o.n || (n === o.n && s < o.s)) best.set(k, {ws: [...c.ws, x.w], v, l, a, n, s, st});
    }
  }
  const all = [...best.values()], by = new Map(), byL = new Map();
  for (const c of all) { const k = c.v + '|' + c.l; (by.get(k) || by.set(k, []).get(k)).push(c); (byL.get(c.l) || byL.set(c.l, []).get(c.l)).push(c); }
  return {all, by, byL};
}
function build(o) {
  let m = memo.get(o); if (m) return m;
  const A = combos(o.all, STACK_ALL), F = combos(o.f, STACK, STATIC_END), R = combos(o.r, STACK, STATIC_END);
  m = {A, F, R, q: new Map()}; memo.set(o, m); return m;
}
const okA = (wa, a, lift) => X || (lift ? wa + a === 1 : !a);
// Best words for exact heights and lifts, or null.
function find(o, hf, hr, lf, lr) {
  if (hf < LOW || hf > TOP || hr < LOW || hr > TOP || lf < 0 || lr < 0) return null;
  if (!Z && (!lf !== !lr)) return null;
  const S = build(o), k = [MODE, hf, hr, lf, lr].join();
  if (Z && (hf < staticLow(o) - lf || hr < staticLow(o) - lr)) return null;  // cups: static floor, a lifted pair drops by its lift more
  if (S.q.has(k)) return S.q.get(k);
  let best = null;
  for (const w of S.A.all) {
    if (!X && w.a && lf !== lr) continue;
    const fs = S.F.by.get((hf - w.v) + '|' + (lf - w.l)); if (!fs) continue;
    const rs = S.R.by.get((hr - w.v) + '|' + (lr - w.l)); if (!rs) continue;
    for (const f of fs) { if (!okA(w.a, f.a, lf)) continue;
      for (const r of rs) { if (!okA(w.a, r.a, lr)) continue;
        const n = w.n + f.n + r.n, s = w.s + f.s + r.s;
        if (!best || n < best.n || (n === best.n && s < best.s)) best = {all: pack(w.ws), f: pack(f.ws), r: pack(r.ws), n, s}; } }
  }
  S.q.set(k, best); return best;
}
const ok = (o, hf, hr, lf, lr) => !!find(o, hf, hr, lf, lr);
const staticLow = o => { const S = build(o); return S.low ??= Math.min(...o.all.filter(x => !x.l).map(x => x.v)) + Math.min(...o.f.filter(x => !x.l).map(x => x.v)); };
const rangeH = () => { const r = []; for (let h = TOP; h >= LOW; h--) r.push(h); return r; };
// Heights one end (or both) can take while the other end keeps its height; lifts given or (air) any that work.
export const lifts = o => airLifts(o).filter(Boolean);
export function heights(o, type) {
  const S = build(o), k = 'st'; if (S.q.has(k)) return S.q.get(k);
  const out = rangeH().filter(h => ok(o, h, h, 0, 0)).sort((a, b) => a - b); S.q.set(k, out); return out;
}
export function solve(o, type, lift, hf, hr) {
  const L = type === 'air' ? lift || 1 : 0, near = (h, list) => list.reduce((b, v) => Math.abs(v - h) < Math.abs(b - h) ? v : b, list[0]);
  const hit = find(o, hf, hr, L, L); if (hit) return hit;
  const list = type === 'air' ? airHeights(o, 'both') : heights(o, 'static'); if (!list.length) return null;
  const f = near(hf, list), r = near(hr, list);
  return find(o, f, r, L, L) || find(o, f, f, L, L);
}
export function airLifts(o) {
  const S = build(o), k = 'L' + MODE; if (S.q.has(k)) return S.q.get(k);
  const L = new Set();
  for (const w of S.A.all) for (const f of S.F.all) if (w.l + f.l <= LMAX && (X || (w.a + f.a === 1))) L.add(w.l + f.l);
  if (Z) L.add(0); else L.delete(0);
  const out = [...L].sort((a, b) => a - b); S.q.set(k, out); return out;
}
export function airWords(o, hf, hr, lf, lr) {
  if (!(lf || lr)) return [];
  const hit = find(o, hf, hr, lf, lr); return hit ? [hit] : [];
}
// Air heights: parked heights that work with at least one lift pair (the other end held where it is).
export function airHeights(o, ax, hOther) {
  const S = build(o), k = ['H', MODE, ax, hOther].join(); if (S.q.has(k)) return S.q.get(k);
  const good = (w, f, r) => { const lf = w.l + f.l, lr = w.l + r.l;
    return (lf || lr) && lf <= LMAX && lr <= LMAX && (Z || (lf && lr)) && (X || !(w.a && lf !== lr)) && okA(w.a, f.a, lf) && okA(w.a, r.a, lr); };
  const byV = slot => slot.byV || (slot.byV = slot.all.reduce((m, c) => ((m.get(c.v) || m.set(c.v, []).get(c.v)).push(c), m), new Map()));
  const set = new Set(), mine = ax === 'r' ? S.R : S.F, other = ax === 'r' ? S.F : S.R;
  for (const w of S.A.all) {
    if (ax === 'both') {
      for (const f of S.F.all) { const h = w.v + f.v; if (h < LOW || h > TOP || set.has(h)) continue;
        if ((byV(S.R).get(f.v) || []).some(r => good(w, f, r))) set.add(h); }
      continue;
    }
    const os = byV(other).get(hOther - w.v); if (!os) continue;
    for (const m of mine.all) { const h = w.v + m.v; if (h < LOW || h > TOP || set.has(h)) continue;
      if (os.some(x => ax === 'f' ? good(w, m, x) : good(w, x, m))) set.add(h); }
  }
  const out = [...set].sort((a, b) => a - b); S.q.set(k, out); return out;
}
const pairOf = (ax, L, b) => ax === 'f' ? [L, b] : [b, L];
export function pairFor(o, ax, hf, hr, L, lOther) {
  if (ok(o, hf, hr, ...pairOf(ax, L, lOther))) return pairOf(ax, L, lOther);
  if (Z) return null;  // cups: each pair on its own, at these parked heights (Rear matches front lifts both)
  if (!X) return null;
  let best = null; for (const b of airLifts(o)) if (ok(o, hf, hr, ...pairOf(ax, L, b)) && (best == null || Math.abs(b - lOther) < Math.abs(best - lOther))) best = b;
  return best == null ? null : pairOf(ax, L, best);
}
export function liftsAt(o, ax, hf, hr, lOther) {
  return airLifts(o).filter(L => ax === 'both' ? ok(o, hf, hr, L, L) : pairFor(o, ax, hf, hr, L, lOther));
}
export function nearLifts(o, hf, hr, lf, lr, linked) {
  if ((lf || lr || Z) && ok(o, hf, hr, lf, lr)) return [lf, lr];
  const L = airLifts(o); let best = null, bk = Infinity;
  for (const a of L) for (const b of L) {
    if ((linked && a !== b) || (!(a || b) && !Z)) continue;
    const k = Math.abs(a - lf) + Math.abs(b - lr) + (a !== b ? 0.5 : 0);
    if (k < bk && ok(o, hf, hr, a, b)) { best = [a, b]; bk = k; }
  }
  return best;
}

// Nearest parked heights where a lift pair works (an end's lift can need a different height, e.g. air cups).
export function nearHeights(o, hf, hr, lf, lr) {
  const span = 2 * (TOP - LOW), okAt = (a, b) => a >= LOW && a <= TOP && b >= LOW && b <= TOP && ok(o, a, b, lf, lr);
  for (let d = 0; d <= span; d++) {
    if (hf === hr && d % 2 === 0) for (const a of [hf - d / 2, hf + d / 2]) if (okAt(a, a)) return [a, a];
    for (let i = 0; i <= d; i++) for (const [a, b] of [[hf + i, hr + d - i], [hf - i, hr - d + i], [hf + i, hr - d + i], [hf - i, hr + d - i]])
      if (okAt(a, b)) return [a, b];
  }
  return null;
}

// Lift pairs that work at some height; an end's lifts that go with the other end's lift (air cups lists).
function liftPairs(o) {
  const S = build(o), k = 'P' + MODE; if (S.q.has(k)) return S.q.get(k);
  // Air cups: a static pair keeps the static floor (-8), a lifted pair goes as low as air allows.
  const P = new Set(), lo = Z ? staticLow(o) : LOW, fit = (h, l) => h >= (Z ? lo - l : LOW) && h <= TOP;
  const ls = slot => Z ? slot.all : [...new Map(slot.all.map(c => [c.l + '|' + c.a, c])).values()];
  for (const w of ls(S.A)) for (const f of ls(S.F)) for (const r of ls(S.R)) {
    const lf = w.l + f.l, lr = w.l + r.l;
    if (Z && !(fit(w.v + f.v, lf) && fit(w.v + r.v, lr))) continue;
    if (lf > LMAX || lr > LMAX || !(lf || lr) || (!Z && !(lf && lr)) || (!X && w.a && lf !== lr) || !okA(w.a, f.a, lf) || !okA(w.a, r.a, lr)) continue;
    P.add(lf + '|' + lr);
  }
  if (Z) P.add('0|0');  // air cups: both pairs static is a setting too
  S.q.set(k, P); return P;
}
export const liftsWith = (o, ax, lOther) => airLifts(o).filter(L => liftPairs(o).has(ax === 'f' ? L + '|' + lOther : lOther + '|' + L) || (L && liftPairs(o).has(L + '|' + L)));

// Parked heights for one end (the other held) or both, with these lifts kept (air cups ride list).
export function heightsAt(o, ax, hf, hr, lf, lr) {
  const S = build(o), k = ['HA', MODE, ax, ax === 'f' ? hr : ax === 'r' ? hf : '', lf, lr].join(); if (S.q.has(k)) return S.q.get(k);
  const out = []; for (let h = LOW; h <= TOP; h++) if (ok(o, ax === 'r' ? hf : h, ax === 'f' ? hr : h, lf, lr)) out.push(h);
  S.q.set(k, out); return out;
}
// Air cups: lifts one pair can take on its own (the other pair's height and lift held), at some height of its own.
export const liftsFor = (o, ax, hf, hr, lOther) => airLifts(o).filter(L => heightsAt(o, ax, hf, hr, ...pairOf(ax, L, lOther)).length);
// Air cups: lowest parked height (static floor plus the biggest lift's extra drop).
export const cupsLow = o => { const S = build(o); return S.cl ??= Math.min(staticLow(o), ...airLifts(o).map(L => heightsAt(o, 'both', 0, 0, L, L)[0] ?? Infinity)); };
