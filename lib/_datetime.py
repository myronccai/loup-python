"""
    loup-python's version of CPython's C module _datetime: the classes of
    CPython's Lib/_pydatetime.py (which CPython's datetime falls back to
    without _datetime), and datetime_CAPI, a capsule with no C API behind
    it.
"""

from _pydatetime import *
from _pydatetime import __all__
import _types

__doc__ = "Fast implementation of the datetime module."

datetime_CAPI = _types._capsule(name="datetime.datetime_CAPI")
