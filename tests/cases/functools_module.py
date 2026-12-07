# The C accelerator _functools (lib/_functools.py stands in for CPython's
# Modules/_functoolsmodule.c): functools takes partial, Placeholder,
# reduce, cmp_to_key and the lru_cache wrapper from it. They behave as C
# objects do: reduce and cmp_to_key do not bind as methods, partial's
# attributes are read-only, a partial of a plain partial flattens, the
# cache hashes a call's arguments once, and their messages are CPython's.
import _functools
import copy
import functools
import inspect
import pickle


def attempt(label: str, call: object) -> None:
    """
        Prints what call() returns or raises.

        :param label: What is called.
        :param call: A function of no arguments.
    """
    try:
        result = call()
    except Exception as e:
        print(label, "->", type(e).__name__ + ":", e)
        return
    print(label, "->", repr(result))
    return


def capture(*args: object, **kwargs: object) -> tuple:
    result = (args, kwargs)
    return result


print("== the accelerator")
print(functools.partial is _functools.partial, functools.reduce is _functools.reduce,
      functools.cmp_to_key is _functools.cmp_to_key, functools.Placeholder is _functools.Placeholder)
print(repr(functools.reduce), repr(functools.cmp_to_key), functools.reduce.__module__, functools.cmp_to_key.__qualname__)
print(functools.partial.__module__, functools._lru_cache_wrapper.__module__, repr(functools.Placeholder))
print(str(inspect.signature(functools.reduce)), str(inspect.signature(functools.cmp_to_key)))


class Holder:
    reduce = functools.reduce
    key = functools.cmp_to_key


print("not methods", Holder().reduce(lambda a, b: a + b, [1, 2, 3]), Holder().key(lambda a, b: a - b) is not None)

print("== partial")
p = functools.partial(capture, 1, 2, a=3)
print(p(4, b=5))
print(repr(p).startswith("functools.partial(<function capture at "), repr(p).endswith(", 1, 2, a=3)"))
q = functools.partial(p, 6, a=7)
print("flattened", q.func is capture, q.args, q.keywords)
p.extra = 1
r = functools.partial(p, 8)
print("with a __dict__", r.func is p, r.args)
PH = functools.Placeholder
s = functools.partial(capture, PH, "b", PH, "d")
print(s("a", "c", "e"))
attempt("missing", lambda: s("a"))
attempt("trailing Placeholder", lambda: functools.partial(capture, 1, PH))
attempt("keyword Placeholder", lambda: functools.partial(capture, x=PH))
attempt("not callable", lambda: functools.partial(5))
attempt("no arguments", lambda: functools.partial())
attempt("set func", lambda: setattr(p, "func", print))
attempt("set args", lambda: setattr(p, "args", ()))
attempt("del keywords", lambda: delattr(p, "keywords"))
print(functools.partial.func.__doc__)
attempt("del __dict__", lambda: delattr(p, "__dict__"))
attempt("setstate list", lambda: p.__setstate__([capture, (), {}, None]))
attempt("setstate 3", lambda: p.__setstate__((capture, (), {})))
attempt("setstate bad args", lambda: p.__setstate__((capture, [], {}, None)))
attempt("setstate trailing", lambda: p.__setstate__((capture, (1, PH), {}, None)))
t = functools.partial(capture, 1)
t.__setstate__((capture, (PH, 2), {"k": 1}, {"attr": 5}))
print("setstate", t(0), t.attr)
u = functools.partial(capture, [1], k=[2])
u.attr = [3]
for proto in (0, 2, 5):
    v = pickle.loads(pickle.dumps(u, proto))
    print("pickled", proto, v(), v.attr)
w = copy.deepcopy(u)
print("deepcopy", w(), w.args[0] is u.args[0], copy.copy(u).args is u.args)
print("reduce", u.__reduce__()[0] is functools.partial, u.__reduce__()[1][0] is capture)


class WithPartial:
    meth = functools.partial(capture, "first")


print("binds", WithPartial().meth("x")[0][0] == "first", type(WithPartial().meth).__name__)


class MyPartial(functools.partial):
    pass


print("subclass", repr(MyPartial(capture)).startswith("__main__.MyPartial(<function capture"), MyPartial(capture, 1)(2))
print("generic", functools.partial[int])

print("== reduce")
print(functools.reduce(lambda a, b: a * b, range(1, 6)), functools.reduce(lambda a, b: a + b, [], initial=10))
attempt("empty", lambda: functools.reduce(lambda a, b: a, []))
attempt("not iterable", lambda: functools.reduce(lambda a, b: a, 5))
attempt("no arguments", lambda: functools.reduce())
attempt("one argument", lambda: functools.reduce(len))
attempt("four arguments", lambda: functools.reduce(len, [], 1, 2))
attempt("initial twice", lambda: functools.reduce(len, [], 1, initial=2))
attempt("misspelled", lambda: functools.reduce(len, [], inital=1))
attempt("unknown keyword", lambda: functools.reduce(len, [], zzz=1))
attempt("by name", lambda: functools.reduce(function=len, iterable=[]))
print(functools.reduce(42, "1"), functools.reduce(lambda a, b: a + b, "abc"))

print("== cmp_to_key")
key = functools.cmp_to_key(lambda a, b: (a > b) - (a < b))
print(sorted([3, 1, 2], key=functools.cmp_to_key(lambda a, b: b - a)), key(5).obj)
print(key(1) < key(2), key(2) <= key(2), key(3) == key(3), key(3) != key(4), key(4) > key(1), key(1) >= key(2))
attempt("compare with int", lambda: key(1) < 1)
try:
    hash(key(1))
except TypeError:
    # (CPython names the C type "functools.KeyWrapper" in the message.)
    print("hash -> TypeError")
attempt("instantiate", lambda: type(key)())
attempt("keyword", lambda: functools.cmp_to_key(mycmp=None) is not None)
print(type(key).__module__, type(key).__qualname__, str(inspect.signature(key)))

print("== lru_cache")
calls = []


@functools.lru_cache(maxsize=2)
def square(x: int) -> int:
    calls.append(x)
    result = x * x
    return result


print([square(n) for n in (1, 2, 1, 3, 2, 1)], calls, square.cache_info())
square.cache_clear()
print(square.cache_info(), square.__wrapped__(4), square.__name__)


@functools.lru_cache(typed=True)
def typed(x: object) -> str:
    result = type(x).__name__
    return result


print(typed(1), typed(1.0), typed.cache_info().currsize)


@functools.cache
def keyed(*args: object, **kwargs: object) -> int:
    result = len(args) + len(kwargs)
    return result


keyed(a=1, b=2)
keyed(b=2, a=1)
print("keyword order", keyed.cache_info())
hashes = []


class Hashy:
    def __hash__(self) -> int:
        hashes.append(1)
        return 7

    def __eq__(self, other: object) -> bool:
        return self is other


@functools.lru_cache(maxsize=1)
def pair(x: object, y: int) -> int:
    return y


h = Hashy()
pair(h, 1)
pair(h, 1)
pair(5, 1)
print("hashed", len(hashes), pair.cache_info())
attempt("unhashable", lambda: pair([], 1))
attempt("not callable", lambda: functools.lru_cache(1)("x"))
attempt("bad maxsize", lambda: functools.lru_cache("x"))
attempt("wrapper args", lambda: functools._lru_cache_wrapper(len, 1, False))
zero = functools.lru_cache(maxsize=0)(len)
print(zero("ab"), zero("ab"), zero.cache_info())
print(copy.copy(square) is square, copy.deepcopy(square) is square, pickle.loads(pickle.dumps(square)) is square)


class Cached:
    @functools.lru_cache
    def method(self, x: int) -> int:
        return x + 1


print(Cached().method(1), Cached.method.cache_info().misses, str(inspect.signature(square)))
print(str(inspect.signature(square.cache_info)), str(inspect.signature(square.cache_clear)))

print("== ** with str subclass names")


class Name(str):
    pass


print(capture(**{Name("k"): 1}), capture(**{"a": 1}, **{Name("b"): 2}))


class Ordered(dict):
    def keys(self) -> list:
        return ["x"]

    def __getitem__(self, key: object) -> int:
        return 42


print("dict subclass", capture(**Ordered(y=1)))
attempt("int key", lambda: capture(**{1: 2}))
