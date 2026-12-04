"""Operator interface.

This module exports a set of functions implemented in C corresponding
to the intrinsic operators of Python.  For example, operator.add(x, y)
is equivalent to the expression x+y.  The function names are those
used for special methods; variants without leading and trailing
'__' are also provided for convenience."""

# loup-python's stand-in for CPython's _operator C module. The docstring
# above is the C module's, which operator.py takes as its own. The
# operator functions themselves stay operator.py's pure-Python ones
# (`from _operator import *` imports nothing: __all__ is empty); only
# `_compare_digest`, which hmac imports from here when OpenSSL's _hashlib
# is missing, is defined.

__all__ = []


def _buffer_bytes(value: object) -> bytes:
    """
        The bytes of a bytes-like object, as CPython's buffer request.

        :param value: The object.

        :returns: A copy of its bytes.
        :raises: TypeError if it is not bytes-like.
    """
    if isinstance(value, str):
        err_msg = "a bytes-like object is required, not 'str'"
        raise TypeError(err_msg)
    try:
        view = memoryview(value)
    except TypeError:
        err_msg = "a bytes-like object is required, not '{}'".format(type(value).__name__)
        raise TypeError(err_msg) from None
    data = view.tobytes()
    return data


def _is_buffer(value: object) -> bool:
    """
        Whether an object offers the buffer protocol.

        :param value: The object.

        :returns: True for bytes, bytearray, memoryview and classes with
            __buffer__ (PEP 688).
    """
    if isinstance(value, (bytes, bytearray, memoryview)):
        return True
    found = getattr(type(value), "__buffer__", None) is not None
    return found


def _compare_digest_impl(*args: object, **kwargs: object) -> bool:
    """
        Return 'a == b'.

        This function uses an approach designed to prevent
        timing analysis, making it appropriate for cryptography.

        a and b must both be of the same type: either str (ASCII only),
        or any bytes-like object.

        Note: If a and b are of different lengths, or if an error occurs,
        a timing attack could theoretically reveal information about the
        types and lengths of a and b--but not their values.

        :param args: a and b.
        :param kwargs: None are accepted.

        :returns: Whether a and b are equal.
        :raises: TypeError for keyword arguments, a wrong argument count,
            non-ASCII strings or objects that are not bytes-like.
    """
    if len(kwargs) > 0:
        err_msg = "_operator._compare_digest() takes no keyword arguments"
        raise TypeError(err_msg)
    if len(args) != 2:
        err_msg = "_compare_digest expected 2 arguments, got {}".format(len(args))
        raise TypeError(err_msg)
    a, b = args
    if isinstance(a, str) and isinstance(b, str):
        if not a.isascii() or not b.isascii():
            err_msg = "comparing strings with non-ASCII characters is not supported"
            raise TypeError(err_msg)
        left = a.encode("ascii")
        right = b.encode("ascii")
    else:
        if not _is_buffer(a) and not _is_buffer(b):
            err_msg = "unsupported operand types(s) or combination of types: '{}' and '{}'".format(
                type(a).__name__, type(b).__name__)
            raise TypeError(err_msg)
        left = _buffer_bytes(a)
        right = _buffer_bytes(b)
    # Every byte of b is looked at whatever the bytes are; with different
    # lengths, b is compared with itself and the result is False.
    same_length = len(left) == len(right)
    result = 0
    if same_length is False:
        result = 1
        left = right
    for x, y in zip(left, right):
        result |= x ^ y
    equal = result == 0
    return equal


class _BuiltinFunction:
    """
        A function that, as CPython's builtin functions, does not bind as a
        method when stored on a class (`compare = _operator._compare_digest`
        gives the same object back from an instance).
    """

    def __init__(self, func: object, name: str):
        self._func = func
        self.__name__ = name
        self.__qualname__ = name
        self.__module__ = "_operator"
        self.__doc__ = func.__doc__

    def __call__(self, *args: object, **kwargs: object) -> object:
        result = self._func(*args, **kwargs)
        return result

    def __repr__(self) -> str:
        text = "<built-in function {}>".format(self.__name__)
        return text

    def __reduce__(self) -> str:
        return self.__name__


_compare_digest = _BuiltinFunction(_compare_digest_impl, "_compare_digest")
