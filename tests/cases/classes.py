class Vector:
    def __init__(self, x, y):
        self.x = x
        self.y = y

    def __add__(self, other):
        return Vector(self.x + other.x, self.y + other.y)

    def __sub__(self, other):
        return Vector(self.x - other.x, self.y - other.y)

    def __mul__(self, k):
        return Vector(self.x * k, self.y * k)

    def __rmul__(self, k):
        return self * k

    def __eq__(self, other):
        return isinstance(other, Vector) and self.x == other.x and self.y == other.y

    def __hash__(self):
        return hash((self.x, self.y))

    def __repr__(self):
        return f"Vector({self.x}, {self.y})"

    def __len__(self):
        return 2

    def __getitem__(self, i):
        return (self.x, self.y)[i]

    def __iter__(self):
        yield self.x
        yield self.y

    def __bool__(self):
        return self.x != 0 or self.y != 0

    def __lt__(self, other):
        return (self.x, self.y) < (other.x, other.y)


v = Vector(1, 2)
w = Vector(3, 4)
print(v + w, w - v, v * 3, 2 * v, v == Vector(1, 2), v != w)
print(len(v), v[0], v[-1], list(v), bool(Vector(0, 0)), {v: "a"}[Vector(1, 2)])
print(sorted([w, v, Vector(0, 9)]), max(v, w), tuple(w))


class Temperature:
    unit = "C"

    def __init__(self, celsius):
        self._celsius = celsius

    @property
    def fahrenheit(self):
        return self._celsius * 9 / 5 + 32

    @fahrenheit.setter
    def fahrenheit(self, value):
        self._celsius = (value - 32) * 5 / 9

    @staticmethod
    def describe():
        return "temperature"

    @classmethod
    def freezing(cls):
        return cls(0)


t = Temperature(100)
print(t.fahrenheit)
t.fahrenheit = 32
print(t._celsius, Temperature.describe(), Temperature.freezing().fahrenheit, t.unit)


class Base:
    def __init__(self):
        self.log = ["Base"]

    def hello(self):
        return "Base.hello"


class Left(Base):
    def __init__(self):
        super().__init__()
        self.log.append("Left")

    def hello(self):
        return "Left>" + super().hello()


class Right(Base):
    def __init__(self):
        super().__init__()
        self.log.append("Right")

    def hello(self):
        return "Right>" + super().hello()


class Diamond(Left, Right):
    def __init__(self):
        super().__init__()
        self.log.append("Diamond")


d = Diamond()
print(d.log, d.hello())
print([c.__name__ for c in Diamond.__mro__])
print(isinstance(d, Base), issubclass(Diamond, Right), issubclass(Base, Diamond))


class Counter:
    count = 0

    def __init__(self):
        Counter.count += 1
        self.id = Counter.count

    def __call__(self, x):
        return x * self.id

    def __contains__(self, item):
        return item == self.id

    def __str__(self):
        return f"Counter#{self.id}"


a = Counter()
b = Counter()
print(Counter.count, a(10), b(10), 2 in b, 1 in b, str(a), [str(b)])
print(hasattr(a, "id"), getattr(a, "missing", "dflt"), type(a).__name__)
setattr(a, "extra", 5)
print(a.extra, vars(a))
delattr(a, "extra")
print(hasattr(a, "extra"))


class Stack:
    def __init__(self):
        self.items = []

    def push(self, x):
        self.items.append(x)
        return self

    def pop(self):
        if not self.items:
            raise IndexError("pop from empty stack")
        return self.items.pop()


s = Stack().push(1).push(2).push(3)
print(s.pop(), s.pop(), s.items)
try:
    Stack().pop()
except IndexError as e:
    print("error:", e)


class Meta:
    __slots__ = ()

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__()
        cls.registered = True


class Plugin(Meta):
    pass


print(Plugin.registered)


class WithClassAttr:
    items = [1, 2, 3]
    doubled = [x * 2 for x in items]


print(WithClassAttr.doubled)


class Node:
    def __init__(self, value, children=None):
        self.value = value
        self.children = children or []

    def walk(self):
        yield self.value
        for child in self.children:
            yield from child.walk()


tree = Node(1, [Node(2, [Node(4)]), Node(3)])
print(list(tree.walk()))
print(Vector.__name__, Vector.__qualname__, Node.walk.__name__)


class Shape:
    def area(self):
        raise NotImplementedError

    def __repr__(self):
        return f"{type(self).__name__}(area={self.area():.2f})"


class Circle(Shape):
    def __init__(self, r):
        self.r = r

    def area(self):
        return 3.141592653589793 * self.r ** 2


class Square(Shape):
    def __init__(self, s):
        self.s = s

    def area(self):
        return self.s * self.s


print([Circle(1), Square(2)], sorted([Circle(2), Square(3)], key=lambda s: s.area()))


# super objects: bound and unbound, their members, __get__, copying and
# pickling, and super's argument checks.
import copy
import pickle


class SA:
    def f(self):
        return "SA"


class SB(SA):
    def f(self):
        return "SB" + super().f()

    def same_class(self):
        nonlocal __class__
        __class__ = SB
        return super().f()


def attempt(label, fn):
    try:
        print(label, fn())
    except Exception as e:
        print(label, type(e).__name__, e)


sb = SB()
bound = super(SB, sb)
print("super members", bound.__thisclass__.__name__, bound.__self__ is sb, bound.__self_class__.__name__, bound.f())
unbound = super(SB)
print("unbound", repr(unbound), unbound.__self__, unbound.__self_class__, repr(super(SB, None)))
attempt("unbound lookup", lambda: unbound.f)
print("unbound get", unbound.__get__(sb).f(), bound.__get__(sb) is bound)
attempt("get none none", lambda: unbound.__get__(None))
attempt("set member", lambda: setattr(bound, "__self__", 1))
attempt("del member", lambda: delattr(bound, "__thisclass__"))
attempt("set other", lambda: setattr(bound, "x", 1))
attempt("arg type", lambda: super(1))
attempt("three args", lambda: super(SB, sb, 1))
attempt("keyword", lambda: super(SB, obj=sb))
print("reduce", bound.__reduce__ == sb.__reduce__, bound.__reduce__()[1])
print("copies", copy.copy(bound) is bound, copy.deepcopy(bound).f())
print("pickled", pickle.loads(pickle.dumps(bound)).__thisclass__.__name__,
      pickle.loads(pickle.dumps(unbound)).__self__)
print("same class cell", sb.same_class())


# A method a decorator replaced without functools.wraps never reaches the
# class, but its __class__ cell still holds the class whose body defined it.
import types


def plain_cache(method):
    def wrapper(self, *args):
        bound = types.MethodType(method, self)
        return bound(*args)
    return wrapper


class Folded(str):
    @plain_cache
    def lower(self):
        return "folded:" + super().lower()

    @plain_cache
    def nested(self):
        def inner():
            return __class__.__name__
        return inner()


print("wrapped cell", Folded("ABC").lower(), Folded("x").nested())


# Subclasses of super: their instances look up past the class as super does,
# bind as descriptors (type(self)(cls, obj)) and keep their own attributes.
class mysuper(super):
    def __init__(self, *args):
        return super(mysuper, self).__init__(*args)


class SE(SB):
    def f(self):
        return "SE" + mysuper(SE, self).f()


class SF(SE):
    def f(self):
        s = self.__super
        return "SF[%s]" % s.__class__.__name__ + s.f()


SF._SF__super = mysuper(SF)
print("super subclass", SE().f(), SF().f(), type(SF.__dict__["_SF__super"]).__name__)


class plainsuper(super):
    pass


ps = plainsuper(SB, sb)
print("plain subclass", ps.__class__.__name__, repr(ps).split(" at ")[0], ps.__thisclass__.__name__, ps.f())
print("uninitialized", repr(plainsuper.__new__(plainsuper)))
attempt("subclass missing", lambda: ps.nothing)
attempt("init non-super", lambda: super.__init__(1, SB))
SG = type("SG", (SA,), {"sup": super(SA)})
print("unbound class attr", type(SG().sup).__name__, SG().sup.__self_class__.__name__, SG.sup.__self__)


# A metaclass's mro() sees the class's namespace, as type.__new__ fills it
# before PyType_Ready orders the class.
class MroMeta(type):
    def mro(cls):
        print("mro sees", sorted(k for k in cls.__dict__ if not k.startswith("__")))
        return super().mro()


class Ordered(metaclass=MroMeta):
    def f(self):
        return __class__.__name__


print("mro class", Ordered().f())


# Rich comparisons ignore a comparison method whose lookup fails (a
# property whose getter raises): == falls back to identity.
def raising_getter(self):
    raise AttributeError("raising getter")


class BadEq:
    __eq__ = property(raising_getter)
    __lt__ = property(raising_getter)


bad = BadEq()
attempt("bad eq", lambda: (bad == bad, BadEq() == BadEq(), BadEq() != BadEq()))
attempt("bad lt", lambda: BadEq() < BadEq())


# A method hashes by its object's identity and its function, so each
# lookup's new method object hashes alike (the object's __hash__ is
# not called).
class Unhashable:
    def f(self):
        pass

    def __eq__(self, other):
        return True

    def __hash__(self):
        raise TypeError("unhashable")


u = Unhashable()
print("method hash", hash(u.f) == hash(u.f), u.f == u.f, u.f == Unhashable().f, len({u.f, u.f}))


# type.__call__ is type's own slot: it makes an instance without the
# metaclass's __call__, which may call it.
class CountingMeta(type):
    calls = 0

    def __call__(cls, *args, **kwargs):
        CountingMeta.calls += 1
        return type.__call__(cls, *args, **kwargs)


class Counted(metaclass=CountingMeta):
    def __init__(self, obj):
        self.obj = obj


print("type.__call__", Counted(5).obj, type.__call__(Counted, obj=6).obj, CountingMeta.calls, type.__call__(type, 1))
attempt("type.__call__ non-type", lambda: type.__call__(1))
attempt("type.mro non-type", lambda: type.mro(1))


# classmethod and staticmethod objects have a __dict__ holding the wrapped
# callable's __module__, __name__, __qualname__ and __doc__, and
# __annotations__ once read; nothing else comes from the callable.
def wrapped_fn(cls, a: int) -> str:
    "wrapped doc"


wrapped_fn.extra = 1
for deco in (classmethod, staticmethod):
    tn = deco.__name__
    w = deco(wrapped_fn)
    print(tn, w.__dict__, w.__wrapped__ is wrapped_fn, w.__func__ is wrapped_fn)
    print(tn, "extra" in dir(w), getattr(w, "extra", "no extra"), repr(w).startswith(f"<{tn}(<function wrapped_fn"))
    print(tn, w.__annotations__, sorted(w.__dict__))
    w.x = 42
    print(tn, w.x, "x" in dir(w))
    del w.x
    for label, action in [("del x", lambda: delattr(w, "x")), ("set __func__", lambda: setattr(w, "__func__", 1)),
                          ("set __isabstractmethod__", lambda: setattr(w, "__isabstractmethod__", True)),
                          ("set __dict__", lambda: setattr(w, "__dict__", 1)), ("del __dict__", lambda: delattr(w, "__dict__")),
                          ("keyword", lambda: deco(wrapped_fn, kw=1)), ("no args", lambda: deco())]:
        try:
            action()
            print(tn, label, "ok")
        except (AttributeError, TypeError) as e:
            print(tn, label, type(e).__name__, e)
    w.__dict__ = {"a": 1}
    print(tn, w.a, w.__dict__, getattr(w, "__name__", "no name"))


class ImplicitWrappers:
    def __init_subclass__(cls):
        pass

    def __new__(cls):
        return object.__new__(cls)


print(ImplicitWrappers.__dict__["__new__"].__dict__["__qualname__"],
      ImplicitWrappers.__dict__["__init_subclass__"].__name__)
print(callable(staticmethod(len)), staticmethod(len)([1, 2]), staticmethod(len).__call__("abc"), callable(classmethod(len)))


# A property's fget, fset and fdel are read-only, its __isabstractmethod__
# is not writable; deleting __doc__ leaves None and deleting __name__ gives
# the getter's name again.
def getter_fn(self):
    "getter doc"
    return 1


prop = property(getter_fn)
prop.__name__ = "given"
for label, action in [("set fget", lambda: setattr(prop, "fget", 42)), ("del fset", lambda: delattr(prop, "fdel")),
                      ("set __isabstractmethod__", lambda: setattr(prop, "__isabstractmethod__", True))]:
    try:
        action()
        print("property", label, "ok")
    except AttributeError as e:
        print("property", label, e)
print("property names", prop.__name__, prop.__doc__)
del prop.__name__
del prop.__doc__
print("property names after del", prop.__name__, prop.__doc__)

# A non-str key in a class namespace is a RuntimeWarning.
import warnings
with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")
    NonStr = type("NonStr", (), {1: 2, "a": 3})
print("non-str key", [(w.category.__name__, str(w.message)) for w in caught], NonStr.a)


# A metaclass descriptor with __set__ but no __get__ does not hide the
# class's own attribute (type_getattro).
class SetOnly:
    def __set__(self, obj, value):
        pass


class SetOnlyMeta(type):
    pass


class UsesSetOnly(metaclass=SetOnlyMeta):
    pass


UsesSetOnly.a = 42
SetOnlyMeta.a = SetOnly()
print("set-only meta descriptor", UsesSetOnly.a)


# A comparison method's __get__ that raises: an AttributeError means no
# method, another error stands.
def key_getter(self):
    raise KeyError("from __get__")


class KeyEq:
    __eq__ = property(key_getter)
    __lt__ = property(key_getter)


attempt("key eq", lambda: KeyEq() == 1)
attempt("key lt", lambda: KeyEq() < 1)


# A bound method's __get__ gives it back; its repr names a callable by its
# __qualname__ or __name__.
class Binder:
    def meth(self):
        return self


bound_meth = Binder().meth
print("method __get__", bound_meth.__get__(1, int) is bound_meth, bound_meth.__get__(None, int) is bound_meth)
attempt("method __get__ none", lambda: bound_meth.__get__(None))
import types as _types


class NamedCallable:
    def __call__(self, arg):
        pass


named = NamedCallable()
callable_method = _types.MethodType(named, 5)
print("method repr", repr(callable_method))
named.__name__ = "name"
print("method repr", repr(callable_method))
named.__qualname__ = "qualname"
print("method repr", repr(callable_method))


# isinstance and super read the __class__ a __getattribute__ gives (a
# proxy's).
class Proxy:
    def __init__(self, obj):
        self.__obj = obj

    def __getattribute__(self, name):
        if name.startswith("_Proxy__"):
            return object.__getattribute__(self, name)
        return getattr(self.__obj, name)


class ProxBase:
    def f(self):
        return "ProxBase.f"


class ProxSub(ProxBase):
    def f(self):
        return "ProxSub.f " + super(ProxSub, self).f()


proxied = Proxy(ProxSub())
print("proxy isinstance", isinstance(proxied, ProxBase), isinstance(proxied, (int, ProxSub)), type(proxied).__name__)
print("proxy super", ProxSub.f(proxied), super(ProxBase, proxied))


# A class has a __dict__ or __weakref__ when any base has one; a builtin
# base with items gets a __weakref__ only when __slots__ names it.
import weakref as _weakref


def layout_of(cls, *args):
    instance = cls(*args)
    has_dict = hasattr(instance, "__dict__")
    try:
        _weakref.ref(instance)
        has_weakref = True
    except TypeError:
        has_weakref = False
    return (has_dict, has_weakref)


class WeakSlot:
    __slots__ = ("__weakref__",)


class DictSlot:
    __slots__ = ("__dict__",)


class NamedSlot:
    __slots__ = ("a",)


class Plain:
    pass


for slot_bases in ((WeakSlot, DictSlot), (NamedSlot, DictSlot), (NamedSlot, WeakSlot), (int, WeakSlot), (int, Plain),
                   (tuple, WeakSlot), (tuple, Plain)):
    combined = type("Combined", slot_bases, {"__slots__": ()})
    print("layout", [b.__name__ for b in slot_bases], layout_of(combined))
both = type("Both", (WeakSlot, DictSlot), {"__slots__": ()})()
both.foo = 42
print("layout dict", both.__dict__)
# (A getset of its own for what a secondary base provides.)
for owner in (type(both), type("IntPlainSlots", (int, Plain), {"__slots__": ()})):
    print("layout getsets", sorted(k for k in owner.__dict__ if k in ("__dict__", "__weakref__")))
print("layout int weakref slot", layout_of(type("IntWeak", (int,), {"__slots__": ("__weakref__",)})))
print("layout int plain", layout_of(type("IntPlain", (int,), {})))


# A __slots__ member descriptor applies only to its class's instances.
attempt("member set other", lambda: NamedSlot.a.__set__(Plain(), 3))
attempt("member get other", lambda: NamedSlot.a.__get__(Plain()))
attempt("member del other", lambda: NamedSlot.a.__delete__(5))


# type.__call__ runs __init__ of the type __new__ returned (a subclass).
class FunnyNew:
    def __new__(cls, arg):
        if isinstance(arg, int):
            return object.__new__(FunnySub)
        return object.__new__(cls)


class FunnySub(FunnyNew):
    def __init__(self, arg):
        self.foo = arg


funny = FunnyNew(1)
print("funny new", type(funny).__name__, funny.foo)

# object() has no __dict__; type.__dict__'s getsets set and delete through
# the class, and the read-only ones say so.
attempt("object dict", lambda: object().__dict__)
attempt("type doc set list", lambda: type.__dict__["__doc__"].__set__(list, "blah"))
attempt("type doc set int", lambda: type.__dict__["__doc__"].__set__(1, "blah"))


class Documented:
    "elephant"


type.__dict__["__doc__"].__set__(Documented, "banana")
attempt("type doc del", lambda: type.__dict__["__doc__"].__delete__(Documented))
print("type doc", Documented.__doc__)
attempt("type mro set", lambda: type.__dict__["__mro__"].__set__(Documented, ()))
attempt("int real set", lambda: int.__dict__["real"].__set__(1, 2))
attempt("slice start set", lambda: slice.__dict__["start"].__set__(slice(1), 2))

# module.__new__ makes a module without a name.
import types as _types

bare_module = _types.ModuleType.__new__(_types.ModuleType)
print("bare module", repr(bare_module), hasattr(bare_module, "__name__"), bare_module.__dict__)
bare_module.foo = 1
print("bare module dict", bare_module.__dict__)

# The __dict__ and __weakref__ getsets apply only where the layout has one.
dict_getset = Plain.__dict__["__dict__"]
weakref_getset = Plain.__dict__["__weakref__"]
attempt("dict getset bool", lambda: dict_getset.__get__(True, bool))
attempt("dict getset slots", lambda: dict_getset.__get__(NamedSlot(), NamedSlot))
print("dict getset type", type(dict_getset.__get__(type, type)).__name__)
attempt("weakref getset slots", lambda: weakref_getset.__get__(NamedSlot(), NamedSlot))
attempt("weakref getset type", lambda: weakref_getset.__get__(type, type))


class DictBase:
    pass


class DictBaseMeta(DictBase, type):
    pass


class WithDictBaseMeta(metaclass=DictBaseMeta):
    pass


print("meta dict getset", type(WithDictBaseMeta.__dict__).__name__)
attempt("meta dict set", lambda: DictBase.__dict__["__dict__"].__set__(WithDictBaseMeta, {}))


# A ModuleType subclass's __slots__ hold values apart from its namespace.
class SlottedModule(_types.ModuleType):
    __slots__ = ("a", "b")


slotted = SlottedModule("slotted")
attempt("module slot unset", lambda: slotted.a)
slotted.a, slotted.b = 1, 2
print("module slots", slotted.a, slotted.b, "a" in slotted.__dict__)
del slotted.a
attempt("module slot deleted", lambda: slotted.a)


# Setting or deleting a builtin object's read-only attribute.
def set_real():
    (1).real = 2


def del_start():
    del slice(1).start


def del_method():
    del (1).bit_length


def del_missing():
    del (1).foo


for no_dict_op in (set_real, del_start, del_method, del_missing):
    attempt(no_dict_op.__name__, no_dict_op)


# A builtin type's method stored on a subclass acts on its builtin value.
class MixedSlots(dict):
    __setattr__ = dict.__setitem__
    __neg__ = dict.copy


mixed = MixedSlots()
mixed.y = 42
print("mixed slots", mixed["y"], -mixed, mixed == -mixed)

# bytearray.__init__ makes the contents again; a subclass's instance starts
# empty for it.
refilled = bytearray(b"xy")
bytearray.__init__(refilled, "abc\xbd€", encoding="latin1", errors="replace")
print("bytearray init", refilled)


class PlainBytes(bytearray):
    pass


class OwnInitBytes(bytearray):
    def __init__(self, x):
        self.x = x


class SuperInitBytes(bytearray):
    def __init__(self, s):
        super().__init__(s, "latin1")


print("bytearray subclasses", PlainBytes(b"abc"), PlainBytes("ab", "latin1"), OwnInitBytes(b"zz"), SuperInitBytes("h\xe9"))
attempt("bytearray subclass str", lambda: PlainBytes("ab"))


# A custom mro() must keep the class's layout.
def devious_mro():
    class DeviousMeta(type):
        def mro(self):
            return [self, dict, object]

    class Devious(object, metaclass=DeviousMeta):
        pass
    return Devious


attempt("devious mro", devious_mro)


# __class__ assignment between classes that add slots needs the same base;
# __bases__ assignment checks the new best base's layout.
class SlotsAB(object):
    __slots__ = ["a", "b"]


class SlotsBA(object):
    __slots__ = ["b", "a"]


class MoreAB(SlotsAB):
    __slots__ = ["e"]


class MoreBA(SlotsBA):
    __slots__ = ["e"]


def assign_class(source, target):
    instance = source()
    instance.__class__ = target
    return type(instance).__name__


attempt("class assign same slots", lambda: assign_class(SlotsAB, SlotsBA))
attempt("class assign other base", lambda: assign_class(MoreAB, MoreBA))


class LayoutC:
    pass


class LayoutD(LayoutC):
    pass


def assign_bases():
    LayoutD.__bases__ = (LayoutC, list)


attempt("bases with list", assign_bases)


# __classcell__ must be a cell; __qualname__ a str; either may be a slot.
def bad_classcell():
    class BadCell:
        __classcell__ = 42
        __slots__ = ["__classcell__"]


def bad_qualname():
    class BadQualname:
        __qualname__ = object()
        __slots__ = ["__qualname__"]


attempt("bad classcell", bad_classcell)
attempt("bad qualname", bad_qualname)


class QualnameSlot:
    __slots__ = ["__qualname__"]


qualname_holder = QualnameSlot()
print("qualname slot", QualnameSlot.__qualname__, type(QualnameSlot.__dict__["__qualname__"]).__name__,
      hasattr(qualname_holder, "__qualname__"))
qualname_holder.__qualname__ = "q"
print("qualname slot set", qualname_holder.__qualname__)


# __new__ is looked up on the class: a class method gets the class twice,
# a static method once.
class ClassNew:
    @classmethod
    def __new__(*args):
        return args


class ClassNewSub(ClassNew):
    pass


class StaticNew:
    @staticmethod
    def __new__(*args):
        return args


print("classmethod new", ClassNew(1, 2) == (ClassNew, ClassNew, 1, 2), ClassNewSub(1, 2) == (ClassNewSub, ClassNewSub, 1, 2))
print("staticmethod new", StaticNew(1, 2) == (StaticNew, 1, 2))

# A module module.__new__ made has an empty __dict__ until it is given
# names.
nameless = _types.ModuleType.__new__(_types.ModuleType)
str(nameless)
print("nameless module", hasattr(nameless, "__name__"), hasattr(nameless, "__file__"), nameless.__dict__,
      nameless.__doc__ == _types.ModuleType.__doc__)


# with looks up __enter__ and __exit__ on the type (a descriptor's __get__
# runs), not through __getattribute__.
special_calls = []


class LoggingAccess:
    def __getattribute__(self, attr):
        special_calls.append(attr)
        return object.__getattribute__(self, attr)


class DescrEnter:
    def __get__(self, obj, owner):
        special_calls.append("descr get")
        return lambda *args: obj


class WithLogged(LoggingAccess):
    __enter__ = DescrEnter()

    def __exit__(self, *exc):
        return None


with WithLogged():
    pass
print("with special lookup", special_calls)


# __bases__ assignment keeps the solid layout, and a __dict__ or __weakref__
# the new base brings must be one the class has; a final type is refused.
class BasesPlain:
    pass


class BasesDictOnly:
    __slots__ = ("__dict__",)


class BasesWeakOnly:
    __slots__ = ("__weakref__",)


class BasesEmpty:
    __slots__ = ()


class BasesNamed:
    __slots__ = ("x",)


class TargetPlain:
    pass


class TargetDictOnly:
    __slots__ = ("__dict__",)


class BasesInt(int):
    __slots__ = ()


def try_bases(source, target):
    original = source.__bases__
    try:
        source.__bases__ = (target,)
    except TypeError as exc:
        return "TypeError " + str(exc)
    source.__bases__ = original
    return "ok"


print("bases plain", try_bases(BasesPlain, TargetPlain))
print("bases dict only", try_bases(BasesDictOnly, TargetPlain), try_bases(BasesDictOnly, TargetDictOnly))
print("bases weak only", try_bases(BasesWeakOnly, TargetDictOnly))
print("bases named", try_bases(BasesEmpty, BasesNamed))
print("bases final", try_bases(BasesInt, bool))


# A str subclass may name a class.
class NameStr(str):
    pass


class Renamed:
    pass


Renamed.__name__ = NameStr("Fresh")
Renamed.__qualname__ = NameStr("Outer.Fresh")
print("str subclass names", Renamed.__name__, Renamed.__qualname__)

# A bound special method of a builtin type has __objclass__ (CPython's
# method-wrapper); another bound method does not.
print("objclass", [].__add__.__objclass__, (1).__add__.__objclass__)
attempt("objclass plain method", lambda: [].append.__objclass__)


# Slot names in __slotnames__ may be str subclasses; they are read with
# getattr, so __getattr__ supplies a missing one.
class SlotNamed:
    __slotnames__ = [NameStr("spam")]

    def __getattr__(self, attr):
        if attr == "spam":
            return 42
        raise AttributeError(attr)


print("slotnames state", SlotNamed().__reduce_ex__(2)[2])


# A metaclass's mro() runs before the class has an MRO, and a class it
# leaves out of its own MRO is refused.
class PendingMroMeta(type):
    seen = []

    def mro(cls):
        PendingMroMeta.seen.append(cls.__mro__)
        if cls.__name__ == "PendingMro":
            try:
                class Extending(cls):
                    pass
            except TypeError as exc:
                PendingMroMeta.seen.append(str(exc))
        return type.mro(cls)


class PendingMro(metaclass=PendingMroMeta):
    pass


print("mro pending", PendingMroMeta.seen, PendingMro.__mro__[0].__name__)


class OtherBase:
    pass


class DroppingMeta(type):
    def mro(cls):
        return (OtherBase,)


def dropping_class():
    class Dropped(metaclass=DroppingMeta):
        pass


attempt("mro without class", dropping_class)


# A reentrant __bases__ assignment from mro() wins over the outer one.
class ReentrantMeta(type):
    ready = False

    def mro(cls):
        if ReentrantMeta.ready and cls.__name__ == "ReC":
            ReentrantMeta.ready = False
            ReC.__bases__ = (ReB2,)
        return type.mro(cls)


class ReA(metaclass=ReentrantMeta):
    pass


class ReB1(ReA):
    pass


class ReB2(ReA):
    pass


class ReC(ReA):
    pass


ReentrantMeta.ready = True
ReC.__bases__ = (ReB1,)
print("reentrant bases", [b.__name__ for b in ReC.__bases__], ReB1.__subclasses__(), [c.__name__ for c in ReB2.__subclasses__()],
      [c.__name__ for c in ReC.__mro__])


# A builtin type's getset and member descriptors carry CPython's docstrings.
print("descriptor docs", complex.real.__doc__, "|", int.imag.__doc__, "|", slice.start.__doc__, "|", AttributeError.name.__doc__)
print("descriptor doc lines", repr(memoryview.ndim.__doc__))


# getset and member descriptors are data descriptors: their types have
# __get__, __set__ and __delete__ (inspect.isdatadescriptor, _finddoc).
import inspect as _inspect
import types as _types


class _SlottedA:
    __slots__ = ("a",)


_sa = _SlottedA()
for _d in (int.real, _SlottedA.a, _types.FunctionType.__globals__, type.__dict__["__dict__"]):
    print("descriptor kind", type(_d).__name__, _inspect.isdatadescriptor(_d), _inspect.ismethoddescriptor(_d),
          _inspect.isgetsetdescriptor(_d), _inspect.ismemberdescriptor(_d))
print("getset __get__", _types.GetSetDescriptorType.__get__(int.real, 7),
      _types.GetSetDescriptorType.__get__(int.real, None, int) is int.real)
_types.MemberDescriptorType.__set__(_SlottedA.a, _sa, 3)
print("member __set__", _sa.a, _types.MemberDescriptorType.__get__(_SlottedA.a, _sa))
_types.MemberDescriptorType.__delete__(_SlottedA.a, _sa)
print("member __delete__", hasattr(_sa, "a"))
print("finddoc", _inspect._finddoc(int.real), "|", _inspect.getdoc(complex.imag))
try:
    _types.GetSetDescriptorType.__set__(int.real, 5, 1)
except AttributeError as _e:
    print("getset __set__ readonly", _e)


# __getattr__ hooks: object.__getattribute__ and type.__getattribute__ skip
# them; a metaclass's __getattr__ answers a class's missing attributes, and
# super() in a metaclass's method binds to the class.
class _HookA:
    def __getattr__(self, name):
        return "hook:" + name


print("hooked instance", _HookA().x)
try:
    object.__getattribute__(_HookA(), "x")
except AttributeError as _e:
    print("object.__getattribute__ no hook:", _e)


class _HookM(type):
    def __getattribute__(cls, name):
        if name == "special":
            return "M-special"
        return super().__getattribute__(name)

    def __getattr__(cls, name):
        return "M-hook:" + name


class _HookC(metaclass=_HookM):
    y = 1


print("meta hooks", _HookC.special, _HookC.y, _HookC.zzz, getattr(_HookC, "q", "dflt"), hasattr(_HookC, "q"))
try:
    type.__getattribute__(_HookC, "zzz")
except AttributeError as _e:
    print("type.__getattribute__ no hook:", _e)


class _HookM1(type):
    def __getattr__(cls, name):
        if name == "one":
            return 1
        return super().__getattr__(name)


class _HookC1(metaclass=_HookM1):
    pass


print("meta __getattr__", _HookC1.one, hasattr(_HookC1, "one"), getattr(_HookC1, "two", "dflt"))
try:
    _HookC1.two
except AttributeError as _e:
    print("meta __getattr__ super:", _e)
print("super in metaclass", super(_HookM1, _HookC1).__getattribute__("__name__"))
for _t in (_types.GetSetDescriptorType, _types.MemberDescriptorType):
    print("descriptor type dict", _t.__name__, [n for n in ("__name__", "__qualname__", "__objclass__", "__get__", "__set__", "__delete__") if n in _t.__dict__],
          repr(_t.__dict__["__qualname__"]), _t.__dict__["__name__"].__get__(int.real if _t is _types.GetSetDescriptorType else _SlottedA.a))


# An AttributeError from a descriptor (a property's getter, a
# DynamicClassAttribute on the class) falls back to __getattr__, the class's
# or the metaclass's (slot_tp_getattr_hook).
class _PropHook:
    @property
    def p(self):
        raise AttributeError("from property")

    def __getattr__(self, name):
        return "hook:" + name


print("property AttributeError hook", _PropHook().p, getattr(_PropHook(), "p"), hasattr(_PropHook(), "p"))


class _DcaMeta(type):
    def __getattr__(cls, name):
        if name == "eggs":
            return "scrambled"
        return super().__getattr__(name)


class _Dca(metaclass=_DcaMeta):
    @_types.DynamicClassAttribute
    def eggs(self):
        return "spam"


print("DynamicClassAttribute hook", _Dca.eggs, _Dca().eggs, getattr(_Dca, "eggs"))


class _NoHook:
    @property
    def q(self):
        raise AttributeError("no hook")


try:
    _NoHook().q
except AttributeError as _e:
    print("property AttributeError without hook:", _e)

# __new__ as a descriptor: functools.partial and partialmethod, a custom
# descriptor (called through its __get__(None, cls)), and builtin method
# descriptors (unbound type methods have __get__).
import functools as _functools


class _CustomDescr:
    def __init__(self, func):
        self.func = func

    def __get__(self, instance, owner):
        return self.func.__get__(instance, owner)


class _NewPartial:
    __new__ = _functools.partial(lambda x, cls, a: (x, a), 2)


class _NewPartialMethod:
    __new__ = _functools.partialmethod(lambda cls, x, a: (x, a), 2)


class _NewCustom:
    @_CustomDescr
    def __new__(cls, a):
        return a


class _NewMethodWrapper:
    __new__ = type.__or__.__get__(int, type)


class _NewWrapperDescr:
    __new__ = type.__or__


print("descriptor __new__", _NewPartial(1), _NewPartialMethod(1), _NewCustom(1), _NewWrapperDescr(int), _NewMethodWrapper())
print("signatures", _inspect.signature(_NewPartial), _inspect.signature(_NewPartialMethod), _inspect.signature(_NewCustom),
      _inspect.signature(_NewCustom.__new__))
print("method descriptor __get__", str.join.__get__("-")(["a", "b"]), hasattr(len, "__get__"), hasattr("a".join, "__get__"),
      hasattr(int.__new__, "__get__"))
