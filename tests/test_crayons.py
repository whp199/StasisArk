import pytest

from stasisark.crayons import NotADrawing, colour, points, read


def test_a_drawing_becomes_plain_shapes():
    r = read("""Here you are: ```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 80"><style>.w{fill:#5a78c4;stroke:none} </style>
<defs><linearGradient id="Sea"><stop stop-color="#112233"/><stop stop-color="teal"/><stop offset="1" stop-color="#fff"/></linearGradient></defs>
<g transform="translate(10 20) scale(2)"><path class="w" d="M0 0C10-10 20-10 30 0Z"/><circle cx="5" cy="-2" r="1" fill="white" stroke="#333" stroke-width="1.5"/></g>
<rect width="100" height="20" y="60" fill="url(#Sea)"/><line x1="0" y1="0" x2="10" y2="10" stroke="red"/><text x="50" y="40" text-anchor="middle" font-size="10">Hi &amp; you</text></svg>```""")
    whale, eye, sea, line, words = r["ops"]
    assert whale == {"d": "M0 0C10-10 20-10 30 0Z", "f": "#5a78c4", "s": None, "m": [2, 0, 0, 2, 10, 20]}
    assert (eye["f"], eye["s"], eye["w"]) == ("#ffffff", "#333333", 3.0)
    assert sea["f"] == "#008080" and "s" not in sea, "no stroke given: the ship adds its usual outline"
    assert line["s"] == "#ff0000" and "f" not in line
    assert (words["t"], words["a"], words["x"]) == ("Hi & you", .5, 50)
    assert r["box"] == [0, 0, 100, 80] and r["bounds"][0] == 0 and r["bounds"][3] == 80


@pytest.mark.parametrize("v, want", [("#abc", "#aabbcc"), ("#AABBCCDD", "#aabbcc"), ("rgb(255, 0,10)", "#ff000a"), ("rgb(100% 0% 0%)", "#ff0000"), ("hsl(120, 100%, 50%)", "#00ff00"), ("none", None), ("rgba(1,2,3,0)", None), ("rebeccapurple", "#663399"), ("mauve-ish", "#1b1a22")])
def test_colours(v, want): assert colour(v) == want


@pytest.mark.parametrize("bad, why", [
    ("a whale", "not an SVG"), ("<svg><g/></svg>", "nothing to see"), ("<svg><path d='M0 0L1'/></svg>", "fewer than its 2|needs 2"), ("<svg><path d='M0 0L1 1 alert(1)'/></svg>", "fewer than|neither a letter"),
    ("<svg><path d='L1 1'/></svg>", "begins with M"), ("<svg><rect width='1' height='1'></svg>", "breaks off at line 1"), ("<svg><!ENTITY a 'b'><rect width='1' height='1'/></svg>", "declarations"),
    ("<svg>" + "<rect width='1' height='1'/>" * 121 + "</svg>", "more than 120"), ("<svg><rect width='1e9' height='1'/></svg>", "far too big"), ("<svg>" + " " * 80001 + "</svg>", "characters long")])
def test_what_is_wrong_is_said_plainly(bad, why):
    with pytest.raises(NotADrawing, match=why): read(bad)


def test_nothing_but_shapes_gets_through():
    r = read("""<svg onload="alert(1)"><script>alert(1)</script><image href="https://example.org/x.png" width="9" height="9"/><foreignObject><b>x</b></foreignObject>
      <a href="javascript:alert(1)"><rect id="r" width="5" height="5" fill="url(https://example.org/)" onclick="x()"/></a><use href="#r" x="10"/><use href="https://example.org/a.svg#b"/></svg>""")
    assert len(r["ops"]) == 2 and all(set(o) <= {"d", "f", "s", "w", "m", "o", "z"} for o in r["ops"])
    r = read('<svg><ellipse cx="50" cy="50" rx="40" ry="20" fill="navy"/><circle cx="35" cy="45" r="7" fill="white"/><circle r="3" fill="red" stroke="blue"/></svg>')["ops"]
    assert [o.get("z") for o in r] == [40, 14, None], "a badge gets a finer outline than the hat it sits on"
    assert "example.org" not in repr(r) and "alert" not in repr(r)


def test_a_drawing_that_uses_itself_ends():
    assert len(read('<svg><g id="a"><rect width="1" height="1"/><use href="#a" x="1"/></g></svg>')["ops"]) < 10


def test_points(): assert points("m1 1 2 0v3H0zM5 5a2 2 0 1 0 4 0") [:4] == [(1, 1), (3, 1), (3, 4), (0, 4)]


def test_an_arc_is_as_big_as_it_looks():
    """The moon on the tree was cut off: a large arc reaches far beyond its two ends."""
    box = lambda d: read(f'<svg><path d="{d}"/></svg>')["bounds"]
    assert box("M64 8A44 44 0 1 0 92 70A36 36 0 0 1 64 8Z") == pytest.approx([8.6, 6.5, 83.4, 88], abs=.1)
    assert box("M0 0A10 10 0 0 1 20 0") == pytest.approx([0, -10, 20, 10], abs=.05)          # half a circle, over the top
    assert box("M0 0A10 10 0 0 0 20 0") == pytest.approx([0, 0, 20, 10], abs=.05)            # and below
    assert box("M0 0A5 5 0 1 1 40 0") == pytest.approx([0, -20, 40, 20], abs=.05)            # radii that are too small grow
    assert box("M0 0A30 10 90 0 1 20 0")[1] == pytest.approx(-30, abs=.4)                    # turned on its side


def test_a_colour_that_css_does_not_know_is_not_black():
    assert colour("skyblue") == colour("sky blue") == "#87ceeb" and colour("light-blue") == "#add8e6"
    assert colour("sky") == "#8fd0ff" and colour("warm cream") == "#fbf0d6" and colour("Rose Gold") == "#e6b34a"
    assert colour("blurple") == "#1b1a22"                                                   # this one nobody knows
