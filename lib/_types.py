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

def _cell_maker() -> object:
    """
        A closure cell, to name the cell type as CPython's types.py does.

        :returns: The cell of a nested function's free variable.
    """
    value = None

    def inner() -> object:
        """
            Reads the free variable.

            :returns: Its value.
        """
        result = value
        return result

    closure = inner.__closure__
    cell = closure[0]
    return cell


CellType = type(_cell_maker())
import sys as _sys
FrameType = type(_sys._getframe())
del _sys
from _framelocals import FrameLocalsProxy as FrameLocalsProxyType


def _traceback_type() -> type:
    """
        The type of traceback objects, taken from a caught exception.

        :returns: The class.
    """
    tb_type = type(None)
    try:
        raise TypeError
    except TypeError as exc:
        tb_type = type(exc.__traceback__)
    return tb_type


TracebackType = _traceback_type()
WrapperDescriptorType = _no_instances(name="wrapper_descriptor")
MethodWrapperType = _no_instances(name="method-wrapper")
MethodDescriptorType = _no_instances(name="method_descriptor")
ClassMethodDescriptorType = _no_instances(name="classmethod_descriptor")
# The runtime's type.__dict__ descriptors (inspect.getattr_static checks
# type.__dict__["__dict__"] is one).
GetSetDescriptorType = type(type.__dict__["__dict__"])
MemberDescriptorType = type(FunctionType.__globals__)
CapsuleType = _no_instances(name="PyCapsule")


def _capsule_repr(self: object) -> str:
    """
        CPython's capsule repr.

        :returns: The text.
    """
    name = object.__getattribute__(self, "_capsule_name")
    text = '<capsule object "' + name + '" at ' + hex(id(self)) + ">"
    return text


CapsuleType.__repr__ = _capsule_repr


def _capsule(name: str) -> object:
    """
        A capsule standing for a C API that loup-python's modules do not
        have (_datetime.datetime_CAPI and the like).

        :param name: The capsule's name.

        :returns: The capsule.
    """
    result = object.__new__(CapsuleType)
    object.__setattr__(result, "_capsule_name", name)
    return result


# A class's __dict__ is one (the runtime's mappingproxy type).
MappingProxyType = type(type.__dict__)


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

    def __reduce__(self) -> tuple:
        """
            CPython's namespace_reduce: (cls, (), __dict__).

            :returns: The reduce tuple.
        """
        result = (type(self), (), vars(self))
        return result

    def __replace__(self, *args: object, **changes: object) -> object:
        """
            copy.replace(): a namespace of the same type with some
            attributes changed.

            :param changes: The new values.

            :returns: The new namespace.
            :raises: TypeError
        """
        if len(args) > 0:
            raise TypeError("__replace__() takes no positional arguments")
        result = type(self)()
        vars(result).update(vars(self))
        vars(result).update(changes)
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


# The attributes CPython's GenericAlias does not take from its origin
# (attr_exceptions in Objects/genericaliasobject.c).
_GA_OWN_ATTRS = frozenset(["__class__", "__bases__", "__origin__", "__args__", "__unpacked__", "__parameters__",
                           "__typing_unpacked_tuple_args__", "__mro_entries__", "__reduce_ex__", "__reduce__",
                           "__copy__", "__deepcopy__"])


class GenericAlias:
    """
        The result of subscripting a builtin class, such as list[int].
    """

    def __new__(cls: type, *args: object, **kwargs: object) -> "GenericAlias":
        # CPython's ga_new: made in __new__ (there is no __init__), so a
        # subclass's __new__ (collections.abc's _CallableGenericAlias) can
        # pass other arguments up.
        if len(kwargs) > 0:
            raise TypeError("GenericAlias() takes no keyword arguments")
        if len(args) != 2:
            msg = f"GenericAlias expected 2 arguments, got {len(args)}"
            raise TypeError(msg)
        origin, arguments = args
        if not isinstance(arguments, tuple):
            arguments = (arguments,)
        self = object.__new__(cls)
        self.__origin__ = origin
        self.__args__ = arguments
        self.__parameters__ = _parameters(args=arguments)
        self.__unpacked__ = False
        return self

    def __getattr__(self, name: str) -> object:
        # CPython's ga_getattro: other attributes are the origin's
        # (list[int].__name__, list[int].append).
        if name in _GA_OWN_ATTRS:
            msg = f"'types.GenericAlias' object has no attribute '{name}'"
            raise AttributeError(msg)
        result = getattr(self.__origin__, name)
        return result

    def __reduce__(self) -> tuple:
        if self.__unpacked__:
            plain = GenericAlias(self.__origin__, self.__args__)
            result = (next, (iter(plain),))
            return result
        result = (type(self), (self.__origin__, self.__args__))
        return result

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

    def __getitem__(self, item: object) -> "GenericAlias":
        new_args = _subs_parameters(alias=self, args=self.__args__, parameters=self.__parameters__, item=item)
        result = GenericAlias(self.__origin__, new_args)
        result.__unpacked__ = self.__unpacked__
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


def _parameters(args: object) -> tuple:
    """
        The type variables of a generic alias's or union's arguments, first
        use first: CPython's _Py_make_parameters
        (Objects/genericaliasobject.c). A type variable is anything whose
        type has __typing_subst__; other arguments add their own
        __parameters__, and a list or tuple argument (Callable's [T, S])
        is searched in turn.

        :param args: The arguments (a tuple or a list).

        :returns: The type variables.
    """
    params = []
    for a in tuple(args):
        if isinstance(a, type):
            # Not the __parameters__ descriptor of a bare class (Generic's).
            continue
        if hasattr(a, "__typing_subst__"):
            _add_param(params=params, param=a)
            continue
        found = getattr(a, "__parameters__", None)
        if found is None and isinstance(a, (tuple, list)):
            found = _parameters(args=a)
        if isinstance(found, tuple):
            for p in found:
                _add_param(params=params, param=p)
    result = tuple(params)
    return result


def _add_param(params: list, param: object) -> None:
    """
        Adds a type variable to a list unless it is there (by identity).

        :param params: The type variables so far.
        :param param: The one to add.
    """
    for p in params:
        if p is param:
            return
    params.append(param)
    return


def _param_index(params: tuple, param: object) -> int:
    """
        Where a type variable is in a tuple of them, by identity.

        :param params: The type variables.
        :param param: The one to find.

        :returns: Its index, or -1.
    """
    for i in range(len(params)):
        if params[i] is param:
            return i
    return -1


def _unpacked_tuple_args(arg: object) -> object:
    """
        The arguments of an unpacked tuple alias (*tuple[int, str]), or
        None: CPython's _unpacked_tuple_args.

        :param arg: A subscript item.

        :returns: Its __typing_unpacked_tuple_args__, or None.
    """
    if isinstance(arg, GenericAlias) and arg.__unpacked__ and arg.__origin__ is tuple:
        return arg.__args__
    result = getattr(arg, "__typing_unpacked_tuple_args__", None)
    return result


def _unpack_args(item: object) -> tuple:
    """
        A subscript's items with each unpacked tuple of known length
        (*tuple[int, str], but not *tuple[int, ...]) replaced by its
        arguments: CPython's _unpack_args.

        :param item: The subscript (a tuple, or one item).

        :returns: The items.
    """
    items = item if isinstance(item, tuple) else (item,)
    new_args = []
    for it in items:
        if not isinstance(it, type):
            sub = _unpacked_tuple_args(arg=it)
            if isinstance(sub, tuple) and not (len(sub) > 0 and sub[-1] is Ellipsis):
                new_args.extend(sub)
                continue
        new_args.append(it)
    result = tuple(new_args)
    return result


def _is_unpacked_typevartuple(arg: object) -> bool:
    """
        Whether an argument is *Ts (Unpack[Ts]): CPython's
        _is_unpacked_typevartuple.

        :param arg: An alias argument.

        :returns: True when it is.
    """
    if isinstance(arg, type):
        return False
    flag = getattr(arg, "__typing_is_unpacked_typevartuple__", False)
    result = bool(flag)
    return result


def _subs_tvars(obj: object, params: tuple, argitems: tuple) -> object:
    """
        An argument that is itself generic, with the alias's type variables
        substituted in it (obj[...]): CPython's subs_tvars. A TypeVarTuple's
        tuple of values is spliced in.

        :param obj: The argument.
        :param params: The alias's type variables.
        :param argitems: Their values.

        :returns: The substituted argument, or obj itself.
    """
    subparams = getattr(obj, "__parameters__", None)
    if not isinstance(subparams, tuple) or len(subparams) == 0:
        return obj
    subargs = []
    for arg in subparams:
        iparam = _param_index(params=params, param=arg)
        if iparam >= 0:
            param = params[iparam]
            arg = argitems[iparam]
            if hasattr(type(param), "__iter__") and isinstance(arg, tuple):
                subargs.extend(arg)
                continue
        subargs.append(arg)
    result = obj[tuple(subargs)]
    return result


def _subs_parameters(alias: object, args: object, parameters: tuple, item: object) -> tuple:
    """
        A generic alias's or union's arguments with its type variables
        replaced by a subscript's values: CPython's _Py_subs_parameters.
        Each type variable's __typing_prepare_subst__ first adjusts the
        values (defaults, a TypeVarTuple's share), then each argument is
        substituted through its __typing_subst__ or its own subscript.

        :param alias: The alias being subscripted (for messages).
        :param args: Its arguments (a tuple or a list).
        :param parameters: Its type variables.
        :param item: The subscript.

        :returns: The new arguments.
        :raises: TypeError
    """
    nparams = len(parameters)
    if nparams == 0:
        msg = repr(alias) + " is not a generic class"
        raise TypeError(msg)
    item = _unpack_args(item=item)
    for param in parameters:
        prepare = getattr(param, "__typing_prepare_subst__", None)
        if prepare is not None:
            if isinstance(item, tuple):
                item = prepare(alias, item)
            else:
                item = prepare(alias, (item,))
    argitems = item if isinstance(item, tuple) else (item,)
    nitems = len(argitems)
    if nitems != nparams:
        word = "many" if nitems > nparams else "few"
        msg = f"Too {word} arguments for {alias!r}; actual {nitems}, expected {nparams}"
        raise TypeError(msg)
    new_args = []
    for arg in tuple(args):
        if isinstance(arg, type):
            new_args.append(arg)
            continue
        if isinstance(arg, (tuple, list)):
            sub = _subs_parameters(alias=alias, args=arg, parameters=parameters, item=item)
            if isinstance(arg, list):
                sub = list(sub)
            new_args.append(sub)
            continue
        unpack = _is_unpacked_typevartuple(arg=arg)
        subst = getattr(arg, "__typing_subst__", None)
        if subst is not None:
            iparam = _param_index(params=parameters, param=arg)
            if iparam < 0:
                # The argument gained __typing_subst__ after __parameters__
                # was computed (gh-155752).
                msg = f"argument {arg!r} with __typing_subst__ was not found in __parameters__"
                raise TypeError(msg)
            substituted = subst(argitems[iparam])
        else:
            substituted = _subs_tvars(obj=arg, params=parameters, argitems=argitems)
        if unpack:
            new_args.extend(substituted)
        else:
            new_args.append(substituted)
    result = tuple(new_args)
    return result


class Union:
    """
        Represent a union type

        E.g. for int | str
    """

    # Not iterable, although it has __getitem__ (CPython's Union has no
    # sequence protocol).
    __iter__ = None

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
        new_args = _subs_parameters(alias=self, args=self.__args__, parameters=self.__parameters__, item=item)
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


def _class_annotations(cls: type, forwardref: bool = True) -> dict:
    """
        A class's own annotations (PEP 649), as dataclasses and typing read
        them: __annotations__ evaluated (the VALUE format), or with
        forwardref set the FORWARDREF format when a name is not defined yet.

        :param cls: The class.
        :param forwardref: Whether an undefined name gives a ForwardRef
            rather than NameError.

        :returns: Its annotations; {} for a builtin type.
    """
    getter = type.__dict__["__annotations__"]
    try:
        annotations = getter.__get__(cls)
    except AttributeError:
        annotations = {}
    except NameError:
        if forwardref is not True:
            raise
        import annotationlib
        annotations = annotationlib.get_annotations(cls, format=annotationlib.Format.FORWARDREF)
    return annotations
