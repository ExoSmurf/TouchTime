"""A save file, like in a game. Close the laptop mid-match and continue from the same minute later.

Every finished piece of the recording lands in a small JSON next to the video, named after it:
match.mp4 gets match.touchtime.json. A whole match takes less space than one blurry photo.
"""

import json
from dataclasses import astuple
from importlib.metadata import version
from pathlib import Path

from touchtime.detection.contact import Contact
from touchtime.detection.flight import Flight
from touchtime.detection.touches import Touch

Piece = tuple[float, float]


class SaveFile:
    def __init__(self, video: str, fresh: bool = False) -> None:
        self.path = Path(video).with_suffix(".touchtime.json")
        # another video or another version of the program means other results, so we start over
        self.made_from = {
            "version": version("touchtime"),
            "video_bytes": Path(video).stat().st_size,
        }
        self.pieces: dict[str, list[list[float]]] = {}

        if self.path.exists() and not fresh:
            saved = json.loads(self.path.read_text())
            if saved["made_from"] == self.made_from:
                self.pieces = saved["pieces"]

    def load(self, piece: Piece) -> list[Touch] | None:
        rows = self.pieces.get(name(piece))
        if rows is None:
            return None
        return [to_touch(row) for row in rows]

    def add(self, piece: Piece, touches: list[Touch]) -> None:
        self.pieces[name(piece)] = [to_row(touch) for touch in touches]
        content = {"made_from": self.made_from, "pieces": self.pieces}
        # no spaces after commas, so the file stays small
        text = json.dumps(content, separators = (",", ":"))

        # write next to it and swap, so a crash in the middle does not eat the old save
        unfinished = self.path.with_suffix(".tmp")
        unfinished.write_text(text)
        unfinished.replace(self.path)


def name(piece: Piece) -> str:
    start, end = piece
    return f"{start:.3f}-{end:.3f}"


def to_row(touch: Touch) -> list[float]:
    contact = astuple(touch.contact) if touch.contact else ()
    return [touch.t, touch.x, touch.y, touch.diameter,
            *touch.velocity_before, *touch.velocity_after, # unpacking from tuples to list
            *contact]


def to_touch(row: list[float]) -> Touch:
    t, x, y, diameter, before_x, before_y, after_x, after_y, *numbers = row
    contact = Contact(*numbers) if numbers else None

    # flights are big and only needed for drawing, so they do not get saved
    return Touch(t, x, y, diameter,
                (before_x, before_y),
                (after_x, after_y),
                contact, before = Flight([]), after = Flight([]))
