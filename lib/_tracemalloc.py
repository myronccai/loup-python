"""Debug module to trace memory blocks allocated by Python."""

# _tracemalloc for loup-python: CPython's API (Python/tracemalloc.c),
# without traces. loup-python's objects live in the Loup runtime's memory,
# which has no allocation hook and is never freed, so start() only records
# that tracing is on and its traceback limit: _get_traces() is empty,
# _get_object_traceback() is None and the traced memory stays (0, 0).
# tracemalloc (CPython's Lib/tracemalloc.py) works over this unchanged:
# its snapshots are empty.

import _loupmon

# Calls of these functions report as calls of C functions.
_loupmon.hide(__file__)

_MAX_NFRAME = 65535


class _State:
    """
        Whether tracing is on, and the traceback limit.
    """

    def __init__(self) -> None:
        self.tracing = False
        self.limit = 1
        return


_state = _State()


def start(nframe: int = 1, /) -> None:
    """Start tracing Python memory allocations.

Also set the maximum number of frames stored in the traceback of a
trace to nframe."""
    if not isinstance(nframe, int):
        index = getattr(type(nframe), "__index__", None)
        if index is None:
            msg = f"'{type(nframe).__name__}' object cannot be interpreted as an integer"
            raise TypeError(msg)
        nframe = index(nframe)
    if nframe > 2 ** 31 - 1 or nframe < -2 ** 31:
        raise OverflowError("Python int too large to convert to C int")
    if nframe < 1 or nframe > _MAX_NFRAME:
        raise ValueError(f"the number of frames must be in range [1; {_MAX_NFRAME}]")
    _state.limit = int(nframe)
    _state.tracing = True
    return None


def stop() -> None:
    """Stop tracing Python memory allocations.

Also clear traces of memory blocks allocated by Python."""
    _state.tracing = False
    return None


def is_tracing() -> bool:
    """Return True if the tracemalloc module is tracing Python memory allocations."""
    result = _state.tracing
    return result


def get_traceback_limit() -> int:
    """Get the maximum number of frames stored in the traceback of a trace.

By default, a trace of an allocated memory block only stores
the most recent frame: the limit is 1."""
    result = _state.limit
    return result


def get_traced_memory() -> tuple:
    """Get the current size and peak size of memory blocks traced by tracemalloc.

Returns a tuple: (current: int, peak: int)."""
    result = (0, 0)
    return result


def get_tracemalloc_memory() -> int:
    """Get the memory usage in bytes of the tracemalloc module.

This memory is used internally to trace memory allocations."""
    return 0


def reset_peak() -> None:
    """Set the peak size of memory blocks traced by tracemalloc to the current size.

Do nothing if the tracemalloc module is not tracing memory allocations."""
    return None


def clear_traces() -> None:
    """Clear traces of memory blocks allocated by Python."""
    return None


def _get_traces() -> list:
    """Get traces of all memory blocks allocated by Python.

Return a list of (size: int, traceback: tuple) tuples.
traceback is a tuple of (filename: str, lineno: int) tuples.

Return an empty list if the tracemalloc module is disabled."""
    result = []
    return result


def _get_object_traceback(obj: object, /) -> None:
    """Get the traceback where the Python object obj was allocated.

Return a tuple of (filename: str, lineno: int) tuples.
Return None if the tracemalloc module is disabled or did not
trace the allocation of the object."""
    return None
