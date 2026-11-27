from dataclasses import dataclass
from enum import Enum


@dataclass
class Point:
    x: int
    y: int


class Color(Enum):
    RED = 1
    GREEN = 2


class Shape:
    __match_args__ = ("kind", "size")

    def __init__(self, kind, size):
        self.kind = kind
        self.size = size


def describe(v):
    match v:
        case None:
            return "none"
        case True | False as b:
            return f"bool {b}"
        case 0:
            return "zero"
        case -1 | 1.5:
            return "neg one or 1.5"
        case int(n) if n > 100:
            return f"big int {n}"
        case int() | float():
            return f"number {v}"
        case "hello" "world":
            return "concat literal"
        case str() as s if len(s) > 3:
            return f"long str {s}"
        case str(s):
            return f"short str {s}"
        case []:
            return "empty seq"
        case [x]:
            return f"one {x}"
        case [1, 2, *rest]:
            return f"starts 1 2 rest={rest}"
        case [first, *_, last]:
            return f"first={first} last={last}"
        case {"type": "circle", "r": r}:
            return f"circle r={r}"
        case {"type": t, **others}:
            return f"type {t} others={others}"
        case {}:
            return "some mapping"
        case Point(x=0, y=0):
            return "origin"
        case Point(x=0, y=yy):
            return f"on y axis at {yy}"
        case Point(xx, yy) if xx == yy:
            return f"diagonal {xx}"
        case Point():
            return f"point {v}"
        case Color.RED:
            return "red!"
        case Shape("square", s):
            return f"square {s}"
        case Shape(kind=k):
            return f"shape {k}"
        case (a, b):
            return "unreachable tuple"
        case _:
            return f"other {type(v).__name__}"


for value in [None, True, 0, -1, 1.5, 1000, 7, 2.5, "helloworld", "abcdef", "ab", [], [9], (1, 2, 3, 4),
              [5, 6, 7], (8, 9), {"type": "circle", "r": 2}, {"type": "sq", "w": 1, "h": 2}, {"x": 1},
              Point(0, 0), Point(0, 5), Point(3, 3), Point(1, 2), Color.RED, Color.GREEN,
              Shape("square", 4), Shape("tri", 3), {1, 2}, range(2)]:
    print(repr(value) if not isinstance(value, (Point, Shape)) else type(value).__name__, "->", describe(value))

command = "go north"
match command.split():
    case ["go", direction]:
        print("going", direction)
    case ["quit"]:
        print("bye")

match (1, "a"):
    case (1, "b"):
        print("no")
    case (n, "a") if n < 5:
        print("matched n =", n)

match = 3
print(match + 1)
case = [1]
print(case)


def gen(items):
    for it in items:
        match it:
            case int(i):
                yield i * 10
            case [a, b]:
                yield a + b
                yield -1
            case _:
                pass


print(list(gen([1, [2, 3], "x", 4])))
try:
    match 5:
        case Shape(1, 2, 3):
            pass
except TypeError as e:
    print("TypeError:", e)
