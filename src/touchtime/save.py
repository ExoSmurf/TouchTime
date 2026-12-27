"""A save file, like in a game. Close the laptop mid-match and continue from the same minute later.

Every finished piece of the recording lands in a small JSON next to the video, named after it:
match.mp4 gets match.touchtime.json. A whole match takes less space than one blurry photo.
"""

import json
from dataclasses import astuple
from pathlib import Path
from typing import Any

from touchtime.detection.contact import Contact
from touchtime.detection.flight import Flight
from touchtime.detection.players import Player
from touchtime.detection.touches import Touch

Piece = tuple[float, float]
Row = list[Any]

# The last version of the program that measured things differently. Change it ONLY when the same
# video gives other touches than before, because every older save goes to the bin
RESULTS_SINCE = "0.4.0"


class SaveFile:
    def __init__(self, video: str) -> None:
        self.path = Path(video).with_suffix(".touchtime.json")
        # another video or another way of measuring means other results, so we start over
        self.made_from = {
            "version": RESULTS_SINCE,
            "video_bytes": Path(video).stat().st_size,
        }
        self.pieces: dict[str, list[Row]] = {}

        if self.path.exists():
            try:
                saved = json.loads(self.path.read_text())
                if saved["made_from"] == self.made_from:
                    self.pieces = saved["pieces"]
            except (ValueError, KeyError, TypeError):
                # somebody chewed on it. We start over, but maybe a human can still rescue it
                self.path.replace(self.path.with_suffix(".damaged"))

    def forget(self, start: float, end: float) -> None:
        # only the pieces inside this range, the rest of the match took too long to throw away
        start, end = (float(edge) for edge in name((start, end)).split("-"))
        for piece in list(self.pieces):
            piece_start, piece_end = (float(edge) for edge in piece.split("-"))
            if start <= piece_start and piece_end <= end:
                del self.pieces[piece]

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


def to_row(touch: Touch) -> Row:
    contact = astuple(touch.contact) if touch.contact else ()
    players = [astuple(player) for player in touch.players]
    return [touch.t, touch.x, touch.y, touch.diameter,
            *touch.velocity_before, *touch.velocity_after, # unpacking from tuples to list
            *contact, players]


def to_touch(row: Row) -> Touch:
    players: tuple[Player, ...] = ()

    if isinstance(row[-1], list):
        *row, boxes = row
        players = tuple(Player(*box) for box in boxes)

    t, x, y, diameter, before_x, before_y, after_x, after_y, *numbers = row
    contact = Contact(*numbers) if numbers else None

    # flights are big and only needed for drawing, so they do not get saved
    return Touch(t, x, y, diameter,
                (before_x, before_y),
                (after_x, after_y),
                contact,
                before = Flight([]), after = Flight([]),
                players = players)
