"""Opens the video and hands out frames, one by one.

Every frame comes with its real timestamp. Phones love to say "60 fps" and then do whatever
they feel like, so we never count frames and hope for the best.
"""

from collections.abc import Iterator

import av
import numpy as np

# Degrees, counterclockwise. This is how the video file and numpy both count
QUARTER_TURN = 90


def duration(path: str) -> float:
    with av.open(path) as container:
        stream = container.streams.video[0]

        # ask the picture first, the sound can be longer
        if stream.duration is not None and stream.time_base is not None:
            return float(stream.duration * stream.time_base)

        # some files only know how long the whole thing is, good enough
        if container.duration is not None:
            return container.duration / av.time_base

    raise ValueError(f"unknown duration of {path}")


def read_frames(path: str, start: float, end: float) -> Iterator[tuple[float, np.ndarray]]:
    # Gives (seconds, image) for every frame between start and end.
    # The image is BGR, because OpenCV said so
    with av.open(path) as container:
        stream = container.streams.video[0]
        # one thread, because recording.py already keeps every core busy
        stream.codec_context.thread_count = 1

        # seek lands a bit too early, so we still have to skip frames until we reach the start
        container.seek(int(start * av.time_base))

        for frame in container.decode(stream):
            if frame.time is None:
                raise ValueError(f"frame without a timestamp in {path}")

            if frame.time >= end:
                return

            if frame.time >= start:
                image = frame.to_ndarray(format = "bgr24")
                yield frame.time, upright(image, frame.rotation)


def upright(image: np.ndarray, rotation: int) -> np.ndarray:
    # A phone held vertically saves the picture lying on its side, with a note "turn me by 90".
    # Gravity only works downwards, so we better read that note
    quarter_turns = round(rotation / QUARTER_TURN)
    # OpenCV wants the pixels one after another in memory, rot90 alone does not care
    return np.ascontiguousarray(np.rot90(image, quarter_turns)).astype(np.uint8, copy = False)
