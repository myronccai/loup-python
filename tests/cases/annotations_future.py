# PEP 563 (`from __future__ import annotations`): annotations kept as
# strings written the way CPython's compiler writes them, eager
# __annotations__ for modules and classes, and the checks of future
# imports.
from __future__ import annotations

import sys
import typing


def show(label, f):
    try:
        print(label, f())
    except Exception as e:
        print(label, "raises", type(e).__name__, e)


x: List[int] = 1
if False:
    y: str


def f(a: int, *b: "q", c: dict[str, (int, ...)] = 3, **d: a.b[1:2, ::3]) -> lambda: 1:
    pass


show("function", lambda: f.__annotations__)
show("function annotate", lambda: f.__annotate__(1))
show("module", lambda: __annotations__)
show("module attr", lambda: sys.modules[__name__].__annotations__)
show("module annotate", lambda: sys.modules[__name__].__annotate__)


class A:
    p: Undefined
    q: 1 + 2 * 3 ** -x
    if True:
        r: "nested"

    def m(self, other: A) -> A:
        pass


show("class dict", lambda: A.__dict__["__annotations__"])
show("class annotate", lambda: A.__annotate__)
show("method", lambda: A.m.__annotations__)
show("type hints", lambda: typing.get_type_hints(A.m))

EXPRESSIONS = [
    "...", "'s'", "b'\\xa3'", "None", "True", "1", "1.0", "1j", "-1", "1e1000", "-1e1000", "1e1000j",
    "3+1e1000j", "0xff", "1_000", "123456789012345678901234567890", "0x1ffffffffffffffffffff",
    "a and b or c", "a and (b or c)", "(a or b) and c", "not not a", "~a", "+a", "++a",
    "a + b + (c + d)", "(a ** b) ** c ** d", "(-1) ** 2", "2 ** -1", "a + (not b)",
    "a < b <= c != d is not e in f not in g", "a @ b // c % d",
    "lambda: None", "lambda a, b=1, *c, d, e=2, **f: a", "lambda x, /, y=1, *, z: x",
    "lambda *a: a", "lambda *, b: b", "lambda **k: k", "lambda x: lambda y: x + y",
    "1 if a else 2", "(1 if a else 2) if b else 3", "0 if not x else 1 if x > 0 else -1",
    "{'a': b, **c}", "{*a, *b}", "()", "(a,)", "(a, b)", "(*a, *b)", "[]", "[*a, b]",
    "{i for i in (1, 2)}", "[i ** 2 for i, _ in x if i]", "(i for i in x)", "{k: v for k, v in x}",
    "[(x,) for x, in (a,)]", "call()", "call(a, *b, c, k='v', **kw, k2=2)", "f(x for x in a)",
    "f((x for x in a), 2)", "a.b.c", "1 .real", "1.0.real", "....__class__", "list[str]",
    "dict[str, int]", "set[str,]", "tuple[()]", "tuple[str, ...]", "tuple[str, *types]",
    "x[*a]", "slice[0:1:2]", "slice[:]", "slice[::-1]", "slice[:,]", "slice[1:2, 3]",
    "slice[a, b:c, d:e:f]", "slice[(x for x in a)]", "f'plain'", "f'{{no}}'",
    "f'{a} {b():.2f} {c.d!r}'", "f\"{f'{n} inner'} outer\"", "f'{ {a for a in b}}'",
    "f'{(lambda x: x)}'", "f'{x=}'", "f'{x=!s:*^20}'", "f'{x=:.2f}'", "f'{a!r:>{w}}'",
    "t''", "t'{a    +  b}'", "t'{a!s}'", "t'{a:b}'", "'it''s'", "'a\"b'", "\"a'b\"", "'\\n'",
    "(((a)))", "(((a, b)))",
]
template = "from __future__ import annotations\ndef f() -> {}: ...\nclass H:\n    v: {}\nv: {}\n"
for expr in EXPRESSIONS:
    scope = {}
    exec(template.format(expr, expr, expr), {}, scope)
    texts = {scope["f"].__annotations__["return"], scope["H"].__annotations__["v"], scope["__annotations__"]["v"]}
    print(repr(expr), "->", " | ".join(sorted(texts)))


def variadic(*args: *tuple[int, str]):
    pass


show("variadic", lambda: variadic.__annotations__)
show("variadic hints", lambda: typing.get_type_hints(variadic))

# The checks of future imports.
for src in [
    "import os\nfrom __future__ import annotations\n",
    "'''doc'''\nfrom __future__ import annotations\n",
    "'''doc'''\n'other'\nfrom __future__ import annotations\n",
    "from __future__ import braces\n",
    "from __future__ import nested_scopes, rested_snopes\n",
    "from __future__ import annotations\nobject.__debug__: int\n",
    "from __future__ import annotations\nx: (yield)\n",
    "from __future__ import annotations\ndef f(x: (y := 1)): pass\n",
]:
    show(repr(src), lambda: exec(src, {}))


# typing.get_type_hints evaluates the strings: a module's, PEP 695 type
# parameters (which win over globals), None as NoneType, a wrapper loop.
Spam = int


def generic[Spam, T](x: Spam, y: list[T]) -> None: pass


import types
fut_mod = types.ModuleType("fut_mod")
exec("from __future__ import annotations\nx: list[int]\ny: None\n", fut_mod.__dict__)
show("module hints", lambda: (fut_mod.__annotations__, typing.get_type_hints(fut_mod)))
show("generic hints", lambda: typing.get_type_hints(generic))


def looped(x: int) -> str: pass


looped.__wrapped__ = looped
try:
    typing.get_type_hints(looped)
except ValueError as e:
    print("wrapper loop", str(e).split(" <")[0])
