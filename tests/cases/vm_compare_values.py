# Comparisons that give the runtime's own True and False, tuples compared
# where their items are, floats compared by the VM itself, and isinstance
# and issubclass with tuples of types: each against CPython.
import math

trail = []


class Loud:
    def __init__(self, v):
        self.v = v

    def __eq__(self, other):
        trail.append(("eq", self.v, getattr(other, "v", other)))
        return isinstance(other, Loud) and self.v == other.v

    def __lt__(self, other):
        trail.append(("lt", self.v, getattr(other, "v", other)))
        return self.v < other.v

    __hash__ = object.__hash__


class OnlyEq:
    def __init__(self, v):
        self.v = v

    def __eq__(self, other):
        return "yes" if self.v == getattr(other, "v", None) else ""


class Plain:
    pass


class MyTuple(tuple):
    pass


class MyFloat(float):
    pass


def tuples():
    del trail[:]
    out = []
    pairs = [((1, 2), (1, 2)), ((1, 2), (1, 3)), ((1, 2), (1,)), ((), ()), ((1, (2, 3)), (1, (2, 4))),
             (("a", 1.5), ("a", 1.5)), ((1, 2), [1, 2]), ((None,), (None,)), ((1, "x"), (1, "y"))]
    for a, b in pairs:
        out.append([a == b, a != b])
    ordered = [((1, 2), (1, 3)), ((1, 2), (1, 2)), ((2,), (1, 9)), ((1,), (1, 0)), ((), (0,)), (("b",), ("a", "z"))]
    for a, b in ordered:
        out.append([a < b, a <= b, a > b, a >= b])
    try:
        (1, "a") < (1, 2)
    except TypeError as e:
        out.append(("TypeError", str(e)))
    nan = float("nan")
    # (Not (1, nan) == (1, float("nan")): a float has no identity of its
    # own here, deviation of the float model.)
    out.append([(nan,) == (nan,), (nan,) < (nan,), (1, nan) < (1, nan)])
    x = Loud(1)
    y = Loud(1)
    z = Loud(2)
    out.append([(x, 1) == (x, 1), (x, 1) == (y, 1), (x, z) == (y, z), (x,) < (z,), (z, x) < (z, y)])
    out.append(list(trail))
    out.append([MyTuple((1, 2)) == (1, 2), (1, 2) == MyTuple((1, 2)), MyTuple((1,)) < (2,)])
    out.append([(OnlyEq(1),) == (OnlyEq(1),), (OnlyEq(1),) != (OnlyEq(2),)])
    out.append(sorted([(2, "b"), (1, "z"), (2, "a"), (1, "a")]))
    out.append(sorted([(1.5, 2), (1.5, 1), (0.5, 9)], reverse=True))
    out.append(max([(1, 2), (1, 3), (0, 9)]))
    out.append(type((1, 2) == (1, 2)).__name__)
    out.append(((1, 2) == (1, 2)) is True)
    return out


def floats():
    out = []
    vals = [1.5, -0.0, 0.0, float("inf"), float("-inf"), float("nan"), 2.0]
    for a in vals:
        row = []
        for b in vals:
            row.append("".join("1" if r else "0" for r in (a == b, a != b, a < b, a <= b, a > b, a >= b)))
        out.append(" ".join(row))
    out.append([1.0 == 1, 1 == 1.0, 2.5 > 2, 3 < 2.5, 2 ** 60 == float(2 ** 60), 2 ** 53 + 1 == float(2 ** 53 + 1)])
    out.append([MyFloat(1.5) == 1.5, 1.5 < MyFloat(2.5), math.nan != math.nan])
    c = 0
    a = 0.1
    while a < 1.0:
        a += 0.1
        c += 1
    out.append(c)
    out.append(((1.5 < 2.5) is True, (1.5 > 2.5) is False))
    return out


def kept_bools():
    out = []
    x = None
    out.append([x == None, x != None, 0 == None, "" != None])
    out.append(["apple" < "banana", "b" <= "a", "é" > "e", "Z" < "a", "" < "a", "ab" >= "ab"])
    out.append([b"a" < b"b", b"b" <= b"a", bytearray(b"x") > b"w"])
    out.append([{1} < {1, 2}, {1, 2} <= {1, 2}, {1, 2} > {1}, {1} >= {2}, frozenset({1}) < {1, 2}])
    out.append([[1, 2] < [1, 3], [1] == [1], [1, 2] > [1]])
    s = slice(1, 2)
    out.append([s == s, s <= s, s < s, slice(1, 2) == slice(1, 2), slice(1, 2) < slice(1, 3)])
    out.append([True & False, True | False, True ^ True, False ^ True, type(True & True).__name__, type(True | 0).__name__])
    o1 = OnlyEq(1)
    out.append([o1 != OnlyEq(1), o1 != OnlyEq(2), type(o1 != OnlyEq(2)).__name__])
    p = Plain()
    out.append([p == p, p != p, p == Plain(), p != Plain()])
    out.append([(x == None) is True, ("a" < "b") is True, ({1} < {1, 2}) is True])
    return out


class Meta(type):
    def __instancecheck__(cls, inst):
        return inst == "special"

    def __subclasscheck__(cls, sub):
        return sub is int


class Special(metaclass=Meta):
    pass


def type_checks():
    out = []
    cases = [1, 1.5, "s", None, True, [], "special"]
    for v in cases:
        out.append([isinstance(v, (int, float)), isinstance(v, (str, (list, type(None)))), isinstance(v, ()),
                    isinstance(v, (Special,)), isinstance(v, int | str)])
    out.append([issubclass(bool, (int, str)), issubclass(float, (int, (str, list))), issubclass(int, (Special,)),
                issubclass(str, ()), issubclass(bool, int | float)])
    try:
        isinstance(1, (int, 5))
    except TypeError as e:
        out.append(("TypeError", str(e)))
    try:
        isinstance(1.5, (int, 5))
    except TypeError as e:
        out.append(("TypeError", str(e)))
    try:
        issubclass(int, (str, "x"))
    except TypeError as e:
        out.append(("TypeError", str(e)))
    return out


def in_loops():
    seen = []
    pts = [(0, 0), (1, 2), (0, 0), (3, 4), (1, 2)]
    for p in pts:
        if p not in seen:
            seen.append(p)
    lookup = {(i, i * 2): i for i in range(5)}
    hits = [lookup.get((i, i * 2)) for i in range(7)]
    return [seen, hits, (1, 2) in pts, (9, 9) in pts]


print("tuples", tuples())
print("floats", floats())
print("kept bools", kept_bools())
print("type checks", type_checks())
print("in loops", in_loops())
