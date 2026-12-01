"""
    sys.get_asyncgen_hooks() and sys.set_asyncgen_hooks() (PEP 525), which
    sys loads from here on first use. The interpreter calls the firstiter
    hook the first time an async generator is stepped (__anext__, asend,
    athrow or aclose), as CPython does. The finalizer hook is kept but never
    called: loup-python does not finalize objects (specs/python-subset.md,
    deviation 45).
"""

import _loup


class asyncgen_hooks(tuple):
    """
        asyncgen_hooks(firstiter, finalizer): what get_asyncgen_hooks()
        returns.
    """

    n_sequence_fields = 2
    n_fields = 2
    n_unnamed_fields = 0
    _fields = ("firstiter", "finalizer")
    __match_args__ = _fields

    def __new__(cls, sequence: object, dict: object = None) -> "asyncgen_hooks":
        seq = tuple(sequence)
        if len(seq) != 2:
            msg = f"asyncgen_hooks() takes a 2-sequence ({len(seq)}-sequence given)"
            raise TypeError(msg)
        result = tuple.__new__(cls, seq)
        return result

    @property
    def firstiter(self) -> object:
        result = self[0]
        return result

    @property
    def finalizer(self) -> object:
        result = self[1]
        return result

    def __repr__(self) -> str:
        text = f"asyncgen_hooks(firstiter={self[0]!r}, finalizer={self[1]!r})"
        return text


asyncgen_hooks.__module__ = "builtins"

_hooks = {"firstiter": None, "finalizer": None}
_UNSET = object()


def get_asyncgen_hooks() -> asyncgen_hooks:
    """Return the installed asynchronous generators hooks.

This returns a namedtuple of the form (firstiter, finalizer)."""
    result = asyncgen_hooks((_hooks["firstiter"], _hooks["finalizer"]))
    return result


def set_asyncgen_hooks(firstiter: object = _UNSET, finalizer: object = _UNSET) -> None:
    """set_asyncgen_hooks([firstiter] [, finalizer])

Set a finalizer for async generators objects."""
    if finalizer is not _UNSET and finalizer is not None and not callable(finalizer):
        msg = f"callable finalizer expected, got {type(finalizer).__name__}"
        raise TypeError(msg)
    if firstiter is not _UNSET and firstiter is not None and not callable(firstiter):
        msg = f"callable firstiter expected, got {type(firstiter).__name__}"
        raise TypeError(msg)
    if finalizer is not _UNSET:
        _hooks["finalizer"] = finalizer
    if firstiter is not _UNSET:
        _hooks["firstiter"] = firstiter
        _loup.set_asyncgen_firstiter(firstiter)
    return


get_asyncgen_hooks = _loup.builtin_function(get_asyncgen_hooks, "sys.get_asyncgen_hooks")
set_asyncgen_hooks = _loup.builtin_function(set_asyncgen_hooks, "sys.set_asyncgen_hooks")
