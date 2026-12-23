import cv2
import numpy as np

from touchtime.detection.touches import Touch
from touchtime.video import read_frames

CLIP_FRAMES = 16
CLIP_SIDE_S = 0.25 # before and after the touch
CLIP_SIZE_PX = 128
CROP_DIAMETERS = 10.0 # side of the crop, in ball diameters
SEARCH_MARGIN_S = 0.1 # seconds, to make sure we have enough frames for the clip


def crop(image: np.ndarray, touch: Touch) -> np.ndarray:
    """Returns a square img around the touch with the ball in the middle, size of CLIP_SIZE_PX"""
    side = round(touch.diameter * CROP_DIAMETERS)

    # cut first, shrink later: x and y only make sense in the full picture
    around_touch = cv2.getRectSubPix(image, (side, side), (touch.x, touch.y))
    size = (CLIP_SIZE_PX, CLIP_SIZE_PX)
    small = cv2.resize(around_touch, size, interpolation = cv2.INTER_AREA)
    return small.astype(np.uint8)


def cut_clip(path: str, touch: Touch) -> np.ndarray:
    """Returns array of frames, the size of (CLIP_FRAMES, CLIP_SIZE_PX, CLIP_SIZE_PX, 3)"""
    first = touch.t - CLIP_SIDE_S
    last = touch.t + CLIP_SIDE_S

    # the touch can be at the very beginning of the video, so we do not go below 0
    search_from = max(0.0, first - SEARCH_MARGIN_S)
    frames = list(read_frames(path, search_from, last + SEARCH_MARGIN_S))
    times = np.array([frame[0] for frame in frames])

    pictures = []
    for moment in np.linspace(first, last, CLIP_FRAMES):
        closest = np.argmin(np.abs(times - moment))
        pictures.append(crop(frames[closest][1], touch))

    return np.stack(pictures)
