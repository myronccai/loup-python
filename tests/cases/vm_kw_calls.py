# Calls with keyword arguments that the VM arranges as positional calls
# (Interp.vmKwArrange, vmMethodKwArrange): functions, methods of an
# instance's class, functions found on a class, and classes whose call
# only runs __init__; the parameter order kept per call site (KwMemo)
# across sites, functions and changed defaults; and every case that must
# still go the general way, with its errors.
import dataclasses
import sys


def errors(*calls):
    for call in calls:
        try:
            print("ok", repr(call()))
        except Exception as e:
            print(type(e).__name__ + ":", e)


def f(a, b, c=3):
    return (a, b, c)


class Box:
    def __init__(self, x, y=10, z=None):
        self.x = x
        self.y = y
        self.z = z

    def m(self, a, b=2):
        return (self.x, a, b)

    def tail(self, *, k=1):
        return (self.x, k)

    @staticmethod
    def st(a, b=5):
        return ("st", a, b)

    @classmethod
    def cm(cls, a, b=6):
        return (cls.__name__, a, b)

    def __repr__(self):
        return f"Box({self.x}, {self.y}, {self.z})"


print("--- functions")
print(f(a=1, b=2), f(b=2, a=1), f(1, c=9, b=8), f(1, 2, c=0), f(c=7, a=5, b=6))
errors(lambda: f(1, a=2), lambda: f(a=1), lambda: f(1, 2, d=4), lambda: f(b=1, c=2), lambda: f(1, 2, 3, c=4))

print("--- methods")
b = Box(1)
print(b.m(a=2), b.m(b=3, a=4), b.m(5, b=6), Box.m(b, a=7), Box.m(self=b, a=8), Box.m(b, b=1, a=0))
errors(lambda: b.m(self=b, a=1), lambda: b.m(c=1), lambda: b.m(1, a=2), lambda: b.m(b=2), lambda: b.tail(k=5),
       lambda: b.tail(j=5))
print(b.st(a=1), b.st(b=2, a=3), Box.st(a=4), b.cm(a=1), Box.cm(b=2, a=3))


def other(a, b=2):
    return ("own", a, b)


b.m = other
print(b.m(a=1), b.m(b=5, a=6))
del b.m
print(b.m(a=1))

print("--- constructors")
print(Box(x=1), Box(y=2, x=3), Box(4, z=5), Box(z=6, y=7, x=8), Box(x=Box(x=0)))
errors(lambda: Box(y=1), lambda: Box(1, x=2), lambda: Box(w=1), lambda: Box(self=1, x=2), lambda: Box())


class Sub(Box):
    def __init__(self, x, w=0):
        super().__init__(x=x, z=w)


print(Sub(x=1), Sub(w=2, x=3), Sub(x=4).m(a=5))


class WithNew:
    def __new__(cls, *args, **kwargs):
        print("new", args, kwargs)
        return super().__new__(cls)

    def __init__(self, a, b=2):
        self.a = a
        self.b = b


w = WithNew(a=1, b=3)
print(w.a, w.b)


class Meta(type):
    def __call__(cls, *args, **kwargs):
        print("meta call", args, kwargs)
        return super().__call__(*args, **kwargs)


class ByMeta(metaclass=Meta):
    def __init__(self, a, b=2):
        self.a = a
        self.b = b


m = ByMeta(b=4, a=5)
print(m.a, m.b)


@dataclasses.dataclass
class Point:
    x: int
    y: int = 0


@dataclasses.dataclass(kw_only=True)
class Opts:
    level: int = 1
    name: str = "n"


print(Point(x=1), Point(y=2, x=3), Opts(name="a"), Opts(level=4, name="b"))
errors(lambda: Point(z=1), lambda: Opts(1))


class Err(Exception):
    def __init__(self, msg, code=0):
        super().__init__(msg)
        self.code = code


e = Err(msg="bad", code=3)
print(repr(e), e.code, dict(a=1, b=2), int("ff", base=16), sorted([3, 1, 2], reverse=True))

print("--- one site, several functions")


def g1(a, b=1):
    return ("g1", a, b)


def g2(b, a=9):
    return ("g2", a, b)


def g3(x, a=0, b=0):
    return ("g3", x, a, b)


for fn in (g1, g2, g1, g2):
    print(fn(a=1, b=2), fn(b=3, a=4))
errors(lambda: g3(a=1, b=2), lambda: [fn(a=1, b=2) for fn in (g1, g3)])

print("--- defaults changed after a call")


def h(a, b=1, c=2):
    return (a, b, c)


for k in range(2):
    print(h(a=0), h(c=5, a=1))
h.__defaults__ = (10, 20)
print(h(a=0), h(c=5, a=1))
h.__defaults__ = (30,)
print(h(a=0, b=1))
errors(lambda: h(a=0))
h.__defaults__ = None
errors(lambda: h(a=0), lambda: h(a=0, b=1))
print(h(a=0, b=1, c=2))

print("--- positional-only and other kinds")


def po(a, /, b, c=3):
    return (a, b, c)


def kw(a, *, b, c=3):
    return (a, b, c)


def var(a, *rest, b=2, **more):
    return (a, rest, b, more)


print(po(1, b=2), po(1, c=4, b=5), kw(a=1, b=2), kw(1, c=0, b=9), var(a=1), var(1, 2, b=3, d=4))
errors(lambda: po(a=1, b=2), lambda: kw(1, 2), lambda: kw(a=1))

print("--- methods the class does not give")


class Dyn:
    def __getattr__(self, name):
        return lambda **kw: (name, kw)


class Slotted:
    __slots__ = ("v",)

    def __init__(self, v):
        self.v = v

    def get(self, default=None):
        return (self.v, default)


print(Dyn().anything(a=1), Slotted(v=3).get(default=4), "a-b".split(sep="-"), [3, 1].index(1, 0), {"k": 1}.get("k"))
errors(lambda: "x".split(bad=1), lambda: Slotted(w=1))

print("--- recursion, tracebacks and frames")


def depth(n, acc=0):
    if n == 0:
        return acc
    return depth(n=n - 1, acc=acc + n)


print(depth(n=50), depth(acc=1, n=3))


def where(tag=""):
    return (tag, sys._getframe().f_code.co_name, sys._getframe(1).f_code.co_name)


def caller():
    return where(tag="t")


print(caller())


def raiser(a, b=0):
    return a / b


try:
    raiser(b=0, a=1)
except ZeroDivisionError as ex:
    tb = ex.__traceback__
    names = []
    while tb is not None:
        names.append(tb.tb_frame.f_code.co_name)
        tb = tb.tb_next
    print("ZeroDivisionError", names)

print("--- re.sub and friends")
import re

text = "alpha  beta\tgamma \n delta   "
print(repr(re.sub(r"\s+", " ", text)), re.subn(r"\s+", "_", text), re.subn(r"\s+", "_", text, count=2))
print(repr(re.sub(r"(\w)(\w*)", r"\2\1", text)), repr(re.sub(r"(?P<w>\w+)", r"<\g<w>>", text)))
print(re.sub(r"x*", "-", "abxd"), re.subn(r"", "+", "ab"), re.sub(r"(a)|b", r"[\1]", "ab"))
print(re.sub(r"\d", lambda mo: str(int(mo.group()) * 2), "a1b2c3"), re.sub(b"a+", b"A", b"caaab"))
print(re.findall(r"(\w)(\d)?", "a1b c3"), re.split(r"(\s)", "a b  c"), [mo.span() for mo in re.finditer(r"\w+", text)])
p = re.compile(r"(\w+)@(\w+)")
mo = p.search("mail: me@host now")
print(mo.group(0), mo.groups(), mo.span(2), p.match("me@x"), p.fullmatch("me@x").group(1), p.search("none"))
errors(lambda: re.sub(r"(a)", r"\2", "a"), lambda: re.sub(r"a", 1, "a"), lambda: re.sub(b"a", 1, b"a"),
       lambda: re.sub("a", None, "a"), lambda: re.subn(b"a", 2.5, b"a"))
