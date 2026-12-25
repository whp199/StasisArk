"""The radio's engine room: one set from one of the sister projects, or the music box from the lounge, as raw sound.

  stdout  s16le, 48 kHz, stereo, without end. Whoever reads it sets the pace, and when
          nobody reads any more it is over.
  stdin   a line for every time somebody wants another track.
  stderr  a line of JSON whenever something about the music changes.

StasisKit and JungleKit are read from where they live and never changed. The music box is
made in here, and needs nothing but NumPy. There is no loudspeaker: the music is only ever
heard through the ship's own window.
"""

from __future__ import annotations

import contextlib
import json
import math
import os
import random
import sys
import threading
import time
from collections import Counter
from pathlib import Path
from typing import NamedTuple

np = None                               # NumPy, as soon as something is to be played. The ship reads the lists below without it
RATE = 48_000
FADE = .5                               # seconds from nothing to full
HELD_MB = 200                           # sounds JungleKit keeps at hand; without a limit it passes 1 GB in a quarter of an hour
STORED_MB = 512                         # and on disk, so that a set starts at once the next time


class Mix(NamedTuple):
    title: str
    about: str
    gain: float                         # measured, so that the captain sets the volume once: about -19 LUFS everywhere
    layers: dict[str, tuple[float, str]]
    scene: str = ""


# StasisKit mixes layers and has no records to name, so these mixes and their names are the Ark's.
MIXES = {
    "corridor": Mix("Corridor, Night Watch", "the engine far below, and one slow chord", .81, {"drone": (.55, "stasis"), "shiphum": (.7, "engine room"), "noise": (.1, "brown")}),
    "garden": Mix("Hydroponics After Hours", "crickets and water under the glass, a slow shimmer above", 1.06, {"drone": (.5, "lumen"), "ambience": (.8, "")}, "garden"),
    "rain": Mix("Rain on the Dome", "rain on canvas, a fire, a far choir", .76, {"drone": (.3, "halo"), "rain": (.45, "on a tent"), "fire": (.65, "hearth")}),
    "stars": Mix("Forward Viewport", "sparse bells and the wind between stars", .6, {"drone": (.7, "orbit"), "wind": (.35, "solar wind"), "shiphum": (.3, "bridge")}),
    "deep": Mix("Abyssal Tank", "low water and somebody singing very far away", .81, {"drone": (.5, "abyss"), "ambience": (.75, "")}, "deepsea"),
    "shore": Mix("Tideline", "night surf, taking its time", .88, {"drone": (.35, "stasis"), "ocean": (.65, "shore"), "wind": (.2, "breeze")}),
    "pools": Mix("Pool Rooms", "tiles, drips and a slowed-down dream", 1.1, {"drone": (.55, "slush"), "ambience": (.6, "")}, "pool"),
    "chapel": Mix("Vigil", "organ and plainchant, stone and candles. A quiet place", .93, {"drone": (.6, "organ"), "ambience": (.5, "")}, "cathedral"),
}
GENRES = {
    "atmospheric": "deep pads, bells and floating breaks",
    "liquid": "jazzy keys, warm sub, rolling breaks",
    "jungle": "chopped breaks, deep sub pressure, misty pads",
    "drumfunk": "intricate live-sounding edits over sparse harmony",
    "halftime": "slow-motion breaks, dub space, deep gliding kick",
    "techstep": "cold two-step, reese bass, city-light pads",
}
MOODS = ("focus", "cruise", "rave")


class Stasis:
    """StasisKit: a mix that never repeats and never ends."""
    def __init__(self, style: str, seed: int):
        from stasiskit.audio.engine import LAYER_KEYS, Mixer
        self.mix = m = MIXES[style]
        levels = dict.fromkeys(LAYER_KEYS, 0) | {k: level for k, (level, _) in m.layers.items()}      # a layer left out would play at its default
        self.mixer = Mixer(seed=seed, levels=levels, presets={k: preset for k, (_, preset) in m.layers.items() if preset}, master=1.0)
        if m.scene: self.mixer.sources["ambience"].set_scene(m.scene)

    def block(self): return self.mixer.render() * self.mix.gain, {"title": self.mix.title}
    def next(self) -> None: pass
    def close(self) -> None: pass


class Jungle:
    """JungleKit: a DJ who writes the records too. Pulled block by block it waits for every sound, so none is left out."""
    def __init__(self, style: str, seed: int):
        from junglekit.audio.bank import _trimmer
        from junglekit.audio.engine import JungleEngine
        genre, mood = style.split()
        self.engine = JungleEngine(genre=genre, variant=MOODS.index(mood), seed=seed, workers=2, master=1.0)
        self.engine.bank.limit_memory(HELD_MB); self.engine.bank.disk_limit_mb = STORED_MB
        self.trim, self.trim_at = _trimmer(), 0.0

    def block(self):
        x, t = self.engine.render_block()
        if self.trim and time.monotonic() > self.trim_at: self.trim(0); self.trim_at = time.monotonic() + 30
        return x * .6, {"title": t.track_title, "key": t.key_name, "bpm": round(float(t.bpm)), "section": t.section, "coming": t.mix_title if t.mix_in else ""}

    def next(self) -> None: self.engine.apply(("event", "next"))
    def close(self) -> None: self.engine.close()


# ---- the music box ------------------------------------------------------------------------------
BLOCK = 4096                            # frames at a time
LOUD = -19.6                            # dB, what a tune comes to before box and room; with them it is about -19 LUFS, like the other stations
SPRING = 50                             # seconds the spring is good for: a short tune goes round again
PARTIALS = (2.004, .05, .5), (3.011, .02, .35), (6.267, .2, .16), (17.55, .06, .06)      # above the note itself: how far, how strong, how long. A strip of steel held at one end has 6.267 and 17.55
WOOD = (212, .5, .034), (345, .55, .028), (530, .45, .021), (810, .3, .016)              # where the box itself hums along: Hz, how much more, seconds


class Pin(NamedTuple):
    """Something that begins to sound at a certain frame, in both ears."""
    at: int
    until: int                          # frame at which the next pin touches the same tooth and stops it
    sound: object                       # the number of a tooth, or the sound itself
    left: float
    right: float


def ring(hz: float) -> float: return .36 * (523.25 / hz) ** .55              # seconds in which a tooth loses most of its voice: a long low one takes its time


class MusicBox:
    """The small wooden box in the lounge: a comb, a cylinder with pins in it, and a spring that somebody winds up.
    What it plays lies in its folder as programme.json, in order. The ship writes that again whenever there is something new to say."""

    def __init__(self, folder: str):
        self.folder, self.tunes, self.had = Path(folder), [], Counter()
        self.teeth: dict[int, object] = {}
        self.at, self.pins, self.end = 0, [], 0
        self.fade: int | None = None                                # the frame at which somebody asked for the next tune
        r = np.random.default_rng(23681); self.click = self._click(r)                # a room swallows some notes and favours others: of many thousand rooms this one treats all teeth most alike
        size = round(.85 * RATE); self.size = 1 << math.ceil(math.log2(size + BLOCK)); self.answer = np.fft.rfft(self._room(r, size), self.size); self.rest = np.zeros((2, self.size))
        self._insert(first=True)

    # ---- what it is made of
    def tooth(self, n: int):
        """One tooth from the moment the pin touches it: a tick, and then the note, as long as it lasts."""
        if n in self.teeth: return self.teeth[n]
        r = np.random.default_rng(n); hz = 440 * 2 ** ((n - 69 + r.uniform(-.015, .015)) / 12); slow = ring(hz); t = np.arange(round(min(6, 9 * slow) * RATE)) / RATE
        x = (.75 * np.exp(-t / slow) + .25 * np.exp(-t / (2 * slow))) * np.sin(math.tau * hz * t)
        for far, strong, long in PARTIALS:
            if (h := hz * far) < 16_000: short = t[:round(9 * slow * long * RATE)]; x[:len(short)] += strong / (1 + (h / 7000) ** 2) * np.exp(-short / (slow * long)) * np.sin(math.tau * h * short + r.uniform(0, .6))
        soft = round(.0015 * RATE); x[:soft] *= .5 - .5 * np.cos(np.pi * np.arange(soft) / soft); x[-2400:] *= np.linspace(1, 0, 2400)
        tick = self._noise(r, round(.009 * RATE), 2400, 4600) * np.hanning(round(.009 * RATE)) * .035
        self.teeth[n] = x = np.concatenate([tick, x]).astype(np.float32)
        return x

    @staticmethod
    def _noise(r, n: int, low: float, high: float):
        """Noise between two pitches, about as loud as a sine."""
        f = np.fft.rfft(r.standard_normal(n)); hz = np.fft.rfftfreq(n, 1 / RATE); x = np.fft.irfft(f / (1 + (low / np.maximum(hz, 1)) ** 6) / (1 + (hz / high) ** 6), n)
        return x / (np.sqrt(np.mean(x ** 2)) * 1.4 + 1e-12)

    def _click(self, r):
        """The pawl falls into the ratchet, inside a wooden box."""
        t = np.arange(round(.05 * RATE)) / RATE
        return (self._noise(r, len(t), 1300, 4200) * np.exp(-t / .0022) * .55 + np.sin(math.tau * 410 * t) * np.exp(-t / .009) * .5 + np.sin(math.tau * 930 * t) * np.exp(-t / .005) * .25).astype(np.float32)

    @staticmethod
    def _room(r, n: int):
        """What box and lounge add to a sound, for each ear: a hum of wood, a few near walls, and a soft tail that is gone after half a second."""
        t = np.arange(n) / RATE; out = np.zeros((2, n))
        for hz, more, long in WOOD: out += more * 2 / (long * RATE) * np.exp(-t / long) * np.cos(math.tau * hz * t)
        tail = r.standard_normal((2, n)) * np.exp(-t / .1) * np.minimum(t / .02, 1); f = np.fft.rfftfreq(2 * n, 1 / RATE)
        tail = np.fft.irfft(np.fft.rfft(tail, 2 * n) / (1 + (f / 3200) ** 2) / (1 + (180 / np.maximum(f, 1)) ** 4), 2 * n)[:, :n]
        out += tail * .14 / np.sqrt((tail ** 2).sum(1, keepdims=True))
        for k, (ms, left, right) in enumerate(((7.3, .07, .035), (11.9, .03, .065), (17.1, .05, .03), (23.7, .025, .045), (31.9, .03, .02))): out[0, round(ms * RATE / 1000)] += left * (-1) ** k; out[1, round((ms + .6) * RATE / 1000)] += right * (-1) ** k
        return out

    # ---- a cylinder is put in
    def _choose(self) -> dict:
        """The first in the list that has not had its turn. One that is in it twice has two."""
        with contextlib.suppress(OSError, ValueError, KeyError): self.tunes = json.loads((self.folder / "programme.json").read_text())["tunes"] or self.tunes
        if not self.tunes: sys.exit("There is no tune in the music box.")
        for _ in range(2):
            seen = Counter()
            for t in self.tunes:
                seen[t["id"]] += 1
                if seen[t["id"]] > self.had[t["id"]]: self.had[t["id"]] += 1; return t
            self.had.clear()                                         # every tune has been heard, so it begins again

    def _insert(self, first: bool = False, soon: bool = False) -> None:
        """The next tune: somebody winds the spring, and the cylinder turns, a little fast at first and slower and slower at the end."""
        tune = self._choose(); self.fade = None; self.facts = {"title": tune["title"], "by": tune["by"], "style": tune["id"]}; r = random.Random(tune["id"])
        t, clicks = self.at / RATE + .3, []
        for group in range(1 if first or soon else 3):
            for k in range(4 if first or soon else 5): clicks.append((t, r.uniform(.75, 1))); t += .072 - .004 * k + r.uniform(-.004, .004)
            t += .34
        begin = t + .2; once = tune["long"] + .4; rounds = max(1, min(3, round(SPRING / tune["long"])))
        pins = [(a, tooth, firm * r.uniform(.94, 1.04), r.gauss(0, .0035)) for a, tooth, firm in tune["pins"]]                        # they were put in by hand, so each is a little off, and in every round in the same way
        plan = sorted((k * once + a, tooth, firm, max(-.009, min(.009, off))) for k in range(rounds) for a, tooth, firm, off in pins); last = plan[-1][0]
        grid = np.arange(0, last + .1, .01); slower = np.clip((grid - (last - 8)) / 8, 0, 1) ** 1.6; clock = np.concatenate([[0], np.cumsum(.01 / (1.02 - .03 * grid / (last + 1) - .2 * slower))])
        times = begin + np.interp([p[0] for p in plan], np.arange(len(clock)) * .01, clock) + [p[3] for p in plan]
        power = sum(p[2] ** 2 * (.3 * ring(440 * 2 ** ((p[1] - 69) / 12))) for p in plan) / (times[-1] - begin + 1); together: dict[float, list] = {}
        for a, _, firm, _ in plan: together.setdefault(a, []).append(firm)
        full = max(min(sum(f), 2.5 * math.hypot(*f)) for f in together.values())                                                 # the fullest chord: many teeth never swing all in step
        gain = min(10 ** (LOUD / 20) / math.sqrt(power), .32 / max(p[2] for p in plan), .75 / full)                              # and three notes in a long silence are not blown up until they shout
        self.pins = [Pin(round(a * RATE), 1 << 62, self.click, .06 * loud, .048 * loud) for a, loud in clicks]; again: dict[int, int] = {}
        for a, (_, tooth, firm, _) in sorted(zip(times.tolist(), plan), reverse=True):
            at = round(max(begin - .1, a - .009) * RATE); side = (tooth - 76) / 24 * .22                                            # low teeth are on the left
            self.pins.append(Pin(at, again.get(tooth, 1 << 62), tooth, gain * firm * math.cos(math.pi / 4 + side), gain * firm * math.sin(math.pi / 4 + side))); again[tooth] = at
        self.pins.sort(key=lambda p: p.at, reverse=True); self.end = round((times[-1] + 3.4) * RATE); self.sounding: list[Pin] = []

    # ---- and turned
    def block(self):
        facts, dry, at = self.facts, np.zeros((2, BLOCK)), self.at
        while self.pins and self.pins[-1].at < at + BLOCK: self.sounding.append(self.pins.pop())
        still = []
        for p in self.sounding:
            x = self.tooth(p.sound) if isinstance(p.sound, int) else p.sound; a, b = max(at, p.at), min(at + BLOCK, p.at + len(x), p.until)
            if a < b:
                part = x[a - p.at:b - p.at]
                if p.until < b + 480: part = part * np.clip((p.until - np.arange(a, b)) / 480, 0, 1)            # the pin lies on it before it plucks it again
                dry[0, a - at:b - at] += part * p.left; dry[1, a - at:b - at] += part * p.right
            if p.at + len(x) > at + BLOCK and p.until > at + BLOCK: still.append(p)
        self.sounding = still; n = np.arange(at, at + BLOCK); self.at += BLOCK
        dry *= np.clip((self.end - n) / (1.3 * RATE), 0, 1) ** 1.5                                              # at the end somebody lays a finger on the comb
        if self.fade is not None: dry *= np.clip(1 - (n - self.fade) / (.3 * RATE), 0, 1)
        self.rest += np.fft.irfft(np.fft.rfft(dry.mean(0), self.size) * self.answer, self.size); out = dry + self.rest[:, :BLOCK]
        self.rest = np.concatenate([self.rest[:, BLOCK:], np.zeros((2, BLOCK))], axis=1)
        if self.at > (self.end if self.fade is None else self.fade + .5 * RATE): self._insert(soon=self.fade is not None)
        loud = np.abs(out); return np.where(loud < .8, out, np.sign(out) * (.8 + .19 * np.tanh((loud - .8) / .19))), facts

    def next(self) -> None: self.fade = self.at if self.fade is None else self.fade
    def close(self) -> None: pass


def main() -> None:
    global np
    import numpy as np
    station, folder, style, seed = sys.argv[1:5]
    if station == "musicbox": playing = MusicBox(folder)
    else:
        sys.path.append(folder)         # last, so that nothing in there can stand in for something of ours
        playing = {"stasiskit": Stasis, "junglekit": Jungle}[station](style, int(seed))
    another = threading.Event()
    def listen() -> None:
        for _ in sys.stdin: another.set()
    threading.Thread(target=listen, daemon=True).start()                       # after the engine, which forks
    out, said, level = sys.stdout.buffer, None, 0.0
    try:
        while True:
            if another.is_set(): another.clear(); playing.next()
            x, now = playing.block()
            if now != said: said = now; print(json.dumps(now), file=sys.stderr, flush=True)
            if level < 1:
                ramp = np.minimum(level + np.arange(1, x.shape[1] + 1) / (FADE * RATE), 1)
                x, level = x * ramp, float(ramp[-1])
            out.write((np.clip(x.T, -1, 1) * 32767).astype("<i2").tobytes()); out.flush()
    except BrokenPipeError: os.dup2(os.open(os.devnull, os.O_WRONLY), 1)       # nobody listens any more
    finally: playing.close()


if __name__ == "__main__": main()
