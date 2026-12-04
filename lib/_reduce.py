"""
    The pickling protocol of object and of some builtin types, as CPython
    3.15 defines it in C: object.__reduce_ex__, object.__reduce__ and
    object.__getstate__ (Objects/typeobject.c), and the __reduce__ methods
    of set, bytearray and the exceptions (Objects/setobject.c,
    Objects/bytearrayobject.c, Objects/exceptions.c).

    loup-python's builtins call these functions (src/builtins.loup's
    reduceMethod and callSpecialC4); the module is imported the first time
    an object is reduced. The other builtin types reduce natively.
"""

import _loup

_HEAPTYPE = 1 << 9

# _loup.pickle_layout: how an object's C struct compares with object's.
_LAYOUT_PLAIN = 0
_LAYOUT_STRUCT = 1
_LAYOUT_ITEMS = 2
_LAYOUT_NO_NEW = 3
# An instance of a library class standing in for a C type (weakref.ref).
_LAYOUT_C_TYPE = 4

_OBJECT_REDUCE = object.__reduce__
_BUILTIN_TYPE = type(len)


def reduce_ex(obj: object, protocol: int) -> object:
    """
        object.__reduce_ex__(protocol): the class's own __reduce__ when it
        overrides object's, else the default reduction.

        :param obj: The object to reduce.
        :param protocol: The pickle protocol.

        :returns: A string or a reduce tuple.
    """
    reduce = getattr(obj, "__reduce__", None)
    if reduce is not None:
        cls_reduce = type(obj).__reduce__
        if cls_reduce is not _OBJECT_REDUCE:
            result = reduce()
            return result
    result = _common_reduce(obj=obj, protocol=protocol)
    return result


def reduce(obj: object) -> object:
    """
        object.__reduce__(): the reduction of protocols 0 and 1.

        :param obj: The object to reduce.

        :returns: A reduce tuple.
    """
    result = _common_reduce(obj=obj, protocol=0)
    return result


def getstate(obj: object) -> object:
    """
        object.__getstate__(): the instance's __dict__ (None when it is
        empty), paired with a dict of its slots when it has any.

        :param obj: The object.

        :returns: The state.
    """
    result = _getstate_default(obj=obj, required=False)
    return result


def object_state(obj: object, hidden: tuple) -> object:
    """
        The state CPython's C types pass on (its _PyObject_GetState), for
        loup-python's Python versions of them, which keep their own fields
        (named in hidden) in the instance's __dict__.

        :param obj: The object.
        :param hidden: The names of the type's own fields.

        :returns: obj.__getstate__(), without those fields.
    """
    state = _object_getstate(obj=obj, required=False)
    if len(hidden) == 0:
        return state
    slots = None
    if isinstance(state, tuple) and len(state) == 2:
        state, slots = state
    if isinstance(state, dict):
        state = {key: value for key, value in state.items() if key not in hidden}
        if len(state) == 0:
            state = None
    if slots is not None:
        state = (state, slots)
    return state


def _common_reduce(obj: object, protocol: int) -> object:
    """
        Objects/typeobject.c's _common_reduce.

        :param obj: The object to reduce.
        :param protocol: The pickle protocol.

        :returns: A reduce tuple.
    """
    if protocol >= 2:
        result = _reduce_newobj(obj=obj)
        return result
    import copyreg
    result = copyreg._reduce_ex(obj, protocol)
    return result


def _reduce_newobj(obj: object) -> tuple:
    """
        Objects/typeobject.c's reduce_newobj: (copyreg.__newobj__, (cls,
        *args), state, listitems, dictitems), or copyreg.__newobj_ex__ when
        __getnewargs_ex__ gives keyword arguments.

        :param obj: The object to reduce.

        :returns: The reduce tuple.
        :raises: TypeError
    """
    cls = type(obj)
    if _loup.pickle_layout(obj) == _LAYOUT_NO_NEW:
        raise TypeError(f"cannot pickle {cls.__name__!r} object")
    args, kwargs = _get_new_arguments(obj=obj)
    import copyreg
    if kwargs is None or len(kwargs) == 0:
        newobj = copyreg.__newobj__
        newargs = (cls,)
        if args is not None:
            newargs = newargs + tuple(args)
    elif args is not None:
        newobj = copyreg.__newobj_ex__
        newargs = (cls, args, kwargs)
    else:
        raise SystemError("bad argument to internal function")
    is_list = isinstance(obj, list)
    is_dict = isinstance(obj, dict)
    required = not (args is not None or is_list or is_dict)
    state = _object_getstate(obj=obj, required=required)
    listitems = None
    if is_list:
        listitems = iter(obj)
    dictitems = None
    if is_dict:
        dictitems = iter(obj.items())
    result = (newobj, newargs, state, listitems, dictitems)
    return result


def _lookup_special(obj: object, name: str) -> object:
    """
        CPython's _PyObject_LookupSpecial: the method name of obj's type,
        bound to obj, or None when the type has none.

        :param obj: The object.
        :param name: The method's name.

        :returns: The bound method, or None.
    """
    if not hasattr(type(obj), name):
        return None
    method = getattr(obj, name)
    return method


def _get_new_arguments(obj: object) -> tuple:
    """
        Objects/typeobject.c's _PyObject_GetNewArguments: the arguments for
        cls.__new__, from __getnewargs_ex__ or __getnewargs__.

        :param obj: The object.

        :returns: (args, kwargs); either may be None.
        :raises: TypeError, ValueError
    """
    getnewargs_ex = _lookup_special(obj=obj, name="__getnewargs_ex__")
    if getnewargs_ex is not None:
        newargs = getnewargs_ex()
        if not isinstance(newargs, tuple):
            raise TypeError(f"__getnewargs_ex__ should return a tuple, not '{type(newargs).__name__}'")
        if len(newargs) != 2:
            raise ValueError(f"__getnewargs_ex__ should return a tuple of length 2, not {len(newargs)}")
        args, kwargs = newargs
        if not isinstance(args, tuple):
            raise TypeError("first item of the tuple returned by __getnewargs_ex__ must be a tuple, "
                            f"not '{type(args).__name__}'")
        if not isinstance(kwargs, dict):
            raise TypeError("second item of the tuple returned by __getnewargs_ex__ must be a dict, "
                            f"not '{type(kwargs).__name__}'")
        result = (args, kwargs)
        return result
    getnewargs = _lookup_special(obj=obj, name="__getnewargs__")
    if getnewargs is not None:
        args = getnewargs()
        if not isinstance(args, tuple):
            raise TypeError(f"__getnewargs__ should return a tuple, not '{type(args).__name__}'")
        result = (args, None)
        return result
    result = (None, None)
    return result


def _object_getstate(obj: object, required: bool) -> object:
    """
        Objects/typeobject.c's object_getstate: obj.__getstate__(), passing
        required on to object's own.

        :param obj: The object.
        :param required: Whether the state must hold everything (no
            arguments for __new__ carry any of it).

        :returns: The state.
    """
    method = obj.__getstate__
    if _is_default_getstate(method=method, obj=obj):
        state = _getstate_default(obj=obj, required=required)
        return state
    state = method()
    return state


def _is_default_getstate(method: object, obj: object) -> bool:
    """
        Whether a bound __getstate__ is object's own, bound to obj.

        :param method: The bound method.
        :param obj: The object.

        :returns: True for object.__getstate__.
    """
    if type(method) is not _BUILTIN_TYPE:
        return False
    if method.__qualname__ != "object.__getstate__":
        return False
    result = method.__self__ is obj
    return result


def _getstate_default(obj: object, required: bool) -> object:
    """
        Objects/typeobject.c's object_getstate_default: the __dict__ (without
        the __slots__ names) and the values of the __slots__.

        :param obj: The object.
        :param required: Whether the state must hold everything.

        :returns: None, the __dict__, or (__dict__ or None, slots).
        :raises: TypeError
    """
    cls = type(obj)
    layout = _loup.pickle_layout(obj)
    if required and layout == _LAYOUT_ITEMS:
        raise TypeError(f"cannot pickle {cls.__name__} objects")
    state = _loup.pickle_dict(obj)
    slotnames = _type_slotnames(cls=cls)
    if state is not None and len(slotnames) > 0:
        state = {key: value for key, value in state.items() if key not in slotnames}
    if state is not None and len(state) == 0:
        state = None
    if required and layout == _LAYOUT_C_TYPE:
        # CPython names a C type with its module (tp_name).
        raise TypeError(f"cannot pickle '{cls.__module__}.{cls.__qualname__}' object")
    if required and layout != _LAYOUT_PLAIN:
        raise TypeError(f"cannot pickle {cls.__name__!r} object")
    if len(slotnames) > 0:
        slots = {}
        for name in slotnames:
            try:
                value = getattr(obj, name)
            except AttributeError:
                continue
            slots[name] = value
        if len(slots) > 0:
            state = (state, slots)
    return state


def _type_slotnames(cls: type) -> list:
    """
        Objects/typeobject.c's _PyType_GetSlotNames: the names of the
        __slots__ of cls and its bases, from copyreg._slotnames (which
        caches them in cls.__slotnames__).

        :param cls: The class.

        :returns: The list of names.
        :raises: TypeError
    """
    if (cls.__flags__ & _HEAPTYPE) == 0:
        return []
    import copyreg
    names = copyreg._slotnames(cls)
    if names is None:
        return []
    if not isinstance(names, list):
        raise TypeError("copyreg._slotnames didn't return a list or None")
    return names


def set_reduce(obj: object) -> tuple:
    """
        set.__reduce__ and frozenset.__reduce__: (cls, (list(obj),), state).

        :param obj: The set.

        :returns: The reduce tuple.
    """
    keys = list(obj)
    state = _object_getstate(obj=obj, required=False)
    result = (type(obj), (keys,), state)
    return result


def bytearray_reduce(obj: object, protocol: int) -> tuple:
    """
        bytearray.__reduce__ (protocol 2) and __reduce_ex__: the bytes as a
        latin-1 str below protocol 3, for Python 2's sake.

        :param obj: The bytearray.
        :param protocol: The pickle protocol.

        :returns: The reduce tuple.
    """
    state = _object_getstate(obj=obj, required=False)
    cls = type(obj)
    if len(obj) == 0:
        result = (cls, (), state)
        return result
    if protocol < 3:
        text = bytes(obj).decode("latin-1")
        result = (cls, (text, "latin-1"), state)
        return result
    result = (cls, (bytes(obj),), state)
    return result


def exception_reduce(exc: BaseException) -> tuple:
    """
        BaseException.__reduce__: (cls, args), with the __dict__ when the
        exception has one.

        :param exc: The exception.

        :returns: The reduce tuple.
    """
    state = _loup.pickle_dict(exc)
    if state is None:
        result = (type(exc), exc.args)
        return result
    result = (type(exc), exc.args, state)
    return result


def exception_setstate(exc: BaseException, state: object) -> None:
    """
        BaseException.__setstate__: sets the attributes a state dict names.

        :param exc: The exception.
        :param state: None or a dict.

        :raises: TypeError
    """
    if state is None:
        return
    if not isinstance(state, dict):
        raise TypeError("state is not a dictionary")
    for key, value in state.items():
        setattr(exc, key, value)
    return


def oserror_reduce(exc: OSError) -> tuple:
    """
        OSError.__reduce__: args gets back the file names that the
        constructor took out of it.

        :param exc: The exception.

        :returns: The reduce tuple.
    """
    args = exc.args
    filename = getattr(exc, "filename", None)
    if len(args) == 2 and filename is not None:
        filename2 = getattr(exc, "filename2", None)
        if filename2 is not None:
            args = (args[0], args[1], filename, None, filename2)
        else:
            args = (args[0], args[1], filename)
    state = _loup.pickle_dict(exc)
    if state is None:
        result = (type(exc), args)
        return result
    result = (type(exc), args, state)
    return result


def importerror_reduce(exc: ImportError) -> tuple:
    """
        ImportError.__reduce__: the state adds name, path and name_from.

        :param exc: The exception.

        :returns: The reduce tuple.
    """
    state = _loup.pickle_dict(exc)
    extra = {}
    for key in ("name", "path", "name_from"):
        value = getattr(exc, key, None)
        if value is not None:
            extra[key] = value
    if len(extra) > 0:
        if state is None:
            state = {}
        else:
            state = dict(state)
        state.update(extra)
    if state is None:
        result = (type(exc), exc.args)
        return result
    result = (type(exc), exc.args, state)
    return result


def attributeerror_getstate(exc: AttributeError) -> dict:
    """
        AttributeError.__getstate__: the __dict__ with name and args (not
        obj, which often cannot be pickled).

        :param exc: The exception.

        :returns: The state.
    """
    state = _loup.pickle_dict(exc)
    if state is None:
        state = {}
    else:
        state = dict(state)
    name = getattr(exc, "name", None)
    if name is not None:
        state["name"] = name
    state["args"] = exc.args
    return state


def attributeerror_reduce(exc: AttributeError) -> tuple:
    """
        AttributeError.__reduce__: (cls, args, __getstate__()).

        :param exc: The exception.

        :returns: The reduce tuple.
    """
    state = attributeerror_getstate(exc=exc)
    result = (type(exc), exc.args, state)
    return result
