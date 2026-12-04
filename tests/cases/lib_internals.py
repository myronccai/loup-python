# What CPython's own functools, enum, types, string and doctest need from the
# interpreter, and the internals of the modules loup-python keeps its own
# copies of (re, typing).
import builtins
import enum
import functools
import re
import string
import sys
import types
import typing
import _string


# Function __annotate__, __annotations__, __globals__ and __dict__ (PEP 649).
def f(x: int, y: "str" = "a") -> bool:
    return True


def g():
    return None


print(f.__annotations__, f.__annotate__(1) == f.__annotations__)
print(g.__annotate__, g.__annotations__)
f.__annotations__ = {"z": float}
print(f.__annotations__, f.__annotate__)
del f.__annotations__
print(f.__annotations__)
for bad in (5, "s"):
    try:
        f.__annotate__ = bad
    except TypeError as e:
        print("TypeError:", e)
try:
    del f.__annotate__
except TypeError as e:
    print("TypeError:", e)
try:
    f.__annotations__ = 3
except TypeError as e:
    print("TypeError:", e)
f.extra = 1
print(sorted(f.__dict__))
del f.extra
print(f.__dict__)
print(f.__globals__["sys"] is sys)
f.__globals__["SET_THROUGH_GLOBALS"] = 7
print(SET_THROUGH_GLOBALS)
print(len.__module__, isinstance(f.__code__, types.CodeType), isinstance(sys, types.CodeType))

# exec into a module's __dict__ sees the module's later globals.
mod = types.ModuleType("m")
exec("def get():\n    return later\nlater = 1", mod.__dict__)
mod.later = 2
print(mod.get())

# None in sys.modules blocks the import.
sys.modules["blocked_mod"] = None
try:
    import blocked_mod
except ImportError as e:
    print(type(e).__name__, e)

# compile(..., "single") shows expression values through sys.displayhook.
exec(compile("6 * 7", "<s>", "single"))
print(builtins._)
sys.displayhook(None)
sys.displayhook("shown")
print(builtins._, sys.__displayhook__ is sys.displayhook)

# type.__prepare__ and types.new_class.
print(type.__prepare__("X", ()), types.new_class("H", (object,)).__name__)


# Raising a class whose __new__ does not return an exception.
class NotAnInstance(Exception):
    def __new__(cls, *args, **kwargs):
        return cls


try:
    raise NotAnInstance
except TypeError as e:
    print("TypeError:", e)

# A NaN is itself, though not equal to itself.
nan = float("nan")
print(nan is nan, nan == object(), nan in [nan], nan == nan)

# The internals CPython's functools and enum need are there.
print(hasattr(functools, "_unwrap_partialmethod"), hasattr(enum, "_simple_enum"))


@enum._simple_enum(enum.IntEnum)
class Color:
    RED = 1
    GREEN = 2


print(Color.GREEN, repr(Color.RED))

# re.Scanner, and the errors of the pattern parser.
scanner = re.Scanner([
    (r"\d+", lambda s, t: int(t)),
    (r"\s+", None),
    (r"[a-z]+", lambda s, t: t.upper()),
])
print(scanner.scan("12 ab 3 !x"))
try:
    re.Scanner([(r"(a)", None)])
except ValueError as e:
    print("ValueError:", e)
patterns = [".{%d}" % 2 ** 128, "x{2,%d}" % 2 ** 40, "(?P<", "(?(", "(?(-1))", "(?<", "(?", "[a-\\w]", "[z-a]"]
for pat in patterns:
    try:
        re.compile(pat)
        print(pat[:12], "compiled")
    except (re.error, OverflowError) as e:
        print(pat[:12], type(e).__name__, e)

# _string, which CPython's string.Formatter is built on.
print(list(_string.formatter_parser("a{0!r:>{w}}b{{c}}d")))
first, rest = _string.formatter_field_name_split("x.y[0][k]")
print(first, list(rest))
first, rest = _string.formatter_field_name_split("3")
print(first, list(rest))
for text in ("{", "}", "{0!}", "{0!rx}"):
    try:
        list(_string.formatter_parser(text))
    except ValueError as e:
        print("ValueError:", e)
print(string.Formatter().format("{0:>{1}}|{name!r}|{0[1]}", "ab", 5, name="n"))
print(repr("{:^{}}|{}".format("bar", 6, "X")), repr(string.Formatter().format("{:^{}}|{}", "bar", 6, "X")))
print(string.Template("$who likes ${what}").substitute(who="tim", what="pie"))

# typing names loup-python's typing adds for CPython's modules and tests.
print(typing.T, typing.KT, typing.VT_co, typing.CT_co.__bound__)
print(typing.ReadOnly[int], typing.TypeIs[str], typing.NoExtraItems)
print(typing.Pattern[str], typing.Match[bytes])


class Proto(typing.Protocol):
    x: int

    def meth(self) -> None:
        return None


print(typing.is_protocol(Proto), typing.is_protocol(int), sorted(typing.get_protocol_members(Proto)))
print(typing.runtime_checkable(Proto) is Proto, Proto._is_runtime_protocol)
try:
    typing.runtime_checkable(int)
except TypeError as e:
    print("TypeError:", e)
print("Pattern" in typing.__all__, "ReadOnly" in typing.__all__)
