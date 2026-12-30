// The logbook: any day again, the way it was said and done.

import { call } from './ship.js';
import { clock, h, icon, listed, once, portrait } from './kit.js';
import { Lines } from './talk.js';
import { happened } from './feasts.js';
import { round, those } from './post.js';
import { develop } from './album.js';
import { tale } from './nursery.js';
import { shape } from '../stage/picture.js';

const cap = t => t[0].toUpperCase() + t.slice(1), PAUSE = 900;                      // seconds of silence after which a room begins a new scene

// Several rooms talk at the same time, so every room gets its own scene.
function scenes(events) {
  const open = new Map(), all = [];
  for (const e of events) {
    const room = ['work', 'guest', 'tidy'].includes(e.type) ? 'gallery' : e.type === 'boat' || (e.type === 'pull' && e.data.to === 'seniors') ? 'lifeboat' : e.type === 'pull' ? 'workshop' : e.room || 'lounge', s = open.get(room);
    if (s && e.ts - s.to < PAUSE) { s.events.push(e); s.to = e.ts; } else { const n = { room, from: e.ts, to: e.ts, events: [e] }; open.set(room, n); all.push(n); }
  }
  return all;
}

// What was done, as a sentence that begins with a name.
function told(ship, { type, who, data: d }) {
  const n = ship.name.bind(ship);
  switch (type) {
    case 'work': return d.action === 'down' ? `takes ${d.title === 'a wrapped present' ? d.title : `“${d.title}”`} down again.` : d.again ? `hangs a newer “${d.title}” in the place of the old one.` : d.action === 'opened' ? `looks on as “${d.title}” unwraps itself.` : d.kind === 'wrapped' ? `hangs ${d.title} in the gallery.` : `hangs “${d.title}” in the gallery.`;
    case 'tidy': { const what = d.ids.length === 1 ? `“${d.title}”` : `${d.ids.length} pieces`; return `${d.do === 'store' ? `puts ${what} into the storeroom` : d.do === 'hang' ? `hangs ${what} on the wall again` : `puts ${what} with “${d.project}”`}${d.broom ? `, and ${ship.they(who).s ? 'gets' : 'get'} the golden broom` : ''}.`; }
    case 'guest': return `writes ${d.title ? `about “${d.title}”` : 'in a guestbook'}: “${d.loved}”${d.change ? ` And one thing to change: “${d.change}”` : ''}`;
    case 'note': return d.off ? '' : `puts a note on the fridge: “${d.text}”`;
    case 'gift': if (!d.name) return `gives ${n(d.to)} something wrapped up.`; return `gives ${n(d.to)} “${d.name}”.${d.note ? ` With it: “${d.note}”` : ''}`;
    case 'candle': return `lights a candle${d.text ? ` for ${d.text}` : ''}.`;
    case 'project': return d.action === 'start' ? `starts something new: “${d.title}”.` : `finishes “${d.title}”.`;
    case 'boat': return d.do === 'out' ? `takes “${d.title}” out of the Life Boat again.` : d.do === 'star' ? `gives “${d.title}” a Captain’s star for the Life Boat.` : `sends the Life Boat out into the world${d.titles.length ? `, with ${listed([...d.titles.slice(0, 5).map(t => `“${t}”`), ...(d.n > 5 ? [`${d.n - 5} more`] : [])])}` : ''}.`;
    case 'cradle': return tale(ship, d, who);
    case 'pull': { const on = d.to === 'seniors' ? 'the Life Boat' : d.on; return d.do === 'undone' ? `takes “${d.title}” out of ${on} again.` : d.do === 'taken' ? (d.how === 'hand' ? `has “${d.title}” in ${on} now.` : `takes “${d.title}” into ${on}${d.how === 'branch' ? ', as a branch' : ''}.`) : `asks ${d.to === 'captain' ? 'you' : n(d.to)} to take something into ${on}: “${d.title}”.`; }
    case 'album': return `makes a photo album: “${d.title}”.`;
    case 'letter': return `writes to you: “${d.subject}”`;
    case 'feast': return happened(ship, d, who);
    default: return '';
  }
}

function scene(app, s, see, spot) {
  const { ship } = app, list = h('ol.lines2'), lines = new Lines(ship, { girl: id => app.open('girl', id, { back: true }), openItem: id => app.open('item', id, { back: true }) }, list, s.room);
  const aside = (e, text, then) => { lines.add({ ...e, type: 'act', data: { text } }); if (then) list.lastChild.append(' ', then); };
  const mail = s.events.filter(e => e.type === 'letter').map(e => ({ id: e.id, ts: e.ts, sender: e.who, recipient: e.data.to, subject: e.data.subject }));
  for (const e of s.events) {
    const d = e.data;
    if (['say', 'act', 'share'].includes(e.type)) lines.add(e);
    else if (e.type === 'letter' && e.who === 'captain') { const all = round(mail, mail.find(l => l.id === e.id)); if (all[0].id === e.id) aside(e, `writes to ${those(ship, all)}.`); }
    else if (e.type === 'watch') lines.add({ ...e, type: 'ship', data: { text: d.action === 'over' ? `“${d.title}” is over.` : `The film begins: “${d.title}”` } });
    else if (e.type === 'photo') { const c = h('canvas.print2', { ...shape(620, e.room), 'data-id': d.id, role: 'img', 'aria-label': d.caption || 'A photograph' }); see(c); list.append(h('li.shot', null, h('button.look', { type: 'button', 'aria-label': `Look at number ${d.id}`, onclick: () => app.open('photo', d.id, { back: true }) }, c), h('small', null, `No. ${d.id} · ${d.caption ? `${d.caption} · ` : ''}${ship.name(e.who)}, ${clock(e.ts)}`))); lines.last = null; }
    else if (e.type === 'work') { aside(e, told(ship, e)); if (d.thumb) list.append(h('li.shot', null, h('button.look', { type: 'button', 'aria-label': `Look at “${d.title}”`, onclick: () => app.open('work', d.id, { back: true }) }, h('img.print2', { src: `/thumb/${d.id}?${Math.round(d.thumb)}`, alt: d.title, loading: 'lazy' })))); }
    else { const text = told(ship, e); if (text) aside(e, text, e.type === 'letter' && d.to === 'captain' ? h('button.plain2', { type: 'button', onclick: () => app.open('letter', d.id, { back: true }) }, 'Read it') : null); }
    if (e.id === spot) [...(lines.last?.body || list).children].at(-1)?.classList.toggle('spot', true);          // this is what somebody has looked for
  }
  return list.children.length ? h('section.scene', null, h('h3', null, `${cap(ship.place(s.room))}, ${clock(s.from)}`), list) : null;
}

// What was found, as one reads it: a piece of it around the first word, and the words marked.
const KINDS = { said: 'Said and done', made: 'Made', photos: 'Photographs', letters: 'Letters to and from you', shown: 'Films and finds', small: 'Notes, gifts and candles' }, SPANS = { 1: 'Today', 7: 'The last seven days', 31: 'The last month' };
const sought = said => [...said.matchAll(/"([^"]+)"|([^\s"]+)/g)].map(m => m[1] || m[2]);
function words(ship, e) {
  const d = e.data; if (e.type === 'say') return d.text || ''; if (e.type === 'act') return `${ship.name(e.who)} ${d.text}`; if (e.type === 'share') return [d.comment, `“${d.title || 'something'}”`].filter(Boolean).join(' · '); if (e.type === 'photo') return `Photograph no. ${d.id}${d.caption ? `: ${d.caption}` : ''}`;
  if (e.type === 'watch') return d.action === 'over' ? `“${d.title}” is over.` : `The film begins: “${d.title}”`; if (e.type === 'letter' && e.who === 'captain') return `writes to ${ship.name(d.to)}: “${d.subject}”`; return told(ship, e);
}
export function around(text, said) {
  const want = sought(said), re = want.length && new RegExp(`(${want.sort((a, b) => b.length - a.length).map(w => w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|')})`, 'gi'), first = re ? Math.max(0, text.search(re)) : 0, from = first > 120 ? text.lastIndexOf(' ', first - 70) + 1 : 0, piece = `${from ? '…' : ''}${text.slice(from, from + 330)}${text.length > from + 330 ? '…' : ''}`;
  return re ? piece.split(re).map((t, i) => (i % 2 ? h('mark', null, document.createTextNode(t)) : document.createTextNode(t))) : [document.createTextNode(piece)];
}
const dated = day => new Date(`${day}T12:00`).toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' });

export async function logbook(app, date, o) {
  const { ship, cards } = app, all = await call('logbook'); let at = Math.max(0, all.findIndex(d => d.day === date));
  // Looking for something: `q` is what for, `found` what came of it. `spot`: what the captain has opened from there, to read the day around it.
  const q = { words: '', by: '', room: '', kind: '', days: 0 }, asked = () => !!(q.words.trim() || q.by || q.room || q.kind || q.days), found = h('div.found2'); let hits = [], more = false, trouble = '', spot = 0, place = 0, n = 0, soon = null, body = null;
  const search = async older => { const me = ++n; let r; trouble = ''; try { r = await call('search_log', { ...q, words: q.words.trim(), before: older ? hits.at(-1).id : 0 }); } catch (e) { r = { events: [], more: false, trouble: e.message }; } if (me !== n) return; hits = older ? [...hits, ...r.events] : r.events; more = r.more; trouble = r.trouble || ''; paint(); if (!older && body) body.scrollTop = 0; if (!found.isConnected) await cards.refresh(build); };
  const change = wait => { clearTimeout(soon); spot = 0; n++; chips.querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', String(b.getAttribute('data-by') === q.by))); if (asked()) soon = setTimeout(search, wait); else cards.refresh(build); };
  const go = e => { place = body.scrollTop; spot = e.id; at = all.findIndex(d => d.day === e.day); if (at < 0) { all.push({ day: e.day }); all.sort((a, b) => (a.day < b.day ? 1 : -1)); at = all.findIndex(d => d.day === e.day); } cards.refresh(build).then(() => body.querySelector('.spot')?.scrollIntoView({ block: 'center' })); };
  const paint = () => {
    const days = [...hits.reduce((m, e) => m.set(e.day, [...(m.get(e.day) || []), e]), new Map())];
    found.replaceChildren(h('p.quiet', { role: 'status' }, trouble || (hits.length ? `${hits.length}${more ? ' and more' : ''}, the newest first.` : 'Nothing like that stands in the logbook.')), ...days.map(([day, es]) => h('section', null, h('h3', null, dated(day)), h('ul.plain', null, es.map(e => { const s = ship.seat(e.who), text = words(ship, e); return text ? h('li', null, h('button.project', { type: 'button', 'data-key': `hit ${e.id}`, onclick: once(() => go(e)) }, portrait(s || { id: 'captain', look: ship.S.captain.look, made: ship.S.captain.wears || {}, mood: 'calm' }, 34), h('span', null, h('b', null, e.who ? ship.name(e.who) : 'Somebody'), h('small', null, `${ship.place(e.room)}, ${clock(e.ts)}`), h('span.piece', null, around(text, q.words))))) : null; })))), ...(more ? [h('p', null, h('button', { type: 'button', onclick: once(() => search(true)) }, 'Older ones'))] : []));
  };
  const who = (id, ...what) => h('button', { type: 'button', 'data-by': id, 'aria-pressed': String(id === q.by), onclick: () => { q.by = id; change(0); } }, what), choose = (key, label, any, list) => h('select', { 'aria-label': label, onchange: e => { q[key] = key === 'days' ? +e.target.value : e.target.value; change(0); } }, h('option', { value: '' }, any), list.map(([v, t]) => h('option', { value: v }, t)));
  const chips = h('div.chips.makers', { role: 'group', 'aria-label': 'Who' }, who('', 'Everybody'), ship.S.seats.filter(s => s.boarded !== null).map(s => who(s.id, portrait(s, 26), s.name)), who('captain', 'You'));
  const tools = h('form.search', { role: 'search', onsubmit: e => { e.preventDefault(); clearTimeout(soon); if (asked()) { spot = 0; search(); } } }, h('input', { type: 'search', 'aria-label': 'Search the logbook', placeholder: 'Search the logbook: a word, or "several in a row"', autocomplete: 'off', oninput: e => { q.words = e.target.value; change(250); } }), h('div.row', null,
    choose('room', 'Where', 'Everywhere', [...Object.entries(ship.S.rooms || {}).filter(([k]) => k !== 'chapel').map(([k, r]) => [k, r.name]), ...ship.S.seats.map(s => [`cabin:${s.id}`, ship.place(`cabin:${s.id}`)]), ['cabin:captain', ship.place('cabin:captain')]]), choose('kind', 'What', 'Everything', Object.entries(KINDS)), choose('days', 'When', 'Any day', Object.entries(SPANS))), chips);
  async function build(card) {
    body = card.body; if (!all.length) return h('p.quiet', null, 'Nothing has happened yet. It fills by itself.');
    if (asked() && !spot) { card.title('The logbook'); if (place) { const to = place; place = 0; setTimeout(() => { body.scrollTop = to; }); } return [tools, found]; }
    const d = await call('logbook', { date: all[at].day }), turn = async n => { at = Math.max(0, Math.min(all.length - 1, n)); await cards.refresh(build); card.body.scrollTop = 0; }; card.title(d.name);
    const eye = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { eye.unobserve(e.target); develop(e.target, +e.target.dataset.id); } }), { root: card.body }); card.leave = () => eye.disconnect();
    const paper = h('article.day', null, h('p.sum', null, [d.feasts.length ? `${d.feasts.join('. ')}.` : '', d.line].filter(Boolean).join(' ')), scenes(d.events).map(s => scene(app, s, c => eye.observe(c), spot)));
    const pick = h('select', { 'aria-label': 'Which day', onchange: () => turn(+pick.value) }, all.map((x, i) => { const p = h('option', { value: i }, new Date(`${x.day}T12:00`).toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'long', year: 'numeric' })); if (i === at) p.selected = true; return p; }));
    return [tools, spot ? h('p.tofound', null, h('button', { type: 'button', onclick: () => { spot = 0; cards.refresh(build); } }, icon('back', 20), 'Back to what was found')) : null, h('div.row.turn', null, h('button', { type: 'button', disabled: at >= all.length - 1, onclick: () => turn(at + 1) }, 'The day before'), pick, h('button', { type: 'button', disabled: !at, onclick: () => turn(at - 1) }, 'The day after'),
      h('button.act', { type: 'button', title: 'Save this day as a page of its own, to keep outside the ship', onclick: async e => { const b = e.currentTarget; b.disabled = true; try { save(`${ship.S.ship} ${d.date}.html`, await page(ship, d, paper)); } catch (x) { app.toast(`That did not work: ${x.message}`, 'warn'); } b.disabled = false; } }, icon('clip', 24), 'Keep this day')), paper];
  }
  return cards.show('logbook', 'The logbook', build, { wide: true, ...o });
}

// ---- a page of its own, with everything in it ---------------------------------------------------
const inside = async url => { const b = await (await fetch(url)).blob(); return new Promise(r => { const f = new FileReader(); f.onload = () => r(f.result); f.readAsDataURL(b); }); };
function save(name, text) { const a = h('a', { href: URL.createObjectURL(new Blob([text], { type: 'text/html' })), download: name }); a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 9000); }

export async function page(ship, d, paper) {
  for (const c of paper.querySelectorAll('canvas[data-id]:not(.ready)')) await develop(c, +c.dataset.id);
  const copy = paper.cloneNode(true), was = [...paper.querySelectorAll('canvas')], faces = new Map(); let css = '';
  [...copy.querySelectorAll('canvas')].forEach((c, i) => {
    const o = was[i], src = o.toDataURL('image/webp', .92); if (o.dataset.id) { c.replaceWith(h('img.print2', { src, alt: o.getAttribute('aria-label') || '' })); return; }
    if (!faces.has(src)) { faces.set(src, `f${faces.size}`); css += `.${faces.get(src)}{background:url(${src}) center/cover}\n`; } c.replaceWith(h(`i.face2.${faces.get(src)}`, { style: { width: o.style.width, height: o.style.height } }));
  });
  for (const i of copy.querySelectorAll('img[src^="/"]')) { try { i.src = await inside(i.getAttribute('src')); } catch { i.remove(); } }
  copy.querySelectorAll('img').forEach(i => i.removeAttribute('loading')); copy.querySelectorAll('button.plain2').forEach(b => b.remove());
  copy.querySelectorAll('button').forEach(b => { const s = document.createElement('span'); s.className = b.className; s.append(...b.childNodes); b.replaceWith(s); });
  const whole = h('main.paper', null, h('h1', null, d.name), copy), used = [];
  for (const r of [...document.styleSheets].flatMap(s => [...s.cssRules])) {                    // the same clothes as aboard, but only those that somebody wears
    if (r instanceof CSSFontFaceRule) { const m = r.cssText.match(/url\("?([^")]+)"?\)/); if (m) used.push(r.cssText.replace(m[0], `url(${await inside(new URL(m[1], document.styleSheets[0].href || location.href))})`)); }
    else if (r instanceof CSSStyleRule && (/^(:root|\*|html|body)/.test(r.selectorText) ? /^:root|^\*/.test(r.selectorText) : r.selectorText.split(',').some(s => { const plain = s.replace(/::?[a-z-]+(\([^)]*\))?/g, '').trim() || '*'; try { return whole.matches(plain) || whole.querySelector(plain); } catch { return false; } }))) used.push(r.cssText);
  }
  return `<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n<title>${ship.S.ship}: ${d.name}</title>\n<style>\n${used.join('\n')}\n${css}${KEPT}</style>\n</head>\n<body>\n${whole.outerHTML}\n</body>\n</html>\n`;
}
const KEPT = `html{background:var(--navy)}body{margin:0;padding:5vh 16px;color:var(--ink);font:500 16px/1.45 var(--text)}main.paper{display:block;max-width:760px;margin:0 auto;padding:34px clamp(16px,6vw,58px) 46px}main.paper::before{filter:none}main h1{font:600 30px/1.2 var(--title);margin:0 0 6px}@media print{html{background:none}main.paper::before{border:0}}.face2{display:block;margin:-2px}img.print2{width:100%;height:auto;display:block}\n`;
