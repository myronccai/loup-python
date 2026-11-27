"""
    Enumerations, following CPython 3.12's enum module.

    loup-python has no metaclasses, so members are created by
    Enum.__init_subclass__ and class-level behaviour (iteration, len, in,
    repr, reversed) comes from the runtime's __class_iter__-style hooks.
"""

__all__ = ["EnumType", "EnumMeta", "Enum", "IntEnum", "StrEnum", "Flag",
           "IntFlag", "ReprEnum", "auto", "unique", "property", "verify",
           "member", "nonmember", "global_enum", "EnumCheck", "FlagBoundary",
           "UNIQUE", "CONTINUOUS", "NAMED_FLAGS", "STRICT", "CONFORM", "EJECT",
           "KEEP"]

_builtin_property = property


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
        Placeholder for the enum metaclass (metaclasses are not supported).
    """


EnumMeta = EnumType


class Enum:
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
                if "__new__" in base.__dict__ and "_internal_" not in base.__dict__:
                    new_fn = base.__dict__["__new__"]
                    break
        member_type = cls._member_type_()
        if new_fn is not None and not isinstance(new_fn, type(len)) and cls._member_type_new_ is not None:
            enum_member = cls._member_type_new_(cls, *args)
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

    _member_type_new_ = None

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
    def __class_iter__(cls) -> list:
        result = [cls._member_map_[name] for name in cls._member_names_]
        return result

    @classmethod
    def __class_reversed__(cls) -> list:
        result = [cls._member_map_[name] for name in reversed(cls._member_names_)]
        return result

    @classmethod
    def __class_len__(cls) -> int:
        result = len(cls._member_names_)
        return result

    @classmethod
    def __class_contains__(cls, value: object) -> bool:
        if isinstance(value, cls):
            return True
        for candidate in cls._member_map_.values():
            if candidate._value_ == value:
                return True
        return False

    @classmethod
    def __class_getitem__(cls, name: str) -> "Enum":
        result = cls._member_map_[name]
        return result

    @classmethod
    def __class_repr__(cls) -> str:
        if "_internal_" in cls.__dict__:
            text = f"<enum {cls.__name__!r}>"
            return text
        if hasattr(cls, "_finish_flag_"):
            text = f"<flag {cls.__name__!r}>"
            return text
        text = f"<enum {cls.__name__!r}>"
        return text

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
