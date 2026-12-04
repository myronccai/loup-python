"""
    Functions to run when the interpreter exits (CPython's atexit). They
    run last registered first, after the main module finishes, raises
    SystemExit or ends with an uncaught exception. An exception in one is
    reported on stderr and the others still run.
"""

import sys

__all__ = ["register", "unregister"]

# (func, args, kwargs), in registration order.
_callbacks = []


def register(func: object, *args: object, **kwargs: object) -> object:
    """
        Registers func to be called at exit with args and kwargs.

        :param func: The callable.

        :returns: func, so register can be used as a decorator.
        :raises: TypeError
    """
    if not callable(func):
        raise TypeError("the first argument must be callable")
    _callbacks.append((func, args, kwargs))
    return func


def unregister(func: object) -> None:
    """
        Removes every registration of func.

        :param func: The callable.
    """
    kept = [entry for entry in _callbacks if entry[0] != func]
    _callbacks[:] = kept
    return


def _clear() -> None:
    """
        Removes all registrations.
    """
    _callbacks.clear()
    return


def _ncallbacks() -> int:
    """
        The number of registrations.

        :returns: The count.
    """
    result = len(_callbacks)
    return result


def _run_exitfuncs() -> None:
    """
        Calls the registered functions, last first. loup-python runs this
        when the interpreter exits.
    """
    while len(_callbacks) > 0:
        func, args, kwargs = _callbacks.pop()
        try:
            func(*args, **kwargs)
        except SystemExit:
            pass
        except BaseException as exc:
            import _loup
            # CPython calls the callbacks from C: no entry for this frame.
            tb = exc.__traceback__
            if tb is not None:
                exc.__traceback__ = tb.tb_next
            _loup.unraisable(exc, f"Exception ignored in atexit callback {func!r}")
    return
