# A class's attribute read on the class (Interp.vmClassAttrFast), kept
# per name in the code (CodeObj.caVal) while no class changes, through a
# metaclass too; a class __dict__'s lookup of a name it lacks
# (PyRuntime.classDictEntry); the MRO of a class with one base; a class
# body's code object, the same each time the statement runs.
import enum
import sys


class Meta(type):
    def __setattr__(cls, name, value):
        super().__setattr__(name, value)


class K(metaclass=Meta):
    size = 1
    items = [1, 2]


def reads(cls, n=3):
    out = []
    for _ in range(n):
        out.append(cls.size)
    return out


print(reads(K), K.items is K.items)
K.size = 2
print(reads(K))
del K.size
try:
    K.size
except AttributeError as e:
    print("AttributeError", e)
K.size = 3
print(reads(K))


# One read site over several classes, plain and through a metaclass.
class A:
    size = "a"


class B(A):
    pass


class C(B, metaclass=Meta):
    size = "c"


print([cls.size for cls in (A, B, C, A, C, B)])
B.size = "b"
print([cls.size for cls in (A, B, C, A, C, B)])
del B.size
A.size = "a2"
print([cls.size for cls in (A, B, C, A, C, B)])


# A base put in after reads (__bases__ assignment).
class Old:
    pass


class New:
    size = "new"


class Mover(Old):
    pass


def mover_size():
    return getattr(Mover, "size", "none")


print(mover_size())
Mover.__bases__ = (New,)
print(mover_size(), Mover.__mro__[1].__name__)


# The metaclass's own attribute of the name: a property (a data
# descriptor) wins over the class's; a plain value or a method does not.
class PropMeta(type):
    @property
    def size(cls):
        return "meta property"


class ValueMeta(type):
    size = "meta value"

    def count(cls):
        return "meta method"


class P(metaclass=PropMeta):
    size = "class"


class V(metaclass=ValueMeta):
    size = "class"
    count = "class count"


class VOnly(metaclass=ValueMeta):
    pass


print(P.size, V.size, V.count, VOnly.size, VOnly.count())


# A metaclass that gets a property, a __getattribute__ or a __getattr__
# after reads were kept.
class LateMeta(type):
    pass


class L(metaclass=LateMeta):
    size = "class"


def late_reads():
    out = []
    for _ in range(2):
        out.append(L.size)
    return out


print(late_reads())
LateMeta.size = property(lambda cls: "late property")
print(late_reads())
del LateMeta.size
print(late_reads())
LateMeta.__getattribute__ = lambda cls, name: "via getattribute" if name == "size" else type.__getattribute__(cls, name)
print(late_reads())
del LateMeta.__getattribute__
print(late_reads())
LateMeta.__getattr__ = lambda cls, name: "missing " + name
print(late_reads(), L.other)


# The class's metaclass assigned (of the same layout).
class SwapMeta(type):
    pass


class OtherMeta(type):
    @property
    def size(cls):
        return "other meta"


class Swapped(metaclass=SwapMeta):
    size = "class"


def swapped_reads():
    out = []
    for _ in range(2):
        out.append(Swapped.size)
    return out


print(swapped_reads())
Swapped.__class__ = OtherMeta
print(swapped_reads(), type(Swapped).__name__)
Swapped.__class__ = SwapMeta
print(swapped_reads())


# Instances as class attributes: one with no __get__ is the value; one
# whose class gets a __get__, or that is given a class with one, is a
# descriptor from then on.
class Box:
    def __repr__(self):
        return "Box"


class Getter:
    def __get__(self, obj, owner=None):
        return "got from " + owner.__name__


class Holder:
    box = Box()


def box_reads():
    out = []
    for _ in range(2):
        out.append(Holder.box)
    return out


print(box_reads())
Box.__get__ = lambda self, obj, owner=None: "Box.__get__"
print(box_reads())
del Box.__get__
print(box_reads())
Holder.box.__class__ = Getter
print(box_reads())


# Values with a builtin inside: an int subclass is the value, a property
# subclass's object a descriptor.
class MyInt(int):
    pass


class MyProp(property):
    pass


class Builtins:
    n = MyInt(7)
    p = MyProp(lambda self: "prop")
    s = staticmethod(len)
    c = classmethod(lambda cls: cls.__name__)


print([Builtins.n for _ in range(2)], type(Builtins.n).__name__, isinstance(Builtins.p, property))
print(Builtins.s("abc"), Builtins.c())


# Enum members read on the class.
class Color(enum.Enum):
    RED = 1
    GREEN = 2


def colors():
    return [Color.RED, Color.GREEN, Color.RED]


print(colors(), Color.RED.value, Color["GREEN"], Color(2), Color.RED is colors()[0])


class Perm(enum.Flag):
    R = 4
    W = 2
    X = 1


print(Perm.R | Perm.W, [Perm.X for _ in range(2)], Perm.R in (Perm.R | Perm.X))


def make_enum(n):
    class Num(enum.IntEnum):
        ONE = 1
        TWO = 2
    return [Num.ONE + n, Num.TWO, list(Num)]


print(make_enum(1), make_enum(2))


# A class __dict__'s answer for names it has not.
class Plain:
    x = 1


class Documented:
    """Doc."""


class Slotted:
    __slots__ = ("a",)


class Err(ValueError):
    pass


print("__new__" in Plain.__dict__, "x" in Plain.__dict__, "y" in Plain.__dict__, Plain.__dict__.get("y", "dflt"))
print(Plain.__dict__.get("__doc__", "dflt"), Documented.__dict__.get("__doc__"), "__qualname__" in Plain.__dict__)
print("__module__" in Plain.__dict__, "__dict__" in Plain.__dict__, "__weakref__" in Plain.__dict__, "__dict__" in Slotted.__dict__)
print("a" in Slotted.__dict__, type(Slotted.__dict__["a"]).__name__, "__init__" in Err.__dict__, "__new__" in Err.__dict__)
print("__new__" in object.__dict__, "__init__" in object.__dict__, "nope" in object.__dict__, object.__dict__.get("nope"))
print("real" in int.__dict__, type(int.__dict__["real"]).__name__, "__hash__" in list.__dict__, list.__dict__["__hash__"])
print("mro" in type.__dict__, "__dict__" in type.__dict__, "__new__" in ValueError.__dict__, "__str__" in ValueError.__dict__)
print("append" in list.__dict__, "nope" in list.__dict__, 1 in Plain.__dict__, list.__dict__.get("nope", "dflt"))
try:
    Plain.__dict__["nope"]
except KeyError as e:
    print("KeyError", e)
try:
    int.__dict__["nope"]
except KeyError as e:
    print("KeyError", e)



# The MRO of a class with one base: the class, then the base's, even one
# a metaclass's mro() ordered.
class Base:
    pass


class Mid(Base):
    pass


class Leaf(Mid):
    pass


print([k.__name__ for k in Leaf.__mro__])


class Reorder(type):
    def mro(cls):
        order = super().mro()
        if cls.__name__ == "Odd":
            return [order[0], order[-1]] + order[1:-1]
        return order


class OddBase:
    pass


class Odd(OddBase, metaclass=Reorder):
    pass


class OddChild(Odd):
    pass


print([k.__name__ for k in Odd.__mro__], [k.__name__ for k in OddChild.__mro__])


class X1:
    pass


class X2:
    pass


class Both(X1, X2):
    pass


try:
    class Bad(X1, Both):
        pass
except TypeError as e:
    print("TypeError", e)


# A class body's code object is the same each time the statement runs.
def make():
    class Made:
        code = sys._getframe().f_code
    return Made


m1, m2 = make(), make()
print(m1 is m2, m1.code is m2.code, m1.code.co_name, m1.code.co_qualname, m1.code.co_firstlineno - make.__code__.co_firstlineno)


# So is its __annotate__ function's code (a new function each run); a
# body's global names are the module's on each run.
def annotated():
    class Ann:
        x: int
        y: "str" = "s"
        if True:
            z: float = 1.0
    return Ann


a1, a2 = annotated(), annotated()
print(a1.__annotate__ is a2.__annotate__, a1.__annotate__.__code__ is a2.__annotate__.__code__, a1.__annotations__ == a2.__annotations__, a2.__annotations__)


def with_global(v):
    class G:
        global shared
        shared = v
    return G


with_global(1)
print(shared, "shared" in with_global(2).__dict__, shared)
