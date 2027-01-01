const D = window.DBSL, {esc, api, toast} = D;

const dlg = document.createElement('div');
dlg.className = 'dlg'; dlg.hidden = true;
document.body.append(dlg);
const A = {v: null, act: '', step: 0, q: '', gp: null, model: null, plate: '', type: 'std', cls: '', spot: null};

export function plateErr(p) {
  if (!p) return '';
  if (/^ | $/.test(p)) return 'No space at the start or end';
  const g = p.split(/ +/);
  if (g.length > 2) return 'At most two words';
  if (g.length === 1) return p.length > 8 ? 'At most 8 characters' : p.length < 4 ? 'One word: 4 to 8 characters (or two short words)' : '';
  if (g.some(x => x.length > 3)) return 'Two words: at most 3 characters each';
  if (g.join(' ') === 'BOB RU') return 'That plate is reserved';
  return '';
}
function plateField(id, btn) {
  const i = dlg.querySelector('#' + id), h = document.createElement('span');
  h.className = 'hint'; i.after(h);
  const check = () => { i.value = i.value.toUpperCase().replace(/[^A-Z0-9 ]/g, ''); const e = plateErr(i.value); h.textContent = e; i.classList.toggle('bad', !!e); dlg.querySelector(`[data-a=${btn}]`).disabled = !!e; };
  i.oninput = check; check();
}
const carOf = guid => (D.S.garage?.vehicles || []).find(v => v.guid === guid);
const title = v => esc(v._name.custom || v._name.def);
function show(html) { dlg.innerHTML = `<div class="dlg-card" role="dialog">${html}</div>`; dlg.hidden = false; dlg.querySelector('input, select')?.focus(); }
function hide() { dlg.hidden = true; dlg.innerHTML = ''; A.v = null; }
function addOrder(v, set, clearParts = false) {
  const s = clearParts ? {} : D.staged(v.guid);
  for (const [k, x] of Object.entries(set)) if (x == null) delete s[k]; else s[k] = x;
  if (!clearParts) delete s._remove;
  D.setStaged(v.guid, s); D.renderTree();
  toast('Added to the work order');
  hide();
}
const why = {share_not_parked: 'Only a car parked in a garage spot can be copied or shared.', share_no_record: 'This car has no record to copy yet.',
  share_edition_car: 'Edition cars can’t be copied or shared.', vehicle_active: 'This is the car the game is tracking right now.',
  read_only: 'This car’s record can’t be read, so it can’t be copied.', model_held_back: 'This model is held back (it crashed the game).',
  share_wrong_part: 'This edition car carries parts only its edition build has, so it can’t be copied.',
  share_foreign_row: 'This edition car carries parts only its edition build has, so it can’t be copied.',
  share_unsupported: 'This car holds something a copy can’t carry yet.'};

const spotKey = id => id.split(':')[0];
const openSpots = (guid, own) => D.openSpots(guid, own);
function garages(guid, own) {
  const by = new Map();
  for (const s of openSpots(guid, own)) {
    const k = spotKey(s.id);
    if (!by.has(k)) by.set(k, {id: k, label: s.label, open: []});
    if (s.open) by.get(k).open.push(s.id);
  }
  return [...by.values()].sort((a, b) => (b.open.length > 0) - (a.open.length > 0) || a.label.localeCompare(b.label));
}
function pickerHtml(list) {
  if (!list.some(x => x.open.length)) return '<p class="err">Every garage is full. Remove a car first.</p>';
  if (!list.some(x => x.id === A.gp && x.open.length)) A.gp = list.find(x => x.open.length).id;
  return `<div class="gp">${list.map(x => `<button class="gp-b${x.id === A.gp ? ' on' : ''}" data-gp="${x.id}"${x.open.length ? '' : ' disabled'}>
    <b>${esc(x.label)}</b><span>${x.open.length ? `${x.open.length} empty space${x.open.length > 1 ? 's' : ''}` : 'Full'}</span></button>`).join('')}</div>`;
}
const pickedSpot = (guid, own) => garages(guid, own).find(x => x.id === A.gp)?.open[0] || null;

function rename(v) {
  const names = D.S.garage.appNames || [], s = D.staged(v.guid), snt = D.sent(v.guid);
  const cur = s._name || snt._name || v.nameWords || ['00000000', '00000000'];
  const plate = (s._plate ?? snt._plate ?? v.plate ?? '').replace(/\s+/g, ' ').trim();
  const opt = (list, sel) => `<option value="00000000">—</option>` + names.filter(n => n.list === list)
    .sort((a, b) => a.text.localeCompare(b.text)).map(n => `<option value="${n.hash}"${n.hash === sel ? ' selected' : ''}>${esc(n.text)}</option>`).join('');
  const fresh = v._rep || v._addOf, plateOk = v.plateEdit || fresh;
  show(`<h3>Rename</h3>${fresh ? `<p class="dim">The new ${esc(v.label)} takes a plate now; its phone name can be set once it’s in the save.</p>` : `<p class="dim">${esc(v._name.def)} · the name the phone’s vehicle app shows</p>
    <div class="dlg-row"><select id="nm1">${opt('first', cur[0])}</select><select id="nm2">${opt('last', cur[1])}</select></div>
    <p class="dlg-preview" id="nm-prev"></p>`}
    <label class="dlg-l">Plate${plateOk ? '' : ` <span class="dim">· can’t be changed on this car</span>`}
      <input id="nm-plate" maxlength="8" value="${esc(plate)}" autocomplete="off" spellcheck="false"${plateOk ? '' : ' disabled'}></label>
    <div class="dlg-btns"><button data-a="cancel">Cancel</button><button class="primary" data-a="rename">Add to work order</button></div>`);
  const prev = () => { const t = [dlg.querySelector('#nm1'), dlg.querySelector('#nm2')].map(x => x.selectedOptions[0]).filter(o => o.value !== '00000000').map(o => o.text).join(' ');
    dlg.querySelector('#nm-prev').innerHTML = t ? `${esc(t)} <span class="dim">(${esc(v._name.def)})</span>` : esc(v._name.def); };
  if (!fresh) { dlg.querySelector('#nm1').onchange = dlg.querySelector('#nm2').onchange = prev; prev(); }
  if (plateOk) plateField('nm-plate', 'rename');
}
function doRename(v) {
  const p = dlg.querySelector('#nm-plate').value.trim().replace(/\s+/g, ' '), base = D.sent(v.guid);
  const fresh = v._rep || v._addOf;
  const w = fresh ? null : [dlg.querySelector('#nm1').value, dlg.querySelector('#nm2').value], nameWas = base._name || v.nameWords;
  const plateWas = (fresh ? base._plate ?? '' : base._plate ?? v._plate0 ?? '').replace(/\s+/g, ' ').trim();
  const set = {_name: !w || w.join() === (nameWas || []).join() ? null : w, _plate: !(v.plateEdit || fresh) || !p || p === plateWas ? null : p};
  if (set._name == null && set._plate == null) { hide(); return; }
  addOrder(v, set);
}

const ownSpot = v => v._addOf?.spot || v._rep?.spot || (v.where === 'garage' && v.spotId && !v.spotId.includes(':ambient') ? v.spotId : null);
const TYPES = [['std', 'Cars'], ['police', 'Police & emergency'], ['standout', 'Standouts'], ['special', 'Other vehicles']];
function pickList() {
  const G = D.S.garage, cat = Object.fromEntries((G.catalogue || []).map(m => [m.model, m])), P = D.PICS;
  const carPic = m => { const k = P?.state === 'ok' && P.models[m]; return k ? P.dir + k + '-320.webp' : ''; };
  const ok = m => cat[m] && !cat[m].edition && !cat[m].crashWarn;
  const out = {std: [], police: [], standout: [], special: []};
  for (const m of G.catalogue || []) if (ok(m.model)) (m.tag === 'garage_seen' ? out.std : out.special)
    .push({id: 'm' + m.model, model: m.model, label: m.label, cls: m.class || 'Other', pic: carPic(m.model), note: m.tag === 'garage_seen' ? '' : 'Untested'});
  for (const x of G.policeLooks || []) if (ok(x.model)) out.police.push({id: 'p' + x.id + (x.variant || '') + (x.policeSpec ? 's' : ''), model: x.model, label: x.label,
    cls: x.modelLabel || cat[x.model].class, pic: carPic(x.model), ...(x.policeSpec ? {policeSpec: true} : {police: true, ...(x.variant ? {variant: x.variant} : {})})});
  for (const x of G.standouts || []) if (ok(x.model) && !x.crashWarn) out.standout.push({id: 's' + x.model + x.preset, model: x.model, label: x.name,
    cls: cat[x.model].class || 'Other', pic: x.image ? 'art/standouts/' + x.image : carPic(x.model), standout: x.preset, note: x.oversized ? 'Oversized' : ''});
  return out;
}
function picker(head, sub) {
  const all = pickList(), q = A.q.toLowerCase();
  if (!all[A.type].length) A.type = 'std';
  const inType = all[A.type], classes = [...new Set(inType.map(x => x.cls))].sort();
  if (A.cls && !classes.includes(A.cls)) A.cls = '';
  const list = inType.filter(x => (!A.cls || x.cls === A.cls) && (!q || `${x.label} ${x.cls}`.toLowerCase().includes(q)))
    .sort((a, b) => a.label.localeCompare(b.label));
  A.list = list;
  show(`<h3>${head}</h3>${sub ? `<p class="dim">${sub}</p>` : ''}
    <div class="pk-types">${TYPES.map(([k, l]) => `<button class="pk-t${A.type === k ? ' on' : ''}" data-type="${k}"${all[k].length ? '' : ' disabled'}>${l}<span>${all[k].length}</span></button>`).join('')}</div>
    <div class="pk-cls"><button class="chip-s${A.cls ? '' : ' on'}" data-cls="">All</button>${classes.map(c => `<button class="chip-s${A.cls === c ? ' on' : ''}" data-cls="${esc(c)}">${esc(c)}</button>`).join('')}</div>
    <input class="find" id="rp-q" type="search" placeholder="Search" value="${esc(A.q)}">
    <div class="rp-grid">${list.map((x, i) => `<button class="rp" data-pick="${i}">${x.pic ? `<img src="${esc(x.pic)}" alt="" loading="lazy">` : '<span class="nopic"></span>'}<b>${esc(x.label)}</b><span>${esc(x.cls)}${x.note ? ' · ' + esc(x.note) : ''}</span></button>`).join('') || '<p class="dim">Nothing matches</p>'}</div>
    <div class="dlg-btns">${A.act === 'add' ? '<button data-a="import" class="left">Import a code or file…</button>' : ''}<button data-a="cancel">Cancel</button></div>`);
  const i = dlg.querySelector('#rp-q');
  i.oninput = () => { A.q = i.value; ACTS[A.act](A.v); const j = dlg.querySelector('#rp-q'); j.focus(); j.setSelectionRange(A.q.length, A.q.length); };
}
const picked = x => ({model: x.model, label: x.label, ...['police', 'variant', 'policeSpec', 'standout'].reduce((o, k) => (x[k] ? {...o, [k]: x[k]} : o), {})});

function addCar() {
  const s = D.openSpots().find(x => x.id === A.spot);
  picker(`Add a car`, `${esc(s?.label || 'Garage')} · space ${(s?.index ?? 0) + 1}`);
}
function doAdd(x) {
  const key = D.ADD + A.spot;
  D.setStaged(key, {_add: {...picked(x), spot: A.spot}}); D.renderTree(); D.selectCar(key);
  toast('Added to the work order'); hide();
}

// IMPORT: a pasted code (SGV2, the short one Save Garage and the game menu use; SGV1 too) or a vehicle file
const importWhy = {share_checksum: 'A character is missing or wrong. Copy the whole code again.', share_not_code: 'That is not a vehicle code. It starts with SGV2-.',
  share_outfit_code: 'That is an outfit code, not a vehicle.', share_version: 'This code was made by a newer version.', share_empty: 'Paste a code first.',
  share_too_long: 'That is too long to be a vehicle code.', share_base_changed: 'This code was made from a build this version doesn’t have.',
  share_unknown_model: 'This vehicle isn’t known here.', model_held_back: why.model_held_back, share_edition_missing: 'This save doesn’t have that car’s edition.',
  share_tracker: 'This code carries a tracker, so it can’t be added.'};
const importSay = r => importWhy[r.refused] || 'This code can’t be added.';
function importCars() {
  show(`<h3>Import a car</h3><p class="dim">Paste a Save Garage or DB Stance Lab code.</p>
    <textarea class="code" id="imp-code" rows="4" spellcheck="false" autocomplete="off" placeholder="SGV2-…"></textarea>
    <p class="err" id="imp-err" hidden></p>
    <div class="dlg-btns"><button data-a="import-file" class="left">Use a file…</button><button data-a="cancel">Cancel</button><button class="primary" data-a="import-code">Add to work order</button></div>`);
  dlg.querySelector('#imp-code').focus();
}
async function importCode() {
  const err = dlg.querySelector('#imp-err'), code = dlg.querySelector('#imp-code').value;
  const say = t => { err.textContent = t; err.hidden = false; };
  err.hidden = true;
  if (!code.trim()) return say(importWhy.share_empty);
  try {
    const r = await api('/api/garage/import', {file: D.S.save, code});
    if (r.refused) return say(importSay(r));
    const c = r.cars[0];
    if (c.refused) return say(importSay(c));
    const no = placeCars([{...c.car, label: c.check?.label}]);
    if (no) say(no);
    else if (c.check?.leftOut) toast(`Added to the work order. ${c.check.leftOut} part${c.check.leftOut > 1 ? 's' : ''} from another car left out`);
  } catch (e) { say(e.message); }
}
function importFile() {
  const inp = document.createElement('input');
  inp.type = 'file'; inp.accept = '.json,.sgvehicle.json';
  inp.onchange = async () => {
    let cars;
    try { const j = JSON.parse(await inp.files[0].text()); cars = j?.format === 'save-garage-vehicles' ? j.vehicles : null; } catch { cars = null; }
    if (!Array.isArray(cars) || !cars.length) return toast('Not a vehicle file');
    const no = placeCars(cars); if (no) toast(no);
  };
  inp.click();
}
// puts shared cars in empty spaces as work orders; returns why not
function placeCars(cars) {
  const cat = Object.fromEntries((D.S.garage.catalogue || []).map(m => [m.model, m]));
  const taken = new Set(D.S.garage.vehicles.map(x => { const st = D.staged(x.guid); return st._add?.spot; }).filter(Boolean));
  const removing = D.S.garage.vehicles.filter(x => D.staged(x.guid)._remove && !x._addOf && x.spotId && !x.spotId.includes(':ambient') && !taken.has(x.spotId)).map(x => x.spotId);
  const open = D.openSpots().filter(x => x.open).map(x => x.id);
  const spots = [...new Set([A.spot, ...open, ...removing].filter(Boolean))];
  if (cars.length > spots.length) return spots.length ? `${cars.length} cars, ${spots.length} spaces: remove more cars first` : 'Every garage is full. Remove a car first.';
  cars.forEach((c, i) => D.setStaged(D.ADD + spots[i], {_add: {model: c.model, label: c.label || cat[c.model]?.label || c.model, shared: (({label, note, ...car}) => car)(c), spot: spots[i]}}));
  D.renderTree(); toast(`${cars.length} car${cars.length > 1 ? 's' : ''} added to the work order`); hide();
  return '';
}

function replace(v) {
  if (A.model) return replaceWhere(v);
  picker(`Replace ${title(v)}`, ownSpot(v) || v._addOf ? '' : 'Pick the new car, then its garage.');
}

function replaceWhere(v) {
  const m = A.model, list = garages(v.guid, '_replace');
  show(`<h3>Replace ${title(v)} with ${esc(m.label)}</h3><p class="dim">This car isn’t in a garage spot. Pick the garage for the ${esc(m.label)}.</p>
    ${pickerHtml(list)}
    <div class="dlg-btns"><button data-a="back">Back</button><button class="primary" data-a="replace"${list.some(x => x.open.length) ? '' : ' disabled'}>Replace</button></div>`);
}
function doReplace(v, spot) {
  const m = A.model, guid = v.guid;
  if (v._addOf) addOrder(v, {_add: {...picked(m), spot: v._addOf.spot}}, true);
  else addOrder(v, {_replace: {...picked(m), ...(spot ? {spot} : {})}}, true);
  D.selectCar(guid);
}

async function duplicate(v) {
  if (!A.checked) {
    show(`<h3>Duplicate ${title(v)}</h3><p class="dim">Checking the car…</p>`);
    try { const r = await api('/api/garage/share', {file: D.S.save, key: v.key}); if (r.refused) throw new Error(why[r.refused] || r.refused); }
    catch (e) { if (A.v === v) show(`<h3>Duplicate ${title(v)}</h3><p class="err">${esc(e.message)}</p><div class="dlg-btns"><button data-a="cancel">Close</button></div>`); return; }
    if (A.v !== v) return;
    A.checked = true; A.plate = (v.plate || '').replace(/\s+/g, ' ').trim();
  }
  const list = garages(v.guid, '_dup'), ok = list.some(x => x.open.length);
  show(`<h3>Duplicate ${title(v)}</h3><p class="dim">An exact copy of the car as it is in the save. Pick its garage.</p>
    ${pickerHtml(list)}
    ${ok ? `<label class="dlg-l">Plate of the copy<input id="dp-plate" maxlength="8" value="${esc(A.plate)}" autocomplete="off" spellcheck="false"></label>` : ''}
    <div class="dlg-btns"><button data-a="cancel">Cancel</button>${ok ? '<button class="primary" data-a="duplicate">Add to work order</button>' : ''}</div>`);
  if (ok) { plateField('dp-plate', 'duplicate'); dlg.querySelector('#dp-plate').addEventListener('input', e => { A.plate = e.target.value; }); }
}

function remove(v) {
  show(`<h3>Remove ${title(v)}?</h3><p class="dim">${esc(v._name.def)}${v.plate ? ' · ' + esc(v.plate) : ''} · ${esc(v._where || '')}</p>
    <p>The car and everything on it leaves the garage now. This can’t be undone here.</p>
    <div class="dlg-btns"><button data-a="cancel">Keep it</button><button class="danger" data-a="remove">${A.step ? 'Click again to confirm' : 'Remove'}</button></div>`);
}

async function share(v) {
  show(`<h3>Share ${title(v)}</h3><p class="dim">Making the code…</p>`);
  try {
    const r = await api('/api/garage/share', {file: D.S.save, key: v.key});
    if (r.refused) throw new Error(why[r.refused] || r.refused);
    const c = r.cars?.[0];
    A.file = r.file; A.ext = r.fileExt || '.sgvehicle.json';
    show(`<h3>Share ${title(v)}</h3><p class="dim">DB Stance Lab, Save Garage and the game menu can all read this code.${Object.keys(D.staged(v.guid)).length ? ' Changes still in the work order aren’t in it yet.' : ''}</p>
      <textarea class="code" readonly rows="4">${esc(c.code)}</textarea>
      <div class="dlg-btns"><button data-a="cancel">Close</button><button data-a="file">Save file</button><button class="primary" data-a="copy">Copy code</button></div>`);
  } catch (e) { show(`<h3>Share ${title(v)}</h3><p class="err">${esc(e.message)}</p><div class="dlg-btns"><button data-a="cancel">Close</button></div>`); }
}

// REMOVE: no work order. On the second click the car leaves the garage, its space is empty at once, and the save is
// written; a PS5 save gets it with the next send
async function removeNow(v) {
  D.setStaged(v.guid, {_remove: true}); D.markSent([v.guid]); D.selectCar(null); D.renderTree(); hide();
  try { await D.writeSent(); toast(D.S.st?.localEdit ? 'Removed from the save' : 'Removed. The PS5 gets it with your next send'); }
  catch (e) { toast('Removed here, but the save could not be written: ' + (e.message || e)); }
}
const ACTS = {rename, replace, duplicate, remove, share, add: addCar};
function start(act) {
  const v = carOf(D.S.sel);
  if (!v) return;
  if (D.sent(v.guid)._remove) return toast('This car was removed');
  if ((v._rep || v._addOf) && (act === 'duplicate' || act === 'share')) return toast(`The ${v.label} isn’t in the save yet`);
  if (v._addOf && act === 'remove' && !D.sent(v.guid)._add) { D.setStaged(v.guid, {}); D.selectCar(null); D.renderTree(); return toast('Taken off the work order'); }
  if ((act === 'duplicate' || act === 'share') && !v.shareable) return toast(why[v.shareWhy] || 'This car can’t be copied');
  A.v = v; A.act = act; A.step = 0; A.q = ''; A.model = null; A.checked = false; A.gp = null; A.cls = '';
  ACTS[act](v);
}
dlg.addEventListener('click', e => {
  if (e.target === dlg) return hide();
  const b = e.target.closest('button'); if (!b) return;
  const v = A.v, a = b.dataset.a;
  if (a === 'cancel') return hide();
  if (a === 'give') { const p = D.S.garage.properties.find(x => x.id === A.pid); D.setStaged(D.GIVE + p.id, {_give: {pid: p.id, label: p.label}}); D.renderTree(); toast('Added to the work order'); return hide(); }
  if (a === 'import') return importCars();
  if (a === 'import-code') return importCode();
  if (a === 'import-file') return importFile();
  if (a === 'rename') return doRename(v);
  if (b.dataset.gp) { A.gp = b.dataset.gp; return A.act === 'duplicate' ? duplicate(v) : replaceWhere(v); }
  if (a === 'back') { A.model = null; return replace(v); }
  if (a === 'replace') return doReplace(v, pickedSpot(v.guid, '_replace'));
  if (a === 'duplicate') { const p = dlg.querySelector('#dp-plate').value.trim().replace(/\s+/g, ' '), spot = pickedSpot(v.guid, '_dup');
    if (!spot) return; return addOrder(v, {_dup: {n: 1, plate: p || null, spot}}); }
  if (a === 'remove') { if (!A.step) { A.step = 1; return remove(v); } return removeNow(v); }
  if (b.dataset.type) { A.type = b.dataset.type; A.cls = ''; return ACTS[A.act](v); }
  if ('cls' in b.dataset) { A.cls = b.dataset.cls; return ACTS[A.act](v); }
  if (b.dataset.pick) { const x = A.list[+b.dataset.pick]; if (A.act === 'add') return doAdd(x); A.model = x; const s = ownSpot(v); return s ? doReplace(v, s) : replaceWhere(v); }
  if (a === 'copy') { const t = dlg.querySelector('.code'); navigator.clipboard?.writeText(t.value).then(() => toast('Code copied'), () => { t.select(); document.execCommand('copy'); toast('Code copied'); }); return; }
  if (a === 'file') { const u = URL.createObjectURL(new Blob([A.file], {type: 'application/json'})), l = document.createElement('a');
    l.href = u; l.download = (v._name.custom || v._name.def).replace(/[^\w' -]+/g, '') + A.ext; l.click(); setTimeout(() => URL.revokeObjectURL(u), 2000); }
});
window.addEventListener('keydown', e => { if (e.key === 'Escape' && !dlg.hidden) hide(); });
window.addEventListener('dbsl-action', e => { if (e.detail === 'import') { A.spot = null; return importCars(); } start(e.detail); });
function giveGarage() {
  const p = (D.S.garage.properties || []).find(x => x.id === A.pid); if (!p) return;
  const ab = D.garageAbout(p), sells = p.kind === 'garage' && !p.storyGiven, n = (D.S.garage.plannedSpots || []).filter(s => s.property === p.id && !s.ambient).length;
  show(`<h3>Add ${esc(p.label)}</h3><p class="dim">${esc(ab.where ? ab.where + ' · ' : '')}${esc(ab.what)} · ${n ? `${n} space${n > 1 ? 's' : ''}` : 'no garage spaces (story parking only)'}</p>
    ${sells ? '' : `<div class="warn"><b>This garage can’t be bought in the game.</b> Adding it may cause unknown glitches and issues. Keep a backup of this save.</div>`}
    <div class="dlg-btns"><button data-a="cancel">Cancel</button><button class="${sells ? 'primary' : 'danger'}" data-a="give">${sells ? 'Add to work order' : 'Add anyway'}</button></div>`);
}
window.addEventListener('dbsl-give', e => { Object.assign(A, {v: {guid: null}, act: 'give', pid: e.detail}); giveGarage(); });
window.addEventListener('dbsl-add', e => { Object.assign(A, {v: {guid: null}, act: 'add', q: '', cls: '', spot: e.detail}); addCar(); });
