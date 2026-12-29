# What the ship wears on a feast

The ship keeps the holidays by the captain's own clock. `stasisark/holidays.py` knows which day it is and
which *look* belongs to it, `stasisark/feasts.py` knows what people made for it, and `web/art/feasts/<look>.js`
draws it. This page is about the last part.

The chapel goes by `stasisark/church.py`. When a saint's day falls on a Sunday, the wall calendar still names it and the
chapel keeps the Sunday.

## A look

One file, one exported object with the look's name, one function per room:

```js
export const hearts = {
  lounge(s, w, h, o) { …; return { lamps, flames, hot: { box: [x, y, w, h] }, taken: [[x0, x1]] }; },
  galley(s, w, h, o) { … return {}; },
  garden(s, w, h, o) { … }, library, bridge, workshop, gallery, lifeboat, nursery, radio, reactor, cinema,
  hull(s, P, o) { … return { lamps }; },          // the outside of the ship
};
```

* It draws **over the finished room**, in the room's own units, before the people come in. Where the furniture is
  stands in `web/art/rooms.js`: read the room before you hang something in it. `f = h - FLOOR` is where the floor
  begins (`FLOOR` from `web/art/parts.js`); in the garden the ground is at `y = h`. What stands in the
  Life Boat is drawn at its rim, and then the boat's side once more in front of it (`side` in `web/art/lifeboat.js`).
  The cradles in the nursery stand before the people (`FRONT.cradles`), so whatever hangs lower than them is behind them.
* `s` is a `Sketch` (`web/art/sketch.js`): `shape` (colour with an outline, hides what is under it), `flat` (colour
  only), `line`, `mark` (coloured line without weight), `pen` (a line that swells), `scribble`, `at(x, y, scale, rotate, flip, draw)`,
  `clip`. Helpers: `circle box star twinkle petals mix dice write`. Look at `web/art/feasts/christmas.js` for how it is
  done here; `garland`, `bow`, `wreath`, `present` there may be used by everybody.
* No randomness except `dice(seed)`: the same day looks the same every time it is drawn.
* `lamps: [[x, y, '#ffd65c', size?]]` twinkle softly, `flames: [[x, y, r, 'r,g,b']]` waver like candle light: draw the
  bulb or the candle yourself, the light is laid over it. Never anything that flashes.
* `hot` makes something clickable. The names are fixed, because a card opens for each of them:
  `box` (valentines) `words` (new year) `leaves` (thanks) `pumpkins` `basket` (eggs that were found) `envelopes`
  `lanterns` `cake` `presents` `tree` `calendar`.
* `taken` keeps people from standing on a stretch of floor, in the garden too. Leave most of the places free: `spots` in rooms.js.

## What the day brings along (`o`)

| key | where | what |
|---|---|---|
| `looks` | everywhere | the names of all looks that are on |
| `night` `season` `snow` | garden (`night` also in the chapel) | is it dark outside, `spring summer autumn winter`, has it snowed |
| `year` | everywhere | for the new year: the year that begins |
| `animal` | everywhere, with `lunar` | `rat ox tiger rabbit dragon snake horse goat monkey rooster dog pig` |
| `colours` | everywhere, with `fireworks` | three colours of the captain's flag |
| `name` | everywhere, with `birthday` and `ark` | "Gemma-chan's birthday" |
| `tree` | lounge, `christmas` | `{ star: true, ornaments: [{ made: 3, hook: 7 }, …], presents: [{ wrap: 2 }, …] }`. The star goes on last, on the 24th |
| `cards` | lounge, `christmas` | greeting cards that have been read, on a string: `[{ made: 14, name }, …]` |
| `box` | lounge, `hearts` | how many valentines have been put in |
| `words` | lounge, `newyear` | up to 16 words for the new year, 24 letters at most, as people wrote them |
| `pumpkins` | lounge and garden, `halloween` | `[{ made: 12 }, …]`, the ones that have faces; draw each with `drawMade(s, known(p.made), 'pumpkin')` (its foot is at (0,0), it is about 220 wide and 170 high). None yet: draw a heap without faces |
| `basket` | lounge, `easter` | `[{ made: 5 }, …]`, eggs that were found; `drawMade(s, known(e.made), 'egg')`, middle at (0,0), 72 by 92 |
| `thanks` | lounge, `harvest` | how many paper leaves hang on the branch |
| `lantern` | garden, `lunar` and `moon` | how many paper lanterns float under the glass |
| `cake` | galley, `kings` | how many slices are gone |
| `blown` | galley, `birthday` | the wish has been made: the candles are out and smoke a little |
| `wraps` | galley, `birthday` | `[0, 3, …]`, the wrapping of each present that waits there |

Any of them can be missing: draw something sensible then.

Two looks can be on at once (`newyear` over `christmas`, `birthday` over anything). `newyear kings nicholas lucy birthday ark`
are drawn **on top of** another look, so they stay clear of the corner with the tree in the lounge (x from w-214 to w)
and leave the other look its things.

## Taste

Thick crayon lines, warm colours, a child's picture book on a spaceship. A feast should be recognised at a glance from
across the ship, and still leave the room itself: people stand and sit in there, the window onto space stays a window,
and the radio, the table, the notes on the fridge, the letter rack and the project board stay visible and clickable. Ceiling,
window sill, shelves, corners and walls are good places. A few well drawn things beat many small ones; one small joke per
look is welcome. About 250 shapes for a room, 400 for the lounge, and no more.

Anything holy is drawn with respect and without jokes. Nothing scary beyond a friendly ghost, nothing with blood, no
alcohol, no brands. Customs are drawn as the people who keep them would recognise them.

## Looking at it

`web/bench/feast.html` draws rooms the way the ship's darkroom does. Things made by hand for trying out are in
`web/bench/patterns.json`: ornaments 1 to 12, cards 13 to 21, eggs 22 to 30, pumpkins 31 to 38.

```bash
python3 -m http.server 8912 --bind 127.0.0.1        # in the project folder
# http://127.0.0.1:8912/web/bench/feast.html?looks=christmas&rooms=lounge,galley&people=1&night=1&date=2026-12-23
```
