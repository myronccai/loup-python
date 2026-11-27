"""
    Plain Loup functions and classes in their pure-Python twin: _loupext_api
    is the plain Loup module src/ext/loupext_api.loup, bound by generated
    glue. CPython imports this file; loup-python finds the Loup extension
    first.
"""

import operator


def _int(x: object) -> int:
    result = operator.index(x)
    return result


def _float(x: object) -> float:
    if isinstance(x, (int, float)) is False:
        err_msg = "must be real number, not " + type(x).__name__
        raise TypeError(err_msg)
    result = float(x)
    return result


def _str(fname: str, which: str, x: object) -> str:
    if isinstance(x, str) is False:
        err_msg = fname + "() argument " + which + " must be str, not " + type(x).__name__
        raise TypeError(err_msg)
    return x


def area(w: object, h: object) -> float:
    """
        Area of a w-by-h rectangle.
    """
    result = _float(w) * _float(h)
    return result


def repeat(text: object, times: object = 2, sep: object = "") -> str:
    """
        text repeated `times` times, joined by sep.
    """
    t = _str("repeat", "'text'", text)
    n = _int(times)
    s = _str("repeat", "'sep'", sep)
    result = s.join([t] * max(n, 0))
    return result


def total(xs: object) -> int:
    result = 0
    for x in list(xs):
        result = result + _int(x)
    return result


def evens(n: object) -> list:
    result = [i for i in range(_int(n)) if i % 2 == 0]
    return result


def firstOr(xs: object, fallback: object = None) -> object:
    """
        The first of xs, else fallback.
    """
    items = [_str("firstOr", "'xs' item", x) for x in list(xs)]
    if fallback is not None:
        _str("firstOr", "'fallback'", fallback)
    if len(items) > 0:
        return items[0]
    return fallback


def isPositive(x: object) -> bool:
    result = _float(x) > 0.0
    return result


class Vec:
    """
        A 2-D vector.
    """

    def __init__(self, x: object, y: object):
        self._x = _float(x)
        self._y = _float(y)

    @property
    def x(self) -> float:
        return self._x

    @x.setter
    def x(self, v: object) -> None:
        self._x = _float(v)
        return

    @property
    def y(self) -> float:
        return self._y

    @y.setter
    def y(self, v: object) -> None:
        self._y = _float(v)
        return

    @property
    def dims(self) -> int:
        return 2

    def norm2(self) -> float:
        result = self._x * self._x + self._y * self._y
        return result

    def scaled(self, k: object) -> "Vec":
        f = _float(k)
        result = Vec(self._x * f, self._y * f)
        return result

    def plus(self, other: object) -> "Vec":
        if isinstance(other, Vec) is False:
            err_msg = "Vec.plus() argument 'other' must be _loupext_api.Vec, not " + type(other).__name__
            raise TypeError(err_msg)
        result = Vec(self._x + other._x, self._y + other._y)
        return result

    def shift(self, dx: object, dy: object = 0.0) -> None:
        self._x = self._x + _float(dx)
        self._y = self._y + _float(dy)
        return


def origin() -> Vec:
    result = Vec(0.0, 0.0)
    return result


def dot(a: object, b: object) -> float:
    for which, v in (("'a'", a), ("'b'", b)):
        if isinstance(v, Vec) is False:
            err_msg = "dot() argument " + which + " must be _loupext_api.Vec, not " + type(v).__name__
            raise TypeError(err_msg)
    result = a._x * b._x + a._y * b._y
    return result
