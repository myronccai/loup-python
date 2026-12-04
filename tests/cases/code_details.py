# Code objects beyond their variables: co_names, co_consts, co_stacksize,
# co_code and co_exceptiontable (as bytes), replace(), equality and
# hashing, _varname_from_oparg, and one shared code object per definition.
import dis
import opcode
import sys


def attempt(label, fn):
    try:
        print(label, "->", fn())
    except Exception as e:
        print(label, "->", type(e).__name__ + ":", e)


def f(a, b=2, /, c=3, *args, d, e=5, **kw):
    """doc"""
    x = a + len(args)
    import os

    def g():
        return x
    return g, os.path, sys.version


c = f.__code__
print("names", c.co_names)
print("consts", [("code", x.co_name, x.co_qualname) if type(x) is type(c) else x for x in c.co_consts])
print("nested code shared", c.co_consts[1] is f(1, d=1)[0].__code__)
print("types", type(c.co_code).__name__, type(c.co_exceptiontable).__name__, type(c.co_stacksize).__name__)
print("stacksize", c.co_stacksize > 0)


def consts_of(fn):
    return fn.__code__.co_consts


def one(): return 1
def ident(x): return x
def assign(x): x = 3
def pair(): return "a", 300
def branches(x):
    if x:
        return 1000
    return 2.5
def with_doc():
    "doc"
    return 1
def only_doc():
    "doc"
def empty():
    pass


for fn in (one, ident, assign, pair, branches, with_doc, only_doc, empty, lambda q: q, lambda: 1):
    print(fn.__name__, consts_of(fn))


class K:
    def m(self):
        "mdoc"
        return super().m


print("method", K.m.__code__.co_qualname, K.m.__code__.co_consts, K.m.__code__.co_names)


def uses(a):
    global q
    q = len(a.real) + a.b
    a.c = 2
    import os.path as p
    from sys import version
    return p


print("uses", uses.__code__.co_names)
found = []
for off, start, op, arg in dis._unpack_opargs(uses.__code__.co_code):
    name = opcode.opname[op]
    if name in ("LOAD_GLOBAL", "LOAD_ATTR"):
        found.append((name, uses.__code__.co_names[arg >> 1]))
    elif name in ("STORE_GLOBAL", "STORE_ATTR"):
        found.append((name, uses.__code__.co_names[arg]))
print("instructions", found)
print("compiled", compile("x = 1\ny = x.real", "<s>", "exec").co_names)
ev = compile("x + y.z", "<s>", "eval")
print("eval", ev.co_names, ev.co_name)


def mk():
    def inner():
        return 1
    return inner


print("shared", f.__code__ is f.__code__, mk().__code__ is mk().__code__)
print("equal", c == c, hash(c) == hash(c), c.replace() == c, c.replace() is c)
c2 = c.replace(co_name="h")
print("replaced", c2.co_name, c2 == c, c2.co_varnames == c.co_varnames, c.co_name)
c3 = c.replace(co_names=("a",), co_consts=(None,))
print("replaced lazily", c3.co_names, c3.co_consts, c.co_names == c3.co_names)
print("copy.replace", c.__replace__(co_name="z").co_name)
attempt("unknown keyword", lambda: c.replace(co_bogus=1))
attempt("positional", lambda: c.replace("x"))
print("different", one.__code__ == ident.__code__, one.__code__ != ident.__code__)
print("varname", c._varname_from_oparg(0), c._varname_from_oparg(1), c._varname_from_oparg(len(c.co_varnames)))
attempt("readonly", lambda: setattr(c, "co_names", ()))
print("repr", repr(c)[:18])
