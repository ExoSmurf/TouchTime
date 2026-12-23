"""Throw a ball and it draws a parabola. Newton did the hard part, we just fit the curve.

Give it a few blobs and it tells you where the ball was, or where it is about to be.
"""

from dataclasses import dataclass
from math import hypot

import numpy as np

from touchtime.detection.ball import Blob

# Close to the camera the ball is big and wobbly, so big balls get more forgiveness.
MAX_MISS_PX = 5.0
MAX_MISS_DIAMETERS = 0.3

# A parabola is a polynomial of degree 2
PARABOLA_DEGREE = 2


@dataclass(frozen = True)
class Arc:
    origin: float
    x: np.ndarray
    y: np.ndarray

    @classmethod
    def through(cls, blobs: list[Blob]) -> "Arc":
        origin = blobs[-1].t
        times = [blob.t - origin for blob in blobs]
        positions = [(blob.x, blob.y) for blob in blobs]

        # two blobs are not enough for a parabola, so they get a straight line
        degree = min(PARABOLA_DEGREE, len(blobs) - 1)

        # x and y in one go, because this runs thousands of times per minute of video
        x, y = np.polyfit(times, positions, degree).T
        return cls(origin, x, y)

    def at(self, t: float | np.ndarray) -> np.ndarray:
        since = t - self.origin
        return np.stack([np.polyval(self.x, since), np.polyval(self.y, since)], axis = -1)

    def velocity(self, t: float) -> np.ndarray:
        since = t - self.origin
        speed_x = np.polyval(np.polyder(self.x), since)
        speed_y = np.polyval(np.polyder(self.y), since)
        return np.array([speed_x, speed_y])

    def closest(self, frame: list[Blob]) -> tuple[Blob, float]:
        # The best blob in the frame and how badly it missed the arc
        x, y = self.at(frame[0].t)

        def miss(blob: Blob) -> float:
            return hypot(blob.x - x, blob.y - y)

        blob = min(frame, key = miss)
        return blob, miss(blob)

    def hit(self, frame: list[Blob]) -> Blob | None:
        blob, miss = self.closest(frame)
        allowed = max(MAX_MISS_PX, MAX_MISS_DIAMETERS * blob.diameter)
        return blob if miss < allowed else None
