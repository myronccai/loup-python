"""
    loup-python's version of CPython's C module _functools
    (Modules/_functoolsmodule.c): partial, Placeholder, reduce, cmp_to_key
    and _lru_cache_wrapper, which CPython's functools module takes from here
    over its pure-Python versions.

    The classes stand in for C types: their __module__ is functools, partial
    keeps func, args and keywords read-only, cmp_to_key returns a
    functools.KeyWrapper object that cannot be made directly, and the LRU
    cache hashes a call's key once (a key's __hash__ runs once per call, and
    not at all when its entry is evicted).
"""

import _loup
from types import GenericAlias, MethodType

__all__ = ["Placeholder", "cmp_to_key", "partial", "reduce"]

_MISSING = object()
# The builtins the cache uses, bound once: a program may replace
# builtins.len with a cached len (test_lru_reentrancy_with_len).
_len = len
_hash = hash


class _PlaceholderType:
    """
        The type of the Placeholder singleton, which marks a positional
        argument that a partial object's call fills in.
    """

    __slots__ = ()
    __module__ = "functools"
    _instance = None

    def __init_subclass__(cls, *args: object, **kwargs: object) -> None:
        """
            Refuses subclasses, as a C type without Py_TPFLAGS_BASETYPE does.

            :raises: TypeError
        """
        raise TypeError("type 'functools._PlaceholderType' is not an acceptable base type")

    def __new__(cls, *args: object, **kwargs: object) -> "_PlaceholderType":
        """
            The singleton.

            :returns: Placeholder.
            :raises: TypeError
        """
        if _len(args) > 0 or _len(kwargs) > 0:
            raise TypeError("_PlaceholderType takes no arguments")
        if _PlaceholderType._instance is None:
            _PlaceholderType._instance = object.__new__(cls)
        result = _PlaceholderType._instance
        return result

    def __repr__(self) -> str:
        return "Placeholder"

    def __reduce__(self) -> str:
        return "Placeholder"


_PlaceholderType.__doc__ = ("The type of the Placeholder singleton.\n\n"
                            "Used as a placeholder for partial arguments.")
Placeholder = _PlaceholderType()


def _placeholder_count(args: tuple) -> int:
    """
        How many of a partial object's arguments are Placeholder.

        :param args: The arguments.

        :returns: The count.
    """
    count = 0
    for value in args:
        if value is Placeholder:
            count = count + 1
    return count


def _merge_placeholders(args: tuple, new_args: tuple) -> tuple:
    """
        args with its Placeholders replaced, in order, by new_args; the new
        arguments left over follow.

        :param args: A partial object's arguments.
        :param new_args: The arguments of a call (or of a partial wrapping
            the object).

        :returns: The merged arguments.
    """
    merged = []
    j = 0
    for value in args:
        if value is Placeholder and j < _len(new_args):
            merged.append(new_args[j])
            j = j + 1
        else:
            merged.append(value)
    merged.extend(new_args[j:])
    result = tuple(merged)
    return result


class _ReadOnly:
    """
        A read-only attribute of a stand-in for a C type (CPython's member
        descriptor with READONLY): it reads the instance's slot, and
        setting or deleting it raises "readonly attribute".
    """

    def __init__(self, slot: str, doc: str) -> None:
        """
            :param slot: The instance slot that holds the value.
            :param doc: The attribute's docstring.
        """
        self._slot = slot
        self.__doc__ = doc
        return

    def __get__(self, obj: object, objtype: object = None) -> object:
        """
            The value, or the descriptor itself on the class.

            :param obj: The instance, or None.
            :param objtype: The class.

            :returns: The value.
        """
        if obj is None:
            return self
        result = object.__getattribute__(obj, self._slot)
        return result

    def __set__(self, obj: object, value: object) -> None:
        """
            :raises: AttributeError
        """
        raise AttributeError("readonly attribute")

    def __delete__(self, obj: object) -> None:
        """
            :raises: AttributeError
        """
        raise AttributeError("readonly attribute")


class partial:
    """
        A new function with partial application of the given arguments and
        keywords (CPython's C partial type).
    """

    __slots__ = ("_fn", "_args", "_kw", "_phcount", "__dict__", "__weakref__")
    __module__ = "functools"

    def __new__(cls, *args: object, **keywords: object) -> "partial":
        """
            partial(func, /, *args, **keywords). A partial object wrapping
            another one that has no attributes of its own wraps its function
            instead, with both objects' arguments.

            :param args: The function, then its first arguments.
            :param keywords: Its keyword arguments.

            :returns: The new partial object.
            :raises: TypeError
        """
        if _len(args) < 1:
            raise TypeError("type 'partial' takes at least one argument")
        func = args[0]
        new_args = args[1:]
        if _len(new_args) > 0 and new_args[-1] is Placeholder:
            raise TypeError("trailing Placeholders are not allowed")
        for value in keywords.values():
            if value is Placeholder:
                raise TypeError("Placeholder cannot be passed as a keyword argument")
        pto_args = None
        pto_kw = None
        if isinstance(func, partial) and _own_dict_empty(obj=func):
            pto_args = func._args
            pto_kw = func._kw
            func = func._fn
        if not callable(func):
            raise TypeError("the first argument must be callable")
        if pto_args is None:
            all_args = tuple(new_args)
        elif _placeholder_count(args=pto_args) > 0:
            all_args = _merge_placeholders(args=pto_args, new_args=tuple(new_args))
        else:
            all_args = pto_args + tuple(new_args)
        if pto_kw is None or _len(pto_kw) == 0:
            kw = dict(keywords)
        else:
            kw = dict(pto_kw)
            kw.update(keywords)
        self = object.__new__(cls)
        self._fn = func
        self._args = all_args
        self._kw = kw
        self._phcount = _placeholder_count(args=all_args)
        return self

    func = _ReadOnly(slot="_fn", doc="function object to use in future partial calls")
    args = _ReadOnly(slot="_args", doc="tuple of arguments to future partial calls")
    keywords = _ReadOnly(slot="_kw", doc="dictionary of keyword arguments to future partial calls")

    def __call__(self, /, *args: object, **keywords: object) -> object:
        """
            Calls the function with the stored arguments, the Placeholders
            filled by the first of args, then the rest of args.

            :returns: What the function returns.
            :raises: TypeError
        """
        phcount = self._phcount
        if _len(args) < phcount:
            raise TypeError("missing positional arguments in 'partial' call; "
                            f"expected at least {phcount}, got {_len(args)}")
        if phcount > 0:
            call_args = _merge_placeholders(args=self._args, new_args=args)
        else:
            call_args = self._args + args
        if _len(self._kw) == 0:
            result = self._fn(*call_args, **keywords)
            return result
        kw = dict(self._kw)
        kw.update(keywords)
        result = self._fn(*call_args, **kw)
        return result

    def __get__(self, obj: object, objtype: object = None) -> object:
        """
            A partial object stored in a class binds as a method does.

            :param obj: The instance, or None.
            :param objtype: The class.

            :returns: self, or a method bound to obj.
        """
        if obj is None:
            return self
        result = MethodType(self, obj)
        return result

    def __repr__(self) -> str:
        """
            functools.partial(func, args..., key=value...), with "..." where
            the object contains itself.

            :returns: The representation.
        """
        key = id(self)
        if key in _repr_running:
            return "..."
        _repr_running.add(key)
        try:
            fn = self._fn
            args = self._args
            kw = self._kw
            parts = [repr(fn)]
            for value in args:
                parts.append(repr(value))
            for name, value in list(kw.items()):
                parts.append(f"{name}={value!r}")
            cls = type(self)
            result = f"{cls.__module__}.{cls.__qualname__}({', '.join(parts)})"
        finally:
            _repr_running.discard(key)
        return result

    def __reduce__(self) -> tuple:
        """
            (type, (func,), (func, args, keywords, __dict__ or None)).

            :returns: The reduce tuple.
        """
        namespace = _own_dict(obj=self)
        if namespace is not None and _len(namespace) == 0:
            namespace = None
        result = (type(self), (self._fn,), (self._fn, self._args, self._kw, namespace))
        return result

    def __setstate__(self, state: object) -> None:
        """
            Restores the object from (func, args, keywords, __dict__).

            :param state: The state.

            :raises: TypeError
        """
        if not isinstance(state, tuple) or _len(state) != 4:
            raise TypeError("invalid partial state")
        fn, fnargs, kw, namespace = state
        if not callable(fn) or not isinstance(fnargs, tuple):
            raise TypeError("invalid partial state")
        if kw is not None and not isinstance(kw, dict):
            raise TypeError("invalid partial state")
        if namespace is not None and not isinstance(namespace, dict):
            raise TypeError("invalid partial state")
        if _len(fnargs) > 0 and fnargs[-1] is Placeholder:
            raise TypeError("trailing Placeholders are not allowed")
        if type(fnargs) is not tuple:
            fnargs = tuple(fnargs)
        if kw is None:
            kw = {}
        elif type(kw) is not dict:
            kw = dict(kw)
        if namespace is None:
            namespace = {}
        self._fn = fn
        self._args = fnargs
        self._kw = kw
        self._phcount = _placeholder_count(args=fnargs)
        object.__setattr__(self, "__dict__", namespace)
        return

    def __delattr__(self, name: str) -> None:
        """
            Deletes an attribute; the __dict__ cannot be.

            :param name: The attribute's name.

            :raises: TypeError
        """
        if name == "__dict__":
            raise TypeError("cannot delete __dict__")
        object.__delattr__(self, name)
        return

    __class_getitem__ = classmethod(GenericAlias)


partial.__doc__ = "Create a new function with partial application of the given arguments\nand keywords."
_repr_running = set()


def _own_dict(obj: object) -> object:
    """
        An object's __dict__, or None when it has none.

        :param obj: The object.

        :returns: The dict, or None.
    """
    try:
        result = object.__getattribute__(obj, "__dict__")
    except AttributeError:
        return None
    return result


def _own_dict_empty(obj: object) -> bool:
    """
        Whether a partial object has no attributes of its own (CPython's
        check that its dict was never made).

        :param obj: The partial object.

        :returns: True when its __dict__ is empty.
    """
    namespace = _own_dict(obj=obj)
    result = namespace is None or _len(namespace) == 0
    return result


def reduce(*args: object, **kwargs: object) -> object:
    """
        reduce(function, iterable, /, initial=...): applies function
        cumulatively to the items of iterable. Its arguments are checked
        as Argument Clinic's code checks them.

        :param args: The function, the items and the value to start from.
        :param kwargs: initial, the value to start from.

        :returns: The last value.
        :raises: TypeError
    """
    nargs = _len(args)
    total = nargs + _len(kwargs)
    if total > 3:
        raise TypeError(f"reduce() takes at most 3 arguments ({total} given)")
    if nargs < 2:
        raise TypeError(f"reduce() takes at least 2 positional arguments ({nargs} given)")
    initial = _MISSING
    if nargs == 3:
        initial = args[2]
    for name, value in kwargs.items():
        if name != "initial":
            raise TypeError(_unexpected_keyword(fname="reduce", name=name, candidates=["initial"]))
        initial = value
    function = args[0]
    iterable = args[1]
    result = _reduce(function=function, iterable=iterable, initial=initial)
    return result


def _unexpected_keyword(fname: str, name: str, candidates: list) -> str:
    """
        CPython's message for a keyword argument a function does not take,
        with its suggestion of a close parameter name.

        :param fname: The function's name.
        :param name: The keyword.
        :param candidates: The names the function takes by keyword.

        :returns: The message.
    """
    import _suggestions

    msg = f"{fname}() got an unexpected keyword argument '{name}'"
    near = _suggestions._generate_suggestions(candidates, name)
    if near is not None:
        msg = msg + f". Did you mean '{near}'?"
    return msg


def _reduce(function: object, iterable: object, initial: object) -> object:
    """
        Applies function cumulatively to the items of iterable.

        :param function: A function of two arguments.
        :param iterable: The items.
        :param initial: The value to start from, or _MISSING.

        :returns: The last value.
        :raises: TypeError
    """
    try:
        it = iter(iterable)
    except TypeError:
        raise TypeError("reduce() arg 2 must support iteration") from None
    value = initial
    for element in it:
        if value is _MISSING:
            value = element
        else:
            value = function(value, element)
    if value is _MISSING:
        raise TypeError("reduce() of empty iterable with no initial value")
    return value


reduce.__text_signature__ = "($module, function, iterable, /,\n       initial=functools._initial_missing)"
reduce.__doc__ = ("Apply a function of two arguments cumulatively to the items of an iterable, from left to right.\n\n"
                  "This effectively reduces the iterable to a single value.  If initial is\n"
                  "present, it is placed before the items of the iterable in the\n"
                  "calculation, and serves as a default when the iterable is empty.\n\n"
                  "For example, reduce(lambda x, y: x+y, [1, 2, 3, 4, 5])\n"
                  "calculates ((((1 + 2) + 3) + 4) + 5).")


class KeyWrapper:
    """
        The key function cmp_to_key returns, and the keys it makes: a key
        compares by calling the comparison function on two wrapped objects.
    """

    __slots__ = ("_cmp", "_object")
    __module__ = "functools"
    __text_signature__ = "(obj)"
    __hash__ = None

    def __new__(cls, *args: object, **kwargs: object) -> "KeyWrapper":
        """
            Refuses direct instantiation, as CPython's C type does.

            :raises: TypeError
        """
        raise TypeError("cannot create 'functools.KeyWrapper' instances")

    @property
    def obj(self) -> object:
        """
            Value wrapped by a key function.
        """
        result = self._object
        if result is _MISSING:
            return None
        return result

    @obj.setter
    def obj(self, value: object) -> None:
        self._object = value
        return

    @obj.deleter
    def obj(self) -> None:
        self._object = _MISSING
        return

    def __call__(self, obj: object) -> "KeyWrapper":
        """
            A key for obj.

            :param obj: The object to wrap.

            :returns: The key.
        """
        result = _new_key(cmp=self._cmp, obj=obj)
        return result

    def _compare(self, other: object, op: str) -> object:
        """
            cmp(self.obj, other.obj) compared with 0 by op.

            :param other: Another key.
            :param op: The comparison ("<", "<=", "==", "!=", ">", ">=").

            :returns: The comparison's result.
            :raises: TypeError, AttributeError
        """
        if type(other) is not type(self):
            raise TypeError("other argument must be K instance")
        x = self._object
        y = other._object
        if x is _MISSING or y is _MISSING:
            raise AttributeError("object")
        res = self._cmp(x, y)
        if op == "<":
            result = res < 0
        elif op == "<=":
            result = res <= 0
        elif op == "==":
            result = res == 0
        elif op == "!=":
            result = res != 0
        elif op == ">":
            result = res > 0
        else:
            result = res >= 0
        return result

    def __lt__(self, other: object) -> object:
        result = self._compare(other=other, op="<")
        return result

    def __le__(self, other: object) -> object:
        result = self._compare(other=other, op="<=")
        return result

    def __eq__(self, other: object) -> object:
        result = self._compare(other=other, op="==")
        return result

    def __ne__(self, other: object) -> object:
        result = self._compare(other=other, op="!=")
        return result

    def __gt__(self, other: object) -> object:
        result = self._compare(other=other, op=">")
        return result

    def __ge__(self, other: object) -> object:
        result = self._compare(other=other, op=">=")
        return result


KeyWrapper.__doc__ = None


def _new_key(cmp: object, obj: object) -> KeyWrapper:
    """
        A KeyWrapper around cmp and obj (_MISSING for the key function
        itself).

        :param cmp: The comparison function.
        :param obj: The wrapped object.

        :returns: The new KeyWrapper.
    """
    key = object.__new__(KeyWrapper)
    key._cmp = cmp
    key._object = obj
    return key


def cmp_to_key(mycmp: object) -> KeyWrapper:
    """
        Converts a cmp= function into a key= function.

        :param mycmp: Function that compares two objects.

        :returns: The key function.
    """
    result = _new_key(cmp=mycmp, obj=_MISSING)
    return result


cmp_to_key.__doc__ = "Convert a cmp= function into a key= function.\n\n  mycmp\n    Function that compares two objects."
cmp_to_key.__text_signature__ = "($module, /, mycmp)"

# C functions in CPython: they do not bind as methods when a class stores
# them (test_functools's TestReduceC.reduce = c_functools.reduce).
reduce = _loup.builtin_function(reduce, "_functools.reduce")
cmp_to_key = _loup.builtin_function(cmp_to_key, "_functools.cmp_to_key")

# The fields of a link of the LRU list.
_PREV = 0
_NEXT = 1
_KEY = 2
_RESULT = 3


class _HashedSeq(list):
    """
        A cache key that keeps the hash it was made with, so that a key's
        __hash__ runs once per call.
    """

    __slots__ = ("hashvalue",)

    def __init__(self, items: tuple, hashvalue: int) -> None:
        """
            :param items: The key's items.
            :param hashvalue: hash(items).
        """
        list.__init__(self, items)
        self.hashvalue = hashvalue
        return

    def __hash__(self) -> int:
        result = self.hashvalue
        return result


def _make_key(args: tuple, kwds: dict, typed: bool, kwd_mark: object) -> object:
    """
        The cache key of a call (CPython's lru_cache_make_key): args alone
        when the call has no keywords, a single exact int or str by itself,
        else args, kwd_mark and the keywords' names and values, and with
        typed the types of all the values.

        :param args: The positional arguments.
        :param kwds: The keyword arguments.
        :param typed: Whether the values' types are part of the key.
        :param kwd_mark: The marker between positional and keyword items.

        :returns: The key.
    """
    if not typed and _len(kwds) == 0:
        if _len(args) == 1:
            only = args[0]
            if type(only) is str or type(only) is int:
                return only
        return args
    items = list(args)
    if _len(kwds) > 0:
        items.append(kwd_mark)
        for name, value in kwds.items():
            items.append(name)
            items.append(value)
    if typed:
        for value in args:
            items.append(type(value))
        for value in kwds.values():
            items.append(type(value))
    result = tuple(items)
    return result


class _lru_cache_wrapper:
    """
        A cached callable that wraps another function (CPython's C
        lru_cache_wrapper type).
    """

    __slots__ = ("_func", "_maxsize", "_typed", "_cache_info_type", "_cache", "_root", "_hits", "_misses",
                 "__dict__", "__weakref__")
    __module__ = "functools"

    def __new__(cls, *args: object, **kwargs: object) -> "_lru_cache_wrapper":
        """
            _lru_cache_wrapper(user_function, maxsize, typed, cache_info_type).

            :returns: The wrapper.
            :raises: TypeError, OverflowError
        """
        names = ("user_function", "maxsize", "typed", "cache_info_type")
        values = _bind_lru_arguments(names=names, args=args, kwargs=kwargs)
        func, maxsize, typed, cache_info_type = values
        typed_flag = bool(typed)
        if not callable(func):
            raise TypeError("the first argument must be callable")
        if maxsize is None:
            size = -1
        elif hasattr(type(maxsize), "__index__"):
            size = _ssize(value=maxsize)
            if size < 0:
                size = 0
        else:
            raise TypeError("maxsize should be integer or None")
        self = object.__new__(cls)
        self._func = func
        self._maxsize = size
        self._typed = typed_flag
        self._cache_info_type = cache_info_type
        self._cache = {}
        root = [None, None, None, None]
        root[_PREV] = root
        root[_NEXT] = root
        self._root = root
        self._hits = 0
        self._misses = 0
        return self

    def __call__(self, /, *args: object, **kwds: object) -> object:
        """
            The function's result for these arguments, from the cache when
            it holds them. The lookup and the call are made here, so that
            recursion through a cached function takes one frame of this
            module a level, as CPython's pure-Python lru_cache does.

            :returns: The result.
        """
        if self._maxsize == 0:
            self._misses = self._misses + 1
            result = self._func(*args, **kwds)
            return result
        key = _make_key(args=args, kwds=kwds, typed=self._typed, kwd_mark=_KWD_MARK)
        hashvalue = _hash(key)
        if type(key) is tuple:
            key = _HashedSeq(items=key, hashvalue=hashvalue)
        cache = self._cache
        if self._maxsize < 0:
            result = cache.get(key, _MISSING)
            if result is not _MISSING:
                self._hits = self._hits + 1
                return result
            self._misses = self._misses + 1
            result = self._func(*args, **kwds)
            cache[key] = result
            return result
        link = cache.get(key)
        if link is not None:
            _extract_link(link=link)
            _append_link(root=self._root, link=link)
            self._hits = self._hits + 1
            result = link[_RESULT]
            return result
        self._misses = self._misses + 1
        result = self._func(*args, **kwds)
        self._store(key=key, result=result)
        return result

    def _store(self, key: object, result: object) -> None:
        """
            Adds a call's result to a cache of at most maxsize entries,
            evicting the least recently used one when it is full.

            :param key: The call's key.
            :param result: The function's result.
        """
        cache = self._cache
        root = self._root
        if key in cache:
            # The same key was added during the call.
            return
        if _len(cache) < self._maxsize or root[_NEXT] is root:
            link = [None, None, key, result]
            cache[key] = link
            _append_link(root=root, link=link)
            return
        # Full: reuse the oldest link for the new entry.
        link = root[_NEXT]
        _extract_link(link=link)
        oldkey = link[_KEY]
        try:
            popped = cache.pop(oldkey, _MISSING)
        except BaseException:
            _prepend_link(root=root, link=link)
            raise
        if popped is _MISSING:
            # The call removed the old key: the link is an orphan now.
            return
        link[_KEY] = key
        link[_RESULT] = result
        cache[key] = link
        _append_link(root=root, link=link)
        return

    def cache_info(self) -> object:
        """
            Reports cache statistics.

            :returns: cache_info_type(hits, misses, maxsize, currsize).
        """
        maxsize = None if self._maxsize < 0 else self._maxsize
        result = self._cache_info_type(self._hits, self._misses, maxsize, _len(self._cache))
        return result

    def cache_clear(self) -> None:
        """
            Clears the cache and cache statistics.
        """
        self._cache.clear()
        root = self._root
        root[_PREV] = root
        root[_NEXT] = root
        self._hits = 0
        self._misses = 0
        return

    def __get__(self, obj: object, objtype: object = None) -> object:
        """
            A cached function stored in a class binds as a method does.

            :param obj: The instance, or None.
            :param objtype: The class.

            :returns: self, or a method bound to obj.
        """
        if obj is None:
            return self
        result = MethodType(self, obj)
        return result

    def __reduce__(self) -> object:
        """
            Pickles by qualified name, as a function is.

            :returns: The __qualname__ update_wrapper set.
        """
        result = self.__qualname__
        return result

    def __copy__(self) -> "_lru_cache_wrapper":
        return self

    def __deepcopy__(self, memo: object) -> "_lru_cache_wrapper":
        return self


_lru_cache_wrapper.__doc__ = (
    "Create a cached callable that wraps another function.\n\n"
    "user_function:      the function being cached\n\n"
    "maxsize:  0         for no caching\n"
    "          None      for unlimited cache size\n"
    "          n         for a bounded cache\n\n"
    "typed:    False     cache f(3) and f(3.0) as identical calls\n"
    "          True      cache f(3) and f(3.0) as distinct calls\n\n"
    "cache_info_type:    namedtuple class with the fields:\n"
    "                        hits misses currsize maxsize\n")
_lru_cache_wrapper.cache_info.__doc__ = "Report cache statistics"
_lru_cache_wrapper.cache_clear.__doc__ = "Clear the cache and cache statistics"
# The VM calls these two itself, as CPython's C does: a cache hit of one
# int or str argument, and a partial with no placeholders or keywords of
# its own (Interp.vmLruHit, vmPartialArrange).
_loup.vm_class("lru_cache_wrapper", _lru_cache_wrapper)
_loup.vm_class("partial", partial)
_KWD_MARK = object()


def _bind_lru_arguments(names: tuple, args: tuple, kwargs: dict) -> list:
    """
        Binds _lru_cache_wrapper's four required arguments, as
        PyArg_ParseTupleAndKeywords does for "OOpO:lru_cache".

        :param names: The parameter names.
        :param args: The positional arguments.
        :param kwargs: The keyword arguments.

        :returns: The four values.
        :raises: TypeError
    """
    total = _len(args) + _len(kwargs)
    if total > _len(names):
        raise TypeError(f"lru_cache() takes at most {_len(names)} arguments ({total} given)")
    for name in kwargs:
        if name not in names:
            raise TypeError(f"'{name}' is an invalid keyword argument for lru_cache()")
    values = []
    for index, name in enumerate(names):
        if index < _len(args):
            if name in kwargs:
                raise TypeError(f"argument for lru_cache() given by name ('{name}') and position ({index + 1})")
            values.append(args[index])
        elif name in kwargs:
            values.append(kwargs[name])
        else:
            raise TypeError(f"lru_cache() missing required argument '{name}' (pos {index + 1})")
    return values


def _ssize(value: object) -> int:
    """
        An integer as a Py_ssize_t (PyNumber_AsSsize_t with OverflowError).

        :param value: An object with __index__.

        :returns: The int.
        :raises: OverflowError
    """
    number = value.__index__() if type(value) is not int else value
    if number > 9223372036854775807 or number < -9223372036854775808:
        raise OverflowError(f"cannot fit '{type(value).__name__}' into an index-sized integer")
    return number


def _extract_link(link: list) -> None:
    """
        Takes a link out of the LRU list.

        :param link: The link.
    """
    link_prev = link[_PREV]
    link_next = link[_NEXT]
    link_prev[_NEXT] = link_next
    link_next[_PREV] = link_prev
    return


def _append_link(root: list, link: list) -> None:
    """
        Puts a link at the most recently used end of the LRU list.

        :param root: The list's root.
        :param link: The link.
    """
    last = root[_PREV]
    last[_NEXT] = link
    root[_PREV] = link
    link[_PREV] = last
    link[_NEXT] = root
    return


def _prepend_link(root: list, link: list) -> None:
    """
        Puts a link back at the least recently used end of the LRU list.

        :param root: The list's root.
        :param link: The link.
    """
    first = root[_NEXT]
    first[_PREV] = link
    root[_NEXT] = link
    link[_PREV] = root
    link[_NEXT] = first
    return




def _drop_annotations(cls: type) -> None:
    """
        Clears the annotations of a stand-in class's methods: a C method
        has none, so inspect.signature(lru.cache_info) is "()" in CPython.

        :param cls: The class.
    """
    for value in list(cls.__dict__.values()):
        if type(value) is _FunctionType:
            value.__annotations__ = {}
    return


_FunctionType = type(_drop_annotations)

# Stand-ins for C types: not heap types, and pickled as CPython's are.
for _c_type in (_PlaceholderType, partial, KeyWrapper, _lru_cache_wrapper):
    _loup.pickle_c_type(_c_type)
    _drop_annotations(cls=_c_type)
del _c_type
