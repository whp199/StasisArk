"""Looking for something in the logbook: it finds what stands on its pages, and nothing else."""

import json
import time

from aboard import ship
from stasisark import logbook, web
from test_ship import awake
from test_web import door

found = lambda ark, *a, **k: [e["data"].get("text") or e["data"].get("title") or e["data"].get("subject") or e["type"] for e in logbook.find(ark, *a, **k)["events"]]


async def test_words_people_rooms_and_kinds(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "claude", "gemma"); say = lambda who, room, text, **k: ark.bus.emit("say", who, room, text=text, **k)
        say("claude", "lounge", "The lighthouse blinks twice."); say("gemma", "garden", "A LIGHTHOUSE for snails, 100% real"); say("captain", "lounge", "Who wants tea?"); ark.bus.emit("act", "gemma", "lounge", text="draws a lighthouse on the window"); ark.bus.emit("letter", "claude", "lounge", id=1, to="captain", subject="The Élan of lighthouses")
        w = ark.store.insert("works", ts=time.time(), who="gemma", title="Lighthouse keeper", kind="page", entry="index.html"); ark.works.list = lambda *a, **k: [{"id": w, "title": "Lighthouse keeper", "thumb": None, "ts": 1}]; ark.bus.emit("work", "gemma", "gallery", id=w, title="Lighthouse keeper", kind="page"); ark.bus.emit("guest", "claude", "gallery", work=w, loved="the little door")
        assert found(ark, "lighthouse") == ["Lighthouse keeper", "Lighthouse keeper", "The Élan of lighthouses", "draws a lighthouse on the window", "A LIGHTHOUSE for snails, 100% real", "The lighthouse blinks twice."], "the newest first, large or small, and a guestbook by the piece it lies under"
        assert found(ark, "lighthouse", who="gemma", kind="said") == ["draws a lighthouse on the window", "A LIGHTHOUSE for snails, 100% real"] and found(ark, "lighthouse", room="garden") == ["A LIGHTHOUSE for snails, 100% real"]
        assert found(ark, "twice lighthouse") == found(ark, '"blinks twice"') == ["The lighthouse blinks twice."] and not found(ark, '"twice blinks"') and found(ark, "élan") == ["The Élan of lighthouses"], "all of the words, or several in a row"
        assert found(ark, "100%") == ["A LIGHTHOUSE for snails, 100% real"] and not found(ark, "1_0%") and not found(ark, '"') == bool(found(ark)) and found(ark, who="captain") == ["Who wants tea?"]
        assert [e["type"] for e in logbook.find(ark, room="gallery")["events"]] == ["guest", "work"] and found(ark, "lighthouse", days=1) and (await web.search_log(ark, words="tea"))["events"][0]["day"] == time.strftime("%Y-%m-%d")


async def test_as_far_back_as_one_likes(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "claude")
        for n in range(120): ark.bus.emit("say", "claude", "lounge", text=f"star {n}")
        ark.store.db.execute("update events set ts=ts-40*86400 where type='say' and id<=(select min(id)+9 from events where type='say')")
        one = logbook.find(ark, "star"); two = logbook.find(ark, "star", before=one["events"][-1]["id"]); three = logbook.find(ark, "star", before=two["events"][-1]["id"])
        assert [len(x["events"]) for x in (one, two, three)] == [50, 50, 20] and [x["more"] for x in (one, two, three)] == [True, True, False] and one["events"][0]["data"]["text"] == "star 119" and three["events"][-1]["data"]["text"] == "star 0"
        assert len(logbook.find(ark, "star", days=31, before=two["events"][-1]["id"])["events"]) == 10 and three["events"][-1]["day"] < one["events"][0]["day"]


async def test_nothing_that_the_pages_do_not_tell(tmp_path, monkeypatch):
    """Whatever the captain has not heard is not found either, not even that it is there."""
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "claude", "gemma"); e = ark.bus.emit
        e("say", "claude", "cabin:claude", text="HUSH behind the door", behind=True); e("say", "claude", "chapel", text="HUSH a prayer"); e("letter", "claude", "lounge", id=1, to="gemma", subject="HUSH for Gemma"); e("gift", "claude", "lounge", to="gemma", name="HUSH a scarf", note="HUSH warm")
        e("feast", "claude", "lounge", what="open", giver="gemma", text="HUSH in the present"); e("feast", "claude", "lounge", what="guess", right=True, name="HUSH"); e("note", "claude", "galley", id=1, text="HUSH taken down", off=True); e("mutter", "claude", "lounge", text="HUSH a thought"); e("diary", "claude", None, text="HUSH")
        assert found(ark, "HUSH") == [], "not a word of it"; every = json.dumps(logbook.find(ark)["events"]); assert "door" not in every and "prayer" not in every and "scarf" not in every and "gift" in every, "that something was given is no secret"
        assert not found(ark, "HUSH", who="claude") and not found(ark, room="chapel") and not found(ark, room="cabin:claude")


async def test_from_the_page(tmp_path, monkeypatch):
    """As its buttons send it: whatever the captain has left open is empty, and the captain can be looked for, too."""
    async with door(tmp_path, monkeypatch, chatter=0) as (ark, press, get):
        await awake(ark, "claude"); ark.bus.emit("say", "claude", "lounge", text="A lighthouse."); ark.bus.emit("say", "captain", "lounge", text="Which lighthouse?"); q = {"words": "", "by": "", "room": "", "kind": "", "days": 0, "before": 0}
        for more, n in (({"words": "lighthouse"}, 2), ({"by": "captain"}, 1), ({"by": "claude", "room": "lounge", "kind": "said", "days": 7}, 1), ({"words": "lighthouse", "kind": "letters"}, 0)):
            status, r = await press("search_log", **{**q, **more}); assert status == 200 and len(r["result"]["events"]) == n, more
