# 3.12 f-strings (PEP 701): a replacement field may hold strings with the
# same quote, nested f-strings to any depth, backslashes, comments and line
# breaks; format specs may hold nested fields.
decorator = "@d"
name, args, body = "f", "x", "  pass"
print(f'{f' {decorator}\n' if decorator else ''} def {name}({args}):\n{body}')
songs = ["a", "b"]
print(f"{", ".join(songs)}")
print(f"{'\n'.join(songs)}")
print(f'{'nested'}' f"{"double"}")
d = {"k": "v", "q'": 1}
print(f"{d["k"]}", f'{d['k']}', f"{d["q'"]}")
print(f"{f"{f"{1 + 1}"}"}", f'{f'{f'{2 * 3}'}'}')
x = 3.14159
print(f"{x:{'>'}{10}.{2}f}|", f"{x:.{2}f}", f"{x:{"^"}12}|")
print(f"""{
    x
    + 1
}""")
print(f"{x # a comment
}")
print(f"{'''triple'''}", f'{"""a'b"""}', f"""{"'"}""")
print(rf"{'\\d'}\d", fr'{"\t"!r}')
print(f"{x!r:>10}", f"{x=}", f"{x = :.1f}", f"{ x = }")
print(f"{ {'a': 1}['a'] }", f"{[c for c in 'ab']}")
print(f"{'}'}", f"{'{'}", f"{{}}{'{}'}")
print(f"{"a" if x > 3 else "b"}", f"{(lambda: "lam")()}")
words = {"x": "X"}
print(f"{"".join(words[c] for c in "xx")}")
for bad in ['f"{x"', 'f"{"', 'f"{}"', 'f"}"', "f'{x!z}'"]:
    try:
        compile(bad, "<case>", "eval")
        print(bad, "compiled")
    except SyntaxError as e:
        print(bad, "-> SyntaxError")
