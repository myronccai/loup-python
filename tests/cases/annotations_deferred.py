# PEP 649/749 deferred annotations: __annotate__ functions of functions,
# classes and modules, annotationlib's formats, the descriptors that
# replace each other, conditional annotations, and the cells,
# __closure__ and types.FunctionType that annotationlib builds on.
import annotationlib
import re
import sys
import types
from annotationlib import Format, get_annotations, call_annotate_function


def show(label, f):
    try:
        print(label, f())
    except Exception as e:
        print(label, "raises", type(e).__name__, e)


def func(x: int, *args: str, y: "fwd" = 1, **kw: list[int]) -> None:
    pass


show("func annotations", lambda: func.__annotations__)
show("func annotate name", lambda: func.__annotate__.__name__)
show("func annotate qualname", lambda: func.__annotate__.__qualname__)
show("func annotate varnames", lambda: func.__annotate__.__code__.co_varnames)
show("func annotate(1)", lambda: func.__annotate__(1))
show("func annotate(2)", lambda: func.__annotate__(2))
show("func annotate(3)", lambda: func.__annotate__(3))
show("func annotate(4)", lambda: func.__annotate__(4))


def late(a: Undefined, b: list[Undefined]) -> Undefined.attr:
    pass


show("late VALUE", lambda: get_annotations(late))
show("late FORWARDREF", lambda: re.sub(r" at 0x[0-9a-f]+", "", repr(get_annotations(late, format=Format.FORWARDREF))))
show("late STRING", lambda: get_annotations(late, format=Format.STRING))
Undefined = int
show("late VALUE after define", lambda: late.__annotations__["a"])
del Undefined


class Point:
    x: int
    y: "Point"
    z: list[Later]
    if True:
        w: float
    if False:
        never: str
    sys.attr: int

    def method(self, other: "Point") -> bool:
        return True


class Later:
    pass


show("class annotate in dict", lambda: "__annotate_func__" in Point.__dict__)
show("class annotations", lambda: Point.__annotations__)
show("class annotations cached", lambda: "__annotations_cache__" in Point.__dict__)
show("class annotate(1)", lambda: Point.__annotate__(1))
show("class FORWARDREF", lambda: get_annotations(Point, format=Format.FORWARDREF))
show("class STRING", lambda: get_annotations(Point, format=Format.STRING))
show("method annotations", lambda: Point.method.__annotations__)
show("no annotations", lambda: Later.__annotations__)
show("no annotate", lambda: Later.__annotate__)
show("builtin annotations", lambda: int.__annotations__)


class Shadow:
    int = str
    attr: int


show("class namespace first", lambda: Shadow.__annotations__)


def outer():
    local_type = bytes

    class Inner:
        a: local_type
        b: "local_type"

    def inner(p: local_type) -> local_type:
        pass
    return Inner, inner


Inner, inner = outer()
show("closure class", lambda: Inner.__annotations__)
show("closure func", lambda: inner.__annotations__)
show("closure freevars", lambda: Inner.__annotate__.__code__.co_freevars)


# Setting and deleting.
class Settable:
    a: int


Settable.__annotations__ = {"b": str}
show("set annotations", lambda: Settable.__annotations__)
show("annotate after set", lambda: Settable.__annotate__)
Settable.__annotate__ = lambda fmt: {"c": fmt}
show("set annotate", lambda: Settable.__annotations__)
show("set annotate bad", lambda: setattr(Settable, "__annotate__", 42))
show("del annotate", lambda: delattr(Settable, "__annotate__"))
del Settable.__annotations__
show("after del", lambda: Settable.__annotations__)
show("int set", lambda: setattr(int, "__annotations__", {}))


def g():
    pass


show("plain func annotations", lambda: g.__annotations__)
show("plain func annotate", lambda: g.__annotate__)
g.__annotate__ = lambda fmt: 42
show("bad return", lambda: g.__annotations__)
g.__annotate__ = lambda fmt: {"x": fmt}
show("good return", lambda: g.__annotations__)
g.__annotations__ = {"z": 43}
show("annotate after annotations", lambda: g.__annotate__)

# Modules.
mod = types.ModuleType("m")
show("module empty", lambda: (mod.__annotations__, mod.__annotate__))
src = "x: int = 1\nif False:\n    y: str\nz: undefined_name\n"
ns = {}
exec(src, ns)
show("module conditional", lambda: sorted(ns["__conditional_annotations__"]) != [])
show("module annotate(1) error", lambda: ns["__annotate__"](1))
show("module FORWARDREF", lambda: call_annotate_function(ns["__annotate__"], Format.FORWARDREF))
show("this module", lambda: sys.modules[__name__].__annotations__)
show("target evaluated", lambda: exec("nope.attr: int", {}))
show("subscript target", lambda: exec("d = {}\nd[undefined_key]: int", {}))
show("rebound set", lambda: exec("__conditional_annotations__ = 0\nx: int", {}))

# annotationlib helpers.
show("annotations_to_string", lambda: annotationlib.annotations_to_string({"a": int, "b": list[str], "c": "x"}))
show("ForwardRef evaluate", lambda: annotationlib.ForwardRef("int").evaluate())
show("ForwardRef repr", lambda: repr(annotationlib.ForwardRef("x", module="m")))
show("ForwardRef eq", lambda: annotationlib.ForwardRef("x") == annotationlib.ForwardRef("x"))


# A __ne__ that returns an object (the stringifier relies on it).
class Weird:
    def __ne__(self, other):
        return "ne-result"


show("custom __ne__", lambda: Weird() != Weird())


# Cells, __closure__ and types.FunctionType.
def make_counter():
    count = 0

    def bump():
        nonlocal count
        count += 1
        return count
    return bump


bump = make_counter()
cell = bump.__closure__[0]
show("cell type", lambda: type(cell) is types.CellType)
show("cell contents", lambda: cell.cell_contents)
bump()
show("cell live", lambda: cell.cell_contents)
cell.cell_contents = 10
show("cell write", lambda: bump())
show("plain closure", lambda: g.__closure__)
show("new cell", lambda: types.CellType(5).cell_contents)
show("empty cell", lambda: types.CellType().cell_contents)
show("cell compare", lambda: (types.CellType(1) == types.CellType(1), types.CellType() < types.CellType(1)))
show("cell hash", lambda: hash(types.CellType(1)))


def adder(a, b=2, *, c=3):
    return a + b + c


f2 = types.FunctionType(adder.__code__, {}, "f2", (10, 20), None)
show("FunctionType defaults", lambda: (f2(), f2.__name__, f2.__defaults__))
f3 = types.FunctionType(bump.__code__, {}, None, None, (types.CellType(100),))
show("FunctionType closure", lambda: f3())
show("FunctionType bad code", lambda: types.FunctionType(1, {}))
show("FunctionType bad globals", lambda: types.FunctionType(adder.__code__, 1))
show("FunctionType bad closure", lambda: types.FunctionType(bump.__code__, {}))
show("FunctionType closure size", lambda: types.FunctionType(adder.__code__, {}, None, None, (types.CellType(1),)))
show("FunctionType kwdefaults", lambda: types.FunctionType(adder.__code__, {}, "f", None, None, 3))


class Lookup(dict):
    def __missing__(self, key):
        return "missing:" + key


def uses_global():
    return some_global_name


f4 = types.FunctionType(uses_global.__code__, Lookup())
show("dict subclass globals", lambda: f4())
show("range subscript", lambda: range[1])
show("list subscript", lambda: list[int])
try:
    object().missing_attr
except AttributeError as e:
    show("attribute error name", lambda: (e.name, type(e.obj).__name__))
