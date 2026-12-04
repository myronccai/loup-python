# cmath: every function, special values and signed zeros, errors and the
# argument conversions (src/ext/cmath.loup, a port of cmathmodule.c).
# Results are shown to 12 significant places: under `loup run` libm.loup's
# fallbacks can differ from the C library in the last place. cmath_exact
# checks the native results bit for bit.
import cmath
import math

INF = math.inf
NAN = math.nan


def fmt(r):
    if isinstance(r, complex):
        return "(%.12g, %.12g)" % (r.real, r.imag)
    if isinstance(r, float):
        return "%.12g" % r
    if isinstance(r, tuple):
        return "(" + ", ".join(fmt(x) for x in r) + ")"
    return repr(r)


def show(label, f, *args):
    try:
        r = f(*args)
    except Exception as e:
        print(label, type(e).__name__, e)
        return
    print(label, fmt(r))


print(sorted(n for n in dir(cmath) if not n.startswith("_")))
print(repr(cmath.pi), repr(cmath.e), repr(cmath.tau), repr(cmath.inf), repr(cmath.infj))
print(repr(cmath.nan), repr(cmath.nanj), math.copysign(1.0, cmath.nan))
print(cmath.__doc__)
print(repr(cmath.sqrt), cmath.sqrt.__name__, type(cmath.sqrt).__name__)

# Ordinary values, signed zeros and tiny and huge arguments.
ARGS = [0.5 + 0.25j, -2 - 3j, 3.5 - 0.75j, complex(0.0, 0.0), complex(-0.0, 0.0),
        complex(0.0, -0.0), complex(-0.0, -0.0), 1e-320 + 1e-320j, 1e300 - 1e300j,
        complex(1.0, 0.0), complex(-1.0, -0.0), 2, -0.5]
NAMES = ["sqrt", "exp", "log", "log10", "sin", "cos", "tan", "asin", "acos", "atan",
         "sinh", "cosh", "tanh", "asinh", "acosh", "atanh"]
for name in NAMES:
    f = getattr(cmath, name)
    for z in ARGS:
        show(name + " " + repr(z), f, z)

# The special-value tables: every combination of the seven kinds of float.
KINDS = [-INF, -2.5, -0.0, 0.0, 2.5, INF, NAN]
for name in NAMES + ["rect"]:
    f = getattr(cmath, name)
    row = []
    for x in KINDS:
        for y in KINDS:
            try:
                r = f(x, y) if name == "rect" else f(complex(x, y))
                row.append(fmt(r))
            except (ValueError, OverflowError) as e:
                row.append(type(e).__name__)
    print(name, " ".join(row))

# Overflow and domain errors.
for name, z in [("exp", 1000), ("exp", complex(710, 1)), ("exp", -1000), ("exp", complex(1, INF)),
                ("cosh", 710), ("cosh", -1000), ("cosh", complex(710, 1)), ("sinh", 1000),
                ("sinh", complex(1, INF)), ("tanh", complex(1, INF)), ("atanh", 1), ("atanh", -1),
                ("atanh", complex(1, 1e-200)), ("atan", 1j), ("atan", -1j), ("log", 0),
                ("log10", -0.0), ("sqrt", -1), ("acos", 2), ("asin", complex(1e300, 1e300)),
                ("tan", complex(1e300, -1e300)), ("cos", complex(1e300, 1e300))]:
    show(name + " " + repr(z), getattr(cmath, name), z)

# log with a base.
for args in [(0, 2), (2, 1), (1, 0), (8, 2), (100, 10), (-1,), (1j, 1j), (0j, 0j), (INF, 2), (2, INF),
             (3 + 4j, 2 - 1j)]:
    show("log" + repr(args), cmath.log, *args)

# phase, polar, rect.
for z in [3 + 4j, -0.0, complex(-0.0, -0.0), complex(-1.0, 0.0), complex(-1.0, -0.0),
          complex(1, NAN), complex(INF, NAN), complex(1e308, 1.7e308), complex(-INF, INF)]:
    show("phase " + repr(z), cmath.phase, z)
    show("polar " + repr(z), cmath.polar, z)
for r, phi in [(1, INF), (0, INF), (INF, 0.0), (INF, -0.0), (-INF, 1), (NAN, 0), (2, -0.0),
               (-2, 0.0), (2, math.pi), (1.5, 0.25)]:
    show("rect " + repr((r, phi)), cmath.rect, r, phi)

# isfinite, isinf, isnan, isclose.
for z in [1 + 1j, complex(1, INF), complex(NAN, 1), complex(INF, NAN), 0, -0.0]:
    print("is", repr(z), cmath.isfinite(z), cmath.isinf(z), cmath.isnan(z))
print(cmath.isclose(1, 1 + 1e-10), cmath.isclose(1, 1.1), cmath.isclose(1j, 1.0000001j, rel_tol=1e-6))
print(cmath.isclose(0, 1e-12, abs_tol=1e-10), cmath.isclose(INF, INF), cmath.isclose(complex(INF, 1), complex(INF, 2)))
print(cmath.isclose(NAN, NAN), cmath.isclose(a=1, b=1.0), cmath.isclose(1e-300j, 0, abs_tol=1e-290))
for kw in [dict(rel_tol=-1), dict(abs_tol=-1), dict(rel_tol="x")]:
    show("isclose " + repr(kw), lambda: cmath.isclose(1, 1, **kw))


# Argument conversion: complex, __complex__, real numbers, __float__, __index__.
class C:
    def __complex__(self):
        return 3


class CR:
    def __complex__(self):
        return 3 + 4j


class F:
    def __float__(self):
        return "x"


class FR:
    def __float__(self):
        return 2.25


class I:
    def __index__(self):
        return 5


class IB:
    def __index__(self):
        return 10 ** 400


class FF(float):
    pass


class II(int):
    pass


class Both:
    def __complex__(self):
        return 1j

    def __float__(self):
        return 9.0


class N:
    pass


for a in ["x", None, C(), CR(), F(), FR(), I(), IB(), 10 ** 400, 10 ** 20, N(), [1], FF(2.5), II(9),
          Both(), True, -0.0, 4]:
    show("sqrt " + type(a).__name__, cmath.sqrt, a)
for a in ["x", CR(), FR(), I(), 1j, FF(1.5), II(2), True]:
    show("rect " + type(a).__name__, cmath.rect, a, 0.5)
show("log base", cmath.log, 2, "x")
show("phase", cmath.phase, "x")
