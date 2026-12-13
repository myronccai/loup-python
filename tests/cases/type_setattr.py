# type.__setattr__ and type.__delattr__, which are type's own and not
# object's: called from a metaclass's hooks, through super() and directly.


def attempt(fn, *args):
    try:
        result = fn(*args)
    except Exception as e:
        result = (type(e).__name__, str(e))
    return result


class Direct(type):
    def __setattr__(cls, name, value):
        print("set", cls.__name__, name, value)
        type.__setattr__(cls, name, value)

    def __delattr__(cls, name):
        print("del", cls.__name__, name)
        type.__delattr__(cls, name)


class Super(type):
    def __setattr__(cls, name, value):
        print("super set", name)
        super().__setattr__(name, value)

    def __delattr__(cls, name):
        print("super del", name)
        super().__delattr__(name)


class A(metaclass=Direct):
    pass


class B(metaclass=Super):
    pass


class C:
    pass


for k in (A, B, C):
    k.x = 1
    k.x += 1
    print(k.x)
    del k.x
    print(hasattr(k, "x"))
    setattr(k, "y", 3)
    delattr(k, "y")
    print(attempt(delattr, k, "y"))

# Past the metaclass's hook, with no print.
type.__setattr__(A, "z", 5)
print(A.z)
type.__delattr__(A, "z")
print(hasattr(A, "z"))
print(attempt(type.__delattr__, A, "z"))

# object's refuse a class.
for k in (A, C, int, type):
    print(attempt(object.__setattr__, k, "x", 1))
    print(attempt(object.__delattr__, k, "x"))
print(hasattr(C, "x"))

# type's refuse what is no class, and wrong arguments.
print(attempt(type.__setattr__, C(), "x", 1))
print(attempt(type.__delattr__, C(), "x"))
print(attempt(type.__setattr__, C, 1, 2))
print(attempt(type.__setattr__, int, "x", 1))
print(attempt(type.__delattr__, int, "real"))
for name in ("__name__", "__module__", "__bases__", "__dict__"):
    print(name, attempt(type.__delattr__, C, name))

print(type.__setattr__ is object.__setattr__, type.__delattr__ is object.__delattr__)
print("__setattr__" in type.__dict__, "__delattr__" in type.__dict__)
print(C.__setattr__ is object.__setattr__, Direct.__setattr__ is type.__setattr__)


class Descr:
    def __get__(self, obj, owner=None):
        return "got"

    def __set__(self, obj, value):
        print("descr set", obj.__name__, value)

    def __delete__(self, obj):
        print("descr del", obj.__name__)


# A metaclass's property or other data descriptor takes the store, by every way to it.
class Prop(type):
    @property
    def p(cls):
        return cls._p

    @p.setter
    def p(cls, value):
        print("p =", value)
        cls._p = value

    @p.deleter
    def p(cls):
        print("del p")
        del cls._p

    @property
    def fixed(cls):
        return 1

    d = Descr()


class D(metaclass=Prop):
    pass


D.p = 1
type.__setattr__(D, "p", 2)
print(D.p, "p" in D.__dict__)
print(attempt(setattr, D, "fixed", 2))
print(attempt(type.__setattr__, D, "fixed", 2))
del D.p
D.p = 3
type.__delattr__(D, "p")
print("_p" in D.__dict__)
print(attempt(delattr, D, "fixed"))
D.d = 1
type.__setattr__(D, "d", 2)
print(D.d, "d" in D.__dict__)
del D.d
type.__delattr__(D, "d")


# A method replaced by type.__setattr__ is found by later calls.
class E(metaclass=Direct):
    def m(self):
        return "old"


def call(o):
    return o.m()


e = E()
for value in ("new", "newer"):
    print(call(e))
    type.__setattr__(E, "m", lambda self, value=value: value)
print(call(e))
type.__setattr__(E, "__setattr__", lambda self, n, v: print("hook", n, v))
e.q = 1
type.__delattr__(E, "__setattr__")
e.q = 2
print(e.q)
