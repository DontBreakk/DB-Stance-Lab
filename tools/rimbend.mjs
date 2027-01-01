// How far each point of a rim follows the game's rim offset: node rimbend.mjs <folder of the pack's rim_*.glb> <the game export's folder>
// The game slides one bone, rim_offset_mover, by offset x 2 x width (Hash Lab's Rim shape test, 29 Dec 2026); a point goes along by
// its skin weight. The pack lost the weights, so every point takes those of the export's point at the same place, texture place
// and direction. Writes ui/rimbend.gz: u32 length, JSON [[mesh name, points]...], then one byte a point, 255 = all the way.
import fs from 'fs';
import zlib from 'zlib';
import os from 'os';
import {spawn} from 'child_process';
import {pathToFileURL, fileURLToPath} from 'url';
const [PACK, EXPORT] = process.argv.slice(2), OUT = process.argv[4] || fileURLToPath(new URL('../ui/rimbend.gz', import.meta.url));
const HERE = fileURLToPath(import.meta.url), SHARDS = Math.min(6, os.cpus().length), shard = process.env.RIMBEND_SHARD, tmp = i => `${OUT}.part${i}`;
const dec = `${os.tmpdir()}/meshopt_decoder_rimbend${shard ?? ''}.mjs`;
fs.copyFileSync(['../ui/vendor/meshoptimizer/', './'].map(d => fileURLToPath(new URL(d + 'meshopt_decoder_reference.js', import.meta.url))).find(f => fs.existsSync(f)), dec);
const {MeshoptDecoder: D} = await import(pathToFileURL(dec));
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
    return r;
  };
  return {g, meshes: g.nodes.flatMap(x => x.mesh == null ? [] : g.meshes[x.mesh].primitives.map(p => ({name: x.name, skin: x.skin, ...Object.fromEntries(Object.entries(p.attributes).filter(([k]) => /^(POSITION|NORMAL|TEXCOORD_0|JOINTS_0|WEIGHTS_0)$/.test(k)).map(([k, v]) => [k, read(v)]))})))};
}
const CELL = .002, id = (x, y, w) => (x + 2048) * 16777216 + (y + 2048) * 4096 + w + 2048;
const head = [], parts = [], bad = []; let points = 0, moving = 0, worst = 0, close = 0, closeBy = 0;
if (shard == null) {   // the work, on a few processes; then their pieces together
  await Promise.all(Array.from({length: SHARDS}, (_, i) => new Promise((ok, no) => spawn(process.execPath, [HERE, PACK, EXPORT, OUT], {env: {...process.env, RIMBEND_SHARD: i}, stdio: 'inherit'}).on('exit', c => c ? no(Error('part ' + i)) : ok()))));
  const had = new Map();
  for (let i = 0; i < SHARDS; i++) {
    const s = JSON.parse(fs.readFileSync(tmp(i))); fs.unlinkSync(tmp(i));
    points += s.points; moving += s.moving; close += s.close; worst = Math.max(worst, s.worst); closeBy = Math.max(closeBy, s.closeBy); bad.push(...s.bad);
    for (const [name, b64] of s.out) {   // several rims share a shape
      const q = Buffer.from(b64, 'base64');
      if (!had.has(name)) { had.set(name, q); head.push([name, q.length]); parts.push(q); } else if (!had.get(name).equals(q)) bad.push(name + ': two shapes of one name bend differently');
    }
  }
} else for (const f of fs.readdirSync(PACK).filter(f => /^rim_-?\d+\.glb$/.test(f)).sort().filter((_, i) => i % SHARDS === +shard)) {
  const b = load(PACK + '/' + f), src = (b.g.asset.extras.drawables?.[0] || b.g.asset.extras.drawable + '_hi').split('.')[0], a = load(`${EXPORT}/${src}/model.glb`);
  // the export's points, turned to the pack's axes
  const P = [], M = [], U = [], W = [], grid = new Map();
  for (const m of a.meshes) for (let i = 0; i < m.POSITION.length / 3; i++) {
    const [x, y, z] = m.POSITION.subarray(i * 3, i * 3 + 3), [nx, ny, nz] = m.NORMAL.subarray(i * 3, i * 3 + 3), k = W.length;
    P.push(-x, y, -z); M.push(-nx, ny, -nz); U.push(m.TEXCOORD_0?.[i * 2] ?? 0, m.TEXCOORD_0?.[i * 2 + 1] ?? 0);
    let w = 0; if (m.skin != null && m.JOINTS_0) for (let c = 0; c < 4; c++) if (/^rim_offset_mover/.test(a.g.nodes[a.g.skins[m.skin].joints[m.JOINTS_0[i * 4 + c]]].name)) w += m.WEIGHTS_0[i * 4 + c];
    W.push(w); const g = id(...[0, 1, 2].map(c => Math.floor(P[k * 3 + c] / CELL))), l = grid.get(g); l ? l.push(k) : grid.set(g, [k]);
  }
  for (const m of b.meshes) {
    const Q = m.POSITION, n = Q.length / 3, q = Buffer.alloc(n); let lost = 0;
    for (let i = 0; i < n; i++) {
      let best = -1, top = Infinity, other = Infinity, alt = 0;
      const g = [0, 1, 2].map(c => [Math.floor((Q[i * 3 + c] - 3e-4) / CELL), Math.floor((Q[i * 3 + c] + 3e-4) / CELL)]);
      for (let x = g[0][0]; x <= g[0][1]; x++) for (let y = g[1][0]; y <= g[1][1]; y++) for (let w = g[2][0]; w <= g[2][1]; w++) for (const k of grid.get(id(x, y, w)) || []) {
        let d = 0; for (let c = 0; c < 3; c++) d += Math.abs(P[k * 3 + c] - Q[i * 3 + c]);
        if (d > 9e-4) continue;
        const at = d; for (let c = 0; c < 3; c++) d += .05 * Math.abs(M[k * 3 + c] - m.NORMAL[i * 3 + c]);
        if (m.TEXCOORD_0) d += .1 * (Math.abs(U[k * 2] - m.TEXCOORD_0[i * 2]) + Math.abs(U[k * 2 + 1] - m.TEXCOORD_0[i * 2 + 1]));
        if (d < top) { if (best >= 0 && Math.abs(W[best] - W[k]) > .02) { other = top; alt = W[best]; } top = d; best = k; m.far = at; } else if (Math.abs(W[k] - W[best]) > .02 && d < other) { other = d; alt = W[k]; }
      }
      if (best < 0) { lost++; continue; }
      worst = Math.max(worst, m.far); if (other - top < 1e-4) { close++; closeBy = Math.max(closeBy, Math.abs(alt - W[best])); }
      q[i] = Math.round(W[best] * 255); if (q[i]) moving++;
    }
    if (lost) bad.push(`${src} ${m.name}: ${lost} of ${n} points with no original near them`);
    head.push([m.name, n]); parts.push(q); points += n;
  }
}
if (shard != null) { fs.writeFileSync(tmp(shard), JSON.stringify({points, moving, close, worst, closeBy, bad, out: head.map((h, i) => [h[0], parts[i].toString('base64')])})); process.exit(0); }
const h = Buffer.from(JSON.stringify(head)), len = Buffer.alloc(4); len.writeUInt32LE(h.length);
const z = zlib.gzipSync(Buffer.concat([len, h, ...parts]), {level: 9});
console.log(`${head.length} shapes, ${points} points, ${moving} follow the offset; furthest match ${worst.toExponential(1)}; ${close} close calls (weights ${closeBy.toFixed(2)} apart at most); ${bad.length} problems; ${z.length} bytes`);
for (const x of bad.slice(0, 20)) console.log('BAD ' + x);
if (!bad.length) fs.writeFileSync(OUT, z);
process.exit(bad.length ? 1 : 0);
