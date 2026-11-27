"""
    A package whose own submodule is imported lazily (lazy_imports golden test).
"""

lazy from . import part
lazy from .part import NAME


def get() -> tuple:
    result = (part.NAME, NAME)
    return result
