# Dicts and sets of up to a few slots find their str and int keys by going
# over the slots, larger ones through an index made when they grow
# (PyDictIdx): lookups, stores, deletes and compactions on both sides of
# that size, and keys that are equal across kinds.


class Key(str):
    """A str subclass with its own hash, equal to the str it holds."""

    def __hash__(self):
        return hash(str(self))


class Num:
    """Hashes and compares as the int it holds."""

    def __init__(self, n):
        self.n = n

    def __hash__(self):
        return hash(self.n)

    def __eq__(self, other):
        return other == self.n


def show(d):
    print(len(d), list(d.items()))


# Growing one key at a time past the size where the index is made, with
# every key looked up again at each size.
for n in range(12):
    d = {}
    for i in range(n):
        d["k%d" % i] = i
        d[i] = "i%d" % i
    found = [d["k%d" % i] for i in range(n)] + [d[i] for i in range(n)]
    missing = ["k%d" % n in d, n in d, d.get("x"), d.get(-1, "none")]
    print(n, len(d), found == list(range(n)) + ["i%d" % i for i in range(n)], missing)

# Keys equal across kinds share one slot: True and 1 and 1.0, a Num.
d = {1: "one"}
d[True] = "true"
d[1.0] = "float"
show(d)
d = {"a": 1, "b": 2, 1: 3}
print(d[Num(1)], Num(1) in d, Num(2) in d)
d[Num(1)] = "num"
show(d)
for size in (2, 9):
    d = {str(i): i for i in range(size)}
    print(size, d[Key("1")], Key("1") in d, Key("x") in d)
    d[Key("1")] = "key"
    print(d["1"], type(list(d)[1]).__name__, len(d))

# Deletes: a key taken out and put back goes to the end, both when the
# dict is small and when it is not; many deletes compact the slots.
for size in (3, 6, 40):
    d = {i: i * i for i in range(size)}
    del d[1]
    d[1] = "back"
    print(size, list(d)[-1], d[1], 1 in d, len(d))
d = {}
for i in range(200):
    d["x%d" % i] = i
for i in range(0, 200, 3):
    del d["x%d" % i]
print(len(d), d["x1"], "x0" in d, "x3" in d, list(d)[:4])
for i in range(0, 200, 3):
    d["x%d" % i] = -i
print(len(d), d["x0"], d["x198"], list(d)[-2:])
while len(d) > 3:
    d.popitem()
print(d, d.get("x1"), "x199" in d)

# Shrinking back to a few keys after a compaction, then growing again.
d = {i: i for i in range(50)}
for i in range(47):
    del d[i]
show(d)
for i in range(100, 106):
    d[i] = i
print(len(d), d[47], d[105], 3 in d)

# clear(), copy(), update(), setdefault(), pop() and equality across sizes.
d = {i: i for i in range(10)}
d.clear()
d["a"] = 1
print(d, "a" in d, 0 in d)
small = {"a": 1, "b": 2}
big = {str(i): i for i in range(20)}
c = big.copy()
c.update(small)
print(len(c), c["a"], c["19"], c == big, small == {"b": 2, "a": 1})
print(small.setdefault("c", 3), small.setdefault("a", 9), small)
print(big.pop("5"), "5" in big, big.pop("5", "gone"))

# Sets use the same table.
s = set()
for i in range(10):
    s.add(i)
    s.add(str(i))
print(len(s), 9 in s, "9" in s, 10 in s, 1.0 in s, True in s)
for i in range(10):
    s.discard(i)
print(sorted(s), frozenset(range(6)) == frozenset({0, 1, 2, 3, 4, 5}))

# Keyword arguments, which arrive as a small dict.
def kw(**kwargs):
    return kwargs


print(kw(), kw(a=1), kw(**{"x": 1, "y": 2, "z": 3, "w": 4, "v": 5}))
print(dict(a=1, b=2, c=3, d=4, e=5, f=6, g=7, h=8, i=9)["i"])
