# random is CPython 3.15's random.py, unmodified, over the _random extension
# module (src/ext/randommod.loup) and _sha2 (src/ext/sha2.loup): the same
# sequences as CPython for int, float, str, bytes and bytearray seeds, and
# _random.Random's own behavior and errors.
import _random
import copy
import os
import random


def show(label, f, *args, **kwargs):
    try:
        result = f(*args, **kwargs)
        if isinstance(result, tuple) and len(result) > 10:
            result = (len(result), result[:3], result[-1])
        print(label, "->", repr(result))
    except Exception as e:
        print(label, "!!", type(e).__name__, e)


print("-- _random")
R = _random.Random
print(R.__name__, R.__module__, R.__doc__)
print(_random.__doc__)
print(sorted(n for n in dir(R) if not n.startswith("__")))
r = R(5)
print(r.random(), r.getrandbits(5), r.getrandbits(70), r.getrandbits(32), r.getrandbits(64))
show("getrandbits -1", r.getrandbits, -1)
show("getrandbits 0", r.getrandbits, 0)
show("getrandbits 1.5", r.getrandbits, 1.5)
show("getrandbits 2**70", r.getrandbits, 2**70)
show("getrandbits()", r.getrandbits)
show("getrandbits(k=3)", r.getrandbits, k=3)
for seed in [0, 1, -1, 2**32, 2**32 - 1, -(2**100) + 7, 2**64 + 5, 3.5, -2.5, 1e300,
             float("inf"), True, False, (1, 2)]:
    g = R(seed)
    print("seed", repr(seed), g.random(), g.getrandbits(40))


class I(int):
    def __abs__(self):
        return 99


print("int subclass", R(I(-5)).random() == R(5).random())
show("Random([1])", R, [1])
show("seed({})", r.seed, {})
show("Random(1, 2)", R, 1, 2)
show("Random(x=1)", R, x=1)
show("seed(n=1)", r.seed, n=1)
show("seed(1, 2)", r.seed, 1, 2)
show("random(1)", r.random, 1)
st = r.getstate()
print(len(st), type(st).__name__, st[-1], all(type(x) is int for x in st))
show("setstate(list)", r.setstate, list(st))
show("setstate(short)", r.setstate, st[:-1])
show("setstate(index 625)", r.setstate, st[:-1] + (625,))
show("setstate(index -1)", r.setstate, st[:-1] + (-1,))
show("setstate(index 624)", r.setstate, st[:-1] + (624,))
show("setstate(-1 word)", r.setstate, (-1,) + st[1:])
show("setstate(2**32 + 3 word)", r.setstate, (2**32 + 3,) + st[1:])
print(r.getstate()[0])
show("setstate(2**64 word)", r.setstate, (2**64,) + st[1:])
show("setstate(1.0 word)", r.setstate, (1.0,) + st[1:])
show("setstate(1.0 index)", r.setstate, st[:-1] + (1.0,))


class NoInit(R):
    def __init__(self, x):
        pass


g = NoInit(3)
print("no __init__", g.random(), g.getstate()[-1], g.getstate()[:3])
g.seed(3)
print("seeded", g.random())
r = R(12345)
print([r.getrandbits(k) for k in (1, 31, 32, 33, 63, 64, 65, 100)])
print(hex(R(7).getrandbits(3000))[-40:])
print(R(0).getstate()[:4], R(0).getstate()[-1])

print("-- random")
for seed in [0, 42, -7, 2**80 + 3, 3.25, "hello", b"hello", bytearray(b"hello"), "", "é中"]:
    g = random.Random(seed)
    print(repr(seed), g.random(), g.randint(1, 1000), g.getrandbits(70), g.randrange(0, 10**30, 7))
    print("  ", g.choice("abcdefg"), g.sample(range(100), 5), g.uniform(1, 2), g.gauss(0, 1))
    xs = list(range(20))
    g.shuffle(xs)
    print("  ", xs, g.choices("abc", k=5), g.choices("abc", weights=[1, 2, 3], k=4))
    print("  ", g.normalvariate(), g.expovariate(), g.triangular(), g.betavariate(2, 3))
    print("  ", g.gammavariate(0.5, 1), g.gammavariate(2, 1), g.lognormvariate(0, 1), g.vonmisesvariate(1, 2))
    print("  ", g.paretovariate(2), g.weibullvariate(1, 2), g.binomialvariate(10, 0.3), g.binomialvariate(1000, 0.4))
    print("  ", g.randbytes(9))
for seed in ["abc", b"abc"]:
    g = random.Random()
    g.seed(seed, version=1)
    print("version 1", g.random())
show("Random([1])", random.Random, [1])
g = random.Random(5)
st = g.getstate()
print(st[0], len(st[1]), st[2])
a = [g.random() for _ in range(3)]
g.setstate(st)
print(a == [g.random() for _ in range(3)])
show("setstate(version 9)", g.setstate, (9, st[1], None))
random.seed(12345)
print(random.random(), random.randint(0, 99), random.choice([1, 2, 3]))
print(random.Random.__mro__)
print(isinstance(random.SystemRandom().random(), float))
g = random.Random(9)
g3 = copy.deepcopy(g)
print(g3.random() == g.random())
sr = random.SystemRandom()
for k in (1 << 1000, -(1 << 1000)):
    show("SystemRandom.getrandbits", sr.getrandbits, k)
show("SystemRandom.randbytes(1.0)", sr.randbytes, 1.0)
show("SystemRandom.randbytes(2**70)", sr.randbytes, 2**70)
show("urandom(-2**70)", os.urandom, -2**70)
show("urandom(-1)", os.urandom, -1)
print(len(os.urandom(5)), len(sr.randbytes(3)), 0 <= sr.getrandbits(100) < 2**100)
