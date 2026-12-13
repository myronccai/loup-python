# Augmented assignment to an attribute or an item (`o.a += v`,
# `c[k] += v`), whose reads and stores the VM makes without copying the
# operands up and swapping them (the COPY and SWAP arms): an instance's own
# attribute, and every other kind of attribute, container and index, which
# take the instructions one by one.
import collections
import sys


class Plain:
    K = 10
    shared = [1]

    def __init__(self):
        self.n = 1
        self.s = "a"
        self.l = [1]
        self.t = (1,)


def attributes():
    p = Plain()
    p.n += 1
    p.n *= 10
    p.n -= 5
    p.n //= 2
    p.s += "b"
    p.l += [2]
    alias = p.l
    p.l += [3]
    p.t += (2,)
    # A class attribute read, the instance's own stored; a list's +=
    # extends the class's list in place.
    p.K += 1
    p.shared += [2]
    q = Plain()
    print(p.n, p.s, p.l, alias is p.l, p.t, p.K, Plain.K, q.K, p.shared, q.shared, "shared" in p.__dict__)
    Plain.shared = [1]
    # On a class, a module and other objects.
    Plain.K += 5
    m = sys.modules[__name__]
    m.COUNTER += 1
    print(Plain.K, COUNTER)
    Plain.K = 10


COUNTER = 0
attributes()


class Prop:
    def __init__(self):
        self._v = 1
        self.log = []

    @property
    def v(self):
        self.log.append("get")
        return self._v

    @v.setter
    def v(self, value):
        self.log.append("set " + str(value))
        self._v = value


class Slotted:
    __slots__ = ("a",)

    def __init__(self):
        self.a = 1


class Guarded:
    def __init__(self):
        object.__setattr__(self, "n", 1)
        object.__setattr__(self, "log", [])

    def __setattr__(self, name, value):
        self.log.append(name)
        object.__setattr__(self, name, value * 100)

    def __getattribute__(self, name):
        if name == "n":
            return object.__getattribute__(self, "n") + 1
        return object.__getattribute__(self, name)


class Fallback:
    def __getattr__(self, name):
        return 5


class Late:
    pass


class Desc:
    def __get__(self, obj, owner):
        return 7

    def __set__(self, obj, value):
        obj.__dict__["d"] = value


def descriptors():
    p = Prop()
    p.v += 2
    p.v *= 3
    s = Slotted()
    s.a += 4
    g = Guarded()
    g.n += 1
    f = Fallback()
    f.x += 1
    print(p.v, p.log, s.a, g.n, g.log, f.x, f.__dict__)
    # A property and a data descriptor given to the class after the
    # instance stored the name the plain way.
    o = Late()
    o.v = 1
    o.d = 1
    o.v += 1
    Late.v = property(lambda self: 100, lambda self, value: setattr(self, "got", value))
    Late.d = Desc()
    o.v += 1
    o.d += 1
    print(o.got, o.__dict__)
    try:
        o.missing += 1
    except AttributeError as exc:
        print("AttributeError", exc)
    try:
        s2 = Slotted.__new__(Slotted)
        s2.a += 1
    except AttributeError as exc:
        print("AttributeError", exc)


descriptors()


class Loud:
    def __init__(self, data):
        self.data = data
        self.log = []

    def __getitem__(self, k):
        self.log.append(("get", k))
        return self.data[k]

    def __setitem__(self, k, v):
        self.log.append(("set", k, v))
        self.data[k] = v


def items():
    l = [1, 2, 3]
    i = 1
    l[i] += 10
    l[-1] *= 2
    l[0] -= 1
    d = {"a": 1, 2: "x"}
    k = "a"
    d[k] += 1
    d[2] += "y"
    d[(1, 2)] = 0
    d[(1, 2)] += 3
    dd = collections.defaultdict(int)
    dd["n"] += 1
    dd["n"] += 1
    c = collections.Counter()
    c["w"] += 2
    nested = {"l": [0, 0]}
    nested["l"][1] += 5
    lo = Loud({"k": 1})
    lo["k"] += 1
    sl = [1, 2, 3, 4]
    sl[1:3] += [9]
    print(l, d, dict(dd), c, nested, lo.log, lo.data, sl)
    try:
        l[5] += 1
    except IndexError as exc:
        print("IndexError", exc)
    try:
        d["missing"] += 1
    except KeyError as exc:
        print("KeyError", exc)
    t = (1, 2)
    try:
        t[0] += 1
    except TypeError as exc:
        print("TypeError", exc, t)
    fd = frozendict(a=1)
    try:
        fd["a"] += 1
    except TypeError as exc:
        print("TypeError", exc)


items()


class Order:
    def __init__(self):
        self.log = []
        self.box = {"k": 1}
        self.n = 0

    def obj(self):
        self.log.append("obj")
        return self

    def key(self):
        self.log.append("key")
        return "k"

    def value(self):
        self.log.append("value")
        return 1


def order():
    o = Order()
    o.obj().box[o.key()] += o.value()
    o.obj().n += o.value()
    print(o.log, o.box, o.n)


order()


def raising_value():
    out = []
    l = [0]
    p = Plain()
    for i in range(30):
        try:
            l[0] += 1 // (i % 3)
        except ZeroDivisionError:
            out.append("zl")
        try:
            p.n += 1 // (i % 2)
        except ZeroDivisionError:
            out.append("zp")
    print(l, p.n, len(out), out[:4])


raising_value()


def loops():
    counts = {}
    words = "a b a c b a".split()
    for w in words:
        counts[w] = counts.get(w, 0)
        counts[w] += 1
    p = Plain()
    for i in range(100):
        p.n += i
    grid = [[0] * 3 for _ in range(3)]
    for r in range(3):
        for c in range(3):
            grid[r][c] += r * c
    print(counts, p.n, grid)


loops()


# With tracing on, every line still reports.
def traced():
    p = Plain()
    l = [1]
    p.n += 1
    l[0] += 1
    return p.n, l


events = []


def tracer(frame, event, arg):
    if frame.f_code.co_name == "traced" and event == "line":
        events.append(frame.f_lineno - frame.f_code.co_firstlineno)
    return tracer


sys.settrace(tracer)
traced()
sys.settrace(None)
print(events, traced())
