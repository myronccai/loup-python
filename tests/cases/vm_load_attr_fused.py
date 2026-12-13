# `o.x` of a local (the VM's FUSED_LOAD_ATTR): an instance's own
# attribute, a plain class attribute and a class's attribute are read in
# place; a name a class has a data descriptor of goes the way LOAD_ATTR
# takes it; everything else runs the instructions one by one. (No lambda
# or inner function captures the objects below: a captured local is a
# cell, read by LOAD_DEREF, which is not fused.)
import collections
import sys
import traceback


class Plain:
    K = "class K"
    items = [1, 2]

    def __init__(self):
        self.x = 1
        self.y = "y"

    def m(self):
        return "m"


def own_and_class():
    p = Plain()
    a = p.x
    b = p.y
    c = p.K
    d = p.items
    print(a, b, c, d, p.x + 1, [p.y, p.K], p.m(), p.m.__name__, p.__class__.__name__)
    # The instance's attribute comes before the class's; a method read is
    # bound; changes are seen at once.
    p.K = "own K"
    p.m = "own m"
    e = p.K
    f = p.m
    del p.K
    g = p.K
    Plain.K = "changed K"
    h = p.K
    Plain.K = "class K"
    p.x = p.x + 10
    print(e, f, g, h, p.x)
    q = Plain()
    bound = q.m
    print(bound(), bound.__self__ is q, q.__dict__)


own_and_class()


def class_reads():
    c = Plain
    a = c.K
    b = c.m
    n = c.__name__
    t = int
    r = t.real
    print(a, b.__name__, n, r.__class__.__name__, c.__dict__["K"])


class_reads()


class Prop:
    def __init__(self):
        self._v = 5
        self.__dict__["shadowed"] = "from dict"

    @property
    def v(self):
        return self._v * 2

    @property
    def shadowed(self):
        return "from property"

    @property
    def broken(self):
        raise AttributeError("broken getter")


class PropWithGetattr(Prop):
    def __getattr__(self, name):
        return "getattr " + name


class Desc:
    def __get__(self, obj, owner):
        if obj is None:
            return self
        return "desc get"

    def __set__(self, obj, value):
        obj.__dict__["d"] = "set " + str(value)


class NonDataDesc:
    def __get__(self, obj, owner):
        return "non-data get"


class WithDesc:
    d = Desc()
    nd = NonDataDesc()

    def __init__(self):
        self.d = 1
        self.__dict__["nd"] = "own nd"


def descriptors():
    p = Prop()
    a = p.v
    b = p.shadowed
    print(a, b, p.v + 1)
    try:
        c = p.broken
    except AttributeError as exc:
        print("AttributeError", exc)
    g = PropWithGetattr()
    print(g.broken, g.missing, g.v)
    w = WithDesc()
    d = w.d
    nd = w.nd
    print(d, nd, w.__dict__)


descriptors()


# Attributes stored the plain way before the class (or a base) gains a
# property or a data descriptor of the name: the descriptor comes first.
class Late:
    pass


class LateSub(Late):
    pass


def late_descriptors():
    o = Late()
    o.v = "own v"
    o.d = "own d"
    o.n = "own n"
    s = LateSub()
    s.v = "sub own v"
    before = o.v
    sub_before = s.v
    Late.v = property(lambda self: "property v")
    Late.d = Desc()
    Late.n = NonDataDesc()
    v = o.v
    d = o.d
    n = o.n
    sv = s.v
    print(before, sub_before, v, d, n, sv, o.v, s.v)
    del Late.v
    print(o.v, s.v)


late_descriptors()


class Slotted:
    __slots__ = ("a", "b")

    def __init__(self):
        self.a = "slot a"


Point = collections.namedtuple("Point", "x y")


def slots_and_tuples():
    s = Slotted()
    a = s.a
    try:
        b = s.b
    except AttributeError as exc:
        print("AttributeError", exc)
    pt = Point(3, 4)
    x = pt.x
    print(a, x, pt.y, pt.x + pt.y)


slots_and_tuples()


class Logged:
    def __init__(self):
        self.x = 1

    def __getattribute__(self, name):
        print("getattribute", name)
        return object.__getattribute__(self, name)


class Fallback:
    def __init__(self):
        self.x = 1

    def __getattr__(self, name):
        return "fallback " + name


def special():
    lg = Logged()
    a = lg.x
    fb = Fallback()
    b = fb.x
    c = fb.y
    s = "text"
    up = s.upper
    n = 5
    num = n.numerator
    mod = sys
    v = mod.version_info.major
    print(a, b, c, up(), num, v >= 3)


special()


def errors():
    p = Plain()
    try:
        z = p.nothere
    except AttributeError as exc:
        tb = traceback.extract_tb(exc.__traceback__)
        print("AttributeError", exc, [f.lineno - errors.__code__.co_firstlineno for f in tb])
    try:
        later.x
    except UnboundLocalError as exc:
        print("UnboundLocalError", exc)
    later = p
    none = None
    try:
        none.x
    except AttributeError as exc:
        print("AttributeError", exc)


errors()


def loops():
    ps = [Plain(), Plain(), Plain()]
    total = 0
    for p in ps:
        total = total + p.x
        p.x = total
    swap = Plain()
    seen = []
    for i in range(3):
        o = swap if i != 1 else Plain
        seen.append(o.K)
    # One local that holds different kinds in turn.
    things = [Plain(), Plain, Prop(), "s", Point(1, 2)]
    kinds = []
    for t in things:
        try:
            kinds.append(t.x)
        except AttributeError as exc:
            kinds.append("no x")
    print(total, [p.x for p in ps], seen, kinds)


loops()


# A class's attributes change between reads (the kept lookups follow).
def changes():
    p = Plain()
    out = []
    for i in range(3):
        out.append(p.K)
        if i == 0:
            Plain.K = "first change"
        if i == 1:
            Plain.K = property(lambda self: "now a property")
    Plain.K = "class K"
    print(out, p.K)


changes()


# With tracing on, every line still reports.
def traced():
    p = Prop()
    a = p.v
    b = p._v
    c = Plain.K
    return a, b, c


events = []


def tracer(frame, event, arg):
    if frame.f_code.co_name == "traced" and event == "line":
        events.append(frame.f_lineno - frame.f_code.co_firstlineno)
    return tracer


sys.settrace(tracer)
traced()
sys.settrace(None)
print(events, traced())
