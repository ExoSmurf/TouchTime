"""Adding it all up, including the touches we did not really see.

A hidden touch still happened, so pretending it took 0 ms would be cheating. We count it as an
average one and pay for that guess with a bigger plus-minus.
"""

from math import sqrt
from statistics import mean, variance

from touchtime.detection.contact import Contact
from touchtime.detection.touches import Touch

# 95% of a bell curve fits within this many standard deviations from the middle.
SIGMAS_95 = 1.96


def live_stats(touches: list[Touch]) -> str:
    durations = [touch.contact.duration_ms for touch in touches if touch.contact]
    average = f", avg {mean(durations):.0f} ms" if durations else ""
    return f"{len(touches)} touches{average}"


def summary(touches: list[Touch]) -> str:
    contacts = [touch.contact for touch in touches if touch.contact]
    hidden = len(touches) - len(contacts)
    lines = [f"touches: {len(touches)}, measured: {len(contacts)}, hidden: {hidden}"]

    if contacts:
        durations = [contact.duration_ms for contact in contacts]
        lines.append(f"measured: {sum(durations):.0f} ms, average: {mean(durations):.0f} ms")
    # One touch says nothing about how much touches differ from each other.
    if len(contacts) > 1:
        total, margin = estimate_total(contacts, hidden)
        lines.append(f"with hidden: {total:.0f} ms +/- {margin:.0f} ms")
    return "\n".join(lines)


def estimate_total(contacts: list[Contact], hidden: int) -> tuple[float, float]:
    durations = [contact.duration_ms for contact in contacts]
    total = sum(durations) + hidden * mean(durations)

    # Three reasons to be wrong, each one as a variance, because variances can be added up.
    # First: every measured touch has its own range, 2 * SIGMAS_95 sigmas wide.
    sigmas = [(contact.high_ms - contact.low_ms) / (2 * SIGMAS_95) for contact in contacts]
    measuring = sum(sigma**2 for sigma in sigmas)

    # Second: a hidden touch is not exactly average.
    guessing = hidden * variance(durations)

    # Third: the average itself is a bit off, and we use it once for every hidden touch.
    unsure_average = hidden**2 * variance(durations) / len(durations)

    margin = SIGMAS_95 * sqrt(measuring + guessing + unsure_average)
    return total, margin
