"""
    Names for built-in types, following CPython 3.15's types module where
    loup-python can express them. The types come from _types, as in CPython.
"""

from _types import *
from _types import _type_repr

__all__ = ["AsyncGeneratorType", "BuiltinFunctionType", "BuiltinMethodType", "CapsuleType",
           "CellType", "ClassMethodDescriptorType", "CodeType", "CoroutineType",
           "EllipsisType", "FrameLocalsProxyType", "FrameType", "FunctionType",
           "GeneratorType", "GenericAlias", "GetSetDescriptorType", "LambdaType",
           "LazyImportType", "MappingProxyType", "MemberDescriptorType",
           "MethodDescriptorType", "MethodType", "MethodWrapperType", "ModuleType",
           "NoneType", "NotImplementedType", "SimpleNamespace", "TracebackType",
           "UnionType", "WrapperDescriptorType", "coroutine", "new_class"]

# CPython's co_flags bits that coroutine() reads and sets.
_CO_GENERATOR = 0x20
_CO_COROUTINE = 0x80
_CO_ITERABLE_COROUTINE = 0x100


def coroutine(func: object) -> object:
    """
        Makes the generators of a generator function awaitable, as CPython's
        types.coroutine does: it flags the function's code
        CO_ITERABLE_COROUTINE. Other callables are returned unchanged.

        :param func: The generator function.

        :returns: The same function.
        :raises: TypeError
    """
    if not callable(func):
        raise TypeError("types.coroutine() expects a callable")
    if type(func) is FunctionType:
        co = func.__code__
        flags = co.co_flags
        if flags & (_CO_COROUTINE | _CO_ITERABLE_COROUTINE) != 0:
            return func
        if flags & _CO_GENERATOR != 0:
            func.__code__ = co.replace(co_flags=flags | _CO_ITERABLE_COROUTINE)
    return func


def new_class(name: str, bases: tuple = (), kwds: object = None, exec_body: object = None) -> type:
    """
        Creates a class dynamically.

        :param name: Class name.
        :param bases: Base classes.
        :param kwds: Ignored class keywords (metaclasses are not supported).
        :param exec_body: Callable that fills the namespace dict.

        :returns: The new class.
    """
    namespace = {}
    if exec_body is not None:
        exec_body(namespace)
    result = type(name, tuple(bases), namespace)
    return result


def __getattr__(name: str) -> object:
    """
        UnionType, from _types on first use (see _types.__getattr__).

        :param name: The attribute.

        :returns: Its value.
        :raises: AttributeError
    """
    if name == "UnionType":
        import _types
        result = _types.UnionType
        return result
    msg = "module 'types' has no attribute '" + name + "'"
    raise AttributeError(msg)
