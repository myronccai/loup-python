"""
    loup-python's version of the C types behind template strings (PEP 750,
    Objects/templateobject.c and Objects/interpolationobject.c): Template
    and Interpolation, which string.templatelib gets as the types of a
    t-string and its interpolations. They report string.templatelib as
    their module.

    _make is what the parser's code for a t-string calls, through the name
    `.templatelib`, which no Python code can spell.
"""

_MISSING = object()


def _readonly(obj: object, name: str, fields: tuple) -> None:
    """
        Refuses an attribute assignment, as CPython's C types do.

        :param obj: The object.
        :param name: The attribute.
        :param fields: The object's read-only attributes.

        :raises: AttributeError
    """
    if name in fields:
        raise AttributeError("readonly attribute")
    msg = f"'string.templatelib.{type(obj).__name__}' object has no attribute '{name}' and no __dict__ for setting new attributes"
    raise AttributeError(msg)


class Interpolation:
    """Interpolation object"""

    __match_args__ = ("value", "expression", "conversion", "format_spec")

    def __new__(cls, value: object, expression: str = "", conversion: object = None,
                format_spec: str = "") -> "Interpolation":
        if not isinstance(expression, str):
            msg = f"Interpolation() argument 'expression' must be str, not {type(expression).__name__}"
            raise TypeError(msg)
        if conversion is not None and conversion not in ("s", "r", "a"):
            raise ValueError("Interpolation() argument 'conversion' must be one of 's', 'a' or 'r'")
        if not isinstance(format_spec, str):
            msg = f"Interpolation() argument 'format_spec' must be str, not {type(format_spec).__name__}"
            raise TypeError(msg)
        result = _interpolation(value=value, expression=expression, conversion=conversion, format_spec=format_spec)
        return result

    def __init_subclass__(cls, **kwargs: object) -> None:
        raise TypeError("type 'string.templatelib.Interpolation' is not an acceptable base type")

    @property
    def value(self) -> object:
        return object.__getattribute__(self, "_value")

    @property
    def expression(self) -> str:
        return object.__getattribute__(self, "_expression")

    @property
    def conversion(self) -> object:
        return object.__getattribute__(self, "_conversion")

    @property
    def format_spec(self) -> str:
        return object.__getattribute__(self, "_format_spec")

    def __setattr__(self, name: str, value: object) -> None:
        _readonly(obj=self, name=name, fields=Interpolation.__match_args__)

    def __repr__(self) -> str:
        text = f"Interpolation({self.value!r}, {self.expression!r}, {self.conversion!r}, {self.format_spec!r})"
        return text

    def __reduce__(self) -> tuple:
        result = (Interpolation, (self.value, self.expression, self.conversion, self.format_spec))
        return result

    def __class_getitem__(cls, item: object) -> object:
        import types
        result = types.GenericAlias(cls, item)
        return result


def _interpolation(value: object, expression: str, conversion: object, format_spec: str) -> Interpolation:
    """
        A new Interpolation, its arguments already checked.

        :returns: The interpolation.
    """
    obj = object.__new__(Interpolation)
    object.__setattr__(obj, "_value", value)
    object.__setattr__(obj, "_expression", expression)
    object.__setattr__(obj, "_conversion", conversion)
    object.__setattr__(obj, "_format_spec", format_spec)
    return obj


class Template:
    """Template object"""

    def __new__(cls, *args: object) -> "Template":
        strings = []
        interpolations = []
        last_was_str = False
        for arg in args:
            if isinstance(arg, str):
                if last_was_str:
                    strings[-1] = strings[-1] + arg
                else:
                    strings.append(arg)
                last_was_str = True
            elif isinstance(arg, Interpolation):
                if not last_was_str:
                    strings.append("")
                interpolations.append(arg)
                last_was_str = False
            else:
                msg = f"Template.__new__ *args need to be of type 'str' or 'Interpolation', got {type(arg).__name__}"
                raise TypeError(msg)
        if not last_was_str:
            strings.append("")
        result = _template(strings=tuple(strings), interpolations=tuple(interpolations))
        return result

    def __init_subclass__(cls, **kwargs: object) -> None:
        raise TypeError("type 'string.templatelib.Template' is not an acceptable base type")

    @property
    def strings(self) -> tuple:
        return object.__getattribute__(self, "_strings")

    @property
    def interpolations(self) -> tuple:
        return object.__getattribute__(self, "_interpolations")

    @property
    def values(self) -> tuple:
        result = tuple(i.value for i in self.interpolations)
        return result

    def __setattr__(self, name: str, value: object) -> None:
        _readonly(obj=self, name=name, fields=("strings", "interpolations", "values"))

    def __iter__(self) -> object:
        strings = self.strings
        interpolations = self.interpolations
        for k in range(len(strings)):
            if strings[k] != "":
                yield strings[k]
            if k < len(interpolations):
                yield interpolations[k]

    def __add__(self, other: object) -> "Template":
        if not isinstance(other, Template):
            msg = f'can only concatenate string.templatelib.Template (not "{type(other).__name__}") to string.templatelib.Template'
            raise TypeError(msg)
        left = self.strings
        right = other.strings
        strings = left[:-1] + (left[-1] + right[0],) + right[1:]
        result = _template(strings=strings, interpolations=self.interpolations + other.interpolations)
        return result

    def __radd__(self, other: object) -> "Template":
        if isinstance(other, str):
            raise TypeError('can only concatenate str (not "string.templatelib.Template") to str')
        return NotImplemented

    def __repr__(self) -> str:
        text = f"Template(strings={self.strings!r}, interpolations={self.interpolations!r})"
        return text

    def __reduce__(self) -> tuple:
        from string.templatelib import _template_unpickle
        result = (_template_unpickle, (self.strings, self.interpolations))
        return result

    def __class_getitem__(cls, item: object) -> object:
        import types
        result = types.GenericAlias(cls, item)
        return result


def _template(strings: tuple, interpolations: tuple) -> Template:
    """
        A new Template from its strings (one more than the interpolations).

        :returns: The template.
    """
    obj = object.__new__(Template)
    object.__setattr__(obj, "_strings", strings)
    object.__setattr__(obj, "_interpolations", interpolations)
    return obj


for _cls in (Template, Interpolation):
    _cls.__module__ = "string.templatelib"
del _cls


def _make(strings: tuple, values: tuple, expressions: tuple, conversions: tuple, specs: tuple) -> Template:
    """
        The Template a t-string makes.

        :param strings: The literal parts, one more than the interpolations.
        :param values: Each interpolation's value.
        :param expressions: Each one's source text.
        :param conversions: Each one's conversion ('s', 'r', 'a' or None).
        :param specs: Each one's format spec, its nested fields evaluated.

        :returns: The template.
    """
    interpolations = []
    for k in range(len(values)):
        interpolations.append(_interpolation(value=values[k], expression=expressions[k], conversion=conversions[k],
                                             format_spec=specs[k]))
    result = _template(strings=strings, interpolations=tuple(interpolations))
    return result
