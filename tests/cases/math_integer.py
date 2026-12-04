# math.integer (CPython 3.15's _math_integer): comb, factorial, gcd, isqrt,
# lcm and perm, the same function objects as math's; and the other math
# functions new in 3.15 (fma, fmax, fmin, isnormal, issubnormal, signbit).
import math
import sys

print(hasattr(math, "integer"), "math.integer" in sys.modules)
import math.integer as mi
print(mi.__name__, mi.__doc__)
print(sorted(n for n in dir(mi) if not n.startswith("__")))
import _math_integer
print(_math_integer is mi, sys.modules["math.integer"] is mi)
print(all(getattr(math, n) is getattr(mi, n) for n in ("comb", "factorial", "gcd", "isqrt", "lcm", "perm")))
print(mi.gcd, mi.gcd.__module__, mi.isqrt.__qualname__, mi.isqrt.__name__)
print(math.sqrt.__module__, math.sqrt.__qualname__, len.__module__, len.__qualname__)
from math.integer import gcd, lcm
print(gcd(12, 18), gcd(), gcd(-4, 6, 10), lcm(4, 6), lcm(), lcm(0, 5), gcd(2**100, 2**60 * 3))
print(mi.factorial(0), mi.factorial(20), mi.factorial(30), len(str(mi.factorial(500))))
print([mi.isqrt(n) for n in (0, 1, 3, 4, 15, 16, 2**62, 2**63 - 1, 10**30, 3**99)])
print(mi.isqrt(10**200) == 10**100, mi.isqrt(10**200 - 1) == 10**100 - 1, mi.isqrt(True))
print([mi.comb(10, k) for k in range(12)], mi.comb(100, 50), mi.comb(2**70, 2), mi.comb(2**70, 2**70 - 1))
print([mi.perm(6, k) for k in range(8)], mi.perm(5), mi.perm(5, None), mi.perm(2**70, 2))


class Index:
    def __init__(self, v):
        self.v = v

    def __index__(self):
        return self.v


class BadInt(int):
    def __mul__(self, other):
        return 42

    __rmul__ = __add__ = __radd__ = __sub__ = __floordiv__ = __mul__


print(mi.comb(Index(6), Index(2)), mi.perm(BadInt(6), BadInt(2)), mi.factorial(BadInt(5)), mi.isqrt(BadInt(10**20)))
print(type(mi.comb(BadInt(5), BadInt(1))).__name__, type(mi.isqrt(Index(10))).__name__)
for f, args in [(mi.comb, (-1, 1)), (mi.comb, (1, -1)), (mi.comb, (2**100, 2**99)), (mi.perm, (2**100, 2**100)),
                (mi.perm, (-1,)), (mi.perm, (1, -1)), (mi.perm, ()), (mi.perm, (1, 2, 3)), (mi.comb, (1,)),
                (mi.comb, ()), (mi.factorial, (10**100,)), (mi.factorial, (-10**100,)), (mi.factorial, (1.0,)),
                (mi.factorial, ("5",)), (mi.isqrt, (-1,)), (mi.isqrt, (-10**100,)), (mi.isqrt, (3.5,)),
                (mi.factorial, ()), (mi.isqrt, (1, 2)), (mi.comb, (1.5, 1)), (mi.perm, (5, 2**100)),
                (mi.comb, (5, 2**100)), (mi.gcd, (1.5,)), (mi.lcm, ("a", 1))]:
    try:
        print(f.__name__, len(args), "->", f(*args))
    except Exception as e:
        print(f.__name__, len(args), "!!", type(e).__name__, e)
try:
    mi.comb(n=1, k=2)
except TypeError as e:
    print("TypeError", e)

print("-- math 3.15")
print(math.fmax(-0.0, 0.0), math.fmax(0.0, -0.0), math.fmin(-0.0, 0.0), math.fmin(0.0, -0.0))
print(math.fmax(float("nan"), 1), math.fmin(1, float("nan")), math.fmax(2, 3), math.fmin(2, 3.5), math.fmax(float("nan"), float("nan")))
print(math.isnormal(1.0), math.isnormal(0.0), math.isnormal(5e-324), math.isnormal(float("inf")), math.isnormal(2.2250738585072014e-308))
print(math.issubnormal(5e-324), math.issubnormal(0.0), math.issubnormal(2.2250738585072009e-308), math.issubnormal(float("nan")))
print(math.signbit(-0.0), math.signbit(0.0), math.signbit(-3), math.signbit(float("-inf")), math.signbit(True))
print(math.fma(2, 3, 4), math.fma(0.1, 10, -1), math.fma(1e200, 1e-200, 1))
for args in [(float("inf"), 0, 1), (1e308, 10, 0), (float("inf"), 1, float("-inf")), ("x", 1, 1), (float("nan"), 1, 1),
             (float("inf"), 2, 1)]:
    try:
        print("fma", args, math.fma(*args))
    except Exception as e:
        print("fma", args, type(e).__name__, e)
for f, args in [(math.fmax, (1,)), (math.isnormal, ("x",)), (math.signbit, ()), (math.fma, (1, 2)),
                (math.fmax, (1, 2, 3)), (math.fmin, ("a", 1)), (math.fmax, (10**400, 1))]:
    try:
        print(f.__name__, f(*args))
    except Exception as e:
        print(f.__name__, type(e).__name__, e)
print(sorted(n for n in dir(math) if not n.startswith("_")))

print("-- argument conversion and special values")


class F:
    def __float__(self):
        return 8.0


class I:
    def __index__(self):
        return 8


class BigI:
    def __index__(self):
        return 10**400


class Fl(float):
    pass


class In(int):
    pass


for f in (math.sqrt, math.exp, math.log, math.log2, math.log10, math.floor, math.ceil, math.trunc, math.isfinite,
          math.frexp, math.modf, math.cbrt, math.fabs):
    row = []
    for a in (F(), I(), Fl(8.0), In(8), BigI(), 10**400, -0.0, True):
        try:
            row.append(repr(f(a))[:30])
        except Exception as e:
            row.append(type(e).__name__)
    print(f.__name__, row)
print(math.log(10**400), math.log2(2**3000 + 1), math.log10(10**500), math.log(BigI(), 10))
print([math.ldexp(1.5, e) for e in (-1074, -1075, -1080, 3, 1023)], math.ldexp(6993274598585239, -1126), math.ldexp(-0.0, 2**80))
for args in [(1.0, 1024), (1.0, 2**80), (1.0, 1.5), (1.0, I())]:
    try:
        print("ldexp", math.ldexp(*args))
    except Exception as e:
        print("ldexp", type(e).__name__, e)
s = 5e-324
print([math.nextafter(a, b) for a, b in [(-s, 0.0), (s, -0.0), (1.0, 2.0), (float("inf"), 0.0)]])
print([math.nextafter(a, b, steps=k) for a, b, k in [(-s, 0.0, 1), (-2 * s, 3 * s, 3), (1.0, 0.0, 2), (float("inf"), 0.0, 2), (1.0, 2.0, 2**70)]])
inf = float("inf")
print([math.pow(x, y) for x, y in [(0.0, -inf), (-inf, -1.0), (-inf, -3.0), (-inf, 2.5), (inf, -2.0), (0.5, -inf), (-1.0, inf), (2.0, -inf)]])
for args in [(0.0, -1.0), (-1.0, 0.5), (1e300, 2.0)]:
    try:
        print("pow", math.pow(*args))
    except Exception as e:
        print("pow", type(e).__name__, e)
print(math.hypot(1e-320, 1e-320), math.hypot(3, 4, 12), math.hypot(1.5, 2.25, 3.125, 1e-300), math.dist((1, 2, 3), (4.5, -6, 7.25)))
print(float(10**300).hex(), float(2**63 + 1025).hex(), -7.5 + 2**92, math.sumprod((-5, 2**31), (1.5, 2**61)))
for f in (math.sqrt, math.hypot, math.gcd):
    try:
        f(1, x=2)
    except TypeError as e:
        print(e)

print("-- int / int, correctly rounded (statistics and fractions rely on it)")
for a, b in [(1, 2**1074), (3, 2**1075), (2**1074 * 3 + 1, 2**1074), (10**400 // 3, 10**399), (2**2000, 2**3070),
             (2**53 + 1, 1), (2**53 + 3, 2), (-(2**60) - 1, 7), (0, -5), (0, 2**100), (2**1024 - 2**970 - 1, 1),
             (2**64 - 1, 2**64 + 1), (-7, 10**30), (2**1076 - 1, 2**2150), (7, 2**1076), (1, 3 * 2**1073)]:
    print((a / b).hex(), end=" ")
print()
for a, b in [(2**1024 - 2**970, 1), (2**1100, 3), (1, 0), (10**400, 0)]:
    try:
        print(a / b)
    except (OverflowError, ZeroDivisionError) as e:
        print(type(e).__name__, e)
x = 10**30
x /= 7
print(x, sum(1 / k for k in range(1, 200)), (10**25 + 1) / 3, -(10**25) / 7)

print("-- sumprod as CPython's (int path, triple-length float path)")
print(math.sumprod([0.1] * 10, [1] * 10), math.sumprod([1, 2**62, 2**62], [3, 2, 2]), math.sumprod([1.5, True, 2], [2, 2.5, 3]))
print(math.sumprod([1e308, -1e308, 3.0], [10.0, 10.0, 1.0]))
for f in (lambda: math.sumprod([2**1100, 1.5], [1, 2.0]), lambda: 2**1100 + 3.0, lambda: 1.5 / 2**1100, lambda: (2**1100) ** -1):
    try:
        print(f())
    except OverflowError as e:
        print("OverflowError", e)
big = 2.0 ** -512 * 1.7976931348623157e308
print(math.sumprod((big, math.sqrt(big * big)), (big, -math.sqrt(big * big))))
for args in [([1, 2], [1]), ([], [1]), (1, [2])]:
    try:
        print(math.sumprod(*args))
    except (ValueError, TypeError) as e:
        print(type(e).__name__, e)

print("-- ordered comparisons with a NaN are false")
nan = float("nan")
print(nan > 0, nan >= 0, nan < 0, nan <= 0, nan == 0, nan != 0, 0 > nan, 0 >= nan, nan > 1.0, nan >= nan, 2**80 > nan, nan > 2**80, nan >= True)
print(max(1, nan), min(nan, 1), max(nan, 1))
