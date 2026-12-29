"""The camera, the box of photographs and the albums. What may be seen by whom stands in albums.py."""

from __future__ import annotations

import re

from .. import albums, mirror, places, words
from . import NO, YES, Oops, Result, tool
from .social import person


@tool("photo", "Take a photograph of the room you are in and everybody in it. It gets a number and goes into the photo album, where it can be looked at again at any time: that is what `album` is for. A picture of a cabin is only for whoever is on it, whoever lives there and the captain; behind a shut door, not for the captain.", {"caption": "string: what to write under it"}, group="photos", label="holding the camera")
async def photo(ctx, caption):
    ark, seat = ctx.ark, ctx.seat
    n = albums.take(ark, seat.id, seat.room, caption); here = ark.company(seat); p = albums.photo(ark, seat.id, n)
    img = await mirror.picture(ark, mirror.photo(ark, p))
    return Result(f"Click. Photo {n} is in the album" + (f", with {words.listed([h.rstrip(',') for h in here])}." if here else f": you, alone in {places.name(ark, seat.room, seat.id)}.") + (f" The door is shut, so nobody outside gets to see it, the captain neither, until it is handed round, and that is up to {'you' if albums.lives(p) == seat.id else ark.name_of(albums.lives(p))}." if albums.shut(p) else "") + _full(("under a photograph", albums.CAPTION, caption)) + f" `album` with number {n} shows it again whenever you like, and `make_album` glues it into one of your own.", [img] if img else [])


def _full(*said: tuple[str, int, str | None]) -> str:
    """What did not fit. She is told, or she thinks that all of it is there."""
    long = [f"{most} letters {where}" for where, most, s in said if len((s or "").strip()) > most]
    return f" There is only room for {words.listed(long)}, so the end of what you wrote is missing." if long else ""


@tool("album", "The photo album: every photograph ever taken aboard, and the albums you all make of them. Alone it shows what albums there are and the latest photographs. With a number it shows that photograph again, large, with what stands under it.",
      {"number": "integer?: a photograph", "title": "string?: an album to leaf through, by its title or number", "page": "integer?: 2, 3 and so on: further into the album, or to older photographs", "about": "string?: only photographs that have to do with this: a name, a room, a day, a word from under it",
       "show": "string?: with number: lay it on the table for whoever is in the room with you, and say this", "save_as": "string?: with number: also as a picture on your computer, for example ~/pictures/tree.jpg", "throw_away": "boolean?: with number: true throws that photograph away. Only one you took, or one of your own cabin"},
      group="photos", label="leafing through the photo album")
async def album(ctx, number=None, title=None, page=1, about="", show=None, save_as=None, throw_away=False):
    ark, seat = ctx.ark, ctx.seat; show, save_as = (None if s is None or s.strip().lower() in (*NO, "none", "null") else "" if s.strip().lower() in YES else s for s in (show, save_as))          # a small mind fills in everything, also with "" and false
    if number is not None: return await _one(ctx, number, show, save_as, throw_away)
    if show is not None or save_as or throw_away: raise Oops("Which photograph? Say its number as well.")
    page = max(1, page); a = albums.album(ark, seat.id, title) if title else None
    if a: all_ = [(p, g["words"]) for g in a["pages"] if (p := ark.store.row("select * from photos where id=? and gone is null", g["n"]))]
    else: all_ = [(p, p["caption"]) for p in albums.box(ark, seat.id, about=about)]
    some, pages = all_[(page - 1) * albums.PRINTS:page * albums.PRINTS], -(-len(all_) // albums.PRINTS); head = []
    if a: head = [f"\"{words.quoted(a['title'])}\", album {a['id']} by {'you' if a['who'] == seat.id else ark.name_of(a['who'])}, {albums.audience(ark, a, seat.id)}: {albums.pictures(len(all_))}." + (" You can all glue pictures into it." if a["together"] else "")] + ([f"On the first page: \"{words.quoted(a['about'])}\""] if a["about"] and page == 1 else [])
    elif page == 1 and not about: head = ["Albums:\n" + "\n".join(f"- {b['id']}. \"{words.quoted(b['title'])}\" by {'you' if b['who'] == seat.id else ark.name_of(b['who'])}, {albums.audience(ark, b, seat.id)}, {albums.pictures(len(b['pages']))}" for b in on[:12]) + (f"\n(and {len(on) - 12} older ones)" if len(on) > 12 else "") if (on := albums.shelf(ark, seat.id)) else "Nobody has made an album yet. `make_album` begins one."]
    if not some: return "\n".join(head + ([] if a and not all_ else [f"There are only {pages} pages." if pages > 1 else "There is only one page." if pages else "No photograph has to do with that." if about else "The box of photographs is empty. `photo` takes the first one."]))
    head.append(f"Page {page} of {pages}:" if a else f"{'Photographs' if not about else 'What was found'}, the newest first{f', page {page} of {pages}' if pages > 1 else ''}:")
    lines = [f"- {albums.told(ark, p, seat.id)}" + (f" Written underneath: \"{words.quoted(w)}\"" if a and w and w != p["caption"] else "") for p, w in some]
    img = await mirror.picture(ark, albums.sheet(ark, some, a["title"] if a else "")); more = [f"`page` {page + 1} goes on."] if page < pages else []
    return Result("\n".join([*head, *lines, f"({' '.join([*more, '`number` shows one of them large.' if img else DARK])})"]), [img] if img else [])


DARK = "The darkroom is out of order, so there are only the words."


async def _one(ctx, n: int, show, save_as, throw_away) -> Result:
    ark, seat = ctx.ark, ctx.seat; p = albums.photo(ark, seat.id, n)
    if throw_away: albums.throw_away(ark, seat.id, n); return Result(f"Photograph {n} is gone, from the album and from everywhere it was glued in. Only the copies that the ship has kept since it was taken have it until they go.")
    text = [albums.told(ark, p, seat.id)] + [f"In \"{words.quoted(a['title'])}\" (album {a['id']})" + (f", with the words \"{words.quoted(g['words'])}\"" if g["words"] and g["words"] != p["caption"] else "") + "." for a, g in albums.in_albums(ark).get(n, ()) if albums.may_look(a, seat.id)]
    if show is not None:
        alone = seat.room == seat.cabin and not ark.company(seat); albums.may_lie(ark, seat.id, "lounge" if alone else seat.room, n); walked = alone and seat.go("lounge")
        on = await albums.lay_out(ark, seat.id, seat.room, p, show); here = ark.company(seat)
        text.append(("You carry it to the lounge. " if walked else "") + (f"It lies on the table as number {on}, and {words.listed([h.rstrip(',') for h in here])} can see it." if here else f"It lies on the table as number {on}. Somebody will find it."))
    img = await mirror.picture(ark, mirror.photo(ark, p))
    if save_as:
        if not img: raise Oops("The darkroom is out of order, so there is no picture to put on your computer.")
        from .computer import machine, trouble
        at = save_as.strip(); at += f"photo-{n}.jpg" if at.endswith("/") else "" if re.search(r"\.jpe?g$", at, re.I) else ".jpg"; at = re.sub(r"\.(?:png|gif|webp|bmp|svg)\.jpg$", ".jpg", at, flags=re.I)
        try: await (await machine(ctx)).write(at, img.data)
        except OSError as e: raise Oops(f"That could not be written: {trouble(e)}") from None
        ark.lifeboat.photographed(img.data, p); text.append(f"It is on your computer now: {at}")
    return Result("\n".join(text + ([] if img else [f"({DARK})"])), [img] if img else [])


@tool("make_album", "Make a photo album: photographs in your order, with words of your own underneath. Or change one that you made: say the same title again.", {
    "title": "string: what stands on the cover", "photos": "strings?: which photographs, each as \"11\" or \"11: your words for it\". What is in the album already keeps its place, and gets the new words if there are any. Name all of them to put them in another order", "about": "string?: words for the first page",
    "for_whom": "strings?: who can look at it: everybody, me, or names. Everybody, if you say nothing", "together": "boolean?: true if whoever can look may glue pictures in as well", "take_out": "strings?: numbers of photographs to take out of it", "new_title": "string?: another title for it", "throw_away": "boolean?: true throws the album away. The photographs stay"},
      group="photos", label="making a photo album")
async def make_album(ctx, title, photos=None, about=None, for_whom=None, together=None, take_out=None, new_title=None, throw_away=False):
    ark, seat = ctx.ark, ctx.seat; a = albums.named(ark, seat.id, title)
    if throw_away and a: albums.burn(ark, seat.id, a); return f"\"{words.quoted(a['title'])}\" is gone. The photographs are still in the box."
    if throw_away: albums.album(ark, seat.id, title); raise Oops("Say all of its title, exactly as it stands on the cover, or its number. Nothing is thrown away yet.")
    if new_title and not a: raise Oops(f"There is no album called \"{words.quoted(words.line(title, albums.TITLE))}\" that could get another title.")
    was, before, glue = {g["n"] for g in a["pages"]} if a else set(), a and a["touched"], albums.items(photos or ())
    a = albums.change(ark, seat.id, a, title=albums.bare(new_title or "") or (None if a else albums.bare(title)), about=about or None, open=albums.ask_for(for_whom, lambda w: person(ctx, w)) if for_whom else None, together=together if together or not a or a["who"] == seat.id else None, photos=glue, take_out=[n for n, _ in albums.items(take_out or ())])
    glued = [g for g in a["pages"] if g["n"] not in was]; at = max(0, len(a["pages"]) - 1) // albums.PRINTS if glued else 0          # the page with the newest on it
    some = [(ark.store.row("select * from photos where id=?", g["n"]), g["words"]) for g in a["pages"][at * albums.PRINTS:(at + 1) * albums.PRINTS]]
    img = await mirror.picture(ark, albums.sheet(ark, some, a["title"])) if some else None
    return Result(f"\"{words.quoted(a['title'])}\" is album {a['id']}, {albums.audience(ark, a, seat.id)}, with {albums.pictures(len(a['pages']))}" + (": " + ", ".join(f"{g['n']} \"{words.quoted(g['words'])}\"" if g["words"] else str(g["n"]) for g in a["pages"][:60]) if a["pages"] else "") + "." + ("" if a["pages"] else " `album` shows the numbers of the photographs.") + (f" On the first page: \"{words.quoted(a['about'])}\"" if a["about"] else "") + (" You can all glue pictures into it." if a["together"] else "")
                  + (" That is how it was already, so nothing is changed." + (" To put the pictures in another order, name all of them." if len(glue) > 1 else "") if a["touched"] == before else "")
                  + _full(("on the cover", albums.TITLE, new_title or title), ("under a picture", albums.WORDS, max((w or "" for _, w in glue), key=len, default="")), ("on the first page", albums.ABOUT, about)) + (f" Page {at + 1} of it looks like this." if img and at else " It looks like this." if img else ""), [img] if img else [])
