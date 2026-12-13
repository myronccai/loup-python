"""
    The builtin BaseExceptionGroup and ExceptionGroup (PEP 654), written in
    Python after Objects/exceptions.c. loup-python makes them builtins the
    first time a program names either (Interp.intrinsicGlobal), so programs
    that never use them do not load this module.

    _StarState runs `except*` clauses for the interpreter
    (Interp.handleExcStar), as CPython's _PyEval_ExceptionGroupMatch and
    _PyExc_PrepReraiseStar do.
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
        BaseException.__init__(self, *args, **kwargs)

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


def _check_star_type(kind):
    """
        The type of an except* clause must be an exception class, or a tuple
        of them, and no exception group (_PyEval_CheckExceptStarTypeValid).
    """
    kinds = kind if isinstance(kind, tuple) else (kind,)
    for one in kinds:
        if not isinstance(one, type) or not issubclass(one, BaseException):
            raise TypeError("catching classes that do not inherit from BaseException is not allowed")
    for one in kinds:
        if issubclass(one, BaseExceptionGroup):
            raise TypeError("catching ExceptionGroup with except* is not allowed. Use except instead.")


def _leaf_ids(exc, ids):
    if isinstance(exc, BaseExceptionGroup):
        for inner in exc.exceptions:
            _leaf_ids(inner, ids)
    else:
        ids.add(id(exc))


class _StarState:
    """
        One run of a try statement's except* clauses: the exception left to
        match, the parts the clauses matched, and what they raised.
    """

    def __init__(self, exc):
        self.orig = exc
        self.rest = exc
        self.matches = []
        self.excs = []

    def match(self, kind):
        """
            The part of what is left that kind matches (None when none), which
            is then no longer left. A naked exception that matches is wrapped
            in a group of one, whose traceback the interpreter starts at the
            except* clause.
        """
        _check_star_type(kind)
        rest = self.rest
        if rest is None:
            return None
        if not isinstance(rest, BaseExceptionGroup):
            if not isinstance(rest, kind):
                return None
            wrapped = BaseExceptionGroup("", (rest,))
            self.rest = None
            self.matches.append(wrapped)
            return wrapped
        matched, rest = rest.split(kind)
        self.rest = rest
        if matched is not None:
            self.matches.append(matched)
        return matched

    def raised(self, exc):
        """
            Records what a clause raised (the part it matched, for a bare raise).
        """
        self.excs.append(exc)

    def _is_reraise(self, exc):
        if exc is self.orig or exc is self.rest:
            return True
        for part in self.matches:
            if exc is part:
                return True
        return False

    def result(self):
        """
            The exception to raise after the clauses, or None when they handled
            everything: the unmatched rest and the parts clauses re-raised keep
            the original group's structure; newly raised exceptions are grouped
            with it.
        """
        excs = list(self.excs)
        if self.rest is not None:
            excs.append(self.rest)
        if len(excs) == 0:
            return None
        orig = self.orig
        if not isinstance(orig, BaseExceptionGroup):
            # A naked exception: at most one clause ran.
            return excs[0]
        raised = []
        reraised = []
        for exc in excs:
            if self._is_reraise(exc):
                reraised.append(exc)
            else:
                raised.append(exc)
        kept = None
        if len(reraised) > 0:
            ids = set()
            for exc in reraised:
                _leaf_ids(exc, ids)
            kept = orig.split(lambda leaf: id(leaf) in ids)[0]
        if len(raised) == 0:
            return kept
        if kept is not None:
            raised.append(kept)
        if len(raised) > 1:
            return ExceptionGroup("", raised)
        return raised[0]
