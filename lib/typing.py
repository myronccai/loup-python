"""
    Runtime support for type hints, following CPython 3.15's typing module.

    Type checking is not performed; the objects here exist so annotated code
    runs and so introspection (get_origin, get_args, reprs) behaves like
    CPython for common cases.
"""

import collections
import collections.abc
from types import GenericAlias as _BuiltinGenericAlias
from _types import Union
from _typing import (
    _idfunc,
    TypeVar,
    ParamSpec,
    TypeVarTuple,
    ParamSpecArgs,
    ParamSpecKwargs,
    TypeAliasType,
    Generic,
    NoDefault,
)

TYPE_CHECKING = False


def _type_repr(obj: object) -> str:
    """
        Formats an object the way typing reprs show type arguments.

        :param obj: A class, alias or other object.

        :returns: The text.
    """
    if obj is Ellipsis:
        return "..."
    if obj is None or obj is type(None):
        return "None"
    if isinstance(obj, (list, tuple)):
        inner = ", ".join(_type_repr(obj=a) for a in obj)
        text = f"[{inner}]"
        return text
    if isinstance(obj, type):
        module = getattr(obj, "__module__", "builtins")
        if module == "builtins":
            result = obj.__qualname__
            return result
        result = f"{module}.{obj.__qualname__}"
        return result
    import _types
    result = _types._qualified_repr(obj=obj)
    return result


def _as_tuple(params: object) -> tuple:
    if isinstance(params, tuple):
        return params
    result = (params,)
    return result


class _Final:
    """
        Base for typing objects that cannot be subclassed.
    """

    def __init_subclass__(cls, _root: bool = False, **kwargs: object) -> None:
        super().__init_subclass__(**kwargs)
        return


class _SpecialForm(_Final):
    """
        Any, Union, Optional, ClassVar and friends.
    """

    def __init__(self, name: str, getitem: object = None, doc: str = ""):
        self._name = name
        self._getitem = getitem
        self.__doc__ = doc

    def __repr__(self) -> str:
        text = f"typing.{self._name}"
        return text

    def __getitem__(self, parameters: object) -> object:
        if self._getitem is None:
            err_msg = f"{self} is not subscriptable"
            raise TypeError(err_msg)
        result = self._getitem(self, parameters)
        return result

    def __call__(self, *args: object, **kwds: object) -> object:
        err_msg = f"Cannot instantiate {self!r}"
        raise TypeError(err_msg)

    def __or__(self, other: object) -> object:
        result = Union[self, other]
        return result

    def __ror__(self, other: object) -> object:
        result = Union[other, self]
        return result

    def __mro_entries__(self, bases: tuple) -> tuple:
        err_msg = f"Cannot subclass {self!r}"
        raise TypeError(err_msg)

    def __reduce__(self) -> str:
        return self._name


class _GenericAlias(_Final):
    """
        A subscripted typing object such as List[int] or Union[int, str].
    """

    def __init__(self, origin: object, args: object, name: object = None, special_repr: object = None):
        self.__origin__ = origin
        self.__args__ = _as_tuple(params=args)
        self.__parameters__ = tuple(a for a in self.__args__ if isinstance(a, (TypeVar, ParamSpec)))
        self._name = name
        self._special_repr = special_repr

    def __repr__(self) -> str:
        if self._special_repr is not None:
            result = self._special_repr(self)
            return result
        if self._name is not None:
            head = f"typing.{self._name}"
        else:
            head = _type_repr(obj=self.__origin__)
        if len(self.__args__) == 0:
            inner = "()"
        else:
            inner = ", ".join(_type_repr(obj=a) for a in self.__args__)
        text = f"{head}[{inner}]"
        return text

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, _GenericAlias):
            return NotImplemented
        result = self.__origin__ == other.__origin__ and self.__args__ == other.__args__
        return result

    def __hash__(self) -> int:
        result = hash((self.__origin__, self.__args__))
        return result

    def __call__(self, *args: object, **kwargs: object) -> object:
        if isinstance(self.__origin__, _SpecialForm):
            err_msg = f"Cannot instantiate {self!r}"
            raise TypeError(err_msg)
        result = self.__origin__(*args, **kwargs)
        try:
            result.__orig_class__ = self
        except Exception:
            pass
        return result

    def __getitem__(self, params: object) -> "_GenericAlias":
        params = _as_tuple(params=params)
        substitution = dict(zip(self.__parameters__, params))
        new_args = tuple(substitution.get(a, a) if isinstance(a, (TypeVar, ParamSpec)) else a for a in self.__args__)
        result = _GenericAlias(origin=self.__origin__, args=new_args, name=self._name, special_repr=self._special_repr)
        return result

    def __mro_entries__(self, bases: tuple) -> tuple:
        origin = self.__origin__
        if isinstance(origin, _SpecialForm):
            err_msg = f"Cannot subclass {self!r}"
            raise TypeError(err_msg)
        if origin is Generic:
            # As CPython: Generic[...] adds no base when Protocol or another
            # generic alias follows it.
            if Protocol in bases:
                return ()
            i = 0
            while i < len(bases) and bases[i] is not self:
                i += 1
            for base in bases[i + 1:]:
                if isinstance(base, _GenericAlias) and base is not self:
                    return ()
        result = (origin,)
        return result

    def __or__(self, other: object) -> object:
        result = Union[self, other]
        return result

    def __ror__(self, other: object) -> object:
        result = Union[other, self]
        return result

    def __getattr__(self, attr: str) -> object:
        if attr.startswith("__") and attr.endswith("__"):
            raise AttributeError(attr)
        result = getattr(self.__origin__, attr)
        return result

    def __instancecheck__(self, obj: object) -> bool:
        raise TypeError("Subscripted generics cannot be used with class and instance checks")


class _SpecialGenericAlias(_Final):
    """
        Unsubscripted aliases of builtin and abstract classes: typing.List etc.
    """

    def __init__(self, origin: type, nparams: int, name: str):
        self.__origin__ = origin
        self._nparams = nparams
        self._name = name

    def __repr__(self) -> str:
        text = f"typing.{self._name}"
        return text

    def __getitem__(self, params: object) -> _GenericAlias:
        params = _as_tuple(params=params)
        result = _GenericAlias(origin=self.__origin__, args=params, name=self._name)
        return result

    def __call__(self, *args: object, **kwargs: object) -> object:
        result = self.__origin__(*args, **kwargs)
        return result

    def __mro_entries__(self, bases: tuple) -> tuple:
        result = (self.__origin__,)
        return result

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, _SpecialGenericAlias):
            return NotImplemented
        result = self.__origin__ is other.__origin__
        return result

    def __hash__(self) -> int:
        result = hash(self.__origin__)
        return result

    def __or__(self, other: object) -> object:
        result = Union[self, other]
        return result

    def __getattr__(self, attr: str) -> object:
        if attr.startswith("__") and attr.endswith("__"):
            raise AttributeError(attr)
        result = getattr(self.__origin__, attr)
        return result


class _CallableAlias(_SpecialGenericAlias):
    def __getitem__(self, params: object) -> _GenericAlias:
        if not isinstance(params, tuple) or len(params) != 2:
            raise TypeError("Callable must be used as Callable[[arg, ...], result].")
        arg_types, result_type = params
        if isinstance(arg_types, list):
            args = tuple(arg_types) + (result_type,)
        else:
            args = (arg_types, result_type)

        def callable_repr(alias: _GenericAlias) -> str:
            if isinstance(arg_types, list):
                head = "[" + ", ".join(_type_repr(obj=a) for a in arg_types) + "]"
            else:
                head = _type_repr(obj=arg_types)
            text = f"typing.Callable[{head}, {_type_repr(obj=result_type)}]"
            return text
        result = _GenericAlias(origin=self.__origin__, args=args, name="Callable", special_repr=callable_repr)
        return result


class _TupleAlias(_SpecialGenericAlias):
    def __getitem__(self, params: object) -> _GenericAlias:
        if params == ():
            result = _GenericAlias(origin=tuple, args=(), name="Tuple")
            return result
        params = _as_tuple(params=params)
        result = _GenericAlias(origin=tuple, args=params, name="Tuple")
        return result


def _any_getitem(self: _SpecialForm, parameters: object) -> None:
    err_msg = f"{self} is not subscriptable"
    raise TypeError(err_msg)


def _optional_getitem(self: _SpecialForm, parameters: object) -> object:
    result = Union[parameters, None]
    return result


def _single_getitem(self: _SpecialForm, parameters: object) -> _GenericAlias:
    result = _GenericAlias(origin=self, args=parameters, name=None,
                           special_repr=lambda alias: f"typing.{self._name}[{_type_repr(obj=alias.__args__[0])}]")
    return result


def _literal_repr(alias: _GenericAlias) -> str:
    inner = ", ".join(repr(a) for a in alias.__args__)
    text = f"typing.Literal[{inner}]"
    return text


def _literal_getitem(self: _SpecialForm, parameters: object) -> _GenericAlias:
    result = _GenericAlias(origin=self, args=parameters, special_repr=_literal_repr)
    return result


def _annotated_repr(alias: _GenericAlias) -> str:
    first = _type_repr(obj=alias.__origin__)
    rest = ", ".join(repr(a) for a in alias.__metadata__)
    text = f"typing.Annotated[{first}, {rest}]"
    return text


class _AnnotatedAlias(_GenericAlias):
    def __init__(self, origin: object, metadata: tuple):
        super().__init__(origin=origin, args=(origin,), special_repr=_annotated_repr)
        self.__metadata__ = metadata

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, _AnnotatedAlias):
            return NotImplemented
        result = self.__origin__ == other.__origin__ and self.__metadata__ == other.__metadata__
        return result

    def __hash__(self) -> int:
        result = hash((self.__origin__, self.__metadata__))
        return result


def _annotated_getitem(self: _SpecialForm, parameters: object) -> object:
    if not isinstance(parameters, tuple) or len(parameters) < 2:
        raise TypeError("Annotated[...] should be used with at least two arguments (a type and an annotation).")
    result = _AnnotatedAlias(origin=parameters[0], metadata=tuple(parameters[1:]))
    return result


def _generic_form_getitem(self: _SpecialForm, parameters: object) -> _GenericAlias:
    result = _GenericAlias(origin=self, args=parameters)
    return result


Any = _SpecialForm(name="Any", getitem=_any_getitem, doc="Special type indicating an unconstrained type.")
NoReturn = _SpecialForm(name="NoReturn", getitem=_any_getitem)
Never = _SpecialForm(name="Never", getitem=_any_getitem)
Self = _SpecialForm(name="Self", getitem=_any_getitem)
LiteralString = _SpecialForm(name="LiteralString", getitem=_any_getitem)
TypeAlias = _SpecialForm(name="TypeAlias", getitem=_any_getitem)
ClassVar = _SpecialForm(name="ClassVar", getitem=_single_getitem)
Final = _SpecialForm(name="Final", getitem=_single_getitem)
Required = _SpecialForm(name="Required", getitem=_single_getitem)
NotRequired = _SpecialForm(name="NotRequired", getitem=_single_getitem)
TypeGuard = _SpecialForm(name="TypeGuard", getitem=_single_getitem)
Unpack = _SpecialForm(name="Unpack", getitem=_single_getitem)
Optional = _SpecialForm(name="Optional", getitem=_optional_getitem)
Literal = _SpecialForm(name="Literal", getitem=_literal_getitem)
Annotated = _SpecialForm(name="Annotated", getitem=_annotated_getitem)
Concatenate = _SpecialForm(name="Concatenate", getitem=_generic_form_getitem)


class ForwardRef(_Final):
    """
        A type named by a string, to be evaluated later (CPython's
        annotationlib.ForwardRef, which typing re-exports).
    """

    def __init__(self, arg: str, *, module: object = None, owner: object = None,
                 is_argument: bool = True, is_class: bool = False):
        if not isinstance(arg, str):
            err_msg = f"Forward reference must be a string -- got {arg!r}"
            raise TypeError(err_msg)
        self.__forward_arg__ = arg
        self.__forward_module__ = module
        self.__forward_is_argument__ = is_argument
        self.__forward_is_class__ = is_class
        self.__owner__ = owner

    def evaluate(self, *, globals: object = None, locals: object = None, type_params: object = None,
                 owner: object = None, format: object = None) -> object:
        """
            Evaluates the reference.

            :param globals: The namespace to evaluate in (default: the module's).
            :param locals: Extra names.

            :returns: The value the string names.
        """
        if globals is None and self.__forward_module__ is not None:
            import sys
            module = sys.modules.get(self.__forward_module__)
            globals = getattr(module, "__dict__", None)
        if globals is None:
            globals = {}
        result = eval(self.__forward_arg__, globals, locals)
        return result

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, ForwardRef):
            return NotImplemented
        result = self.__forward_arg__ == other.__forward_arg__ and self.__forward_module__ == other.__forward_module__
        return result

    def __hash__(self) -> int:
        result = hash((self.__forward_arg__, self.__forward_module__))
        return result

    def __or__(self, other: object) -> object:
        result = Union[self, other]
        return result

    def __ror__(self, other: object) -> object:
        result = Union[other, self]
        return result

    def __repr__(self) -> str:
        extra = "" if self.__forward_module__ is None else f", module={self.__forward_module__!r}"
        text = f"ForwardRef({self.__forward_arg__!r}{extra})"
        return text


ForwardRef.__module__ = "annotationlib"


AnyStr = TypeVar("AnyStr", bytes, str)
Text = str


# Generic is _typing's (as in CPython); its class hooks call these.

def _generic_class_getitem(cls: type, params: object) -> _GenericAlias:
    """
        cls[params] for a generic class, and Generic[...] or Protocol[...]
        itself, whose parameters must be distinct type variables.

        :param cls: The class.
        :param params: The subscript.

        :returns: The alias.
        :raises: TypeError
    """
    params = _as_tuple(params=params)
    if cls is Generic or cls is Protocol:
        if len(params) == 0:
            err_msg = f"Parameter list to {cls.__qualname__}[...] cannot be empty"
            raise TypeError(err_msg)
        for p in params:
            if not isinstance(p, (TypeVar, ParamSpec, TypeVarTuple)) and not _is_unpacked_typevartuple(p):
                err_msg = f"Parameters to {cls.__name__}[...] must all be type variables or parameter specification variables."
                raise TypeError(err_msg)
        if len(set(params)) != len(params):
            err_msg = f"Parameters to {cls.__name__}[...] must all be unique"
            raise TypeError(err_msg)
    else:
        for param in getattr(cls, "__parameters__", ()):
            prepare = getattr(param, "__typing_prepare_subst__", None)
            if prepare is not None:
                params = prepare(cls, params)
    result = _GenericAlias(origin=cls, args=params)
    return result


def _is_unpacked_typevartuple(x: object) -> bool:
    """
        Whether x is *Ts (Unpack[Ts]) for a TypeVarTuple Ts.

        :param x: The object.

        :returns: Whether it is.
    """
    if not isinstance(x, _GenericAlias) or x.__origin__ is not Unpack:
        return False
    result = len(x.__args__) == 1 and isinstance(x.__args__[0], TypeVarTuple)
    return result


def _generic_init_subclass(cls: type, *args: object, **kwargs: object) -> None:
    """
        Generic.__init_subclass__: sets the class's __parameters__ from the
        type variables of its generic bases (those of Generic[...] when it
        has one).

        :param cls: The new class.

        :raises: TypeError
    """
    super(Generic, cls).__init_subclass__(*args, **kwargs)
    orig_bases = cls.__dict__.get("__orig_bases__")
    if orig_bases is None:
        error = Generic in cls.__bases__ and cls.__name__ != "Protocol"
    else:
        error = Generic in orig_bases
    if error:
        raise TypeError("Cannot inherit from plain Generic")
    params = []
    gvars = None
    for base in orig_bases or ():
        if not isinstance(base, _GenericAlias):
            continue
        if base.__origin__ is Generic or base.__origin__ is Protocol:
            if gvars is not None:
                raise TypeError("Cannot inherit from Generic[...] multiple times.")
            gvars = base.__parameters__
        for a in base.__parameters__:
            if a not in params:
                params.append(a)
    if gvars is not None:
        missing = [p for p in params if p not in gvars]
        if len(missing) > 0:
            s_vars = ", ".join(str(t) for t in missing)
            s_args = ", ".join(str(g) for g in gvars)
            err_msg = f"Some type variables ({s_vars}) are not listed in Generic[{s_args}]"
            raise TypeError(err_msg)
        params = list(gvars)
    type.__setattr__(cls, "__parameters__", tuple(params))
    return


def _typevar_subst(self: TypeVar, arg: object) -> object:
    """
        TypeVar.__typing_subst__: what the type variable becomes.

        :param self: The type variable.
        :param arg: The argument.

        :returns: arg.
    """
    return arg


def _paramspec_subst(self: ParamSpec, arg: object) -> object:
    """
        ParamSpec.__typing_subst__: a list of types becomes a tuple.

        :param self: The parameter specification.
        :param arg: The argument.

        :returns: The value.
    """
    if isinstance(arg, list):
        result = tuple(arg)
        return result
    return arg


def _paramspec_prepare_subst(self: ParamSpec, alias: object, args: tuple) -> tuple:
    """
        ParamSpec.__typing_prepare_subst__: fills in the default, and takes
        Z[int, str] as Z[[int, str]] when the alias has only this parameter.

        :param self: The parameter specification.
        :param alias: The alias being subscripted.
        :param args: The arguments.

        :returns: The arguments to use.
        :raises: TypeError
    """
    params = alias.__parameters__
    i = params.index(self)
    if i == len(args) and self.has_default():
        args = (*args, self.__default__)
    if i >= len(args):
        err_msg = f"Too few arguments for {alias}"
        raise TypeError(err_msg)
    if len(params) == 1 and not isinstance(args[0], (tuple, list, ParamSpec)) and args[0] is not Ellipsis:
        args = (args,)
    return args


def _typevartuple_prepare_subst(self: TypeVarTuple, alias: object, args: tuple) -> tuple:
    """
        TypeVarTuple.__typing_prepare_subst__: the arguments that the
        TypeVarTuple takes are gathered into one tuple.

        :param self: The type variable tuple.
        :param alias: The alias being subscripted.
        :param args: The arguments.

        :returns: The arguments to use.
        :raises: TypeError
    """
    params = alias.__parameters__
    index = params.index(self)
    left = index
    right = len(params) - index - 1
    if left + right > len(args):
        err_msg = f"Too few arguments for {alias}; actual {len(args)}, expected at least {len(params) - 1}"
        raise TypeError(err_msg)
    result = (*args[:left], tuple(args[left:len(args) - right]), *args[len(args) - right:])
    return result


class Protocol(Generic):
    """
        Base class for protocol classes (structural checks are not performed).
    """

    __slots__ = ()
    _is_protocol = True

    def __init_subclass__(cls, *args: object, **kwargs: object) -> None:
        super().__init_subclass__(*args, **kwargs)
        if "_is_protocol" not in cls.__dict__:
            is_protocol = any(b is Protocol for b in cls.__bases__)
            type.__setattr__(cls, "_is_protocol", is_protocol)
        return


def runtime_checkable(cls: type) -> type:
    """
        Accepted for compatibility; returns the class unchanged.

        :param cls: The protocol class.

        :returns: The class.
    """
    return cls


def _alias(origin: type, nparams: int, name: str) -> _SpecialGenericAlias:
    result = _SpecialGenericAlias(origin=origin, nparams=nparams, name=name)
    return result


abc = collections.abc
List = _alias(origin=list, nparams=1, name="List")
Dict = _alias(origin=dict, nparams=2, name="Dict")
Set = _alias(origin=set, nparams=1, name="Set")
FrozenSet = _alias(origin=frozenset, nparams=1, name="FrozenSet")
Tuple = _TupleAlias(origin=tuple, nparams=-1, name="Tuple")
Type = _alias(origin=type, nparams=1, name="Type")
Deque = _alias(origin=collections.deque, nparams=1, name="Deque")
DefaultDict = _alias(origin=collections.defaultdict, nparams=2, name="DefaultDict")
OrderedDict = _alias(origin=collections.OrderedDict, nparams=2, name="OrderedDict")
Counter = _alias(origin=collections.Counter, nparams=1, name="Counter")
ChainMap = _alias(origin=collections.ChainMap, nparams=2, name="ChainMap")
Callable = _CallableAlias(origin=abc.Callable, nparams=2, name="Callable")
Hashable = abc.Hashable
Sized = abc.Sized
Iterable = _alias(origin=abc.Iterable, nparams=1, name="Iterable")
Iterator = _alias(origin=abc.Iterator, nparams=1, name="Iterator")
Reversible = _alias(origin=abc.Reversible, nparams=1, name="Reversible")
Generator = _alias(origin=abc.Generator, nparams=3, name="Generator")
Container = _alias(origin=abc.Container, nparams=1, name="Container")
Collection = _alias(origin=abc.Collection, nparams=1, name="Collection")
Sequence = _alias(origin=abc.Sequence, nparams=1, name="Sequence")
MutableSequence = _alias(origin=abc.MutableSequence, nparams=1, name="MutableSequence")
AbstractSet = _alias(origin=abc.Set, nparams=1, name="AbstractSet")
MutableSet = _alias(origin=abc.MutableSet, nparams=1, name="MutableSet")
Mapping = _alias(origin=abc.Mapping, nparams=2, name="Mapping")
MutableMapping = _alias(origin=abc.MutableMapping, nparams=2, name="MutableMapping")
MappingView = _alias(origin=abc.MappingView, nparams=1, name="MappingView")
KeysView = _alias(origin=abc.KeysView, nparams=1, name="KeysView")
ItemsView = _alias(origin=abc.ItemsView, nparams=2, name="ItemsView")
ValuesView = _alias(origin=abc.ValuesView, nparams=1, name="ValuesView")
Awaitable = _alias(origin=abc.Awaitable, nparams=1, name="Awaitable")
Coroutine = _alias(origin=abc.Coroutine, nparams=3, name="Coroutine")
AsyncIterable = _alias(origin=abc.AsyncIterable, nparams=1, name="AsyncIterable")
AsyncIterator = _alias(origin=abc.AsyncIterator, nparams=1, name="AsyncIterator")
AsyncGenerator = _alias(origin=abc.AsyncGenerator, nparams=2, name="AsyncGenerator")


class _ContextManagerBase:
    pass


ContextManager = _alias(origin=_ContextManagerBase, nparams=1, name="ContextManager")
AsyncContextManager = _alias(origin=_ContextManagerBase, nparams=1, name="AsyncContextManager")


class SupportsInt(Protocol):
    pass


class SupportsFloat(Protocol):
    pass


class SupportsIndex(Protocol):
    pass


class SupportsAbs(Protocol):
    pass


class SupportsRound(Protocol):
    pass


class SupportsBytes(Protocol):
    pass


class SupportsComplex(Protocol):
    pass


class IO(Generic[AnyStr]):
    pass


class TextIO(IO[str]):
    pass


class BinaryIO(IO[bytes]):
    pass


def cast(typ: object, val: object) -> object:
    """
        Returns val unchanged (a no-op at run time).

        :param typ: The target type.
        :param val: The value.

        :returns: val.
    """
    return val


def assert_type(val: object, typ: object) -> object:
    """
        Returns val unchanged.
    """
    return val


def assert_never(arg: object) -> None:
    """
        Raises because the code should be unreachable.

        :raises: AssertionError
    """
    value = repr(arg)
    if len(value) > 100:
        value = value[:100] + "..."
    err_msg = f"Expected code to be unreachable, but got: {value}"
    raise AssertionError(err_msg)


def reveal_type(obj: object) -> object:
    """
        Prints the runtime type of obj to stderr and returns obj.
    """
    import sys
    print(f"Runtime type is {type(obj).__name__!r}", file=sys.stderr)
    return obj


def overload(func: object) -> object:
    """
        Decorator for overload signatures; the decorated stub is returned.
    """
    return func


def get_overloads(func: object) -> list:
    return []


def clear_overloads() -> None:
    return


def final(f: object) -> object:
    """
        Marks a class or method final (sets __final__) and returns it.
    """
    try:
        f.__final__ = True
    except (AttributeError, TypeError):
        pass
    return f


def override(method: object) -> object:
    """
        Marks a method as an override (sets __override__) and returns it.
    """
    try:
        method.__override__ = True
    except (AttributeError, TypeError):
        pass
    return method


def no_type_check(arg: object) -> object:
    return arg


def no_type_check_decorator(decorator: object) -> object:
    return decorator


def dataclass_transform(**kwargs: object) -> object:
    """
        Decorator factory accepted for compatibility.
    """
    def decorator(cls_or_fn: object) -> object:
        cls_or_fn.__dataclass_transform__ = kwargs
        return cls_or_fn
    return decorator


class NewType:
    """
        Creates distinct types for type checkers; calling one returns its argument.
    """

    def __init__(self, name: str, tp: object):
        self.__name__ = name
        self.__qualname__ = name
        self.__supertype__ = tp
        self.__module__ = "__main__"

    def __call__(self, x: object) -> object:
        return x

    def __repr__(self) -> str:
        text = f"{self.__module__}.{self.__qualname__}"
        return text

    def __or__(self, other: object) -> object:
        result = Union[self, other]
        return result

    def __ror__(self, other: object) -> object:
        result = Union[other, self]
        return result

    def __mro_entries__(self, bases: tuple) -> tuple:
        err_msg = f"Cannot subclass an instance of NewType. Perhaps you were looking for: `{self.__name__} = NewType({self.__name__!r}, {self.__name__})`"
        raise TypeError(err_msg)


def get_origin(tp: object) -> object:
    """
        The unsubscripted version of a type: get_origin(List[int]) is list.

        :param tp: The type.

        :returns: The origin, or None.
    """
    if isinstance(tp, _AnnotatedAlias):
        return Annotated
    if isinstance(tp, (_GenericAlias, _BuiltinGenericAlias, Union)):
        result = tp.__origin__
        return result
    if tp is Generic:
        return Generic
    return None


def get_args(tp: object) -> tuple:
    """
        The type arguments: get_args(Dict[str, int]) is (str, int).

        :param tp: The type.

        :returns: The arguments.
    """
    if isinstance(tp, _AnnotatedAlias):
        result = (tp.__origin__,) + tp.__metadata__
        return result
    if isinstance(tp, Union):
        result = tp.__args__
        return result
    if isinstance(tp, (_GenericAlias, _BuiltinGenericAlias)):
        args = tp.__args__
        if tp.__origin__ is abc.Callable and getattr(tp, "_name", None) == "Callable":
            if len(args) > 0 and args[0] is not Ellipsis:
                result = (list(args[:-1]), args[-1])
                return result
        return args
    return ()


def _eval_hint(hint: object, globalns: object, localns: object) -> object:
    if isinstance(hint, str):
        try:
            result = eval(hint, globalns, localns)
            return result
        except Exception:
            return hint
    if hint is None:
        return type(None)
    return hint


def get_type_hints(obj: object, globalns: object = None, localns: object = None,
                   include_extras: bool = False) -> dict:
    """
        Annotations of a function, class or module, with string annotations
        evaluated where possible.

        :param obj: The function, class or module.

        :returns: The hints.
    """
    hints = {}
    if isinstance(obj, type):
        for base in reversed(obj.__mro__):
            ann = base.__dict__.get("__annotations__", {})
            module = __import__("sys").modules.get(base.__module__)
            namespace = vars(module) if module is not None else {}
            if globalns is not None:
                namespace = globalns
            for name, value in ann.items():
                hints[name] = _eval_hint(hint=value, globalns=namespace, localns=localns)
        return hints
    ann = getattr(obj, "__annotations__", {})
    namespace = globalns if globalns is not None else getattr(obj, "__globals__", {})
    for name, value in ann.items():
        hints[name] = _eval_hint(hint=value, globalns=namespace, localns=localns)
    return hints


def is_typeddict(tp: object) -> bool:
    result = isinstance(tp, type) and issubclass(tp, _TypedDictBase) and tp is not _TypedDictBase
    return result


class _NamedTupleBase(tuple):
    """
        Base installed by NamedTuple.__mro_entries__; turns the class body's
        annotations into namedtuple fields.
    """

    def __init_subclass__(cls, **kwargs: object) -> None:
        super().__init_subclass__(**kwargs)
        annotations = cls.__dict__.get("__annotations__", {})
        field_names = list(annotations)
        defaults = []
        for name in field_names:
            if name in cls.__dict__:
                defaults.append(cls.__dict__[name])
            elif len(defaults) > 0:
                err_msg = f"Non-default namedtuple field {name} cannot follow default field"
                raise TypeError(err_msg)
        template = collections.namedtuple(cls.__name__, field_names, defaults=defaults,
                                          module=cls.__module__)
        for attr in ("__new__", "_make", "_replace", "__repr__", "_asdict", "__getnewargs__",
                     "_fields", "_field_defaults", "__match_args__"):
            if attr in ("__repr__",) and attr in cls.__dict__:
                continue
            type.__setattr__(cls, attr, template.__dict__[attr])
        for name in field_names:
            type.__setattr__(cls, name, template.__dict__[name])
        type.__setattr__(cls, "__annotations__", dict(annotations))
        return


def NamedTuple(typename: str, fields: object = None, /, **kwargs: object) -> type:
    """
        Typed version of collections.namedtuple; also usable as a base class.

        :param typename: Class name.
        :param fields: Iterable of (name, type) pairs.

        :returns: The new class.
    """
    if fields is None:
        fields = list(kwargs.items())
    names = [name for name, _ in fields]
    result = collections.namedtuple(typename, names)
    result.__annotations__ = dict(fields)
    return result


NamedTuple.__mro_entries__ = lambda bases: (_NamedTupleBase,)


class _TypedDictBase(dict):
    """
        Base installed by TypedDict.__mro_entries__; instances are dicts.
    """

    def __init_subclass__(cls, total: bool = True, **kwargs: object) -> None:
        super().__init_subclass__(**kwargs)
        annotations = {}
        required = set()
        optional = set()
        for base in reversed(cls.__mro__):
            for name, value in base.__dict__.get("__annotations__", {}).items():
                annotations[name] = value
                text = repr(value)
                if text.startswith("typing.NotRequired"):
                    optional.add(name)
                elif text.startswith("typing.Required"):
                    required.add(name)
                elif total:
                    required.add(name)
                else:
                    optional.add(name)
        type.__setattr__(cls, "__annotations__", annotations)
        type.__setattr__(cls, "__required_keys__", frozenset(required))
        type.__setattr__(cls, "__optional_keys__", frozenset(optional))
        type.__setattr__(cls, "__total__", total)
        return


def TypedDict(typename: str, fields: object = None, /, *, total: bool = True, **kwargs: object) -> type:
    """
        Dict type with a fixed set of keys; also usable as a base class.

        :param typename: Class name.
        :param fields: Mapping of key names to types.
        :param total: Whether all keys are required.

        :returns: The new class.
    """
    if fields is None:
        fields = kwargs
    annotations = dict(fields)

    class _Created(_TypedDictBase, total=total):
        __annotations__ = annotations

    _Created.__name__ = typename
    _Created.__qualname__ = typename
    _Created.__module__ = "__main__"
    return _Created


TypedDict.__mro_entries__ = lambda bases: (_TypedDictBase,)
