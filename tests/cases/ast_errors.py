# SyntaxError from ast.parse and compile(): CPython's message, lineno,
# offset, end_lineno, end_offset and text, for parser, tokenizer, f-string,
# indentation, encoding and compiler errors.
import ast

PARSE = [
    "x = (1, 2", "x = [1, 2)", "x = 1)", "if x\n    pass", "def f(:\n    pass", "class C\n    pass",
    "for x in y\n    pass", "while x\n    pass", "x = 1 +", "f(a b)", "print 'x'", "x = yield = 1",
    "f() = 1", "a + 1 = 2", "del f()", "(a, b) += 1", "x := 1", "[x for x in]", "def f(x, x=1, y): pass",
    "f(a=1, b)", "f(**a, *b)", "lambda x=1, y: 1", "import a.b as", "from x import", "from . import *, a",
    "try:\n    pass", "try:\n    pass\nexcept:\n    pass\nexcept ValueError:\n    pass", "else: pass",
    "x = 1 if y", "a b c", "1 = x", "True = 1", "None += 1", "f'{x'", "f'{}'", "f'{x!z}'", "t'{x:'",
    "'abc", "'''abc", "x = 0b2", "x = 1__0", "x = 09", "x = $", "x = 1 \\ 2", "if x:\npass",
    "if x:\n    pass\n  pass", "  x = 1", "def f():\n\treturn 1\n        return 2", "x = {a: 1, b}",
    "match x:\n    case 1 + 1: pass", "match x:\n    case {**a, **b}: pass", "raise from x",
    "def f[](): pass", "async x = 1", "x = é€", "x = 1 = 2", "with a as 1: pass", "nonlocal = 1",
    "from __future__ import braces", "lazy from __future__ import annotations",
]
for src in PARSE:
    try:
        ast.parse(src)
        print(repr(src), "OK")
    except SyntaxError as e:
        print(repr(src), type(e).__name__, repr(e.msg), e.lineno, e.offset, e.end_lineno, e.end_offset, repr(e.text))

COMPILE = [
    "return 1", "break", "def f():\n    continue", "await x", "def f(a, a): pass",
    "x = 1\nfrom __future__ import annotations", "def f():\n    lazy import x", "x = (1,\n", "\tif x:\n        pass",
]
for src in COMPILE:
    try:
        compile(src, "<c>", "exec")
        print(repr(src), "OK")
    except SyntaxError as e:
        print(repr(src), type(e).__name__, repr(e.msg), e.lineno, e.offset, e.end_lineno, e.end_offset, repr(e.text))

for data in [b"x = '\xff'\n", b"# coding: latin-1\nx = '\xff'\n", b"\xef\xbb\xbf# coding: latin-1\n", b"# coding: nope\n"]:
    try:
        tree = ast.parse(data)
        print(repr(data), "OK", ast.dump(tree))
    except SyntaxError as e:
        print(repr(data), repr(e.msg), e.lineno, e.offset, e.end_lineno, e.end_offset, repr(e.text))

try:
    exec("x = (\n1 +")
except SyntaxError as e:
    print("exec", repr(e.msg), e.filename, e.lineno, e.offset, repr(e.text))
try:
    eval("1 +* 2")
except SyntaxError as e:
    print("eval", repr(e.msg), e.filename, e.lineno, e.offset, e.end_offset, repr(e.text))
try:
    ast.parse("x = " + "3" * 4301)
except SyntaxError as e:
    print("digits", repr(e.msg), e.lineno, e.offset, e.end_lineno, e.end_offset, len(e.text))
named = ast.parse("def x(): pass")
named.body[0].name = "None"
try:
    compile(named, "<ast>", "exec")
except ValueError as e:
    print("ValueError:", e)
