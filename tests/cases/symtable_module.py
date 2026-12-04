# _symtable and symtable: the blocks of a source and the flags and scopes of
# their names (functions, classes, lambdas, comprehensions inlined or not,
# annotation scopes, type parameters, type aliases, TypeVar bounds and
# defaults, name mangling, match captures, walrus targets, global and
# nonlocal), the entry type, the argument checks, and symtable.c's
# SyntaxErrors with their positions.
import _symtable
import symtable

FLAG_NAMES = [(name, getattr(_symtable, name)) for name in
              ("USE", "DEF_GLOBAL", "DEF_NONLOCAL", "DEF_LOCAL", "DEF_PARAM", "DEF_TYPE_PARAM", "DEF_FREE_CLASS",
               "DEF_IMPORT", "DEF_ANNOT", "DEF_COMP_ITER", "DEF_COMP_CELL")]
SCOPE_NAMES = {_symtable.LOCAL: "LOCAL", _symtable.GLOBAL_EXPLICIT: "GLOBAL_EXPLICIT",
               _symtable.GLOBAL_IMPLICIT: "GLOBAL_IMPLICIT", _symtable.FREE: "FREE", _symtable.CELL: "CELL"}
TYPE_NAMES = {getattr(_symtable, name): name[5:] for name in dir(_symtable) if name.startswith("TYPE_")}


def describe(flags):
    scope = (flags >> _symtable.SCOPE_OFF) & _symtable.SCOPE_MASK
    names = [name for name, value in FLAG_NAMES if flags & value]
    return "%s:%s" % (SCOPE_NAMES.get(scope, str(scope)), "|".join(names))


def show(entry, depth=0):
    pad = "  " * depth
    print("%s%s %s line=%d nested=%d varnames=%s" % (pad, TYPE_NAMES[entry.type], entry.name, entry.lineno,
                                                     entry.nested, entry.varnames))
    for name in sorted(entry.symbols):
        print("%s    %s %s" % (pad, name, describe(entry.symbols[name])))
    for child in entry.children:
        show(child, depth + 1)


def table(source, mode="exec"):
    print("==", repr(source))
    try:
        show(_symtable.symtable(source, "<case>", mode))
    except SyntaxError as e:
        print(type(e).__name__, e, e.args, e.filename, e.lineno, e.offset, e.end_lineno, e.end_offset, e.text)


# The module and its entry type.
print(sorted(name for name in dir(_symtable) if not name.startswith("__")))
print([(name, value) for name, value in FLAG_NAMES], _symtable.DEF_BOUND, _symtable.SCOPE_OFF, _symtable.SCOPE_MASK)
print(sorted(TYPE_NAMES.items()), sorted(SCOPE_NAMES.items()))
top = _symtable.symtable("x = 1", "f.py", "exec")
print(type(top).__name__, type(top).__module__, repr(type(top)))
print(repr(top) == "<symtable entry top(%d), line 0>" % top.id, isinstance(top.id, int), top.id > 0)
print([name for name in dir(top) if not name.startswith("__")])
for action in (lambda: setattr(top, "name", "x"), lambda: delattr(top, "symbols"), lambda: setattr(top, "spam", 1),
               lambda: type(top)()):
    try:
        action()
    except (AttributeError, TypeError) as e:
        print(type(e).__name__, e)

# Arguments.
print(_symtable.symtable(b"y = 2", b"f.py", "exec").symbols)
print(_symtable.symtable(bytearray(b"y = 2"), "f.py", "exec").symbols)
print(_symtable.symtable(memoryview(b"y"), "f.py", "eval").symbols)
print(_symtable.symtable("z", "f.py", "single", module="pkg.mod").symbols)
for args, kwargs in [(("x", "f", "foo"), {}), ((3, "f", "exec"), {}), (("x", 3, "exec"), {}),
                     (("x", bytearray(b"f"), "exec"), {}), (("x", "f", 1), {}), (("x", "f", "exec"), {"module": 3}),
                     (("x\0", "f", "exec"), {}), (("x", "f\0", "exec"), {}), (("x", "f", "ex\0ec"), {})]:
    try:
        _symtable.symtable(*args, **kwargs)
    except (TypeError, ValueError, SyntaxError) as e:
        print(type(e).__name__, e)

# Blocks, flags and scopes.
table("import os.path, sys as s\nfrom a import b as c\nfrom d import *\nx = 1\ndel y\nz += 1\n")
table("42", "eval")
table("x = 1", "single")
table("def f(a, /, b, *c, d=1, e, **g):\n    global G\n    G = a\n    h = b\n    return c\n")
table("def f():\n    x = 1\n    y = 2\n    def g():\n        nonlocal y\n        y = 3\n        return x\n    return g\n")
table("def f():\n    x = 1\n    class A:\n        x = 2\n        def method(self):\n            return x\n")
table("class C:\n    def m(self):\n        return super().m()\n    def n(self):\n        return __class__\n")
table("lambda x, y=z: lambda: x + w")
table("@deco\nclass C(Base, metaclass=M):\n    attr = 1\n")
table("async def f():\n    async with a as b:\n        pass\n    async for x in y:\n        await z\n")
table("def f():\n    yield 1\n    yield from g\n")
table("try:\n    pass\nexcept E as e:\n    pass\nwith a as (b, c):\n    pass\nfor i in r:\n    pass\n")
table("match x:\n    case [a, *b, {'k': c, **d}, C(e, f=g), h as i] if j:\n        pass\n    case (1 | 2) as k:\n        pass\n")
table("f'{a!r:{b}}'\nt'{c}'\na[1:2:3]\n(x if y else z)\n{**m, 'k': v}\n(p < q < r)\nf(*args, kw=1, **kws)\n")

# Comprehensions: inlined (PEP 709) except generator expressions.
table("[x for x in y]")
table("(x for x in y)")
table("{k: v for k, v in z if k}\n{s for s in t}\n")
table("[(lambda: x) for x in [1]]")
table("def f(xs, k):\n    local = 1\n    return [x + k + local for x in xs]\n")
table("def f():\n    return [[x + y for x in a] for y in b]\n")
table("def f():\n    [y := 1 for x in z]\n    return y\n")
table("[y := 1 for x in z]")
table("def f():\n    global g\n    [g := 1 for x in z]\n")
table("class C:\n    k = 1\n    values = [k for _ in ()]\n")
table("def outer(k):\n    class C:\n        k = 1\n        values = [k for _ in ()]\n")
table("class C:\n    [super() for x in y]\n    def f(self):\n        return [__class__ for x in y]\n")
table("async def f():\n    return [x async for x in y]\n")

# Annotations (PEP 649), conditional annotations and future annotations.
table("x: int\ny: str = 'a'\n")
table("class C:\n    x: int\n    if a:\n        y: str\n")
table("def f():\n    x: int\n    y: list[int] = []\n")
table("def f(a: int, *b: str, c: float = 1, **d: dict) -> None: pass")
table("class C:\n    def f(self, a: int) -> T: pass\n")
table("x.y: int\n(z): int\n")
table("from __future__ import annotations\nx: int\ndef f(a: int) -> str: pass\nclass C:\n    y: int\n")

# Type parameters, type aliases and TypeVar bounds, constraints, defaults.
table("type A = int\ntype B[T] = list[T]\n")
table("def f[T: (int, str), U = int, *V = (), **W = []](a: T) -> U: pass")
table("class C[T: int, U: (int, str) = int]:\n    pass\n")
table("class C:\n    type A[T] = list[T]\n    def f[T: x](self): pass\n")
table("def f[T](*, a=1): pass")

# Name mangling.
table("class __A:\n    __x = 1\n    def __m(self, __y):\n        __z = self.__x\n        return __y\n")
table("class C[__T]:\n    def f(self, __a: __T): __b = __T\n")
table("class _:\n    __x = 1\nclass C:\n    import __os\n    __dunder__ = 1\n")

# The symtable module.
code = """
import sys
glob = 42
some_var: int

class Mine:
    instance_var = 24
    def a_method(p1, p2):
        pass

def spam(a, b, *var, **kw):
    global bar
    bar = 47
    x = 23
    glob
    def internal():
        return x
    return internal
"""
mod = symtable.symtable(code, "?", "exec")
print(mod, mod.get_type(), mod.get_name(), mod.get_lineno(), mod.is_optimized(), mod.is_nested(), mod.has_children())
print(sorted(mod.get_identifiers()), [str(child) for child in mod.get_children()])
spam = [child for child in mod.get_children() if child.get_name() == "spam"][0]
internal = spam.get_children()[1]
print(spam, sorted(spam.get_parameters()), sorted(spam.get_locals()), sorted(spam.get_globals()))
print(spam.get_frees(), spam.get_cells(), internal.get_frees(), internal.is_nested())
for name in ("glob", "bar", "a", "internal", "x"):
    print(repr(spam.lookup(name)))
print(repr(internal.lookup("x")), mod.lookup("sys").is_imported(), mod.lookup("some_var").is_annotated())
print(mod.lookup("spam").get_namespace() is spam, mod.lookup("Mine").is_namespace())
print(repr(symtable.symtable("[x for x in [1]]", "?", "exec").lookup("x")))

# symtable.c's SyntaxErrors.
errors = [
    "def f(x):\n    global x",
    "def f(x):\n    nonlocal x",
    "def f():\n    x = 1\n    global x",
    "def f():\n    print(x)\n    global x",
    "def f():\n    x: int\n    global x",
    "def f():\n    def g():\n        x = 1\n        nonlocal x\n",
    "def f():\n    x = 1\n    def g():\n        print(x)\n        nonlocal x\n",
    "def f():\n    def g():\n        nonlocal x\n",
    "nonlocal x",
    "def f():\n    x = 1\n    def g():\n        global x\n        nonlocal x\n",
    "def f():\n    global x\n    x: int = 1\n",
    "def f():\n    x = 1\n    def g():\n        nonlocal x\n        x: int\n",
    "def f[T]():\n    def g():\n        nonlocal T\n",
    "def f():\n    from os import *",
    "def f(a, a): pass",
    "def f[T, T](): pass",
    "def f[__classdict__](): pass",
    "class C:\n    [y := 1 for x in z]",
    "def f[T](x=[y := 1 for z in w]): pass",
    "type A = [y := 1 for z in w]",
    "def f[T: [y := 1 for z in w]](): pass",
    "[x := 1 for x in y]",
    "[i for i in range(5) if (j := 0) for j in range(5)]",
    "[x for x in (y := [1])]",
    "x: (y := 1)",
    "def f() -> (yield): pass",
    "type A = (await x)",
    "def f[T: (yield)](): pass",
    "def f[T: (a, (y := 1))](): pass",
    "def f[T = (yield)](): pass",
    "def f[*T = (yield)](): pass",
    "def f[**T = (yield)](): pass",
    "class C[T]((yield)): pass",
    "def f():\n    [(yield) for x in y]",
    "def f():\n    {(yield) for x in y}",
    "def f():\n    {(yield): 1 for x in y}",
    "def f():\n    ((yield) for x in y)",
    "await x",
    "def f():\n    await x",
    "async with a: pass",
    "def f():\n    async for a in b: pass",
    "def f():\n    [x async for x in y]",
    "__debug__ = 1",
    "del __debug__",
    "def f(__debug__): pass",
    "f(__debug__=1)",
    "a.__debug__ = 1",
    "match x:\n    case C(__debug__=1): pass",
    "x = 1\nfrom __future__ import annotations",
    "def f():\n    lazy import x",
    "class C:\n    lazy from a import b",
    "try:\n    lazy import x\nexcept:\n    pass",
    "lazy from a import *",
    "def f(x): foo)(",
]
for source in errors:
    table(source)
