# Calls of instances whose class defines __call__ (Interp.vmInstCallArrange):
# the function runs as a frame of the calling loop, with the instance first,
# whatever its parameters; anything else is called as before.
import sys


class Adder:
    def __init__(self, base):
        self.base = base

    def __call__(self, x, y=10):
        return self.base + x + y


add = Adder(100)
total = 0
for i in range(5):
    total = total + add(i) + add(i, y=1) + add(i, 2)
print(total, add(1), add(1, 2), add(x=3))


class Varargs:
    def __call__(self, *args, **kwargs):
        return (len(args), sorted(kwargs.items()))


v = Varargs()
print(v(), v(1, 2), v(1, k=2), v(*[1, 2, 3]), v(**{"a": 1}))


class KwOnly:
    def __call__(self, a, *, scale=2):
        return a * scale


print(KwOnly()(4), KwOnly()(4, scale=3))


# A subclass's __call__, and the base's when the subclass has none.
class Base:
    def __call__(self):
        return "base"


class Child(Base):
    pass


class Override(Base):
    def __call__(self):
        return "override " + super().__call__()


print(Child()(), Override()())

# __call__ replaced, removed and added on the class after calls were made,
# on the class itself, on a base and by a new base.
def call_it(f, *args):
    try:
        return f(*args)
    except TypeError as e:
        return "TypeError: " + str(e)


class Late:
    def __call__(self):
        return "first"


late = Late()
print(call_it(late), call_it(late))
Late.__call__ = lambda self, n=1: n * 2
print(call_it(late), call_it(late, 21))
Late.__call__ = lambda self: "replaced"
print(call_it(late))
del Late.__call__
print(call_it(late))
Late.__call__ = lambda self: "back"
print(call_it(late))


class Later:
    pass


later = Later()
print(call_it(later))
Later.__call__ = lambda self: "added"
print(call_it(later))


class B1:
    def __call__(self):
        return "b1"


class B2:
    def __call__(self):
        return "b2"


class C1(B1):
    pass


c1 = C1()
print(call_it(c1))
B1.__call__ = lambda self: "b1 changed"
print(call_it(c1))
C1.__bases__ = (B2,)
print(call_it(c1))
C1.__call__ = lambda self: "c1 own"
print(call_it(c1), call_it(B2()))

# The instance's own __call__ attribute is not what a call runs.
class Own:
    def __call__(self):
        return "class"


own = Own()
own.__call__ = lambda: "instance"
print(own(), own.__call__())

# __call__ that is not a plain function.
class Static:
    __call__ = staticmethod(lambda x: ("static", x))


class ClassM:
    @classmethod
    def __call__(cls, x):
        return ("classmethod", cls.__name__, x)


class Inner:
    def __call__(self, x):
        return ("inner", x)


class ByObject:
    __call__ = Inner()


class ByBuiltin:
    __call__ = print


print(Static()(1), ClassM()(2), ByObject()(3))
ByBuiltin()("printed by a builtin __call__")

# A generator __call__, and a recursive one.
class Counter:
    def __call__(self, n):
        for i in range(n):
            yield i * i


print(list(Counter()(4)))


class Fact:
    def __call__(self, n):
        if n <= 1:
            return 1
        return n * self(n - 1)


print(Fact()(10))

# Wrong arguments: the function's own messages.
for args in ((), (1, 2, 3)):
    try:
        add(*args)
    except TypeError as e:
        print("TypeError", e)
try:
    add(1, z=2)
except TypeError as e:
    print("TypeError", e)

# An exception from __call__ shows its frame.
class Fails:
    def __call__(self, x):
        return 1 / x


try:
    Fails()(0)
except ZeroDivisionError as e:
    tb = e.__traceback__
    names = []
    while tb is not None:
        names.append(tb.tb_frame.f_code.co_name)
        tb = tb.tb_next
    print("ZeroDivisionError", names)

# The frame of __call__ sees its caller.
class Where:
    def __call__(self):
        return sys._getframe(1).f_code.co_name


def caller():
    return Where()()


print(caller())

# Instances of builtin subclasses with __call__.
class CallableList(list):
    def __call__(self, i):
        return self[i]


class CallableInt(int):
    def __call__(self, other):
        return self + other


print(CallableList([5, 6, 7])(1), CallableInt(40)(2))

# Calls made with the instance as an argument of map, sorted and a wrapper.
print(list(map(Adder(0), [1, 2, 3])), sorted([3, 1, 2], key=Adder(0)))
