# PEP 695 type parameters and type aliases: def f[T], class C[T], type X =,
# bounds, constraints and defaults (PEP 696) evaluated lazily, TypeVarTuple
# and ParamSpec, __type_params__, the implicit Generic base, qualified
# names, and the syntax errors.
import typing


def show(label, fn):
    try:
        print(label, "->", fn())
    except SyntaxError as e:
        print(label, "->", type(e).__name__, e.msg, e.lineno)
    except Exception as e:
        print(label, "->", type(e).__name__, e)


def first[T](items: list[T]) -> T:
    """The first item."""
    return items[0]


print(first([3, 4]), first.__name__, first.__qualname__, first.__doc__)
print(first.__type_params__, first.__annotations__)
T = first.__type_params__[0]
print(type(T).__name__, type(T).__module__, T.__module__, repr(T), T.__infer_variance__)
print(T.__bound__, T.__constraints__, T.__default__, T.has_default())


def many[T: int, U: (str, bytes), *Ts, **P, D = float](a: T, *args: *Ts) -> U:
    pass


tv, uv, tsv, pv, dv = many.__type_params__
print([type(x).__name__ for x in many.__type_params__])
print(tv.__bound__, uv.__constraints__, dv.__default__, dv.has_default(), repr(tsv), repr(pv), pv.args, pv.kwargs)
print(isinstance(tv, typing.TypeVar), isinstance(pv, typing.ParamSpec), isinstance(tsv, typing.TypeVarTuple))


def lazy[T: Undefined]():
    pass


print(lazy.__type_params__)
show("lazy bound", lambda: lazy.__type_params__[0].__bound__)

x = 1


def late[T: x]():
    pass


x = 2
print("bound read late", late.__type_params__[0].__bound__)


def deco(f):
    print("decorating", f.__name__, f.__type_params__)
    return f


@deco
def defaults[T](a, b=2, *, c=3) -> T:
    return (a, b, c)


print(defaults(1), defaults.__defaults__, defaults.__kwdefaults__)
show("default sees T", lambda: exec("def g[T](x=T): pass"))


def numbers[T](n):
    yield from range(n)


print(list(numbers(3)), numbers.__type_params__)


class Box[T]:
    """A box."""

    def __init__(self, item: T):
        self.item = item

    def get(self) -> T:
        return self.item

    def kind(self):
        return T


print(Box.__doc__, Box.__type_params__, Box.__parameters__, Box.__bases__, Box.__orig_bases__)
print(Box.__mro__)
print(Box[int], Box[int](5).get(), Box(1).kind(), "__type_params__" in Box.__dict__)


class Pair[K, V](Box[K]):
    pass


print(Pair.__bases__, Pair.__orig_bases__, Pair.__parameters__)
show("plain generic twice", lambda: exec("from typing import Generic\nclass C[T](Generic[T]): pass"))


def make():
    class Local[T]:
        def me(self):
            return Local

    return Local


L = make()
print(L.__qualname__, L().me() is L)


class Outer:
    class Inner[T]:
        pass

    def method[T](self, x: T) -> T:
        return x

    type Alias = list[int]


print(Outer.Inner.__qualname__, Outer.method.__qualname__, Outer().method(7), Outer.Alias.__qualname__)


def plain():
    pass


class Plain:
    pass


print(plain.__type_params__, Plain.__type_params__, int.__type_params__)

type Number = int | float
print(Number, type(Number).__name__, Number.__name__, Number.__module__, Number.__value__, Number.__type_params__)
print(Number | None)
show("not generic", lambda: Number[int])

type Mapping[K, V = int] = dict[K, V]
print(Mapping.__value__, Mapping.__type_params__, Mapping.__parameters__, Mapping[str])
print(Mapping.__type_params__[1].__default__)

type Later = NotYetDefined
show("lazy value", lambda: Later.__value__)
NotYetDefined = bytes
print(Later.__value__)

type Variadic[*Ts] = tuple[*Ts]
print(Variadic.__parameters__, tuple[int, *tuple[str, ...]])


def unpacked[*Ts = *tuple[int, str]]():
    pass


print(unpacked.__type_params__[0].__default__)

manual = typing.TypeAliasType("Manual", int)
print(manual, manual.__value__, manual.__module__, manual.__type_params__)
show("type_params not a tuple", lambda: typing.TypeAliasType("M", int, type_params=[]))

V = typing.TypeVar("V")
print(V.__module__, repr(V), repr(typing.TypeVar("Co", covariant=True)), repr(typing.TypeVar("Contra", contravariant=True)))
show("single constraint", lambda: typing.TypeVar("W", int))
show("bound and constraints", lambda: typing.TypeVar("W", int, str, bound=int))
show("bivariant", lambda: typing.TypeVar("W", covariant=True, contravariant=True))
show("subclass TypeVar", lambda: type("Z", (typing.TypeVar,), {}))
show("TypeVar base", lambda: exec("class Z(typing.TypeVar('Q')): pass", {"typing": typing}))
print(typing.NoDefault, V.__reduce__(), V | int)

type = 3
print("type still a name", type)
del type
print(type(1))

for bad in ["def f[T, T](): pass", "def f[*Ts: int](): pass", "def f[**P: int](): pass",
            "def f[T = int, U](): pass", "def f[](): pass", "class C[]: pass", "type X[] = int"]:
    show(bad, lambda: compile(bad, "<case>", "exec"))
