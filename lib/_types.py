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
           "WrapperDescriptorType"]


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
FrameType = _no_instances(name="frame")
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
    result = repr(obj)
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
        self.__parameters__ = ()

    def __call__(self, *args: object, **kwargs: object) -> object:
        result = self.__origin__(*args, **kwargs)
        return result

    def __mro_entries__(self, bases: tuple) -> tuple:
        result = (self.__origin__,)
        return result

    def __getitem__(self, args: object) -> "GenericAlias":
        result = GenericAlias(self.__origin__, args)
        return result

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, GenericAlias):
            return NotImplemented
        result = self.__origin__ is other.__origin__ and self.__args__ == other.__args__
        return result

    def __hash__(self) -> int:
        result = hash((self.__origin__, self.__args__))
        return result

    def __or__(self, other: object) -> object:
        import typing
        result = typing.Union[self, other]
        return result

    def __repr__(self) -> str:
        if len(self.__args__) == 0:
            inner = "()"
        else:
            inner = ", ".join(_type_repr(obj=a) for a in self.__args__)
        text = f"{_type_repr(obj=self.__origin__)}[{inner}]"
        return text


GenericAlias.__module__ = "types"


def __getattr__(name: str) -> object:
    """
        UnionType, the type of int | str, made on first use: building a union
        imports typing, which imports this module.

        :param name: The attribute.

        :returns: Its value.
        :raises: AttributeError
    """
    if name == "UnionType":
        result = type(int | str)
        return result
    msg = "module '_types' has no attribute '" + name + "'"
    raise AttributeError(msg)
