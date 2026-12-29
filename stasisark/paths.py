"""Where things are kept. Everything can be moved with ARK_HOME (tests do)."""

from __future__ import annotations

import os
import time
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent
WEB = PACKAGE.parent / "web"
BROWSERS = ("google-chrome-stable", "google-chrome", "chromium", "chromium-browser", "brave-browser", "microsoft-edge")          # each of them can show the ship in a window of its own


class Paths:
    def __init__(self, data: Path | str | None = None, config: Path | str | None = None):
        home = Path.home()
        self.data = Path(data or os.environ.get("ARK_HOME") or Path(os.environ.get("XDG_DATA_HOME") or home / ".local/share") / "stasisark")
        self.config = Path(config or os.environ.get("ARK_CONFIG") or Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config") / "stasisark")
        self.db = self.data / "ark.db"
        self.shared = self.data / "shared"
        self.projects = self.shared / "projects"
        self.library = self.shared / "library"
        self.works = self.data / "works"
        self.photos = self.data / "photos"
        self.enclosed = self.data / "enclosed"              # what lies in letters
        self.lifeboat = self.data / "lifeboat"              # what may go out into the world (lifeboat.py). It is made when somebody first asks for it
        self.nursery = self.data / "nursery"                # what makes something itself, and its cradle (nursery.py)
        self.cache = self.data / "cache"
        self.logs = self.data / "logs"
        self.run = self.data / "run"

    def home(self, who: str) -> Path: return self.data / "crew" / who / "home"
    def harness(self, who: str) -> Path: return self.data / "crew" / who / "harness"

    def make(self) -> "Paths":
        if ((p := self.projects).is_symlink() or p.exists()) and not (p.is_dir() and p.resolve().is_relative_to(p.parent.resolve())):
            p.rename(p.with_name(f"projects-{time.strftime('%Y%m%d-%H%M%S')}"))          # it lies where the girls can move things about, and whatever one of them put in its place must not keep the ship from starting
        for d in (self.data, self.config, self.projects, self.library, self.works, self.photos, self.enclosed, self.nursery, self.cache, self.logs, self.run):
            d.mkdir(parents=True, exist_ok=True)
        for d in (self.data, self.config, self.run):
            d.chmod(0o700)
        return self
