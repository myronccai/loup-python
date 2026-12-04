# SyntaxWarnings with CPython's messages, lines and category, through the
# warnings module (an "error" filter turns one into a SyntaxError): invalid
# escapes, `is` with a literal, a missing comma, assert of a tuple, return,
# break and continue in finally (PEP 765) and numbers run into keywords.
import warnings

CASES = [
    r"x = '\d'",
    r"x = b'\d'",
    r"x = '\777'",
    r"x = b'\777'",
    r"x = '\8'",
    r"x = b'\u1234'",
    r"x = f'\d{1}'",
    r"x = f'{1}\q'",
    r"x = '\d\q'",
    "x = '''\nabc\\d'''",
    "x is 1",
    "x is not 'a'",
    "1 is x",
    "x is ()",
    "x is (1, 2)",
    "x is -1",
    "x is 1.5",
    "x is b''",
    "x is f'a'",
    "x is None",
    "x is ...",
    "a is b is 3",
    "[(1, 2) (3, 4)]",
    "[1 (2)]",
    "['a' (2)]",
    "[[1] (2)]",
    "[{1} (2)]",
    "[1 [2]]",
    "[1.5 [2]]",
    "[{1} [2]]",
    "['a' [1, 2]]",
    "['a' ['b']]",
    "[(1, 2) [3, 4]]",
    "[[1] ['x']]",
    "['a' [1]]",
    "[None [1]]",
    "[f'x' (1)]",
    "[(lambda: 1) [0]]",
    "[(x for x in y) [0]]",
    "assert (x, y)",
    "assert (x, y), 'msg'",
    "assert ()",
    "def f():\n    try:\n        pass\n    finally:\n        return 1",
    "for x in y:\n    try:\n        pass\n    finally:\n        break",
    "for x in y:\n    try:\n        pass\n    finally:\n        continue",
    "try:\n    pass\nfinally:\n    for x in y:\n        break",
    "def f():\n    try:\n        pass\n    finally:\n        def g():\n            return 1",
    "x = 1if y else 2",
    "x = 0o7in y",
    "x = 0b1and y",
    "x = 1.5if y else 2",
    "x = 1jif y else 2",
    "x = [0x1for x in y]",
    "x = 1_0in y",
]
for src in CASES:
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        try:
            compile(src, "<s>", "exec")
        except SyntaxError as e:
            print(repr(src), "SyntaxError", e.msg, e.lineno)
            continue
    print(repr(src), [(x.category.__name__, str(x.message), x.lineno) for x in w])
with warnings.catch_warnings():
    warnings.simplefilter("error")
    for src in [r"x = '\d'", "x is 1", "assert (x, y)"]:
        try:
            compile(src, "<s>", "exec")
        except SyntaxError as e:
            print("error", repr(src), type(e).__name__, e.msg, e.lineno, e.filename)

# The f-string self-documenting form keeps an explicit conversion with a spec.
x = 3.14159
print(f"{x=!s:*^20}", f"{x=:.2f}", f"{x=}")
# Binary and octal literals end at a letter.
with warnings.catch_warnings():
    warnings.simplefilter("ignore")
    print(eval("0b1if 1 else 2"), eval("[0o7for _ in 'a']"))
