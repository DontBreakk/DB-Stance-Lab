
export const CAL_DEF = {
  measured: true,
  rideFactory: false,
  rideOffset: 0,
  airDrop: 0,
  rideScale: 1,
  flush: 0,
  tuck: 0.5,
  flushStock: false,
  track: 0,
  camberPivot: 1,
  camberScale: 1,
  rimScale: 1,
  tyreWidth: 1,
  tyreRadius: 1,
};
const KEY = 'dbsl.calib2',   // 2: the tyres follow the game's rule; tuning done against the old ones is dropped
   UIKEY = 'dbsl.calib.ui';
const load = (k, def) => { try { const o = JSON.parse(localStorage.getItem(k) || '{}'); return o && typeof o === 'object' ? o : {}; } catch { return {}; } };
export const CAL = {...CAL_DEF};
for (const [k, v] of Object.entries(load(KEY))) if (k in CAL_DEF && typeof v === typeof CAL_DEF[k]) CAL[k] = v;
const save = () => { try { localStorage.setItem(KEY, JSON.stringify(Object.fromEntries(Object.entries(CAL).filter(([k, v]) => v !== CAL_DEF[k])))); } catch {} };
export const calSig = () => JSON.stringify(CAL);
export const calChanged = () => Object.keys(CAL_DEF).some(k => CAL[k] !== CAL_DEF[k]);

const DEVKEY = 'dbsl.dev';
let DEVTOOLS = false;
export const devMode = () => { try { return DEVTOOLS && localStorage.getItem(DEVKEY) === '1'; } catch { return false; } };
// Experimental hashes (owner, 20 Dec 2026): untested word-only options (Experimental lights) stay hidden unless a
// developer turns them on here. Without the devtools folder they are always hidden.
const EXPKEY = 'dbsl.exphash';
export const expHash = () => { try { return DEVTOOLS && localStorage.getItem(EXPKEY) === '1'; } catch { return false; } };
// How Wheels and Stance are set: handles on the 3D car, or the sliders and buttons from before (owner, 29 Dec 2026). One at a time.
const CTLKEY = 'dbsl.controls';
export const legacy = () => { try { return localStorage.getItem(CTLKEY) === 'legacy'; } catch { return false; } };
function setLegacy(on) { try { on ? localStorage.setItem(CTLKEY, 'legacy') : localStorage.removeItem(CTLKEY); } catch {} window.dispatchEvent(new CustomEvent('dbsl-controls', {detail: on})); }
// The game's shop pictures on the wheel and tire cards instead of our own renders (owner, 31 Dec 2026).
const SHOPKEY = 'dbsl.shopimg';
export const shopImages = () => { try { return localStorage.getItem(SHOPKEY) === '1'; } catch { return false; } };
function setShop(on) { try { on ? localStorage.setItem(SHOPKEY, '1') : localStorage.removeItem(SHOPKEY); } catch {} window.dispatchEvent(new CustomEvent('dbsl-shopimg', {detail: on})); }
// Experimental scenery behind the car (owner, 31 Dec 2026): 'workshop' or none.
const SCNKEY = 'dbsl.scenery';
export const scenery = () => { try { return localStorage.getItem(SCNKEY) || ''; } catch { return ''; } };
function setScenery(v) { try { v ? localStorage.setItem(SCNKEY, v) : localStorage.removeItem(SCNKEY); } catch {} window.dispatchEvent(new CustomEvent('dbsl-scenery', {detail: v})); }
function setExp(on) { try { on ? localStorage.setItem(EXPKEY, '1') : localStorage.removeItem(EXPKEY); } catch {} window.dispatchEvent(new CustomEvent('dbsl-exphash', {detail: on})); }
function setDev(on) { try { on ? localStorage.setItem(DEVKEY, '1') : localStorage.removeItem(DEVKEY); } catch {} window.dispatchEvent(new CustomEvent('dbsl-devmode', {detail: on})); }
(function devInit() {
  const chip = document.getElementById('chip-settings'), brand = document.querySelector('.top .brand');
  if (!chip || !brand) return;
  const show = () => { chip.hidden = false; };
  show();
  fetch('/api/project', {cache: 'no-store'}).then(r => r.json()).then(j => { DEVTOOLS = !!j.devtools; if (!DEVTOOLS) return;
    if (expHash()) window.dispatchEvent(new CustomEvent('dbsl-exphash', {detail: true})); if (devMode()) window.dispatchEvent(new CustomEvent('dbsl-devmode', {detail: true})); }).catch(() => {});
  let clicks = [];
  brand.addEventListener('click', () => { if (!DEVTOOLS) return; const now = Date.now(); clicks = clicks.filter(t => now - t < 10000); clicks.push(now); if (clicks.length >= 3) { clicks = []; show(); chip.click(); } });
  let pop = null;
  const close = () => { pop?.remove(); pop = null; document.removeEventListener('pointerdown', away, true); };
  const away = e => { if (pop && !pop.contains(e.target) && !chip.contains(e.target)) close(); };
  chip.addEventListener('click', () => {
    if (pop) { close(); return; }
    pop = document.createElement('div'); pop.className = 'set-pop'; pop.setAttribute('role', 'dialog'); pop.setAttribute('aria-label', 'Settings');
    pop.innerHTML = `<h4>Settings</h4><div class="set-ctl" role="radiogroup" aria-label="Wheel and stance controls"><b>Wheel and stance controls</b>
      ${[['', '3D handles', 'Click a part on the car and drag its arrows'], ['legacy', 'Legacy controls', 'The sliders and buttons from before']].map(([k, n, t]) => `<button role="radio" data-ctl="${k}" aria-checked="${legacy() === !!k}"><b>${n}</b><small>${t}</small></button>`).join('')}</div>
      <label class="set-row"><span><b>In-game shop images <em class="exp">Experimental</em></b><small>Shows the game's own shop pictures for wheels and full tires. The few without one get our own in the same view</small></span><input type="checkbox" data-shopimg${shopImages() ? ' checked' : ''}></label>
      <label class="set-row"><span><b>Workshop scenery <em class="exp">Experimental</em></b><small>Puts the car in a small workshop with a two-post lift. Raise and lower it with the arrows on the right post</small></span><input type="checkbox" data-scenery${scenery() ? ' checked' : ''}></label>
      ${DEVTOOLS ? `<label class="set-row"><span><b>Developer mode</b><small>Shows Calibrate visuals in Modify, to tune how the 3D view draws every car</small></span><input type="checkbox" data-dev${devMode() ? ' checked' : ''}></label>
      <label class="set-row"><span><b>Experimental hashes</b><small>Shows the untested Experimental lights section in Modify &gt; Body</small></span><input type="checkbox" data-exp${expHash() ? ' checked' : ''}></label>` : ''}
      <p class="set-about">DB Stance Lab ${window.DBSL?.S?.st?.version ? 'V' + window.DBSL.S.st.version : ''}. Based on Save Garage by NotHGM (<a href="https://github.com/NotHGM/save-garage" target="_blank" rel="noopener">https://github.com/NotHGM/save-garage</a>).</p>`;
    const r = chip.getBoundingClientRect(); pop.style.top = r.bottom + 8 + 'px'; pop.style.right = Math.max(8, innerWidth - r.right) + 'px';
    document.body.append(pop);
    pop.querySelectorAll('[data-ctl]').forEach(b => b.addEventListener('click', () => { setLegacy(!!b.dataset.ctl); pop.querySelectorAll('[data-ctl]').forEach(x => x.setAttribute('aria-checked', x === b)); }));
    pop.querySelector('[data-dev]')?.addEventListener('change', e => { setDev(e.target.checked); if (!e.target.checked) { UI.open = false; saveUI(); } });
    pop.querySelector('[data-shopimg]').addEventListener('change', e => setShop(e.target.checked));
    pop.querySelector('[data-scenery]').addEventListener('change', e => setScenery(e.target.checked ? 'workshop' : ''));
    pop.querySelector('[data-exp]')?.addEventListener('change', e => setExp(e.target.checked));
    document.addEventListener('pointerdown', away, true);
  });
})();

const UI = {open: false, mode: 'beside', opacity: 0.5, ref: null, refs: null, ...load(UIKEY)};
const saveUI = () => { try { localStorage.setItem(UIKEY, JSON.stringify({open: UI.open, mode: UI.mode, opacity: UI.opacity})); } catch {} };
export const calOpen = () => UI.open && devMode();
export function calToggle(on = !UI.open) { UI.open = on; saveUI(); }

const GROUPS = [
  ['Measured in game', [
    ['measured', 'Use Hash Lab’s measurements', null]]],
  ['Ride height', [
    ['rideOffset', 'Offset', -10, 10, 0.5, v => `${v > 0 ? '+' : ''}${v} cm`],
    ['airDrop', 'Air parked', -10, 4, 0.5, v => `${v > 0 ? '+' : ''}${v} cm`],
    ['rideScale', 'Word strength', 0, 2, 0.05, v => `×${v.toFixed(2)}`],
    ['rideFactory', 'Against factory', null]]],
  ['Wheel offset', [
    ['flush', 'Flush to fender', 0, 1.5, 0.05, v => `×${v.toFixed(2)}`],
    ['tuck', 'Tyre top inside lip', -3, 5, 0.25, v => `${v} cm`],
    ['flushStock', 'Flush stock wheels', null],
    ['track', 'Track', -8, 8, 0.5, v => `${v > 0 ? '+' : ''}${v} cm`],
    ['camberPivot', 'Camber pivot', 0, 1, 0.05, v => v === 0 ? 'centre' : v === 1 ? 'tyre top' : v.toFixed(2)],
    ['camberScale', 'Camber strength', 0, 2, 0.05, v => `×${v.toFixed(2)}`]]],
  ['Tyres', [
    ['rimScale', 'Rim size', 0.8, 1.2, 0.01, v => `×${v.toFixed(2)}`],
    ['tyreRadius', 'Tyre height', 0.85, 1.15, 0.01, v => `×${v.toFixed(2)}`],
    ['tyreWidth', 'Tyre width', 0.7, 1.4, 0.01, v => `×${v.toFixed(2)}`]]]];
const ROW = Object.fromEntries(GROUPS.flatMap(([, rows]) => rows.map(r => [r[0], r])));

const VIEWS = {rear: [[-2.1, 0.75, 4.3], [-0.2, 0, 0.7]], front: [[-2.0, 0.7, -4.4], [-0.1, 0, -0.8]], side: [[-5.2, 0.45, 0], [0, 0.1, 0]], wheel: null};

export function calMount(host, ctx) {
  host.querySelector('.cal')?.remove(); host.querySelector('.cal-ref')?.remove();
  host.classList.toggle('calib', calOpen());
  if (!calOpen()) return;
  const {esc} = ctx, el = document.createElement('aside'), pic = document.createElement('div');
  el.className = 'cal'; pic.className = 'cal-ref';
  host.append(pic, el);
  const refsOf = () => (UI.refs || []).filter(r => r.guid === ctx.guid);
  const fmt = k => { const r = ROW[k]; return r[2] === null ? '' : r[5](CAL[k]); };
  const draw = () => {
    const mine = refsOf();
    if (!mine.some(r => r.file === UI.ref)) UI.ref = mine[0]?.file || null;
    const n = new Map(); for (const r of UI.refs || []) n.set(r.guid, (n.get(r.guid) || 0) + 1);
    el.innerHTML = `<header><b>Calibrate visuals</b><button class="cal-x" data-cal="close" aria-label="Close">×</button></header>
      <p class="cal-note">Changes only how the 3D view draws every car. Nothing is written to a car or the save.</p>
      <label class="cal-car"><span>Car</span><select data-cal="car">${ctx.cars.map(c => `<option value="${c.guid}"${c.guid === ctx.guid ? ' selected' : ''}>${n.get(c.guid) ? '● ' : ''}${esc(c.name)}${c.plate ? ' · ' + esc(c.plate) : ''}</option>`).join('')}</select></label>
      <div class="cal-refs">${mine.map(r => `<button class="cal-th${r.file === UI.ref ? ' on' : ''}" data-ref="${r.file}" title="${esc(r.label)}"><img src="calib/${r.file}" alt=""><span>${esc(r.label)}</span><i data-del="${r.file}" title="Remove this photo">×</i></button>`).join('')}
        <label class="cal-add" title="Add an in-game photo of this car"><input type="file" accept="image/jpeg,image/png,image/webp" data-cal="add" hidden>+ Photo</label></div>
      ${mine.find(x => x.file === UI.ref)?.cam ? `<p class="cal-match">Camera solved from this photo (${mine.find(x => x.file === UI.ref).cam.err} px). Overlay lines the 3D view up with it${UI.mode === 'overlay' ? ` <button data-cal="rematch">Re-match</button>` : ''}</p>` : ''}
      ${mine.length ? `<div class="cal-seg">${[['beside', 'Beside'], ['overlay', 'Overlay'], ['off', 'Hide']].map(([k, l]) => `<button data-mode="${k}" class="${UI.mode === k ? 'on' : ''}">${l}</button>`).join('')}</div>
        ${UI.mode === 'overlay' ? `<label class="cal-row"><span>Photo opacity</span><input type="range" min="0.1" max="0.9" step="0.05" value="${UI.opacity}" data-cal="opacity"></label>` : ''}` : ''}
      <div class="cal-seg cal-views">${[['rear', 'Rear ¾'], ['front', 'Front ¾'], ['side', 'Side'], ['wheel', 'Rear wheel']].map(([k, l]) => `<button data-view="${k}">${l}</button>`).join('')}</div>
      ${GROUPS.map(([t, rows]) => `<section><h6>${t}<button data-reset="${rows.map(r => r[0]).join(',')}">Reset</button></h6>${rows.map(([k, l, lo, hi, st]) => lo === null
        ? `<label class="cal-row cal-tog"><span>${l}</span><input type="checkbox" data-k="${k}"${CAL[k] ? ' checked' : ''}></label>`
        : `<label class="cal-row"><span>${l}<b id="cal-v-${k}">${fmt(k)}</b></span><input type="range" min="${lo}" max="${hi}" step="${st}" value="${CAL[k]}" data-k="${k}"></label>`).join('')}</section>`).join('')}
      <footer><button data-cal="reset">Reset all</button><button data-cal="copy">Copy settings</button></footer>`;
    const r = mine.find(x => x.file === UI.ref);
    const matched = r?.cam && UI.mode === 'overlay';
    pic.className = `cal-ref ${r && UI.mode !== 'off' ? UI.mode : 'off'}${matched ? ' matched' : ''}`;
    if (matched) matchSoon(ctx.viewer, r.cam);
    pic.innerHTML = r ? `<img src="calib/${r.file}" alt="${esc(r.label)}">` : '';
    pic.style.opacity = UI.mode === 'overlay' ? UI.opacity : '';
  };
  let t = 0;
  const changed = () => { save(); clearTimeout(t); t = setTimeout(() => { ctx.redraw(); const r = refsOf().find(x => x.file === UI.ref); if (r?.cam && UI.mode === 'overlay') matchSoon(ctx.viewer, r.cam, 250); }, 60); };
  el.addEventListener('input', e => {
    const k = e.target.dataset.k;
    if (k && ROW[k][2] !== null) { CAL[k] = +e.target.value; el.querySelector('#cal-v-' + k).textContent = fmt(k); changed(); }
    if (e.target.dataset.cal === 'opacity') { UI.opacity = +e.target.value; pic.style.opacity = UI.opacity; saveUI(); }
  });
  el.addEventListener('change', async e => {
    const k = e.target.dataset.k;
    if (k && ROW[k][2] === null) { CAL[k] = e.target.checked; changed(); }
    if (e.target.dataset.cal === 'car') ctx.open(e.target.value);
    if (e.target.dataset.cal === 'add' && e.target.files[0]) {
      const f = e.target.files[0];
      const res = await fetch(`/api/calib/add?guid=${ctx.guid}&label=${encodeURIComponent(f.name.replace(/\.[^.]+$/, '').slice(0, 40))}`, {method: 'POST', headers: {'Content-Type': 'application/octet-stream'}, body: f});
      if (res.ok) { UI.refs = (await res.json()).refs; UI.ref = refsOf().at(-1)?.file || null; draw(); }
    }
  });
  el.addEventListener('click', async e => {
    const b = e.target.closest('button, i[data-del]');
    if (!b) return;
    if (b.dataset.del) {
      e.stopPropagation();
      if (!confirm('Remove this photo from the calibration set? Its copy here is deleted (the original stays where it was).')) return;
      const res = await fetch(`/api/calib/remove?file=${b.dataset.del}`, {method: 'POST'});
      if (res.ok) { UI.refs = (await res.json()).refs; draw(); }
      return;
    }
    if (b.dataset.ref) { UI.ref = b.dataset.ref; if (UI.mode === 'off') UI.mode = 'beside'; saveUI(); draw(); }
    if (b.dataset.mode) { UI.mode = b.dataset.mode; saveUI(); draw(); }
    if (b.dataset.view) setView(ctx.viewer(), b.dataset.view);
    if (b.dataset.reset) { for (const k of b.dataset.reset.split(',')) CAL[k] = CAL_DEF[k]; changed(); draw(); }
    if (b.dataset.cal === 'reset') { Object.assign(CAL, CAL_DEF); changed(); draw(); }
    if (b.dataset.cal === 'rematch') { const r = refsOf().find(x => x.file === UI.ref); if (r?.cam) matchCam(ctx.viewer(), r.cam); }
    if (b.dataset.cal === 'close') { calToggle(false); calMount(host, ctx); }
    if (b.dataset.cal === 'copy') {
      const txt = JSON.stringify(Object.fromEntries(Object.entries(CAL).filter(([k, v]) => v !== CAL_DEF[k]))) || '{}';
      try { await navigator.clipboard.writeText(txt); b.textContent = 'Copied'; } catch { prompt('Calibration settings', txt); }
      setTimeout(() => { b.textContent = 'Copy settings'; }, 1500);
    }
  });
  draw();
  if (!UI.refs) fetch('/api/calib', {cache: 'no-store'}).then(r => r.ok ? r.json() : {refs: []}).then(j => { UI.refs = j.refs || []; if (el.isConnected) draw(); }).catch(() => {});
}

function matchCam(v, c) {
  if (!v?.camera || !v.scene) return false;
  let body = null;
  v.scene.traverse(o => { if (!body && o.name === 'vehicle') body = o.children[0]; });
  if (!body) return false;
  body.updateMatrixWorld(true);
  const e = body.matrixWorld.elements, at = (p, w) => [0, 1, 2].map(i => e[i] * p[0] + e[4 + i] * p[1] + e[8 + i] * p[2] + w * e[12 + i]);
  const pos = at(c.pos, 1), f = at(c.fwd, 0), n = Math.hypot(...f) || 1;
  v.spin = false;
  v.camera.fov = c.fovy; v.camera.updateProjectionMatrix();
  v.camera.position.set(...pos); v.controls.target.set(pos[0] + f[0] / n * 3, pos[1] + f[1] / n * 3, pos[2] + f[2] / n * 3); v.controls.update();
  v.render?.();
  return true;
}
function matchSoon(getV, c, wait = 0) {
  let n = 0;
  const go = () => { const v = getV(); if (v?.loaded && matchCam(v, c)) return; if (++n < 40) setTimeout(go, 250); };
  setTimeout(go, wait);
}

function setView(v, k) {
  if (!v?.camera) return;
  let p, t, fov = 46;
  if (k === 'wheel') {
    let w = null;
    v.scene.traverse(o => { if (!w && o.name === 'wheel_lr') w = o; });
    if (!w) return;
    const c = w.getWorldPosition(v.camera.position.clone()), s = Math.sign(c.x) || -1;
    p = [c.x + s * 1.0, c.y + 0.55, c.z + 3.2]; t = [c.x + s * 0.05, c.y + 0.12, c.z + 0.1]; fov = 24;
  } else [p, t] = VIEWS[k];
  v.spin = false;
  v.camera.fov = fov; v.camera.updateProjectionMatrix();
  v.camera.position.set(...p); v.controls.target.set(...t); v.controls.update();
  v.render?.();
}
