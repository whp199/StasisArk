// The captain's own projects, open to the girls: which folder, who may do what with it, and the pull requests that come back.
// Titles, names of files and diffs are somebody else's words. They are laid down as text and never as markup, and what would hide in them is shown.

import { call } from './ship.js';
import { face, h, icon, listed, rich, when } from './kit.js';

const num = n => n.toLocaleString('en-GB'), many = (n, one, all = `${one}s`) => `${num(n)} ${n === 1 ? one : all}`, short = id => id.slice(0, 7);
const WORDS = 'No One Two Three Four Five Six Seven Eight Nine Ten Eleven Twelve'.split(' '), spelled = (n, ...a) => (WORDS[n] ? `${WORDS[n]} ${many(n, ...a).split(' ').slice(1).join(' ')}` : many(n, ...a));          // a sentence does not begin with a 9
const hold = (b, on) => b.setAttribute('aria-disabled', String(on)), held = b => b.getAttribute('aria-disabled') === 'true';          // a button that waits keeps the focus, as in people.js
// After `change` this one stands where it stood, whatever has come above it.
const still = (e, change) => { const box = e.closest('.body'), y = e.getBoundingClientRect().top; change(); if (box) box.scrollTop += e.getBoundingClientRect().top - y; };

// ---- somebody else's words -----------------------------------------------------------------
// Letters that a screen swallows, and those that turn the rest of a line around, so that it reads otherwise than it runs.
const ODD = /[\x00-\x08\x0a-\x1f\x7f-\x9f\xad\u034f\u061c\u115f\u1160\u17b4\u17b5\u180b-\u180f\u200b\u200c\u200e\u200f\u2028-\u202e\u2060-\u206f\u2800\u3164\ufe00-\ufe0d\ufeff\uffa0\ufff9-\ufffb\u{e0000}-\u{e0fff}]|(?<!\p{Emoji})[\ufe0e\ufe0f]|(?<![\p{Extended_Pictographic}\p{Emoji_Modifier}\ufe0f])\u200d/gu;
const mark = c => { const n = c.codePointAt(0); return h('i.odd', { title: 'A letter that one would not see' }, n < 32 ? String.fromCodePoint(0x2400 + n) : `‹${n.toString(16).toUpperCase().padStart(4, '0')}›`); };
// The text with all of them made visible. A node and not a string, so that `h` leaves every letter as it is.
export function bare(text) {
  const t = String(text ?? ''), out = document.createDocumentFragment(); let at = 0; if (t.search(ODD) < 0) return document.createTextNode(t);
  for (const m of t.matchAll(ODD)) { out.append(t.slice(at, m.index), mark(m[0])); at = m.index + m[0].length; } out.append(t.slice(at)); return out;
}
// A few of them in a sentence, each in bold: a, b and c, or a, b and 34 more.
const some = (all, most = 6) => { const few = all.slice(0, all.length > most + 1 ? most : most + 1), more = all.length - few.length; return few.flatMap((n, i) => [i ? (i === few.length - 1 && !more ? ' and ' : ', ') : null, h('b', null, bare(n))]).concat(more ? ` and ${more} more` : []); };
const tame = t => String(t ?? '').replace(ODD, '');          // for the middle of a sentence of ours
const told_ = t => rich(String(t ?? '').split('\n').map(tame).join('\n'));          // and what they tell

// A name as git writes it: in quotes, with the bytes of every unusual letter as numbers, and with a tab behind it if there is a space in it.
const BACK = { a: 7, b: 8, t: 9, n: 10, v: 11, f: 12, r: 13 };
const named = s => { s = s.replace(/\t$/, ''); if (s[0] !== '"') return s; const b = [], e = new TextEncoder(); for (const [, o, c, t] of s.slice(1, -1).matchAll(/\\([0-7]{3})|\\(.)|([^\\]+)/gsu)) b.push(...(o ? [parseInt(o, 8)] : c ? [BACK[c] ?? c.charCodeAt(0)] : e.encode(t))); return new TextDecoder().decode(Uint8Array.from(b)); };
// A diff, file by file: {path, was, born, gone, mode, lines: [[sign, number, text]]}, and in `left` what stands between them in a line of its own.
// The lines of a piece are counted, as its head says, so nothing that stands in a file can pass for the beginning of another one. And behind the first
// line of our own nothing is a diff any more: a name is in it, and somebody may have written a whole diff into the name of a file.
export function leaves(diff) {
  const all = [], left = []; let f = null, a = 0, b = 0, was = 0, now = 0, m;
  for (const line of String(diff ?? '').split('\n')) {
    const c = line[0];
    if (was > 0 || now > 0) { if (c === '\\') f.lines.push(['\\', 0, '']); else if (c === '+') { now--; f.lines.push(['+', b++, line.slice(1)]); } else if (c === '-') { was--; f.lines.push(['-', a++, line.slice(1)]); } else { was--; now--; a++; f.lines.push([' ', b++, line.slice(1)]); } }
    else if (left.length) left.push(line); else if (line.startsWith('diff --git ')) { const both = line.slice(11); const path = named(both.slice((both.length + 1) / 2)).slice(2); if (all.at(-1)?.path === path) f = all.at(-1); else all.push(f = { path, lines: [] }); }          // the same name twice; if they differ, two lines further down say so. A file that becomes a link comes as two pieces: gone, and born
    else if (!f) { if (line.trim()) left.push(line); }
    else if ((m = line.match(/^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@ ?(.*)/s))) { [a, was, b, now] = [+m[1], +(m[2] ?? 1), +m[3], +(m[4] ?? 1)]; f.lines.push(['@', b, m[5]]); }
    else if ((m = line.match(/^(?:rename|copy) (from|to) (.*)/s))) f[m[1] === 'to' ? 'path' : 'was'] = named(m[2]);
    else if ((m = line.match(/^(new file|deleted file|new) mode (\d+)/))) f[{ 'new file': 'born', 'deleted file': 'gone', new: 'mode' }[m[1]]] = m[2];
    else if (c === '\\') f.lines.push(['\\', 0, '']); else if (/^GIT binary/.test(line)) f.raw = true;
    else if (line.trim() && !f.raw && !/^(index |--- |\+\+\+ |old mode |(dis)?similarity |Binary files )/.test(line)) left.push(line);
  }
  return { all, left: left.filter(l => l.trim()) };
}

// ---- one file of it ----------------------------------------------------------------------------
const KIND = { '+': 'plus', '-': 'minus', ' ': 'same', '@': 'gap', '\\': 'gap' }, WIDEST = 2000, sum = (plus, minus) => (plus || minus ? h('small.sum', null, h('i.plus', null, `+${num(plus)}`), ' ', h('i.minus', null, `−${num(minus)}`)) : null);
function lay({ lines }) {
  const text = lines.filter(([c]) => !'@\\'.includes(c)), windows = text.length && text.every(([, , t]) => t.endsWith('\r'));          // every line ends as on Windows: that is no news
  return h('pre.diff', null, lines.map(([c, n, t], i) => {
    if (c === '\\') return h('span.gap', null, 'No line break at the end.'); if (c === '@') return i || n > 1 ? h('span.gap', null, `Line ${num(n)}${t ? ' · ' : ''}`, bare(t)) : null;
    const s = windows ? t.slice(0, -1) : t; return h(`span.${KIND[c]}`, { 'data-n': n }, bare(c + s.slice(0, WIDEST)), s.length > WIDEST ? h('i.odd', null, `… and ${num(s.length - WIDEST)} letters more in this line`) : null);
  }));
}
const RUN = '100755', LINK = '120000';
// What a file is besides its lines, in a word or two, and what there is to say if it has none.
const weight = n => (n < 1e6 ? `${Math.ceil(n / 1000)} KB` : `${(n / 1e6).toFixed(1)} MB`);
const traits = (f, d) => [d?.born ? (d.gone ? 'another kind of file now' : 'new') : (d ? d.gone : f.gone) && 'taken away', f.hollow && !['link', 'module'].includes(f.kind) && 'empty now', { binary: `not text${f.size ? `, ${weight(f.size)}` : ''}`, link: 'a link', module: 'another repository' }[f.kind], (d?.born === RUN || d?.mode === RUN) && 'can be run', d?.mode && d.mode !== RUN && d.mode !== LINK && 'can no longer be run', !d && 'too long to show'].filter(Boolean);
const rest = what => h('span.rest', null, ` The command at the end brings all of ${what}.`);          // only while there is one (.settled)
const instead = (f, d) => (f.kind === 'binary' ? 'This is not text, so there is nothing to read here.' : !d ? ['This one is too long to be shown here.', rest('it')] : d.born ? 'An empty file.' : d.gone ? 'It was empty.' : d.was ? 'It only has another name now.' : 'Only what one may do with it has changed.');
// What is long stays folded, and is only laid down when somebody unfolds it.
function leaf(f, d, open) {
  const e = h('details.leaf', { open, ontoggle: () => e.open && fill() }, h('summary', null, h('span', null, f.was && f.was !== f.path ? [bare(f.was), ' → '] : null, h('b', null, bare(f.path)), traits(f, d).map(t => [' ', h('i.tag', null, t)])), sum(f.plus, f.minus))), fill = () => { if (e.childElementCount < 2) e.append(d?.lines.length ? lay(d) : h('p.quiet', null, instead(f, d))); };
  e.fill = fill; if (open) fill(); return e;
}
// All of them, the short ones open until there is enough to read. `at` finds one by its name.
// The ship writes one and the same sign for every letter that would hide in a name (HIDDEN in harbour.py), so two names may look alike in its list. Then the lines tell which is which.
const plainly = s => s.replace(/[\x00-\x1f\x7f-\x9f\xad\u061c\u200b\u200e\u200f\u2028-\u202e\u2060-\u206f\ufeff\ufff9-\ufffb\u{e0000}-\u{e0fff}]/gu, '\ufffd');
const SHORT = 160, ENOUGH = 420, long = d => (d?.lines || []).reduce((n, [, , t]) => n + 1 + (t.length > WIDEST ? SHORT : t.length / 100), 0);
function sheaf(p, total) {
  const { all, left } = leaves(p.diff), at = new Map(), every = [], by = new Map(), alike = new Map(), size = (d, c) => d.lines.filter(l => l[0] === c).length; let n = 0;
  for (const d of all) { const k = plainly(d.path); by.has(k) ? by.get(k).push(d) : by.set(k, [d]); } for (const f of p.files) { const k = plainly(f.path); alike.set(k, (alike.get(k) || 0) + 1); }
  const add = (f, d) => { const k = long(d), open = k > 0 && k <= SHORT && n + k <= ENOUGH, e = leaf(f, d, open); if (open) n += k; every.push(e); if (!at.has(f.path)) at.set(f.path, e); };
  for (const f of p.files) { const k = plainly(f.path), some = by.get(k) || [], i = some.findIndex(d => alike.get(k) === 1 || (size(d, '+') === f.plus && size(d, '-') === f.minus)); add(f, i < 0 ? undefined : some.splice(i, 1)[0]); }
  for (const d of [...by.values()].flat()) add({ path: d.path, was: d.was, plus: size(d, '+'), minus: size(d, '-'), kind: 'text' }, d);          // whatever the list does not know is there all the same
  const folded = () => every.some(e => !e.open), b = h('button', { type: 'button', onclick: () => { const on = folded(); for (const e of every) e.open = on; name(); } }), name = () => { b.textContent = folded() ? 'Unfold all' : 'Fold all'; };
  for (const e of every) e.addEventListener('toggle', name); name();
  return { at, all: [h('div.row', null, h('h3', null, 'What it changes'), every.length > 1 ? b : null), every.length ? every : p.why && p.state === 'open' ? null : h('p.quiet', null, p.why ? bare(p.why) : 'Nothing any more.'), total > p.files.length && (every.length || p.command) ? h('p.quiet', null, every.length ? `And ${many(total - p.files.length, 'file')} more.` : `${spelled(total, 'file')}.`, rest(total === 1 ? 'it' : 'them')) : null, left.filter(t => !(total > p.files.length && t.startsWith('Left out here, because there are so many'))).map(t => h('p.quiet', null, bare(t)))] };
}

// ---- a pull request --------------------------------------------------------------------------------
const DONE = { taken: 'taken in', declined: 'not this time', withdrawn: 'taken back', closed: 'ended with the project' }, became = p => ((p.how || p.taken?.how) === 'branch' ? 'taken as a branch' : DONE[p.state]), LAST = 20;          // the ship sends no more of those that are done
const done_ = ship => (ship.S.pulls || []).filter(p => p.to === 'captain' && p.state !== 'open');
export const waiting = ship => (ship.S.pulls || []).filter(p => p.to === 'captain' && p.state === 'open');
// One line of a list. It says `for whom` if that is not the captain.
export const slip = (app, p) => h('li', null, h(`button.envelope${p.fresh && p.to === 'captain' ? '.new' : ''}`, { type: 'button', 'data-key': `pull:${p.id}`, onclick: () => pull(app, p.id, { back: true }) }, face(app.ship, p.who, 34), h('span', null, h('b', null, bare(p.title)), h('small', null, [`${app.ship.name(p.who)}${p.to === 'captain' ? '' : `, for ${app.ship.name(p.to)}`}`, p.on, when(p.updated), became(p), p.words ? many(p.words, 'comment') : null].filter(Boolean).map(t => t.replaceAll(' ', '\u00a0')).join('\u00a0· '))), sum(p.plus, p.minus)));

export function pull(app, id, o) {
  const { ship, cards } = app;
  return cards.show(`pull:${id}`, 'A pull request', async card => {
    card.el.classList.add('code'); let p = await call('pull', { id }), next = null, turn = 0, since = 0, doing = false, missed = false, sheet; ship.fresh(0);          // now it has been seen
    const w = ship.they(p.who), name = ship.name(p.who), mine = p.to === 'captain', from = () => (ship.S.given || []).find(g => g.id === p.given), off = () => p.why || from()?.away || '', into = () => p.taken?.into || from()?.branch || 'the project', says = t => h('li', null, face(ship, t.who, 30), h('div', null, h('small', null, `${ship.name(t.who)}, ${when(t.ts)}`), told_(t.text)));
    const about = h('small'), words = h('blockquote'), talk = h('ol.log2', { 'aria-live': 'polite' }), before = h('div.before'), told = h('p', { role: 'status', tabindex: -1 }), row = h('div.row'), wrong = h('div.sorry', { role: 'alert', hidden: true }), files = h('section.sheaf'), count = h('summary'), own = h('ul.plain.commits'), steps = h('details', null, count, own), code = h('code'), tools = h('details', null, h('summary', null, 'Look at it with your own tools'), h('p.row', null, code, h('button', { type: 'button', onclick: () => navigator.clipboard.writeText(p.command).then(() => app.toast('It is on your clipboard.'), () => getSelection().selectAllChildren(code)) }, 'Copy it')), h('p.quiet', null, 'It only fetches the commits and changes nothing of yours. After that they are called ', h('code', null, 'FETCH_HEAD'), ', for example in ', h('code', null, 'git diff HEAD...FETCH_HEAD'), '.'));
    const pen = h('textarea.hand', { rows: 1, maxlength: 2000, 'aria-label': `A line for ${name}`, oninput: () => keep() }), slot = `pull:${id}`, keep = () => { pen.value.trim() ? localStorage.setItem(slot, pen.value) : localStorage.removeItem(slot); hint(); grow(); }, along = h('small', { hidden: true }, 'Your line goes along.'), hint = () => { along.hidden = !pen.value.trim() || !row.childElementCount; }, grow = () => { pen.style.height = 'auto'; pen.style.height = `${Math.min(190, pen.scrollHeight + 5)}px`; }; pen.value = localStorage.getItem(slot) || '';          // half an answer lies there until it is said

    const act = async (what, b) => {
      if (held(b)) return; const text = pen.value.trim(); if (what === 'say' && !text) { pen.focus(); return; } const all = [...card.body.querySelectorAll('.strip button, .answer button')], slow = setTimeout(() => { told.textContent = 'One moment…'; }, 450); all.forEach(x => hold(x, true)); doing = true; wrong.hidden = true;
      try { const n = await call('pull_do', { id, do: what, ...(text && { text }), ...(['take', 'branch'].includes(what) && { tip: p.tip, base: p.base }) }); pen.value = pen.value.trim() === text ? '' : pen.value.replace(text, '').trimStart(); keep(); meet(n); ship.fresh(0); if (what !== 'say') told.focus({ preventScroll: true }); }          // the button that was pressed is gone
      catch (e) { wrong.replaceChildren(...rich(e.message)); wrong.hidden = false; paint(p); missed = true; if (cards.open !== card) app.toast(e.message, 'warn'); }
      clearTimeout(slow); all.forEach(x => hold(x, 'no' in x.dataset)); doing = false; if (missed) look();
    };
    // Only what is different is laid down anew, and whatever had the focus keeps it: events arrive while somebody stands on a button.
    const renew = (box, what, make) => { const key = JSON.stringify(what); if (box.key === key) return; box.key = key; const a = document.activeElement, on = box !== told && box.contains(a) && a.textContent; box.replaceChildren(...make().flat(3).filter(Boolean)); if (on) ([...box.querySelectorAll('button')].find(b => b.textContent === on) || told).focus({ preventScroll: true }); };
    const button = (what, text, more = {}) => { const { why, big, ...rest } = more, b = h(`button${big ? '.big' : ''}`, { type: 'button', ...rest, title: why || null, onclick: () => act(what, b) }, text); return b; }, say = button('say', 'Say it');
    // It does not fit: the captain sees what is said in their name before it is said.
    const ask = () => { const it = listed(p.collides.slice(0, 6).map(tame)), t = !p.collides.length ? `It does not fit into ${into()}: the two have no commit in common. Could you fetch, and begin your branch from there?` : `It does not fit into ${into()} any more: ${it}${p.collides.length > 6 ? ` and ${p.collides.length - 6} more` : ''} ${p.collides.length === 1 ? 'has' : 'have'} changed on my side too. Could you fetch, bring your branch up to date and push it again?`; if (!pen.value.includes(t)) pen.value = [pen.value.trim(), t].filter(Boolean).join('\n\n'); keep(); pen.focus(); };
    const jump = path => { const e = sheet.at.get(path); if (!e) { app.toast(`It is not among the files shown here.${p.command ? ' The command at the end brings all of them.' : ''}`); return; } e.open = true; e.fill(); e.scrollIntoView({ block: 'start' }); e.firstChild.focus({ preventScroll: true }); };
    const state = () => {
      const t = p.taken, at = into(), by = p.by && p.by !== 'captain' ? ship.name(p.by) : '';          // whoever has decided, if it was not the captain
      if (p.state === 'closed') return `You have closed ${p.on} to them, and this has ended with it.`; if (p.state === 'withdrawn') return `${name} ${w.s ? 'has' : 'have'} taken it back.`; if (p.state === 'declined') return `${by || (mine ? 'You' : ship.name(p.to))} said: not this time.`;
      if (p.lost) return t.how === 'branch' ? `It was taken as the branch ${tame(t.into)}, and that branch is not in your repository any more.` : ['It was taken in', t.how === 'hand' ? null : [' as ', h('code', null, short(t.commit))], `. Since then ${tame(t.into)} was turned back or written anew, and the ship does not find it in there any more.`];
      if (p.state === 'taken') return !t ? 'It is taken in.' : t.how === 'hand' ? (mine ? `Everything in it is in ${tame(t.into)} now. It came there with your own git, with another pull request, or just as the ship went off.` : `Somebody has merged it with git, and it is in ${tame(t.into)} now.`) : t.how === 'branch' ? [`It lies in your repository as the branch ${tame(t.into)}, at `, h('code', null, short(t.commit)), '. None of your files was touched.'] : [by ? `${by} ${ship.they(p.by).s ? 'has' : 'have'} taken it in. ` : null, `It is in ${tame(t.into) || 'the project'} now, ${t.how === 'merge' ? 'with the merge' : 'as'} `, h('code', null, short(t.commit)), '.', t.at ? [' The files in ', h('code', null, t.at), ' have changed with it.'] : null];
      if (next) return `${name} ${w.s ? 'has' : 'have'} pushed something new. What you see here is the one from before.`; if (!mine) return `${ship.name(p.to)} decides about this one.`;
      if (off()) return bare(off()); return p.in_already ? `Everything in it is in ${at} already, so there is nothing left to take in.` : p.fits ? `It ${p.behind ? 'still ' : ''}fits into ${at}${p.behind ? `, though ${at} has gone on by ${many(p.behind, 'commit')} since` : ''}.` : `It does not fit into ${at}${p.collides.length ? ' any more' : ''}.`;
    };
    const paint = n => {
      const all = !sheet, new_ = all || n.diff !== p.diff || n.tip !== p.tip, had = talk.childElementCount; p = n; const open = p.state === 'open' && mine, can = open && !p.in_already && !next;
      card.h.replaceChildren(bare(p.title)); about.replaceChildren(`${p.on} · `, bare(p.branch), ` · ${p.state === 'open' ? `opened ${when(p.ts)}` : `${became(p)}, ${when(p.updated)}`}`); if (all || words.dataset.text !== p.text) { words.dataset.text = p.text; words.replaceChildren(...told_(p.text)); words.hidden = !p.text?.trim(); }
      still(all ? card.el : pen, () => { talk.append(...p.talk.slice(had).map(says)); talk.hidden = !p.talk.length; });
      const last = p.talk.at(-1); if (!doing && p.talk.length > had && last.who === 'captain' && last.text === pen.value.trim()) { pen.value = ''; keep(); }          // it was said in another window
      const unseen = open && p.goes > p.files.filter(f => f.gone || f.hollow).length; renew(before, [open, can, p.fits, p.collides, p.stirs, unseen, p.passing], () => [!p.fits && can ? h('div.note', null, h('p', null, p.collides.length ? ['In the meantime ', into(), ' has changed in the same places, in ', some(p.collides), '. '] : `It has no commit in common with ${into()}. `, `${name} can bring it up to date, or you take it as a branch and join the two yourself.`), h('p', null, h('button', { type: 'button', onclick: ask }, `Tell ${w.them}`))) : null,
        unseen ? h('div.note', null, h('p', null, 'It takes ', h('b', null, many(p.goes, 'file')), ` away, or what is in ${p.goes === 1 ? 'it' : 'them'}, and not all of that is in the list here. The command at the end brings all of it.`)) : null,
        p.passing?.length && open ? h('div.note', null, h('p', null, 'Something large came and went in its commits: ', some(p.passing.map(f => `${f.path} (${weight(f.size)})`)), '. At the end it is gone again, but your history keeps it if you take this in.')) : null,
        p.stirs.length && open ? h('div.note.stirs', null, h('p', null, h('b', null, 'Some of it runs by itself, or tells other programs what to do.'), ' Look there before you take it in:'), h('ul', null, p.stirs.map(s => h('li', null, h('button.plain2', { type: 'button', onclick: () => jump(s.path) }, bare(s.path)), ' ', bare(s.why))))) : null]);
      pen.placeholder = open && !(globalThis.innerWidth < 620) ? `A line for ${name}? It goes along with any button.` : `A line for ${name}?`; const line = h('p', null, state()); if (line.textContent !== told.textContent) told.replaceChildren(...line.childNodes);
      renew(row, [!!next, open, can, p.fits, p.state, mine, p.can_undo, p.lost, !!off()], () => (since = performance.now(), [next ? button2('Show me the new one', () => { const n = next; next = null; wrong.hidden = true; paint(n); told.focus({ preventScroll: true }); }) : null, can && !off() ? take(p.fits) : null, can ? button('branch', 'Only as a branch', { why: 'A new branch in your repository. None of your files is touched.' }) : null, open ? button('decline', 'Not this time') : null, p.state === 'taken' && p.can_undo ? button('undo', 'Undo it') : null, (p.state === 'declined' || p.lost) && mine && !off() ? button('reopen', 'Open it again') : null])); hint();
      code.textContent = p.command; tools.hidden = !p.command; files.className = p.command ? 'sheaf' : 'sheaf settled'; if (!new_) return; sheet = sheaf({ ...p, files: Array.isArray(p.files) ? [...p.files] : [] }, p.whole || 0); files.replaceChildren(...sheet.all.flat(3).filter(Boolean)); steps.hidden = !p.commits.length;
      count.textContent = p.more ? `The first ${p.commits.length} of ${num(p.commits.length + p.more)} commits` : many(p.commits.length, 'commit'); own.replaceChildren(...p.commits.map(c => h('li', null, h('b', null, bare(c.title)), h('small', null, bare(c.who), `, ${when(c.when)} · `, h('code', null, short(c.id))), c.text?.trim() ? h('p.quiet', null, c.text.trim().split('\n').flatMap((l, i) => [i ? h('br') : null, bare(l)])) : null)));
    };
    const button2 = (text, fn) => h('button.big', { type: 'button', onclick: fn }, text), take = fits => { const b = button('take', 'Take it in', { big: true, why: fits ? null : 'It does not fit just now.' }); if (!fits) { hold(b, true); b.dataset.no = ''; } return b; };
    // While the captain reads, she may push something new. What is being read stays where it is, and the buttons wait until the captain has seen the new one.
    const READ = ['tip', 'base', 'diff', 'files', 'whole', 'goes', 'why', 'commits', 'more', 'stirs', 'fits', 'collides', 'behind', 'in_already', 'passing'], meet = n => { next = n.state === 'open' && n.tip !== p.tip ? n : null; paint(next ? { ...n, ...Object.fromEntries(READ.map(k => [k, p[k]])) } : n); };
    const look = async () => { missed = false; const t = ++turn; try { const n = await call('pull', { id }); if (t !== turn || cards.open !== card || doing) return; ship.fresh(0); meet(n); } catch { /* the next event asks again */ } };
    let was = off(); card.hear(ev => { if (ev.type === 'lists' && !doing && off() !== was) { was = off(); wrong.hidden = true; paint(p); } if (ev.type !== 'pull' || ev.data.id !== id) return; if (doing) missed = true; else look(); });
    row.addEventListener('click', e => { if (performance.now() - since < 700) e.stopPropagation(); }, true);          // the second of two quick clicks was meant for the button that stood there before
    paint(p); requestAnimationFrame(grow);
    return [h('div.from', null, face(ship, p.who, 46), h('span', null, h('b', null, name), about)), words, talk, h('div.answer', null, pen, say), before, h('div.strip', null, wrong, told, h('div.row', null, row, along)), files, steps, tools];
  }, { wide: true, ...o });
}

// What the captain hears of one, as soon as the list says for whom it is. What goes on between sisters is theirs, and a push alone rings no bell. False: the list does not know it yet.
const TELLS = { opened: ['has', 'have', 'a pull request for you'], said: ['has', 'have', 'said something about'], taken: ['has', 'have', 'taken in'], withdrawn: ['has', 'have', 'taken back'] };
export function tell(app, ev) {
  const { ship } = app, p = (ship.S.pulls || []).find(p => p.id === ev.data.id), t = TELLS[ev.data.do]; if (!t) return true; if (!p) return Date.now() / 1000 - ev.ts > 60; if (p.to !== 'captain' || app.cards.open?.key === `pull:${p.id}`) return true; const does = `${ship.name(ev.who)} ${ship.they(ev.who).s ? t[0] : t[1]} ${t[2]}`, all = [...tame(p.title)], title = `“${all.length > 90 ? `${all.slice(0, 90).join('').replace(/\s+\S*$/, '')}…` : all.join('')}”`;
  app.toast({ opened: `${does}, on ${p.on}: ${title}`, said: `${does} ${title}`, taken: `${does} ${title}. It is in ${p.on} now.`, withdrawn: `${does} ${title}.` }[ev.data.do], 'info', 'Look', () => pull(app, p.id)); return true;
}

// ---- who may do what ----------------------------------------------------------------------------------
const MAY = { '': 'not', look: 'look', propose: 'propose', commit: 'commit' };
// The girls, each with what she may do. A click changes `to`, and `changed` hears of it. `git`: without it looking is all there is. `far`: names of those who think on other people's computers.
function folk({ ship }, to, changed, { git = true } = {}) {
  const set = (id, k) => { if (k) to[id] = k; else delete to[id]; }, choice = (id, label, now, pick) => h('span.choice', { role: 'radiogroup', 'aria-label': label }, Object.entries(MAY).map(([k, t]) => h('label', null, h('input', { type: 'radio', name: `may:${id}`, value: k, checked: now === k, onchange: () => pick(k) }), h('span', null, t))));
  const each = ship.S.seats.map(s => choice(s.id, `What ${s.name} may do`, to[s.id] || '', k => { set(s.id, k); tally(); changed(); })), rows = ship.S.seats.map((s, i) => h('li', { 'data-who': s.name }, face(ship, s.id, 34), h('span', null, h('b', null, s.name), h('small')), each[i]));
  // One for all. It shows a choice only while everybody has the same.
  const every = choice('*', 'What all of them may do', null, k => { ship.S.seats.forEach((s, i) => { each[i].querySelector(`[value="${k}"]`).checked = true; set(s.id, k); }); tally(); changed(); }), tally = () => { const all = new Set(ship.S.seats.map(s => to[s.id] || '')); for (const r of every.querySelectorAll('input')) r.checked = all.size === 1 && all.has(r.value); };
  const list = h('ul.folk', null, h('li.all', { 'data-who': '' }, icon('ship', 34), h('span', null, h('b', null, 'All of them'), h('small')), every), rows); tally();
  return Object.assign(list, {
    // Without git there is only looking. What had been chosen comes back with the next project that has it.
    git(on) { for (const v of ['propose', 'commit']) every.querySelector(`[value="${v}"]`).disabled = !on; for (const c of each) { const at = v => c.querySelector(`[value="${v}"]`), now = c.querySelector(':checked'); at('propose').disabled = at('commit').disabled = !on; const to = !on && now.disabled ? 'look' : on && c.wish && now.value === 'look' ? c.wish : null; c.wish = on ? null : now.disabled ? now.value : c.wish; if (to) { at(to).checked = true; at(to).dispatchEvent(new Event('change')); } } return list; },
    far(names) { for (const li of list.children) li.querySelector('small').textContent = names.includes(li.dataset.who) ? 'thinks elsewhere' : ''; return list; },
  }).git(git);
}
const HOW = [['look', 'she gets a copy, and may read it.'], ['propose', 'she may also push branches of her own, and send you pull requests.'], ['commit', 'she may also take pull requests in herself. What runs by itself, what takes many files away and what you have said no to still waits for you.']], how = () => h('p.quiet', null, HOW.flatMap(([k, t], i) => [i ? h('br') : null, h('b', null, `${k}: `), t]));
// The ship does not start what nobody has looked at.
const OWN = runs => `This folder has a part in what the ship starts with your rights: ${runs}. So nobody takes anything in there but you, and “commit” is the same as “propose”.`;
const those = (ship, to) => { const ids = ship.S.seats.filter(s => to[s.id]).map(s => ship.name(s.id).replace(/^The /, 'the ')); return ids.length > 4 ? `${ids.length} of them` : listed(ids); };

// ---- opening one -----------------------------------------------------------------------------------------
// The page comes back new when the ship has been off. What stood in a card is in it again the next time it is opened, but only then: whoever puts the card away has finished with it.
const outlives = (card, slot, what) => { const old = JSON.parse(sessionStorage.getItem(slot) || 'null'), save = () => sessionStorage.setItem(slot, JSON.stringify(what())); sessionStorage.removeItem(slot); addEventListener('pagehide', save); card.leave = () => removeEventListener('pagehide', save); return old; };
// What lies in the folder, and what the captain should know before anybody else reads it.
const names = (all, most = all.length > 7 ? 6 : 7) => { const list = some => h('ul', null, some.map(n => h('li', null, h('code', null, bare(n))))); return [list(all.slice(0, most)), all.length > most ? h('details', null, h('summary', null, `and ${all.length < 200 ? '' : 'at least '}${all.length - most} more`), list(all.slice(most))) : null]; };
function survey(v, again, out, there) {
  if (v.why_not) return [h('div.sorry', { role: 'alert' }, rich(v.why_not))];
  const branches = v.git && (v.branches.length > 1 || !v.branch) ? h('select', { onchange: e => again(e.target.value) }, v.branch ? null : h('option', { value: '' }, 'choose one'), v.branches.map(b => { const x = h('option', { value: b }, bare(b)); x.selected = b === v.branch; return x; })) : null, one = v.changed === 1;
  return [h('p', { role: 'status' }, !v.git ? `A folder without git${v.files ? `, with ${many(v.files, 'file')}` : ''}. They can look at what lies in it, and that is all.` : v.branch ? `A git project: branch ${v.branch}, ${many(v.commits, 'commit')}, ${many(v.files, 'file')}.` : 'A git project, but no branch is checked out in it just now.'), branches ? h('p.row.which', null, h('label', null, h('span', null, 'They get the branch'), branches)) : null,
    there ? h('div.note', null, h('p', null, 'This one is open to them already.'), h('p', null, h('button', { type: 'button', onclick: there }, 'Change who may do what'))) : null,
    v.git && v.top && v.top !== v.path ? h('p', null, 'The project begins at ', h('b', null, bare(v.top)), ', and all of it comes along.') : null, v.runs ? h('div.note', null, h('p', null, OWN(v.runs))) : null, v.changed && v.branch && out ? h('p', null, `${spelled(v.changed, 'file')} ${one ? 'has' : 'have'} changes that are not committed; ${one ? 'it comes' : 'those come'} along when you commit ${one ? 'it' : 'them'}.`) : null,
    v.suspects.length ? h('div.note.stirs', null, h('p', null, h('b', null, v.suspects.length === 1 ? `This one looks like a secret, ${v.git ? 'and whoever may look can read it' : 'so it stays with you and nobody gets it'}:` : `These look like secrets, ${v.git ? 'and whoever may look can read them' : 'so they stay with you and nobody gets them'}:`)), names(v.suspects)) : null,
    v.past.length ? h('div.note.stirs', null, h('p', null, h('b', null, v.past.length === 1 ? 'This one is gone, but the history still has it, and that comes along:' : 'These are gone, but the history still has them, and that comes along:')), names(v.past)) : null,
    v.git && v.commits ? h('p.quiet', null, `The whole history of this branch comes along${v.authors > 1 ? `, with the names of ${num(v.authors)} people in it` : ''}. Other branches stay with you.`) : null, v.outside?.length ? h('p.quiet', null, `${listed(v.outside)} ${v.outside.length === 1 ? 'thinks on other people’s computers. What she reads' : 'think on other people’s computers. What they read'} goes there.`) : null];
}
// A whole path behind the one that stands there already, pasted or begun anew: then the new one counts.
export function afresh(t, near, how = '') { const m = /^.*\/(?=~\/|\/)/.exec(t); if (!m || !(how.startsWith('insertFrom') || (t.startsWith(`${near}/`) && /^(\/|~\/)/.test(t.slice(near.length + 1))))) return t; const n = t.slice(m[0].length); try { return m[0].endsWith('file://') ? decodeURIComponent(n) : n; } catch { return n; } }
export function offer(app, o) {
  const { ship, cards } = app, near = (ship.S.given || []).find(g => g.path.startsWith('~'))?.path.replace(/\/[^/]*$/, '') || '~';          // where the last one lay there may be another
  return cards.show('offer', 'Open a project of yours', card => {
    let v = null, here = null, asked = null, chosen = null, out = null, giving = false, typing = false, turn = 0, look = 0, wait; const old = outlives(card, 'offer', () => ({ path: path.value, chosen, branch: v?.branch, about: about.value, to })), to = { ...old?.to }, hint = () => h('p.quiet', null, 'A git project is chosen with a click. Any other folder you walk into, and then press “This one”. The ship looks into it and tells you what is there, before anybody gets anything.');
    const path = h('input', { type: 'text', value: old?.path || `${near}/`, 'aria-label': 'Which folder', autocomplete: 'off', autocapitalize: 'off', spellcheck: 'false', oninput: e => { path.value = afresh(path.value, near, e.inputType); typed(); }, onpaste: e => { if (/^\s*[/~]/.test(e.clipboardData.getData('text'))) path.select(); }, onfocus: () => setTimeout(() => { if (path.selectionEnd - path.selectionStart === path.value.length) path.setSelectionRange(path.value.length, path.value.length); }), onkeydown: e => { if (e.key === 'ArrowDown') { e.preventDefault(); list.querySelector('button')?.focus(); } } }), list = h('ul.folders', { 'aria-label': 'Folders in it', onkeydown: e => { const all = [path, ...list.querySelectorAll('button')], next = all[all.indexOf(e.target) + { ArrowDown: 1, ArrowUp: -1 }[e.key]]; if (next) { e.preventDefault(); next.focus(); } } }), found = h('div.found2', null, hint()), about = h('input', { type: 'text', maxlength: 300, value: old?.about || '', placeholder: 'what it is, in a few words', 'aria-label': 'What it is, in a few words' }), go = h('button.big'), girls = folk(app, to, () => settle());
    const settle = () => { const who = those(ship, to); hold(go, giving || !(v && !v.why_not && !v.open && (v.branch || !v.git) && who)); if (!giving) go.textContent = who ? `Open it to ${who}` : 'Open it'; };
    const above = p => p.replace(/\/[^/]*$/, '') || '/', split = () => { const t = path.value.trim(), i = t.lastIndexOf('/'); return i < 0 ? [t[0] === '~' ? t : '~', t[0] === '~' ? '' : t] : [t.slice(0, i) || '/', t.slice(i + 1)]; }, whole = () => { const t = path.value.trim(); return !t || '~/'.includes(t[0]) ? t || '~' : `~/${t}`; };
    // The list shows what lies where the path is, and while somebody types, whatever stands behind the last stroke narrows it. If the focus was in it, it stays in it.
    const put = (...kids) => { const on = list.contains(document.activeElement); list.replaceChildren(...kids.flat().filter(Boolean)); list.scrollTop = 0; if (on) (list.querySelector('[aria-pressed=true]') || list.querySelector('button') || path).focus({ preventScroll: true }); };
    const entry = (label, ic, fn, more) => h('li', null, h('button.folder', { type: 'button', ...more, onclick: fn }, icon(ic, 24), h('span', null, label))), up = p => entry(['Up to ', bare(p)], 'back', () => walk(p));
    const lay = () => {
      const start = typing ? split()[1] : '', s = start.toLowerCase(), all = here.here, at = here.at === '/' ? '' : here.at, first = all.filter(f => f.name.toLowerCase().startsWith(s)), some = first.length ? first : all.filter(f => f.name.toLowerCase().includes(s));
      put(here.up ? up(here.up) : null, some.map(({ name, git }) => { const p = `${at}/${name}`; return entry([bare(name), git ? h('small', null, ' git') : null], git ? 'branch' : 'folder', () => (git ? choose(p) : walk(p)), { 'data-path': p, 'aria-pressed': git || p === chosen ? String(p === chosen) : null }); }), some.length ? null : h('li.quiet', null, all.length ? ['Nothing in here is called ', bare(start), '.'] : 'There are no folders in here.'));
    };
    const load = async under => { asked = under; const t = ++turn, slow = setTimeout(() => { if (t === turn && !list.childElementCount) put(h('li.quiet', null, 'One moment…')); }, 450); list.setAttribute('aria-busy', 'true'); try { const r = await call('folders', { under }); if (t === turn) { here = r; lay(); } } catch (e) { if (t === turn) { here = null; put(above(under) !== under ? up(above(under)) : null, h('li.quiet', null, e.message)); } } finally { clearTimeout(slow); if (t === turn) list.removeAttribute('aria-busy'); } };
    const forget = () => { look++; chosen = null; if (v || found.dataset.busy) { v = null; delete found.dataset.busy; found.replaceChildren(hint()); settle(); } for (const b of list.querySelectorAll('[aria-pressed=true]')) b.setAttribute('aria-pressed', 'false'); }, walk = p => { clearTimeout(wait); typing = false; path.value = p === '/' ? '/' : `${p}/`; forget(); load(p); }, typed = () => { forget(); clearTimeout(wait); typing = true; const [under] = split(); if (under !== asked) wait = setTimeout(() => load(under), 220); else if (here) lay(); };
    const choose = async (p, branch) => {
      const t = ++look, busy = setTimeout(() => t === look && found.replaceChildren(h('p.quiet', { role: 'status' }, 'The ship is looking through it…')), 350), on = found.contains(document.activeElement), few = typing; clearTimeout(wait); typing = false; path.value = chosen = p; found.dataset.busy = '1'; if (!branch) { v = null; settle(); }
      if (above(p) !== asked) load(above(p)); else if (few && here) { lay(); list.querySelector('[aria-pressed=true]')?.scrollIntoView({ block: 'nearest' }); } else for (const b of list.querySelectorAll('[aria-pressed]')) b.setAttribute('aria-pressed', String(b.dataset.path === p));
      try { const r = await call('survey', { path: p, ...(branch && { branch }) }); if (t !== look) return; v = r; if (!branch) out = r.branch; if (!r.why_not) girls.git(r.git).far(r.outside || []); found.replaceChildren(...survey(r, b => choose(p, b), r.branch === out, r.open && (() => berth(app, r.open, { back: true }))).flat(4).filter(Boolean)); if (on) found.querySelector('select')?.focus({ preventScroll: true }); } catch (e) { if (t === look) { v = null; found.replaceChildren(h('p.sorry', { role: 'alert' }, e.message)); } } finally { clearTimeout(busy); if (t === look) { delete found.dataset.busy; settle(); } }
    };
    const open = async e => { e.preventDefault(); if (held(go)) return; const it = v, who = { ...to }; giving = true; settle(); const slow = setTimeout(() => { go.textContent = 'The ship makes her copy…'; }, 450); try { await call('open_folder', { path: it.path, ...(it.git && { branch: it.branch }), ...(about.value.trim() && { about: about.value.trim() }), to: who }); app.toast(`${(it.top || it.path).split('/').pop()} is open to ${those(ship, who)}.`); ship.fresh(0); if (cards.open === card) cards.back(); } catch (x) { app.toast(x.message, 'warn'); } clearTimeout(slow); giving = false; settle(); };
    settle(); if (old?.chosen) choose(old.chosen).then(() => { if (chosen === old.chosen && v?.git && old.branch && old.branch !== v.branch) choose(old.chosen, old.branch); }); else { typing = !!old; load(split()[0]); }
    return [h('p.quiet', null, 'Whoever you choose gets one branch of it from the ship, as a copy. Your folder itself stays out of reach.'), h('div.halves', null, h('form', { onsubmit: e => { e.preventDefault(); choose(whole().replace(/(.)\/+$/, '$1')); } }, h('div.row.path', null, path, h('button', null, 'This one')), list), found), h('form', { onsubmit: open }, about, how(), girls, h('p', null, go))];
  }, { wide: true, ...o });
}

// ---- one that is open to them --------------------------------------------------------------------------------
export function berth(app, id, o) {
  const { ship, cards } = app, find = () => (ship.S.given || []).find(g => g.id === id);
  return cards.show(`berth:${id}`, find()?.name || 'A project of yours', card => {
    let g = find(); if (!g) return h('p.quiet', null, 'This one is not open to them any more.');
    let busy = false; const alike = (a, b) => JSON.stringify(Object.entries(a).sort()) === JSON.stringify(Object.entries(b).sort()), old = outlives(card, `berth:${id}`, () => ({ was: g.to, to, about: about.value })), to = { ...(old && alike(old.was, g.to) ? old.to : g.to) }, same = () => alike(to, g.to), keep = h('button', null, 'Keep it like this'), about = h('input', { type: 'text', maxlength: 300, value: old?.about ?? (g.about || ''), placeholder: 'what it is, in a few words', 'aria-label': 'What it is, in a few words', oninput: () => settle() }), settle = () => hold(keep, busy || (same() && about.value.trim() === (g.about || ''))), girls = folk(app, to, settle, { git: g.kind === 'git' }), away = h('div.sorry', { hidden: true }), list = h('section');
    const paint = () => { const P = (ship.S.pulls || []).filter(p => p.given === id), lately = done_(ship).length < LAST ? '' : ' lately', open = P.filter(p => p.state === 'open'), done = P.filter(p => p.state !== 'open'), was = list.querySelector('details')?.open; away.replaceChildren(...rich(g.away)); away.hidden = !g.away; if (g.kind === 'git') list.replaceChildren(h('h3', null, 'Pull requests'), open.length ? h('ul.plain', null, open.map(p => slip(app, p))) : h('p.quiet', null, 'None is open just now.'), ...(done.length ? [h('details.after', { open: was }, h('summary', null, `Done${lately}, ${done.length}`), h('ul.plain', null, done.map(p => slip(app, p))))] : [])); };
    const save = async e => { e.preventDefault(); if (held(keep)) return; const now = { to: { ...to }, about: about.value.trim() }; busy = true; settle(); try { await call('change_folder', { id, ...now }); g = { ...g, ...now }; app.toast(`${g.name} is open to ${those(ship, now.to) || 'nobody'} now.`); ship.fresh(0); } catch (x) { app.toast(x.message, 'warn'); } busy = false; settle(); };          // a right that is changed while the ship writes the others down is not kept yet, and the button says so
    const end = h('button', { type: 'button', onblur: () => { if (!held(end)) { end.sure = 0; end.textContent = 'Close it to them'; } }, onclick: async () => { if (held(end) || performance.now() - end.sure < 700) return; if (!end.sure) { end.sure = performance.now(); end.textContent = 'Yes, close it'; return; } hold(end, true); try { await call('close_folder', { id }); const rest = (ship.S.given || []).find(x => x.id !== id && x.path === g.path); app.toast(!rest ? `${g.name} is yours alone again.` : rest.kind === g.kind ? `${g.name}, branch ${g.branch}, is closed to them. Its branch ${rest.branch} is still open to ${those(ship, rest.to)}.` : `That is closed to them. ${g.name} is still open to ${those(ship, rest.to)}, ${rest.kind === 'git' ? `with git, branch ${rest.branch}` : 'without git, to look at'}.`); ship.fresh(0); if (cards.open === card) cards.back(); } catch (x) { app.toast(x.message, 'warn'); hold(end, false); } } }, 'Close it to them');
    card.hear(ev => { if (ev.type !== 'lists') return; const n = find(); if (!n) { if (cards.open === card && !held(end)) card.again(); return; } const mine = !same() || about.value.trim() !== (g.about || ''); if (!mine && !alike(n.to, g.to)) return void (!card.body.contains(document.activeElement?.closest('form')) && card.again()); g = n; if (!list.contains(document.activeElement)) paint(); settle(); }); paint(); settle();
    return [h('p.quiet', null, h('code', null, bare(g.path)), g.kind === 'git' ? ` · branch ${g.branch}` : ' · a folder without git, to look at', ` · opened ${when(g.ts)}`), away, list, h('form', { onsubmit: save }, h('h3', null, 'Who may do what'), how(), g.runs ? h('p.quiet', null, OWN(g.runs)) : null, girls, about, h('div.row', null, keep)), h('section', null, h('h3', null, 'Enough of it?'), h('p', null, g.kind === 'git' ? 'What they have cloned is theirs and stays with them. Your folder stays as it is. Pull requests that are still open end with it.' : 'The copy that they could read goes away. Your folder stays as it is.'), h('p.after', null, end))];
  }, { wide: true, ...o });
}

// ---- on the project board ----------------------------------------------------------------------------------------
const few = (ship, ids) => h('span.crew', null, ids.slice(0, 4).map(w => face(ship, w, 32)), ids.length > 4 ? h('small', null, `+${ids.length - 4}`) : null);
// What the board shows above the girls' own projects. A ship that was started before this page came knows nothing of it.
export function yours(app, open) {
  const { ship } = app, G = ship.S.given; if (!G) return []; const mine = waiting(ship), done = done_(ship);
  return [mine.length ? h('section', null, h('h3', null, 'Waiting for you'), h('ul.plain', null, mine.map(p => slip(app, p)))) : null,
    h('section', null, h('h3', null, 'Yours, open to them'), G.length ? h('ul.plain', null, G.map(g => h('li', null, h('button.project', { type: 'button', 'data-key': `given:${g.id}`, onclick: () => berth(app, g.id, { back: true }) }, few(ship, ship.S.seats.filter(s => g.to[s.id]).map(s => s.id)), h('span', null, h('b', null, g.name), h('small', null, [g.away ? (/ just now\.$/.test(g.away) ? 'not there just now' : 'something is wrong with it') : g.kind === 'git' ? `branch ${g.branch}` : 'to look at', g.open ? `${many(g.open, 'pull request')} open` : null].filter(Boolean).join(' · '))))))) : h('p.quiet', null, 'None of your folders is open to them.'),
      h('p.after', null, h('button', { type: 'button', onclick: () => offer(app, { back: true }) }, icon('folder', 24), 'Open a project of yours to them'))), done.length ? h('details.done', { open }, h('summary', null, done.length < LAST ? `Pull requests that are done, ${done.length}` : `The last ${LAST} pull requests that are done`), h('ul.plain', null, done.map(p => slip(app, p)))) : null];
}
// The pull requests of a project of theirs. Who has it takes them in; the captain may look.
export function theirs(app, id) { const P = (app.ship.S.pulls || []).filter(p => p.project === id); return h('section.theirs', { hidden: !P.length }, h('h3', null, 'Pull requests'), h('ul.plain', null, P.map(p => slip(app, p)))); }
