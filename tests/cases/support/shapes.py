"""
    Shapes for the imports_local golden test.
"""

import math

from . import counter
from .units import scale

counter.bump(name="shapes")


class Circle:
    """
        A circle with a radius.
    """

    def __init__(self, radius: float):
        self.radius = radius

    def area(self) -> float:
        result = math.pi * self.radius ** 2 * scale(factor=1.0)
        return result

    def __repr__(self) -> str:
        text = f"Circle({self.radius})"
        return text


def area_sum(shapes: list) -> float:
    total = sum(s.area() for s in shapes)
    return total
