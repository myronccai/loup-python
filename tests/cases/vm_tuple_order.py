# Tuple comparisons whose items are two ints or two strs, which are
# ordered without the general comparison (PyRuntime.seqCompareInner),
# against every other pair of items, which takes it: equal prefixes,
# lengths, bools, floats, big ints, one NaN, non-ASCII and astral strs,
# nested tuples, objects with their own ordering, the errors, and sorting.


class Rev:
    def __init__(self, v):
        self.v = v

    def __lt__(self, other):
        print("Rev.__lt__", self.v, other.v)
        return self.v > other.v

    def __eq__(self, other):
        return isinstance(other, Rev) and self.v == other.v

    def __repr__(self):
        return "Rev(%r)" % (self.v,)


def show(label, fn):
    try:
        print(label, fn())
    except TypeError as e:
        print(label, "TypeError:", e)


pairs = [
    ((1, 2), (1, 3)), ((1, 2), (1, 2)), ((2,), (1, 9)), ((1,), (1, 0)), ((), ()), ((), (0,)),
    (("a", 1), ("a", 2)), (("b",), ("a", "z")), (("é",), ("z",)), (("\U0001F600",), ("\uffff",)),
    (("", 1), ("", 1)), (("abc",), ("abd",)), (("ab",), ("abc",)),
    ((1, True), (1, 1)), ((True,), (2,)), ((1.5,), (1,)), ((1,), (1.0,)), ((2 ** 70,), (2 ** 69,)),
    ((-1, "x"), (-1, "x", 0)), (((1, 2), 3), ((1, 2), 4)), (((1, "a"),), ((1, "b"),)),
    ((None, 1), (None, 2)),
]
for a, b in pairs:
    print(repr(a), repr(b), a < b, a <= b, a > b, a >= b, a == b, a != b)
nan = float("nan")
print((nan, 1) < (nan, 2), (nan,) == (nan,), [nan] == [nan])
print((Rev(1), 0) < (Rev(2), 0), (0, Rev(1)) < (0, Rev(2)), (Rev(3),) == (Rev(3),))
show("int str", lambda: (1, 2) < (1, "a"))
show("str int", lambda: ("a",) < (1,))
show("None", lambda: (None,) < (None, None) < (0, None) < (0, 1))
show("None int", lambda: (None,) < (1,))
show("decided first", lambda: (1, "a") < (2, 3))

rows = [(i % 3, -i, "n%02d" % (i % 5)) for i in range(15)]
print(sorted(rows))
print(sorted(rows, reverse=True)[:4])
print(sorted([("b", 2), ("a", 3), ("b", 1), ("a", 1), ("é", 0), ("A", 9)]))
print(sorted([(1, "x"), (1.0, "a"), (True, "m"), (0.5, "z")]))
print(min([(3, "c"), (1, "z"), (1, "a")]), max([(3, "c"), (1, "z"), (3, "d")]))
words = "the quick brown fox jumps over the lazy dog".split()
print(sorted((len(w), w) for w in words))
print(sorted(words, key=lambda w: (-len(w), w)))
show("sort mixed", lambda: sorted([(1, "a"), (1, 2)]))


class RevStr(str):
    def __lt__(self, other):
        return str.__gt__(self, other)


class AllEq(int):
    def __eq__(self, other):
        return True

    __hash__ = int.__hash__


print((RevStr("a"),) < (RevStr("b"),), sorted([(RevStr("a"), 1), (RevStr("b"), 0)]))
print((AllEq(1), 5) < (AllEq(2), 3), (AllEq(1),) == (AllEq(9),), (AllEq(1), "b") > (AllEq(7), "a"))
