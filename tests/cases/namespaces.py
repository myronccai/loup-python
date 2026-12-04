# Namespaces as objects: a module's globals() is its __dict__ (and every
# function's __globals__ and frame's f_globals), a class's __dict__ is a
# read-only live mappingproxy, types.MappingProxyType, and closures'
# cells (__closure__, types.CellType, the implicit __class__ cell).
import collections.abc
import sys
import types


def attempt(label, fn):
    try:
        print(label, "->", fn())
    except Exception as e:
        print(label, "->", type(e).__name__ + ":", e)


# --- module namespaces
def f():
    return 1


g = globals()
print("identity", g is sys.modules[__name__].__dict__, f.__globals__ is g, sys._getframe().f_globals is g)
later = 5
print("binding seen", g["later"])
g["via_dict"] = 9
print("store seen", via_dict)
del g["via_dict"]
print("delete seen", "via_dict" in globals())
g.update(updated=1)
print("update seen", updated)
print("pop", g.pop("updated"), "updated" in dir())
g.setdefault("defaulted", 3)
print("setdefault", defaulted)


def set_global():
    global made_inside
    made_inside = "inside"


set_global()
print("function store", g["made_inside"], made_inside)
mod = types.ModuleType("m")
mod.attr = 1
mod.__dict__["other"] = 2
print("module object", mod.__dict__["attr"], mod.other, vars(mod) is mod.__dict__)
exec("x = 10\ndef h():\n    return x", mod.__dict__)
print("exec in module", mod.x, mod.h(), mod.h.__globals__ is mod.__dict__)
print("builtins dict", f.__builtins__ is __builtins__.__dict__)
attempt("readonly __globals__", lambda: setattr(f, "__globals__", {}))


# --- class namespaces
cls_global = 12


class WithGlobal:
    global cls_global
    cls_global = 13


print("class-body global", cls_global, "cls_global" in WithGlobal.__dict__)


class K:
    a = 1

    def m(self):
        return 2


d = K.__dict__
print("mappingproxy", type(d).__name__, type(d) is types.MappingProxyType, vars(K) == d, type(vars(K)).__name__)
attempt("set item", lambda: d.__setitem__("x", 1))
attempt("assign", lambda: exec("d['x'] = 1", {"d": d}))
attempt("delete", lambda: exec("del d['a']", {"d": d}))
K.b = 2
print("live", "b" in d, d["b"], d.get("zz", 3), sorted(k for k in d if not k.startswith("__")))
print("views", type(d.keys()).__name__, type(d.items()).__name__, type(d.copy()).__name__)
print("mapping", isinstance(d, collections.abc.Mapping), "__qualname__" in d, d["__doc__"])
attempt("hash", lambda: hash(d))
attempt("new attribute", lambda: setattr(d, "x", 1))
attempt("assign class __dict__", lambda: setattr(K, "__dict__", {}))
attempt("delete class __dict__", lambda: delattr(K, "__dict__"))
attempt("assign module __dict__", lambda: setattr(mod, "__dict__", {}))
print("same method", dict.__dict__["keys"] == dict.keys, int.__add__ == int.__dict__["__add__"],
      hash(dict.keys) == hash(dict.__dict__["keys"]))
print("type's", type(type.__dict__).__name__, type(int.__dict__).__name__, "__add__" in int.__dict__)
mp = types.MappingProxyType({"q": 1, "r": 2})
print("proxy", mp, repr(mp), mp["q"], len(mp), list(reversed(mp)), mp | {"s": 3})
attempt("not a mapping", lambda: types.MappingProxyType([1]))
attempt("or-assign", lambda: exec("mp |= {}", {"mp": mp}))
match mp:
    case {"q": value}:
        print("matched", value)


# --- cells
def make():
    x = 1
    y = 2

    def reader():
        return x + y

    def writer():
        nonlocal x
        x = 10
    return reader, writer


reader, writer = make()
code = reader.__code__
print("free", code.co_freevars, len(reader.__closure__), type(reader.__closure__[0]).__name__)
print("contents", [c.cell_contents for c in reader.__closure__])
writer()
print("after writer", [c.cell_contents for c in reader.__closure__])
reader.__closure__[1].cell_contents = 5
print("set contents", reader())
print("no closure", make.__closure__, reader.__closure__ is reader.__closure__)
attempt("readonly __closure__", lambda: setattr(reader, "__closure__", None))
cell = types.CellType(3)
empty = types.CellType()
print("made", cell.cell_contents, types.CellType is type(reader.__closure__[0]))
attempt("empty", lambda: empty.cell_contents)
print("repr", repr(empty).split(":")[-1], repr(cell).split(":")[-1].split(" at")[0])
print("compare", cell == types.CellType(3), cell < types.CellType(4), empty < cell)
attempt("hash cell", lambda: hash(cell))
del cell.cell_contents
attempt("deleted", lambda: cell.cell_contents)
attempt("two arguments", lambda: types.CellType(1, 2))


class A:
    def who(self):
        return __class__

    def sup(self):
        return super().__repr__

    def nested(self):
        def inner():
            return __class__
        return inner()


print("__class__ cell", A.who.__code__.co_freevars, A.who.__closure__[0].cell_contents is A)
print("super cell", A.sup.__code__.co_freevars, A().who() is A, A().nested() is A)

# --- the function class's attribute descriptors (types.py's fallback reads them)
FT = types.FunctionType
print("function descriptors", type(FT.__code__).__name__, type(FT.__globals__).__name__,
      FT.__dict__["__globals__"].__qualname__, FT.__code__.__get__(A.who) is A.who.__code__)
print("descriptor types", types.GetSetDescriptorType is type(FT.__code__),
      types.MemberDescriptorType is type(FT.__globals__))
_f = (lambda: sys._getframe())()
print("finished lambda frame", type(_f.f_locals).__name__, dict(_f.f_locals))
