# What the VM keeps between instructions: the for loop that stepped last
# (its cursor and its range or list), the globals a function's code read
# while no global of the module is stored or deleted, and the class
# attribute a method call, an attribute read or a property read found,
# whether the class has __getattr__, and the __init__ a constructor call
# found while no class changes: each against what the general code
# gives.
import sys
import types

# --- for loops kept between steps
def nested(n):
    out = []
    for i in range(n):
        for j in range(i):
            out.append((i, j))
        for x in [i, -i]:
            out.append(x)
    return out


print("nested", nested(4))


def restart():
    out = []
    for k in range(3):
        for i in range(10, 0, -3):
            if i < 5:
                break
            out.append(i)
        for i in range(k, 3):
            out.append(i)
    return out


print("restart", restart())


def same_shape(a, b):
    out = []
    for i in range(a, b):
        out.append(i)
    return out


def caller():
    out = []
    for i in range(3):
        out.append(same_shape(i, i + 2))
        out.append(same_shape(10, 10 + i))
    return out


print("calls", caller())


def returns_early(n):
    for i in range(n):
        if i == 2:
            return i
    return -1


def calls_early():
    out = []
    for k in range(4):
        out.append(returns_early(k))
        for j in range(2):
            out.append(returns_early(j + 3))
    return out


print("early returns", calls_early())


def while_break():
    out = []
    k = 0
    while k < 3:
        for i in range(5):
            if i == 2:
                break
            out.append(i)
        for x in ["a", "b", "c"]:
            if x == "b":
                break
            out.append(x)
        k += 1
    return out


def brk(n):
    for i in range(n):
        if i == 2:
            return i
    return -1


def brk_list(l):
    for x in l:
        if x == "b":
            return x
    return None


def reenter():
    a = brk(5)
    b = brk(5)
    c = brk_list(["a", "b", "c", "d"])
    d = brk_list(["a", "b", "c", "d"])
    e = brk_list(["x", "y"])
    return a, b, c, d, e


print("re-entered", while_break(), reenter())


def mutating():
    items = [1, 2, 3]
    out = []
    for x in items:
        out.append(x)
        if x < 3:
            items.append(x + 10)
    shrink = [1, 2, 3, 4, 5, 6]
    for x in shrink:
        out.append(x)
        del shrink[0]
    return out, items, shrink


print("mutating", mutating())


def steps():
    out = []
    for step in (1, 2, 3, -1, -2, -5):
        out.append(list(range(-4, 5, step)) if step > 0 else list(range(4, -5, step)))
        part = []
        for i in range(0, 7 * step, step):
            part.append(i)
        out.append(part)
    big = 2 ** 62
    for i in range(big - 2, big + 1):
        out.append(i - big)
    for i in range(sys.maxsize - 2, sys.maxsize):
        out.append(i - sys.maxsize)
    for i in range(-sys.maxsize, -sys.maxsize + 6, 4):
        out.append(i + sys.maxsize)
    return out


print("steps", steps())


def gen(n):
    for i in range(n):
        for j in [i, i * 10]:
            yield j


def drive():
    out = []
    g1 = gen(3)
    g2 = gen(2)
    for a in range(3):
        out.append(next(g1))
        for b in g2:
            out.append(b)
        out.append(next(g1))
    out.append(list(g1))
    return out


print("generators", drive())


def raising():
    out = []
    for i in range(4):
        try:
            for j in range(3):
                if j == i:
                    raise ValueError(j)
                out.append((i, j))
        except ValueError as e:
            out.append(str(e))
    try:
        for i in range(3):
            for j in range(3):
                if i * j == 2:
                    raise KeyError(i)
    except KeyError:
        out.append("left at %d" % i)
    for i in range(3):
        out.append(i)
    return out


print("exceptions", raising())


def comprehensions():
    a = [i * j for i in range(3) for j in range(4)]
    b = [[x for x in range(i)] for i in range(4)]
    c = {k: [v for v in range(k)] for k in range(3)}
    d = sum(x for x in range(10))
    return a, b, c, d


print("comprehensions", comprehensions())


def continue_finally():
    out = []
    for i in range(5):
        try:
            if i % 2:
                continue
            out.append(i)
        finally:
            out.append(-i)
    return out


print("continue", continue_finally())


def loop_var_rebound():
    out = []
    for i in range(3):
        i = i * 100
        out.append(i)
    l = [1, 2, 3]
    for x in l:
        l = [9]
        out.append(x)
    return out


print("rebound", loop_var_rebound())

# --- globals kept by a function's code
G = 1


def read_g():
    return G


def set_g(v):
    global G
    G = v


def del_g():
    global G
    del G


def missing():
    try:
        read_g()
    except NameError as e:
        return str(e)
    return "found"


def rebinding():
    mod = sys.modules[__name__]
    ns = globals()
    out = [read_g()]
    set_g(2)
    out.append(read_g())
    ns["G"] = 3
    out.append(read_g())
    del ns["G"]
    out.append(missing())
    ns["G"] = 4
    out.append(read_g())
    ns.update(G=5)
    out.append(read_g())
    ns.pop("G")
    out.append(missing())
    ns.setdefault("G", 6)
    out.append(read_g())
    mod.G = 7
    out.append(read_g())
    setattr(mod, "G", 8)
    out.append(read_g())
    mod.__dict__["G"] = 9
    out.append(read_g())
    del_g()
    out.append(missing())
    set_g(10)
    out.append(read_g())
    delattr(mod, "G")
    out.append(missing())
    ns["G"] = 11
    out.append(read_g())
    exec("G = 12", ns)
    out.append(read_g())
    exec("del G", ns)
    out.append(missing())
    ns["G"] = 13
    out.append(read_g())
    return out


print("rebinding", rebinding())


G = 20
print("module level", read_g(), [read_g(), globals().__setitem__("G", 21), read_g(), globals().__delitem__("G"), missing()])
G = 22


def shadows_builtin():
    return len


before = shadows_builtin()
len = lambda x: -1
after = shadows_builtin()
del len
again = shadows_builtin()
print("builtin shadowed", before is again, after("ab"), again("ab"))

other = {"G": "other", "__builtins__": __builtins__}
f2 = types.FunctionType(read_g.__code__, other)
print("other globals", f2(), read_g(), f2(), read_g())
other["G"] = "changed"
print("other changed", f2(), read_g())
exec("G = 'exec'", other)
print("exec store", f2(), read_g())
exec("G = 'exec here'")
print("exec here", read_g())


def counter():
    global N
    N += 1
    return N


N = 0
print("global counter", [counter() for _ in range(5)], N)


def lookups(n):
    total = 0
    for i in range(n):
        total += G2 + i
        if i == 2:
            set_g2(100)
    return total


G2 = 1


def set_g2(v):
    global G2
    G2 = v


print("stores while reading", lookups(5), G2)


class C:
    G = "class"

    def m(self):
        return G


print("class body", C.G, C().m())


# --- methods kept by CALL_METHOD for the instance's class
class Base:
    def m(self):
        return "Base.m"

    def n(self):
        return "Base.n"


class Mid(Base):
    pass


class Leaf(Mid):
    def n(self):
        return "Leaf.n"


class Other:
    def m(self):
        return "Other.m"


def call_m(o):
    return o.m()


def methods():
    out = []
    leaf = Leaf()
    out.append(call_m(leaf))
    Base.m = lambda self: "patched Base.m"
    out.append(call_m(leaf))
    Mid.m = lambda self: "Mid.m"
    out.append(call_m(leaf))
    del Mid.m
    out.append(call_m(leaf))
    del Base.m
    try:
        call_m(leaf)
    except AttributeError as e:
        out.append(str(e))
    Base.m = lambda self: "Base.m again"
    out.append(call_m(leaf))
    leaf.m = lambda: "instance m"
    out.append(call_m(leaf))
    del leaf.m
    out.append(call_m(leaf))
    for o in (leaf, Other(), leaf, Other(), Base()):
        out.append(call_m(o))
    leaf.__class__ = Other
    out.append(call_m(leaf))
    leaf.__class__ = Leaf
    out.append(call_m(leaf))
    Leaf.__bases__ = (Other,)
    out.append(call_m(leaf))
    Leaf.__bases__ = (Mid,)
    out.append(call_m(leaf))
    Base.m = property(lambda self: lambda: "from a property")
    out.append(call_m(leaf))
    Base.m = staticmethod(lambda: "static")
    out.append(call_m(leaf))
    Base.m = classmethod(lambda cls: "class " + cls.__name__)
    out.append(call_m(leaf))
    setattr(Mid, "m", lambda self: "setattr Mid.m")
    out.append(call_m(leaf))
    out.append([o.n() for o in (Leaf(), Mid(), Leaf())])
    return out


print("methods", methods())


class Meta(type):
    pass


class WithMeta(metaclass=Meta):
    def m(self):
        return "WithMeta.m"


def meta_methods():
    w = WithMeta()
    out = [call_m(w)]
    WithMeta.m = lambda self: "WithMeta patched"
    out.append(call_m(w))
    Meta.m = lambda cls: "Meta.m"
    out.append(call_m(w))
    return out


print("metaclass", meta_methods())


# Constructors whose __init__ changes between calls (the VM keeps a
# class's __init__ while no class changes): each call must use the
# __init__ the class has at that moment.


class InitBase:
    def __init__(self, a):
        self.v = ("base", a)


class Kid(InitBase):
    pass


def make(cls, n):
    out = []
    for i in range(n):
        out.append(cls(i).v)
    return out


def ctor_rebind():
    out = []
    out.append(make(Kid, 2))

    def kid_init(self, a):
        self.v = ("kid", a)

    Kid.__init__ = kid_init
    out.append(make(Kid, 2))
    del Kid.__init__
    out.append(make(Kid, 2))

    def base_init(self, a):
        self.v = ("base2", a)

    InitBase.__init__ = base_init
    out.append(make(Kid, 2))
    setattr(InitBase, "__init__", lambda self, a: setattr(self, "v", ("lambda", a)))
    out.append(make(Kid, 2))
    return out


class InitOther:
    def __init__(self, a):
        self.v = ("other", a)


class Mixed(InitBase):
    pass


def ctor_bases():
    out = [make(Mixed, 1)]
    Mixed.__bases__ = (InitOther,)
    out.append(make(Mixed, 1))
    Mixed.__bases__ = (InitBase,)
    out.append(make(Mixed, 1))
    return out


class Plain:
    pass


def ctor_object_init():
    out = []
    for i in range(2):
        p = Plain()
        out.append(hasattr(p, "v"))

    def plain_init(self):
        self.v = "set"

    Plain.__init__ = plain_init
    for i in range(2):
        out.append(Plain().v)
    del Plain.__init__
    for i in range(2):
        out.append(hasattr(Plain(), "v"))
    return out


class Kw:
    def __init__(self, a, b=0):
        self.v = (a, b)


def ctor_keywords():
    out = []
    for i in range(2):
        out.append(Kw(i, b=i + 1).v)

    def kw_init(self, a, b=10, c=20):
        self.v = (a, b, c)

    Kw.__init__ = kw_init
    for i in range(2):
        out.append(Kw(i, b=i + 1).v)
        out.append(Kw(a=i, c=5).v)
    return out


def ctor_two_classes():
    # One call site, two classes in turn: each has its own __init__.
    class P:
        def __init__(self):
            self.v = "P"

    class Q:
        def __init__(self):
            self.v = "Q"

    out = []
    for cls in (P, Q, P, Q):
        out.append(cls().v)
    return out


def ctor_callable_init():
    class Init:
        def __call__(self, inst, a):
            inst.v = ("callable", a)

    class R:
        def __init__(self, a):
            self.v = ("R", a)

    out = [R(1).v]
    R.__init__ = Init()
    try:
        out.append(R(2).v)
    except TypeError as e:
        out.append("TypeError")
    return out


print("rebind", ctor_rebind())
print("bases", ctor_bases())
print("object init", ctor_object_init())
print("keywords", ctor_keywords())
print("two classes", ctor_two_classes())
print("callable init", ctor_callable_init())


# Class attributes read through an instance (the VM answers one that is no
# descriptor from the class attribute it keeps for the name while no class
# changes): each read must give what the general lookup gives.


class CBase:
    k = 1
    s = "base"
    t = (1, 2)
    n = None


class CKid(CBase):
    pass


def read_k(o, times):
    out = []
    for i in range(times):
        out.append(o.k)
    return out


def class_changes():
    o = CKid()
    out = [read_k(o, 2)]
    CBase.k = 2
    out.append(read_k(o, 2))
    CKid.k = 3
    out.append(read_k(o, 2))
    del CKid.k
    out.append(read_k(o, 2))
    o.k = "own"
    out.append(read_k(o, 2))
    del o.k
    out.append(read_k(o, 2))
    setattr(CBase, "k", 4)
    out.append(read_k(o, 2))
    out.append((o.s, o.t, o.n))
    return out


def dict_object():
    o = CKid()
    out = [read_k(o, 1)]
    d = o.__dict__
    d["k"] = "through __dict__"
    out.append(read_k(o, 2))
    del d["k"]
    out.append(read_k(o, 2))
    return out


def becomes_property():
    class R:
        v = 10

    r = R()
    out = []
    for i in range(2):
        out.append(r.v)
    R.v = property(lambda self: "prop")
    for i in range(2):
        out.append(r.v)
    del R.v
    R.v = 11
    for i in range(2):
        out.append(r.v)
    return out


def function_attr():
    class F:
        def f(self):
            return "method"
        g = 5

    o = F()
    out = []
    for name in ("f", "g", "f", "g"):
        v = getattr(o, name)
        out.append(v() if callable(v) else v)
    out.append(o.f())
    out.append(o.g)
    bound = o.f
    out.append(bound())
    out.append(bound.__self__ is o)
    F.g = lambda self: "now a method"
    out.append(o.g())
    return out


class Desc:
    def __get__(self, inst, owner):
        return ("desc", inst is not None)


class DataDesc:
    def __get__(self, inst, owner):
        return "data"

    def __set__(self, inst, value):
        pass


def descriptors():
    class H:
        d = Desc()
        dd = DataDesc()

    h = H()
    out = []
    for i in range(2):
        out.append(h.d)
        out.append(h.dd)
    h.__dict__["d"] = "own d"
    h.__dict__["dd"] = "own dd"
    out.append(h.d)
    out.append(h.dd)
    return out


class PlainHeld:
    pass


def class_valued():
    class Holder:
        plain = PlainHeld
        builtin = int

    h = Holder()
    out = []
    for i in range(2):
        out.append(h.plain.__name__)
        out.append(h.builtin.__name__)
    return out


def getattr_hooks():
    class GA:
        x = 1

        def __getattr__(self, name):
            return "missing " + name

    class GAB:
        x = 1

        def __getattribute__(self, name):
            return "always " + name

    a = GA()
    b = GAB()
    out = []
    for i in range(2):
        out.append(a.x)
        out.append(a.y)
        out.append(b.x)
    return out


def class_assign():
    class A:
        w = "A"

    class B:
        w = "B"

    o = A()
    out = []
    for i in range(2):
        out.append(o.w)
    o.__class__ = B
    for i in range(2):
        out.append(o.w)
    return out


def two_classes():
    class A:
        w = "A"

    class B:
        w = "B"

    def read(o):
        return o.w

    out = []
    for o in (A(), B(), A(), B()):
        out.append(read(o))
    return out


def builtin_subclasses():
    class MyList(list):
        tag = "list tag"

    class MyInt(int):
        tag = "int tag"

    class MyErr(Exception):
        code = 3

    class Slotted:
        __slots__ = ("a",)
        b = "class b"

    out = []
    for i in range(2):
        out.append(MyList([1]).tag)
        out.append(MyInt(5).tag)
        out.append(MyErr("m").code)
        out.append(Slotted().b)
    s = Slotted()
    s.a = 1
    out.append(s.a)
    return out


def special_names():
    class Doc:
        """The doc."""

        def __getattr__(self, name):
            return "getattr " + name

    d = Doc()
    out = []
    for i in range(2):
        out.append(d.__doc__)
        out.append(d.__module__)
        out.append(d.__class__.__name__)
        out.append(d.__qualname__)
        out.append(d.__name__)
    return out


def class_attr_missing():
    class M:
        gone = 1

    m = M()
    out = [m.gone]
    del M.gone
    try:
        out.append(m.gone)
    except AttributeError as e:
        out.append("AttributeError")
    return out


class ModuleLevel:
    z = "module"


mod_out = []
ml = ModuleLevel()
for i in range(2):
    mod_out.append(ml.z)
ModuleLevel.z = "changed"
mod_out.append(ml.z)

print("class changes", class_changes())
print("dict object", dict_object())
print("becomes property", becomes_property())
print("function attr", function_attr())
print("descriptors", descriptors())
print("class valued", class_valued())
print("getattr hooks", getattr_hooks())
print("class assign", class_assign())
print("two classes", two_classes())
print("builtin subclasses", builtin_subclasses())
print("special names", special_names())
print("class attr missing", class_attr_missing())
print("module level", mod_out)


# Property reads (the VM runs a getter that is a function as a call, with
# the class attribute it keeps for the name and whether the class has
# __getattr__ kept while no class changes): each read against what CPython
# gives.


class PBase:
    def __init__(self):
        self._v = "v"

    @property
    def v(self):
        return self._v

    @property
    def missing(self):
        raise AttributeError("from the getter")


def prop_read(o, name, times):
    out = []
    for i in range(times):
        try:
            out.append(getattr(o, name) if name != "v" and name != "missing" else (o.v if name == "v" else o.missing))
        except AttributeError as e:
            out.append(("AttributeError", str(e)))
    return out


def getattr_added():
    class G(PBase):
        pass

    g = G()
    out = [prop_read(g, "missing", 2)]
    G.__getattr__ = lambda self, name: "getattr " + name
    out.append(prop_read(g, "missing", 2))
    del G.__getattr__
    out.append(prop_read(g, "missing", 2))
    PBase.__getattr__ = lambda self, name: "base getattr " + name
    out.append(prop_read(g, "missing", 2))
    del PBase.__getattr__
    out.append(prop_read(g, "missing", 2))
    out.append(prop_read(g, "v", 2))
    return out


def replaced():
    class R:
        @property
        def p(self):
            return "first"

    r = R()
    out = []

    def get():
        return r.p

    for i in range(2):
        out.append(get())
    R.p = property(lambda self: "second")
    out.append(get())
    R.p = "plain"
    out.append(get())
    R.p = property(repr)
    out.append(get()[:3])
    R.p = property(None, lambda self, v: None)
    try:
        out.append(get())
    except AttributeError as e:
        out.append(("AttributeError", str(e)))
    return out


def slots_and_props():
    class SBase:
        @property
        def v(self):
            return "base prop"

    class S(SBase):
        __slots__ = ("v", "w")

        @property
        def x(self):
            return ("x prop", self.w)

    s = S()
    out = []
    try:
        out.append(s.v)
    except AttributeError as e:
        out.append(("AttributeError", str(e)))
    s.v = 1
    s.w = 2
    for i in range(2):
        out.append((s.v, s.w, s.x))
    return out


def instance_dict():
    class D:
        @property
        def p(self):
            return "prop wins"

    d = D()
    d.__dict__["p"] = "own"
    out = []
    for i in range(2):
        out.append(d.p)
    return out


def prop_two_classes():
    class A:
        @property
        def p(self):
            return "A prop"

    class B:
        def __init__(self):
            self.p = "B attr"

    class C:
        p = "C class attr"

    def get(o):
        return o.p

    out = []
    for o in (A(), B(), C(), A(), B(), C()):
        out.append(get(o))
    return out


def inherited():
    class Kid(PBase):
        pass

    class Over(PBase):
        @property
        def v(self):
            return "over"

    out = []
    for o in (Kid(), Over(), Kid(), Over()):
        out.append(o.v)
    PBase.v = property(lambda self: "base changed")
    for o in (Kid(), Over()):
        out.append(o.v)
    return out


print("getattr added", getattr_added())
print("replaced", replaced())
print("slots and props", slots_and_props())
print("instance dict", instance_dict())
print("two classes", prop_two_classes())
print("inherited", inherited())
