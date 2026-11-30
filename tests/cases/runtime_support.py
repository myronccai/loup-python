# What CPython's own library modules (tokenize, inspect, traceback, logging,
# unittest) need from the runtime: _tokenize, importlib.util and machinery,
# time's calendar functions, exception groups, SyntaxError's attributes,
# % with a tuple subclass or a mapping, enum's functional API and member
# __new__, os.PathLike, exec()'s __builtins__, type.__dict__'s descriptors,
# class __annotations__, property __doc__ and type.__flags__.
import abc
import collections
import enum
import importlib.machinery
import importlib.util
import io
import os
import sys
import time
import _tokenize


def attempt(label, fn):
    try:
        print(label, "->", repr(fn()))
    except Exception as e:
        print(label, "->", type(e).__name__, e)


# _tokenize: the tokens of a small program, as tokenize gets them.
source = "def f(a, b=2):\n    return a ** b  # note\nx = [1, 2.5]\n"
for kind, text, start, end, line in _tokenize.TokenizerIter(io.StringIO(source).readline, extra_tokens=True):
    print(kind, repr(text), start, end)
print([t[0] for t in _tokenize.TokenizerIter(io.StringIO("a = (1,\n 2)\n").readline, extra_tokens=False)])
attempt("no extra_tokens", lambda: _tokenize.TokenizerIter(io.StringIO("").readline))
attempt("unterminated", lambda: list(_tokenize.TokenizerIter(io.StringIO('s = """abc\n').readline, extra_tokens=True)))

# importlib.util and importlib.machinery.
print(importlib.util.resolve_name(".x", "a.b"), importlib.util.resolve_name("..x", "a.b"))
attempt("no package", lambda: importlib.util.find_spec(".x"))
print(importlib.util.find_spec("no_such_module_here"), importlib.util.find_spec("sys").origin)
spec = importlib.machinery.ModuleSpec("pkg.mod", None, origin="o", is_package=True)
print(spec.name, spec.parent, spec.origin, spec.submodule_search_locations, spec.has_location)
print(importlib.machinery.SOURCE_SUFFIXES, importlib.machinery.BYTECODE_SUFFIXES)
path = "/tmp/lp_runtime_support_" + str(os.getpid()) + ".py"
with open(path, "w") as handle:
    handle.write("VALUE = 41\ndef f():\n    return VALUE + 1\n")
spec = importlib.util.spec_from_file_location("lp_runtime_mod", path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
print(module.f(), module.__name__, module.__spec__ is spec, module.__file__ == path, type(spec.loader).__name__)
os.remove(path)

# time: struct_time and the calendar functions (in UTC, which every machine agrees on).
g = time.gmtime(1700000000)
print(g, g.tm_zone, g.tm_gmtoff, len(g), tuple(g))
print(time.gmtime(0), time.gmtime(-86400.5)[:6])
print(time.asctime(g), time.strftime("%Y-%m-%d %H:%M:%S %a %b %j %U %w %y %%", g))
print(time.strftime("%A %B %p %I %c %x %X", g))
s = time.struct_time((2020, 2, 29, 12, 30, 45, 5, 60, 0))
print(s, s.tm_zone, type(s).__module__, time.struct_time.n_fields, time.struct_time.n_sequence_fields)
print(time.asctime(time.struct_time((2024, 3, 5, 9, 8, 7, 1, 65, 0))))
attempt("short tuple", lambda: time.struct_time((1, 2)))
attempt("month", lambda: time.strftime("%Y", (2020, 13, 1, 0, 0, 0, 0, 1, 0)))
attempt("not a tuple", lambda: time.strftime("%Y", 5))
attempt("asctime short", lambda: time.asctime((1, 2, 3)))
attempt("gmtime str", lambda: time.gmtime("x"))
attempt("clock", lambda: time.get_clock_info("nothing"))

# Exception groups.
eg = ExceptionGroup("many", [ValueError(1), TypeError("t"), ExceptionGroup("inner", [KeyError("k")])])
print(type(eg).__name__, eg, repr(eg), eg.message, len(eg.exceptions))
print(type(BaseExceptionGroup("b", [ValueError()])).__name__, type(BaseExceptionGroup("b", [KeyboardInterrupt()])).__name__)
print(ExceptionGroup.__mro__)
print(repr(eg.subgroup(lambda e: isinstance(e, (ValueError, KeyError)))))
match_part, rest_part = eg.split(TypeError)
print(repr(match_part), repr(rest_part))
attempt("empty group", lambda: ExceptionGroup("m", []))
attempt("not exceptions", lambda: ExceptionGroup("m", [1]))
attempt("nested base", lambda: ExceptionGroup("m", [KeyboardInterrupt()]))
try:
    raise ExceptionGroup("raised", [ValueError("v")])
except ExceptionGroup as caught:
    print("caught", caught, caught.exceptions[0])

# SyntaxError's attributes and str().
e = SyntaxError("m", ("dir/f.py", 3, 1, "x = (", 3, 5))
print(e.msg, e.filename, e.lineno, e.offset, repr(e.text), e.end_lineno, e.end_offset, str(e))
print(str(SyntaxError("only")), SyntaxError("only").lineno, str(SyntaxError()))
attempt("details", lambda: SyntaxError("m", (1, 2)))

# % formatting with a tuple subclass and with mappings.
Point = collections.namedtuple("Point", "x y")
print("%s-%s" % Point(1, 2), "%r" % (Point(1, 2),))


class Mapped(dict):
    pass


print("%(a)s" % Mapped(a=5), "%(k)s" % collections.UserDict(k="u"))


# enum: the functional API and a member __new__.
class Kind(enum.IntEnum):
    POS = "positional"
    KW = "keyword"

    def __new__(cls, description):
        value = len(cls.__members__)
        member = int.__new__(cls, value)
        member._value_ = value
        member.description = description
        return member


print(list(Kind), Kind.KW.description, Kind(1), Kind["POS"].value)
Animal = enum.Enum("Animal", "ANT BEE CAT")
print(list(Animal), Animal.BEE.value, Animal(3))
Shape = enum.IntEnum("Shape", [("SQUARE", 4), ("TRI", 3)])
print(list(Shape), Shape(3), Shape.SQUARE + 1)
attempt("no members", lambda: enum.Enum(5))


class Planet(enum.Enum):
    EARTH = (5.97e24, 6.37e6)

    def __init__(self, mass, radius):
        self.mass = mass
        self.radius = radius


print(Planet.EARTH.mass, Planet((5.97e24, 6.37e6)))


# os.PathLike, exec()'s globals, and class introspection.
class Fspath:
    def __fspath__(self):
        return "x"


print(isinstance(Fspath(), os.PathLike), issubclass(str, os.PathLike), os.PathLike.__module__, os.PathLike[str])
namespace = {}
exec("x = 1", namespace)
print(type(namespace["__builtins__"]).__name__, sorted(namespace))
print(type.__dict__["__mro__"].__get__(bool), type.__dict__["__annotations__"].__get__(Point) == {})


class Annotated:
    x: int
    y: "str"


class Bare:
    pass


print(Annotated.__annotations__, Bare.__annotations__)
field = Point.x
Point.x.__doc__ = "the x coordinate"
print(Point.x.__doc__)


class Abstract(abc.ABC):
    @abc.abstractmethod
    def method(self):
        pass


print(bool(Abstract.__flags__ & (1 << 20)), bool(Bare.__flags__ & (1 << 20)), hex(Bare.__flags__), hex(object.__flags__))
print(sys.hash_info.modulus, sys.hash_info.width, sys.excepthook is sys.__excepthook__, float.__getformat__("double"))
print("unittest" in sys.stdlib_module_names, sys.implementation.version == sys.version_info)
