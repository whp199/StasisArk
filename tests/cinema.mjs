// The captain's page in the cinema, without a browser: which links belong on the screen, what becomes of one that is pasted, and whose clock the ship hears.
// test_cinema_page.py runs this. usage: node cinema.mjs NAME
import assert from 'node:assert/strict';
import { El, answers, posts } from './window.mjs';

const beats = []; Object.assign(globalThis, { ResizeObserver: class { observe() {} }, setInterval: fn => beats.push(fn), location: { port: '8167' } });
const later = setTimeout; globalThis.setTimeout = (fn, ms, ...a) => later(fn, ms > 100 ? ms / 100 : ms, ...a);          // what waits for seconds waits a hundredth of it here
const { FILM, Film } = await import('../web/ui/film.js'), { Talk } = await import('../web/ui/talk.js'), { bill, cinema, projector } = await import('../web/ui/shows.js'), { feeds, item } = await import('../web/ui/post.js'), { Cards } = await import('../web/ui/cards.js');

const YT = 'https://www.youtube.com/watch?v=', LINK = `${YT}aaaCAPTAIN1`, soon = (ms = 3) => new Promise(r => later(r, ms)), reel = (name, more = {}) => ({ id: `youtube:${name}`, youtube: name, title: `Film ${name}`, url: YT + name, by: 'captain', t: 0, at: 0, playing: false, embed: true, reel: 7, later: [], perceived: '', ...more });
const hers = more => reel('aaaaaQWEN1a', { by: 'qwen', t: 8, reel: 3, ...more });
// The page's own cards, film and talk, in a ship that only answers what `reply` says. `did`: what was asked of the ship. `signs`: what the captain was told.
function aboard({ on = null, room = 'cinema', reply = () => ({}) } = {}) {
  const did = [], signs = [], ears = new Set(), S = { captain: { name: 'Captain', look: {}, room }, seats: [{ id: 'qwen', name: 'Qwen', look: {} }], table: [], cinema: on }; answers(async (verb, a) => { if (verb !== 'typing') did.push([verb, a]); return reply(verb, a); });
  const ship = { S, seat: id => S.seats.find(s => s.id === id), name: id => ship.seat(id)?.name || 'Captain', place: r => r, hear: f => { ears.add(f); return () => ears.delete(f); }, fresh: () => did.push(['fresh']) };
  const app = { ship, did, signs, toast: (text, level, label, fn) => signs.push({ text, label, fn }), changed() {}, hear: ev => [...ears].forEach(f => f(ev)), said: () => signs.map(s => s.text).filter(t => !/warming up/.test(t)) };
  app.cards = new Cards(new El('div'), ship, () => {}); app.film = new Film(app, new El('div')); app.projector = (url, words) => projector(app, url, words); app.talk = new Talk(ship, app); app.film.sync();
  app.paste = async text => { app.talk.text.value = text; await app.talk.send(); await soon(); }; app.field = () => app.talk.text.value; app.sent = []; app.wire = () => { app.film.frame.contentWindow = { postMessage: m => app.sent.push(m.cmd) }; return app.film.frame.contentWindow; }; return app;
}
const press = (card, words) => card.body.querySelectorAll('button').find(b => b.textContent === words).fire('click'), entry = (name, by = 'qwen') => ({ title: `Film ${name}`, url: YT + name, by }), clock = (source, t, playing) => posts.forEach(f => f({ origin: 'http://localhost:8167', source, data: { projector: true, ev: 'clock', t, playing, over: false } }));
// The page in the frame, with a pretend YouTube. `come`: its player is there.
const HERS = { cmd: 'open', id: 'aaaaaQWEN1a', t: 8, wait: true };
async function frame() {
  const did = [], told = [], parent = { postMessage: (m, to) => told.push(to) }; let on; class Player { constructor(_, o) { on = o.events; } getCurrentTime() { return 5; } getDuration() { return 60; } getPlayerState() { return 1; } }
  for (const [name, short] of [['cueVideoById', 'cue'], ['loadVideoById', 'load'], ['playVideo', 'play'], ['pauseVideo', 'pause']]) Player.prototype[name] = v => did.push(v ? [short, v.videoId, v.startSeconds] : [short]);
  Object.assign(globalThis, { window: globalThis, parent, YT: { Player } }); document.head = new El('head'); await import('../web/ui/projector.js'); globalThis.onYouTubeIframeAPIReady(); return { did, told, say: (m, from) => posts.forEach(f => f({ origin: 'http://127.0.0.1:8167', source: parent, data: m, ...from })), come: () => on.onReady() };
}
const refuses = why => { globalThis.fetch = async () => ({ ok: false, status: 409, json: async () => ({ error: why }) }); }, real = globalThis.fetch;

const tests = {
  'which links belong on the screen'() {
    const id = 'blvm-NcYuoA';
    for (const l of ['https://example.org/film.mp4,', 'https://example.org/film.mp4).', `https://youtu.be/${id},`, `${YT}${id}`, `https://youtu.be/${id}?si=x_y&t=30`, `http://m.youtube.com/watch?app=desktop&v=${id}`, `https://music.youtube.com/watch?v=${id}`, `https://youtube.com/shorts/${id}`, `https://www.youtube.com/live/${id}?feature=share`, `https://www.youtube-nocookie.com/embed/${id}`, 'https://archive.org/details/a_trip_to_the_moon', 'https://example.org/a/Film.MP4', 'https://example.org/f.webm?x=1#t=3', 'https://example.org/f.mov']) assert.ok(FILM.test(l), l);
    for (const l of ['https://www.youtube.com/@NASA', 'https://www.youtube.com/playlist?list=PL1', 'https://www.youtube.com/results?search_query=moon', 'https://youtu.be/', `https://example.org/watch?v=${id}`, `https://notyoutube.com/watch?v=${id}`, `https://example.org/?u=https://youtu.be/${id}`, 'https://example.org/?f=a.mp4', 'https://example.org/film.mp4.torrent', 'https://example.org/clips.mov/list', 'https://archive.org/about', 'https://web.archive.org/web/2020/https://example.org/', 'https://example.org/mp4']) assert.ok(!FILM.test(l), l);
  },
  // 25 December 2026: Qwen's film stood paused at eight seconds. The captain's link became a card in the talk, twice, and nobody said why.
  async 'a film that is pasted in the cinema goes on the screen, whatever is on'() {
    for (const on of [null, hers(), hers({ playing: true })]) { const app = aboard({ on, reply: () => reel('aaaCAPTAIN1') }); await app.paste(LINK); assert.deepEqual(app.did, [['watch', { action: 'invite', url: LINK }]]); assert.equal(app.film.id, 'youtube:aaaCAPTAIN1'); assert.equal(app.field(), ''); assert.deepEqual(app.said(), []); }
    const app = aboard({ on: hers(), reply: () => reel('aaaCAPTAIN1') }); await app.paste(`look at this ${LINK} isn't it nice`); assert.deepEqual(app.did.map(d => d[0]), ['watch', 'say']); assert.equal(app.did[1][1].text, "look at this isn't it nice");
    const two = aboard({ on: hers(), reply: () => reel('aaaCAPTAIN1') }); await two.paste(`${LINK} ${YT}aaaCAPTAIN2`); assert.deepEqual(two.did, [['watch', { action: 'invite', url: LINK }], ['say', { text: `${YT}aaaCAPTAIN2` }]], 'the first of two');
  },
  async 'anything else is shown to everybody, and so is a film in another room'() {
    let app = aboard({ on: hers() }); await app.paste('https://www.reddit.com/r/space/ hm'); assert.deepEqual(app.did, [['share', { url: 'https://www.reddit.com/r/space/', comment: 'hm' }]]);
    assert.match(app.said().join(), /The screen shows YouTube, the Internet Archive and video files/); await app.paste('https://vimeo.com/1'); assert.equal(app.signs.length, 1, 'once is enough');
    app = aboard({ on: hers() }); refuses('No.'); await app.paste('https://vimeo.com/1'); globalThis.fetch = real; assert.deepEqual(app.said(), ['No.']); assert.equal(app.field(), 'https://vimeo.com/1');
    app = aboard({ room: 'lounge' }); await app.paste(LINK); assert.deepEqual(app.did, [['share', { url: LINK, comment: '' }]]); await app.talk.link(LINK); assert.equal(app.did.length, 2, 'and one that is dropped there'); assert.deepEqual(app.said(), []);
    app = aboard({ on: hers(), reply: () => reel('aaaCAPTAIN1') }); await app.talk.link(LINK); assert.deepEqual(app.did.map(d => d[0]), ['watch'], 'dropped in the cinema');
  },
  async 'a link that cannot go on the screen is not lost'() {
    const app = aboard({ on: hers() }); refuses('That film cannot be shown: it is gone.'); await app.paste(`hm ${LINK}`); assert.equal(app.field(), `hm ${LINK}`); assert.deepEqual(app.said(), ['That film cannot be shown: it is gone.']); const sign = app.signs.at(-1); assert.equal(sign.label, 'Show it as a link');
    globalThis.fetch = real; await sign.fn(); await soon(); assert.deepEqual(app.did, [['share', { url: LINK, comment: 'hm' }]]); assert.equal(app.field(), '');
    refuses('No.'); app.talk.text.value = LINK; const going = app.talk.send(); app.talk.text.value = 'And I wrote on'; await going; assert.equal(app.field(), `${LINK}\nAnd I wrote on`); globalThis.fetch = real; await app.signs.at(-1).fn(); assert.equal(app.field(), `${LINK}\nAnd I wrote on`, 'what was written since is not swept away');
    refuses('No.'); await app.paste('Good evening'); assert.equal(app.field(), 'Good evening'); assert.equal(app.signs.at(-1).label, undefined); await app.talk.link(LINK); assert.equal(app.signs.at(-1).label, 'Show it as a link'); globalThis.fetch = real;
  },
  async 'one that has to wait can still go on now'() {
    const on = hers({ playing: true }), app = aboard({ on, reply: (verb, a) => (a.action === 'invite' ? { ...on, later: [{ title: 'Film aaaCAPTAIN1', url: 'twin' }, entry('aaaCAPTAIN1')], planned: 'Film aaaCAPTAIN1' } : {}) }); await app.paste(LINK); assert.equal(app.film.id, on.id, 'hers runs on'); const [sign] = app.signs.slice(-1); assert.equal(sign.text, '“Film aaaCAPTAIN1” is on the programme. One film comes before it.'); assert.equal(sign.label, 'Put it on now');
    await sign.fn(); await soon(); assert.deepEqual(app.did.at(-1), ['watch', { action: 'next', n: 1, url: LINK }], 'and not another one with that title');
    app.ship.S.cinema.later = [entry('aaaCAPTAIN1')]; await sign.fn(); await soon(); assert.deepEqual(app.did.at(-1), ['watch', { action: 'next', n: 0, url: LINK }], 'where it stands by then');
    app.ship.S.cinema = null; const n = app.did.length; await sign.fn(); assert.equal(app.did.length, n); assert.equal(app.said().at(-1), 'It is not on the programme any more.');
    const says = async later => { const app = aboard({ on, reply: () => ({ ...on, later: later.map(title => ({ title, url: title })), planned: 'Mine' }) }); await app.paste(LINK); return app.said().at(-1); }; assert.equal(await says(['Mine', 'Two']), '“Mine” comes after this one.'); assert.equal(await says(['One', 'Two', 'Mine']), '“Mine” is on the programme. 2 films come before it.');
  },
  // Hers waits for the captain, but whoever says "now" has said so. The news of it may be here before the answer or after it.
  async 'and it runs, even if one of the girls had put it there'() {
    const B = entry('bbbbbbbbbTWO'), next = () => reel('bbbbbbbbbTWO', { by: 'qwen', reel: 8 });
    for (const news of ['before', 'after']) for (const how of ['sign', 'card']) {
      const on = reel('aaaCAPTAIN1', { later: [B] }), comes = () => { app.ship.S.cinema = next(); app.film.sync(); }, app = aboard({ on, reply: (_, a) => { if (a.action === 'invite') return { ...on, planned: B.title }; if (news === 'before') comes(); return next(); } });
      if (how === 'sign') { await app.paste(B.url); app.signs.at(-1).fn(); } else press(await cinema(app), 'Now'); await soon(); if (news === 'after') comes(); assert.deepEqual([app.film.cue.id, app.film.cue.wait, app.film.wished], ['bbbbbbbbbTWO', false, null], `${how}, news ${news} the answer`);
    }
    const app = aboard({ on: reel('aaaCAPTAIN1', { later: [B] }), reply: () => reel('aaaCAPTAIN1') }); await press(await cinema(app), 'Now'); await soon(); assert.equal(app.film.wished, null, 'taken off in that very moment: if it comes another time, it waits');
    const gone = aboard({ on: reel('aaaCAPTAIN1', { later: [B] }) }); const card = await cinema(gone); refuses('It is gone.'); await press(card, 'Now'); await soon(); globalThis.fetch = real; assert.deepEqual([gone.film.wished, gone.said()], [null, ['It is gone.']]);
  },
  async 'the film that is on already just runs'() {
    const app = aboard({ on: hers(), reply: () => hers() }); app.wire(); assert.ok(app.film.cue.wait, 'hers waits for the captain'); await app.paste(`${YT}aaaaaQWEN1a`); assert.deepEqual(app.sent, ['play']); assert.ok(!app.film.cue.wait, 'even if its player is not there yet');
    const other = aboard({ on: hers(), reply: () => reel('aaaCAPTAIN1') }); other.wire(); await other.paste(LINK); assert.deepEqual(other.sent, []); assert.ok(!other.film.cue.wait);
  },
  // From another room the captain is taken to the cinema. Whether that is heard before the answer or after it, the film runs.
  async 'and so it does when the captain comes from another room for it'() {
    const from = seen => { const app = aboard({ on: hers(), room: 'lounge', reply: () => { app.ship.S.captain.room = seen; return hers(); } }); return app; };
    let app = from('lounge'); await app.projector(`${YT}aaaaaQWEN1a`); assert.equal(app.film.frame, undefined); app.ship.S.captain.room = 'cinema'; app.film.sync(); assert.ok(app.film.frame && !app.film.cue.wait);
    app = from('cinema'); const going = app.projector(`${YT}aaaaaQWEN1a`); await soon(0); app.film.sync(); await going; assert.ok(app.film.frame && !app.film.cue.wait);
    app.ship.S.cinema = reel('aaaaaQWEN2a', { by: 'qwen' }); app.film.sync(); assert.ok(app.film.cue.wait, 'the next one of hers waits again');
  },
  // The clock of the film before was still on its way when the next one was put on, and that one began at two seconds, for the girls too, though nobody had pressed play.
  async 'every showing has its own clock'() {
    const app = aboard({ on: hers() }), old = app.wire(); clock(old, 9, true); await soon(); assert.deepEqual(app.did, [['tick', { t: 9, playing: true, over: false, reel: 3 }]]);
    app.ship.S.cinema = reel('aaaCAPTAIN1'); app.film.sync(); const now = app.wire(); clock(old, 10, false); await soon(); assert.equal(app.did.length, 1, 'that player is put away'); clock(now, 1, true); await soon(); assert.equal(app.did.at(-1)[1].reel, 7);
    const box = app.film.frame; app.film.sync(); assert.equal(app.film.frame, box); app.ship.S.cinema = reel('aaaCAPTAIN1', { reel: 8, at: 40 }); app.film.sync(); assert.notEqual(app.film.frame, box, 'the same film once more is another showing'); assert.equal(app.film.t, 40);
  },
  async 'a ship that was started before this page came is not told more than it understands'() { const { reel: _, ...on } = hers(), app = aboard({ on }); clock(app.wire(), 9, true); await soon(); assert.deepEqual(app.did, [['tick', { t: 9, playing: true, over: false }]]); },
  async 'the card stays when the next film goes on, and goes when the screen is dark'() {
    const app = aboard({ on: hers({ later: [{ title: 'Two', by: 'qwen' }] }) }), card = await cinema(app); assert.equal(card.h.textContent, 'Film aaaaaQWEN1a');
    app.ship.S.cinema = null; app.hear({ type: 'watch', data: { action: 'end' } }); app.hear({ type: 'lists' }); await soon(); assert.equal(app.cards.open, card, 'the next one is still being looked for'); app.ship.S.cinema = reel('bbbbbbbbbTWO'); app.hear({ type: 'lists' }); await soon(); assert.equal(app.cards.open, card); assert.equal(card.h.textContent, 'Film bbbbbbbbbTWO'); assert.ok(card.body.textContent.includes('Lights on')); await soon(50); assert.equal(app.cards.open, card);
    app.ship.S.cinema = null; app.hear({ type: 'lists' }); await soon(50); assert.equal(app.cards.open, null);
  },
  // The list moves up under the mouse: the second half of a double click put the film back on that had just been laid aside, or ended one that nobody had seen.
  async 'one press on the card is one film'() {
    const B = entry('bbbbbbbbbTWO'), C = entry('cccccccTHREE'), app = aboard({ on: hers({ later: [B, C] }), reply: (_, a) => (a.action === 'end' ? null : reel('bbbbbbbbbTWO', { later: [entry('aaaaaQWEN1a'), C] })) }), card = await cinema(app), asked = () => app.did.map(d => [d[1].action, d[1].n, d[1].url]);
    await Promise.all([press(card, 'Now'), press(card, 'Now')]); await soon(); await press(card, 'Now'); assert.deepEqual(asked(), [['next', 0, B.url]]); await soon(20); await press(card, 'Now'); await soon(20); assert.deepEqual(asked()[1], ['next', 0, `${YT}aaaaaQWEN1a`], 'half a second later it is meant');
    const again = words => card.body.querySelectorAll('button').find(b => b.textContent === words).fire('click', { detail: 2 }), n = app.did.length;
    for (const b of ['Now', 'The next one', 'Choose another film']) await again(b); await soon(); assert.equal(app.did.length, n, 'the second half of a double click'); assert.equal(app.cards.open, card);
    await card.body.querySelectorAll('button').find(b => /off the programme/.test(b.attrs['aria-label'])).fire('click'); await soon(20); assert.deepEqual(asked()[2], ['drop', 0, `${YT}aaaaaQWEN1a`]); await press(card, 'The next one'); await soon(); assert.equal(asked()[3][0], 'end'); assert.equal(app.cards.open, null, 'the screen is dark, and that is known at once');
    const slow = aboard({ on: hers({ later: [B] }), reply: async verb => (verb === 'feed' ? [] : (await soon(20), null)) }), ended = press(await cinema(slow), 'The next one'), other = await feeds(slow, { films: true }); await ended; await soon(40); assert.equal(slow.cards.open, other, 'a late answer is not for the card that lies here by then');
  },
  async 'the card speaks to the captain, and not to the girls'() { const app = aboard({ on: hers({ perceived: 'You get only its title. You get it late.' }) }); assert.ok((await cinema(app)).body.textContent.includes('The girls get only its title. You get it late.')); },
  'the talk says what became of a film'() {
    const says = (action, who, more) => bill({ who, data: { action, title: '$& <b>', ...more } }); assert.equal(says('invite', 'qwen'), 'puts “$& <b>” on the projector.'); assert.equal(says('end', 'captain', { later: true }), 'lays “$& <b>” aside. It goes on after the next one.'); assert.equal(says('end', 'captain'), 'puts “$& <b>” away.');
    for (const [a, who] of [['end', null], ['end', 'qwen'], ['start', 'captain'], ['over', null]]) assert.equal(says(a, who), '');
  },
  // The frame has a page of its own, and YouTube's player needs a moment to get there. What it is asked meanwhile, it does then.
  async 'hers lies ready in its frame until the captain says so'() {
    const { did, told, say, come } = await frame(); say(HERS); say({ cmd: 'pause' }); come(); assert.deepEqual(did, [['cue', 'aaaaaQWEN1a', 8]]);
    say({ cmd: 'play' }, { origin: 'https://example.org' }); say({ cmd: 'play' }, { source: {} }); assert.equal(did.length, 1, 'and nobody else does');
    say({ cmd: 'play' }); say({ cmd: 'pause' }); say({ cmd: 'open', id: 'aaaCAPTAIN1' }); assert.deepEqual(did.slice(1), [['play'], ['pause'], ['load', 'aaaCAPTAIN1', 0]]); assert.ok(told.length && told.every(to => to === 'http://127.0.0.1:8167'));
  },
  async 'even if that was before its player was there'() { const { did, say, come } = await frame(); say({ cmd: 'play' }); say(HERS); say({ cmd: 'play' }); come(); assert.deepEqual(did, [['load', 'aaaaaQWEN1a', 8]]); },
  // The player gave up in the middle of a film, and the clock beside "It has begun" said NaN:NaN.
  async 'a film that gets stuck in the middle can go on in another window'() {
    const app = aboard({ on: hers() }); clock(app.wire(), 9, true); Object.assign(app.ship.S.cinema, { embed: false, why: 'The player could not show it here.' }); app.film.sync(); await soon(); assert.deepEqual(app.did.at(-1), ['tick', { t: 9, playing: false, over: false, reel: 3 }]); assert.equal(app.film.playing, false);
    beats.forEach(f => f()); assert.equal(app.film.clockface.textContent, '0:09'); await app.film.box.querySelector('button').fire('click'); beats.forEach(f => f()); assert.equal(app.film.clockface.textContent, '0:09'); assert.ok(app.film.playing);
  },
  async 'a film that somebody has found can be watched from its card'() {
    const thing = more => ({ id: 1, less: '', source: 'youtube', title: 'Launch', url: LINK, by: '', text: '', image: false, veiled: false, video: '', score: '', when: 0, replies: [], ...more }), opens = async more => { const app = aboard({ room: 'lounge', reply: verb => (verb === 'item' ? thing(more) : reel('aaaCAPTAIN1')) }); return [app, await item(app, 1)]; };
    const [app, card] = await opens({ less: 'YouTube wants to see a person.' }); assert.ok(card.body.textContent.includes('YouTube wants to see a person.')); await press(card, 'Watch it in the cinema'); await soon(); assert.deepEqual(app.did.at(-1), ['watch', { action: 'invite', url: LINK }]); assert.equal(app.cards.open, null);
    for (const [more, has] of [[{ source: 'archive', video: 'https://archive.org/x.mp4' }, true], [{ source: 'reddit' }, false]]) assert.equal((await opens(more))[1].body.textContent.includes('Watch it in the cinema'), has);
    const [bad, its] = await opens({}); refuses('That film cannot be shown.'); await press(its, 'Watch it in the cinema'); await soon(); globalThis.fetch = real; assert.deepEqual(bad.said(), ['That film cannot be shown.']); assert.equal(bad.cards.open, its, 'and it can still be shared from there');
  },
  async 'and a link in the field "What shall we watch?" goes straight on the screen'() {
    const app = aboard({ on: hers(), reply: (verb, a) => (verb === 'feed' ? (a.source ? [{ id: 5, title: 'Night train', by: 'Somebody', text: '', image: false, url: `${YT}aaaaaTRAIN1` }] : [{ id: 'youtube', name: 'YouTube', ok: true, query: 'words' }]) : reel('aaaCAPTAIN1')) }), card = await feeds(app, { films: true }), q = card.body.querySelector('input'), form = card.body.querySelector('form');
    q.value = 'trains'; await form.fire('submit'); await soon(); assert.deepEqual(app.did.at(-1), ['feed', { source: 'youtube', query: 'trains' }]); q.value = ` ${LINK} `;
    refuses('It is gone.'); await form.fire('submit'); await soon(); globalThis.fetch = real; assert.equal(app.cards.open, card); assert.equal(q.value, ` ${LINK} `); assert.equal(app.said().at(-1), 'It is gone.'); const n = app.did.length; await Promise.all([form.fire('submit'), form.fire('submit')]); await soon(); assert.equal(app.did.length, n + 1, 'once'); assert.deepEqual(app.did.at(-1), ['watch', { action: 'invite', url: LINK }]); assert.equal(app.cards.open, null);
    const again = await feeds(app, { films: true }); again.body.querySelector('input').value = 'trains'; await again.body.querySelector('form').fire('submit'); await soon(); await press(again, 'Watch'); await soon(); assert.deepEqual(app.did.at(-1), ['watch', { action: 'invite', url: `${YT}aaaaaTRAIN1` }], 'and so does one that was found there'); assert.equal(app.cards.open, null);
    const out = await feeds(app); out.body.querySelector('input').value = 'trains'; await out.body.querySelector('form').fire('submit'); await soon(); assert.ok(out.body.textContent.includes('Night train') && !out.body.textContent.includes('Watch'), 'out there it is a thing like any other');
  },
};
const one = process.argv[2]; if (one === '--list') console.log(Object.keys(tests).join('\n')); else await tests[one]();
