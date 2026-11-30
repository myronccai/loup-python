"""
    The builtin BaseExceptionGroup and ExceptionGroup (PEP 654), written in
    Python after Objects/exceptions.c. loup-python makes them builtins the
    first time a program names either (Interp.intrinsicGlobal), so programs
    that never use them do not load this module.

    loup-python has no `except*` (specs/python-subset.md, deviation 1): the
    groups can be raised, caught with `except`, split and derived.
"""

from types import GenericAlias as _GenericAlias


def _matcher(condition):
    """
        The test split() and subgroup() apply to each exception.

        :param condition: An exception type, a tuple of them, or a callable.

        :returns: A function of an exception giving a bool.
        :raises: TypeError
    """
    if isinstance(condition, type) and issubclass(condition, BaseException):
        return lambda exc: isinstance(exc, condition)
    if isinstance(condition, tuple) and all(isinstance(c, type) and issubclass(c, BaseException) for c in condition):
        return lambda exc: isinstance(exc, condition)
    if callable(condition) and not isinstance(condition, type):
        return condition
    raise TypeError("expected an exception type, a tuple of exception types, or a callable (other than a class)")


class BaseExceptionGroup(BaseException):
    """A combination of multiple unrelated exceptions."""

    def __new__(cls, *args, **kwargs):
        if len(args) != 2:
            raise TypeError(f"BaseExceptionGroup.__new__() takes exactly 2 arguments ({len(args)} given)")
        message, exceptions = args
        if not isinstance(message, str):
            raise TypeError(f"BaseExceptionGroup.__new__() argument 1 must be str, not {type(message).__name__}")
        if isinstance(exceptions, (set, frozenset, dict)) or not hasattr(exceptions, "__getitem__") \
                or not hasattr(exceptions, "__len__"):
            raise TypeError("second argument (exceptions) must be a sequence")
        excs = tuple(exceptions)
        if len(excs) == 0:
            raise ValueError("second argument (exceptions) must be a non-empty sequence")
        nested_base = False
        for index, exc in enumerate(excs):
            if not isinstance(exc, BaseException):
                raise ValueError(f"Item {index} of second argument (exceptions) is not an exception")
            if not isinstance(exc, Exception):
                nested_base = True
        if cls is BaseExceptionGroup:
            if nested_base is False:
                cls = ExceptionGroup
        elif issubclass(cls, Exception) and nested_base is True:
            raise TypeError("Cannot nest BaseExceptions in an ExceptionGroup")
        self = BaseException.__new__(cls, message, exceptions)
        self._message = message
        self._exceptions = excs
        return self

    def __init__(self, *args, **kwargs):
        BaseException.__init__(self, *args)

    @property
    def message(self):
        """exception message"""
        return self._message

    @property
    def exceptions(self):
        """nested exceptions"""
        return self._exceptions

    def __str__(self):
        count = len(self._exceptions)
        plural = "" if count == 1 else "s"
        return f"{self._message} ({count} sub-exception{plural})"

    def derive(self, excs, /):
        return BaseExceptionGroup(self._message, excs)

    def _derive_and_copy(self, excs):
        """
            A group of excs made with derive(), with this group's cause,
            context, traceback and notes.
        """
        group = self.derive(excs)
        group.__cause__ = self.__cause__
        group.__context__ = self.__context__
        group.__traceback__ = self.__traceback__
        notes = getattr(self, "__notes__", None)
        if notes is not None:
            group.__notes__ = list(notes)
        return group

    def _split(self, test):
        if test(self):
            return (self, None)
        matched = []
        rest = []
        for exc in self._exceptions:
            if isinstance(exc, BaseExceptionGroup):
                sub_match, sub_rest = exc._split(test)
                if sub_match is not None:
                    matched.append(sub_match)
                if sub_rest is not None:
                    rest.append(sub_rest)
            elif test(exc):
                matched.append(exc)
            else:
                rest.append(exc)
        match_group = self._derive_and_copy(matched) if len(matched) > 0 else None
        rest_group = self._derive_and_copy(rest) if len(rest) > 0 else None
        return (match_group, rest_group)

    def split(self, matcher_value, /):
        return self._split(_matcher(matcher_value))

    def subgroup(self, matcher_value, /):
        return self._split(_matcher(matcher_value))[0]

    __class_getitem__ = classmethod(_GenericAlias)


class ExceptionGroup(BaseExceptionGroup, Exception):
    pass


BaseExceptionGroup.__module__ = "builtins"
ExceptionGroup.__module__ = "builtins"
