# Builtin functions' arguments and results as in CPython 3.15: pow's
# keywords, sum's compensated float and complex sums, vars and dir, and
# the errors of setting an attribute on an object without a __dict__.
import types


def show(label, fn):
    try:
        print(label, fn())
    except Exception as e:
        print(label, type(e).__name__, e)


def assign(o):
    o.prop = 1


# --- objects without a __dict__
for value in (1, "a", [], None, 1.5, len, range(2), object(), NotImplemented, Ellipsis):
    show(type(value).__name__, lambda: assign(value))
show("method", lambda: setattr([], "append", 1))
show("class of singleton", lambda: assign(type(NotImplemented)))
show("missing on singleton", lambda: Ellipsis.prop)


class SlotsOnly:
    y = 0
    __slots__ = ("z",)


class OwnSetattr:
    __slots__ = ("y",)

    def __setattr__(self, name, value):
        super().__setattr__(name, value)


# Deleting is refused as setting is: a class attribute is read-only, and
# the "no __dict__" note needs object's own __setattr__.
show("del class attr", lambda: delattr(SlotsOnly(), "y"))
show("set class attr", lambda: setattr(SlotsOnly(), "y", 1))
show("del missing", lambda: delattr(SlotsOnly(), "x"))
show("del unset slot", lambda: delattr(SlotsOnly(), "z"))
show("own setattr set", lambda: setattr(OwnSetattr(), "x", 1))
show("own setattr del", lambda: delattr(OwnSetattr(), "x"))

# --- vars and dir


class DictProperty:
    def get_dict(self):
        return {"a": 2}

    __dict__ = property(fget=get_dict)


show("vars property", lambda: vars(DictProperty()))
show("vars int", lambda: vars(42))
show("dir two", lambda: dir(42, 42))


class BadModule(types.ModuleType):
    __dict__ = 8


show("module dict", lambda: BadModule("m").__dict__)
show("dir bad module", lambda: dir(BadModule("m")))


class DirNotSeq:
    def __dir__(self):
        return 7


show("dir not seq", lambda: dir(DirNotSeq()))

# --- pow
show("pow kw", lambda: pow(base=2, exp=3))
show("pow kw mod", lambda: pow(2, exp=3, mod=5))
show("pow one", lambda: pow(2))
show("pow unknown", lambda: pow(2, 3, modulo=5))
show("pow both", lambda: pow(2, base=3))
show("pow many", lambda: pow(1, 2, 3, 4))

# --- sum
print("float sum", sum([0.1] * 10), sum([1e100, 1.0, -1e100]))
print("complex sum", sum([complex(0.1, 0.2)] * 10), sum([0.5, 1j, 1e100, -1e100, 0.25]))
print("mixed sum", sum([1, 2.5, 1j, 0.1, 0.2]), sum([1j, 2]), sum([], 0j), sum([1e100, 1.0, -1e100, 1j]))
print("start", sum([0.1] * 10, 0j), sum([1, 2], 0.5), sum([[1], [2]], []))

# --- sentinel's attributes
missing = sentinel("MISSING")
show("sentinel set name", lambda: setattr(missing, "__name__", "X"))
show("sentinel del name", lambda: delattr(missing, "__name__"))
show("sentinel set doc", lambda: setattr(missing, "__doc__", "x"))
show("sentinel set other", lambda: setattr(missing, "other", 1))
show("sentinel del other", lambda: delattr(missing, "other"))
show("sentinel class", lambda: setattr(missing, "__class__", int))
missing.__module__ = "changed"
print("sentinel module", missing.__module__)
del missing.__module__
show("sentinel module gone", lambda: missing.__module__)
show("sentinel module del again", lambda: delattr(missing, "__module__"))
print("sentinel dir", [n for n in dir(missing) if not n.startswith("__")])


class Name(str):
    pass


name = Name("NAMED")
named = sentinel(name)
print("sentinel str subclass", named.__name__ is name, repr(named))

# --- __flags__ as CPython's (Py_TPFLAGS_*)
HEAPTYPE, BASETYPE, HAVE_GC, IMMUTABLE = 1 << 9, 1 << 10, 1 << 14, 1 << 8
MANAGED_DICT, MANAGED_WEAKREF, INLINE_VALUES = 1 << 4, 1 << 3, 1 << 2
SEQUENCE, MAPPING, MATCH_SELF = 1 << 5, 1 << 6, 1 << 22
for t in (object, int, bool, str, list, tuple, dict, set, frozendict, type, range, slice, memoryview, sentinel,
          ValueError, property, enumerate, type(None), type(len), type(lambda: 0)):
    f = t.__flags__
    print("flags", t.__name__, hex(f))


class Plain:
    pass


class Slotted:
    __slots__ = ("a",)


class WeakOnly:
    __slots__ = ("__weakref__",)


class L(list):
    pass


class T(tuple):
    pass


class D(dict):
    pass


class E(ValueError):
    pass


class Ty(type):
    pass


for c in (Plain, Slotted, WeakOnly, L, T, D, E, Ty):
    print("class flags", c.__name__, hex(c.__flags__))

# Constructors refuse keywords they do not take, as Argument Clinic does.
show("str bogus", lambda: str(bogus=1))
show("str object twice", lambda: str(1, object=2))
show("str object", lambda: str(object=5))
show("bytes bogus", lambda: bytes(b"", bogus=1))
show("bytearray bogus", lambda: bytearray(bogus=1))
show("slice keyword", lambda: slice(1, x=2))
show("memoryview none", lambda: memoryview())
show("memoryview two", lambda: memoryview(b"", b""))
show("memoryview keyword", lambda: memoryview(bogus=1))
show("memoryview object", lambda: memoryview(object=b"ab").tobytes())
