"""By what something is known again, wherever it turns up.

A text is known by seven words in a row, however its lines break and whatever stands between them, and by nothing shorter.
A program is known by sixty, because a few lines of one look like those of any other, and by twelve out of what stands in it
between quotes. The ship looks for them, and so does the harbour in its box: there this page goes in as well (harbour.py,
`_inside`), so it knows nothing but the standard library.

Every pattern in here runs over what somebody else has written, so none may need longer than the text is long.
"""

import base64
import binascii
import contextlib
import hashlib
import html
import io
import os
import re
import unicodedata
import zipfile
import zlib
from collections import defaultdict
from collections.abc import Iterable, Iterator
from itertools import accumulate
from urllib.parse import unquote_plus

GAPLESS = "\u0e00-\u0eff\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff"          # Thai, Lao, Japanese and Chinese are written without gaps, so there every letter counts by itself, and twelve of them for seven words
WORD, WIDE = re.compile(rf"[{GAPLESS}]|[^\W_{GAPLESS}]+"), re.compile(f"[{GAPLESS}]")
JOINED = re.compile(f"[{GAPLESS}\uac00-\ud7af]")          # a name in one of these has no gap around it in a sentence, nor has a Korean one
UNSEEN = re.compile("\x1b\\[[0-9;?]*[A-Za-z]|[\u00ad\u200b-\u200f\u2060-\u2064\ufeff]")          # nobody sees these: the colours of a terminal, where a word may be broken, which way it runs
PROGRAM, QUOTES = 60 - 7 + 1, 12 - 7 + 1          # so many sevens, one after the other, are sixty words, or twelve
PART = 1 << 20                          # letters that are looked through in one go
PLAIN, PAGES = {"", ".txt", ".md", ".markdown", ".rst", ".org", ".log"}, {".html", ".htm", ".xhtml", ".svg"}          # files in which words stand as words, and those in which one has to look for them
CODE = frozenset(".js .mjs .cjs .jsx .ts .mts .tsx .vue .svelte .py .pyi .pyw .c .h .cc .cpp .hpp .cs .java .kt .swift .m .rs .go .zig .nim .d .rb .php .pl .lua .r .jl .hs .ml .ex .exs .erl .clj .lisp .scm .el .vim .sh .bash .zsh .fish .ps1 .bat .cmd .sql .css .scss .sass .less .glsl .vert .frag .comp .wgsl .hlsl .metal .shader .asm .s .cmake .mk .gradle .nix .proto .json .jsonc .json5 .ipynb .toml .ini .cfg .conf .lock .map".split())          # what is written for a machine. Whatever is none of all these is read as words, subtitles and tables too
LONG = {".txt", ".md", ".markdown", ".rst", ".org", ".tex", *PAGES, ".csv", ".tsv", ".json", ".jsonl", ".ipynb", ".xml", ".srt", ".vtt", ".rtf", ".docx", ".odt", ".pptx", ".odp", ".xlsx", ".ods", ".epub"}          # what may be large and is for reading all the same
LICENCE = re.compile(r"Permission is hereby granted|Licensed under the|SPDX-License-Identifier:\s*(?:MIT|Apache|BSD|ISC|[AL]?GPL|MPL|CC0|CC-BY|OFL|0BSD|Zlib|Unlicense)|GNU (?:\w+ )?General Public License|Redistribution and use in source|SIL Open Font License|Apache License|@license|jquery\.org/license|\bMIT Licen[sc]e", re.I)          # it says by itself that everybody may have it
TERMS, FONT = re.compile(r"(?:un)?licen[sc]e(?:[-_.].*)?|copying(?:\..*)?|notice(?:\..*)?|ofl(?:\..*)?|(?:package(?:-lock)?|[jt]sconfig)\.json", re.I), (b"wOFF", b"wOF2", b"OTTO", b"ttcf", b"true", b"\0\1\0\0")
OWN = re.compile(r"(?:(?:mit|bsd|isc|apache|mpl|[al]?gpl|cc0|ofl)-)?(?:un)?licen[sc]e(?:[-_.][^/]*)?|copying\d?(?:[-_.][^/]*)?|licen[sc]es/[^/]+", re.I | re.A)          # what a file is called that says under which licence the things beside it are
INLINE = re.compile(r"</?(?:a|b|i|u|s|em|strong|span|small|big|sub|sup|mark|code|font|wbr|tspan|q|cite|bdi)(?:\s[^<>]*)?/?>", re.I)
SAYS = re.compile(r"""\\.|"((?:[^"\\\n]|\\.)*+)"|(?:(?<![^\W_])|(?<=\b[bfru]))'((?:[^'\\\n]|\\.)*+)'|`((?:[^`\\]|\\.)*+)`""", re.S)          # what stands between quotes. A quote behind a stroke begins nothing
TOLD = re.compile(r"""\b(?:alt|title|aria-label|placeholder|summary)\s*=\s*("[^"]*"|'[^']*')""", re.I)          # what a page says without showing it
MARKED, FIRST = re.compile(r"\\[A-Za-z]+\*?|\\\\(?:\[[^\[\]\n]*\])?"), re.compile(r"(?:[\w-]{1,24}[,;\t|]\s*)*(?:[\w' -]{1,24}:\s+)?")          # how LaTeX says how something should look, and what a table or a play puts before a line
WRITTEN = re.compile(r"word/(?:document|footnotes|endnotes|comments)\.xml|(?:content|meta)\.xml|docProps/core\.xml|ppt/(?:slides|notesSlides)/\w+\.xml|xl/sharedStrings\.xml|.*\.x?html?", re.I)          # where the words are in a document, in slides, in a table or in an e-book
_64, _GAP = rb"[A-Za-z0-9+/_-]", rb"(?:\\[nr]|[\r\n]\s*+)++"
_NAMED = rb"(?:(?<=base64,)|(?<=atob\([\"'`])|(?<=b64decode\([\"'])|(?<=b64decode\(b[\"'])|(?<=Buffer\.from\([\"'`]))"          # here somebody says by the way that something is packed, so it may be short
PACKED = re.compile(rb"%b\s*[A-Za-z0-9+/_%%-]+(?:%b[A-Za-z0-9+/_%%-]+)*={0,2}|%b{60,}(?:%b%b{60,})*(?:%b(?:%b{0,59}={1,2}|%b{1,59}(?=(?:\\[nr]|\s)*(?:[\"'`<>),;\]}]|\Z))))?={0,2}" % (_NAMED, _GAP, _64, _GAP, _64, _GAP, _64, _64)); NAMED = re.compile(_NAMED)


def seen(text: str) -> str:
    """Without the letters that nobody sees, and with every accent on its letter: two texts that look the same are the same."""
    return text if text.isascii() and "\x1b" not in text else UNSEEN.sub("", unicodedata.normalize("NFC", text))


def lines(text: str) -> list[list[str]]: return [WORD.findall(re.sub(r"^\W*\d+\W+", "", l)) for l in seen(text).splitlines()]          # without the number that an editor or a list puts before each


def runs(row: list[str]) -> list[int]:
    """For every word the seven that begin with it, as long as there are seven."""
    if not any(len(w) == 1 and WIDE.match(w) for w in row): return [hash(tuple(row[i:i + 7])) for i in range(len(row) - 6)]
    size, out, end, held = [3 if WIDE.match(w) else 5 for w in row], [], 0, 0
    for i in range(len(row)):
        while held < 35 and end < len(row): held += size[end]; end += 1
        if held < 35: break
        out.append(hash(tuple(row[i:end]))); held -= size[i]
    return out


def sevens(text: str) -> list[int]:
    """Seven words in a row, however the lines break."""
    return runs([w for l in lines(text.lower()) for w in l])


def spoken(text: str) -> list[int]:
    """The same out of what somebody reads, without rows of numbers and single letters: a calendar has them, and every table, and they are nobody's words."""
    row = [w for l in lines(text.lower()) for w in l]; real = [0, *accumulate((len(w) > 1 or w >= "\u0e00") and not w.isdigit() for w in row)]
    return [h for i, h in enumerate(runs(row)) if real[min(i + 7, len(row))] - real[i] > 3]


def elements(page: str, *names: str) -> Iterator[tuple[int, int, int, int]]:
    """Every script of a page, or whatever these tags are: where it begins, where what is in it begins and ends, and where it ends itself. One step after the other: a single pattern for all of it would look for the end of each of them again and again if there is none."""
    at, never = 0, set()
    while m := re.compile(rf"<({'|'.join(names)})\b", re.I).search(page, at):
        at, name = m.end(), m[1].lower(); inside = page.find(">", at) + 1
        if name in never or not inside: continue
        if e := re.compile(rf"</{name}\s*>", re.I).search(page, inside): yield m.start(), inside, e.start(), (at := e.end())
        else: never.add(name)


def _open(text: str) -> str: return html.unescape(re.sub(r"&#\d{8,}", " ", text))          # no letter has such a number, and Python refuses one that is long enough


def as_read(text: str) -> list[str]:
    """The same as somebody reads it who does not see what stands between the words: the tags of a page, and what a program writes for a line break or for a letter. A tag for a single letter is no gap, but one for every line of a poem may be the same tag, so there it is read both ways."""
    text = re.sub(r"\\(?:u\{([0-9a-f]{1,6})\}|u([0-9a-f]{4})|x([0-9a-f]{2}))", lambda m: chr(min(int(m[1] or m[2] or m[3], 16), 0x10ffff)), text, flags=re.I)
    text = re.sub(r"\\([bfnrt'\"`/])", lambda m: "\n" if m[1] in "bfnrt" else m[1], text).encode("utf-16", "surrogatepass").decode("utf-16", "replace")
    return [seen(_open(re.sub(r"<[^<>]*>", "\n", t))) for t in dict.fromkeys((INLINE.sub("", text), text))]


def quoted(text: str) -> str:
    """What stands between quotes, one after the other, if it is more than a word: in a program or a table that is what somebody reads."""
    return "\n".join(s for m in SAYS.finditer(text) if m[0][0] != "\\" and (" " in (s := m[0][1:-1]) or WIDE.search(s)))


def bare(text: str) -> str:
    """Only the lines with words in them, without what a table, a film or a play puts around each: a number, a time, whose line it is, how it should look."""
    some = [re.search(r"[^\W\d_](?:.*[^\W\d_])?", l) for l in MARKED.sub(" ", text).splitlines()]
    return "\n".join(m[0][FIRST.match(m[0]).end():] for m in some if m)


def views(text: str) -> list[str]:
    """As it stands there, and as somebody reads it: also if a page is packed into a page or a text into an address, and if a program, a table or a film has put something between its lines."""
    text = seen(text); out = [text, *as_read(text)]
    for t in ((_open(text),) if "&" in text else ()) + ((unquote_plus(text),) if re.search(r"%[0-9A-Fa-f]{2}", text) else ()): out += [seen(t), *as_read(t)]          # what stands in an address stands inside of a tag as well
    return list(dict.fromkeys((*out, *as_read(quoted(text)), bare(text), bare(out[1]))))


def prose(text: str) -> str:
    """Without the programs that somebody has put into it: their lines look alike everywhere."""
    text = re.sub(r"```[ \t]*(?!(?:te?xt|plain|poem|lyrics|song|verse|haiku|story|letter|diary|quote|markdown|md)\b)[\w+#.-]++[^\n]*+\n.*?```", "\n", text, flags=re.S)
    return "\n".join(l for l in text.splitlines() if (n := len(re.findall(r"[{}<>=\[\]$\\;|]", l))) < 3 or 2 * n < len(l.split()))


def found(text: list[int], every: set[int], long: int = 1) -> set[int]:
    """Which of these sevens stand in this text, at least so many of them one after the other."""
    out, row = set(), []
    for h in [*text, None]:
        if h in every: row.append(h); continue
        if len(row) >= long: out.update(row)
        row = []
    return out


def shared(name: str, text: str, rows: dict[str, set[int]], every: set[int], words: bool = False) -> dict[str, set[int]]:
    """What a file of this name has in common with each of these texts, as far as that says something: seven words out of what one reads in it, twelve out of what a program has between quotes, and sixty out of the program itself, if it is no library. `rows`: the sevens of these texts, by whatever name, and `every` all of them. `words`: whatever its name says, somebody has written it to be read."""
    end, says, code = os.path.splitext(name)[1].lower(), [], ""
    if TERMS.fullmatch(os.path.basename(name)): return {}                           # the same everywhere
    if len(text) > PART and end not in PAGES:                                       # a pattern holds up everything else as long as it runs, so a long text goes by in parts
        all: dict[str, set[int]] = defaultdict(set)
        for i in range(0, len(text), PART - 2000):
            for b, hits in shared(name, text[i:i + PART], rows, every, words).items(): all[b] |= hits
        return dict(all)
    if words or end in PLAIN: says = [text, *as_read(text), bare(prose(text))]
    elif end in PAGES:                                                              # what a page does and how it looks nobody reads on it
        page, does, at = [], [], 0
        for a, b, c, z in elements(text, "script", "style"): page.append(text[at:a]); does.append(text[b:c]); at = z
        page = "\n".join([*page, text[at:]]); says, code = as_read(page), "\n".join([*does, *(m[1] for m in TOLD.finditer(page))])
    elif end in CODE: code = text
    else: says = views(text)
    read, long = every.intersection(h for t in dict.fromkeys(says) for h in spoken(prose(t))), []
    if not (words or end in PLAIN or LICENCE.search(text[:4096])): long = [(sevens(text), PROGRAM), *((sevens(t), QUOTES) for t in as_read(quoted(code)) if code)]          # sixty out of each of them, or two pages would be the same thing because both begin like a third
    long = [(does, some, n) for does, n in long if len(some := every.intersection(does)) >= n]
    out = {b: (read & row).union(*(found(does, row, n) for does, some, n in long if len(some & row) >= n)) for b, row in rows.items()}; return {b: hits for b, hits in out.items() if hits}


def there(texts: Iterable[str], hits: set[int]) -> list[str]:
    """Every place in there where some of those words stand, and how it begins, so that whoever is asked knows what it is about. Of these texts, which are the same one, that in which most of them were found."""
    most, out = 0, []
    for text in texts:
        row = [w for l in lines(text) for w in l]; at = [(i, h) for i, h in enumerate(runs([w.lower() for w in row])) if h in hits]
        if (n := len({h for _, h in at})) <= most: continue
        most, some = n, []
        for i, _ in at:
            if some and i == some[-1][1] + 1: some[-1][1] = i
            else: some.append([i, i])                                               # also right after the other: it may be from another page
        out = [("" if (wide := bool(WIDE.match(row[a]))) else " ").join(row[a:min(a + (20 if wide else 12), z + (12 if wide else 7))])[:160] for a, z in some]
    return out


def prints(texts: Iterable[str], hits: set[int] | None = None) -> dict[str, int]:
    """The same words as marks that can be kept, and which seven each of them is just now. `hash` says something else every day, and nobody can read these either."""
    rows = [[w for l in lines(text.lower()) for w in l] for text in texts]
    return {hashlib.sha1(" ".join(row[i:i + 7]).encode("utf-8", "replace")).hexdigest()[:16]: h for row in rows for i, h in enumerate(runs(row)) if hits is None or h in hits}


def git_name(data: bytes, how: str = "sha1") -> str:
    """The name that git has for a file with this in it. A few repositories count otherwise (sha256)."""
    return hashlib.new(how, b"blob %d\0" % len(data) + data).hexdigest()


def legible(data: bytes) -> bool:
    """Is it something that can be read? A letter here and there may be written in an older way."""
    strange = lambda part: part.decode("utf-8", "replace").count("\ufffd") > 2 + len(part) // 20
    return b"\0" not in data and not data.startswith(b"%PDF-") and not strange(data[:8000]) and not strange(data[-8000:])


def written(data: bytes, most: int = 8 << 20) -> str:
    """What one reads in a document, in slides or in an e-book. All of those are packed."""
    some: list[bytes] = []
    with contextlib.suppress(zipfile.BadZipFile, zlib.error, OSError, EOFError, ValueError, RuntimeError, NotImplementedError, KeyError), zipfile.ZipFile(io.BytesIO(data if data[:4] == b"PK\3\4" else b"")) as z:
        for i in z.infolist():
            if WRITTEN.fullmatch(i.filename) and most > 0:
                with z.open(i) as f: some.append(f.read(most)); most -= len(some[-1])
    return "\n".join(_open(re.sub(r"<[^<>]*>", "", re.sub(r"</?(?:\w+:)?(?:p|h\d?|br|tab|s|li|td|div|cr|si|line-break|title)\b[^<>]*>", "\n", x.decode("utf-8", "replace")))) for x in some)


def reads(name: str, data: bytes, most: int = 8 << 20) -> tuple[str, str] | None:
    """What there is to read in a file, and what it counts as: a page without the pictures that are packed into it, and a document as a text. Nothing, if it is not for reading, or longer than that."""
    if text := written(data): return "", text[:most]
    if not data or not legible(data): return None
    if len(data) > most:
        some, at = [], 0
        for m in PACKED.finditer(data): some.append(data[at:m.start()]); at = m.end()
        data = b" ".join([*some, data[at:]])
    return (name, data.decode("utf-8", "replace")) if len(data) <= most else None


def everybodys(data: bytes, text: str | None) -> bool:
    """Does it look like something that is there for everybody, a library or a font?"""
    return data[:4] in FONT or bool(text and LICENCE.search(text[:4096]))


def unpacked(data: bytes, deep: int = 3) -> Iterator[bytes]:
    """What is packed into a text as base64, the way in which a page carries its pictures along, and what is packed into that."""
    for m in PACKED.finditer(data := data.replace(b"\\/", b"/")):
        raw, told = re.sub(rb"\\[nr]|%0[AD]|%3D|[\s=]", b"", m.group(), flags=re.I).replace(b"%2B", b"+").replace(b"%2F", b"/").translate(bytes.maketrans(b"-_", b"+/")), NAMED.match(data, m.start())
        if len(raw) < (16 if told else 200): continue
        try: part = base64.b64decode(raw[:len(raw) - (len(raw) % 4 == 1)] + b"=" * (-len(raw) % 4 % 3))
        except (binascii.Error, ValueError): continue
        yield part
        if deep > 1: yield from unpacked(part, deep - 1)


def notes(data: bytes) -> bytes:
    """What stands in a PNG in words, if it is packed, and what some programs write into it as numbers: the notes that a camera has made."""
    out = []
    for m in re.finditer(rb"(....)([zi]TXt)", data[:1 << 24], re.S) if data[:4] == b"\x89PNG" else ():
        name, _, rest = data[m.end():m.end() + int.from_bytes(m[1])].partition(b"\0"); rest = rest[1:] if m[2] == b"zTXt" else rest[2:].split(b"\0", 2)[-1]
        try: rest = zlib.decompressobj().decompress(rest, 1 << 22)
        except zlib.error: pass
        if name.startswith(b"Raw profile"):
            try: rest += bytes.fromhex(b"".join(rest.split()[2:]).decode("ascii", "replace"))
            except ValueError: pass
        out.append(rest)
    return b"\n".join(out)
