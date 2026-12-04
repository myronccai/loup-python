# ast.parse and compile(..., PyCF_ONLY_AST): CPython's trees, with every
# position (lineno, col_offset, end_lineno, end_col_offset as UTF-8 byte
# offsets), for the four modes, optimize and the newer syntax.
import ast

SOURCES = [
    '"""Module doc."""\nx = 1\n',
    "def f(a, /, b: int = 2, *args, c, d=4, **kw) -> int:\n    'doc'\n    return a + b\n",
    "@dec\n@dec2(1)\nclass C(B, metaclass=M):\n    x: int = 0\n    def m(self): pass\n",
    "async def g():\n    async with a as b, c:\n        await x\n    async for i in y:\n        yield i\n",
    "x = f'a{b!r:>{w}}c{d=}' f'g'\ny = t'{e}' t'{f!s:{g}}'\n",
    "s = f'{x:{y}.{z}f}' 'é' u'u'\nb = rb'\\x00' b'\\n'\n",
    "type A[T: int, *Ts, **P] = list[T]\ndef h[U = str](u: U) -> U: return u\n",
    "match p:\n    case [1, *rest] if rest: pass\n    case {'k': v, **kw}: pass\n    case Point(x=0, y=_) | None: pass\n    case -1 | 1+2j | 'a' 'b': pass\n    case (a as b): pass\n",
    "try:\n    pass\nexcept ValueError, TypeError:\n    pass\nfinally:\n    x\ntry:\n    pass\nexcept* OSError as e:\n    pass\nelse:\n    y\n",
    "lazy import a.b as c\nlazy from d import e\n",
    "with (open(a) as f, open(b)):\n    pass\n",
    "x = [i for i in y if i] + {k: v for k, v in z} + {*a} + (g for g in h)\n",
    "λ = 'ü' + \"€\"; y = λ[1:2, ::3]\n",
    "global a\nnonlocal b\ndel c[0], d.e\nassert x, 'm'\nraise E from F\n",
    "if a:\n    pass\nelif b:\n    pass\nelse:\n    pass\nwhile c:\n    break\nelse:\n    continue\n",
    "a = b = (yield)\nc += 1\nd: list[int]\n(e) = 1\nx = lambda *a, k=1, **kw: (a, k)\n",
    "print(not a and b or c, a if b else c, -x ** 2, a < b <= c is not d not in e, x := 5)\n",
]
for src in SOURCES:
    print(ast.dump(ast.parse(src), include_attributes=True))

print(ast.dump(ast.parse("1 + x", mode="eval"), include_attributes=True))
print(ast.dump(ast.parse("x = 1; y = 2", mode="single"), include_attributes=True))
print(ast.dump(ast.parse("(int, *str) -> list[int]", mode="func_type"), include_attributes=True))
print(ast.dump(compile("a.b", "<f>", "eval", ast.PyCF_ONLY_AST)))
print(ast.dump(ast.parse("1 + 2 * 3 - -4", optimize=1)))
print(ast.dump(ast.parse("x = ('a' 'b', 2 ** 10, not True, (1, 2)[0])", optimize=2)))
print(ast.dump(ast.parse("match x:\n    case -1: pass", optimize=1)))
print(ast.dump(ast.parse("x = 1", feature_version=(3, 8))))
print(ast.dump(ast.parse("if x:\n    pass\n", type_comments=False)))

tree = ast.parse("def f():\n    '''Doc.'''\n    return 1\n")
print(ast.get_docstring(tree.body[0]), ast.get_docstring(tree))
print(type(compile("x", "<f>", "exec", ast.PyCF_ONLY_AST)).__name__)
print(type(compile("x", "<f>", "exec", ast.PyCF_OPTIMIZED_AST)).__name__)
print(ast.parse(b"x = '\xc3\xa9'\n").body[0].value.value)
print(ast.parse("# coding: latin-1\nx = 1\n").body[0].lineno)
