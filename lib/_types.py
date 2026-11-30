"""
    loup-python's version of CPython's C module _types: the types of objects
    that have no builtin name. Both loup-python's types module and
    CPython's import them from here.

    A type loup-python has no objects of (frames, tracebacks, cells, the
    descriptors of C slots) is a class with CPython's name and no instances.
"""

__all__ = ["AsyncGeneratorType", "BuiltinFunctionType", "BuiltinMethodType", "CapsuleType",
           "CellType", "ClassMethodDescriptorType", "CodeType", "CoroutineType",
           "EllipsisType", "FrameLocalsProxyType", "FrameType", "FunctionType",
           "GeneratorType", "GenericAlias", "GetSetDescriptorType", "LambdaType",
           "LazyImportType", "MappingProxyType", "MemberDescriptorType",
           "MethodDescriptorType", "MethodType", "MethodWrapperType", "ModuleType",
           "NoneType", "NotImplementedType", "SimpleNamespace", "TracebackType",
           "UnionType", "WrapperDescriptorType"]


def _no_instances(name: str) -> type:
    """
        Makes a class with CPython's name for a type loup-python has no
        objects of.

        :param name: The type's name.

        :returns: The class.
    """
    def __new__(cls: type, *args: object, **kwargs: object) -> object:
        raise TypeError("cannot create '" + name + "' instances")

    cls = type(name, (), {"__new__": __new__})
    cls.__module__ = "builtins"
    return cls


def _f() -> None:
    return


FunctionType = type(_f)
LambdaType = type(lambda: None)
CodeType = type(_f.__code__)


def _g():
    yield 1


GeneratorType = type(_g())


async def _c() -> None:
    return


async def _ag():
    yield None


_coro = _c()
CoroutineType = type(_coro)
_coro.close()
AsyncGeneratorType = type(_ag())


class _C:
    def _m(self) -> None:
        return


MethodType = type(_C()._m)
BuiltinFunctionType = type(len)
BuiltinMethodType = type([].append)
ModuleType = type(__import__("sys"))
EllipsisType = type(Ellipsis)
NoneType = type(None)
NotImplementedType = type(NotImplemented)

lazy import sys as _lazy_probe
LazyImportType = type(globals()["_lazy_probe"])
del _lazy_probe

CellType = _no_instances(name="cell")
import sys as _sys
FrameType = type(_sys._getframe())
del _sys
FrameLocalsProxyType = _no_instances(name="FrameLocalsProxy")
TracebackType = _no_instances(name="traceback")
WrapperDescriptorType = _no_instances(name="wrapper_descriptor")
MethodWrapperType = _no_instances(name="method-wrapper")
MethodDescriptorType = _no_instances(name="method_descriptor")
ClassMethodDescriptorType = _no_instances(name="classmethod_descriptor")
GetSetDescriptorType = _no_instances(name="getset_descriptor")
MemberDescriptorType = _no_instances(name="member_descriptor")
CapsuleType = _no_instances(name="PyCapsule")


class MappingProxyType:
    """
        A read-only view of a mapping (CPython's mappingproxy).
    """

    def __init__(self, mapping: object):
        if not hasattr(mapping, "keys") or not hasattr(mapping, "__getitem__") or isinstance(mapping, (list, tuple)):
            msg = "mappingproxy() argument must be a mapping, not " + type(mapping).__name__
            raise TypeError(msg)
        self._mappingproxy_mapping = mapping

    def __getitem__(self, key: object) -> object:
        result = self._mappingproxy_mapping[key]
        return result

    def __contains__(self, key: object) -> bool:
        result = key in self._mappingproxy_mapping
        return result

    def __iter__(self) -> object:
        result = iter(self._mappingproxy_mapping)
        return result

    def __reversed__(self) -> object:
        result = reversed(self._mappingproxy_mapping)
        return result

    def __len__(self) -> int:
        result = len(self._mappingproxy_mapping)
        return result

    def get(self, key: object, default: object = None) -> object:
        result = self._mappingproxy_mapping.get(key, default)
        return result

    def keys(self) -> object:
        result = self._mappingproxy_mapping.keys()
        return result

    def values(self) -> object:
        result = self._mappingproxy_mapping.values()
        return result

    def items(self) -> object:
        result = self._mappingproxy_mapping.items()
        return result

    def copy(self) -> object:
        result = self._mappingproxy_mapping.copy()
        return result

    def __eq__(self, other: object) -> bool:
        result = self._mappingproxy_mapping == other
        return result

    def __or__(self, other: object) -> object:
        result = dict(self._mappingproxy_mapping) | other
        return result

    def __ror__(self, other: object) -> object:
        result = other | dict(self._mappingproxy_mapping)
        return result

    def __repr__(self) -> str:
        text = "mappingproxy(" + repr(self._mappingproxy_mapping) + ")"
        return text

    def __str__(self) -> str:
        text = str(self._mappingproxy_mapping)
        return text


MappingProxyType.__name__ = "mappingproxy"
MappingProxyType.__qualname__ = "mappingproxy"
MappingProxyType.__module__ = "builtins"


class SimpleNamespace:
    """
        Object whose attributes are given as keyword arguments.
    """

    def __init__(self, mapping: object = None, **kwargs: object):
        if mapping is not None:
            for key, value in dict(mapping).items():
                setattr(self, key, value)
        for key, value in kwargs.items():
            setattr(self, key, value)

    def __repr__(self) -> str:
        parts = [f"{key}={value!r}" for key, value in vars(self).items()]
        name = "namespace" if type(self) is SimpleNamespace else type(self).__name__
        text = f"{name}({', '.join(parts)})"
        return text

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, SimpleNamespace):
            return NotImplemented
        result = vars(self) == vars(other)
        return result


SimpleNamespace.__module__ = "types"


def _type_repr(obj: object) -> str:
    """
        Formats an object the way typing does inside generic aliases.

        :param obj: A class, alias or other object.

        :returns: The text.
    """
    if obj is Ellipsis:
        return "..."
    if isinstance(obj, type):
        module = getattr(obj, "__module__", "builtins")
        if module == "builtins":
            result = obj.__qualname__
            return result
        result = f"{module}.{obj.__qualname__}"
        return result
    if obj is None or obj is NoneType:
        return "None"
    result = _qualified_repr(obj=obj)
    return result


def _qualified_repr(obj: object) -> str:
    """
        The rest of CPython's _Py_typing_type_repr: an alias (it has
        __origin__ and __args__) is shown by its repr, and anything else
        with __qualname__ and __module__ (a type alias, a function) as
        module.qualname.

        :param obj: The object.

        :returns: The text.
    """
    if hasattr(obj, "__origin__") and hasattr(obj, "__args__"):
        result = repr(obj)
        return result
    qualname = getattr(obj, "__qualname__", None)
    module = getattr(obj, "__module__", None)
    if not isinstance(qualname, str) or module is None:
        result = repr(obj)
        return result
    if module == "builtins":
        return qualname
    result = f"{module}.{qualname}"
    return result


class GenericAlias:
    """
        The result of subscripting a builtin class, such as list[int].
    """

    def __init__(self, origin: type, args: object):
        if not isinstance(args, tuple):
            args = (args,)
        self.__origin__ = origin
        self.__args__ = args
        self.__parameters__ = _parameters(args=args)
        self.__unpacked__ = False

    def __iter__(self) -> object:
        # *alias (PEP 646): the alias unpacked, as in tuple[int, *tuple[str, ...]].
        unpacked = GenericAlias(self.__origin__, self.__args__)
        unpacked.__unpacked__ = True
        yield unpacked

    @property
    def __typing_unpacked_tuple_args__(self) -> object:
        if self.__unpacked__ and self.__origin__ is tuple:
            return self.__args__
        return None

    def __call__(self, *args: object, **kwargs: object) -> object:
        result = self.__origin__(*args, **kwargs)
        return result

    def __mro_entries__(self, bases: tuple) -> tuple:
        result = (self.__origin__,)
        return result

    def __getitem__(self, args: object) -> "GenericAlias":
        values = _check_subst(alias=self, item=args)
        new_args = tuple(_substitute(arg=a, params=self.__parameters__, values=values) for a in self.__args__)
        result = GenericAlias(self.__origin__, new_args)
        return result

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, GenericAlias):
            return NotImplemented
        result = (self.__origin__ is other.__origin__ and self.__args__ == other.__args__
                  and self.__unpacked__ == other.__unpacked__)
        return result

    def __hash__(self) -> int:
        result = hash((self.__origin__, self.__args__, self.__unpacked__))
        return result

    def __or__(self, other: object) -> object:
        if not _unionable(obj=other):
            return NotImplemented
        result = _union_of(args=(self, other))
        return result

    def __ror__(self, other: object) -> object:
        if not _unionable(obj=other):
            return NotImplemented
        result = _union_of(args=(other, self))
        return result

    def __repr__(self) -> str:
        if len(self.__args__) == 0:
            inner = "()"
        else:
            inner = ", ".join(_type_repr(obj=a) for a in self.__args__)
        star = "*" if self.__unpacked__ else ""
        text = f"{star}{_type_repr(obj=self.__origin__)}[{inner}]"
        return text


GenericAlias.__module__ = "types"


def _unionable(obj: object) -> bool:
    """
        Whether `|` makes a union of obj with a type, as CPython's
        is_unionable: None, a class, a GenericAlias or a union.

        :param obj: The operand.

        :returns: True when it is.
    """
    if obj is None or isinstance(obj, type):
        return True
    kind = type(obj)
    result = kind is GenericAlias or kind is Union or kind is sentinel or kind.__name__ == "TypeAliasType"
    return result


def _union_or(a: object, b: object) -> object:
    """
        a | b for operands that define no __or__ of their own (sentinels).

        :param a: The left operand.
        :param b: The right operand.

        :returns: The union, or NotImplemented.
    """
    if not _unionable(obj=a) or not _unionable(obj=b):
        return NotImplemented
    result = _union_of(args=(a, b))
    return result


def _union_member(arg: object) -> object:
    """
        One argument of typing.Union[...]: None is NoneType and a string is
        a forward reference, as in CPython.

        :param arg: The argument.

        :returns: The member.
    """
    if arg is None:
        return NoneType
    if isinstance(arg, str):
        import typing
        result = typing.ForwardRef(arg)
        return result
    return arg


def _union_of(args: tuple) -> object:
    """
        The union of args, as CPython's unionbuilder: members of nested
        unions are taken in, None becomes NoneType, repeats are dropped and
        one remaining member is returned itself.

        :param args: The members, in order.

        :returns: A Union, or the single member.
    """
    members = []
    seen = set()
    unhashable = []
    for arg in args:
        inner = arg.__args__ if type(arg) is Union else (arg,)
        for m in inner:
            if m is None:
                m = NoneType
            try:
                if m in seen:
                    continue
                seen.add(m)
            except TypeError:
                if m in unhashable:
                    continue
                unhashable.append(m)
            members.append(m)
    if len(members) == 1:
        result = members[0]
        return result
    obj = object.__new__(Union)
    object.__setattr__(obj, "__args__", tuple(members))
    object.__setattr__(obj, "_hashable", frozenset(seen))
    object.__setattr__(obj, "_unhashable", unhashable)
    object.__setattr__(obj, "_params", None)
    return obj


def _parameters(args: tuple) -> tuple:
    """
        The type variables of a union's members, first use first, as
        CPython's _Py_make_parameters.

        :param args: The members.

        :returns: The type variables.
    """
    params = []
    for a in args:
        if isinstance(a, type):
            continue
        if hasattr(type(a), "__typing_subst__"):
            found = (a,)
        else:
            found = getattr(a, "__parameters__", ())
            if not isinstance(found, tuple):
                found = ()
        for p in found:
            if not any(p is q for q in params):
                params.append(p)
    result = tuple(params)
    return result


class Union:
    """
        Represent a union type

        E.g. for int | str
    """

    def __new__(cls: type, *args: object, **kwargs: object) -> object:
        raise TypeError("cannot create 'typing.Union' instances")

    def __init_subclass__(cls, **kwargs: object) -> None:
        raise TypeError("type 'typing.Union' is not an acceptable base type")

    def __class_getitem__(cls, parameters: object) -> object:
        if not isinstance(parameters, tuple):
            parameters = (parameters,)
        if len(parameters) == 0:
            raise TypeError("Cannot take a Union of no types.")
        result = _union_of(args=tuple(_union_member(arg=p) for p in parameters))
        return result

    @property
    def __origin__(self) -> type:
        return Union

    @property
    def __name__(self) -> str:
        return "Union"

    @property
    def __qualname__(self) -> str:
        return "Union"

    @property
    def __parameters__(self) -> tuple:
        params = self._params
        if params is None:
            params = _parameters(args=self.__args__)
            object.__setattr__(self, "_params", params)
        return params

    def __setattr__(self, name: str, value: object) -> None:
        msg = "'typing.Union' object has no attribute '" + name + "' and no __dict__ for setting new attributes"
        raise AttributeError(msg)

    def __or__(self, other: object) -> object:
        if not _unionable(obj=other):
            return NotImplemented
        result = _union_of(args=(self, other))
        return result

    def __ror__(self, other: object) -> object:
        if not _unionable(obj=other):
            return NotImplemented
        result = _union_of(args=(other, self))
        return result

    def __eq__(self, other: object) -> bool:
        if type(other) is not Union:
            return NotImplemented
        if self._hashable != other._hashable or len(self._unhashable) != len(other._unhashable):
            return False
        for m in self._unhashable:
            if m not in other._unhashable:
                return False
        return True

    def __hash__(self) -> int:
        for m in self._unhashable:
            hash(m)
        result = hash(self._hashable)
        return result

    def __getitem__(self, item: object) -> object:
        params = self.__parameters__
        values = _check_subst(alias=self, item=item)
        new_args = []
        for a in self.__args__:
            new_args.append(_substitute(arg=a, params=params, values=values))
        result = new_args[0]
        for a in new_args[1:]:
            result = result | a
        return result

    def __mro_entries__(self, bases: tuple) -> tuple:
        msg = "Cannot subclass " + repr(self)
        raise TypeError(msg)

    def __reduce__(self) -> tuple:
        import functools
        import operator
        result = (functools.reduce, (operator.or_, self.__args__))
        return result

    def __repr__(self) -> str:
        parts = []
        for a in self.__args__:
            if a is NoneType:
                parts.append("None")
            else:
                parts.append(_type_repr(obj=a))
        text = " | ".join(parts)
        return text


Union.__module__ = "typing"
Union.__doc__ = "Represent a union type\n\nE.g. for int | str"
UnionType = Union


def _check_subst(alias: object, item: object) -> tuple:
    """
        The values for subscripting a generic alias or union, checked
        against its type variables.

        :param alias: The alias.
        :param item: The subscript.

        :returns: One value per type variable.
        :raises: TypeError
    """
    params = alias.__parameters__
    if len(params) == 0:
        msg = repr(alias) + " is not a generic class"
        raise TypeError(msg)
    if not isinstance(item, tuple):
        item = (item,)
    if len(item) != len(params):
        many = len(item) > len(params)
        word = "many" if many else "few"
        expected = str(len(params)) if many else "at least " + str(len(params))
        msg = f"Too {word} arguments for {alias!r}; actual {len(item)}, expected {expected}"
        raise TypeError(msg)
    return item


def _substitute(arg: object, params: tuple, values: tuple) -> object:
    """
        One member of a generic union with its type variables replaced.

        :param arg: The member.
        :param params: The union's type variables.
        :param values: What each one becomes.

        :returns: The new member.
    """
    for i in range(len(params)):
        if arg is params[i]:
            result = values[i]
            return result
    if isinstance(arg, type):
        return arg
    inner = getattr(arg, "__parameters__", ())
    if not isinstance(inner, tuple) or len(inner) == 0:
        return arg
    picked = []
    for p in inner:
        value = p
        for i in range(len(params)):
            if p is params[i]:
                value = values[i]
        picked.append(value)
    key = picked[0] if len(picked) == 1 else tuple(picked)
    result = arg[key]
    return result
