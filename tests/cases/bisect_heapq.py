# The C accelerators _bisect and _heapq: their results, their argument
# errors (Argument Clinic's binding and messages), the objects _bisect
# accepts as sequences, a heap that a comparison changes, and their
# docstrings and signatures. bisect.py and heapq.py use them.
import _bisect
import _heapq
import array
import bisect
import collections
import heapq
import random
import types


def attempt(label: str, call: object) -> None:
    """
        Prints what call() returns or raises.

        :param label: What is called.
        :param call: A function of no arguments.
    """
    try:
        result = call()
    except Exception as e:
        print(label, "->", type(e).__name__ + ":", e)
        return
    print(label, "->", repr(result))
    return


class Idx:
    def __index__(self) -> int:
        return 1


class DictSub(dict):
    pass


class LenOnly:
    def __len__(self) -> int:
        return 3


class GetOnly:
    def __getitem__(self, i: int) -> int:
        return i


class Both:
    def __len__(self) -> int:
        return 5

    def __getitem__(self, i: int) -> int:
        return i * 2


class Inserting(list):
    def insert(self, i: int, x: object) -> None:
        print("insert called with", i, x)
        return


print("== bisect")
data = [10, 20, 20, 30, 40]
attempt("left 20", lambda: _bisect.bisect_left(data, 20))
attempt("right 20", lambda: _bisect.bisect_right(data, 20))
attempt("left lo hi", lambda: _bisect.bisect_left(data, 20, 2, 3))
attempt("right keywords", lambda: _bisect.bisect_right(a=data, x=25, lo=1, hi=3))
attempt("hi -1 means len", lambda: _bisect.bisect_left([1, 2, 3], 2, 0, -1))
attempt("hi -2", lambda: _bisect.bisect_left([1, 2, 3], 2, 0, -2))
attempt("lo past the end", lambda: _bisect.bisect_left([1, 2, 3], 2, lo=5))
attempt("lo __index__", lambda: _bisect.bisect_left([1, 2, 3], 3, lo=Idx()))
attempt("hi __index__", lambda: _bisect.bisect_left([1, 2, 3], 3, hi=Idx()))
attempt("key", lambda: _bisect.bisect_left([-1, 2, -3, 4], 3, key=abs))
attempt("key not callable", lambda: _bisect.bisect_left([1, 2], 1, key=5))
attempt("range", lambda: _bisect.bisect_right(range(10), 5))
attempt("str", lambda: _bisect.bisect_right("abc", "b"))
lst = [1, 3]
_bisect.insort_left(lst, 2)
_bisect.insort_right(lst, 3)
bisect.insort(lst, 0)
print("insorted", lst)
words = ["a", "BB", "ccc"]
_bisect.insort_right(words, "DD", key=len)
print("insort key", words)
_bisect.insort_right(Inserting([1, 3]), 2)
print("bisect module uses _bisect", bisect.bisect_left is _bisect.bisect_left, bisect.bisect is _bisect.bisect_right)

print("== bisect argument errors")
attempt("no args", lambda: _bisect.bisect_left())
attempt("no x", lambda: _bisect.bisect_left([1]))
attempt("only x", lambda: _bisect.bisect_left(x=1))
attempt("5 positional", lambda: _bisect.bisect_left([1], 1, 0, 1, 1))
attempt("6 arguments", lambda: _bisect.bisect_left([1], 1, 0, 1, key=None, bogus=2))
attempt("7 arguments", lambda: _bisect.bisect_left([1], 1, 0, None, None, None, None))
attempt("6 keywords", lambda: _bisect.bisect_left(**{"a": [1], "x": 1, "lo": 0, "hi": None, "key": None, "z": 1}))
attempt("misspelled key", lambda: _bisect.bisect_left([1], 1, kee=None))
attempt("unknown keyword", lambda: _bisect.bisect_left([1], 1, zzzzzz=None))
attempt("a twice", lambda: _bisect.bisect_left([1], 1, a=[2]))
attempt("x twice", lambda: _bisect.insort_left([1], 1, key=None, x=2))
attempt("negative lo", lambda: _bisect.bisect_left([1], 1, -1))
attempt("float lo", lambda: _bisect.bisect_left([1], 1, 1.5))
attempt("huge lo", lambda: _bisect.bisect_left([1], 1, lo=2**70))
attempt("float hi", lambda: _bisect.bisect_left([1], 1, 0, 2.5))
attempt("str hi", lambda: _bisect.bisect_left([1], 1, hi="2"))
attempt("huge hi", lambda: _bisect.bisect_left([1], 1, 0, 2**70))
attempt("insort tuple", lambda: _bisect.insort_left((1, 2), 1))

print("== bisect sequences")
samples = [
    ("dict", {0: 1, 1: 2}), ("dict subclass", DictSub({0: 1, 1: 2})),
    ("mappingproxy", types.MappingProxyType({0: 1})), ("Counter", collections.Counter({0: 1})),
    ("UserDict", collections.UserDict({0: 1})), ("deque", collections.deque([1, 2, 3])),
    ("array", array.array("i", [1, 2, 3])), ("UserList", collections.UserList([1, 2, 3])),
    ("set", {1, 2}), ("type", int), ("bytes", b"abc"), ("memoryview", memoryview(b"abc")),
    ("LenOnly", LenOnly()), ("GetOnly", GetOnly()), ("Both", Both()), ("None", None),
    ("generator", (i for i in [1])), ("tuple", (1, 2, 3)),
]
for name, obj in samples:
    attempt(name + " hi=None", lambda: _bisect.bisect_left(obj, 1))
    attempt(name + " hi=2", lambda: _bisect.bisect_left(obj, 1, 0, 2))

print("== heapq")
h = []
for x in [5, 3, 8, 1, 9, 2]:
    _heapq.heappush(h, x)
print("pushed", h)
print("replace", _heapq.heapreplace(h, 7), h)
print("pushpop", _heapq.heappushpop(h, 0), _heapq.heappushpop(h, 4), h)
hm = []
for x in [5, 3, 8, 1, 9, 2]:
    _heapq.heappush_max(hm, x)
print("pushed max", hm)
print("replace max", _heapq.heapreplace_max(hm, 4), hm)
print("pushpop max", _heapq.heappushpop_max(hm, 10), _heapq.heappushpop_max(hm, 1), hm)
random.seed(5)
for size in (0, 1, 2, 7, 100, 2600):
    numbers = [random.randrange(1000) for _ in range(size)]
    heap = list(numbers)
    _heapq.heapify(heap)
    order = [_heapq.heappop(heap) for _ in range(size)]
    heap_max = list(numbers)
    _heapq.heapify_max(heap_max)
    order_max = [_heapq.heappop_max(heap_max) for _ in range(size)]
    print("heapify", size, order == sorted(numbers), order_max == sorted(numbers, reverse=True))
comparisons = []


class Logged:
    def __init__(self, v: int) -> None:
        self.v = v
        return

    def __lt__(self, other: "Logged") -> bool:
        comparisons.append((self.v, other.v))
        result = self.v < other.v
        return result


small = [Logged(v) for v in [9, 4, 7, 1, 8, 2, 6]]
_heapq.heapify(small)
print("heapify comparisons", comparisons)
comparisons.clear()
big = [Logged(v) for v in random.sample(range(5000), 2600)]
_heapq.heapify(big)
print("cache friendly heapify", len(comparisons), comparisons[:6], comparisons[-3:])


class ListSub(list):
    pass


sub = ListSub([3, 1, 2])
_heapq.heapify(sub)
print("list subclass", sub, type(sub).__name__)
print("heapq module uses _heapq", heapq.heappush is _heapq.heappush, heapq.heappop_max is _heapq.heappop_max)

print("== heapq errors")
attempt("push 1 arg", lambda: _heapq.heappush([]))
attempt("push 3 args", lambda: _heapq.heappush([], 1, 2))
attempt("push keyword", lambda: _heapq.heappush([], item=1))
attempt("push int heap", lambda: _heapq.heappush(5, 1))
attempt("pop no args", lambda: _heapq.heappop())
attempt("pop 2 args", lambda: _heapq.heappop([], 1))
attempt("pop keyword", lambda: _heapq.heappop(heap=[]))
attempt("pop empty", lambda: _heapq.heappop([]))
attempt("pop tuple", lambda: _heapq.heappop(()))
attempt("heapify None", lambda: _heapq.heapify(None))
attempt("replace empty", lambda: _heapq.heapreplace([], 1))
attempt("pushpop empty", lambda: _heapq.heappushpop([], 5))
attempt("pushpop_max int", lambda: _heapq.heappushpop_max(3, 1))
attempt("pop_max empty", lambda: _heapq.heappop_max([]))
attempt("heapify_max 2 args", lambda: _heapq.heapify_max(1, 2))


class Clears:
    def __init__(self, value: int, heap: list) -> None:
        self.value = value
        self.heap = heap
        return

    def __lt__(self, other: "Clears") -> bool:
        self.heap[:] = []
        result = self.value < other.value
        return result


for fn in ("heappush", "heappush_max"):
    heap = []
    heap.extend(Clears(i, heap) for i in range(20))
    attempt(fn + " clearing", lambda: getattr(_heapq, fn)(heap, Clears(5, heap)))
for fn in ("heappop", "heappop_max", "heapify"):
    heap = []
    heap.extend(Clears(i, heap) for i in range(20))
    attempt(fn + " clearing", lambda: getattr(_heapq, fn)(heap))


class Evil(int):
    def __lt__(self, other: object) -> object:
        evil_heap.clear()
        return NotImplemented


evil_heap = []
_heapq.heappush(evil_heap, Evil(0))
attempt("pushpop with a clearing __lt__", lambda: _heapq.heappushpop(evil_heap, 1))

print("== docs and signatures")
for mod in (_bisect, _heapq):
    print(mod.__name__, repr(mod.__doc__[:60]))
    for name in sorted(n for n in dir(mod) if not n.startswith("_")):
        f = getattr(mod, name)
        print("  ", name, f.__module__, f.__qualname__, f.__text_signature__, repr(f.__doc__[:50]))
print("__about__", len(_heapq.__about__), repr(_heapq.__about__[:40]))
