"""Functions for module_cache_bodies: read from the module cache, their
bodies are decoded only when something reads them."""

import types


def plain(x):
    """Plain's docstring."""
    y = x * 2
    return y + 1


def nodoc(x):
    return [x, x + 1]


def only_doc():
    """Only a docstring."""


def not_doc():
    f"formatted {1}"
    return "not a docstring"


def bytes_first():
    b"bytes are not a docstring"
    return 1


def with_inner(a):
    """Has a nested function."""
    def inner(b):
        """The inner one."""
        return a * 10 + b
    return inner


lam = lambda v: v * 3


def gen(n):
    """A generator."""
    for i in range(n):
        yield i * i


async def coro(v):
    """A coroutine."""
    return v + 100


def boom(v):
    """Raises."""
    w = v - 1
    raise ValueError("boom %d" % w)


def uses_globals():
    return len(types.__name__) + COUNT


COUNT = 5


class Shape:
    """A shape."""

    def __init__(self, side):
        self.side = side
        self._area = None

    def area(self):
        """The area."""
        if self._area is None:
            self._area = self.side * self.side
        return self._area

    def grow(self, k):
        self.side += k
        self.extra = k

    class Nested:
        def setup(self):
            self.inner_attr = 1


class Empty:
    pass


def annotated(a: int, b: "Shape" = None) -> list[int]:
    return [a]


class Typed:
    x: int
    y: "Shape"

    def m(self) -> str:
        return "m"


module_level: dict[str, int] = {}


# Each first called a different way (module_cache_bodies): the VM decodes
# a function's code when it is first called.
def first_by_kw(a, b=2, *, c=3):
    return a + b * c


def first_by_map(v):
    return v * v


def first_by_key(v):
    return -v


def first_by_lines(v):
    w = v + 1
    return w


def first_by_trace(v):
    w = v * 2
    return w


def first_by_monitoring(v):
    return v - 1


def first_gen(n):
    yield from range(n)


class Ctor:
    def __init__(self, v):
        self.v = v

    def __eq__(self, other):
        return self.v == other.v

    def __hash__(self):
        return hash(self.v)

    def __repr__(self):
        return "Ctor(%d)" % self.v
