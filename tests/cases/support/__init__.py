"""
    Helper package for the imports_local golden test.
"""

from .shapes import Circle, area_sum
from . import counter

LOADED = ["support"]
counter.bump(name="support")
