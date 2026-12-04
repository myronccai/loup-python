"""
    loup-python's version of CPython's C module _typing
    (Objects/typevarobject.c): TypeVar, ParamSpec, ParamSpecArgs,
    ParamSpecKwargs, TypeVarTuple, TypeAliasType, NoDefault and Generic,
    which typing imports from here (loup-python's own typing, and CPython's
    unmodified). As in CPython, Generic's class hooks and the substitution
    hooks call typing's functions (_generic_class_getitem,
    _typevar_subst, ...), so typing is imported only when they run.

    It also holds what the parser's code for PEP 695 calls, through the
    name `.typing`, which no Python code can spell: _make_type_param for
    each parameter of a `[T, *Ts, **P]` list, _set_type_params,
    _generic_base, _make_alias for a `type` statement and _unpack.
"""

import sys

__all__ = ["Generic", "NoDefault", "ParamSpec", "ParamSpecArgs", "ParamSpecKwargs", "TypeAliasType",
           "TypeVar", "TypeVarTuple", "Union"]

# The kinds of type parameter the parser passes to _make_type_param.
_KIND_TYPEVAR = 0
_KIND_TYPEVARTUPLE = 1
_KIND_PARAMSPEC = 2

# An attribute evaluated lazily that has not been evaluated yet.
_UNSET = object()


def _caller_module(depth: int) -> object:
    """
        The __name__ of the module whose code is depth frames up, as
        CPython gives a new TypeVar or alias the caller's module.

        :param depth: How many frames up.

        :returns: The name, or None.
    """
    try:
        frame = sys._getframe(depth + 1)
    except ValueError:
        return None
    result = frame.f_globals.get("__name__")
    return result


def _not_a_base(name: str) -> None:
    """
        Refuses subclassing, as for CPython's final C types.

        :param name: The type's name.

        :raises: TypeError
    """
    msg = f"type 'typing.{name}' is not an acceptable base type"
    raise TypeError(msg)


def _typing_call(name: str, *args: object) -> object:
    """
        Calls one of typing's hooks, as CPython's _typing does.

        :param name: The function's name in typing.
        :param args: Its arguments.

        :returns: What it returns.
    """
    import typing
    func = getattr(typing, name)
    result = func(*args)
    return result


def _union_or(left: object, right: object) -> object:
    """
        left | right for a type variable or alias: a typing.Union.

        :param left: The left operand.
        :param right: The right operand.

        :returns: The union.
    """
    import _types
    result = _types.Union[left, right]
    return result


def _variance_prefix(tv: object) -> str:
    """
        The repr prefix of a TypeVar, ParamSpec or TypeVarTuple: none when
        its variance is inferred, else +, - or ~.

        :param tv: The type variable.

        :returns: The prefix.
    """
    if tv.__infer_variance__:
        return ""
    if tv.__covariant__:
        return "+"
    if tv.__contravariant__:
        return "-"
    return "~"


def _check_variance(covariant: bool, contravariant: bool, infer_variance: bool) -> None:
    """
        The variance arguments' checks of TypeVar, ParamSpec and
        TypeVarTuple.

        :raises: ValueError
    """
    if covariant and contravariant:
        raise ValueError("Bivariant types are not supported.")
    if infer_variance and (covariant or contravariant):
        raise ValueError("Variance cannot be specified with infer_variance.")
    return


def _check_name(kind: str, name: object) -> None:
    """
        The name argument of a type variable or alias must be a str.

        :param kind: The type's name.
        :param name: The argument.

        :raises: TypeError
    """
    if not isinstance(name, str):
        msg = f"{kind}() argument 'name' must be str, not {type(name).__name__}"
        raise TypeError(msg)
    return


class NoDefaultType:
    """
        The type of the NoDefault sentinel.
    """

    def __new__(cls, *args: object, **kwargs: object) -> "NoDefaultType":
        if len(args) > 0 or len(kwargs) > 0:
            raise TypeError("NoDefaultType takes no arguments")
        return NoDefault

    def __init_subclass__(cls, **kwargs: object) -> None:
        _not_a_base(name="NoDefaultType")

    def __repr__(self) -> str:
        return "typing.NoDefault"

    def __reduce__(self) -> str:
        return "NoDefault"


NoDefault = object.__new__(NoDefaultType)
NoDefaultType.__module__ = "typing"


class _LazyParts:
    """
        The lazily evaluated parts of a type variable (its bound,
        constraints and default) or of an alias (its value): each is a value
        given directly, or a function that is called on first use.
    """

    def __init__(self):
        self._values = {}
        self._functions = {}

    def given(self, key: str, value: object) -> None:
        self._values[key] = value
        return

    def deferred(self, key: str, function: object) -> None:
        self._functions[key] = function
        return

    def get(self, key: str, missing: object) -> object:
        if key in self._values:
            result = self._values[key]
            return result
        function = self._functions.get(key)
        if function is None:
            return missing
        result = function()
        self._values[key] = result
        return result

    def function(self, key: str) -> object:
        result = self._functions.get(key)
        return result


def _parts_of(obj: object) -> _LazyParts:
    result = object.__getattribute__(obj, "_lazy")
    return result


class TypeVar:
    """
        Type variable.

        The preferred way to construct a type variable is via the dedicated
        syntax for generic functions, classes, and type aliases::

            class Sequence[T]:  # T is a TypeVar
                ...

        This syntax can also be used to create bound and constrained type
        variables::

            # S is a TypeVar bound to str
            class StrSequence[S: str]:
                ...

            # A is a TypeVar constrained to str or bytes
            class StrOrBytesSequence[A: (str, bytes)]:
                ...
    """

    def __init__(self, name: str, *constraints: object, bound: object = None, covariant: bool = False,
                 contravariant: bool = False, infer_variance: bool = False, default: object = NoDefault):
        _check_name(kind="TypeVar", name=name)
        _check_variance(covariant=covariant, contravariant=contravariant, infer_variance=infer_variance)
        if len(constraints) == 1:
            raise TypeError("A single constraint is not allowed")
        if len(constraints) > 0 and bound is not None:
            raise TypeError("Constraints cannot be combined with bound=...")
        if bound is not None:
            # CPython's typevar_new checks the bound with typing._type_check.
            bound = _typing_call("_type_check", bound, "Bound must be a type.")
        self.__name__ = name
        self.__covariant__ = bool(covariant)
        self.__contravariant__ = bool(contravariant)
        self.__infer_variance__ = bool(infer_variance)
        self._lazy = _LazyParts()
        self._lazy.given(key="bound", value=bound)
        self._lazy.given(key="constraints", value=tuple(constraints))
        if default is not NoDefault:
            self._lazy.given(key="default", value=default)
        self.__module__ = _caller_module(depth=1)

    def __init_subclass__(cls, **kwargs: object) -> None:
        _not_a_base(name="TypeVar")

    @property
    def __bound__(self) -> object:
        result = _parts_of(obj=self).get(key="bound", missing=None)
        return result

    @property
    def __constraints__(self) -> tuple:
        result = _parts_of(obj=self).get(key="constraints", missing=())
        return result

    @property
    def __default__(self) -> object:
        result = _parts_of(obj=self).get(key="default", missing=NoDefault)
        return result

    @property
    def evaluate_bound(self) -> object:
        result = _parts_of(obj=self).function(key="bound")
        return result

    @property
    def evaluate_constraints(self) -> object:
        result = _parts_of(obj=self).function(key="constraints")
        return result

    @property
    def evaluate_default(self) -> object:
        result = _parts_of(obj=self).function(key="default")
        return result

    def has_default(self) -> bool:
        result = self.__default__ is not NoDefault
        return result

    def __repr__(self) -> str:
        text = _variance_prefix(tv=self) + self.__name__
        return text

    def __reduce__(self) -> str:
        return self.__name__

    def __or__(self, other: object) -> object:
        result = _union_or(left=self, right=other)
        return result

    def __ror__(self, other: object) -> object:
        result = _union_or(left=other, right=self)
        return result

    def __mro_entries__(self, bases: tuple) -> tuple:
        raise TypeError("Cannot subclass an instance of TypeVar")

    def __typing_subst__(self, arg: object) -> object:
        result = _typing_call("_typevar_subst", self, arg)
        return result

    def __typing_prepare_subst__(self, alias: object, args: tuple) -> tuple:
        params = alias.__parameters__
        index = params.index(self)
        if index < len(args):
            return args
        if index == len(args) and self.has_default():
            result = args + (self.__default__,)
            return result
        msg = f"Too few arguments for {alias!r}; actual {len(args)}, expected at least {index + 1}"
        raise TypeError(msg)


class ParamSpecArgs:
    """
        The type of ParamSpec.args (P.args), for *args: P.args.
    """

    def __init__(self, origin: object):
        self.__origin__ = origin

    def __init_subclass__(cls, **kwargs: object) -> None:
        _not_a_base(name="ParamSpecArgs")

    def __repr__(self) -> str:
        text = f"{self.__origin__.__name__}.args"
        return text

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, ParamSpecArgs):
            return NotImplemented
        result = self.__origin__ == other.__origin__
        return result

    def __hash__(self) -> int:
        result = hash((ParamSpecArgs, self.__origin__))
        return result

    def __mro_entries__(self, bases: tuple) -> tuple:
        raise TypeError("Cannot subclass an instance of ParamSpecArgs")


class ParamSpecKwargs:
    """
        The type of ParamSpec.kwargs (P.kwargs), for **kwargs: P.kwargs.
    """

    def __init__(self, origin: object):
        self.__origin__ = origin

    def __init_subclass__(cls, **kwargs: object) -> None:
        _not_a_base(name="ParamSpecKwargs")

    def __repr__(self) -> str:
        text = f"{self.__origin__.__name__}.kwargs"
        return text

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, ParamSpecKwargs):
            return NotImplemented
        result = self.__origin__ == other.__origin__
        return result

    def __hash__(self) -> int:
        result = hash((ParamSpecKwargs, self.__origin__))
        return result

    def __mro_entries__(self, bases: tuple) -> tuple:
        raise TypeError("Cannot subclass an instance of ParamSpecKwargs")


class ParamSpec:
    """
        Parameter specification variable.

        The preferred way to construct a parameter specification is via the
        dedicated syntax for generic functions, classes, and type aliases,
        where the use of '**' creates a parameter specification::

            type IntFunc[**P] = Callable[P, int]
    """

    def __init__(self, name: str, *, bound: object = None, covariant: bool = False, contravariant: bool = False,
                 infer_variance: bool = False, default: object = NoDefault):
        _check_name(kind="ParamSpec", name=name)
        _check_variance(covariant=covariant, contravariant=contravariant, infer_variance=infer_variance)
        # (A ParamSpec's bound is kept as given, unchecked, as in CPython.)
        self.__name__ = name
        self.__covariant__ = bool(covariant)
        self.__contravariant__ = bool(contravariant)
        self.__infer_variance__ = bool(infer_variance)
        self._lazy = _LazyParts()
        self._lazy.given(key="bound", value=bound)
        if default is not NoDefault:
            self._lazy.given(key="default", value=default)
        self.__module__ = _caller_module(depth=1)

    def __init_subclass__(cls, **kwargs: object) -> None:
        _not_a_base(name="ParamSpec")

    @property
    def __bound__(self) -> object:
        result = _parts_of(obj=self).get(key="bound", missing=None)
        return result

    @property
    def __default__(self) -> object:
        result = _parts_of(obj=self).get(key="default", missing=NoDefault)
        return result

    @property
    def evaluate_default(self) -> object:
        result = _parts_of(obj=self).function(key="default")
        return result

    def has_default(self) -> bool:
        result = self.__default__ is not NoDefault
        return result

    @property
    def args(self) -> ParamSpecArgs:
        result = ParamSpecArgs(origin=self)
        return result

    @property
    def kwargs(self) -> ParamSpecKwargs:
        result = ParamSpecKwargs(origin=self)
        return result

    def __repr__(self) -> str:
        text = _variance_prefix(tv=self) + self.__name__
        return text

    def __reduce__(self) -> str:
        return self.__name__

    def __or__(self, other: object) -> object:
        result = _union_or(left=self, right=other)
        return result

    def __ror__(self, other: object) -> object:
        result = _union_or(left=other, right=self)
        return result

    def __mro_entries__(self, bases: tuple) -> tuple:
        raise TypeError("Cannot subclass an instance of ParamSpec")

    def __typing_subst__(self, arg: object) -> object:
        result = _typing_call("_paramspec_subst", self, arg)
        return result

    def __typing_prepare_subst__(self, alias: object, args: tuple) -> tuple:
        result = _typing_call("_paramspec_prepare_subst", self, alias, args)
        return result


class TypeVarTuple:
    """
        Type variable tuple. A specialized form of type variable that
        enables variadic generics.

        The preferred way to construct a type variable tuple is via the
        dedicated syntax for generic functions, classes, and type aliases,
        where a single '*' indicates a type variable tuple::

            def move_first_element_to_last[T, *Ts](tup: tuple[T, *Ts]) -> tuple[*Ts, T]:
                return (*tup[1:], tup[0])
    """

    def __init__(self, name: str, *, bound: object = None, covariant: bool = False, contravariant: bool = False,
                 infer_variance: bool = False, default: object = NoDefault):
        _check_name(kind="TypeVarTuple", name=name)
        _check_variance(covariant=covariant, contravariant=contravariant, infer_variance=infer_variance)
        self.__name__ = name
        self.__covariant__ = bool(covariant)
        self.__contravariant__ = bool(contravariant)
        self.__infer_variance__ = bool(infer_variance)
        self._lazy = _LazyParts()
        # CPython 3.15 keeps a TypeVarTuple's bound as given (no type check).
        self._lazy.given(key="bound", value=bound)
        if default is not NoDefault:
            self._lazy.given(key="default", value=default)
        self.__module__ = _caller_module(depth=1)

    def __init_subclass__(cls, **kwargs: object) -> None:
        _not_a_base(name="TypeVarTuple")

    @property
    def __bound__(self) -> object:
        result = _parts_of(obj=self).get(key="bound", missing=None)
        return result

    @property
    def __default__(self) -> object:
        result = _parts_of(obj=self).get(key="default", missing=NoDefault)
        return result

    @property
    def evaluate_default(self) -> object:
        result = _parts_of(obj=self).function(key="default")
        return result

    def has_default(self) -> bool:
        result = self.__default__ is not NoDefault
        return result

    def __iter__(self) -> object:
        import typing
        unpacked = typing.Unpack[self]
        result = iter((unpacked,))
        return result

    def __repr__(self) -> str:
        text = _variance_prefix(tv=self) + self.__name__
        return text

    def __reduce__(self) -> str:
        return self.__name__

    def __mro_entries__(self, bases: tuple) -> tuple:
        raise TypeError("Cannot subclass an instance of TypeVarTuple")

    def __typing_subst__(self, arg: object) -> object:
        raise TypeError("Substitution of bare TypeVarTuple is not supported")

    def __typing_prepare_subst__(self, alias: object, args: tuple) -> tuple:
        result = _typing_call("_typevartuple_prepare_subst", self, alias, args)
        return result


def _unpack_type_params(params: tuple) -> tuple:
    """
        Type parameters with each TypeVarTuple unpacked (*Ts), as a generic
        alias's or Generic[...]'s arguments hold them.

        :param params: The type parameters.

        :returns: The arguments.
    """
    out = []
    for p in params:
        if isinstance(p, TypeVarTuple):
            out.append(next(iter(p)))
        else:
            out.append(p)
    result = tuple(out)
    return result


def _check_type_params(params: object) -> tuple:
    """
        TypeAliasType's type_params: a tuple of type parameters, with no
        parameter without a default after one with a default.

        :param params: The argument.

        :returns: The tuple.
        :raises: TypeError
    """
    if not isinstance(params, tuple):
        raise TypeError("type_params must be a tuple")
    seen_default = False
    for p in params:
        if not isinstance(p, (TypeVar, ParamSpec, TypeVarTuple)):
            msg = f"Expected a type param, got {p!r}"
            raise TypeError(msg)
        if p.has_default():
            seen_default = True
        elif seen_default:
            msg = f"non-default type parameter '{p!r}' follows default type parameter"
            raise TypeError(msg)
    return params


class TypeAliasType:
    """
        Type alias.

        Type aliases are created through the type statement::

            type Alias = int

        In this example, Alias and int will be treated equivalently by
        static type checkers.

        At runtime, Alias is an instance of TypeAliasType. The __name__
        attribute holds the name of the type alias. The value of the type
        alias is stored in the __value__ attribute. It is evaluated lazily,
        so the value is computed only if the attribute is accessed.

        Type aliases can also be generic::

            type ListOrSet[T] = list[T] | set[T]

        In this case, the type parameters of the alias are stored in the
        __type_params__ attribute.
    """

    def __init__(self, name: str, value: object, *, type_params: tuple = ()):
        _check_name(kind="TypeAliasType", name=name)
        self.__name__ = name
        self.__qualname__ = name
        self.__type_params__ = _check_type_params(params=type_params)
        self._lazy = _LazyParts()
        self._lazy.given(key="value", value=value)
        self.__module__ = _caller_module(depth=1)

    def __init_subclass__(cls, **kwargs: object) -> None:
        _not_a_base(name="TypeAliasType")

    @property
    def __value__(self) -> object:
        result = _parts_of(obj=self).get(key="value", missing=None)
        return result

    @property
    def evaluate_value(self) -> object:
        result = _parts_of(obj=self).function(key="value")
        return result

    @property
    def __parameters__(self) -> tuple:
        result = _unpack_type_params(params=self.__type_params__)
        return result

    def __getitem__(self, args: object) -> object:
        if len(self.__type_params__) == 0:
            raise TypeError("Only generic type aliases are subscriptable")
        import types
        result = types.GenericAlias(self, args)
        return result

    def __repr__(self) -> str:
        return self.__name__

    def __reduce__(self) -> str:
        return self.__name__

    def __or__(self, other: object) -> object:
        result = _union_or(left=self, right=other)
        return result

    def __ror__(self, other: object) -> object:
        result = _union_or(left=other, right=self)
        return result


class Generic:
    """
        Abstract base class for generic types.

        On Python 3.12 and newer, generic classes implicitly inherit from
        Generic when they declare a parameter list after the class's name::

            class Mapping[KT, VT]:
                def __getitem__(self, key: KT) -> VT:
                    ...
                # Etc.

        On older versions of Python, however, generic classes have to
        explicitly inherit from Generic.

        After a class has been declared to be generic, it can then be used
        as follows::

            def lookup_name[KT, VT](mapping: Mapping[KT, VT], key: KT, default: VT) -> VT:
                try:
                    return mapping[key]
                except KeyError:
                    return default
    """

    __slots__ = ()
    _is_protocol = False

    @classmethod
    def __class_getitem__(cls, params: object) -> object:
        result = _typing_call("_generic_class_getitem", cls, params)
        return result

    def __init_subclass__(cls, *args: object, **kwargs: object) -> None:
        _typing_call("_generic_init_subclass", cls, *args, **kwargs)
        return


def _idfunc(_: object, x: object) -> object:
    """
        NewType's __call__: x itself.
    """
    return x


for _cls in (TypeVar, ParamSpec, ParamSpecArgs, ParamSpecKwargs, TypeVarTuple, TypeAliasType, Generic):
    _cls.__module__ = "typing"
del _cls


def __getattr__(name: str) -> object:
    """
        Union, which comes from _types and is loaded on first use.

        :param name: The attribute.

        :returns: Its value.
        :raises: AttributeError
    """
    if name == "Union":
        import _types
        result = _types.Union
        return result
    msg = f"module '_typing' has no attribute '{name}'"
    raise AttributeError(msg)


# ------------------------------------------------- the parser's PEP 695 code

def _make_type_param(name: str, kind: int, bound: object, constraints: object, default: object) -> object:
    """
        One parameter of a PEP 695 type parameter list: a TypeVar, a
        TypeVarTuple (*Ts) or a ParamSpec (**P) whose variance is inferred.
        Its bound, constraints and default are functions (or None), called
        when the attribute is first read.

        :param name: The parameter's name.
        :param kind: 0 TypeVar, 1 TypeVarTuple, 2 ParamSpec.
        :param bound: The bound's function, or None.
        :param constraints: The constraints' function (a tuple display), or None.
        :param default: The default's function, or None.

        :returns: The type parameter.
    """
    if kind == _KIND_TYPEVARTUPLE:
        result = TypeVarTuple(name, infer_variance=True)
    elif kind == _KIND_PARAMSPEC:
        result = ParamSpec(name, infer_variance=True)
    else:
        result = TypeVar(name, infer_variance=True)
        if bound is not None:
            result._lazy.deferred(key="bound", function=bound)
            del result._lazy._values["bound"]
        if constraints is not None:
            result._lazy.deferred(key="constraints", function=constraints)
            del result._lazy._values["constraints"]
    if default is not None:
        result._lazy.deferred(key="default", function=default)
    result.__module__ = "typing"
    return result


def _set_type_params(obj: object, params: tuple) -> object:
    """
        Gives a generic function its __type_params__.

        :param obj: The function.
        :param params: Its type parameters.

        :returns: obj.
    """
    obj.__type_params__ = params
    return obj


def _generic_base(params: tuple) -> object:
    """
        Generic[*params], the base a PEP 695 generic class gets.

        :param params: The class's type parameters.

        :returns: The alias.
    """
    args = _unpack_type_params(params=params)
    result = Generic.__class_getitem__(args)
    return result


def _make_alias(name: str, qualname: str, type_params: tuple, value: object) -> TypeAliasType:
    """
        The TypeAliasType a `type` statement makes, its value evaluated on
        first use.

        :param name: The alias's name.
        :param qualname: Its qualified name.
        :param type_params: Its type parameters.
        :param value: The function that evaluates its value.

        :returns: The alias.
    """
    alias = TypeAliasType(name, None, type_params=type_params)
    del alias._lazy._values["value"]
    alias._lazy.deferred(key="value", function=value)
    alias.__qualname__ = qualname
    alias.__module__ = _caller_module(depth=1)
    return alias


def _unpack(value: object) -> object:
    """
        *value in a TypeVarTuple's default (`*Ts = *tuple[int]`).

        :param value: The value.

        :returns: Its unpacked form.
    """
    result = next(iter(value))
    return result
