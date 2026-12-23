"""Which blob is the ball? The one that falls like a ball.

Throw a ball and it draws a parabola. Newton did the hard part, we just fit the curve. That is
an arc: give it a few blobs and it tells you where the ball was, or where it is about to be.

Take three blobs that move nicely in a line, guess where the next one should be, look there,
repeat. When the guessing stops working, the flight is over.

Then the gravity check: we know how big a volleyball is, so we know how fast it should fall.
Most shoes fail this part xd
"""

from collections.abc import Iterator
from dataclasses import dataclass
from math import hypot

import numpy as np

from touchtime.detection.ball import Blob

# Close to the camera the ball is big and wobbly, so big balls get more forgiveness.
MAX_MISS_PX = 5.0
MAX_MISS_DIAMETERS = 0.3

# A parabola is a polynomial of degree 2
PARABOLA_DEGREE = 2

BALL_DIAMETER_M = 0.21
# Meters per second squared
GRAVITY = 9.81

# Pixels per second
MIN_SPEED = 120.0
MAX_SPEED = 3600.0

# Every flight starts from this many blobs in a row, see steady_triples
BEGINNING_BLOBS = 3

# The arc is fitted to this many blobs from one end of the flight
ARC_BLOBS = 12
# The ball can disappear for this long and it is still the same flight
MAX_GAP_S = 0.09

MIN_BLOBS = 10
MIN_TRAVEL_PX = 40.0
# 1.0 is textbook gravity. The range is wide, because a ball flying at the camera looks weird
MIN_GRAVITY_RATIO = 0.4
MAX_GRAVITY_RATIO = 2.5

# Hands may already be on the ball at both ends of a flight, so we do not trust those blobs
SKIPPED_BLOBS = 2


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


@dataclass(frozen = True)
class Flight:
    blobs: list[Blob]

    @property
    def start(self) -> float:
        return self.blobs[0].t

    @property
    def end(self) -> float:
        return self.blobs[-1].t

    @property
    def diameter(self) -> float:
        return float(np.median([blob.diameter for blob in self.blobs]))

    def first_arc(self) -> Arc:
        blobs = self.blobs[SKIPPED_BLOBS:]
        return Arc.through(blobs[:ARC_BLOBS])

    def last_arc(self) -> Arc:
        blobs = self.blobs[:-SKIPPED_BLOBS]
        return Arc.through(blobs[-ARC_BLOBS:])

    def travel(self) -> float:
        xs = [blob.x for blob in self.blobs]
        ys = [blob.y for blob in self.blobs]
        return hypot(max(xs) - min(xs), max(ys) - min(ys))

    def gravity_ratio(self) -> float:
        # the path is y = a * t**2 + ..., and its acceleration is 2 * a
        pixels_per_s2 = 2 * Arc.through(self.blobs).y[0]
        meters_per_pixel = BALL_DIAMETER_M / self.diameter
        return float(pixels_per_s2 * meters_per_pixel / GRAVITY)

    def looks_like_ball(self) -> bool:
        return (
            len(self.blobs) >= MIN_BLOBS
            and self.travel() >= MIN_TRAVEL_PX
            and MIN_GRAVITY_RATIO < self.gravity_ratio() < MAX_GRAVITY_RATIO
        )


def steady_triples(
    first: list[Blob], second: list[Blob], third: list[Blob]
) -> Iterator[list[Blob]]:
    # Three blobs in a row that move like they have somewhere to be
    for a in first:
        for b in second:
            speed = hypot(b.x - a.x, b.y - a.y) / (b.t - a.t)

            if not MIN_SPEED < speed < MAX_SPEED:
                continue

            c = Arc.through([a, b]).hit(third)
            if c:
                yield [a, b, c]


def follow(beginning: list[Blob], frames: list[list[Blob]], next_frame: int) -> Flight:
    # Guess the next spot, look there, take the blob, repeat
    blobs = list(beginning)
    arc = Arc.through(blobs)

    for i in range(next_frame, len(frames)):
        gap = frames[i][0].t - blobs[-1].t
        if gap > MAX_GAP_S:
            break

        blob = arc.hit(frames[i])
        if blob:
            blobs.append(blob)
            # only the last few blobs, the old ones do not know where the ball is going now
            arc = Arc.through(blobs[-ARC_BLOBS:])

    return Flight(blobs)


def find_flights(frames: list[list[Blob]]) -> list[Flight]:
    # `frames` holds the blobs of each frame, without the empty ones

    flights: list[Flight] = []
    taken: set[Blob] = set()

    for i in range(len(frames) - BEGINNING_BLOBS + 1):
        first, second, third = frames[i : i + BEGINNING_BLOBS]
        free = [blob for blob in first if blob not in taken]

        next_frame = i + BEGINNING_BLOBS
        beginnings = steady_triples(free, second, third)
        candidates = [follow(beginning, frames, next_frame) for beginning in beginnings]

        longest_first = sorted(candidates, key = lambda flight: len(flight.blobs), reverse = True)

        for flight in longest_first:
            beginning_is_free = taken.isdisjoint(flight.blobs[:BEGINNING_BLOBS])

            if beginning_is_free and flight.looks_like_ball():
                flights.append(flight)
                taken.update(flight.blobs)

    return flights
