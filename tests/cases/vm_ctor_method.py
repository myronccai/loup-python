# Calls of classes and methods that the VM runs as frames of the caller:
# __init__ for a plain class, a method that is a function of the class.


class Plain:
    pass


class Point:
    def __init__(self, x, y=10):
        self.x = x
        self.y = y

    def total(self, extra=0):
        return self.x + self.y + extra

    def swap(self):
        self = Point(self.y, self.x)
        return self.x


print("--- plain construction")
p = Plain()
print(type(p).__name__, isinstance(p, Plain))
pt = Point(1)
print(pt.x, pt.y)
pt = Point(1, 2)
print(pt.x, pt.y, pt.total(), pt.total(5), pt.total(extra=7), pt.swap())
print([Point(i).total() for i in range(4)])

print("--- argument errors")
for call in (lambda: Plain(1), lambda: Point(), lambda: Point(1, 2, 3), lambda: pt.total(1, 2), lambda: Plain(a=1)):
    try:
        call()
    except TypeError as e:
        print("TypeError:", e)


print("--- __init__ results")


class BadInit:
    def __init__(self):
        return 5


class GenInit:
    def __init__(self):
        yield 1


class NoneInit:
    def __init__(self, v):
        self.v = v
        return None


for cls in (BadInit, GenInit):
    for _ in range(2):
        try:
            cls()
        except TypeError as e:
            print("TypeError:", e)
print(NoneInit(3).v)


print("--- self rebound in __init__")


class Rebind:
    def __init__(self):
        self.tag = "first"
        self = None


r = Rebind()
print(type(r).__name__, r.tag)


print("--- an exception in __init__, then more calls")


class Fussy:
    made = 0

    def __init__(self, ok):
        if not ok:
            raise ValueError("not ok")
        Fussy.made += 1
        self.inner = Point(Fussy.made)


for ok in (True, False, True, False, True):
    try:
        f = Fussy(ok)
        print("made", Fussy.made, f.inner.total())
    except ValueError as e:
        print("ValueError:", e)


print("--- the class changes after it has been called")


class Shape:
    def __init__(self):
        self.kind = "init"

    def name(self):
        return "shape"


print(Shape().kind, Shape().name())


def new_with_mark(cls, *args):
    inst = object.__new__(cls)
    inst.mark = "new"
    return inst


Shape.__new__ = new_with_mark
s = Shape()
print(s.kind, s.mark)
del Shape.__new__
s = Shape()
print(s.kind, hasattr(s, "mark"))
Shape.__init__ = lambda self: setattr(self, "kind", "replaced")
print(Shape().kind)
del Shape.__init__
print(hasattr(Shape(), "kind"))
Shape.name = lambda self: "renamed"
print(Shape().name())
s = Shape()
s.name = lambda: "own"
print(s.name(), Shape().name())


class Base:
    def __init__(self):
        self.who = "base"


class Derived(Base):
    pass


print(Derived().who)
Base.__new__ = new_with_mark
print(Derived().mark)
del Base.__new__


print("--- classes that are not plain")
import abc


class Abstract(abc.ABC):
    @abc.abstractmethod
    def f(self):
        pass


class Meta(type):
    def __call__(cls, *args):
        inst = super().__call__(*args)
        inst.via = "meta"
        return inst


class WithMeta(metaclass=Meta):
    def __init__(self):
        self.done = True


class MyList(list):
    def __init__(self, n):
        super().__init__(range(n))


class MyErr(Exception):
    def __init__(self, a):
        super().__init__(a, a)


for _ in range(2):
    try:
        Abstract()
    except TypeError as e:
        print("TypeError:", e)
    w = WithMeta()
    print(w.done, w.via, MyList(3), MyErr(1).args)


print("--- methods of other kinds")


class Kinds:
    @staticmethod
    def st(a):
        return ("static", a)

    @classmethod
    def cl(cls, a):
        return (cls.__name__, a)

    def gen(self, n):
        for i in range(n):
            yield i

    def rec(self, n):
        return 1 if n < 2 else n * self.rec(n - 1)

    __call__ = lambda self, a: ("called", a)


k = Kinds()
print(k.st(1), k.cl(2), list(k.gen(3)), k.rec(10), k(4))
bound = k.rec
print(bound(5), Kinds.rec(k, 4))


print("--- recursion through constructors")


class Node:
    def __init__(self, depth):
        self.child = Node(depth - 1) if depth > 0 else None

    def depth(self):
        return 0 if self.child is None else 1 + self.child.depth()


print(Node(50).depth())


class Forever:
    def __init__(self):
        Forever()


try:
    Forever()
except RecursionError as e:
    print("RecursionError")
print(Node(3).depth())


print("--- static and class methods, functions through the class")


class Tools:
    scale = 2

    @staticmethod
    def double(a):
        return a * 2

    @classmethod
    def scaled(cls, a=1):
        return (cls.__name__, a * cls.scale)

    def plain(self, a):
        return ("plain", type(self).__name__, a)


class MoreTools(Tools):
    scale = 3


t = Tools()
m = MoreTools()
print(t.double(2), Tools.double(3), m.double(4), MoreTools.double(5))
print(t.scaled(2), Tools.scaled(), m.scaled(4), MoreTools.scaled(a=5))
print(Tools.plain(t, 1), Tools.plain(m, 2), MoreTools.plain(m, 3), Tools.plain("not a tool", 4))
t.double = lambda a: "instance " + str(a)
print(t.double(1), Tools().double(1))
for call in (lambda: Tools.double(), lambda: Tools.scaled(1, 2), lambda: Tools.plain(), lambda: m.double(1, 2)):
    try:
        call()
    except TypeError as e:
        print("TypeError:", e)
Tools.double = classmethod(lambda cls, a: (cls.__name__, a))
print(Tools.double(1), m.double(2))


print("--- properties")


class Temp:
    def __init__(self, c):
        self._c = c
        self.reads = 0

    @property
    def f(self):
        self.reads += 1
        return self._c * 9 / 5 + 32

    @property
    def broken(self):
        raise AttributeError("no such thing")

    @property
    def fails(self):
        return 1 / 0

    @property
    def nested(self):
        return Temp(self._c + 1).f


class Fallback(Temp):
    def __getattr__(self, name):
        return "fallback for " + name


class Override(Temp):
    f = "plain attribute"


tp = Temp(100)
print(tp.f, tp.f, tp.reads, tp.nested)
tp.__dict__["f"] = "in the instance"
print(tp.f)
try:
    tp.broken
except AttributeError as e:
    print("AttributeError:", e)
try:
    tp.fails
except ZeroDivisionError as e:
    print("ZeroDivisionError:", e)
fb = Fallback(0)
print(fb.f, fb.broken, fb.other)
print(Override(0).f, type(Temp.f).__name__)
Temp.f = property(lambda self: "replaced")
print(tp.f, fb.f)
del Temp.f
print(tp.f)


print("--- len")


class Sized:
    def __len__(self):
        return 7


class BadSized:
    def __len__(self):
        return -1


print(len("abc"), len([1, 2]), len({}), len(Sized()), len(range(10)))
for v in (5, BadSized()):
    try:
        len(v)
    except (TypeError, ValueError) as e:
        print(type(e).__name__ + ":", e)


def shadowed():
    len = lambda x: "mine"
    return len("abc")


print(shadowed())


print("--- keyword calls")


def kw(a, b=2, c=3):
    return (a, b, c)


def order(tag, seen=[]):
    seen.append(tag)
    return tag


print(kw(1, c=5), kw(a=1), kw(c=1, a=2, b=3), kw(1, 2, c=4), kw(b=order("b"), a=order("a")), order("x"))
print(order.__defaults__[0])
for call in (lambda: kw(1, a=2), lambda: kw(b=1), lambda: kw(1, d=4), lambda: kw(1, 2, 3, c=4)):
    try:
        call()
    except TypeError as e:
        print("TypeError:", e)
print(Point(y=1, x=2).total(extra=3), Tools.scaled(a=2), Node(depth=2).depth())


def gen_kw(a, b=1):
    yield a
    yield b


print(list(gen_kw(b=5, a=4)), list(gen_kw(a=0)))


def posonly(a, b=7, /, c=8):
    return (a, b, c)


print(posonly(1, c=2), posonly(1, 2, c=3))
for call in (lambda: posonly(1, b=2), lambda: posonly(a=1)):
    try:
        call()
    except TypeError as e:
        print("TypeError:", e)
