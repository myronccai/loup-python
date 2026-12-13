# The fast paths for hashing objects and classes, tuple dict keys, small
# lists and tuples, re's finditer, and float parsing and formatting: each
# against what the general code gives.
import random
import re
import struct

# --- object and class hashes: id() >> 4, as CPython's _Py_HashPointer
class K:
    pass


class M(type):
    def __hash__(cls):
        return 42


class W(metaclass=M):
    pass


k = K()
print("class", hash(K) == object.__hash__(K) == type.__hash__(K), hash(K) == id(K) >> 4)
print("instance", hash(k) == object.__hash__(k), hash(k) == id(k) >> 4)
print("metaclass __hash__", hash(W))
objs = [object() for _ in range(64)]
print("distinct object hashes", len({hash(o) for o in objs}))

# --- tuple and class dict keys
d = {K: 1, str: 2, int: 3, (str, "a", 0): 4, (K, 1): 5, (1, 2): 6, (-1, 5000): 7, (1023, 1024): 8}
print("keys", d[K], d[str], d[int], d[(str, "a", 0)], d[(K, 1)], d[(1, 2)], d[(-1, 5000)], d[(1023, 1024)])
d[(1.0, 2)] = 60
d[(True, 2.0)] = 61
print("equal keys", d[(1, 2)], len(d))
print("nested", {(1,): 1}[(True,)], {(0, 0, 0): 1}[(False, 0.0, 0)], {(1, (2, 3)): 5}[(1, (2.0, 3))])
grid = {(i, j): i * j for i in range(12) for j in range(12)}
print("grid", sum(grid[(i, j)] for i in range(12) for j in range(12)), (11, 11) in grid, (12, 0) in grid)
s = {(i, j) for i in range(3) for j in range(3)}
print("set", sorted(s) == [(i, j) for i in range(3) for j in range(3)], (2, 2) in s, (2, 3) in s)
cache = {}
for flags in (0, 2, 0):
    key = (type("p"), "p", flags)
    cache[key] = cache.get(key, 0) + 1
print("cache", sorted(cache.values()))

# --- small lists and tuples
print("divmod", divmod(7, 2), divmod(-7, 2), divmod(7.5, 2), divmod(2 ** 70, 3))
print("tuple", tuple([1, 2, 3, 4, 5, 6, 7, 8, 9, 10]), tuple(range(3)), list((1, 2)), [], ())
print("pairs", list({"a": 1, "b": 2}.items()), list(enumerate("ab")), list(zip("ab", "cd")))
print("frexp", (0.5).as_integer_ratio(), (3.25).as_integer_ratio())

# --- finditer: Match objects from one native call, or the generator
p = re.compile(r"(\w)(\d)?")
print("finditer", [m.group(0, 1, 2) for m in p.finditer("a1 b c3 dd")])
print("bounds", [m.span() for m in p.finditer("a1 b c3 dd", 2, 7)])
print("empty matches", [m.span() for m in re.finditer(r"x*", "axxb")])
print("bytes", [m.group() for m in re.finditer(rb"\w+", b"ab cd")])


class S(str):
    pass


print("str subclass", [m.group() for m in re.finditer(r"\w+", S("ab cd"))])
it = re.finditer(r"\d", "1a2")
print("iterator", next(it).group(), next(it).group(), list(it))
print("pos", [m.pos for m in re.compile(r"a").finditer("aaa", -5)], [m.endpos for m in re.compile(r"a").finditer("aaa", 0, 99)])
print("pos > endpos", list(re.compile(r"a").finditer("aaa", 2, 1)))

# --- float(str)
texts = ["0", "-0", "+0", "0.0", "-0.0", "1e400", "-1e400", "1e-400", "4.9e-324", "2.4703282292062327e-324",
         "2.4703282292062328e-324", "1.7976931348623157e308", "1.7976931348623159e308", "0.1",
         "9007199254740993", "123456789012345678901234567890", "1.", ".5", "-.5", "+1.5e+3", "1E5", "00012.500",
         "0e999999", "2.2250738585072011e-308", " 1.5 ", "1_000.5", "inf", "-Infinity", "nan"]
print("float(str)", [repr(float(t)) for t in texts])
r = random.Random(7)
acc = 0
for _ in range(500):
    t = "%d.%de%d" % (r.randrange(1000), r.randrange(10 ** 17), r.randrange(-330, 330))
    acc = (acc * 1000003 + hash(float(t))) % (1 << 61)
print("float(str) sum", acc)

# --- float repr
vals = [0.1, 0.2, 0.3, 1.0, -1.0, 10.0, 100.0, 1e15, 1e16, 1e-4, 1e-5, 0.00012, 9.999e-5, 123456789012345.6,
        1234567890123456.7, -2.5, 3.14159, 1234.5678, 9007199254740991.0, 9007199254740992.0, 4503599627370495.5,
        0.30000000000000004, 1 / 3, 1e22, 1e23, 5e-324, 1.7976931348623157e308, 0.012, 0.0012, 1.0000000000000002,
        0.9999999999999999, 99.99, 1e-4 * 3]
print("repr", [repr(v) for v in vals])
acc = 0
for _ in range(400):
    v = r.randrange(1, 10 ** r.randrange(1, 17)) / 10 ** r.randrange(0, 19)
    w = struct.unpack("<d", struct.pack("<Q", r.getrandbits(63)))[0]
    for t in (repr(v), repr(-v), str(w)):
        for ch in t:
            acc = (acc * 131 + ord(ch)) % (1 << 61)
print("repr sum", acc)

# --- fixed-point formatting, float hashes and exact parts
vals = [0.0, -0.0, 0.5, 1.5, 2.5, 0.125, 0.0005, 0.0015, 0.005, 0.015, 1e-10, 5e-324, 999.9995, 0.9995, 1e14,
        999999999999999.9, 1e15, 123.456, -123.456, 2.675, 1.005]
print("fixed", [f"{v:.2f}" for v in vals], ["%.3f" % v for v in vals], [f"{v:.0f}" for v in vals])
print("hex", [v.hex() for v in vals[:12]], [hash(v) for v in vals[:12]])
acc = 0
for _ in range(300):
    v = r.uniform(-1e6, 1e6)
    for t in (f"{v:.1f}", "%.3f" % v, v.hex(), str(hash(v)), str(v.as_integer_ratio())):
        for ch in t:
            acc = (acc * 131 + ord(ch)) % (1 << 61)
print("fixed sum", acc)
