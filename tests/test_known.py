"""By what something is known again. No ship is needed for that: only texts, and what they look like in other clothes. All of them are invented."""

import base64
import io
import json
import os
import subprocess
import sys
import time
import unicodedata
import zipfile
from pathlib import Path
from urllib.parse import quote

import pytest

from stasisark import known
from stasisark.known import git_name, legible, prints, reads, sevens, shared, there, unpacked, views

LAMP = ["The lamp burns low tonight", "nobody has asked me why", "I count the empty chairs", "and leave the window open", "so that you find the way"]
STARS, CUP = "Tonight I counted every star that I could see from the garden.", "In the morning there was a second cup on the table and neither of us had put it there."
each = lambda how, begin=0: "\n".join(how(n, l) for n, l in enumerate(LAMP, begin))
SHAPES = {
    "plain": "\n".join(LAMP), "print": each(lambda n, l: f"print({json.dumps(l)})"), "f-string": each(lambda n, l: f"print(f'{l}')"), "with a pause": each(lambda n, l: f"print({json.dumps(l)}); time.sleep({n}.5)"), "echo": each(lambda n, l: f"echo \"{l}\""),
    "canvas": each(lambda n, l: f"x.fillText({json.dumps(l)}, 40, {n * 30});"), "objects": json.dumps([{"id": n, "text": l} for n, l in enumerate(LAMP)], indent=1), "keys": json.dumps({f"line{n}": l for n, l in enumerate(LAMP)}), "with times": "const s = [" + ",".join(f"{{ at: {n}, say: '{l}' }}" for n, l in enumerate(LAMP)) + "]",
    "srt": each(lambda n, l: f"{n}\n00:00:0{n},000 --> 00:00:0{n + 1},000\n{l}\n", 1), "srt, slanted": each(lambda n, l: f"{n}\n00:00:0{n},000 --> 00:00:0{n + 1},000\n<i>{l}</i>\n", 1), "vtt": "WEBVTT\n\n" + each(lambda n, l: f"00:0{n}.000 --> 00:0{n + 1}.000\n{l}\n", 1), "lrc": each(lambda n, l: f"[00:{n:02}.50] {l}"),
    "table": "n,who,line\n" + each(lambda n, l: f'{n},frog,"{l}"'), "table without quotes": "n,who,line\n" + each(lambda n, l: f"{n},frog,{l}"), "with a number behind it": each(lambda n, l: f"{n},{l},7"), "latex": each(lambda n, l: f"\\textit{{{l}}}\\\\"), "latex, with room": each(lambda n, l: f"{l}\\\\[2pt]"),
    "yaml": each(lambda n, l: f"- text: {l}"), "play": each(lambda n, l: f"THE FROG: {l}"), "css": "p::after { content: \"" + "\\A ".join(LAMP) + "\" }", "xml": "".join(f"<line n='{n}'>{l}</line>" for n, l in enumerate(LAMP)), "address": "https://example.org/share?text=" + quote("\n".join(LAMP)), "mail": f"<a href=\"mailto:?body={quote(' '.join(LAMP))}\">write</a>",
    "soft hyphens": "\n".join(" ".join(w[:3] + "\u00ad" + w[3:] if len(w) > 5 else w for w in l.split()) for l in LAMP), "nothing between": "\u200b".join(l + " " for l in LAMP)}
all_of = lambda text: set().union(*map(sevens, views(text)))


@pytest.mark.parametrize("shape", SHAPES)
def test_a_poem_with_short_lines(shape):
    """No line of it has seven words, so what stands between the lines must not count as words."""
    want = set(sevens("\n".join(LAMP))); assert want <= all_of(SHAPES[shape]), SHAPES[shape][:200]


@pytest.mark.parametrize("name, text", [(n, "\n\n".join((STARS, CUP))) for n in ("a.md", "a.txt", "README", "letter.fountain", "journal.wiki", "notes.tex")] + [
    ("chat.csv", f'when,who,said\n2027-01-01,frog,"{STARS}"\n2027-01-02,frog,"{CUP}"'), ("chat.json", json.dumps([{"when": 1, "said": STARS}, {"when": 2, "said": CUP}], indent=1)), ("chat.jsonl", "\n".join(json.dumps({"said": s}) for s in (STARS, CUP))), ("words.yaml", f"- when: 1\n  said: {STARS}\n- when: 2\n  said: {CUP}"),
    ("film.srt", f"1\n00:00:01,000 --> 00:00:02,000\n{STARS}\n\n2\n00:00:03,000 --> 00:00:04,000\n{CUP}\n"), ("book.ipynb", json.dumps({"cells": [{"cell_type": "markdown", "source": [s + "\n"]} for s in (STARS, CUP)]}, indent=1)), ("says.js", f"const says = [\n  {{ at: 1, text: {json.dumps(STARS)} }},\n  {{ at: 2, text: {json.dumps(CUP)} }}\n]"),
    ("says.py", f"SAYS = [\n    (1, {json.dumps(STARS)}),\n    (2, '{CUP}')\n]"), ("says.xml", f"<all><say n='1'>{STARS}</say><say n='2'>{CUP}</say></all>"), ("index.html", f"<title>x</title><p id=p>...</p><script>const says = {json.dumps([STARS, CUP])}; let n = 0; onclick = () => p.textContent = says[n++ % 2]</script>"), ("alt.html", f"<title>x</title><img src=a.png alt=\"{STARS}\"><b title='{CUP}'>?</b>")])
def test_wherever_hers_lies(name, text):
    """The other side of it: hers stands in a table, in the subtitles of a film or in a program, and somebody quotes it as a sentence."""
    rows = {"stars": {*sevens(f"She wrote: {STARS}")}, "cup": {*sevens(f"And then: {CUP}")}, "mine": {*sevens("Nobody has written anything like this one before, at least not here.")}}; got = shared(*reads(name, text.encode()), rows, set().union(*rows.values())); assert [*got] == ["stars", "cup"], got


def test_a_program_is_not_known_by_a_few_lines():
    """Those look like the lines of any other. Twelve words between quotes, or sixty of the program itself, do say something."""
    page = lambda name, says: f"for (let i = 0; i < 10; i++) {{ {name}.push(i * 2) }}\nconst a = document.querySelector('canvas'), x = a.getContext('2d');\nsay({json.dumps(says)})\n"; rows = {"b": {*sevens(page("list", "How are you today?"))}}
    assert not shared("a.js", page("list", "What a day it was"), rows, rows["b"]) and not shared("a.js", page("list", "How are you today my old and very quiet friend"), rows, rows["b"])
    long = " ".join(f"const step{i} = (a, b) => a * {i} + b;" for i in range(12)); rows = {"b": {*sevens(f"Look what I have found: {long}")}}; assert shared("a.js", long, rows, rows["b"])


# ---- files that are something else inside -----------------------------------------------------------
def packed(**files):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z: [z.writestr(n.replace("__", "/").replace("_", "."), t) for n, t in files.items()]
    return b.getvalue()


@pytest.mark.parametrize("name, data", [
    ("a.docx", packed(word__document_xml=f"<w:document><w:body><w:p><w:r><w:t>{STARS[:20]}</w:t></w:r><w:r><w:t>{STARS[20:]}</w:t></w:r></w:p><w:p><w:t>{CUP}</w:t></w:p></w:body></w:document>")), ("a.odt", packed(mimetype="x", content_xml=f"<office:text><text:h>Night</text:h><text:p>{STARS}</text:p><text:p>{CUP}</text:p></office:text>")),
    ("a.epub", packed(OEBPS__one_xhtml=f"<html><body><p>{STARS}</p></body></html>", OEBPS__two_xhtml=f"<p>{CUP}</p>")), ("a.pptx", packed(ppt__slides__slide1_xml=f"<p:sld><a:p><a:r><a:t>{STARS}</a:t></a:r></a:p></p:sld>", ppt__notesSlides__n1_xml=f"<a:p><a:t>{CUP}</a:t></a:p>")), ("a.xlsx", packed(xl__sharedStrings_xml=f"<sst><si><t>{STARS}</t></si><si><t>{CUP}</t></si></sst>"))])
def test_documents(name, data):
    """All of those are packed. What stands in them somebody has written to be read."""
    rows = {"stars": {*sevens(STARS)}, "cup": {*sevens(CUP)}}; got = shared(*reads(name, data), rows, set().union(*rows.values())); assert [*got] == ["stars", "cup"]


def test_what_cannot_be_read():
    assert reads("a.zip", packed(a_bin="x")) is None and reads("a.docx", b"PK\3\4" + bytes(100)) is None and reads("a.png", b"\x89PNG\r\n\x1a\n" + bytes(99)) is None and reads("a.md", b"") is None and reads("a.docx", packed(word__document_xml="<w:t>x</w:t>")) == ("", "x")
    script = b"#!/bin/sh\n" + b"# a long and friendly word before it begins\n" * 300; assert legible(script) and not legible(script + os.urandom(9000)) and not legible(script + b"\0") and not legible(b"%PDF-1.7\nabc") and legible("Grüße, 今晚我在花园里".encode()) and legible("Grüße".encode("latin-1"))


def test_a_page_with_large_pictures():
    """What it says is short all the same. A text of that length is not looked through."""
    picture = base64.b64encode(os.urandom(9 << 20)); page = b"<title>x</title><img src=\"data:image/png;base64," + picture + b"\"><p>" + STARS.encode() + b"</p>"; name, text = reads("a.html", page); assert name == "a.html" and len(text) < 200 and STARS in text
    assert reads("a.txt", b"word " * (2 << 20)) is None


def test_a_long_text_goes_by_in_parts(monkeypatch):
    """Wherever the border between two of them falls, seven words on both sides of it are found."""
    monkeypatch.setattr(known, "PART", 4000); rows = {"stars": {*sevens(STARS)}, "cup": {*sevens(CUP)}}; every = set().union(*rows.values()); fill = "and so it went on for a while "
    for n in range(1900, 2100, 7): got = shared("a.txt", (fill * 200)[:n] + f" {STARS} " + fill * 150 + CUP, rows, every); assert got == rows, n


def test_what_is_packed_into_it():
    """A short one only if somebody says by the way that it is one."""
    words, png = f"{STARS} {STARS}", os.urandom(300); b = base64.b64encode(words.encode()).decode(); p = base64.b64encode(png).decode()
    for text in (f"atob('{b}')", f'x = b64decode("{b}")', f"Buffer.from('{b}', 'base64')", f"data:text/plain;base64,{b}", f"data:text/plain;base64,{b.replace('=', '%3D')}"): assert [*unpacked(text.encode())] == [words.encode()], text
    assert not [*unpacked(f"the sign of the day is {base64.b64encode(STARS.encode()).decode()}".encode())]
    for text in (p, "\\n".join(p[i:i + 76] for i in range(0, len(p), 76)), "\r\n".join(p[i:i + 64] for i in range(0, len(p), 64)), p.replace("/", "\\/"), p.replace("+", "-").replace("/", "_")): assert png in [*unpacked(f'{{"image": "{text}"}}'.encode())], text[:90]
    deep = base64.b64encode(f"<img src='data:image/png;base64,{p}'>".encode()).decode(); assert png in [*unpacked(f"<iframe src='data:text/html;base64,{deep}'>".encode())]


# ---- marks, names, and time ------------------------------------------------------------------------
def test_marks_say_the_same_tomorrow():
    """`hash` is another one in every program, and a no has to last longer than that."""
    code = "import sys; sys.path.insert(0, sys.argv[1]); from stasisark.known import prints, sevens; print(sorted(prints([sys.argv[2]])), sevens(sys.argv[2])[0])"; say = lambda seed: subprocess.run([sys.executable, "-c", code, str(Path(known.__file__).parents[1]), STARS], env={**os.environ, "PYTHONHASHSEED": seed}, capture_output=True, text=True, check=True).stdout.split("] ")
    (a, x), (b, y) = say("1"), say("2"); assert a == b and x != y and set(prints([STARS]).values()) == {*sevens(STARS)} and [*prints([STARS], {sevens(STARS)[0]}).values()] == [sevens(STARS)[0]] and len(prints(["six words are never enough here"])) == 0


def test_names():
    assert git_name(b"hello\n") == "ce013625030ba8dba906f756967f9e9ca394464a" and git_name(b"hello\n", "sha256") == "2cf8d83d9ee29543b34a87727421fdecb7e3f3a183d337639025de576db9ebb4"


def test_letters_with_their_dots_beside_them():
    """Some computers write an ä as an a and two dots. Nobody sees a difference."""
    text = "Für die nächste schöne Nacht über dem Fluß wünsche ich mir Bäume"; apart = unicodedata.normalize("NFD", text); assert apart != text and set(sevens(text)) <= all_of(apart) and set(sevens(apart)) <= all_of(text)


def test_where_it_stands():
    """She hears the words as they are written in there, and how each place begins."""
    text = f"<p>{STARS}</p>\n<p>Something else, which is mine and only mine.</p>\n<p>{CUP}</p>"; assert there(views(text), {*sevens(STARS), *sevens(CUP)}) == ["Tonight I counted every star that I could see from the garden", "In the morning there was a second cup on the table and"]


@pytest.mark.parametrize("bad", ["-" * 64 + "\n" * 40_000 + "hello", "-" * 64 + "\r\n" * 20_000, "```" + "-" * 300_000, "```" * 60_000, "&#" + "1" * 60_000 + ";", "\\u{" * 60_000, "\"" * 100_001, "'" * 100_001, "`\\" * 60_000, "<" * 200_000, "<script " * 30_000, "<style>" * 30_000, "alt=\"" * 40_000, "%4" * 90_000, "a," * 90_000, "a: " * 60_000, "\\a" * 90_000, "word " * 50_000, "\u200b" * 90_000, "&amp;" * 40_000, "atob('" * 40_000, "[" * 200_000, "\x1b[" * 90_000, "\x1b[" + "1" * 200_000])
def test_nothing_takes_longer_than_the_text_is_long(bad):
    """Whoever writes such a thing, by accident or not, must not hold up the ship: while a pattern runs, nothing else does."""
    def takes(text): begun = time.process_time(); views(text); shared("a.html", text, {"b": {1}}, {1}); shared("a.md", text, {"b": {1}}, {1}); shared("a.js", text, {"b": {1}}, {1}); [*unpacked(text.encode())]; return time.process_time() - begun
    half, all = min(takes(bad[:len(bad) // 2]) for _ in range(2)), min(takes(bad) for _ in range(2)); assert all < max(3.4 * half, .25), (half, all)
