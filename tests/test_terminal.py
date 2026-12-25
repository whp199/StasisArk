"""The terminal on her computer: what it shows, and what a key sends. How it runs a program is in test_box.py."""

import json
import random
from pathlib import Path

import pytest

from stasisark import memory
from stasisark.terminal import PAGE, WALK, Screen, Sorry, main, stroke


def shown(text, *cuts, wide=80, tall=24):
    s, at = Screen(wide, tall), 0
    for c in (*cuts, len(text)): s.feed(text[at:c]); at = c
    return s


def test_it_shows_what_others_show():
    """Random screens, each as a terminal that millions use has shown it (xterm.js). They arrive in pieces, cut anywhere."""
    dice = random.Random(3)
    for n, (text, lines, x, y) in enumerate(json.loads((Path(__file__).parent / "data/box/screens.json").read_text())):
        s = shown(text, *sorted(dice.choices(range(len(text)), k=6))); rows = ["".join(c for c, _ in r).rstrip() for r in s.rows]
        assert ("\n".join(rows).rstrip("\n").split("\n"), s.x, s.y) == (lines, x, y), (n, text)
        assert all(len(r) == 80 for r in s.rows)


def test_what_is_lit_up():
    menu = "\x1b[44m\x1b[2J\x1b[3;5HNew game\x1b[4;5H\x1b[7mLoad\x1b[27m\x1b[5;5HQuit\x1b[0m"
    assert shown(menu).text() == "\n\n    New game\n    Load\n    Quit\n(Lit up: Load.)"
    assert "Lit up" not in shown("only words, \x1b[1;31mand red ones\x1b[0m").text() and "Lit up" not in shown("".join(f"\x1b[4{i}mpiece {i}\x1b[0m " for i in range(8))).text()
    assert shown("\x1b[48;5;7;1mone\x1b[0m \x1b[48;2;1;2;3mtwo\x1b[49m \x1b[48:2::1:2:7mthree\x1b[m \x1b[38;5;47mfour").text() == "one two three four\n(Lit up: one, two, three.)"


def test_what_is_painted():
    """A maze whose walls are only a colour is a maze all the same, under a title in that colour too. And the chosen line is found in a coloured box."""
    wall, title = "\x1b[7m  \x1b[0m", "\x1b[7m MAZE \x1b[0m\r\n\n"; maze = f"{wall}@ {wall}\r\n{wall * 3}"
    assert shown(maze, wide=10, tall=4).text() == shown(maze, wide=6, tall=3).text() == "██@ ██\n██████" and shown(title + maze, wide=10, tall=6).text() == " MAZE\n\n██@ ██\n██████\n(Lit up: MAZE.)"
    assert shown("\x1b[41m p \x1b[42m P \x1b[41m   \x1b[42m   \x1b[7m   \x1b[0m", wide=30, tall=2).text() == " p  P " + " " * 6 + "███\n(Lit up: p, P.)"          # an empty square of a board is empty, and one sees where she points
    box = "\x1b[44m\x1b[2J" + "".join(f"\x1b[{y + 2};3H\x1b[47m{t:12}" for y, t in enumerate(("Pick", "", "one", "\x1b[41mtwo\x1b[47m         ", "three"))) + "\x1b[0m"
    assert shown(box, wide=20, tall=8).text() == "\n  Pick\n\n  one\n  two\n  three\n(Lit up: two.)"


def test_odd_orders():
    """Whatever comes, it does not fall over and does not wait for ever."""
    assert shown("\x1b]0;a title\x07a\x1b]8;;https://a.b\x1b\\b\x1bP1;2qsixel\x1b\\c\x1b[?2026$pd\x1b[>4;1me\x1b[0;-1rf\x1b\x1b[31mg\x1b[" + "9" * 5000 + "Ch").text() == "abcdefg" + " " * 72 + "h"
    s = shown("\x1b[5;3H\x1b[6n\x1b[c\x1b[5n"); assert s.answers == ["\x1b[5;3R", "\x1b[?1;2c", "\x1b[0n"]
    assert shown("\x1b]0;" + "x" * 9000, 5000).text() == shown("\x1b]0;" + "x" * (1 << 20)).text() == "" and shown("\x1b]0;abc\x1b[7mred\x1b[m").text() == "red\n(Lit up: red.)" and shown("a\x1b[\nb", wide=5, tall=3).text() == "a\n b"
    dice = random.Random(8); s = Screen(20, 5)
    for _ in range(3000): s.feed("".join(dice.choice("\x1b\x1b\x1b[[[;;0123479ABCDHJKLMPSTX@bcdhlmnrsu?!()#]P\\\x07\r\n\t\b日é🐋 xq") for _ in range(12)))
    assert len(s.rows) == 5 and all(len(r) == 20 for r in s.rows) and 0 <= s.x < 20 and 0 <= s.y < 5


@pytest.mark.parametrize("word, sent", {"a": "a", "+": "+", ":": ":", "Enter": "\r", "esc": "\x1b", "Up": WALK + "A", "END": WALK + "F", "F1": "\x1bOP", "f5": "\x1b[15~", "PageDown": "\x1b[6~", "ctrl+c": "\x03", "Ctrl+C": "\x03", "ctrl+space": "\0", "ctrl+/": "\x1f",
                                        "alt+x": "\x1bx", "shift+Tab": "\x1b[Z", "ctrl+Right": "\x1b[1;5C", "shift+F5": "\x1b[15;2~", "ctrl+alt+Delete": "\x1b[3;7~", "ü": "ü"}.items())
def test_keys(word, sent): assert stroke(word) == [(sent, .6 if sent == "\x1b" else .03)]


def test_a_page_of_hers():
    """The terminal and the ship agree on what is nobody else's business."""
    for text in ("nano ~/diary/x.md", "cat ../diary/x", "cd people", "less diary/x", "vi notes.md", "cat ~/promises.md", " ~/diary", "cat ./diary/x", "./notes.md:3:tea", 'cat "$HOME/diary/x"', 'cat "$HOME"/notes.md', "cat ${HOME}/notes.md", "cat *.md", "cat ~/*.md", "cat notes*", "cat diary/$(date +%F).md"): assert PAGE.search(text) and memory.hers(text + "*" * text.endswith("/")), text
    for text in ("people of the diary", "~/game/notes.md", "cat my-diary/x", "How many people?", "~/diaryapp/run", "people are nice", "cat game/*.md", "$HOMEWORK/notes.md", "keynotes*"): assert not PAGE.search(text) and not memory.hers(text), text


def test_held_and_wrong_keys():
    assert stroke("Right:2") == [(WALK + "C", .05)] * 40 and len(stroke("x:9999")) == 400
    for wrong, why in {"hello": "Words go in one piece", "win+a": "is no key", "ctrl+ü": "is no key", "Up:long": "Up:2"}.items():
        with pytest.raises(Sorry, match=why): stroke(wrong)
    assert "terminal type" in main(["help"])
