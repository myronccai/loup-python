# Attribute reads answered from the instance, and what must still come
# first: properties, __getattribute__ given to a class or a base later, a
# changed __bases__, and attributes the interpreter sets itself.
import importlib.metadata


class P:
    def __init__(self):
        self.x = 1
        self.y = 2

    def m(self):
        return "m"


p = P()
print(p.x, p.y, p.m())
p.m = lambda: "instance m"
print(p.m())
del p.m
print(p.m())

# A property given to the class after the instance has the attribute.
p.__dict__["z"] = 5
print(p.z)
P.z = property(lambda self: "property z")
print(p.z)
del P.z
print(p.z)

# A property on a base, added after the subclass exists.
class Q(P):
    pass


q = Q()
q.__dict__["late"] = "instance"
print(q.late)
P.late = property(lambda self: "base property")
print(q.late)


# A non-data descriptor does not come before the instance's attribute.
class NonData:
    def __get__(self, obj, cls):
        return "non-data"


class Data:
    def __get__(self, obj, cls):
        return "data"

    def __set__(self, obj, value):
        raise AttributeError("read only")


class R:
    nd = NonData()
    dd = Data()


r = R()
print(r.nd, r.dd)
r.__dict__["nd"] = "instance nd"
r.__dict__["dd"] = "instance dd"
print(r.nd, r.dd)


# __getattribute__ given to the class, then to a base, after instances exist.
class A:
    pass


class B(A):
    pass


a = A()
b = B()
a.v = 1
b.v = 2
print(a.v, b.v)
A.__getattribute__ = lambda self, name: "A hook " + name
print(a.v, b.v)
del A.__getattribute__
print(a.v, b.v)


class Hook:
    def __getattribute__(self, name):
        return "Hook " + name


class Plain:
    pass


class E(Plain):
    pass


e = E()
e.v = 3
print(e.v)
E.__bases__ = (Hook,)
print(e.v)
E.__bases__ = (Plain,)
print(e.v)


# __getattr__ is asked only for what is missing.
class G:
    def __init__(self):
        self.have = "have"

    def __getattr__(self, name):
        return "missing " + name


g = G()
print(g.have, g.other)

# An exception's name is a property in a subclass.
try:
    importlib.metadata.version("no-such-dist-anywhere")
except importlib.metadata.PackageNotFoundError as err:
    print(type(err).__name__, err.name, str(err))


class MyImportError(ImportError):
    @property
    def name(self):
        return "from the property"


print(MyImportError("m", name="given").name, ImportError("m", name="given").name)

# Slots, class attributes and methods through instances.
class S:
    __slots__ = ("a", "b")
    shared = "class attribute"

    def __init__(self):
        self.a = 1


s = S()
print(s.a, s.shared)
try:
    print(s.b)
except AttributeError as err:
    print("AttributeError", err)

# Method calls: bound, through the class, replaced on the instance.
class M:
    def f(self, x, y=10):
        return x + y


m = M()
print(m.f(1), m.f(1, 2), M.f(m, 3), m.f(x=4, y=5))
m.f = lambda x: "instance f"
print(m.f(1))
bound = M().f
print(bound(1), bound.__self__.__class__.__name__)
