"""
    Shallow and deep copy operations, following CPython 3.15's copy module.
"""

__all__ = ["Error", "copy", "deepcopy", "replace"]


class Error(Exception):
    pass


error = Error

_ATOMIC = (type(None), int, float, bool, complex, str, bytes, type, range,
           type(len), type(Ellipsis), type(NotImplemented))


def _is_atomic(x: object) -> bool:
    """
        True for immutable values that copies may share.

        :param x: The value.

        :returns: Whether x is atomic.
    """
    if type(x) in _ATOMIC:
        return True
    if callable(x) and type(x).__name__ in ("function", "builtin_function_or_method"):
        return True
    return False


def _new_like(x: object) -> object:
    """
        Creates an empty instance of x's class without calling __init__.

        :param x: The original object.

        :returns: The new object.
    """
    cls = type(x)
    result = cls.__new__(cls)
    return result


def _copy_state(source: object, target: object, deep: bool, memo: object) -> None:
    """
        Copies instance attributes (and builtin contents of builtin subclasses).

        :param source: The original object.
        :param target: The new object.
        :param deep: Deep-copy the values when true.
        :param memo: The deepcopy memo dict.
    """
    if isinstance(source, dict):
        for key, value in dict.items(source):
            if deep:
                key = deepcopy(key, memo)
                value = deepcopy(value, memo)
            dict.__setitem__(target, key, value)
    elif isinstance(source, list):
        for value in list.__iter__(source):
            if deep:
                value = deepcopy(value, memo)
            list.append(target, value)
    elif isinstance(source, set):
        for value in set.__iter__(source):
            if deep:
                value = deepcopy(value, memo)
            set.add(target, value)
    getstate = None
    for klass in type(source).__mro__:
        if klass is not object and "__getstate__" in klass.__dict__:
            getstate = klass.__dict__["__getstate__"]
            break
    if getstate is not None:
        values = getstate(source)
    else:
        values = getattr(source, "__dict__", None)
    if values is None:
        slots = []
        for klass in type(source).__mro__:
            names = klass.__dict__.get("__slots__", ())
            if isinstance(names, str):
                names = (names,)
            slots.extend(names)
        values = {name: getattr(source, name) for name in slots if hasattr(source, name)}
    if deep:
        values = deepcopy(values, memo)
    setstate = getattr(target, "__setstate__", None)
    if setstate is not None:
        setstate(values)
        return
    for key, value in values.items():
        object.__setattr__(target, key, value)
    return


def _class_reductor(cls: type) -> object:
    """
        The __reduce_ex__ or __reduce__ a class defines itself (not
        object's), which copying then uses as CPython's copy does.

        :param cls: The class.

        :returns: A function of the object returning its reduction, or None.
    """
    for klass in cls.__mro__:
        if klass is object:
            return None
        found = klass.__dict__
        if "__reduce_ex__" in found:
            method = found["__reduce_ex__"]
            result = lambda obj: method(obj, 4)
            return result
        if "__reduce__" in found:
            result = found["__reduce__"]
            return result
    return None


def _reconstruct(x: object, memo: object, func: object, args: tuple, state: object = None,
                 listiter: object = None, dictiter: object = None) -> object:
    """
        Builds a copy from an object's reduction, as CPython's copy does.

        :param x: The original object.
        :param memo: The deepcopy memo dict (None for a shallow copy).
        :param func: The reduction's callable.
        :param args: Its arguments.
        :param state: State for __setstate__ or the new object's __dict__.
        :param listiter: Items to append.
        :param dictiter: Pairs to set.

        :returns: The copy.
    """
    deep = memo is not None
    if deep and args:
        args = deepcopy(args, memo)
    y = func(*args)
    if deep:
        memo[id(x)] = y
    if state is not None:
        if deep:
            state = deepcopy(state, memo)
        if hasattr(y, "__setstate__"):
            y.__setstate__(state)
        else:
            slotstate = None
            if isinstance(state, tuple) and len(state) == 2:
                state, slotstate = state
            if state is not None:
                y.__dict__.update(state)
            if slotstate is not None:
                for key, value in slotstate.items():
                    setattr(y, key, value)
    if listiter is not None:
        for item in listiter:
            if deep:
                item = deepcopy(item, memo)
            y.append(item)
    if dictiter is not None:
        for key, value in dictiter:
            if deep:
                key = deepcopy(key, memo)
                value = deepcopy(value, memo)
            y[key] = value
    return y


def copy(x: object) -> object:
    """
        Shallow copy of x.

        :param x: The value.

        :returns: The copy.
    """
    if _is_atomic(x=x):
        return x
    cls = type(x)
    if cls in (list, dict, set, bytearray):
        result = x.copy()
        return result
    if cls in (tuple, frozenset, frozendict):
        return x
    copier = getattr(cls, "__copy__", None)
    if copier is not None:
        result = copier(x)
        return result
    reductor = _class_reductor(cls=cls)
    if reductor is not None:
        rv = reductor(x)
        if isinstance(rv, str):
            return x
        result = _reconstruct(x, None, *rv)
        return result
    if isinstance(x, tuple):
        result = cls.__new__(cls, *tuple(x)) if hasattr(cls, "_fields") else cls.__new__(cls, tuple(x))
        _copy_state(source=x, target=result, deep=False, memo=None)
        return result
    result = _new_like(x=x)
    _copy_state(source=x, target=result, deep=False, memo=None)
    return result


def deepcopy(x: object, memo: object = None, _nil: object = None) -> object:
    """
        Deep copy of x.

        :param x: The value.
        :param memo: Dict of objects already copied, keyed by id().

        :returns: The copy.
    """
    if memo is None:
        memo = {}
    key = id(x)
    if key in memo:
        result = memo[key]
        return result
    if _is_atomic(x=x):
        return x
    cls = type(x)
    if cls is bytearray:
        result = bytearray(x)
        memo[key] = result
        return result
    if cls is list:
        result = []
        memo[key] = result
        for item in x:
            copied = deepcopy(item, memo)
            result.append(copied)
        return result
    if cls is dict:
        result = {}
        memo[key] = result
        for k, v in x.items():
            copied_key = deepcopy(k, memo)
            copied_value = deepcopy(v, memo)
            result[copied_key] = copied_value
        return result
    if cls is set:
        result = set()
        memo[key] = result
        for item in x:
            copied = deepcopy(item, memo)
            result.add(copied)
        return result
    if cls is frozendict:
        pairs = [(deepcopy(k, memo), deepcopy(v, memo)) for k, v in x.items()]
        result = frozendict(pairs)
        memo[key] = result
        return result
    if cls is tuple or cls is frozenset:
        items = [deepcopy(item, memo) for item in x]
        same = all(a is b for a, b in zip(items, x))
        if same:
            return x
        result = cls(items)
        memo[key] = result
        return result
    copier = getattr(x, "__deepcopy__", None)
    if copier is not None:
        result = copier(memo)
        memo[key] = result
        return result
    reductor = _class_reductor(cls=cls)
    if reductor is not None:
        rv = reductor(x)
        if isinstance(rv, str):
            return x
        result = _reconstruct(x, memo, *rv)
        return result
    if isinstance(x, tuple):
        items = [deepcopy(item, memo) for item in x]
        result = cls.__new__(cls, *items) if hasattr(cls, "_fields") else cls.__new__(cls, tuple(items))
        memo[key] = result
        _copy_state(source=x, target=result, deep=True, memo=memo)
        return result
    result = _new_like(x=x)
    memo[key] = result
    _copy_state(source=x, target=result, deep=True, memo=memo)
    return result


def replace(obj: object, /, **changes: object) -> object:
    """
        Returns a new object of the same type with fields replaced
        (objects implementing __replace__).

        :param obj: The object.
        :param changes: New field values.

        :returns: The new object.
        :raises: TypeError
    """
    cls = type(obj)
    func = getattr(cls, "__replace__", None)
    if func is None:
        err_msg = f"replace() does not support {cls.__name__} objects"
        raise TypeError(err_msg)
    result = func(obj, **changes)
    return result
