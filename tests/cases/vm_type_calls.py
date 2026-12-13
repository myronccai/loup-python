# The builtin types and functions the VM makes or calls itself
# (Interp.vmCallTypeFast, vmRangeLoop): each with the arguments it takes
# there, and with the others, which the general call takes.


def show(label, fn):
    try:
        print(label, fn())
    except Exception as e:
        print(label, type(e).__name__, e)
    return None


class Idx:
    def __init__(self, n):
        self.n = n

    def __index__(self):
        return self.n


class Truth:
    def __init__(self, v):
        self.v = v

    def __bool__(self):
        print("  __bool__", self.v)
        return self.v


class BadBool:
    def __bool__(self):
        return 1


class Sized:
    def __len__(self):
        return 0


class Rev:
    def __reversed__(self):
        return iter(["r2", "r1"])


class Seq:
    def __len__(self):
        return 3

    def __getitem__(self, i):
        if i >= 3:
            raise IndexError(i)
        return i * 10


class RevMeta(type):
    def __reversed__(cls):
        return iter(["m2", "m1"])


class RevClass(metaclass=RevMeta):
    pass


def ranges():
    print("-- range")
    show("range(5)", lambda: list(range(5)))
    show("range(2, 5)", lambda: list(range(2, 5)))
    show("range(10, 0, -3)", lambda: list(range(10, 0, -3)))
    show("range(0)", lambda: list(range(0)))
    show("range(5, 2)", lambda: list(range(5, 2)))
    show("range(1, 2, 0)", lambda: range(1, 2, 0))
    show("range()", lambda: range())
    show("range(1, 2, 3, 4)", lambda: range(1, 2, 3, 4))
    show("range(1.5)", lambda: range(1.5))
    show("range('3')", lambda: range("3"))
    show("range(True)", lambda: list(range(True)))
    show("range(Idx(3))", lambda: list(range(Idx(3))))
    show("range(2**62) len", lambda: len(range(2 ** 62)))
    show("range(2**70) len", lambda: len(range(2 ** 70)))
    show("range(-2**62, 0) len", lambda: len(range(-2 ** 62, 0)))
    show("range(-2**62, 2**62) len", lambda: len(range(-2 ** 62, 2 ** 62)))
    show("range(-2**60, 2**60, 3)[-1]", lambda: range(-2 ** 60, 2 ** 60, 3)[-1])
    show("repr", lambda: repr(range(1, 9, 2)))
    show("eq", lambda: range(5) == range(0, 5, 1))
    show("type", lambda: type(range(3)).__name__)
    r = range(3)
    pairs = []
    for i in r:
        for j in r:
            pairs.append((i, j))
    print("nested same range", pairs)
    total = 0
    for i in range(2 ** 62, 2 ** 62 + 3):
        total += i - 2 ** 62
    print("big bounds loop", total)
    for i in range(10 ** 20, 10 ** 20 + 2):
        print("long range item", i)
    for i in range(3):
        if i == 5:
            break
    else:
        print("for-else ran, last", i)
    for i in range(3, 0, -1):
        print("down", i)
    print("comprehension", [i * j for i in range(3) for j in range(i)])
    print("set comp", sorted({i % 3 for i in range(10)}))
    print("dict comp", {i: i * i for i in range(4)})
    print("genexp", sum(i for i in range(10)))
    try:
        for i in range(1, 5, 0):
            pass
    except ValueError as e:
        print("loop step 0", e)
    try:
        for i in range(1.0):
            pass
    except TypeError as e:
        print("loop float", e)
    n = 4
    print("unpack", [*range(n)])
    a, b = range(2)
    print("assign", a, b)
    print("in", 3 in range(5), 7 in range(5))
    return None


def iterators():
    print("-- enumerate, zip, reversed, iter")
    L = ["a", "b", "c"]
    show("enumerate(L)", lambda: list(enumerate(L)))
    show("enumerate(L, 5)", lambda: list(enumerate(L, 5)))
    show("enumerate(L, -2)", lambda: list(enumerate(L, -2)))
    show("enumerate(L, start=2)", lambda: list(enumerate(L, start=2)))
    show("enumerate(L, True)", lambda: list(enumerate(L, True)))
    show("enumerate(L, 2**70)", lambda: list(enumerate(L, 2 ** 70))[0])
    show("enumerate(L, 1.5)", lambda: enumerate(L, 1.5))
    show("enumerate(5)", lambda: enumerate(5))
    show("enumerate()", lambda: enumerate())
    show("enumerate(L, 1, 2)", lambda: enumerate(L, 1, 2))
    show("enumerate type", lambda: type(enumerate(L)).__name__)
    for i, x in enumerate(L, 1):
        print("  enum pair", i, x)
    show("zip()", lambda: list(zip()))
    show("zip(L)", lambda: list(zip(L)))
    show("zip(L, range(2))", lambda: list(zip(L, range(2))))
    show("zip(L, L, L)", lambda: list(zip(L, "xy", (1, 2, 3))))
    show("zip(L, 5)", lambda: zip(L, 5))
    show("zip strict", lambda: list(zip(L, [1], strict=True)))
    show("zip type", lambda: type(zip(L)).__name__)
    for a, b in zip(L, range(10)):
        print("  zip pair", a, b)
    show("reversed(L)", lambda: list(reversed(L)))
    show("reversed(tuple)", lambda: list(reversed((1, 2, 3))))
    show("reversed(range)", lambda: list(reversed(range(4))))
    show("reversed(str)", lambda: list(reversed("abc")))
    show("reversed(dict)", lambda: list(reversed({"x": 1, "y": 2})))
    show("reversed(Rev())", lambda: list(reversed(Rev())))
    show("reversed(Seq())", lambda: list(reversed(Seq())))
    show("reversed(RevClass)", lambda: list(reversed(RevClass)))
    show("reversed(5)", lambda: reversed(5))
    show("reversed({1})", lambda: reversed({1}))
    show("reversed()", lambda: reversed())
    show("reversed(L, L)", lambda: reversed(L, L))
    show("iter(L)", lambda: next(iter(L)))
    it = iter(L)
    show("iter(it) is it", lambda: iter(it) is it)
    show("iter(5)", lambda: iter(5))
    show("iter(callable, sentinel)", lambda: list(iter([3, 2, 1, 0].pop, 2)))
    show("iter type", lambda: type(iter(L)).__name__)
    return None


def values():
    print("-- bool, set, dict, list, tuple, str, int, float, object")
    show("bool()", lambda: bool())
    show("bool(0)", lambda: bool(0))
    show("bool(7)", lambda: bool(7))
    show("bool([])", lambda: bool([]))
    show("bool('x')", lambda: bool("x"))
    show("bool(None)", lambda: bool(None))
    show("bool(Truth(True))", lambda: bool(Truth(True)))
    show("bool(Truth(False))", lambda: bool(Truth(False)))
    show("bool(BadBool())", lambda: bool(BadBool()))
    show("bool(Sized())", lambda: bool(Sized()))
    show("bool(1) is True", lambda: bool(1) is True)
    show("bool(1, 2)", lambda: bool(1, 2))
    show("set()", lambda: set())
    show("set([3, 1, 3])", lambda: sorted(set([3, 1, 3])))
    show("set('abca')", lambda: sorted(set("abca")))
    show("set(range(3))", lambda: sorted(set(range(3))))
    show("set(5)", lambda: set(5))
    show("set([[1]])", lambda: set([[1]]))
    s1 = set()
    s1.add(1)
    show("set() fresh", lambda: set())
    show("dict()", lambda: dict())
    d1 = dict()
    d1["k"] = 1
    show("dict() fresh", lambda: dict())
    show("dict(a=1)", lambda: dict(a=1))
    show("dict([(1, 2)])", lambda: dict([(1, 2)]))
    l1 = list()
    l1.append(1)
    show("list()", lambda: list())
    show("tuple()", lambda: tuple())
    show("str()", lambda: repr(str()))
    show("int()", lambda: int())
    show("float()", lambda: float())
    show("types", lambda: [type(x).__name__ for x in (list(), tuple(), dict(), set(), str(), int(), float(), bool())])
    o1 = object()
    o2 = object()
    show("object()", lambda: (type(o1) is object, o1 is o2, o1 == o2, o1 == o1))
    show("object(1)", lambda: object(1))
    return None


def functions():
    print("-- sorted, any, all")
    L = [3, 1, 2]
    s = sorted(L)
    print("sorted", s, "new list", s is not L, "original", L)
    show("sorted('bca')", lambda: sorted("bca"))
    show("sorted(gen)", lambda: sorted(x * x for x in range(-2, 3)))
    show("sorted(5)", lambda: sorted(5))
    show("sorted([1, 'a'])", lambda: sorted([1, "a"]))
    show("sorted key", lambda: sorted(["bb", "a", "ccc"], key=len))
    show("sorted()", lambda: sorted())
    show("any([])", lambda: any([]))
    show("all([])", lambda: all([]))
    show("any([0, '', 3])", lambda: any([0, "", 3]))
    show("all([1, 0])", lambda: all([1, 0]))
    show("any(5)", lambda: any(5))
    show("all(5)", lambda: all(5))

    def noisy(vals):
        for v in vals:
            print("  yield", v)
            yield v

    show("any stops", lambda: any(noisy([0, 1, 2])))
    show("all stops", lambda: all(noisy([1, 0, 2])))
    show("any Truth", lambda: any([Truth(False), Truth(True)]))
    show("any BadBool", lambda: any([BadBool()]))
    show("any is True", lambda: any([1]) is True)
    show("all is False", lambda: all([0]) is False)
    return None


def shadowing():
    print("-- shadowed and patched builtins")
    ns = {}
    exec("def range(n):\n    return ['shadow', n]\nout = [i for i in range(3)]\n", ns)
    print("shadowed range", ns["out"])
    ns2 = {}
    exec("enumerate = zip\nout = list(enumerate('ab', 'cd'))\n", ns2)
    print("shadowed enumerate", ns2["out"])
    import builtins
    saved = builtins.sorted
    builtins.sorted = lambda x: "patched"
    try:
        print("patched sorted", sorted([2, 1]))
    finally:
        builtins.sorted = saved
    print("restored sorted", sorted([2, 1]))
    saved_range = builtins.range
    builtins.range = lambda n: ["patched", n]
    try:
        out = []
        for i in range(2):
            out.append(i)
        print("patched range loop", out)
    finally:
        builtins.range = saved_range
    total = 0
    for i in range(3):
        total += i
    print("restored range loop", total)
    return None


ranges()
iterators()
values()
functions()
shadowing()
