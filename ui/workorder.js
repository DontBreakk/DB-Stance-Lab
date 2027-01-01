import {catalogue, nameWith, labelWith, tabOf} from './modify.js';
import * as RIDE from './ride.js';

const D = window.DBSL, {esc, api} = D;
const ROWS = 10;
const W = {page: 0, top: 0, crossed: new Set(), held: {}, busy: false, msg: '', err: '', power: false, sig: {}, dest: null, pop: null, copy: ''};
D.held = W.held;
const shownOrder = guid => ({...D.staged(guid), ...(W.held[guid] || {})});
function cross(id) {
  const [guid, k] = id.split('|'), sls = k.split(','), s = D.staged(guid), h = W.held[guid] ||= {};
  if (W.crossed.has(id)) { W.crossed.delete(id); for (const sl of sls) if (sl in h) { s[sl] = h[sl]; delete h[sl]; } }
  else { W.crossed.add(id); for (const sl of sls) if (sl in s) { h[sl] = s[sl]; delete s[sl]; } }
  if (!Object.keys(h).length) delete W.held[guid];
  D.setStaged(guid, s); D.renderTree();
}
function settle(guid) { delete W.held[guid]; for (const id of [...W.crossed]) if (id.startsWith(guid + '|')) W.crossed.delete(id); }
const STAGES = {patching: 'Writing the save…', decrypting: 'Opening the target slot…', ready_to_upload: 'Ready to send', local_saved: 'Saved', encrypting: 'Encrypting…',
  importing: 'Preparing…', preparing: 'Preparing…', waiting_console: 'Waiting for the PS5…', need_power: 'Press the PS5 power button once, briefly',
  transferring: 'Sending to the PS5…', waiting_receipts: 'Finishing…', uploaded: 'Sent', key_rate_wait: 'Waiting for GarlicSaves…', key_retry: 'Retrying…'};
const TAB_ORDER = ['Garage', 'Wheels', 'Stance', 'Tuning', 'Respray', 'Body', 'Vinyl'];
const QTY = {rims_rear: 2, size_rear_test: 2, tyres_rear: 2, wheel_colour: 4, wheel_finish: 4, camber: 4, respray_wheel_brake_caliper: 4,
  calipers: 2, calipers_rear: 2, brakediscs: 2, brakediscs_rear: 2, mirrors: 2, respray_ext_mirrors: 2, light_tint_front: 2,
  light_tint_rear: 2, lights_front: 2, plate_front_rear: 2, plate_base: 2, skirt_splitter: 2, sidesteps: 2, x_b32aea33: 2,
  respray_eng_exh_tips: 2, wing_l: 1, wing_r: 1, ride_height: 4, ride_height_front: 2, ride_height_rear: 2,
  wheel_camber: 4, wheel_camber_front: 2, wheel_camber_rear: 2, wheel_spacing: 4, wheel_spacing_front: 2, wheel_spacing_rear: 2,
  wheel_rim_offset: 4, wheel_rim_offset_front: 2, wheel_rim_offset_rear: 2};
const WHEEL = {rims: ['rims_rear', 'Wheels', 'Front wheels'], wheel_rim_size: ['size_rear_test', 'Wheel size', 'Front wheel size'],
  tyres: ['tyres_rear', 'Tires', 'Front tires']};
const TREAD = {tyres: ['tyres_tread', 'tyres_wall'], tyres_rear: ['tyres_tread_rear', 'tyres_wall_rear']};   // a tyre brings its own; another one picked gets its own line
const REAR_NAME = {rims_rear: 'Rear wheels', size_rear_test: 'Rear wheel size', tyres_rear: 'Rear tires'};
const PAIRS = [['wing_l', 'wing_r', 'Fenders'], ['calipers', 'calipers_rear', 'Brake calipers'], ['brakediscs', 'brakediscs_rear', 'Brake discs'],
  ['seat_lf', 'seat_rf', 'Seats']];
function stanceText(x) {
  return `${x.type === 'air' ? 'Air' : 'Static'} suspension${x.type === 'air' && x.aired ? ', aired out' : ''} (preview)`;
}
const nameText = w => (w || []).map(h => (D.S.garage?.appNames || []).find(a => a.hash === h)?.text).filter(Boolean).join(' ') || 'no name';
const GARAGE = {_name: w => [`Phone name: ${nameText(w)}`, 1], _plate: p => [`Plates: ${p}`, 2], _remove: () => ['Remove vehicle', 1],
  _replace: x => [`Replace with ${x.label}`, 1], _add: x => [`Add ${x.label}`, 1], _give: x => [`Add garage: ${x.label}`, 1], _dup: x => [`Duplicate${x.plate ? `, plate ${x.plate}` : ''}`, x.n || 1]};
const realKeys = o => Object.fromEntries(Object.entries(o).filter(([k]) => !k.startsWith('_')));
function lines(v, c, s) {
  const fin = sl => sl in s ? s[sl] : was(v, sl), out = [], done = new Set();
  const line = (sls, label, qty) => out.push({sls, qty, cat: tabOf(sls[0]), desc: `${label}: ${nameWith(c, sls[0], s[sls[0]]).replace(/^(Rim offset|Tire width|Profile|Camber|Track) (?=[-+\d])/, '')}`,
    from: nameWith(c, sls[0], was(v, sls[0])), id: v.guid + '|' + sls.join(',')});
  for (const [a, b, label] of PAIRS) {
    if (a in s && b in s && nameWith(c, a, s[a]) === nameWith(c, b, s[b])) { line([a, b], label, (QTY[a] || 1) + (QTY[b] || 1)); done.add(a); done.add(b); }
  }
  const ride = RIDE.SLOTS.filter(sl => sl in s);
  if (ride.length) { const nm = p => (p && c?.names?.[p]) || '', now = RIDE.rideOf(nm, fin), then = RIDE.rideOf(nm, sl => was(v, sl));
    out.push({sls: ride, qty: 4, cat: 'Stance', desc: `Suspension: ${RIDE.describe(now)}`, from: RIDE.describe(then), id: v.guid + '|' + ride.join(',')});
    ride.forEach(sl => done.add(sl)); }
  const rz = ['colour', 'finish'].flatMap(k => [1, 2, 3].map(i => `rim${i}_${k}`)).filter(sl => sl in s);
  if (rz.length) { const kind = (k, get) => { const ns = [1, 2, 3].map(i => nameWith(c, `rim${i}_${k}`, get(`rim${i}_${k}`)));
      return ns.every(n => n === ns[0]) ? ns[0] : ns.map((n, i) => `Rim ${i + 1} ${n}`).join(', '); };
    const txt = get => `${kind('colour', get)} · ${kind('finish', get)}`;
    out.push({sls: rz, qty: 4, cat: 'Wheels', desc: `Wheel paint: ${txt(fin)}`, from: txt(sl => was(v, sl)), id: v.guid + '|' + rz.join(',')});
    rz.forEach(sl => done.add(sl)); }
  const extra = {};
  for (const [t, two] of Object.entries(TREAD)) {
    const own = c?.treads?.[s[t]], comes = two.filter((x, i) => x in s && t in s && s[x] === (own?.[i] ?? null));
    if (t in s) extra[t] = comes;
    for (const x of two) { if (x in s && !comes.includes(x)) { const all = t === 'tyres' && fin('tyres_rear') == null && fin(TREAD.tyres_rear[two.indexOf(x)]) == null, l = labelWith(c, x);
      line([x], t === 'tyres' && !all ? 'Front ' + l.toLowerCase() : l, all ? 4 : 2); } done.add(x); }
  }
  for (const sl of Object.keys(s)) {
    if (done.has(sl)) continue;
    if (GARAGE[sl]) { const [label, qty] = GARAGE[sl](s[sl]); out.push({sls: [sl], qty, cat: 'Garage', desc: label, from: '', id: v.guid + '|' + sl}); continue; }
    if (sl === '_stance') continue;
    if (WHEEL[sl]) { const [rear, both, front] = WHEEL[sl], match = fin(rear) == null; line([sl, ...extra[sl] || []], match ? both : front, match ? 4 : 2); continue; }
    if (REAR_NAME[sl]) { line([sl, ...extra[sl] || []], REAR_NAME[sl], 2); continue; }
    line([sl], labelWith(c, sl), QTY[sl] || 1);
  }
  return out.sort((x, y) => TAB_ORDER.indexOf(x.cat) - TAB_ORDER.indexOf(y.cat));
}

const el = document.createElement('div');
el.className = 'wo'; el.hidden = true; el.setAttribute('role', 'dialog'); el.setAttribute('aria-label', 'Work order');
const note = document.createElement('button');
note.className = 'sticky'; note.hidden = true; note.type = 'button';
document.body.append(el, note);

const cars = () => { const o = D.orders(); return (D.S.garage?.vehicles || []).filter(v => (o[v.guid] && Object.keys(o[v.guid]).some(k => k !== '_stance')) || W.held[v.guid]); };
const was = (v, sl) => { const s = D.sent(v.guid), m = v.mods?.slots?.[sl]; return sl in s ? s[sl] : m?.parts || (m?.part ?? null); };
const roNo = v => String(parseInt((v.guid || '').replace(/[^0-9a-f]/gi, '').slice(-6) || '0', 16) % 100000).padStart(5, '0');
const today = () => new Date().toLocaleDateString(undefined, {month: 'short', day: 'numeric', year: 'numeric'});

export function renderNote() {
  const n = cars().length;
  note.hidden = !n;
  note.innerHTML = `<span class="pin"></span><b>${n}</b> Work Order${n === 1 ? '' : 's'} Pending`;
  note.setAttribute('aria-label', `${n} work order${n === 1 ? '' : 's'} pending`);
}
note.onclick = () => open();

const isSigned = g => g in W.sig && W.sig[g] === JSON.stringify(D.staged(g));
function checkSigs() { const on = new Set(cars().map(x => x.guid)); for (const g of Object.keys(W.sig)) if (!on.has(g) || !isSigned(g)) delete W.sig[g]; }
async function render() {
  const list = cars();
  if (!list.length) { close(); return; }
  checkSigs();
  W.page = Math.min(W.page, list.length - 1);
  const v = list[W.page], c = await catalogue(W.held[v.guid]?._replace?.model || v.model).catch(() => ({slots: {}, names: {}}));
  const s = shownOrder(v.guid), signed = isSigned(v.guid), nSigned = list.filter(x => isSigned(x.guid)).length;
  const items = lines(v, c, s);
  W.top = Math.max(0, Math.min(W.top, items.length - 1));
  const up = W.top > 0;
  let room = ROWS - (up ? 1 : 0);
  const down = items.length - W.top > room;
  if (down) room--;
  const shown = items.slice(W.top, W.top + room);
  const rows = [];
  if (up) rows.push(`<tr class="arrow"><td colspan="4"><button data-w="up" aria-label="Earlier lines">▲ ${W.top} more</button></td></tr>`);
  for (const it of shown) {
    const x = W.crossed.has(it.id);
    rows.push(`<tr class="${x ? 'crossed' : ''}"><td class="hand qty">${it.qty}</td><td class="hand">${esc(it.cat)}</td>
      <td class="hand desc" title="${esc('Was: ' + it.from)}">${esc(it.desc)}</td>
      <td class="ok"><button class="xbox${x ? ' on' : ''}" data-x="${esc(it.id)}" aria-label="${x ? 'Put this line back' : 'Cross out this line'}"${W.busy || signed ? ' disabled' : ''}>X</button></td></tr>`);
  }
  if (down) rows.push(`<tr class="arrow"><td colspan="4"><button data-w="down" aria-label="More lines">▼ ${items.length - W.top - shown.length} more</button></td></tr>`);
  while (rows.length < ROWS) rows.push('<tr><td></td><td></td><td></td><td></td></tr>');
  const ok = items.filter(it => !W.crossed.has(it.id)).reduce((a, it) => a + it.qty, 0);
  const who = D.S.st?.garlic?.username || '';
  el.innerHTML = `<div class="clipboard">
    <div class="clip-bar"><i></i><i></i></div>
    <div class="paper">
      <div class="f-row"><h2>WORK ORDER</h2><label>DATE<span class="hand">${today()}</span></label></div>
      <div class="f-row"><label class="grow">OWNER<span class="hand">${esc(who)}</span></label><label>REPAIR ORDER NO.<span class="hand">${roNo(v)}</span></label></div>
      <div class="f-row"><label class="grow">VEHICLE<span class="hand">${esc(v._name.custom ? `${v._name.custom} (${v._name.def})` : v._name.def)}</span></label><label>PLATE<span class="hand">${esc(v.plate || '—')}</span></label></div>
      <table class="sheet-t"><thead><tr><th class="qty">QTY.</th><th>CATEGORY</th><th>DESCRIPTION</th><th class="ok">CUSTOMER APPROVAL</th></tr></thead>
        <tbody>${rows.join('')}</tbody>
        <tfoot><tr><td></td><td></td><td class="total">TOTAL</td><td class="hand ok">${ok}</td></tr></tfoot></table>
      <div class="f-row sign"><label>ORDERED BY<span class="hand">Dont Break</span></label></div>
      <div class="f-row sign"><label class="grow sigline">${signed ? `<button class="hand sig" data-w="unsign"${W.busy ? ' disabled' : ''} title="Take the signature off">${esc(who || 'Approved')}</button>` : `<button class="signhere" data-w="sign"${W.busy ? ' disabled' : ''}>Sign here</button>`}</label><span class="lbl">O.K.</span><label class="grow"><span class="hand">${esc(v._where || '')}</span></label><span class="lbl">CONFIRMED</span></div>
      <div class="form-no">FORM DB-27${W.err ? `<span class="err hand">${esc(W.err)}</span>` : W.msg ? `<span class="hand msg">${esc(W.msg)}</span>` : ''}</div>
      ${W.power && !W.pop ? '<div class="power now"><b>Press the PS5 power button once, briefly.</b> That starts the transfer.</div>' : ''}
      ${signed ? `<div class="stamp${W.busy ? '' : ' done'}">${W.busy ? 'IN PROGRESS' : 'APPROVED'}</div>` : ''}
    </div></div>
    <nav class="wo-nav">${list.length > 1 ? `<button data-w="prev"${W.page ? '' : ' disabled'} aria-label="Previous work order">‹</button><span>${W.page + 1} of ${list.length} · ${nSigned} signed</span><button data-w="next"${W.page < list.length - 1 ? '' : ' disabled'} aria-label="Next work order">›</button>` : ''}
      ${W.pop === 'ask' ? '' : W.busy ? `<button class="wo-close cancel" data-w="cancel"${W.cancelling ? ' disabled' : ''}>${W.cancelling ? 'Cancelling…' : 'Cancel'}</button>` : '<button class="wo-close" data-w="close">Close</button>'}</nav>${popHtml()}`;
  W.view = {v, items, room};
}

// Where the save goes, asked once every order is signed (owner, 20 Dec 2026). PS5 sends through GarlicSaves; Xbox
// and PC build the file and save it where the user picks.
const slotName = f => !f ? 'the save' : /sce_sdmemory|memory\.dat/i.test(f) ? 'Autosave' : 'Slot ' + (parseInt(f.slice(-4), 10) + 1);
const PC_SRC = ['pcport', 'victory', 'whiplash'];
const DEST = {ps5: 'PS5', xbox: 'Xbox', pc: 'PC'};
// Copy to another slot: the 15 story slots, SARC0000 to SARC0014 (Slot 1 to 15). On a PS5 download the slot must
// already hold a save there (its container is reused); a file can go to any slot.
const SLOTS = Array.from({length: 15}, (_, i) => 'SARC' + String(i).padStart(4, '0'));
const slotFile = inner => 'sdimg_SAVEDATA' + inner;
const curInner = () => /SARC\d{4}$/.exec(D.S.save || '')?.[0];
// A PS5 download knows every slot the PS5 holds: a copy always goes to the next free one, made new (owner, 20 Dec 2026).
const nextFree = () => { const have = new Set((D.S.st?.slots || []).map(s => s.file)); return SLOTS.find(x => !have.has(slotFile(x))) || null; };
function copyHtml() {
  const cur = curInner();
  if (!cur) return '';
  const local = !!D.S.st?.localEdit;
  if (!local) {
    const n = nextFree();
    return `<div class="xp-slot"><label><input type="checkbox" data-copynew${W.copy ? ' checked' : ''}${n ? '' : ' disabled'}>
      ${n ? `Also copy to a new slot (Slot ${+n.slice(4) + 1})` : 'All 15 slots hold a save: no new slot'}</label></div>`;
  }
  return `<div class="xp-slot"><label for="xp-copy">Copy to</label><select id="xp-copy" data-copy>
    <option value="">No copy (${esc(slotName(D.S.save))} only)</option>${SLOTS.filter(x => x !== cur).map(x => {
      const sl = (D.S.st?.slots || []).find(s => s.file === slotFile(x));
      return `<option value="${x}"${W.copy === x ? ' selected' : ''}>Slot ${+x.slice(4) + 1}${sl ? ' · ' + esc(sl.subtitle || 'has a save') : local ? '' : ' · empty'}</option>`;
    }).join('')}</select></div>`;
}
function destDefault() { const st = D.S.st, src = st?.localEdit ? st.platform?.source || 'ps5' : 'ps5'; return src === 'ps5' || src === 'xbox' ? src : 'pc'; }
// A Windows XP style box over the work order: the question, then what to do on the PS5 while it sends. It goes when the
// send or the file is done.
function popHtml() {
  if (!W.pop) return '';
  let title = 'Send save', body;
  if (W.pop === 'ask') {
    const def = destDefault();
    body = `<p>Where is this save going?</p>${copyHtml()}${W.copyErr ? `<p class="xp-err">${esc(W.copyErr)}</p>` : ''}<div class="xp-btns">${Object.entries(DEST).map(([k, n]) =>
      `<button class="xp-btn${k === def ? ' def' : ''}" data-w="dest" data-t="${k}">${n}</button>`).join('')}</div>`;
  } else if (W.pop === 'ps5') {
    title = 'Send to PS5';
    body = `<p><b>On the PS5:</b></p><ol><li>Delete the GTA VI save you're replacing (${esc(slotName(D.S.save))}).${W.copy ? ` Slot ${+W.copy.slice(4) + 1} is new: nothing to delete there.` : ''}</li>
      <li>Go to Settings &gt; System &gt; Data Transfer and choose Continue.</li></ol>
      ${W.power ? '<p class="xp-now">Press the PS5 power button once, briefly.</p>' : ''}<p class="xp-st">${esc(W.msg || 'Writing the save…')}</p>`;
  } else if (W.pop === 'keys') {
    title = 'Key file needed';
    body = `<p>Xbox and PC files are sealed with the game key file. Stance Lab needs it once and keeps it.</p>
      <ul class="xp-list"><li><b>Download</b> gets it from the GTA-6-Save-decrypt project on GitHub (alfizari) and checks it.</li>
      <li><b>Load file…</b> uses a copy you already have (its keys file, as plain text).</li></ul>
      ${W.keyErr ? `<p class="xp-err">${esc(W.keyErr)}</p>` : ''}
      <div class="xp-btns"><button class="xp-btn def" data-w="keysyes">Download</button><button class="xp-btn" data-w="keysload">Load file…</button><button class="xp-btn" data-w="keysno">Cancel</button></div>`;
  } else body = `<p class="xp-st">${esc(W.msg || 'Building the file…')}</p>`;
  return `<div class="xp" role="alertdialog" aria-label="${title}"><div class="xp-title"><span>${title}</span>
    <button class="xp-x" data-w="xpx" aria-label="${W.pop === 'ask' ? 'Close' : 'Cancel'}"${W.cancelling ? ' disabled' : ''}>✕</button></div>
    <div class="xp-body">${body}</div></div>`;
}
function askDest() { W.copy = ''; W.copyErr = ''; return new Promise(res => { W.dest = {res}; W.pop = 'ask'; render(); }); }
async function pickFile(target) {
  const ext = target === 'ps5-file' ? '' : '.zip', base = `DB Stance Lab - ${W.copy ? 'Slot ' + (+W.copy.slice(4) + 1) : slotName(D.S.save)} - ${target === 'xbox' ? 'Xbox' : target === 'ps5-file' ? 'PS5' : 'PC'}`;
  const f = D.S.save || '', raw = W.copy || (/sce_sdmemory|memory\.dat/i.test(f) ? 'memory.dat' : 'SARC' + f.slice(-4));
  if (!window.showSaveFilePicker) return {fallback: true};
  return window.showSaveFilePicker({suggestedName: ext ? base + ext : raw, ...(ext ? {types: [{description: 'Zip file', accept: {'application/zip': ['.zip']}}]} : {})});
}
async function exportTo(target, handle) {
  const st = D.S.st, body = {selectionId: st.selectionId, file: D.S.save, target, ...(W.copy ? {slot: W.copy} : {})};
  const build = async () => {
    try { return await api('/api/platform/export', body); }
    catch (e) { if (e.code !== 'platform_need_profile') throw e; return api('/api/platform/export', {...body, mode: 'folder'}); }
  };
  let out;
  try { out = await build(); }
  catch (e) {
    if (e.code !== 'xbox_keys_missing') throw e;
    // Xbox and PC files are sealed with the game's key file, fetched once from its known source and checked.
    W.keyErr = '';
    for (;;) {
      const go = await new Promise(res => { W.keys = res; W.pop = 'keys'; render(); });
      W.keys = null;
      if (!go) throw Object.assign(new Error('The key file is needed for Xbox and PC files.'), {code: 'xbox_keys_missing'});
      if (go === 'loaded') break;
      W.pop = 'file'; W.msg = 'Downloading the key file…'; render();
      try { await api('/api/xbox/keys', {fetch: true}); break; }
      catch (k) { W.keyErr = 'Download failed: ' + (k.message || k.code) + '. Try again or load the file.'; }
    }
    W.msg = 'Building the file…'; render();
    out = await build();
  }
  const url = '/api/platform/download?' + new URLSearchParams({id: out.id});
  if (handle && !handle.fallback) {
    const blob = await (await fetch(url, {cache: 'no-store'})).blob(), w = await handle.createWritable();
    await w.write(blob); await w.close(); return handle.name;
  }
  const a = Object.assign(document.createElement('a'), {href: url, download: out.name || ''});
  document.body.append(a); a.click(); a.remove(); return out.name;
}

async function waitJob(since) {
  for (;;) {
    await new Promise(r => setTimeout(r, 900));
    const st = D.S.st = await api('/api/state').catch(() => D.S.st);
    const j = st?.job;
    if (!j || j.id <= since) continue;
    const p = !!(j.needPower || j.stage === 'need_power'), m = STAGES[j.stage];
    if (p !== W.power || (m && m !== W.msg)) { W.power = p; if (m) W.msg = m; render(); }
    if (j.status === 'error') throw Object.assign(new Error(j.error?.detail || j.error?.code || 'Failed'), {code: j.error?.code});
    if (j.status !== 'running') return j;
  }
}

async function sign() {
  const {v} = W.view || {};
  if (!v || W.busy) return;
  const keep = D.staged(v.guid);
  W.err = ''; W.msg = '';
  settle(v.guid);
  if (!Object.keys(keep).length) { D.setStaged(v.guid, {}); D.toast('Work order cancelled'); }
  else W.sig[v.guid] = JSON.stringify(keep);
  renderNote(); D.renderTree();
  const list = cars(), next = list.findIndex(x => !isSigned(x.guid));
  if (next >= 0) { render(); setTimeout(() => { if (W.busy || el.hidden) return; W.page = next; W.top = 0; render(); }, 650); return; }
  if (list.length) return send(list);
  after();
}
function unsign() { const {v} = W.view || {}; if (v && !W.busy) { delete W.sig[v.guid]; W.err = ''; render(); } }
async function send(list) {
  const guids = list.map(x => x.guid), keeps = Object.fromEntries(guids.map(g => [g, D.staged(g)]));
  const done = msg => { D.markSent(guids); for (const g of guids) delete W.sig[g]; W.busy = false; W.cancelling = false; W.power = false; W.pop = null; W.msg = msg; render();
    setTimeout(() => { W.msg = ''; W.top = 0; W.page = 0; after(); }, 1400); };
  let to = {target: 'ps5'};
  if (!D.S.st?.xboxCloudSession) {
    to = await askDest();
    if (!to) { const {v} = W.view || {}; if (v) delete W.sig[v.guid]; render(); return; }
  }
  const st = D.S.st, local = !!st?.localEdit;
  W.pop = to.target === 'ps5' && !local ? 'ps5' : to.target !== 'ps5' || to.handle ? 'file' : null;
  W.busy = true; W.msg = 'Writing the save…'; render();
  try {
    const edit = await garageEdit(keeps);
    if (!edit) return done('Recorded (stance is preview only)');
    let since = st?.job?.id || 0;
    await api('/api/patch', {slot: D.S.save, selectionId: st.selectionId, garage: edit});
    const j = await waitJob(since);
    if (to.target !== 'ps5' || local && to.handle) {
      W.msg = 'Building the file…'; render();
      const name = await exportTo(to.target === 'ps5' ? 'ps5-file' : to.target, to.handle);
      return done(`Saved ${name || 'the file'}`);
    }
    if (!local && W.copy) { since = j.id; await api('/api/copy-slot', {from: D.S.save, to: 'new', selectionId: st.selectionId}); since = (await waitJob(since)).id; }
    else since = j.id;
    if (!local) { await api('/api/upload', {}); await waitJob(since); }
    const src = st?.platform?.source;
    done(local ? (st?.xboxCloudSession ? 'Saved. Send to Xbox from the Save chip' : src && src !== 'ps5' ? 'Saved. Export it from the Save chip' : 'Saved') : `Sent to the PS5 (${list.length} work order${list.length === 1 ? '' : 's'})`);
  } catch (e) {
    W.busy = false; W.power = false; W.pop = null; W.msg = '';
    const {v} = W.view || {}; if (v) delete W.sig[v.guid];
    W.err = W.cancelling || e.code === 'cancelled' ? 'Cancelled. Sign again to send.' : (e.code ? e.code.replace(/_/g, ' ') + ': ' : '') + (e.message || 'Failed');
    W.cancelling = false;
    render();
  }
}
const addOf = (a, spot, parts, plate) => ({model: a.model, spot, record: a.police || a.standout || a.policeSpec ? 'donor' : 'auto',
  ...(a.police ? {police: true} : {}), ...(a.variant ? {variant: a.variant} : {}), ...(a.policeSpec ? {policeSpec: true} : {}),
  ...(a.standout ? {standout: a.standout} : {}), ...(Object.keys(parts).length ? {mods: parts} : {}), ...(plate ? {plate} : {})});
async function garageEdit(keeps) {
  const ed = {mods: [], names: [], plates: [], remove: [], add: [], shared: []}, give = [];
  const free = (D.S.garage?.spots || []).filter(s => s.free && !s.ambient && !s.experimental).map(s => s.id);
  for (const x of D.S.garage?.vehicles || []) {
    const all = {...D.sent(x.guid), ...(keeps[x.guid] || {})};
    if (!Object.keys(all).length) continue;
    if (all._remove) { ed.remove.push('guid:' + x.guid); continue; }
    if (x._giveOf) { if (all._give) give.push(all._give.pid); continue; }
    const parts = realKeys(all);
    if (x._addOf) { if (all._add && !all._remove) {
        if (all._add.shared) ed.shared.push({car: all._add.shared, spot: all._add.spot, ...(all._plate ? {plate: all._plate} : {})});
        else ed.add.push(addOf(all._add, all._add.spot, parts, all._plate)); } continue; }
    if (all._replace) {
      const own = (keeps[x.guid] || {})._replace ? realKeys(keeps[x.guid]) : parts;
      ed.remove.push('guid:' + x.guid);
      ed.add.push(addOf(all._replace, all._replace.spot || x.spotId, own, all._plate));
      continue;
    }
    if (Object.keys(parts).length && x.key) ed.mods.push({key: x.key, set: parts});
    if (all._name) ed.names.push({key: 'guid:' + x.guid, name: all._name});
    if (all._plate && x.key) ed.plates.push({key: x.key, from: x._plate0 ?? '', to: all._plate});
    if (all._dup && x.key) {
      const r = await api('/api/garage/share', {file: D.S.save, key: x.key});
      if (r.refused || !r.cars?.[0]) throw Object.assign(new Error(r.detail || 'This car can’t be copied'), {code: r.refused});
      for (let i = 0; i < (all._dup.n || 1); i++) {
        const spot = all._dup.spot || free.shift();
        if (!spot) throw Object.assign(new Error('No free garage spot for the copy'), {code: 'no_free_spot'});
        ed.shared.push({car: r.cars[0].car, spot, ...(all._dup.plate ? {plate: all._dup.plate} : {})});
      }
    }
  }
  for (const k of Object.keys(ed)) if (!ed[k].length) delete ed[k];
  if (give.length) ed.properties = {give};
  return Object.keys(ed).length ? {...ed, experimental: true} : null;
}
D.writeSent = async () => {
  const st = D.S.st, edit = await garageEdit({});
  if (!edit) return;
  const since = st?.job?.id || 0;
  await api('/api/patch', {slot: D.S.save, selectionId: st.selectionId, garage: edit});
  await waitJob(since);
};
function after() { renderNote(); D.renderTree(); if (cars().length) render(); else close(); }

function open() { const list = cars(); if (!list.length) return; checkSigs(); const i = list.findIndex(x => !isSigned(x.guid)); if (i >= 0) W.page = i;
  el.hidden = false; document.body.classList.add('wo-open'); W.err = ''; render(); }
function close() { if (W.busy) return; if (W.dest) { const r = W.dest.res; W.dest = null; W.pop = null; r(null); } for (const g of Object.keys(W.held)) settle(g); el.hidden = true; document.body.classList.remove('wo-open'); W.err = ''; renderNote(); D.renderTree(); }
el.addEventListener('click', e => {
  if (e.target === el) return close();
  const t = e.target.closest('button'); if (!t || t.disabled) return;
  const w = t.dataset.w;
  if (w === 'close') return close();
  if (w === 'keysyes' || w === 'keysno' || (w === 'xpx' && W.keys)) return W.keys?.(w === 'keysyes' ? 'get' : false);
  if (w === 'keysload') {
    const inp = Object.assign(document.createElement('input'), {type: 'file'});
    inp.onchange = async () => {
      const f = inp.files[0]; if (!f || !W.keys) return;
      const r = await fetch('/api/xbox/keys', {method: 'POST', headers: {'Content-Type': 'application/octet-stream'}, body: f, cache: 'no-store'});
      const j = await r.json().catch(() => ({}));
      if (r.ok && j.keys) return W.keys('loaded');
      W.keyErr = 'That isn’t the key file' + (j.detail ? ': ' + j.detail : '.'); render();
    };
    inp.click(); return;
  }
  if (w === 'xpx') {
    if (W.dest) { const r = W.dest.res; W.dest = null; W.pop = null; return r(null); }
    if (W.busy) { W.cancelling = true; render(); api('/api/cancel', {}).catch(() => {}); }
    return;
  }
  if (w === 'dest') {
    const t0 = t.dataset.t, local = !!D.S.st?.localEdit;
    if (t0 === 'ps5' && !local) {
      const r = W.dest.res; W.dest = null; return r({target: 'ps5'});
    }
    const src = D.S.st?.platform?.source, target = t0 === 'pc' ? (PC_SRC.includes(src) ? src : 'pcport') : t0;
    pickFile(target === 'ps5' ? 'ps5-file' : target).then(handle => { const r = W.dest?.res; W.dest = null; r?.({target, handle}); })
      .catch(e => { if (e.name !== 'AbortError') { W.err = e.message; render(); } });
    return;
  }
  if (w === 'sign') return sign();
  if (w === 'unsign') return unsign();
  if (w === 'cancel') { W.cancelling = true; render(); api('/api/cancel', {}).catch(() => {}); return; }
  if (w === 'up') { W.top = Math.max(0, W.top - (ROWS - 2)); return render(); }
  if (w === 'down') { W.top += W.view.room; return render(); }
  if (w === 'prev' || w === 'next') { W.page += w === 'next' ? 1 : -1; W.top = 0; W.err = ''; return render(); }
  if (t.dataset.x) {
    const id = t.dataset.x, on = !W.crossed.has(id);
    const ids = /\|_(replace|add)$/.test(id) ? W.view.items.filter(it => it.id === id || it.cat !== 'Garage').map(it => it.id) : [id];
    for (const x of ids) if (W.crossed.has(x) !== on) cross(x);
    render();
  }
});
el.addEventListener('change', e => {
  if (e.target.matches('[data-copy]')) { W.copy = e.target.value; W.copyErr = ''; render(); }
  if (e.target.matches('[data-copynew]')) { W.copy = e.target.checked ? nextFree() || '' : ''; render(); }
});
window.addEventListener('keydown', e => { if (e.key === 'Escape' && !el.hidden) close(); });
window.addEventListener('dbsl-workorder', open);
window.addEventListener('dbsl-orders', renderNote);
renderNote();
