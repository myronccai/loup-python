# Method calls through super() (the VM runs a function super finds past its
# class, in a class statement's class, as a method call of the instance)
# and those it leaves to the general lookup: each against CPython.
import sys
import traceback


class SA:
    def __init__(self, tag="A"):
        self.trail = [tag]

    def who(self, *rest, sep="-"):
        return sep.join(("SA",) + rest)

    @property
    def prop(self):
        return "SA prop"

    plain = "SA plain"

    @staticmethod
    def st(x):
        return ("static", x)

    @classmethod
    def cm(cls, x):
        return ("classmethod", cls.__name__, x)


class SB(SA):
    def __init__(self):
        super().__init__("B")
        self.trail.append("B done")

    def who(self, *rest, sep="-"):
        return super().who("SB", *rest, sep=sep)


class SC(SA):
    def who(self, *rest, sep="-"):
        return super().who("SC", *rest, sep=sep)


class SD(SB, SC):
    def __init__(self):
        super().__init__()
        self.trail.append("D done")

    def who(self, *rest, sep="-"):
        return super(SD, self).who("SD", *rest, sep=sep)

    def others(self):
        out = [super().prop, super().plain, super().st(1), super().cm(2)]
        out.append(super().__thisclass__.__name__)
        out.append(type(super().__self__).__name__)
        out.append(super().__self_class__.__name__)
        return out


class DA:
    def path(self, tag):
        return ["A" + tag]


class DB(DA):
    def path(self, tag):
        return super().path(tag) + ["B"]


class DC(DA):
    def path(self, tag):
        return super().path(tag) + ["C"]


class DD(DB, DC):
    def path(self, tag):
        return super().path(tag) + ["D"]


def diamond():
    out = []
    for i in range(2):
        out.append(DD().path(str(i)))
    out.append(DB().path("b"))
    out.append(DC().path("c"))
    return out


def chains():
    d = SD()
    out = [d.trail, d.who(), d.who("x", sep="+"), SD.__mro__[1].__name__]
    out.append(d.others())
    return out


class Lst(list):
    def append(self, x):
        super().append(x * 2)
        return len(self)


class Obj:
    def __init__(self, *a):
        super().__init__(*a)

    def __repr__(self):
        return "Obj:" + super().__repr__()[:5]


def builtin_next():
    out = []
    l = Lst()
    out.append([l.append(1), l.append(2), list(l)])
    out.append(repr(Obj()))
    try:
        Obj(1)
    except TypeError as e:
        out.append(("TypeError", str(e)))
    return out


class Meta(type):
    def make(cls):
        return super().__call__()


class WithMeta(metaclass=Meta):
    pass


class New:
    def __new__(cls, *a):
        inst = super().__new__(cls)
        inst.made = "by __new__"
        return inst


class Sub(New):
    @classmethod
    def build(cls):
        return super().build_base() if hasattr(super(), "build_base") else ("no build_base", cls.__name__)


def class_supers():
    return [type(WithMeta.make()).__name__, New().made, Sub.build()]


class Swap:
    def m(self):
        return "first"


class SwapKid(Swap):
    def m(self):
        return ("kid", super().m())


def replaced_between():
    k = SwapKid()
    out = [k.m()]
    Swap.m = lambda self: "second"
    out.append(k.m())
    del Swap.m
    try:
        out.append(k.m())
    except AttributeError as e:
        out.append(("AttributeError", str(e)))
    Swap.m = "not callable"
    try:
        out.append(k.m())
    except TypeError as e:
        out.append(("TypeError", str(e)))
    return out


class Raiser:
    def boom(self):
        raise ValueError("in base")


class RaiserKid(Raiser):
    def boom(self):
        return super().boom()


def raised():
    try:
        RaiserKid().boom()
    except ValueError:
        return [fs.name for fs in traceback.extract_tb(sys.exc_info()[2])]
    return None


class GenBase:
    def items(self):
        yield 1
        yield 2


class GenKid(GenBase):
    def items(self):
        yield 0
        yield from super().items()

    def frame_back(self):
        return super().caller()


class GenBase2(GenBase):
    def caller(self):
        return sys._getframe(1).f_code.co_name


class GenKid2(GenKid, GenBase2):
    pass


def generators():
    return [list(GenKid().items()), GenKid2().frame_back()]


class Deep0:
    def __init__(self, n):
        self.n = [n]


class Deep1(Deep0):
    def __init__(self, n):
        super().__init__(n + 1)
        self.n.append(1)


class Deep2(Deep1):
    def __init__(self, n):
        super().__init__(n + 1)
        self.n.append(2)


class Deep3(Deep2):
    def __init__(self, n):
        super().__init__(n + 1)
        self.n.append(3)


class InitSub:
    seen = []

    def __init_subclass__(cls, **kw):
        InitSub.seen.append((cls.__name__, kw))
        super().__init_subclass__()


class InitSubKid(InitSub, flag=1):
    pass


def loops():
    out = []
    for i in range(3):
        out.append(Deep3(i).n)
    return out


print("diamond", diamond())
print("chains", chains())
print("builtin next", builtin_next())
print("class supers", class_supers())
print("replaced", replaced_between())
print("raised", raised())
print("generators", generators())
print("loops", loops())
print("init subclass", InitSub.seen)
