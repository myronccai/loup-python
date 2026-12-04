# _string (lib/_string.py, after CPython's unicode_format.h) and CPython
# 3.15's string module over it: formatter_parser, formatter_field_name_split,
# string.Formatter, string.Template and the constants.
import _string
import string


def show(label, f, *args):
    try:
        result = f(*args)
        if not isinstance(result, (str, tuple)):
            result = list(result)
        print(label, "->", repr(result))
    except Exception as e:
        print(label, "!!", type(e).__name__, e)


for text in ["", "plain", "a{0}b", "{}{}", "{x!r:>10}", "{{literal}}", "x{0.attr[key]:{w}.{p}f}y",
             "{!s}", "{:}", "a}}b{{c", "{0!r}", "end{", "}", "{0!}", "{0!rr}", "{0!r", "{0:{1}",
             "{a{b}", "{0[}", "a{ }b", "é{è}"]:
    show(repr(text), _string.formatter_parser, text)
for name in ["", "0", "abc", "0.real", "a[0].b[key]", "12[3][x y]", "a.b.c", "a[", "a]b", "a.",
             "a[0]x", "007", "1" * 25]:
    show("split " + repr(name), lambda n: (lambda first, rest: (first, list(rest)))(*_string.formatter_field_name_split(n)), name)
show("parser(5)", _string.formatter_parser, 5)
show("split(5)", _string.formatter_field_name_split, 5)
it = _string.formatter_parser("a{0}b")
print(type(it).__name__, iter(it) is it, next(it), next(it))

fmt = string.Formatter()
print(fmt.format("{0}-{1}-{key}", "a", "b", key="k"))
print(fmt.format("{:^{}}|{}", "bar", 7, "X"), "{:^{}}|{}".format("bar", 7, "X"))
print(fmt.format("{.real:{[1]}}", 5, [0, 6]), "{.real:{[1]}}".format(5, [0, 6]))
print(fmt.format("{0!r:>8}", "x"), fmt.format("{:{width}.{prec}f}", 3.14159, width=10, prec=3))
print(fmt.vformat("{a}{b}", (), {"a": 1, "b": 2}))
for bad in ["{0}{}", "{}{1}", "{0!x}", "{"]:
    try:
        fmt.format(bad, 1, 2)
    except Exception as e:
        print(repr(bad), type(e).__name__, e)


class Upper(string.Formatter):
    def format_field(self, value, format_spec):
        return format(value, format_spec).upper()

    def get_value(self, key, args, kwargs):
        if isinstance(key, str) and key not in kwargs:
            return "<" + key + ">"
        return super().get_value(key, args, kwargs)


print(Upper().format("{0} {missing} {x:>5}", "abc", x="yz"))
t = string.Template("$who likes ${what}; $$5")
print(t.substitute(who="tim", what="pie"), t.safe_substitute(who="ann"))
print(t.get_identifiers(), t.is_valid())
try:
    t.substitute(who="x")
except KeyError as e:
    print("KeyError", e)
try:
    string.Template("$1").substitute()
except ValueError as e:
    print("ValueError", e)
print(string.capwords(" hello   world  "), string.capwords("a-b-c", "-"))
print(string.ascii_letters, string.digits, string.hexdigits, string.octdigits)
print(repr(string.whitespace), len(string.printable), string.punctuation)
