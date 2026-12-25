"""The ship's library: every source against replies saved on 2026-12-23, and the one way out against a server of our own."""

from __future__ import annotations

import asyncio
import base64
import gzip
import json
import os
import subprocess
import time
from contextlib import asynccontextmanager
from pathlib import Path

import aiohttp
import pytest
from aiohttp import web

from stasisark.feeds import Closed, FeedError, Feeds, Item, archive, net, page, pictures, rss, youtube
from stasisark.feeds.net import Net, Reply, address, outside
from stasisark.feeds.run import Ran
from stasisark.feeds.words import clock, count, plain, read_page, tidy, unmarked, when

DATA = Path(__file__).parent / "data" / "feeds"
TYPES = {".json": "application/json", ".xml": "application/rss+xml", ".html": "text/html", ".vtt": "text/vtt", ".srt": "text/plain"}
live = pytest.mark.skipif(not os.environ.get("ARK_LIVE"), reason="asks real sites; set ARK_LIVE=1")


def saved(name: str) -> bytes: return (DATA / name).read_bytes()


class Saved:
    """The internet as a list: (part of an address, what is there: a saved file, bytes, or an error). Asking for anything else is a mistake.
    Like the real one it sends no more than was asked for."""

    def __init__(self, *pages): self.pages, self.asked = pages, []

    async def __call__(self, link, limit, seconds, cut, accept, old):
        self.asked.append(link)
        for part, answer in self.pages:
            if part not in link: continue
            if isinstance(answer, Exception): raise answer
            if isinstance(answer, bytes): answer = ("image/jpeg", answer)
            kind, data = answer if isinstance(answer, tuple) else (TYPES[Path(answer).suffix], saved(answer))
            if len(data) > limit and not cut: raise FeedError("That is too big for the ship to read.")
            return Reply(link, kind, data[:limit], cut=len(data) > limit)
        raise AssertionError(f"nobody should ask for {link}")


@pytest.fixture
def feeds(ark): return Feeds(ark)


def offline(feeds: Feeds, *pages) -> Saved:
    feeds.net._fetch = s = Saved(*pages)
    return s


# ---- every source -------------------------------------------------------------
async def test_hacker_news(feeds):
    s = offline(feeds, ("/search?tags=front_page&hitsPerPage=5", "hn_front.json"), ("/items/4101", "hn_item.json"), ("keeper.example.org", "page.html"))
    a, b = await feeds.fetch("hackernews", "", 5)
    assert (a.title, a.by, a.url, a.score) == ("A lighthouse keeper’s guide to small computers", "tinker_tess", "https://keeper.example.org/guide", "312 points, 84 comments")
    assert b.url == b.extra["talk"] == "https://news.ycombinator.com/item?id=4102" and b.text == "I fixed a toaster.\nWhat about you?" and b.score == "57 points, 1 comment"
    whole = await feeds.expand(a)
    assert "one hundred and ninety-six steps" in whole.text                     # the linked page came along
    assert whole.replies == [("gull", 'I like the lamp part. "Never let it go out".'), ("↳ tern", "So do I."), ("↳ gull", "And the stairs?"), ("↳ auk", "One more answer."),       # the fourth answer is left out
                             ("↳ puffin", "I answered something that is gone."), ("plover", "Two\n\nparagraphs, and a link.")]
    assert (await feeds.resolve("https://news.ycombinator.com/item?id=4101")).id == "4101" and len(s.asked) == 3


async def test_lobsters(feeds):
    offline(feeds, ("lobste.rs/hottest.json", "lobsters_hot.json"), ("/s/aaa111.json", "lobsters_story.json"), ("pens.example.org", Closed("pens.example.org does not let the ship read that.", 403)), ("/t/knitting.json", FeedError("gone", 404)))
    a, b = await feeds.fetch("lobsters")
    assert (a.title, a.score, a.extra["tags"]) == ("Drawing with a 1983 terminal", "37 points, 3 comments", ["art", "retrocomputing"]) and b.text == "Tell us."
    whole = await feeds.expand(a)
    assert [w for w, _ in whole.replies] == ["nib", "↳ inkwell", "blot"] and whole.replies[0][1] == "Lovely. See the manual." and "does not let the ship read that" in whole.extra["note"]
    with pytest.raises(FeedError, match="no tag called “knitting”.*art, science"): await feeds.fetch("lobsters", "knitting")


async def test_lemmy(feeds):
    s = offline(feeds, ("community_name=superbowl%40lemmy.world", "lemmy_list.json"), ("post?id=501", "lemmy_post.json"), ("comment/list?post_id=501", "lemmy_comments.json"))
    owl, heads, off = await feeds.fetch("lemmy", "!superbowl@lemmy.world")                                 # the pinned rules and the adult post are not here
    assert owl.image.endswith("owl.webp") and owl.url == "https://lemmy.world/post/501" and owl.text == "It sat there for an **hour**. More" and owl.extra["alt"].startswith("A small brown owl")
    assert heads.url == "https://birds.example.org/heads" and off.video == "https://pics.example.org/off.mp4" and off.score == "-3 points, 1 comment"
    whole = await feeds.expand(owl)
    assert whole.replies == [("wren", "What a face."), ("↳ heron", "It did, twice."), ("↳ wren", "Ha!"), ("robin", "Did it blink?")]      # answers follow what they answer
    assert (await feeds.resolve("https://lemmy.world/post/501")).id == "lemmy.world/501" and len(s.asked) == 3


async def test_bluesky(feeds):
    offline(feeds, ("getFeed?feed=at%3A%2F%2F", "bluesky_feed.json"), ("getPostThread?uri=at%3A%2F%2F", "bluesky_thread.json"), ("searchActorsTypeahead?q=pond", "bluesky_names.json"))
    a, b, c = await feeds.fetch("bluesky")
    assert (a.title, a.by, a.url) == ("First ice this morning. Nobody walked on it.", "Mallard", "https://bsky.app/profile/mallard.example.org/post/3aaa") and a.extra["alt"] == "A pond with thin ice" and a.image.endswith("a@jpeg")
    assert "When is ice thick enough?" in b.text and b.extra["link"] == "https://ponds.example.org/ice" and c.image == a.image and c.title == "A post by mallard.example.org"
    assert (await feeds.expand(a)).replies == [("teal.example.org", "Good idea."), ("↳ mallard.example.org", "The ducks did.")]                 # the blocked and the adult one are not here
    with pytest.raises(FeedError, match="does not let programs search.*ponds.example.org \\(The Pond Society\\)"): await feeds.fetch("bluesky", "pond")


async def test_mastodon(feeds):
    s = offline(feeds, ("/timelines/tag/lighthouse", "mastodon_tag.json"), ("/context", "mastodon_context.json"), ("/api/v1/statuses/117000000000000001", "mastodon_status.json"))
    a, = await feeds.fetch("mastodon", "#lighthouse")
    assert a.text == "The light at the point, #lighthouse\n\nIt still works." and a.extra == {"alt": "A white lighthouse in fog"} and a.score == "9 stars, 2 replies"
    assert (await feeds.expand(a)).replies == [("tide@sea.example.org", "How old is it?"), ("↳ beacon@coast.example.org", "1891.")]
    there = await feeds.resolve("https://coast.example.org/@beacon/117000000000000001")                                              # any server, known by the shape of its links
    assert there.source == "mastodon" and there.id == "coast.example.org/117000000000000001" and s.asked[-1].startswith("https://coast.example.org/api/")


async def test_wikipedia(feeds, monkeypatch):
    s = offline(feeds, ("page/random/summary", "wiki_summary.json"), ("onthisday/selected/12/23", "wiki_today.json"), ("search/page?q=paper+lantern", "wiki_search.json"), ("de.wikipedia.org/api/rest_v1/page/summary/Lampion_%28Papier%29", "wiki_summary.json"),
                ("page/summary/Paper_lantern", "wiki_summary.json"), ("prop=extracts", "wiki_extract.json"))
    a, = await feeds.fetch("wikipedia")
    assert (a.id, a.title, a.url) == ("en:Paper lantern", "Paper lantern", "https://en.wikipedia.org/wiki/Paper_lantern") and a.text.startswith("A paper lantern is")
    monkeypatch.setattr("stasisark.feeds.wonders.time.strftime", lambda f: "12/23")
    assert all(i.title.split(":")[0].isdigit() for i in await feeds.fetch("wikipedia", "today"))
    assert (await feeds.fetch("wikipedia", "paper lantern"))[0].image.startswith("https://")                                     # they send "//thumb..."
    assert len((await feeds.expand(a)).text) > 5 * len(a.text)
    assert (await feeds.resolve("https://de.m.wikipedia.org/wiki/Lampion_(Papier)#Geschichte")).id.startswith("de:") and "prop=extracts" in s.asked[-1]


async def test_arxiv(feeds):
    s = offline(feeds, ("export.arxiv.org/api/query", "arxiv.xml"), ("arxiv.org/html/2612.00001v2", FeedError("gone", 404)))
    p, = await feeds.fetch("arxiv", "jellyfish strength")
    assert (p.id, p.title, p.by, p.url) == ("2612.00001v2", "How a jellyfish saves its strength", "A. Medusa and B. Polyp", "https://arxiv.org/abs/2612.00001v2") and "all%3Ajellyfish+AND+all%3Astrength" in s.asked[0]
    assert "Only the short version" in (await feeds.expand(p)).extra["note"]
    assert (await feeds.resolve("https://arxiv.org/pdf/2612.00001v2")).id == p.id and "id_list=2612.00001v2" in s.asked[-1]


async def test_nasa(feeds):
    offline(feeds, ("apod-basic", "apod.xml"))
    a, b = await feeds.fetch("nasa")
    assert a.text == "What is at the center of this supernova remnant? A missing, faint corpse?" and a.by == "A. Stargazer" and a.extra["alt"].startswith("Clumps") and b.image == ""      # no "Explanation:", no tomorrow; some days it is a film
    assert a.image == "https://assets.science.nasa.gov/dynamicimage/assets/science/cds/apod/apod/2026/december/SNR_G1562_57.png?w=960&h=960&fit=clip"
    assert [i.title for i in await feeds.fetch("nasa", "gaia")] == ["Stars Dance and Sing with Gaia"]
    with pytest.raises(FeedError, match="None of the last 2 pictures of the day is about “cheese”"): await feeds.fetch("nasa", "cheese")


async def test_museum_and_radio(feeds):
    offline(feeds, ("clevelandart.org/api/artworks/?has_image=1&cc0=1&limit=2&skip=", "museum.json"), ("stations/search?order=clickcount&reverse=true&hidebroken=true&limit=10&tag=jazz", "radio.json"))
    a, b = await feeds.fetch("museum", "", 2)
    assert a.image.startswith("https://openaccess-cdn.clevelandart.org/") and a.url.startswith("https://clevelandart.org/art/") and a.title and a.text and a.by
    s, = await feeds.fetch("radio", "Jazz", 2)                                          # the other one is a format browsers cannot play
    assert (s.title, s.by, s.extra["sound"], s.image, s.score) == ("Harbour Jazz", "Norway", "https://harbour.example.org/live.mp3", "", "128 kbps, 41 votes")


async def test_4chan_and_its_rules(feeds):
    s = offline(feeds, ("/boards.json", "chan_boards.json"), ("/po/catalog.json", "chan_catalog.json"), ("/b/catalog.json", "chan_catalog.json"), ("/po/thread/101.json", "chan_thread.json"), ("/po/thread/9.json", FeedError("x", 404)))
    cranes, lantern = await feeds.fetch("4chan", "/po/")                                # the pinned thread and the one with a slur are not here
    assert (cranes.title, cranes.url, cranes.score) == ("Paper cranes & co", "https://boards.4chan.org/po/thread/101", "3 replies, 1 picture") and cranes.text == "My first [spoiler]crooked[/spoiler] crane\n>be kind\nIt took an hour."
    assert cranes.extra["veiled"] is True and cranes.image == "https://i.4cdn.org/po/1797940800000101s.jpg" and cranes.extra["from"] == "4chan /po/"
    assert [i.id for i in await feeds.fetch("4chan", "po LANTERN")] == ["po/103"] and ">>104" in lantern.text
    whole = await feeds.expand(cranes)
    assert whole.replies == [("Anonymous 110", ">>101\nIt has character."), ("Folder 111", "[only a picture]")] and whole.extra["note"] == "1 reply left out for slurs or crude talk." and whole.extra["veiled"]
    assert (await feeds.resolve("https://boards.4channel.org/po/thread/101/paper-cranes#p110")).id == "po/101"
    assert (await feeds.resolve("https://i.4cdn.org/po/1797940800000101.jpg")).extra["veiled"] and "Papercraft" in (await feeds.resolve("https://boards.4chan.org/po/")).title
    with pytest.raises(FeedError, match="/b/ is not marked worksafe"): await feeds.fetch("4chan", "b")
    with pytest.raises(FeedError, match="/b/ is not marked worksafe"): await feeds.resolve("https://boards.4chan.org/b/thread/1")
    with pytest.raises(FeedError, match="no board /nope/.*po \\("): await feeds.fetch("4chan", "nope")
    with pytest.raises(FeedError, match="That thread is gone"): await feeds.resolve("https://boards.4chan.org/po/thread/9")
    feeds.net.settings["boards"] = ["b"]                                                # the captain's word in ark.toml
    assert len(await feeds.fetch("4chan", "b")) == 2 and not any("sys.4chan.org" in a for a in s.asked)


async def test_feeds_of_every_kind(feeds):
    offline(feeds, ("nasa.tumblr.com/rss", "tumblr.xml"), ("horns.example.org/feed", "podcast.xml"), ("/feed.xml", "tumblr.xml"), ("notes.example.org", "page.html"), ("nobody.tumblr.com", FeedError("x", 404)), ("836716196088905728", "page.html"))
    a, = await feeds.fetch("tumblr", "nasa")
    assert a.by == "NASA" and a.image == "https://64.media.tumblr.com/a/s640x960/b.jpg?x=1&y=2" and "[picture: A spiral of stars]" in a.text and time.strftime("%Y-%m-%d", time.gmtime(a.when)) == "2026-12-22"
    whole = await feeds.expand(a)
    assert "one hundred and ninety-six steps" in whole.text and (whole.source, whole.id, whole.title) == (a.source, a.id, a.title)              # the page had more to say; it is still the same post
    p, = await feeds.fetch("rss", "horns.example.org/feed")                             # Latin-1, &nbsp;, a lonely & and a relative link: all of that happens
    assert p.title == "Episode 7: The café at the end of the pier" and p.extra == {"sound": "https://horns.example.org/7.mp3", "site": "Fog & Horns"} and p.url == "https://horns.example.org/episodes/7" and p.text == "We talk to a gull."
    assert (await feeds.fetch("rss", "https://notes.example.org/"))[0].title == a.title                                                         # a page that names its feed is enough
    with pytest.raises(FeedError, match="no blog called nobody"): await feeds.fetch("tumblr", "@nobody")
    with pytest.raises(FeedError, match="one blog at a time"): await feeds.fetch("tumblr", "two words")


async def test_archive_films(feeds):
    s = offline(feeds, ("advancedsearch.php", "archive_search.json"), ("/metadata/DuckandC1951", "archive_film.json"), ("/metadata/nothing", "museum.json"))
    a, = await feeds.fetch("archive", "turtle (sex)", 5)
    assert a.id == "DuckandC1951" and "called Bert hides" in a.text and "collection%3A%28prelinger" in s.asked[0] and "NOT+title%3A%28sex" in s.asked[0] and "%22turtle%22+AND+%22sex%22" in s.asked[0]      # words cannot open the brackets
    f = await feeds.expand(a)
    assert f.video == "https://archive.org/download/DuckandC1951/DuckandC1951.ia.mp4"                       # not the MPEG4 one, which browsers play without a picture
    assert f.extra["shape"] == 1.333 and f.extra["seconds"] == 554.99 and f.score == "9:14"                 # stored as 368x480; its neighbour knows better
    assert f.extra["captions"].endswith("DuckandC1951.asr.vtt") and f.extra["writer"] == "machine" and f.replies == [("chalkboard", "I remember the turtle\nWe watched this at school. I hid under the table.")]
    assert (await feeds.resolve("https://archive.org/details/DuckandC1951")).video == f.video
    with pytest.raises(FeedError, match="nothing under that name"): await feeds.resolve("https://archive.org/details/nothing")


def test_caption_files():
    vtt = archive.cues(saved("archive.vtt").decode())
    assert vtt[0] == (0.001, 7.001, "Dump, dump, diddle, dump, dump, diddle, dump, dump, diddle, dump, dump.") and vtt[1][2].startswith("There was a turtle")
    srt = archive.cues(saved("archive.srt").decode())
    assert srt == [(0.9, 7.76, "There was a turtle by the name of Bert, and the turtle was very alert."), (8.0, 14.0, "When danger threatened him"), (3723.5, 3724.0, "The end.")]
    person, machine = (youtube.cues(json.loads(saved(f"yt_captions{x}.json"))) for x in ("", "_machine"))
    assert person[0] == (1.334, 3.303, "[Derrol Nail] RS-25 engines lit.") and machine[0][2].startswith("RS-25 engines lit. 4 3 2")
    assert all(a[1] <= b[0] for a, b in zip(machine, machine[1:]))                                            # the machine's lines overlap until they are cut


# ---- YouTube, with a pretend yt-dlp ---------------------------------------------
@pytest.fixture
def yt(monkeypatch):
    """What yt-dlp was asked, and what it answers."""
    said = {"asked": [], "answer": Ran(0, saved("yt_film.json"), "")}
    async def run(*args, **how):
        said["asked"].append(args)
        return Ran(0, saved("yt_search.json"), "") if "--flat-playlist" in args else said["answer"]
    monkeypatch.setattr(youtube, "run", run); monkeypatch.setattr(youtube, "have", lambda p: True)
    monkeypatch.setitem(net.GAPS, "yt-dlp", 0)
    return said


async def test_youtube(feeds, yt):
    a, live_one = await feeds.fetch("youtube", "otters; rm -rf ~")
    assert yt["asked"][0][-2:] == ("--", "ytsearch12:otters; rm -rf ~") and "--ignore-config" in yt["asked"][0] and not any("cookie" in x for x in yt["asked"][0])
    assert (a.title, a.by, a.score, a.url) == ("Otters at the aquarium", "Quiet Water", "1:23, 12,034 views", "https://www.youtube.com/watch?v=AAAAAAAAAA1") and live_one.score == "live now"
    await feeds.fetch("youtube", "@QuietWater", 3)
    assert yt["asked"][1][-1] == "https://www.youtube.com/@QuietWater/videos" and "3" in yt["asked"][1]
    f = await feeds.expand(Item("youtube", "blvm-NcYuoA", "?"))
    assert f.title == "NASA: Best of 2026" and f.score.startswith("2:24, ") and f.replies == [("@skywatcher", "The launch gives me shivers.")] and f.extra["chapters"] == [(60, "To the Moon")]
    yt["answer"] = Ran(1, b"", "ERROR: [youtube] x: Sign in to confirm you’re not a bot. Use --cookies-from-browser")
    with pytest.raises(Closed, match="wants to see a person"): await feeds.expand(Item("youtube", "AAAAAAAAAA1", "?"))


@pytest.mark.parametrize("link, id, at", [("https://www.youtube.com/watch?v=blvm-NcYuoA&list=x", "blvm-NcYuoA", None), ("https://youtu.be/blvm-NcYuoA?si=abc&t=1m23s", "blvm-NcYuoA", 83), ("youtube.com/shorts/blvm-NcYuoA", "blvm-NcYuoA", None),
                                          ("https://m.youtube.com/live/blvm-NcYuoA?start=5", "blvm-NcYuoA", 5), ("http://www.youtube-nocookie.com/embed/blvm-NcYuoA", "blvm-NcYuoA", None)])
async def test_every_way_to_link_a_film(feeds, link, id, at):
    feeds.net._fetch = lambda link, *a: _answer(Reply(link, "application/json", b'{"title": "NASA: Best of 2026", "author_name": "NASA"}'))
    i = await feeds.resolve(link)
    assert (i.source, i.id, i.title, i.extra.get("at")) == ("youtube", id, "NASA: Best of 2026", at)


async def _answer(x): return x


async def test_a_film_that_may_not_play_here(feeds):
    offline(feeds, ("oembed", Closed("no", 401)))
    i = await feeds.resolve("https://www.youtube.com/watch?v=blvm-NcYuoA")
    assert i.extra["embed"] is False and "private" in i.extra["note"]
    assert youtube.track({"language": "de", "subtitles": {"live_chat": [{}], "fr": [{"ext": "json3", "url": "fr"}], "en": [{"ext": "json3", "url": "en"}], "de-DE": [{"ext": "vtt", "url": "v"}, {"ext": "json3", "url": "de"}]}, "heard": {}}) == ("de", "person")
    assert youtube.track({"language": "en", "subtitles": {}, "heard": {"es-orig": [{"ext": "json3", "url": "es"}], "en-orig": [{"ext": "json3", "url": "en"}]}}) == ("en", "machine")


# ---- closed doors, and things that are pasted --------------------------------------
async def test_reddit_and_instagram_are_left_alone(feeds):
    s = offline(feeds)
    for source in ("reddit", "instagram"):
        assert next(x for x in feeds.sources() if x["id"] == source)["ok"] is False
        with pytest.raises(Closed, match="captain opens"): await feeds.fetch(source, "cats")
    r = await feeds.resolve("https://www.reddit.com/r/aww/comments/1abcde/my_cat_opens_doors/?utm_source=share")
    assert (r.title, r.by, r.id) == ("my cat opens doors", "r/aww", "1abcde") and r.extra["only_link"] and "only what the link itself says" in r.extra["note"] and r.extra["frame"].startswith("https://embed.reddit.com/r/aww/comments/1abcde/")
    assert (await feeds.resolve("https://redd.it/1abcde")).title == "Something from Reddit"
    g = await feeds.resolve("https://www.instagram.com/some.one/reel/C1a2b3c4d5E/")
    assert (g.title, g.by, g.id) == ("A reel on Instagram", "@some.one", "C1a2b3c4d5E") and g.extra["only_link"]
    assert s.asked == []                                                                                    # nothing at all was sent to them


async def test_whatever_is_pasted(feeds, ark):
    s = offline(feeds, ("notes.example.org/lamp", "page.html"), ("walled.example.org", Closed("walled.example.org does not let the ship read that.", 403)))
    page = await feeds.resolve("look at this: https://notes.example.org/lamp.")                             # the full stop is not part of the link
    assert s.asked == ["https://notes.example.org/lamp"] and page.title == "The lamp room" and page.by == "M. Keeper" and page.image == "https://notes.example.org/pictures/lamp.jpg" and page.extra["rss"] == "https://notes.example.org/feed.xml"
    shut = await feeds.resolve("https://walled.example.org/2026/12/the-last-lamp_lighter.html")
    assert shut.title == "the last lamp lighter" and shut.extra["only_link"] and "does not let the ship read" in shut.extra["note"] and shut.text == ""
    offline(feeds, ("clips/harbour.webm", ("video/webm", b"film")), ("clips/0042.png", ("image/png", b"picture")), ("a-song.mp3", ("audio/mpeg", b"song")), ("tides.pdf", ("application/pdf", b"%PDF")), ("data.json", ("application/json", b'{"tide": [1, 2]}')), ("tool.zip", ("application/zip", b"PK")))
    film, still, song, paper, data = [await feeds.resolve(f"https://notes.example.org/old-clips/{x}") for x in ("clips/harbour.webm", "clips/0042.png", "a-song.mp3", "tides.pdf", "data.json")]
    assert (film.title, film.video) == ("harbour", film.url) and (still.title, still.image) == ("A link to notes.example.org", still.url) and (song.title, song.extra["sound"]) == ("a song", song.url)
    assert paper.title == "tides" and "PDF" in paper.extra["note"] and data.text == '{\n"tide": [\n1,\n2\n]\n}'
    with pytest.raises(FeedError, match="sent a file .application/zip., not something to read"): await feeds.resolve("https://notes.example.org/tool.zip")
    words = "I saw a comment today:\n\nThe sea was flat. " + "It was quiet. " * 30 + "https://www.reddit.com/r/sea/"
    w = await feeds.resolve(words)
    assert w.source == "pasted" and w.title == "I saw a comment today:" and w.text.startswith("I saw") and w.url == "https://www.reddit.com/r/sea/" and "did not look anything up" in w.extra["note"]
    p = await feeds.resolve("data:image/png;base64," + base64.b64encode(picture(900, 300)).decode())
    copy = await feeds.cached(p.image)
    assert p.image.startswith("/cache/pictures/") and copy.parent == ark.paths.cache / "pictures" and pictures.look(copy.read_bytes()) == ("image/jpeg", 768, 256)
    for bad, why in (("", "There is nothing there"), ("data:text/html;base64,PGI+", "not a picture"), ("file:///etc/passwd", None), ("https://me:secret@example.org/", "has a login in it")):
        if why is None: assert (await feeds.resolve(bad)).source == "pasted"                                # words, not a place to go
        else:
            with pytest.raises(FeedError, match=why): await feeds.resolve(bad)
    assert len(s.asked) == 2


async def test_a_site_that_changed_or_is_something_else(feeds, caplog):
    offline(feeds, ("lobste.rs/hottest.json", "museum.json"), ("/s/aaa111.json", "museum.json"), ("deep.example.org/api", ("application/json", b"[" * 200_000)), ("/api/v1/statuses/", FeedError("gone", 404)), ("/api/v3/post?id=77", "museum.json"),
            ("example.org/@someone/", "page.html"), ("lemmy.example.org/post/77", "page.html"))
    for ask in (feeds.fetch("lobsters"), feeds.expand(Item("lobsters", "aaa111", "?")), feeds.resolve("https://lobste.rs/s/aaa111/drawing")):
        with pytest.raises(FeedError, match="Lobsters sent something the ship does not understand.*Try another place"): await ask
    assert caplog.text.count("lobsters sent something in another shape") == 3 and "Traceback" in caplog.text        # the details are for whoever mends it
    for link in ("https://blog.example.org/@someone/123456789012", "https://lemmy.example.org/post/77"):             # looks like a Mastodon or a Lemmy, and is none
        assert ((i := await feeds.resolve(link)).source, i.title) == ("page", "The lamp room")
    with pytest.raises(FeedError, match="deep.example.org sent something the ship could not read"): await feeds.resolve("https://deep.example.org/@someone/123456789012")


async def test_one_odd_thing_does_not_spoil_the_rest(feeds):
    """A link nobody can read, a feed address nobody can read, letters nobody knows, half an emoji."""
    posts = "".join(f"<item><title>Post {n}</title><link>{'http://[oops' if n == 2 else f'https://a.example.org/{n}'}</link></item>" for n in range(5)); a_page = lambda head: ("text/html", f"<html><head>{head}<title>A page</title></head><p>Hello there</html>".encode())
    cut = {"posts": [{"post": {"id": 7, "name": "A cut lemon \ud83c", "ap_id": "https://l.example.org/post/7"}, "creator": {"name": "x"}, "community": {"name": "y", "title": "y", "actor_id": "https://l.example.org/c/y"}, "counts": {"score": 1, "comments": 0}}]}
    offline(feeds, ("blog.example.org", ("application/rss+xml", f"<rss><channel><title>Blog</title>{posts}</channel></rss>".encode())), ("one.example.org", a_page("<link rel=alternate type='application/rss+xml' href='http://[oops'>")), ("two.example.org", a_page("<meta charset=idna>")), ("three.example.org", a_page("<meta charset=undefined>")), ("l.example.org", ("application/json", json.dumps(cut).encode())))
    assert [i.title for i in await feeds.fetch("rss", "https://blog.example.org/feed")] == [f"Post {n}" for n in range(5)]
    for n in ("one", "two", "three"): assert (await feeds.resolve(f"https://{n}.example.org/x")).title == "A page"
    (await feeds.fetch("lemmy", "!y@l.example.org"))[0].title.encode()


async def test_sources_tell_the_truth(feeds, yt, monkeypatch):
    every = {s["id"]: s for s in feeds.sources()}
    assert set(every) == {"youtube", "archive", "wikipedia", "arxiv", "nasa", "museum", "hackernews", "lobsters", "lemmy", "bluesky", "mastodon", "4chan", "tumblr", "rss", "radio", "reddit", "instagram"}
    assert not every["youtube"]["browse"] and every["lemmy"]["start"].startswith("!") and all(s["browse"] <= s["ok"] for s in every.values())
    offline(feeds, ("lobste.rs", FeedError("lobste.rs is having trouble right now. Try again later.", 502)), ("oembed", FeedError("x", 404)))
    with pytest.raises(FeedError): await feeds.fetch("lobsters")
    assert next(s for s in feeds.sources() if s["id"] == "lobsters")["why"] == "lobste.rs is having trouble right now. Try again later."
    with pytest.raises(FeedError, match="no such film"): await feeds.resolve("https://youtu.be/AAAAAAAAAA1")
    assert next(s for s in feeds.sources() if s["id"] == "youtube")["ok"]                                   # one bad link is not a bad day
    with pytest.raises(FeedError, match="needs to know what to look for"): await feeds.fetch("youtube")
    with pytest.raises(FeedError, match="no source called myspace.*wikipedia"): await feeds.fetch("myspace")
    monkeypatch.setattr(youtube, "have", lambda p: False)
    assert "yt-dlp is not installed" in next(s for s in feeds.sources() if s["id"] == "youtube")["why"]


# ---- words ----------------------------------------------------------------------
def test_reading_a_page():
    p = read_page(saved("page.html").decode())
    assert (p.title, p.by, p.site, p.image, p.rss) == ("The lamp room", "M. Keeper", "Coast Notes", "/pictures/lamp.jpg", "/feed.xml") and p.when == 1796115600
    assert "ninety-six steps, and the last twelve are a ladder.\n" in p.text and "\n- Once for a storm\n- Once for a wedding\n" in p.text and "[picture: A great glass lens with a small flame inside]" in p.text
    assert "zerowidth and turned words" in p.text and p.text.endswith("words")                              # characters nobody sees are gone
    for hidden in ("secrets", "hidden too", "so is this", "and this", "never", "color", "Home", "lamp!", "Copyright"): assert hidden not in p.text
    assert plain("<div hidden><p>one <b>two</b></p><img alt='a word'></div><p>three") == "three"             # what is inside something hidden is hidden, however deep


@pytest.mark.parametrize("header, data, says", [("", "<meta charset=shift_jis><p>灯台".encode("shift_jis"), "灯台"), ("utf-8", "<meta charset=latin-1>café".encode(), "café"), ("no-such-charset", "café".encode(), "café"), ("", b"caf\xe9", "caf�")])
def test_a_page_in_its_own_letters(header, data, says): assert Reply("https://example.org/", "text/html", data, header).text.endswith(says)


def test_small_words():
    assert plain("a<br>b &amp; c<script>x</script><p>d") == "a\nb & c\nd" and tidy("x" * 50, 10) == "x" * 9 + "…" and tidy(None) == ""
    assert (clock(83.9), clock(3723), clock(-1)) == ("1:23", "1:02:03", "0:00") and (count(1, "reply", "replies"), count(1204, "reply", "replies"), count(None, "x")) == ("1 reply", "1,204 replies", "")
    assert when("Tue, 22 Dec 2026 10:52:26 -0500") == when("2026-12-22T15:52:26Z") == when(1797954746) and when("yesterday") is None
    assert unmarked("See [this](https://x.org/a(b)), ![a cat](https://x.org/c.png), ![](y), [![a dog](d.png)](https://x.org) [and] (not) [this][1]") == "See this, [picture: a cat], [picture], [picture: a dog] [and] (not) [this][1]"
    assert tidy("so\u200b fine\U000e0041\U000e0100 \u2764\ufe0f \u0645\u06cc\u200c\u062e") == "so fine \u2764\ufe0f \u0645\u06cc\u200c\u062e"          # letters nobody sees are gone; what emoji and Persian need stays


def test_nothing_written_out_there_keeps_us_busy():
    """Some pages are made to be slow to read. Measured against an ordinary page of the same size, so a busy machine does not matter."""
    def spent(read, *what): start = time.thread_time(); read(*what); return time.thread_time() - start
    of = lambda piece, size=300_000: piece * (size // len(piece))
    feed = lambda inside: rss._sorted(Reply("https://e.org/", "text/xml", f"<rss><channel>{inside}</channel></rss>".encode()), "rss", "https://e.org/")
    fair = max(spent(read_page, of("<p>Some ordinary words in a row. <b>And</b> more.</p>\n")) for _ in range(3))
    for read, text in ((read_page, of("<div>x")), (read_page, of("<i>") + of("</p>")), (unmarked, of("![", 60_000)), (unmarked, of("[a](", 60_000)), (unmarked, of("[[x]", 60_000)), (feed, f"<item><title>a</title><description>{of('&lt;img ')}</description></item>"),
                       (feed, of("<item><title>a</title></item>")), (archive.cues, of("1")), (archive.cues, of("1:"))):
        assert spent(read, text) < 10 * fair + .1, text[:20]
    assert len(feed(of("<item><title>a</title></item>"))) == 50 and len(page._readable("[" * 900 + of("1,") + "1" + "]" * 900)) < 700_000       # nor does it fill the memory
    for sly in (of("<item><title>x") + of("</title></item>"), "<item><title>" + "<b>" * 200 + "</b>" * 200 + "</title></item>"):
        with pytest.raises(FeedError, match="e.org sent a feed that is broken"): feed(sly)
    for letters in ("utf-8", "utf-16"):                                                                     # nine words that would unfold into a gigabyte
        with pytest.raises(FeedError, match="broken"): net.xml_of(Reply("https://e.org/", "text/xml", '<!DOCTYPE r [<!ENTITY a "ha">]><rss><channel><item><title>&a;</title></item></channel></rss>'.encode(letters)))


# ---- the way out ------------------------------------------------------------------
@pytest.mark.parametrize("link", ["ftp://example.org/x", "file:///etc/passwd", "https://127.0.0.1/", "https://2130706433/", "https://[::1]/", "https://user:pw@example.org/", "https://example.org:8443/", "https:///x", "https://exa mple.org:x/", "javascript:alert(1)"])
def test_links_the_ship_does_not_open(link):
    with pytest.raises(FeedError): address(link)


def test_which_addresses_are_outside():
    for ip in ("127.0.0.1", "10.1.2.3", "172.16.0.1", "192.168.1.1", "169.254.169.254", "100.64.0.1", "0.0.0.0", "224.0.0.1", "::1", "::ffff:127.0.0.1", "::127.0.0.1", "fe80::1", "fc00::1", "fec0::1", "64:ff9b::7f00:1", "ff02::1"): assert not outside(ip), ip
    assert outside("8.8.8.8") and outside("2606:4700::1111") and address("http://example.org/a?b#c") == "https://example.org/a?b#c"


@asynccontextmanager
async def server(monkeypatch, handler, hosts=("127.0.0.1",), private=()):
    """A little internet on this machine: every *.test name leads here, and the rules about names, ports and addresses are bent just enough."""
    seen = []
    async def answer(request):
        seen.append((request.host.split(":")[0], request.path_qs, dict(request.headers)))
        return await handler(request)
    runner = web.AppRunner(app := web.Application()); app.router.add_route("*", "/{tail:.*}", answer); await runner.setup()
    site = web.TCPSite(runner, hosts[0], 0); await site.start(); port = site._server.sockets[0].getsockname()[1]
    for h in hosts[1:]: await web.TCPSite(runner, h, port).start()
    async def names(self, host, port=0, family=0): return [{"hostname": host, "host": hosts[-1] if host.startswith("inside") else hosts[0], "port": port, "family": 2, "proto": 0, "flags": 0}]
    monkeypatch.setattr(aiohttp.ThreadedResolver, "resolve", names)
    monkeypatch.setattr(net, "address", lambda link: link)
    monkeypatch.setattr(net, "outside", lambda ip: ip not in private)
    monkeypatch.setattr(net, "GAP", 0)
    n = Net()
    try: yield n, lambda path, host="good.test": f"http://{host}:{port}{path}", seen
    finally: await n.close(); await runner.cleanup()


async def test_no_way_in_through_a_name_or_a_redirect(monkeypatch):
    async def handler(r): return web.Response(text="secret") if r.path == "/secret" else web.Response(status=302, headers={"Location": f"http://inside.test:{r.url.port}/secret"})
    async with server(monkeypatch, handler, ("127.0.0.1", "127.0.0.2"), private=("127.0.0.2",)) as (n, at, seen):
        for link in (at("/secret", "inside.test"), at("/go")):
            with pytest.raises(FeedError, match="inside.test leads to a private address"): await n.get(link)
        assert [s[:2] for s in seen] == [("good.test", "/go")]                                              # nobody ever knocked on the inside
        monkeypatch.setattr(net, "address", address)
        with pytest.raises(FeedError, match="unusual door"): await n._fetch(at("/go"), 100, 5, False, "*/*", None)       # and the rules about links hold after a redirect too


async def test_manners(monkeypatch):
    async def handler(r):
        if r.path == "/slow-down": return web.Response(status=429, headers={"Retry-After": "120"})
        if r.headers.get("If-None-Match") == '"1"': return web.Response(status=304)
        return web.Response(text="hello", headers={"ETag": '"1"', "Set-Cookie": "track=me"})
    async with server(monkeypatch, handler) as (n, at, seen):
        assert {r.text for r in await asyncio.gather(*(n.get(at("/a")) for _ in range(5)))} == {"hello"} and len(seen) == 1                # five girls, one request
        for k in n._kept.values(): k.until = 0
        assert (await n.get(at("/a"))).text == "hello" and seen[1][2]["If-None-Match"] == '"1"' and "Cookie" not in seen[1][2]            # asked again, and nothing was sent twice
        assert seen[0][2]["User-Agent"] == net.CLIENT and not any(w in net.CLIENT.lower() for w in ("stasis", "ark", "captain")) and Net({"client": "x/1"}).client == "x/1"
        n.site("good.test").gap = .2; start = time.monotonic()
        await asyncio.gather(*(n.get(at(f"/{i}")) for i in range(3)))
        assert .4 <= time.monotonic() - start < 2                                                           # one at a time, with a pause between
        before = len(seen)
        for path in ("/slow-down", "/b", "/c"):
            with pytest.raises(FeedError, match="good.test is asking us to slow down. Try again in about 2 minutes") as e: await n.get(at(path))
            assert e.value.status == 429
        assert len(seen) == before + 1                                                                      # after that the site is left in peace


async def test_nothing_waits_or_grows_for_ever(monkeypatch):
    async def handler(r):
        if r.path == "/loop": return web.Response(status=301, headers={"Location": "/loop"})
        if r.path == "/slow": await asyncio.sleep(1)
        if r.path == "/bomb": return web.Response(body=gzip.compress(bytes(30 << 20)), headers={"Content-Encoding": "gzip"})
        return web.Response(body=b"x" * 300_000)
    async with server(monkeypatch, handler) as (n, at, seen):
        with pytest.raises(FeedError, match="round in circles"): await n.get(at("/loop"))
        assert len(seen) == 6
        start = time.monotonic()
        with pytest.raises(FeedError, match="took too long"): await n.get(at("/slow"), seconds=.3)
        assert time.monotonic() - start < 1
        with pytest.raises(FeedError, match="too big"): await n.get(at("/bomb"), limit=1 << 20)             # 30 KB on the wire
        with pytest.raises(FeedError, match="too big"): await n.get(at("/big"), limit=100_000)
        r = await n.get(at("/start"), limit=100_000, cut=True)
        assert len(r.data) == 100_000 and r.cut
        asked = len(seen)
        with pytest.raises(FeedError, match="too big"): await n.get(at("/big"), limit=100_000)
        assert len(seen) == asked                                                                           # a page that just failed is not tried again at once


async def test_who_wants_all_of_it_gets_all_of_it(monkeypatch):
    async def handler(r): return web.Response(body=b"x" * 5000)
    async with server(monkeypatch, handler) as (n, at, seen):
        assert len((await n.get(at("/film"), limit=1000, cut=True)).data) == 1000                           # somebody only looked what it is
        whole, again = await asyncio.gather(n.get(at("/film")), n.get(at("/film"), limit=1000, cut=True))
        assert len(whole.data) == 5000 and not whole.cut and len(again.data) == 1000 and len(seen) == 2


async def test_one_who_leaves_does_not_spoil_it(monkeypatch):
    async def handler(r): await asyncio.sleep(.2); return web.Response(text="worth waiting for")
    async with server(monkeypatch, handler) as (n, at, seen):
        a, b = asyncio.create_task(n.get(at("/"))), asyncio.create_task(n.get(at("/")))
        await asyncio.sleep(.05); a.cancel()
        assert (await b).text == "worth waiting for" and len(seen) == 1


# ---- pictures -----------------------------------------------------------------------
def picture(w: int, h: int, kind: str = "png") -> bytes:
    return subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"testsrc=size={w}x{h}", "-frames:v", "1", "-f", {"png": "image2pipe", "jpg": "image2pipe", "webp": "webp", "gif": "gif"}[kind], "-c:v", {"png": "png", "jpg": "mjpeg", "webp": "libwebp", "gif": "gif"}[kind], "pipe:1"], capture_output=True, check=True).stdout


@pytest.mark.parametrize("kind, mime", [("png", "image/png"), ("jpg", "image/jpeg"), ("webp", "image/webp"), ("gif", "image/gif")])
def test_a_picture_is_known_by_its_bytes(kind, mime): assert pictures.look(picture(130, 70, kind)) == (mime, 130, 70)


async def test_one_small_copy_for_everybody(feeds, ark):
    big, small = picture(1600, 900, "webp"), picture(200, 100, "jpg")
    s = offline(feeds, ("big", big), ("small", small), ("page", b"<html>not a picture"), ("playlist", b"#EXTM3U\n#EXTINF:1,\nfile:///etc/passwd\n"), ("broken", picture(900, 900)[:2000]))
    f = await feeds.cached("https://pics.example.org/big.jpg")
    assert pictures.look(f.read_bytes()) == ("image/jpeg", 768, 432) and f.is_relative_to(ark.paths.cache)
    assert await feeds.cached("https://pics.example.org/big.jpg") == f and len(s.asked) == 1 and (await feeds.picture("https://pics.example.org/big.jpg")).mime == "image/jpeg"
    assert (await feeds.cached("https://pics.example.org/small.jpg")).read_bytes() == small                 # already small: kept as it came
    for bad in ("page", "playlist"):
        with pytest.raises(FeedError, match="is not a picture the ship can show"): await feeds.cached(f"https://pics.example.org/{bad}.png")
    with pytest.raises(FeedError, match="could not be opened"): await feeds.cached("https://pics.example.org/broken.png")
    for sly in ("/cache/pictures/../../ark.db", "/cache/pictures/.hidden", "/cache/pictures/nothing.jpg"):
        with pytest.raises(FeedError, match="not in the ship's cache"): await feeds.cached(sly)
    os.utime(f, (0, 0)); Feeds(ark)
    assert not f.exists()                                                                                   # old copies go when the ship starts


# ---- the real sites, a few requests each ---------------------------------------------
@live
@pytest.mark.parametrize("source, query", [("youtube", "monterey bay aquarium otters"), ("archive", ""), ("archive", "turtle"), ("wikipedia", ""), ("wikipedia", "today"), ("wikipedia", "paper lantern"), ("arxiv", ""), ("nasa", ""), ("museum", ""), ("museum", "turtle"),
                                           ("hackernews", ""), ("lobsters", ""), ("lemmy", "!superbowl@lemmy.world"), ("bluesky", "uahirise.bsky.social"), ("mastodon", "#lighthouse"), ("4chan", "po"), ("tumblr", "nasa"), ("rss", "https://xkcd.com"), ("radio", "")])
async def test_live(feeds, source, query):
    try:
        found = await feeds.fetch(source, query, 3)
        assert found and all(i.source == source and i.id and i.title for i in found)
        whole = await feeds.expand(found[0])
        assert whole.text or whole.replies or whole.image or whole.extra.get("note")
        if whole.image: assert pictures.look((await feeds.cached(whole.image)).read_bytes())
    finally: await feeds.close()
