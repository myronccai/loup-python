class Vector:
    def __init__(self, x, y):
        self.x = x
        self.y = y

    def __add__(self, other):
        return Vector(self.x + other.x, self.y + other.y)

    def __sub__(self, other):
        return Vector(self.x - other.x, self.y - other.y)

    def __mul__(self, k):
        return Vector(self.x * k, self.y * k)

    def __rmul__(self, k):
        return self * k

    def __eq__(self, other):
        return isinstance(other, Vector) and self.x == other.x and self.y == other.y

    def __hash__(self):
        return hash((self.x, self.y))

    def __repr__(self):
        return f"Vector({self.x}, {self.y})"

    def __len__(self):
        return 2

    def __getitem__(self, i):
        return (self.x, self.y)[i]

    def __iter__(self):
        yield self.x
        yield self.y

    def __bool__(self):
        return self.x != 0 or self.y != 0

    def __lt__(self, other):
        return (self.x, self.y) < (other.x, other.y)


v = Vector(1, 2)
w = Vector(3, 4)
print(v + w, w - v, v * 3, 2 * v, v == Vector(1, 2), v != w)
print(len(v), v[0], v[-1], list(v), bool(Vector(0, 0)), {v: "a"}[Vector(1, 2)])
print(sorted([w, v, Vector(0, 9)]), max(v, w), tuple(w))


class Temperature:
    unit = "C"

    def __init__(self, celsius):
        self._celsius = celsius

    @property
    def fahrenheit(self):
        return self._celsius * 9 / 5 + 32

    @fahrenheit.setter
    def fahrenheit(self, value):
        self._celsius = (value - 32) * 5 / 9

    @staticmethod
    def describe():
        return "temperature"

    @classmethod
    def freezing(cls):
        return cls(0)


t = Temperature(100)
print(t.fahrenheit)
t.fahrenheit = 32
print(t._celsius, Temperature.describe(), Temperature.freezing().fahrenheit, t.unit)


class Base:
    def __init__(self):
        self.log = ["Base"]

    def hello(self):
        return "Base.hello"


class Left(Base):
    def __init__(self):
        super().__init__()
        self.log.append("Left")

    def hello(self):
        return "Left>" + super().hello()


class Right(Base):
    def __init__(self):
        super().__init__()
        self.log.append("Right")

    def hello(self):
        return "Right>" + super().hello()


class Diamond(Left, Right):
    def __init__(self):
        super().__init__()
        self.log.append("Diamond")


d = Diamond()
print(d.log, d.hello())
print([c.__name__ for c in Diamond.__mro__])
print(isinstance(d, Base), issubclass(Diamond, Right), issubclass(Base, Diamond))


class Counter:
    count = 0

    def __init__(self):
        Counter.count += 1
        self.id = Counter.count

    def __call__(self, x):
        return x * self.id

    def __contains__(self, item):
        return item == self.id

    def __str__(self):
        return f"Counter#{self.id}"


a = Counter()
b = Counter()
print(Counter.count, a(10), b(10), 2 in b, 1 in b, str(a), [str(b)])
print(hasattr(a, "id"), getattr(a, "missing", "dflt"), type(a).__name__)
setattr(a, "extra", 5)
print(a.extra, vars(a))
delattr(a, "extra")
print(hasattr(a, "extra"))


class Stack:
    def __init__(self):
        self.items = []

    def push(self, x):
        self.items.append(x)
        return self

    def pop(self):
        if not self.items:
            raise IndexError("pop from empty stack")
        return self.items.pop()


s = Stack().push(1).push(2).push(3)
print(s.pop(), s.pop(), s.items)
try:
    Stack().pop()
except IndexError as e:
    print("error:", e)


class Meta:
    __slots__ = ()

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__()
        cls.registered = True


class Plugin(Meta):
    pass


print(Plugin.registered)


class WithClassAttr:
    items = [1, 2, 3]
    doubled = [x * 2 for x in items]


print(WithClassAttr.doubled)


class Node:
    def __init__(self, value, children=None):
        self.value = value
        self.children = children or []

    def walk(self):
        yield self.value
        for child in self.children:
            yield from child.walk()


tree = Node(1, [Node(2, [Node(4)]), Node(3)])
print(list(tree.walk()))
print(Vector.__name__, Vector.__qualname__, Node.walk.__name__)


class Shape:
    def area(self):
        raise NotImplementedError

    def __repr__(self):
        return f"{type(self).__name__}(area={self.area():.2f})"


class Circle(Shape):
    def __init__(self, r):
        self.r = r

    def area(self):
        return 3.141592653589793 * self.r ** 2


class Square(Shape):
    def __init__(self, s):
        self.s = s

    def area(self):
        return self.s * self.s


print([Circle(1), Square(2)], sorted([Circle(2), Square(3)], key=lambda s: s.area()))


# super objects: bound and unbound, their members, __get__, copying and
# pickling, and super's argument checks.
import copy
import pickle


class SA:
    def f(self):
        return "SA"


class SB(SA):
    def f(self):
        return "SB" + super().f()

    def same_class(self):
        nonlocal __class__
        __class__ = SB
        return super().f()


def attempt(label, fn):
    try:
        print(label, fn())
    except Exception as e:
        print(label, type(e).__name__, e)


sb = SB()
bound = super(SB, sb)
print("super members", bound.__thisclass__.__name__, bound.__self__ is sb, bound.__self_class__.__name__, bound.f())
unbound = super(SB)
print("unbound", repr(unbound), unbound.__self__, unbound.__self_class__, repr(super(SB, None)))
attempt("unbound lookup", lambda: unbound.f)
print("unbound get", unbound.__get__(sb).f(), bound.__get__(sb) is bound)
attempt("get none none", lambda: unbound.__get__(None))
attempt("set member", lambda: setattr(bound, "__self__", 1))
attempt("del member", lambda: delattr(bound, "__thisclass__"))
attempt("set other", lambda: setattr(bound, "x", 1))
attempt("arg type", lambda: super(1))
attempt("three args", lambda: super(SB, sb, 1))
attempt("keyword", lambda: super(SB, obj=sb))
print("reduce", bound.__reduce__ == sb.__reduce__, bound.__reduce__()[1])
print("copies", copy.copy(bound) is bound, copy.deepcopy(bound).f())
print("pickled", pickle.loads(pickle.dumps(bound)).__thisclass__.__name__,
      pickle.loads(pickle.dumps(unbound)).__self__)
print("same class cell", sb.same_class())


# A method a decorator replaced without functools.wraps never reaches the
# class, but its __class__ cell still holds the class whose body defined it.
import types


def plain_cache(method):
    def wrapper(self, *args):
        bound = types.MethodType(method, self)
        return bound(*args)
    return wrapper


class Folded(str):
    @plain_cache
    def lower(self):
        return "folded:" + super().lower()

    @plain_cache
    def nested(self):
        def inner():
            return __class__.__name__
        return inner()


print("wrapped cell", Folded("ABC").lower(), Folded("x").nested())


# Subclasses of super: their instances look up past the class as super does,
# bind as descriptors (type(self)(cls, obj)) and keep their own attributes.
class mysuper(super):
    def __init__(self, *args):
        return super(mysuper, self).__init__(*args)


class SE(SB):
    def f(self):
        return "SE" + mysuper(SE, self).f()


class SF(SE):
    def f(self):
        s = self.__super
        return "SF[%s]" % s.__class__.__name__ + s.f()


SF._SF__super = mysuper(SF)
print("super subclass", SE().f(), SF().f(), type(SF.__dict__["_SF__super"]).__name__)


class plainsuper(super):
    pass


ps = plainsuper(SB, sb)
print("plain subclass", ps.__class__.__name__, repr(ps).split(" at ")[0], ps.__thisclass__.__name__, ps.f())
print("uninitialized", repr(plainsuper.__new__(plainsuper)))
attempt("subclass missing", lambda: ps.nothing)
attempt("init non-super", lambda: super.__init__(1, SB))
SG = type("SG", (SA,), {"sup": super(SA)})
print("unbound class attr", type(SG().sup).__name__, SG().sup.__self_class__.__name__, SG.sup.__self__)


# A metaclass's mro() sees the class's namespace, as type.__new__ fills it
# before PyType_Ready orders the class.
class MroMeta(type):
    def mro(cls):
        print("mro sees", sorted(k for k in cls.__dict__ if not k.startswith("__")))
        return super().mro()


class Ordered(metaclass=MroMeta):
    def f(self):
        return __class__.__name__


print("mro class", Ordered().f())


# Rich comparisons ignore a comparison method whose lookup fails (a
# property whose getter raises): == falls back to identity.
def raising_getter(self):
    raise AttributeError("raising getter")


class BadEq:
    __eq__ = property(raising_getter)
    __lt__ = property(raising_getter)


bad = BadEq()
attempt("bad eq", lambda: (bad == bad, BadEq() == BadEq(), BadEq() != BadEq()))
attempt("bad lt", lambda: BadEq() < BadEq())


# A method hashes by its object's identity and its function, so each
# lookup's new method object hashes alike (the object's __hash__ is
# not called).
class Unhashable:
    def f(self):
        pass

    def __eq__(self, other):
        return True

    def __hash__(self):
        raise TypeError("unhashable")


u = Unhashable()
print("method hash", hash(u.f) == hash(u.f), u.f == u.f, u.f == Unhashable().f, len({u.f, u.f}))


# type.__call__ is type's own slot: it makes an instance without the
# metaclass's __call__, which may call it.
class CountingMeta(type):
    calls = 0

    def __call__(cls, *args, **kwargs):
        CountingMeta.calls += 1
        return type.__call__(cls, *args, **kwargs)


class Counted(metaclass=CountingMeta):
    def __init__(self, obj):
        self.obj = obj


print("type.__call__", Counted(5).obj, type.__call__(Counted, obj=6).obj, CountingMeta.calls, type.__call__(type, 1))
attempt("type.__call__ non-type", lambda: type.__call__(1))
attempt("type.mro non-type", lambda: type.mro(1))
