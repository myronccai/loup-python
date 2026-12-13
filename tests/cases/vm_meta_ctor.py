# Calls of classes whose metaclass has no __call__ of its own (ABCMeta and
# others), and of classes with an empty __abstractmethods__, which the VM
# runs as it runs a plain class's (PyRuntime.ctorIsPlain, CALL_VER).
import abc


def attempt(fn, *args, **kwargs):
    try:
        result = fn(*args, **kwargs)
    except Exception as e:
        result = (type(e).__name__, str(e))
    return result


class Shape(abc.ABC):
    @abc.abstractmethod
    def area(self):
        ...


class Square(Shape):
    def __init__(self, side, scale=1):
        self.side = side * scale

    def area(self):
        return self.side ** 2


def make(cls, *args, **kwargs):
    return cls(*args, **kwargs)


print(Square.__abstractmethods__, Shape.__abstractmethods__)
for i in range(3):
    print(Square(i).area(), Square(side=i, scale=2).area(), make(Square, i).area())
print(attempt(Shape))
print(attempt(make, Shape))


def kind(fn, *args):
    made = attempt(fn, *args)
    if isinstance(made, tuple):
        return made
    return type(made).__name__


# Made abstract after calls, then concrete again.
for value in (frozenset({"area"}), frozenset(), ("x",), (), ["y"], [], {"z"}):
    Square.__abstractmethods__ = value
    print(repr(value), kind(Square, 2), kind(make, Square, 3))
Square.__abstractmethods__ = frozenset()
print(Square(4).area())


# A subclass of an abstract class whose own set is empty.
class Mid(Shape):
    pass


class Leaf(Mid):
    def area(self):
        return 1


print(attempt(Mid), Leaf().area(), Leaf.__abstractmethods__)


# A metaclass with no __call__, then one given a __call__ and losing it.
class Meta(type):
    pass


class Thing(metaclass=Meta):
    def __init__(self, v):
        self.v = v


def build(v):
    return Thing(v)


print(build(1).v, Thing(v=2).v)


def meta_call(cls, *args, **kwargs):
    print("Meta.__call__", cls.__name__, args, kwargs)
    return type.__call__(cls, *args, **kwargs)


Meta.__call__ = meta_call
print(build(3).v, Thing(v=4).v)
del Meta.__call__
print(build(5).v, Thing(v=6).v)


# A base of the metaclass given a __call__.
class Mixin:
    pass


class Meta2(Mixin, type):
    pass


class Other(metaclass=Meta2):
    def __init__(self, v):
        self.v = v


def build2(v):
    return Other(v)


print(build2(1).v)
Mixin.__call__ = lambda cls, *a: "mixin call"
print(build2(2))
del Mixin.__call__
print(build2(3).v)


# A metaclass whose __call__ goes through super(), one that changes the
# arguments, and a class with its own __new__ under a metaclass.
class Counting(type):
    count = 0

    def __call__(cls, *args, **kwargs):
        Counting.count += 1
        return super().__call__(*args, **kwargs)


class Counted(metaclass=Counting):
    def __init__(self, a, b=2):
        self.total = a + b


print([Counted(i).total for i in range(3)], Counted(1, b=5).total, Counting.count)


class WithNew(metaclass=Meta):
    def __new__(cls, v):
        print("WithNew.__new__", v)
        return super().__new__(cls)

    def __init__(self, v):
        self.v = v


print(WithNew(7).v)


# __init__ that returns a value, wrong arguments, and isinstance.
class Bad(Shape):
    def area(self):
        return 0

    def __init__(self):
        return 1


print(attempt(Bad), attempt(Square), attempt(Square, 1, 2, 3))
print(isinstance(Square(1), Shape), type(Thing(1)) is Thing)
