"""Balls do not change their mind mid-air. If the path suddenly turns, somebody touched it.

So: take two flights, extend both, see if they meet. If they do, and the ball clearly changed
its speed there, that is a touch. Or the floor. Or the net. We are working on it xd
"""

from dataclasses import dataclass

import numpy as np

from touchtime.detection.ball import Blob
from touchtime.detection.contact import Contact, measure_contact
from touchtime.detection.flight import Flight
from touchtime.detection.players import Player

# How long the ball can hide between two flights
MAX_HIDDEN_S = 0.35

# How far apart the two paths can be and still count as meeting
MAX_MISS_DIAMETERS = 1.0

# Ball diameters per second. A smaller change is just the same flight, cut in half
MIN_SPEED_CHANGE = 25.0

# How much of the flight we measure on each side of the touch
MEASURED_SIDE_S = 0.2

# If we lost the ball for longer than this, we admit it instead of making a number up
MAX_BLIND_S = 0.05

# How precisely we look for the moment when two paths meet
SEARCH_STEP_S = 0.001

# How far from both paths a blob can be during the touch and still be the ball
MAX_STRAY_DIAMETERS = 0.5


@dataclass(frozen = True)
class Touch:
    t: float
    x: float
    y: float
    diameter: float

    velocity_before: tuple[float, float]
    velocity_after: tuple[float, float]
    # None when somebody stood in front of the ball
    contact: Contact | None
    before: Flight
    after: Flight

    players: tuple[Player, ...] = ()


@dataclass(frozen = True)
class Meeting:
    # Two flights that bump into each other at time `t`. Maybe a touch, maybe not yet
    before: Flight
    after: Flight
    diameter: float
    velocity_before: tuple[float, float]
    velocity_after: tuple[float, float]
    t: float
    miss: float


def find_meeting(before: Flight, after: Flight) -> Meeting | None:
    # Do these two flights meet? If yes, when, and how badly did they miss each other
    hidden = after.start - before.end
    if not 0 < hidden < MAX_HIDDEN_S:
        return None

    incoming, outgoing = before.last_arc(), after.first_arc()

    # walk along both paths in small steps and find the moment they are the closest
    times = np.arange(before.end - MAX_BLIND_S, after.start + MAX_BLIND_S, SEARCH_STEP_S)
    distances = np.linalg.norm(outgoing.at(times) - incoming.at(times), axis = 1)
    t = float(times[distances.argmin()])
    miss = float(distances.min())

    velocity_before = incoming.velocity(t)
    velocity_after = outgoing.velocity(t)

    speed_change = np.linalg.norm(velocity_after - velocity_before)
    diameter = min(before.diameter, after.diameter)

    too_far_apart = miss > MAX_MISS_DIAMETERS * diameter
    same_flight = speed_change < MIN_SPEED_CHANGE * diameter
    if too_far_apart or same_flight:
        return None

    return Meeting(
        before, after, diameter,
        (float(velocity_before[0]), float(velocity_before[1])), # unpacked from numpy array to tuples
        (float(velocity_after[0]), float(velocity_after[1])), # coz json does not like numpy
        t, miss
        )


def ball_path(meeting: Meeting, frames: list[list[Blob]]) -> list[Blob]:
    # The ball before, during and after the touch
    before, after = meeting.before, meeting.after
    incoming, outgoing = before.last_arc(), after.first_arc()

    during = []
    for frame in frames:
        if before.end < frame[0].t < after.start:
            candidates = [incoming.closest(frame), outgoing.closest(frame)]
            blob, miss = min(candidates, key = lambda candidate: candidate[1])

            # too far from both paths, so probably a hand or a shoe again
            if miss < MAX_STRAY_DIAMETERS * before.diameter:
                during.append(blob)

    return [*before.blobs, *during, *after.blobs]


def measure_touch(meeting: Meeting, frames: list[list[Blob]]) -> Touch:
    x, y = meeting.before.last_arc().at(meeting.t)

    path = ball_path(meeting, frames)
    times = np.array([blob.t for blob in path])

    # blobs from outside move to the edge, so a ball missing on just one side is a gap too
    around_touch = np.clip(times, meeting.t - MEASURED_SIDE_S, meeting.t + MEASURED_SIDE_S)
    longest_gap = np.diff(around_touch).max()

    # we know it happened, we just did not see it
    if longest_gap > MAX_BLIND_S:
        return Touch(meeting.t, float(x), float(y),
                    meeting.diameter,
                    (float(meeting.velocity_before[0]), float(meeting.velocity_before[1])),
                    (float(meeting.velocity_after[0]), float(meeting.velocity_after[1])),
                    None, meeting.before, meeting.after)

    close = [blob for blob in path if abs(blob.t - meeting.t) <= MEASURED_SIDE_S]
    contact = measure_contact(close, meeting.t)
    return Touch(contact.t, float(x), float(y),
                meeting.diameter,
                (meeting.velocity_before[0], meeting.velocity_before[1]),
                (meeting.velocity_after[0], meeting.velocity_after[1]),
                contact, meeting.before, meeting.after)


def find_touches(flights: list[Flight], frames: list[list[Blob]]) -> list[Touch]:
    # Speed dating for flights: everybody meets everybody, the best matches win
    meetings = []
    for before in flights:
        for after in flights:
            meeting = find_meeting(before, after)
            if meeting:
                meetings.append(meeting)

    best_first = sorted(meetings, key = lambda meeting: meeting.miss)

    chosen: list[Meeting] = []
    for meeting in best_first:
        # a flight can only have one flight before it and one after it
        already_used = any(
            meeting.before is better.before or meeting.after is better.after for better in chosen
        )

        if not already_used:
            chosen.append(meeting)

    touches = [measure_touch(meeting, frames) for meeting in chosen]
    return sorted(touches, key = lambda touch: touch.t)
