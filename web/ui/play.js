// A program of theirs, running in a sealed computer of its own. What it writes stands here in letters,
// a window it opens is a moving picture, and the captain's keys and mouse go to it.

import { call } from './ship.js';
import { h } from './kit.js';

const NAMES = { ArrowUp: 'up', ArrowDown: 'down', ArrowLeft: 'left', ArrowRight: 'right', Enter: 'enter', Escape: 'esc', Backspace: 'backspace', Delete: 'delete', Insert: 'insert', Home: 'home', End: 'end', PageUp: 'pageup', PageDown: 'pagedown', ' ': 'space', Shift: 'shift', Control: 'ctrl', Alt: 'alt' };
const MODS = ['shift', 'ctrl', 'alt'], KEEP = 1000, MISSING = /No module named '([\w.]+)'/;
export const name = k => NAMES[k] || (/^F\d+$/.test(k) ? k.toLowerCase() : [...k].length === 1 ? k : null);
// A line comes as pieces of one look: letters, their colour, what lies under them, and how they are written (see player.py).
export const line = runs => h('div', null, runs.length ? runs.map(([t, ink, ground, how]) => (ink || ground || how ? h(`span${how & 1 ? '.b' : ''}${how & 2 ? '.i' : ''}${how & 4 ? '.u' : ''}${how & 8 ? '.w' : ''}${how & 16 ? '.f' : ''}`, { style: { ...(ink && { color: ink }), ...(ground && { background: ground }) } }, document.createTextNode(t)) : document.createTextNode(t))) : document.createTextNode('\u200b'));

// `ask`: what is to run, as the ship wants to hear it. `back`: what a click on "Put it away" does.
export function player(app, card, ask, back) {
  const past = h('div'), now = h('div'), tty = h('pre.tty', { tabindex: 0, role: 'log', 'aria-live': 'off', 'aria-label': 'The terminal of this program' }, past, now), eye = h('img.window', { tabindex: 0, alt: 'The window of this program', draggable: 'false', hidden: true }), sign = h('p.sign', { role: 'status' }), words = h('input', { type: 'text', 'aria-label': 'Words to start it with', placeholder: 'words to start it with, if it takes any', spellcheck: 'false', autocomplete: 'off' });
  const again = h('form.row', { onsubmit: e => { e.preventDefault(); start(); } }, words, h('button', null, 'Run it again')), el = h('div.play.work', null, h('div.ground', null, eye, tty), h('div.row.under', null, sign, h('button.plain2', { type: 'button', onclick: () => el.requestFullscreen?.() }, 'Fill the screen'), h('button.plain2', { type: 'button', onclick: () => { stop(); back(); } }, 'Put it away')), again);
  let p = null, rows = [], pending = [], busy = false, gone = false, beat = null, turn = 0;
  const say = () => { const said = tty.textContent, needs = said.match(MISSING)?.[1]; sign.textContent = !p ? 'One moment…' : p.size && !p.off ? 'It has a window. Click in it to use it; Tab takes you out of it again.' : p.over == null ? (p.off ? 'It was stopped.' : 'It is running. Click in it to type; Tab takes you out of it again.') : p.over ? `It has ended with an error (${p.over}).${needs ? ` It needs “${needs}”, which this computer does not have.` : ''}` : 'It has come to its end.'; el.classList.toggle('ended', !!p && (p.off || p.over != null)); };
  const low = () => tty.scrollHeight - tty.scrollTop - tty.clientHeight < 40;
  const put = (y, runs) => { const l = line(runs); if (rows[y]) rows[y].replaceWith(l); else now.append(l); rows[y] = l; };
  // Empty lines at the end are only air: without them a short answer stands at the top and nothing has to be scrolled.
  const trim = () => { let last = rows.length - 1; while (last > 0 && rows[last].textContent === '\u200b' && last > p.at[1]) last--; rows.forEach((r, y) => { r.hidden = y > last; r.classList.remove('here'); }); if (p.at[2] && p.over == null && !p.off) { const r = rows[p.at[1]]; r?.classList.add('here'); r?.style.setProperty('--x', p.at[0]); } };
  function take(d) {
    const down = low();
    if (d.whole) { p = d; past.replaceChildren(...d.past.map(line)); now.replaceChildren(); rows = []; for (let y = 0; y < d.tall; y++) put(y, d.rows[y] || []); } else {
      p.n = d.n; if (d.past?.length) { past.append(...d.past.map(line)); while (past.childElementCount > KEEP) past.firstChild.remove(); }
      for (const [y, r] of Object.entries(d.rows || {})) put(+y, r); if (d.at) p.at = d.at; if (d.over != null) p.over = d.over; if (d.off) p.off = true; if (d.size) p.size = d.size.length ? d.size : null;
    }
    trim(); const seen = !!p.size && !p.off; if (seen && eye.hidden) { eye.src = `/window/${p.id}?${Date.now()}`; eye.hidden = false; if (el.contains(document.activeElement) || document.activeElement === document.body) eye.focus({ preventScroll: true }); } else if (!seen && !eye.hidden && p.over == null && !p.off) { eye.hidden = true; eye.src = ''; }          // when it is over the last picture stays
    if (p.size) eye.style.setProperty('--shape', `${p.size[0]} / ${p.size[1]}`);
    el.classList.toggle('windowed', !eye.hidden); tty.hidden = !eye.hidden && !tty.textContent.replace(/[\u200b\s]/g, ''); say(); if (down) tty.scrollTop = tty.scrollHeight;          // last, because the line for another try takes some of the room
  }
  const look = async () => { if (!p || gone) return; try { const d = await call('playing', { id: p.id, n: p.n }); if (d.whole && !gone && d.id === p.id) take(d); } catch { if (p && !p.off) { p.off = true; say(); } } };
  // One after the other: letters that overtake each other are no word.
  const send = async (...k) => { if (!p || p.off) return; const last = pending.at(-1); if (k[0] === 'to' && last?.[0] === 'to') pending.pop(); if (k[0] === 'keys' && last?.[0] === 'keys') last.push(...k.slice(1)); else pending.push(k); if (busy) return; busy = true; try { while (pending.length && !gone) { const all = pending; pending = []; await call('playing', { id: p.id, do: all }); } } catch { pending = []; } busy = false; };
  async function start() {
    const mine = ++turn; p = null; rows = []; past.replaceChildren(); now.replaceChildren(); eye.hidden = true; eye.src = ''; tty.hidden = false; el.classList.remove('windowed'); say();
    tty.style.setProperty('--size', `${Math.max(12, Math.min(22, (tty.clientWidth - 40) / 61, (tty.clientHeight - 30) / 39))}px`);          // a hundred letters wide and thirty lines high, as large as they can be read there
    const w = h('span', null, 'm'.repeat(50)); now.append(w); const g = getComputedStyle(tty), n = Math.floor((tty.clientWidth - parseFloat(g.paddingLeft) * 2) / (w.getBoundingClientRect().width / 50 || 9)), t = Math.floor((tty.clientHeight - parseFloat(g.paddingTop) * 2) / (parseFloat(g.lineHeight) || 19)); now.replaceChildren();
    try { const d = await call('run_it', { ...ask, words: words.value, wide: Math.max(80, Math.min(160, n || 100)), tall: Math.max(24, Math.min(50, t || 30)) }); if (gone || mine !== turn) { call('enough', { id: d.id }).catch(() => {}); return; } take(d); look(); tty.focus({ preventScroll: true }); } catch (e) { if (mine === turn) sign.textContent = e.message; }
  }
  const stop = () => { if (gone) return; gone = true; clearInterval(beat); eye.src = ''; if (p) call('enough', { id: p.id }).catch(() => {}); };
  // ---- keys and the mouse. Tab is not for the program: it is the way out of it
  const ours = e => e.metaKey || (e.ctrlKey && !e.altKey && ['v', 'r', 't', 'w', 'n', '+', '-', '0'].includes(e.key.toLowerCase())) || (e.ctrlKey && e.key.toLowerCase() === 'c' && !getSelection().isCollapsed);
  const over = e => e.key === 'Tab' || !p || p.off || p.over != null || ours(e);
  tty.addEventListener('keydown', e => { if (over(e)) return; const k = name(e.key); if (!k || MODS.includes(k)) return; e.preventDefault(); e.stopPropagation(); const held = [e.ctrlKey && !e.getModifierState?.('AltGraph') && 'ctrl', e.altKey && 'alt', e.shiftKey && [...e.key].length > 1 && 'shift'].filter(Boolean); send('keys', [...held, k === '+' && held.length ? 'plus' : k].join('+')); tty.scrollTop = tty.scrollHeight; });
  tty.addEventListener('paste', e => { const text = e.clipboardData?.getData('text'); if (text && p && !p.off) { e.preventDefault(); e.stopPropagation(); send('keys', { text }); } });
  eye.addEventListener('keydown', e => { if (over(e)) return; const k = name(e.key); if (!k) return; e.preventDefault(); e.stopPropagation(); if (!e.repeat) send('down', k); });
  eye.addEventListener('keyup', e => { const k = name(e.key); if (k && e.key !== 'Tab') { e.stopPropagation(); send('up', k); } }); eye.addEventListener('blur', () => send('loose'));
  const at = e => { const r = eye.getBoundingClientRect(), [w, t] = p?.size || [r.width, r.height], k = Math.min(r.width / w, r.height / t) || 1; return [(e.clientX - r.x - (r.width - w * k) / 2) / (w * k), (e.clientY - r.y - (r.height - t * k) / 2) / (t * k)]; };          // the picture keeps its shape, so there may be air beside it
  eye.addEventListener('pointerdown', e => { e.preventDefault(); eye.focus({ preventScroll: true }); eye.setPointerCapture?.(e.pointerId); send('click', ...at(e), e.button + 1, true); }); eye.addEventListener('pointerup', e => send('click', ...at(e), e.button + 1, false)); eye.addEventListener('pointermove', e => send('to', ...at(e))); eye.addEventListener('contextmenu', e => e.preventDefault());
  let roll = 0; eye.addEventListener('wheel', e => { e.preventDefault(); roll += e.deltaY; const n = Math.trunc(roll / 60); if (n) { roll -= n * 60; send('wheel', n); } }, { passive: false });
  card.hear(ev => { if (ev.type !== 'play' || !p || gone || ev.data.id !== p.id || ev.data.n <= p.n) return; if (ev.data.n > p.n + 1) look(); else take(ev.data); });
  beat = setInterval(look, 8000); const left = card.leave; card.leave = () => { left?.(); stop(); }; return { el, start, stop };
}
export const SEALED = 'It runs in a computer of its own that has none of your files and no internet, and it is gone when you put it away.';

// The buttons for whatever can be run, and what happens to the paper when one is pressed.
export function runnable(names, go) {
  if (!names?.length) return null; const [first, ...more] = names;
  return h('div.runs', null, h('button.go2', { type: 'button', 'data-key': 'run', title: SEALED, onclick: () => go(first) }, more.length ? `Run ${first}` : 'Run it'), more.length ? h('details', null, h('summary', null, 'Or another part of it'), h('ul.plain', null, more.map(n => h('li', null, h('button.plain2', { type: 'button', onclick: () => go(n) }, n))))) : null);
}
// From a letter, or from between somebody's words: a card for the program alone.
export function run(app, ask, title, o) {
  return app.cards.show('play', title, card => {
    card.el.classList.add('exhibit'); const it = player(app, card, ask, () => (app.cards.stack.length ? app.cards.back() : app.cards.close())); setTimeout(it.start);
    return [it.el, h('div.beside', null, h('p.quiet', null, SEALED), ask.code ? h('pre.code', null, ask.code) : null)];
  }, { wide: true, back: true, ...o });
}
