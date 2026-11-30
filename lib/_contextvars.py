"""
    loup-python's version of CPython's C module _contextvars
    (Python/context.c, PEP 567): ContextVar, Token, Context and
    copy_context, which CPython's contextvars module imports.

    A Context holds an immutable mapping from variables to values. Setting a
    variable replaces the current context's mapping with a new one, so
    contexts copied earlier keep theirs, as with CPython's HAMT. loup-python
    has one thread, so there is one current context.
"""

__all__ = ("Context", "ContextVar", "Token", "copy_context")

_MISSING = object()


def _no_attribute(obj: object, name: str, readonly: tuple) -> None:
    """
        Refuses an attribute assignment, as CPython's C types do.

        :param obj: The object.
        :param name: The attribute.
        :param readonly: The object's read-only attributes.

        :raises: AttributeError
    """
    if name in readonly:
        raise AttributeError("readonly attribute")
    msg = f"'_contextvars.{type(obj).__name__}' object has no attribute '{name}' and no __dict__ for setting new attributes"
    raise AttributeError(msg)


class _Iterator:
    """
        The iterator Context.keys(), values(), items() and iter() return.
    """

    def __init__(self, items: list) -> None:
        object.__setattr__(self, "_items", items)
        object.__setattr__(self, "_index", 0)
        return

    def __iter__(self) -> "_Iterator":
        return self

    def __next__(self) -> object:
        items = object.__getattribute__(self, "_items")
        index = object.__getattribute__(self, "_index")
        if index >= len(items):
            raise StopIteration
        object.__setattr__(self, "_index", index + 1)
        item = items[index]
        return item

    def __repr__(self) -> str:
        text = f"<{type(self).__name__} object at 0x{id(self):x}>"
        return text


class _KeysIterator(_Iterator):
    pass


class _ValuesIterator(_Iterator):
    pass


class _ItemsIterator(_Iterator):
    pass


# The names CPython's iterator types print with.
_KeysIterator.__name__ = _KeysIterator.__qualname__ = "keys"
_ValuesIterator.__name__ = _ValuesIterator.__qualname__ = "values"
_ItemsIterator.__name__ = _ItemsIterator.__qualname__ = "items"


class Context:

    def __new__(cls, *args: object, **kwargs: object) -> "Context":
        if len(args) > 0 or len(kwargs) > 0:
            raise TypeError("Context() does not accept any arguments")
        result = _new_context(data={})
        return result

    def __init_subclass__(cls, **kwargs: object) -> None:
        raise TypeError("type '_contextvars.Context' is not an acceptable base type")

    def __setattr__(self, name: str, value: object) -> None:
        _no_attribute(obj=self, name=name, readonly=())

    def run(self, callable, /, *args, **kwargs):
        global _current
        if object.__getattribute__(self, "_entered") is True:
            raise RuntimeError(f"cannot enter context: {self!r} is already entered")
        previous = _current
        object.__setattr__(self, "_entered", True)
        _current = self
        try:
            result = callable(*args, **kwargs)
        finally:
            _current = previous
            object.__setattr__(self, "_entered", False)
        return result

    def copy(self):
        """Return a shallow copy of the context object."""
        result = _new_context(data=_data_of(context=self))
        return result

    def get(self, key, default=None, /):
        """Return the value for `key` if `key` has the value in the context object.

        If `key` does not exist, return `default`.  If `default` is not
        given, return None."""
        _check_key(key=key)
        data = _data_of(context=self)
        value = data.get(key, default)
        return value

    def keys(self):
        """Return a list of all variables in the context object."""
        result = _KeysIterator(list(_data_of(context=self)))
        return result

    def values(self):
        """Return a list of all variables' values in the context object."""
        result = _ValuesIterator(list(_data_of(context=self).values()))
        return result

    def items(self):
        """Return all variables and their values in the context object.

        The result is returned as a list of 2-tuples (variable, value)."""
        result = _ItemsIterator(list(_data_of(context=self).items()))
        return result

    def __getitem__(self, key):
        _check_key(key=key)
        data = _data_of(context=self)
        if key not in data:
            raise KeyError(key)
        value = data[key]
        return value

    def __contains__(self, key):
        _check_key(key=key)
        found = key in _data_of(context=self)
        return found

    def __len__(self):
        count = len(_data_of(context=self))
        return count

    def __iter__(self):
        result = _KeysIterator(list(_data_of(context=self)))
        return result

    def __eq__(self, other):
        if isinstance(other, Context) is False:
            return NotImplemented
        same = _data_of(context=self) == _data_of(context=other)
        return same

    __hash__ = None


def _new_context(data: dict) -> Context:
    """
        A new Context holding the mapping data (which it does not change).

        :param data: The variables and their values.

        :returns: The context.
    """
    context = object.__new__(Context)
    object.__setattr__(context, "_data", data)
    object.__setattr__(context, "_entered", False)
    return context


def _data_of(context: Context) -> dict:
    """
        The mapping a context holds.

        :param context: The context.

        :returns: Its dict, which must not be changed.
    """
    data = object.__getattribute__(context, "_data")
    return data


def _check_key(key: object) -> None:
    """
        Refuses a Context key that is not a ContextVar.

        :param key: The key.

        :raises: TypeError
    """
    if isinstance(key, ContextVar) is False:
        raise TypeError(f"a ContextVar key was expected, got {key!r}")
    return


class ContextVar:

    def __new__(cls, *args, **kwargs):
        if len(args) > 1:
            raise TypeError(f"ContextVar() takes at most 1 positional argument ({len(args)} given)")
        for key in kwargs:
            if key != "default":
                raise TypeError(f"ContextVar() got an unexpected keyword argument '{key}'")
        if len(args) == 0:
            raise TypeError("ContextVar() takes exactly 1 positional argument (0 given)")
        name = args[0]
        if isinstance(name, str) is False:
            raise TypeError("context variable name must be a str")
        var = object.__new__(cls)
        object.__setattr__(var, "_name", name)
        object.__setattr__(var, "_default", kwargs.get("default", _MISSING))
        return var

    def __init_subclass__(cls, **kwargs: object) -> None:
        raise TypeError("type '_contextvars.ContextVar' is not an acceptable base type")

    @property
    def name(self):
        return object.__getattribute__(self, "_name")

    def __setattr__(self, name: str, value: object) -> None:
        _no_attribute(obj=self, name=name, readonly=("name",))

    def get(self, *args):
        """Return a value for the context variable for the current context.

        If there is no value for the variable in the current context, the
        method will:
         * return the value of the default argument of the method, if
           provided; or
         * return the default value for the context variable, if it was
           created with one; or
         * raise a LookupError."""
        if len(args) > 1:
            raise TypeError(f"get expected at most 1 argument, got {len(args)}")
        data = _data_of(context=_current)
        if self in data:
            value = data[self]
            return value
        if len(args) == 1:
            value = args[0]
            return value
        default = object.__getattribute__(self, "_default")
        if default is not _MISSING:
            return default
        raise LookupError(self)

    def set(self, value, /):
        """Call to set a new value for the context variable in the current context.

        The required value argument is the new value for the context
        variable.

        Returns a Token object that can be used to restore the variable to
        its previous value via the `ContextVar.reset()` method."""
        context = _current
        data = _data_of(context=context)
        old_value = data.get(self, Token.MISSING)
        new_data = dict(data)
        new_data[self] = value
        object.__setattr__(context, "_data", new_data)
        token = _new_token(context=context, var=self, old_value=old_value)
        return token

    def reset(self, token, /):
        """Reset the context variable.

        The variable is reset to the value it had before the
        `ContextVar.set()` that created the token was used."""
        if isinstance(token, Token) is False:
            raise TypeError(f"expected an instance of Token, got {token!r}")
        if object.__getattribute__(token, "_used") is True:
            raise RuntimeError(f"{token!r} has already been used once")
        if object.__getattribute__(token, "_var") is not self:
            raise ValueError(f"{token!r} was created by a different ContextVar")
        context = object.__getattribute__(token, "_context")
        if context is not _current:
            raise ValueError(f"{token!r} was created in a different Context")
        object.__setattr__(token, "_used", True)
        new_data = dict(_data_of(context=context))
        old_value = object.__getattribute__(token, "_old_value")
        if old_value is Token.MISSING:
            new_data.pop(self, None)
        else:
            new_data[self] = old_value
        object.__setattr__(context, "_data", new_data)
        return

    def __repr__(self):
        default = object.__getattribute__(self, "_default")
        shown = "" if default is _MISSING else f" default={default!r}"
        text = f"<ContextVar name={self.name!r}{shown} at 0x{id(self):x}>"
        return text

    def __hash__(self):
        value = object.__hash__(self)
        return value

    def __class_getitem__(cls, item):
        import types
        result = types.GenericAlias(cls, item)
        return result


class _MissingType:
    """
        Token.MISSING: the old value of a variable that had none.
    """

    def __repr__(self) -> str:
        return "<Token.MISSING>"


class Token:

    MISSING = _MissingType()

    def __new__(cls, *args, **kwargs):
        raise RuntimeError("Tokens can only be created by ContextVars")

    def __init_subclass__(cls, **kwargs: object) -> None:
        raise TypeError("type '_contextvars.Token' is not an acceptable base type")

    @property
    def var(self):
        return object.__getattribute__(self, "_var")

    @property
    def old_value(self):
        return object.__getattribute__(self, "_old_value")

    def __setattr__(self, name: str, value: object) -> None:
        _no_attribute(obj=self, name=name, readonly=("var", "old_value"))

    def __enter__(self):
        """Enter into Token context manager."""
        return self

    def __exit__(self, exc_type, exc_value, traceback, /):
        """Exit from Token context manager, restore the linked ContextVar."""
        self.var.reset(self)
        return None

    def __repr__(self):
        used = " used" if object.__getattribute__(self, "_used") is True else ""
        text = f"<Token{used} var={self.var!r} at 0x{id(self):x}>"
        return text

    def __class_getitem__(cls, item):
        import types
        result = types.GenericAlias(cls, item)
        return result


def _new_token(context: Context, var: ContextVar, old_value: object) -> Token:
    """
        A new Token for a ContextVar.set() in the given context.

        :param context: The context the variable was set in.
        :param var: The variable.
        :param old_value: Its value before, or Token.MISSING.

        :returns: The token.
    """
    token = object.__new__(Token)
    object.__setattr__(token, "_context", context)
    object.__setattr__(token, "_var", var)
    object.__setattr__(token, "_old_value", old_value)
    object.__setattr__(token, "_used", False)
    return token


def copy_context():
    result = _new_context(data=_data_of(context=_current))
    return result


# The context code runs in when no Context.run() is active.
_current = _new_context(data={})
