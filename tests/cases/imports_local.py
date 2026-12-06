import sys
import support
import support.shapes
from support import Circle, counter
from support.shapes import area_sum as total_area
from support.units import scale
import support.counter as ctr

print(support.LOADED, sorted(counter.loads.items()), ctr is counter, support.shapes.Circle is Circle)
c = Circle(2.0)
print(c, round(c.area(), 4), round(total_area([c, Circle(1.0)]), 4), scale(factor=3.0))
print(__name__, support.__name__, support.shapes.__name__, Circle.__module__, Circle.__qualname__)
print("support" in sys.modules, "support.shapes" in sys.modules, sys.modules["support.units"].scale is scale)
import support
print(sorted(counter.loads.items()), hasattr(support, "units"), hasattr(support, "counter"))
try:
    import support.missing
except ImportError as e:
    print(type(e).__name__, str(e).replace(sys.path[0], "<dir>"))
try:
    from support import nothing_here
except ImportError as e:
    print(type(e).__name__, str(e).replace(sys.path[0], "<dir>"))
if __name__ == "__main__":
    print("main block ran", sys.argv[1:])


# __import__'s package for a relative import (importlib's _calc___package__):
# __package__, else __spec__.parent, else __name__ with an ImportWarning.
import warnings as _warnings

for _globals in ({"__package__": None, "__spec__": None, "__name__": "__main__"}, {"__package__": 1},
                 {"__name__": "nowhere.mod"}, {}, {"__package__": ""}):
    with _warnings.catch_warnings(record=True) as _caught:
        _warnings.simplefilter("always")
        try:
            __import__("", _globals, {}, ("foo",), 1)
        except Exception as _e:
            print("calc package", type(_e).__name__, _e, [w.category.__name__ for w in _caught])
