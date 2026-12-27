// Cards about somebody: who she is, what is on her screen, and the captain's own things.

import { call } from './ship.js';
import { emote, flow, h, icon, listed, madeThing, minutes, portrait, rich, sheetOf, till, voices, when, clock } from './kit.js';
import { drawGirl, reach } from '../art/girl.js';
import { INK, Sketch, WHITE, box, mix, star } from '../art/sketch.js';
import { need } from '../art/made.js';
import { crayon } from './kit.js';
import { looksOf, FEET } from '../stage/places.js';
import { CAPTAINS } from '../art/cast.js';
import { COSTUMES } from '../art/costumes.js';
import { DEFAULT_ROOMS } from '../art/cabin.js';
import { curtain } from '../art/curtain.js';
import { name as keyName } from './play.js';
import { write } from './post.js';

const cap = t => t && t[0].toUpperCase() + t.slice(1), up = s => s.state === 'awake' || s.state === 'resting';

// One sentence about what she is up to.
export function doing(ship, s) {
  if (!s.boarded && !up(s)) return s.why ? `In stasis. ${s.why}` : ship.S.sailed ? 'In stasis, and nearly awake.' : 'In stasis, dreaming of arriving somewhere.';
  if (!up(s)) return `Asleep${s.until && s.until > Date.now() / 1000 ? ` until ${till(s.until)}` : ''}.${s.why ? ` ${s.why}` : ''}`;
  const where = cap(ship.place(s.room).replace(`${ship.whose(s.id)} cabin`, s.bodies > 1 ? 'in their cabin' : 'in her cabin').replace(/^the /, 'in the ')), k = s.doing?.kind, label = s.doing?.label;
  if (k === 'behind' || ship.behind(s.room)) return `${where}, with the door shut.`;
  return s.state === 'resting' ? `${where}, resting.` : `${where}${label ? `, ${label}` : k && !['idle', 'talking'].includes(k) ? `, ${k}` : ''}${s.thinking && !label ? ', thinking' : ''}.`;
}

// All of her, standing. Two of her if there are two. The paper is wide enough for hair, wings and costumes. `wait`: somebody else says when to paint.
function figure(p, hgt = 208, wait) {
  const d = Math.min(2, devicePixelRatio || 1), c = h('canvas.figure', { 'aria-hidden': 'true' });
  const paint = async () => { await need(p.look, { made: p.made }); const looks = looksOf(p), g = hgt / 540, apart = looks.length > 1 ? 176 : 0, half = Math.max(apart ? 112 : 145, ...looks.map(l => (reach(l) > 150 ? reach(l) : 0))), w = (half * 2 + apart) * g; c.width = w * d; c.height = hgt * d; c.style.width = `${w}px`; c.style.height = `${hgt}px`; const x = c.getContext('2d'); looks.forEach((look, i) => { const s = new Sketch(c.width, c.height, 5 + 2.8 * (1 - Math.min(1, g * d))); s.move((half + i * apart) * g * d, c.height - (FEET + 18) * g * d, g * d); drawGirl(s, look, { mood: p.mood || 'calm', arms: i ? 'hips' : undefined, fish: p.fish }); x.drawImage(crayon().bake(s, { grain: Math.max(.6, g * d * 1.5), halo: 2.5 * d, seed: 3 }), 0, 0); }); };
  if (!wait) paint(); c.paint = paint; return c;
}
// The same, as small as a stamp. They are painted one after the other, so that a card with forty of them opens at once, and only once for each look.
const stamps = new Map(); let turn = Promise.resolve();
function stamp(p, hgt = 104) {
  const k = JSON.stringify([p, hgt]); if (stamps.size > 150) stamps.clear();
  if (!stamps.has(k)) { const c = figure(p, hgt, true); stamps.set(k, c); turn = turn.then(() => new Promise(requestAnimationFrame)).then(c.paint).catch(() => {}); } return stamps.get(k);
}

export function girl(app, id, o) {
  if (id === 'captain') return mine(app, o); const { ship, cards } = app, s = ship.seat(id); if (!s) return;
  return cards.show(`girl:${id}`, s.name, async card => {
    const d = await call('her', { who: id }), pic = figure(s), state = h('p.state'), acts = h('div.acts'), title = h('p.title'), born = h('p.quiet'), they = s.bodies > 1 ? 'them' : 'her';
    const act = (label, ic, fn) => h('button.act', { type: 'button', onclick: fn }, icon(ic, 26), label), tell = p => p.catch(e => app.toast(e.message, 'warn'));
    const paint = () => {
      title.textContent = s.title; state.textContent = doing(ship, s).replace('in her cabin', s.bodies > 1 ? 'in their cabin' : 'in her cabin').replace('In her cabin', s.bodies > 1 ? 'In their cabin' : 'In her cabin');
      const day = ship.S.feasts.own.find(r => r.whom === id); born.replaceChildren(day ? `Birthday: ${new Date(2028, day.month - 1, day.day).toLocaleDateString('en-GB', { day: 'numeric', month: 'long' })}` : 'No birthday yet. ', day ? '' : h('button.plain2', { type: 'button', onclick: () => app.open('birthdays', id, { back: true }) }, `Give ${they} one`));
      acts.replaceChildren(...[ship.S.captain.room !== s.room && (ship.behind(s.room) && !ship.S.doors[s.room].let ? act('To the door', 'bell', () => door(app, s.room.slice(6), { back: true })) : act(`Go to ${they}`, 'ship', () => { cards.close(); app.go(s.room); })), s.boarded && act(s.shows ? `Look at ${ship.they(id).her} screen` : `Ask to see ${ship.they(id).her} screen`, 'desk', () => shoulder(app, id, { back: true })), act('Write a letter', 'letter', () => write(app, { to: id }, { back: true })), act('Leave an idea', 'idea', () => app.open('ideas', { to: id }, { back: true })), act(`Draw something for ${they}`, 'crayons', () => app.open('sketch', id, { back: true })),
        ship.S.feasts.open.includes('fish') && s.boarded && !(ship.S.feasts.dress.fish || []).includes(id) && act(`A fish on ${s.bodies > 1 ? 'their backs' : 'her back'}`, 'fish', () => tell(call('feast', { do: 'fish', to: id }).then(() => app.toast(`${s.name} has not noticed a thing.`)))),
        ship.S.sailed && (up(s) ? act('Say good night', 'moon', () => tell(call('tuck', { who: id }))) : act(`Wake ${they}`, 'bell', () => tell(call('wake', { who: id }).then(t => app.toast(typeof t === 'string' && t ? t : `${s.name} is waking up.`)))))].filter(Boolean));
    };
    paint(); card.hear((ev, who) => { if (ev.type === 'feasts') paint(); if (who !== s) return; if (['state', 'doing', 'move', 'self', 'thinking', 'ship', 'shows', 'door', 'seat'].includes(ev.type)) paint(); if (['look', 'mood', 'self', 'seat'].includes(ev.type)) pic.paint(); });
    return [h('div.her', { style: { '--c': s.color } }, pic, h('div', null, title, state, born, acts)),
      h('section', null, h('h3', null, d.rewritten ? (s.bodies > 1 ? 'In their own words' : 'In her own words') : 'On her first day'.replace('her', s.bodies > 1 ? 'their' : 'her')), h('div.own', null, rich(d.card)), h('small', null, d.rewritten ? '' : `The family wrote this. ${s.bodies > 1 ? 'They' : 'She'} may change every word of it.`)),
      d.made.length ? h('section', null, h('h3', null, 'Made by hand'), h('ul.things', null, d.made.map(m => h('li', { title: m.about || m.name }, madeThing(m.id, 78, m.name), h('small', null, m.name))))) : null,
      d.works.length ? h('section', null, h('h3', null, 'In the gallery'), h('ul.things', null, d.works.map(w => h('li', null, h('button.frame', { type: 'button', 'aria-label': w.title, onclick: () => app.open('work', w.id, { back: true }) }, w.thumb ? h('img', { src: `/thumb/${w.id}?${Math.round(w.ts)}`, alt: '' }) : icon('frame', 60)), h('small', null, w.title))))) : null];
  }, o);
}

// A button that waits for something keeps the focus, so that nobody at the keyboard loses the place.
const hold = (b, on) => b.setAttribute('aria-disabled', String(on)), held = b => b.getAttribute('aria-disabled') === 'true';

// What comes back when the captain asks her something: her words, a sign that she heard it, or why there is no answer.
function reply(app, s, did = 'You have asked.') {          // and not “she has heard you”: she may be writing her diary, or waiting for her mind
  const w = app.ship.they(s.id), e = h('div.reply', { 'aria-live': 'polite' }), say = (pic, ...text) => { e.came = true; e.replaceChildren(pic, h('p', null, ...text)); e.scrollIntoView({ block: 'nearest' }); };          // an answer may be here before the question has been passed on
  return Object.assign(e, { asks: () => { e.came = false; }, waits: () => e.came || say(emote('dots', 40), `${did} The answer is ${w.s ? 'hers' : 'theirs'}, and it comes when it comes.`), hers: t => say(portrait(s, 46), h('span.hand', null, `“${s.bodies > 1 ? voices(t).join(' ') : t}”`)), passes: () => say(emote('dots', 40), `${s.name} heard you, and ${w.s ? 'lets' : 'let'} it pass. Another time, perhaps.`), note: t => say(icon('moon', 38), t) });
}

// A monitor from behind, with a sticker of hers.
function back(s) {
  const c = sheetOf(420, 236, 'The back of a monitor'), k = c.width / 420, sk = new Sketch(c.width, c.height, 4.6), body = '#efe6d2', dark = mix(body, INK, .12); sk.move(0, 0, k);
  sk.pen([[214, 150], [300, 196], [392, 226]], 1.2, 1.2, INK); sk.shape(box(178, 190, 64, 22, 3), dark, { ink: .8 }); sk.shape(box(140, 208, 140, 16, 7), body, { ink: .9 }); sk.shape(box(34, 12, 352, 182, 20), body, { ink: 1.15 }); sk.shape(box(116, 58, 188, 104, 14), dark, { ink: .7 }); for (let i = 0; i < 4; i++) sk.line(`M${148} ${78 + i * 11}L${272} ${78 + i * 11}`, .5);
  sk.at(334, 60, 1, .16, 1, () => { sk.shape(star(0, 0, 27, .5), WHITE, { ink: .35 }); sk.flat(star(0, 0, 21, .5), s.color); }); sk.at(78, 160, 1, -.12, 1, () => { sk.shape('M0 12C-24 -4 -12 -22 0 -8C12 -22 24 -4 0 12Z', '#e2584f', { ink: .5 }); }); c.getContext('2d').drawImage(crayon().bake(sk, { grain: 1, wobble: .7 }), 0, 0); return c;
}

// Her screen is turned away. It is hers, so the captain asks, and she turns it round or not.
function turned(app, s, card, asked, news) {
  const { ship } = app, w = ship.they(s.id), says = reply(app, s), ask = h('button.big', { type: 'button', onclick: async () => {
    if (held(ask)) return; hold(ask, true); says.asks(); try { const r = await call('ask_to_look', { who: s.id }); if (r === 'open') card.again(); else if (r === 'asleep') { hold(ask, false); says.note(`${s.name} ${w.s ? 'is' : 'are'} asleep. Ask ${w.them} when ${w.she} ${w.s ? 'is' : 'are'} up.`); } else if (r === 'just') { hold(ask, false); says.note(`You have only just asked. Give ${w.them} a moment.`); } else says.waits(); } catch (e) { hold(ask, false); says.note(e.message); }
  } }, icon('desk', 28), 'May I look?');
  if (asked) { hold(ask, true); says.waits(); } else if (news) setTimeout(() => says.came || says.note(news), 120);          // a moment later, or nobody is told
  card.hear((ev, who) => {
    if (ev.type === 'ship' && ev.data.about === s.id && held(ask)) { hold(ask, false); says.note(ev.data.text); }
    if (who !== s) return; const d = ev.data;
    if (ev.type === 'shows') { if (d.on) card.again(); else if (d.passed) { hold(ask, false); says.passes(); } } else if (ev.type === 'say' && d.answers === 'captain' && ev.room === ship.S.captain.room) { hold(ask, false); says.hers(d.text); }
  });
  return [back(s), h('p', null, `${cap(w.her)} screen is turned away, and what is on it is ${w.s ? 'hers' : 'theirs'}. ${cap(w.she)} may turn it to you, for today or for always, or keep it to ${w.s ? 'herself' : 'themselves'}.`), h('div.row', null, ask), says];
}

// Looking over her shoulder, if she lets the captain. What moves there comes from the ship as it happens.
// `moves`: this is the page in her browser, and one sees it live. A ship from before does not say so, and then only what she surfs is.
const moves = v => v?.moves ?? v?.kind === 'page';
export function shoulder(app, id, o) {
  const { ship, cards } = app, s = ship.seat(id); let was = null, turn = 0;          // `was`: what the captain could do here a moment ago
  return cards.show(`screen:${id}`, cap(`${ship.whose(id)} computer`), async card => {
    const mine = ++turn, d = await call('screen', { who: id }), w = ship.they(id), now = d.away ? 'away' : d.hands ? 'hands' : 'eyes', news = was && was !== now ? `${s.name} ${now === 'away' ? `${w.s ? 'has' : 'have'} turned ${w.her} screen away again` : now === 'hands' ? `${w.s ? 'lets' : 'let'} you use ${w.her} keyboard, too` : was === 'hands' ? `${w.s ? 'keeps' : 'keep'} the keyboard to ${w.s ? 'herself' : 'themselves'} again` : `${w.s ? 'turns' : 'turn'} ${w.her} screen to you`}.` : null; was = now;
    card.el.classList.toggle('exhibit', !d.away); if (d.away) return turned(app, s, card, d.asked, news);          // her screen gets the room there is, and everything else lies beside it
    const says = reply(app, s), glass = h('div.glass'), did = h('ol.did'), bar = h('p.bar'), write = h('p.writing', { 'aria-hidden': 'true' }), under = h('p.quiet'), stand = h('div.screen', null, bar, glass); let live = '', shown = null, eye = null, gone = false, pick = 'now';
    const pre = (t, cls) => { const p = h(`pre.${cls}`, null, t); requestAnimationFrame(() => { p.scrollTop = p.scrollHeight; }); return p; };
    // Her browser as it moves. If that picture breaks off, the next thing on her screen is a new try.
    const look = () => { if (eye || gone) return; const e = eye = h('img.live', { src: `/shoulder/${id}?${Date.now()}`, alt: `The page as it moves.${d.hands ? ' Click in it to use it yourself.' : ''}`, draggable: 'false', tabindex: d.hands ? 0 : null, onerror: () => { if (eye !== e) return; e.remove(); eye = null; gone = true; lay(); } }); if (d.hands) hands(e, () => { pick = 'page'; }, line(o => call('hand', { who: id, ...o }), says)); stand.append(e); };
    const side = (what, text) => h('button', { type: 'button', 'data-side': what, onclick: () => { pick = what; lay(); } }, text), sides = h('div.chips.sides', { hidden: true }, side('now', `What ${w.she} ${w.s ? 'is' : 'are'} doing`), side('page', `${cap(w.her)} browser`));
    // What lies in front: her browser, if that is what she has on her screen or what the captain is busy with; else the thing she is at.
    const lay = () => {
      const v = shown, front = !!eye && (moves(v) || pick === 'page'), own = v?.kind === 'blank' && !!v.title; sides.hidden = !eye || moves(v); sides.querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', String((b.dataset.side === 'page') === front)));
      glass.hidden = front; if (eye) eye.hidden = !front; bar.textContent = front && !moves(v) ? `${cap(w.her)} browser` : own ? '' : v?.kind === 'term' ? `${v.title || '~'}` : v?.title || (s.boarded ? 'Nothing is open.' : 'This one has never been switched on.');
      under.hidden = !d.hands; under.textContent = front ? 'You can click and type in this page. Tab takes you out of it again.' : v?.window ? 'You can click and type in this window. After each time you see how it looks then. Tab takes you out of it again.' : `Nothing here takes clicks just now, but ${w.her} terminal takes what you type.`;
    };
    const show = v => {
      const old = shown, own = v?.kind === 'blank' && !!v.title, pic = v?.image?.startsWith('/glass/') ? v.image : null, there = glass.querySelector('img'); shown = v; glass.className = `glass ${own ? 'off' : v?.kind || 'off'}`; glass.tabIndex = d.hands && v?.window ? 0 : -1;
      if (pic && there && old?.window && v.window) there.src = pic;          // the same window a moment later: the old picture stays until the new one is here
      else glass.replaceChildren(...[own ? h('p.idle', null, `This page is only ${w.s ? 'hers' : 'theirs'}.`) : !v?.kind ? h('p.idle', null, up(s) ? '~' : 'z z z') : v.kind === 'term' ? pre(v.text || '', 'term') : v.kind === 'file' ? pre(v.text || '', 'file') : v.kind === 'image' ? (pic ? h('img', { src: pic, alt: v.title || '', draggable: 'false' }) : h('p.idle', null, 'A picture.')) : h('div.page', null, v.url ? h('small', null, v.url.slice(0, 120)) : null, h('h4', null, v.title || ''), rich((v.text || '').slice(0, 1500)))].filter(Boolean));
      if (own && eye) { eye.src = ''; eye.remove(); eye = null; pick = 'now'; } gone = false; if (moves(v)) look(); lay();
    };
    const step = ev => { const t = ev.type === 'mutter' ? rich(ev.data.text) : ev.data.phase === 'start' ? cap(ev.data.label) : ev.data.phase === 'error' ? `That did not work: ${ev.data.brief || ''}` : null; if (!t) return; did.prepend(h(`li${ev.type === 'mutter' ? '.thought' : ev.data.phase === 'error' ? '.bad' : ''}`, null, h('time', null, clock(ev.ts)), h('div', null, t))); while (did.children.length > 40) did.lastChild.remove(); };
    // In a window of hers: every click and every word takes a new picture, and one more a moment later, when the program has had time to answer.
    let later = null; const touch = line(async o => { clearTimeout(later); await call('her_window', { who: id, do: o ? [o] : [] }); if (o) later = setTimeout(() => shown?.window && mine === turn && cards.open === card && touch(null), 900); }, says); if (d.hands) hands(glass, () => {}, o => shown?.window && inWindow(o, touch), () => !!shown?.window);
    d.recent.forEach(step); if (d.browser) look(); show(d.screen); card.leave = () => { clearTimeout(later); if (eye) eye.src = ''; };
    const may = h('button', { type: 'button', onclick: async () => { if (held(may)) return; hold(may, true); says.asks(); try { const r = await call('ask_to_look', { who: id, hands: true }); if (r === 'open') card.again(); else if (r === 'asleep') { hold(may, false); says.note(`${s.name} ${w.s ? 'is' : 'are'} asleep.`); } else if (r === 'just') { hold(may, false); says.note(`You have only just asked. Give ${w.them} a moment.`); } else says.waits(); } catch (e) { hold(may, false); says.note(e.message); } } }, `May I use ${w.her} keyboard, too?`);
    card.hear((ev, who) => { if (ev.type === 'ship' && ev.data.about === id && held(may)) { hold(may, false); says.note(ev.data.text); } if (who !== s) return; if (ev.type === 'shows') { if (!ev.data.on || ev.data.hands !== d.hands) card.again(); else if (ev.data.passed) { hold(may, false); says.passes(); } } else if (ev.type === 'say' && ev.data.answers === 'captain' && ev.room === ship.S.captain.room) { hold(may, false); says.hers(ev.data.text); } else if (ev.type === 'screen') { show(ev.data); } else if (ev.type === 'term' && shown?.kind === 'term') show({ ...shown, text: ev.data.text }); else if (ev.type === 'mutter' || ev.type === 'tool') { step(ev); live = ''; write.textContent = ''; } else if (ev.type === 'stream' && ev.data.kind !== 'thought') { live = (live + ev.data.text).slice(-400); write.textContent = live; } else if (ev.type === 'thinking' && !ev.data.on) { live = ''; write.textContent = ''; } });
    const typed = h('input', { type: 'text', 'aria-label': 'A command for the terminal', placeholder: 'ls', autocomplete: 'off', spellcheck: 'false' }), said = h('pre.term', { hidden: true });
    if (news) setTimeout(() => { says.came || says.note(news); const on = document.activeElement; if (now === 'hands' && cards.open === card && (!on || on === document.body || on === card.h || on === may)) (eye && !eye.hidden ? eye : shown?.window ? glass : typed).focus({ preventScroll: true }); }, 120);          // a moment later, or nobody is told. Whoever has just been given the keyboard types at once
    return [h('div.over', null, sides, h('div.monitor', null, stand, h('i.led')), under), h('div.beside', null, says, h('p.quiet', null, `${s.name} ${w.s ? 'lets' : 'let'} you look ${d.always ? 'whenever you like' : `until ${w.she} ${w.s ? 'goes' : 'go'} to bed`}.`), !d.hands ? h('div.row', null, may) : null,
      d.hands ? h('details', { open: true }, h('summary', null, `${cap(w.her)} terminal`), h('p', null, `${s.name} will see what you type here, and what came of it.`), h('form.row', { onsubmit: async e => { e.preventDefault(); if (!typed.value.trim()) return; said.hidden = false; said.textContent = '…'; try { said.textContent = await call('help_her', { who: id, command: typed.value }) || '(no output)'; typed.value = ''; } catch (x) { said.textContent = x.message; } } }, typed, h('button', null, 'Run')), said) : null,
      write, h('section', null, h('h3', null, 'Since then'), did, h('p.quiet.none', null, 'Nothing yet.')),
      d.visits.length ? h('details', null, h('summary', null, 'Where this computer has been'), h('p.quiet', null, `Where it has been since ${s.name} turned the screen to you, the newest first.`), h('p.hosts', null, d.visits.join(', '))) : null)];
  }, { ...o, wide: true });
}
// At her shut door: the sign, a knock, and what comes back. If it opens while the captain still stands there, the captain goes in.
export function door(app, id, o) {
  const { ship, cards } = app, s = ship.seat(id), room = `cabin:${id}`, w = ship.they(id);
  return cards.show(`door:${id}`, cap(`${ship.whose(id)} door`), card => {
    const d = ship.S.doors[room], says = reply(app, s, 'You have knocked.'), into = () => { cards.close(); app.go(room); }; let stands = false;
    if (!d || d.let) return [h('p', null, d ? `${s.name} ${w.s ? 'says' : 'say'} you may come in.` : s.room === room ? 'The door is open.' : flow(`The door is open, and ${s.name} ${w.s ? 'is' : 'are'} out.`)), h('div.row', null, h('button.big', { type: 'button', onclick: into }, icon('ship', 28), 'Go in'))];
    const wide = 420, high = Math.round(wide * 334 / 504), pic = sheetOf(wide, high, ' '), hang = d => { const sk = new Sketch(pic.width, pic.height, 4.4 * wide / 504), c = pic.getContext('2d'); sk.move(0, 0, pic.width / 504); curtain(sk, 504, 334, { color: s.color, sign: d.sign, light: up(s) }); c.clearRect(0, 0, pic.width, pic.height); c.drawImage(crayon().bake(sk, { grain: 1, wobble: .7 }), 0, 0); pic.setAttribute('aria-label', `The door is shut${d.sign ? `. On it hangs: “${d.sign}”` : ''}`); }; hang(d); pic.classList.add('cloth');
    const text = h('input', { type: 'text', maxlength: 300, placeholder: 'It’s me. Tea?', 'aria-label': 'What you say through the door, if you like', autocomplete: 'off' }), go = h('button.big', null, icon('bell', 28), 'Knock');
    const knock = async e => { e.preventDefault(); if (held(go)) return; hold(go, true); stands = true; says.asks(); try { const t = await call('knock', { who: id, words: text.value }); text.value = ''; if (t.startsWith('Nothing')) { says.note(t); hold(go, false); } else if (t === 'The door is open.') into(); else says.waits(); } catch (x) { says.note(x.message); hold(go, false); stands = false; } };
    card.hear((ev, who) => {
      if (ev.type === 'ship' && ev.data.about === id) { says.note(ev.data.text); hold(go, false); } if (who !== s) return;
      if (ev.type === 'door') { const now = ship.S.doors[room]; if (now && !now.let) hang(now); else if (stands && (ev.data.waits || ev.data.let)) into(); else card.again(); } else if (ev.type === 'say' && ev.data.through) { says.hers(ev.data.text); hold(go, false); }
    });
    return [pic, h('p', null, `While ${w.her} door is shut, nobody walks in and nobody sees in. If ${w.she} ${w.s ? 'is' : 'are'} awake, ${w.she} ${w.s ? 'hears' : 'hear'} you knock, and whether ${w.she} ${w.s ? 'opens' : 'open'} is up to ${w.them}.`), h('form.row', { onsubmit: knock }, text, go), says, h('div.acts', null, h('button.act', { type: 'button', onclick: () => write(app, { to: id }, { back: true }) }, icon('letter', 26), 'Write a letter'), h('button.act', { type: 'button', onclick: () => girl(app, id, { back: true }) }, icon('ship', 26), `About ${s.name}`))];
  }, o);
}

// One after the other, for letters that overtake each other are no word. Of many small moves of the hand only the last one counts. What does not work is said.
function line(go, says) {
  const wait = []; let busy = false;
  return async o => { if (o?.kind === 'move' && wait.at(-1)?.kind === 'move') wait.pop(); if (o?.[0] === 'keys' && wait.at(-1)?.[0] === 'keys') { wait.at(-1).push(...o.slice(1)); return; } wait.push(o); if (busy) return; busy = true; try { while (wait.length) await go(wait.shift()); } catch (e) { wait.length = 0; says.note(e.message); } busy = false; };
}
// The captain's mouse and keys on her screen. Escape and Tab stay the captain's own, to get out again. `el`: the picture itself, or what it hangs in. `may`: is there anything to use just now?
function hands(el, used, send, may = () => true) {
  const at = e => { const p = el.querySelector('img') || el, r = p.getBoundingClientRect(), w = p.naturalWidth || 1280, t = p.naturalHeight || 800, k = Math.min(r.width / w, r.height / t) || 1; return { x: (e.clientX - r.x - (r.width - w * k) / 2) / (w * k), y: (e.clientY - r.y - (r.height - t * k) / 2) / (t * k) }; }, on = p => p.x >= 0 && p.x <= 1 && p.y >= 0 && p.y <= 1; let down = false, roll = 0, due = null;          // the picture keeps its shape, so there may be air beside it
  el.addEventListener('pointerdown', e => { const p = at(e); if (e.button || !may() || !on(p)) return; e.preventDefault(); el.focus({ preventScroll: true }); el.setPointerCapture?.(e.pointerId); down = true; used(); send({ kind: 'down', ...p }); });
  el.addEventListener('pointermove', e => { if (may() && (down || document.activeElement === el)) send({ kind: 'move', ...at(e) }); });
  for (const over of ['pointerup', 'pointercancel']) el.addEventListener(over, e => { if (down) { down = false; send({ kind: 'up', ...at(e) }); } });
  el.addEventListener('wheel', e => { if (!may()) return; e.preventDefault(); roll += e.deltaY; const p = at(e); due ??= setTimeout(() => { send({ kind: 'wheel', ...p, dy: roll }); roll = 0; due = null; }, 80); }, { passive: false });
  el.addEventListener('keydown', e => { if (!may() || ['Escape', 'Tab', 'Shift', 'Control', 'Alt', 'Meta', 'CapsLock'].includes(e.key) || e.ctrlKey || e.metaKey || e.altKey) return; e.preventDefault(); e.stopPropagation(); used(); send({ key: e.key }); });
}
// The same hand in the words that a window of hers understands: down and up in one place are a click, and from one place to another it is a drag.
let began = null;
function inWindow(o, touch) {
  if (o.kind === 'down') began = o; else if (o.kind === 'up' && began) { const a = began; began = null; touch(Math.hypot(o.x - a.x, o.y - a.y) < .01 ? ['click', a.x, a.y] : ['drag', a.x, a.y, o.x, o.y]); }
  else if (o.kind === 'wheel') touch(['wheel', Math.sign(o.dy) * Math.max(1, Math.round(Math.abs(o.dy) / 100)), o.x, o.y]); else if (o.key) { const k = keyName(o.key); if (k) touch(['keys', k]); }
}

// Dressing up. The picture at the top of the card changes, and the card stays where it is.
// `self`: who is in that picture, `paint`: draws it again, `open`: which of the lists are unfolded.
function dressUp(app, self, paint, open) {
  const { ship } = app, { costume, over, ...made } = self.made, line = h('p', { style: { minHeight: '3em' } }), lists = h('div'), off = h('button', { type: 'button', onclick: () => put(null) }, 'Take it off');
  const name = k => cap(COSTUMES[k] ? k : ship.name(k.slice(3))), about = k => COSTUMES[k]?.about || 'a wig like her hair, and clothes like hers';
  const tell = () => {
    const k = self.made.costume; off.style.visibility = k ? '' : 'hidden'; for (const b of lists.querySelectorAll('button')) b.setAttribute('aria-pressed', String(b.dataset.as === k));
    line.textContent = k ? `${name(k)}: ${about(k)}.${ship.S.captain.room === 'chapel' ? ' It waits at the door of the chapel until you leave.' : ''}` : 'Over everything else, and everybody in the room sees it.';
  };
  const put = k => call('look', { costume: k || 'none' }).then(() => { self.made = k ? { ...made, costume: k } : made; tell(); paint(); }, e => app.toast(e.message, 'warn'));
  const small = k => h('li', null, h('button.friend', { type: 'button', 'data-as': k, title: about(k), style: { '--c': ship.seat(k.slice(3))?.color || '#e8a33d' }, onclick: () => put(self.made.costume === k ? null : k) }, stamp({ ...self, fish: false, made: { ...made, costume: k } }), h('small', null, name(k))));
  const party = ship.S.feasts.dress.looks.some(l => ['halloween', 'carnival', 'pirate'].includes(l));
  for (const [title, all] of [['A costume', Object.keys(COSTUMES)], ['One of the girls', ship.S.seats.map(s => `as:${s.id}`)]]) {
    const list = h('ul.class'), fill = () => { if (!list.firstChild) { list.append(...all.map(small)); tell(); } };
    open[title] ??= all.includes(costume) || (party && title === 'A costume'); if (open[title]) fill();
    lists.append(h('details', { open: open[title], ontoggle: e => { open[title] = e.target.open; if (open[title]) fill(); } }, h('summary', null, title), list));
  }
  tell(); return h('section', null, h('div.row', null, h('h3', null, 'Dress up'), off), line, lists);          // nothing below moves while the captain tries one after the other
}

// The captain's cabin has a door as well.
function own(app, again) {
  const { ship } = app, d = ship.S.doors['cabin:captain'], sign = h('input', { type: 'text', maxlength: 80, value: d?.sign || '', placeholder: 'words for the outside', 'aria-label': 'The sign on your door', autocomplete: 'off' }), tell = p => p.then(again, e => app.toast(e.message, 'warn'));
  const shut = async e => { e.preventDefault(); if (ship.S.captain.room !== 'cabin:captain') await call('go', { room: 'cabin:captain' }); await call('door', { shut: true, sign: sign.value }); };
  return h('section', null, h('h3', null, 'Your door'), h('p', null, d ? 'It is shut. Whoever wants something knocks, and it opens again when you go out.' : 'While it is shut, nobody walks in on you. They knock, and you let them in or not.'), h('form.row', { onsubmit: e => tell(shut(e)) }, sign, h('button', null, d ? 'Change the sign' : ship.S.captain.room === 'cabin:captain' ? 'Shut it' : 'Go in and shut it')), d ? h('div.row', null, h('button', { type: 'button', onclick: () => tell(call('door', { shut: false })) }, 'Open it')) : null);
}

// The captain's own cabin: uniforms, presents, and where they hang.
export function mine(app, o) {
  const { ship, cards } = app, open = {};
  return cards.show('mine', 'Your own things', async function build(card) {
    const c = ship.S.captain, chest = await call('chest'), again = () => cards.refresh(build), tell = p => p.then(again, e => app.toast(e.message, 'warn')), me = { id: 'captain', look: c.look, made: c.wears || {}, mood: 'calm' }, worn = new Set(Object.values(c.wears || {}));
    const style = c.style || {}, field = (key, label) => h('label.swatch', null, h('input', { type: 'color', value: style[key] || DEFAULT_ROOMS.captain[key], onchange: e => tell(call('furnish', { [key]: e.target.value })) }), label), where = { wall: 'wall_left', ornament: 'wall_left', card: 'wall_left', ceiling: 'ceiling', floor: 'floor', pumpkin: 'floor', desk: 'desk_left', egg: 'desk_left' }, fish = !!ship.S.feasts.dress.fish?.includes('captain');
    const put = m => call('furnish', { what: String(m.id) }).catch(() => call('furnish', { what: String(m.id), where: where[m.kind] }));                // a free spot, or else the first of its kind
    const gives = m => h('select.gives', { 'aria-label': `Give a copy of “${m.name}” to`, onchange: async e => { const to = e.target.value; e.target.value = ''; if (to) try { await call('give', { number: m.id, to }); app.toast(`${ship.name(to)} has “${m.name}” now too.`); } catch (x) { app.toast(x.message, 'warn'); } } }, h('option', { value: '' }, 'Give a copy to…'), ship.S.seats.filter(s => s.boarded).map(s => h('option', { value: s.id }, s.name)));
    const self = { ...me, fish }, pic = figure(self);
    return [h('div.her', { style: { '--c': '#2b3c70' } }, pic, h('div', null, h('p.state', null, `${c.name === 'Captain' ? 'The' : `${c.name},`} captain of ${ship.S.ship}.`), fish ? h('p', null, 'Somebody has stuck a paper fish on your back. ', h('button', { type: 'button', onclick: () => tell(call('feast', { do: 'unfish' }).then(r => app.toast(r.by ? `It was ${ship.name(r.by)}!` : 'It is off.'))) }, 'Take it off')) : null, h('div.acts', null, Object.keys(CAPTAINS).map(k => h('button.act', { type: 'button', 'aria-pressed': String(k === c.look), onclick: () => tell(call('look', { look: k })) }, portrait({ id: 'captain', look: k, made: {} }, 34), { cap: 'The cap', headphones: 'Headphones', long: 'Long hair', cat: 'Cat ears' }[k] || k))))),
      dressUp(app, self, pic.paint, open), own(app, again),
      h('section', null, h('h3', null, 'Presents'), chest.length ? h('ul.things.big', null, chest.map(m => { const wear = ['top', 'bottom', 'hat', 'neck', 'held'].includes(m.kind), on = worn.has(m.id); return h('li', null, madeThing(m.id, 92, m.name), h('b', null, m.name), h('small', null, m.giver ? `from ${ship.name(m.giver)}` : ''), h('button', { type: 'button', onclick: () => tell(wear ? call('wear', on ? { off: m.kind } : { number: m.id }) : m.kind === 'motif' ? call('furnish', { motif: String(m.id) }) : put(m)) }, wear ? (on ? 'Take it off' : 'Wear it') : m.kind === 'motif' ? 'Print it on the walls' : 'Put it up in your cabin'), m.giver ? null : gives(m)); })) : h('p.quiet', null, 'Nothing yet. The girls can sew, draw and build, and sometimes they make something for you.')),
      h('section', null, h('h3', null, 'Your cabin'), h('div.row', null, field('wall', 'Walls'), field('floor', 'Floor'), field('blanket', 'Blanket')), h('p', null, h('button', { type: 'button', onclick: () => { cards.close(); app.go('cabin:captain'); } }, 'Go and look')))];
  }, o);
}
export { listed, minutes, when };
