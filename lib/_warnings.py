"""
    loup-python's version of CPython's C module _warnings: the functions
    and state of CPython's pure-Python Lib/_py_warnings.py, under the names
    CPython's warnings module imports from _warnings. Like the C module, it
    starts with the default filters.
"""

import _py_warnings
from _py_warnings import (
    _filters_mutated_lock_held,
    _warnings_context,
    filters,
    warn,
    warn_explicit,
)

_defaultaction = _py_warnings.defaultaction
_onceregistry = _py_warnings.onceregistry


def _acquire_lock() -> None:
    """
        Takes the lock of the filters (the C module's _acquire_lock).

        :returns: None
    """
    _py_warnings._lock.acquire()
    return


def _release_lock() -> None:
    """
        Releases the lock of the filters.

        :returns: None
        :raises: RuntimeError
    """
    _py_warnings._lock.release()
    return


def _install_defaults() -> None:
    """
        Adds CPython's default filters, as the C module does when it starts
        (warnings then skips its own _setup_defaults).

        :returns: None
    """
    if len(filters) > 0:
        return
    previous = _py_warnings._wm
    _py_warnings._set_module(_py_warnings)
    try:
        _py_warnings._setup_defaults()
    finally:
        _py_warnings._set_module(previous)
    return


_install_defaults()
