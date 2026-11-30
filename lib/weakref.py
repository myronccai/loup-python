"""
    Weak references (CPython's weakref module), over _weakref.

    loup-python frees no object yet (usersguide/loup-notes.md #24), so no
    referent dies: references always return their object, WeakValueDictionary
    and WeakKeyDictionary keep their entries, WeakSet keeps its members, and
    a finalize runs only when it is called or, while its atexit flag is set,
    when the interpreter exits. Within those limits the API is CPython's.
"""

from _weakref import (getweakrefcount, getweakrefs, ref, proxy, CallableProxyType, ProxyType,
                      ReferenceType)
from collections.abc import MutableMapping, MutableSet

__all__ = ["ref", "proxy", "getweakrefcount", "getweakrefs", "WeakKeyDictionary",
           "ReferenceType", "ProxyType", "CallableProxyType", "ProxyTypes",
           "WeakValueDictionary", "WeakSet", "WeakMethod", "finalize"]

ProxyTypes = (ProxyType, CallableProxyType)


class WeakMethod(ref):
    """
        A weak reference to a bound method: calling it returns a new bound
        method of the same function and object.
    """

    __slots__ = ("_func_ref", "_meth_type", "_alive", "__weakref__")

    def __new__(cls, meth, callback=None):
        try:
            obj = meth.__self__
            func = meth.__func__
        except AttributeError:
            err_msg = f"argument should be a bound method, not {type(meth)}"
            raise TypeError(err_msg) from None
        self = ref.__new__(cls, obj, callback)
        self._func_ref = ref(func)
        self._meth_type = type(meth)
        self._alive = True
        return self

    def __call__(self) -> object:
        obj = super().__call__()
        func = self._func_ref()
        if obj is None or func is None:
            return None
        result = self._meth_type(func, obj)
        return result

    def __eq__(self, other: object) -> object:
        if isinstance(other, WeakMethod):
            result = ref.__eq__(self, other) and self._func_ref == other._func_ref
            return result
        return NotImplemented

    def __ne__(self, other: object) -> object:
        if isinstance(other, WeakMethod):
            result = not self.__eq__(other)
            return result
        return NotImplemented

    __hash__ = ref.__hash__


class KeyedRef(ref):
    """
        A reference that also carries the key it is stored under
        (WeakValueDictionary's values).
    """

    __slots__ = ("key",)

    def __new__(type, ob, callback, key):
        self = ref.__new__(type, ob, callback)
        self.key = key
        return self

    def __init__(self, ob, callback, key):
        super().__init__(ob, callback)


class WeakValueDictionary(MutableMapping):
    """
        A mapping whose values are held by weak reference.
    """

    def __init__(self, other: object = (), /, **kw: object):
        self.data = {}
        self.update(other, **kw)

    def __getitem__(self, key: object) -> object:
        o = self.data[key]()
        if o is None:
            raise KeyError(key)
        return o

    def __setitem__(self, key: object, value: object) -> None:
        self.data[key] = KeyedRef(value, None, key)
        return

    def __delitem__(self, key: object) -> None:
        del self.data[key]
        return

    def __len__(self) -> int:
        result = len(self.data)
        return result

    def __contains__(self, key: object) -> bool:
        wr = self.data.get(key)
        if wr is None:
            return False
        result = wr() is not None
        return result

    def __iter__(self) -> object:
        for key in list(self.data):
            yield key

    def __repr__(self) -> str:
        result = f"<{type(self).__name__} at {hex(id(self))}>"
        return result

    def copy(self) -> "WeakValueDictionary":
        new = WeakValueDictionary()
        for key, wr in self.data.items():
            o = wr()
            if o is not None:
                new[key] = o
        return new

    __copy__ = copy

    def __deepcopy__(self, memo: object) -> "WeakValueDictionary":
        from copy import deepcopy
        new = self.__class__()
        for key, wr in self.data.items():
            o = wr()
            if o is not None:
                new[deepcopy(key, memo)] = o
        return new

    def get(self, key: object, default: object = None) -> object:
        wr = self.data.get(key)
        if wr is None:
            return default
        o = wr()
        if o is None:
            return default
        return o

    def items(self) -> object:
        for key, wr in list(self.data.items()):
            v = wr()
            if v is not None:
                yield key, v

    def keys(self) -> object:
        for key, wr in list(self.data.items()):
            if wr() is not None:
                yield key

    def values(self) -> object:
        for wr in list(self.data.values()):
            obj = wr()
            if obj is not None:
                yield obj

    def itervaluerefs(self) -> object:
        """
            The references to the values, as an iterator.
        """
        yield from list(self.data.values())

    def valuerefs(self) -> list:
        """
            The references to the values.

            :returns: A list of them.
        """
        result = list(self.data.values())
        return result

    def popitem(self) -> tuple:
        while True:
            key, wr = self.data.popitem()
            o = wr()
            if o is not None:
                return key, o

    def pop(self, key: object, *args: object) -> object:
        try:
            o = self.data.pop(key)()
        except KeyError:
            o = None
        if o is None:
            if len(args) > 0:
                result = args[0]
                return result
            raise KeyError(key)
        return o

    def setdefault(self, key: object, default: object = None) -> object:
        try:
            o = self.data[key]()
        except KeyError:
            o = None
        if o is None:
            self.data[key] = KeyedRef(default, None, key)
            return default
        return o

    def update(self, other: object = None, /, **kwargs: object) -> None:
        if other is not None:
            if not hasattr(other, "items"):
                other = dict(other)
            for key, o in other.items():
                self.data[key] = KeyedRef(o, None, key)
        for key, o in kwargs.items():
            self.data[key] = KeyedRef(o, None, key)
        return

    def __ior__(self, other: object) -> "WeakValueDictionary":
        self.update(other)
        return self

    def __or__(self, other: object) -> object:
        if isinstance(other, MutableMapping) or isinstance(other, dict):
            c = self.copy()
            c.update(other)
            return c
        return NotImplemented

    def __ror__(self, other: object) -> object:
        if isinstance(other, MutableMapping) or isinstance(other, dict):
            c = self.__class__()
            c.update(other)
            c.update(self)
            return c
        return NotImplemented


class WeakKeyDictionary(MutableMapping):
    """
        A mapping whose keys are held by weak reference.
    """

    def __init__(self, dict: object = None):
        self.data = {}
        if dict is not None:
            self.update(dict)

    def __delitem__(self, key: object) -> None:
        del self.data[ref(key)]
        return

    def __getitem__(self, key: object) -> object:
        result = self.data[ref(key)]
        return result

    def __len__(self) -> int:
        result = len(self.data)
        return result

    def __repr__(self) -> str:
        result = f"<{type(self).__name__} at {hex(id(self))}>"
        return result

    def __setitem__(self, key: object, value: object) -> None:
        self.data[ref(key)] = value
        return

    def copy(self) -> "WeakKeyDictionary":
        new = WeakKeyDictionary()
        for key, value in self.data.items():
            o = key()
            if o is not None:
                new[o] = value
        return new

    __copy__ = copy

    def __deepcopy__(self, memo: object) -> "WeakKeyDictionary":
        from copy import deepcopy
        new = self.__class__()
        for key, value in self.data.items():
            o = key()
            if o is not None:
                new[o] = deepcopy(value, memo)
        return new

    def get(self, key: object, default: object = None) -> object:
        result = self.data.get(ref(key), default)
        return result

    def __contains__(self, key: object) -> bool:
        try:
            wr = ref(key)
        except TypeError:
            return False
        result = wr in self.data
        return result

    def items(self) -> object:
        for wr, value in list(self.data.items()):
            key = wr()
            if key is not None:
                yield key, value

    def keys(self) -> object:
        for wr in list(self.data):
            obj = wr()
            if obj is not None:
                yield obj

    __iter__ = keys

    def values(self) -> object:
        for wr, value in list(self.data.items()):
            if wr() is not None:
                yield value

    def keyrefs(self) -> list:
        """
            The references to the keys.

            :returns: A list of them.
        """
        result = list(self.data)
        return result

    def popitem(self) -> tuple:
        while True:
            key, value = self.data.popitem()
            o = key()
            if o is not None:
                return o, value

    def pop(self, key: object, *args: object) -> object:
        result = self.data.pop(ref(key), *args)
        return result

    def setdefault(self, key: object, default: object = None) -> object:
        result = self.data.setdefault(ref(key), default)
        return result

    def update(self, dict: object = None, /, **kwargs: object) -> None:
        d = self.data
        if dict is not None:
            if not hasattr(dict, "items"):
                dict = type({})(dict)
            for key, value in dict.items():
                d[ref(key)] = value
        if len(kwargs) > 0:
            self.update(kwargs)
        return

    def __ior__(self, other: object) -> "WeakKeyDictionary":
        self.update(other)
        return self

    def __or__(self, other: object) -> object:
        if isinstance(other, MutableMapping) or isinstance(other, dict):
            c = self.copy()
            c.update(other)
            return c
        return NotImplemented

    def __ror__(self, other: object) -> object:
        if isinstance(other, MutableMapping) or isinstance(other, dict):
            c = self.__class__()
            c.update(other)
            c.update(self)
            return c
        return NotImplemented


class WeakSet(MutableSet):
    """
        A set whose members are held by weak reference.
    """

    def __init__(self, data: object = None):
        self.data = set()
        if data is not None:
            self.update(data)

    def __iter__(self) -> object:
        for itemref in list(self.data):
            item = itemref()
            if item is not None:
                yield item

    def __len__(self) -> int:
        result = len(self.data)
        return result

    def __contains__(self, item: object) -> bool:
        try:
            wr = ref(item)
        except TypeError:
            return False
        result = wr in self.data
        return result

    def __reduce__(self) -> tuple:
        result = (self.__class__, (list(self),), self.__getstate__())
        return result

    def add(self, item: object) -> None:
        self.data.add(ref(item))
        return

    def clear(self) -> None:
        self.data.clear()
        return

    def copy(self) -> "WeakSet":
        result = self.__class__(self)
        return result

    def pop(self) -> object:
        while True:
            try:
                itemref = self.data.pop()
            except KeyError:
                raise KeyError("pop from empty WeakSet") from None
            item = itemref()
            if item is not None:
                return item

    def remove(self, item: object) -> None:
        self.data.remove(ref(item))
        return

    def discard(self, item: object) -> None:
        self.data.discard(ref(item))
        return

    def update(self, other: object) -> None:
        for element in other:
            self.add(element)
        return

    def __ior__(self, other: object) -> "WeakSet":
        self.update(other)
        return self

    def difference(self, other: object) -> "WeakSet":
        newset = self.copy()
        newset.difference_update(other)
        return newset

    __sub__ = difference

    def difference_update(self, other: object) -> None:
        self.__isub__(other)
        return

    def __isub__(self, other: object) -> "WeakSet":
        if self is other:
            self.data.clear()
        else:
            self.data.difference_update(ref(item) for item in other)
        return self

    def intersection(self, other: object) -> "WeakSet":
        result = self.__class__(item for item in other if item in self)
        return result

    __and__ = intersection

    def intersection_update(self, other: object) -> None:
        self.__iand__(other)
        return

    def __iand__(self, other: object) -> "WeakSet":
        self.data.intersection_update(ref(item) for item in other)
        return self

    def issubset(self, other: object) -> bool:
        result = self.data.issubset(ref(item) for item in other)
        return result

    __le__ = issubset

    def __lt__(self, other: object) -> bool:
        result = self.data < set(map(ref, other))
        return result

    def issuperset(self, other: object) -> bool:
        result = self.data.issuperset(ref(item) for item in other)
        return result

    __ge__ = issuperset

    def __gt__(self, other: object) -> bool:
        result = self.data > set(map(ref, other))
        return result

    def __eq__(self, other: object) -> object:
        if not isinstance(other, self.__class__):
            return NotImplemented
        result = self.data == set(map(ref, other))
        return result

    __hash__ = None

    def symmetric_difference(self, other: object) -> "WeakSet":
        newset = self.copy()
        newset.symmetric_difference_update(other)
        return newset

    __xor__ = symmetric_difference

    def symmetric_difference_update(self, other: object) -> None:
        self.__ixor__(other)
        return

    def __ixor__(self, other: object) -> "WeakSet":
        if self is other:
            self.data.clear()
        else:
            self.data.symmetric_difference_update(ref(item) for item in other)
        return self

    def union(self, other: object) -> "WeakSet":
        result = self.__class__(e for s in (self, other) for e in s)
        return result

    __or__ = union

    def isdisjoint(self, other: object) -> bool:
        result = len(self.intersection(other)) == 0
        return result

    def __repr__(self) -> str:
        result = repr(self.data)
        return result


class finalize:
    """
        Calls func(*args, **kwargs) once: when the finalizer is called, or
        at interpreter exit while its atexit flag is set (obj never dies
        here, so it is not called for that).
    """

    __slots__ = ()
    _registry = {}
    _index = 0
    _registered_with_atexit = False

    class _Info:
        __slots__ = ("weakref", "func", "args", "kwargs", "atexit", "index")

    def __init__(self, obj: object, func: object, /, *args: object, **kwargs: object):
        if not finalize._registered_with_atexit:
            import atexit
            atexit.register(finalize._exitfunc)
            finalize._registered_with_atexit = True
        info = self._Info()
        info.weakref = ref(obj, self)
        info.func = func
        info.args = args
        info.kwargs = kwargs if len(kwargs) > 0 else None
        info.atexit = True
        finalize._index += 1
        info.index = finalize._index
        finalize._registry[self] = info

    def __call__(self, _: object = None) -> object:
        info = finalize._registry.pop(self, None)
        if info is not None:
            result = info.func(*info.args, **(info.kwargs or {}))
            return result
        return None

    def detach(self) -> object:
        """
            Unregisters the finalizer.

            :returns: (obj, func, args, kwargs), or None if it is dead.
        """
        info = finalize._registry.get(self)
        obj = info.weakref() if info is not None else None
        if obj is not None and finalize._registry.pop(self, None) is not None:
            result = (obj, info.func, info.args, info.kwargs or {})
            return result
        return None

    def peek(self) -> object:
        """
            The finalizer's arguments, without unregistering it.

            :returns: (obj, func, args, kwargs), or None if it is dead.
        """
        info = finalize._registry.get(self)
        obj = info.weakref() if info is not None else None
        if obj is not None:
            result = (obj, info.func, info.args, info.kwargs or {})
            return result
        return None

    @property
    def alive(self) -> bool:
        result = self in finalize._registry
        return result

    @property
    def atexit(self) -> bool:
        info = finalize._registry.get(self)
        result = bool(info) and info.atexit
        return result

    @atexit.setter
    def atexit(self, value: bool) -> None:
        info = finalize._registry.get(self)
        if info is not None:
            info.atexit = bool(value)
        return

    def __repr__(self) -> str:
        info = finalize._registry.get(self)
        obj = info.weakref() if info is not None else None
        if obj is None:
            result = f"<{type(self).__name__} object at {hex(id(self))}; dead>"
            return result
        result = f"<{type(self).__name__} object at {hex(id(self))}; for {type(obj).__name__!r} at {hex(id(obj))}>"
        return result

    @classmethod
    def _select_for_exit(cls) -> list:
        pending = [(f, i) for (f, i) in cls._registry.items() if i.atexit]
        pending.sort(key=lambda item: item[1].index)
        result = [f for (f, i) in pending]
        return result

    @classmethod
    def _exitfunc(cls) -> None:
        pending = cls._select_for_exit()
        for f in reversed(pending):
            if f in cls._registry:
                f()
        cls._registry.clear()
        return
