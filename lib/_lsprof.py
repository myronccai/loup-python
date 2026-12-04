"""
    _lsprof for loup-python: cProfile's profiler, CPython's
    Modules/_lsprof.c ported to Python over sys.monitoring (tool
    PROFILER_ID), as CPython 3.12+ does it. A Python function's calls are
    keyed by its code object; a C function's by its description
    ("<built-in method builtins.len>", "<method 'append' of 'list'
    objects>"). The functions of the modules that stand in for C modules
    (this one, sys.monitoring's, faulthandler's) count as C functions, as
    the interpreter reports them (_loupmon.hide). Times are kept as
    integers (nanoseconds, or the external timer's units) and scaled in
    getstats().
"""

import sys
import _loupmon
from time import perf_counter_ns as _perf_counter_ns

# Calls of these functions report as calls of C functions.
_loupmon.hide(__file__)

_PROFILER_ID = 2

# The callbacks, by event number (PY_MONITORING_EVENT_*).
_CALLBACKS = (
    (0, "_pystart_callback"),
    (1, "_pystart_callback"),
    (14, "_pythrow_callback"),
    (2, "_pyreturn_callback"),
    (3, "_pyreturn_callback"),
    (13, "_pyreturn_callback"),
    (4, "_ccall_callback"),
    (16, "_creturn_callback"),
    (17, "_creturn_callback"),
)


class _StructSeq(tuple):
    """
        The base of profiler_entry and profiler_subentry: a tuple whose
        items are also attributes, like CPython's struct sequences.
    """

    _fields: tuple = ()
    n_sequence_fields = 0
    n_fields = 0
    n_unnamed_fields = 0

    def __new__(cls, sequence: object, dict: object = None) -> "_StructSeq":
        seq = tuple(sequence)
        count = len(cls._fields)
        if len(seq) != count:
            msg = f"_lsprof.{cls.__name__}() takes a {count}-sequence ({len(seq)}-sequence given)"
            raise TypeError(msg)
        result = tuple.__new__(cls, seq)
        return result

    def __repr__(self) -> str:
        parts = ", ".join(f"{name}={value!r}" for name, value in zip(self._fields, self))
        text = f"_lsprof.{type(self).__name__}({parts})"
        return text

    def __reduce__(self) -> tuple:
        result = (type(self), (tuple(self),))
        return result


class profiler_entry(_StructSeq):
    _fields = ("code", "callcount", "reccallcount", "totaltime", "inlinetime", "calls")
    n_sequence_fields = 6
    n_fields = 6
    __match_args__ = _fields


class profiler_subentry(_StructSeq):
    _fields = ("code", "callcount", "reccallcount", "totaltime", "inlinetime")
    n_sequence_fields = 5
    n_fields = 5
    __match_args__ = _fields


_FIELD_DOCS = {
    "code": "code object or built-in function name",
    "callcount": "how many times this was called",
    "reccallcount": "how many times called recursively",
    "totaltime": "total time in this entry",
    "inlinetime": "inline time in this entry (not in subcalls)",
    "calls": "details of the calls",
}
_SUBFIELD_DOCS = {
    "code": "called code object or built-in function name",
    "callcount": "how many times this is called",
    "reccallcount": "how many times this is called recursively",
    "totaltime": "total time spent in this call",
    "inlinetime": "inline time (not in further subcalls)",
}


def _field(index: int, doc: str) -> property:
    """
        The attribute of a struct sequence's item.

        :param index: The item's index.
        :param doc: The attribute's docstring.

        :returns: The property.
    """
    result = property(lambda self: self[index], doc=doc)
    return result


for _index, _name in enumerate(profiler_entry._fields):
    setattr(profiler_entry, _name, _field(index=_index, doc=_FIELD_DOCS[_name]))
for _index, _name in enumerate(profiler_subentry._fields):
    setattr(profiler_subentry, _name, _field(index=_index, doc=_SUBFIELD_DOCS[_name]))
del _index, _name
profiler_entry.__module__ = "_lsprof"
profiler_subentry.__module__ = "_lsprof"
profiler_entry.__doc__ = None
profiler_subentry.__doc__ = None


class _Entry:
    """
        What the profiler collected for one function (ProfilerEntry).
    """

    __slots__ = ("user", "tt", "it", "callcount", "recursivecalls", "recursion_level", "calls")

    def __init__(self, user: object) -> None:
        """
            :param user: The function's code object or description.
        """
        self.user = user
        self.tt = 0
        self.it = 0
        self.callcount = 0
        self.recursivecalls = 0
        self.recursion_level = 0
        self.calls = {}
        return


class _SubEntry:
    """
        What the profiler collected for the calls of one function from
        another (ProfilerSubEntry).
    """

    __slots__ = ("callee", "tt", "it", "callcount", "recursivecalls", "recursion_level")

    def __init__(self, callee: _Entry) -> None:
        """
            :param callee: The called function's entry.
        """
        self.callee = callee
        self.tt = 0
        self.it = 0
        self.callcount = 0
        self.recursivecalls = 0
        self.recursion_level = 0
        return


class _Context:
    """
        A call in progress (ProfilerContext).
    """

    __slots__ = ("entry", "t0", "subt", "previous")

    def __init__(self, entry: _Entry, previous: "_Context | None") -> None:
        """
            :param entry: The called function's entry.
            :param previous: The caller's context.
        """
        self.entry = entry
        self.t0 = 0
        self.subt = 0
        self.previous = previous
        return


def _report_unraisable(exc: BaseException, message: str, obj: object) -> None:
    """
        Reports an exception that cannot be raised, through
        sys.unraisablehook.

        :param exc: The exception.
        :param message: What was being done.
        :param obj: The object concerned.
    """
    hook = getattr(sys, "unraisablehook", None)
    if hook is not None and hook is not getattr(sys, "__unraisablehook__", None):
        import types
        args = types.SimpleNamespace(exc_type=type(exc), exc_value=exc, exc_traceback=exc.__traceback__,
                                     err_msg=message, object=obj)
        hook(args)
        return
    print(f"{message}:", file=sys.stderr)
    print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
    return


_BUILTIN_TYPE = type(len)


def _c_label(callable: object, self_arg: object) -> "str | None":
    """
        The description of a C function a CALL event names, as CPython's
        normalizeUserObj makes it: "<built-in method mod.name>" for a
        module's function, "<method 'name' of 'type' objects>" for a type's
        method (one looked up on the type comes with its self); None for
        anything else (a Python function, a class, ...).

        :param callable: The called object.
        :param self_arg: The call's first argument (sys.monitoring.MISSING
            for none).

        :returns: The description, or None.
    """
    if type(callable) is _BUILTIN_TYPE:
        name = callable.__name__
        owner = getattr(callable, "__self__", None)
        qualname = getattr(callable, "__qualname__", name)
        dotted = "." in qualname
        if owner is None and dotted:
            # A builtin type's method, looked up on the type.
            if self_arg is sys.monitoring.MISSING:
                return None
            type_name = qualname.rpartition(".")[0]
            result = f"<method '{name}' of '{type_name}' objects>"
            return result
        if owner is not None and type(owner).__name__ != "module":
            # A builtin method bound to its object.
            type_name = qualname.rpartition(".")[0] if dotted else type(owner).__name__
            result = f"<method '{name}' of '{type_name}' objects>"
            return result
        module = callable.__module__
        if isinstance(module, str):
            result = f"<built-in method {module}.{name}>"
            return result
        result = f"<built-in method {name}>"
        return result
    if not _loupmon.is_hidden(callable):
        return None
    function = getattr(callable, "__func__", callable)
    name = function.__name__
    qualname = function.__qualname__
    module = function.__module__
    if "." in qualname:
        type_name = qualname.rpartition(".")[0]
        if module != "builtins":
            type_name = f"{module}.{type_name}"
        result = f"<method '{name}' of '{type_name}' objects>"
        return result
    result = f"<built-in method {module}.{name}>"
    return result


class Profiler:
    """Build a profiler object using the specified timer function.

The default timer is a fast built-in one based on real time.
For custom timer functions returning integers, 'timeunit' can
be a float specifying a scale (that is, how long each integer unit
is, in seconds)."""

    def __init__(self, timer: object = None, timeunit: float = 0.0, subcalls: bool = True,
                 builtins: bool = True) -> None:
        if self.__dict__.get("_in_timer", False):
            raise RuntimeError("cannot initialize profiler in external timer")
        if not isinstance(timeunit, (int, float)):
            convert = getattr(type(timeunit), "__float__", None)
            if convert is None:
                msg = f"must be real number, not {type(timeunit).__name__}"
                raise TypeError(msg)
            timeunit = convert(timeunit)
        if self.__dict__.get("_enabled", False):
            self.disable()
        self._timer = timer
        self._timeunit = float(timeunit)
        self._subcalls = bool(subcalls)
        self._builtins = bool(builtins)
        self._entries = {}
        self._current = None
        self._enabled = False
        self._in_timer = False
        return

    # ------------------------------------------------------------ timing

    def _now(self) -> int:
        """
            The time: the default timer's nanoseconds, or the external
            timer's value (in its units when timeunit is set, else seconds
            turned into nanoseconds). A timer that fails is reported as
            unraisable and gives 0.

            :returns: The time.
        """
        timer = self._timer
        if timer is None:
            result = _perf_counter_ns()
            return result
        self._in_timer = True
        try:
            value = timer()
            if self._timeunit > 0.0:
                result = value.__index__() if not isinstance(value, int) else int(value)
            elif isinstance(value, float):
                result = int((value * 1e9) // 1)
            else:
                index = getattr(type(value), "__index__", None)
                if index is None:
                    msg = f"'{type(value).__name__}' object cannot be interpreted as an integer"
                    raise TypeError(msg)
                result = index(value) * 1000000000
        except BaseException as exc:
            _report_unraisable(exc=exc, message=f"Exception ignored while calling _lsprof timer {timer!r}",
                               obj=None)
            result = 0
        finally:
            self._in_timer = False
        return result

    # ------------------------------------------------- calls and returns

    def _enter(self, key: object, user: object) -> None:
        """
            A call of the function known by key starts (ptrace_enter_call).

            :param key: The function's key (its code object's id, or its
                description).
            :param user: Its code object or description.
        """
        entry = self._entries.get(key)
        if entry is None:
            entry = _Entry(user=user)
            self._entries[key] = entry
        context = _Context(entry=entry, previous=self._current)
        self._current = context
        entry.recursion_level += 1
        previous = context.previous
        if self._subcalls and previous is not None:
            caller = previous.entry
            sub = caller.calls.get(id(entry))
            if sub is None:
                sub = _SubEntry(callee=entry)
                caller.calls[id(entry)] = sub
            sub.recursion_level += 1
        context.t0 = self._now()
        return

    def _stop(self, context: _Context, entry: _Entry) -> None:
        """
            A call ends (Stop): its times go to its function's entry, and
            to the entry of the calls from its caller.

            :param context: The call.
            :param entry: The called function's entry.
        """
        tt = self._now() - context.t0
        it = tt - context.subt
        previous = context.previous
        if previous is not None:
            previous.subt += tt
        self._current = previous
        entry.recursion_level -= 1
        if entry.recursion_level == 0:
            entry.tt += tt
        else:
            entry.recursivecalls += 1
        entry.it += it
        entry.callcount += 1
        if self._subcalls and previous is not None:
            sub = previous.entry.calls.get(id(entry))
            if sub is not None:
                sub.recursion_level -= 1
                if sub.recursion_level == 0:
                    sub.tt += tt
                else:
                    sub.recursivecalls += 1
                sub.it += it
                sub.callcount += 1
        return

    def _leave(self, key: object) -> None:
        """
            A call of the function known by key ends (ptrace_leave_call).

            :param key: The function's key.
        """
        context = self._current
        if context is None:
            return
        entry = self._entries.get(key)
        if entry is not None:
            self._stop(context=context, entry=entry)
        else:
            self._current = context.previous
        return

    def _flush_unmatched(self) -> None:
        """
            Ends the calls in progress.
        """
        while self._current is not None:
            context = self._current
            self._stop(context=context, entry=context.entry)
        return

    # -------------------------------------------------------- callbacks

    def _pystart_callback(self, *args: object) -> None:
        if len(args) < 2:
            msg = f"_pystart_callback expected 2 arguments, got {len(args)}"
            raise TypeError(msg)
        code = args[0]
        self._enter(key=id(code), user=code)
        return None

    def _pythrow_callback(self, *args: object) -> None:
        if len(args) < 3:
            msg = f"_pythrow_callback expected 3 arguments, got {len(args)}"
            raise TypeError(msg)
        code = args[0]
        self._enter(key=id(code), user=code)
        return None

    def _pyreturn_callback(self, *args: object) -> None:
        if len(args) < 3:
            msg = f"_pyreturn_callback expected 3 arguments, got {len(args)}"
            raise TypeError(msg)
        code = args[0]
        self._leave(key=id(code))
        return None

    def _ccall_callback(self, *args: object) -> None:
        if len(args) < 4:
            msg = f"_ccall_callback expected 4 arguments, got {len(args)}"
            raise TypeError(msg)
        if self._builtins:
            label = _c_label(callable=args[2], self_arg=args[3])
            if label is not None:
                self._enter(key=label, user=label)
        return None

    def _creturn_callback(self, *args: object) -> None:
        if len(args) < 4:
            msg = f"_creturn_callback expected 4 arguments, got {len(args)}"
            raise TypeError(msg)
        if self._builtins:
            label = _c_label(callable=args[2], self_arg=args[3])
            if label is not None:
                self._leave(key=label)
        return None

    # ------------------------------------------------------- the methods

    def getstats(self) -> list:
        """list of profiler_entry objects.

getstats() -> list of profiler_entry objects

Return all information collected by the profiler.
Each profiler_entry is a tuple-like object with the
following attributes:

    code          code object
    callcount     how many times this was called
    reccallcount  how many times called recursively
    totaltime     total time in this entry
    inlinetime    inline time in this entry (not in subcalls)
    calls         details of the calls

The calls attribute is either None or a list of
profiler_subentry objects:

    code          called code object
    callcount     how many times this is called
    reccallcount  how many times this is called recursively
    totaltime     total time spent in this call
    inlinetime    inline time (not in further subcalls)"""
        if self._timer is None or self._timeunit == 0.0:
            factor = 1e-9
        else:
            factor = self._timeunit
        stats = []
        for entry in list(self._entries.values()):
            if entry.callcount == 0:
                continue
            calls = None
            if len(entry.calls) > 0:
                calls = []
                for sub in list(entry.calls.values()):
                    calls.append(profiler_subentry((sub.callee.user, sub.callcount, sub.recursivecalls,
                                                    factor * sub.tt, factor * sub.it)))
            stats.append(profiler_entry((entry.user, entry.callcount, entry.recursivecalls,
                                         factor * entry.tt, factor * entry.it, calls)))
        return stats

    def enable(self, subcalls: bool = True, builtins: bool = True) -> None:
        """Start collecting profiling information.

  subcalls
    If True, also records for each function
    statistics separated according to its current caller.
  builtins
    If True, records the time spent in
    built-in functions separately from their caller."""
        self._subcalls = bool(subcalls)
        self._builtins = bool(builtins)
        monitoring = sys.monitoring
        monitoring.use_tool_id(_PROFILER_ID, "cProfile")
        events = 0
        for event, name in _CALLBACKS:
            callback = getattr(self, name)
            monitoring.register_callback(_PROFILER_ID, 1 << event, callback)
            events |= 1 << event
        monitoring.set_events(_PROFILER_ID, events)
        self._enabled = True
        return None

    def disable(self) -> None:
        """Stop collecting profiling information."""
        if self._in_timer:
            raise RuntimeError("cannot disable profiler in external timer")
        if self._enabled:
            monitoring = sys.monitoring
            for event, _name in _CALLBACKS:
                monitoring.register_callback(_PROFILER_ID, 1 << event, None)
            monitoring.set_events(_PROFILER_ID, 0)
            monitoring.free_tool_id(_PROFILER_ID)
            self._enabled = False
        self._flush_unmatched()
        return None

    def clear(self) -> None:
        """Clear all profiling information collected so far."""
        if self._in_timer:
            raise RuntimeError("cannot clear profiler in external timer")
        self._entries = {}
        self._current = None
        return None


Profiler.__module__ = "_lsprof"
