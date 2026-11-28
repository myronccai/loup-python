# Functions' code objects (__code__), positional-only parameters, defaults,
# the types module's types (from _types) and PEP 758 except clauses.
import types


def show(fn):
    c = fn.__code__
    print(c.co_qualname, c.co_varnames, c.co_cellvars, c.co_freevars, hex(c.co_flags),
          c.co_argcount, c.co_posonlyargcount, c.co_kwonlyargcount, c.co_nlocals)


def f(a, /, b, *args, c, d=1, **kw):
    x = 1
    y = 2
    return x + y


co = f.__code__
print(co.co_name, co.co_filename.split("/")[-1], co.co_firstlineno, co is f.__code__)
show(f)


def gen():
    yield 1


async def coro():
    return 1


async def agen():
    yield 1


def documented():
    "A docstring."
    return 1


lam = lambda q: q
for fn in [gen, coro, agen, documented, lam]:
    show(fn)


def a(p, q):
    r = p

    def b():
        nonlocal r
        r = 1
        return q

    return b


show(a)
show(a(1, 2))


def c():
    x = 1

    class K:
        y = x

        def m(self):
            return x

    return K


show(c)
show(c().m)


def d():
    v = 2
    return [v + i for i in range(3)], (v * j for j in range(2)), lambda w: v + w


show(d)
show(d()[2])


def outer():
    z = 1

    def mid():
        def inner():
            return z

        return inner

    return mid


show(outer)
show(outer())
show(outer()())


class Methods:
    def m(self):
        return self


show(Methods.m)
c2 = co.replace(co_name="renamed")
print(c2.co_name, c2.co_argcount, type(c2).__name__, c2 is co, repr(co).split(" at ")[0])
f.__code__ = co.replace(co_flags=co.co_flags)
print(f.__code__.co_name, f(1, 2, c=3))
try:
    f.__code__ = 5
except TypeError as e:
    print("TypeError:", e)
try:
    co.replace(co_bogus=1)
except TypeError as e:
    print("TypeError:", e)


@types.coroutine
def legacy():
    yield "pause"


print(hex(legacy.__code__.co_flags))


def attempt(label, fn):
    try:
        print(label, "->", fn())
    except TypeError as e:
        print(label, "-> TypeError:", e)


def p(a, b, /, c):
    return a, b, c


def g(a, /, **kw):
    return a, kw


attempt("positional-only by keyword", lambda: p(1, b=2, c=3))
attempt("two by keyword", lambda: p(a=1, b=2, c=3))
attempt("positional", lambda: p(1, 2, c=3))
attempt("into **kw", lambda: g(1, a=5))
attempt("only by keyword", lambda: g(a=5))
attempt("lambda", lambda: (lambda x, /: x)(x=1))


def h(a, /, b=2, *, c=3):
    return a, b, c


print(h.__defaults__, h.__kwdefaults__, f.__defaults__, f.__kwdefaults__, gen.__kwdefaults__)

print(types.CodeType is type(co), types.CodeType.__name__, types.FunctionType is type(f))
print(types.FrameType, types.CellType.__name__, types.TracebackType.__name__)
try:
    types.FrameType()
except TypeError as e:
    print("TypeError:", e)
mp = types.MappingProxyType({"a": 1, "b": 2})
print(mp, mp["a"], len(mp), list(mp), "a" in mp, mp.get("z", 0), mp | {"c": 3}, type(mp).__name__)
try:
    mp["x"] = 1
except TypeError as e:
    print("TypeError:", e)
try:
    types.MappingProxyType(5)
except TypeError as e:
    print("TypeError:", e)
ns = types.SimpleNamespace(a=1, b="x")
print(ns, ns == types.SimpleNamespace(a=1, b="x"), type(ns).__module__)
print(types.GenericAlias, list[int], types.LambdaType is types.FunctionType)
Renamed = type("Before", (), {})
Renamed.__name__ = "After"
print(Renamed, Renamed.__name__)
try:
    Renamed.__name__ = 3
except TypeError as e:
    print("TypeError:", e)

# The builtins module is the builtins namespace, live both ways.
import builtins
import sys

print(builtins.__name__, builtins.len is len, repr(builtins), repr(sys))
builtins.shared_name = 42
print(shared_name, "print" in dir(builtins))


class Outer:
    class Inner:
        pass


def local_class():
    class L:
        pass

    return L


print(Outer.Inner, Outer.Inner.__qualname__, local_class(), local_class().__qualname__)

# PEP 758 (3.14): except without parentheses.
try:
    1 / 0
except ValueError, ZeroDivisionError:
    print("caught by an unparenthesized except")
try:
    {}["k"]
except (TypeError), KeyError:
    print("caught by a mixed except")
for code in ["try:\n    pass\nexcept A, B as e:\n    pass\n", "try:\n    pass\nexcept A, :\n    pass\n"]:
    try:
        compile(code, "<t>", "exec")
        print("compiled")
    except SyntaxError as e:
        print("SyntaxError:", e.msg)
