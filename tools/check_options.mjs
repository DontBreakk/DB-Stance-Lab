// The editor's half of check_options.py: runs the app's own list code (ui/ride.js, FIT in ui/modify.js) over every car.
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
const ui = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'ui'), {cars, names} = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const load = s => import('data:text/javascript;base64,' + Buffer.from(s).toString('base64'));
const RIDE = await load(fs.readFileSync(path.join(ui, 'ride.js'), 'utf8'));   // the app's file, unchanged
const words = JSON.parse(fs.readFileSync(path.join(ui, 'fitwords.json'), 'utf8')), src = fs.readFileSync(path.join(ui, 'modify.js'), 'utf8').replace(/\r/g, '');
const cut = (a, b) => { const i = src.indexOf(a); if (i < 0) throw Error('not found in modify.js: ' + a); return src.slice(i, src.indexOf(b, i) + b.length); };
const {FIT} = await load(cut('const FIT = {', '}};\n') + 'export {FIT};');
const bad = {}, note = {}, count = {}, say = (k, x) => { const l = note[k] ||= []; if (!l.some(y => y[0] === x)) l.push([x]); }, add = (k, x) => (bad[k] ||= []).push(x), n = (k, m = 1) => count[k] = (count[k] || 0) + m;
const PROP = {camber: ['camber', v => -v * 180 / Math.PI, 0.06]   /* the game stores the opposite sign; ours is the usual one, minus = top in */, offset: ['rimOffset', v => -v * 100, 0.51]   /* the game's plus is in, ours is out */, width: ['width', v => v * 100, 0.06], profile: ['radius', v => v * 100, 0.06], track: ['spacing', v => v * 100, 0.51]};
const AX = ['both', 'front', 'rear'], seen = new Set(), ride = new Map();
for (const [car, slots] of Object.entries(cars)) {
  for (const [k, [prop, unit, eps]] of Object.entries(PROP)) FIT[k].slots.forEach((sl, i) => { for (const w of slots[sl] || []) {
    n('stance numbers'); const key = sl + w; if (seen.has(key)) continue; seen.add(key);
    const f = words[w], nm = names[w] || '', v = FIT[k].val(nm);
    if (!f) add('no game value for this word', [car, sl, w, nm]);
    else if (f[1] !== prop || f[0] !== AX[i]) add('word is for another setting or axle', [car, sl, w, nm, f.join(' ')]);
    else if (Math.abs(unit(f[2]) - v) > eps && !(k === 'track' && Math.abs(unit(f[3] ?? 0) - v) <= eps)) add('number shown is not the game’s', [car, sl, w, nm, unit(f[2])]);
  } });
  for (const sl of ['wheel_rim_size', 'wheel_rim_size_front', 'size_rear_test']) { const got = new Map(); for (const w of slots[sl] || []) {
    n('rim sizes'); const f = words[w], nm = names[w] || '', num = +(/Sizing: (\d+)/.exec(nm)?.[1] ?? NaN);
    if (/^Rim \d+% of the tire$/.test(nm) && sl === 'wheel_rim_size' && f?.[2] === +/\d+/.exec(nm)[0] / 100) { say('cars with a rim size of their own, no number (kept as the car’s own)', car); continue; }
    if (sl === 'size_rear_test') { if (!Object.values(words).some(v => v[0] === 'rear' && v[1] === 'rimRatio' && Math.abs(v[2] - 0.63 - 0.01 * num) < 1e-6)) add('rear rim size the game has no value for', [car, w, nm]); }
    else if (!f || f[1] !== 'rimRatio') add('rim size without a game value', [car, sl, w, nm]); else if (!f[2] || Number.isNaN(num)) add('rim size with no number', [car, sl, w, nm, f[2]]);
    else if (Math.abs(f[2] - 0.63 - 0.01 * num) > 0.0051) add('rim size number does not follow the game’s value', [car, sl, w, nm, f[2]]);
    if (got.has(num)) add('two rim sizes with one number', [car, sl, w, got.get(num), nm]); got.set(num, w);
  } }
  for (const [a, b] of [['wheel_rim_size', 'size_rear_test'], ['wheel_rim_size_front', 'size_rear_test'], ['tyres', 'tyres_rear']]) if (slots[a] && slots[b]) {   // what Copy and the rear pin look up by name
    const nm = new Set(slots[b].map(w => names[w])); for (const w of slots[a]) { n('front to rear pairs'); if (/^Rim /.test(names[w])) continue; if (!nm.has(names[w])) { if (a === 'tyres') say('front tires the game has no rear version of (the app says so): ' + names[w], car); else add(`no rear twin (${a})`, [car, w, names[w]]); } } }
  if (slots.ride_height) { const k = JSON.stringify(RIDE.SLOTS.map(s => slots[s] || [])); (ride.get(k) || ride.set(k, []).get(k)).push(car); }
}
const out = [];
for (const [key, list] of ride) {
  const slots = JSON.parse(key), o = RIDE.optionsOf(w => names[w] || '', sl => slots[RIDE.SLOTS.indexOf(sl)]), got = new Map(), at = [];
  const keep = (hit, tier, hf, hr, lf, lr) => {
    n('heights and lifts solved');
    if (!hit) { add(`${tier} height offered but cannot be written`, [list[0], hf, hr, lf, lr]); return; }
    const w = {ride_height: hit.all, ride_height_front: hit.f, ride_height_rear: hit.r}, back = RIDE.rideOf(x => names[x] || '', s => w[s]);
    if (back.f !== hf || back.r !== hr) add(`${tier} height reads back different`, [list[0], hf, hr, back.f, back.r]);
    if (tier !== 'static' && (back.lf !== lf || back.lr !== lr)) add(`${tier} lift reads back different`, [list[0], hf, hr, lf, lr, back.lf, back.lr]);
    const v = [hit.all, hit.f, hit.r]; got.set(JSON.stringify(v), v);
  };
  RIDE.setMode('static'); const st = RIDE.heights(o, 'static'); if (!st.length) continue;
  for (const ax of ['f', 'r']) for (const other of st) for (const h of RIDE.heightsAt(o, ax, other, other, 0, 0)) { const p = ax === 'f' ? [h, other] : [other, h]; const s = RIDE.solve(o, 'static', 0, ...p); keep(s, 'static', ...p, 0, 0); }
  RIDE.setMode('air'); const both = RIDE.airHeights(o, 'both');
  for (const other of [0, both[0], both.at(-1), -10].filter(x => both.includes(x))) for (const ax of ['f', 'r']) for (const h of RIDE.airHeights(o, ax, other)) {
    const p = ax === 'f' ? [h, other] : [other, h], L = RIDE.nearLifts(o, ...p, 1, 1, true) || RIDE.nearLifts(o, ...p, 1, 1, false); keep(L && RIDE.airWords(o, ...p, ...L)[0], 'air', ...p, ...(L || [0, 0])); }
  for (const h of both) for (const L of RIDE.liftsAt(o, 'both', h, h, 1)) keep(RIDE.airWords(o, h, h, L, L)[0], 'air', h, h, L, L);
  RIDE.setMode('cups');
  for (const ax of ['f', 'r']) for (const lift of RIDE.liftsFor(o, ax, 0, 0, 0)) { if (!lift) continue; const l = ax === 'f' ? [lift, 0] : [0, lift];
    for (const h of RIDE.heightsAt(o, ax, 0, 0, ...l)) { const p = ax === 'f' ? [h, 0] : [0, h]; keep(RIDE.airWords(o, ...p, ...l)[0], 'cups', ...p, ...l); } }
  out.push({cars: list, words: [...got.values()]});
}
console.log(JSON.stringify({bad, note, count, ride: out}));
