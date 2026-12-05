# tokenize of f-strings and t-strings (PEP 701 and 750): FSTRING_START,
# FSTRING_MIDDLE and FSTRING_END around replacement fields, format specs,
# nesting, escaped braces, \N{...}, multi-line text and expressions, and
# CPython 3.15's tokens for characters no token starts with.
import io
import tokenize

CASES = [
    'f"a{x}b"\n',
    'f"{x!r:>{w}} end"\n',
    "f'{{lit}} {x} }}'\n",
    'f"""multi\nline {x\n+ 1} tail"""\n',
    'rf"\\{x}\\n"\n',
    "f\"{'nested' + f'{y}'}\"\n",
    'f"{x=}" f"{x = !r}"\n',
    't"hi {x}"\n',
    "f\"{x:{'%'}}\"\n",
    'f""\n',
    "f\"{d['k']}\"\n",
    'f"{x:%Y-%m}" + 1\n',
    'f"\\N{EM DASH} {x}"\n',
    'f"{x\n+1}"\n',
    'f"{f"{f"{1}"}"}"\n',
    'x = (f"a"\n     f"{b}")\n',
    'f"{x # c\n}"\n',
    'f"{lambda: 1}"\n',
    'f"{x:{y}.{z}f}"\n',
    'f"{a[1:2]}"\n',
    "F'{x}' Rf'{y}' fR'\\d{z}'\n",
    'f"{x!r}"\n',
    'f"a\\\nb{x}"\n',
    'f"{3.14:.2f} {{}}"\n',
    'f"{x:}"\n',
    'f"""{\nx\n}"""\n',
]
CASES += ["a $ b ? `c`\n", "ééééé = 1\n", "€ = 2\n", "x = f'{a!r:{w}.{p}}' t'{b}'\n"]

for src in CASES:
    print("==", repr(src))
    try:
        for t in tokenize.generate_tokens(io.StringIO(src).readline):
            print(" ", tokenize.tok_name[t.type], repr(t.string), t.start, t.end, repr(t.line))
    except Exception as e:
        print("  ERR", type(e).__name__, e)
for bad in ('f"{x"\n', 'f"a}"\n', "f'abc\n", 'f"""abc\n'):
    try:
        list(tokenize.generate_tokens(io.StringIO(bad).readline))
        print("no error", repr(bad))
    except tokenize.TokenError as e:
        print("TokenError", e)
