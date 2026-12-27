"""Finds people in a picture, because the floor never touches the ball at head height.

The small network (YOLOX-nano) was trained by somebody else, we only load it and ask.
"""

from pathlib import Path

import cv2
import numpy as np

from touchtime.detection.players import Player

SIZE_PX = 416
GRAY = 114
MIN_SURE = 0.3
MAX_OVERLAP = 0.5
STEPS_PX = (8, 16, 32)

CROP_PX = 640

WEIGHTS = Path(__file__).with_name("yolox_nano.onnx")


def people(output: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    # The network looks through three grids, 8, 16 and 32 pixels per cell. Every row is one cell
    # and it counts from its own corner, so we add the corner back
    corners, steps = [], []
    for step in STEPS_PX:
        cells = SIZE_PX // step
        rows, columns = np.mgrid[:cells, :cells]
        corners.append(np.column_stack([columns.ravel(), rows.ravel()]))
        steps.append(np.full((cells**2, 1), step))
    all_steps = np.concatenate(steps)

    middle = (output[:, :2] + np.concatenate(corners)) * all_steps
    size = np.exp(output[:, 2:4]) * all_steps
    # column 4: is there anything, column 5: is it a person
    sure = output[:, 4] * output[:, 5]
    # left, top, width, height
    return np.hstack([middle - size / 2, size]), sure


def shrink(image: np.ndarray) -> tuple[np.ndarray, float]:
    scale = SIZE_PX / max(image.shape[:2])

    scaled_image = cv2.resize(image, None, fx = scale, fy = scale, interpolation = cv2.INTER_AREA)
    canvas = np.full((SIZE_PX, SIZE_PX, 3), GRAY, dtype = np.uint8)
    canvas[:scaled_image.shape[0], :scaled_image.shape[1]] = scaled_image
    return canvas, scale


class Scout:
    def __init__(self) -> None:
        self.net = cv2.dnn.readNetFromONNX(str(WEIGHTS))

    def players_in(self, image: np.ndarray) -> list[Player]:
        scaled_image, scale = shrink(image)
        self.net.setInput(cv2.dnn.blobFromImage(scaled_image))

        boxes, sure = people(self.net.forward()[0])

        to_keep = cv2.dnn.NMSBoxes(boxes.tolist(), sure.tolist(), MIN_SURE, MAX_OVERLAP)

        players = []
        for person in to_keep:
            left, top, width, height = (boxes[person] / scale).tolist()
            players.append(
                Player(left = left, top = top, right = left + width, bottom = top + height)
            )
        return players

    def players_around(self, image: np.ndarray, x: float, y: float) -> tuple[Player, ...]:
        top = round(max(0, min(y - CROP_PX / 2, image.shape[0] - CROP_PX)))
        left = round(max(0, min(x - CROP_PX / 2, image.shape[1] - CROP_PX)))

        crop = image[top : top + CROP_PX, left : left + CROP_PX]
        return tuple(
            Player(
                left = left + player.left,
                top = top + player.top,
                right = left + player.right,
                bottom = top + player.bottom,
            )
            for player in self.players_in(crop)
        )
