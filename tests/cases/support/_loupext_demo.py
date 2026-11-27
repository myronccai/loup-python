"""
    Pure-Python twin of the Loup extension module _loupext_demo
    (src/ext/loupext_demo.loup). CPython imports this file; loup-python
    finds the Loup extension first. tests/cases/loup_extensions.py checks
    that both behave the same, error messages included.
"""

import operator

VERSION = "1.0"
ANSWER = 42


def _int(x: object) -> int:
    """
        Converts like the extension's intArg: an int, a bool, or an object
        with __index__.

        :param x: The argument.

        :returns: The integer value.
        :raises: TypeError
    """
    result = operator.index(x)
    return result


def _float(x: object) -> float:
    """
        Converts like the extension's floatArg.

        :param x: The argument.

        :returns: The float value.
        :raises: TypeError
    """
    if isinstance(x, (int, float)) is False:
        err_msg = "must be real number, not " + type(x).__name__
        raise TypeError(err_msg)
    result = float(x)
    return result


def _str(fname: str, which: str, x: object) -> str:
    """
        Converts like the extension's strArg.

        :param fname: The function name for the message.
        :param which: How the message names the argument.
        :param x: The argument.

        :returns: The string.
        :raises: TypeError
    """
    if isinstance(x, str) is False:
        err_msg = fname + "() argument " + which + " must be str, not " + type(x).__name__
        raise TypeError(err_msg)
    return x


def add(a: object, b: object) -> int:
    result = _int(a) + _int(b)
    return result


def scale(x: object, factor: object = 2.0) -> float:
    result = _float(x) * _float(factor)
    return result


def greet(name: object, /, *, punct: object = "!") -> str:
    result = "Hello, " + _str("greet", "1", name) + _str("greet", "'punct'", punct)
    return result


def join(*parts: object, sep: object = " ") -> str:
    texts = [_str("join", "'parts' item", p) for p in parts]
    result = _str("join", "'sep'", sep).join(texts)
    return result


def count_kwargs(**kw: object) -> int:
    result = len(kw)
    return result


def total(xs: object) -> int:
    result = 0
    for x in list(xs):
        result = result + _int(x)
    return result


def squares(n: object) -> list:
    result = [i * i for i in range(_int(n))]
    return result


_MISSING = object()


def is_none(x: object = None) -> bool:
    result = x is None
    return result


def passed(x: object = _MISSING) -> bool:
    result = x is not _MISSING
    return result


def truthy(x: object) -> bool:
    result = bool(x)
    return result


def apply(f: object, x: object) -> object:
    result = f(x)
    return result


def checked(n: object) -> int:
    value = _int(n)
    if value < 0:
        err_msg = "checked() needs a non-negative number, got " + str(value)
        raise ValueError(err_msg)
    result = 0
    while (result + 1) * (result + 1) <= value:
        result = result + 1
    return result


def raise_key(key: object) -> None:
    raise KeyError(_str("raise_key", "'key'", key))


def item(xs: object, i: object) -> int:
    values = [_int(x) for x in list(xs)]
    result = values[_int(i)]
    return result


class Counter:
    """
        A counter kept by a Loup object.
    """

    def __init__(self, start: object = 0):
        self._value = _int(start)
        self._steps = 0

    @property
    def value(self) -> int:
        return self._value

    @value.setter
    def value(self, v: object) -> None:
        self._value = _int(v)
        return

    @property
    def steps(self) -> int:
        return self._steps

    def incr(self, by: object = 1) -> int:
        self._value = self._value + _int(by)
        self._steps = self._steps + 1
        return self._value

    def __repr__(self) -> str:
        result = "Counter(" + str(self._value) + ")"
        return result


def make_counter(start: object) -> Counter:
    result = Counter(start)
    return result


def counter_value(counter: object) -> int:
    if isinstance(counter, Counter) is False:
        err_msg = "counter_value() argument 'counter' must be _loupext_demo.Counter, not " + type(counter).__name__
        raise TypeError(err_msg)
    result = counter.value
    return result
