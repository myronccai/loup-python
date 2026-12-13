# super() reaching a builtin type: a builtin type's method is called on
# the instance's builtin value (Interp.vmSuperNative), and super().__init__()
# with no arguments that reaches object's does nothing
# (Interp.vmSuperInitIsObject). What any class on the way defines, other
# builtin bases and the errors take the general lookup, as in CPython.
from collections import OrderedDict, defaultdict, Counter, UserDict


def attempt(label, fn):
    try:
        print(label, repr(fn()))
    except Exception as e:
        print(label, type(e).__name__ + ":", e)


class LogDict(dict):
    def __init__(self, *args, **kw):
        self.log = []
        super().__init__(*args, **kw)

    def __setitem__(self, k, v):
        self.log.append(("set", k))
        super().__setitem__(k, v)

    def __getitem__(self, k):
        self.log.append(("get", k))
        return super().__getitem__(k)

    def __delitem__(self, k):
        self.log.append(("del", k))
        super().__delitem__(k)

    def get(self, k, default=None):
        self.log.append(("get()", k))
        return super().get(k, default)

    def setdefault(self, k, default=None):
        return super().setdefault(k, default)

    def pop(self, k, *default):
        return super().pop(k, *default)

    def update(self, *args, **kw):
        self.log.append(("update",))
        super().update(*args, **kw)


d = LogDict(a=1)
d["b"] = 2
print(d["a"], d.get("b"), d.get("zz", "dflt"), d.setdefault("c", 3), d.setdefault("a", 9))
del d["c"]
d.update({"e": 5}, f=6)
print(d, d.pop("e"), d.pop("nope", "gone"), dict(d), d.log)
attempt("missing", lambda: d["missing"])
attempt("del missing", lambda: d.__delitem__("missing"))
attempt("pop missing", lambda: d.pop("missing"))
attempt("too many", lambda: d.get(1, 2, 3))
print(type(d).__name__, isinstance(d, dict), len(d), list(d.keys()))


class Stack(list):
    def append(self, v):
        super().append(v * 10)

    def extend(self, vs):
        super().extend(reversed(vs))

    def pop(self, *i):
        return ("popped", super().pop(*i))

    def __getitem__(self, i):
        return super().__getitem__(i)

    def __len__(self):
        return super().__len__() + 100


s = Stack([1])
s.append(2)
s.extend([3, 4])
print(list(s), s.pop(), s.pop(0), s[0], s[-1:], len(s), s.index(40) if 40 in s else None)
attempt("pop empty", lambda: Stack().pop())
attempt("index", lambda: s[99])


# A class between that defines the name takes over; one that does not
# passes through.
class Mid(dict):
    def __setitem__(self, k, v):
        super().__setitem__(k, ("mid", v))


class Top(Mid):
    def __setitem__(self, k, v):
        super().__setitem__(k, ("top", v))


class Pass(Mid):
    pass


class Below(Pass):
    def __setitem__(self, k, v):
        super().__setitem__(k, ("below", v))


t, b = Top(), Below()
t["x"] = 1
b["y"] = 2
print(t, b)


# A class between whose attribute is not a function (a builtin's method).
class AliasMid(dict):
    __getitem__ = dict.get


class AliasTop(AliasMid):
    def __getitem__(self, k):
        return super().__getitem__(k)


print(AliasTop(a=1)["a"], AliasTop(a=1)["zz"])


# Builtin bases other than dict and list, and dict's own subclasses.
class OD(OrderedDict):
    def __setitem__(self, k, v):
        super().__setitem__(k, v)

    def move(self, k):
        super().move_to_end(k, last=False)


od = OD(a=1, b=2)
od["c"] = 3
od.move("c")
print(list(od), type(od).__name__)


class DD(defaultdict):
    def __getitem__(self, k):
        return super().__getitem__(k)


dd = DD(list)
dd["q"].append(1)
print(dict(dd), dd["missing"], sorted(dd))


class Cnt(Counter):
    def update(self, *a, **k):
        super().update(*a, **k)


c = Cnt("abca")
c.update("aa")
print(sorted(c.items()))


class UD(UserDict):
    def __setitem__(self, k, v):
        super().__setitem__(k, v * 2)


u = UD()
u["k"] = 4
print(u.data)


class MySet(set):
    def add(self, v):
        super().add(v)
        return "added"


class MyStr(str):
    def upper(self):
        return "<" + super().upper() + ">"

    def __add__(self, other):
        return MyStr(super().__add__(other))


ms = MySet()
print(ms.add(1), ms, MyStr("ab").upper(), type(MyStr("a") + "b").__name__)


# The name changed on a class after calls: each call sees it.
class Grow(dict):
    def __setitem__(self, k, v):
        super().__setitem__(k, v)


class Child(Grow):
    def __setitem__(self, k, v):
        super().__setitem__(k, v)


ch = Child()
ch["a"] = 1
Grow.__setitem__ = lambda self, k, v: dict.__setitem__(self, k, ("patched", v))
ch["b"] = 2
del Grow.__setitem__
ch["c"] = 3
print(ch)


# super().__init__() reaching object's.
class Plain:
    def __init__(self):
        super().__init__()
        self.ok = True


class Mixin:
    def __init__(self):
        print("Mixin.__init__")
        super().__init__()


class UsesMixin(Mixin):
    def __init__(self):
        print("UsesMixin.__init__")
        super().__init__()


class Diamond(Plain, Mixin):
    pass


print(Plain().ok, UsesMixin().__class__.__name__, Diamond().ok)


class WithArgs:
    def __init__(self, a):
        super().__init__(a)


class WithKw:
    def __init__(self):
        super().__init__(x=1)


class StaticInit:
    @staticmethod
    def __init__(*a):
        print("static init", len(a))


class UsesStatic(StaticInit):
    def __init__(self):
        super().__init__()


UsesStatic()
print(dict(a=1, b=2), dict(), dict(x=[1], y=None)["x"], type(LogDict(k=1)).__name__, AliasTop(q=2))
attempt("set keywords", lambda: set(a=1))
attempt("object init args", lambda: WithArgs(1))
attempt("object init kw", lambda: WithKw())


class LateInit:
    def __init__(self):
        super().__init__()
        self.done = "late"


class Base2:
    pass


class Sub2(Base2):
    def __init__(self):
        super().__init__()
        self.done = getattr(self, "done", "none")


print(Sub2().done)
Base2.__init__ = lambda self: setattr(self, "done", "Base2 init")
print(Sub2().done)
del Base2.__init__
print(Sub2().done)


class Err(Exception):
    def __init__(self, msg):
        super().__init__(msg, "extra")


class IntSub(int):
    def __init__(self, v):
        super().__init__()
        self.tag = v


print(Err("m").args, IntSub(5), IntSub(5).tag)


class Slotted:
    __slots__ = ("v",)

    def __init__(self):
        super().__init__()
        self.v = 1


print(Slotted().v)


# super() kept and called later, and with explicit arguments.
class Keep(dict):
    def sup(self):
        return super()

    def explicit(self, k, v):
        super(Keep, self).__setitem__(k, v)


kp = Keep()
sp = kp.sup()
sp.__setitem__("x", 1)
kp.explicit("y", 2)
print(kp, sp.__getitem__("x"), sp.get("y"), sp.__len__())
