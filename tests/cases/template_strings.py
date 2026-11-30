# Template strings (PEP 750): t"..." makes a string.templatelib.Template
# of its strings and Interpolations (value, expression text, conversion,
# format spec), with iteration, concatenation, the constructors, convert(),
# pattern matching and the errors. string.templatelib is CPython's own.
from string.templatelib import Template, Interpolation, convert

name = "World"
x = 3.14159
t = t"Hello {name}! {x:.2f} {x!r} {x=} {{lit}}"
print(type(t), type(t).__module__, type(t).__qualname__, Template.__doc__, Interpolation.__doc__)
print(repr(t))
print(t.strings)
print(t.interpolations)
print(t.values)
print(list(t))
i = t.interpolations[0]
print(i.value, i.expression, i.conversion, repr(i.format_spec), repr(i), type(i).__name__)
print(t"{ x }".interpolations[0].expression, repr(t"{x = }".interpolations[0].expression), t"{x = }".strings)
print(t"{name:{x}}".interpolations[0].format_spec, t"{name:>{len(name) + 2}}".interpolations[0].format_spec)
print(repr(t""), repr(t"{name}"), repr(t"a" t"b"), repr(t"a" + t"{name}" + t"b"))
print(repr(rt"\d{name}"), repr(tr"\d"), repr(T"up"), repr(t'''multi
line {name}'''))
print(list(t"{x}"), list(t""), list(t"ab"), list(t"{name}{x}"))
print(repr(Template("a", Interpolation(1, "one"), "b")), repr(Template("a", "b")), repr(Template(Interpolation(1, "x"))))
print(repr(Template(Interpolation(1, "a"), Interpolation(2, "b"))))
print(repr(Interpolation(5)), repr(Interpolation(5, "e", "r", ">3")))
print(convert(x, "r"), convert(x, None), convert(x, "s"), convert("é", "a"))
print(Interpolation.__match_args__, Template[int], Interpolation[int])
match i:
    case Interpolation(value, expression, conversion, format_spec):
        print("matched", value, expression, conversion, repr(format_spec))
print(t == t, t"a{x}" == t"a{x}")
print(t.__reduce__()[1], i.__reduce__())


def render(template):
    parts = []
    for item in template:
        if isinstance(item, str):
            parts.append(item)
        else:
            value = convert(item.value, item.conversion)
            parts.append(format(value, item.format_spec))
    return "".join(parts)


print(render(t"Hello {name}! {x:.2f} {x!r} {name!a:>8}"))


def attempt(label, fn):
    try:
        print(label, "->", fn())
    except Exception as e:
        print(label, "->", type(e).__name__, e)


attempt("template + str", lambda: t"a" + "b")
attempt("str + template", lambda: "a" + t"b")
attempt("template + int", lambda: t"a" + 1)
attempt("bad arg", lambda: Template(3))
attempt("bad conversion", lambda: Interpolation(1, "e", "z"))
attempt("readonly", lambda: setattr(t, "strings", ()))
attempt("no dict", lambda: setattr(t, "foo", 1))
attempt("readonly value", lambda: setattr(i, "value", 2))
attempt("subclass", lambda: type("Z", (Template,), {}))
attempt("convert bad", lambda: convert(1, "x"))
for bad in ['x = t"a" "b"', 'x = "a" t"b"', 'x = t"a" b"b"', 'x = t"a" f"{1}"']:
    try:
        compile(bad, "<case>", "exec")
        print(bad, "compiled")
    except SyntaxError as e:
        print(bad, "->", e.msg)
