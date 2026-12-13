# setattr() and object.__setattr__ called by the VM itself
# (Interp.vmSetattrCall): plain stores, and every kind of store that has
# to go the general way.
import dataclasses
import types


def attempt(fn, *args):
    try:
        result = fn(*args)
    except Exception as e:
        result = (type(e).__name__, str(e))
    return result


class Plain:
    pass


class Loud:
    def __setattr__(self, name, value):
        print("Loud", name, value)
        object.__setattr__(self, name, value)


class Prop:
    @property
    def x(self):
        return self._x

    @x.setter
    def x(self, value):
        print("set x", value)
        object.__setattr__(self, "_x", value * 2)

    @property
    def only(self):
        return 1


class Descr:
    def __set__(self, obj, value):
        print("Descr", value)

    def __get__(self, obj, owner):
        return "got"


class WithDescr:
    d = Descr()


class Slots:
    __slots__ = ("a", "b")


class SlotsDict(Slots):
    pass


class Name(str):
    pass


# Plain stores, several names and instances at one call.
objs = [Plain(), Loud(), SlotsDict(), Plain()]
for i, o in enumerate(objs):
    for name in ("a", "q", "r"):
        print(object.__setattr__(o, name, i), setattr(o, name, i + 10))
    print(sorted(o.__dict__.items()), o.a, o.q, o.r)
put = object.__setattr__
p = Plain()
put(p, "z", 1)
put(p, Name("w"), 2)
setattr(p, Name("v"), 3)
print(p.__dict__)

# The instance's __dict__ object taken first, and replaced.
d = p.__dict__
object.__setattr__(p, "after", 4)
setattr(p, "after2", 5)
print(d is p.__dict__, d["after"], d["after2"])
object.__setattr__(p, "__dict__", {"n": 1})
setattr(p, "m", 2)
print(p.__dict__, d is p.__dict__)
print(attempt(setattr, p, "__dict__", 3))
object.__setattr__(p, "__class__", Loud)
setattr(p, "k", 1)
print(type(p).__name__)

# Data descriptors and slots.
q = Prop()
for store in (setattr, object.__setattr__):
    store(q, "x", 4)
    print(q.x, attempt(store, q, "only", 1))
w = WithDescr()
for store in (setattr, object.__setattr__):
    store(w, "d", 5)
    print(w.d, w.__dict__)
s = Slots()
setattr(s, "a", 1)
object.__setattr__(s, "b", 2)
print(s.a, s.b)
for store in (setattr, object.__setattr__):
    print(attempt(store, s, "c", 3)[0])


# A class given a property, and a __setattr__, between two runs of a call.
class Changing:
    pass


def fill(o, v):
    object.__setattr__(o, "val", v)
    setattr(o, "other", v)


c = Changing()
fill(c, 1)
Changing.val = property(lambda self: "prop", lambda self, v: print("prop set", v))
fill(c, 2)
Changing.__setattr__ = lambda self, name, v: print("mine", name, v)
fill(c, 3)
print(c.val, c.other)
del Changing.val
del Changing.__setattr__
fill(c, 4)
print(c.val, c.other)

# What is no plain instance: exceptions, modules, classes, functions, ints.
e = ValueError(1)
object.__setattr__(e, "args", (2, 3))
setattr(e, "extra", 4)
object.__setattr__(e, "more", 5)
print(e.args, e.extra, e.more, attempt(setattr, e, "__cause__", 1))
# (An exception's fields are checked and converted by their setters.)
object.__setattr__(e, "args", [6, 7])
print(e.args)
try:
    object.__setattr__(e, "__cause__", 1)
except TypeError as err:
    print(err)
m = types.ModuleType("m")
object.__setattr__(m, "a", 1)
setattr(m, "b", 2)
print(m.a, m.b)
setattr(Plain, "cls_attr", 7)
print(Plain.cls_attr)


class Meta(type):
    def __setattr__(cls, name, value):
        print("Meta", name, value)
        super().__setattr__(name, value)


class WithMeta(metaclass=Meta):
    pass


setattr(WithMeta, "y", 2)
print(WithMeta.y)
setattr(fill, "tag", 8)
object.__setattr__(fill, "tag2", 9)
print(fill.tag, fill.tag2)
for store in (setattr, object.__setattr__):
    print(attempt(store, 5, "x", 1)[0])


class IntSub(int):
    pass


class ListSub(list):
    pass


for o in (IntSub(3), ListSub([1])):
    setattr(o, "x", 1)
    object.__setattr__(o, "y", 2)
    print(o, o.__dict__)

# Argument errors.
for args in ((), (p,), (p, "a"), (p, "a", 1, 2), (p, 1, 2), (p, None, 2)):
    print(attempt(setattr, *args))
print(attempt(lambda: object.__setattr__(p, 1, 2)))
print(attempt(lambda: object.__setattr__(p, "a")))
print(attempt(lambda: object.__setattr__(p, "a", 1, 2)))
print(attempt(lambda: setattr(p, b"a", 2)))


# Frozen dataclasses: __init__ sets the fields through object.__setattr__.
@dataclasses.dataclass(frozen=True)
class Frozen:
    x: int
    y: int = 2
    tags: list = dataclasses.field(default_factory=list)


@dataclasses.dataclass(frozen=True, slots=True)
class FrozenSlots:
    x: int
    y: int = 2


@dataclasses.dataclass(frozen=True)
class FrozenSub(Frozen):
    z: int = 3

    def __post_init__(self):
        object.__setattr__(self, "total", self.x + self.y + self.z)


for i in range(2):
    f = Frozen(i)
    print(f, hash(FrozenSlots(i)) == hash(FrozenSlots(i)), FrozenSlots(i, i), FrozenSub(i, z=i).total)
    print(attempt(setattr, f, "x", 1), attempt(setattr, FrozenSlots(1), "x", 1))
print(dataclasses.replace(Frozen(1, 5), x=9))


# A class method call through a class, and one changed between calls.
class Call:
    def m(self):
        return "first"

    @staticmethod
    def st(v):
        return v

    @classmethod
    def cm(cls, v):
        return cls.__name__, v


class Sub(Call):
    pass


for k in range(4):
    cls = Sub if k % 2 else Call
    print(cls.m(None), cls.st(k), cls.cm(k))
    if k == 1:
        Call.m = lambda self: "second"
    if k == 2:
        Sub.m = lambda self: "third"


# One class at one call, its method replaced between two runs.
class Again:
    def m(self):
        return "before"


for k in range(4):
    print(Again.m(None))
    if k == 1:
        Again.m = lambda self: "after"
