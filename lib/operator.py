"""
    Standard operators as functions, following CPython 3.12's operator module.
    Function names follow the standard library (stdlib naming exception).
"""

_builtin_abs = abs


def lt(a: object, b: object) -> object:
    """
        Same as a < b.

        :param a: Left operand.
        :param b: Right operand.

        :returns: The result.
    """
    result = a < b
    return result


def le(a: object, b: object) -> object:
    """
        Same as a <= b.

        :param a: Left operand.
        :param b: Right operand.

        :returns: The result.
    """
    result = a <= b
    return result


def eq(a: object, b: object) -> object:
    """
        Same as a == b.

        :param a: Left operand.
        :param b: Right operand.

        :returns: The result.
    """
    result = a == b
    return result


def ne(a: object, b: object) -> object:
    """
        Same as a != b.

        :param a: Left operand.
        :param b: Right operand.

        :returns: The result.
    """
    result = a != b
    return result


def ge(a: object, b: object) -> object:
    """
        Same as a >= b.

        :param a: Left operand.
        :param b: Right operand.

        :returns: The result.
    """
    result = a >= b
    return result


def gt(a: object, b: object) -> object:
    """
        Same as a > b.

        :param a: Left operand.
        :param b: Right operand.

        :returns: The result.
    """
    result = a > b
    return result


def is_(a: object, b: object) -> object:
    """
        Same as a is b.

        :param a: Left operand.
        :param b: Right operand.

        :returns: The result.
    """
    result = a is b
    return result


def is_not(a: object, b: object) -> object:
    """
        Same as a is not b.

        :param a: Left operand.
        :param b: Right operand.

        :returns: The result.
    """
    result = a is not b
    return result


def add(a: object, b: object) -> object:
    """
        Same as a + b.

        :param a: Left operand.
        :param b: Right operand.

        :returns: The result.
    """
    result = a + b
    return result


def and_(a: object, b: object) -> object:
    """
        Same as a & b.

        :param a: Left operand.
        :param b: Right operand.

        :returns: The result.
    """
    result = a & b
    return result


def floordiv(a: object, b: object) -> object:
    """
        Same as a // b.

        :param a: Left operand.
        :param b: Right operand.

        :returns: The result.
    """
    result = a // b
    return result


def lshift(a: object, b: object) -> object:
    """
        Same as a << b.

        :param a: Left operand.
        :param b: Right operand.

        :returns: The result.
    """
    result = a << b
    return result


def mod(a: object, b: object) -> object:
    """
        Same as a % b.

        :param a: Left operand.
        :param b: Right operand.

        :returns: The result.
    """
    result = a % b
    return result


def mul(a: object, b: object) -> object:
    """
        Same as a * b.

        :param a: Left operand.
        :param b: Right operand.

        :returns: The result.
    """
    result = a * b
    return result


def matmul(a: object, b: object) -> object:
    """
        Same as a @ b.

        :param a: Left operand.
        :param b: Right operand.

        :returns: The result.
    """
    result = a @ b
    return result


def or_(a: object, b: object) -> object:
    """
        Same as a | b.

        :param a: Left operand.
        :param b: Right operand.

        :returns: The result.
    """
    result = a | b
    return result


def pow(a: object, b: object) -> object:
    """
        Same as a ** b.

        :param a: Left operand.
        :param b: Right operand.

        :returns: The result.
    """
    result = a ** b
    return result


def rshift(a: object, b: object) -> object:
    """
        Same as a >> b.

        :param a: Left operand.
        :param b: Right operand.

        :returns: The result.
    """
    result = a >> b
    return result


def sub(a: object, b: object) -> object:
    """
        Same as a - b.

        :param a: Left operand.
        :param b: Right operand.

        :returns: The result.
    """
    result = a - b
    return result


def truediv(a: object, b: object) -> object:
    """
        Same as a / b.

        :param a: Left operand.
        :param b: Right operand.

        :returns: The result.
    """
    result = a / b
    return result


def xor(a: object, b: object) -> object:
    """
        Same as a ^ b.

        :param a: Left operand.
        :param b: Right operand.

        :returns: The result.
    """
    result = a ^ b
    return result


def concat(a: object, b: object) -> object:
    """
        Same as a + b.

        :param a: Left operand.
        :param b: Right operand.

        :returns: The result.
    """
    result = a + b
    return result


def contains(a: object, b: object) -> object:
    """
        Same as b in a.

        :param a: Left operand.
        :param b: Right operand.

        :returns: The result.
    """
    result = b in a
    return result


def getitem(a: object, b: object) -> object:
    """
        Same as a[b].

        :param a: Left operand.
        :param b: Right operand.

        :returns: The result.
    """
    result = a[b]
    return result


def not_(a: object) -> object:
    """
        Same as not a.

        :param a: The operand.

        :returns: The result.
    """
    result = not a
    return result


def inv(a: object) -> object:
    """
        Same as ~a.

        :param a: The operand.

        :returns: The result.
    """
    result = ~a
    return result


def neg(a: object) -> object:
    """
        Same as -a.

        :param a: The operand.

        :returns: The result.
    """
    result = -a
    return result


def pos(a: object) -> object:
    """
        Same as +a.

        :param a: The operand.

        :returns: The result.
    """
    result = +a
    return result


def iadd(a: object, b: object) -> object:
    """
        Same as a += b.

        :param a: Left operand.
        :param b: Right operand.

        :returns: The updated left operand.
    """
    a += b
    return a


def iand(a: object, b: object) -> object:
    """
        Same as a &= b.

        :param a: Left operand.
        :param b: Right operand.

        :returns: The updated left operand.
    """
    a &= b
    return a


def iconcat(a: object, b: object) -> object:
    """
        Same as a += b.

        :param a: Left operand.
        :param b: Right operand.

        :returns: The updated left operand.
    """
    a += b
    return a


def ifloordiv(a: object, b: object) -> object:
    """
        Same as a //= b.

        :param a: Left operand.
        :param b: Right operand.

        :returns: The updated left operand.
    """
    a //= b
    return a


def ilshift(a: object, b: object) -> object:
    """
        Same as a <<= b.

        :param a: Left operand.
        :param b: Right operand.

        :returns: The updated left operand.
    """
    a <<= b
    return a


def imod(a: object, b: object) -> object:
    """
        Same as a %= b.

        :param a: Left operand.
        :param b: Right operand.

        :returns: The updated left operand.
    """
    a %= b
    return a


def imul(a: object, b: object) -> object:
    """
        Same as a *= b.

        :param a: Left operand.
        :param b: Right operand.

        :returns: The updated left operand.
    """
    a *= b
    return a


def imatmul(a: object, b: object) -> object:
    """
        Same as a @= b.

        :param a: Left operand.
        :param b: Right operand.

        :returns: The updated left operand.
    """
    a @= b
    return a


def ior(a: object, b: object) -> object:
    """
        Same as a |= b.

        :param a: Left operand.
        :param b: Right operand.

        :returns: The updated left operand.
    """
    a |= b
    return a


def ipow(a: object, b: object) -> object:
    """
        Same as a **= b.

        :param a: Left operand.
        :param b: Right operand.

        :returns: The updated left operand.
    """
    a **= b
    return a


def irshift(a: object, b: object) -> object:
    """
        Same as a >>= b.

        :param a: Left operand.
        :param b: Right operand.

        :returns: The updated left operand.
    """
    a >>= b
    return a


def isub(a: object, b: object) -> object:
    """
        Same as a -= b.

        :param a: Left operand.
        :param b: Right operand.

        :returns: The updated left operand.
    """
    a -= b
    return a


def itruediv(a: object, b: object) -> object:
    """
        Same as a /= b.

        :param a: Left operand.
        :param b: Right operand.

        :returns: The updated left operand.
    """
    a /= b
    return a


def ixor(a: object, b: object) -> object:
    """
        Same as a ^= b.

        :param a: Left operand.
        :param b: Right operand.

        :returns: The updated left operand.
    """
    a ^= b
    return a


def truth(a: object) -> bool:
    """
        True when a is true.

        :param a: The operand.

        :returns: The truth value.
    """
    result = bool(a)
    return result


def abs(a: object) -> object:
    """
        Same as abs(a).

        :param a: The operand.

        :returns: The absolute value.
    """
    result = _builtin_abs(a)
    return result


def index(a: object) -> int:
    """
        Same as a.__index__().

        :param a: The operand.

        :returns: The integer value.
        :raises: TypeError
    """
    if isinstance(a, int):
        result = int(a)
        return result
    method = getattr(a, "__index__", None)
    if method is None:
        err_msg = f"'{type(a).__name__}' object cannot be interpreted as an integer"
        raise TypeError(err_msg)
    result = method()
    return result


def countOf(a: object, b: object) -> int:
    """
        Counts the items of a that are (or equal) b.

        :param a: The sequence.
        :param b: The value.

        :returns: The count.
    """
    count = 0
    for item in a:
        if item is b or item == b:
            count += 1
    return count


def indexOf(a: object, b: object) -> int:
    """
        Position of the first item of a that is (or equals) b.

        :param a: The sequence.
        :param b: The value.

        :returns: The index.
        :raises: ValueError
    """
    for position, item in enumerate(a):
        if item is b or item == b:
            return position
    raise ValueError("sequence.index(x): x not in sequence")


def setitem(a: object, b: object, c: object) -> None:
    """
        Same as a[b] = c.

        :param a: The container.
        :param b: The key.
        :param c: The value.
    """
    a[b] = c
    return


def delitem(a: object, b: object) -> None:
    """
        Same as del a[b].

        :param a: The container.
        :param b: The key.
    """
    del a[b]
    return


def call(obj: object, /, *args: object, **kwargs: object) -> object:
    """
        Same as obj(*args, **kwargs).

        :param obj: The callable.
        :param args: Positional arguments.
        :param kwargs: Keyword arguments.

        :returns: The call's result.
    """
    result = obj(*args, **kwargs)
    return result


def length_hint(obj: object, default: int = 0) -> int:
    """
        Estimated length of obj.

        :param obj: The object.
        :param default: Returned when the length is unknown.

        :returns: The length.
    """
    if hasattr(obj, "__len__"):
        result = len(obj)
        return result
    hint = getattr(obj, "__length_hint__", None)
    if hint is None:
        return default
    result = hint()
    return result


class attrgetter:
    """
        Callable fetching the given attribute(s); dotted names are allowed.
    """

    def __init__(self, attr: str, *attrs: str):
        self._attrs = (attr,) + attrs

    def _resolve(self, obj: object, name: str) -> object:
        for part in name.split("."):
            obj = getattr(obj, part)
        return obj

    def __call__(self, obj: object) -> object:
        if len(self._attrs) == 1:
            result = self._resolve(obj=obj, name=self._attrs[0])
            return result
        result = tuple(self._resolve(obj=obj, name=name) for name in self._attrs)
        return result

    def __repr__(self) -> str:
        args = ", ".join(repr(a) for a in self._attrs)
        text = f"operator.attrgetter({args})"
        return text


class itemgetter:
    """
        Callable fetching the given item(s).
    """

    def __init__(self, item: object, *items: object):
        self._items = (item,) + items

    def __call__(self, obj: object) -> object:
        if len(self._items) == 1:
            result = obj[self._items[0]]
            return result
        result = tuple(obj[i] for i in self._items)
        return result

    def __repr__(self) -> str:
        args = ", ".join(repr(i) for i in self._items)
        text = f"operator.itemgetter({args})"
        return text


class methodcaller:
    """
        Callable calling the named method with fixed arguments.
    """

    def __init__(self, name: str, *args: object, **kwargs: object):
        self._name = name
        self._args = args
        self._kwargs = kwargs

    def __call__(self, obj: object) -> object:
        method = getattr(obj, self._name)
        result = method(*self._args, **self._kwargs)
        return result

    def __repr__(self) -> str:
        parts = [repr(self._name)]
        parts.extend(repr(a) for a in self._args)
        parts.extend(f"{k}={v!r}" for k, v in self._kwargs.items())
        text = f"operator.methodcaller({', '.join(parts)})"
        return text


invert = inv

__lt__ = lt
__le__ = le
__eq__ = eq
__ne__ = ne
__ge__ = ge
__gt__ = gt
__abs__ = abs
__add__ = add
__and__ = and_
__floordiv__ = floordiv
__index__ = index
__inv__ = inv
__invert__ = invert
__lshift__ = lshift
__mod__ = mod
__mul__ = mul
__matmul__ = matmul
__neg__ = neg
__not__ = not_
__or__ = or_
__pos__ = pos
__pow__ = pow
__rshift__ = rshift
__sub__ = sub
__truediv__ = truediv
__xor__ = xor
__concat__ = concat
__contains__ = contains
__delitem__ = delitem
__getitem__ = getitem
__setitem__ = setitem
__iadd__ = iadd
__iand__ = iand
__iconcat__ = iconcat
__ifloordiv__ = ifloordiv
__ilshift__ = ilshift
__imod__ = imod
__imul__ = imul
__imatmul__ = imatmul
__ior__ = ior
__ipow__ = ipow
__irshift__ = irshift
__isub__ = isub
__itruediv__ = itruediv
__ixor__ = ixor
