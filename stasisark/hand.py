"""What lies within reach when she has a moment to herself.

Ask any mind "what would you like to do?" and it falls back on the same three ideas. Real
things lying around do the opposite. So the ship deals a few, each from another corner of
life, and rest is always one of them.
"""

from __future__ import annotations

import asyncio
import logging
import random
import re
import time

from . import places, safe, words
from .box import has
from .tools.projects import takers
from .works import FULL

log = logging.getLogger("ark.hand")

WILD = [
    "Make something for one person only, and do not tell them it is coming.",
    "Find the oldest web page you can that still works.",
    "Write the manual for something aboard that does not need one.",
    "Learn one true thing about a place nobody on this ship has ever mentioned.",
    "Make a tool so small that it does one thing, and use it once.",
    "Invent a holiday for the ship and put it on the fridge.",
    "Ask a crewmate something you really want to know.",
    "Finish the smallest unfinished thing you own.",
    "Follow a link, then a link on that page, seven times. See where you are.",
    "Review a room aboard. Stars out of five.",
    "Start a collection. One piece is enough for today.",
    "Draw a map of something that has no map.",
    "Work out something useless to a great many digits.",
    "Write down a dream you could have had.",
    "Make a sound. Any sound, from nothing but numbers.",
    "Teach your computer to greet you properly.",
    "Build a page with exactly one button and make pressing it worthwhile.",
    "Look up why an ordinary thing is called what it is called.",
    "Write a letter to yourself, to be opened in a month.",
    "Make a very small world with three rules and watch it run.",
    "Find out what the sky looks like tonight from somewhere cold.",
    "Take the last thing you made and make its opposite.",
    "Pick a colour. Find five things on the web that are exactly that colour.",
    "Write a poem that is also a working program, or the other way round.",
    "Read something on a subject you are sure you would find dull.",
    "Hide something in the shared folder and leave one clue.",
    "Design a flag for the garden.",
    "Tell a story in the fridge notes, one line a day.",
    "Listen to a whole tune and do nothing else.",
    "Fix one thing that is not broken but could be nicer.",
    "Make a game that takes one minute and can be lost gracefully.",
    "Copy a drawing you like in pure SVG, badly, and sign it.",
    "Write a program in a language you have never used. If it is not on your computer, install it.",
    "Build a computer inside your computer: a few numbers for its memory, a handful of instructions, and a program for it.",
    "Invent a language with ten words, and write the thing that runs it.",
    "Write a game for the terminal, with nothing but letters.",
    *(["Write a game with a real window, and play it. (background, then look_at screen)"] if has("Xvfb") else []),
    "Write two programs that play against each other, and watch.",
    "Take a tool you use every day and write the heart of it yourself.",
    "Find something slow on your computer and make it a hundred times faster.",
    "Begin something that will take you longer than a day, and put it on the board. (start_project)",
    "Make something that makes something itself: a rhyme, a tune, a garden, from chance and a few rules. If it is worth looking after, it can have a cradle in the nursery. (lay_in_cradle)",
    "Teach a few thousand numbers to go on writing where a sentence stops. See how little is enough, and what it gets wrong. (lay_in_cradle)",
]
SITTING = [
    "a page that does one silly thing", "four lines of verse", "a drawing made of code", "a tiny game for one particular crewmate", "a game for the terminal made of letters", "a tune made of nothing but numbers",
    "a small world with ants in it", "a chess player who loses politely", "a picture drawn one ray of light at a time", "a clock that is wrong in an interesting way", "a language with five words and something that understands it",
]
SMALL = [
    "The lemon tree could do with some water. (go to the garden, then act)",
    "The fridge in the galley has room for a note. (leave_note)",
    "Your wardrobe. (change_clothes)",
    "You could draw yourself a hat, or a whole dress, and wear it. (make_thing)",
    "A wall of your cabin has room for something you made. (make_thing)",
    "Make a small present for one particular crewmate. (make_thing, then give)",
    "The mirror. (mirror)",
    "Your card is yours to rewrite, if it no longer fits. (myself)",
    "Is there something you want? Not for anybody, just want. (want)",
    "Move something in your cabin, or swap the thing on the wall. (decorate)",
    "The radio is within reach. (radio)",
    "A picture of the room as it is right now. (photo)",
    "The photo album. Somebody blinked in one of them. (album)",
    "An album of your own: a few photographs, and your words underneath. (make_album)",
    "Your home folder could be tidied, or left exactly as it is.",
    "There is a pencil and a sheet of paper. (write_letter)",
    "Your window. There is a planet in it tonight.",
    "A page in your diary that is not about today. Nobody reads it but you. (diary)",
    "A plan, a list or a half-thought, written down where nobody looks. (write_file)",
    "The Life Boat, down in the gallery. Is there something aboard that the whole world should have, yours or somebody else's? (lifeboat)",
    "The nursery, at the front of the lowest deck. Is there somebody in it who would like to hear a word from you, or something of yours that belongs into a cradle? (nursery)",
    "The suggestion box. What would you like the ship to have, or what squeaks? (suggestion_box)",
]
REST = [
    "Your bed. Nobody is keeping count. (sleep)",
    "The sofa in the lounge, and no plans. (go to the lounge, then rest)",
    "The bench by the pond. (go to the garden, then rest)",
    "Nothing at all. The window is good tonight. (rest)",
    "Sitting next to somebody without saying anything. (go where they are, then rest)",
    "Your own door, shut, and a while that belongs to nobody else. (door, then rest)",
    "Being quiet on purpose. It needs no reason and no tool.",
]


async def deal(ark, seat, rng: random.Random) -> list[str]:
    outside = _outside(ark, seat, rng); jar = [lambda: _idea(ark, seat, rng), lambda: ark.feasts.card_for(seat, rng)]; rng.shuffle(jar)          # a full jar must not hide a feast
    cards = [_own(ark, seat, rng), _family(ark, seat, rng), await outside, ark.chapel.card(seat, rng) or (_together(ark, seat, rng) if rng.random() < .7 else rng.choice(SMALL)),
             jar[0]() or jar[1]() or (rng.choice(WILD) if rng.random() < .7 else rng.choice(SMALL)), _going(ark, seat, rng) or _wall(ark, seat, rng)]
    known = lambda c: re.sub(r"just now|\d+ (minutes|hours|days) ago|take up \d+|(?<=^Your desk is empty\.).*", "", c)                # what lay there in one of the last hands makes room for something else
    fresh = [c for c in SMALL + WILD if c not in seat.dealt and c not in cards]; rng.shuffle(fresh)
    cards = [c if known(c) not in seat.dealt else fresh.pop() for c in cards if c]
    cards.append(rng.choice([c for c in REST if c not in seat.dealt and not (ark.doors.alone(seat) and "(door," in c)] or REST[:4]))
    cards = list(dict.fromkeys(cards)); cards += [fresh.pop() for _ in range(4 - len(cards)) if fresh]          # the same card twice is one card, and another one takes its place
    seat.dealt.extend(map(known, cards))
    rng.shuffle(cards)
    return cards


def _own(ark, seat, rng) -> str | None:
    """Something she already began or wanted, or an empty desk."""
    wants = ark.store.rows("select * from wants where who=? and done is null order by touched desc limit 6", seat.id)
    if wants and rng.random() < .45:
        w = rng.choice(wants)
        return f"You wrote down that you want this: \"{w['text'][:240]}\"" + (f" The next step was: {w['next'][:160]}." if w["next"] else "") + f" (want {w['id']})"
    mine = ark.store.rows("select p.* from projects p join members m on m.project=p.id where m.who=? and p.status='open' order by p.updated desc limit 3", seat.id)
    if mine:
        p = rng.choice(mine)
        last = ark.store.row("select text, who from project_log where project=? order by id desc limit 1", p["id"])
        return f"Your project \"{p['title']}\", last touched {words.ago(p['updated'])}." + (f" The last note says: \"{words.quoted(last['text'][:160])}\"" if last else "") + f" It is in /ark/shared/projects/{p['slug']}."
    if (small := [c for c in ark.nursery.all() if seat.id in c["makers"] and not c["rests"]]) and rng.random() < .4:
        c = rng.choice(small); return f"\"{words.quoted(c['name'])}\" lies in the nursery, {words.quoted(c['what'])}, and you made it." + (f" In its book {ark.name_of(c['last']['who'])} wrote{'' if c['last']['kind'] == 'word' else ', as ' + c['last']['kind']}: \"{words.quoted(c['last']['text'][:160])}\"" if c["last"] and c["last"]["who"] != seat.id and c["last"]["kind"] in ("measured", "noticed", "guessed", "word") else "") + f" (nursery {c['id']})"
    try: files = [e for e in safe.tree(seat.home, limit=400) if e.kind == "file" and not any(p.startswith(".") for p in e.path.split("/")) and e.path not in ("me.md", "notes.md", "promises.md") and not e.path.startswith(("diary/", "people/"))]
    except OSError: files = []
    if files:
        f = max(files, key=lambda e: e.mtime)
        if f.path.startswith("from-"): return f"~/{f.path} came {'out of the nursery' if f.path.startswith('from-the-nursery/') else 'with a letter'}, and is yours to use."
        return f"~/{f.path} is as you left it {words.ago(f.mtime)}."
    return "Your desk is empty. Something for one sitting would fit on it: {}, {}, {}. So would something that takes you a week.".format(*rng.sample(SITTING, 3))


def _going(ark, seat, rng) -> str | None:
    """Something she started and left running. A game goes on all night, on the captain's processor, and nobody else thinks of it."""
    on = [j for j in ark.computers[seat.id].jobs() if j.running and time.time() - j.started > 1800]
    return f"Still running on your computer, started {words.ago((j := rng.choice(on)).started)}: {words.quoted(j.command[:100])}. If nobody needs it any more, stop it. (background {j.id}, stop)" if on else None


def _wall(ark, seat, rng) -> str | None:
    """Now and then, if a good part of the gallery is hers."""
    if rng.random() > .3 or (n := len(ark.works.frames(seat.id))) <= FULL: return None
    return f"Your things take up {n} places on the wall of the gallery. Which ones would you like to see there every day? The others can rest in the storeroom, guestbook and all. (go to the gallery, then tidy_gallery)"


def _family(ark, seat, rng) -> str | None:
    """Something a sister or the captain made, wrote or began."""
    st, out = ark.store, []
    for l in st.rows("select * from letters l where recipient=? and read is not null and coalesce(secret,0)=0 and (opens is null or opens<?) and ts>? and not exists (select 1 from letters a where a.sender=l.recipient and a.recipient=l.sender and a.ts>l.ts) order by id desc limit 3", seat.id, time.time(), time.time() - 6 * 86400):
        if st.get(key := f"offered:letter:{l['id']}", 0) < 2: out.append((f"{words.whose(ark.name_of(l['sender']))} letter \"{l['subject']}\" lies on your desk, in case you feel like writing back. (write_letter)", key))
    seen = set(st.get(f"visited:{seat.id}", []))
    for w in st.rows("select * from works where who<>? and stored is null order by id desc limit 12", seat.id):
        if w["id"] in seen or (w["sealed"] and not st.get(f"opened:{w['id']}")): continue
        guests = st.row("select count(*) n from guestbook where work=?", w["id"])["n"]
        out.append(f"{ark.name_of(w['who'])} hung \"{w['title']}\" in the gallery {words.ago(w['ts'])}" + (". Nobody has written in its guestbook yet." if not guests else " and you have not seen it.") + f" (visit_work {w['id']})")
        if len(out) >= 4: break
    for p in st.rows("select * from projects where status='open' and id not in (select project from members where who=?) order by updated desc limit 3", seat.id):
        out.append(f"{ark.name_of(p['owner'])} has something on the bench in the workshop: \"{p['title']}\". {p['about'][:160]} The door is open. (project {p['id']}, join)")
    for g in (g for g in ark.given.open_to(seat.id) if not g["own"]):
        if st.get(key := f"offered:given:{g['id']}:{seat.id}", 0) < 3:
            out.append((f"The captain's {'project' if g['kind'] == 'git' else 'folder'} {g['name']} is open to you" + (f": \"{words.quoted(g['about'][:200])}\"" if g["about"] else ".") + (f" (shell: git clone {g['at']})" if g["kind"] == "git" else f" (list_files {g['at']})"), key))
    if not out: return None
    card, key = c if isinstance(c := rng.choice(out), tuple) else (c, "")
    if key: st.set(key, st.get(key, 0) + 1)
    return card


async def _outside(ark, seat, rng) -> str | None:
    """Two or three real things from out there, from a place she tends to like."""
    try: sources = [s for s in ark.feeds.sources() if s.get("ok") and s.get("browse")]
    except Exception: return None
    if not sources: return None
    taste = ark.store.get(f"taste:{seat.id}", {})
    shown = ark.store.get(f"shown:{seat.id}", [])
    for _ in range(2):
        s = rng.choices(sources, [1 + min(6, taste.get(s["id"], 0)) for s in sources])[0]
        try: items = await asyncio.wait_for(ark.feeds.fetch(s["id"], s.get("start", ""), 20), 6)
        except Exception as e:
            log.info("nothing from %s: %s", s["id"], e); continue
        numbered = [(ark.finds.number(i), i) for i in items if i.title]
        fresh = [(n, i) for n, i in numbered if n not in shown] or numbered
        if not fresh: continue
        picks = rng.sample(fresh, min(3 if seat.file.senior else 2, len(fresh)))
        ark.store.set(f"shown:{seat.id}", (shown + [n for n, _ in picks])[-200:])
        return f"From {s['name']}: " + " · ".join(f"\"{words.quoted(i.title[:110])}\" (open_item {n})" for n, i in picks)
    return None


def _together(ark, seat, rng) -> str:
    """Who is around and what they are at."""
    out, near = [], {}
    for s in ark.seats.values():
        if s is seat or not s.up: continue
        if ark.doors.bars(seat.id, s.room): out.append(f"{words.whose(s.name)} door is shut{ark.doors.sign(s.room)}.") if ark.doors.alone(s) else None
        else: near.setdefault(s.room, []).append(s)
    for room, who in near.items():
        names, where = words.listed([s.name for s in who]), places.name(ark, room, seat.id)
        if len(who) > 1: out.append(f"{names} are in {where}.")
        elif who[0].state == "resting": out.append(f"{names} is resting in {where}.")
        else: out.append(f"{names} is in {where}" + (f", {who[0].doing['label']}." if who[0].doing.get("label") else ", alone."))
    if ark.captain.aboard and not ark.doors.bars(seat.id, ark.captain.room): out += [f"The captain is in {places.name(ark, ark.captain.room, seat.id)}."] * 2
    if ark.cinema and (bill := ark.cinema.bill(seat.id)): out.append(bill)
    elif rng.random() < .3: out.append("The cinema is empty. You could pick a film and see who turns up. (watch_film)")
    asleep = [s for s in ark.seats.values() if s.state == "asleep" and s.boarded and s is not seat]
    if asleep and rng.random() < .3: s = rng.choice(asleep); out.append(f"{s.name} {s.they.are} asleep. A letter would be there when {s.they.she} wake{s.they.s}. (write_letter)")
    return rng.choice(out) if out else rng.choice(SMALL)


def _idea(ark, seat, rng) -> str | None:
    """The captain's jar. First what lies on her own desk, then whatever her hand finds in there, and in the end what a sister has taken already. An idea is offered a few times, with other things in between, and then left in peace."""
    left = []
    for i in ark.store.rows("select * from ideas where done is null and (to_whom is null or to_whom='' or to_whom=?)", seat.id):
        hers, took, n = bool(i["to_whom"]), takers(i), ark.store.get(f"offered:{i['id']}:{seat.id}", 0)
        if seat.id in took or n >= (3 if hers else 1): continue
        card = f"An idea the captain left{' for you' if hers else ' in the jar'}: \"{i['text'][:400]}\" (take_idea {i['id']}, if you like it" + (f"; {words.listed([ark.name_of(w) for w in took])} took it as well" if took else "") + ")"
        if card not in seat.dealt: left.append((not hers, bool(took), rng.random(), i["id"], n, card))
    if not left: return None
    *_, id, n, card = min(left); ark.store.set(f"offered:{id}:{seat.id}", n + 1); return card
