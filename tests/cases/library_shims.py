# What CPython's own modules and tests import from the runtime: gc,
# sys.monitoring, importlib._bootstrap and _bootstrap_external (which
# py_compile, pkgutil and zipimport use), *bases and **keywords in a class statement, and
# float's attributes (no __index__ or bit operations).
import gc
import importlib._bootstrap
import importlib._bootstrap_external as external
import importlib.util
import sys


def attempt(label, fn):
    try:
        print(label, "->", repr(fn()))
    except Exception as e:
        print(label, "->", type(e).__name__, e)


# gc: nothing to collect, but the collector's state reads back.
print(gc.isenabled(), type(gc.collect()).__name__, type(gc.collect(0)).__name__, gc.get_threshold(), gc.get_debug(), gc.get_freeze_count())
gc.disable()
print(gc.isenabled())
gc.enable()
gc.set_threshold(100, 5)
print(gc.get_threshold())
gc.set_threshold(2000, 10, 10)
gc.set_debug(gc.DEBUG_LEAK)
print(gc.get_debug(), gc.DEBUG_STATS, gc.DEBUG_SAVEALL)
gc.set_debug(0)
print(gc.garbage, gc.callbacks, gc.is_tracked(1), gc.is_tracked("s"), gc.is_tracked([]), gc.is_finalized(object()))
print(sorted(map(repr, gc.get_referents([1, "a"], {"k": 2}))))
attempt("collect 3", lambda: gc.collect(3))
attempt("threshold none", lambda: gc.set_threshold())
attempt("objects 5", lambda: gc.get_objects(5))
attempt("debug str", lambda: gc.set_debug("x"))
events = []
gc.callbacks.append(lambda phase, info: events.append((phase, info["generation"])))
gc.collect(1)
gc.callbacks.clear()
print(events, len(gc.get_stats()), sorted(gc.get_stats()[0]))

# sys.monitoring: tools, events and callbacks are kept (no event fires).
m = sys.monitoring
E = m.events
print(type(m).__name__, m.__name__, m.DEBUGGER_ID, m.COVERAGE_ID, m.PROFILER_ID, m.OPTIMIZER_ID)
print(E.NO_EVENTS, E.PY_START, E.LINE, E.CALL, E.C_RETURN, E.BRANCH, E.BRANCH_LEFT, E.STOP_ITERATION)
print(m.get_tool(3), m.use_tool_id(3, "probe"), m.get_tool(3), m.get_events(3))
attempt("again", lambda: m.use_tool_id(3, "other"))
attempt("bad tool", lambda: m.get_tool(6))
attempt("name", lambda: m.use_tool_id(4, 5))
m.set_events(3, E.CALL | E.C_RETURN | E.C_RAISE)
print(m.get_events(3))
m.set_events(3, E.BRANCH | E.LINE)
print(m.get_events(3), m._all_events())
attempt("c alone", lambda: m.set_events(3, E.C_RETURN))
attempt("big set", lambda: m.set_events(3, 1 << 19))
print(m.register_callback(3, E.LINE, print), m.register_callback(3, E.LINE, None) is print)
attempt("two events", lambda: m.register_callback(3, E.LINE | E.CALL, print))
attempt("bad event", lambda: m.register_callback(3, 1 << 20, print))
attempt("not a code", lambda: m.get_local_events(3, 5))
m.set_local_events(3, attempt.__code__, E.LINE)
print(m.get_local_events(3, attempt.__code__), m.restart_events())
m.clear_tool_id(3)
print(m.get_tool(3), m.get_events(3))
m.free_tool_id(3)
print(m.get_tool(3))
attempt("unused", lambda: m.set_events(3, E.LINE))
print(repr(m.MISSING) != repr(m.DISABLE), m.MISSING is not m.DISABLE)

# importlib's internals, as py_compile, zipimport and pkgutil use them.
print(external.path_sep, external.path_separators, external._path_join("a/", "b", "", "c"),
      external._path_split("x/y/z.py"), external._path_split("z.py"))
print(external.MAGIC_NUMBER == importlib.util.MAGIC_NUMBER, external._pack_uint32(258), external._unpack_uint32(b"\x02\x01\x00\x00"))
header = external.MAGIC_NUMBER + external._pack_uint32(0) + external._pack_uint32(5) + external._pack_uint32(7)
print(external._classify_pyc(header, "m", {}))
attempt("bad magic", lambda: external._classify_pyc(b"abcd" + header[4:], "m", {}))
attempt("short", lambda: external._classify_pyc(header[:10], "m", {}))
attempt("flags", lambda: external._classify_pyc(header[:4] + external._pack_uint32(4) + header[8:], "m", {}))
attempt("stale", lambda: external._validate_timestamp_pyc(header, 6, 7, "m", {}))
print(external._validate_timestamp_pyc(header, 5, 7, "m", {}), external._calc_mode("/no/such/file") & 0o777)
print(external._path_isabs("/a"), external._path_isabs("a"), external._path_isdir("/"), external._path_isfile("/"))
print(issubclass(external.SourcelessFileLoader, external._LoaderBasics), [c.__name__ for c, _ in external._get_supported_file_loaders()])
print(importlib._bootstrap._new_module("made").__name__, importlib._bootstrap._object_name(attempt))
spec = importlib.util.spec_from_loader("shim_spec_mod", loader=None)
print(spec.name, importlib._bootstrap._ERR_MSG_PREFIX)


# *bases and **keywords in a class statement.
class Meta(type):
    def __new__(mcls, name, bases, namespace, **kwargs):
        print("  meta", name, [b.__name__ for b in bases], sorted(kwargs.items()))
        return super().__new__(mcls, name, bases, namespace)

    def __init__(cls, name, bases, namespace, **kwargs):
        super().__init__(name, bases, namespace)


bases = (int,)
options = {"metaclass": Meta, "flag": True}


class Starred(*bases, **options):
    pass


class Mixed(object, **{"metaclass": Meta}, extra=1):
    pass


print(Starred.__mro__, type(Starred).__name__, Starred(5) + 1, type(Mixed).__name__)


def make(kind):
    def maker():
        class Made(*kind):
            pass
        return Made
    return maker


print(make((dict,))().__mro__)
attempt("star not iterable", lambda: type("X", (), {}) and exec("class X(*5): pass"))
attempt("dstar not mapping", lambda: exec("class X(**5): pass"))
attempt("dstar keys", lambda: exec("class X(**{1: 2}): pass"))
attempt("dstar repeated", lambda: exec("class X(x=1, **{'x': 2}): pass"))

# float has no integer-only methods.
print(hasattr(float, "__index__"), hasattr(float, "__and__"), hasattr(float, "__invert__"), hasattr(float, "__lshift__"))
print(hasattr(int, "__index__"), hasattr(float, "__floor__"), hasattr(float, "__trunc__"), hasattr(bool, "__and__"))
index = 1.0
attempt("float index", lambda: [1, 2][index])
attempt("float and", lambda: 1.5 & 1)
