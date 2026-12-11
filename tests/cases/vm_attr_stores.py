# Attribute stores and __slots__ reads the VM does itself
# (Interp.vmSetAttrFast, vmPropGetter): a plain instance store, a store or
# read of a __slots__ member, and every case that must still go the general
# way: __setattr__ on the class or a base, added or deleted later;
# properties and other descriptors; __class__ and __dict__; instances whose
# __dict__ has been asked for; exceptions; members copied under another
# name or onto another class; frozen and slotted dataclasses; tracing.
import sys
from dataclasses import dataclass, FrozenInstanceError


def attempt(label, fn):
    try:
        print(label, "->", repr(fn()))
    except Exception as e:
        print(label, "->", type(e).__name__ + ":", e)


class Plain:
    def __init__(self, a):
        self.a = a
        self.b = a * 2


p = Plain(3)
p.c = 9
p.a += 1
print("plain", p.a, p.b, p.c, sorted(vars(p).items()))


class Logged:
    def __setattr__(self, name, value):
        print("  Logged.__setattr__", name, value)
        object.__setattr__(self, name, value)


class LoggedChild(Logged):
    pass


lg = LoggedChild()
lg.x = 1
print("logged", lg.x)


class Late:
    pass


class LateChild(Late):
    pass


late = LateChild()
for i in range(3):
    late.v = i
print("before hook", late.v)


def hook(self, name, value):
    print("  hook", name, value)
    object.__setattr__(self, name, value * 10)


Late.__setattr__ = hook
late.v = 4
print("after hook", late.v)
del Late.__setattr__
late.v = 5
print("hook deleted", late.v)
LateChild.__setattr__ = hook
late.w = 6
print("on the child", late.w)
del LateChild.__setattr__
late.w = 7
print("child's deleted", late.w)


class WithProp:
    def __init__(self):
        self._x = 0

    @property
    def x(self):
        return self._x

    @x.setter
    def x(self, v):
        print("  setter", v)
        self._x = v

    @property
    def ro(self):
        return 1


wp = WithProp()
wp.x = 5
print("property", wp.x, wp._x)
attempt("read-only property", lambda: setattr(wp, "ro", 2))


class DataDesc:
    def __get__(self, obj, owner=None):
        return "got" if obj is not None else self

    def __set__(self, obj, value):
        print("  __set__", value)


class NonData:
    def __get__(self, obj, owner=None):
        return "nondata"


class Holder:
    d = DataDesc()
    n = NonData()
    c = classmethod(lambda cls: cls.__name__)
    s = staticmethod(lambda: "static")
    k = 10


h = Holder()
h.d = 1
h.n = 2
h.c = 3
h.s = 4
h.k = 5
print("descriptors", h.d, h.n, h.c, h.s, h.k, Holder.k, sorted(vars(h).items()))


class Other:
    def where(self):
        return "Other"


class First:
    def where(self):
        return "First"


f1 = First()
f1.__class__ = Other
print("__class__ store", f1.where(), type(f1).__name__)
f1.__dict__ = {"z": 1}
print("__dict__ store", f1.z, vars(f1))
f1.y = 2
print("after __dict__", vars(f1), f1.__dict__ is vars(f1))
q = Plain(1)
dq = q.__dict__
q.a = 100
q.new = "n"
print("dict asked first", dq, q.a, q.new)
dq["b"] = -1
print("dict written", q.b)


class MyError(Exception):
    def __init__(self, msg, code):
        super().__init__(msg)
        self.code = code


try:
    raise MyError("bad", 7)
except MyError as e:
    e.args = ("changed",)
    e.extra = 1
    e.__notes__ = ["n"]
    print("exception", e.args, e.code, e.extra, e.__notes__)


class S:
    __slots__ = ("a", "b")

    def __init__(self, a):
        self.a = a


s = S(1)
s.a += 1
s.b = "bee"
print("slots", s.a, s.b)
del s.b
attempt("unset slot", lambda: s.b)
attempt("no __dict__", lambda: setattr(s, "zz", 1))
attempt("slots vars", lambda: vars(s))


class SD:
    __slots__ = ("a", "__dict__")


sd = SD()
sd.a = 1
sd.other = 2
print("slots and __dict__", sd.a, sd.other, vars(sd))
sd.__dict__["more"] = 3
sd.a = 4
print("after __dict__ use", sd.a, sd.more, sorted(vars(sd)))


class Missing:
    __slots__ = ("a",)

    def __getattr__(self, name):
        return "missing " + name


m = Missing()
print("__getattr__ for an unset slot", m.a)
m.a = 1
print("set slot", m.a)


class SubS(S):
    pass


class PropOverSlot(S):
    @property
    def a(self):
        return "prop"

    @a.setter
    def a(self, v):
        print("  prop over slot", v)


ss = SubS(5)
print("subclass of slotted", ss.a)
pos = PropOverSlot(6)
pos.a = 7
print("property over a slot", pos.a)


class Renamed(S):
    pass


Renamed.alias = S.__dict__["a"]
r = Renamed(1)
r.alias = 42
print("member under another name", r.a, r.alias)


class Unrelated:
    pass


Unrelated.a = S.__dict__["a"]
attempt("member on an unrelated class", lambda: setattr(Unrelated(), "a", 1))
attempt("member read on an unrelated class", lambda: Unrelated().a)


class Cached:
    __slots__ = ("v", "w")


cs = Cached()
for i in range(3):
    cs.v = i
    _ = cs.v
print("cached slot", cs.v)
saved = Cached.__dict__["v"]
Cached.v = property(lambda self: "prop now", lambda self, val: print("  prop set", val))
cs.v = 5
print("after property", cs.v)
Cached.v = saved
cs.v = 6
print("member back", cs.v)
Cached.w = Cached.__dict__["v"]
cs.w = 8
print("w holds v's member", cs.v, cs.w)


class SA:
    __slots__ = ("x",)


class SB:
    __slots__ = ("x",)


class SC(SA):
    pass


sc = SC()
sc.x = 1
print("subclass of the owner", sc.x)
attempt("another class's member", lambda: SB.__dict__["x"].__get__(sc))


class Base1:
    __slots__ = ()


class Base2:
    @property
    def x(self):
        return "Base2.x"


class Moving(Base1):
    pass


mv = Moving()
mv.x = 1
print("before __bases__", mv.x)
Moving.__bases__ = (Base2,)
print("after __bases__", mv.x)
attempt("store after __bases__", lambda: setattr(mv, "x", 2))


@dataclass
class DC:
    x: int
    y: int = 0


@dataclass(slots=True)
class DS:
    x: int
    y: int = 0


@dataclass(frozen=True)
class DF:
    x: int


dc = DC(1)
dc.y = 2
ds = DS(3)
ds.y = 4
print("dataclasses", dc, ds)
attempt("frozen", lambda: setattr(DF(1), "x", 2))
attempt("slotted dataclass extra", lambda: setattr(ds, "z", 1))


class L(list):
    pass


lst = L([1])
lst.tag = "t"
print("list subclass", lst, lst.tag)


def fn():
    pass


fn.attr = 1
print("function attribute", fn.attr)
events = []


def tracer(frame, event, arg):
    events.append(event)
    return tracer


sys.settrace(tracer)
t1 = Plain(2)
t2 = S(8)
t2.b = 9
sys.settrace(None)
print("traced", t1.a, t2.a, t2.b, len(events) > 0)


def loop():
    o = Plain(0)
    so = S(0)
    for i in range(1000):
        o.a = i
        so.a = so.a + 1
    return o.a, so.a


print("loop", loop())

print("--- class attribute reads")


class Desc:
    def __get__(self, obj, owner):
        return ("Desc.__get__", obj, owner.__name__)


class DataDesc:
    def __get__(self, obj, owner):
        return "DataDesc.__get__"

    def __set__(self, obj, v):
        pass


class Base:
    inherited = "from Base"


class K(Base):
    """K's doc"""
    n = 1
    f = 1.5
    s = "str"
    b = b"bytes"
    t = (1, 2)
    l = [1]
    d = {"k": 1}
    z = None
    flag = True
    big = 2 ** 70
    lam = len
    nested = Base
    mro = "shadows type.mro"

    def meth(self):
        return "meth"

    @staticmethod
    def st():
        return "st"

    @classmethod
    def cm(cls):
        return "cm of " + cls.__name__

    @property
    def prop(self):
        return "prop"

    desc = Desc()
    data = DataDesc()


print(K.n, K.f, K.s, K.b, K.t, K.l, K.d, K.z, K.flag, K.big, K.lam, K.nested.__name__, K.mro, K.inherited)
print(K.meth is K.__dict__["meth"], K.meth(K()), K.st(), K.cm(), type(K.prop).__name__, K.desc, K.data, K.__doc__, K.__name__)
print(type(K.__dict__).__name__, K.__module__, K.__qualname__, [c.__name__ for c in K.__mro__], Base.mro()[0].__name__)
K.n = 2
K.added = "added later"
print(K.n, K.added)
del K.n
print(K.l is K.l, getattr(K, "n", "gone"))
try:
    K.missing
except AttributeError as e:
    print("AttributeError:", e)


class Meta(type):
    via_meta = "from the metaclass"

    @property
    def mprop(cls):
        return "metaclass property of " + cls.__name__

    def __getattr__(cls, name):
        return "Meta.__getattr__ " + name


class M(metaclass=Meta):
    own = "own"
    mprop = "shadowed by the metaclass property"


print(M.own, M.via_meta, M.mprop, M.anything)


class E(Exception):
    code = 7


class IntSub(int):
    tag = "intsub"


print(E.code, IntSub.tag, IntSub(3).tag)
sys.settrace(tracer)
print(K.s, K.inherited)
sys.settrace(None)
