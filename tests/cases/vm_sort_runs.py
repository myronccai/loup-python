# The general sort (TypeMethods.sortOrderValues: keys that are not all
# ints, all strs or all floats) as CPython's list.sort runs it: runs in
# order or strictly descending found where they are, binary insertion to
# minrun, and merges under timsort's rules. Checked against CPython: the
# order, stability with reverse and with keys, comparisons counted where
# CPython's count is n - 1 (an input in order or reversed), and errors.
import random


class K:
    count = 0

    def __init__(self, v, tag=""):
        self.v = v
        self.tag = tag

    def __lt__(self, other):
        K.count += 1
        return self.v < other.v

    def __repr__(self):
        return "%s%s" % (self.v, self.tag)


def counted(items, **kw):
    K.count = 0
    out = sorted(items, **kw)
    return K.count, out


for n in (0, 1, 2, 3, 31, 32, 33, 63, 64, 65, 100, 129, 1000):
    up = [K(i) for i in range(n)]
    down = up[::-1]
    c1, s1 = counted(up)
    c2, s2 = counted(down)
    c3, s3 = counted(up, reverse=True)
    c4, s4 = counted(down, reverse=True)
    ok = [x.v for x in s1] == list(range(n)) and [x.v for x in s2] == list(range(n))
    ok = ok and [x.v for x in s3] == list(range(n))[::-1] and [x.v for x in s4] == list(range(n))[::-1]
    print(n, c1, c2, c3, c4, ok)

# Equal keys keep their order, forwards and reversed; a descending run
# with equal neighbours is not strictly descending, so it is not reversed.
rng = random.Random(7)
for size in (10, 70, 300):
    items = [K(rng.randrange(5), "abcdefghijklmnopqrstuvwxyz"[i % 26]) for i in range(size)]
    for rev in (False, True):
        got = sorted(items, reverse=rev)
        want = sorted(items, key=lambda k: k.v, reverse=rev)
        print(size, rev, [id(a) for a in got] == [id(a) for a in want], repr(got[:6]))
print(sorted([K(3, "a"), K(2, "b"), K(2, "c"), K(1, "d"), K(2, "e")]))
print(sorted([K(3, "a"), K(2, "b"), K(2, "c"), K(1, "d"), K(2, "e")], reverse=True))

# Tuples, mixed numbers, keys, list.sort, and runs of several shapes.
rows = [(i % 4, "r%03d" % ((i * 37) % 101)) for i in range(250)]
print(sorted(rows)[:5], sorted(rows, reverse=True)[:3], sorted(rows, key=lambda r: (r[1], -r[0]))[:3])
mixed = [3, 1.5, True, 2, 0.25, False, 7, 2.0, 1]
print(sorted(mixed), sorted(mixed, reverse=True))
shapes = []
for part in range(12):
    run = list(range(part * 10, part * 10 + rng.randrange(1, 40)))
    shapes.extend(run if part % 3 else run[::-1])
pairs = [(v % 50, i) for i, v in enumerate(shapes)]
print(sorted(pairs) == sorted(pairs, key=lambda p: p[0] * 10000 + p[1]), sorted(pairs)[:4], sorted(pairs)[-2:])
data = [(rng.random(), i) for i in range(500)]
lst = list(data)
lst.sort()
print(lst == sorted(data, key=lambda p: p[0]), lst[0][1], lst[-1][1])
lst.sort(key=lambda p: -p[1])
print(lst[:3] == [data[499], data[498], data[497]])
# Runs of 500, 100 and 600 keys, longer than minrun: the first two are
# merged before the third (merge_collapse's smaller neighbour), which the
# stack of runs must then keep.
runs3 = [(v, "a") for v in range(0, 1000, 2)] + [(v, "b") for v in range(1, 200, 2)] + [(v, "c") for v in range(3, 1203, 2)]
rank = {"a": 0, "b": 1, "c": 2}
got = sorted(runs3)
print(got == sorted(runs3, key=lambda p: p[0] * 4 + rank[p[1]]), got[:4], got[-2:], len(got))
kruns = [K(v // 4, "a") for v in range(0, 1000, 2)] + [K(v // 4, "b") for v in range(1, 200, 2)] + [K(v // 4, "c") for v in range(3, 1203, 2)]
kgot = sorted(kruns)
print([id(k) for k in kgot] == [id(k) for k in sorted(kruns, key=lambda k: k.v)], kgot[:6], kgot[-3:])
words = "pear apple fig banana kiwi apple date fig cherry".split()
print(sorted(words, key=len), sorted(words, key=lambda w: (len(w), w), reverse=True))

for bad in ([(1, "a"), (1, 2), (0, 0)], [K(1), 2, K(0)], [None, (1,), (0,)]):
    try:
        print(sorted(bad))
    except TypeError as e:
        print("TypeError", e)
