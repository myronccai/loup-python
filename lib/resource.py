# loup-python's version of CPython's C module resource
# (Modules/resource.c), over the C library's getrlimit(), setrlimit(),
# getrusage() and getpagesize() (src/posixnative.loup). The constants are
# Darwin's. `loup run` cannot call the C library: there getrlimit(),
# setrlimit() and getrusage() raise OSError (ENOSYS).

import _os

_NATIVE = _os.native()
_ENOSYS = 78
_EINVAL = 22
_EPERM = 1

error = OSError

RLIMIT_CPU = 0
RLIMIT_FSIZE = 1
RLIMIT_DATA = 2
RLIMIT_STACK = 3
RLIMIT_CORE = 4
RLIMIT_AS = 5
RLIMIT_RSS = 5
RLIMIT_MEMLOCK = 6
RLIMIT_NPROC = 7
RLIMIT_NOFILE = 8
RLIM_INFINITY = 0x7FFFFFFFFFFFFFFF
RLIM_SAVED_CUR = RLIM_INFINITY
RLIM_SAVED_MAX = RLIM_INFINITY
RUSAGE_SELF = 0
RUSAGE_CHILDREN = -1

_RLIM_NLIMITS = 9


class struct_rusage(tuple):
    """struct_rusage: Result from getrusage.

This object may be accessed either as a tuple of
    (utime,stime,maxrss,ixrss,idrss,isrss,minflt,majflt,
    nswap,inblock,oublock,msgsnd,msgrcv,nsignals,nvcsw,nivcsw)
or via the attributes ru_utime, ru_stime, ru_maxrss, and so on."""

    n_sequence_fields = 16
    n_fields = 16
    n_unnamed_fields = 0
    _fields = ("ru_utime", "ru_stime", "ru_maxrss", "ru_ixrss", "ru_idrss", "ru_isrss", "ru_minflt",
               "ru_majflt", "ru_nswap", "ru_inblock", "ru_oublock", "ru_msgsnd", "ru_msgrcv", "ru_nsignals",
               "ru_nvcsw", "ru_nivcsw")
    __match_args__ = _fields

    def __new__(cls, sequence: object, dict: object = None) -> "struct_rusage":
        seq = tuple(sequence)
        if len(seq) != 16:
            msg = f"resource.struct_rusage() takes a 16-sequence ({len(seq)}-sequence given)"
            raise TypeError(msg)
        result = tuple.__new__(cls, seq)
        return result

    def __repr__(self) -> str:
        parts = ", ".join(f"{name}={value!r}" for name, value in zip(self._fields, self))
        text = f"resource.struct_rusage({parts})"
        return text

    def __reduce__(self) -> tuple:
        result = (type(self), (tuple(self),))
        return result


for _i, _name in enumerate(struct_rusage._fields):
    setattr(struct_rusage, _name, property(lambda self, _i=_i: self[_i]))
del _i, _name
struct_rusage.__module__ = "resource"


def _int(value: object) -> int:
    """
        An int argument, through __index__.

        :param value: The argument.

        :returns: The int.
        :raises: TypeError
    """
    if isinstance(value, int):
        result = int(value)
        return result
    index = getattr(type(value), "__index__", None)
    if index is None:
        msg = f"'{type(value).__name__}' object cannot be interpreted as an integer"
        raise TypeError(msg)
    result = index(value)
    return result


def _c_int(value: object) -> int:
    """
        A C int argument.

        :param value: The argument.

        :returns: The int.
        :raises: TypeError, OverflowError
    """
    result = _int(value=value)
    if result > 0x7FFFFFFF:
        raise OverflowError("signed integer is greater than maximum")
    if result < -0x80000000:
        raise OverflowError("signed integer is less than minimum")
    return result


def _rlim(value: object) -> int:
    """
        A limit, as py2rlim converts it to a C rlim_t.

        :param value: The limit.

        :returns: The limit.
        :raises: ValueError, OverflowError
    """
    result = _int(value=value)
    if result < 0:
        if result == -1 or (result & 0xFFFFFFFFFFFFFFFF) == RLIM_INFINITY:
            import warnings
            warnings.warn("Use RLIM_INFINITY instead of negative limit value.", DeprecationWarning, stacklevel=3)
            return result & 0xFFFFFFFFFFFFFFFF
        raise ValueError("Cannot convert negative int")
    if result > 0xFFFFFFFFFFFFFFFF:
        raise OverflowError("Python int too large to convert to C rlim_t")
    return result


def _need_native() -> None:
    if not _NATIVE:
        raise OSError(_ENOSYS, "Function not implemented")
    return


def getrusage(who: int, /) -> struct_rusage:
    who = _c_int(value=who)
    _need_native()
    try:
        fields = _os.getrusage(who)
    except OSError as exc:
        if exc.errno == _EINVAL:
            raise ValueError("invalid who parameter") from None
        raise
    usec_user, usec_system = fields[1], fields[3]
    utime = fields[0] + usec_user * 0.000001
    stime = fields[2] + usec_system * 0.000001
    result = struct_rusage((utime, stime) + tuple(fields[4:]))
    return result


def getrlimit(resource: int, /) -> tuple:
    resource = _c_int(value=resource)
    if resource < 0 or resource >= _RLIM_NLIMITS:
        raise ValueError("invalid resource specified")
    _need_native()
    result = _os.getrlimit(resource)
    return result


def setrlimit(resource: int, limits: object, /) -> None:
    resource = _c_int(value=resource)
    if resource < 0 or resource >= _RLIM_NLIMITS:
        raise ValueError("invalid resource specified")
    pair = tuple(limits)
    if len(pair) != 2:
        raise ValueError("expected a tuple of 2 integers")
    soft = _rlim(value=pair[0])
    hard = _rlim(value=pair[1])
    _need_native()
    try:
        _os.setrlimit(resource, soft, hard)
    except OSError as exc:
        if exc.errno == _EINVAL:
            raise ValueError("current limit exceeds maximum limit") from None
        if exc.errno == _EPERM:
            raise ValueError("not allowed to raise maximum limit") from None
        raise
    return


def getpagesize() -> int:
    if not _NATIVE:
        return 16384
    result = _os.getpagesize()
    return result
