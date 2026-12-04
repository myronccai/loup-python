# object.__reduce_ex__ and the reduce methods of builtin types, copy.copy
# and copy.deepcopy through them (CPython's copy.py), and obj.__class__ and
# obj.__dict__ assignment with CPython's checks.
import collections
import copy
import copyreg
import functools
import re
import types
import weakref


def show(label, f):
    try:
        r = f()
        print(label, re.sub(" at 0x[0-9a-f]+", "", str(r)))
    except Exception as exc:
        print(label, "->", type(exc).__name__ + ":", exc)


class A:
    def __init__(self):
        self.x = [1, 2]
        self.y = {"k": (3, [4])}


class S:
    __slots__ = ("a", "b")


class SD:
    __slots__ = ("a", "__dict__")


class Sub(S):
    __slots__ = ("c",)


class R:
    def __init__(self, v):
        self.v = v

    def __reduce__(self):
        return (R, (self.v * 2,))


class RX:
    def __reduce_ex__(self, protocol):
        return (RX, (), {"protocol": protocol})


class G:
    def __init__(self):
        self.v = 1
        self.w = 2

    def __getstate__(self):
        return {"v": self.v}

    def __setstate__(self, state):
        self.__dict__.update(state)
        self.restored = True


class FalseState:
    def __getstate__(self):
        return 0

    def __setstate__(self, state):
        print("setstate called with", state)


class DC:
    def __init__(self):
        self.v = [1]

    def __deepcopy__(self, memo):
        print("__deepcopy__ called, memo is a dict:", type(memo) is dict)
        return DC()


class CC:
    def __copy__(self):
        return "copied"


class NA:
    def __new__(cls, a, b=0):
        obj = super().__new__(cls)
        obj.a = a
        obj.b = b
        return obj

    def __getnewargs__(self):
        return (self.a,)


class NAX:
    def __new__(cls, *, k):
        obj = super().__new__(cls)
        obj.k = k
        return obj

    def __getnewargs_ex__(self):
        return ((), {"k": self.k})


class BadArgs:
    def __getnewargs__(self):
        return [1]


class BadArgsEx:
    def __getnewargs_ex__(self):
        return ((), [])


class L(list):
    pass


class D(dict):
    pass


class I(int):
    pass


print("-- object.__reduce_ex__ and __getstate__")
a = A()
show("A rex2", lambda: a.__reduce_ex__(2)[0] is copyreg.__newobj__ and a.__reduce_ex__(2)[1:])
show("A rex1", lambda: a.__reduce_ex__(1))
show("A red", lambda: a.__reduce__()[0] is copyreg._reconstructor and a.__reduce__()[1:])
show("A gs", lambda: a.__getstate__())
show("plain gs", lambda: object().__getstate__())
show("plain rex", lambda: object().__reduce_ex__(4)[1:])
s = S()
s.a = 1
show("S gs", lambda: s.__getstate__())
show("S rex2", lambda: s.__reduce_ex__(2)[1:])
show("S rex0", lambda: s.__reduce_ex__(0))
show("S slotnames", lambda: S.__slotnames__)
sub = Sub()
sub.c = 3
sub.b = 2
show("Sub gs", lambda: sub.__getstate__())
sd = SD()
sd.a = 5
sd.z = 3
show("SD gs", lambda: sd.__getstate__())
show("NA rex2", lambda: NA(1, 2).__reduce_ex__(2)[1])
show("NAX rex2", lambda: NAX(k=1).__reduce_ex__(2)[0].__name__)
show("NAX rex4", lambda: NAX(k=1).__reduce_ex__(4)[:2])
show("BadArgs", lambda: BadArgs().__reduce_ex__(2))
show("BadArgsEx", lambda: BadArgsEx().__reduce_ex__(4))
show("R rex", lambda: R(2).__reduce_ex__(2))
show("rex arg", lambda: a.__reduce_ex__())
show("rex str", lambda: a.__reduce_ex__("2"))
show("gs arg", lambda: a.__getstate__(1))
show("I rex2", lambda: I(5).__reduce_ex__(2)[1:])
show("L rex2", lambda: L([1]).__reduce_ex__(2)[1:3])
show("D rex2", lambda: D(a=1).__reduce_ex__(2)[1:3])

print("-- builtin reduce methods")
show("int", lambda: (5).__reduce_ex__(2))
show("int0", lambda: (5).__reduce_ex__(0))
show("bool", lambda: True.__reduce_ex__(2))
show("float", lambda: (1.5).__getnewargs__())
show("complex", lambda: (1 + 2j).__reduce__())
show("str", lambda: "ab".__reduce_ex__(2))
show("bytes", lambda: b"ab".__reduce_ex__(2))
show("bytes0", lambda: b"ab".__reduce_ex__(0))
show("tuple", lambda: (1, 2).__getnewargs__())
show("list", lambda: [1, 2].__reduce_ex__(2)[1:])
show("list0", lambda: [1, 2].__reduce_ex__(0))
show("dict", lambda: {1: 2}.__reduce_ex__(2)[1:4])
show("set", lambda: {1, 2}.__reduce__())
show("frozenset", lambda: frozenset({1}).__reduce_ex__(2))
show("bytearray", lambda: bytearray(b"ab").__reduce__())
show("bytearray2", lambda: bytearray(b"ab").__reduce_ex__(2))
show("bytearray3", lambda: bytearray(b"ab").__reduce_ex__(3))
show("range", lambda: range(1, 5, 2).__reduce__())
show("slice", lambda: slice(1, 5, 2).__reduce__())
show("frozendict", lambda: frozendict(a=1).__reduce_ex__(2))
show("None", lambda: None.__reduce_ex__(2))
show("NotImplemented", lambda: NotImplemented.__reduce__())
show("Ellipsis", lambda: Ellipsis.__reduce__())
show("len", lambda: len.__reduce__())
show("append", lambda: [1].append.__reduce__())
show("enumerate", lambda: enumerate("ab", 3).__reduce__())
show("reversed", lambda: reversed([1, 2]).__reduce__())
show("zip", lambda: zip([1], [2], strict=True).__reduce__())
show("map", lambda: map(abs, [1]).__reduce__())
show("filter", lambda: filter(None, [1]).__reduce__())
show("list iter", lambda: iter([1, 2]).__reduce__())
show("range iter", lambda: iter(range(3)).__reduce__())
show("str iter", lambda: iter("ab").__reduce__())
show("dict iter", lambda: iter({1: 2}).__reduce__())
show("exception", lambda: ValueError(1, 2).__reduce__())
e = ValueError(1)
e.foo = 3
show("exception dict", lambda: e.__reduce__())
show("exception setstate", lambda: e.__setstate__({"bar": 4}) or e.bar)
show("exception bad state", lambda: e.__setstate__(5))
show("OSError", lambda: OSError(2, "nf", "f.txt").__reduce__())
show("type", lambda: int.__reduce_ex__(2))
show("function", lambda: show.__reduce_ex__(2))
show("module", lambda: copyreg.__reduce_ex__(2))
show("generator", lambda: (x for x in []).__reduce_ex__(2))
show("memoryview", lambda: memoryview(b"ab").__reduce_ex__(2))
show("property", lambda: property().__reduce_ex__(2))
show("weakref", lambda: weakref.ref(A).__reduce_ex__(2))
show("weakref1", lambda: weakref.ref(A).__reduce_ex__(1))
show("weakref copy", lambda: copy.copy(weakref.ref(A)) is weakref.ref(A))
show("proxy", lambda: weakref.proxy(a).__reduce_ex__(2)[1])
show("proxy class", lambda: (weakref.proxy(a).__class__, type(copy.copy(weakref.proxy(a))).__name__))
show("partial", lambda: functools.partial(max, 1, key=abs).__reduce__())
show("deque", lambda: collections.deque([1], 3).__reduce__()[:3])
show("namespace", lambda: types.SimpleNamespace(a=1).__reduce__())
show("descriptor", lambda: set.__reduce__([1]))

print("-- iterator state")
it = iter([1, 2, 3, 4])
it.__setstate__(2)
print(list(it))
it = iter((1, 2, 3))
it.__setstate__(-5)
print(list(it))
it = iter(range(10))
it.__setstate__(7)
print(list(it))
it = reversed([1, 2, 3])
it.__setstate__(1)
print(list(it))
show("setstate type", lambda: iter([1]).__setstate__("x"))

print("-- copy.copy and copy.deepcopy")
b = copy.copy(a)
c = copy.deepcopy(a)
print(b.x is a.x, c.x is a.x, c.x == a.x, c.y == a.y, c.y["k"][1] is a.y["k"][1])
s.b = [2]
s2 = copy.copy(s)
s3 = copy.deepcopy(s)
print(s2.a, s2.b is s.b, s3.b == s.b, s3.b is s.b)
sd2 = copy.deepcopy(sd)
print(sd2.a, sd2.z)
print(copy.copy(R(3)).v, copy.copy(RX()).protocol)
g = copy.deepcopy(G())
print(g.v, hasattr(g, "w"), g.restored)
f = copy.copy(FalseState())
print(type(f).__name__)
d = copy.deepcopy([DC(), DC()])
print(len(d), copy.copy(CC()))
na = copy.copy(NA(5, 7))
print(na.a, na.b)
print(copy.deepcopy(NAX(k=3)).k)
lst = L([1, [2]])
lst.attr = 9
lst2 = copy.deepcopy(lst)
print(type(lst2).__name__, lst2, lst2.attr, lst2[1] is lst[1])
dd = D(a=[1])
dd.q = 1
d2 = copy.copy(dd)
print(type(d2).__name__, d2, d2.q, d2["a"] is dd["a"])
x = [1]
x.append(x)
y = copy.deepcopy(x)
print(y[1] is y, len(y))
shared = [0]
pair = copy.deepcopy((shared, shared))
print(pair[0] is pair[1], pair[0] is shared)
print(copy.deepcopy(collections.OrderedDict(a=[1])), copy.copy(collections.deque([1, 2], 3)))
print(copy.deepcopy(collections.defaultdict(list, a=[1])), copy.deepcopy(collections.Counter("abca")))
print(copy.copy(functools.partial(max, 1)).args, copy.deepcopy(types.SimpleNamespace(a=[1])))
print(copy.copy(range(3)), copy.deepcopy(slice(1, 2)), copy.copy(len) is len, copy.deepcopy(A) is A)
print(copy.copy(1j), copy.deepcopy(frozenset({1})), copy.deepcopy(I(4)) + 1, type(copy.copy(I(4))).__name__)
e = ValueError(1, [2])
e.note = 3
e2 = copy.deepcopy(e)
print(repr(e2), e2.args[1] is e.args[1], e2.note)
o = OSError(2, "nf", "f.txt")
o2 = copy.copy(o)
print(type(o2).__name__, o2.filename, o2.args)
print(next(copy.copy(iter([1, 2, 3]))), list(copy.deepcopy(iter((1, 2)))))
for bad in [(x for x in []), memoryview(b"x")]:
    try:
        copy.deepcopy(bad)
    except TypeError as exc:
        print("TypeError", exc)
print(copy.replace(types.SimpleNamespace(a=1), a=2))

print("-- __class__ assignment")


def tryset(obj, cls):
    try:
        obj.__class__ = cls
        print("ok", type(obj).__name__)
    except Exception as exc:
        print(type(exc).__name__ + ":", exc)


class B:
    pass


class BB(B):
    pass


class S1:
    __slots__ = ("a",)


class S2:
    __slots__ = ("a",)


class S3:
    __slots__ = ("b",)


class S4(S1):
    pass


class L2(list):
    pass


class E1(Exception):
    pass


class E2(Exception):
    pass


class E3(ValueError):
    pass


class E4(OSError):
    pass


class K(KeyError):
    pass


a = A()
tryset(a, B)
tryset(a, BB)
tryset(a, A)
tryset(a, int)
tryset(a, 5)
tryset(a, S1)
tryset(S1(), S2)
tryset(S1(), S3)
tryset(S1(), S4)
tryset(S1(), SD)
tryset(L(), L2)
tryset(L(), A)
tryset(E1(), E2)
tryset(E1(), E3)
tryset(E3(), K)
tryset(E1(), E4)
tryset(E1(), A)
tryset(I(), A)
tryset(1, I)
tryset([], L)
tryset(object(), A)
tryset(a, types.ModuleType)
try:
    del a.__class__
except Exception as exc:
    print(type(exc).__name__ + ":", exc)


class P:
    def __init__(self):
        self.v = 1

    def who(self):
        return "P"


class Q:
    def who(self):
        return "Q"


p = P()
p.__class__ = Q
print(p.who(), p.v, type(p).__name__, isinstance(p, Q), isinstance(p, P), p.__class__.__name__)

print("-- __dict__ assignment")
b = B()
b.__dict__ = {"z": 1}
print(b.z, vars(b))
for value in [5, None]:
    try:
        b.__dict__ = value
    except Exception as exc:
        print(type(exc).__name__ + ":", exc)
del b.__dict__
print(b.__dict__)
try:
    S1().__dict__ = {}
except Exception as exc:
    print(type(exc).__name__ + ":", exc)

print("-- module __class__")


class M(types.ModuleType):
    @property
    def answer(self):
        return 42

    def hello(self):
        return "hi " + self.__name__


m = M("mymod")
print(type(m).__name__, m.__name__, m.answer, m.hello(), isinstance(m, types.ModuleType))
m.x = 5
print(m.x, m.__dict__["x"], m.__doc__, m.__spec__)
mod = types.ModuleType("plain")
mod.y = 1
mod.__class__ = M
print(type(mod).__name__, mod.answer, mod.y, mod.hello())
mod.__class__ = types.ModuleType
print(type(mod).__name__, hasattr(mod, "answer"))
tryset(mod, A)
show("bad init", lambda: M())
