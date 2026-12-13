# obj.__class__ read by the VM itself (Interp.vmInstClassAttr): the
# instance's class, unless a class of it defines __class__, kept on the
# class while no class changes.
import dataclasses


class Plain:
    pass


class Child(Plain):
    pass


p, c = Plain(), Child()
print(p.__class__ is Plain, c.__class__ is Child, c.__class__.__name__, [o.__class__.__name__ for o in (p, c, p)])

# Assigning __class__ changes what the next read gives.
p.__class__ = Child
print(p.__class__ is Child, type(p) is Child, isinstance(p, Child))
p.__class__ = Plain
print(p.__class__.__name__)


# A class-level __class__: a property, as mocks have, or a plain value.
class Pretend:
    @property
    def __class__(self):
        return int


class Fixed:
    __class__ = str


pr = Pretend()
print(pr.__class__, type(pr).__name__, isinstance(pr, int), Fixed().__class__, type(Fixed()).__name__)


# A base that defines __class__ put in, after instances were read, and
# taken out again (a class's own __class__ cannot be assigned: that sets
# its metaclass).
class Late:
    pass


class HasProp:
    @property
    def __class__(self):
        return "from HasProp"


class LateChild(Late):
    pass


class HasValue:
    __class__ = "a plain value"


lc, late = LateChild(), Late()
reads = [lc.__class__.__name__, late.__class__.__name__]
for base in (HasValue, HasProp):
    LateChild.__bases__ = (base,)
    reads.append(lc.__class__)
    reads.append(late.__class__.__name__)
    LateChild.__bases__ = (Late,)
    reads.append(lc.__class__.__name__)
print(reads)


# An instance that keeps its own attribute named __class__ in its dict
# still shows its class; a __getattribute__ of its own decides.
class OwnDict:
    pass


od = OwnDict()
od.__dict__["__class__"] = "in the dict"
print(od.__class__ is OwnDict)


class Gate:
    def __getattribute__(self, name):
        if name == "__class__":
            return "gated"
        return object.__getattribute__(self, name)


print(Gate().__class__)


# Builtin subclasses and dataclasses' __eq__, which reads it.
class MyList(list):
    pass


@dataclasses.dataclass
class Pt:
    x: int
    y: int


@dataclasses.dataclass
class Pt3(Pt):
    z: int = 0


print(MyList().__class__.__name__, Pt(1, 2) == Pt(1, 2), Pt(1, 2) == Pt(1, 3), Pt(1, 2) == Pt3(1, 2), Pt(1, 2) != (1, 2))
