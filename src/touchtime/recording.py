"""A whole match is long, so we cut it into minutes and let a few processes chew on them at once.

Each piece gets its own empty court. If somebody turns off the lights, only that minute suffers.
"""

from collections.abc import Callable, Iterator
from contextlib import suppress
from dataclasses import replace
from itertools import pairwise
from multiprocessing import get_context
from os import cpu_count
from queue import Empty, Queue
from signal import SIG_IGN, SIGINT, signal
from typing import Literal

import cv2
import numpy as np

from touchtime.detection.ball import empty_court, find_blobs
from touchtime.detection.flight import find_flights
from touchtime.detection.touches import Touch, find_touches
from touchtime.network.scout import Scout
from touchtime.save import Piece, SaveFile
from touchtime.video import read_frames

Step = Literal["ball", "flights", "touches"]
STEPS: tuple[Step, ...] = ("ball", "flights", "touches")

PIECE_S = 60.0
# A bit of overlap, so a touch right on the cut does not lose half of its flight
OVERLAP_S = 1.0
# One core stays free, so you can still watch cat videos in the meantime
WORKERS = max(1, (cpu_count() or 1) - 1)

# How long to wait for news from the workers before checking if one of them finished
NEWS_TIMEOUT_S = 0.1


def nobody_cares(step: Step, seconds: float) -> None:
    pass


def prepare_worker() -> None:
    # ctrl + c is for the boss, who then stops all the workers on the spot
    signal(SIGINT, SIG_IGN)
    # five workers with one thread each beat three workers fighting over the same cores
    cv2.setNumThreads(1)


def touches_in_recording(
    path: str,
    start: float,
    end: float,
    on_progress: Callable[[Step, float], object] = nobody_cares,
    save: SaveFile | None = None,
) -> Iterator[Touch]:
    # `on_progress` gets the step and how many more seconds of video went through it
    count = max(1, round((end - start) / PIECE_S))
    cuts = np.linspace(start, end, count + 1).tolist()
    pieces = list(pairwise(cuts))

    done: dict[Piece, list[Touch]] = {}
    for piece in pieces:
        saved = save.load(piece) if save else None
        if saved is not None:
            done[piece] = saved
            for step in STEPS:
                on_progress(step, piece[1] - piece[0])

    # "spawn", because OpenCV and FFmpeg threads do not survive a fork xd
    context = get_context("spawn")
    with context.Manager() as manager, context.Pool(WORKERS, prepare_worker) as pool:
        progress = manager.Queue()
        missing = [piece for piece in pieces if piece not in done]
        working = {
            piece: pool.apply_async(touches_in_piece, (path, *piece, progress)) for piece in missing
        }

        for piece in pieces:
            while piece not in done:
                # listen to all the workers while we wait for this one
                with suppress(Empty):
                    on_progress(*progress.get(timeout = NEWS_TIMEOUT_S))

                # whoever finished gets saved right away, even if it is not their turn yet
                finished_pieces = [p for p, result in working.items() if result.ready()]
                for finished in finished_pieces:
                    done[finished] = working.pop(finished).get()
                    if save:
                        save.add(finished, done[finished])
            yield from done[piece]

        while not progress.empty():
            on_progress(*progress.get())


def touches_in_piece(
    path: str, start: float, end: float, progress: Queue[tuple[Step, float]]
) -> list[Touch]:
    background = empty_court(path, start, end)
    frames = []
    watched_to = start

    for t, image in read_frames(path, max(0.0, start - OVERLAP_S), end + OVERLAP_S):
        blobs = find_blobs(t, image, background)
        if blobs:
            frames.append(blobs)

        # the overlap belongs to the neighbours, so it does not count
        if watched_to < t < end:
            progress.put(("ball", t - watched_to))
            watched_to = t
    progress.put(("ball", end - watched_to))

    flights = find_flights(frames)
    progress.put(("flights", end - start))

    touches = find_touches(flights, frames)
    progress.put(("touches", end - start))

    mine = [touch for touch in touches if start <= touch.t < end]

    return with_players(path, mine)


def with_players(path: str, touches: list[Touch]) -> list[Touch]:
    scout = Scout()

    result = []
    for touch in touches:
        _, image = next(read_frames(path, touch.t, touch.t + 1))
        result.append(replace(touch, players = scout.players_around(image, touch.x, touch.y)))
    return result
