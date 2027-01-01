// Puts the rims' paint zones in the point order of the compressed rims: node rimzones.mjs <folder>
// <folder>/raw/*.glb the originals, slim/*.glb the compressed ones, zones.json {mesh name: base64, a zone per point}.
// Compressing merges, reorders and rounds the points, so each one takes the zone of the nearest original point (place,
// texture place and direction). Checked by the area every zone covers. Writes <folder>/out.json {mesh name: base64}.
import fs from 'fs';
import {pathToFileURL, fileURLToPath} from 'url';
const js = fs.readFileSync(['../ui/vendor/meshoptimizer/', './'].map(d => fileURLToPath(new URL(d + 'meshopt_decoder_reference.js', import.meta.url))).find(f => fs.existsSync(f)));
const DIR = process.argv[2] + '/';
fs.writeFileSync(DIR + 'decoder.mjs', js);
const {MeshoptDecoder: D} = await import(pathToFileURL(DIR + 'decoder.mjs'));
await D.ready;
const GET = {5120: ['getInt8', 1, 127], 5121: ['getUint8', 1, 255], 5122: ['getInt16', 2, 32767], 5123: ['getUint16', 2, 65535], 5125: ['getUint32', 4, 1], 5126: ['getFloat32', 4, 1]};
const N = {SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4};
function load(path) {
  const b = fs.readFileSync(path), n = b.readUInt32LE(12), g = JSON.parse(b.subarray(20, 20 + n)), bin = b.subarray(28 + n), views = {};
  const view = i => views[i] ||= (() => {
    const v = g.bufferViews[i], e = v.extensions?.EXT_meshopt_compression, o = (e || v).byteOffset || 0;
    if (!e) return [new Uint8Array(bin.subarray(o, o + v.byteLength)), v.byteStride];
    const t = new Uint8Array(e.count * e.byteStride);
    D.decodeGltfBuffer(t, e.count, e.byteStride, bin.subarray(o, o + e.byteLength), e.mode, e.filter);
    return [t, e.byteStride];
  })();
  const read = i => {
    const a = g.accessors[i], [t, st] = view(a.bufferView), [fn, size, one] = GET[a.componentType], n = N[a.type], s = st || n * size;
    const d = new DataView(t.buffer, t.byteOffset), r = new Float32Array(a.count * n);
    for (let k = 0; k < a.count; k++) for (let c = 0; c < n; c++) r[k * n + c] = d[fn]((a.byteOffset || 0) + k * s + c * size, true) / (a.normalized ? one : 1);
    return {n, r, count: a.count};
  };
  const out = {};
  for (const x of g.nodes) if (x.mesh != null) {
    const m = g.meshes[x.mesh], p = m.primitives[0];
    if (m.primitives.length > 1) throw Error(path + ': several pieces in a mesh');
    out[x.name || m.name] = {...Object.fromEntries(Object.entries(p.attributes).map(([k, v]) => [k, read(v)])), index: read(p.indices).r};
  }
  return out;
}
const zones = JSON.parse(fs.readFileSync(DIR + 'zones.json')), out = {};
const offs = [];
let meshes = 0, points = 0, close = 0, order = 0, far = 0, worst = 0; const bad = [];
const CELL = .002;
const areas = (m, z) => {
  const r = new Float64Array(256), P = m.POSITION.r, I = m.index;
  for (let t = 0; t < I.length; t += 3) {
    const [a, b, c] = [I[t] * 3, I[t + 1] * 3, I[t + 2] * 3], u = [0, 1, 2].map(k => P[b + k] - P[a + k]), v = [0, 1, 2].map(k => P[c + k] - P[a + k]);
    const s = Math.hypot(u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]) / 6;
    for (const k of [a, b, c]) r[z[k / 3]] += s;      // a third for each corner
  }
  return r;
};
for (const f of fs.readdirSync(DIR + 'slim')) {
  const A = load(DIR + 'raw/' + f), B = load(DIR + 'slim/' + f);
  for (const [name, b] of Object.entries(B)) {
    const a = A[name], z = zones[name] && Buffer.from(zones[name], 'base64');
    if (!z) continue;
    if (!a || z.length !== a.POSITION.count) { bad.push(name + ': zones do not fit the original'); continue; }
    const P = a.POSITION.r, Q = b.POSITION.r, uv = Object.keys(b).filter(k => k.startsWith('TEXCOORD') && a[k]), grid = new Map(), tie = new Map();
    const id = (x, y, w) => (x + 2048) * 16777216 + (y + 2048) * 4096 + w + 2048;
    for (let i = 0; i < z.length; i++) { const k = id(...[0, 1, 2].map(c => Math.floor(P[i * 3 + c] / CELL))), l = grid.get(k); l ? l.push(i) : grid.set(k, [i]); }
    const n = b.POSITION.count, q = Buffer.alloc(n);
    for (let i = 0; i < n; i++) {
      let best = -1, top = Infinity, other = Infinity, second = -1;
      const g = [0, 1, 2].map(c => [Math.floor((Q[i * 3 + c] - 2e-4) / CELL), Math.floor((Q[i * 3 + c] + 2e-4) / CELL)]);
      for (let x = g[0][0]; x <= g[0][1]; x++) for (let y = g[1][0]; y <= g[1][1]; y++) for (let w = g[2][0]; w <= g[2][1]; w++) for (const k of grid.get(id(x, y, w)) || []) {
        let d = 0;
        for (let c = 0; c < 3; c++) d += Math.abs(P[k * 3 + c] - Q[i * 3 + c]);
        if (d > 6e-4) continue;
        for (const t of uv) d += Math.abs(a[t].r[k * 2] - b[t].r[i * 2]) + Math.abs(a[t].r[k * 2 + 1] - b[t].r[i * 2 + 1]);
        for (let c = 0; c < 3; c++) d += .05 * Math.abs(a.NORMAL.r[k * 3 + c] - b.NORMAL.r[i * 3 + c]);
        if (d < top) { if (best >= 0 && z[best] !== z[k]) { other = top; second = z[best]; } top = d; best = k; } else if (z[k] !== z[best] && d < other) { other = d; second = z[k]; }
      }
      if (best < 0) { far++; bad.push(`${name}: a point with no original near it`); break; }
      worst = Math.max(worst, top); if (other - top < 1e-4) { close++; tie.set(i, [z[best], second, 0, 0]); }
      q[i] = z[best];
    }
    // two zones met here and their points became one: it goes with the larger of the surfaces around it
    for (let t = 0; tie.size && t < b.index.length; t += 3) {
      const c = [b.index[t], b.index[t + 1], b.index[t + 2]], sure = c.filter(i => !tie.has(i));
      if (sure.length === 3) continue;
      const [e, g] = [1, 2].map(k => [0, 1, 2].map(x => Q[c[k] * 3 + x] - Q[c[0] * 3 + x])), s = Math.hypot(e[1] * g[2] - e[2] * g[1], e[2] * g[0] - e[0] * g[2], e[0] * g[1] - e[1] * g[0]);
      for (const i of c) { const w = tie.get(i); if (w) for (const k of sure) { if (q[k] === w[0]) w[2] += s; else if (q[k] === w[1]) w[3] += s; } }
    }
    for (const [i, w] of tie) if (w[3] > w[2]) q[i] = w[1];
    const x = areas(a, z), y = areas(b, q), all = x.reduce((s, v) => s + v, 0), off = x.reduce((s, v, k) => s + Math.abs(v - y[k]), 0) / all;
    meshes++; points += n; if (n === z.length && !q.equals(z)) order++;
    offs.push(off); if (off > (+process.argv[3] || .02)) bad.push(`${name}: zone areas differ by ${(off * 100).toFixed(2)}%`);
    out[name] = q.toString('base64');
  }
}
fs.writeFileSync(DIR + 'out.json', JSON.stringify(out));
console.log(`${meshes} rims, ${points} points; furthest match ${worst.toExponential(1)}, ${close} close calls between two zones; ${order} had the right count but the wrong order; zone areas off by ${(offs.sort((x, y) => x - y)[offs.length >> 1] * 100).toFixed(2)}% in the middle, ${(offs.at(-1) * 100).toFixed(2)}% at most; ${bad.length} problems`);
for (const x of bad.slice(0, 20)) console.log('BAD ' + x);
process.exit(bad.length ? 1 : 0);
