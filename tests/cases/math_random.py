import math
import random
import sys

print(math.pi, math.e, math.tau, math.inf, -math.inf, math.isnan(math.nan))
print(math.sqrt(2), math.floor(-2.5), math.ceil(2.1), math.trunc(-2.7), math.fabs(-3))
print(math.factorial(20), math.factorial(30), math.gcd(48, 18), math.lcm(4, 6), math.comb(10, 3), math.perm(5, 2))
print(math.log(100, 10), math.log2(1024), math.log10(0.001), math.exp(1), math.log(math.e))
print(math.sin(0), math.cos(math.pi), math.tan(math.pi / 4), math.atan2(1, 1), math.degrees(math.pi), math.radians(180))
print(math.hypot(3, 4), math.isclose(0.1 + 0.2, 0.3), math.copysign(1, -0.0), math.fsum([0.1] * 10), math.prod([1, 2, 3, 4]))
print(math.isqrt(99), math.isfinite(1e308), math.isinf(1e309), math.modf(3.5), math.frexp(8.0), math.ldexp(0.5, 4))
print(math.pow(2, 0.5), 2 ** 0.5 == math.sqrt(2), math.floor(1e20), math.ceil(-0.5))
try:
    math.sqrt(-1)
except ValueError as e:
    print("ValueError:", e)
try:
    math.log(0)
except ValueError as e:
    print("ValueError:", e)
random.seed(42)
print(random.random(), random.random())
print(random.randint(1, 100), random.randrange(0, 50, 5), random.choice("abcdef"))
items = list(range(10))
random.shuffle(items)
print(items)
print(random.sample(range(100), 5), random.uniform(1, 2))
print(random.choices(["a", "b", "c"], k=5), random.getrandbits(64))
random.seed(12345)
print([random.randint(0, 9) for _ in range(20)])
state = random.getstate()
x = random.random()
random.setstate(state)
print(x == random.random())
rng = random.Random(7)
print(rng.random(), rng.randint(1, 6))
print(round(random.gauss(0, 1), 12) == round(random.gauss(0, 1), 12))
print(sys.maxsize, sys.version_info[0], type(sys.argv).__name__, sys.platform in ("darwin", "linux", "win32"))
print(sys.getrecursionlimit())
