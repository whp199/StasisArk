"""How bible.txt.gz was made. The ship never runs this; it is here so that anybody can check it, or do it again.

    python make_bible.py FOLDER bible.txt.gz        two minutes on 24 cores, a quarter of an hour on one; FOLDER holds the downloads that README.md lists

Two digital copies of the Douay-Rheims can be had freely, and neither is clean. The one of eBible.org
was scanned and is full of slips ("mall" for "man"), the one of Project Gutenberg lacks words and
whole clauses. So they are laid side by side, and wherever they differ, six scanned copies of old
American printings decide: first the words, then capitals, then every comma. That is part one.

Part two finds out where a verse of a modern Bible stands in this one. Nobody's table is trusted for
that. The King James and the World English Bible are lined up with this text word by word, and the
numbers are read off.
"""
import collections, difflib, functools, gzip, itertools, math, multiprocessing, pathlib, re, sys, zipfile

BOOKS = "GEN EXO LEV NUM DEU JOS JDG RUT 1SA 2SA 1KI 2KI 1CH 2CH EZR NEH TOB JDT EST JOB PSA PRO ECC SOL WIS SIR ISA JER LAM BAR EZE DAN HOS JOE AMO OBA JON MIC NAH HAB ZEP HAG ZEC MAL 1MA 2MA MAT MAR LUK JOH ACT ROM 1CO 2CO GAL EPH PHI COL 1TH 2TH 1TI 2TI TIT PHM HEB JAM 1PE 2PE 1JO 2JO 3JO JUD REV".split()
OLD = "Genesis,Exodus,Leviticus,Numbers,Deuteronomy,Josue,Judges,Ruth,1 Kings,2 Kings,3 Kings,4 Kings,1 Paralipomenon,2 Paralipomenon,1 Esdras,2 Esdras,Tobias,Judith,Esther,Job,Psalms,Proverbs,Ecclesiastes,Canticle of Canticles,Wisdom,Ecclesiasticus,Isaias,Jeremias,Lamentations,Baruch,Ezechiel,Daniel,Osee,Joel,Amos,Abdias,Jonas,Micheas,Nahum,Habacuc,Sophonias,Aggeus,Zacharias,Malachias,1 Machabees,2 Machabees,Matthew,Mark,Luke,John,Acts,Romans,1 Corinthians,2 Corinthians,Galatians,Ephesians,Philippians,Colossians,1 Thessalonians,2 Thessalonians,1 Timothy,2 Timothy,Titus,Philemon,Hebrews,James,1 Peter,2 Peter,1 John,2 John,3 John,Jude,Apocalypse".split(",")
# archive.org's names for the scans, and how much each counts: two copies of John Murphy's edition, Kenedy's, which was set from it, then Herder's, Benziger's and FitzGibbon's
SCANS = {"holybibletransla00balt": 2, "holybibletransl00balt": 2, "theholybibletran00unknuoft": 1.5, "holybibletransla01unse": 1, "holybibletransla00denv": 1, "holybibletransla00soui": 1}
MARKS = ".,:;?!()-"
PLAIN = str.maketrans({"’": "'", "‘": "'", "“": "", "”": "", "ﬁ": "fi", "ﬂ": "fl", "—": "-", "–": "-", "¬": "-", "\xad": "-", "æ": "ae", "œ": "oe", "Æ": "Ae", "Œ": "Oe"})
WORD = re.compile(r"[^\W\d_]+(?:'[^\W\d_]+)*'?")
POOL = multiprocessing.get_context("fork").Pool


# ---- part one: the words ------------------------------------------------------------------------

def vpl(name):
    """{(book, chapter, verse): text} of an eBible verse-per-line archive"""
    with zipfile.ZipFile(SRC / f"{name}_vpl.zip") as z: t = z.read(f"{name}_vpl.txt").decode("utf-8-sig")
    return {(m[1], int(m[2]), int(m[3])): m[4].strip() for m in re.finditer(r"^(\w{3}) (\d+):(\d+) ?(.*)$", t.replace("\r", ""), re.M)}


def ebible():
    drop = r" ?\[\d Kings \d+\]| ?The [Pp]rayer of Jeremias the [Pp]rophet\.?$|^(?:Alleluia|[A-Z]{2,6})\. (?=[A-Z])"        # references and headings that slipped into verses
    return {k: re.sub(drop, "", x) if k[0] in ("PSA", "LAM") else x for k, x in vpl("engDRA").items()}


def gutenberg(E):
    """(verses, what stands before the first one: the titles of psalms), under the same numbers as E: some psalms begin again at 1, some verses run together, one number is there twice."""
    t = (SRC / "pg1581.txt").read_text("utf-8-sig"); t = t[t.index("Genesis Chapter 1\n"):t.index("THE PRAYER OF MANASSES KING")]
    code, out, titles, at, plus, heads = dict(zip(OLD, BOOKS)), {}, {}, None, 0, []
    for para in re.split(r"\n\s*\n", t):
        para = re.sub(r"\s+", " ", para.strip())
        if m := re.fullmatch(r"(.*) Chapter (\d+)", para): at, plus, heads = (code[m[1]], int(m[2])), 0, []; continue
        if para.startswith("Psalm 10 according to the Hebrews"): plus = 21; continue
        if not (m := re.match(r"(\d+)a?:(\d+)\. ?(.*)", para)): heads.append(para); continue
        n, x = int(m[2]), re.sub(r" ?\[\d Kings,? [\d.]+\]\.?", "", m[3])
        if at == ("PSA", 113) and n == 1 and (*at, 1) in out: plus = 8
        k = (*at, n + plus + {("PSA", 115): -9, ("PSA", 147): -11}.get(at, 0))
        if at[0] == "PSA":
            if k[2] == 1 and len(heads) > 2: titles[at] = heads[2]
            if x.startswith("Alleluia. "): titles[at], x = "Alleluia.", x[10:]
        if k == ("BAR", 6, 1): titles[at] = heads[1]                                    # "A copy of the epistle that Jeremias sent": it has no number either, and is on all six pages
        if k in out: out[k[0], k[1], k[2] - 1] += " " + out[k]
        out[k] = x
    for k in E:
        if k not in out and (p := (k[0], k[1], k[2] - 1)) in out:                       # split where E's verse begins
            first = " ".join(E[k].split()[:5]).rstrip(",:"); a, s, b = out[p].partition(first if first in out[p] else first[0].lower() + first[1:])
            if s: out[p], out[k] = a.strip(), s + b
    return out, titles


def parse(s):
    """words, and the marks before each of them and after the last"""
    s = s.translate(PLAIN); words, gaps, at = [], [], 0; keep = lambda g: re.sub(rf"[^{re.escape(MARKS)}]", "", g)
    for m in WORD.finditer(s): words.append(m[0]); gaps.append(keep(s[at:m.start()])); at = m.end()
    return words, [*gaps, keep(re.split(r"\d", s[at:])[0])]


def low(ws): return [w.lower().rstrip("'") for w in ws]


def find(args):
    """Walk through one scan and cut out every verse with its surroundings: a verse and its place share rare triples of words, and places come in order."""
    name, keys, texts = args
    t = (SRC / f"{name}_djvu.txt").read_text("utf-8", "replace"); t = re.sub(r"[-¬\xad]\s*\n\s*(?=[a-z])", "", t).translate(PLAIN)
    words, gaps, at = [], [], 0
    for m in WORD.finditer(t): words.append(m[0]); gaps.append(t[at:m.start()]); at = m.end()
    gaps.append(""); w = low(words); idx = collections.defaultdict(list); rows = []
    for i in range(len(w) - 2): idx[w[i], w[i + 1], w[i + 2]].append(i)
    for k in keys:
        v = low(parse(texts[k])[0]); c = collections.Counter()
        for i in range(len(v) - 2):
            hits = idx.get((v[i], v[i + 1], v[i + 2]), ())
            if len(hits) <= 40:
                for h in hits: c[(h - i) // 6 * 6] += len(hits) ** -.5
        rows.append((len(v), c.most_common(6)))
    prev, back = [(0, 0.0)], []
    for n, cs in rows:
        cur = [(p, *max((s0 + s - (min(4, abs(p - p0) / 4000) if p >= p0 - 30 else 30), j) for j, (p0, s0) in enumerate(prev))) for p, s in cs]
        s, j = max((s0 - .5, j) for j, (p0, s0) in enumerate(prev)); cur.append((prev[j][0], s, j)); back.append(cur); prev = [(p, s) for p, s, _ in cur]
    j = max(range(len(prev)), key=lambda j: prev[j][1]); out = {}
    for i in range(len(rows) - 1, -1, -1):
        p, _, up = back[i][j]
        if j < len(rows[i][1]):
            a, b = max(0, p - 12), p + rows[i][0] + 90
            out[keys[i]] = words[a:b], [re.sub(rf"[^{re.escape(MARKS)}]", "", re.split(r"\d", g)[0]) if x else "" for x, g in enumerate(gaps[a:b + 1])]
        j = up
    return name, out


weigh = lambda ns: sum(SCANS[n] for n in ns)
@functools.lru_cache(4000)
def lows(n, k): return low(S[n][k][0]) if k in S[n] else None


def shape(s):
    """Letters a scanner takes for one another, folded together."""
    s = s.replace(" ", "")
    for a, b in (("cl", "d"), ("rn", "m"), ("ri", "n"), ("li", "h"), ("ii", "u"), ("tl", "d"), ("in", "m"), ("ni", "m"), ("vv", "w")): s = s.replace(a, b)
    return s.translate(str.maketrans("hecyltrvqgj", "bcoviiiugqi"))


def read(k, left, right, size):
    """{scan: the words between these neighbours}"""
    out = {}
    for n in S:
        if not (win := lows(n, k)): continue
        for c in (3, 2, 1):
            l, r = left[-c:], right[:c]; at = None
            if c == 1 and len("".join(l + r)) < 7: continue
            starts = [x + len(l) for x in range(len(win) - len(l) + 1) if win[x:x + len(l)] == l] if l else []
            if l and r: at = min(((j - i, i, j) for i in starts for j in range(i, min(len(win) - len(r), i + size + 9) + 1) if win[j:j + len(r)] == r), default=None); at = at and at[1:]
            elif l: at = (starts[0], starts[0] + size) if starts else None
            elif r: at = next(((x - size, x) for x in range(size, len(win) - len(r) + 1) if win[x:x + len(r)] == r), None)
            if at: out[n] = " ".join(win[at[0]:at[1]]); break
    return out


def places(a, b):
    """[parts]: where two versions of a verse differ; differences with less than three equal words between them are one place"""
    out, cur = [], []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op != "equal": cur.append((i1, i2, j1, j2, False))
        elif cur and i2 - i1 <= 2: cur.append((i1, i2, j1, j2, True))
        elif cur: out.append(cur); cur = []
    if cur: out.append(cur)
    for p in out:
        while p[-1][4]: p.pop()
    return out


def settle(k, a, b, parts):
    """'EG...': which copy to follow in each part, as most of the printed pages have it"""
    diff = sum(not p[4] for p in parts); combos = ["".join(c) for c in itertools.product("EG", repeat=diff)] if diff <= 7 else ["E" * diff, "G" * diff]; text = {}
    for c in combos:
        it = iter(c); text.setdefault(" ".join(w for p in parts for w in (b[p[2]:p[3]] if not p[4] and next(it) == "G" else a[p[0]:p[1]])), c)
    votes = collections.defaultdict(set); done = set(); other = {}
    left, right = a[:parts[0][0]], a[parts[-1][1]:]; near = lambda r: any(difflib.SequenceMatcher(None, t, r).ratio() > .5 for t in text if t)
    for size in sorted({len(t.split()) for t in text}, reverse=True):               # at the edge of a verse nothing fits everywhere: it counts last, and not beside a garbled something
        for n, r in read(k, left, right, size).items():
            if n in done: continue
            if r in text and (r or left and right or not near(other.get(n, ""))): votes[r].add(n); done.add(n)
            elif r not in text and n not in other: other[n] = r
    rank = sorted(votes, key=lambda r: (-weigh(votes[r]), r)); g = " ".join(b[parts[0][2]:parts[-1][3]]); best = rank[0] if rank else None
    if best is None or "sicle" in g and re.sub("sicle", "side", g) == best: return "G" * diff
    for r in rank[1:]:                              # a scanner's slip looks like the printed word: one page that reads the other one is enough
        if r.replace(" ", "") != best.replace(" ", "") and shape(r) == shape(best) and text[r].count("G") > text[best].count("G"): best = r; break
    return text[best]


def dress(k):
    """One verse: its words, then how they are written and which marks stand between them, by the same pages."""
    (ew, eg), (gw, gg) = parse(E[k]), parse(G[k]); a, b = low(ew), low(gw); items = []; i0 = j0 = 0       # items: word, forms in E and G, marks before it in E and G
    same = lambda i1, i2, j1: [(a[i], ew[i], gw[j], eg[i], gg[j]) for i, j in zip(range(i1, i2), range(j1, j1 + i2 - i1))]
    for parts in places(a, b):
        items += same(i0, parts[0][0], j0); it = iter(settle(k, a, b, parts))
        for i1, i2, j1, j2, eq in parts:
            if eq: items += same(i1, i2, j1)
            elif next(it) == "E": items += [(a[i], ew[i], ew[i], eg[i], gg[j1] if i == i1 else eg[i]) for i in range(i1, i2)]
            else: items += [(b[j], gw[j], gw[j], eg[i1] if j == j1 else gg[j], gg[j]) for j in range(j1, j2)]
        i0, j0 = parts[-1][1], parts[-1][3]
        if i0 == 0: eg[0] = gg[j0]                 # words that E lacks at the head of a verse: E knows no mark behind them
    items += same(i0, len(a), j0); tw = [x[0] for x in items]; at = {}; out = ""
    if any(e != g or m != n for _, e, g, m, n in items) or eg[-1] != gg[-1]:
        for n in S:                                 # {index of a word here: index of the same word on the page}
            if win := lows(n, k): at[n] = {m.a + x: m.b + x for m in difflib.SequenceMatcher(None, tw, win, autojunk=False).get_matching_blocks() if m.size >= 2 or len(tw) < 4 for x in range(m.size)}
    def vote(kind, e, g, see):
        c = collections.Counter()
        for n, d in at.items():
            if (s := see(n, d)) is not None: c[s] += SCANS[n]
        pick = e if c[e] > c[g] else g if c[g] > c[e] else e if kind == "mark" else min(e, g, key=lambda f: f[:1].isupper())
        return top if kind == "mark" and c and (top := max(c, key=c.get)) and c[top] >= 5 and c[top] > c[pick] else pick       # the page may have a mark that neither copy has
    for i, (w, e, g, m, n) in enumerate([*items, ("", "", "", eg[-1], gg[-1])]):
        if e != g: e = max((e, g), key=lambda f: f[0].isupper()) if i == 0 and e.lower() == g.lower() else vote("form", e, g, lambda s, d: S[s][k][0][d[i]] if i in d else None)
        if m != n or not i:
            if i < len(items): m = vote("mark", m, n, lambda s, d: S[s][k][1][d[i]] if i in d and d.get(i - 1) == d[i] - 1 else None) if i else "(" * ("(" in m)
            else: m = vote("mark", m, n, lambda s, d: S[s][k][1][d[i - 1] + 1] if i - 1 in d else None)
        if m == "-" and w and i: out += "-" + e; continue
        shut, opened = re.fullmatch(r"([^(]*)(.*)", m.replace("-", "")).groups()
        out += shut + (" " if i and w else "") + opened + e
    return out


# read off the pages: where both copies have the same slip, where a scanner's reading cannot decide, and one spelling where printers divide. The sentence in Mark 8 is only in Kenedy's and in one of the two Murphys: a line that the others lost.
# Lines seven and eight are places where the neighbours of a word led settle astray, mostly because a phrase comes twice in the verse. They were found by laying every whole verse on all six pages afterwards.
# The last three are what a second reader found on the pages of the edition of 1899 itself: words first, then marks, where eBible's copy or a page of 1914 agrees
FIXES = """
GEN 48:11 shewn > shewed | NUM 23:4 everyone > every one | EXO 31:17 It is an everlasting covenant, and a perpetual sign Between > Between | LEV 3:8 of the victim > of his victim | EXO 16:20 putrified > putrefied | EXO 16:24 putrify > putrefy | DEU 5:25 comsume > consume
JDG 4:10 Nephthali > Nephtali | JDG 6:13 the hand of > the hands of | 2SA 14:12 hand maid > handmaid | 2KI 10:6 at this time > this time
JOB 7:4 shall arise > shall I arise | JOB 7:11 month > mouth | JOB 13:23 offenses > offences | JOB 25:1 and I said > and said | PSA 138:12 all the day > as the day
PRO 20:14 naught, it is naught > nought, it is nought | ISA 64:1 That > O that | SIR 37:13 laborer > labourer | ZEC 14:10 wine-presses > winepresses
1MA 10:40 sickles > sicles | 1MA 10:42 sickles > sicles | MAT 10:25 good man > goodman | MAT 19:19 neighbor > neighbour | MAR 7:8 washing > washings
MAR 8:6 And taking > And he commanded the multitude to sit down upon the ground. And taking | LUK 22:35 anything > any thing | LUK 24:37 frightened > frighted | PSA 68:2 SAVE > Save | ROM 12:1 BESEECH > beseech | ACT 16:19 market place > marketplace | 1CO 2:2 anything > any thing | 1CO 14:35 anything > any thing | GAL 5:16 fulfill > fulfil
EXO 18:10 hand of Egypt > hand of the Egyptians, who hath delivered his people out of the hand of Egypt | EXO 27:10 engraving of silver > engraving shall be of silver | EXO 32:20 strewed > strowed | 2SA 15:2 such tribe > such a tribe | PSA 118:149 me according to thy mercy > me according to thy judgment
ISA 28:13 again; expect, expect again > again: expect, expect again; expect, expect again | JER 8:1 bones of the priests > bones of the priests, and the bones of the prophets
NUM 26:12 Jachim, of him is the family of the Jachimites > Jachin, of him is the family of the Jachinites | 1SA 17:28 earnest > camest | JOB 12:16 deceivers > deceiver | JOB 13:8 this person > his person | JOB 14:8 roots > root | 1MA 11:49 minds > mind
JOS 10:28 destroyed it with > destroyed it, with | JDT 15:7 exceedingly, > exceedingly. | SIR 12:10 enemy for > enemy: for | SIR 14:24 door. > door: | LAM 1:6 pastures; > pastures: | EZE 12:18 trouble and > trouble: and | MAT 10:21 the son; > the son: | MAT 15:29 Galilee: and > Galilee. And
MAT 17:19 remove: > remove; | MAT 18:8 foot, scandalize > foot scandalize | MAR 8:20 him. Seven > him, Seven | LUK 5:23 say. Thy > say, Thy | 1CO 10:26 Lord's and > Lord's, and | REV 17:8 beast which > beast, which | REV 19:6 saying. Alleluia > saying, Alleluia
"""
FIRST = {("PSA", 115): 10, ("PSA", 147): 12}                # these two psalms go on counting where the one before them stops


def settled():
    """{(book, chapter, verse): text}, in the order and with the numbers of the printed book"""
    global E, G, S
    E = ebible(); G, titles = gutenberg(E); keys = [k for k in E if k in G]; assert len(keys) == len(E) == len(G), set(E) ^ set(G)
    with POOL(6) as pool: S = dict(pool.map(find, [(n, keys, G) for n in SCANS], chunksize=1))
    S = {n: S[n] for n in SCANS}; T = {k: re.sub(r"\b([Tt])o-?(day|morrow)\b", r"\1o \2", dress(k)) for k in keys}       # two words on every page but one
    for b, c, v, old, new in re.findall(r"(\w{3}) (\d+):(\d+) (.+?) > (.+?)(?: \| |\n)", FIXES):
        k = b, int(c), int(v); assert T[k].count(old) == 1, (k, old, T[k]); T[k] = T[k].replace(old, new)
    for p in (109, 138, 144): titles["PSA", p] = re.match(r".*?\.", G["PSA", p, 1])[0]; assert not T["PSA", p, 1].startswith(titles["PSA", p]), p
    for k, t in titles.items(): T[*k, 1] = f"{t} {T[*k, 1]}"
    return {(b, c, v + FIRST.get((b, c), 1) - 1): T[b, c, v] for b, c, v in sorted(T, key=lambda k: (BOOKS.index(k[0]), k))}      # eBible has the books in another order


# ---- part two: the numbers --------------------------------------------------------------------------

STOP = set("the and of to that in he shall unto for i his a they be is him not them with it all thou thy was which my me said have from as were their you will thee by are but this then so out up who or hath had an we your into upon when these there her she our no if at also us ye on do did let may one o".split())
ENDS = ("ings", "ing", "edst", "est", "eth", "ed", "es", "s")


def stems(texts):
    """[[stem of each word]]: plain words without endings, names by their consonants (Nabuzardan is Nebuzaradan)"""
    seen = {w for x in texts for w in parse(x)[0] if w[0].islower()}; out = []
    for x in texts:
        row = []
        for w in parse(x)[0]:
            l = w.lower().replace("'s", "").replace("'", "")
            if l in STOP: continue
            if w[0].isupper() and w.lower() not in seen:
                l = l.replace("ph", "f").replace("ch", "k").replace("sh", "s").replace("th", "t"); l = l[0].translate(str.maketrans("ycqzjeaou", "ikksiaaaa")) + re.sub(r"[aeiouyhjw]", "", l[1:]).translate(str.maketrans("cqzv", "kksb")); l = "^" + re.sub(r"(.)\1+", r"\1", l)[:4]
            else:
                l = next((l[:-len(e)] for e in ENDS if l.endswith(e) and len(l) - len(e) >= 3), l); l = l.rstrip("e").replace("ph", "f").replace("ough", "o")[:5]
            row.append(l)
        out.append(row)
    return out


def modern(name):
    """{book: [(chapter, verse, text)]} of a modern Bible in one volume with the additions: titles of psalms are verse 0, Daniel's and Esther's additions stand where this book has them"""
    t = vpl(name); out = collections.defaultdict(list)
    with zipfile.ZipFile(SRC / f"{name}_usfm.zip") as z: psalms = z.read(next(n for n in z.namelist() if "PSA" in n)).decode("utf-8-sig")
    heads = {}
    for part in re.split(r"\\c ", psalms)[1:]:
        if m := re.search(r"\\d (.*)", part): heads[int(re.match(r"\d+", part)[0])] = re.sub(r"\\f .*?\\f\*|\\\+?\w+\*?|\|[^\\]*", "", m[1]).strip()
    for (b, c, v), x in t.items():
        if b == "PSA" and v == 1 and c in heads:
            n = len(re.findall(r"\w+", heads[c])); cut = [m.end() for m in re.finditer(r"\w+", x)][n - 1]; out[b].append((c, 0, x[:cut])); x = x[cut:]
        if b == "ROM" and c == 14 and v > 23: c, v = 16, v + 1
        if b == "REV" and (c, v) == (12, 18): continue
        out[b].append((c, v, x))
    out["ROM"].sort(key=lambda r: r[:2])
    kjv = t if name == "eng-kjv" else vpl("eng-kjv")
    if name == "eng-kjv": out["EST"] += out.pop("ESG")
    song = [(3, 23 + v, x) for (b, c, v), x in kjv.items() if b == "PRA"]; own = out["DAN"]
    out["DAN"] = [r for r in own if r[:2] <= (3, 23)] + song + [r for r in own if r[:2] > (3, 23)] + [(n, v, x) for n, a in ((13, "SUS"), (14, "BEL")) for (b, c, v), x in kjv.items() if b == a]
    return {b: out[b] for b in BOOKS}


def lineup(args):
    """Two versions of one book: first verse against verse, then word against word near that path. Gives {(own verse, modern verse): weight of the words they share}."""
    b, own, new = args
    A, B = stems([x for *_, x in own]), stems([x for *_, x in new]); df = collections.Counter(w for r in A + B for w in set(r)); N = len(A) + len(B); idf = {w: math.log(1 + N / n) for w, n in df.items()}
    ca, cb = [collections.Counter(r) for r in A], [collections.Counter(r) for r in B]; sa, sb = [sum(idf[w] for w in r) + 1e-6 for r in A], [sum(idf[w] for w in r) + 1e-6 for r in B]
    n, m = len(A), len(B); wide = 110 if b in ("PSA", "SIR", "TOB", "JDT", "EST") else 45; rows = [dict() for _ in range(n + 1)]
    moves = ((1, 1, 0), (1, 2, .175), (2, 1, .175), (2, 2, .375), (1, 3, .45), (3, 1, .45), (1, 0, .25), (0, 1, .25))
    @functools.lru_cache(None)
    def share(i, p, j, q):
        x = sum(ca[i:i + p], collections.Counter()); y = sum(cb[j:j + q], collections.Counter())
        return 2 * sum(idf[w] * min(c, y[w]) for w, c in x.items() if w in y) / (sum(sa[i:i + p]) + sum(sb[j:j + q]))
    for i in range(n + 1):
        mid = round(i * m / n)
        for j in range(max(0, mid - wide), min(m, mid + wide) + 1):
            top = (0.0, None) if i == j == 0 else None
            for p, q, cost in moves:
                if i >= p and j >= q and (prev := rows[i - p].get(j - q)):
                    s = prev[0] - cost + ((share(i - p, p, j - q, q) + .12) * (p + q) / 2 if p and q else 0)
                    if top is None or s > top[0]: top = (s, (p, q))
            if top: rows[i][j] = top
    i, j, reach = n, m, [None] * n
    while i or j:
        p, q = rows[i][j][1]
        for x in range(i - p, i): reach[x] = (j - q, j)
        i, j = i - p, j - q
    wa = [(w, x) for x, r in enumerate(A) for w in r]; wb = [(w, x) for x, r in enumerate(B) for w in r]; starts = [0]
    for r in B: starts.append(starts[-1] + len(r))
    W, back, before, lo0 = collections.Counter(), [], [0.0], 0                         # word against word: the most weight, in order
    for w, x in wa:
        a, z = reach[x]; lo, hi = max(lo0, starts[max(0, a - 2)]), starts[min(m, z + 2)]; row = [0.0] * (hi - lo + 1); mark = bytearray(hi - lo + 1)
        get = lambda j: before[min(max(j - lo0, 0), len(before) - 1)] if j >= lo0 else 0.0
        row[0] = get(lo)
        for j in range(lo + 1, hi + 1):
            up, left = get(j), row[j - lo - 1]; best, how = (up, 0) if up >= left else (left, 1)
            if wb[j - 1][0] == w and (d := get(j - 1) + idf[w]) > best: best, how = d, 2
            row[j - lo] = best; mark[j - lo] = how
        back.append((lo, mark)); before, lo0 = row, lo
    i, j = len(wa), len(wb)
    while i > 0 and j > 0:
        lo, mark = back[i - 1]; j = min(j, lo + len(mark) - 1)
        if j <= lo: i -= 1; continue
        how = mark[j - lo]
        if how == 2: W[wa[i - 1][1], wb[j - 1][1]] += idf[wa[i - 1][0]]; i, j = i - 1, j - 1
        elif how == 1: j -= 1
        else: i -= 1
    key = lambda rows, x: rows[x][:2]
    return b, {(key(own, x), key(new, y)): w for (x, y), w in W.items()}, {key(own, x): s for x, s in enumerate(sa)}, {key(new, y): s for y, s in enumerate(sb)}


HAND = {                                                      # what no path in order can find
    "GEN": {(21, 32): [(21, 32)], (21, 33): [(21, 32), (21, 33)]}, "NUM": {(16, 43): [(16, 42), (16, 43)], (16, 44): [(16, 44)]},
    "DEU": {(14, v): [(14, v)] for v in range(12, 19)},                                   # a list of birds that nobody translates alike
    "EST": {(15, v): [] for v in (1, 2, 3)} | {(16, v): [(16, v)] for v in (9, 10)},      # Mardochai's message stands only here
    "PSA": {(145, 1): [(146, 0)]},                                                        # a title that the others do not have
    "WIS": {(2, 3): [(2, 3), (2, 4)], (2, 4): [(2, 4)]},                                  # our name and our time, the other way round
    "DAN": {(3, v): [] for v in range(24, 91)} | {(3, v): [(3, v - 67)] for v in range(91, 98)},      # the song in the furnace: without it the others go on counting from 3:23
    "MAT": {(5, 4): [(5, 5)], (5, 5): [(5, 4)]},                                          # the meek and those who mourn change places
    "PHI": {(1, 16): [(1, 16)], (1, 17): [(1, 17)]},                                      # Paul's two parties: in this order in newer Bibles, the other way round in the King James
    "3JO": {(1, 14): [(1, 14), (1, 15)]}, "REV": {(12, 18): [(12, 18)]}}                  # verses that newer Bibles have and the King James has not
READ = {                                                    # the Latin of these three goes back to other copies than the Greek: some of it stands in another order and some only here. Where the words alone lead astray, both were read; written like the differences in the file
    "TOB": "1:1=1:1+1:2 1:2=1:2+1:3 1:3=1:3 1:15=+1:14 1:16=1:14 1:17=1:14 1:19=1:16 3:9=3:9 3:10=3:10 3:11=3:11 3:12=3:11 3:13=3:11 5:3=5:3 5:4=5:3 6:19=6:17+6:16 6:21=+6:17 7:10=7:9+7:11 7:11=7:10+7:11 8:15=8:13 8:16=8:14-15 9:3=9:2 9:5=9:3 9:9=9:6 9:11-12=+9:6 "
           "10:1=10:1+10:2 10:2=10:2 11:15=11:13 11:18=11:16-17 11:19=+11:17 12:4=12:4+12:2 13:13=13:11 13:20=13:16 14:13=14:11+14:10",
    "JDT": "1:12=1:12+1:13-16 2:1=2:1 2:5=2:5-6+2:7-10 2:6=2:11+2:12-13 2:8=2:16-17 3:4=3:3 3:5=3:4 3:6=3:4+3:5 3:9=3:7 3:11=+3:7 4:3=4:4+4:3 4:11=+4:13 4:14=4:13 4:15=4:14+4:15 4:16=4:15 5:12=5:13 5:13=+5:13 5:14=5:14 5:15-19=+5:14 5:20=5:15-16 "
           "5:29=+5:24 6:1=6:1 6:4=6:4,6:6+6:5 6:6=6:7-8 6:19=6:21 6:20=6:21 6:21=6:21 7:1-5=7:1-5 7:6=7:6-7 7:7=+7:7 7:8=7:8-10 7:9=7:11-13+7:14-15 7:10=7:16-17+7:18 7:11=7:20-21+7:19 7:12=7:23+7:22 7:24=7:30 7:25=7:31+7:32 8:12=8:14+8:13 8:13=8:15 "
           "8:14=+8:15 8:17=8:17 8:20=8:21+8:22-23 8:21=8:24 8:22=8:26+8:25 8:23=8:26 8:24-25=+8:26 8:26=8:27 8:27=8:27 8:29=8:31+8:29-30 9:3=9:4+9:3 10:3=10:3-4 10:4=+10:4 10:17=10:20+10:18 10:18=10:19 10:19=10:21+10:22 10:20=10:23 11:3=11:3+11:4 "
           "11:4=11:5-6 11:12=11:13,11:15+11:14 11:15=11:18-19 13:27=14:6+14:5 13:28=14:5 13:29=14:6 13:30=14:7 13:31=14:7+14:8-9 14:1-3=14:1-3 14:4=14:3 14:5=14:4 14:6-8=14:10-12 14:9-10=+14:12 14:11=14:13+14:12 14:12=14:13 15:4=+15:3 15:14=15:11 "
           "15:15=15:12-13 16:3=16:3",
    "SIR": "1:16=1:14-15 1:23=1:18+1:19 7:9=7:10 7:10=7:10 7:11=7:9 9:22=9:16 9:23=9:15 12:5=12:7 12:6=12:5 12:7=12:6+12:5 14:18=14:17+14:18 16:15=16:14+16:15-16 16:16=16:17 17:1=17:1+17:3 17:2=17:3+17:1 17:3=17:2 17:14=17:17+17:16 17:15=17:17+17:18 20:2=20:4 20:3=20:4 20:4=20:3 22:9=22:8+22:9-10 22:10=22:11 24:34=+24:24 26:23=26:18 "
           "26:24=+26:19-27 26:25=26:28 26:26=26:28 26:27=26:28 37:7=37:10 37:12=37:11 51:2=51:1+51:2"}
SEEN = {                                                    # A second reader laid six other Bibles beside it (README.md names them). A clause that stands in the next verse here, or is said in other words, was missed above; and now and then a like word stood for a clause that is not there. Written the same way
    "GEN": "17:4=17:4+17:3 26:10=26:10+26:11 29:11=29:11+29:10 30:5=30:5+30:4 31:19=31:19 36:39=36:39 37:30=37:30+37:29 41:47=41:47+41:48 42:25=42:25+42:24 49:32=49:33",
    "EXO": "3:8=3:8+3:7 11:9=11:9+11:8 14:20=14:20+14:19 25:24=25:24 26:33=26:33 29:8=29:8+29:9 32:31=32:31+32:32 40:11=40:11+40:10", "LEV": "3:10=3:10+3:9 8:8=8:8+8:7 11:17=11:17 13:35=13:35 23:35=23:35+23:36",
    "NUM": "3:6=3:6+3:7 8:15=8:15+8:16 15:4=15:4 26:38=26:38+26:37 31:17=31:17 34:5=34:5 35:18=35:18 36:10=36:10+36:9", "DEU": "2:5=2:5+2:4 15:5=15:5+15:6", "JOS": "3:17=3:17+3:16 19:2=19:2+19:1",
    "JDG": "2:16=2:16+2:17 5:21=5:21 9:16=9:16+9:17 20:16=20:16+20:15", "RUT": "4:3=4:3+4:2", "1SA": "5:5=5:5+5:4 5:12=5:12+5:11 9:3=9:3+9:4 15:12=15:12 24:14=24:13+24:14 25:32=25:32+25:33",
    "2SA": "3:8=3:8+3:7 5:16=5:16+5:15 23:10=23:10+23:9 24:6=24:6+24:5 24:21=24:21+24:20", "1KI": "10:7=10:7+10:6 20:10=20:10+20:9", "2KI": "16:12=16:12+16:13 23:1=23:1+22:20", "1CH": "3:7=3:7+3:6 7:20=7:20+7:21 8:31=8:31",
    "2CH": "4:22=4:22+5:1", "NEH": "11:34=11:34+11:35 12:6=12:6+12:7 12:35=12:36+12:37", "EST": "11:5=11:5+11:4 14:14=14:14+14:15", "JOB": "9:27=9:27 11:19=11:19 22:3=22:3 30:5=30:5",
    "PSA": "5:5=5:3+5:4 5:6=5:4+5:5 5:7=5:6+5:5 9:16=9:15+9:14 9:30=10:9+10:8 17:48=18:47+18:48 21:25=22:24+22:23 26:6=27:6+27:5 28:1=29:0-1 28:2=29:2+29:1 34:16=35:16+35:15 38:5=39:4+39:3 44:5=45:4+45:3 44:10=45:9+45:8 48:11=49:10+49:9 58:5=59:3+59:4 58:6=59:5+59:4 68:21=69:20+69:19 72:22=73:22 72:23=73:23+73:22 72:24=73:24+73:23 73:10=74:10 83:8=84:7+84:6 84:5=85:4 89:5=90:5 89:6=90:6+90:5 94:11=95:11+95:10 100:4=101:4+101:3 110:7=111:7+111:6 118:24=119:24 123:5=124:5+124:4 148:12=148:12+148:13",
    "PRO": "1:3=1:3+1:2 25:8=25:8+25:7", "ECC": "1:10=1:10+1:9 7:30=7:29+8:1", "SOL": "5:1=5:1+4:16", "WIS": "3:6=3:6+3:7 4:14=4:14+4:15 7:1=7:1+7:2 7:21=7:21+7:22 10:2=10:2+10:1 10:19=10:19+10:20 16:6=16:6+16:5",
    "ISA": "3:22=3:22 65:14=65:14+65:13", "JER": "39:15=39:15+39:16", "BAR": "2:22=2:22+2:23 6:18=6:19+6:20 6:25=6:26+6:27 6:56=6:57+6:58", "EZE": "40:8=40:8+40:7 40:9=40:9 41:24=41:24",
    "DAN": "13:13=13:13+13:14 13:27=13:27+13:28 13:38=13:38+13:39 14:40=14:41+14:42", "HOS": "6:1=6:1+5:15", "MIC": "5:11=5:11-12 5:12=5:13",
    "1MA": "2:31=2:31+2:32 5:47=5:47+5:48 8:1=8:1+8:2 8:3=8:3+8:4 9:46=9:46+9:47 9:49=9:49+9:50 10:29=10:29+10:30 10:36=10:36+10:37 10:62=10:62+10:63 10:75=10:75+10:76 11:48=11:48+11:47 11:70=11:70+11:69 14:24=14:24+14:25 14:27=14:27+14:28 14:28=14:28+14:29",
    "2MA": "1:16=1:16+1:15 2:1=2:1+2:2 4:4=4:4+4:5 5:24=5:24+5:23 7:3=7:3+7:4 7:15=7:15+7:16 8:26=8:26+8:25 11:8=11:8+11:7 12:5=12:5+12:6 13:8=13:8+13:7 13:23=13:23+13:22 14:6=14:6+14:5 14:32=14:32+14:33 15:23=15:23+15:24",
    "MAR": "2:2=2:2+2:1 3:12=3:12+3:11 3:20=3:20+3:19", "LUK": "3:23=3:23+3:24 6:18=6:18+6:17 16:27=16:27+16:28", "JOH": "7:20=7:20+7:19",
    "ACT": "2:11=2:11+2:10 7:59=7:60+8:1 9:28=9:28+9:29 10:47=10:47+10:46 24:19=24:19+24:18 28:1=28:1+28:2", "ROM": "3:26=3:26+3:25 5:9=5:9+5:8 7:10=7:10+7:9 9:12=9:12+9:11", "1CO": "3:2=3:2+3:3 3:4=3:4+3:5",
    "2CO": "6:18=6:18+6:17 8:13=8:13+8:14", "GAL": "2:19=2:19+2:20 4:13=4:13+4:14", "EPH": "2:14=2:14+2:15", "PHI": "2:7=2:7+2:8 4:22=4:22+4:21", "COL": "1:22=1:22+1:21", "1TH": "1:2=1:2+1:1 2:12=2:12+2:11",
    "JAM": "4:13=4:13+4:12", "1PE": "3:16=3:16+3:15", "REV": "2:28=2:28+2:27 12:18=12:18+13:1 17:9=17:9+17:10"}
NONE = {("GEN", (49, 32))}                                   # that the field was bought of the sons of Heth: the Latin goes from verse 31 to verse 33


def verses(s):
    """'12:16,13:1-2' is [(12, 16), (13, 1), (13, 2)]"""
    return [(int(c), v) for part in s.split(",") if part for c, _, vs in [part.partition(":")] for a, _, z in [vs.partition("-")] for v in range(int(a), int(z or a) + 1)]


def related(new, lines):
    """{book: {own verse: (the modern verses it goes by, others that stand in it as well)}}: one path from the first pair of verses to the last, that leaves nothing out."""
    def psalm(p, q): return q == p if p < 9 or p > 147 else q in (9, 10) if p == 9 else q in (114, 115) if p == 113 else q == 116 if p in (114, 115) else q == 147 if p in (146, 147) else q == p + 1
    out = {}
    for b in BOOKS:
        names = [n for n in new if (n, b) in lines]; own = list(lines["eng-kjv", b][1]); mod = [r[:2] for r in new["eng-kjv"][b]]; W, full = collections.Counter(), collections.Counter()
        if b == "SIR": mod = sorted({*mod, *(r[:2] for r in new["eng-web"][b])})          # chapter 33 as newer Bibles divide it
        im = {m: i for i, m in enumerate(mod)}
        for n in names:
            for (v, m), w in lines[n, b][0].items():
                k = float(n == "eng-web") if b == "SIR" and m[0] == 33 else float(n == "eng-kjv") if b == "MAT" and m in ((23, 13), (23, 14)) else 1 / len(names)      # the other one has those two the other way round
                if k: W[v, m] += w * k
            for m, w in lines[n, b][2].items():
                if m in im: full[im[m]] = max(full[im[m]], w)
        near = [{} for _ in own]; tm = collections.Counter(); iv = {v: i for i, v in enumerate(own)}
        for (v, m), w in W.items(): near[iv[v]][im[m]] = w; tm[im[m]] += w
        n, k = len(own), len(mod); lo, hi, reach = [0] * n, [k - 1] * n, 0                  # a band round the pairs that have evidence
        gain = lambda i, j: -99 if b == "PSA" and not psalm(own[i][0], mod[j][0]) else near[i].get(j, 0) / max(tm[j], .4 * full[j], 16) - .3 + .05 * (own[i] == mod[j])
        for i in range(n): reach = max([reach, *near[i]]); hi[i] = min(k - 1, reach + 8)
        reach = k - 1
        for i in range(n - 1, -1, -1): reach = min([reach, *near[i]]); lo[i] = max(0, reach - 8)
        prev, back = {}, []
        for i in range(n):
            cur, how = {}, {}
            for j in range(lo[i], hi[i] + 1):
                opts = [(d[x], h) for d, x, h in ((prev, j - 1, 2), (prev, j, 1), (cur, j - 1, 0)) if x in d] or ([(0.0, 3)] if i == j == 0 else [])
                if opts: s, how[j] = max(opts); cur[j] = s + gain(i, j)
            prev = cur; back.append(how)
        i, j, cells = n - 1, k - 1, collections.defaultdict(list)
        while True:
            cells[own[i]].insert(0, mod[j]); h = back[i][j]
            if h == 3: break
            i, j = i - (h > 0), j - (h != 1)
        for v, ms in HAND.get(b, {}).items():
            for x in own:
                if x not in HAND[b]: cells[x] = [m for m in cells[x] if m not in ms] or cells[x]
            cells[v] = list(ms)
        held = collections.Counter(m for v in own for m in cells[v]); weight = {v: max(lines[x, b][1][v] for x in names) for v in own}; out[b] = {}
        for v in own:
            by = [m for m in cells[v] if held[m] == 1] or [m for m in cells[v] if m == v] or cells[v][-1:]      # a verse goes by what it has alone, else by its own number, else by the last
            if b in READ and len(cells[v]) == 1 and held[by[0]] > 1 and W[v, by[0]] < .06 * weight[v]: by = []
            if (b, v) == ("3JO", (1, 14)): by = [v]
            out[b][v] = by, [m for m in cells[v] if m not in by]
        for item in f"{READ.get(b, '')} {SEEN.get(b, '')}".split():
            mine, theirs = item.split("="); by, _, also = theirs.partition("+"); mine, by = verses(mine), verses(by)
            for k, v in enumerate(mine): out[b][v] = by if len(mine) == 1 else by[k:k + 1], verses(also)
        lost = {m for m in mod if (b, m) not in NONE} - {m for by, also in out[b].values() for m in by + also}; assert not lost or b == "DAN" and all(c == 3 and v > 30 for c, v in lost), (b, lost)      # those are the song in the furnace
    return out


def other_words(T, new, rel):
    """'Noah=Noe ...': names and spellings that modern Bibles have and this one has not, each with the word that stands in the same verses here"""
    plain = lambda x: {re.sub(r"'s?$", "", w) for w in WORD.findall(x.translate(PLAIN))}
    own = {k: plain(x) for k, x in T.items()}; at = collections.defaultdict(set); held = collections.defaultdict(list); best = {}
    for k, ws in own.items():
        for w in ws: at[w].add(k)
    for b, cells in rel.items():
        for v, (by, also) in cells.items():
            for m in by + also: held[b, *m].append((b, *v))
    small = {w for w in at if w[0].islower()}; names = {w for w in at if w[0].isupper() and w.lower() not in small}
    for bible in new.values():
        text = {(b, c, v): plain(x) for b, rows in bible.items() for c, v, x in rows}; seen = collections.defaultdict(set); lower = {w for ws in text.values() for w in ws if w[0].islower()}
        for k, ws in text.items():
            for w in ws: seen[w].add(k)
        for w, ks in seen.items():
            name = w[0].isupper()
            if len(ks) < 3 or name and w.lower() in lower or len(at.get(w, ())) > .15 * len(ks): continue
            c = collections.Counter(o for k in ks for o in {o for h in held[k] for o in own[h] & (names if name else small)} if o != w); score = {}
            for o, n in c.items(): score[o] = 2 * n / (len(ks) + len(at[o])), difflib.SequenceMatcher(None, w.lower(), o.lower()).ratio(), n / len(ks)
            if not score: continue
            o = max(score, key=lambda o: (score[o][0] + (.5 if name else 1) * score[o][1], o)); together, alike, found = score[o]
            fits = together >= .6 and alike >= .5 or together >= .85 and len(ks) >= 5 or found >= .4 and alike >= .7 if name else together >= .4 and alike >= .85 and w[0] == o[0]
            if fits and (w not in best or together > best[w][0]): best[w] = together, o
    return " ".join(f"{w}={o}" for w, (_, o) in sorted(best.items()))


# ---- the file ---------------------------------------------------------------------------------------------

def spans(ms):
    """[(12, 16), (13, 1), (13, 2)] is '12:16,13:1-2'"""
    out = []
    for m in ms:
        if out and out[-1][1] == (m[0], m[1] - 1): out[-1][1] = m
        else: out.append([m, m])
    return ",".join(f"{a[0]}:{a[1]}" + (f"-{z[1]}" if a != z else "") for a, z in out)


def differences(cells):
    """'9:1-14=9:0-13 1:32=1:32+1:33 15:1-3=': own verses = the modern verses they go by + others that stand in them as well. What is not here has the same number."""
    runs = []
    for v, (by, also) in cells.items():
        if by == [v] and not also: continue
        last = runs[-1] if runs else None
        if last and last[1] == (v[0], v[1] - 1) and (by == also == last[2] == last[3] == [] or by == [] == last[2] and also == last[3] or len(by) == 1 and not also and not last[3] and len(last[2]) == last[1][1] - last[0][1] + 1 and by[0] == (last[2][-1][0], last[2][-1][1] + 1)): last[1] = v; last[2] = last[2] + by
        else: runs.append([v, v, by, also])
    return " ".join(f"{spans([(a[0], x) for x in range(a[1], z[1] + 1)])}={spans(by)}{'+' + spans(also) if also else ''}" for a, z, by, also in runs)


def lines(T, rel, words):
    """One line about the book, one for each of the 73 (code, name, verses in each chapter, differences), one of other words, an empty one; then one verse a line."""
    yield "The Holy Bible, Douay-Rheims version, Challoner's revision, American edition of 1899. In the public domain. README.md says how to read this file."
    for b, old in zip(BOOKS, OLD):
        size = collections.defaultdict(list)
        for v in rel[b]: size[v[0]].append(v[1])
        assert list(size) == list(range(1, len(size) + 1)) and all(vs == list(range(FIRST.get((b, c), 1), vs[-1] + 1)) for c, vs in size.items()), b
        yield f"{b}|{old}|{' '.join(f'{vs[0]}-{vs[-1]}' if vs[0] > 1 else str(vs[-1]) for vs in size.values())}|{differences(rel[b])}"
    yield f"words|{words}"; yield ""; yield from T.values()


if __name__ == "__main__":
    SRC = pathlib.Path(sys.argv[1]); T = settled(); print(len(T), "verses", file=sys.stderr)
    new = {name: modern(name) for name in ("eng-kjv", "eng-web")}; own = collections.defaultdict(list)
    for (b, c, v), x in T.items(): own[b].append((c, v, x))
    jobs = [(n, b) for n in new for b in BOOKS if (n, b) != ("eng-web", "EST")]             # the World English Bible gives the Greek Esther other numbers
    with POOL() as pool: met = dict(zip(jobs, (r[1:] for r in pool.map(lineup, [(b, own[b], new[n][b]) for n, b in jobs], chunksize=1))))
    rel = related(new, met); t = "\n".join(lines(T, rel, other_words(T, new, rel))) + "\n"; assert t.isascii()
    pathlib.Path(sys.argv[2]).write_bytes(gzip.compress(t.encode("ascii"), 9, mtime=0)); print(len(t), "letters", file=sys.stderr)
