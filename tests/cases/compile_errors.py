# compile()'s SyntaxErrors with CPython's messages and locations: the
# symbol table's (global/nonlocal, walrus in comprehensions, type
# parameters), the compiler's (__debug__, repeated keywords), and the
# parser's (argument order, del targets, star expressions, string prefixes,
# match/case, except-as, defaults). ast.parse() reports only the parser's.
import ast
import pathlib
import types
import warnings

SOURCES = [
    # The symbol table.
    "def f(a):\n    global a\n",
    "def f():\n    x = 1\n    global x\n",
    "def f():\n    print(x)\n    nonlocal x\n",
    "def f():\n    x: int\n    global x\n",
    "nonlocal x\n",
    "def f():\n    nonlocal x\n",
    "def f():\n    global x\n    nonlocal x\n",
    "def f():\n    from os import *\n",
    "class C[T]:\n    nonlocal T\n",
    "[i := 0 for i in range(3)]\n",
    "[x for x in (y := range(3))]\n",
    "class C:\n    [(y := 1) for x in range(3)]\n",
    "[[(j := 0) for i in range(3)] for j in range(3)]\n",
    "def f[T: (y := 1)](): pass\n",
    "type A = (yield 1)\n",
    "class C[T](base := object): pass\n",
    # The compiler.
    "__debug__ = 1\n",
    "del __debug__\n",
    "def f(__debug__): pass\n",
    "obj.__debug__ = 1\n",
    "f(__debug__=1)\n",
    "import os as __debug__\n",
    "f(a=1, a=2)\n",
    "match x:\n    case Foo(y=1, x=2, y=3): pass\n",
    "match x:\n    case Foo(a, __debug__=1): pass\n",
    # The parser.
    "f(x=1, 2)\n",
    "f(**k, *a)\n",
    "f(a for a in b, c)\n",
    "f(c, a for a in b)\n",
    "f(a for a in b c)\n",
    "del f()\n",
    "del (a, b + 1)\n",
    "x := 1\n",
    "def f(a, /, b, /): pass\n",
    "def f(*, **k): pass\n",
    "def f(a=1, d=, c): pass\n",
    "a, b += 1\n",
    "(a, b): int = 1\n",
    "3 + not 3\n",
    "ub''\n",
    "with a, b,: pass\n",
    "case 1: pass\n",
    "match x\n    case 1: pass\n",
    "if a: pass\nelse: pass\nelif b: pass\n",
    "[x for x if y]\n",
    "[x, y for x, y in z]\n",
    "try: pass\nexcept E as a.b: pass\n",
    "try: pass\nexcept* E as (a, b): pass\n",
    "A[*]\n",
    "(*)\n",
    "match x:\n    case {**rest, 'k': 1}: pass\n",
    "match x:\n    case {**_}: pass\n",
    "x = 'a' b 'c'\n",
    "[*a if b else c]\n",
    "x = pass if 1 else 2\n",
    "with (a as b:\n    pass\n",
    "with (a, b:\n    pass\n",
    "with (a as b) as c:\n    pass\n",
    "with (yield as x):\n    pass\n",
    "with (a as b c):\n    pass\n",
    # The compiler's, after the symbol table's.
    "yield 1\n",
    "class C:\n    x = yield\n",
    "*a = 1\n",
    "a, *b, *c = d\n",
    "for a, *b, *c in d: pass\n",
    "with a as *b: pass\n",
    "x = *a\n",
    "try: pass\nexcept: pass\nexcept E: pass\n",
    "def f():\n    from __future__ import annotations\n",
    "match x:\n    case _: pass\n    case 1: pass\n",
    "match x:\n    case 1 | a | 2: pass\n",
    "match x:\n    case [a, *a]: pass\n",
    "match x:\n    case (a as b) as b: pass\n",
    "match x:\n    case [a] | [b]: pass\n",
    "match x:\n    case {1: _, 1.0: _}: pass\n",
    "x = yield\n*a = 1\n",
    "*a = *b\n",
]


def report(fn: object, src: str) -> str:
    try:
        fn(src)
    except SyntaxError as e:
        return f"{type(e).__name__}: {e.msg} {(e.lineno, e.offset, e.end_lineno, e.end_offset)}"
    return "ok"


for src in SOURCES:
    compiled = report(lambda s: compile(s, "<s>", "exec"), src)
    parsed = report(ast.parse, src)
    print(repr(src))
    print("   compile:", compiled)
    if parsed != compiled:
        print("   ast.parse:", parsed)

# A generator element may be a starred conditional (PEP 798).
print(ast.dump(ast.parse("(*a if b else c for x in y)").body[0].value.elt))

# exec() with closure= runs code that has free variables.
def outer() -> object:
    v = 5

    def inner() -> object:
        return v

    return inner


inner = outer()
ns = {}
exec(inner.__code__, ns, closure=inner.__closure__)
for args, kwargs in [((inner.__code__, ns), {}), (("x", ns), {"closure": ()}),
                     ((compile("1", "<s>", "exec"), ns), {"closure": inner.__closure__})]:
    try:
        exec(*args, **kwargs)
    except TypeError as e:
        print("TypeError", e)

# type() takes __module__ from the caller's globals.
print(type("Made", (), {}).__module__, types.new_class("Made2").__module__)

# compile()'s filename may be bytes or os.PathLike, as os.fsdecode() takes.
for fn in [b"bytes.py", pathlib.Path("p.py"), bytearray(b"ba.py")]:
    try:
        print(type(fn).__name__, repr(compile("x = (", fn, "exec").co_filename))
    except (TypeError, SyntaxError) as e:
        print(type(fn).__name__, type(e).__name__, getattr(e, "filename", None) or e)

# compile() of a tree emits the compiler's SyntaxWarnings.
for src in ['x = "\\d"', "x is 1", "assert (a, b)", "1()"]:
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        compile(ast.parse(src), "s", "exec")
    print(repr(src), [(str(x.message), x.lineno) for x in w])
