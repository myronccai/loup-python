"""
    Abstract base classes for containers, following CPython 3.12's
    collections.abc (_collections_abc): the structural __subclasshook__
    checks, the mixin methods, and the registration of the builtin types.
    Class and method names follow the standard library (stdlib naming
    exception).
"""

import sys
from abc import ABC, abstractmethod
from types import GenericAlias

__all__ = ["Awaitable", "Coroutine", "AsyncIterable", "AsyncIterator",
           "AsyncGenerator", "Hashable", "Iterable", "Iterator", "Generator",
           "Reversible", "Sized", "Container", "Callable", "Collection", "Set",
           "MutableSet", "Mapping", "MutableMapping", "MappingView", "KeysView",
           "ItemsView", "ValuesView", "Sequence", "MutableSequence", "ByteString",
           "Buffer"]

__name__ = "collections.abc"


def _check_methods(C: type, *methods: str) -> object:
    """
        True when C provides every named method (a method set to None
        counts as absent), else NotImplemented.

        :param C: The class to inspect.
        :param methods: The method names.

        :returns: True or NotImplemented.
    """
    for method in methods:
        value = getattr(C, method, None)
        if value is None:
            return NotImplemented
    return True


class Hashable(ABC):
    __slots__ = ()

    @abstractmethod
    def __hash__(self) -> int:
        return 0

    @classmethod
    def __subclasshook__(cls, C: type) -> object:
        if cls is Hashable:
            result = _check_methods(C, "__hash__")
            return result
        return NotImplemented


class Awaitable(ABC):
    __slots__ = ()

    @abstractmethod
    def __await__(self):
        yield

    @classmethod
    def __subclasshook__(cls, C: type) -> object:
        if cls is Awaitable:
            result = _check_methods(C, "__await__")
            return result
        return NotImplemented

    __class_getitem__ = classmethod(GenericAlias)


class Coroutine(Awaitable):
    __slots__ = ()

    @abstractmethod
    def send(self, value: object) -> object:
        raise StopIteration

    @abstractmethod
    def throw(self, typ: object, val: object = None, tb: object = None) -> object:
        if val is None:
            if tb is None:
                raise typ
            val = typ()
        if tb is not None:
            val = val.with_traceback(tb)
        raise val

    def close(self) -> None:
        try:
            self.throw(GeneratorExit)
        except (GeneratorExit, StopIteration):
            pass
        else:
            raise RuntimeError("coroutine ignored GeneratorExit")
        return

    @classmethod
    def __subclasshook__(cls, C: type) -> object:
        if cls is Coroutine:
            result = _check_methods(C, "__await__", "send", "throw", "close")
            return result
        return NotImplemented


class AsyncIterable(ABC):
    __slots__ = ()

    @abstractmethod
    def __aiter__(self) -> object:
        return AsyncIterator()

    @classmethod
    def __subclasshook__(cls, C: type) -> object:
        if cls is AsyncIterable:
            result = _check_methods(C, "__aiter__")
            return result
        return NotImplemented

    __class_getitem__ = classmethod(GenericAlias)


class AsyncIterator(AsyncIterable):
    __slots__ = ()

    @abstractmethod
    def __anext__(self) -> object:
        raise StopAsyncIteration

    def __aiter__(self) -> object:
        return self

    @classmethod
    def __subclasshook__(cls, C: type) -> object:
        if cls is AsyncIterator:
            result = _check_methods(C, "__anext__", "__aiter__")
            return result
        return NotImplemented


class AsyncGenerator(AsyncIterator):
    __slots__ = ()

    @abstractmethod
    def asend(self, value: object) -> object:
        raise StopAsyncIteration

    @abstractmethod
    def athrow(self, typ: object, val: object = None, tb: object = None) -> object:
        raise typ

    @classmethod
    def __subclasshook__(cls, C: type) -> object:
        if cls is AsyncGenerator:
            result = _check_methods(C, "__aiter__", "__anext__", "asend", "athrow", "aclose")
            return result
        return NotImplemented


class Iterable(ABC):
    __slots__ = ()

    @abstractmethod
    def __iter__(self):
        while False:
            yield None

    @classmethod
    def __subclasshook__(cls, C: type) -> object:
        if cls is Iterable:
            result = _check_methods(C, "__iter__")
            return result
        return NotImplemented

    __class_getitem__ = classmethod(GenericAlias)


class Iterator(Iterable):
    __slots__ = ()

    @abstractmethod
    def __next__(self) -> object:
        raise StopIteration

    def __iter__(self) -> "Iterator":
        return self

    @classmethod
    def __subclasshook__(cls, C: type) -> object:
        if cls is Iterator:
            result = _check_methods(C, "__iter__", "__next__")
            return result
        return NotImplemented


class Reversible(Iterable):
    __slots__ = ()

    @abstractmethod
    def __reversed__(self):
        while False:
            yield None

    @classmethod
    def __subclasshook__(cls, C: type) -> object:
        if cls is Reversible:
            result = _check_methods(C, "__reversed__", "__iter__")
            return result
        return NotImplemented


class Generator(Iterator):
    __slots__ = ()

    def __next__(self) -> object:
        result = self.send(None)
        return result

    @abstractmethod
    def send(self, value: object) -> object:
        raise StopIteration

    @abstractmethod
    def throw(self, typ: object, val: object = None, tb: object = None) -> object:
        if val is None:
            if tb is None:
                raise typ
            val = typ()
        if tb is not None:
            val = val.with_traceback(tb)
        raise val

    def close(self) -> None:
        try:
            self.throw(GeneratorExit)
        except (GeneratorExit, StopIteration):
            pass
        else:
            raise RuntimeError("generator ignored GeneratorExit")
        return

    @classmethod
    def __subclasshook__(cls, C: type) -> object:
        if cls is Generator:
            result = _check_methods(C, "__iter__", "__next__", "send", "throw", "close")
            return result
        return NotImplemented


class Sized(ABC):
    __slots__ = ()

    @abstractmethod
    def __len__(self) -> int:
        return 0

    @classmethod
    def __subclasshook__(cls, C: type) -> object:
        if cls is Sized:
            result = _check_methods(C, "__len__")
            return result
        return NotImplemented


class Container(ABC):
    __slots__ = ()

    @abstractmethod
    def __contains__(self, x: object) -> bool:
        return False

    @classmethod
    def __subclasshook__(cls, C: type) -> object:
        if cls is Container:
            result = _check_methods(C, "__contains__")
            return result
        return NotImplemented

    __class_getitem__ = classmethod(GenericAlias)


class Collection(Sized, Iterable, Container):
    __slots__ = ()

    @classmethod
    def __subclasshook__(cls, C: type) -> object:
        if cls is Collection:
            result = _check_methods(C, "__len__", "__iter__", "__contains__")
            return result
        return NotImplemented


class Buffer(ABC):
    __slots__ = ()

    @abstractmethod
    def __buffer__(self, flags: int) -> object:
        raise NotImplementedError

    @classmethod
    def __subclasshook__(cls, C: type) -> object:
        if cls is Buffer:
            result = _check_methods(C, "__buffer__")
            return result
        return NotImplemented


class Callable(ABC):
    __slots__ = ()

    @abstractmethod
    def __call__(self, *args: object, **kwds: object) -> object:
        return False

    @classmethod
    def __subclasshook__(cls, C: type) -> object:
        if cls is Callable:
            result = _check_methods(C, "__call__")
            return result
        return NotImplemented

    __class_getitem__ = classmethod(GenericAlias)


class Set(Collection):
    """
        A finite, iterable container. Concrete subclasses define __contains__,
        __iter__ and __len__; the comparisons and set operators are mixins.
    """

    __slots__ = ()

    def __le__(self, other: object) -> object:
        if not isinstance(other, Set):
            return NotImplemented
        if len(self) > len(other):
            return False
        for elem in self:
            if elem not in other:
                return False
        return True

    def __lt__(self, other: object) -> object:
        if not isinstance(other, Set):
            return NotImplemented
        result = len(self) < len(other) and self.__le__(other)
        return result

    def __gt__(self, other: object) -> object:
        if not isinstance(other, Set):
            return NotImplemented
        result = len(self) > len(other) and self.__ge__(other)
        return result

    def __ge__(self, other: object) -> object:
        if not isinstance(other, Set):
            return NotImplemented
        if len(self) < len(other):
            return False
        for elem in other:
            if elem not in self:
                return False
        return True

    def __eq__(self, other: object) -> object:
        if not isinstance(other, Set):
            return NotImplemented
        result = len(self) == len(other) and self.__le__(other)
        return result

    @classmethod
    def _from_iterable(cls, it: object) -> object:
        result = cls(it)
        return result

    def __and__(self, other: object) -> object:
        if not isinstance(other, Iterable):
            return NotImplemented
        result = self._from_iterable(value for value in other if value in self)
        return result

    __rand__ = __and__

    def isdisjoint(self, other: object) -> bool:
        for value in other:
            if value in self:
                return False
        return True

    def __or__(self, other: object) -> object:
        if not isinstance(other, Iterable):
            return NotImplemented
        chain = (e for s in (self, other) for e in s)
        result = self._from_iterable(chain)
        return result

    __ror__ = __or__

    def __sub__(self, other: object) -> object:
        if not isinstance(other, Set):
            if not isinstance(other, Iterable):
                return NotImplemented
            other = self._from_iterable(other)
        result = self._from_iterable(value for value in self if value not in other)
        return result

    def __rsub__(self, other: object) -> object:
        if not isinstance(other, Set):
            if not isinstance(other, Iterable):
                return NotImplemented
            other = self._from_iterable(other)
        result = self._from_iterable(value for value in other if value not in self)
        return result

    def __xor__(self, other: object) -> object:
        if not isinstance(other, Set):
            if not isinstance(other, Iterable):
                return NotImplemented
            other = self._from_iterable(other)
        result = (self - other) | (other - self)
        return result

    __rxor__ = __xor__

    def _hash(self) -> int:
        """
            A hash for immutable sets, independent of iteration order (the
            algorithm of CPython's Set._hash).

            :returns: The hash.
        """
        max_value = sys.maxsize
        mask = 2 * max_value + 1
        n = len(self)
        h = 1927868237 * (n + 1)
        h &= mask
        for x in self:
            hx = hash(x)
            h ^= (hx ^ (hx << 16) ^ 89869747) * 3644798167
            h &= mask
        h ^= (h >> 11) ^ (h >> 25)
        h = h * 69069 + 907133923
        h &= mask
        if h > max_value:
            h -= mask + 1
        if h == -1:
            h = 590923713
        return h


class MutableSet(Set):
    """
        A mutable set. Concrete subclasses define add and discard as well.
    """

    __slots__ = ()

    @abstractmethod
    def add(self, value: object) -> None:
        raise NotImplementedError

    @abstractmethod
    def discard(self, value: object) -> None:
        raise NotImplementedError

    def remove(self, value: object) -> None:
        if value not in self:
            raise KeyError(value)
        self.discard(value)
        return

    def pop(self) -> object:
        it = iter(self)
        try:
            value = next(it)
        except StopIteration:
            raise KeyError from None
        self.discard(value)
        return value

    def clear(self) -> None:
        try:
            while True:
                self.pop()
        except KeyError:
            pass
        return

    def __ior__(self, it: object) -> "MutableSet":
        for value in it:
            self.add(value)
        return self

    def __iand__(self, it: object) -> "MutableSet":
        for value in (self - it):
            self.discard(value)
        return self

    def __ixor__(self, it: object) -> "MutableSet":
        if it is self:
            self.clear()
        else:
            if not isinstance(it, Set):
                it = self._from_iterable(it)
            for value in it:
                if value in self:
                    self.discard(value)
                else:
                    self.add(value)
        return self

    def __isub__(self, it: object) -> "MutableSet":
        if it is self:
            self.clear()
        else:
            for value in it:
                self.discard(value)
        return self


class Mapping(Collection):
    """
        A read-only mapping. Concrete subclasses define __getitem__, __iter__
        and __len__; get, keys, items, values, __contains__ and __eq__ are
        mixins.
    """

    __slots__ = ()

    @abstractmethod
    def __getitem__(self, key: object) -> object:
        raise KeyError

    def get(self, key: object, default: object = None) -> object:
        try:
            result = self[key]
            return result
        except KeyError:
            return default

    def __contains__(self, key: object) -> bool:
        try:
            self[key]
        except KeyError:
            return False
        else:
            return True

    def keys(self) -> "KeysView":
        result = KeysView(self)
        return result

    def items(self) -> "ItemsView":
        result = ItemsView(self)
        return result

    def values(self) -> "ValuesView":
        result = ValuesView(self)
        return result

    def __eq__(self, other: object) -> object:
        if not isinstance(other, Mapping):
            return NotImplemented
        result = dict(self.items()) == dict(other.items())
        return result

    __reversed__ = None


class MappingView(Sized):
    __slots__ = ("_mapping",)

    def __init__(self, mapping: object):
        self._mapping = mapping

    def __len__(self) -> int:
        result = len(self._mapping)
        return result

    def __repr__(self) -> str:
        text = "{0.__class__.__name__}({0._mapping!r})".format(self)
        return text

    __class_getitem__ = classmethod(GenericAlias)


class KeysView(MappingView, Set):
    __slots__ = ()

    @classmethod
    def _from_iterable(cls, it: object) -> set:
        result = set(it)
        return result

    def __contains__(self, key: object) -> bool:
        result = key in self._mapping
        return result

    def __iter__(self):
        yield from self._mapping


class ItemsView(MappingView, Set):
    __slots__ = ()

    @classmethod
    def _from_iterable(cls, it: object) -> set:
        result = set(it)
        return result

    def __contains__(self, item: object) -> bool:
        key, value = item
        try:
            v = self._mapping[key]
        except KeyError:
            return False
        else:
            result = v is value or v == value
            return result

    def __iter__(self):
        for key in self._mapping:
            yield (key, self._mapping[key])


class ValuesView(MappingView, Collection):
    __slots__ = ()

    def __contains__(self, value: object) -> bool:
        for key in self._mapping:
            v = self._mapping[key]
            if v is value or v == value:
                return True
        return False

    def __iter__(self):
        for key in self._mapping:
            yield self._mapping[key]


class MutableMapping(Mapping):
    """
        A mutable mapping. Concrete subclasses define __setitem__ and
        __delitem__ as well; pop, popitem, clear, update and setdefault are
        mixins.
    """

    __slots__ = ()

    @abstractmethod
    def __setitem__(self, key: object, value: object) -> None:
        raise KeyError

    @abstractmethod
    def __delitem__(self, key: object) -> None:
        raise KeyError

    __marker = object()

    def pop(self, key: object, default: object = __marker) -> object:
        try:
            value = self[key]
        except KeyError:
            if default is self.__marker:
                raise
            return default
        else:
            del self[key]
            return value

    def popitem(self) -> tuple:
        try:
            key = next(iter(self))
        except StopIteration:
            raise KeyError from None
        value = self[key]
        del self[key]
        result = (key, value)
        return result

    def clear(self) -> None:
        try:
            while True:
                self.popitem()
        except KeyError:
            pass
        return

    def update(self, other: object = (), /, **kwds: object) -> None:
        if isinstance(other, Mapping):
            for key in other:
                self[key] = other[key]
        elif hasattr(other, "keys"):
            for key in other.keys():
                self[key] = other[key]
        else:
            for key, value in other:
                self[key] = value
        for key, value in kwds.items():
            self[key] = value
        return

    def setdefault(self, key: object, default: object = None) -> object:
        try:
            result = self[key]
            return result
        except KeyError:
            self[key] = default
        return default


class Sequence(Reversible, Collection):
    """
        A read-only sequence. Concrete subclasses define __getitem__ and
        __len__; iteration, __contains__, __reversed__, index and count are
        mixins.
    """

    __slots__ = ()

    @abstractmethod
    def __getitem__(self, index: object) -> object:
        raise IndexError

    def __iter__(self):
        i = 0
        try:
            while True:
                v = self[i]
                yield v
                i += 1
        except IndexError:
            return

    def __contains__(self, value: object) -> bool:
        for v in self:
            if v is value or v == value:
                return True
        return False

    def __reversed__(self):
        for i in reversed(range(len(self))):
            yield self[i]

    def index(self, value: object, start: int = 0, stop: object = None) -> int:
        """
            Index of the first occurrence of value.

            :raises: ValueError
        """
        if start is not None and start < 0:
            start = max(len(self) + start, 0)
        if stop is not None and stop < 0:
            stop += len(self)
        i = start
        while stop is None or i < stop:
            try:
                v = self[i]
            except IndexError:
                break
            if v is value or v == value:
                return i
            i += 1
        raise ValueError

    def count(self, value: object) -> int:
        result = sum(1 for v in self if v is value or v == value)
        return result


class ByteString(Sequence):
    __slots__ = ()


class MutableSequence(Sequence):
    """
        A mutable sequence. Concrete subclasses define __setitem__,
        __delitem__ and insert as well; append, clear, reverse, extend, pop,
        remove and += are mixins.
    """

    __slots__ = ()

    @abstractmethod
    def __setitem__(self, index: object, value: object) -> None:
        raise IndexError

    @abstractmethod
    def __delitem__(self, index: object) -> None:
        raise IndexError

    @abstractmethod
    def insert(self, index: int, value: object) -> None:
        raise IndexError

    def append(self, value: object) -> None:
        self.insert(len(self), value)
        return

    def clear(self) -> None:
        try:
            while True:
                self.pop()
        except IndexError:
            pass
        return

    def reverse(self) -> None:
        n = len(self)
        for i in range(n // 2):
            self[i], self[n - i - 1] = self[n - i - 1], self[i]
        return

    def extend(self, values: object) -> None:
        if values is self:
            values = list(values)
        for v in values:
            self.append(v)
        return

    def pop(self, index: int = -1) -> object:
        v = self[index]
        del self[index]
        return v

    def remove(self, value: object) -> None:
        del self[self.index(value)]
        return

    def __iadd__(self, values: object) -> "MutableSequence":
        self.extend(values)
        return self


Sequence.register(tuple)
Sequence.register(str)
Sequence.register(range)
MutableSequence.register(list)
Set.register(frozenset)
MutableSet.register(set)
MutableMapping.register(dict)
KeysView.register(type({}.keys()))
ValuesView.register(type({}.values()))
ItemsView.register(type({}.items()))

from collections import ChainMap, deque

MutableSequence.register(deque)
MutableMapping.register(ChainMap)
