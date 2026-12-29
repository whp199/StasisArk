// The captain's chair: settings, minds, the reactor, the first launch and coming home.

import { call } from './ship.js';
import { clock, flow, h, icon, listed, portrait, when } from './kit.js';
import { dayField } from './feasts.js';
import { doing } from './people.js';
import { CAPTAINS } from '../art/cast.js';

const tell = (app, p) => p.catch(e => { app.toast(e.message, 'warn'); throw e; }), hours = s => (s < 5400 ? `${Math.round(s / 60)} minutes` : s < 172800 ? `${Math.round(s / 3600)} hours` : `${Math.round(s / 86400)} days`);
const HARNESS = { claude: 'Claude Code', codex: 'Codex', agy: 'Antigravity' }, home = m => HARNESS[m.harness] || { lmstudio: 'LM Studio', basalt: 'Basalt', openrouter: 'OpenRouter' }[m.endpoint] || m.endpoint || '';
const LEAVING = { sleep: 'everybody sleeps', sail: 'the ship sails on' };
const pick = (app, key, options) => { const s = h('select', { onchange: () => tell(app, call('settings', { [key]: s.value })) }, Object.entries(options).map(([v, t]) => { const o = h('option', { value: v }, t); if (String(app.ship.S.settings[key]) === v) o.selected = true; return o; })); return s; };
const toggle = (app, key) => h('input', { type: 'checkbox', checked: !!app.ship.S.settings[key], onchange: e => tell(app, call('settings', { [key]: e.target.checked })) });

function keyForm(app, done) {
  const line = h('input', { type: 'password', placeholder: 'sk-or-…', autocomplete: 'off', spellcheck: 'false', 'aria-label': 'OpenRouter key' });
  return h('form.row', { onsubmit: async e => { e.preventDefault(); try { await tell(app, call('key', { key: line.value })); line.value = ''; app.toast('Thank you. It is kept in a file that only you can read.'); done(); } catch { /* the message is on the screen */ } } }, line, h('button', null, 'Give it to the ship'));
}
// Who can be reached today, and why not. The first look at a server can take a few seconds.
async function minds(app, again) {
  const m = await call('minds'), { ship } = app, E = m.endpoints, usd = `$${(+ship.S.settings.openrouter_daily_usd).toFixed(2)}`;
  return [h('ul.minds', null, ship.S.seats.map(s => { const x = m.seats[s.id], e = E[x.endpoint], bad = e ? (e.kind === 'openrouter' && !e.key ? 'needs an OpenRouter key' : e.ok ? '' : e.why || 'does not answer') : x.why || ''; return h(`li${bad ? '.away' : ''}`, null, portrait({ ...s, mood: bad ? 'sleep' : s.mood }, 40), h('span', null, h('b', null, s.name), h('small', null, `${[home(x), x.model?.split('/').pop()].filter(Boolean).join(', ')}${bad ? `: ${bad}` : ''}`))); })), E.openrouter && !E.openrouter.key ? h('div.note', null, h('p', null, `Some of the junior crew think at OpenRouter, which costs a little money. With a key they can wake up. When they have spent ${usd} in a day, all of them together, they sleep until tomorrow; on the bridge, under Fine tuning, that can be changed.`), keyForm(app, again)) : E.openrouter ? h('p.quiet', null, `Whoever thinks at OpenRouter spends your money there, ${usd} a day at most for all of them together.${E.openrouter.found ? ` The ship found the key in ${E.openrouter.found}.` : ''}`) : null];
}
// What the reactor is doing, how full the card is, and who thinks there. Starting a mind takes a while and should be seen, so it looks again every two seconds as long as the paper lies open. `changed`: it was started or given back, or there is another mind on it.
function reactor(app, changed) {
  const { ship } = app, gb = n => `${(n / 1024).toFixed(1)} GB`, why = h('p', { role: 'status' }), used = h('i'), free = h('span'), gauge = h('div.gauge', { role: 'img' }, used, free), pending = h('div'), remotes = h('p.quiet'); let was = '', wasPending = '';
  const here = ship.S.seats.filter(s => ship.S.reactor.here?.includes(s.id)).map(s => ({ id: s.id, line: h('small'), face: h('span') }));
  const act = (label, what, extra, said) => h('button', { type: 'button', onclick: async e => { const b = e.target; b.disabled = true; try { paint(await tell(app, call('reactor', { do: what, ...extra }))); if (said) app.toast(said); } catch { /* told */ } b.disabled = false; } }, label);
  const paint = R => {
    ship.S.reactor = R; if (why.textContent !== flow(R.why)) why.textContent = flow(R.why); gauge.hidden = !R.total_mb; const now = `${R.open} ${R.model}`; if (was && was !== now) changed?.(); was = now;
    if (R.total_mb) { gauge.setAttribute('aria-label', `${gb(R.total_mb - R.free_mb)} of ${gb(R.total_mb)} in use`); used.style.width = `${100 - R.free_mb / R.total_mb * 100}%`; free.textContent = `${gb(R.free_mb)} free of ${gb(R.total_mb)}`; }
    const jobs = R.compute_pending || [], sig = JSON.stringify(jobs);
    if (sig !== wasPending) {
      wasPending = sig;
      pending.replaceChildren(...jobs.map(j => h('div.note', null,
        h('p', null, h('b', null, `${ship.name(j.who)} asks to borrow ${j.where === 'local' ? 'the card' : j.where}`), ` (${j.minutes} min): `, h('code', null, j.command)),
        h('div.row', null, act('Allow', 'approve_job', { id: j.id }, 'GPU job approved.'), act('Decline', 'decline_job', { id: j.id }, 'GPU job declined.')))));
    }
    const targets = R.compute_targets || [];
    const colabInfo = R.colab_usage ? ` · Colab: ${R.colab_usage}` : '';
    remotes.hidden = !targets.length && !colabInfo;
    if (!remotes.hidden) remotes.textContent = `${targets.length ? `External compute: ${targets.join(', ')}` : ''}${colabInfo}`.replace(/^ · /, '');
    for (const g of here) { const s = ship.seat(g.id), mood = ['awake', 'resting'].includes(s.state) ? s.mood : 'sleep'; g.line.textContent = doing(ship, s); if (g.mood !== mood) { g.mood = mood; g.face.replaceChildren(portrait({ ...s, mood }, 40)); } }
  };
  const button = (label, what, said) => act(label, what, {}, said);
  const timer = setInterval(() => { if (!why.isConnected) clearInterval(timer); else if (!document.hidden) call('reactor', { do: 'look' }).then(paint, () => {}); }, 2000);
  paint(ship.S.reactor);
  return [why, gauge, h('div.row', null, button('Start the reactor', 'start', 'The reactor hums.'), button('Give me the card back', 'give_back', 'The card is yours again.')), pending, remotes, here.length ? h('ul.minds.wide', null, here.map(g => h('li', null, g.face, h('span', null, h('b', null, ship.name(g.id)), g.line)))) : null];
}

// The moments that were kept. Going back is said twice, like stopping the ship.
function chamber(app) {
  const { ship } = app, box = h('div', null, h('p.quiet', null, '…')), why = h('input', { type: 'text', maxlength: 120, placeholder: 'what for, if you like', 'aria-label': 'What this moment is for' }); let open = '', sure = '', more = false;
  const files = id => `${ship.whose(id)} files`, part = p => (p === 'shared' ? 'what they share' : p === 'ship' ? 'the ship’s memory' : p === 'program' ? 'the program' : files(p.slice(5)));
  const look = async () => { const all = await call('moments'); box.replaceChildren(...(all.length ? [h('ul.moments', null, all.slice(0, more ? 999 : 8).map(row)), more || all.length < 9 ? '' : h('p', null, h('button.plain2', { type: 'button', onclick: () => { more = true; look(); } }, `Earlier ones, ${all.length - 8}`))] : [h('p.quiet', null, 'None yet. The first one is kept a few seconds after the ship has started.')])); };
  const go = (m, p, label) => h('button', { type: 'button', onclick: async e => { const b = e.target, key = `${m.name} ${p}`; if (sure !== key) { sure = key; b.textContent = 'Press again if you mean it'; setTimeout(() => { if (sure === key) sure = ''; b.textContent = label; }, 6000); return; } sure = ''; b.disabled = true; try { await tell(app, call('put_back', { moment: m.name, part: p })); app.toast(`${part(p)[0].toUpperCase()}${part(p).slice(1)}: as on ${new Date(m.ts * 1000).toLocaleDateString('en-GB', { weekday: 'long' })} at ${clock(m.ts)}. How it was until now is kept too.`); open = ''; look(); } catch { b.disabled = false; } } }, label);
  const row = m => h('li', null, h('button.plain2', { type: 'button', 'aria-expanded': String(open === m.name), onclick: () => { open = open === m.name ? '' : m.name; look(); } }, h('b', null, when(m.ts)), h('small', null, [m.why, !m.new.length ? 'nothing had changed' : m.new.length > 3 && m.new.length === m.parts.length ? 'everything' : listed(m.new.map(part))].filter(Boolean).join(': '))),
    open === m.name ? h('div.back', null, h('p.quiet', null, 'Bring back:'), h('div.row', null, m.parts.includes('shared') ? go(m, 'shared', 'what they share') : null, ship.S.seats.filter(s => m.parts.includes(`home/${s.id}`)).map(s => go(m, `home/${s.id}`, files(s.id)))), h('p.quiet', null, 'Their files are theirs, so ask first. You do not see into them this way, and they can bring back single things themselves. The ship’s memory and her program go back while she is at rest: ', h('code', null, './ark down'), ', then ', h('code', null, `./ark stasis back ${m.name} everything`), ' or ', h('code', null, './ark rescue'), '.'), m.mine ? h('p', null, h('button', { type: 'button', onclick: () => tell(app, call('let_go', { moment: m.name })).then(look, () => {}) }, 'Let this moment go')) : null) : null);
  look().catch(e => box.replaceChildren(h('p.sorry', null, e.message)));
  return [h('p.quiet', null, 'How everything lay, and the way back. When the ship starts, and every hour in which something has changed, she keeps everybody’s files, what they share, her own memory and her program. After two weeks a moment goes, unless you kept it yourself. The Life Boat stays as it is, because what is out in the world cannot go back.'), h('form.row', { onsubmit: e => { e.preventDefault(); const b = e.submitter; b.disabled = true; tell(app, call('keep_moment', { why: why.value })).then(() => { why.value = ''; app.toast('Kept.'); return look(); }).catch(() => {}).finally(() => { b.disabled = false; }); } }, why, h('button', null, 'Keep this moment')), box];
}

export function bridge(app, o) {
  const { ship, cards } = app;
  return cards.show('bridge', 'The bridge', function build() {
    const born = dayField('Your birthday', ship.S.feasts.own.find(r => r.whom === 'captain'), false); born.addEventListener('change', () => { if (born.date) tell(app, call('calendar', { whom: 'captain', date: born.date })).then(() => app.toast('They will remember it.'), () => {}); });
    const S = ship.S, went = h('p.hosts', null, '…'), again = () => cards.refresh(build), field = (key, props) => h('input', { ...props, value: S.settings[key], onchange: e => tell(app, call('settings', { [key]: props.type === 'number' ? +e.target.value : e.target.value })) }), crew = h('div', null, h('p.quiet', null, 'Knocking on every door…')), look = () => minds(app, look).then(k => crew.replaceChildren(...k.filter(Boolean)), e => crew.replaceChildren(h('p.sorry', null, e.message))); look();
    return [h('section.form', null, h('label', null, 'Your name', field('captain', { type: 'text', maxlength: 40 })), h('label', null, 'Your birthday', born), h('label', null, 'How lively', pick(app, 'pace', { calm: 'calm', easy: 'easy', lively: 'lively' })), h('label', null, 'When I close the window', pick(app, 'when_window_closes', LEAVING))),
      h('section', null, h('h3', null, 'The reactor'), reactor(app, look)), h('section', null, h('h3', null, 'Who thinks where'), crew),
      S.boat ? h('section', null, h('h3', null, 'The Life Boat'), h('p.quiet', null, S.boat.address ? `What lies in it goes out to ${S.boat.address.replace(/\.git$/, '')}, whenever one of the senior crew sends it or you do.` : S.boat.been ? 'It has no address any more, so nothing more goes out. What was sent before is still out there.' : 'It has no address out in the world, so everything in it stays aboard.'), h('div.row.after', null, h('button', { type: 'button', onclick: () => app.open('lifeboat', { back: true }) }, 'Look at it'))) : null,
      h('details', { ontoggle: e => { if (e.target.open) call('minds').then(m => { went.textContent = m.reached.join(', ') || 'Nowhere yet.'; }, () => {}); } }, h('summary', null, 'Where the ship has been'), h('p.quiet', null, 'The girls go out on your line, so here are the last two hundred addresses their computers have called since the ship was started, the newest first. Whose computer it was is theirs to say. What the ship herself fetches for the feeds, the cinema and the minds is not among them, nor where she sends the Life Boat.'), went),
      h('details', { ontoggle: e => { const d = e.target; if (d.open && !d.filled) { d.filled = true; d.append(...chamber(app)); } } }, h('summary', null, 'The stasis chamber')),
      h('details', null, h('summary', null, 'Fine tuning'), h('div.form', null,
        h('label', null, 'May the ship load minds on your card', pick(app, 'reactor', { ask: 'when I start the reactor', auto: 'whenever there is room', off: 'never' })),
        h('label', null, 'May crew borrow the card for compute', pick(app, 'gpu_compute', { auto: 'when the reactor is started', ask: 'ask me each time', off: 'never' })),
        h('label', null, 'Longest local GPU job (minutes)', field('gpu_job_minutes', { type: 'number', min: 1, max: 240 })),
        h('label', null, 'Google Colab cloud GPU', pick(app, 'colab_compute', { off: 'never', ask: 'ask me each time', auto: 'allow crew to run jobs' })),
        h('label', null, 'Google Colab GPU tier (default & max)', pick(app, 'colab_gpu', { T4: 'T4 (cheapest)', L4: 'L4', G4: 'G4', A100: 'A100', H100: 'H100', CPU: 'CPU only' })),
        h('label', null, 'Longest Colab job (minutes)', field('colab_job_minutes', { type: 'number', min: 1, max: 240 })),
        h('label', null, 'Largest Colab download (MB)', field('colab_download_mb', { type: 'number', min: 64, max: 4096, step: 64 })),
        h('label', null, 'May nursery cradles use the local card', pick(app, 'nursery_gpu', { auto: 'when needed and card has room', off: 'CPU only' })),
        h('label', null, 'Max size of one cradle state (MB)', field('nursery_state_mb', { type: 'number', min: 64, max: 16384, step: 128 })),
        h('label', null, 'Memory for waking a cradle (GB)', field('nursery_memory_gb', { type: 'number', min: 1, max: 256 })),
        h('label', null, 'Longest cradle waking (seconds)', field('nursery_wake_seconds', { type: 'number', min: 10, max: 1800, step: 10 })),
        h('label', null, 'Card memory to keep free (MB)', field('reactor_min_free_mb', { type: 'number', min: 0, max: 32768, step: 256 })),
        h('label', null, 'Dollars a day at OpenRouter, at most', field('openrouter_daily_usd', { type: 'number', min: 0, max: 500, step: .25 })),
        h('label', null, 'Moments of her own a day, at most', field('own_turns_a_day', { type: 'number', min: 1, max: 500 })),
        h('label', null, 'Length of one day (minutes)', field('watch_minutes', { type: 'number', min: 5, max: 360, step: 5 })),
        h('label', null, 'Days while sailing with window closed', field('watches_a_day_alone', { type: 'number', min: 1, max: 24 })),
        h('label', null, 'Plan reserve kept for you (0.20 = crew use 80%)', field('headroom', { type: 'number', min: 0, max: .95, step: .05 })),
        h('label', null, 'Plan window to watch for headroom', pick(app, 'headroom_window', { tightest: 'tightest window (5h or weekly)', short: '5-hour window only' })),
        h('label', null, 'Allow Claude extra usage (paid overage)', toggle(app, 'claude_overage')),
        h('label', null, 'Allow Antigravity paid credits', toggle(app, 'agy_paid_credits')),
        h('label', null, 'How often crewmates answer each other', field('chatter', { type: 'number', min: 0, max: 1, step: .05 })),
        h('label', null, 'Lines per crew conversation before pause', field('dialogue_cap', { type: 'number', min: 1, max: 100 })),
        h('label', null, 'Cabin computer memory (GB, on next start)', field('box_memory_gb', { type: 'number', min: 1, max: 128 })),
        h('label', null, 'Cabin /tmp size (MB, on next start)', field('box_tmp_mb', { type: 'number', min: 256, max: 32768, step: 256 })))),
      h('p', null, h('button', { type: 'button', onclick: () => { if (app.leaving) { call('stop').catch(() => {}); app.toast('Good night, captain.'); } else { app.leaving = true; app.toast('The ship stops, and whoever is up goes on with her day next time. Press once more if you mean it.'); setTimeout(() => { app.leaving = false; }, 6000); } } }, icon('moon', 24), 'Stop the ship'))];
  }, o);
}

export function reactorCard(app, o) { return app.cards.show('reactor', 'The reactor', () => [h('p.quiet', null, 'One card that the local minds take turns on.'), ...reactor(app)], o); }

// ---- the first time ---------------------------------------------------------------------------
export function hello(app) {
  const { ship, cards } = app, S = ship.S;
  return cards.show('hello', `Welcome aboard`, () => {
    const name = h('input', { type: 'text', maxlength: 40, value: S.captain.name === 'Captain' ? '' : S.captain.name, placeholder: 'Captain', 'aria-label': 'Your name' }), who = h('div', null, h('p.quiet', null, 'Knocking on every pod…')), suits = h('div.acts'), look = () => minds(app, look).then(k => who.replaceChildren(...k.filter(Boolean)), e => who.replaceChildren(h('p.sorry', null, e.message)));
    const suit = () => suits.replaceChildren(...Object.keys(CAPTAINS).map(k => h('button.act', { type: 'button', 'aria-pressed': String(S.captain.look === k), onclick: () => call('look', { look: k }).then(() => { S.captain.look = k; suit(); }, () => {}) }, portrait({ id: 'captain', look: k, made: {}, mood: 'bright' }, 54)))); suit(); look();
    const born = dayField('Your birthday', S.feasts.own.find(r => r.whom === 'captain'), false), go = h('button.big.go', { type: 'button', onclick: async () => { go.disabled = true; try { const key = who.querySelector('input[type=password]')?.value.trim(); if (key) await tell(app, call('key', { key })); if (name.value.trim()) await call('settings', { captain: name.value.trim() }); if (born.date) await call('calendar', { whom: 'captain', date: born.date }); await tell(app, call('sail')); S.sailed = true; cards.close(); app.toast('Pods are warming up. Give them a minute.'); app.go('lounge'); app.changed('sail'); setTimeout(() => { if (S.seats.every(s => s.state === 'stasis' && s.why)) app.toast('Nobody can wake up yet. The bridge says what each of them needs.', 'info', 'The bridge', () => bridge(app), 120000); }, 9000); } catch { go.disabled = false; } } }, icon('bell', 34), 'Wake everybody');
    return [h('p', null, `This is ${S.ship}. ${S.seats.length} girls are asleep in their pods, and each has a cabin and a computer of her own. They do as they please: build things, look around, talk with each other and with you. What is on their screens is theirs: ask, and they may show you; if a door is shut, knock. You can come and go whenever you like.`), h('label.name', null, 'What should they call you?', name), h('div.name2', null, 'And when is your birthday? Only if you like.', born), h('div.name2', null, 'Which of these is you?', suits), h('section', null, h('h3', null, 'Who can wake up today'), who), h('section.form', null, h('label', null, 'When I close this window', pick(app, 'when_window_closes', LEAVING))), h('p.quiet', null, 'Whoever thinks at a company does so on your plan or your key there. On their computers, which see nothing of yours, they run programs and read the web over your line. What they make goes out into the world with the Life Boat, down in the gallery, once you have given it an address: from then on the senior crew send it without asking you each time. Or it goes in a project of your own that you open to them, when you push it. The ship puts no mind on your graphics card until you start the reactor, and one that you have loaded yourself it uses as it is. What you choose here can be changed later, on the bridge.'), go];
  }, { wide: true });
}

// ---- coming back ----------------------------------------------------------------------------------
async function plays(app, tune) {
  try { app.ship.S.radio = await call('tune', { station: 'musicbox', style: tune }); app.changed('radio'); } catch (e) { app.toast(e.message, 'warn'); }
  app.open('radio', null, { back: true });
}
export function away(app) {
  const { ship, cards } = app, a = ship.S.away; if (!a || Date.now() / 1000 - a.since < 1200) { call('told').catch(() => {}); return; }
  call('told').catch(() => {}); const some = a.days.some(d => d.line), gone = Date.now() / 1000 - a.since;
  return cards.show('away', 'While you were away', () => [h('p.quiet', null, `You left ${when(a.since)}.${a.off > 600 ? a.off > gone * .9 ? ' The ship slept the whole time.' : ` The ship slept for ${hours(a.off)} of that.` : ''}`), some ? h('dl.days', null, a.days.flatMap(d => [h('dt', null, h('button.plain2', { type: 'button', title: 'Read the whole day in the logbook', onclick: () => app.open('logbook', d.date, { back: true }) }, d.day)), h('dd', null, d.line)])) : h('p', null, 'Nothing happened, and nobody minded.'),
    a.cards.length ? h('ul.plain', null, a.cards.map(c => h('li', null, h('button.found', { type: 'button', onclick: () => (c.kind === 'letter' ? app.open('letter', c.id, { back: true }) : c.kind === 'work' ? app.open('work', c.id, { back: true }) : c.kind === 'tune' ? plays(app, c.id) : c.kind === 'pull' ? app.open('pull', c.id, { back: true }) : app.open(c.kind === 'album' ? 'photobook' : 'photo', c.id, { back: true })) }, icon({ letter: 'letter', work: 'frame', photo: 'photo', album: 'photo', tune: 'radio' }[c.kind] || (c.flagged ? 'boat' : 'board'), 44), h('span', null, h('b', null, c.title || 'A photograph'), h('small', null, `${{ letter: 'a letter from', work: 'made by', photo: 'taken by', album: 'an album by', pull: c.flagged ? 'for the Life Boat, and it needs your eye, from' : 'a pull request from', tune: 'a tune by' }[c.kind]} ${c.who ? ship.name(c.who) : 'somebody who did not sign'}`)))))) : null]);
}
