"""Was it a player, or just the floor again?

Here lives a random forest that saw a few hundred touches labelled by hand. It does not look at
the picture, only at how high the ball was next to the closest player, how big it was and how it
changed its flight.

It was trained by training/judge.py, here we only load it and ask.
"""

from math import nan
from pathlib import Path

import joblib

from touchtime.detection.touches import Touch

WEIGHTS = Path(__file__).with_name("judge.joblib")


class Judge:
    def __init__(self) -> None:
        self.forest = joblib.load(WEIGHTS)

    def is_real(self, touch: Touch) -> bool:
        [answer] = self.forest.predict([features(touch)])
        return bool(answer)


def features(touch: Touch) -> list[float]:
    # in ball diameters per second, so a ball close to the camera is not faster
    before_x, before_y = touch.velocity_before
    after_x, after_y = touch.velocity_after

    return [
        height_on_player(touch),
        touch.diameter,
        before_x / touch.diameter,
        before_y / touch.diameter,
        after_x / touch.diameter,
        after_y / touch.diameter,
    ]


def height_on_player(touch: Touch) -> float:
    if not touch.players:
        return nan
    nearest = min(touch.players, key = lambda p: p.distance_to(touch.x, touch.y))
    return nearest.height_of(touch.y)
