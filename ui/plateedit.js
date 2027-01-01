// DB Stance Lab: THE PLATE EDITOR, over the 3D car. A small card beside the plate that was clicked, and the designs along the
// bottom. Every pick shows on the car at once and goes to the car's order like any other part.
import {tip} from './tips.js';

const DESIGN = 'plate_front_rear', FRAME = 'plate_base';
const GROUPS = [['Leonida', /^(Leonida (Classic|Oranges|Bass|Flamingo)|City$|County$|State$|State Trooper)/], ['Other states', /^(Gloriana|Alderney|Allied Crystal|Liberty City|New Austin|North Yankton|San Andreas|U\.S\. Government)/],
  ['Nature', /Protect|Endangered|Pollinated|Beaches|Swamps|Gators|Oceanarium|Climate|Mangrove|Orca/], ['Sport', /Jackals|Flamingos|Narcos|Copperheads|Fairway|Rod Out|Raceway|Shooting|Diving|Your Lane|Rifle|B\.E\.N/],
  ['College', /College|UVC|Cognitio|Burgess/], ['Service', /Veteran|Troops|Navy|Army|Marine Corps|Air Force|Firefighters|Heroes|Space Corps|Air Station/], ['Fun', /./]];
const groupOf = n => GROUPS.find(([, re]) => re.test(n))[0];

export function plateEditor(X) {        // X: what the editor asks of the parts screen
  const {root, esc} = X;
  let side = null, pop = null, strip = null, cat = 'All', q = '', last = {}, err = '';
  const spots = () => X.viewer()?.plates || null;
  const rows = () => X.cat().plates || [];
  const rowOf = w => rows().find(r => r[0] === w || r[1] === w) || null;
  const words = sl => X.opts(sl);
  const list = () => rows().filter(r => words(DESIGN).includes(r[0]) || words(DESIGN).includes(r[1])).sort((a, b) => GROUPS.findIndex(g => g[0] === groupOf(a[4])) - GROUPS.findIndex(g => g[0] === groupOf(b[4])) || a[4].localeCompare(b[4]));
  const mode = () => { const w = X.cur(DESIGN); return w == null ? 'none' : rowOf(w)?.[1] === w ? 'small' : 'big'; };
  const frameWord = (w, m) => { const s = X.cat().frameSmall || {}, big = Object.keys(s).find(k => s[k] === w); return m === 'small' ? s[w] || (w == null || big ? w : 'ff32a607') : big || w; };
  const frames = () => { const s = X.cat().frameSmall || {}, small = Object.values(s); return words(FRAME).filter(w => w == null || small.includes(w) === (mode() === 'small')); };
  const setFrame = w => { if (X.slot(FRAME) && (w != null || words(FRAME).includes(null)) && (w == null || words(FRAME).includes(w))) X.set(FRAME, w); };
  function setMode(m) {
    const now = mode(); if (m === now) return;
    if (now !== 'none') last = {row: rowOf(X.cur(DESIGN)), frame: X.cur(FRAME)};
    if (m === 'none') { X.set(DESIGN, null); setFrame(null); return X.changed(); }
    const r = (now === 'none' ? last.row : rowOf(X.cur(DESIGN))) || list().find(x => x[4] === 'Leonida Oranges') || list()[0];
    X.set(DESIGN, r[m === 'small' ? 1 : 0]);
    setFrame(frameWord(now === 'none' ? last.frame ?? '00d34c67' : now === 'small' && last.frame && !Object.values(X.cat().frameSmall || {}).includes(last.frame) ? last.frame : X.cur(FRAME), m));
    X.changed();
  }
  function design(r) {
    // a design picked for an empty front place needs the plate that has a front one
    const m = mode(), small = m === 'small' && side !== 'f';
    X.set(DESIGN, small ? r[1] : r[0]);
    if (m === 'none') setFrame(frameWord(last.frame ?? '00d34c67', 'big')); else if (m === 'small' && !small) setFrame(frameWord(X.cur(FRAME), 'big'));
    X.changed();
  }
  const step = (arr, i, d) => arr[(i + d + arr.length) % arr.length];
  const shown = () => list().filter(r => (cat === 'All' || groupOf(r[4]) === cat) && (!q || r[4].toLowerCase().includes(q)));

  function modes() {
    const f = !!spots()?.spot('f'), r = !!spots()?.spot('r'), one = !(f && r);
    return [['big', one ? 'Plate' : 'Both', ''], ...(r ? [['small', one ? 'Small plate' : 'Rear only', 'plateRear']] : []), ['none', 'No plate', words(DESIGN).includes(null) ? 'plateNone' : 'plateMust']];
  }
  function draw() {
    if (!pop) return;
    const w = X.cur(DESIGN), row = rowOf(w), fw = X.cur(FRAME), m = mode(), hasFrame = X.slot(FRAME) && frames().length > 1, i = pop.querySelector('input');
    const nav = (k, name, off) => `<div class="pe-nav"><button data-pe="${k}" data-d="-1" aria-label="Previous ${k}"${off ? ' disabled' : ''}>‹</button><span><small>${k[0].toUpperCase() + k.slice(1)}</small><b>${esc(name)}</b></span><button data-pe="${k}" data-d="1" aria-label="Next ${k}"${off ? ' disabled' : ''}>›</button></div>`;
    pop.querySelector('.pe-rest').innerHTML = `${nav('design', w == null ? 'No plate' : row?.[4] || X.name(DESIGN, w))}${hasFrame ? nav('frame', fw == null ? 'None' : X.name(FRAME, fw).replace(/ \(motorcycle size\)$/, ''), m === 'none') : ''}
      <div class="pe-modes" role="group" aria-label="Which plates">${modes().map(([k, l, t]) => `<button data-mode="${k}" class="${k === m ? 'on' : ''}"${t ? tip(t) : ''}${k === 'none' && t === 'plateMust' ? ' aria-disabled="true"' : ''}>${l}</button>`).join('')}</div>${m === 'small' ? '<p class="pe-note">Motorcycle size: the game’s only rear-only plate.</p>' : m === 'none' ? '<p class="pe-note">Not tested in game yet.</p>' : ''}`;
    pop.querySelector('.pe-err').textContent = err;
    i.classList.toggle('bad', !!err);
    const l = shown(), sig = cat + '|' + q + '|' + l.length, row_ = strip.querySelector('.pe-row');
    strip.querySelectorAll('[data-pcat]').forEach(b => b.classList.toggle('on', b.dataset.pcat === cat));
    if (row_.dataset.sig !== sig) {
      row_.dataset.sig = sig;
      row_.innerHTML = l.map(r => `<button data-art="${r[2]}" title="${esc(r[4])}">${r[3] ? `<img src="mm-hq/tex_${r[3]}.png" loading="lazy" alt="">` : '<i>No picture</i>'}<span>${esc(r[4])}</span></button>`).join('') || '<p class="dim">Nothing matches</p>';
    }
    let on = null;
    row_.querySelectorAll('[data-art]').forEach(b => { const x = b.dataset.art === row?.[2]; b.classList.toggle('on', x); if (x) on = b; });
    if (on && last.scrolled !== row[2] + sig) { last.scrolled = row[2] + sig; row_.scrollLeft = on.offsetLeft - row_.clientWidth / 2 + on.offsetWidth / 2; }
  }
  // Beside the plate; at the edge when the plate is out of sight.
  function place(at) {
    if (!pop) return;
    const W = pop.parentElement.clientWidth, H = pop.parentElement.clientHeight - strip.offsetHeight, w = pop.offsetWidth, h = pop.offsetHeight, top = 60;
    let x = W - w - 16, y = top;
    if (at) { x = at.r + 22 + w < W - 8 ? at.r + 22 : at.l - 22 - w > 8 ? at.l - 22 - w : x; y = Math.max(top, Math.min(H - h - 8, (at.t + at.b) / 2 - h / 2)); }
    pop.style.transform = `translate(${Math.round(Math.max(8, Math.min(x, W - w - 8)))}px, ${Math.round(Math.max(8, y))}px)`;
  }
  function open(s) {
    const P = spots(); if (!P || !X.slot(DESIGN)) return;
    if (!P.spot(s)) s = P.spots[0]?.side; if (!s) return;
    const view = root.querySelector('.mod-view');
    if (!pop) {
      cat = 'All'; q = ''; err = ''; last = {};
      pop = Object.assign(document.createElement('div'), {className: 'plate-pop'}); pop.setAttribute('role', 'dialog'); pop.setAttribute('aria-label', 'Plate');
      const ok = X.canText();
      pop.innerHTML = `<div class="pe-top"><input maxlength="8" autocomplete="off" spellcheck="false" aria-label="Plate text" placeholder="PLATE" value="${esc(X.text())}"${ok ? '' : ' disabled'}><button class="pe-done" data-pe="done">Done</button></div>
        <p class="pe-err" role="status"></p>${ok ? '' : '<p class="pe-note">This car’s plate text can’t be changed.</p>'}<div class="pe-rest"></div>`;
      strip = Object.assign(document.createElement('div'), {className: 'plate-strip'});
      strip.innerHTML = `<div class="pe-h"><div class="pills">${['All', ...GROUPS.map(g => g[0]).filter(g => list().some(r => groupOf(r[4]) === g))].map(g => `<button class="pill" data-pcat="${g}">${g}</button>`).join('')}</div><input class="find" type="search" placeholder="Search designs" aria-label="Search designs"></div><div class="pe-row"></div>`;
      view.append(strip, pop); view.classList.add('plating');
      pop.addEventListener('click', click); strip.addEventListener('click', click);
      pop.querySelector('input').addEventListener('input', type);
      strip.querySelector('.find').addEventListener('input', e => { q = e.target.value.trim().toLowerCase(); draw(); });
      strip.querySelector('.pe-row').addEventListener('wheel', e => { if (Math.abs(e.deltaY) > Math.abs(e.deltaX)) { e.preventDefault(); e.currentTarget.scrollLeft += e.deltaY; } }, {passive: false});
    }
    side = s; P.sel = s; P.after = place; P.look(s); draw(); P.place();
  }
  function close(fly = true) {
    if (!pop) return;
    const P = spots(); pop.remove(); strip.remove(); pop = strip = null; side = null;
    root.querySelector('.mod-view')?.classList.remove('plating');
    if (P) { P.sel = null; P.after = null; P.setText(X.text()); if (fly) P.back(); else P.home = null; P.place(); }
  }
  function type(e) {
    const i = e.target, at = i.selectionStart; i.value = i.value.toUpperCase().replace(/[^A-Z0-9 ]/g, ''); i.setSelectionRange(at, at);
    const t = i.value.trim().replace(/\s+/g, ' ');
    err = X.check(t); spots()?.setText(t || X.saved());
    if (!err) X.setText(t);
    draw();
  }
  function click(e) {
    e.stopPropagation();
    const b = e.target.closest('button'); if (!b || b.disabled || b.getAttribute('aria-disabled')) return;
    const d = b.dataset;
    if (d.pe === 'done') { close(); X.done(); }
    else if (d.pcat) { cat = d.pcat; draw(); }
    else if (d.mode) { setMode(d.mode); if (d.mode === 'small' && side === 'f') open('r'); }
    else if (d.art) design(rows().find(r => r[2] === d.art));
    else if (d.pe === 'design') { const l = shown().length ? shown() : list(); design(step(l, Math.max(l.findIndex(r => r[2] === rowOf(X.cur(DESIGN))?.[2]), d.d < 0 ? 0 : -1), +d.d)); }
    else if (d.pe === 'frame') { const l = frames(); setFrame(step(l, l.indexOf(X.cur(FRAME)), +d.d)); X.changed(); }
  }
  return {open, close, draw, get isOpen() { return !!pop; }, get typing() { return pop?.querySelector('input')?.value.trim().replace(/\s+/g, ' '); }};
}
