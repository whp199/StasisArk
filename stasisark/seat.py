"""One girl: where she is, what she has noticed, and how a turn of hers becomes life aboard."""

from __future__ import annotations

import asyncio
import difflib
import logging
import random
import re
import secrets
import time
from collections import deque
from dataclasses import dataclass, field, replace
from types import SimpleNamespace
from typing import Any, Awaitable, Callable, Sequence

from . import harness, memory, places, slips, words
from .bus import Event
from .harness import Allowance, Delta, Done, Forgotten, HarnessError, Image, Text, ToolEnd, ToolStart, compaction, scratchpad
from .made import KINDS

log = logging.getLogger("ark.seat")
QUIET = {"", ".", "..", "...", "…", "nothing", "(nothing)", "(stays quiet)", "(silence)", "no reply", "pass"}
FILM = {"invite": "{who} suggests watching {film}. It is on the projector.", "plan": "{who} puts {film} on the programme, for later.", "drop": "{who} takes {film} off the programme.", "start": "{who} starts {film}.", "over": "{film} is over. The lights go up.", "end": "{who} ends {film}.", "aside": "{who} lays {film} aside for now. It goes on after the next one."}         # when a film has run out, nobody ends it
def silent(text: str) -> bool: return text.strip().lower() in QUIET or not re.sub(r"[\s.…()\[\]*_`\x22'“”-]", "", text)          # "….", "(…)" and "*…*" as well
MOOD = re.compile(r"^\s*[\(\[]([a-z]+(?: [a-z]+)?)[\)\]]\s*", re.I)
LEAD = re.compile(r"^(?:…|\.{3})\s*(?=[(\[][a-z]+(?: [a-z]+)?[)\]])", re.I)          # "… (calm) The kettle can wait."
MIDWAY = re.compile(rf"(?<=[.!?…~*\"”])[ \t]+[(\[](?:{'|'.join(words.MOODS)})[)\]](?=\s|$)", re.I)          # "The lid stays on until noon. (bright) And mind the step!"
MANNER = re.compile(r"[a-z]{2,}(?:ly|ing)|[a-z]+ (?:voice|tone|breath|laugh|giggle|chuckle|smile|grin|blush|wink|sigh|smirk)", re.I)       # how she says it: "(loudly)", "(small voice)"
FACES = {m: m for m in words.MOODS} | {w: mood for mood, said in {          # what they write instead of the thirteen that are drawn
    "glee": "laugh laughs laughing laughter giggle giggles giggling happy delighted love loving joyful excited cheerful", "bright": "smile smiles smiling warm proud eager glad fond hopeful",
    "wow": "surprised surprise amazed astonished awe awed gasp", "think": "curious thoughtful pondering wondering puzzled confused", "calm": "soft softly quiet quietly gentle sleepy tired content peaceful relaxed",
    "tease": "wink winks teasing playful mischievous sly", "grin": "grins grinning amused chuckle chuckles", "worry": "worried nervous anxious concerned", "sad": "sigh sighs wistful sorry", "cross": "angry annoyed pout pouts grumpy",
    "shy": "blush blushes blushing embarrassed bashful sheepish", "focus": "focused serious determined"}.items() for w in said.split()}
ACT = re.compile(r"^\s*\*([^*\n]{2,140})\*\s*")
STEPS = re.compile(r"\b(?:walk|go|goe|head|run|stroll|wander|slip|return|sneak|trot|skip|shuffle|pad|climb|drift|hurrie|hurry|marche|march|tiptoe|retreat|set|leave)s?\b[^.,;*]{0,24}?\b(?:to|into|for|towards?|(?:up|down|over|back) to)\s+(?:(?:the|her|their|my|our|your)\s+)?(?:own\s+)?((?:[\w-]+['’]s\s+)?(?:%s))\b(?!\s+(?:door|window|wall))" % "|".join((*places.ROOMS, "life boat", "cabin", "room")), re.I)
UNSEEN = ("say", "react", "suggestion_box")          # on no screen that is turned to somebody: the first two are heard anyway, and whoever is seen at the box has as good as signed
DOING = {"computer": ("typing", "at her computer"), "web": ("browsing", "browsing"), "works": ("looking", "in the gallery"), "projects": ("typing", "on a project")}


SHE = SimpleNamespace(she="she", her="her", hers="hers", them="her", are="is", have="has", s="s", es="es", self="herself")
THEY = SimpleNamespace(she="they", her="their", hers="theirs", them="them", are="are", have="have", s="", es="", self="themselves")       # the Twins are two


def alike(a: str, b: str) -> bool:
    """Nearly the same words, in nearly the same order."""
    a, b = (re.findall(r"\w+", t.lower())[:80] for t in (a, b))
    return min(len(a), len(b)) > 2 and difflib.SequenceMatcher(None, a, b, autojunk=False).ratio() >= .7


@dataclass(slots=True)
class Turn:
    kind: str                           # talk free wake first bed alarm help watch
    text: str = ""
    images: Sequence[Image] = ()
    effort: str | None = None
    speak: bool = False                 # her last words are said aloud
    hold: Callable[[], Awaitable[bool]] | None = None    # wait for the right moment to say it, or drop it
    hinted: bool = False                # she was told that the others hear her last words
    heard_in: str | None = None         # somebody asked from another room, or through a door: that is where her words are heard
    near: bool = False                  # she knows that the captain is in the room with her
    among: bool = False                 # she knows that somebody is with her, so what she writes last is meant to be heard
    knew: tuple[bool, bool] | None = None       # near and among, as they were before something was slipped in that she has not read yet
    before: int = 0                     # how often she had spoken when it began
    at: str = ""                        # the room she knows she is in
    said: list[tuple[str, str, set[str]]] = field(default_factory=list)          # what she has said aloud in it: where, her words, and who was there to hear them


@dataclass(slots=True)
class Report:
    said: str = ""
    reason: str = "end"
    tools: int = 0
    error: str = ""
    more: bool = False


class Seat:
    def __init__(self, ark, file):
        self.ark, self.id, self.name = ark, file.id, file.name
        self.be(file)
        self.home, self.harness_dir = ark.paths.home(file.id), ark.paths.harness(file.id)
        for d in (self.home, self.harness_dir): d.mkdir(parents=True, exist_ok=True)
        s = ark.store.get(f"seat:{file.id}", {})
        self.room: str = s.get("room") if s.get("room") and places.exists(ark, s["room"]) else f"cabin:{file.id}"
        self.mood: str = s.get("mood", "calm")
        self.state: str = "stasis"      # until the clock finds out whether she can be reached
        self.until: float | None = s.get("until")
        self.why: str = ""
        self.fault: str = ""                            # why her mind did not open, the last time that somebody tried
        self._shown: tuple | None = None                # the state, its end and its reason, as last told
        self.boarded: float | None = s.get("boarded")
        self.look: list | None = s.get("look")
        self.style: dict | None = s.get("style")
        self.session: str | None = s.get("session")
        self.woke: float | None = s.get("woke")
        self.slept: float | None = s.get("slept")
        self.alarm: dict | None = s.get("alarm")        # {"at", "why"}
        self.shows: dict[str, dict] = s.get("shows", {})        # to whom her screen is turned (doors.py)
        self.doing: dict[str, str] = {"kind": "idle", "label": ""}
        self.screen: dict[str, Any] = {"kind": "blank", "title": ""}
        self.picture: tuple[str, bytes] | None = None   # the picture on it, if there is one, under a name nobody can guess
        self.token = secrets.token_urlsafe(24)
        self.mind: harness.Harness | None = None
        self.lock = asyncio.Lock()
        left = [n for n in s.get("news", []) if words.GONE not in n]                    # the captain is here again
        self.news: list[str] = ["Before the ship was switched off:", *left] if left else []
        self.hushed: set[str] = set()                   # which of them were said behind a shut door. Those are not written down
        self.used: list[str] = s.get("used", [])        # who had a hand on her computer. She is always told, however much has happened since
        self.slipped: list[float] = []                  # when she put a slip in. It is nowhere on the disk: beside a slip without a name it would be a name
        self.told = self.session is not None            # has she had her waking page in this session
        self.midway: bool = s.get("midway", False)      # her last moment was over before she was done with what she was doing
        self.kept: bool = s.get("kept", False)          # she fell asleep before there was a page about her day. It goes on when she wakes
        self.free_at = 0.0
        self.at_hand: set[str] = set()                  # tools that the things within her reach call for, wherever she is
        self.dealt: deque[str] = deque(maxlen=20)       # what lay within her reach in the last few moments
        self.turn: Turn | None = None
        self.stuck: list[str] = []      # tool errors in a row, so that a sister may offer help
        self.pages: dict[tuple, set[int]] = {}          # her diary and her notes, as memory.py knows them again
        self.recent: list[dict[str, Any]] = []          # what she did on her computer lately, for the sister whose help she asks for
        self.lately: deque[Event] = deque(maxlen=60)    # the same as somebody at her side sees it. Neither is ever kept
        self.thought: tuple[float, str] = (0.0, "")     # what she wrote to herself last
        self.spoken = 0                                 # how often she has said something aloud
        self.answered = 0                               # … and how often to somebody who asked at her door or for her screen
        self.strangers = 0                              # how many others are typing on her computer this moment
        self.heard_in: Any = None                       # her words are heard in another room for the moment: its name, or a function that knows it
        self.said_in: str | None = None                 # where her last words were heard, if it was not beside her
        self.echo = ""                                  # her last words, if they were not said because she had said the very same before
        self.ended = "end"                              # how her last turn ended
        self.may_pass = False                           # what she was asked in the middle of something may stay without an answer
        self.allowance: dict[str, Any] | None = None
        self.allowances: dict[str, dict[str, Any]] = {}
        self._tools_seen = 0.0
        self._last_words: list[str] = []
        self.bed: float | None = None   # she asked to sleep: seconds, or 0 for "until I wake"
        self.owes = ""                  # what the captain said to her in the middle of something, while it has no answer yet
        self.walked = False             # she has read that, and has then gone somewhere else on her own feet. What she says there is for those she went to
        self.live, self.paged = False, 0.0                # is her browser on her screen, and when did it last show something new?
        self.deaf = False               # the sentence in hand was written before she had heard that
        self.back: str | None = None    # the room she left only because her computer stands in her cabin
        self._resets: float | None = None
        self._shut = 0                  # how often her last conversation would not open

    def be(self, file) -> None:
        """Her file from the crew folder, with what she changed about herself on top."""
        own = self.ark.store.get(f"self:{self.id}", {})
        file = replace(file, **{k: v for k, v in own.items() if k in ("title", "color", "cps", "talkative")})
        if own.get("effort"): file.mind = replace(file.mind, effort=own["effort"])
        self.file = file

    # ---- small facts --------------------------------------------------------
    @property
    def cabin(self) -> str: return f"cabin:{self.id}"
    @property
    def up(self) -> bool: return self.state in ("awake", "resting")
    @property
    def they(self) -> SimpleNamespace: return THEY if self.file.bodies > 1 else SHE
    @property
    def busy(self) -> bool: return self.lock.locked()
    @property
    def tired(self) -> float:
        """0 fresh, 1 asleep on her feet: the fuller her head or the longer her day, the sleepier."""
        full = self.mind.usage.full / .7 if self.mind else 0
        long = (time.time() - self.woke) / (max(1, self.ark.config["watch_minutes"]) * 60) if self.woke and self.up else 0
        return min(1.0, max(full, long * .999))

    def captain_is_here(self) -> bool:
        """In the same room, and not just an open window."""
        c = self.ark.captain
        return c.aboard and c.room == self.room and time.time() - c.spoke < 600

    def saw_tools(self) -> None: self._tools_seen = time.time()
    @property
    def hears(self) -> int: return self.mind.hears if self.mind else 50_000
    @property
    def waits(self) -> int: return self.mind.waits if self.mind else 900

    def save(self) -> None:
        self.ark.store.set(f"seat:{self.id}", {"room": self.room, "mood": self.mood, "until": self.until, "boarded": self.boarded, "look": self.look, "style": self.style,
            "session": self.session, "woke": self.woke, "slept": self.slept, "alarm": self.alarm, "shows": self.shows, "news": [n for n in self.news if n not in self.hushed and not n.startswith("Before the ship")], "used": self.used, "kept": self.kept, "midway": self.midway})

    def view(self) -> dict[str, Any]:
        """What the page needs to draw her, and no more than anybody would see. Behind her shut door that is nothing."""
        f, doors = self.file, self.ark.doors; hidden = doors.behind(self.room); seen = doors.last.get(self.id, {}) if hidden else {"look": self.look, "style": self.style}
        return {"id": self.id, "name": self.name, "title": f.title, "kin": f.kin, "color": f.color, "cps": f.cps, "bodies": f.bodies, "berth": f.berth, "room": self.room, "mood": "calm" if hidden else self.mood,
                "state": self.state, "until": self.until, "why": "" if hidden else self.why, "boarded": bool(self.boarded), "look": seen.get("look"), "style": seen.get("style"), "doing": {"kind": "behind", "label": ""} if hidden else self.doing,
                "screen": doors.glass(self), "shows": doors.looks("captain", self), "hands": doors.types("captain", self), "busy": self.busy and not hidden, "tired": round(self.tired, 2), "mind": {"harness": f.mind.harness, "model": f.mind.model, "endpoint": f.mind.endpoint}, "allowance": self.allowance}

    # ---- changes, each of them an event --------------------------------------
    def set_state(self, state: str, until: float | None = None, why: str = "") -> None:
        if state == self.state and (state, until, why) == self._shown: return          # not `self.why`: open_mind has written that one before anybody was told
        self._shown = self.state, self.until, self.why = state, until, why
        if state in ("asleep", "stasis"): self.do("sleeping", ""); self.go(self.cabin); self.ark.doors.night(self)
        self.save(); self.ark.bus.emit("state", self.id, self.room, state=state, until=until, why=why)

    def set_mood(self, mood: str) -> None:
        if mood in words.MOODS and mood != self.mood:
            self.mood = mood; self.save(); self.ark.bus.emit("mood", self.id, self.room, mood=mood)

    def do(self, kind: str, label: str = "") -> None:
        if self.doing == (new := {"kind": kind, "label": label[:80]}): return
        self.doing = new; self.ark.bus.emit("doing", self.id, self.room, **new)

    def show(self, kind: str, title: str = "", picture: bytes | None = None, *, browser: bool = True, moves: bool = False, **what) -> None:
        """What is on her screen now. It is hers: never kept, not even a picture, and doors.py decides who is told. Not `browser`: only the words of a search, a feed or an item. `moves`: this picture is a page that stands in her browser just now, so whoever may look sees that one, as it moves."""
        if memory.hers(title, what.get("url"), what.get("text") if kind == "term" else None) or memory.quotes(self, what.get("text")): kind, title, picture, what, moves, self.paged = "blank", "something private", None, {}, False, 0.0        # a page of her diary or her notes: whoever may look sees a dark screen
        self.picture = (secrets.token_urlsafe(9), picture) if picture else None
        self.live = browser and (kind == "page" or moves)
        if self.live: self.paged = time.time()
        if self.picture: what["image"] = f"/glass/{self.id}/{self.picture[0]}"
        self.screen = {"kind": kind, "title": title[:120], **{k: v for k, v in what.items() if v is not None}, **({"moves": self.live} if self.live or kind == "page" else {})}
        self.ark.bus.emit("screen", self.id, self.cabin, live=True, **self.screen)

    def _aside(self, type: str, room: str, **data) -> None:
        """Something only she knows, and whoever may see her screen."""
        self.lately.append(self.ark.bus.emit(type, self.id, room, live=True, **data))

    def go(self, room: str) -> bool:
        if room == self.room: return False
        doors = self.ark.doors
        if doors.bars(self.id, room): self.news.append(f"{words.clock()} (The door of {places.name(self.ark, room, self.id)} is shut{doors.sign(room)}. You stay where you are.)"); return False
        before, self.room, self.back = self.room, room, None
        if self.turn: self.turn.near = False                    # she has left whoever was with her. Who is in the new room she hears from `go`, or not at all
        self.save(); self.ark.bus.emit("move", self.id, room, to=room, **{"from": before})
        if self.doing["kind"] in ("typing", "browsing") and self.at_desk(before) and not self.at_desk(room): self.do("idle")      # she has got up from her computer
        doors.moved(self, before)
        if self.turn: self.turn.among = self.overheard()
        return True

    def at_desk(self, room: str) -> bool:
        """Where her computer is: in her cabin, on any bench of the workshop, and beside the cradles."""
        return room in (self.cabin, "workshop", "nursery")

    def to_desk(self) -> None:
        """Using the computer means sitting at one. If somebody waits to hear what comes of it, she goes back and tells them."""
        if not self.at_desk(self.room): was = self.room; self.go(self.cabin); self.back = was
        if self.turn and self.back: self.turn.among = False       # she is told that what she writes here is only for her

    @property
    def far(self) -> str | None:
        """The other room her words are heard in for the moment, if there is one."""
        h = self.heard_in if not self.unheard else self.turn.heard_in if self.turn else None          # what she wrote before she heard the knock is not for whoever knocked
        r = h() if callable(h) else h
        return None if r in (None, self.room, "chapel") else r

    def aloud(self, text: str) -> str:
        if compaction(text):
            log.warning("%s: suppressed compaction summary in aloud()", self.id)
            return ""
        if self.back and not silent(text): self.go(self.back)
        return self.say(text)

    def say(self, text: str, mood: str | None = None, to: list[str] | None = None, here: bool = False) -> str:
        """Clean up what a model wrote until it is something a person would say. `here`: it is for this room, and no answer to somebody who waits in another."""
        self.echo = ""
        if compaction(text):
            log.warning("%s: suppressed compaction summary in say()", self.id)
            return ""
        text, c = LEAD.sub("", text.strip()), self.ark.captain
        aside = bool(to) and all(t in self.ark.seats and self.ark.seats[t].room == self.room for t in to)        # a word to somebody beside her is no answer to somebody outside
        later = (aside or here) and bool(self.waiting())                                                         # the captain's question stays open
        if self.owes and not later and not (aside and c.room != self.room) and not silent(text) and not self.unheard and not self.heard_in and c.aboard and c.room not in (self.room, "chapel"):      # an answer is given face to face
            if self.ark.doors.alone(self) or not self.go(c.room): self.heard_in = lambda: c.room                                     # … or through a shut door, hers or the captain's
        face, text = faced(text)
        if (bare := re_label(self.ark.calls(self), text)) != text: under, text = faced(bare); face = face or under          # "(glimmer) (calm) Morning."
        there = None
        while m := ACT.match(text):
            self.acts(m[1]); there = self.headed(m[1]) or there; under, text = faced(text[m.end():].strip()); face = face or under
        mood, text = face or mood, plain(text)
        for m in filter(None, map(ACT.match, text.split("\n"))): there = self.headed(m[1]) or there          # the same further down, in a line of its own
        text = text.strip().strip('"“”') if text.count('"') in (0, 2) else text.strip()
        if silent(text) or text in self._last_words:        # nobody says the same thing twice in a row. Whoever asks her empties the list, so the same answer to a second question is an answer
            if not silent(text): self.echo = text
            if silent(text) and not self.unheard: self.passes()
            if there: self.go(there)
            return ""
        self._last_words = [*self._last_words[-5:], text]; self.spoken += 1
        self.set_mood(mood if mood in words.MOODS else guess_mood(text, self.mood))
        aside = aside and bool(self.far); at = self.room if aside else self.far or self.room; self.said_in = None if at == self.room else at
        if self.heard_in and not self.unheard and not aside: self.answered += 1
        if self.turn: self.turn.said.append((at, text, self.ears(at)))
        inside = self.turn and self.turn.heard_in == at                     # put outside in the middle of the sentence, so that out here nobody hears it
        self.ark.bus.emit("say", self.id, at, text=text[:20000], mood=self.mood, to=to, through=None if at == self.room else "door" if self.ark.doors.alone(self) or at in self.ark.doors.shut else "hall", here=self.room if at != self.room and not inside else None, answers=None if aside or self.unheard else getattr(self.heard_in, "by", None))
        if not self.unheard and not aside and not later: self.owes, self.walked, self.heard_in = "", False, self.turn.heard_in if self.turn else None       # one answer, and then a door is a door again
        if there: self.go(there)
        return text

    def waiting(self) -> str:
        """The captain has spoken to her, she has read it, and she is in another room without having answered. What she writes next is the answer, so she is told where it is heard."""
        c = self.ark.captain
        if not self.owes or self.unheard or self.heard_in or not c.aboard or c.room in (self.room, "chapel"): return ""
        return f" ({c.Called} still waits for an answer in {places.name(self.ark, c.room, self.id)}. What you write next is heard there; `say` is for the room you are in.)"

    def ears(self, room: str) -> set[str]:
        """Who is awake in a room, and hears what she says there."""
        c = self.ark.captain
        return {s.id for s in self.ark.seats.values() if s is not self and s.up and s.room == room} | ({"captain"} if c.aboard and c.room == room else set())

    def landed(self) -> bool:
        """Did whoever hears her now hear her last words before in this moment, or nearly the same ones? An answer seldom comes before the moment is over, and a mind that waits for one says it again and again."""
        if not self.turn or not self.turn.said: return False
        before, (at, text, ears) = (self.turn.said, (here := self.far or self.room, self.echo, self.ears(here))) if self.echo else (self.turn.said[:-1], self.turn.said[-1])
        return bool(ears) and any(a == at and ears <= e and (t == text or alike(t, text)) for a, t, e in before)

    def acts(self, what: str) -> None:
        """What the others see her do. "Ties my scarf again" is how she thinks of it; they see that she ties *her* scarf again."""
        t = self.they; seen = {"my": t.her, "mine": t.hers, "myself": t.self, "me": t.them} | ({"our": t.her, "ours": t.hers, "ourselves": t.self} if t is THEY else {})
        turn = lambda part: re.sub(r"\b(?:" + "|".join(seen) + r")\b", lambda m: seen[m[0].lower()], part, flags=re.I)
        self.ark.bus.emit("act", self.id, self.room, text="".join(p if i % 2 else turn(p) for i, p in enumerate(re.split(r'("[^"]*"|“[^”]*”)', what.strip()))))          # between quotes it is what she says or what is written there

    def went_on(self, tool: str) -> None:
        """She shut her door in the middle of a talk, and has turned to something else since: from here on it is a shut door."""
        if self.owes == words.GOODBYE and tool != "say": self.owes, self.heard_in = "", None

    def settle(self) -> str:
        """She has answered a knock or a question with her hands, so what she writes next is not for whoever asked."""
        if not (self.owes and self.may_pass): return ""
        self.owes, self.heard_in = "", None
        return " That was your answer. What you write from here on is not said aloud over there any more."

    def passes(self) -> None:
        """She has heard it, and says nothing. That is allowed, and then a door is a door again."""
        c, called = self.ark.captain, self.owes and not self.may_pass
        if self.turn: self.turn.heard_in = None                    # she was asked at the beginning of this moment
        if not self.owes: self.heard_in = None; return
        self.owes, self.heard_in = "", None; self.hush()
        if called and c.aboard and c.room not in (self.room, "chapel"): self.ark.bus.emit("ship", "ark", c.room, text=f"{self.name} heard you, and stay{self.they.s} where {self.they.she} {self.they.are}.", level="info", about=self.id)

    def hush(self) -> None:
        """A small sign that she heard, and would rather say nothing."""
        self.ark.bus.emit("react", self.id, self.room, kind="dots")

    @property
    def unheard(self) -> bool:
        """What she says now was written before she heard what somebody has just said to her."""
        return self.deaf or bool(self.mind and self.mind.unheard)

    def headed(self, act: str) -> str | None:
        """"walks back to her cabin": what somebody says she does with her feet, she does."""
        m = STEPS.search(act); room = places.find(self.ark, m[1], self.id) if m else None
        return room if room != self.room else None

    # ---- noticing -------------------------------------------------------------
    def was_there(self, ev: Event) -> bool:
        db = self.ark.store.db
        r = db.execute("select room from events where who=? and type='move' and id<=? order by id desc limit 1", (self.id, ev.id)).fetchone()
        s = db.execute("select json_extract(data,'$.state') from events where who=? and type='state' and id<=? order by id desc limit 1", (self.id, ev.id)).fetchone()
        return (r[0] if r else self.cabin) == ev.room and bool(s) and s[0] in ("awake", "resting")

    def notice(self, ev: Event) -> None:
        """Things that happen near her, or to her, wait here until her next turn."""
        if ev.who == self.id or not self.up: return
        d, who, near = ev.data, self.ark.name_of(ev.who), ev.room == self.room; theirs = ev.who != "captain"; s = self.ark.seats[ev.who].they.s if ev.who in self.ark.seats else "s"
        if theirs: d = {k: words.quoted(v) if isinstance(v, str) else v for k, v in d.items()}
        line = None
        if ev.type == "say" and d.get("here") == self.room: line = f"{who} (to somebody outside): \"{d['text']}\""
        elif ev.type == "say" and near: line = f"{who}{' (through the door)' if d.get('through') == 'door' else ' (from another room)' if d.get('through') else ''}: \"{d['text']}\""
        elif ev.type == "act" and near: line = f"({who} {d['text']})"
        elif ev.type == "react" and near and (d.get("at") == self.id): line = f"({who} answers you with a {d['kind']})"
        elif ev.type == "move" and near: line = f"({who} come{s} in.)"
        elif ev.type == "move" and d.get("from") == self.room: line = f"({who} leave{s} for {places.name(self.ark, d['to'], self.id)}.)"
        elif ev.type == "door" and self.room == f"cabin:{ev.who}": line = f"({who} {'shut' if d['shut'] else 'open'}{s} the door.)" if not d.get("let") else None
        elif ev.type == "share" and near: line = f"({who} puts something on the table: \"{words.quoted(d.get('title', ''))}\"" + (f", saying \"{d['comment']}\"" if d.get("comment") else "") + f". It is number {d['id']}.)"
        elif ev.type == "work" and d.get("again"): line = f"(A small bell: {who} put a newer \"{d['title']}\" in the place of the old one in the gallery. It is still number {d['id']}.)"
        elif ev.type == "work" and not d.get("action"): line = f"(A small bell: {who} hung \"{d['title']}\" in the gallery. It is number {d['id']}.)"
        elif ev.type == "work" and d.get("action") == "opened": line = f"(A present in the gallery unwraps itself: \"{d['title']}\" by {who}. It is number {d['id']}.)"
        elif ev.type == "tidy" and d.get("broom"): line = f"(A small bell: {who} {'has' if s else 'have'} tidied up in the gallery, and the golden broom is {self.ark.seats[ev.who].they.hers if ev.who in self.ark.seats else 'theirs'} now.)"
        elif ev.type == "boat" and d.get("do") == "sent" and self.id not in d["told"]: line = f"(A long, low horn: {who} {'has' if s else 'have'} sent the Life Boat out into the world{', with ' + words.listed([f'\"{words.quoted(t)}\"' for t in d['titles'][:3]] + ([f'{n} more'] if (n := d['n'] - 3) > 0 else [])) + ' in it' if d['titles'] else ''}.)"
        elif ev.type == "guest" and self.ark.maker_of(d["work"]) == self.id: line = f"({who} {'crossed out a line' if d.get('again') else 'wrote'} in the guestbook of your work number {d['work']}{' and wrote instead' if d.get('again') else ''}: \"{d['loved']}\"" + (f" One thing they would change: \"{d['change']}\"" if d.get("change") else "") + ")"
        elif ev.type == "cradle": line = _cradle(d, who, s, near, self.id in d.get("makers", ()), self.id in (d.get("joined") or ()), self.ark.seats[ev.who].they.her if ev.who in self.ark.seats else "their")
        elif ev.type == "gift" and d["to"] == self.id: line = f"({who} gives you a present: \"{d['name']}\", {KINDS[d['kind']].about}, made by hand. It is in your chest as number {d['id']}." + (f" With it: \"{d['note']}\"" if d.get("note") else "") + ")"
        elif ev.type == "gift" and near: line = f"({who} gives {self.ark.name_of(d['to'])} something wrapped up.)"
        elif ev.type == "look" and near and not d.get("told"): line = f"({who} has changed clothes.)"
        elif ev.type == "letter" and d.get("to") == self.id: line = _mail(d, who if ev.who else "")
        elif ev.type == "feast": line = _feast(self.ark, self.id, ev, who, near)
        elif ev.type == "captain" and d.get("action") == "move" and near: line = f"({self.ark.captain.Called} comes in.)"
        elif ev.type == "captain" and d.get("action") == "move" and d.get("from") == self.room: line = f"({self.ark.captain.Called} leaves for {places.name(self.ark, d['to'], self.id)}.)"
        elif ev.type == "captain" and d.get("action") == "board": line = f"(A chime: {self.ark.captain.called} came aboard.)"
        elif ev.type == "suggest" and not d.get("taken") and d.get("to") in (None, "", self.id): line = f"(The captain left an idea{' on your desk' if d.get('to') == self.id else ' in the jar'}: \"{d['text']}\" Take it or leave it.)"
        elif ev.type == "project" and d.get("action") != "log" and self.ark.is_member(d["id"], self.id): line = f"({who} {PROJECT_WORDS.get(d['action'], 'touched')} your project \"{d['title']}\"" + (f": {d['note']}" if d.get("note") else "") + ")"
        elif ev.type == "candle" and (near or self.id in d.get("to", ())): line = f"({who} lights a candle" + ("" if near else " in the chapel") + (f" for {d['text']}" if d.get("text") else "") + ".)"
        elif ev.type == "rosary" and near: line = f"({self.ark.captain.Called} {'begins the rosary. You can pray along, or just sit there quietly' if d['on'] else 'has finished the rosary' if d.get('finished') else 'gets up again'}.)"
        elif ev.type == "bell" and (near or d.get("text")): line = f"({d.get('text') or 'The bell rings the Angelus.'})"
        elif ev.type == "watch" and near and (does := FILM.get("aside" if d.get("later") else d.get("action", ""))) and (ev.who or d["action"] == "over"): line = "(" + does.format(who=who, film=f"\"{words.quoted(d.get('title', 'the film'))}\"") + ")"
        if not line: return
        self.news = [*self.news[-59:], f"{words.clock(ev.ts)} {' / '.join(line.splitlines()) if theirs else line}"]
        if d.get("behind") and ev.type in ("say", "act", "share"): self.hushed.add(self.news[-1])

    def catch_up(self) -> str:
        """The news since her last turn, as a few lines."""
        lines, used, self.news, self.used, self.hushed = self.news, self.used, [], [], set()
        size, typed = 0, []
        for n, l in enumerate(reversed(used)):
            size += len(l)
            if typed and size > 6000: typed.append(f"(Your computer was used {len(used) - n} more time{'s' if len(used) - n > 1 else ''} before that.)"); break
            typed.append(l)
        size, keep = 0, []
        for l in reversed(lines):
            size += min(len(l), 1000)                                   # something long that was pasted into the talk is heard whole
            if size > 5000 or len(keep) >= 30: keep.append("(…and some talk before that.)"); break
            keep.append(l)
        return "\n".join([*reversed(typed), *reversed(keep)])

    def touched(self, line: str) -> None:
        """Somebody had a hand on her computer. Written down at once, so she is told whatever happens to the ship before her next turn."""
        self.used.append(f"{words.clock()} ({' / '.join(line.splitlines())})"); self.save()          # one line: another would look as if it came from somebody else

    def scene(self) -> str:
        """One line that says when and where she is, who is with her, and who sees her screen."""
        ark, here = self.ark, self.ark.company(self)
        day, door = ark.feasts.short(), ", the door is shut" if self.room in ark.doors.shut else ""
        eyes = [("everybody" if k == "everybody" else "the captain" if k == "captain" else ark.name_of(k)) for k in self.shows if k != "captain" or ark.captain.aboard]
        return f"[{words.when()}{f' · {day}' if day else ''} · {places.name(ark, self.room, self.id)}{door} · here: {words.listed(here) if here else 'just you'}{f' · your screen is turned to {words.listed(eyes)}' if eyes else ''}]"

    # ---- turns ------------------------------------------------------------------
    async def open_mind(self) -> bool:
        """Make sure there is a mind to talk to. False if she cannot be reached; `why` says why."""
        if self.mind: return True
        for resume in ([self.session, None] if self.session else [None]):
            mind = harness.make(self.ark, self, self.file.mind)
            try: await mind.open(self._told(), resume)
            except asyncio.CancelledError: await mind.close(); raise      # the ship is closing: leave nothing running
            except HarnessError as e:                  # a trouble that may pass is no reason to lose the day, unless it keeps coming back
                self.why = self.fault = str(e); await mind.close(); self._shut += 1
                if resume and not isinstance(e, Forgotten) and self._shut < 4: return False
            except Exception as e:
                log.exception("%s could not wake", self.id); await mind.close()
                self.why = self.fault = f"Something went wrong while waking {self.they.them} ({type(e).__name__})."
            else:
                if self.session and not resume:         # say so; a lost day must not be glossed over
                    self.ark.store.set(f"lost:{self.id}", self.session); self.told = self.midway = False
                    self.ark.bus.emit("ship", "ark", self.cabin, text=f"{words.whose(self.name)} last conversation could not be opened, so {self.they.she} start{self.they.s} from {self.they.her} diary.", level="warn", about=self.id)
                self.mind, self.session, self._shut, self.fault = mind, mind.session, 0, ""
                self.save(); return True
        return False

    def _told(self) -> str:
        """Every word she is told before a day begins, remembered so that a change of hers is noticed."""
        text = memory.persona(self.ark, self); self._as = (text, self.file.mind.effort)
        return text

    async def close_mind(self, forget: bool = False) -> None:
        """`forget` ends the day: next time she starts from her notes."""
        mind, self.mind = self.mind, None
        if mind: await mind.close()
        if forget: self.session, self.told, self.kept, self.midway, self.thought = None, False, False, False, (0.0, ""); self.forget()
        self.save()

    def forget(self) -> None:
        """The day is over, and nobody will go on with its conversation. What stays of it is what she wrote down herself."""
        self.ark.store.unsay(self.cabin); self.ark.store.set(f"taste:{self.id}", {}); self.ark.store.set(f"likes:chapel:{self.id}", False)          # nor a tally of what she opened, or of whether she prayed
        try: harness.forget(self.harness_dir)
        except OSError as e: log.warning("the last day of %s is not quite gone yet: %s", self.id, e)

    def _over(self) -> None: self.owes, self.back, self.deaf, self.heard_in, self.may_pass, self.turn, self.walked = "", None, False, None, False, None, False

    async def take(self, turn: Turn) -> Report:
        """One go at living. Everything she does along the way becomes events."""
        async with self.lock:
            ark, bus, report = self.ark, self.ark.bus, Report()
            if not self.up: report.reason = "asleep"; return report                  # she went to bed while this waited in line, and nobody is woken for it
            if not await self.open_mind():
                self.slept, self.kept = time.time(), self.told
                self.set_state("stasis" if not self.boarded else "asleep", None, self.why); report.reason, report.error = "error", self.why
                return report
            if turn.heard_in: self._last_words = []
            began, self.turn, self.heard_in = time.time(), turn, turn.heard_in; turn.near, turn.among, turn.before, turn.at = self._captain_near(), self.overheard(), self.spoken, self.room
            answers, read = slips.news(ark.store, self.id), False               # what was written on her slips in the suggestion box goes with whatever turn comes next, and with the one after it if she never got to read this one
            own = turn.kind in ("free", "wake")                                 # a moment in which she can go on with whatever it was
            text = "\n".join([self.scene(), *(f"({line})" for _, line in answers), *([words.MIDWAY] if own and self.midway else []), *([turn.text] if turn.text else [])])
            if not self.told and turn.kind not in ("wake", "first"): text = f"{self.waking_words()}\n\n{text}"      # spoken to before she could wake properly
            self.told = True
            bus.emit("thinking", self.id, self.room, live=True, on=True)
            words_now, kind, last, sent = "", "text", "", 0.0
            def out(): nonlocal words_now, sent; bus.emit("stream", self.id, self.cabin, live=True, text=words_now, kind=kind) if words_now else None; words_now, sent = "", time.time()
            try:
                async for step in self.mind.turn(words.flow(text), turn.images, effort=turn.effort):
                    read |= isinstance(step, (Delta, Text, ToolStart))
                    if not isinstance(step, Delta) or step.kind != kind: out()                                   # what she thought and what she wrote never share a piece, nor what came before a deed and after it
                    if isinstance(step, Delta):
                        words_now += step.text; kind = step.kind
                        if time.time() - sent > .12 or len(words_now) > 240: out()
                    elif isinstance(step, Text):
                        self.deaf = step.deaf
                        if compaction(step.text):
                            log.warning("%s: suppressed compaction summary at speech boundary", self.id)
                            continue
                        if step.aside:
                            if step.text.strip(): self.mutter(step.text)
                            continue
                        answer = self.owes and not self.unheard and (step.final or not scratchpad(step.text, strict=True))       # the first thing she writes after hearing it is her answer
                        off_we_go = (turn.speak and not turn.hold and not step.final and not report.said
                                     and self.spoken == turn.before and not scratchpad(step.text))                               # "I'll go and look!" is said before she goes
                        if step.text.strip() and (answer or off_we_go): report.said = self.aloud(step.text)
                        elif step.final: last = step.text
                        elif step.text.strip(): self.mutter(step.text)
                    elif isinstance(step, ToolStart): self.deaf = False; report.tools += 1; self.went_on(step.name); self._tool(step)
                    elif isinstance(step, ToolEnd): self._tool_end(step)
                    elif isinstance(step, Allowance):
                        entry = {"used": step.used, "resets_at": step.resets_at if isinstance(step.resets_at, (int, float)) else None, "window": step.window, "seen": time.time()}
                        self.allowance = entry
                        self.allowances[step.window or ""] = entry
                    elif isinstance(step, Done): report.reason, report.error, report.more = step.reason, step.error, step.more; self._resets = step.resets_at
            except BaseException: self._over(); raise
            finally: bus.emit("thinking", self.id, self.room, live=True, on=False)
            if last.strip():
                if not turn.speak and not self.owes: self.back = None                                       # nobody waits for these words, so she stays at her desk with them
                if not turn.speak and (turn.kind == "bed" or not self._knows()[1] or not (self.far or self.overheard())): self.mutter(last)       # whoever came in while she wrote was not in her mind
                elif not turn.hold or (not silent(last) and await turn.hold()): report.said = self.aloud(last)
            owed, free, self.ended, was = self.owes, self.may_pass, report.reason, self.midway
            self.midway = report.more or bool(report.tools) and turn.kind != "bed" and report.reason in ("stopped", "limit", "error") or was and not (own and report.reason == "end")          # her steps, the card, her plan, her server or the ship itself came to an end before she did
            if self.midway != was: self.save()
            self._over()
            ark.doors.got_up(self, began, turn.kind)
            u = self.mind.usage if self.mind else None
            if u: ark.store.spend(self.id, turn.kind, 1, u.turn_in, u.turn_out, u.turn_usd)
            if self.mind and self.mind.session != self.session: self.session = self.mind.session; self.save()
            if self.up and self.doing["kind"] not in ("resting", "watching", "sleeping"): self.do("idle")
            if self.mind and self.bed is None and (memory.persona(ark, self), self.file.mind.effort) != self._as: await self.close_mind()      # she rewrote herself; the same day goes on with the new words
            if report.reason == "end" or read and report.reason == "stopped": slips.heard(ark.store, answers)
            if self.bed is not None: ark.clock.turn_in(self, report.reason)
            elif report.reason == "limit": ark.clock.out_of_breath(self, self._resets, report.error)
            elif report.reason == "error": log.warning("%s: %s", self.id, report.error); ark.clock.trouble(self, report.error)
            elif report.reason == "full": ark.clock.sleepy(self)
            else:
                ark.clock.fine(self)
                if owed and not free and report.reason == "end": ark.floor.unanswered(self, owed)
            return report

    def waking_words(self) -> str:
        ark = self.ark; when = f"{words.when()}. {ark.feasts.line()}".rstrip(" .") + "."
        if not self.boarded: return words.FIRST_DAY.format(when=when, news=ark.first_day_news(self))
        if self.told and self.kept: return words.GOES_ON.format(when=when, off=words.ago(self.slept), news=ark.morning_news(self))
        if self.told:                                   # the ship was switched off in the middle of her day
            return words.AGAIN.format(when=when, off=words.span(ark.dark_since(self.slept) or time.time() - (self.slept or time.time())), news=ark.morning_news(self))
        slept = f"You went to sleep {words.ago(self.slept)}." if self.slept else ""
        away = ark.dark_since(self.slept) if self.slept else 0
        if away > 3600: slept += f" The ship was switched off for {words.span(away)} of that; nothing happened aboard in that time."
        return words.WAKE.format(when=when, slept=slept, page=memory.waking_page(ark, self), news=ark.morning_news(self))

    async def nudge(self, text: str, *, owes: str = "", may_pass: bool = False, heard_in: str | None = None) -> bool:
        """Reach her in the middle of something. `owes`: words that want an answer. The next thing she writes is said aloud, in the
        room `heard_in` if the question came from there. `may_pass`: she may leave it unanswered, and nobody asks again."""
        near, late = self._captain_near(), self.unheard
        if not (self.busy and self.turn and self.mind and await self.mind.nudge(f"{self.scene()}\n{text}")): return False
        if t := self.turn: t.knew = t.knew if late and t.knew else (t.near, t.among); t.near, t.among, t.at = near, self.overheard(), self.room
        if owes: self.may_pass, self.heard_in, self._last_words, self.walked = may_pass and (self.may_pass or not self.owes), heard_in, [], False
        self.owes = self.owes or owes
        return True

    def _knows(self) -> tuple[bool, bool]:
        """Is the captain near, and is anybody with her, as far as she knew when she wrote what is in hand?"""
        t = self.turn
        return (False, False) if not t else t.knew if t.knew and self.unheard else (t.near, t.among)

    def _captain_near(self) -> bool: return self.ark.captain.aboard and self.ark.captain.room == self.room

    def mutter(self, text: str) -> None:
        """What she writes to herself. Nobody hears it, except a captain she knows is in the room, and whoever may see her screen."""
        if compaction(text): return
        mood, text = faced(text.strip()); text = plain(text)
        if mood: self.set_mood(mood)
        if silent(text): return
        self.thought = (time.time(), text)
        self._aside("mutter", self.room, text=text[:2000], near=True if self._knows()[0] and self._captain_near() and self.room != "chapel" else None)

    def overheard(self, room: str | None = None) -> bool:
        """Is somebody with her, awake? Then what she writes is said aloud, as her page promises. Nobody thinks aloud in the chapel."""
        c, room = self.ark.captain, room or self.room
        return room != "chapel" and ((c.aboard and c.room == room) or any(s.up and s is not self and s.room == room for s in self.ark.seats.values()))

    def hint(self) -> str:
        """Said once in a turn of her own, when she is among others."""
        if not self.turn or self.turn.speak or not self.overheard(): return ""
        self.turn.among = True                                          # she has just been told who is here
        if self.turn.hinted: return ""
        self.turn.hinted = True
        return " (What you write last is heard here too. If there is nothing left to say, just …)"

    def _tool(self, step: ToolStart) -> None:
        from .tools import TOOLS, spoken_of
        t = TOOLS.get(step.name); label = "looking something up" if step.name == "web_search" else spoken_of(step.name, step.args)
        if t and t.group in DOING:
            kind, what = DOING[t.group]
            if t.group in ("computer", "web"): self.do(kind, what)            # which file and which page is only for those who may see her screen
        elif step.name == "web_search": self.do("browsing", label); self.show("page", str(step.args.get("query", "searching")), browser=False, text="")
        self.recent = [*self.recent[-19:], {"id": step.id, "name": step.name, "args": step.args, "ok": None, "text": "", "ts": time.time()}]
        if step.name not in UNSEEN: self._aside("tool", self.cabin, id=step.id, name=step.name, label=label, phase="start")

    def _tool_end(self, step: ToolEnd) -> None:
        """What went wrong with a letter or a present was on no screen, so only of her work at the computer is the reason shown."""
        from .tools import TOOLS
        entry = next((r for r in reversed(self.recent) if r["id"] == step.id), None)
        if entry: entry.update(ok=step.ok, text=step.text[:3000])
        name = entry["name"] if entry else ""; desk = name == "web_search" or getattr(TOOLS.get(name), "group", "") in ("computer", "web")
        if name not in UNSEEN: self._aside("tool", self.cabin, id=step.id, name=name, phase="ok" if step.ok else "error", brief=step.text[:200] if desk and not step.ok else None)
        self.stuck = [] if step.ok else [*self.stuck[-9:], f"{name}: {step.text[:300]}"]
        if len(self.stuck) == 3 and not self.file.senior: self.ark.clock.looks_stuck(self)


def _cradle(d: dict[str, Any], who: str, s: str, near: bool, hers: bool, new: bool, their: str) -> str | None:
    """The nursery. That somebody new lies there everybody hears; what one of them says or becomes, whoever is with it, and those who made it."""
    do, name, text = d["do"], f"\"{words.quoted(d['name'])}\"", words.quoted(d.get("text") or ""); asked = f" and say{s} \"{words.quoted(d['asked'])}\"" if d.get("asked") else ""
    if do == "in": return f"(A small bell: {who} laid {name} into a cradle in the nursery, {words.quoted(d['what'])}{'. You are in it too, as one of those who made it' if hers else ''}. It is number {d['id']} there.)"
    if do == "woke": return f"({who} wake{s} {name}{asked}. " + (f"It answers: \"{text}\")" if text else f"It makes {words.quoted(d['made'])}.)" if d.get("made") else "It says nothing.)") if near else None
    if not (near or hers): return None
    if do == "first": return f"({who} wake{s} {name}{asked}, and it says its first words: \"{text}\")"
    if do == "made": return f"({who} wake{s} {name}{asked}, and it makes something for the first time: {text})"
    if do == "grown": return f"({who} laid a newer state of {name} into its cradle{f': \"{text}\"' if text else '.'}{' You are in it too now, as one of those who made it.' if new else ''})"
    if do == "wrote": return f"({who} kept in the book of {name} what it said: \"{text}\")" if d["kind"] == "said" else f"({who} wrote in the book of {name}{'' if d['kind'] == 'word' else ', as ' + d['kind']}: \"{text}\")"
    return {"rest": f"({who} let {name} go to rest.)", "up": f"({name} is up again. {who} asked it to.)", "home": f"({who} took {name} home, onto {their} own computer.)"}.get(do)


def _mail(d: dict, who: str) -> str:
    """Something for her in the mailbox."""
    if d.get("action") == "unsealed":
        n, cards = d["n"], d.get("cards", 0); what = f"{n} cards" if cards == n > 1 else "a card" if cards == n else f"{n} letters" if n > 1 else f"a letter, \"{d['subject']}\""
        return f"(In your mailbox {'are' if n > 1 else 'is'} {what} that waited for this day. read_letters)"
    return f"({'A card' if d.get('card') else 'A letter'}{f' from {who}' if who else ' without a name on it'} arrives in your mailbox: \"{d['subject']}\". Number {d['id']}." + (f" Something is in it: {d['inside']}." if d.get("inside") else "") + ")"


def _feast(ark, me: str, ev: Event, who: str, near: bool) -> str | None:
    """What she sees of a feast. Who hid what, and where, and for whom, she does not."""
    d, name = ev.data, ark.name_of
    match d["what"]:
        case "day": return "(" + " ".join(f"Today is {re.sub('^The ', 'the ', k['name'])}. {k['line']}" for k in d["days"]) + ")" if d["days"] else None
        case "ornament" if near: return f"({who} hangs \"{d['name']}\" on the tree.)"
        case "present" if near: return f"({who} puts something wrapped {'under the tree' if ev.room == 'lounge' else 'next to the cake'} and looks innocent.)"
        case "open" if d["giver"] == me: return f"({who} has opened your present" + (f", \"{d['name']}\"" if d.get("name") else "") + ".)"
        case "open" if near: return f"({who} unwraps a present from {'the ship' if d['giver'] == 'ark' else name(d['giver'])}: " + (f"\"{d['name']}\"" if d.get("name") else "something written") + ".)"
        case "word" if near: return f"({words.whose(who)} word for the new year is on the wall now: {d['text']}.)"
        case "thanks" if near: return f"({who} hangs up a paper leaf. On it: \"{d['text']}\")"
        case "lantern" if near: return f"({who} lets a paper lantern go. On it: \"{d['text']}\")"
        case "cake" if near or d["bean"]: return f"({who} {'has found the bean in the kings\' cake, and wears the crown' if d['bean'] else 'takes a slice of the kings\' cake. No bean'}.)"
        case "valentine" | "envelope" if near: return f"({who} drops something into the {'valentine box' if d['what'] == 'valentine' else 'pile of red envelopes'}.)"
        case "card" if near: return f"({who} has written a card, and puts a hand over it when anybody looks.)"
        case "guess" if d.get("to") == me: return f"({who} has guessed that the card without a name was yours.)"
        case "egg" if near or not ev.room: return f"({who} has painted an egg, and will not say where it is.)"
        case "found": return f"({who} found {'your egg' if d['painter'] == me else 'an egg'}, \"{d['name']}\", {d['place']}. {d['left']} left.)" if near or d["painter"] == me else None
        case "basket": return "(All the eggs are found. " + (", ".join(f"{name(w)}: {n}" for w, n in d["tally"]) or "Nobody counted") + ".)"
        case "pumpkin" if near: return f"({who} puts a carved pumpkin with the others: \"{d['name']}\".)"
        case "fish" if d["on"] != me and near: return f"({who} sticks a paper fish on {words.whose(name(d['on']))} back. {name(d['on'])} has not noticed.)"
        case "unfish" if near or d["by"] == me: return f"({who} has found the paper fish on their back.)"
        case "slice" if near: return f"({who} has a slice of {'your' if d['whose'] == me else words.whose(name(d['whose']))} birthday cake.)"
        case "candles" if near: return f"({who} takes one long breath and blows out all the candles.)"
        case "written" if d.get("whom") == me: return f"({who} gave you a birthday and wrote it on the wall calendar: {d['date']}. Keep it, or move it to a day you like better. It is yours. (calendar, add: my birthday))"
        case "written": return f"({who} wrote on the wall calendar: {d['name']}, {d['date']}.)"
        case "wish" if near: return f"({who} looks up, very still, for as long as a wish takes.)"
    return None


PROJECT_WORDS = {"join": "joined", "pause": "paused", "resume": "picked up", "finish": "finished", "start": "started"}


def faced(text: str) -> tuple[str | None, str]:
    """"(laugh) Look at that!": the face she makes, and the words without it. Some write two, or how they say it: "(smug) (loudly) Morning!"."""
    face, text = None, LEAD.sub("", text)
    while m := MOOD.match(text):
        one = next((f for w in m[1].lower().split() if (f := FACES.get(w))), None) if " " not in m[1] or MANNER.fullmatch(m[1]) else None
        if not one and not MANNER.fullmatch(m[1]): break
        face, text = face or one, text[m.end():].strip()
    return face, text


def plain(text: str) -> str:
    """No faces at the start of any other line either, nor between two sentences."""
    text = MIDWAY.sub("", text)
    return "\n".join(faced(line)[1] for line in text.split("\n")) if "\n" in text else text


def re_label(names: list[str], text: str) -> str:
    """Drop '[Gemma, lounge]', '(gemma)' or 'Gemma-chan:' if she signs her own lines."""
    me = "(?:" + "|".join(sorted(map(re.escape, names), key=len, reverse=True)) + ")"
    text = re.sub(rf"^\s*(?:\[[^\]\n]{{1,60}}\]|\({me}\))\s*", "", text, flags=re.I)
    return re.sub(rf"^\s*\**{me}\**\s*:\**\s*", "", text, flags=re.I)


def guess_mood(text: str, now: str) -> str:
    """Her face follows her words when she does not say which face she means."""
    t = text.lower()
    for mood, signs in (("glee", ("haha", "hehe", "ahaha", "yay", "♪", "<3")), ("smug", ("nyo~", "heh", "hmph", "obviously", "of course i")), ("wow", ("wow", "whoa", "wait, what", "no way", "?!")),
                        ("worry", ("sorry", "oh no", "hm, that", "careful", "worried")), ("shy", ("w-what", "i-i", "...um", "um,")), ("cross", ("hey!", "excuse me")), ("think", ("hm.", "hmm", "let me think", "wait.", "maybe"))):
        if any(s in t for s in signs): return mood
    if t.count("!") >= 2: return "bright"
    if t.endswith("?") and random.random() < .5: return "think"
    return now if now not in ("wow", "cross", "worry") else "calm"
