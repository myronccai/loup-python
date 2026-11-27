from collections import deque, defaultdict, Counter, OrderedDict, ChainMap, namedtuple
import functools
import itertools
import operator
import heapq
import bisect

d = deque([1, 2, 3], maxlen=4)
d.append(4)
d.append(5)
d.appendleft(0)
print(d, len(d), d[0], d[-1], list(reversed(d)))
d.rotate(1)
print(d, d.popleft(), d.pop(), d)
print(deque(), deque("ab") + deque("c"), 3 in deque([3]))

dd = defaultdict(list)
dd["a"].append(1)
dd["b"]
print(dd, dict(dd), isinstance(dd, dict))
di = defaultdict(int)
for ch in "mississippi":
    di[ch] += 1
print(sorted(di.items()))

c = Counter("abracadabra")
print(c, c.most_common(2), c["z"], c.total())
c.update("aaz")
print(c["a"], sorted(c.elements())[:5])
print(Counter(a=3, b=1) - Counter(a=1, b=2), Counter(a=1) + Counter(a=2, b=1))
print(Counter(), Counter({"x": 2}) | Counter({"x": 5}), Counter("ab") & Counter("bc"))

od = OrderedDict()
od["x"] = 1
od["y"] = 2
od["z"] = 3
od.move_to_end("x")
print(od, od.popitem(), od.popitem(last=False), od)
od["y"] = 5
od.move_to_end("y", last=False)
print(OrderedDict(), list(od))

cm = ChainMap({"a": 1}, {"a": 2, "b": 3})
print(cm["a"], cm["b"], len(cm), sorted(cm), cm.get("q", 0), "b" in cm)
cm["c"] = 9
print(cm.maps[0], cm.new_child({"a": 0})["a"], cm.parents)

Point = namedtuple("Point", "x y")
p = Point(1, y=2)
print(p, p.x + p.y, p[0], p._asdict(), p._replace(x=7), Point._fields, Point._make([3, 4]))
x, y = p
print(x, y, isinstance(p, tuple), p == (1, 2), len(p), hash(p) == hash((1, 2)))
P3 = namedtuple("P3", ["a", "b", "c"], defaults=[0])
print(P3(1, 2), P3._field_defaults)
try:
    Point(1)
except TypeError as e:
    print("TypeError:", e)
try:
    namedtuple("Bad", "a a")
except ValueError as e:
    print("ValueError:", e)

print(functools.reduce(operator.add, [1, 2, 3, 4]), functools.reduce(lambda a, b: a * b, [], 1))
p2 = functools.partial(int, base=2)
print(p2("1010"), p2, functools.partial(p2, "11")())


@functools.lru_cache(maxsize=None)
def fib(n):
    return n if n < 2 else fib(n - 1) + fib(n - 2)


print(fib(30), fib.cache_info())


@functools.cache
def sq(n):
    return n * n


print(sq(4), sq(4), sq.cache_info().hits)


def deco(f):
    @functools.wraps(f)
    def inner(*a):
        return f(*a)
    return inner


@deco
def documented():
    """Doc here."""
    return 1


print(documented.__name__, documented.__doc__, documented.__wrapped__.__name__)
print(sorted([3, 1, 2], key=functools.cmp_to_key(lambda a, b: b - a)))


@functools.total_ordering
class V:
    def __init__(self, v):
        self.v = v

    def __eq__(self, o):
        return self.v == o.v

    def __lt__(self, o):
        return self.v < o.v


print(V(1) <= V(2), V(3) >= V(2), V(1) > V(2))


class Circle:
    def __init__(self, r):
        self.r = r

    @functools.cached_property
    def area(self):
        print("computing area")
        return self.r * self.r * 3


ci = Circle(2)
print(ci.area, ci.area, "area" in vars(ci))


@functools.singledispatch
def show(x):
    return "obj"


@show.register(int)
def _(x):
    return "int"


@show.register
def _(x: list):
    return "list"


print(show(1), show([]), show("s"), show(True))

print(list(itertools.islice(itertools.count(5, 2), 4)), list(itertools.islice("abcdefg", 1, 6, 2)))
print(list(itertools.islice(itertools.cycle("ab"), 5)), list(itertools.repeat(7, 3)))
print(list(itertools.accumulate([1, 2, 3, 4])), list(itertools.accumulate([1, 2, 3], operator.mul, initial=10)))
print(list(itertools.chain("ab", [1])), list(itertools.chain.from_iterable(["xy", "z"])))
print(list(itertools.compress("abcd", [1, 0, 1, 0])), list(itertools.dropwhile(lambda v: v < 3, [1, 4, 1])))
print(list(itertools.takewhile(lambda v: v < 3, [1, 2, 5, 1])), list(itertools.filterfalse(None, [0, 1, 2])))
print([(k, list(g)) for k, g in itertools.groupby("aaabccdd")])
print([(k, len(list(g))) for k, g in itertools.groupby([1, 3, 2, 4, 5], key=lambda v: v % 2)])
print(list(itertools.pairwise("abcd")), list(itertools.starmap(pow, [(2, 3), (3, 2)])))
a, b = itertools.tee([1, 2, 3])
print(list(a), list(b))
print(list(itertools.zip_longest("ab", "xyz", fillvalue="-")), list(itertools.batched(range(7), 3)))
print(list(itertools.product("ab", repeat=2)), len(list(itertools.product(range(3), range(4)))))
print(list(itertools.permutations([1, 2, 3], 2)), len(list(itertools.permutations(range(4)))))
print(list(itertools.combinations("abcd", 2)), list(itertools.combinations_with_replacement("ab", 2)))

h = []
for v in [5, 1, 8, 3, 9, 2]:
    heapq.heappush(h, v)
print(h, heapq.heappop(h), h)
data = [9, 4, 7, 1, 8]
heapq.heapify(data)
print(data, heapq.heappushpop(data, 0), heapq.heapreplace(data, 10), data)
print(heapq.nsmallest(2, [5, 2, 8]), heapq.nlargest(2, [5, 2, 8]), list(heapq.merge([1, 4], [2, 3])))

s = [1, 2, 2, 4]
print(bisect.bisect(s, 2), bisect.bisect_left(s, 2), bisect.bisect_right(s, 3))
bisect.insort(s, 3)
print(s, bisect.bisect_left([("a", 1), ("c", 3)], "b", key=lambda t: t[0]))

print(operator.itemgetter(1)([5, 6]), operator.attrgetter("real")(3), operator.methodcaller("upper")("hi"))
print(sorted([("b", 2), ("a", 9)], key=operator.itemgetter(0)), operator.neg(4), operator.truth([]))
