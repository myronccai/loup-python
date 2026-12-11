# Calls of builtin functions and methods from compiled code: the frames
# that have an empty keyword dict to lend and those that do not (a
# generator resumed by a builtin), bool results, str.startswith and
# endswith, method names that the dispatch tables do not list, min and
# max of one list or tuple (of ints, which the VM reads in place, and of
# anything else), and str.split of ASCII and other text.

print("--- startswith and endswith")
s = "hello world"
print(s.startswith("hello"), s.startswith("world"), s.endswith("world"), s.endswith("hello"), s.startswith(""), s.endswith(""))
print(s.startswith(("x", "he")), s.endswith(("x", "y")), s.startswith("world", 6), s.endswith("hello", 0, 5), s.startswith("o", 4, 5))
print(s.startswith("hello", -11), s.startswith("", 20), s.endswith("", 5, 2), "".startswith(""), "".endswith("a"))
print(b"abc".startswith(b"ab"), bytearray(b"abc").endswith(b"bc"), b"abc".startswith((b"x", b"a")))
for call in (lambda: s.startswith(1), lambda: s.startswith(), lambda: s.endswith("a", 1, 2, 3), lambda: s.startswith(prefix="h"),
             lambda: s.startswith(("a", 1)), lambda: b"abc".startswith("a")):
    try:
        call()
    except TypeError as e:
        print("TypeError:", e)


class Text(str):
    def startswith(self, prefix):
        return "overridden " + prefix


print(Text("abc").startswith("a"), str.startswith(Text("abc"), "a"), Text("abc").endswith("c"))

print("--- bool results are the two bools")
a, b = 3, 4
results = [a < b, a > b, a == b, a != b, not a, not 0, isinstance(a, int), isinstance(a, str), s.startswith("h"), "x" in s, 1.5 < 2, "a" < "b"]
print(results, [type(r).__name__ for r in results[:3]])
print(all(r is True or r is False for r in results), (a < b) is True, (a > b) is False, (not a) is False, isinstance(a, int) is True)
print((a < b) + 1, int(a > b), str(a == b), repr(not a), {True: "t", False: "f"}[a < b], [10, 20][a < b])
nan = float("nan")
print(nan == nan, nan != nan, nan < 1, 1 < nan, (nan != nan) is True)


class Odd:
    def __lt__(self, other):
        return "not a bool"

    def __eq__(self, other):
        return 7


print(Odd() < 1, Odd() == 1, bool(Odd() == 1))

print("--- builtins called in every kind of frame")


def plain(v):
    return abs(v) + len(str(v)) + max(v, 2) + min(v, 2)


def gen(n):
    for i in range(n):
        yield abs(-i) + len(str(i)) + int(isinstance(i, int))


async def coro(v):
    return abs(v) + len(str(v))


def drive(c):
    try:
        c.send(None)
    except StopIteration as stop:
        return stop.value


print(plain(-5), plain(v=7), list(gen(4)), sum(gen(4)), max(gen(4)), sorted(gen(3), reverse=True), next(gen(2)), drive(coro(-12)))
print([abs(x) for x in (-1, 2)], {len(k) for k in ("a", "bb")}, list(map(abs, [-3, 4])), sorted(["bb", "a"], key=len))
g = gen(3)
print(next(g), [v for v in g], tuple(gen(2)), dict(zip("ab", gen(2))))


class Holder:
    def __init__(self, items):
        self.items = list(items)

    @property
    def size(self):
        return len(self.items)

    def firsts(self, n=1):
        return sorted(self.items)[:n]

    def __len__(self):
        return len(self.items) * 2

    def __repr__(self):
        return "Holder(%s)" % ", ".join(str(i) for i in self.items)


h = Holder(gen(3))
print(h.size, h.firsts(), h.firsts(n=2), len(h), h, repr(h).upper().lower().title())

print("--- methods the dispatch tables do not list, and unknown ones")
print("abc".zfill(5), "a b".partition(" "), [3, 1].copy(), {"a": 1}.fromkeys("xy", 0), (1, 2).count(1), {1, 2}.isdisjoint({3}), (5).bit_length(), b"ab".hex(), 1.5.is_integer())
for call in (lambda: "abc".nope(), lambda: [].nope(1), lambda: {}.nope(), lambda: (1).nope(), lambda: nope(1), lambda: abs(), lambda: abs(1, 2), lambda: len(x=1)):
    try:
        call()
    except (AttributeError, NameError, TypeError) as e:
        print(type(e).__name__ + ":", e)

print("--- keyword and unpacked calls of builtins")
print(sorted([3, 1, 2], reverse=True), max([1, 5, 2], key=lambda v: -v), int("ff", base=16), "a-b".split(sep="-", maxsplit=1), print("x", "y", sep="+", end="!\n"))
args = (2, 3)
kw = {"sep": "/"}
print(pow(*args), max(*args), divmod(*args), "{}-{}".format(*args), "{a}".format(**{"a": 1}))
print(*args, **kw)

print("--- min and max of one sequence")
cases = [[3, 1, 2], (5, 9, 9, 1), [-1], [2, 2], [True, 2], [1, 2.5], [0, False], (2**70, 1), [3, -2**63], [5, 1, 5]]
for c in cases:
    lo = min(c)
    hi = max(c)
    print(lo, hi, type(lo).__name__, type(hi).__name__)
first = [1000, 1000]
print(max(first) is first[0], min(first) is first[0])
for bad in ([], (), ["a", 1]):
    for fn in (min, max):
        try:
            print(fn(bad))
        except (TypeError, ValueError) as e:
            print(type(e).__name__ + ":", e)
print(max([1, 2], default=0), max([], default="none"), max([3, 1], key=lambda v: -v), min([[1], [0]]), max("abc"), min(range(3, 0, -1)))

print("--- str.split")
for s in ["a b  c", "  lead and trail  ", "", "   ", "tab\there", "nl\nx", "vt\x0bx", "caf\u00e9 x", "one", "x\u3000y"]:
    print(repr(s), s.split(), str.split(s), s.split(None), s.split(maxsplit=1), s.rsplit(), s.split(" "))
class S(str):
    pass
print(S("x y").split(), type(S("x y").split()[0]).__name__)
