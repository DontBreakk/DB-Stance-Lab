'use strict';

const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
async function api(path, body) {
  const r = await fetch(path, body === undefined ? {cache: 'no-store'} :
    {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body), cache: 'no-store'});
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw Object.assign(new Error(j.detail || j.error || r.statusText), {code: j.error});
  return j;
}
function toast(msg) { const t = $('#toast'); t.textContent = msg; t.hidden = false; clearTimeout(toast.t); toast.t = setTimeout(() => t.hidden = true, 2600); }

const S = {st: null, triedLast: false, discovered: null, err: '', save: null, garage: null, garageFor: null, sel: null, showAuto: false, filter: ''};
const AUTOSAVE = 'sdimg_sce_sdmemory';
const slotLabel = f => f === AUTOSAVE ? 'Autosave' : 'Slot ' + (parseInt(f.slice(-4), 10) + 1);
const saveKey = () => 'dbsl.save.' + (S.st?.draftSession || 'none');
const woKey = () => 'dbsl.wo.' + (S.st?.draftSession || 'none') + '.' + (S.save || '');
const woAll = () => { let j; try { j = JSON.parse(localStorage.getItem(woKey()) || '{}'); } catch { j = {}; } return j.orders ? j : {orders: j, sent: {}}; };
const woSave = j => { localStorage.setItem(woKey(), JSON.stringify(j)); renderWoChip(); };
const staged = guid => ({...(woAll().orders[guid] || {})});
function setStaged(guid, s) { const j = woAll(); if (Object.keys(s).length) j.orders[guid] = s; else delete j.orders[guid]; woSave(j); }
const sent = guid => ({...(woAll().sent[guid] || {})});
function markSent(guids) { const j = woAll(); for (const g of guids) { const o = j.orders[g] || {}, was = j.sent[g] || {};
  // a replaced car starts from stock: the old car's parts don't carry over (its name and plate do)
  const keep = o._replace ? Object.fromEntries(Object.entries(was).filter(([k]) => k === '_name' || k === '_plate')) : was;
  j.sent[g] = {...keep, ...o}; delete j.orders[g]; } woSave(j); }
const orders = () => woAll().orders;
function renderWoChip() { window.dispatchEvent(new CustomEvent('dbsl-orders')); }

async function poll() {
  try { S.st = await api('/api/state'); } catch { S.st = null; }
  const st = S.st;
  if (st) {
    if (!S.triedLast && st.garlic?.signedIn && !st.console) {
      S.triedLast = true; S.lastTrying = true;
      api('/api/console/last', {}).catch(() => {}).finally(() => { S.lastTrying = false; });
    }
    S.save = localStorage.getItem(saveKey());
    if (S.save && !(st.slots || []).some(s => s.file === S.save)) S.save = null;
    const slot = (st.slots || []).find(s => s.file === S.save);
    if (slot && slot.decrypt === 'waiting' && !S.decrypting) {
      S.decrypting = true;
      api('/api/decrypt-slot', {file: slot.file, selectionId: st.selectionId}).catch(e => S.err = e.message).finally(() => S.decrypting = false);
    }
    if (slot && !slot.decrypt && S.garageFor !== slot.file + st.selectionId) loadGarage(slot.file);
  }
  renderChips(); renderWizard(); renderWoChip();
  setTimeout(poll, 1200);
}

function chip(id, cls, v) { const c = $('#chip-' + id); c.className = 'chip ' + cls; $('#v-' + id).textContent = v; }
function renderChips() {
  const st = S.st;
  if (!st) { chip('account', 'bad', 'Engine not running'); chip('device', '', '—'); chip('save', '', '—'); return; }
  const g = st.garlic || {};
  chip('account', g.signedIn ? 'ok' : 'warn', g.signedIn ? (g.username || 'Signed in') : 'Sign in');
  const c = st.console, src = st.xboxCloudSession ? 'xbox' : st.localEdit ? st.platform?.source || 'ps5' : 'ps5';
  $('#chip-device .k').textContent = PLAT[src] || 'PS5';
  if (st.xboxCloudSession) chip('device', 'ok', st.xboxCloud?.identity?.gamertag || 'Xbox cloud');
  else if (st.localEdit) chip('device', 'ok', 'Save file');
  else chip('device', c ? (st.paired ? 'ok' : 'warn') : 'bad', c ? (c.name || c.host) + (st.paired ? '' : ' · not paired') : 'No PS5');
  const slot = (st.slots || []).find(s => s.file === S.save);
  renderSlotPick();
  chip('save', slot ? (slot.decrypt ? 'warn' : 'ok') : 'bad', slot ? `${slotLabel(slot.file)} · ${slot.subtitle || ''}` : (st.hasSession ? 'Pick a save' : 'No save'));
}

// The save slot picker on the home screen, beside the Garage title (owner, 20 Dec 2026).
function renderSlotPick() {
  const sel = $('#slot-pick'), st = S.st, list = (st?.slots || []).filter(s => s.file !== AUTOSAVE || s.file === S.save || S.showAuto);
  sel.hidden = list.length < 2;
  if (sel.hidden) return;
  const html = list.map(s => `<option value="${esc(s.file)}"${s.file === S.save ? ' selected' : ''}>${esc(slotLabel(s.file))}${s.subtitle ? ' · ' + esc(s.subtitle) : ''}${s.modified ? ' · edited' : ''}</option>`).join('');
  if (sel.dataset.html !== html) { sel.innerHTML = html; sel.dataset.html = html; }
  sel.value = S.save || '';
}
function openSlot(file) {
  localStorage.setItem(saveKey(), file); S.save = file; S.sel = null; S.garage = null; S.garageFor = null;
  renderTree(); renderChips();
}
$('#slot-pick').addEventListener('change', e => { if (e.target.value && e.target.value !== S.save) openSlot(e.target.value); });

function stepNow() {
  const st = S.st; if (!st) return -1;
  if (st.localEdit) return S.save ? 4 : 3;
  if (!st.garlic?.signedIn) return 0;
  if (!st.console || !st.paired) return 1;
  if (!st.hasSession) return 2;
  if (!S.save) return 3;
  return 4;
}
function jobLine(kinds) {
  const j = S.st?.job;
  if (!j || !kinds.includes(j.kind)) return '';
  const p = j.progress && j.progress.total ? Math.round(100 * j.progress.files / j.progress.total) : null;
  const words = {pair_waiting_console: 'WAITING FOR THE PS5: SETTINGS > SYSTEM > DATA TRANSFER', pair_reading: 'READING THE PS5...',
    need_power: 'PRESS THE PS5 POWER BUTTON ONCE, BRIEFLY', connecting: 'CONNECTING...', choose_account: 'MORE THAN ONE GTA VI SAVE ON THIS PS5. PICK ONE:', downloading: 'DOWNLOADING...', decrypting: 'DECRYPTING...'};
  const txt = j.error ? (j.error.detail || j.error.code || 'FAILED') : (words[j.stage] || j.hint || j.stage || j.status);
  return `${p != null ? `<div class="t-bar"><i style="width:${p}%"></i></div>` : ''}<div class="t-sub${j.error ? ' t-err' : ''}">${esc(String(txt).toUpperCase())}</div>`;
}
// Several PS5 accounts, or one account's GTA VI copies from two store regions, have a save: the download waits for one.
const REGION = {americas: 'AMERICAS', europe: 'EUROPE AND AUSTRALIA', japan: 'JAPAN', asia: 'ASIA', korea: 'KOREA'};
function acctHtml(j) {
  if (j.stage !== 'choose_account' || !j.accounts?.length) return '';
  const copies = new Set(j.accounts.map(a => a.title)).size > 1;
  const when = t => t ? new Date(t).toLocaleString([], {dateStyle: 'medium', timeStyle: 'short'}).toUpperCase() : '';
  return `<div class="t-list">${j.accounts.map(a =>
    `<button class="t-pick" data-owner="${esc(a.id)}"${a.title ? ` data-title="${esc(a.title)}"` : ''}${S.acct ? ' disabled' : ''}><span>${esc(String(a.name || a.id).toUpperCase())}${copies
      ? ' · GTA VI ' + esc(REGION[a.region] || a.title || '') : ''}</span><span>${esc(when(a.savedAt))}</span></button>`).join('')}</div>`;
}
const HIST = {at: 0, list: null};
function history() {
  if (Date.now() - HIST.at > 15000) { HIST.at = Date.now(); api('/api/local-history').then(r => { HIST.list = r; renderWizard(); }).catch(() => {}); }
  return HIST.list;
}
const histName = id => { const m = /^(\d{4})(\d\d)(\d\d)-(\d\d)(\d\d)/.exec(id); return m ? new Date(+m[1], m[2] - 1, +m[3], +m[4], +m[5]).toLocaleString([], {dateStyle: 'medium', timeStyle: 'short'}) : id; };
function histHtml(cur) {
  const h = history();
  if (!h?.sessions?.length) return '';
  return `<div class="t-list">${h.sessions.slice(0, 6).map(id => `<button class="t-pick${id === cur ? ' on' : ''}" data-do="hist" data-session="${esc(id)}">
    <span>${esc(histName(id).toUpperCase())}</span><span>${h.sent?.includes(id) ? 'SENT' : ''}${id === cur ? ' LOADED' : ''}</span></button>`).join('')}</div>`;
}
function bootLines() {
  const st = S.st, L = [];
  const busy = st.job && st.job.status === 'running', local = !!st.localEdit, g = st.garlic || {};
  const wait = text => ({tag: 'WAIT', text});
  const w = THUMBS_AT, m = MP.st, md = m?.download || {};
  if (!m) L.push(wait('MODEL PACK'));
  else if (!m.available && md.state === 'running') L.push({tag: 'RUNNING', text: `DOWNLOADING CAR MODELS${md.total ? ' · ' + Math.floor(md.done * 100 / md.total) + '%' : ''}`,
    sub: `${md.total ? `<div class="t-bar"><i style="width:${(md.done * 100 / md.total).toFixed(1)}%"></i></div>` : ''}<div class="t-sub">${md.total ? `${mb(md.done)} / ${mb(md.total)} MB. ` : ''}${md.waiting ? 'CONNECTION LOST, TRYING AGAIN. ' : ''}ONCE ONLY. KEEP STANCE LAB OPEN.</div>
    <div class="t-row"><button class="t-link" data-do="mdlstop">PAUSE</button></div>`});
  else if (!m.available && md.state === 'checking') L.push({tag: 'RUNNING', text: `CHECKING CAR MODELS${md.total ? ' · ' + Math.floor(md.done * 100 / md.total) + '%' : ''}`});
  else if (!m.available) L.push({tag: 'ATTN', text: md.done && md.state !== 'error' ? `CAR MODELS PAUSED${md.total ? ' · ' + Math.floor(md.done * 100 / md.total) + '%' : ''}` : m.old ? 'NEW CAR MODELS REQUIRED' : 'CAR MODELS REQUIRED', sub: `<div class="t-sub">${m.old ? 'YOUR MODELS.ZIP IS FROM AN OLDER VERSION. THE NEW ONE REPLACES IT. ' : ''}ABOUT 1 GB, ONCE. STANCE LAB DOWNLOADS IT AND PUTS IT IN PLACE.</div>
    ${md.state === 'error' ? `<div class="t-sub t-err">${esc(MP_ERR[md.error] || 'THE DOWNLOAD FAILED.')}${md.detail ? ' ' + esc(md.detail.toUpperCase()) : ''}</div>` : ''}
    ${md.state !== 'error' ? '' : `<div class="t-sub">OR DOWNLOAD MODELS.ZIP IN THE BROWSER, MOVE IT TO ${esc(m.target.replace(/[^\\/]+$/, ''))} AND CHECK AGAIN.</div>
    <div class="t-row t-url"><input data-models-url type="url" spellcheck="false" aria-label="Model pack link" placeholder="HTTPS://…/MODELS.ZIP" value="${esc(mpUrl())}"></div>`}
    <div class="t-row"><button class="t-link" data-do="mdl">> ${md.state === 'error' ? 'TRY AGAIN' : md.done ? 'CONTINUE' : 'DOWNLOAD'}</button>${md.state === 'error' ? '<button class="t-link" data-do="mdlopen">OPEN THE LINK IN THE BROWSER</button><button class="t-link" data-do="mdlcheck">CHECK AGAIN</button>' : ''}</div>`});
  else L.push(!w.total ? wait('CACHING WHEEL AND TIRE PICTURES') : w.done < w.total ? {tag: 'RUNNING', text: `CACHING WHEEL AND TIRE PICTURES ${w.done}/${w.total}`} : {tag: 'OK', text: `WHEEL AND TIRE PICTURES CACHED · ${w.total}`});
  if (local) L.push({tag: 'SKIP', text: 'GARLIC SAVES CONNECTION · LOCAL FILE MODE'});
  else if (g.signedIn) L.push({tag: 'OK', text: `GARLIC SAVES CONNECTION · ${(g.username || 'SIGNED IN').toUpperCase()}`});
  else {
    const si = g.signin || {};
    L.push({tag: 'ATTN', text: 'GARLIC SAVES CONNECTION', sub: `<div class="t-sub">SIGN IN ONCE. STANCE LAB KEEPS IT ON THIS COMPUTER.</div>
      ${si.code ? `<div class="t-code">${esc(si.code)}</div><div class="t-sub">ENTER THIS CODE AT GARLICSAVES${si.link ? ` <button class="t-btn" data-open="${esc(si.link)}">OPEN PAGE</button>` : ''}</div>` : ''}
      <div class="t-row"><button class="t-btn" data-do="signin" ${si.status === 'waiting' || si.status === 'running' ? 'disabled' : ''}>${si.code ? 'WAITING...' : '> SIGN IN'}</button></div>${XROW}`});
  }
  const c = st.console;
  if (local) L.push({tag: 'SKIP', text: 'CONSOLE MOUNTING · LOCAL FILE MODE'});
  else if (!g.signedIn) L.push(wait('CONSOLE MOUNTING'));
  else if (c && st.paired) L.push({tag: 'OK', text: `CONSOLE MOUNTED · ${(c.name || c.host).toUpperCase()}`});
  else if (S.discovering || S.lastTrying || (st.job?.kind === 'pair' && busy)) L.push({tag: 'RUNNING', text: 'CONSOLE MOUNTING', sub: jobLine(['pair'])});
  else if (c) L.push({tag: 'ATTN', text: `CONSOLE NOT PAIRED · ${(c.name || c.host).toUpperCase()}`, sub: `<div class="t-sub">ONCE PER CONSOLE. KEEP THE PS5 ON, ON THIS NETWORK.</div>${jobLine(['pair'])}
      <div class="t-row"><button class="t-btn" data-do="pair">> PAIR</button><button class="t-btn" data-do="other">ANOTHER PS5</button></div>${XROW}`});
  else {
    const list = S.discovered;
    L.push({tag: 'ATTN', text: 'CONSOLE COULD NOT BE FOUND', sub: `<div class="t-sub">TURN THE PS5 ON, ON THE SAME NETWORK AS THIS COMPUTER. STILL MISSING? RESTART IT (PS BUTTON > POWER > RESTART PS5), WAIT FOR THE HOME SCREEN, SEARCH AGAIN.</div>
      ${list?.length ? `<div class="t-list">${list.map(x => `<button class="t-pick" data-host="${esc(x.host)}"><span>${esc((x.name || x.host).toUpperCase())}</span><span>${esc(x.host)}</span></button>`).join('')}</div>` : list ? '<div class="t-sub t-err">NO PS5 ANSWERED.</div>' : ''}
      <div class="t-row"><button class="t-btn" data-do="discover">> SEARCH</button><input class="t-in" id="ip" placeholder="OR IP ADDRESS" size="15"><button class="t-btn" data-do="ip">USE IP</button></div>${XROW}`});
  }
  const dl = st.job?.kind === 'download';
  if (st.xboxCloudSession) L.push({tag: 'OK', text: `XBOX CLOUD SAVES LOADED${st.xboxCloud?.identity ? ' · ' + st.xboxCloud.identity.gamertag.toUpperCase() : ''}`, sub: `<div class="t-row"><button class="t-link" data-do="xcloud">SEND TO XBOX OR LEAVE</button></div>`});
  else if (local) L.push({tag: 'OK', text: `${(PLAT[st.platform?.source] || 'LOCAL').toUpperCase()} SAVE FILE LOADED`, sub: `<div class="t-row"><button class="t-link" data-do="xclose">CLOSE THE FILE</button></div>`});
  else if (!(c && st.paired)) L.push(wait('SEARCHING SAVE FILES'));
  else if (dl && busy) {
    const power = st.job.stage === 'need_power' || st.job.needPower;
    L.push({tag: 'RUNNING', text: 'DOWNLOADING SAVES FROM THE PS5', sub: `<div class="t-sub">1. KEEP THE PS5 ON AND STANCE LAB OPEN.<br>2. WHEN ASKED, PRESS THE PS5 POWER BUTTON ONCE, BRIEFLY.<br>3. WAIT FOR THE DOWNLOAD, THEN PICK A SAVE SLOT BELOW.</div>
      ${power ? '<div class="t-power">PRESS THE PS5 POWER BUTTON ONCE, BRIEFLY</div>' : ''}${jobLine(['download'])}${acctHtml(st.job)}
      <div class="t-row"><button class="t-btn" data-do="dlcancel"${S.dlCancel ? ' disabled' : ''}>${S.dlCancel ? 'CANCELLING...' : 'CANCEL'}</button></div>`});
  } else if (dl && st.job.error?.code === 'cancelled' && st.hasSession) {
    const cur = st.snapshot?.date;
    L.push({tag: 'OK', text: `DOWNLOAD CANCELLED · KEPT ${cur ? histName(cur).toUpperCase() : 'THE SAVE ALREADY ON THIS COMPUTER'}`,
      sub: `<div class="t-row"><button class="t-link" data-do="download">DOWNLOAD AGAIN</button></div>`});
  } else if (!st.hasSession || (dl && st.job.error)) {
    L.push({tag: 'ATTN', text: 'NO SAVE FILE FOUND', sub: `${dl && st.job.error ? jobLine(['download']) : ''}<div class="t-sub">DOWNLOAD FROM THE PS5, THEN PRESS ITS POWER BUTTON ONCE WHEN ASKED. IF IT NEVER ASKS, RESTART THE PS5 (PS BUTTON > POWER > RESTART PS5) AND TRY AGAIN.</div>
      <div class="t-row"><button class="t-btn" data-do="download">> DOWNLOAD</button></div>${histHtml()}${XROW}`});
  } else {
    const cur = st.snapshot?.date;
    L.push({tag: 'OK', text: `LOCAL SAVE FILE LOADED${cur ? ' · ' + histName(cur).toUpperCase() : ''}`,
      sub: S.histOpen ? `${histHtml(cur)}<div class="t-row"><button class="t-btn" data-do="download">> DOWNLOAD AGAIN</button><button class="t-btn" data-do="histclose">DONE</button></div>`
        : `<div class="t-row"><button class="t-link" data-do="histopen">CHANGE</button></div>`});
  }
  const slot = (st.slots || []).find(s => s.file === S.save);
  if (!st.hasSession) L.push(wait('SELECT A SAVE SLOT TO EDIT'));
  else if (!slot) {
    const slots = (st.slots || []).filter(s => S.showAuto || s.file !== AUTOSAVE);
    L.push({tag: 'ATTN', text: 'SELECT A SAVE SLOT TO EDIT', sub: `<div class="t-list">${slots.map(s => `<button class="t-pick" data-slot="${esc(s.file)}"><span>${esc(slotLabel(s.file).toUpperCase())} · ${esc((s.subtitle || '').toUpperCase())}</span><span>${s.savedAt ? esc(new Date(s.savedAt).toLocaleString([], {dateStyle: 'medium', timeStyle: 'short'}).toUpperCase()) : ''}</span></button>`).join('') || '<div class="t-sub">NO SAVES IN THIS DOWNLOAD.</div>'}</div>
      <div class="t-row"><button class="t-link" data-do="autosave">${S.showAuto ? 'HIDE THE AUTOSAVE' : 'SHOW THE AUTOSAVE'}</button></div>`});
  } else if (slot.decrypt) L.push({tag: 'RUNNING', text: `DECRYPTING SAVE ${slotLabel(slot.file).toUpperCase()}`, sub: jobLine(['decrypt'])});
  else L.push({tag: 'OK', text: `SAVE ${slotLabel(slot.file).toUpperCase()} READY`});
  if (!slot || slot.decrypt) L.push(wait('INITIALIZING...'));
  else if (!S.garage) L.push(S.garageErr ? {tag: 'ATTN', text: 'INITIALIZING...', sub: `<div class="t-sub t-err">${esc(S.garageErr.toUpperCase())}</div>`} : {tag: 'RUNNING', text: 'INITIALIZING...'});
  else L.push({tag: 'OK', text: 'INITIALIZING...'});
  return L;
}
function bootFoot(ready) {
  const st = S.st, h = st?.garlicHealth, user = st?.garlic?.username;
  if (!ready) return '';
  const status = !h || h.state === 'ok' ? ''
    : h.state === 'limited' ? `GARLIC SAVES HAS PAUSED THIS SIGN-IN FOR ${h.minutes} MIN.`
    : h.state === 'busy' ? 'GARLIC SAVES EXPERIENCING LONG QUEUE WAITS.' : 'GARLIC SAVES ANSWERING SLOWLY.';
  return `<hr><p class="term-w">WELCOME BACK, ${esc((user || 'TECHNICIAN').toUpperCase())}.</p>${status ? `<p class="term-s">${status}</p>` : ''}
    <button class="term-go" data-do="begin"><i>_</i> PRESS ANY KEY TO BEGIN</button>`;
}
const BOOT = {lines: []};
const THUMBS_AT = {done: 0, total: 0};
const MP = {st: null, t: 0};
const MP_ERR = {models_bad_url: 'THAT LINK HAS TO START WITH HTTPS://.', models_not_a_pack: 'THAT FILE IS NOT A STANCE LAB MODEL PACK.', models_too_large: 'THAT FILE IS TOO BIG FOR A MODEL PACK.',
  models_old_pack: 'THAT LINK HAS THE OLD MODEL PACK. THIS VERSION NEEDS THE NEW ONE.', models_is_a_page: 'THAT LINK OPENS A PAGE, NOT A FILE.', models_mega_link: 'THAT MEGA LINK IS NOT COMPLETE. COPY ALL OF IT, WITH THE PART AFTER #.',
  models_mega_limit: 'MEGA\'S DOWNLOAD LIMIT IS REACHED. TRY AGAIN IN A FEW HOURS: IT GOES ON WHERE IT STOPPED.', models_link_gone: 'THE FILE IS NO LONGER AT THAT LINK.', models_busy: 'MEGA IS BUSY. TRY AGAIN IN A MINUTE.',
  models_no_space: 'NOT ENOUGH FREE SPACE ON THIS DRIVE (ABOUT 1.1 GB NEEDED).', models_no_access: 'WINDOWS DOES NOT LET STANCE LAB WRITE IN ITS FOLDER. MOVE THE FOLDER TO YOUR DOCUMENTS OR DESKTOP.', models_damaged: 'THE FILE ARRIVED DAMAGED AND WAS REMOVED.'};
const mb = n => Math.round((n || 0) / 1048576);
// The link typed in, if any (V1.0.3 kept its own under dbsl.modelsUrl: that one has the old pack).
const MPKEY = 'dbsl.modelsUrl2', mpKeep = url => { try { url && url !== MP.st?.url ? localStorage.setItem(MPKEY, url) : localStorage.removeItem(MPKEY); } catch {} };
const mpPaused = v => { try { if (v === undefined) return localStorage.getItem('dbsl.modelsPaused') === '1'; v ? localStorage.setItem('dbsl.modelsPaused', '1') : localStorage.removeItem('dbsl.modelsPaused'); } catch {} return false; };
const mpUrl = () => { try { return localStorage.getItem(MPKEY) || MP.st?.url || ''; } catch { return MP.st?.url || ''; } };
async function modelsPoll() {
  clearTimeout(MP.t);
  const was = MP.st?.available;
  try { MP.st = await api('/api/models'); } catch { MP.t = setTimeout(modelsPoll, 3000); return; }
  if (MP.st.available && was === false) return location.reload();
  // the first start fetches the pack by itself; Pause is remembered
  if (!MP.st.available && MP.st.download?.state === 'idle' && !MP.auto && !mpPaused() && mpUrl()) {
    MP.auto = true;
    try { await api('/api/models/download', {url: mpUrl()}); MP.st.download.state = 'running'; } catch {}
  }
  renderWizard();
  if (['running', 'checking'].includes(MP.st.download?.state)) MP.t = setTimeout(modelsPoll, 1000);
}
window.addEventListener('dbsl-thumbs', e => { Object.assign(THUMBS_AT, e.detail); if (e.detail.total < 0 || !(e.detail.done % 10) || e.detail.done === e.detail.total) renderWizard(); });
function renderWizard() {
  const w = $('#wizard'), st = S.st;
  if (!st) { w.hidden = false; $('#term-pill').textContent = 'OFFLINE'; $('#term-pill').className = 'pill bad';
    $('#term-lines').innerHTML = '<div class="t-line"><span class="t-tag attn">[ ATTN ]</span><span>ENGINE NOT RUNNING. START RUN-STANCE-LAB.BAT</span></div>'; return; }
  const ready = stepNow() >= 4 && !!S.garage && !!MP.st?.available;
  if (stepNow() < 4) S.booted = false;
  // A download from the PS5 takes over the screen until it ends (owner, 19 Dec 2026): steps, progress and Cancel.
  const dlBusy = st.job?.kind === 'download' && st.job.status === 'running';
  if (!dlBusy) S.dlCancel = false;
  if (!dlBusy && ((S.booted && ready) || S.panelOpen)) { w.hidden = true; return; }
  if (dlBusy) { S.booted = false; if (S.panelOpen) closePanel(); }
  w.hidden = false;
  if (st.version) $('.term h1').textContent = 'DB TERMINAL V' + st.version;
  const L = bootLines(), host = $('#term-lines');
  const attn = L.some(x => x.tag === 'ATTN');
  $('#term-pill').textContent = attn ? 'ATTN' : ready ? 'ONLINE' : 'BOOTING'; $('#term-pill').className = 'pill ' + (attn ? 'warn' : ready ? 'ok' : 'run');
  L.forEach((x, i) => {
    const html = `<div class="t-head"><span class="t-tag ${x.tag.toLowerCase()}">[ ${x.tag === 'WAIT' ? '....' : x.tag} ]</span><span>${esc(x.text)}</span></div>${x.sub ? `<div class="t-body">${x.sub}</div>` : ''}`;
    let el = host.children[i];
    if (!el) { el = document.createElement('div'); el.className = 't-line'; el.style.animationDelay = `${i * 0.18}s`; host.append(el); }
    if (BOOT.lines[i] !== html) { BOOT.lines[i] = html; el.innerHTML = html; }
  });
  const foot = bootFoot(ready);
  if (BOOT.foot !== foot) { BOOT.foot = foot; $('#term-foot').innerHTML = foot; }
  if (S.err) toast(S.err), S.err = '';
}
function begin() { if (stepNow() >= 4 && S.garage && MP.st?.available) { S.booted = true; renderWizard(); } }
window.addEventListener('keydown', e => { if (!$('#wizard').hidden && !e.target.closest('input, textarea, select') && $('.term-go')) { e.preventDefault(); begin(); } });
function savePickerHtml(title, sub) {
  const st = S.st, slots = (st.slots || []).filter(s => S.showAuto || s.file !== AUTOSAVE);
  const fmt = t => t ? new Date(t).toLocaleString([], {dateStyle: 'medium', timeStyle: 'short'}) : '';
  return `<h3>${title}</h3><p>${sub}</p><div class="list">${slots.map(s => `<button class="pick${s.file === S.save ? ' on' : ''}" data-slot="${esc(s.file)}">
      <span><span class="t">${slotLabel(s.file)} · ${esc(s.subtitle || '')}</span><br><span class="s">${fmt(s.savedAt)}${s.modified ? ' · edited' : ''}</span></span>
      <span>${s.file === S.save ? 'Open' : 'Open'}</span></button>`).join('') || '<p>No saves in this download.</p>'}</div>
    <div class="row"><button class="link" data-do="autosave">${S.showAuto ? 'Hide the Autosave' : 'Show the Autosave'}</button></div>`;
}

function openPanel(html) { S.panelOpen = true; $('#sheet').innerHTML = html; $('#panel').hidden = false; renderWizard(); }
function closePanel() { S.panelOpen = false; $('#panel').hidden = true; renderWizard(); }
$('#chip-account').onclick = () => {
  const g = S.st?.garlic || {};
  openPanel(`<h3>${g.signedIn ? esc(g.username || 'Signed in') : 'Not signed in'}</h3><p>GarlicSaves account used to decrypt and send saves.</p>
    <div class="row">${g.signedIn ? '<button class="btn" data-do="signout">Sign out</button>' : '<button class="btn p" data-do="signin">Sign in</button>'}<button class="btn" data-do="close">Close</button></div>`);
};
$('#chip-device').onclick = () => {
  const st = S.st || {}, c = st.console;
  openPanel(`<h3>${c ? esc(c.name || c.host) : 'No PS5'}</h3><p>${c ? `${esc(c.host)} · ${st.paired ? 'paired' : 'not paired'}` : 'Pick a PS5 to work with.'}</p>
    <div class="row">${c && !st.paired ? '<button class="btn p" data-do="pair">Pair</button>' : ''}<button class="btn" data-do="other">Choose another PS5</button>
      ${c && st.paired ? '<button class="btn" data-do="forget">Forget pairing</button>' : ''}<button class="btn" data-do="close">Close</button></div>`);
};
$('#chip-save').onclick = () => {
  const st = S.st;
  if (!st?.hasSession) return X.open();
  if (st.xboxCloudSession) return openPanel(savePickerHtml('Save', 'Your Xbox cloud saves, downloaded to this computer. Signed work orders are saved into them; Send to Xbox puts them back.')
    + '<div class="row" style="margin-top:12px"><button class="btn p" data-do="xcloud">Send to Xbox…</button><button class="btn" data-do="close">Close</button></div>');
  const src = st.localEdit && st.platform?.source, back = src && src !== 'ps5';
  openPanel(savePickerHtml('Save', st.localEdit ? `A ${PLAT[src] || ''} save file on this computer. Signed work orders are saved into it.` : 'The save Stance Lab shows and edits.')
    + `<div class="row" style="margin-top:12px">${st.localEdit ? `${back ? `<button class="btn p" data-do="xexport">Export for ${PLAT[src]}</button>` : ''}<button class="btn" data-do="xclose">Close the file</button>`
      : '<button class="btn" data-do="download">Download again</button><button class="btn" data-do="xfile">Xbox or PC save…</button>'}<button class="btn" data-do="close">Close</button></div>`);
};
$('#panel').addEventListener('click', e => { if (e.target.id === 'panel') closePanel(); });

document.addEventListener('click', async e => {
  const t = e.target.closest('[data-do],[data-host],[data-slot],[data-open],[data-owner]');
  if (!t) return;
  S.err = '';
  try {
    if (t.dataset.open) { window.open(t.dataset.open, '_blank', 'noopener'); return; }
    if (t.dataset.owner) {
      S.acct = true; renderWizard();
      try { await api('/api/choose-account', {owner: t.dataset.owner, ...(t.dataset.title ? {title: t.dataset.title} : {})}); } finally { S.acct = false; }
      return;
    }
    if (t.dataset.host) { await api('/api/console', {host: t.dataset.host}); S.discovered = null; return; }
    if (t.dataset.slot) {
      openSlot(t.dataset.slot); if (S.panelOpen) closePanel(); return;
    }
    const d = t.dataset.do;
    if (d === 'close') closePanel();
    if (d === 'signin') await api('/api/signin', {});
    if (d === 'signout' && confirm('Sign out of GarlicSaves on this computer?')) { await api('/api/signout', {}); closePanel(); }
    if (d === 'pair') { await api('/api/pair', {}); closePanel(); }
    if (d === 'forget' && confirm('Forget the pairing with this PS5? You will pair again next time.')) { await api('/api/pair/forget', {}); closePanel(); }
    if (d === 'other') { S.discovered = null; closePanel(); await doDiscover(); }
    if (d === 'discover') await doDiscover();
    if (d === 'ip') { const ip = $('#ip')?.value.trim(); if (ip) await api('/api/console', {host: ip}); }
    if (d === 'download') { S.booted = false; closePanel(); await api('/api/download', {}); S.st = await api('/api/state').catch(() => S.st); renderWizard(); }
    if (d === 'dlcancel') { S.dlCancel = true; renderWizard(); await api('/api/cancel', {}).catch(() => {}); }
    if (d === 'autosave') { S.showAuto = !S.showAuto; if (S.panelOpen) $('#chip-save').onclick(); else renderWizard(); }
    if (d === 'begin') begin();
    if (d === 'about') openAbout();
    if (d === 'issue') openIssue();
    if (d === 'mdl') { const url = ($('[data-models-url]')?.value ?? mpUrl()).trim(); mpKeep(url); mpPaused(false);
      try { await api('/api/models/download', {url}); } catch (e) { toast(MP_ERR[e.code] ? MP_ERR[e.code].toLowerCase() : e.message); } modelsPoll(); }
    if (d === 'mdlopen') { const url = ($('[data-models-url]')?.value || '').trim(); if (/^https:\/\//.test(url)) window.open(url, '_blank', 'noopener'); else toast('That link has to start with https://'); }
    if (d === 'mdlstop') { mpPaused(true); await api('/api/models/stop', {}).catch(() => {}); setTimeout(modelsPoll, 400); }
    if (d === 'mdlcheck') { await api('/api/models/recheck', {}).catch(() => {}); modelsPoll(); }
    if (d === 'xcloud') { await X.status || (X.status = await api('/api/platform/status').catch(() => null)); return XC.open(); }
    if (/^xc[a-z]+$/.test(d || '')) return XC.act(d);
    if (d === 'xfile') X.open();
    if (d === 'xpick' || d === 'xfolder') X.choose(d === 'xfolder');
    if (d === 'xkeyget') await X.keys({fetch: true});
    if (d === 'xkeyload') X.choose(false, true);
    if (d === 'xsave') await X.openSave(t.dataset.save, t.dataset.plat);
    if (d === 'xexport') await X.export();
    if (d === 'xclose' && confirm('Close this save file? Signed work orders are already in it.')) { await api('/api/local-close', {selectionId: S.st?.selectionId}); S.save = null; S.garage = null; S.garageFor = null; closePanel(); }
    if (d === 'histopen' || d === 'histclose') { S.histOpen = d === 'histopen'; HIST.at = 0; renderWizard(); }
    if (d === 'hist') { if (t.dataset.session !== S.st?.snapshot?.date) { await api('/api/open-history', {session: t.dataset.session}); S.save = null; S.garage = null; S.garageFor = null; } S.histOpen = false; renderWizard(); }
  } catch (err) { S.err = err.message; renderWizard(); if (S.panelOpen) toast(err.message); }
});
const PLAT = {ps5: 'PS5', xbox: 'Xbox', victory: 'VIctory', whiplash: 'Whiplash', pcport: 'PC port'};
const XROW = '<div class="t-row"><button class="t-link" data-do="xcloud">XBOX? SIGN IN WITH THE XBOX APP</button><button class="t-link" data-do="xfile">XBOX OR PC SAVE? OPEN A SAVE FILE</button></div>';
const X = {
  found: null, busy: '', status: null,
  async open() { X.found = null; X.busy = ''; X.status = await api('/api/platform/status').catch(() => null); X.draw(); },
  draw(err) {
    const f = X.found, keys = !!X.status?.keys, saves = (f?.saves || []).filter(x => x.supported), locked = saves.some(x => x.encrypted) && !keys;
    const plats = (f?.platforms || []).filter(p => p !== 'ps5');
    const label = x => x.slot === 'SARC0015' ? 'Autosave' : /^SARC\d{4}$/.test(x.slot || '') ? 'Slot ' + (+x.slot.slice(4) + 1) : x.name || x.path || '';
    openPanel(`<h3>Xbox or PC save</h3><p>An Xbox Series save (a file, a cloud save download folder or a zip), a VIctory, Whiplash or PC-port save, or a decrypted PS5 save. Experimental: keep a copy of anything you replace.</p>
      ${X.busy ? `<p class="s">${X.busy}</p>` : ''}${err ? `<p class="err">${esc(err)}</p>` : ''}
      ${f && !X.busy ? `<p><b>${esc(PLAT[f.platform] || f.platform || '')}</b> · ${esc(f.fileName || '')}</p>
        ${locked ? `<p>These saves are encrypted by the game and need its key file, once. Download it (from GitHub, ${esc((/github(?:usercontent)?\.com\/([^/]+\/[^/]+)/.exec(X.status?.keysSource || '') || [])[1] || '')}), or load your own copy.</p>
          <div class="row"><button class="btn p" data-do="xkeyget">Download the key file</button><button class="btn" data-do="xkeyload">Load the key file…</button></div>` : ''}
        ${saves.length ? `<div class="list">${saves.map(x => `<button class="pick" data-do="xsave" data-save="${esc(x.id)}" ${locked ? 'disabled' : ''}>
          <span><span class="t">${esc(label(x))}</span><br><span class="s">${esc(x.title || '')}${x.percent != null ? ` · ${esc(x.percent)}%` : ''}</span></span><span>Open</span></button>`).join('')}</div>
          ${plats.length > 1 ? `<p class="s">From: ${plats.map((p, i) => `<label><input type="radio" name="xplat" value="${p}" ${i ? '' : 'checked'}> ${PLAT[p]}</label>`).join(' ')}</p>` : ''}`
          : '<p class="err">No save in it that Stance Lab can open.</p>'}` : ''}
      <div class="row" style="margin-top:12px"><button class="btn${f ? '' : ' p'}" data-do="xpick">Choose a file…</button><button class="btn" data-do="xfolder">Choose a folder…</button><button class="btn" data-do="close">Close</button></div>`);
  },
  choose(folder, key) {
    const i = Object.assign(document.createElement('input'), {type: 'file'});
    if (folder) i.webkitdirectory = true;
    i.onchange = () => { const fs = [...i.files]; if (!fs.length) return; if (key) X.keyFile(fs[0]); else if (folder) X.folder(fs); else X.read(fs[0], fs[0].name); };
    i.click();
  },
  async post(url, blob) {
    const r = await fetch(url, {method: 'POST', headers: {'Content-Type': 'application/octet-stream'}, body: blob, cache: 'no-store'});
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw Object.assign(new Error(j.detail || j.error || r.statusText), {code: j.error});
    return j;
  },
  async read(blob, name) {
    if (blob.size > (X.status?.maxUpload || 64 << 20)) return X.draw('That file is too big for a save.');
    X.busy = 'Reading the file…'; X.draw();
    try { X.found = await X.post('/api/platform/inspect?' + new URLSearchParams({name}), blob); X.busy = ''; X.draw(); }
    catch (e) { X.busy = ''; X.found = null; X.draw(e.message); }
  },
  async folder(files) {
    const keep = files.filter(f => FOLDER_FILE.test(f.name) || (f.webkitRelativePath || '').split('/').slice(0, -1).some(p => /^(saves|storage)$/i.test(p) || /~[0-9a-f]{16}$/i.test(p)));
    if (!keep.length) return X.draw('No save files in that folder.');
    X.read(await zipStored(keep.map(f => ({path: f.webkitRelativePath || f.name, file: f}))), (files[0].webkitRelativePath || 'folder').split('/')[0]);
  },
  async keyFile(f) { try { X.status = await X.post('/api/xbox/keys', f); X.draw(); } catch (e) { X.draw(e.message); } },
  async keys(body) { X.busy = 'Downloading the key file…'; X.draw(); try { X.status = await api('/api/xbox/keys', body); X.busy = ''; X.draw(); } catch (e) { X.busy = ''; X.draw(e.message); } },
  async openSave(save, plat) {
    const f = X.found; if (!f) return;
    const pick = document.querySelector('input[name=xplat]:checked')?.value;
    if (S.st?.localEdit) await api('/api/local-close', {selectionId: S.st?.selectionId});
    X.busy = 'Opening the save…'; X.draw();
    try {
      const st = await api('/api/platform/open', {id: f.id, save: /^\d+$/.test(save) ? +save : save, ...(pick ? {platform: pick} : {})});
      S.st = st; S.garage = null; S.garageFor = null;
      if (st.slots?.[0]) localStorage.setItem(saveKey(), st.slots[0].file);
      X.found = null; X.busy = ''; closePanel();
    } catch (e) { X.busy = ''; X.draw(e.message); }
  },
  async export() {
    const st = S.st, target = st?.platform?.source;
    if (!target || target === 'ps5') return;
    try {
      let out;
      try { out = await api('/api/platform/export', {selectionId: st.selectionId, target}); }
      catch (e) { if (e.code !== 'platform_need_profile') throw e; out = await api('/api/platform/export', {selectionId: st.selectionId, target, mode: 'folder'}); }
      const a = Object.assign(document.createElement('a'), {href: '/api/platform/download?' + new URLSearchParams({id: out.id}), download: out.name || ''});
      document.body.append(a); a.click(); a.remove();
      toast(`Exported for ${PLAT[target]}: ${out.name || 'saved'}`);
    } catch (e) { toast(e.message); }
  },
};
const XC_WARN = 'Sending to Xbox makes Microsoft close the game running on your console and replace its cloud saves. Save and quit the game first, or unsaved progress and its Autosave are lost.';
const XC_ERR = {
  xbox_windows_required: 'Xbox cloud saves need Windows and the Xbox app.',
  xbox_game_missing: 'No GTA VI cloud saves were found for this Xbox account.',
  xbox_not_connected: 'Use this account first.',
  xbox_no_download: 'Download your Xbox saves first.',
  xbox_no_story_saves: 'No GTA VI story saves were found in this download.',
  xbox_keys_missing: 'The game key file is needed to open Xbox saves.',
  xbox_slot_mismatch: 'A save in the download belongs to another slot. Download your Xbox saves again.',
  xbox_no_restore: 'There is no checked backup to restore.',
  xbox_readback_failed: 'The send could not be checked. Restore backup puts back your saves from before it.',
  xbox_no_changes: 'Nothing to send yet. Sign a work order first.',
  xbox_sent_already: 'Your Xbox has these edits already. Start GTA VI on the Xbox to load them.',
  xbox_app_missing: 'Stance Lab could not start the Xbox app sign-in. Install or update the Xbox app from the Microsoft Store, open it once, then try again.',
  xbox_gaming_services: 'The Xbox app sign-in parts are missing or out of date. Update the Xbox app and Gaming Services in the Microsoft Store, restart the PC, then try again.',
  xbox_signed_out: 'No account is signed in to the Xbox app. Open the Xbox app, sign in with the account that plays GTA VI, then try again.',
  xbox_account_changed: 'The Xbox app is signed in to a different account now. Check the account again.',
  xbox_broker_timeout: 'The Xbox app did not answer in time. Open it, check you are signed in, then try again.',
  xbox_broker_failed: 'The Xbox app could not sign you in. Sign out and back in to the Xbox app, then try again.',
  xbox_profile_check_failed: 'Xbox Live did not accept the sign-in. Sign out and back in to the Xbox app, check that Windows sets the time automatically, restart the PC, then try again.',
  xbox_cloud_failed: 'The Xbox step failed. Check the Xbox app is signed in, restart Stance Lab, then try again.'};
const XC = {
  ack: false, busy: '', err: '', note: '',
  c: () => S.st?.xboxCloud || {},
  async open() { XC.err = ''; XC.note = ''; S.st = await api('/api/state').catch(() => S.st); XC.draw(); },
  draw() {
    const c = XC.c(), off = XC.busy ? ' disabled' : '', t = c.transfer;
    const head = `<h3>Xbox cloud saves</h3>${c.identity ? `<p class="s">${esc(c.identity.gamertag)}${c.connected ? ' · connected' : ''}</p>` : ''}`;
    const status = `${XC.busy ? `<p class="s">${esc(XC.busy)}</p>` : ''}${XC.err ? `<p class="err">${esc(XC.err)}</p>` : ''}${XC.note ? `<p>${esc(XC.note)}</p>` : ''}`;
    const close = '<button class="btn" data-do="close">Close</button>';
    let body;
    if (c.supported === false) body = '<p>Xbox cloud saves need Windows and the Xbox app on this PC.</p>';
    else if (!XC.ack && !c.identity) body = `<p>Uses the Xbox app's own sign-in on this PC to download and replace GTA VI's cloud saves. Your console does not need to be connected.</p>
      <ul><li>Only Microsoft is contacted. No password or token is read or kept.</li><li>Sending replaces your GTA VI cloud saves. A fresh backup is downloaded first, and Restore backup puts it back.</li>
      <li>Close the game on the Xbox and let it finish syncing before you download or send.</li><li>Experimental and not tested on an Xbox by Stance Lab. Microsoft may stop it working at any time.</li></ul>
      <div class="row"><button class="btn" data-do="xcapp">Open the Xbox app</button><button class="btn p" data-do="xcack">I understand, continue</button></div>`;
    else if (!c.connected) body = `<p>Sign in to the Xbox app on this PC with the account that plays GTA VI, then check it here.</p>
      <div class="row"><button class="btn" data-do="xcapp">Open the Xbox app</button><button class="btn${c.identity ? '' : ' p'}" data-do="xcsignin"${off}>Check Xbox account</button>
      ${c.identity ? `<button class="btn p" data-do="xcconfirm"${off}${c.games?.length ? '' : ' disabled'}>Use ${esc(c.identity.gamertag)}</button>` : ''}</div>
      ${c.identity && !c.games?.length ? '<p class="err">No GTA VI cloud saves were found for this account.</p>' : ''}`;
    else body = `${c.saves?.length ? `<div class="list">${c.saves.map(x => `<div class="pick"><span><span class="t">${esc(x.title || x.slot)}</span><br><span class="s">${esc(x.slot)}${x.percent != null ? ' · ' + esc(x.percent) + '%' : ''}${x.savedAt ? ' · ' + esc(new Date(x.savedAt).toLocaleString([], {dateStyle: 'medium', timeStyle: 'short'})) : ''}</span></span></div>`).join('')}</div>`
        : `<p>${c.batch ? 'No GTA VI story saves in this download.' : 'Download your GTA VI cloud saves. They are kept on this computer as a backup.'}</p>`}
      ${c.batch && c.restored ? '<p class="s">The last download, kept on this computer. Download again if you played since.</p>' : ''}
      ${c.saves?.length && !c.keys ? `<p class="s">Opening them downloads the game key file once (from GitHub, ${esc((/github(?:usercontent)?\.com\/([^/]+\/[^/]+)/.exec(X.status?.keysSource || '') || [])[1] || 'the key file source')}).</p>` : ''}
      ${t?.status === 'verified' ? `<p>${t.restore ? 'Restored and checked: the cloud has your saves from before the send.' : 'Sent and checked. Start GTA VI on the Xbox to load your edits.'}</p>` : ''}
      <div class="row"><button class="btn${c.batch ? '' : ' p'}" data-do="xcdownload"${off}>${c.batch ? 'Download again' : 'Download saves'}</button>
      ${c.saves?.length ? `<button class="btn p" data-do="xceditor"${off}>${c.editorActive ? 'Opened' : 'Open in Stance Lab'}</button>` : ''}
      ${c.editorActive || c.pending ? `<button class="btn p" data-do="xcsend"${off}>Send to Xbox</button>` : ''}${c.canRestore ? `<button class="btn" data-do="xcrestore"${off}>Restore backup</button>` : ''}
      ${c.batch ? `<button class="btn" data-do="xcfolder">Open the download folder</button>` : ''}</div>`;
    openPanel(`${head}${status}${body}<div class="row" style="margin-top:12px">${c.editorActive ? '<button class="btn" data-do="xcleave">Leave the Xbox saves</button>' : ''}${close}</div>`);
  },
  async wait(id) {
    for (;;) {
      await new Promise(r => setTimeout(r, 400));
      const st = S.st = await api('/api/state');
      if (st.job.id !== id) throw new Error('Another task started. Check the result, then try again.');
      if (st.job.status === 'running') continue;
      if (st.job.status !== 'done') throw Object.assign(new Error(st.job.error?.detail || st.job.error?.code || 'Failed'), {code: st.job.error?.code});
      return;
    }
  },
  async run(action, body = {}, label = 'Working…') {
    if (XC.busy) return;
    XC.busy = label; XC.err = ''; XC.note = ''; XC.draw();
    try { const out = await api('/api/xbox-cloud/' + action, body); if (out.job) await XC.wait(out.job); return true; }
    catch (e) { XC.err = XC_ERR[e.code] || e.message || XC_ERR.xbox_cloud_failed; return false; }
    finally { XC.busy = ''; S.st = await api('/api/state').catch(() => S.st); if (S.panelOpen) XC.draw(); }
  },
  async act(d) {
    const c = XC.c();
    if (d === 'xcack') { XC.ack = true; return XC.draw(); }
    if (d === 'xcapp') return api('/api/xbox-cloud/app', {}).catch(e => { XC.err = XC_ERR[e.code] || e.message; XC.draw(); });
    if (d === 'xcfolder') return api('/api/xbox-cloud/folder', {which: 'download'}).catch(e => { XC.err = e.message; XC.draw(); });
    if (d === 'xcsignin') return XC.run('signin', {}, 'Checking the Xbox account…');
    if (d === 'xcconfirm') return XC.run('confirm', {titleId: c.games?.[0]?.id}, 'Connecting to the Xbox cloud…');
    if (d === 'xcdownload') return XC.run('download', {}, 'Downloading your Xbox saves…');
    if (d === 'xceditor') {
      if (c.editorActive) return closePanel();
      if (!(await XC.run('editor', {fetchKeys: true}, 'Opening the saves…'))) return;
      S.save = null; S.garage = null; S.garageFor = null; localStorage.removeItem(saveKey()); closePanel(); return;
    }
    if (d === 'xcsend' || d === 'xcrestore') {
      const restore = d === 'xcrestore';
      if (!confirm(XC_WARN + '\n\n' + (restore ? 'Restore backup puts back the cloud saves from before your last send.' : 'Experimental. A fresh backup is downloaded first; Restore backup puts it back.'))) return;
      return XC.run(restore ? 'restore' : 'upload', {confirmed: true}, restore ? 'Restoring the backup…' : 'Sending to Xbox…');
    }
    if (d === 'xcleave') { await XC.run('leave', {}, 'Leaving…'); S.save = null; S.garage = null; S.garageFor = null; closePanel(); }
  },
};
const FOLDER_FILE = /^(SARC[0-9]{4}|memory\.dat|chives\.dat|param\.sfo|[0-9]{1,4}|manifest|Save Game Data|Save Game Header|containers\.index|container\.[0-9]+|[0-9A-F]{32})$/i;
let CRC = null;
function crc32(u8) {
  if (!CRC) { CRC = new Uint32Array(256); for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; CRC[n] = c >>> 0; } }
  let c = 0xffffffff;
  for (let i = 0; i < u8.length; i++) c = CRC[(c ^ u8[i]) & 0xff] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}
async function zipStored(items) {
  const enc = new TextEncoder(), parts = [], central = [];
  let off = 0;
  for (const {path, file} of items) {
    const name = enc.encode(path), data = new Uint8Array(await file.arrayBuffer()), crc = crc32(data);
    const h = new DataView(new ArrayBuffer(30));
    h.setUint32(0, 0x04034b50, true); h.setUint16(4, 20, true); h.setUint16(6, 0x800, true); h.setUint16(12, 0x21, true);
    h.setUint32(14, crc, true); h.setUint32(18, data.length, true); h.setUint32(22, data.length, true); h.setUint16(26, name.length, true);
    const c = new DataView(new ArrayBuffer(46));
    c.setUint32(0, 0x02014b50, true); c.setUint16(4, 20, true); c.setUint16(6, 20, true); c.setUint16(8, 0x800, true); c.setUint16(14, 0x21, true);
    c.setUint32(16, crc, true); c.setUint32(20, data.length, true); c.setUint32(24, data.length, true); c.setUint16(28, name.length, true); c.setUint32(42, off, true);
    parts.push(h, name, data); central.push(c, name);
    off += 30 + name.length + data.length;
  }
  const size = central.reduce((n, x) => n + x.byteLength, 0), end = new DataView(new ArrayBuffer(22));
  end.setUint32(0, 0x06054b50, true); end.setUint16(8, items.length, true); end.setUint16(10, items.length, true); end.setUint32(12, size, true); end.setUint32(16, off, true);
  return new Blob([...parts, ...central, end], {type: 'application/zip'});
}
const PROJ = {info: null};
async function loadProject() {
  try { PROJ.info = await api('/api/project'); } catch { return; }
  const rep = $('#chip-report');
  rep.hidden = false; rep.disabled = false; rep.title = 'Save a troubleshooting log and report a problem';
  if (!PROJ.info.repo) return;
  try { const a = await api('/api/announce'); showNews(a); } catch {  }
}
const seenNews = () => { try { return JSON.parse(localStorage.getItem('dbsl.news') || '[]'); } catch { return []; } };
function showNews(a) {
  const seen = seenNews(), items = [];
  if (a.update && !seen.includes('v' + a.update.version)) items.push({id: 'v' + a.update.version, text: `New version is now available on the GitHub page: `, link: a.update.url, linkText: a.update.url});
  for (const m of a.messages || []) if (!seen.includes('m' + m.id)) items.push({id: 'm' + m.id, text: m.text + (m.link ? ' ' : ''), link: m.link, linkText: m.link});
  const el = $('#news');
  if (!items.length) { el.hidden = true; return; }
  el.innerHTML = items.map(x => `<div class="news-i"><span>${esc(x.text)}${x.link ? `<a href="${esc(x.link)}" target="_blank" rel="noopener">${esc(x.linkText)}</a>` : ''}</span><button class="news-x" data-news="${esc(x.id)}" aria-label="Dismiss">×</button></div>`).join('');
  el.hidden = false;
}
document.addEventListener('click', e => {
  const x = e.target.closest('[data-news]'); if (!x) return;
  localStorage.setItem('dbsl.news', JSON.stringify([...seenNews(), x.dataset.news].slice(-50)));
  x.closest('.news-i').remove(); if (!$('#news').children.length) $('#news').hidden = true;
});
const openIssue = () => {
  const p = PROJ.info; if (!p?.issues) return;
  const st = S.st || {}, body = `**What happened**\n\n\n**What you expected**\n\n\n**Steps**\n1. \n\n**Troubleshooting log**\nAttach the file from "Save troubleshooting log".\n\n---\nDB Stance Lab ${p.version} · ${st.localEdit ? (st.platform?.source || 'local') + ' save file' : 'PS5'} · ${navigator.userAgentData?.platform || navigator.platform || ''}`;
  window.open(p.issues + '?' + new URLSearchParams({body}), '_blank', 'noopener');
};
// Owner, 19 Dec 2026: a troubleshooting log from engine start, saved as a file to send with the report.
$('#chip-report').onclick = () => openPanel(`<h3>Report a problem</h3>
  <p>1. Save the troubleshooting log: everything Stance Lab did since it started (folders on this computer are hidden).</p>
  <p>2. Open the GitHub page, describe what happened and attach the log file.</p>
  <div class="row"><a class="btn p" href="/api/local-support-log" download>Save troubleshooting log</a>${PROJ.info?.issues ? '<button class="btn" data-do="issue">Open the GitHub page</button>' : ''}<button class="btn" data-do="close">Close</button></div>`);
function md(text) {
  const inline = t => esc(t).replace(/`([^`]+)`/g, '<code>$1</code>').replace(/\*\*([^*]+)\*\*/g, '<b>$1</b>').replace(/\*([^*]+)\*/g, '<i>$1</i>')
    .replace(/\[([^\]]+)\]\((https:\/\/[^\s)]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>')
    .replace(/(^|[\s(])(https:\/\/[^\s)<]+)/g, '$1<a href="$2" target="_blank" rel="noopener">$2</a>');
  const out = []; let list = false, para = [];
  const flush = () => { if (para.length) out.push(`<p>${inline(para.join(' '))}</p>`); para = []; if (list) { out.push('</ul>'); list = false; } };
  for (const line of String(text).split(/\r?\n/)) {
    const h = /^(#{1,4})\s+(.*)/.exec(line), li = /^\s*[-*]\s+(.*)/.exec(line);
    if (h) { flush(); out.push(`<h${Math.min(6, h[1].length + 2)}>${inline(h[2])}</h${Math.min(6, h[1].length + 2)}>`); }
    else if (li) { if (para.length) { out.push(`<p>${inline(para.join(' '))}</p>`); para = []; } if (!list) { out.push('<ul>'); list = true; } out.push(`<li>${inline(li[1])}</li>`); }
    else if (!line.trim()) flush();
    else { if (list) { out.push('</ul>'); list = false; } para.push(line.trim()); }
  }
  flush(); return out.join('');
}
async function openAbout() {
  let t = ''; try { t = (await api('/api/about')).text; } catch {  }
  const p = PROJ.info || {};
  openPanel(`<div class="about">${md(t) || '<h3>About this Project</h3>'}
    <p class="s">DB Stance Lab ${esc(p.version ? 'V' + p.version : '')}${p.repo ? ` · <a href="${esc(p.repo)}" target="_blank" rel="noopener">${esc(p.repo)}</a>` : ''}</p>
    <p class="s">Based on Save Garage by NotHGM (<a href="https://github.com/NotHGM/save-garage" target="_blank" rel="noopener">https://github.com/NotHGM/save-garage</a>). DB Stance Lab is a modified version, not the official Save Garage, and is not made, checked or supported by NotHGM. GNU GPL v3 with the additional terms in NOTICE.</p></div>
    <div class="row"><button class="btn" data-do="close">Close</button></div>`);
}
async function doDiscover() {
  S.discovering = true; renderWizard();
  try { S.discovered = (await api('/api/discover', {})).consoles || []; } finally { S.discovering = false; renderWizard(); }
}

async function loadGarage(file) {
  S.garageFor = file + S.st.selectionId;
  try { S.garage = await api('/api/garage?file=' + encodeURIComponent(file)); }
  catch (e) { S.garage = null; S.garageErr = e.message; }
  renderTree();
}
function carName(v, names) {
  const w = (v.nameWords || []).filter(x => x && x !== '00000000').map(x => names[x]).filter(Boolean);
  return w.length ? {custom: w.join(' '), def: v.label} : {custom: null, def: v.label};
}
const ADD = 'add-', GIVE = 'give-';
const givenSent = () => new Set(Object.entries(woAll().sent).filter(([k, s]) => k.startsWith(GIVE) && s._give).map(([, s]) => s._give.pid));
// a car that isn't in the save yet shows the parts it will be written with
const STOCK = {};
function stockMods(a) {
  const q = Object.fromEntries(['model', 'police', 'variant', 'policeSpec', 'standout'].filter(k => a[k]).map(k => [k, a[k] === true ? 1 : a[k]]));
  const key = new URLSearchParams(q).toString(), m = STOCK[key] ??= {words: [], slots: {}};
  if (!a.shared) stockAsk[key] ??= api('/api/garage/stock?' + key).then(r => { Object.assign(m, r.mods || {}); renderTree(); }).catch(() => { delete stockAsk[key]; });
  return m;
}
const stockAsk = {}, stockReady = v => { const a = v._rep || v._addOf; if (a) { stockMods(a); return Promise.all(Object.values(stockAsk)); } };
function syncAdds(g) {
  const j = woAll(), held = window.DBSL?.held || {};
  g.vehicles = (g.vehicles || []).filter(v => !v._addOf && !v._giveOf);
  const keys = new Set([...Object.keys(j.orders), ...Object.keys(j.sent), ...Object.keys(held)].filter(k => k.startsWith(ADD)));
  for (const k of new Set([...Object.keys(j.orders), ...Object.keys(j.sent), ...Object.keys(held)].filter(k => k.startsWith(GIVE)))) {
    const x = j.orders[k]?._give || j.sent[k]?._give || held[k]?._give;
    if (x) g.vehicles.push({guid: k, _addOf: null, _giveOf: x, model: null, label: 'Garage: ' + x.label, _name: {custom: null, def: x.label}, _where: 'New garage', where: 'garage', key: null,
      mods: {words: [], slots: {}}, modEdit: false, plate: null, ownedFlag: true, nameWords: [], upgrades: {installed: []}, shareable: false});
  }
  for (const k of keys) {
    const a = j.orders[k]?._add || j.sent[k]?._add || held[k]?._add;
    if (!a || j.sent[k]?._remove) continue;
    g.vehicles.push({guid: k, _addOf: a, model: a.model, label: a.label, where: 'garage', spotId: a.spot, key: null, mods: stockMods(a),
      modEdit: true, plate: null, ownedFlag: true, nameWords: [], upgrades: {installed: []}, shareable: false, plateEdit: false});
  }
}
function openSpots(guid, own) {
  const g = S.garage, claimed = new Set(), freed = new Set();
  for (const x of g.vehicles || []) {
    const s = {...sent(x.guid), ...staged(x.guid)};
    for (const k of ['_dup', '_replace', '_add']) if (s[k]?.spot && !(x.guid === guid && k === own)) claimed.add(s[k].spot);
    if (sent(x.guid)._remove && !x._addOf && x.spotId && !x.spotId.includes(':ambient')) freed.add(x.spotId);
  }
  const given = givenSent(), planned = (g.plannedSpots || []).filter(s => given.has(s.property));
  return [...(g.spots || []), ...planned].filter(s => !s.ambient && !s.experimental).map(s => ({...s, open: (s.free || freed.has(s.id)) && !claimed.has(s.id)}));
}
const UNOWNED_KINDS = {garage: 1, safehouse: 1, unavailable: 1, edition: 1};
function garageAbout(p) {
  const m = /^property_(.+?)_garage$/.exec(p.name || '');
  const where = m ? m[1].split('_').map(w => w[0].toUpperCase() + w.slice(1)).join(' ') : '';
  const what = p.kind === 'safehouse' ? 'Safehouse parking' : p.kind === 'unavailable' ? 'Not open in the game yet'
    : p.kind === 'edition' ? 'Comes with an edition' : p.sold ? 'Sold in this save' : p.storyGiven ? 'Unlocked by the story' : 'For sale in the game';
  return {where, what};
}
function groupsOf(g) {
  syncAdds(g);
  const P = Object.fromEntries((g.properties || []).map(p => [p.id, p]));
  const props = Object.fromEntries((g.properties || []).map(p => [p.id, p.label]));
  const glabel = pid => (props[pid] || 'Garage') + (P[pid]?.kind === 'edition' ? ' · edition' : '');
  const names = Object.fromEntries((g.appNames || []).map(a => [a.hash, a.text]));
  const groups = new Map();
  const add = (key, label, order, v) => { if (!groups.has(key)) groups.set(key, {label, order, cars: []}); if (v) groups.get(key).cars.push(v); };
  for (const s of g.spots || []) if (!s.ambient && !s.experimental) add('p-' + s.id.split(':')[0], glabel(s.id.split(':')[0]), 1);
  const removedAt = {};
  for (const v of g.vehicles || []) {
    if (v._giveOf) continue;
    const snt = sent(v.guid), stg = staged(v.guid);
    v._o ??= {model: v.model, label: v.label, mods: v.mods, modEdit: v.modEdit, plate: v.plate};
    const rep = stg._replace || snt._replace;
    if (rep) { Object.assign(v, {model: rep.model, label: rep.label, mods: stockMods(rep), modEdit: true}); v._rep = rep; }
    else { Object.assign(v, {model: v._o.model, label: v._o.label, mods: v._o.mods, modEdit: v._o.modEdit}); delete v._rep; }
    const nm = stg._name || snt._name;
    v._name = rep || v._addOf ? {custom: null, def: v.label} : carName(nm ? {...v, nameWords: nm} : v, names);
    v._registered = rep || v._addOf ? true : !!v.ownedFlag;
    v._plate0 = v._o.plate;
    v.plate = stg._plate ?? snt._plate ?? (rep || v._addOf ? null : v._o.plate);
    v._where = v.where === 'storage' ? (v.storage === 'pool' ? 'Shared vehicle storage' : 'Vehicle storage') : v.where === 'impound' ? 'Impound' : (props[(v.spotId || '').split(':')[0] || v.property] || 'Garage');
    if (snt._remove) { if (v.spotId) removedAt[v.spotId] = v._name.custom || v._name.def; continue; }
    if (rep?.spot) { const pid = rep.spot.split(':')[0]; v._where = props[pid] || 'Garage'; add('p-' + pid, glabel(pid), 1, v); continue; }
    if (v.where === 'storage') add('st-' + v.storage, v.storage === 'pool' ? 'Shared vehicle storage' : 'Vehicle storage', 0, v);
    else if (v.where === 'impound') add('impound', 'Impound', 9, v);
    else { const pid = (v.spotId || '').split(':')[0] || v.property || 'other'; add('p-' + pid, glabel(pid), 1, v); }
  }
  for (const v of g.vehicles || []) {
    const snt = sent(v.guid), dup = staged(v.guid)._dup || snt._dup;
    if (!dup?.spot || snt._remove) continue;
    const pid = dup.spot.split(':')[0];
    add('p-' + pid, glabel(pid), 1, {guid: 'copy-' + v.guid, _copyOf: v, _copySent: !!snt._dup && !staged(v.guid)._dup,
      model: v.model, mods: v.mods, label: v.label, plate: dup.plate || v.plate, _name: {custom: null, def: v.label}, _where: props[pid] || 'Garage', _registered: true});
  }
  for (const s of openSpots()) if (s.open) {
    const pid = s.id.split(':')[0];
    add('p-' + pid, glabel(pid), 1, {guid: 'space-' + s.id, _space: s, _removed: removedAt[s.id], _name: {custom: null, def: 'Empty space'}, _where: props[pid] || 'Garage'});
  }
  const giving = {};
  for (const v of g.vehicles || []) if (v._giveOf) giving[v._giveOf.pid] = v;
  for (const [pid, v] of Object.entries(giving)) if (!givenSent().has(pid) || staged(v.guid)._give) {
    const p = P[pid] || {label: v._giveOf.label};
    add('p-' + pid, glabel(pid), 1, {guid: 'pending-' + pid, _garage: p, _pending: true, _about: garageAbout(p), _name: {custom: null, def: p.label}, _where: ''});
  }
  for (const p of g.properties || []) if (!p.owned && UNOWNED_KINDS[p.kind] && !giving[p.id]) {
    const ab = garageAbout(p);
    add('unowned', 'Unowned Garages', 99, {guid: 'garage-' + p.id, _garage: p, _about: ab, _name: {custom: null, def: p.label}, _where: ab.where, plate: ab.what});
  }
  return [...groups.values()].sort((a, b) => a.order - b.order || a.label.localeCompare(b.label));
}
function renderTree() {
  const tree = $('#tree'), g = S.garage;
  if (!g) { tree.innerHTML = `<p class="empty">${S.save ? (S.garageErr ? esc(S.garageErr) : 'Reading the save…') : 'Pick a save to see your cars.'}</p>`; $('#count').textContent = ''; selectCar(null); return; }
  const q = S.filter.toLowerCase();
  const closed = JSON.parse(localStorage.getItem('dbsl.closed') || '[]');
  const groups = groupsOf(g);
  loadPics();
  const shown = groups.flatMap(x => x.cars).filter(v => !v._space && !v._garage).length;
  $('#count').textContent = `${shown} cars · ${groups.length} places`;
  tree.innerHTML = groups.map(gr => {
    const cars = gr.cars.filter(v => !q || [v._name.custom, v._name.def, v.plate, gr.label].join(' ').toLowerCase().includes(q));
    if (!cars.length) return '';
    return `<div class="group${closed.includes(gr.label) ? ' closed' : ''}"><div class="group-h" data-group="${esc(gr.label)}"><span>${esc(gr.label)}</span><span class="n">${cars.length}</span></div>
      <div class="cars">${cars.map(cardHtml).join('')}</div></div>`;
  }).join('') || '<p class="empty">No cars match.</p>';
}
function fitted(v) { return Object.entries(v.mods?.slots || {}).filter(([, x]) => x && x.part).length; }
const PICS = {state: 'idle'};
async function loadPics() {
  if (PICS.state !== 'idle') return; PICS.state = 'loading';
  try {
    const r = await api('/api/models3d'), base = r?.assets?.base;
    if (!base) throw 0;
    const cp = await fetch(new URL('carpics/manifest.json', base).href).then(x => x.ok ? x.json() : Promise.reject(x.status));
    if (cp?.format !== 'save-garage-carpics/1' || !/^v\d{1,3}$/.test(cp.set || '')) throw 0;
    PICS.dir = new URL(`carpics/${cp.set}/`, base).href;
    PICS.models = cp.models || {}; PICS.state = 'ok';
  } catch { PICS.state = 'none'; }
  renderTree();
}
const picKey = v => (PICS.state === 'ok' && PICS.models[v.model]) || '';
function picHtml(v) {
  const k = picKey(v);
  if (!k) return `<span class="pic none"><svg viewBox="0 0 24 24"><path d="M3 15l2-6h14l2 6v3h-3M6 18H3M7 18a2 2 0 1 0 4 0 2 2 0 0 0-4 0M13 18a2 2 0 1 0 4 0 2 2 0 0 0-4 0"/></svg></span>`;
  const u = w => esc(`${PICS.dir}${k}-${w}.webp`);
  return `<img class="pic" src="${u(320)}" srcset="${u(320)} 320w, ${u(640)} 640w" sizes="(max-width: 900px) 90vw, 24rem" alt="" width="320" height="180" loading="lazy" decoding="async">`;
}
function gTag(v) {
  const s = sent(v.guid), o = staged(v.guid);
  if (o._remove) return '<span class="tag gone">To remove</span>';
  if (v._addOf) return `<span class="tag new">${s._add && !o._add ? 'Added' : 'Adding'}</span>`;
  if (o._replace) return `<span class="tag new">Replacing ${esc(v._o.label)}</span>`;
  if (s._replace) return `<span class="tag new">Replaced ${esc(v._o.label)}</span>`;
  return '';
}
const PLUS_PIC = `<span class="pic none plus"><svg viewBox="0 0 24 24"><path d="M12 5v14M5 12h14"/></svg></span>`;
const EMPTY_PIC = `<span class="pic none"><svg viewBox="0 0 24 24"><path d="M4 20V9l8-5 8 5v11M8 20v-6h8v6"/></svg></span>`;
function cardHtml(v) {
  if (v._space) return `<button class="car space" data-add="${esc(v._space.id)}" aria-label="Add a car to ${esc(v._where)}"><span class="media">${PLUS_PIC}</span><span class="body">
      <span class="name">Empty space</span><span class="def">${esc(v._where)} · space ${(v._space.index ?? 0) + 1}</span>
      <span class="tags"><span class="tag">Add a car</span>${v._removed ? `<span class="tag gone">Removed ${esc(v._removed)}</span>` : ''}</span></span></button>`;
  if (v._pending) return `<div class="car garage-card pending"><span class="media">${EMPTY_PIC}</span><span class="body">
      <span class="name">${esc(v._garage.label)}</span><span class="def">Its spaces open once its work order is signed</span>
      <span class="tags"><span class="tag new">Adding garage</span><span class="tag on-wo">On the work order</span></span></span></div>`;
  if (v._garage) return `<button class="car garage-card" data-give="${esc(v._garage.id)}"><span class="media">${EMPTY_PIC}</span><span class="body">
      <span class="name">${esc(v._garage.label)}</span><span class="def">${esc(v._about.where || 'Location not in the save')}</span>
      <span class="desc">${esc(v._about.what)}</span></span></button>`;
  if (v._copyOf) return `<div class="car copy"><span class="media">${picHtml(v)}<span class="badge registered"><i class="ico registered"></i>Registered</span></span><span class="body">
      <span class="name">${esc(v.label)}</span><span class="def">${esc(v._where)}</span>
      <span class="tags">${v.plate ? `<span class="plate">${esc(v.plate)}</span>` : ''}<span class="tag new">Copy of ${esc(v._copyOf._name.custom || v._copyOf._name.def)}</span>${v._copySent ? '' : '<span class="tag on-wo">On the work order</span>'}</span></span></div>`;
  const n = fitted(v), up = (v.upgrades?.installed || []).length, ch = Object.keys(staged(v.guid)).length;
  return `<button class="car${S.sel === v.guid ? ' sel' : ''}" data-car="${v.guid}">
    <span class="media">${picHtml(v)}<span class="badge ${v._registered ? 'registered' : 'parked'}"><i class="ico ${v._registered ? 'registered' : 'parked'}"></i>${v._registered ? 'Registered' : 'Parked'}</span></span>
    <span class="body">
      <span class="name">${esc(v._name.custom || v._name.def)}</span>
      <span class="def">${v._name.custom ? esc(v._name.def) + ' · ' : ''}${esc(v._where || '')}</span>
      <span class="tags">${v.plate ? `<span class="plate">${esc(v.plate)}</span>` : ''}${n ? `<span class="tag hot">${n} parts</span>` : ''}${up ? `<span class="tag hot">${up} upgrades</span>` : ''}${v.trackerKind ? '<span class="tag">Tracker</span>' : ''}${gTag(v)}${ch ? `<span class="tag on-wo">${ch} change${ch > 1 ? 's' : ''}</span>` : ''}</span>
    </span>
  </button>`;
}
$('#tree').addEventListener('click', e => {
  const h = e.target.closest('[data-group]');
  if (h) { const c = new Set(JSON.parse(localStorage.getItem('dbsl.closed') || '[]')); c.has(h.dataset.group) ? c.delete(h.dataset.group) : c.add(h.dataset.group); localStorage.setItem('dbsl.closed', JSON.stringify([...c])); renderTree(); return; }
  const gv = e.target.closest('[data-give]'); if (gv) { window.dispatchEvent(new CustomEvent('dbsl-give', {detail: gv.dataset.give})); return; }
  const a = e.target.closest('[data-add]'); if (a) { window.dispatchEvent(new CustomEvent('dbsl-add', {detail: a.dataset.add})); return; }
  const b = e.target.closest('[data-car]'); if (b) selectCar(S.sel === b.dataset.car ? null : b.dataset.car);
});
$('#filter').addEventListener('input', e => { S.filter = e.target.value; renderTree(); });

const CAT = {};
async function catalogue(model) {
  if (CAT[model]) return CAT[model];
  const r = await api('/api/garage/mods?model=' + encodeURIComponent(model));
  const labels = Object.fromEntries(((r.models || {})[model] || []).map(x => [x.slot, x.label]));
  return (CAT[model] = {labels, names: r.names || {}});
}
const PERF = [['engine', 'Engine', 4], ['transmission', 'Transmission', 3], ['boost', 'Boost', 1]];
const WHEELS = ['rims', 'wheel_rim_size', 'tyres', 'rims_rear', 'size_rear_test', 'tyres_rear'];
const LIGHTS = ['light_tint_front', 'light_tint_rear', 'exhaust_vfx'];
const level = name => { const m = /(?:Stage|Level)\s*(\d+)/i.exec(name || ''); return m ? +m[1] : name ? 1 : 0; };
async function renderDrawer(v) {
  const d = $('#drawer');
  if (!v) { d.hidden = true; return; }
  d.hidden = false;
  const slots = v.mods?.slots || null;
  let cat = {labels: {}, names: {}};
  if (slots && v.model) { try { cat = await catalogue(v.model); } catch {  } }
  if (S.sel !== v.guid) return;
  const snt = sent(v.guid);
  const part = sl => { const p = sl in snt ? snt[sl] : slots?.[sl]?.part; return p ? String(cat.names[p] || 'Fitted').replace(/^(Sizing|Rear|Front): /, '') : null; };
  const named = sl => cat.labels[sl] && !/^Hidden/i.test(cat.labels[sl]) && cat.names[slots[sl].part];
  const stat = (k, val, stockTxt = 'Stock') => `<div class="stat"><span class="k">${esc(k)}</span><span class="v${val ? '' : ' stock'}">${esc(val || stockTxt)}</span></div>`;
  const ups = new Set(v.upgrades?.installed || []);
  const perfBars = PERF.map(([sl, lab, max]) => { const n = Math.min(max, level(part(sl))); return `<div class="bar">${lab}<i><b style="width:${100 * n / max}%"></b></i><span>${n ? (sl === 'boost' ? 'On' : n + '/' + max) : '—'}</span></div>`; }).join('')
    + ['turbo', 'nitrous'].map(u => `<div class="bar">${u === 'turbo' ? 'Turbo' : 'Nitrous'}<i><b style="width:${ups.has(u) ? 100 : 0}%"></b></i><span>${ups.has(u) ? 'On' : '—'}</span></div>`).join('');
  const body = slots ? Object.entries(slots).filter(([sl, x]) => x?.part && !WHEELS.includes(sl) && !LIGHTS.includes(sl) && !PERF.some(p => p[0] === sl) && !sl.startsWith('respray') && !sl.startsWith('paint') && named(sl))
    .map(([sl]) => stat(cat.labels[sl] || sl, part(sl))).join('') : '';
  const finish = slots ? Object.entries(slots).filter(([sl, x]) => x?.part && (sl.startsWith('respray') || sl.startsWith('paint')) && named(sl))
    .map(([sl]) => stat(cat.labels[sl] || sl, part(sl))).join('') : '';
  d.innerHTML = `<div class="dr-head"><button class="dr-close" data-close-drawer aria-label="Close">✕</button>
      <h3>${esc(v._name.custom || v._name.def)}</h3>${v._name.custom ? `<div class="def">${esc(v._name.def)}</div>` : ''}
      <div class="meta">${v.plate ? `<span class="plate">${esc(v.plate)}</span>` : ''}<span><i class="ico ${v._registered ? 'registered' : 'parked'}" style="width:10px;height:10px;vertical-align:-1px"></i> ${v._registered ? 'Registered' : 'Parked'}</span><span>${esc(v._where || '')}</span></div></div>
    ${slots ? `<div class="dr-sec"><h4>Performance</h4><div class="bars">${perfBars}</div></div>
    <div class="dr-sec"><h4>Wheels</h4>${stat('Wheel', part('rims'))}${stat('Size', part('wheel_rim_size'))}${stat('Tires', part('tyres'))}
      ${stat('Rear wheel', part('rims_rear'), 'Match front')}${stat('Rear size', part('size_rear_test'), 'Match front')}${stat('Rear tires', part('tyres_rear'), 'Match front')}</div>
    <div class="dr-sec"><h4>Body</h4>${body || '<div class="dr-note">All stock</div>'}</div>
    ${finish ? `<div class="dr-sec"><h4>Finishes</h4>${finish}</div>` : ''}
    <div class="dr-sec"><h4>Lights</h4>${stat('Headlights', part('light_tint_front'))}${stat('Tail lights', part('light_tint_rear'))}${stat('Exhaust flames', part('exhaust_vfx'))}</div>`
    : `<div class="dr-sec"><div class="dr-note">This car’s build can’t be read.</div></div>`}
    <div class="dr-sec"><h4>Car</h4>${stat('Owner', v.owner ? v.owner[0].toUpperCase() + v.owner.slice(1) : null, 'Shared')}${stat('Tracker', v.trackerKind, 'None')}</div>`;
}
document.addEventListener('click', e => { if (e.target.closest('[data-close-drawer]')) selectCar(null); });
function selectCar(guid) {
  S.sel = guid;
  const v = (S.garage?.vehicles || []).find(x => x.guid === guid);
  $$('.car').forEach(b => b.classList.toggle('sel', b.dataset.car === guid));
  $$('.actions button').forEach(b => b.disabled = !v && !b.classList.contains('always'));
  renderDrawer(v || null);
}
$$('.actions button').forEach(b => b.onclick = () => {
  if (b.dataset.act === 'modify') { window.dispatchEvent(new CustomEvent('dbsl-modify', {detail: S.sel})); return; }
  window.dispatchEvent(new CustomEvent('dbsl-action', {detail: b.dataset.act}));
});

document.addEventListener('change', e => { if (e.target.matches?.('[data-models-url]')) mpKeep(e.target.value.trim()); });
loadProject(); modelsPoll(); poll();

window.DBSL = {S, api, esc, toast, staged, setStaged, renderTree, selectCar, openSpots, ADD, GIVE, garageAbout};
window.DBSL = {...window.DBSL, stockReady, sent, markSent, orders, renderWoChip, PICS};
