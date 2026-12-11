# Tuple displays of literals, which the bytecode compiler folds into one
# constant (as CPython does), next to displays it builds each time: values,
# dict and set keys, membership, nesting, operations that make new tuples,
# errors, pickling and copying.
import copy
import pickle


def errors(*fns):
    for fn in fns:
        try:
            print("   ", repr(fn()))
        except Exception as e:
            print("   ", type(e).__name__ + ":", e)


def consts():
    return (1, 2), ("a", "b", "c"), (None, True, False, ...), (1.5, b"x", "y"), ((1, 2), (3, (4, (5,)))), (), (0,)


def built(x):
    return (x, 2), ("a", x), (-1, 2), (1, [2]), ((1, 2), x), (x,)


print(consts())
print(built(7))
for _ in range(3):
    c = consts()
print(c == consts(), [type(t).__name__ for t in c])

memo = {}
for k in [(1, 2), (2, 1), (1, 2), (1, 2.0), (True, 2)]:
    memo[k] = memo.get(k, 0) + 1
print(memo, memo[(1, 2)], (1, 2) in memo, (3, 4) in memo, memo.get((2, 1)))
grid = {}
for x in range(3):
    for y in range(2):
        grid[(x, y)] = x * 10 + y
print(grid[(2, 1)], grid[(0, 0)], (1, 1) in grid, sorted(grid)[:3], len(grid))
nested = {((1, 2), ("a",)): "deep", (1, (2, (3,))): "deeper"}
print(nested[((1, 2), ("a",))], nested[(1, (2, (3,)))], {(1, 2), (1, 2), (2, 1)} == {(2, 1), (1, 2)})
print("b" in ("a", "b"), "z" in ("a", "b"), 2 in (1, 2.0), 1.0 in (1, 2), None in (None,), (1, 2) in [(1, 2)], (1, 2) in ((1, 2), (3,)))
t = (1, 2, 3)
print(t + (4,), t * 2, t[1:], t[::-1], t.index(2), t.count(3), len(t), max(t), sorted((3, 1, 2)), list((1, 2)), tuple((1, 2)))
a, b = (1, 2)
(p, (q, r)) = (1, (2, 3))
print(a, b, p, q, r, *(1, 2), [*(3, 4)], {**dict([(1, 2)])})
def set_first(t):
    t[0] = 5


errors(lambda: set_first((1, 2)), lambda: (1, 2)[5], lambda: {(1, [2]): 0}, lambda: (1, 2) < ("a",), lambda: hash((1, [2])))
print(pickle.loads(pickle.dumps(consts())) == consts(), copy.deepcopy(consts()) == consts(), copy.copy((1, 2)) == (1, 2))
print(hash((1, 2)) == hash(tuple([1, 2])), hash(("a", None)) == hash(tuple(["a", None])), repr((1,)), str(((),)), ((1, 2),)[0][1])
fmt = "%s-%s" % ("a", "b")
print(fmt, "{}:{}".format(*(1, 2)), isinstance(1, (int, str)), isinstance("s", (int, float)), (1, 2).__class__.__name__)
