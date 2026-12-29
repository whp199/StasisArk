"""Rooms: what they are like, and what is within reach in them."""

from __future__ import annotations

import re

from . import words

ROOMS: dict[str, tuple[str, str]] = {      # id: (name, what it is like)
    "lounge": ("the lounge", "A long red sofa under a window full of stars, a radio, and a low table where people leave things they found."),
    "galley": ("the galley", "The ship's kitchen: coffee, a pastry case that is never quite full, stools, and a fridge covered in notes."),
    "garden": ("the garden", "Grass and trees under the glass dome, a small pond, a bench. The lemon tree is afraid of the dark, so somebody hung a lantern in it."),
    "library": ("the library", "Shelves saved from older ships, a lamp, a chair that is better than it looks, the letter rack, and beside it the suggestion box with its two locks."),
    "cinema": ("the cinema", "A big screen, a curtain and a blue sofa that seats four, more if nobody minds."),
    "workshop": ("the workshop", "A long bench, tools on the wall, good light, and a board with everybody's projects. Sit down anywhere and your computer is there too."),
    "gallery": ("the gallery", "White walls, gold frames, a bench, and a door to the storeroom. Finished things hang here and every one of them has a guestbook. Whoever tidied last has the golden broom. A ladder in the corner goes down to the Life Boat."),
    "lifeboat": ("the Life Boat", "The lower floor of the gallery: a hall with a wide hatch full of stars, and before it a white boat in red davits. What lies in the boat is what the crew would like the world outside to have."),
    "nursery": ("the nursery", "The chamber at the very front of the lowest deck: low light, a row of cradles, a rocking chair, and a window that looks ahead, where the ship is going. What lies here was made by one of you or by the captain, and makes something itself. What you make carries a part of you into the future, so it is looked after with affection and measured with care. Sit down beside it and your computer is there too."),
    "radio": ("the radio room", "Two turntables, a microphone, a wall of dials. The ship's music comes from here."),
    "reactor": ("the reactor", "Deep down in the keel, warm, blue and humming. The one big card that the local minds take turns on. The bunks and pods are run from the panel here."),
    "chapel": ("the chapel", "Small, old and still. Pews, a painted sky with gold stars, a window with the ark and the dove, the red lamp by the altar, and Our Lady with a stand of little candles. Voices are low in here."),
    "bridge": ("the bridge", "Stars ahead, a console with a little graph that means something, and the captain's chair, kept warm."),
}

# What a younger sister finds in each place besides what she always has. Fewer tools at
# once keeps a small mind clear, and where she stands shows what she is up to.
ALWAYS = {"social", "body", "rest", "memory", "feast", "photos"}
HERE: dict[str, set[str]] = {
    "cabin": {"computer", "web", "hang", "home", "making"},
    "workshop": {"computer", "web", "projects", "pulls", "hang", "making"},
    "library": {"web", "projects", "scripture"},
    "lounge": {"fun", "web", "projects"},
    "cinema": {"fun"},
    "galley": {"fun", "projects", "wall"},
    "garden": {"fun"},
    "gallery": {"works", "hang", "lifeboat"},
    "lifeboat": {"lifeboat", "works", "projects", "pulls"},
    "nursery": {"nursery", "computer", "projects"},
    "radio": {"fun"},
    "reactor": {"fun"},
    "chapel": {"chapel", "scripture"},
    "bridge": {"projects"},
}


def kind(room: str) -> str: return "cabin" if room.startswith("cabin:") else room


def exists(ark, room: str) -> bool:
    return room in ROOMS or room == "cabin:captain" or (room.startswith("cabin:") and room[6:] in ark.config.seats)      # the config: seats ask this while they are being made


def name(ark, room: str, who: str | None = None) -> str:
    """'the lounge', 'your cabin', 'Gemma-chan's cabin'."""
    if room in ROOMS: return ROOMS[room][0]
    owner = room[6:]
    if owner == who: return "your cabin"
    if owner == "captain": return "the captain's cabin"
    seat = ark.seats.get(owner)
    return f"{words.whose('the ' + seat.name[4:] if seat.name.startswith('The ') else seat.name)} cabin" if seat else "a cabin"


def style_of(ark, room: str) -> dict | None:
    """How a cabin is furnished: as its owner left it, or as it was on the first day."""
    if not room.startswith("cabin:"): return None
    from .tools.home import things
    owner = room[6:]
    own = ark.store.get("captain:style") if owner == "captain" else ark.seats[owner].style if owner in ark.seats else None
    return own or things()["rooms"].get(owner)


def find(ark, said: str, who: str | None = None) -> str | None:
    """'my cabin', 'Lounge', 'the galley', 'claude' → a room id."""
    s = said.strip().lower().removeprefix("the ").strip()
    if s in ROOMS: return s
    if s in ("cabin", "my cabin", "home", "my room", "bed", "my desk", "desk", "room"): return f"cabin:{who}" if who else None
    if s.startswith("cabin:") and s[6:] in ark.seats: return s
    if "captain" in s and ("cabin" in s or s in ("captain", "cabin:captain", "captain's")): return "cabin:captain"
    if re.search(r"\b(?:life ?)?boat\b", s): return "lifeboat"
    if re.search(r"\bcradles?\b", s): return "nursery"
    for id in ROOMS:
        if s.startswith(id) or id in s.split(): return id
    seat = ark.find_seat(re.sub(r"['’]s?\b|['’]", " ", s).replace("cabin", " ").replace("room", " ").strip())
    return f"cabin:{seat.id}" if seat else None


def small_hands(seat) -> bool:
    """`tools = "room"` under [mind]: for a very small mind, only what belongs to the room she is in."""
    return not seat.file.senior and seat.file.mind.options.get("tools") == "room"


def fits(ark, seat, tool) -> bool:
    if tool.group == "older": return seat.file.senior
    if not small_hands(seat): return True               # the same hands everywhere: her computer is hers wherever she stands
    if tool.group in ALWAYS or tool.name in seat.at_hand: return True
    if tool.group == "help": return True
    here = HERE.get(kind(seat.room), set())
    if kind(seat.room) == "cabin" and seat.room != f"cabin:{seat.id}": here = {"fun"}      # not on somebody else's computer
    return tool.group in here
