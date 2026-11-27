"""
    Data classes, following CPython 3.12's dataclasses module. Generated
    methods are built with exec() like CPython's, so signatures and error
    messages match.
"""

import copy as _copy

__all__ = ["dataclass", "field", "Field", "FrozenInstanceError", "InitVar",
           "KW_ONLY", "MISSING", "fields", "asdict", "astuple",
           "make_dataclass", "replace", "is_dataclass"]


class FrozenInstanceError(AttributeError):
    pass


class _MissingType:
    def __repr__(self) -> str:
        text = "MISSING"
        return text


class _HasDefaultFactory:
    def __repr__(self) -> str:
        text = "<factory>"
        return text


MISSING = _MissingType()
_HAS_DEFAULT_FACTORY = _HasDefaultFactory()


class _KwOnlyType:
    def __repr__(self) -> str:
        text = "KW_ONLY"
        return text


KW_ONLY = _KwOnlyType()

_FIELD = "_FIELD"
_FIELD_CLASSVAR = "_FIELD_CLASSVAR"
_FIELD_INITVAR = "_FIELD_INITVAR"
_PARAMS = "__dataclass_params__"
_FIELDS = "__dataclass_fields__"
_POST_INIT_NAME = "__post_init__"


class InitVar:
    """
        Marks a pseudo-field passed to __init__ and __post_init__ only.
    """

    __slots__ = ("type",)

    def __init__(self, type: object):
        self.type = type

    def __repr__(self) -> str:
        type_name = self.type.__name__ if isinstance(self.type, type) else repr(self.type)
        text = f"dataclasses.InitVar[{type_name}]"
        return text

    @classmethod
    def __class_getitem__(cls, type: object) -> "InitVar":
        result = InitVar(type)
        return result


class Field:
    """
        Describes one field of a dataclass.
    """

    def __init__(self, default: object, default_factory: object, init: bool, repr: bool,
                 hash: object, compare: bool, metadata: object, kw_only: object):
        self.name = None
        self.type = None
        self.default = default
        self.default_factory = default_factory
        self.init = init
        self.repr = repr
        self.hash = hash
        self.compare = compare
        self.metadata = {} if metadata is None else dict(metadata)
        self.kw_only = kw_only
        self._field_type = None

    def __repr__(self) -> str:
        text = (f"Field(name={self.name!r},type={self.type!r},default={self.default!r},"
                f"default_factory={self.default_factory!r},init={self.init!r},repr={self.repr!r},"
                f"hash={self.hash!r},compare={self.compare!r},metadata={self.metadata!r},"
                f"kw_only={self.kw_only!r},_field_type={self._field_type})")
        return text

    def __set_name__(self, owner: type, name: str) -> None:
        func = getattr(type(self.default), "__set_name__", None)
        if func is not None:
            func(self.default, owner, name)
        return


class _DataclassParams:
    def __init__(self, init: bool, repr: bool, eq: bool, order: bool, unsafe_hash: bool, frozen: bool):
        self.init = init
        self.repr = repr
        self.eq = eq
        self.order = order
        self.unsafe_hash = unsafe_hash
        self.frozen = frozen

    def __repr__(self) -> str:
        text = (f"_DataclassParams(init={self.init!r},repr={self.repr!r},eq={self.eq!r},"
                f"order={self.order!r},unsafe_hash={self.unsafe_hash!r},frozen={self.frozen!r})")
        return text


def field(*, default: object = MISSING, default_factory: object = MISSING, init: bool = True,
          repr: bool = True, hash: object = None, compare: bool = True, metadata: object = None,
          kw_only: object = MISSING) -> Field:
    """
        Describes a dataclass field with options.

        :param default: Default value.
        :param default_factory: Zero-argument callable producing the default.
        :param init: Include the field in __init__.
        :param repr: Include the field in __repr__.
        :param hash: Include the field in __hash__ (None: follow compare).
        :param compare: Include the field in comparisons.
        :param metadata: Mapping stored on the Field.
        :param kw_only: Make the field keyword-only.

        :returns: The Field.
        :raises: ValueError
    """
    if default is not MISSING and default_factory is not MISSING:
        raise ValueError("cannot specify both default and default_factory")
    result = Field(default=default, default_factory=default_factory, init=init, repr=repr,
                   hash=hash, compare=compare, metadata=metadata, kw_only=kw_only)
    return result


def _is_classvar(annotation: object) -> bool:
    """
        True when an annotation is typing.ClassVar (or ClassVar[...]).
    """
    if isinstance(annotation, str):
        result = annotation.startswith("ClassVar") or annotation.startswith("typing.ClassVar")
        return result
    origin = getattr(annotation, "__origin__", annotation)
    result = getattr(origin, "_name", None) == "ClassVar" and type(origin).__name__ == "_SpecialForm"
    return result


def _is_initvar(annotation: object) -> bool:
    """
        True when an annotation is dataclasses.InitVar (or InitVar[...]).
    """
    if isinstance(annotation, str):
        result = annotation.startswith("InitVar") or annotation.startswith("dataclasses.InitVar")
        return result
    result = annotation is InitVar or isinstance(annotation, InitVar)
    return result


def _is_kw_only_marker(annotation: object) -> bool:
    if isinstance(annotation, str):
        result = annotation in ("KW_ONLY", "dataclasses.KW_ONLY")
        return result
    result = annotation is KW_ONLY or annotation is _KwOnlyType
    return result


def _get_field(cls: type, name: str, annotation: object, default_kw_only: bool) -> Field:
    """
        Builds the Field for one annotated class attribute.
    """
    default = cls.__dict__.get(name, MISSING)
    if isinstance(default, Field):
        f = default
    else:
        f = field(default=default)
    f.name = name
    f.type = annotation
    f._field_type = _FIELD
    if _is_classvar(annotation=annotation):
        f._field_type = _FIELD_CLASSVAR
    elif _is_initvar(annotation=annotation):
        f._field_type = _FIELD_INITVAR
    if f._field_type in (_FIELD_CLASSVAR, _FIELD_INITVAR):
        if f.default_factory is not MISSING:
            err_msg = f"field {f.name} cannot have a default factory"
            raise TypeError(err_msg)
    if f._field_type in (_FIELD, _FIELD_INITVAR):
        if f.kw_only is MISSING:
            f.kw_only = default_kw_only
    elif f.kw_only is not MISSING:
        err_msg = f"field {f.name} is a ClassVar but specifies kw_only"
        raise TypeError(err_msg)
    if f._field_type is _FIELD and type(f.default) in (list, dict, set):
        err_msg = f"mutable default {type(f.default)} for field {f.name} is not allowed: use default_factory"
        raise ValueError(err_msg)
    return f


def _type_text(annotation: object) -> str:
    """
        Formats an annotation the way inspect.signature does.
    """
    if isinstance(annotation, type):
        if annotation.__module__ == "builtins":
            result = annotation.__qualname__
            return result
        result = f"{annotation.__module__}.{annotation.__qualname__}"
        return result
    if isinstance(annotation, str):
        result = repr(annotation)
        return result
    result = repr(annotation).replace("typing.", "")
    return result


def _make_fn(name: str, cls: type, args: list, body: list, namespace: dict) -> object:
    """
        Compiles a method with exec() and names it after the class.
    """
    if len(body) == 0:
        body = ["pass"]
    lines = [f"def {name}({', '.join(args)}):"]
    for line in body:
        lines.append(f"    {line}")
    source = "\n".join(lines) + "\n"
    namespace = dict(namespace)
    namespace.setdefault("__name__", cls.__module__)
    exec(source, namespace)
    fn = namespace[name]
    fn.__qualname__ = f"{cls.__qualname__}.{name}"
    return fn


def _set_new_attribute(cls: type, name: str, value: object) -> bool:
    """
        Sets a class attribute unless the class body defined it.

        :returns: True when the attribute already existed.
    """
    if name in cls.__dict__:
        return True
    type.__setattr__(cls, name, value)
    return False


def _init_fn(cls: type, all_fields: list, std_fields: list, kw_only_fields: list,
             frozen: bool, has_post_init: bool) -> object:
    """
        Builds __init__.
    """
    seen_default = False
    for f in std_fields:
        if f.init:
            has_default = f.default is not MISSING or f.default_factory is not MISSING
            if has_default:
                seen_default = True
            elif seen_default:
                err_msg = f"non-default argument {f.name!r} follows default argument"
                raise TypeError(err_msg)
    namespace = {"__dataclass_HAS_DEFAULT_FACTORY__": _HAS_DEFAULT_FACTORY,
                 "__dataclass_builtins_object__": object, "MISSING": MISSING}
    body = []
    for f in all_fields:
        if f._field_type is _FIELD_INITVAR:
            continue
        default_name = f"__dataclass_dflt_{f.name}__"
        value = None
        if f.default_factory is not MISSING:
            namespace[default_name] = f.default_factory
            if f.init:
                value = f"{default_name}() if {f.name} is __dataclass_HAS_DEFAULT_FACTORY__ else {f.name}"
            else:
                value = f"{default_name}()"
        elif f.init:
            if f.default is not MISSING:
                namespace[default_name] = f.default
            value = f.name
        if value is None:
            continue
        if frozen:
            body.append(f"__dataclass_builtins_object__.__setattr__(self, {f.name!r}, {value})")
        else:
            body.append(f"self.{f.name} = {value}")
    if has_post_init:
        init_vars = [f.name for f in all_fields if f._field_type is _FIELD_INITVAR]
        body.append(f"self.{_POST_INIT_NAME}({', '.join(init_vars)})")

    def param(f: Field) -> str:
        if f.default_factory is not MISSING:
            text = f"{f.name}=__dataclass_HAS_DEFAULT_FACTORY__"
        elif f.default is not MISSING:
            text = f"{f.name}=__dataclass_dflt_{f.name}__"
        else:
            text = f.name
        return text

    args = ["self"]
    args.extend(param(f) for f in std_fields if f.init)
    kw_params = [param(f) for f in kw_only_fields if f.init]
    if len(kw_params) > 0:
        args.append("*")
        args.extend(kw_params)
    for f in all_fields:
        if f._field_type is _FIELD_INITVAR and f.default is not MISSING:
            namespace[f"__dataclass_dflt_{f.name}__"] = f.default
    result = _make_fn(name="__init__", cls=cls, args=args, body=body, namespace=namespace)
    return result


_repr_running = set()


def _repr_fn(field_names: list) -> object:
    """
        Builds __repr__ (guarded against recursion like reprlib.recursive_repr).
    """
    def __repr__(self: object) -> str:
        key = id(self)
        if key in _repr_running:
            return "..."
        _repr_running.add(key)
        try:
            parts = [f"{name}={getattr(self, name)!r}" for name in field_names]
            text = f"{self.__class__.__qualname__}({', '.join(parts)})"
        finally:
            _repr_running.discard(key)
        return text
    return __repr__


def _tuple_of(obj: object, names: list) -> tuple:
    result = tuple(getattr(obj, name) for name in names)
    return result


def _cmp_fn(op: str, names: list) -> object:
    """
        Builds a comparison method comparing field tuples.
    """
    def compare(self: object, other: object) -> object:
        if other.__class__ is not self.__class__:
            return NotImplemented
        left = _tuple_of(obj=self, names=names)
        right = _tuple_of(obj=other, names=names)
        if op == "==":
            result = left == right
        elif op == "<":
            result = left < right
        elif op == "<=":
            result = left <= right
        elif op == ">":
            result = left > right
        else:
            result = left >= right
        return result
    return compare


def _hash_fn(names: list) -> object:
    def __hash__(self: object) -> int:
        values = _tuple_of(obj=self, names=names)
        result = hash(values)
        return result
    return __hash__


def _frozen_fns(cls: type, field_names: list) -> tuple:
    def __setattr__(self: object, name: str, value: object) -> None:
        if type(self) is cls or name in field_names:
            err_msg = f"cannot assign to field {name!r}"
            raise FrozenInstanceError(err_msg)
        super(cls, self).__setattr__(name, value)
        return

    def __delattr__(self: object, name: str) -> None:
        if type(self) is cls or name in field_names:
            err_msg = f"cannot delete field {name!r}"
            raise FrozenInstanceError(err_msg)
        super(cls, self).__delattr__(name)
        return
    result = (__setattr__, __delattr__)
    return result


def _process_class(cls: type, init: bool, repr: bool, eq: bool, order: bool, unsafe_hash: bool,
                   frozen: bool, match_args: bool, kw_only: bool) -> type:
    """
        Turns cls into a dataclass.
    """
    all_fields = {}
    any_frozen_base = False
    has_dataclass_bases = False
    for base in cls.__mro__[-1:0:-1]:
        base_fields = base.__dict__.get(_FIELDS)
        if base_fields is not None:
            has_dataclass_bases = True
            for f in base_fields.values():
                all_fields[f.name] = f
            if base.__dict__[_PARAMS].frozen:
                any_frozen_base = True
    annotations = cls.__dict__.get("__annotations__", {})
    own_fields = []
    current_kw_only = kw_only
    kw_only_seen = False
    for name, annotation in annotations.items():
        if _is_kw_only_marker(annotation=annotation):
            if kw_only_seen:
                err_msg = f"{name!r} is KW_ONLY, but KW_ONLY has already been specified"
                raise TypeError(err_msg)
            kw_only_seen = True
            current_kw_only = True
            continue
        f = _get_field(cls=cls, name=name, annotation=annotation, default_kw_only=current_kw_only)
        own_fields.append(f)
    for f in own_fields:
        all_fields[f.name] = f
        if isinstance(cls.__dict__.get(f.name), Field):
            if f.default is MISSING:
                type.__delattr__(cls, f.name)
            else:
                type.__setattr__(cls, f.name, f.default)
    for name, value in cls.__dict__.items():
        if isinstance(value, Field) and name not in annotations:
            err_msg = f"{name!r} is a field but has no type annotation"
            raise TypeError(err_msg)
    if has_dataclass_bases:
        if any_frozen_base and not frozen:
            raise TypeError("cannot inherit non-frozen dataclass from a frozen one")
        if not any_frozen_base and frozen and len([b for b in cls.__mro__[1:] if _FIELDS in b.__dict__]) > 0:
            raise TypeError("cannot inherit frozen dataclass from a non-frozen one")
    type.__setattr__(cls, _FIELDS, all_fields)
    type.__setattr__(cls, _PARAMS, _DataclassParams(init=init, repr=repr, eq=eq, order=order,
                                                    unsafe_hash=unsafe_hash, frozen=frozen))
    field_list = [f for f in all_fields.values() if f._field_type in (_FIELD, _FIELD_INITVAR)]
    real_fields = [f for f in field_list if f._field_type is _FIELD]
    if init:
        has_post_init = hasattr(cls, _POST_INIT_NAME)
        std_fields = [f for f in field_list if not f.kw_only]
        kw_fields = [f for f in field_list if f.kw_only]
        init_fn = _init_fn(cls=cls, all_fields=field_list, std_fields=std_fields,
                           kw_only_fields=kw_fields, frozen=frozen, has_post_init=has_post_init)
        _set_new_attribute(cls=cls, name="__init__", value=init_fn)
    if repr:
        names = [f.name for f in real_fields if f.repr]
        repr_fn = _repr_fn(field_names=names)
        repr_fn.__qualname__ = f"{cls.__qualname__}.__repr__"
        _set_new_attribute(cls=cls, name="__repr__", value=repr_fn)
    compare_names = [f.name for f in real_fields if f.compare]
    if eq:
        eq_fn = _cmp_fn(op="==", names=compare_names)
        eq_fn.__name__ = "__eq__"
        _set_new_attribute(cls=cls, name="__eq__", value=eq_fn)
    if order:
        if not eq:
            raise ValueError("eq must be true if order is true")
        for op_name, op in (("__lt__", "<"), ("__le__", "<="), ("__gt__", ">"), ("__ge__", ">=")):
            fn = _cmp_fn(op=op, names=compare_names)
            fn.__name__ = op_name
            if _set_new_attribute(cls=cls, name=op_name, value=fn):
                err_msg = (f"Cannot overwrite attribute {op_name} in class {cls.__name__}. "
                           f"Consider using functools.total_ordering")
                raise TypeError(err_msg)
    if frozen:
        frozen_names = [f.name for f in real_fields]
        setter, deleter = _frozen_fns(cls=cls, field_names=frozen_names)
        if _set_new_attribute(cls=cls, name="__setattr__", value=setter):
            err_msg = f"Cannot overwrite attribute __setattr__ in class {cls.__name__}"
            raise TypeError(err_msg)
        _set_new_attribute(cls=cls, name="__delattr__", value=deleter)
    class_hash = cls.__dict__.get("__hash__", MISSING)
    has_explicit_hash = not (class_hash is MISSING or (class_hash is None and "__eq__" in cls.__dict__))
    hash_names = [f.name for f in real_fields if (f.compare if f.hash is None else f.hash)]
    if unsafe_hash:
        if has_explicit_hash:
            err_msg = f"Cannot overwrite attribute __hash__ in class {cls.__name__}"
            raise TypeError(err_msg)
        type.__setattr__(cls, "__hash__", _hash_fn(names=hash_names))
    elif eq and frozen:
        if not has_explicit_hash:
            type.__setattr__(cls, "__hash__", _hash_fn(names=hash_names))
    elif eq:
        if not has_explicit_hash:
            type.__setattr__(cls, "__hash__", None)
    if cls.__dict__.get("__doc__") is None:
        parts = []
        for f in field_list:
            if not f.init:
                continue
            text = f"{f.name}: {_type_text(annotation=f.type)}"
            if f.default_factory is not MISSING:
                text = text + " = <factory>"
            elif f.default is not MISSING:
                text = text + f" = {f.default!r}"
            parts.append(text)
        type.__setattr__(cls, "__doc__", f"{cls.__name__}({', '.join(parts)})")
    if match_args:
        names = tuple(f.name for f in field_list if f.init and not f.kw_only)
        _set_new_attribute(cls=cls, name="__match_args__", value=names)
    return cls


def dataclass(cls: object = None, /, *, init: bool = True, repr: bool = True, eq: bool = True,
              order: bool = False, unsafe_hash: bool = False, frozen: bool = False,
              match_args: bool = True, kw_only: bool = False, slots: bool = False,
              weakref_slot: bool = False) -> object:
    """
        Adds generated special methods to a class. slots=True is accepted and
        ignored.

        :param cls: The class (when used without parentheses).

        :returns: The class, or a decorator.
    """
    def wrap(klass: type) -> type:
        result = _process_class(cls=klass, init=init, repr=repr, eq=eq, order=order,
                                unsafe_hash=unsafe_hash, frozen=frozen, match_args=match_args,
                                kw_only=kw_only)
        return result
    if cls is None:
        return wrap
    result = wrap(cls)
    return result


def fields(class_or_instance: object) -> tuple:
    """
        The fields of a dataclass or dataclass instance.

        :param class_or_instance: The dataclass or instance.

        :returns: A tuple of Field objects.
        :raises: TypeError
    """
    cls = class_or_instance if isinstance(class_or_instance, type) else type(class_or_instance)
    found = getattr(cls, _FIELDS, None)
    if found is None:
        raise TypeError("must be called with a dataclass type or instance")
    result = tuple(f for f in found.values() if f._field_type is _FIELD)
    return result


def is_dataclass(obj: object) -> bool:
    """
        True for dataclasses and their instances.

        :param obj: The object.

        :returns: Whether obj is a dataclass.
    """
    cls = obj if isinstance(obj, type) else type(obj)
    result = hasattr(cls, _FIELDS)
    return result


def _is_dataclass_instance(obj: object) -> bool:
    result = not isinstance(obj, type) and hasattr(type(obj), _FIELDS)
    return result


def asdict(obj: object, *, dict_factory: object = dict) -> object:
    """
        Converts a dataclass instance to a dict, recursively.

        :param obj: The instance.
        :param dict_factory: Callable building the result from (name, value) pairs.

        :returns: The dict.
        :raises: TypeError
    """
    if not _is_dataclass_instance(obj=obj):
        raise TypeError("asdict() should be called on dataclass instances")
    result = _asdict_inner(obj=obj, dict_factory=dict_factory)
    return result


def _asdict_inner(obj: object, dict_factory: object) -> object:
    if _is_dataclass_instance(obj=obj):
        pairs = []
        for f in fields(obj):
            value = _asdict_inner(obj=getattr(obj, f.name), dict_factory=dict_factory)
            pairs.append((f.name, value))
        result = dict_factory(pairs)
        return result
    if isinstance(obj, tuple) and hasattr(obj, "_fields"):
        values = [_asdict_inner(obj=v, dict_factory=dict_factory) for v in obj]
        result = type(obj)(*values)
        return result
    if isinstance(obj, (list, tuple)):
        values = [_asdict_inner(obj=v, dict_factory=dict_factory) for v in obj]
        result = type(obj)(values)
        return result
    if isinstance(obj, dict):
        items = [(_asdict_inner(obj=k, dict_factory=dict_factory),
                  _asdict_inner(obj=v, dict_factory=dict_factory)) for k, v in obj.items()]
        result = type(obj)(items)
        return result
    result = _copy.deepcopy(obj)
    return result


def astuple(obj: object, *, tuple_factory: object = tuple) -> object:
    """
        Converts a dataclass instance to a tuple, recursively.

        :param obj: The instance.
        :param tuple_factory: Callable building the result from a list.

        :returns: The tuple.
        :raises: TypeError
    """
    if not _is_dataclass_instance(obj=obj):
        raise TypeError("astuple() should be called on dataclass instances")
    result = _astuple_inner(obj=obj, tuple_factory=tuple_factory)
    return result


def _astuple_inner(obj: object, tuple_factory: object) -> object:
    if _is_dataclass_instance(obj=obj):
        values = [_astuple_inner(obj=getattr(obj, f.name), tuple_factory=tuple_factory) for f in fields(obj)]
        result = tuple_factory(values)
        return result
    if isinstance(obj, tuple) and hasattr(obj, "_fields"):
        values = [_astuple_inner(obj=v, tuple_factory=tuple_factory) for v in obj]
        result = type(obj)(*values)
        return result
    if isinstance(obj, (list, tuple)):
        values = [_astuple_inner(obj=v, tuple_factory=tuple_factory) for v in obj]
        result = type(obj)(values)
        return result
    if isinstance(obj, dict):
        items = [(_astuple_inner(obj=k, tuple_factory=tuple_factory),
                  _astuple_inner(obj=v, tuple_factory=tuple_factory)) for k, v in obj.items()]
        result = type(obj)(items)
        return result
    result = _copy.deepcopy(obj)
    return result


def replace(obj: object, /, **changes: object) -> object:
    """
        Returns a new instance with some fields replaced.

        :param obj: The dataclass instance.
        :param changes: New field values.

        :returns: The new instance.
        :raises: TypeError, ValueError
    """
    if not _is_dataclass_instance(obj=obj):
        raise TypeError("replace() should be called on dataclass instances")
    for f in getattr(obj, _FIELDS).values():
        if f._field_type is _FIELD_CLASSVAR:
            continue
        if not f.init:
            if f.name in changes:
                err_msg = f"field {f.name} is declared with init=False, it cannot be specified with replace()"
                raise ValueError(err_msg)
            continue
        if f.name not in changes:
            if f._field_type is _FIELD_INITVAR and f.default is MISSING:
                err_msg = f"InitVar {f.name!r} must be specified with replace()"
                raise ValueError(err_msg)
            changes[f.name] = getattr(obj, f.name)
    result = obj.__class__(**changes)
    return result


def make_dataclass(cls_name: str, fields: object, *, bases: tuple = (), namespace: object = None,
                   init: bool = True, repr: bool = True, eq: bool = True, order: bool = False,
                   unsafe_hash: bool = False, frozen: bool = False, match_args: bool = True,
                   kw_only: bool = False, slots: bool = False, weakref_slot: bool = False,
                   module: object = None) -> type:
    """
        Creates a dataclass from a list of field specifications.

        :param cls_name: Class name.
        :param fields: Names, (name, type) or (name, type, Field) items.

        :returns: The new class.
    """
    body = {} if namespace is None else dict(namespace)
    annotations = {}
    for item in fields:
        if isinstance(item, str):
            name = item
            annotation = "typing.Any"
        elif len(item) == 2:
            name, annotation = item
        else:
            name, annotation, spec = item
            body[name] = spec
        annotations[name] = annotation
    body["__annotations__"] = annotations
    body["__module__"] = "__main__" if module is None else module
    cls = type(cls_name, tuple(bases), body)
    result = dataclass(cls, init=init, repr=repr, eq=eq, order=order, unsafe_hash=unsafe_hash,
                       frozen=frozen, match_args=match_args, kw_only=kw_only)
    return result
