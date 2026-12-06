# Metaclasses: __prepare__, __new__/__init__/__call__ and their order,
# inherited metaclasses and conflicts, metaclass methods, properties and
# dunders on the class, __setattr__/__delattr__ hooks, function metaclasses,
# singletons, __instancecheck__/__subclasscheck__, and abc/enum on them.
def attempt(label, fn):
    try:
        print(label, "->", fn())
    except Exception as e:
        print(label, "->", type(e).__name__ + ":", e)


class Meta(type):
    def __new__(mcls, name, bases, ns, **kw):
        print("Meta.__new__", mcls.__name__, name, [b.__name__ for b in bases],
              sorted(k for k in ns if not k.startswith("__")), kw)
        cls = super().__new__(mcls, name, bases, ns)
        cls.created_by = "Meta"
        return cls

    def __init__(cls, name, bases, ns, **kw):
        print("Meta.__init__", name, kw)
        super().__init__(name, bases, ns)

    def __call__(cls, *args, **kw):
        print("Meta.__call__", cls.__name__, args)
        return super().__call__(*args, **kw)

    def meta_method(cls):
        return "meta_method of " + cls.__name__

    @property
    def prop(cls):
        return "prop of " + cls.__name__

    def __repr__(cls):
        return "<Meta class " + cls.__name__ + ">"

    def __len__(cls):
        return 3

    def __iter__(cls):
        return iter([1, 2, 3])

    def __contains__(cls, x):
        return x == 2

    def __getitem__(cls, k):
        return k * 2


class A(metaclass=Meta, flag=1):
    x = 1

    def __init__(self, v):
        self.v = v

    def __init_subclass__(cls, **kw):
        print("A.__init_subclass__", cls.__name__, kw)


print(type(A), isinstance(A, Meta), isinstance(A, type), A.created_by, A.__class__)
print(A.meta_method(), A.prop, repr(A), str(A), len(A), list(A), 2 in A, 5 in A, A[5])
a = A(10)
print(a.v, type(a).__name__, isinstance(a, A))
attempt("instance sees metaclass method", lambda: a.meta_method)


class B(A, extra=2):
    pass


print(type(B), B.created_by, issubclass(type(B), Meta))
H = type("H", (A,), {"y": 2})
print(type(H), H.y)


class RecordingDict(dict):
    def __setitem__(self, k, v):
        # (CPython 3.14 also stores __classdictcell__, a cell loup-python
        # does not have.)
        if not k.startswith("__classdict"):
            print("  set", k)
        super().__setitem__(k, v)


class OrderedMeta(type):
    @classmethod
    def __prepare__(mcls, name, bases, **kw):
        print("prepare", mcls.__name__, name, kw)
        return RecordingDict()

    def __new__(mcls, name, bases, ns, **kw):
        print("new got", type(ns).__name__, [k for k in ns if not k.startswith("__classdict")])
        return super().__new__(mcls, name, bases, dict(ns))


class C(metaclass=OrderedMeta, k=1):
    a = 1
    b = 2

    def f(self):
        return self.a


print(C().f(), type(C).__name__)


class Frozen(type):
    def __setattr__(cls, name, value):
        if name.startswith("_"):
            super().__setattr__(name, value)
        else:
            raise AttributeError("frozen " + name)

    def __delattr__(cls, name):
        raise AttributeError("cannot delete " + name)


class F(metaclass=Frozen):
    pass


F._ok = 1
print(F._ok)
attempt("set frozen", lambda: setattr(F, "bad", 2))
attempt("del frozen", lambda: delattr(F, "_ok"))


class M1(type):
    pass


class M2(type):
    pass


class X(metaclass=M1):
    pass


class Y(metaclass=M2):
    pass


def make_z():
    class Z(X, Y):
        pass
    return Z


attempt("conflict", make_z)


class M3(M1):
    pass


class W(X, metaclass=M3):
    pass


print(type(W).__name__)


def fmeta(name, bases, ns):
    return "made " + name + " " + str(sorted(k for k in ns if not k.startswith("__")))


class G(metaclass=fmeta):
    q = 1


print(G)


class Singleton(type):
    _inst = {}

    def __call__(cls, *a, **k):
        if cls not in cls._inst:
            cls._inst[cls] = super().__call__(*a, **k)
        return cls._inst[cls]


class S(metaclass=Singleton):
    def __init__(self):
        print("S init once")


print(S() is S())


class Duck(type):
    def __instancecheck__(cls, obj):
        return hasattr(obj, "quack")

    def __subclasscheck__(cls, sub):
        return hasattr(sub, "quack")


class Quacker(metaclass=Duck):
    pass


class D:
    quack = 1


print(isinstance(D(), Quacker), issubclass(D, Quacker), isinstance(1, Quacker), isinstance(Quacker(), Quacker))


class Counted(type):
    count = 0

    def __new__(mcls, name, bases, ns):
        mcls.count += 1
        return super().__new__(mcls, name, bases, ns)

    @classmethod
    def how_many(mcls):
        return mcls.count

    @staticmethod
    def helper():
        return "static"


class P1(metaclass=Counted):
    pass


class P2(P1):
    pass


print(Counted.count, P1.how_many(), P1.helper(), type(P2).__name__)
N = Meta("N", (), {"n": 1})
print(type(N), N.n)
print(Meta.__mro__, type(Meta), isinstance(Meta, type))
attempt("type.__new__ bad", lambda: type.__new__(int, "Q", (), {}))


# abc and enum run on real metaclasses.
import abc
import enum


class Base(abc.ABC):
    @abc.abstractmethod
    def run(self):
        ...


class Impl(Base):
    def run(self):
        return "ran"


print(type(Base).__name__, isinstance(Base, abc.ABCMeta), Impl().run(), sorted(Base.__abstractmethods__))
attempt("abstract", lambda: Base())


class Plain(metaclass=abc.ABCMeta):
    @abc.abstractmethod
    def f(self):
        ...


attempt("metaclass=ABCMeta", lambda: Plain())
Base.register(int)
print(isinstance(3, Base), issubclass(int, Base), issubclass(str, Base), Base.__subclasses__())


class Color(enum.Enum):
    RED = 1
    GREEN = 2


print(type(Color).__name__, isinstance(Color, enum.EnumType), list(Color), len(Color), Color["RED"], Color.RED in Color)

# What CPython 3.13+ puts in every class namespace.


class Assigns:
    def __init__(self):
        self.zeta = 1
        self.alpha = 2
        other = self
        other.beta = 3

    def g(this):
        this.gamma = 4
        self.delta = 5


print(Assigns.__firstlineno__, Assigns.__static_attributes__)
print("__new__" in int.__dict__, "__repr__" in list.__dict__, int.__repr__ is object.__repr__, int.__str__ is object.__str__)
print(str.__init__ is object.__init__, A.__subclasses__())


class TakesArgs:
    def __new__(cls, *args):
        return super().__new__(cls)


TakesArgs(1, 2)
attempt("object() with arguments", lambda: object.__init__(object(), 1))


# The descriptor protocol of property, staticmethod and classmethod, and
# __new__ stored as a static method.
class K:
    @property
    def p(self):
        return 7

    @staticmethod
    def s():
        return "s"

    @classmethod
    def c(cls):
        return cls.__name__

    def __new__(cls):
        return super().__new__(cls)


d = K.__dict__
print(hasattr(d["p"], "__get__"), hasattr(d["p"], "__set__"), d["p"].__get__(K()), d["p"].__get__(None, K) is d["p"])
print(d["s"].__get__(None, K)(), d["c"].__get__(None, K)(), hasattr((1, 2), "__get__"), type(d["__new__"]).__name__)
attempt("no setter", lambda: d["p"].__set__(K(), 1))


# A function as the metaclass, with its own __prepare__ attribute.
class LoggingNs(dict):
    def __setitem__(self, key, value):
        if not key.startswith("__"):
            print("  ns set", key, value)
        super().__setitem__(key, value)


def fn_meta(name, bases, namespace, **kwds):
    print("fn_meta", name, type(namespace).__name__, sorted(k for k in namespace if not k.startswith("__")), kwds)
    return namespace


def fn_prepare(name, bases, **kwds):
    print("fn_prepare", name, bases, kwds)
    return LoggingNs()


fn_meta.__prepare__ = fn_prepare


class FromFunction(metaclass=fn_meta, other="booh"):
    a = 1
    b = 2


print("function metaclass result", type(FromFunction).__name__)
