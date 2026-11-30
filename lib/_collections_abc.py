"""
    loup-python's _collections_abc. CPython defines the container ABCs in
    _collections_abc and re-exports them from collections.abc; loup-python
    defines them in collections.abc (lib/collections/abc.py), and this
    module gives the CPython modules that import _collections_abc
    (contextlib, contextvars, io, os, random, types, weakref, ...) the same
    classes rather than a second set.
"""

from collections.abc import *
from collections.abc import __all__, _check_methods
