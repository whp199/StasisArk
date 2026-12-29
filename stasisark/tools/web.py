"""The web, two ways: a real browser for going places, and the ship's library for what is new."""

from __future__ import annotations

import re
from urllib.parse import quote_plus, unquote, urlsplit

from .. import albums, words
from ..harness.base import Image
from . import Oops, Result, tool
from .computer import goes_dark, machine, quote

SEARCH = "https://html.duckduckgo.com/html/?q="
OWN = re.compile(r"(?:https?://(?:localhost|127\.0\.0\.1|\[::1\])(?::\d+)?(?:[/?#]|$)|http://(?:gallery|git|nursery)\.ark(?:[/?#]|$)|file://)", re.I)                # what she wrote and serves herself, what her sisters hung or laid into a cradle, and what the ship says about the captain's projects


async def browser(ctx): return (await machine(ctx)).browser


def told(ctx, page) -> str:
    """A page as text. The strangers' part is marked as theirs."""
    ctx.seat.show("page", page.title or page.url, url=page.url, text=page.text[:1500])
    note = [f"({page.note})"] if page.note else []
    mark = [words.MARKED] if (page.title or page.text.strip() or page.quotes) and not OWN.match(page.url) else []
    out = [*([] if page.quotes else note), *mark, f"{words.line(page.title, 200) or '(no title)'}\n{page.url}", *(note if page.quotes else [])]          # the title is the page's own, too
    if page.text.strip(): out.append(page.text.strip())
    if page.more: out.append("(There is more below: scroll down.)")
    return "\n".join(out)


def host(a) -> str:
    where = str(a.get("where", ""))
    return f"browsing {urlsplit(where if '//' in where else '//' + where).hostname or where}"[:60] if "." in where and " " not in where else f"looking up {where[:50]}"


@tool("browse", "Open something in your browser: an address, or just words to search for. You get the page as text, with the things you can use numbered.", {"where": "string: an address, or what you are looking for"}, group="web", label=host)
async def browse(ctx, where):
    where = where.strip()
    if m := re.match(r"^(?:file://)?(~?/.*)$", where, re.I):                                          # a page she made herself
        c, path = await machine(ctx), unquote(m[1])
        if (await c.run(f"[ -e {quote(path)} ]", timeout=10)).code: raise Oops(f"There is no file {path} on your computer.")
        goes_dark(ctx, c, path); return told(ctx, await c.browser.open_file(path))
    if m := re.match(r"^(?:https?://)?((?:gallery|git|nursery)\.ark(?:[/?#].*)?)$", where, re.I): where = "http://" + m[1]                 # the ship's own
    if re.match(r"^(localhost|127\.0\.0\.1|\[::1\])(:\d+)?([/?#]|$)", where, re.I): where = "http://" + where            # a server of her own
    if not re.match(r"^https?://", where): where = "https://" + where if re.match(r"^[\w.-]+\.[a-z]{2,}(?:[/:?#]|$)", where, re.I) else SEARCH + quote_plus(where)
    return told(ctx, await (await browser(ctx)).open(where))


@tool("click", "Click something on the page, by its number.", {"number": "integer: from the page text"}, group="web", label="browsing")
async def click(ctx, number): return told(ctx, await (await browser(ctx)).click(number))


@tool("type_in", "Type into a box on the page, by its number.", {"number": "integer: from the page text", "text": "string: what to type", "enter": "boolean?: true to press enter afterwards"}, group="web", label="browsing")
async def type_in(ctx, number, text, enter=False): return told(ctx, await (await browser(ctx)).type(number, text, enter))


@tool("scroll", "Move on the page.", {"to": "down|up|top|bottom: where"}, group="web", label="browsing")
async def scroll(ctx, to): return told(ctx, await (await browser(ctx)).scroll(to))


@tool("back", "Go back to the page before.", group="web", label="browsing")
async def back(ctx): return told(ctx, await (await browser(ctx)).back())


@tool("see_page", "See the page in your browser as a picture.", group="web", label="browsing")
async def see_page(ctx):
    b = await browser(ctx)
    if not b.current: raise Oops("Your browser has nothing open.")
    return Result(("" if OWN.match(b.current[0]) else f"{words.MARKED}\n") + f"{words.line(b.current[1], 200)}\n{b.current[0]}", [Image(await b.shot(), "image/jpeg")])


@tool("feed", "See what is new somewhere: news for tinkerers, picture boards, films, space, paintings, encyclopedias. Without a source: which there are.",
      {"source": "string?: which one", "search": "string?: words, a board, a channel or a tag, if that source takes one"}, group="web", label=lambda a: f"leafing through {a.get('source') or 'the feeds'}")
async def feed(ctx, source=None, search=""):
    ark = ctx.ark
    sources = ark.feeds.sources()
    if not source: return "\n".join(f"- {s['id']}: {s['name']}" + (f" (search: {s['query']})" if s.get("query") else "") + ("" if s["ok"] else f". {s['why']}") for s in sources)
    s = next((s for s in sources if source.lower() in (s["id"], s["name"].lower())), None)
    if not s: raise Oops(f"There is no source called {source}. There is {', '.join(x['id'] for x in sources)}.")
    if not s["ok"]: raise Oops(s["why"])
    items = await ark.feeds.fetch(s["id"], search or "", 12)
    if not items: return "Nothing there just now."
    lines = []
    for i in items:
        n = ark.finds.number(i)
        lines.append(f"{n}. {i.title[:160]}" + (f" ({i.score})" if i.score else "") + (f", {words.ago(i.when)}" if i.when else "") + (f"\n   {i.text[:200].strip()}" if i.text else ""))
    ctx.seat.show("page", s["name"], browser=False, text="\n".join(l.split("\n")[0] for l in lines))
    return f"{words.MARKED}\n" + "\n".join(lines) + "\n(open_item with a number shows it whole; share puts it on the table.)"


@tool("open_item", "Open something by its number: a thing from a feed, or one that lies on the table.", {"number": "integer: its number"}, group="web", label="reading something")
async def open_item(ctx, number):
    ark, seat = ctx.ark, ctx.seat
    item = await ark.finds.open(number) if ark.finds.for_her(seat, number) else None
    if not item: raise Oops(f"Nothing has the number {number} any more.")
    taste = ark.store.get(f"taste:{seat.id}", {}); taste[item.source] = taste.get(item.source, 0) + 1; ark.store.set(f"taste:{seat.id}", taste)
    pic = await ark.finds.picture(item)
    seat.show("page", item.title, browser=False, url=item.url, text=item.text[:1500], image=item.image or None)
    return Result(ark.finds.words(item), [pic] if pic else [])


@tool("share", "Put something on the table for the others: a number from a feed, or an address.", {"what": "string: a number or an address", "comment": "string?: what you say as you put it down"}, group="web")
async def share(ctx, what, comment=""):
    ark, seat = ctx.ark, ctx.seat
    what = what.strip()
    if what.isdigit():
        n, item = int(what), ark.finds.get(int(what)) if ark.finds.for_her(seat, int(what)) else None
        if not item: raise Oops(f"Nothing has the number {what}.")
    else:
        if not re.match(r"^https?://", what): raise Oops("Give the number of something, or a whole address.")
        n = ark.finds.number(await ark.feeds.resolve(what))
    if p := ark.finds.photo(n): albums.may_lie(ark, seat.id, "lounge" if seat.room == seat.cabin else seat.room, p["id"])
    walked = seat.room == seat.cabin and seat.go("lounge")
    await ark.finds.share(seat.id, seat.room, n, comment)
    here = ark.company(seat)
    if seat.room.startswith("cabin:"): return f"You show it to {words.listed(here)}. It has the number {n}, and what is shown in a cabin does not lie on the table outside." if here else f"Nobody else is here to see it. It has the number {n}."
    return ("You carry it to the lounge. " if walked else "") + f"It is on the table, number {n}." + (f" {(seen := words.listed(here))[0].upper()}{seen[1:]} can see it." if here else " Somebody will find it.")
