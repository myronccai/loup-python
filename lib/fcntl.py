"""This module performs file control and I/O control on file
descriptors.  It is an interface to the fcntl() and ioctl() Unix
routines.  File descriptors can be obtained with the fileno() method of
a file or socket object."""

# loup-python's version of CPython's C module fcntl
# (Modules/fcntlmodule.c), over the C library's fcntl(), ioctl() and
# flock() (src/posixnative.loup). The constants are Darwin's. A mutable
# buffer passed to ioctl() gets the bytes the call left, as in CPython.
# `loup run` cannot call the C library: there every function raises
# OSError (ENOSYS).

import _os

_NATIVE = _os.native()
_ENOSYS = 78

FASYNC = 64
FD_CLOEXEC = 1
F_DUPFD = 0
F_DUPFD_CLOEXEC = 67
F_FULLFSYNC = 51
F_GETFD = 1
F_GETFL = 3
F_GETLEASE = 107
F_GETLK = 7
F_GETNOSIGPIPE = 74
F_GETOWN = 5
F_GETPATH = 50
F_NOCACHE = 48
F_OFD_GETLK = 92
F_OFD_SETLK = 90
F_OFD_SETLKW = 91
F_RDAHEAD = 45
F_RDLCK = 1
F_SETFD = 2
F_SETFL = 4
F_SETLEASE = 106
F_SETLK = 8
F_SETLKW = 9
F_SETNOSIGPIPE = 73
F_SETOWN = 6
F_UNLCK = 2
F_WRLCK = 3
LOCK_EX = 2
LOCK_NB = 4
LOCK_SH = 1
LOCK_UN = 8

# Calls interrupted by a signal are retried (PEP 475).
_EINTR = 4


def _fileno(fd: object) -> int:
    """
        A descriptor, as fcntl's converter takes it.

        :param fd: An int or an object with a fileno() method.

        :returns: The descriptor.
        :raises: TypeError, ValueError
    """
    if isinstance(fd, int):
        result = int(fd)
    else:
        method = getattr(type(fd), "fileno", None)
        if method is None:
            raise TypeError("argument must be an int, or have a fileno() method.")
        result = method(fd)
        if not isinstance(result, int):
            raise TypeError("fileno() returned a non-integer")
    if result < 0:
        msg = f"file descriptor cannot be a negative integer ({result})"
        raise ValueError(msg)
    return result


def _int(value: object, low: int, high: int, what: str) -> int:
    """
        An integer argument of a C type.

        :param value: The argument.
        :param low: The smallest value the type holds.
        :param high: The largest.
        :param what: The type's name, for OverflowError.

        :returns: The int.
        :raises: TypeError, OverflowError
    """
    if not isinstance(value, int):
        index = getattr(type(value), "__index__", None)
        if index is None:
            msg = f"'{type(value).__name__}' object cannot be interpreted as an integer"
            raise TypeError(msg)
        value = index(value)
    if what == "int" and value < low:
        raise OverflowError("signed integer is less than minimum")
    if what == "int" and value > high:
        raise OverflowError("signed integer is greater than maximum")
    if value < low or value > high:
        msg = f"Python int too large to convert to C {what}"
        raise OverflowError(msg)
    result = int(value)
    return result


def _buffer(arg: object) -> object:
    """
        A str or bytes-like argument as bytes, or None for other types.

        :param arg: The argument.

        :returns: The bytes, or None.
    """
    if isinstance(arg, str):
        result = arg.encode("utf-8")
        return result
    if isinstance(arg, (bytes, bytearray, memoryview)):
        result = bytes(arg)
        return result
    return None


def _retrying(call: object) -> object:
    """
        Runs call, again while it fails with EINTR.

        :param call: A function of no arguments.

        :returns: Its result.
    """
    while True:
        try:
            result = call()
            return result
        except InterruptedError:
            continue


def _need_native() -> None:
    if not _NATIVE:
        raise OSError(_ENOSYS, "Function not implemented")
    return


def fcntl(fd: object, cmd: int, arg: object = 0, /) -> object:
    """Perform the operation cmd on file descriptor fd.

The values used for cmd are operating system dependent, and are
available as constants in the fcntl module, using the same names as used
in the relevant C header files.  The argument arg is optional, and
defaults to 0; it may be an integer, a bytes-like object or a string.
If arg is given as a string, it will be encoded to binary using the
UTF-8 encoding.

If the arg given is an integer or if none is specified, the result value
is an integer corresponding to the return value of the fcntl() call in
the C code.

If arg is given as a bytes-like object, the return value of fcntl() is a
bytes object of that length, containing the resulting value put in the
arg buffer by the operating system."""
    descriptor = _fileno(fd=fd)
    code = _int(value=cmd, low=-0x80000000, high=0x7FFFFFFF, what="int")
    is_int = isinstance(arg, int) or hasattr(type(arg), "__index__")
    if is_int:
        value = _int(value=arg, low=-(1 << 200), high=1 << 200, what="unsigned int")
        _need_native()
        result = _retrying(call=lambda: _os.fcntl(descriptor, code, value & 0xFFFFFFFF))
        return result
    data = _buffer(arg=arg)
    if data is None:
        msg = f"fcntl() argument 3 must be an integer, a bytes-like object, or a string, not {type(arg).__name__}"
        raise TypeError(msg)
    _need_native()
    _, out = _retrying(call=lambda: _os.control_buffer(descriptor, code, data, False))
    return out


def ioctl(fd: object, request: int, arg: object = 0, mutate_flag: bool = True, /) -> object:
    """Perform the operation request on file descriptor fd.

The values used for request are operating system dependent, and are
available as constants in the fcntl or termios library modules, using
the same names as used in the relevant C header files.

The argument arg is optional, and defaults to 0; it may be an integer, a
bytes-like object or a string.  If arg is given as a string, it will be
encoded to binary using the UTF-8 encoding.

If the arg given is an integer or if none is specified, the result value
is an integer corresponding to the return value of the ioctl() call in
the C code.

If the argument is a mutable buffer (such as a bytearray) and the
mutate_flag argument is true (default) then the buffer is (in effect)
passed to the operating system and changes made by the OS will be
reflected in the contents of the buffer after the call has returned.
The return value is the integer returned by the ioctl() system call.

If the argument is a mutable buffer and the mutable_flag argument is
false, the behavior is as if an immutable buffer had been passed.

If the argument is an immutable buffer then a copy of the buffer is
passed to the operating system and the return value is a bytes object of
the same length containing whatever the operating system put in the
buffer."""
    descriptor = _fileno(fd=fd)
    code = _int(value=request, low=-(1 << 200), high=1 << 200, what="unsigned long")
    # As CPython's 'I' converter: only the low 32 bits are the request.
    code = code & 0xFFFFFFFF
    is_int = isinstance(arg, int) or hasattr(type(arg), "__index__")
    if is_int:
        value = _int(value=arg, low=-0x80000000, high=0x7FFFFFFF, what="int")
        _need_native()
        result = _retrying(call=lambda: _os.ioctl(descriptor, code, value))
        return result
    data = _buffer(arg=arg)
    if data is None:
        msg = f"ioctl() argument 3 must be an integer, a bytes-like object, or a string, not {type(arg).__name__}"
        raise TypeError(msg)
    _need_native()
    result, out = _retrying(call=lambda: _os.control_buffer(descriptor, code, data, True))
    writable = isinstance(arg, bytearray) or (isinstance(arg, memoryview) and not arg.readonly)
    if mutate_flag and writable:
        arg[:] = out
        return result
    return out


def flock(fd: object, operation: int, /) -> None:
    """Perform the lock operation on file descriptor fd.

See the Unix manual page for flock(2) for details (On some systems, this
function is emulated using fcntl())."""
    descriptor = _fileno(fd=fd)
    code = _int(value=operation, low=-0x80000000, high=0x7FFFFFFF, what="int")
    _need_native()
    _retrying(call=lambda: _os.flock(descriptor, code))
    return


def lockf(fd: object, cmd: int, len: object = 0, start: object = 0, whence: int = 0, /) -> None:
    """A wrapper around the fcntl() locking calls.

fd is the file descriptor of the file to lock or unlock, and operation
is one of the following values:

    LOCK_UN - unlock
    LOCK_SH - acquire a shared lock
    LOCK_EX - acquire an exclusive lock

When operation is LOCK_SH or LOCK_EX, it can also be bitwise ORed with
LOCK_NB to avoid blocking on lock acquisition.  If LOCK_NB is used and
the lock cannot be acquired, an OSError will be raised and the exception
will have an errno attribute set to EACCES or EAGAIN (depending on the
operating system -- for portability, check for either value).

len is the number of bytes to lock, with the default meaning to lock to
EOF.  start is the byte offset, relative to whence, to that the lock
starts.  whence is as with fileobj.seek(), specifically:

    0 - relative to the start of the file (SEEK_SET)
    1 - relative to the current buffer position (SEEK_CUR)
    2 - relative to the end of the file (SEEK_END)"""
    descriptor = _fileno(fd=fd)
    code = _int(value=cmd, low=-0x80000000, high=0x7FFFFFFF, what="int")
    if code == LOCK_UN:
        kind = F_UNLCK
    elif code & LOCK_SH:
        kind = F_RDLCK
    elif code & LOCK_EX:
        kind = F_WRLCK
    else:
        raise ValueError("unrecognized lockf argument")
    length = _int(value=len, low=-0x8000000000000000, high=0x7FFFFFFFFFFFFFFF, what="long")
    offset = _int(value=start, low=-0x8000000000000000, high=0x7FFFFFFFFFFFFFFF, what="long")
    where = _int(value=whence, low=-0x80000000, high=0x7FFFFFFF, what="int")
    # Darwin's struct flock: l_start, l_len (off_t), l_pid (pid_t), l_type,
    # l_whence (short).
    data = (offset.to_bytes(8, "little", signed=True) + length.to_bytes(8, "little", signed=True)
            + bytes(4) + kind.to_bytes(2, "little") + where.to_bytes(2, "little", signed=True))
    request = F_SETLK if code & LOCK_NB else F_SETLKW
    _need_native()
    _retrying(call=lambda: _os.control_buffer(descriptor, request, data, False))
    return
