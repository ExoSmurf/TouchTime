"""A whole match is long, so we cut it into minutes and let a few processes chew on them at once.

Each piece gets its own empty court. If somebody turns off the lights, only that minute suffers.
"""

from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from itertools import repeat
from multiprocessing import get_context
from os import cpu_count

import numpy as np

from touchtime.ball import empty_court, find_blobs
from touchtime.flight import find_flights
from touchtime.touches import Touch, find_touches
from touchtime.video import read_frames

PIECE_S = 60.0
# A bit of overlap, so a touch right on the cut does not lose half of its flight
OVERLAP_S = 1.0
# Only half of the cores, because video decoding is already greedy
WORKERS = max(1, (cpu_count() or 1) // 2)


def touches_in_recording(path: str, start: float, end: float) -> Iterator[Touch]:
    pieces = max(1, round((end - start) / PIECE_S))
    edges = np.linspace(start, end, pieces + 1).tolist()

    # "spawn", because OpenCV and FFmpeg threads do not survive a fork xd
    with ProcessPoolExecutor(WORKERS, mp_context = get_context("spawn")) as pool:
        for touches in pool.map(touches_in_piece, repeat(path), edges[:-1], edges[1:]):
            yield from touches


def touches_in_piece(path: str, start: float, end: float) -> list[Touch]:
    background = empty_court(path, start, end)
    frames = []
    
    for t, image in read_frames(path, max(0.0, start - OVERLAP_S), end + OVERLAP_S):
        blobs = find_blobs(t, image, background)
        # Only keep frames with blobs
        if blobs:
            frames.append(blobs)

    touches = find_touches(find_flights(frames), frames)
    return [touch for touch in touches if start <= touch.t < end]
