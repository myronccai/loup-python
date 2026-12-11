# sorted() and list.sort() with int keys and str keys compared as such, keys
# already in order, and the general comparison for every other key.
import random


def errors(*fns):
    for fn in fns:
        try:
            print("   ", repr(fn()))
        except Exception as e:
            print("   ", type(e).__name__ + ":", e)


class I(int):
    def __lt__(self, other):
        return int(self) > int(other)


class Rec:
    def __init__(self, k, tag):
        self.k = k
        self.tag = tag

    def __repr__(self):
        return f"{self.k}{self.tag}"


rng = random.Random(3)
words = ["pear", "fig", "apple", "kiwi", "plum", "date", "lime", "é", "Z", "", "ab", "a", "\U0001f600", "ß", "fig"]
print(sorted(words), sorted(words, reverse=True), sorted(words, key=len), sorted(words, key=len, reverse=True))
print(sorted(words, key=lambda w: w[::-1]), sorted(words, key=str.lower))
nums = [rng.randrange(-50, 50) for _ in range(40)]
print(sorted(nums), sorted(nums, reverse=True), sorted(nums, key=abs), sorted(nums, key=abs, reverse=True))
print(sorted(nums, key=lambda v: v % 7), sorted(nums, key=lambda v: -v), sorted([3, 1, 2], key=lambda v: 2 ** 70 - v))
recs = [Rec(rng.randrange(4), t) for t in "abcdefghijklmnop"]
print(sorted(recs, key=lambda r: r.k), sorted(recs, key=lambda r: r.k, reverse=True), sorted(recs, key=lambda r: str(r.k)))
print(sorted(recs, key=lambda r: (r.k, r.tag), reverse=True))
for n in (0, 1, 2, 3, 7, 8, 9, 16, 17, 100, 257):
    data = [rng.randrange(n + 1) for _ in range(n)]
    pairs = list(enumerate(data))
    a = sorted(pairs, key=lambda p: p[1])
    b = sorted(pairs, key=lambda p: p[1], reverse=True)
    c = sorted(data)
    d = sorted([str(x) for x in data])
    ok = all(a[i][1] < a[i + 1][1] or (a[i][1] == a[i + 1][1] and a[i][0] < a[i + 1][0]) for i in range(len(a) - 1))
    ok2 = all(b[i][1] > b[i + 1][1] or (b[i][1] == b[i + 1][1] and b[i][0] < b[i + 1][0]) for i in range(len(b) - 1))
    print(n, ok, ok2, c == sorted(data, key=lambda v: v), d == sorted(d, key=lambda s: s), c[:5], d[:3])
print(sorted(range(10)), sorted(range(10), reverse=True), sorted([5, 5, 5]), sorted([2, 1], reverse=True), sorted("cab"))
print(sorted([True, 2, False, 1]), sorted([1.5, 1, True, 0.5]), sorted([2 ** 70, 1, -2 ** 70]), sorted([I(1), I(3), I(2)]))
print(sorted([3, 1.0, 2]), sorted([(2, "b"), (1, "z"), (2, "a")]), sorted([[2], [1, 5]]), sorted({3: 1, 1: 2}))
nan = float("nan")
print(sorted([3.0, nan, 1.0]) [1:] == [1.0, 3.0] or "nan", len(sorted([nan, 2.0, 1.0])))
calls = []
print(sorted([4], key=lambda v: calls.append(v)), calls, sorted([], key=len), sorted([1], reverse=True))
errors(lambda: sorted([1, "a"]), lambda: sorted(["a", 1]), lambda: sorted([1, 2, None]), lambda: sorted([1, 2], key=lambda v: "x" if v == 1 else v),
       lambda: sorted([1, 2], key=lambda v: 1 / 0), lambda: sorted([1], key=1), lambda: sorted([1, 2], bad=1), lambda: sorted(),
       lambda: sorted([1], [2]))
l = [3, 1, 2]
l.sort()
m = ["b", "a"]
m.sort(reverse=True)
r = [Rec(1, "x"), Rec(0, "y"), Rec(1, "z")]
r.sort(key=lambda v: v.k)
print(l, m, r)
x = [3, 1, 2]


def evil(v):
    x.append(v)
    return v


errors(lambda: x.sort(key=evil))
print(x)
big = list(range(2000, 0, -1))
print(sorted(big)[:3], sorted(big, reverse=True)[:3], sorted(big) == list(range(1, 2001)), sorted(big, key=lambda v: v % 10)[:12])
