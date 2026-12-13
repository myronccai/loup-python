# Calls of lru_cache wrappers and partial objects, which the VM makes
# itself as CPython's C does (Interp.vmLruHit, vmPartialArrange): a cache
# hit of one int or str argument, a partial with no placeholders or
# keywords of its own; and the calls it leaves to __call__.
import functools
from functools import Placeholder, lru_cache, partial

calls = []


@lru_cache(maxsize=None)
def square(n):
    calls.append(n)
    return n * n


print([square(i % 3) for i in range(9)], calls, square.cache_info())
square.cache_clear()
print(square(2), square(2), square.cache_info())

# Keys: an int and a str are their own keys; other values, a bool, a
# float, a big int, subclasses, several or no arguments and keywords are
# made into a key by _make_key.
calls.clear()


@lru_cache(maxsize=None)
def ident(*args, **kwargs):
    calls.append((args, sorted(kwargs.items())))
    return (args, sorted(kwargs.items()))


class MyInt(int):
    pass


class MyStr(str):
    pass


values = [1, True, 1.0, "a", MyStr("a"), MyInt(1), 2 ** 70, (1,), None]
for _ in range(2):
    for v in values:
        ident(v)
    ident()
    ident(1, 2)
    ident(x=1)
    ident(1, x=1)
print(len(calls), ident.cache_info())

# A bounded cache keeps the most recently used: hits move a key to the end.
log = []


@lru_cache(maxsize=3)
def bounded(k):
    log.append(k)
    return k.upper() if isinstance(k, str) else -k


for k in ["a", "b", "c", "a", "d", "b", "a", 1, "a", "c", 1, 2, "a", 1]:
    bounded(k)
print(log, bounded.cache_info())
print(bounded("a"), bounded(1), bounded(2), bounded.cache_info())

# typed, maxsize=0 and a cache of one.
@lru_cache(maxsize=None, typed=True)
def typed(x):
    return type(x).__name__


print(typed(1), typed(1.0), typed(True), typed(1), typed.cache_info())


@lru_cache(maxsize=0)
def never(x):
    return x * 2


print(never(3), never(3), never.cache_info())


@lru_cache(maxsize=1)
def one(x):
    return [x]


print(one(1) is one(1), one(2), one(1), one.cache_info())

# Errors are not cached; a recursive cached function; the wrapper's
# attributes.
@lru_cache
def fails(n):
    calls.append("fails")
    if n < 0:
        raise ValueError(n)
    return n


calls.clear()
for _ in range(2):
    try:
        fails(-1)
    except ValueError as e:
        print("ValueError", e)
print(fails(5), fails(5), calls, fails.cache_info())


@functools.cache
def fib(n):
    return n if n < 2 else fib(n - 1) + fib(n - 2)


print(fib(200), fib.cache_info())
print(fib.__wrapped__.__name__, fib.__name__, fib.cache_parameters())


class Holder:
    @lru_cache(maxsize=None)
    def get(self, k):
        return (id(self) == id(holder), k)


holder = Holder()
print(holder.get(1), holder.get(1), Holder.get.cache_info().hits)

# partial: arguments before the call's, of functions, builtins, classes,
# instances with __call__, generator functions and other partials.
def three(a, b=20, c=30):
    return (a, b, c)


class Point:
    def __init__(self, x, y):
        self.x = x
        self.y = y

    def __repr__(self):
        return "Point(%r, %r)" % (self.x, self.y)


class Scale:
    def __init__(self, k):
        self.k = k

    def __call__(self, x):
        return self.k * x


def count(n):
    yield from range(n)


p1 = partial(three, 1)
p0 = partial(three)
p12 = partial(p1, 2)
print(p1(), p1(2), p1(2, 3), p0(1), p0(1, 2, 3), p12(), p12(3), partial(three, 1, 2, 3)())
print(partial(max, 5)(3, 9), partial(sorted)([3, 1, 2]), partial(str.upper)("x"), partial(divmod, 17)(5))
print(partial(Point, 1)(2), partial(Point)(3, 4), partial(Scale(3))(5), list(partial(count, 3)()))
print(p12.func is three, p12.args, p12.keywords)

# Partials __call__ makes: keywords of its own or of the call,
# placeholders, a subclass, a subclass with its own __call__.
print(partial(three, c=3)(1), p1(c=9), partial(three, Placeholder, 5)(1), partial(three, 1)(*(2,), **{"c": 4}))


class Mine(partial):
    pass


class Loud(partial):
    def __call__(self, *args, **kwargs):
        return ("loud", super().__call__(*args, **kwargs))


print(Mine(three, 1)(2), Loud(three, 1)(2))

# Errors from the function, and from a partial that has no function's
# arguments to give.
for call in (lambda: partial(three, 1, 2, 3)(4), lambda: p0(), lambda: partial(Point, 1)(), lambda: partial(len)(1)):
    try:
        call()
    except TypeError as e:
        print("TypeError", e)

# An attribute set on a partial does not change its call; a partial that
# calls itself through another.
p1.note = "set"
print(p1(5), p1.note)


def down(n):
    return 0 if n == 0 else 1 + again(n - 1)


again = partial(down)
print(again(100))
