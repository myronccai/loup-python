# Int results the VM takes from its table of small values (0 to 1023), and
# `for` loops whose position is kept in a cursor object.

print("--- arithmetic across the table's ends")
for a in (-2, -1, 0, 1, 2, 1021, 1022, 1023, 1024, 1025):
    b = a + 1
    c = a - 1
    d = a * 2
    e = a % 7
    f = a // 3
    print(a, b, c, d, e, f, b - c, d - a - a)

x = 1023
x += 1
y = 1024
y -= 1
z = 512 * 2
w = 1023 * 1
print(x, y, z, w, x == z, y == w, x is not None)

print("--- values from the table stay values")
vals = [n + 0 for n in range(1020, 1028)]
print(vals, sum(vals), {v: v * 2 for v in vals}[1023])
total = 0
for i in range(2000):
    total += i % 1024
print(total, type(total).__name__, isinstance(1023 + 0, int), (1000 + 23).bit_length(), hash(1022 + 1))
print(repr(5 + 5), str(1000 + 23), f"{1020 + 3:>6}", 7 - 7 == False, 0 + 1 == True)

print("--- ranges")
print([i for i in range(5)], [i for i in range(5, 0, -1)], [i for i in range(0, 10, 3)], [i for i in range(3, 3)])
print([i for i in range(1020, 1027)], [i for i in range(1026, 1019, -2)], [i for i in range(-3, 3)])
r = range(4)
print([(a, b) for a in r for b in r if a < b])
big = range(2**62, 2**62 + 3)
print([v - 2**62 for v in big], list(range(2**70, 2**70 + 2)) == [2**70, 2**70 + 1])

print("--- break, continue, else")
for i in range(10):
    if i == 3:
        continue
    if i == 6:
        break
else:
    print("not reached")
print(i)
for i in range(3):
    pass
else:
    print("else", i)
for i in range(0):
    print("not reached")
else:
    print("empty else")

print("--- lists that change while they are looped over")
items = [1, 2, 3]
seen = []
for v in items:
    seen.append(v)
    if v < 3:
        items.append(v + 10)
print(seen, items)
items = list(range(8))
for v in items:
    if v % 2 == 0:
        items.remove(v)
print(items)
items = [1, 2, 3, 4]
for v in items:
    items.clear()
print(v, items)
outer = [[1, 2], [3], []]
print([v for inner in outer for v in inner], [len(inner) for inner in outer])

print("--- one iterable in loops inside each other")
ys = [1, 2, 3]
print([(a, b) for a in ys for b in ys])
count = 0
for a in ys:
    for b in ys:
        for c in range(2):
            count += 1
print(count)


print("--- loops paused in generators")


def pairs(n):
    for i in range(n):
        for j in [10, 20]:
            yield i + j


g = pairs(3)
print(next(g), next(g), next(g), list(g))
g1, g2 = pairs(2), pairs(2)
print([(a, b) for a, b in zip(g1, g2)])


def countdown(n):
    for i in range(n, 0, -1):
        got = yield i
        if got:
            return


c = countdown(1030)
print(next(c), next(c), c.send(None))
try:
    c.send(True)
except StopIteration:
    print("stopped")


print("--- loops left by an exception or a return")


def find(seq, want):
    for i in range(len(seq)):
        if seq[i] == want:
            return i
    return -1


print(find([5, 6, 7], 7), find([5, 6, 7], 8), find([], 1))
try:
    for i in range(5):
        for v in [1, 0]:
            1 // v
except ZeroDivisionError:
    print("caught at", i, v)
for i in range(2):
    try:
        for j in range(3):
            if j == 1:
                raise KeyError(j)
    except KeyError as e:
        print("KeyError", e, i, j)

print("--- iterators that are not lists or ranges")
print([v for v in (1, 2)], [k for k in {"a": 1}], [c for c in "ab"], [v for v in iter([1, 2])], [v for v in reversed(range(3))])
it = iter(range(5))
for v in it:
    if v == 1:
        break
print(list(it))


print("--- dict.get and list.append called on the objects themselves")
d = {"a": 1, 2: "two", None: 0, (1, 2): "pair"}
print(d.get("a"), d.get("b"), d.get("b", 5), d.get(2), d.get(2.0), d.get(None, "x"), d.get((1, 2)), d.get(True))
for call in (lambda: d.get(), lambda: d.get(1, 2, 3), lambda: d.get([]), lambda: d.get([], 1), lambda: [].append(), lambda: [].append(1, 2)):
    try:
        call()
    except TypeError as e:
        print("TypeError:", e)


class Key:
    def __init__(self, v):
        self.v = v

    def __hash__(self):
        return hash(self.v)

    def __eq__(self, other):
        return isinstance(other, Key) and self.v == other.v


class MyDict(dict):
    def get(self, key, default="mine"):
        return ("overridden", key, default)


class MyList(list):
    def append(self, v):
        super().append(v * 2)


kd = {Key(1): "one"}
print(kd.get(Key(1)), kd.get(Key(2), "none"), MyDict(a=1).get("a"), dict.get({"k": 3}, "k"))
lst = []
print(lst.append(1), lst.append([lst]) is None, len(lst), lst[0])
ml = MyList()
ml.append(4)
print(ml, frozenset([1]).__contains__(1), {1, 2}.__len__())
counts = {}
for word in "a b a c b a".split():
    counts[word] = counts.get(word, 0) + 1
print(counts)
get = d.get
append = lst.append
print(get("a"), append(3), lst[-1])
