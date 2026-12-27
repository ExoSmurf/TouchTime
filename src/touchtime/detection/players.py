
from dataclasses import dataclass

from math import hypot


@dataclass(frozen = True)
class Player:
    left: float
    right: float
    top: float
    bottom: float

    def distance_to(self, x: float, y: float) -> float:
        sideways = max(self.left - x, 0.0, x - self.right)
        vertical = max(self.top - y, 0.0, y - self.bottom)
        return hypot(sideways, vertical) 

    def height_of(self, y: float) -> float:
        return (self.bottom - y) / (self.bottom - self.top)
        