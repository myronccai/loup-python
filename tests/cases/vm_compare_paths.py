# Comparisons in tests and expressions: chains, `and`, fused int paths,
# `in` of lists and tuples, and everything they fall back on.
log = []


def v(x, tag):
    log.append(tag)
    return x


class R:
    def __init__(self, x):
        self.x = x

    def __lt__(self, o):
        log.append("lt")
        return R(self.x < (o.x if isinstance(o, R) else o))

    def __le__(self, o):
        log.append("le")
        return "yes" if self.x <= (o.x if isinstance(o, R) else o) else ""

    def __gt__(self, o):
        log.append("gt")
        return NotImplemented

    def __bool__(self):
        log.append("bool")
        return self.x


def classify(a, b, c):
    out = []
    if a < b < c:
        out.append("lt")
    if a <= b <= c:
        out.append("le")
    if a < b and b < c:
        out.append("and")
    if 0 <= b < 10:
        out.append("range")
    if a == b == c:
        out.append("eq")
    if a != b != c:
        out.append("ne")
    if a < b > c:
        out.append("peak")
    if b > 0:
        out.append("pos")
    if 0 < b:
        out.append("pos2")
    if len(out) > 2:
        out.append("many")
    out.append("t" if a < b < c else "f")
    out.append(a < b < c)
    out.append(a <= b <= c <= 100)
    return out


for args in [(1, 2, 3), (3, 2, 1), (2, 2, 2), (0, 5, 5), (-1, 0, 1), (1, 20, 3), (True, 2, 3), (1, 2.5, 3),
             (2 ** 70, 2 ** 71, 2 ** 72), (1.5, 2, 2.5)]:
    print(args, classify(*args))

for args in [(1, None, 3), (1, "x", 3), ("a", "b", "c")]:
    try:
        print(classify(*args))
    except TypeError as e:
        print("TypeError", e)

log.clear()
if v(1, "a") < v(2, "b") < v(3, "c") < v(0, "d") < v(9, "e"):
    print("never")
print(log)
log.clear()
x = v(1, "a") < v(2, "b") < v(3, "c")
print(x, log)
log.clear()
if R(1) < R(2) < R(3):
    print("R chain true")
print(log)
log.clear()
if R(1) <= 2 <= 3:
    print("R le chain")
print(log)
log.clear()
print(repr(R(1) <= 2 <= 3), repr(R(5) <= 2 <= 3), log)
log.clear()
try:
    if R(5) > R(1):
        print("gt")
except TypeError as e:
    print("TypeError", e)
if 1 < (y := 5) < 10:
    print("walrus", y)
if 0 < (z := 3) and z < 4:
    print("walrus and", z)
n = 0
while 0 <= n < 5 and n != 3:
    n += 1
print("while", n)
xs = [i for i in range(-3, 15) if 0 <= i < 10 if i % 2 == 0]
print(xs)
print([1 if 0 < i < 3 else 0 for i in range(5)])
a = [1, 2]
print(1 in a in [a], 1 < 2 in a, a is a is not None, 3 not in a < [5])
if 1 in a in [a]:
    print("in chain")
print((lambda q: 0 <= q <= 9)(5), (lambda q: 0 <= q <= 9)(12))
k = 7
print(k > 3, 3 < k, k >= 7, 7 <= k, k == 7, 7 == k, k != 8, -1 < k)
print(0 < 2 ** 64, 2 ** 64 > 0, -(2 ** 64) < 0)
big = 2 ** 64
if 0 < big:
    print("big pos")
if big > 0:
    print("big pos2")
f = 0.5
if 0 < f < 1:
    print("float in range")
b = True
if 0 < b:
    print("bool vs int")


# `in` of a list or tuple (the runtime compares an int with ints and a str
# with strs itself, skips items that cannot be equal, and asks __eq__ for
# everything else): each against CPython. (A new NaN is not left out: a
# float has no identity of its own here, deviation of the float model.)

calls = []


class Eq:
    def __init__(self, tag, answer):
        self.tag = tag
        self.answer = answer

    def __eq__(self, other):
        calls.append((self.tag, other))
        return self.answer

    __hash__ = object.__hash__


class MyInt(int):
    pass


class MyStr(str):
    pass


class EqInt(int):
    def __eq__(self, other):
        calls.append(("EqInt", other))
        return True

    __hash__ = int.__hash__


def kinds():
    out = []
    ints = [1, 2, 3, 1000, 2 ** 70]
    out.append([x in ints for x in (1, 3, 4, 1000, 1001, 2 ** 70, -1)])
    out.append([x not in ints for x in (1, 4)])
    mixed = ["1", 1.0, True, None, (1,), b"1"]
    out.append([x in mixed for x in (1, 0, "1", "1.0", 2)])
    out.append([1 in [True], 0 in [False], True in [1], 2 in [2.0], 2.5 in [2]])
    out.append([5 in [MyInt(5)], MyInt(5) in [5], "a" in [MyStr("a")], MyStr("a") in ["a"]])
    out.append([2 ** 70 in [2 ** 70 + 0], 1 in [2 ** 70, 1]])
    strs = ("alpha", "beta", "", "gamma")
    out.append([s in strs for s in ("beta", "", "delta", "Alpha")])
    out.append(["a" in [], 1 in (), "x" in ("x",), 1 in (1,)])
    return out


def custom_eq():
    del calls[:]
    out = []
    yes = Eq("yes", True)
    no = Eq("no", False)
    out.append(3 in [1, no, 3])
    out.append(3 in [no, yes, 3])
    out.append("s" in ["t", no, yes])
    out.append(4 in (1, 2, EqInt(9)))
    out.append(yes in [1, 2])
    out.append(no in [1, no])
    out.append(list(calls))
    return out


def identity_and_nan():
    nan = float("nan")
    out = [nan in [nan], nan in (1, nan)]

    class Never:
        def __eq__(self, other):
            return False

        __hash__ = object.__hash__

    n = Never()
    out.append(n in [n])
    out.append(n in [Never()])
    return out


def mutated():
    items = [1, 2, 3]

    class Shrinker:
        def __eq__(self, other):
            if len(items) > 1:
                items.pop()
            return False

        __hash__ = object.__hash__

    out = [Shrinker() in items, items]
    items2 = [Eq("a", False), 5]
    out.append(5 in items2)
    return out


def loops():
    words = ["the", "quick", "brown", "fox"]
    hits = 0
    for w in ["fox", "dog", "the", "cat"] * 3:
        if w in words:
            hits += 1
    nums = list(range(50))
    total = 0
    for i in range(0, 100, 7):
        if i in nums:
            total += i
    return [hits, total]


print("kinds", kinds())
print("custom eq", custom_eq())
print("identity and nan", identity_and_nan())
print("mutated", mutated())
print("loops", loops())
