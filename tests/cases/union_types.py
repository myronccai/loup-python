# X | Y and typing.Union (one type since 3.14), Python 3.15's sentinel
# builtin, docstrings as the 3.13+ compiler stores them, bytes regular
# expressions, int() and float() of bytes, copy through __reduce__, and
# the builtin classes that cannot be subclassed.
import copy
import re
import types
import typing


def attempt(label, fn):
    try:
        print(label, "->", fn())
    except Exception as e:
        print(label, "->", type(e).__name__ + ":", e)


# ---------------------------------------------------------------- unions

u = int | str
print(type(u), types.UnionType is typing.Union, repr(u), u.__args__)
print(u.__origin__ is typing.Union, u.__name__, u.__parameters__, typing.get_args(u))
print(int | int, int | None, None | int, type(None) | int, int | str | float)
print((int | str) == (str | int), hash(int | str) == hash(str | int), len({int | str, str | int}))
print(isinstance(1, int | str), isinstance(1.5, int | str), isinstance(None, int | None))
print(issubclass(bool, int | str), issubclass(dict, int | str))
print(typing.Union[int, str], typing.Union[int], typing.Union[int, int], typing.Union[None])
print(typing.Union[int, "Later"].__args__, typing.Optional[int | str])
print(list[int] | None, int | list[int], typing.get_origin(int | str) is typing.Union)
T = typing.TypeVar("T")
S = typing.TypeVar("S")
print(T | int, int | T, (list[T] | dict[S, T]).__parameters__)
print((list[T] | dict[S, T])[int, str], (T | S)[str, str], dict[str, T][int])
attempt("int | 3", lambda: int | 3)
attempt("Union()", lambda: typing.Union())
attempt("Union[()]", lambda: typing.Union[()])
attempt("subscript", lambda: (int | str)[int])
attempt("too many", lambda: (T | int)[str, int])
attempt("too few", lambda: (T | S)[str])
attempt("setattr", lambda: setattr(int | str, "x", 1))
attempt("generic", lambda: isinstance("a", int | list[int]))
attempt("issubclass generic", lambda: issubclass(dict, int | list[int]))
attempt("list[int][str]", lambda: list[int][str])


def subclass_union():
    class X(int | str):
        pass


def subclass_union_type():
    class X(types.UnionType):
        pass


attempt("class X(int | str)", subclass_union)
attempt("class X(UnionType)", subclass_union_type)
print(copy.copy(int | str) == (int | str), copy.deepcopy(int | str) == (int | str))

# ---------------------------------------------------------------- sentinel

MISSING = sentinel("MISSING")
shown = sentinel("SHOWN", repr="<shown>")
print(repr(MISSING), str(MISSING), type(MISSING), MISSING.__name__, MISSING.__module__, bool(MISSING))
print(repr(shown), shown == shown, MISSING == shown, {MISSING: 1}[MISSING])
print(copy.copy(MISSING) is MISSING, copy.deepcopy([MISSING])[0] is MISSING, MISSING.__reduce__())
print(MISSING | int, int | MISSING, (MISSING | None).__args__)
attempt("sentinel()", lambda: sentinel())
attempt("sentinel(3)", lambda: sentinel(3))
attempt("repr=3", lambda: sentinel("A", repr=3))
attempt("keyword", lambda: sentinel("A", other=1))
attempt("set attribute", lambda: setattr(MISSING, "x", 1))
attempt("order", lambda: MISSING < MISSING)
attempt("sentinel | 3", lambda: MISSING | 3)
MISSING.__module__ = "elsewhere"
print(MISSING.__module__)


def make_sentinel():
    result = sentinel("LOCAL")
    return result


print(make_sentinel().__module__)

# ---------------------------------------------------------------- bases


def subclass_of(base):
    def make():
        return type("X", (base,), {})

    return make


for base in (bool, type(None), range, slice, memoryview, sentinel, type(len), type(lambda: 0)):
    attempt("subclass " + base.__name__, subclass_of(base))

# ---------------------------------------------------------------- docstrings


def documented():
    """
        Summary.

          Indented more.
    """


class Documented:
    """	Tabbed first line.
	Second line."""


def one_line():
    "  padded  "


print(repr(documented.__doc__), repr(Documented.__doc__), repr(one_line.__doc__))
import support.docstring_module
print(repr(__doc__), repr(support.docstring_module.__doc__))

# ---------------------------------------------------------------- bytes regex

p = re.compile(rb"[\x80-\xff]")
print(p, p.flags, p.search(b"ab\xe9c"), p.findall(b"\xe9\xff"), re.compile("a").flags)
print(re.compile(rb"(\w+)=(\d+)").findall(b"a=1 bb=22 \xe9=3"))
print(re.sub(rb"(\w)", rb"<\1>", b"ab"), re.subn(b"a", lambda m: m.group().upper(), bytearray(b"aXa")))
print(re.split(rb"\s+", b"a b  c"), re.match(rb"(?P<x>a)", b"ab").groupdict())
print(re.fullmatch(b"a+", memoryview(b"aaa")), re.escape(b"a.b"))
m = re.search(rb"(a)(b)?", b"xa")
print(m.groups(), m.expand(rb"[\1]"), m.span(), m.string)
print(re.search(rb"(?i)\xe9", b"\xc9"), re.search("(?i)\xe9", "\xc9"), re.search("(?ai)\xe9", "\xc9"))
print(re.search("(?ai)[\xe0-\xef]", "\xc9"), re.search(r"(?ai)(a)\1", "aA"), re.search(r"(?ai)k", "K"))
print(re.search(r"a\z", "ba"), re.search(r"a\z", "ab"), re.prefixmatch("a", "ab"), re.compile("b").prefixmatch("ab"))
attempt("bytes pattern on str", lambda: re.search(b"a", "a"))
attempt("str pattern on bytes", lambda: re.search("a", b"a"))
attempt("UNICODE flag", lambda: re.compile(b"a", re.U))
attempt("str template", lambda: re.sub(b"a", "x", b"a"))
attempt("str from function", lambda: re.sub(b"a", lambda m: "x", b"a"))
attempt("bad pattern", lambda: re.compile(b"a\n(b"))
print(re.PatternError is re.error, re.PatternError.__name__)

# ---------------------------------------------------------------- numbers

print(int(b"0101", 2), int(bytearray(b" 12 ")), int(memoryview(b"7")), float(b"1.5"), float(bytearray(b"2")))
attempt("int(b'1x', 2)", lambda: int(b"1x", 2))
attempt("float(b'x')", lambda: float(b"x"))

# ---------------------------------------------------------------- copy


class Reduced:
    def __init__(self, a):
        self.a = a

    def __reduce__(self):
        return (Reduced, (self.a * 10,))


class ReducedEx:
    def __init__(self):
        self.v = [1]

    def __reduce_ex__(self, protocol):
        return (ReducedEx, (), {"v": self.v + [protocol]})


class ListLike(list):
    def __reduce__(self):
        return (ListLike, (), None, iter(self))


print(copy.copy(Reduced(2)).a, copy.deepcopy(Reduced(3)).a, copy.copy(ReducedEx()).v)
deep = copy.deepcopy(ListLike([1, [2]]))
print(type(deep).__name__, deep)
