# Instance attribute reads and stores of a name whose class attribute
# could come first (a property, another descriptor, an instance), after
# that attribute is deleted or replaced (PyClass.shadow, unmarkProp).
import dataclasses


def attempt(fn, *args):
    try:
        result = fn(*args)
    except Exception as e:
        result = (type(e).__name__, str(e))
    return result


def read(o, name):
    return getattr(o, name)


def get_x(o):
    return o.x


def set_x(o, v):
    o.x = v


class Getter:
    def __get__(self, obj, owner=None):
        return "descr get"


class Data(Getter):
    def __set__(self, obj, value):
        print("Data set", value)


class Plain:
    pass


# A property deleted, added again, replaced by a value, by an instance.
class A:
    @property
    def x(self):
        return "prop"


a = A()
print(get_x(a), attempt(set_x, a, 1))
del A.x
set_x(a, 2)
print(get_x(a))
A.x = property(lambda self: "prop again")
print(get_x(a), attempt(set_x, a, 3))
A.x = 10
print(get_x(a))
set_x(a, 4)
print(get_x(a), A.x)
A.x = Data()
print(get_x(a))
set_x(a, 5)
A.x = Plain()
print(get_x(a))
A.x = Getter()
print(get_x(a))
del A.x
print(get_x(a))


# Values hidden in the instances' attributes by data descriptors added
# to the classes later, seen once the descriptors go. (No __dict__ is
# asked for: an instance's __dict__ object sends its reads the full way.)
class B:
    pass


b = B()
set_x(b, "hidden")
B.x = Data()
print(get_x(b))
B.x = 0
print(get_x(b))


# Subclasses: one with its own descriptor, one without, a diamond whose
# other side keeps one.
class Base:
    pass


class Own(Base):
    pass


class NoOwn(Base):
    pass


class Left(Base):
    pass


class Right(Base):
    pass


class Diamond(Left, Right):
    pass


objs = [Own(), NoOwn(), Diamond()]
for o in objs:
    set_x(o, "inst " + type(o).__name__)
Base.x = Data()
Right.x = Data()
Own.x = property(lambda self: "own prop")
for o in objs:
    print(type(o).__name__, get_x(o))
del Base.x
for o in objs:
    print(type(o).__name__, get_x(o), attempt(set_x, o, 6), get_x(o))
del Right.x
for o in objs:
    print(type(o).__name__, get_x(o), attempt(set_x, o, 7), get_x(o))
Base.x = Data()
for o in objs:
    print(type(o).__name__, get_x(o))
del Base.x
del Own.x
for o in objs:
    print(type(o).__name__, get_x(o))


# A __slots__ class beside a name taken out: its members stay members.
class S:
    __slots__ = ("x", "y")
    z = Data()


s = S()
set_x(s, 1)
del S.z
print(get_x(s), attempt(setattr, s, "z", 1))


# Dataclass fields with default_factory: a Field object in the class body,
# deleted by the decorator.
@dataclasses.dataclass
class T:
    x: int
    tags: list = dataclasses.field(default_factory=list)
    names: dict = dataclasses.field(default_factory=dict)


t = T(1)
t.tags.append("a")
t.names["k"] = 1
print(t, read(t, "tags"), t.names)
for i in range(3):
    t.tags = [i]
    print(t.tags)
T.tags = property(lambda self: "class property")
print(attempt(read, t, "tags"), attempt(setattr, t, "tags", 1))
del T.tags
print(t.tags, T(2))


# A class attribute that was a function, a classmethod, staticmethod.
class M:
    @classmethod
    def x(cls):
        return "cm"


m = M()
print(m.x())
M.x = staticmethod(lambda: "sm")
print(m.x())
set_x(m, "inst")
print(get_x(m))
M.x = 1
print(get_x(m))
del M.x
print(get_x(m))
