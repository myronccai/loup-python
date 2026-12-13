# Functions of a module read back from the module cache. The VM leaves the
# body of a function with no nested function or class undecoded and decodes
# it when something reads it (FuncDef.ensureBody): docstrings,
# __static_attributes__, code object details, the tree walker's calls and
# tracebacks must come out the same as after a fresh parse.
import annotationlib
import importlib
import inspect
import sys
import types
from support import cache_bodies as cb


def show(label, fn):
    try:
        print(label, fn())
    except Exception as e:
        print(label, type(e).__name__, e)
    return None


def report(m, label):
    print("--", label)
    show("plain", lambda: (m.plain(3), m.plain.__doc__))
    show("nodoc", lambda: (m.nodoc(2), m.nodoc.__doc__))
    show("only_doc", lambda: (m.only_doc(), m.only_doc.__doc__))
    show("not_doc", lambda: (m.not_doc(), m.not_doc.__doc__))
    show("bytes_first", lambda: (m.bytes_first(), m.bytes_first.__doc__))
    show("with_inner", lambda: (m.with_inner(2)(3), m.with_inner.__doc__, m.with_inner(1).__doc__))
    show("lam", lambda: (m.lam(4), m.lam.__doc__))
    show("gen", lambda: (list(m.gen(4)), m.gen.__doc__))
    c = m.coro(1)
    try:
        c.send(None)
    except StopIteration as e:
        print("coro", e.value, m.coro.__doc__)
    show("uses_globals", m.uses_globals)
    show("Shape", lambda: (m.Shape(3).area(), m.Shape.__doc__, m.Shape.area.__doc__, m.Shape.grow.__doc__))
    show("static attributes", lambda: (m.Shape.__static_attributes__, m.Shape.Nested.__static_attributes__,
                                       m.Empty.__static_attributes__))
    code = m.plain.__code__
    show("co_varnames", lambda: code.co_varnames)
    show("co_names", lambda: m.uses_globals.__code__.co_names)
    show("co_consts[0]", lambda: code.co_consts[0])
    show("CO_HAS_DOCSTRING", lambda: (bool(code.co_flags & 0x4000000), bool(m.nodoc.__code__.co_flags & 0x4000000),
                                      bool(m.only_doc.__code__.co_flags & 0x4000000)))
    show("co_firstlineno", lambda: (code.co_firstlineno, m.Shape.area.__code__.co_firstlineno))
    show("signature", lambda: (str(inspect.signature(m.plain)), str(inspect.signature(m.Shape.grow))))
    show("getsource", lambda: inspect.getsource(m.nodoc).splitlines())
    show("getdoc", lambda: inspect.getdoc(m.Shape.area))
    # Made from another function's code with a cell: the tree walker runs it.
    inner_code = m.with_inner(1).__code__
    made = types.FunctionType(inner_code, m.__dict__, "made", None, (types.CellType(7),))
    show("FunctionType", lambda: made(5))
    try:
        m.boom(5)
    except ValueError as e:
        tb = e.__traceback__
        while tb.tb_next is not None:
            tb = tb.tb_next
        print("traceback", tb.tb_frame.f_code.co_name, tb.tb_lineno - m.boom.__code__.co_firstlineno, e)
    show("annotations", lambda: (m.annotated.__annotations__, m.Typed.__annotations__, m.Typed.m.__annotations__))
    show("module annotations", lambda: m.__annotations__)
    show("STRING format", lambda: annotationlib.get_annotations(m.annotated, format=annotationlib.Format.STRING))
    show("Typed STRING", lambda: annotationlib.get_annotations(m.Typed, format=annotationlib.Format.STRING))
    show("first call by keyword", lambda: m.first_by_kw(1, c=5))
    show("first call by map", lambda: list(map(m.first_by_map, [1, 2, 3])))
    show("first call as a key", lambda: sorted([1, 3, 2], key=m.first_by_key))
    show("first calls of dunders", lambda: (m.Ctor(1) == m.Ctor(1), len({m.Ctor(2), m.Ctor(2)}), repr(m.Ctor(3))))
    show("first generator", lambda: (sum(m.first_gen(5)), list(zip(m.first_gen(2), "ab"))))
    # (Without the def line: CPython's RESUME has it, loup-python's code
    # has no such instruction.)
    lc = m.first_by_lines.__code__
    show("co_lines before a call", lambda: sorted({ln - lc.co_firstlineno for _, _, ln in lc.co_lines()
                                                   if ln is not None and ln != lc.co_firstlineno}))
    show("then called", lambda: m.first_by_lines(1))
    first_events = []

    def first_tracer(frame, event, arg):
        if frame.f_code.co_name == "first_by_trace":
            first_events.append((event, frame.f_lineno - frame.f_code.co_firstlineno))
        return first_tracer

    sys.settrace(first_tracer)
    try:
        r = m.first_by_trace(3)
    finally:
        sys.settrace(None)
    print("traced first call", r, first_events)
    mon = sys.monitoring
    mon.use_tool_id(4, "module_cache_bodies")
    starts = []
    mon.register_callback(4, mon.events.PY_START, lambda code, off: starts.append(code.co_name))
    mon.set_events(4, mon.events.PY_START)
    try:
        r = m.first_by_monitoring(5)
    finally:
        mon.set_events(4, 0)
        mon.register_callback(4, mon.events.PY_START, None)
        mon.free_tool_id(4)
    print("monitored first call", r, [s for s in starts if s.startswith("first")])
    events = []

    def tracer(frame, event, arg):
        if frame.f_code.co_name == "plain":
            events.append((event, frame.f_lineno - frame.f_code.co_firstlineno))
        return tracer

    sys.settrace(tracer)
    try:
        m.plain(1)
    finally:
        sys.settrace(None)
    print("traced", events)
    return None


report(cb, "first import")
cb = importlib.reload(cb)
report(cb, "reloaded")
cb = importlib.reload(cb)
report(cb, "reloaded again")
