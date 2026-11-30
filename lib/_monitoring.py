"""
    sys.monitoring (PEP 669) for loup-python: CPython's API
    (Python/instrumentation.c), with its checks and messages, over tables
    of the tools, their events and their callbacks. loup-python fires no
    monitoring events, so no callback is ever called (specs/python-subset.md,
    deviation 42). sys loads this module on the first use of
    sys.monitoring and names it "sys.monitoring".
"""

import _types

DEBUGGER_ID = 0
COVERAGE_ID = 1
PROFILER_ID = 2
OPTIMIZER_ID = 5

MISSING = object()
DISABLE = object()

# The event numbers, in CPython's order (PY_MONITORING_EVENT_*).
_EVENT_NAMES = (
    "PY_START", "PY_RESUME", "PY_RETURN", "PY_YIELD", "CALL", "LINE", "INSTRUCTION", "JUMP",
    "BRANCH_LEFT", "BRANCH_RIGHT", "STOP_ITERATION", "RAISE", "EXCEPTION_HANDLED", "PY_UNWIND",
    "PY_THROW", "RERAISE", "C_RETURN", "C_RAISE", "BRANCH",
)
_EVENT_COUNT = len(_EVENT_NAMES)
_C_RETURN_EVENTS = (1 << 16) | (1 << 17)
_C_CALL_EVENTS = _C_RETURN_EVENTS | (1 << 4)
_BRANCH = 1 << 18
_BRANCH_SIDES = (1 << 8) | (1 << 9)

events = _types.SimpleNamespace(NO_EVENTS=0, **{name: 1 << number for number, name in enumerate(_EVENT_NAMES)})

_tool_names = [None] * 6
_global_events = [0] * 6
_local_events = {}
_callbacks = {}


def _tool(tool_id):
    """
        tool_id as an int, which must name one of the six tools.
    """
    if not isinstance(tool_id, int):
        index = getattr(type(tool_id), "__index__", None)
        if index is None:
            raise TypeError(f"'{type(tool_id).__name__}' object cannot be interpreted as an integer")
        tool_id = index(tool_id)
    if tool_id < 0 or tool_id >= 6:
        raise ValueError(f"invalid tool {tool_id} (must be between 0 and 5)")
    return tool_id


def _event_set(event_set, kind):
    """
        A global or local event set, checked and normalized as CPython does
        (C_RETURN and C_RAISE follow CALL; BRANCH is its two sides).
    """
    if event_set < 0 or event_set >= (1 << _EVENT_COUNT):
        raise ValueError(f"invalid {kind}event set 0x{event_set & 0xFFFFFFFF:x}")
    if (event_set & _C_RETURN_EVENTS) and (event_set & _C_CALL_EVENTS) != _C_CALL_EVENTS:
        raise ValueError("cannot set C_RETURN or C_RAISE events independently")
    event_set &= ~_C_RETURN_EVENTS
    if event_set & _BRANCH:
        event_set = (event_set & ~_BRANCH) | _BRANCH_SIDES
    return event_set


def _in_use(tool_id):
    if _tool_names[tool_id] is None:
        raise ValueError(f"tool {tool_id} is not in use")


def use_tool_id(tool_id, name, /):
    tool_id = _tool(tool_id)
    if not isinstance(name, str):
        raise ValueError("tool name must be a str")
    if _tool_names[tool_id] is not None:
        raise ValueError(f"tool {tool_id} is already in use")
    _tool_names[tool_id] = name


def _clear(tool_id):
    _global_events[tool_id] = 0
    for code in list(_local_events):
        sets = _local_events[code]
        sets[tool_id] = 0
    for key in [key for key in _callbacks if key[0] == tool_id]:
        del _callbacks[key]


def clear_tool_id(tool_id, /):
    tool_id = _tool(tool_id)
    if _tool_names[tool_id] is not None:
        _clear(tool_id)


def free_tool_id(tool_id, /):
    tool_id = _tool(tool_id)
    if _tool_names[tool_id] is not None:
        _clear(tool_id)
    _tool_names[tool_id] = None


def get_tool(tool_id, /):
    tool_id = _tool(tool_id)
    name = _tool_names[tool_id]
    return name


def register_callback(tool_id, event, func, /):
    tool_id = _tool(tool_id)
    if bin(event & 0xFFFFFFFF).count("1") != 1:
        raise ValueError("The callback can only be set for one event at a time")
    number = event.bit_length() - 1
    if number < 0 or number >= _EVENT_COUNT:
        raise ValueError(f"invalid event {event}")
    previous = _callbacks.pop((tool_id, number), None)
    if func is not None:
        _callbacks[(tool_id, number)] = func
    return previous


def get_events(tool_id, /):
    tool_id = _tool(tool_id)
    event_set = _global_events[tool_id]
    return event_set


def set_events(tool_id, event_set, /):
    tool_id = _tool(tool_id)
    event_set = _event_set(event_set, "")
    _in_use(tool_id)
    _global_events[tool_id] = event_set


def _check_code(code):
    if type(code).__name__ != "code":
        raise TypeError("code must be a code object")


def get_local_events(tool_id, code, /):
    _check_code(code)
    tool_id = _tool(tool_id)
    sets = _local_events.get(id(code))
    event_set = 0 if sets is None else sets[tool_id]
    return event_set


def set_local_events(tool_id, code, event_set, /):
    _check_code(code)
    tool_id = _tool(tool_id)
    event_set = _event_set(event_set, "local ")
    _in_use(tool_id)
    sets = _local_events.setdefault(id(code), [0] * 6)
    sets[tool_id] = event_set


def restart_events():
    return None


def _all_events():
    found = {}
    for tool_id in range(6):
        event_set = _global_events[tool_id]
        for number, name in enumerate(_EVENT_NAMES):
            if event_set & (1 << number):
                found[name] = found.get(name, 0) | (1 << tool_id)
    return found

# CPython sys.monitoring has no docstring.
__doc__ = None
