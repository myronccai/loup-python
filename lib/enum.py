"""
    Enumerations, following CPython 3.15's enum module.

    Members are created by Enum.__init_subclass__; the EnumType metaclass
    gives the enumeration class its iteration, len(), `in`, item access,
    reversed(), repr, value lookup (Color(3)) and the functional API
    (Enum("Color", "RED GREEN"), _convert_).
"""

__all__ = ["EnumType", "EnumMeta", "Enum", "IntEnum", "StrEnum", "Flag",
           "IntFlag", "ReprEnum", "auto", "unique", "property", "verify",
           "member", "nonmember", "global_enum", "EnumCheck", "FlagBoundary",
           "UNIQUE", "CONTINUOUS", "NAMED_FLAGS", "STRICT", "CONFORM", "EJECT",
           "KEEP"]

import sys

_builtin_property = property


class _NotGiven:
    """
        The default of EnumType.__call__'s names argument (None is a value).
    """

    def __repr__(self) -> str:
        return "<not given>"


_not_given = _NotGiven()


class auto:
    """
        Placeholder replaced by an automatically chosen member value.
    """

    def __init__(self):
        self.value = None

    def __repr__(self) -> str:
        text = "auto()"
        return text


class member:
    """
        Forces an attribute to become a member.
    """

    def __init__(self, value: object):
        self.value = value


class nonmember:
    """
        Keeps an attribute from becoming a member.
    """

    def __init__(self, value: object):
        self.value = value


def _is_descriptor(obj: object) -> bool:
    """
        True for objects that define __get__, __set__ or __delete__.

        :param obj: The class attribute.

        :returns: Whether it is a descriptor.
    """
    for name in ("__get__", "__set__", "__delete__"):
        if hasattr(type(obj), name):
            return True
    return False


def _is_dunder(name: str) -> bool:
    result = len(name) > 4 and name.startswith("__") and name.endswith("__")
    return result


def _is_sunder(name: str) -> bool:
    result = len(name) > 2 and name.startswith("_") and name.endswith("_") and not name.startswith("__")
    return result


def _is_private(cls_name: str, name: str) -> bool:
    prefix = f"_{cls_name.lstrip('_')}__"
    result = name.startswith(prefix) and not name.endswith("__")
    return result


class EnumType(type):
    """
        Metaclass for Enum: what an enumeration class does as an object.
    """

    def __call__(cls, value, names=_not_given, *values, module=None, qualname=None, type=None, start=1, boundary=None):
        """
        Either returns an existing member, or creates a new enum class.

        This method is used both when an enum class is given a value to
        match to an enumeration member (i.e. Color(3)) and for the
        functional API (i.e. Color = Enum('Color', names='RED GREEN BLUE')).
        """
        if cls._member_map_:
            # simple value lookup if members exist
            if names is not _not_given:
                value = (value, names) + values
            return cls.__new__(cls, value)
        # otherwise, functional API: we're creating a new Enum type
        if names is _not_given and type is None:
            raise TypeError(
                    f"{cls} has no members; specify `names=()` if you meant to create a new, empty, enum"
                    )
        return cls._create_(
                class_name=value,
                names=None if names is _not_given else names,
                module=module,
                qualname=qualname,
                type=type,
                start=start,
                boundary=boundary,
                )

    def _create_(cls, class_name, names, *, module=None, qualname=None, type=None, start=1, boundary=None):
        """
        Convenience method to create a new Enum class (CPython's, with the
        class made by calling the metaclass, which makes the members).
        """
        metacls = cls.__class__
        bases = (cls, ) if type is None else (type, cls)
        classdict = {}
        if isinstance(names, str):
            names = names.replace(',', ' ').split()
        if isinstance(names, (tuple, list)) and names and isinstance(names[0], str):
            original_names, names = names, []
            last_values = []
            for count, name in enumerate(original_names):
                value = cls._generate_next_value_(name, start, count, last_values[:])
                last_values.append(value)
                names.append((name, value))
        if names is None:
            names = ()
        for item in names:
            if isinstance(item, str):
                member_name, member_value = item, names[item]
            else:
                member_name, member_value = item
            classdict[member_name] = member_value
        if module is None:
            try:
                module = sys._getframemodulename(2)
            except (AttributeError, ValueError):
                module = None
        if module is not None:
            classdict['__module__'] = module
        if qualname is not None:
            classdict['__qualname__'] = qualname
        if boundary is not None:
            result = metacls(class_name, bases, classdict, boundary=boundary)
        else:
            result = metacls(class_name, bases, classdict)
        return result

    def _convert_(cls, name, module, filter, source=None, *, boundary=None, as_global=False):
        """
        Create a new Enum subclass that replaces a collection of global constants
        """
        module_globals = sys.modules[module].__dict__
        if source:
            source = source.__dict__
        else:
            source = module_globals
        members = [(member, value) for member, value in source.items() if filter(member)]
        try:
            members.sort(key=lambda t: (t[1], t[0]))
        except TypeError:
            members.sort(key=lambda t: t[0])
        new_cls = cls._create_(name, members, module=module, boundary=boundary)
        target = sys.modules[module]
        for member_name, member_value in new_cls.__members__.items():
            setattr(target, member_name, member_value)
        setattr(target, name, new_cls)
        return new_cls

    def __iter__(cls) -> object:
        result = iter([cls._member_map_[name] for name in cls._member_names_])
        return result

    def __reversed__(cls) -> object:
        result = iter([cls._member_map_[name] for name in reversed(cls._member_names_)])
        return result

    def __len__(cls) -> int:
        result = len(cls._member_names_)
        return result

    def __bool__(cls) -> bool:
        return True

    def __contains__(cls, value: object) -> bool:
        if isinstance(value, cls):
            return True
        for candidate in cls._member_map_.values():
            if candidate._value_ == value:
                return True
        return False

    def __getitem__(cls, name: str) -> "Enum":
        result = cls._member_map_[name]
        return result

    def __repr__(cls) -> str:
        if "_internal_" in cls.__dict__:
            text = f"<enum {cls.__name__!r}>"
            return text
        if hasattr(cls, "_finish_flag_"):
            text = f"<flag {cls.__name__!r}>"
            return text
        text = f"<enum {cls.__name__!r}>"
        return text


EnumMeta = EnumType


class Enum(metaclass=EnumType):
    """
        Base class for enumerations.
    """

    _internal_ = True

    _member_names_ = []
    _member_map_ = {}
    _value2member_map_ = {}
    _ignore_ = []

    def __init_subclass__(cls, boundary: object = None, **kwds: object) -> None:
        super().__init_subclass__(**kwds)
        member_names = []
        member_map = {}
        value_map = {}
        type.__setattr__(cls, "_member_names_", member_names)
        type.__setattr__(cls, "_member_map_", member_map)
        type.__setattr__(cls, "_value2member_map_", value_map)
        type.__setattr__(cls, "__members__", member_map)
        type.__setattr__(cls, "_unhashable_values_", [])
        for base in cls.__mro__[1:]:
            existing = base.__dict__.get("_member_names_")
            if existing is not None and len(existing) > 0 and base is not Enum:
                err_msg = f"<enum {cls.__name__!r}> cannot extend {base!r}"
                raise TypeError(err_msg)
        ignore = cls.__dict__.get("_ignore_", [])
        if isinstance(ignore, str):
            ignore = ignore.replace(",", " ").split()
        candidates = []
        for name, value in list(cls.__dict__.items()):
            if name in ignore or name == "_ignore_":
                if name in cls.__dict__ and name != "_ignore_":
                    type.__delattr__(cls, name)
                continue
            if isinstance(value, nonmember):
                type.__setattr__(cls, name, value.value)
                continue
            if isinstance(value, member):
                candidates.append((name, value.value))
                continue
            if _is_dunder(name=name) or _is_sunder(name=name) or _is_private(cls_name=cls.__name__, name=name):
                continue
            if _is_descriptor(obj=value) or callable(value) and not isinstance(value, auto):
                continue
            candidates.append((name, value))
        last_values = []
        for name, value in candidates:
            if isinstance(value, auto):
                value = cls._generate_next_value_(name, 1, len(last_values), list(last_values))
            elif isinstance(value, tuple) and any(isinstance(v, auto) for v in value):
                parts = []
                for v in value:
                    if isinstance(v, auto):
                        v = cls._generate_next_value_(name, 1, len(last_values), list(last_values))
                    parts.append(v)
                value = tuple(parts)
            last_values.append(value)
            cls._add_member_(name, value)
        # As CPython: a __new__ the enum defines made its members; it is kept
        # as __new_member__ (for subclasses), and Enum.__new__, which looks
        # members up by value, takes its place.
        custom_new = cls.__dict__.get("__new__")
        if custom_new is not None and "_internal_" not in cls.__dict__ and not isinstance(custom_new, type(len)):
            type.__setattr__(cls, "__new_member__", custom_new)
            type.__setattr__(cls, "__new__", Enum.__dict__["__new__"])
        finish = getattr(cls, "_finish_flag_", None)
        if finish is not None:
            finish()
        return

    @classmethod
    def _add_member_(cls, name: str, value: object) -> None:
        """
            Creates (or aliases) the member called name.
        """
        for existing in cls._member_map_.values():
            if existing._value_ == value:
                cls._member_map_[name] = existing
                type.__setattr__(cls, name, existing)
                return
        args = value if isinstance(value, tuple) else (value,)
        new_fn = cls.__dict__.get("__new__")
        if new_fn is None:
            for base in cls.__mro__[1:]:
                if "__new_member__" in base.__dict__:
                    new_fn = base.__dict__["__new_member__"]
                    break
                if "__new__" in base.__dict__ and "_internal_" not in base.__dict__:
                    new_fn = base.__dict__["__new__"]
                    break
        member_type = cls._member_type_()
        if new_fn is not None and not isinstance(new_fn, type(len)):
            # The enum's own __new__ (or a mixin's) makes the member.
            enum_member = new_fn(cls, *args)
        elif member_type is object:
            enum_member = object.__new__(cls)
        else:
            enum_member = member_type.__new__(cls, *args)
        if not hasattr(enum_member, "_value_"):
            if member_type is object:
                enum_member._value_ = value
            else:
                enum_member._value_ = member_type(*args)
        enum_member._name_ = name
        enum_member.__objclass__ = cls
        init = getattr(cls, "__init__", None)
        if init is not None and init is not Enum.__init__:
            enum_member.__init__(*args)
        cls._member_names_.append(name)
        cls._member_map_[name] = enum_member
        try:
            cls._value2member_map_[enum_member._value_] = enum_member
        except TypeError:
            cls._unhashable_values_.append(enum_member._value_)
        type.__setattr__(cls, name, enum_member)
        return

    @classmethod
    def _member_type_(cls) -> type:
        """
            The builtin data type members inherit from (object for plain enums).
        """
        for base in cls.__mro__:
            if base in (int, str, float):
                return base
        return object

    @staticmethod
    def _generate_next_value_(name: str, start: int, count: int, last_values: list) -> object:
        if len(last_values) == 0:
            return start
        for value in reversed(last_values):
            try:
                result = value + 1
                return result
            except TypeError:
                continue
        err_msg = f"unable to sort non-numeric values"
        raise TypeError(err_msg)

    def __new__(cls, value: object = None, *args: object) -> "Enum":
        if type(value) is cls:
            return value
        lookup = cls.__dict__.get("_value2member_map_", {})
        try:
            if value in lookup:
                result = lookup[value]
                return result
        except TypeError:
            pass
        for candidate in cls._member_map_.values():
            if candidate._value_ == value:
                return candidate
        missing = cls._missing_(value)
        if isinstance(missing, cls):
            return missing
        err_msg = f"{value!r} is not a valid {cls.__qualname__}"
        raise ValueError(err_msg)

    def __init__(self, *args: object, **kwds: object):
        pass

    @classmethod
    def _missing_(cls, value: object) -> object:
        return None

    @_builtin_property
    def name(self) -> str:
        """
            The member's name.
        """
        result = self._name_
        return result

    @_builtin_property
    def value(self) -> object:
        """
            The member's value.
        """
        result = self._value_
        return result

    def __repr__(self) -> str:
        value_repr = type(self)._value_repr_(self._value_)
        text = f"<{type(self).__name__}.{self._name_}: {value_repr}>"
        return text

    @classmethod
    def _value_repr_(cls, value: object) -> str:
        member_type = cls._member_type_()
        if member_type is object:
            result = repr(value)
            return result
        result = member_type.__repr__(value)
        return result

    def __str__(self) -> str:
        text = f"{type(self).__name__}.{self._name_}"
        return text

    def __format__(self, format_spec: str) -> str:
        result = format(str(self), format_spec)
        return result

    def __hash__(self) -> int:
        result = hash(self._name_)
        return result

    def __reduce_ex__(self, proto: int) -> tuple:
        result = (type(self), (self._value_,))
        return result

    def __copy__(self) -> "Enum":
        return self

    def __deepcopy__(self, memo: dict) -> "Enum":
        return self

    def __dir__(self) -> list:
        names = ["__class__", "__doc__", "__eq__", "__hash__", "__module__", "name", "value"]
        result = sorted(names)
        return result

    @classmethod
    def _members_(cls) -> dict:
        result = dict(cls._member_map_)
        return result


class ReprEnum(Enum):
    """
        Enum whose str() and format() are those of the member's data type.
    """

    _internal_ = True

    def __str__(self) -> str:
        member_type = type(self)._member_type_()
        if member_type is object:
            result = Enum.__str__(self)
            return result
        result = member_type.__str__(self._value_)
        return result

    def __format__(self, format_spec: str) -> str:
        member_type = type(self)._member_type_()
        if member_type is object:
            result = Enum.__format__(self, format_spec)
            return result
        result = format(self._value_, format_spec)
        return result


class IntEnum(int, ReprEnum):
    """
        Enum whose members are also ints.
    """

    _internal_ = True

    def __hash__(self) -> int:
        result = hash(self._value_)
        return result


class StrEnum(str, ReprEnum):
    """
        Enum whose members are also strs.
    """

    _internal_ = True

    @staticmethod
    def _generate_next_value_(name: str, start: int, count: int, last_values: list) -> str:
        result = name.lower()
        return result

    def __hash__(self) -> int:
        result = hash(self._value_)
        return result


class FlagBoundary(StrEnum):
    STRICT = auto()
    CONFORM = auto()
    EJECT = auto()
    KEEP = auto()


STRICT = FlagBoundary.STRICT
CONFORM = FlagBoundary.CONFORM
EJECT = FlagBoundary.EJECT
KEEP = FlagBoundary.KEEP


class Flag(Enum):
    """
        Enum whose members can be combined with the bitwise operators.
    """

    _internal_ = True

    @staticmethod
    def _generate_next_value_(name: str, start: int, count: int, last_values: list) -> int:
        if len(last_values) == 0:
            return start
        high = max(last_values)
        result = 1 << high.bit_length() if high > 0 else 1
        return result

    @classmethod
    def _finish_flag_(cls) -> None:
        all_bits = 0
        for name in cls._member_names_:
            all_bits = all_bits | cls._member_map_[name]._value_
        type.__setattr__(cls, "_all_bits_", all_bits)
        return

    @classmethod
    def _missing_(cls, value: object) -> object:
        if not isinstance(value, int):
            return None
        all_bits = cls.__dict__.get("_all_bits_", 0)
        if value < 0 or value & ~all_bits != 0:
            if issubclass(cls, int):
                pseudo = int.__new__(cls, value)
            else:
                return None
        elif issubclass(cls, int):
            pseudo = int.__new__(cls, value)
        else:
            pseudo = object.__new__(cls)
        pseudo._value_ = value
        names = [name for name in cls._member_names_
                 if cls._member_map_[name]._value_ != 0
                 and cls._member_map_[name]._value_ & value == cls._member_map_[name]._value_
                 and _is_single_bit(value=cls._member_map_[name]._value_)]
        pseudo._name_ = "|".join(names) if len(names) > 0 else None
        if value == 0:
            pseudo._name_ = None
        return pseudo

    def _members_in_(self) -> list:
        """
            The canonical single-bit members contained in this flag.
        """
        cls = type(self)
        result = [cls._member_map_[name] for name in cls._member_names_
                  if _is_single_bit(value=cls._member_map_[name]._value_)
                  and cls._member_map_[name]._value_ & self._value_ != 0]
        return result

    def __iter__(self):
        for flag_member in self._members_in_():
            yield flag_member

    def __len__(self) -> int:
        result = len(self._members_in_())
        return result

    def __contains__(self, other: object) -> bool:
        if not isinstance(other, type(self)):
            err_msg = f"unsupported operand type(s) for 'in': {type(other).__qualname__!r} and {type(self).__qualname__!r}"
            raise TypeError(err_msg)
        result = other._value_ & self._value_ == other._value_
        return result

    def __bool__(self) -> bool:
        result = self._value_ != 0
        return result

    def __or__(self, other: object) -> "Flag":
        cls = type(self)
        if isinstance(other, cls):
            other_value = other._value_
        elif isinstance(other, int) and issubclass(cls, int):
            other_value = other
        else:
            return NotImplemented
        result = cls(self._value_ | other_value)
        return result

    def __and__(self, other: object) -> "Flag":
        cls = type(self)
        if isinstance(other, cls):
            other_value = other._value_
        elif isinstance(other, int) and issubclass(cls, int):
            other_value = other
        else:
            return NotImplemented
        result = cls(self._value_ & other_value)
        return result

    def __xor__(self, other: object) -> "Flag":
        cls = type(self)
        if isinstance(other, cls):
            other_value = other._value_
        elif isinstance(other, int) and issubclass(cls, int):
            other_value = other
        else:
            return NotImplemented
        result = cls(self._value_ ^ other_value)
        return result

    __ror__ = __or__
    __rand__ = __and__
    __rxor__ = __xor__

    def __invert__(self) -> "Flag":
        cls = type(self)
        all_bits = cls.__dict__.get("_all_bits_", 0)
        result = cls(all_bits & ~self._value_)
        return result

    def __eq__(self, other: object) -> bool:
        if isinstance(other, Flag):
            result = type(self) is type(other) and self._value_ == other._value_
            return result
        if isinstance(self, int):
            result = self._value_ == other
            return result
        return NotImplemented

    def __hash__(self) -> int:
        result = hash(self._value_)
        return result

    def __repr__(self) -> str:
        cls = type(self)
        value_repr = cls._value_repr_(self._value_)
        if self._name_ is None:
            text = f"<{cls.__name__}: {value_repr}>"
            return text
        text = f"<{cls.__name__}.{self._name_}: {value_repr}>"
        return text

    def __str__(self) -> str:
        cls = type(self)
        if self._name_ is None:
            text = f"{cls.__name__}({self._value_!r})"
            return text
        text = f"{cls.__name__}.{self._name_}"
        return text


def _is_single_bit(value: int) -> bool:
    result = value > 0 and value & (value - 1) == 0
    return result


class IntFlag(int, ReprEnum, Flag):
    """
        Flag whose members are also ints.
    """

    _internal_ = True

    def __str__(self) -> str:
        result = str(self._value_)
        return result

    def __format__(self, format_spec: str) -> str:
        result = format(self._value_, format_spec)
        return result


def unique(enumeration: type) -> type:
    """
        Class decorator that rejects enumerations with aliases.

        :param enumeration: The enum class.

        :returns: The class.
        :raises: ValueError
    """
    duplicates = []
    for name, enum_member in enumeration._member_map_.items():
        if name != enum_member._name_:
            duplicates.append((name, enum_member._name_))
    if len(duplicates) > 0:
        details = ", ".join(f"{alias} -> {name}" for alias, name in duplicates)
        err_msg = f"duplicate values found in {enumeration!r}: {details}"
        raise ValueError(err_msg)
    return enumeration


class EnumCheck(StrEnum):
    CONTINUOUS = "no skipped integer values"
    NAMED_FLAGS = "multi-flag aliases may not contain unnamed flags"
    UNIQUE = "one name per value"


CONTINUOUS = EnumCheck.CONTINUOUS
NAMED_FLAGS = EnumCheck.NAMED_FLAGS
UNIQUE = EnumCheck.UNIQUE


def verify(*checks: object) -> object:
    """
        Class decorator checking constraints; only UNIQUE is enforced.

        :param checks: EnumCheck members.

        :returns: The decorator.
    """
    def decorator(enumeration: type) -> type:
        if UNIQUE in checks:
            unique(enumeration=enumeration)
        return enumeration
    return decorator


def global_enum(cls: type) -> type:
    """
        Accepted for compatibility; returns the class unchanged.

        :param cls: The enum class.

        :returns: The class.
    """
    return cls
