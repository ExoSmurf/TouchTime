"""How long was the touch? Look at the corner.

An instant bounce makes a sharp corner in the path. Hands that hold the ball a bit longer make
it rounder. So we try every moment and every duration, draw the path each one would give, and
keep the one that looks most like what really happened.

Its not elegant, but well, it works? I guess.
"""

from dataclasses import dataclass

import numpy as np

from touchtime.ball import Blob

SHIFTS_S = np.arange(-0.030, 0.031, 0.001)
DURATIONS_S = np.arange(0.0, 0.151, 0.002)

# Statistics magic number (chi-squared, 95%): how much worse a fit can be and still count
CHI2_95 = 3.84

# Position, velocity, acceleration and push, all in x and y, plus the moment and the duration
FITTED_NUMBERS = 10


@dataclass(frozen = True)
class Contact:
    t: float
    duration_ms: float
    low_ms: float
    high_ms: float


def measure_contact(blobs: list[Blob], around: float) -> Contact:
    # given a few blobs and a time, find the best touch that explains them
    # needs blobs from both sides of the touch, with only one side there is no corner to look at
    times = np.array([blob.t - around for blob in blobs])
    seen = np.array([(blob.x, blob.y) for blob in blobs])
    errors = np.array([[path_error(times - shift, seen, length) for length in DURATIONS_S] for shift in SHIFTS_S])

    # find the best shift and duration, then find all the durations that are close enough to it to be plausible
    best_shift, best_length = np.unravel_index(errors.argmin(), errors.shape)

    noise = errors.min() / (seen.size - FITTED_NUMBERS)
    error_of_length = errors.min(axis = 0)

    possible = DURATIONS_S[error_of_length <= errors.min() + CHI2_95 * noise]

    return Contact(
        t = float(around + SHIFTS_S[best_shift]),
        duration_ms = 1000 * float(DURATIONS_S[best_length]),
        low_ms = 1000 * float(possible.min()),
        high_ms = 1000 * float(possible.max()),
    )


def path_error(since: np.ndarray, seen: np.ndarray, duration: float) -> float:
    # How wrong would we be with this duration? `since` is the time from the middle of the touch

    motion = np.column_stack([np.ones_like(since), since, since**2, push(since, duration)])
    best_fit, *_ = np.linalg.lstsq(motion, seen)
    return float(((motion @ best_fit - seen) ** 2).sum())


def push(since: np.ndarray, duration: float) -> np.ndarray:
    # What the hands add to the path: nothing, then a curve while they push, then a straight line
    after: np.ndarray = np.maximum(since, 0.0)
    if duration == 0:
        return after
    during = (since + duration / 2) ** 2 / (2 * duration)
    pushed: np.ndarray = np.where(np.abs(since) < duration / 2, during, after)
    return pushed
