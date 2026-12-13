# lru_cache hits whose key is the arguments' tuple (several arguments, or
# one that is not an exact int or str), which the VM answers itself
# (Interp.vmLruFindSeq) when hashing and comparing them runs no Python
# code: classes, plain instances, tuples, numbers, strs and None. Other
# keys take __call__, which hashes them once per call.
import functools
import typing

calls = []


@functools.lru_cache(maxsize=None)
def pair(a, b):
    calls.append((a, b))
    return (a, b)


class Thing:
    pass


t1, t2 = Thing(), Thing()
for _ in range(3):
    pair(t1, int)
    pair(t2, str)
    pair(t1, (int, str))
    pair(None, 2.5)
print(len(calls), pair.cache_info())

# Equal keys of other objects: True and 1, 1.0 and 1, equal tuples.
calls.clear()
print(pair(True, 1), pair(1, 1), pair(1.0, True), pair((1, 2), "x"), pair((1, 2), "x"), len(calls))


# Bounded: hits move the key to the most recent end.
@functools.lru_cache(maxsize=2)
def small(a, b):
    calls.append(("small", a, b))
    return a, b


calls.clear()
small(int, 1)
small(str, 2)
small(int, 1)
small(float, 3)
small(int, 1)
small(str, 2)
print(calls, small.cache_info())


# One argument that is no exact int or str.
@functools.lru_cache(maxsize=None)
def one(x):
    calls.append(("one", x))
    return x


calls.clear()
for _ in range(2):
    one(Thing)
    one((1, 2))
    one(True)
    one(None)
print(len(calls), one.cache_info())


# Keys whose hash or equality is Python code: hashed once per call, and
# compared by their __eq__.
class Hashed:
    hashes = 0

    def __init__(self, v):
        self.v = v

    def __hash__(self):
        Hashed.hashes += 1
        return hash(self.v)

    def __eq__(self, other):
        return isinstance(other, Hashed) and other.v == self.v


calls.clear()
h1, h2 = Hashed(1), Hashed(1)
pair(h1, int)
pair(h2, int)
pair(h1, int)
print(Hashed.hashes, len(calls), pair(h2, int) is pair(h1, int))


class EqMeta(type):
    def __eq__(cls, other):
        return isinstance(other, EqMeta)

    def __hash__(cls):
        return 7


class E1(metaclass=EqMeta):
    pass


class E2(metaclass=EqMeta):
    pass


calls.clear()
print(pair(E1, 0), pair(E2, 0), len(calls))


# typed=True and keyword arguments take __call__.
@functools.lru_cache(maxsize=None, typed=True)
def typed(a, b):
    calls.append(("typed", a, b))
    return a


calls.clear()
typed(1, Thing)
typed(1.0, Thing)
typed(1, Thing)
pair(t1, b=int)
pair(t1, b=int)
print(len(calls), typed.cache_info().hits)


# A hit's result is the object cached, and a hit raises nothing new.
@functools.lru_cache(maxsize=None)
def made(a, b):
    return [a, b]


first = made(int, str)
print(first is made(int, str), made(int, str))

# typing's caches.
T = typing.TypeVar("T")
print(typing.Generic[T] is typing.Generic[T], typing.List[int] is typing.List[int])
print(typing.Optional[int] == typing.Optional[int], typing.Dict[str, T][int], typing.Union[int, str])


class Box(typing.Generic[T]):
    pass


print(Box[int] is Box[int], Box[int], Box.__parameters__, typing.get_args(Box[int]))
