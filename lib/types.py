"""
    Names for built-in types, following CPython 3.12's types module where
    loup-python can express them.
"""

__all__ = ["FunctionType", "LambdaType", "MethodType", "BuiltinFunctionType",
           "ModuleType", "GeneratorType", "SimpleNamespace", "GenericAlias",
           "NoneType", "NotImplementedType", "EllipsisType", "MappingProxyType",
           "LazyImportType", "new_class"]


def _function() -> None:
    return


class _Holder:
    def method(self) -> None:
        return


def _generator():
    yield 1


FunctionType = type(_function)
LambdaType = FunctionType
MethodType = type(_Holder().method)
BuiltinFunctionType = type(len)
BuiltinMethodType = BuiltinFunctionType
ModuleType = type(__import__("sys"))
GeneratorType = type(_generator())
NoneType = type(None)
NotImplementedType = type(NotImplemented)
EllipsisType = type(Ellipsis)
MappingProxyType = dict

# The type of a PEP 810 lazy import's placeholder; reading it through
# globals() does not resolve it.
lazy import sys as _lazy_probe
LazyImportType = type(globals()["_lazy_probe"])
del _lazy_probe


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
        text = f"{type(self).__name__}({', '.join(parts)})"
        return text

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, SimpleNamespace):
            return NotImplemented
        result = vars(self) == vars(other)
        return result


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
