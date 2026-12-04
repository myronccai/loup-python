"""
    loup-python's version of CPython's C module _weakref: weak references
    (ref) and proxies (proxy), which CPython's weakref, _weakrefset and
    collections modules are built on.

    loup-python never frees an object yet: the Loup runtime does not
    release Python values (usersguide/loup-notes.md #24). No referent can
    die, so a reference always returns its object, callbacks never run,
    and getweakrefcount() counts every reference made rather than the
    live ones. This module holds its referents strongly, as the runtime
    does anyway. It must become a real weak-reference module once objects
    can be freed.
"""

import _loup
import operator
from _types import GenericAlias

# The types whose instances CPython cannot make weak references to.
_NO_WEAKREF = (int, float, complex, bool, str, bytes, bytearray, tuple, list, dict,
               type(None), range, slice, object)

# id(referent) -> the references and proxies made to it, oldest first.
_registry = {}

# id(proxy) -> its referent.
_targets = {}

# id(referent) -> the proxy made to it without a callback, which proxy()
# hands out again (CPython keeps one such proxy per object).
_basic_proxies = {}


def _supports_weakref(ob: object) -> bool:
    """
        Whether CPython lets ob be weakly referenced: builtin types decide
        for themselves, and a class whose every class in the MRO declares
        __slots__ must name __weakref__ in one of them.

        :param ob: The object.

        :returns: Whether a weak reference may be made.
    """
    cls = type(ob)
    if cls in _NO_WEAKREF or cls in (ProxyType, CallableProxyType):
        return False
    if cls.__module__ == "builtins" and cls.__name__.endswith("iterator") and cls.__name__ != "generator":
        return False
    for klass in cls.__mro__:
        if klass is object:
            break
        own = klass.__dict__
        if "__slots__" not in own:
            if klass.__module__ == "builtins":
                result = klass not in _NO_WEAKREF
                return result
            return True
        slots = own["__slots__"]
        if isinstance(slots, str):
            slots = (slots,)
        if "__weakref__" in slots:
            return True
    return False


def _type_name(cls: type) -> str:
    """
        A type's name as CPython's C code prints it: weakref's own types
        are "weakref.ProxyType", other classes their plain name.

        :param cls: The type.

        :returns: The name.
    """
    if cls.__module__ == "weakref":
        result = f"weakref.{cls.__name__}"
        return result
    result = cls.__name__
    return result


def _check_referent(ob: object) -> None:
    """
        Raises CPython's TypeError for an object that has no weak references.

        :param ob: The object.

        :raises: TypeError
    """
    if not _supports_weakref(ob=ob):
        err_msg = f"cannot create weak reference to '{_type_name(cls=type(ob))}' object"
        raise TypeError(err_msg)
    return


def _refs_to(ob: object) -> list:
    """
        The references and proxies made to ob.

        :param ob: The referent.

        :returns: The list (shared, so callers can append to it).
    """
    key = id(ob)
    refs = _registry.get(key)
    if refs is None:
        refs = []
        _registry[key] = refs
    return refs


def _referent_name(ob: object) -> str:
    """
        The " (name)" CPython's repr of a reference adds for a function,
        method or class.

        :param ob: The referent.

        :returns: The text, or "".
    """
    if isinstance(ob, type) or type(ob).__name__ in ("function", "builtin_function_or_method", "method"):
        name = getattr(ob, "__name__", None)
        if isinstance(name, str):
            result = f" ({name})"
            return result
    return ""


class ReferenceType:
    """
        A weak reference: calling it returns its referent.
    """

    def __new__(cls, *args, **kwargs):
        if len(kwargs) > 0:
            raise TypeError("ref() takes no keyword arguments")
        if len(args) < 1:
            err_msg = f"__new__ expected at least 1 argument, got {len(args)}"
            raise TypeError(err_msg)
        if len(args) > 2:
            err_msg = f"__new__ expected at most 2 arguments, got {len(args)}"
            raise TypeError(err_msg)
        ob = args[0]
        callback = args[1] if len(args) > 1 else None
        _check_referent(ob=ob)
        refs = _refs_to(ob=ob)
        if cls is ReferenceType and callback is None:
            # CPython hands out one basic reference per object.
            for existing in refs:
                if type(existing) is ReferenceType and existing._wr_callback is None:
                    return existing
        self = object.__new__(cls)
        object.__setattr__(self, "_wr_referent", ob)
        object.__setattr__(self, "_wr_callback", callback)
        refs.append(self)
        return self

    def __init__(self, ob: object, callback: object = None):
        return

    def __call__(self) -> object:
        result = self._wr_referent
        return result

    @property
    def __callback__(self) -> object:
        result = self._wr_callback
        return result

    def __hash__(self) -> int:
        result = hash(self._wr_referent)
        return result

    def __eq__(self, other: object) -> object:
        if not isinstance(other, ReferenceType):
            return NotImplemented
        result = self._wr_referent == other._wr_referent
        return result

    def __ne__(self, other: object) -> object:
        if not isinstance(other, ReferenceType):
            return NotImplemented
        result = self._wr_referent != other._wr_referent
        return result

    def __repr__(self) -> str:
        ob = self._wr_referent
        name = _referent_name(ob=ob)
        result = f"<weakref at {hex(id(self))}; to '{_type_name(cls=type(ob))}' at {hex(id(ob))}{name}>"
        return result

    __class_getitem__ = classmethod(GenericAlias)


ReferenceType.__module__ = "weakref"
# CPython cannot pickle or copy a reference: object.__reduce_ex__ refuses its
# C struct ("cannot pickle 'weakref.ReferenceType' object").
_loup.pickle_c_type(ReferenceType)
ref = ReferenceType


def _target(p: object) -> object:
    """
        The referent of a proxy.

        :param p: The proxy.

        :returns: The referent.
    """
    result = _targets[id(p)]
    return result


def _unwrap(v: object) -> object:
    """
        A proxy operand as its referent (CPython's UNWRAP), other values as
        they are.

        :param v: The value.

        :returns: The value to operate on.
    """
    if type(v) is ProxyType or type(v) is CallableProxyType:
        result = _target(p=v)
        return result
    return v


class _ProxyBase:
    """
        What ProxyType and CallableProxyType share: every attribute access
        and operator goes to the referent.
    """

    def __getattr__(self, name: str) -> object:
        result = getattr(_target(p=self), name)
        return result

    @property
    def __class__(self) -> type:
        """
            The referent's class, as CPython's proxies report it (pickle
            compares it with the class its reduce tuple names).

            :returns: type(referent).
        """
        result = type(_target(p=self))
        return result

    # CPython's proxies forward these lookups too, so pickle and copy
    # reduce the referent.
    def __reduce_ex__(self, protocol: int) -> object:
        result = _target(p=self).__reduce_ex__(protocol)
        return result

    def __reduce__(self) -> object:
        result = _target(p=self).__reduce__()
        return result

    def __setattr__(self, name: str, value: object) -> None:
        setattr(_target(p=self), name, value)
        return

    def __delattr__(self, name: str) -> None:
        delattr(_target(p=self), name)
        return

    def __repr__(self) -> str:
        ob = _target(p=self)
        result = f"<weakproxy at {hex(id(self))}; to '{_type_name(cls=type(ob))}' at {hex(id(ob))}>"
        return result

    def __str__(self) -> str:
        result = str(_target(p=self))
        return result

    def __bytes__(self) -> bytes:
        result = bytes(_target(p=self))
        return result

    def __hash__(self) -> int:
        err_msg = f"unhashable type: 'weakref.{type(self).__name__}'"
        raise TypeError(err_msg)

    def __bool__(self) -> bool:
        result = bool(_target(p=self))
        return result

    def __len__(self) -> int:
        result = len(_target(p=self))
        return result

    def __iter__(self) -> object:
        result = iter(_target(p=self))
        return result

    def __next__(self) -> object:
        result = next(_target(p=self))
        return result

    def __reversed__(self) -> object:
        result = reversed(_target(p=self))
        return result

    def __contains__(self, item: object) -> bool:
        result = item in _target(p=self)
        return result

    def __getitem__(self, key: object) -> object:
        result = _target(p=self)[key]
        return result

    def __setitem__(self, key: object, value: object) -> None:
        _target(p=self)[key] = value
        return

    def __delitem__(self, key: object) -> None:
        del _target(p=self)[key]
        return

    def __index__(self) -> int:
        result = _target(p=self).__index__()
        return result

    def __int__(self) -> int:
        result = int(_target(p=self))
        return result

    def __float__(self) -> float:
        result = float(_target(p=self))
        return result

    def __neg__(self) -> object:
        result = -_target(p=self)
        return result

    def __pos__(self) -> object:
        result = +_target(p=self)
        return result

    def __abs__(self) -> object:
        result = abs(_target(p=self))
        return result

    def __invert__(self) -> object:
        result = ~_target(p=self)
        return result


# The binary operators, applied to the unwrapped operands.
_BINARY_OPS = {
    "add": lambda a, b: a + b, "sub": lambda a, b: a - b, "mul": lambda a, b: a * b,
    "matmul": lambda a, b: a @ b, "truediv": lambda a, b: a / b, "floordiv": lambda a, b: a // b,
    "mod": lambda a, b: a % b, "divmod": lambda a, b: divmod(a, b), "pow": lambda a, b: a ** b,
    "lshift": lambda a, b: a << b, "rshift": lambda a, b: a >> b, "and": lambda a, b: a & b,
    "or": lambda a, b: a | b, "xor": lambda a, b: a ^ b,
    "eq": lambda a, b: a == b, "ne": lambda a, b: a != b, "lt": lambda a, b: a < b,
    "le": lambda a, b: a <= b, "gt": lambda a, b: a > b, "ge": lambda a, b: a >= b,
}

# The in-place operators: the result (the referent itself for a mutable
# one) is returned, so the proxy's name is rebound to it, as in CPython.
_INPLACE_OPS = {
    "add": operator.iadd, "sub": operator.isub, "mul": operator.imul, "matmul": operator.imatmul,
    "truediv": operator.itruediv, "floordiv": operator.ifloordiv, "mod": operator.imod,
    "pow": operator.ipow, "lshift": operator.ilshift, "rshift": operator.irshift,
    "and": operator.iand, "or": operator.ior, "xor": operator.ixor,
}

_COMPARISONS = ("eq", "ne", "lt", "le", "gt", "ge")


def _forward_binary(op: object) -> object:
    """
        A proxy method for a binary operator.

        :param op: The operator as a function of two values.

        :returns: The method.
    """
    def method(self: object, other: object) -> object:
        result = op(_target(p=self), _unwrap(v=other))
        return result
    return method


def _forward_reflected(op: object) -> object:
    """
        A proxy method for a reflected binary operator (__radd__).

        :param op: The operator as a function of two values.

        :returns: The method.
    """
    def method(self: object, other: object) -> object:
        result = op(_unwrap(v=other), _target(p=self))
        return result
    return method


def _forward_inplace(op: object) -> object:
    """
        A proxy method for an in-place operator (__iadd__).

        :param op: The operator module's function for it (operator.iadd).

        :returns: The method.
    """
    def method(self: object, other: object) -> object:
        result = op(_target(p=self), _unwrap(v=other))
        return result
    return method


for _name, _op in _BINARY_OPS.items():
    setattr(_ProxyBase, f"__{_name}__", _forward_binary(op=_op))
    if _name not in _COMPARISONS:
        setattr(_ProxyBase, f"__r{_name}__", _forward_reflected(op=_op))
for _name, _iop in _INPLACE_OPS.items():
    setattr(_ProxyBase, f"__i{_name}__", _forward_inplace(op=_iop))


class ProxyType(_ProxyBase):
    """
        A proxy for an object that is not callable.
    """

    pass


class CallableProxyType(_ProxyBase):
    """
        A proxy for a callable object.
    """

    def __call__(self, *args, **kwargs) -> object:
        result = _target(p=self)(*args, **kwargs)
        return result


ProxyType.__module__ = "weakref"
CallableProxyType.__module__ = "weakref"


def proxy(ob: object, callback: object = None) -> object:
    """
        A proxy for ob: attribute access and operators go to ob.

        :param ob: The referent.
        :param callback: Called when ob dies (which it never does here).

        :returns: A ProxyType, or a CallableProxyType for a callable ob.
        :raises: TypeError
    """
    _check_referent(ob=ob)
    if callback is None and id(ob) in _basic_proxies:
        existing = _basic_proxies[id(ob)]
        return existing
    cls = CallableProxyType if callable(ob) else ProxyType
    made = object.__new__(cls)
    _targets[id(made)] = ob
    refs = _refs_to(ob=ob)
    refs.append(made)
    if callback is None:
        _basic_proxies[id(ob)] = made
    return made


def getweakrefcount(ob: object) -> int:
    """
        The number of weak references and proxies to ob.

        :param ob: The object.

        :returns: The count (every one ever made: none can die here).
    """
    result = len(_registry.get(id(ob), []))
    return result


def getweakrefs(ob: object) -> list:
    """
        The weak references and proxies to ob.

        :param ob: The object.

        :returns: A new list of them.
    """
    result = list(_registry.get(id(ob), []))
    return result


def _remove_dead_weakref(dct: dict, key: object) -> None:
    """
        Removes key from dct if its value is a dead weak reference. None
        can be dead here, so this changes nothing.

        :param dct: The dict.
        :param key: The key.
    """
    return
