"""This module provides access to the garbage collector for reference cycles.

enable() -- Enable automatic garbage collection.
disable() -- Disable automatic garbage collection.
isenabled() -- Returns true if automatic collection is enabled.
collect() -- Do a full collection right now.
get_count() -- Return the current collection counts.
get_stats() -- Return list of dictionaries containing per-generation stats.
set_debug() -- Set debugging flags.
get_debug() -- Get debugging flags.
set_threshold() -- Set the collection thresholds.
get_threshold() -- Return the current collection thresholds.
get_objects() -- Return a list of all objects tracked by the collector.
is_tracked() -- Returns true if a given object is tracked.
is_finalized() -- Returns true if a given object has been already finalized.
get_referrers() -- Return the list of objects that refer to an object.
get_referents() -- Return the list of objects that an object refers to.
freeze() -- Freeze all tracked objects and ignore them for future collections.
unfreeze() -- Unfreeze all objects in the permanent generation.
get_freeze_count() -- Return the number of objects in the permanent generation.
"""

# loup-python's version of CPython's C module gc (Modules/gcmodule.c).
# loup-python frees no object (usersguide/loup-notes.md #24), so there is
# nothing to collect: collect() finds nothing and returns 0, and the
# collector's state (enabled, thresholds, debugging flags, the frozen
# count) is kept only to be read back. get_objects() and get_referrers()
# return empty lists, because objects cannot be enumerated
# (specs/python-subset.md, deviation 34).

DEBUG_STATS = 1
DEBUG_COLLECTABLE = 2
DEBUG_UNCOLLECTABLE = 4
DEBUG_SAVEALL = 32
DEBUG_LEAK = DEBUG_COLLECTABLE | DEBUG_UNCOLLECTABLE | DEBUG_SAVEALL

garbage = []
callbacks = []

_state = {"enabled": True, "debug": 0, "threshold": (2000, 10, 10), "collections": 0}
_ATOMIC = (int, float, complex, str, bytes, type(None))


def _int(value):
    if isinstance(value, int):
        return value
    index = getattr(type(value), "__index__", None)
    if index is None:
        raise TypeError(f"'{type(value).__name__}' object cannot be interpreted as an integer")
    result = index(value)
    return result


def enable():
    """Enable automatic garbage collection."""
    _state["enabled"] = True


def disable():
    """Disable automatic garbage collection."""
    _state["enabled"] = False


def isenabled():
    """Returns true if automatic garbage collection is enabled."""
    enabled = _state["enabled"]
    return enabled


def collect(generation=2):
    """Run the garbage collector.

With no arguments, run a full collection.  The optional argument
may be an integer specifying which generation to collect.  A ValueError
is raised if the generation number is invalid.

The number of unreachable objects is returned."""
    generation = _int(generation)
    if generation < 0 or generation > 2:
        raise ValueError("invalid generation")
    for callback in list(callbacks):
        callback("start", {"generation": generation, "collected": 0, "uncollectable": 0})
    _state["collections"] += 1
    for callback in list(callbacks):
        callback("stop", {"generation": generation, "collected": 0, "uncollectable": 0})
    return 0


def get_count():
    """Return a three-tuple of the current collection counts."""
    return (0, 0, 0)


def get_debug():
    """Get the garbage collection debugging flags."""
    flags = _state["debug"]
    return flags


def set_debug(flags, /):
    """Set the garbage collection debugging flags.

  flags
    An integer that can have the following bits turned on:
      DEBUG_STATS - Print statistics during collection.
      DEBUG_COLLECTABLE - Print collectable objects found.
      DEBUG_UNCOLLECTABLE - Print unreachable but uncollectable objects
        found.
      DEBUG_SAVEALL - Save objects to gc.garbage rather than freeing them.
      DEBUG_LEAK - Debug leaking programs (everything but STATS).

Debugging information is written to sys.stderr."""
    _state["debug"] = _int(flags)


def get_threshold():
    """Return the current collection thresholds."""
    threshold = _state["threshold"]
    return threshold


def set_threshold(*args):
    """set_threshold(threshold0, [threshold1, [threshold2]])
Set the collection thresholds (the collection frequency).

Setting 'threshold0' to zero disables collection.
"""
    if len(args) < 1 or len(args) > 3:
        raise TypeError("gc.set_threshold requires 1 to 3 arguments")
    values = list(_state["threshold"])
    for position, value in enumerate(args):
        values[position] = _int(value)
    _state["threshold"] = tuple(values)


def get_objects(generation=None):
    """Return a list of objects tracked by the collector (excluding the list returned).

  generation
    Generation to extract the objects from.

If generation is not None, return only the objects tracked by the collector
that are in that generation."""
    if generation is not None:
        generation = _int(generation)
        if generation >= 3:
            raise ValueError("generation parameter must be less than the number of available generations (3)")
        if generation < 0:
            raise ValueError("generation parameter cannot be negative")
    return []


def get_stats():
    """Return a list of dictionaries containing per-generation statistics."""
    stats = [{"collections": _state["collections"] if generation == 2 else 0, "collected": 0,
              "uncollectable": 0, "candidates": 0, "duration": 0.0} for generation in range(3)]
    return stats


def get_referrers(*objs):
    """Return the list of objects that directly refer to any of 'objs'."""
    return []


def get_referents(*objs):
    """Return the list of objects that are directly referred to by 'objs'."""
    found = []
    for obj in objs:
        if isinstance(obj, _ATOMIC):
            continue
        if isinstance(obj, (list, tuple, set, frozenset)):
            found.extend(obj)
        elif isinstance(obj, dict):
            # CPython does not visit the keys of a dict whose keys are all str.
            str_keys = all(isinstance(key, str) for key in obj)
            for key, value in obj.items():
                if not str_keys:
                    found.append(key)
                found.append(value)
        else:
            namespace = getattr(obj, "__dict__", None)
            if isinstance(namespace, dict):
                found.append(namespace)
            found.append(type(obj))
    return found


def is_tracked(obj, /):
    """Returns true if the object is tracked by the garbage collector.

Simple atomic objects will return false."""
    tracked = not isinstance(obj, _ATOMIC)
    return tracked


def is_finalized(obj, /):
    """Returns true if the object has been already finalized by the GC."""
    return False


def freeze():
    """Freeze all current tracked objects and ignore them for future collections.

This can be used before a POSIX fork() call to make the gc copy-on-write friendly.
Note: collection before a POSIX fork() call may free pages for future allocation
which can cause copy-on-write."""
    return None


def unfreeze():
    """Unfreeze all objects in the permanent generation.

Put all objects in the permanent generation back into oldest generation."""
    return None


def get_freeze_count():
    """Return the number of objects in the permanent generation."""
    return 0
