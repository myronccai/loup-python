# The formatting paths that skip the general one: a bare %s/%r/%d/%i,
# f-string parts with no spec, fixed-point floats of a few decimals,
# shortest float reprs, and float() of plain ASCII text.
import random
from collections import namedtuple


def errors(*fns):
    for fn in fns:
        try:
            print("   ", repr(fn()))
        except Exception as e:
            print("   ", type(e).__name__ + ":", e)


class S(str):
    def __str__(self):
        return "S.__str__"

    def __repr__(self):
        return "S.__repr__"


class I(int):
    def __str__(self):
        return "I.__str__"

    def __repr__(self):
        return "I.__repr__"


class Obj:
    def __str__(self):
        return "Obj.__str__"

    def __repr__(self):
        return "Obj.__repr__"

    def __format__(self, spec):
        return "Obj.__format__(" + spec + ")"

    def __index__(self):
        return 7


class Mapping:
    def __getitem__(self, key):
        return "item " + key


P = namedtuple("P", "x y")


class Fl(float):
    def __str__(self):
        return "Fl.__str__"


class C(complex):
    def __str__(self):
        return "C.__str__"

print("--- % with bare conversions")
s, n = "a", 3
print("%s=%d" % (s, n), "%s" % s, "%s" % n, "%d" % n, "%i" % -n, "%r" % s, "%r" % n, "%s%%" % 50, "%%%s%%" % "x")
print("%s|%r" % (S("x"), S("x")), "%s|%r|%d" % (I(4), I(4), I(4)), "%d %i %s" % (True, False, True))
print("%s %r" % (Obj(), Obj()), "%s" % [1, "a"], "%s" % (None,), "%r" % ((1, 2),), "%s" % {"k": 1}, "%s" % 1.5, "%d" % 2.9)
print("%s and %s" % P(1, 2), "%(a)s" % Mapping(), "%s" % "", "" % (), "plain" % {}, "%s-%s" % ("é", "ü"), "%s" % (2 ** 70))
print("%d" % Obj(), "%5s|%-5s|%.1s" % ("ab", "cd", "ef"), "%03d %+d" % (7, 7), "%x %o" % (255, 8))
errors(lambda: "%s %s" % ("a",), lambda: "%s" % ("a", "b"), lambda: "%d" % "x", lambda: "%i" % None, lambda: "%d" % [],
       lambda: "%s %" % ("a",), lambda: "%s" % (), lambda: "%q" % 1, lambda: "%(a)s %s" % {"a": 1},
       lambda: "%d %s" % ("x", Obj()), lambda: b"%s %d" % (b"a", 1), lambda: "%s" % S("q") + "%d" % I(5))
print("%f|%e|%g|%E|%G|%F" % (1.5, 1.5, 1.5, 1e20, 1e-20, float("inf")), ("%.2f%%|%.0f|%.10f|%.99f" % (0.125, 2.5, 1 / 3, 0.1))[:60])
print("%.3g|%.12e|%.1F" % (float("nan"), -0.0, -0.05), "%.100f" % 0.5 == format(0.5, ".100f"), "%.f|%5.2f|%-6.1f|%+.1f" % (1.5, 2.0, 3.0, 4.0))
print(repr("%.s|%.d|%.x|%.e|%5.f|%.r" % ("abc", 5, 255, 1.5, 2.5, "q")))
for a in ([1], b"x", bytearray(b"x"), range(2), {1}, 1, None):
    errors(lambda: "lit" % a, lambda: "%s" % a, lambda: b"lit" % a, lambda: b"%s" % a, lambda: "%s %s" % a)
print(repr(format(-0.0, ">5")), repr(f"{-0.0:<6}|{0.0:>4}|{-0.0:^7}|{-0.0:+}|{-0.0:g}|{-0.0:z}|{-0.0:.1}"), "{:>4}".format(-0.0))
print("%.2f" % 3, "%.2f" % True, "%.2f" % Fl(1.5), "%.2d|%.3x" % (5, 5), "%.2f|%s|%d" % (1.0, "a", 2), "%.1f %.1f" % (0.05, 0.15))
errors(lambda: "%.2f" % "x", lambda: "%.2f" % None, lambda: "%.2" % 1.0, lambda: "%.2q" % 1.0, lambda: "%f %f" % (1.0,),
       lambda: "%.2f" % (1.0, 2.0), lambda: "%f" % 10 ** 400, lambda: "%.2f" % [], lambda: "%f %s" % (1.0, Obj()))
for k in range(300):
    fmt = "f%d:%s/%r" + "%%" * (k % 2)
    if "%d:%s/%r" % (k, k, k) != "%d:%s/%r" % (k, str(k), k) or (fmt % (k, k, k)).count("%") != k % 2:
        print("mismatch", k)

print("--- str.format with automatic fields")
print("{}={}".format(s, n), "{}".format(s, n, 9), "{!r}|{!s:>5}|{:>4}|{:.2f}|{:x}".format(s, S("q"), n, 1.5, 255), "{{}}{}{{".format(1))
print("{}|{}|{:spec}|{!r}".format(Obj(), I(3), Obj(), I(3)), "{:}{}".format("", ""), "no fields".format(1, k=2), "{!a}".format("é"))
print("{0}{1}{0}".format("a", "b"), "{x}{}".format(1, x=2), "{:{}}".format("a", 3), "{[0]}".format([5]), "{.real}".format(4))
errors(lambda: "{}{}".format(1), lambda: "}".format(1), lambda: "{!x}".format(1), lambda: "{:d}".format("x"),
       lambda: "{}{0}".format(1, 2), lambda: "{!rx}".format(1), lambda: "{:}}".format(1), lambda: "{}".format())
for k in range(100):
    if "{}-{:>3}-{!r}".format(k, k, str(k)) != "%s-%3d-'%s'" % (k, k, k):
        print("mismatch", k)

print("--- f-string parts with no spec")
x, f = 12, 2.5
print(f"{s}={n}", f"{x}{x}", f"{-x}|{2 ** 70}|{True}|{None}|{f}", f"{S('q')}|{I(9)}|{Obj()}", f"{s!r}{n!r}{S('z')!r}")
print(f"{s:>3}|{n:03}|{Obj():spec}|{x!s:>4}", f"{''}{''}" == "", f"{'é'}{'ü'}{x}", f"a{s}b{n}c{f}d", f"{[1]}{(2,)}{ {3: 4} }")
print(format(S("q")), format(I(9), ""), "{}|{:}|{!s}|{:>3}".format(S("q"), I(9), I(9), I(9)), format(True), f"{True:}")



print(f"{Fl(1.5)}|{Fl(1.5):.2f}|{C(1j)}|{C(1j):}", format(Fl(2.0)), "%s %r %.1f" % (Fl(2.0), Fl(2.0), Fl(2.0)))
total = ""
for k in range(200):
    total = f"{total}{k % 10}"
print(len(total), total[:30])

print("--- floats in fixed point and their shortest repr")
vals = [0.0, -0.0, 0.5, 1.5, 2.5, 0.125, 0.375, 2.675, 1.005, 0.045, 9.995, 0.0005, 1e-7, 4.5e-7, 123456789.125, 1e15 - 1,
        999999999999999.9, 1e15, 1e16, 4503599627370495.5, 9007199254740991.0, 9007199254740993.0, 1e22, 1e23, 5e-324,
        0.1, 0.2, 0.1 + 0.2, 1 / 3, 2 / 3, 3.14159, 100.0, 1e21, 1.7976931348623157e308, float("inf"), float("nan")]
rng = random.Random(42)
for _ in range(120):
    # (A power of ten is divided by, not raised to a negative power: under
    # `loup run` a float power is not exact; loup-notes.md #45.)
    r = rng.random()
    e = rng.randrange(-8, 17)
    vals.append(r * 10 ** e if e >= 0 else r / 10 ** -e)
    vals.append(rng.randrange(1, 10 ** 6) / 10 ** rng.randrange(0, 9))
for v in vals:
    print(repr(v), str(-v), f"{v:.0f} {v:.1f} {v:.2f} {v:.3f} {-v:.2f}", "%.3f|%f|%.2f%%" % (v, v, v), f"{v} {v:g} {v:.4g}")
for v in vals:
    if v == v and float(repr(v)) != v:
        print("repr does not read back:", repr(v))

print("--- float() of text")
texts = ["1.25", "-1.25", "+1.25", "0", "-0", ".5", "5.", "-.5", "1e5", "1E-5", "-1e+5", "1e309", "-1e309", "1e-400",
         "4.9e-324", "00012.500", "1_000.5", "1__0", " 1.5", "1.5\n", "１.５", "inf", "-Infinity", "nan", ".", "-", "",
         "e5", "1e", "1e+", "1.5.5", "0x10", "1,5", "--1", "9" * 40, "0." + "0" * 30 + "1", "0.30000000000000004"]
for t in texts:
    errors(lambda: float(t))
