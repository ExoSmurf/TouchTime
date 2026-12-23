"""Where is the ball? Step one: find everything that could be it.

The camera stands still, so the median of a few frames gives us an empty court. Players keep
moving, the wall does not, the wall wins. Then we look for things that moved AND are yellow.

This also finds shoes, hands and other impostors. That is fine, flight.py deals with them.
"""

from dataclasses import dataclass

import cv2
import numpy as np

from touchtime.video import read_frames

BACKGROUND_SAMPLES = 15

# Volleyball yellow, in HSV.
YELLOW_LOW = (12, 130, 90)
YELLOW_HIGH = (34, 255, 255)

# How much a pixel has to differ from the empty court, on a scale of 0-255
MIN_CHANGE = 28

# The blue stripe cuts the ball in half. This is the glue.
GLUE_SIZE_PX = 13
GLUE = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (GLUE_SIZE_PX, GLUE_SIZE_PX))

MIN_AREA_PX = 25
MAX_AREA_PX = 20_000


@dataclass(frozen = True)
class Blob:
    t: float
    x: float
    y: float
    diameter: float


def empty_court(path: str, start: float, end: float) -> np.ndarray:
    # this basically returns the median of a few frames that is an empty court
    images = []
    for t in np.linspace(start, end, BACKGROUND_SAMPLES, endpoint = False):
        _, image = next(read_frames(path, t, end))
        images.append(image)
    return np.median(images, axis = 0).astype(np.uint8)


def moving_pixels(image: np.ndarray, background: np.ndarray) -> np.ndarray:
    # returns a mask of all the pixels that changed from the background

    blue, green, red = cv2.split(cv2.absdiff(image, background))

    # any channel can give the movement away, so we take the one that changed the most
    biggest_change = cv2.max(cv2.max(blue, green), red)
    return cv2.inRange(biggest_change, MIN_CHANGE, 255)


def find_blobs(t: float, image: np.ndarray, background: np.ndarray) -> list[Blob]:
    # finds all the candidates that could be the ball, by looking for moving yellow pixels
    # and gluing them together

    moving_and_yellow = cv2.bitwise_and(moving_pixels(image, background), yellow_pixels(image))
    glued = cv2.morphologyEx(moving_and_yellow, cv2.MORPH_CLOSE, GLUE)
    outlines, _ = cv2.findContours(glued, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)

    blobs = []
    for outline in outlines:
        if MIN_AREA_PX <= cv2.contourArea(outline) <= MAX_AREA_PX:
            (x, y), radius = cv2.minEnclosingCircle(outline)

            # we found the ball! or at least something that could be it.
            # we return a list of all the candidates
            blobs.append(Blob(t, x, y, diameter = 2 * radius))
    return blobs


def yellow_pixels(image: np.ndarray) -> np.ndarray:
    # yellooo :droodle:
    return cv2.inRange(cv2.cvtColor(image, cv2.COLOR_BGR2HSV), YELLOW_LOW, YELLOW_HIGH)
