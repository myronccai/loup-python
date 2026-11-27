"""
    Higher-order functions and operations on callables, following CPython
    3.12's functools module.
"""

__all__ = ["update_wrapper", "wraps", "WRAPPER_ASSIGNMENTS", "WRAPPER_UPDATES",
           "total_ordering", "cache", "cmp_to_key", "lru_cache", "reduce",
           "partial", "partialmethod", "singledispatch", "cached_property"]

WRAPPER_ASSIGNMENTS = ("__module__", "__name__", "__qualname__", "__doc__")
WRAPPER_UPDATES = ("__dict__",)
_MISSING = object()


def update_wrapper(wrapper: object, wrapped: object, assigned: tuple = WRAPPER_ASSIGNMENTS,
                   updated: tuple = WRAPPER_UPDATES) -> object:
    """
        Makes wrapper look like wrapped (name, docstring, attributes).

        :param wrapper: The wrapping function.
        :param wrapped: The original function.
        :param assigned: Attribute names copied from wrapped.
        :param updated: Attribute names whose dicts are merged.

        :returns: The wrapper.
    """
    for attr in assigned:
        value = getattr(wrapped, attr, _MISSING)
        if value is not _MISSING:
            setattr(wrapper, attr, value)
    for attr in updated:
        source = getattr(wrapped, attr, None)
        if isinstance(source, dict):
            for key, value in source.items():
                setattr(wrapper, key, value)
    wrapper.__wrapped__ = wrapped
    return wrapper


def wraps(wrapped: object, assigned: tuple = WRAPPER_ASSIGNMENTS,
          updated: tuple = WRAPPER_UPDATES) -> object:
    """
        Decorator form of update_wrapper().

        :param wrapped: The original function.
        :param assigned: Attribute names copied from wrapped.
        :param updated: Attribute names whose dicts are merged.

        :returns: A decorator.
    """
    def decorator(wrapper: object) -> object:
        result = update_wrapper(wrapper, wrapped, assigned, updated)
        return result
    return decorator


def reduce(function: object, iterable: object, *initial: object) -> object:
    """
        Applies a two-argument function cumulatively to the items.

        :param function: The function.
        :param iterable: The items.
        :param initial: Optional start value.

        :returns: The reduced value.
        :raises: TypeError
    """
    it = iter(iterable)
    if len(initial) > 0:
        value = initial[0]
    else:
        value = next(it, _MISSING)
        if value is _MISSING:
            raise TypeError("reduce() of empty iterable with no initial value")
    for element in it:
        value = function(value, element)
    return value


class partial:
    """
        A callable that calls func with some arguments already supplied.
    """

    def __init__(self, func: object, *args: object, **keywords: object):
        if not callable(func):
            raise TypeError("the first argument must be callable")
        if isinstance(func, partial):
            args = func.args + args
            merged = dict(func.keywords)
            merged.update(keywords)
            keywords = merged
            func = func.func
        self.func = func
        self.args = args
        self.keywords = keywords

    def __call__(self, *args: object, **keywords: object) -> object:
        merged = dict(self.keywords)
        merged.update(keywords)
        result = self.func(*self.args, *args, **merged)
        return result

    def __repr__(self) -> str:
        parts = [repr(self.func)]
        parts.extend(repr(arg) for arg in self.args)
        parts.extend(f"{key}={value!r}" for key, value in self.keywords.items())
        text = f"functools.partial({', '.join(parts)})"
        return text


class partialmethod:
    """
        Like partial, for use as a method definition in a class body.
    """

    def __init__(self, func: object, *args: object, **keywords: object):
        self.func = func
        self.args = args
        self.keywords = keywords

    def __get__(self, obj: object, cls: object = None) -> object:
        if obj is None:
            return self
        result = partial(self.func, obj, *self.args, **self.keywords)
        return result


def cmp_to_key(mycmp: object) -> type:
    """
        Converts an old-style comparison function into a key function.

        :param mycmp: A function returning negative, zero or positive.

        :returns: A key class.
    """
    class K:
        __slots__ = ["obj"]

        def __init__(self, obj: object):
            self.obj = obj

        def __lt__(self, other: object) -> bool:
            return mycmp(self.obj, other.obj) < 0

        def __gt__(self, other: object) -> bool:
            return mycmp(self.obj, other.obj) > 0

        def __eq__(self, other: object) -> bool:
            return mycmp(self.obj, other.obj) == 0

        def __le__(self, other: object) -> bool:
            return mycmp(self.obj, other.obj) <= 0

        def __ge__(self, other: object) -> bool:
            return mycmp(self.obj, other.obj) >= 0

        __hash__ = None
    return K


def total_ordering(cls: type) -> type:
    """
        Class decorator that fills in missing rich comparison methods from
        __eq__ and one of __lt__, __le__, __gt__ or __ge__.

        :param cls: The class.

        :returns: The class.
        :raises: ValueError
    """
    defined = [op for op in ("__lt__", "__le__", "__gt__", "__ge__") if op in cls.__dict__]
    if len(defined) == 0:
        raise ValueError("must define at least one ordering operation: < > <= >=")
    root = defined[0]

    def from_lt(name: str) -> object:
        if name == "__gt__":
            def gt(self, other):
                r = self.__lt__(other)
                if r is NotImplemented:
                    return r
                return not r and self != other
            return gt
        if name == "__le__":
            def le(self, other):
                r = self.__lt__(other)
                if r is NotImplemented:
                    return r
                return r or self == other
            return le
        def ge(self, other):
            r = self.__lt__(other)
            if r is NotImplemented:
                return r
            return not r
        return ge

    def from_le(name: str) -> object:
        if name == "__ge__":
            def ge(self, other):
                r = self.__le__(other)
                if r is NotImplemented:
                    return r
                return not r or self == other
            return ge
        if name == "__lt__":
            def lt(self, other):
                r = self.__le__(other)
                if r is NotImplemented:
                    return r
                return r and self != other
            return lt
        def gt(self, other):
            r = self.__le__(other)
            if r is NotImplemented:
                return r
            return not r
        return gt

    def from_gt(name: str) -> object:
        if name == "__lt__":
            def lt(self, other):
                r = self.__gt__(other)
                if r is NotImplemented:
                    return r
                return not r and self != other
            return lt
        if name == "__ge__":
            def ge(self, other):
                r = self.__gt__(other)
                if r is NotImplemented:
                    return r
                return r or self == other
            return ge
        def le(self, other):
            r = self.__gt__(other)
            if r is NotImplemented:
                return r
            return not r
        return le

    def from_ge(name: str) -> object:
        if name == "__le__":
            def le(self, other):
                r = self.__ge__(other)
                if r is NotImplemented:
                    return r
                return not r or self == other
            return le
        if name == "__gt__":
            def gt(self, other):
                r = self.__ge__(other)
                if r is NotImplemented:
                    return r
                return r and self != other
            return gt
        def lt(self, other):
            r = self.__ge__(other)
            if r is NotImplemented:
                return r
            return not r
        return lt

    makers = {"__lt__": from_lt, "__le__": from_le, "__gt__": from_gt, "__ge__": from_ge}
    for name in ("__lt__", "__le__", "__gt__", "__ge__"):
        if name not in defined:
            method = makers[root](name)
            method.__name__ = name
            setattr(cls, name, method)
    return cls


class _CacheInfo(tuple):
    def __new__(cls, hits, misses, maxsize, currsize):
        return tuple.__new__(cls, (hits, misses, maxsize, currsize))

    hits = property(lambda self: self[0])
    misses = property(lambda self: self[1])
    maxsize = property(lambda self: self[2])
    currsize = property(lambda self: self[3])

    def __repr__(self) -> str:
        text = f"CacheInfo(hits={self[0]}, misses={self[1]}, maxsize={self[2]}, currsize={self[3]})"
        return text


def _make_key(args: tuple, kwds: dict, typed: bool) -> object:
    """
        Builds a hashable cache key from call arguments.
    """
    key = args
    if len(kwds) > 0:
        key = key + (_MISSING,)
        for item in kwds.items():
            key = key + item
    if typed:
        key = key + tuple(type(v) for v in args)
        if len(kwds) > 0:
            key = key + tuple(type(v) for v in kwds.values())
    if len(key) == 1 and type(key[0]) in (int, str):
        return key[0]
    return key


def lru_cache(maxsize: object = 128, typed: bool = False) -> object:
    """
        Decorator caching a function's results, evicting the least recently
        used entries beyond maxsize.

        :param maxsize: Maximum number of entries (None for unbounded), or
            the function itself when used without parentheses.
        :param typed: Cache arguments of different types separately.

        :returns: A decorator, or the wrapped function.
    """
    if callable(maxsize) and not isinstance(maxsize, int):
        user_function = maxsize
        result = _lru_wrapper(user_function=user_function, maxsize=128, typed=typed)
        return result
    if maxsize is not None and maxsize < 0:
        maxsize = 0

    def decorating_function(user_function: object) -> object:
        wrapper = _lru_wrapper(user_function=user_function, maxsize=maxsize, typed=typed)
        return wrapper
    return decorating_function


def _lru_wrapper(user_function: object, maxsize: object, typed: bool) -> object:
    """
        Builds the caching wrapper used by lru_cache().
    """
    cache = {}
    stats = [0, 0]

    def wrapper(*args: object, **kwds: object) -> object:
        key = _make_key(args, kwds, typed)
        if key in cache:
            stats[0] += 1
            value = cache.pop(key)
            cache[key] = value
            return value
        stats[1] += 1
        value = user_function(*args, **kwds)
        if maxsize is None or maxsize > 0:
            cache[key] = value
            if maxsize is not None and len(cache) > maxsize:
                oldest = next(iter(cache))
                del cache[oldest]
        return value

    def cache_info() -> _CacheInfo:
        info = _CacheInfo(stats[0], stats[1], maxsize, len(cache))
        return info

    def cache_clear() -> None:
        cache.clear()
        stats[0] = 0
        stats[1] = 0
        return

    wrapper.cache_info = cache_info
    wrapper.cache_clear = cache_clear
    wrapper.cache_parameters = lambda: {"maxsize": maxsize, "typed": typed}
    update_wrapper(wrapper, user_function)
    return wrapper


def cache(user_function: object) -> object:
    """
        Unbounded cache decorator (lru_cache(maxsize=None)).

        :param user_function: The function.

        :returns: The wrapped function.
    """
    result = _lru_wrapper(user_function=user_function, maxsize=None, typed=False)
    return result


class cached_property:
    """
        Property computed once per instance and then stored in its __dict__.
    """

    def __init__(self, func: object):
        self.func = func
        self.attrname = None
        self.__doc__ = getattr(func, "__doc__", None)

    def __set_name__(self, owner: type, name: str) -> None:
        self.attrname = name
        return

    def __get__(self, instance: object, owner: object = None) -> object:
        if instance is None:
            return self
        name = self.attrname if self.attrname is not None else self.func.__name__
        value = self.func(instance)
        instance.__dict__[name] = value
        return value


def singledispatch(func: object) -> object:
    """
        Single-dispatch generic function decorator.

        :param func: The default implementation.

        :returns: The generic function.
    """
    registry = {object: func}

    def dispatch(cls: type) -> object:
        for klass in cls.__mro__:
            if klass in registry:
                return registry[klass]
        return func

    def register(cls: object, method: object = None) -> object:
        if method is None:
            if isinstance(cls, type):
                def deco(f: object) -> object:
                    registry[cls] = f
                    return f
                return deco
            annotations = getattr(cls, "__annotations__", {})
            if len(annotations) == 0:
                raise TypeError(f"Invalid first argument to `register()`: {cls!r}")
            target = list(annotations.values())[0]
            registry[target] = cls
            return cls
        registry[cls] = method
        return method

    def wrapper(*args: object, **kw: object) -> object:
        if len(args) == 0:
            raise TypeError(f"{getattr(func, '__name__', 'singledispatch function')} requires at least 1 positional argument")
        impl = dispatch(type(args[0]))
        result = impl(*args, **kw)
        return result

    wrapper.register = register
    wrapper.dispatch = dispatch
    wrapper.registry = registry
    update_wrapper(wrapper, func)
    return wrapper
