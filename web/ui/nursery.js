// The nursery, as the captain sees it: who lies in the cradles, and for each of them its book. The captain can wake one
// and say something to it, write into the book what they have seen for themselves, and lay something of their own in.
// What one of them answers is no news of the ship and nobody's opinion, so it is laid down just as it came.

import { call } from './ship.js';
import { crayon, face, h, icon, listed, once, rich, sheetOf, when } from './kit.js';
import { afresh, away, bare, held, hold, many, outlives, tame, weight } from './harbour.js';
import { hands, relist } from './lifeboat.js';
import { cradle, lying } from '../art/nursery.js';
import { Sketch } from '../art/sketch.js';

const CALLED = { in: 'laid into its cradle', grown: 'a newer state', first: 'its first words', made: 'the first thing it made', said: 'what it said', measured: 'measured', noticed: 'noticed', guessed: 'guessed', word: 'a word', rest: 'it went to rest', up: 'it is up again' };          // nursery.py has the same
const KINDS = { noticed: 'I noticed', measured: 'I measured', guessed: 'I guess', word: 'Only a word' }, EDITABLE = new Set(['measured', 'noticed', 'guessed', 'word', 'in', 'grown', 'rest', 'up']), PAGES = 12, OLD = 'This has come aboard since the ship was started. It works after her next start.';
const makers = (ship, c, some = c.makers) => listed(some.map(w => (w === 'captain' ? 'you' : ship.name(w)))), aboard = (ship, c) => c.makers.filter(w => w === 'captain' || ship.seat(w)), quoted = t => `“${tame(t)}”`, short = (t, most = 260) => { const x = tame(String(t ?? '').replace(/\s+/g, ' ')).trim(); return x.length > most ? `${x.slice(0, most).trimEnd()}…` : x; };
// Words with their lines as they came: `bare` alone would show the end of each as an odd letter.
const lines = t => String(t).replace(/\r\n?/g, '\n').split('\n').flatMap((l, i) => (i ? ['\n', bare(l)] : [bare(l)]));
// Files have names that a small one may have given them, whole sentences too, so each stands in quotation marks.
const files = (all, most = 6) => bare(listed(all.slice(0, most).map(n => quoted(short(n.length > 60 ? `${n.slice(0, 40)}…${n.slice(-15)}` : n, 60))).concat(all.length > most ? [all.length - most > 1 ? `${all.length - most} more` : 'one more'] : [])));
const STAYS = 'What could be a key by its name does not come along, nor what the ship may not read, links to a folder or out of this one, empty folders, those like venv or node_modules, and hidden files.';          // nursery.py, `_off_disk`
// What each of them answered last, as long as the page is open: its card may be put away before it has thought of something.
const LAST = new WeakMap(), last = ship => LAST.get(ship) || LAST.set(ship, new Map()).get(ship);
const numbers = n => (n ? `made of ${n.toLocaleString('en-GB')} numbers` : null);
function scanTagEnd(s, i) {
  let q = '';
  for (; i < s.length; i++) {
    const c = s[i];
    if (q) { if (c === q) q = ''; } else if (c === '"' || c === "'") q = c; else if (c === '>') return i;
  }
  return -1;
}
function splitSvg(text, allowTruncated = false) {
  const s = String(text ?? ''), n = s.length; let pos = 0, depth = 0, start = -1, end = -1;
  while ((pos = s.indexOf('<', pos)) >= 0) {
    if (s.startsWith('<!--', pos)) { const e = s.indexOf('-->', pos + 4); if (e < 0) break; pos = e + 3; continue; }
    if (s.startsWith('<![CDATA[', pos)) { const e = s.indexOf(']]>', pos + 9); if (e < 0) break; pos = e + 3; continue; }
    const head = s.slice(pos, pos + 5).toLowerCase();
    if (head.startsWith('<svg') && pos + 4 < n && ' \t\r\n/>'.includes(s[pos + 4])) {
      const e = scanTagEnd(s, pos + 4); if (e < 0) break;
      if (s[e - 1] !== '/') { if (depth === 0) start = pos; depth++; }
      pos = e + 1;
    } else if (head === '</svg' && pos + 5 < n && ' \t\r\n>'.includes(s[pos + 5])) {
      const e = s.indexOf('>', pos + 5); if (e < 0) break;
      if (depth > 0 && --depth === 0) { end = e + 1; break; }
      pos = e + 1;
    } else pos++;
  }
  if (start < 0) return null;
  const complete = end > start; if (!complete && !allowTruncated) return null;
  let rawStart = start; const lead = s.slice(0, start).trimEnd();
  if (lead.endsWith('?>')) { const xi = lead.toLowerCase().lastIndexOf('<?xml'); if (xi >= 0 && !lead.slice(xi + 5, -2).includes('?>')) rawStart = xi; }
  return { before: s.slice(0, rawStart).trim(), raw: s.slice(rawStart, complete ? end : n).trim(), after: complete ? s.slice(end).trim() : '', complete };
}
const svgPicture = w => !!w.picture && (w.about === 'an SVG drawing' || /\.svg["”]?$/i.test(w.about || ''));
// Full-window lightbox for any darkroom-rendered nursery picture (never raw untrusted SVG in the DOM).
let lightbox = null;
function expand(src, alt, title = '') {
  lightbox?.close(); const from = document.activeElement;
  const close = () => { if (!lightbox || lightbox.el !== overlay) return; lightbox = null; document.removeEventListener?.('keydown', onKey, true); overlay.remove(); if (from?.isConnected) from.focus?.({ preventScroll: true }); };
  const onKey = e => { if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); close(); } };
  const shut = h('button.tool.close', { type: 'button', title: 'Close', 'aria-label': 'Close', 'data-key': 'lightbox-close', onclick: close }, icon('close', 22));
  const sheet = h('div.lightbox-sheet.paper', { onclick: e => e.stopPropagation() }, h('header', null, h('h3', null, bare(title || 'Rendering')), shut), h('div.lightbox-stage', null, h('img', { src, alt })));
  const overlay = h('div.lightbox', { role: 'dialog', 'aria-modal': 'true', 'aria-label': tame(title || alt || 'Expanded rendering'), tabindex: -1, onclick: e => { if (e.target === overlay) close(); }, onkeydown: onKey }, sheet);
  lightbox = { el: overlay, close }; document.body.append(overlay); document.addEventListener?.('keydown', onKey, true); shut.focus({ preventScroll: true }); return overlay;
}
function pictureView(src, about, title, { onload } = {}) {
  const label = about ? `What it made: ${tame(about)}` : 'What it made', open = () => expand(src, label, title);
  return h('figure.rendered', null, h('button.zoom', { type: 'button', title: 'Expand rendering', 'aria-label': `Expand ${label}`, onclick: once(open) }, h('img.print2', { src, alt: label, onload })),
    h('figcaption.row', null, h('button.subtle', { type: 'button', 'data-key': 'expand', onclick: once(open) }, 'Expand')));
}
// It lies there as in the room, under a blanket with a colour of everybody who made it.
function crib(ship, c, up = false) {
  const e = sheetOf(212, 159, `The cradle of ${quoted(c.name)}`), k = e.height / 154, w = e.width / k; e.paint = () => { const s = new Sketch(e.width, e.height, 1.6 + 2.85 / Math.sqrt(k)); s.move(e.width / 2, e.height - 24 * k, k); s.flat(`M${-w / 2} -130H${w / 2}V24H${-w / 2}Z`, '#a9b6e3'); s.flat(`M${-w / 2} -22H${w / 2}V24H${-w / 2}Z`, '#a9775a'); cradle(s, 0, 0, lying(c, ship.S.seats, up)); const x = e.getContext('2d'); x.clearRect(0, 0, e.width, e.height); x.drawImage(crayon().bake(s, { grain: Math.max(.8, k), seed: c.id, wobble: .7 }), 0, 0); };
  e.paint(); return e;
}

export function nursery(app, o) {
  const { ship, cards } = app;
  const one = c => h('li', null, h('button.frame.crib', { type: 'button', 'data-key': `cradle ${c.id}`, 'aria-label': `${tame(c.name)}${c.wakes || c.rests ? '' : c.there ? ', nobody has said yet what wakes it' : ', nothing lies in it any more'}`, onclick: once(() => small(app, c.id, { back: true })) }, crib(ship, c)), h('b', null, bare(c.name)), h('small', null, bare(c.what), `, by ${makers(ship, c)}`));
  function build(card) {
    if (!card.set) { card.set = true; relist(card, app, build); } const N = ship.S.nursery; if (!N) return h('p.quiet', null, OLD); const up = N.cradles.filter(c => !c.rests), still = N.cradles.filter(c => c.rests);
    return [h('div.from', null, icon('cradle', 76), h('p', null, 'What the crew or you have made that makes something itself: a small mind that has learnt from words, a machine for tunes, a few rules from which a garden grows. Each of them has a cradle here, and a book in which everything stands as what it is: measured, noticed, guessed, or only a kind word. You can wake one, say something to it, and write into its book, like everybody aboard. None of them goes out into the world from here.')),
      h('section', null, h('h3', null, 'In the cradles'), up.length ? h('ul.wall', null, up.map(one)) : h('p.quiet', null, still.length ? 'Nobody just now, and the night light is on.' : 'Nobody yet, and the night light is on.')), still.length ? h('section', null, h('h3', null, 'At rest'), h('ul.wall', null, still.map(one))) : null,
      h('p.after', null, h('button', { type: 'button', 'data-key': 'lay', onclick: once(() => lay(app, null, r => { cards.back(); small(app, r.id, { back: true }, r); })) }, icon('cradle', 24), 'Lay something of yours in'))];
  }
  return cards.show('nursery', 'The nursery', build, { wide: true, ...o });
}

// Something of the captain's own for a cradle, or with `c` a newer state of what lies there. The ship runs on their computer, so it is enough to say where it is.
function lay(app, c, then) {
  const { ship, cards } = app, f = {}, words = 'Lay it in', kin = (ship.S.nursery?.cradles || []).filter(k => k.id !== c?.id && !c?.child_of.some(x => x.id === k.id));
  return cards.show(c ? `lay:${c.id}` : 'lay', c ? `A newer ${quoted(c.name)}` : 'Into a cradle', card => {
    const box = (key, says, most, rows, more) => { const e = f[key] = h(rows ? 'textarea' : 'input', { 'data-key': key, maxlength: most, ...(rows ? { rows } : { type: 'text' }), ...more }); e.value = c?.[key] || ''; return h('label', null, says, e); }, chips = (says, all) => (all.length ? h('div', { role: 'group', 'aria-label': says }, h('p', null, says), h('div.chips', null, all.map(([value, name]) => h('label.chip', null, h('input', { type: 'checkbox', value }), name)))) : null), ticked = e => (e ? [...e.querySelectorAll(':checked')].map(x => x.value) : []);
    // While somebody types, the folders that lie there are named below the line. Nothing says so if there is no such folder yet.
    let asked = '~', wait; const near = h('datalist', { id: 'folders-near' }), names = async under => { asked = under; try { const r = await call('folders', { under }); if (asked === under) near.replaceChildren(...r.here.map(d => h('option', { value: `${under === '/' ? '' : under}/${d.name}` }))); } catch { if (asked === under) near.replaceChildren(); } }, typed = () => { const t = f.path.value.trimStart(), under = t.includes('/') ? t.replace(/\/[^/]*$/, '') || '/' : '~'; clearTimeout(wait); if (under !== asked) wait = setTimeout(() => names(under), 220); };
    const path = box('path', 'Where it lies on your disk, a folder or one file', 4000, 0, { required: true, list: 'folders-near', autocomplete: 'off', autocapitalize: 'off', spellcheck: 'false', oninput: e => { f.path.value = afresh(f.path.value, '~', e.inputType); typed(); } }), by = chips('Who made it with you', ship.S.seats.filter(s => !c?.makers.includes(s.id)).map(s => [s.id, s.name])), from = chips('Which of these it comes from', kin.map(k => [k.id, [bare(k.name), h('small', null, `, by ${makers(ship, k)}`)]]));
    const go = h('button.big', null, words), wrong = h('div.sorry', { role: 'alert', hidden: true }), said = k => { const t = f[k]?.value.trim() || ''; return t && t !== c?.[k] ? { [k]: t } : {}; };          // of a newer one only what is another now, or it would undo what somebody has changed meanwhile
    const put = async e => {
      e.preventDefault(); if (held(go)) return; hold(go, true); go.textContent = 'The ship carries it in…'; wrong.hidden = true;
      try { const r = await call('cradle_lay', { ...(c && { id: c.id }), path: f.path.value.trim(), ...said('name'), ...said('what'), ...said('learnt_from'), ...said('changed'), ...said('wakes_with'), ...said('wish'), makers: ticked(by), child_of: ticked(from).map(Number) }); ship.fresh(0); if (cards.open === card) then(r); else app.toast(`${quoted(f.name.value.trim() || c?.name)} lies in its cradle.`, 'info', 'Look', () => small(app, r.id, {}, r)); } catch (x) { wrong.replaceChildren(tame(x.message)); wrong.hidden = false; wrong.scrollIntoView?.({ block: 'nearest' }); if (cards.open !== card) app.toast(x.message, 'warn'); }
      hold(go, false); go.textContent = words;
    };
    const name = box('name', 'Its name', 80, 0, { required: !c }), what = box('what', 'What it is, in a few words', 240, 0, { required: !c, placeholder: 'a small mind that writes weather reports' }), learnt = box('learnt_from', 'What it has learnt from, or by which rules it goes (encouraged)', 2000, 2, { placeholder: 'e.g. forty sentences about rain, or cellular automata rules' }), line = [box('wakes_with', 'The line that wakes it', 400, 0, { placeholder: c?.line || 'python3 speak.py' }), h('p.quiet', null, `What is said to it comes in on stdin and in $WORDS, and it answers with what it prints, or saves beside itself. If nothing stands here, ${c?.line ? 'it stays the line it was, as long as everything that it names is still in there, or else the ship looks for one itself' : 'the ship looks for the line itself'}.`)], wish = box('wish', 'What you wish it', 600, 0), changed = c ? box('changed', 'What is new about it (encouraged)', 8000, 2, { placeholder: 'what changed since the last state' }) : null, more = h('details', null, h('summary', null, 'More about it'), h('div.maker', null, c ? [name, what] : null, line, wish, by, by && h('p.quiet', null, 'Whoever is named here stays named, and what several have made nobody takes home alone.'), from));
    // The ship may have to be started again before she knows how to do this. What was typed is still there then.
    const old = outlives(card, c ? `lay:${c.id}` : 'lay', () => ({ typed: Object.entries(f).map(([k, e]) => [k, e.value]).filter(([k, v]) => v !== (c?.[k] || '')), ticked: [by, from].map(ticked), open: more.open })); f.path.value = '~/'; for (const [k, v] of old?.typed || []) if (f[k]) f[k].value = v; [by, from].forEach((e, i) => e?.querySelectorAll('input').forEach(x => { x.checked = !!old?.ticked[i].includes(x.value); })); more.open = !!old?.open; names('~');
    return [h('p', null, `The ship makes a copy of it as it is now, and your own stays as it is. ${STAYS}`), h('p', null, c ? `It comes to lie beside the older states, and nothing in them changes. Everybody aboard can read it.${c.rests ? ' From then on it is not at rest any more.' : ''}` : 'Everybody aboard hears of it at once, and can wake it, read its files, and write into its book. It does not have to be finished, or good.'), away(ship.S.nursery?.outside),
      h('form.maker', { onsubmit: put }, path, near, c ? [changed, learnt] : [name, what, learnt], more, wrong, h('p', null, go))];
  }, { back: true });
}

// One of them, and its book. `came`: what the ship has said about it if the captain has just laid it in.
export function small(app, id, o, came = null) {
  const { ship, cards } = app, again = () => cards.refresh(build), at = hands(app, again), find = () => ship.S.nursery?.cradles.find(c => c.id === id), who = w => (w === 'captain' ? 'you' : ship.name(w));
  let say = '', state = 0, gpu = 'auto', woke = last(ship).get(id) || null, kind = 'noticed', text = '', how = '', editing = null, pruneState = 0, home = null, known = !came; const pens = {}, rendered = new Map(), here = () => cards.open?.build === build, show = () => { if (here()) cards.open.body.querySelector('.note, .sorry')?.scrollIntoView?.({ block: 'nearest' }); };          // in a small window its answer lies below the edge
  const wake = async () => {
    await at.run('wake', async () => { woke = null; last(ship).delete(id); woke = await call('cradle_wake', { id, say, ...(state && { state }), ...(gpu !== 'auto' && { gpu }) }); woke.kept = woke.first; last(ship).set(id, woke); if (woke.first) ship.fresh(0); }); show();
    if (woke && !here()) app.toast(`${quoted(find()?.name || 'It')} has answered.`, 'info', 'Look', () => small(app, id));
  };
  const write = () => at.run('write', async () => { await call('cradle_write', { id, kind, text: text.trim(), how: kind === 'measured' ? how.trim() : '' }); text = how = ''; ship.fresh(0); });
  const saveEdit = () => at.run('edit', async () => { const cur = editing; if (!cur) return; await call('cradle_edit', { id, entry: cur.id, text: cur.text.trim(), ...(cur.hasHow ? { how: cur.how.trim() } : {}) }); editing = null; ship.fresh(0); });
  // What it answered, in its own words, and what it has made.
  const answer = (w, shown, name) => {
    const svg = svgPicture(w) && w.said ? splitSvg(w.said, true) : null;
    const print = w.picture ? (w.print ??= pictureView(w.picture, w.about, name, { onload: show })) : null;
    return h('div.note', { role: 'status' }, w.asked ? h('p.quiet.asked', null, 'You said: ', lines(w.asked)) : null,
      svg ? [svg.before ? h('pre', null, lines(svg.before)) : null, print, svg.after ? h('pre', null, lines(svg.after)) : null,
        h('details.raw-svg', { 'data-key': 'raw-svg', open: shown('[data-key=raw-svg]') }, h('summary', null, 'Raw SVG'), h('pre', null, lines(svg.raw))),
        w.more ? h('p.quiet', null, 'It went on after that, but nobody hears more of it at once.') : null]
        : [w.said ? h('pre', null, lines(w.said)) : null, w.more ? h('p.quiet', null, 'It went on after that, but nobody hears more of it at once.') : null, print],
      w.sounds.map(s => (s.node ??= h('p', null, files([s.name]), h('audio', { src: s.at, controls: true })))), w.made.length ? h('p.quiet', null, 'It made ', files(w.made), '.', w.left ? ` ${w.left} more did not come along.` : '') : w.left ? h('p.quiet', null, `It made ${w.left === 1 ? 'something' : `${w.left} files`}, but nothing of it came along. 24 files and 64 MB together are the most by default, and each needs a name that somebody can write down.`) : null,
      w.late ? h('p', null, `It was not done yet when its time was over, after ${Math.round(w.seconds)} seconds.`) : w.code ? h('p', null, `It stopped with exit code ${w.code}.`) : !w.said && !w.made.length && !w.left ? h('p', null, 'It is awake for a moment and says nothing.') : null,
      w.on_gpu ? h('p.quiet', null, 'Woken on the local graphics card.') : null,
      w.trouble && (w.code || w.late || !(w.said || w.made.length || w.left)) ? h('details', { 'data-key': 'trouble', open: shown('[data-key=trouble]') }, h('summary', null, 'What it left for whoever looks after it'), h('pre', null, lines(w.trouble))) : null,
      w.stumbled ? h('p.quiet', null, `Nobody has ${w.said ? 'heard words from it' : 'seen anything of it'} before, but because it stopped with an error this does not count as the first. The next that it gets out without one is kept with its book.`) : null,
      w.first ? h('p', null, w.said ? 'Those were its first words, and they stand in its book now, with yours.' : 'That is the first thing it has ever made. It stands in its book now, and is kept beside it.') : !w.said ? null : w.kept ? h('p.quiet', null, 'It stands in its book.') : h('div.row', null, at.once('keep', 'Keep it in its book', 'One moment…', async () => { await call('cradle_write', { id, kind: 'said', n: w.n }); w.kept = true; ship.fresh(0); })));
  };
  const others = (all, before) => (all.length ? h('p', null, before, all.flatMap((k, i) => [i ? (i === all.length - 1 ? ' and ' : ', ') : '', k.here ? h('button.plain2', { type: 'button', onclick: once(() => small(app, k.id, { back: true })) }, bare(k.name)) : h('span', null, bare(k.name), ', who is not here any more')]), '.') : null);
  const bookSvg = (e, shown, name) => {
    const svg = splitSvg(e.text, true); if (!svg) return h('pre', null, lines(e.text));
    const r = rendered.get(e.id), draw = async () => {
      if (rendered.get(e.id)?.busy) return; rendered.set(e.id, { busy: true }); again();
      try { const got = await call('cradle_render', { id, entry: e.id }); rendered.set(e.id, { ...got, node: pictureView(got.picture, got.about, name) }); }
      catch (x) { rendered.set(e.id, { error: x.message }); }
      again();
    };
    return [svg.before ? h('pre', null, lines(svg.before)) : null,
      r?.node ? r.node : svg.complete ? h('p.row', null, h('button.subtle', { type: 'button', 'data-key': `render-${e.id}`, disabled: !!r?.busy, onclick: once(draw) }, r?.busy ? 'Rendering…' : 'Show rendering')) : h('p.quiet', null, 'Truncated in the book — wake it to render.'),
      r?.error ? h('p.sorry', { role: 'alert' }, tame(r.error)) : null, svg.after ? h('pre', null, lines(svg.after)) : null,
      h('details.raw-svg', { 'data-key': `raw-svg-${e.id}`, open: shown(`[data-key="raw-svg-${e.id}"]`) }, h('summary', null, 'Raw SVG'), h('pre', null, lines(svg.raw)))];
  };
  const page = (e, shown, name) => {
    const canEdit = e.who === 'captain' && EDITABLE.has(e.kind);
    const isEd = editing?.id === e.id;
    return h('li', null, e.who === 'captain' || ship.seat(e.who) ? face(ship, e.who, 34) : icon('book', 34), h('div', null,
      h('small', null, `${CALLED[e.kind] || e.kind} · ${who(e.who)}, ${when(e.ts)} · state ${e.state}`, canEdit && !isEd ? [' · ', h('button.plain2', { type: 'button', 'data-key': `edit-${e.id}`, onclick: () => { editing = { id: e.id, text: e.text || '', how: e.how || '', hasHow: e.kind === 'measured' || !!e.how }; again(); } }, 'Edit')] : null),
      isEd ? form(saveEdit,
        h('textarea', { rows: 2, maxlength: 8000, value: editing.text, 'data-key': 'edit-text', 'aria-label': 'Edit entry', oninput: ev => { editing.text = ev.target.value; } }),
        editing.hasHow ? h('textarea', { rows: 2, maxlength: 8000, value: editing.how, 'data-key': 'edit-how', 'aria-label': 'Edit how', oninput: ev => { editing.how = ev.target.value; } }) : null,
        h('div.row', null, go('edit', 'Save', 'Saving…'), h('button', { type: 'button', onclick: () => { editing = null; again(); } }, 'Cancel')))
        : [e.asked ? h('p.quiet.asked', null, `${e.who === 'captain' ? 'You' : ship.name(e.who)} had said: `, lines(e.asked)) : null, !e.text ? null : ['first', 'said'].includes(e.kind) ? bookSvg(e, shown, name) : e.kind === 'made' ? h('div', null, bare(e.text)) : h('div', null, rich(e.text.split('\n').map(tame).join('\n'))), e.how ? h('p.quiet.asked', null, 'How: ', lines(e.how)) : null]));
  };
  const field = (key, rows, value, put, words, most) => { const e = pens[key] ??= h('textarea', { rows, maxlength: most, value, 'data-key': key, 'aria-label': words, placeholder: words, oninput: e => put(e.target.value) }); if (e.value !== value) e.value = value; return e; };          // the same one every time, or the caret would jump to the end
  const go = (what, words, doing) => { const b = h('button', { 'data-key': what, onclick: once(), onkeydown: e => { if (e.repeat) e.preventDefault(); } }, at.busy === what ? doing : words); if (at.busy) hold(b, true); return b; };
  const form = (fn, ...kids) => h('form.maker', { onsubmit: e => { e.preventDefault(); if (!at.busy) fn(); } }, kids);
  const arrived = (r, c) => h('div.note', { role: 'status' }, h('p', null, `It lies in its cradle, ${many(r.n, 'file')}${r.state > 1 ? `, as state ${r.state}` : ''}.${r.up ? ' It is up again, too.' : ''}`), r.stayed.length ? h('p', null, 'On your disk stayed ', files(r.stayed, 60), `. ${STAYS}`) : null, r.line ? h('p', null, 'It is another line now that wakes it: ', h('code', null, bare(r.line))) : null, c.line ? null : h('p', null, r.runs[1] ? ['There are several programs in it, ', files(r.runs), ', and the ship does not know which of them wakes it'] : 'The ship has found nothing in it that it could start', ', so it sleeps for now. If something in there lets it speak, lay it in once more, with the line that does it.'));
  // What only those can do who have made it. Whoever has made it with somebody does not take it away alone.
  const mine = c => {
    const all = aboard(ship, c).filter(w => w !== 'captain');
    if (c.states.length > 1 && !c.states.includes(pruneState)) pruneState = c.states[0];
    return h('section', null, h('h3', null, all.length ? 'It is yours as well' : 'It is yours'), h('div.row', null, h('button', { type: 'button', 'data-key': 'newer', onclick: once(() => lay(app, c, r => { came = r; cards.back(); })) }, 'Lay in a newer state'), at.answer('rest', c.rests ? 'Ask it to get up again' : 'Let it go to rest', 'One moment…', async () => { await call('cradle_rest', { id, on: !c.rests }); ship.fresh(0); }), all.length ? null : at.twice('home', 'Take it home', 'Yes, take it home', 'The ship carries it home…', async () => { home = [(await call('cradle_home', { id })).at, c.states]; ship.fresh(0); if (!here()) app.toast(`${quoted(c.name)} is home. It lies on your disk now, in ${tame(home[0])}.`); })),
      c.states.length > 1 ? h('div.row.after', null, h('select', { 'data-key': 'prune-state', 'aria-label': 'State to prune', onchange: e => { pruneState = +e.target.value; } }, c.states.map(n => { const x = h('option', { value: n }, `State ${n}`); x.selected = n === pruneState; return x; })), at.twice('prune', 'Remove state', 'Yes, remove this state', 'Removing…', async () => { await call('cradle_prune', { id, state: pruneState }); ship.fresh(0); })) : null,
      at.sorry('rest', 'home', 'prune'), h('p.quiet', null, `At rest it keeps its cradle and its book, and nobody wakes it. ${all.length ? 'Because it is not yours alone, you cannot take it home alone either. You can still keep a copy.' : c.states.length ? 'Taken home, it lies on your own disk with all its states and its book, and here no more.' : 'Only its book can still go home, and then it lies here no more.'}`));
  };

  async function build(card) {
    if (!card.set) { card.set = true; relist(card, app, build); card.off.push(() => lightbox?.close()); } if (home) return h('p', { role: 'status' }, home[1].length ? 'It is home. With all its states and its book it lies on your disk now, in ' : 'Its book is home. It lies on your disk now, in ', h('code', null, bare(home[0])), '.', home[1].length ? ` If you ever want it here again, lay in the folder ${home[1].at(-1)} in there${home[1].length > 1 ? ', its newest state' : ''}. It gets a new book then.` : ''); if (!ship.S.nursery) return h('p.quiet', null, OLD);
    if (find()) known = true; else if (known) return h('p.quiet', null, 'That one does not lie here any more. Whoever made it has taken it home.');          // what has only just come the lists do not know yet
    const c = await call('cradle', { id }), shown = s => !!card.body.querySelector(s)?.open, book = [...c.book].reverse(), old = book.slice(PAGES), now = c.states.at(-1); card.h.replaceChildren(bare(c.name)); card.el.setAttribute('aria-label', tame(c.name)); if (!c.states.includes(state)) state = 0;
    const gpuPick = ship.S.nursery?.gpu ? h('label', null, 'Where it wakes', h('select', { 'data-key': 'gpu', onchange: e => { gpu = e.target.value; } }, [['auto', 'Auto (local GPU when needed)'], ['gpu', 'Local GPU'], ['cpu', 'CPU only']].map(([v, t]) => { const x = h('option', { value: v }, t); x.selected = v === gpu; return x; }))) : null;
    return [h('div.from.crib', null, h('div.frame', null, crib(ship, c, at.busy === 'wake')), h('span', null, h('b', null, bare(c.what)), h('small', null, `by ${makers(ship, c)}, laid in ${when(c.ts)}`), h('small', null, [numbers(c.numbers), c.states[1] ? `state ${c.state}` : null, weight(c.bytes)].filter(Boolean).join(' · ')))), came?.state === c.state ? arrived(came, c) : null,
      c.wish ? h('blockquote', null, 'A wish for it: ', bare(c.wish)) : null, c.learnt_from ? h('p', null, h('b', null, 'Learnt from: '), bare(c.learnt_from)) : null, others(c.child_of, 'It comes from '), others(c.children, 'From it came '),
      h('section', null, h('h3', null, 'Wake it'), c.rests ? h('p.quiet', null, `It is at rest, and nobody wakes it any more.${aboard(ship, c).length ? ` ${makers(ship, c, aboard(ship, c)).replace(/^you/, 'You')} can ask it to get up again.` : ''}`) : !c.there ? h('p.quiet', null, 'What lay in it is not here any more, because the ship has gone back to an earlier day. Whoever has made it can lay it in once more.') : !c.line ? h('p.quiet', null, 'Nobody has said yet what wakes it, so it sleeps.')
        : [form(wake, field('say', 2, say, v => { say = v; }, 'What do you say to it?', 8000), c.states[1] ? h('label', null, 'Which of its states', h('select', { 'data-key': 'state', onchange: e => { state = +e.target.value; } }, [...c.states].reverse().map(n => { const x = h('option', { value: n === now ? 0 : n }, n === now ? 'As it is now' : `As it was in state ${n}`); x.selected = n === now ? !state : state === n; return x; }))) : null, gpuPick, h('p', null, go('wake', woke ? 'Wake it again' : 'Wake it', 'It opens its eyes…'))), woke && at.busy !== 'wake' ? answer(woke, shown, c.name) : null]), at.sorry('wake', 'keep', 'write', 'edit', 'export'),
      h('section', null, h('h3', null, 'Its book'), form(write, h('label', null, 'Something for it from you', h('select', { 'data-key': 'kind', onchange: e => { kind = e.target.value; again(); } }, Object.entries(KINDS).map(([k, t]) => { const x = h('option', { value: k }, t); x.selected = k === kind; return x; }))), field('text', 2, text, v => { text = v; }, 'What should stand there?', 8000), kind === 'measured' ? field('how', 2, how, v => { how = v; }, 'How (encouraged): with what, on what, how often, and what chance reaches there', 8000) : null, h('p', null, go('write', 'Write it in', 'One moment…'))),
        h('ol.log2.pages', null, book.slice(0, PAGES).map(e => page(e, shown, c.name))), old.length ? h('details.done', { open: shown('details.done') }, h('summary', null, many(old.length, 'older entry', 'older entries')), h('ol.log2.pages', null, old.map(e => page(e, shown, c.name)))) : null),
      h('details', { 'data-key': 'files', open: shown('[data-key=files]') }, h('summary', null, `What lies in the cradle, ${many(c.files.length, 'file')}`), h('ul.plain', null, c.files.slice(0, 200).map(f => h('li', null, bare(f.name), h('small', null, ` ${weight(f.bytes)}`)))), c.line ? h('p.after', null, 'This wakes it: ', h('code', null, bare(c.line))) : null, c.first.length ? h('p.after', null, 'The first thing it made: ', files(c.first), '.') : null, h('p.quiet', null, 'On your disk it is in ', h('code', null, bare(c.at)), c.first.length ? [', and the first thing it made is beside that, in ', h('code', null, 'first')] : '', '.'),
        h('p.after', null, at.once('export', 'Keep a copy', 'Copying…', async () => { const r = await call('cradle_export', { id }); app.toast(`A copy of ${quoted(c.name)} lies on your disk now, in ${tame(r.at)}.`); }))),
      c.makers.includes('captain') ? mine(c) : null];
  }
  return cards.show(`cradle:${id}`, tame(find()?.name) || 'In the nursery', build, o);
}

// ---- what the captain hears of it --------------------------------------------------------------------
const TOO = ' You are in it too, as one of those who made it.';
// What happened there, as a sentence that begins with a name.
export function tale(ship, d, who) {
  const name = quoted(d.name), text = short(d.text || ''), said = d.asked ? ` with ${quoted(short(d.asked, 160))}` : '';
  return { in: `lays ${name} into a cradle in the nursery: ${tame(d.what)}.${who !== 'captain' && d.makers?.includes('captain') ? TOO : ''}`, grown: `lays a newer ${name} into its cradle.${text ? ` “${text}”` : ''}${d.joined?.includes('captain') ? TOO : ''}`, first: `wakes ${name}${said}, and it says its first words: “${text}”`, made: `wakes ${name}${said}, and it makes something for the first time: ${text}.`, woke: `wakes ${name}${said}. ${text ? `It answers: “${text}”` : d.made ? `It makes ${tame(d.made)}.` : 'It says nothing.'}`,
    wrote: d.kind === 'said' ? `keeps in the book of ${name} what it said: “${text}”` : `writes into the book of ${name}${d.kind === 'word' ? '' : `, as ${d.kind}`}: “${text}”`, rest: `lets ${name} go to rest.`, up: `asks ${name} to get up again.`, home: `takes ${name} home, onto ${who === 'captain' ? 'your' : ship.they(who).her} own computer.` }[d.do] || '';
}
export function heard(app, ev) {
  const { ship } = app, d = ev.data, look = () => small(app, d.id), s = ship.they(ev.who).s; if (ev.who === 'captain' || app.cards.open?.key === `cradle:${d.id}`) return;
  if (d.makers?.includes('captain') && ['wrote', 'grown', 'rest', 'up'].includes(d.do)) app.toast(`${ship.name(ev.who)} ${tale(ship, d, ev.who)}`, 'info', 'Look', look);          // one that is the captain's as well
  if (d.do === 'in') app.toast(`${ship.name(ev.who)} ${s ? 'has' : 'have'} laid ${quoted(d.name)} into a cradle in the nursery.${d.makers?.includes('captain') ? TOO : ''}`, 'info', 'Look', look);
  if (d.do === 'made') app.toast(`${quoted(d.name)} in the nursery has made something for the first time: ${tame(d.text)}.`, 'info', 'Look', look);
  if (d.do === 'first') app.toast(`${quoted(d.name)} in the nursery has said its first words, to ${ship.name(ev.who).replace(/^The /, 'the ')}.`, 'info', 'Look', look);
}
