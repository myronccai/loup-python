"""
    loup-python's version of CPython's C module posix, which CPython's os
    module is built on. It is written over loup-python's native _os module,
    which calls the C library (src/posixnative.loup): stat and lstat,
    getcwd and chdir, mkdir, rmdir, unlink, rename, chmod, access,
    readlink, symlink, link, umask, uname and the process's ids, with the
    errno CPython reports. Under `loup run`, which cannot call the C
    library, the files' type and size are all stat() knows and the ids are
    0 (_os falls back to Loup's io.fs).

    File descriptors (open, read, write, lseek, fstat, close, dup, pipe,
    ...) are the C library's; under `loup run` they are emulated
    (_emulatedfds).

    The rest of the C library (dir_fd and follow_symlinks, the chown
    family, chflags, statvfs, wait3, wait4, waitid, nice, sendfile,
    openpty, forkpty, posix_spawn, ...) is reached natively on Darwin
    through _os.ccall (src/posixextra.loup); under `loup run` those calls
    raise OSError (ENOSYS), or NotImplementedError for dir_fd and
    follow_symlinks=False. A blocking call a signal interrupts runs the
    signal's handlers and is retried unless one raises (PEP 475).

    putenv() and unsetenv() change environ for this process only. Paths
    given as bytes must be UTF-8, and a str path must not hold lone
    surrogates (the C library gets UTF-8 text).
"""

import sys
import _os

error = OSError

_DARWIN = sys.platform == "darwin"
# Whether _os reaches the C library (not under `loup run`).
_NATIVE = _os.native()

F_OK = 0
X_OK = 1
W_OK = 2
R_OK = 4

EX_OK = 0
EX_USAGE = 64
EX_DATAERR = 65
EX_NOINPUT = 66
EX_NOUSER = 67
EX_NOHOST = 68
EX_UNAVAILABLE = 69
EX_SOFTWARE = 70
EX_OSERR = 71
EX_OSFILE = 72
EX_CANTCREAT = 73
EX_IOERR = 74
EX_TEMPFAIL = 75
EX_PROTOCOL = 76
EX_NOPERM = 77
EX_CONFIG = 78

O_RDONLY = 0
O_WRONLY = 1
O_RDWR = 2
O_ACCMODE = 3
if _DARWIN:
    O_NONBLOCK = 0x4
    O_APPEND = 0x8
    O_SYNC = 0x80
    O_NOFOLLOW = 0x100
    O_CREAT = 0x200
    O_TRUNC = 0x400
    O_EXCL = 0x800
    O_NOCTTY = 0x20000
    O_DIRECTORY = 0x100000
    O_CLOEXEC = 0x1000000
else:
    O_CREAT = 0o100
    O_EXCL = 0o200
    O_NOCTTY = 0o400
    O_TRUNC = 0o1000
    O_APPEND = 0o2000
    O_NONBLOCK = 0o4000
    O_DIRECTORY = 0o200000
    O_NOFOLLOW = 0o400000
    O_CLOEXEC = 0o2000000
    O_SYNC = 0o4010000
O_NDELAY = O_NONBLOCK

TMP_MAX = 308915776

# The HAVE_* features os.supports_fd and friends are made from: chmod()
# and truncate() take descriptors, and stat() can describe a symbolic link
# (natively on Darwin, CPython's list: see the end of the module).
_have_functions = ["HAVE_FCHMOD", "HAVE_FTRUNCATE", "HAVE_LSTAT"]

_S_IFDIR = 0o040000
_S_IFREG = 0o100000
_S_IFLNK = 0o120000

# strerror() texts, as the C library gives them.
_ERRNO_TEXT = {
    1: "Operation not permitted", 2: "No such file or directory", 3: "No such process",
    4: "Interrupted system call", 5: "Input/output error", 6: "Device not configured" if _DARWIN else "No such device or address",
    7: "Argument list too long", 8: "Exec format error", 9: "Bad file descriptor",
    10: "No child processes", 12: "Cannot allocate memory", 13: "Permission denied",
    14: "Bad address", 16: "Resource busy" if _DARWIN else "Device or resource busy",
    17: "File exists", 18: "Cross-device link" if _DARWIN else "Invalid cross-device link",
    19: "Operation not supported by device" if _DARWIN else "No such device",
    20: "Not a directory", 21: "Is a directory", 22: "Invalid argument",
    23: "Too many open files in system", 24: "Too many open files",
    25: "Inappropriate ioctl for device", 26: "Text file busy", 27: "File too large",
    28: "No space left on device", 29: "Illegal seek", 30: "Read-only file system",
    31: "Too many links", 32: "Broken pipe", 33: "Numerical argument out of domain",
    34: "Result too large" if _DARWIN else "Numerical result out of range",
}
if _DARWIN:
    _ERRNO_TEXT.update({35: "Resource temporarily unavailable", 36: "Operation now in progress",
                        60: "Operation timed out", 62: "Too many levels of symbolic links",
                        63: "File name too long", 66: "Directory not empty", 78: "Function not implemented"})
else:
    _ERRNO_TEXT.update({11: "Resource temporarily unavailable", 36: "File name too long",
                        38: "Function not implemented", 39: "Directory not empty",
                        40: "Too many levels of symbolic links", 110: "Connection timed out"})


def strerror(code: int) -> str:
    """
        The C library's message for an errno value.

        :param code: The errno value.

        :returns: The message.
    """
    text = _os.strerror(code)
    if text is not None:
        return text
    text = _ERRNO_TEXT.get(code)
    if text is None:
        text = f"Unknown error: {code}" if _DARWIN else f"Unknown error {code}"
    return text


def _os_error(code: int, path: object, path2: object = None) -> OSError:
    """
        The OSError subclass CPython raises for code, about path.

        :param code: The errno value.
        :param path: The path, or None.
        :param path2: The second path (rename, link, symlink), or None.

        :returns: The exception (not raised).
    """
    if path is None:
        result = OSError(code, strerror(code))
        return result
    if path2 is not None:
        result = OSError(code, strerror(code), path, None, path2)
        return result
    result = OSError(code, strerror(code), path)
    return result


# ------------------------------------------------------------ structures

def _structseq(name: str, module: str, fields: tuple, doc: str = None) -> type:
    """
        A class like CPython's structseq types (os.terminal_size,
        posix.uname_result, pwd.struct_passwd): a tuple whose items are
        also attributes.

        :param name: The class name.
        :param module: Its module.
        :param fields: The field names.
        :param doc: The class's docstring.

        :returns: The class.
    """
    n = len(fields)
    shown = module + "." + name

    def __new__(cls: type, sequence: object, dict: object = None) -> object:
        """
            Makes the result from a sequence of exactly the fields.
        """
        seq = tuple(sequence)
        if len(seq) != n:
            msg = f"{shown}() takes a {n}-sequence ({len(seq)}-sequence given)"
            raise TypeError(msg)
        result = tuple.__new__(cls, seq)
        return result

    def __repr__(self: object) -> str:
        """
            module.name(field=value, ...).
        """
        parts = ", ".join(f"{fields[i]}={self[i]!r}" for i in range(n))
        text = f"{shown}({parts})"
        return text

    def __reduce__(self: object) -> tuple:
        """
            How copy and pickle rebuild the result.
        """
        result = (type(self), (tuple(self), {}))
        return result

    namespace = {"__doc__": doc, "__new__": __new__, "__repr__": __repr__, "__reduce__": __reduce__,
                 "n_fields": n, "n_sequence_fields": n, "n_unnamed_fields": 0, "_fields": fields,
                 "__match_args__": fields}
    for i in range(n):
        namespace[fields[i]] = property(lambda self, i=i: self[i])
    cls = type(name, (tuple,), namespace)
    cls.__module__ = module
    return cls


terminal_size = _structseq(name="terminal_size", module="os", fields=("columns", "lines"))
times_result = _structseq(name="times_result", module="posix",
                          fields=("user", "system", "children_user", "children_system", "elapsed"))
uname_result = _structseq(name="uname_result", module="posix",
                          fields=("sysname", "nodename", "release", "version", "machine"))

# stat_result: ten items (the last three the times as ints), then named
# fields that only attributes reach.
_STAT_SEQ = ("st_mode", "st_ino", "st_dev", "st_nlink", "st_uid", "st_gid", "st_size")
_STAT_EXTRA = ("st_atime", "st_mtime", "st_ctime", "st_atime_ns", "st_mtime_ns", "st_ctime_ns",
               "st_blksize", "st_blocks", "st_rdev")
if _DARWIN:
    _STAT_EXTRA = _STAT_EXTRA + ("st_flags", "st_gen", "st_birthtime")


class stat_result(tuple):
    """
        stat_result: Result from stat, fstat, or lstat.
    """

    n_sequence_fields = 10
    n_fields = 10 + len(_STAT_EXTRA)
    n_unnamed_fields = 3

    def __new__(cls, sequence: object, dict: object = None) -> "stat_result":
        seq = tuple(sequence)
        if len(seq) < 10:
            msg = f"os.stat_result() takes an at least 10-sequence ({len(seq)}-sequence given)"
            raise TypeError(msg)
        if len(seq) > cls.n_fields:
            msg = f"os.stat_result() takes an at most {cls.n_fields}-sequence ({len(seq)}-sequence given)"
            raise TypeError(msg)
        self = tuple.__new__(cls, seq[:10])
        extra = {}
        for i in range(len(_STAT_EXTRA)):
            name = _STAT_EXTRA[i]
            if 10 + i < len(seq):
                extra[name] = seq[10 + i]
            elif dict is not None and name in dict:
                extra[name] = dict[name]
            elif i < 3:
                # st_atime, st_mtime, st_ctime default to the int items.
                extra[name] = seq[7 + i]
            else:
                extra[name] = None
        self._extra = extra
        return self

    def __getattr__(self, name: str) -> object:
        extra = tuple.__getattribute__(self, "_extra")
        if name in extra:
            result = extra[name]
            return result
        msg = f"'os.stat_result' object has no attribute '{name}'"
        raise AttributeError(msg)

    def __repr__(self) -> str:
        names = _STAT_SEQ + _STAT_EXTRA[:3]
        parts = ", ".join(f"{names[i]}={self[i]!r}" for i in range(10))
        text = f"os.stat_result({parts})"
        return text

    def __reduce__(self) -> tuple:
        result = (stat_result, (tuple(self), dict(self._extra)))
        return result


for _i in range(len(_STAT_SEQ)):
    setattr(stat_result, _STAT_SEQ[_i], property(lambda self, i=_i: self[i]))
del _i
stat_result.__module__ = "os"


def _stat_of(path: str, fields: tuple) -> stat_result:
    """
        The stat_result of what _os.stat reported.

        :param path: The path (under `loup run`, the inode is made from it).
        :param fields: st_mode, st_ino, st_dev, st_nlink, st_uid, st_gid,
            st_size, the access, modification, change and birth times as
            (seconds, nanoseconds) pairs, st_blksize, st_blocks, st_rdev,
            st_flags and st_gen.

        :returns: The result.
    """
    (mode, ino, dev, nlink, uid, gid, size, a_s, a_ns, m_s, m_ns, c_s, c_ns, b_s, b_ns,
     blksize, blocks, rdev, flags, gen) = fields
    if ino == 0:
        ino = hash(_absolute(path=path)) & 0x7FFFFFFFFFFFFFFF
    values = [mode, ino, dev, nlink, uid, gid, size, a_s, m_s, c_s,
              a_s + a_ns * 1e-9, m_s + m_ns * 1e-9, c_s + c_ns * 1e-9,
              a_s * 1000000000 + a_ns, m_s * 1000000000 + m_ns, c_s * 1000000000 + c_ns,
              blksize, blocks, rdev]
    if _DARWIN:
        values.extend([flags, gen, b_s + b_ns * 1e-9])
    result = stat_result(values)
    return result


def _absolute(path: str) -> str:
    """
        path made absolute against the current directory and normalized
        (no symbolic links are resolved).

        :param path: The path.

        :returns: The absolute path.
    """
    if not path.startswith("/"):
        path = _os.getcwd() + "/" + path
    parts = []
    for part in path.split("/"):
        if part == "" or part == ".":
            continue
        if part == "..":
            if len(parts) > 0:
                parts.pop()
            continue
        parts.append(part)
    result = "/" + "/".join(parts)
    return result


# ------------------------------------------------------------ paths

def fspath(path: object) -> object:
    """
        The file system representation of a path: a str or bytes is
        returned as it is, and other objects are asked with __fspath__.

        :param path: The path.

        :returns: The str or bytes.
        :raises: TypeError
    """
    if isinstance(path, (str, bytes)):
        return path
    kind = type(path)
    try:
        method = kind.__fspath__
    except AttributeError:
        if hasattr(kind, "__fspath__"):
            raise
        msg = "expected str, bytes or os.PathLike object, not " + kind.__name__
        raise TypeError(msg) from None
    result = method(path)
    if isinstance(result, (str, bytes)):
        return result
    msg = f"expected {kind.__name__}.__fspath__() to return str or bytes, not {type(result).__name__}"
    raise TypeError(msg)


# What a path argument may be, for _path's TypeError: a path, a path or a
# descriptor, and a path, a descriptor or None (listdir, scandir).
_PATH_KINDS = "string, bytes or os.PathLike"
_PATH_FD_KINDS = "string, bytes, os.PathLike or integer"
_PATH_FD_NONE_KINDS = "string, bytes, os.PathLike, integer or None"


def _path(path: object, what: str = "path", function: str = "", kinds: str = _PATH_KINDS) -> tuple:
    """
        A path argument as text for _os, and whether it was bytes.

        :param path: A str, bytes or path-like object.
        :param what: The parameter, for errors.
        :param function: The posix function, which CPython's errors name.
        :param kinds: What the argument may be (_PATH_KINDS and the like;
            the caller has handled a descriptor), for the TypeError.

        :returns: (text, is_bytes).
        :raises: TypeError, ValueError
    """
    if isinstance(path, int) and not isinstance(path, bool):
        raise OSError(9, strerror(9))
    prefix = function + ": " if function != "" else ""
    try:
        value = fspath(path)
    except TypeError:
        msg = f"{prefix}{what} should be {kinds}, not {type(path).__name__}"
        raise TypeError(msg) from None
    if function != "":
        nul = f"{function}: embedded null character in {what}"
    else:
        nul = f"{what}: embedded null character in {what}"
    if isinstance(value, bytes):
        if b"\0" in value:
            raise ValueError(nul)
        result = (value.decode("utf-8"), True)
        return result
    if "\0" in value:
        raise ValueError(nul)
    result = (value, False)
    return result


# The *at() calls' "current directory" descriptor and flags (Darwin's).
_AT_FDCWD = -2
_AT_EACCESS = 0x10
_AT_SYMLINK_NOFOLLOW = 0x20
_AT_REMOVEDIR = 0x80
# Whether dir_fd, follow_symlinks=False and the like work: natively on
# Darwin (src/posixextra.loup).
_AT = _NATIVE and _DARWIN
_EINTR = 4


def _unavailable(function: str, argument: str) -> NotImplementedError:
    """
        The error CPython raises for an argument the platform cannot honour.

        :param function: The function.
        :param argument: The argument.

        :returns: The exception (not raised).
    """
    result = NotImplementedError(f"{function}: {argument} unavailable on this platform")
    return result


def _dir_fd(dir_fd: object) -> int:
    """
        A dir_fd argument as the descriptor for the C library's *at()
        calls (AT_FDCWD for None), checked as CPython checks it.

        :param dir_fd: The argument.

        :returns: The descriptor.
        :raises: TypeError, OverflowError, NotImplementedError
    """
    if dir_fd is None:
        return _AT_FDCWD
    if not hasattr(type(dir_fd), "__index__"):
        msg = f"argument should be integer or None, not {type(dir_fd).__name__}"
        raise TypeError(msg)
    if isinstance(dir_fd, bool):
        # As CPython warns, at the caller of the posix function that called
        # this one.
        import warnings
        warnings.warn("bool is used as a file descriptor", RuntimeWarning, stacklevel=3)
    fd = _index(dir_fd)
    if fd > 0x7FFFFFFF:
        raise OverflowError("fd is greater than maximum")
    if fd < -0x80000000:
        raise OverflowError("fd is less than minimum")
    if not _AT:
        raise NotImplementedError("dir_fd unavailable on this platform")
    return fd


def _call(name: str, args: tuple, path: object = None, path2: object = None) -> tuple:
    """
        A C library call through _os.ccall (src/posixextra.loup), retried
        after the handlers of a signal that interrupted it ran (PEP 475).

        :param name: The call.
        :param args: Its arguments (ints, and str or bytes).
        :param path: The path for an error.
        :param path2: The second path for an error.

        :returns: (the ints it gives back, the bytes it gives back).
        :raises: OSError
    """
    while True:
        code, ints, blobs = _os.ccall(name, *args)
        if code == 0:
            break
        if code == _EINTR:
            _os.sig_check()
            continue
        raise _os_error(code=code, path=path, path2=path2)
    result = (ints, blobs)
    return result


def _is_fd(path: object) -> bool:
    """
        Whether a path argument is a file descriptor.

        :param path: The argument.

        :returns: Whether it is.
    """
    result = isinstance(path, int) and not isinstance(path, bool)
    return result


def _check_fd_options(function: str, path: object, dir_fd: object, follow_symlinks: bool) -> None:
    """
        CPython's checks of a path that may be a descriptor against dir_fd
        and follow_symlinks.

        :param function: The function, for messages.
        :param path: The path argument.
        :param dir_fd: The dir_fd argument.
        :param follow_symlinks: The follow_symlinks argument.

        :raises: ValueError
    """
    if not _is_fd(path=path):
        return
    if dir_fd is not None:
        raise ValueError(f"{function}: can't specify dir_fd without matching path")
    if not follow_symlinks:
        raise ValueError(f"{function}: cannot use fd and follow_symlinks together")
    return


def stat(path: object, *, dir_fd: object = None, follow_symlinks: bool = True) -> stat_result:
    """
        Information about a file (see the module's notes for what is known).

        :param path: The path, or a descriptor.
        :param dir_fd: A directory descriptor a relative path starts from.
        :param follow_symlinks: False to describe a symbolic link itself.

        :returns: The stat_result.
        :raises: OSError
    """
    fd = _dir_fd(dir_fd=dir_fd)
    if _is_fd(path=path):
        _check_fd_options(function="stat", path=path, dir_fd=dir_fd, follow_symlinks=follow_symlinks)
        try:
            result = fstat(path)
        except OSError as e:
            raise _os_error(code=e.errno, path=path) from None
        return result
    text, _ = _path(path=path, function="stat", kinds=_PATH_FD_KINDS)
    if dir_fd is None:
        fields = _os.stat(text, follow_symlinks)
    else:
        ints, _ = _call(name="atstat", args=(fd, 1 if follow_symlinks else 0, text), path=path)
        # src/posixnative.loup's statFields: errno, the stat fields to
        # st_ctime's nanoseconds, five more, then the birth time.
        fields = list(ints[1:14]) + [ints[19], ints[20]] + list(ints[14:19])
    result = _stat_of(path=text, fields=fields)
    return result


def lstat(path: object, *, dir_fd: object = None) -> stat_result:
    """
        stat() without following a final symbolic link.

        :param path: The path.
        :param dir_fd: A directory descriptor a relative path starts from.

        :returns: The stat_result.
        :raises: OSError, TypeError
    """
    if _is_fd(path=path):
        raise TypeError("lstat: path should be string, bytes or os.PathLike, not int")
    _path(path=path, function="lstat")
    result = stat(path, dir_fd=dir_fd, follow_symlinks=False)
    return result


# ------------------------------------------------------------ file descriptors
#
# Natively these are the C library's calls, through _os
# (src/posixnative.loup). Under `loup run`, which cannot call it, the same
# calls come from _emulatedfds, which emulates descriptors in Python.

if _NATIVE:
    _fds = _os
else:
    import _emulatedfds as _fds

SEEK_SET = 0
SEEK_CUR = 1
SEEK_END = 2
if _DARWIN:
    SEEK_HOLE = 3
    SEEK_DATA = 4
else:
    SEEK_DATA = 3
    SEEK_HOLE = 4


def _index(value: object) -> int:
    """
        An integer argument, as CPython converts it (through __index__).

        :param value: The argument.

        :returns: The int.
        :raises: TypeError
    """
    if isinstance(value, int):
        result = int(value)
        return result
    try:
        method = type(value).__index__
    except AttributeError:
        msg = f"'{type(value).__name__}' object cannot be interpreted as an integer"
        raise TypeError(msg) from None
    result = method(value)
    return result


def _fileno(fd: object) -> int:
    """
        A descriptor argument that may also be an object with a fileno()
        method (fsync() takes either).

        :param fd: The argument.

        :returns: The descriptor.
        :raises: TypeError, ValueError
    """
    if isinstance(fd, int):
        result = int(fd)
    else:
        try:
            method = type(fd).fileno
        except AttributeError:
            msg = "argument must be an int, or have a fileno() method."
            raise TypeError(msg) from None
        result = method(fd)
        if not isinstance(result, int):
            raise TypeError("fileno() returned a non-integer")
    if result < -(1 << 31) or result >= 1 << 31:
        raise OverflowError("Python int too large to convert to C int")
    if result < 0:
        msg = f"file descriptor cannot be a negative integer ({result})"
        raise ValueError(msg)
    return result


def _buffer(data: object) -> bytes:
    """
        A bytes-like argument as bytes.

        :param data: The argument.

        :returns: The bytes.
        :raises: TypeError
    """
    if isinstance(data, bytes):
        return data
    if isinstance(data, (bytearray, memoryview)):
        result = bytes(data)
        return result
    msg = f"a bytes-like object is required, not '{type(data).__name__}'"
    raise TypeError(msg)


def open(path: object, flags: int, mode: int = 0o777, *, dir_fd: object = None) -> int:
    """
        Opens a file and returns its descriptor, which is not inherited by
        programs this one runs (O_CLOEXEC is added).

        :param path: The path.
        :param flags: O_RDONLY, O_WRONLY or O_RDWR, with other O_* flags.
        :param mode: The permission bits of a file O_CREAT makes (less the
            umask).
        :param dir_fd: A directory descriptor a relative path starts from.

        :returns: The descriptor.
        :raises: OSError
    """
    fd = _dir_fd(dir_fd=dir_fd)
    text, is_bytes = _path(path=path, function="open")
    flags = _index(flags)
    mode = _index(mode)
    if dir_fd is not None:
        ints, _ = _call(name="atopen", args=(fd, flags | O_CLOEXEC, mode, text), path=path)
        result = ints[0]
        return result
    while True:
        try:
            result = _fds.open(text, flags | O_CLOEXEC, mode)
        except InterruptedError:
            # PEP 475: the signal's handlers ran (they may raise instead).
            continue
        except OSError as e:
            if is_bytes:
                e.filename = path
            raise
        return result


def close(fd: int) -> None:
    """
        Closes a descriptor.

        :param fd: The descriptor.

        :raises: OSError
    """
    fd = _index(fd)
    _fds.close(fd)
    return


def closerange(fd_low: int, fd_high: int) -> None:
    """
        Closes the descriptors from fd_low up to fd_high (not included),
        ignoring errors.

        :param fd_low: The first descriptor.
        :param fd_high: The end.
    """
    low = _index(fd_low)
    high = _index(fd_high)
    _fds.closerange(low, high)
    return


def read(fd: int, length: int) -> bytes:
    """
        Reads up to length bytes from a descriptor.

        :param fd: The descriptor.
        :param length: The most bytes to read.

        :returns: The bytes read (empty at the end of the file).
        :raises: OSError
    """
    fd = _index(fd)
    length = _index(length)
    if length < 0:
        raise OSError(22, strerror(22))
    while True:
        try:
            result = _fds.read(fd, length)
        except InterruptedError:
            # PEP 475: the signal's handlers ran (they may raise instead).
            continue
        return result


def readinto(fd: int, buffer: object) -> int:
    """
        Reads into a writable buffer (a bytearray or a writable memoryview)
        from a descriptor, as many bytes as it holds at most.

        :param fd: The descriptor.
        :param buffer: The buffer.

        :returns: The number of bytes read (0 at the end of the file).
        :raises: OSError, TypeError
    """
    fd = _index(fd)
    if isinstance(buffer, (bytearray, memoryview)) is False:
        msg = f"readinto() argument 2 must be read-write bytes-like object, not {type(buffer).__name__}"
        raise TypeError(msg)
    if isinstance(buffer, memoryview) is True and buffer.readonly is True:
        raise TypeError("readinto() argument 2 must be read-write bytes-like object, not memoryview")
    size = len(buffer)
    if size == 0:
        return 0
    data = read(fd, size)
    count = len(data)
    buffer[:count] = data
    return count


def pread(fd: int, length: int, offset: int) -> bytes:
    """
        Reads up to length bytes at offset, leaving the descriptor's offset
        as it is.

        :param fd: The descriptor.
        :param length: The most bytes to read.
        :param offset: Where to read.

        :returns: The bytes read.
        :raises: OSError
    """
    fd = _index(fd)
    length = _index(length)
    offset = _index(offset)
    if length < 0 or offset < 0:
        raise OSError(22, strerror(22))
    while True:
        try:
            result = _fds.pread(fd, length, offset)
        except InterruptedError:
            continue
        return result


def write(fd: int, data: object) -> int:
    """
        Writes bytes to a descriptor.

        :param fd: The descriptor.
        :param data: A bytes-like object.

        :returns: The number of bytes written.
        :raises: OSError
    """
    fd = _index(fd)
    data = _buffer(data=data)
    while True:
        try:
            result = _fds.write(fd, data)
        except InterruptedError:
            continue
        return result


def pwrite(fd: int, data: object, offset: int) -> int:
    """
        Writes bytes at offset, leaving the descriptor's offset as it is.

        :param fd: The descriptor.
        :param data: A bytes-like object.
        :param offset: Where to write.

        :returns: The number of bytes written.
        :raises: OSError
    """
    fd = _index(fd)
    data = _buffer(data=data)
    offset = _index(offset)
    if offset < 0:
        raise OSError(22, strerror(22))
    while True:
        try:
            result = _fds.pwrite(fd, data, offset)
        except InterruptedError:
            continue
        return result


def lseek(fd: int, position: int, whence: int) -> int:
    """
        Moves a descriptor's offset.

        :param fd: The descriptor.
        :param position: The offset, from where whence says.
        :param whence: SEEK_SET, SEEK_CUR or SEEK_END.

        :returns: The new offset from the start.
        :raises: OSError
    """
    fd = _index(fd)
    position = _index(position)
    whence = _index(whence)
    result = _fds.lseek(fd, position, whence)
    return result


def fstat(fd: int) -> stat_result:
    """
        stat() of a descriptor.

        :param fd: The descriptor.

        :returns: The stat_result.
        :raises: OSError
    """
    fd = _index(fd)
    fields = _fds.fstat(fd)
    result = _stat_of(path="", fields=fields)
    return result


def ftruncate(fd: int, length: int) -> None:
    """
        Cuts (or extends with zeros) a descriptor's file to length bytes.

        :param fd: The descriptor.
        :param length: The new length.

        :raises: OSError
    """
    fd = _index(fd)
    length = _index(length)
    _fds.ftruncate(fd, length)
    return


def truncate(path: object, length: int) -> None:
    """
        Cuts (or extends with zeros) a file to length bytes.

        :param path: The path, or a descriptor.
        :param length: The new length.

        :raises: OSError
    """
    if isinstance(path, int) and not isinstance(path, bool):
        ftruncate(path, length)
        return
    text, _ = _path(path=path, function="truncate", kinds=_PATH_FD_KINDS)
    length = _index(length)
    _fds.truncate(text, length)
    return


def fsync(fd: object) -> None:
    """
        Forces a descriptor's file to storage.

        :param fd: The descriptor, or an object with a fileno() method.

        :raises: OSError
    """
    fd = _fileno(fd=fd)
    _fds.fsync(fd)
    return


def fchmod(fd: int, mode: int) -> None:
    """
        Changes the permission bits of a descriptor's file (under
        `loup run`, nothing changes).

        :param fd: The descriptor.
        :param mode: The bits.

        :raises: OSError
    """
    fd = _index(fd)
    mode = _index(mode)
    _fds.fchmod(fd, mode)
    return


def dup(fd: int) -> int:
    """
        A new descriptor for the same open file, not inherited by programs
        this one runs.

        :param fd: The descriptor.

        :returns: The new descriptor.
        :raises: OSError
    """
    fd = _index(fd)
    result = _fds.dup(fd, -1, False)
    return result


def dup2(fd: int, fd2: int, inheritable: bool = True) -> int:
    """
        Makes fd2 a descriptor for fd's open file (closing it first).

        :param fd: The descriptor.
        :param fd2: The descriptor to replace.
        :param inheritable: Whether fd2 is inherited by programs this one
            runs.

        :returns: fd2.
        :raises: OSError
    """
    fd = _index(fd)
    fd2 = _index(fd2)
    result = _fds.dup(fd, fd2, bool(inheritable))
    return result


def pipe() -> tuple:
    """
        A pipe: the descriptors of its read and write ends, not inherited
        by programs this one runs.

        :returns: (read end, write end).
        :raises: OSError
    """
    result = _fds.pipe()
    return result


def get_inheritable(fd: int) -> bool:
    """
        Whether programs this one runs inherit a descriptor.

        :param fd: The descriptor.

        :returns: Whether they do.
        :raises: OSError
    """
    fd = _index(fd)
    result = _fds.get_inheritable(fd)
    return result


def set_inheritable(fd: int, inheritable: bool) -> None:
    """
        Sets whether programs this one runs inherit a descriptor.

        :param fd: The descriptor.
        :param inheritable: Whether they do.

        :raises: OSError
    """
    fd = _index(fd)
    _fds.set_inheritable(fd, bool(inheritable))
    return


def get_blocking(fd: int) -> bool:
    """
        Whether reads and writes of a descriptor wait (O_NONBLOCK not set).

        :param fd: The descriptor.

        :returns: Whether they do.
        :raises: OSError
    """
    fd = _index(fd)
    result = _fds.get_blocking(fd)
    return result


def utime(path: object, times: object = None, *, ns: object = None, dir_fd: object = None,
          follow_symlinks: bool = True) -> None:
    """
        Sets a file's access and modification times (under `loup run`,
        nothing changes).

        :param path: The path, or a descriptor.
        :param times: None for now, or (atime, mtime) in seconds.
        :param ns: (atime, mtime) in nanoseconds, instead of times.
        :param dir_fd: A directory descriptor a relative path starts from.
        :param follow_symlinks: False to change a symbolic link itself.

        :raises: OSError, TypeError, ValueError
    """
    fd = _dir_fd(dir_fd=dir_fd)
    if times is not None and ns is not None:
        raise ValueError("utime: you may specify either 'times' or 'ns' but not both")
    stamps = None
    if times is not None:
        if not isinstance(times, tuple) or len(times) != 2:
            raise TypeError("utime: 'times' must be either a tuple of two numbers or None")
        stamps = []
        for value in times:
            if isinstance(value, float):
                whole = int(value // 1)
                frac = int((value - whole) * 1e9)
                stamps.extend([whole, frac])
            else:
                stamps.extend([_index(value), 0])
    elif ns is not None:
        if not isinstance(ns, tuple) or len(ns) != 2:
            raise TypeError("utime: 'ns' must be a tuple of two ints")
        access_ns = _index(ns[0])
        modify_ns = _index(ns[1])
        stamps = [access_ns // 1000000000, access_ns % 1000000000, modify_ns // 1000000000, modify_ns % 1000000000]
    _check_fd_options(function="utime", path=path, dir_fd=dir_fd, follow_symlinks=follow_symlinks)
    if _is_fd(path=path) or dir_fd is not None:
        if not _AT:
            raise _unavailable(function="utime", argument="fd")
        now = 1 if stamps is None else 0
        values = stamps if stamps is not None else [0, 0, 0, 0]
        if _is_fd(path=path):
            args = (path, 1, now, *values)
        else:
            text, _ = _path(path=path, function="utime", kinds=_PATH_FD_KINDS)
            args = (fd, 1 if follow_symlinks else 0, now, *values, text)
        _call(name="atutime", args=args, path=path)
        return
    text, _ = _path(path=path, function="utime", kinds=_PATH_FD_KINDS)
    _os.utime(text, stamps, follow_symlinks)
    return


def access(path: object, mode: int, *, dir_fd: object = None, effective_ids: bool = False,
           follow_symlinks: bool = True) -> bool:
    """
        Whether path may be used with mode (under `loup run`, whether it
        exists).

        :param path: The path.
        :param mode: F_OK, or R_OK, W_OK and X_OK combined.
        :param dir_fd: A directory descriptor a relative path starts from.
        :param effective_ids: Whether to check with the effective ids.
        :param follow_symlinks: False to check a symbolic link itself.

        :returns: Whether it may.
    """
    fd = _dir_fd(dir_fd=dir_fd)
    text, _ = _path(path=path, function="access")
    mode = _index(mode)
    if dir_fd is None and not effective_ids and follow_symlinks:
        result = _os.access(text, mode)
        return result
    if not _AT:
        argument = "effective_ids" if effective_ids else "follow_symlinks"
        raise _unavailable(function="access", argument=argument)
    flags = 0
    if effective_ids:
        flags |= _AT_EACCESS
    if not follow_symlinks:
        flags |= _AT_SYMLINK_NOFOLLOW
    code, _, _ = _os.ccall("ataccess", fd, mode, flags, text)
    result = code == 0
    return result


def getcwd() -> str:
    """
        The current directory.

        :returns: The path.
    """
    result = _os.getcwd()
    return result


def chdir(path: object) -> None:
    """
        Changes the current directory.

        :param path: The directory, or a descriptor of it.

        :raises: OSError
    """
    if _is_fd(path=path):
        fchdir(path)
        return
    text, _ = _path(path=path, function="chdir", kinds=_PATH_FD_KINDS)
    _os.chdir(text)
    return


def fchdir(fd: object) -> None:
    """
        Changes the current directory to a descriptor's directory.

        :param fd: The descriptor, or an object with a fileno() method.

        :raises: OSError
    """
    descriptor = _fileno(fd=fd)
    _need_native(what="fchdir")
    _call(name="fchdir", args=(descriptor,))
    return


def getcwdb() -> bytes:
    """
        getcwd() as bytes.

        :returns: The path.
    """
    result = _os.getcwd().encode("utf-8")
    return result


def _fd_entries(fd: int) -> list:
    """
        The entries of a directory descriptor's directory, read through the
        directory's path (Darwin's fcntl F_GETPATH; the descriptor's
        position does not move).

        :param fd: The descriptor.

        :returns: (name, kind) pairs, as _os.scandir gives them.
        :raises: OSError
    """
    _need_native(what="listdir")
    if not _DARWIN:
        raise _unavailable(function="listdir", argument="fd")
    info = fstat(fd)
    if info.st_mode & 0o170000 != _S_IFDIR:
        raise _os_error(code=20, path=fd)
    # F_GETPATH, into a MAXPATHLEN buffer.
    _, data = _os.control_buffer(fd, 50, bytes(1024), False)
    directory = data[:data.index(b"\0")].decode("utf-8")
    result = _os.scandir(directory)
    return result


def listdir(path: object = None) -> list:
    """
        The names of the entries in a directory, without '.' and '..'.

        :param path: The directory (default '.'), or a descriptor of it;
            bytes give bytes names.

        :returns: The names.
        :raises: OSError
    """
    if path is None:
        path = "."
    if _is_fd(path=path):
        entries = _fd_entries(fd=path)
        result = [name for name, _ in entries]
        return result
    text, is_bytes = _path(path=path, function="listdir", kinds=_PATH_FD_NONE_KINDS)
    entries = _os.scandir(text)
    if is_bytes:
        result = [name.encode("utf-8") for name, _ in entries]
        return result
    result = [name for name, _ in entries]
    return result


class DirEntry:
    """
        An entry of scandir(): its name and kind are known without a stat.
    """

    def __init__(self, directory: str, name: str, kind: int, is_bytes: bool, dir_fd: object = None):
        self._dir_fd = dir_fd
        if directory == "." or dir_fd is not None:
            full = name
        elif directory.endswith("/"):
            full = directory + name
        else:
            full = directory + "/" + name
        if is_bytes:
            self.name = name.encode("utf-8")
            self.path = full.encode("utf-8")
        else:
            self.name = name
            self.path = full
        self._text = full
        self._kind = kind
        self._stat = None
        self._lstat = None

    def _followed_kind(self) -> int:
        """
            The entry's kind, following a symbolic link (3 for a dangling
            one).

            :returns: The kind code.
        """
        if self._kind != 2:
            result = self._kind
            return result
        try:
            st = self.stat()
        except OSError:
            return 3
        file_type = st.st_mode & 0o170000
        if file_type == _S_IFDIR:
            return 1
        if file_type == _S_IFREG:
            return 0
        return 3

    def _kind_of(self, follow_symlinks: bool) -> int:
        """
            The entry's kind, following a symbolic link or not.

            :param follow_symlinks: Whether to follow one.

            :returns: The kind code.
        """
        if follow_symlinks:
            result = self._followed_kind()
            return result
        result = self._kind
        return result

    def is_dir(self, *, follow_symlinks: bool = True) -> bool:
        """
            Whether the entry is a directory.
        """
        kind = self._kind_of(follow_symlinks=follow_symlinks)
        result = kind == 1
        return result

    def is_file(self, *, follow_symlinks: bool = True) -> bool:
        """
            Whether the entry is a file.
        """
        kind = self._kind_of(follow_symlinks=follow_symlinks)
        result = kind == 0
        return result

    def is_symlink(self) -> bool:
        """
            Whether the entry is a symbolic link.
        """
        result = self._kind == 2
        return result

    def is_junction(self) -> bool:
        """
            Whether the entry is a junction (a Windows notion: never).
        """
        return False

    def stat(self, *, follow_symlinks: bool = True) -> stat_result:
        """
            The entry's stat_result, read once.
        """
        if follow_symlinks:
            if self._stat is None:
                self._stat = stat(self._text, dir_fd=self._dir_fd)
            result = self._stat
            return result
        if self._lstat is None:
            self._lstat = stat(self._text, dir_fd=self._dir_fd, follow_symlinks=False)
        result = self._lstat
        return result

    def inode(self) -> int:
        """
            The entry's inode number.
        """
        info = self.stat(follow_symlinks=False)
        result = info.st_ino
        return result

    def __fspath__(self) -> object:
        result = self.path
        return result

    def __repr__(self) -> str:
        text = f"<DirEntry {self.name!r}>"
        return text

    @classmethod
    def __class_getitem__(cls, item: object) -> object:
        from _types import GenericAlias
        result = GenericAlias(cls, item)
        return result


DirEntry.__module__ = "posix"


class _ScandirIterator:
    """
        The iterator scandir() returns.
    """

    def __init__(self, entries: list):
        self._entries = entries
        self._next = 0

    def __iter__(self) -> "_ScandirIterator":
        return self

    def __next__(self) -> DirEntry:
        """
            The next entry.

            :raises: StopIteration
        """
        if self._next >= len(self._entries):
            raise StopIteration
        entry = self._entries[self._next]
        self._next += 1
        return entry

    def close(self) -> None:
        self._next = len(self._entries)
        return

    def __enter__(self) -> "_ScandirIterator":
        return self

    def __exit__(self, *args: object) -> None:
        self.close()
        return


_ScandirIterator.__name__ = "ScandirIterator"
_ScandirIterator.__qualname__ = "ScandirIterator"
_ScandirIterator.__module__ = "posix"


def scandir(path: object = None) -> _ScandirIterator:
    """
        An iterator of DirEntry objects for a directory's entries.

        :param path: The directory (default '.'), or a descriptor of it.

        :returns: The iterator.
        :raises: OSError
    """
    if path is None:
        path = "."
    if _is_fd(path=path):
        entries = [DirEntry(directory="", name=name, kind=kind, is_bytes=False, dir_fd=path)
                   for name, kind in _fd_entries(fd=path)]
        result = _ScandirIterator(entries=entries)
        return result
    text, is_bytes = _path(path=path, function="scandir", kinds=_PATH_FD_NONE_KINDS)
    entries = [DirEntry(directory=text, name=name, kind=kind, is_bytes=is_bytes)
               for name, kind in _os.scandir(text)]
    result = _ScandirIterator(entries=entries)
    return result


def mkdir(path: object, mode: int = 0o777, *, dir_fd: object = None) -> None:
    """
        Creates a directory (its parent must exist).

        :param path: The path.
        :param mode: The permission bits (less the umask).
        :param dir_fd: A directory descriptor a relative path starts from.

        :raises: OSError
    """
    fd = _dir_fd(dir_fd=dir_fd)
    text, is_bytes = _path(path=path, function="mkdir")
    if dir_fd is not None:
        _call(name="atmkdir", args=(fd, _index(mode), text), path=path)
        return
    if not _NATIVE:
        # io.fs makes the missing parents too; the C library does not.
        if _os.exists(text):
            raise _os_error(code=17, path=path)
        parent = text.rstrip("/").rpartition("/")[0]
        if parent != "" and not _os.isdir(parent):
            code = 20 if _os.exists(parent) else 2
            raise _os_error(code=code, path=path)
    try:
        _os.mkdir(text, mode)
    except OSError as e:
        if is_bytes:
            e.filename = path
        raise
    return


def rmdir(path: object, *, dir_fd: object = None) -> None:
    """
        Removes an empty directory.

        :param path: The path.
        :param dir_fd: A directory descriptor a relative path starts from.

        :raises: OSError
    """
    fd = _dir_fd(dir_fd=dir_fd)
    text, is_bytes = _path(path=path, function="rmdir")
    if dir_fd is not None:
        _call(name="atunlink", args=(fd, _AT_REMOVEDIR, text), path=path)
        return
    try:
        _os.rmdir(text)
    except OSError as e:
        if is_bytes:
            e.filename = path
        raise
    return


def remove(path: object, *, dir_fd: object = None) -> None:
    """
        Removes a file.

        :param path: The path.
        :param dir_fd: A directory descriptor a relative path starts from.

        :raises: OSError
    """
    fd = _dir_fd(dir_fd=dir_fd)
    text, is_bytes = _path(path=path, function="remove")
    if dir_fd is not None:
        _call(name="atunlink", args=(fd, 0, text), path=path)
        return
    if not _NATIVE and _os.isdir(text):
        raise _os_error(code=1 if _DARWIN else 21, path=path)
    try:
        _os.remove(text)
    except OSError as e:
        if is_bytes:
            e.filename = path
        raise
    return


def unlink(path: object, *, dir_fd: object = None) -> None:
    """
        Removes a file (CPython's unlink is a function of its own).

        :param path: The path.
        :param dir_fd: A directory descriptor a relative path starts from.

        :raises: OSError
    """
    remove(path, dir_fd=dir_fd)
    return


def rename(src: object, dst: object, *, src_dir_fd: object = None, dst_dir_fd: object = None) -> None:
    """
        Renames a file or directory.

        :param src: The old path.
        :param dst: The new path.
        :param src_dir_fd: A directory descriptor a relative src starts from.
        :param dst_dir_fd: A directory descriptor a relative dst starts from.

        :raises: OSError
    """
    src_fd = _dir_fd(dir_fd=src_dir_fd)
    dst_fd = _dir_fd(dir_fd=dst_dir_fd)
    old, _ = _path(path=src, what="src")
    new, _ = _path(path=dst, what="dst")
    if src_dir_fd is not None or dst_dir_fd is not None:
        _call(name="atrename", args=(src_fd, dst_fd, old, new), path=src, path2=dst)
        return
    _os.rename(old, new)
    return


def replace(src: object, dst: object, *, src_dir_fd: object = None, dst_dir_fd: object = None) -> None:
    """
        Renames a file or directory, replacing dst (CPython's replace is a
        function of its own).

        :param src: The old path.
        :param dst: The new path.
        :param src_dir_fd: A directory descriptor a relative src starts from.
        :param dst_dir_fd: A directory descriptor a relative dst starts from.

        :raises: OSError
    """
    rename(src, dst, src_dir_fd=src_dir_fd, dst_dir_fd=dst_dir_fd)
    return


def readlink(path: object, *, dir_fd: object = None) -> object:
    """
        The target a symbolic link points to.

        :param path: The link.
        :param dir_fd: A directory descriptor a relative path starts from.

        :returns: The target, bytes for a bytes path.
        :raises: OSError
    """
    fd = _dir_fd(dir_fd=dir_fd)
    text, is_bytes = _path(path=path, function="readlink")
    if dir_fd is not None:
        _, blobs = _call(name="atreadlink", args=(fd, text), path=path)
        data = blobs[0]
        if is_bytes:
            return data
        result = data.decode("utf-8")
        return result
    target = _os.readlink(text)
    if is_bytes:
        result = target.encode("utf-8")
        return result
    return target


def symlink(src: object, dst: object, target_is_directory: bool = False, *, dir_fd: object = None) -> None:
    """
        Makes dst a symbolic link to src.

        :param src: The target.
        :param dst: The link to make.
        :param target_is_directory: Ignored (it matters on Windows).
        :param dir_fd: A directory descriptor a relative dst starts from.

        :raises: OSError
    """
    fd = _dir_fd(dir_fd=dir_fd)
    target, _ = _path(path=src, what="src")
    link_path, _ = _path(path=dst, what="dst")
    if dir_fd is not None:
        _call(name="atsymlink", args=(fd, target, link_path), path=src, path2=dst)
        return
    _os.symlink(target, link_path)
    return


def link(src: object, dst: object, *, src_dir_fd: object = None, dst_dir_fd: object = None,
         follow_symlinks: bool = True) -> None:
    """
        Makes dst a hard link to src.

        :param src: The existing file.
        :param dst: The link to make.
        :param src_dir_fd: A directory descriptor a relative src starts from.
        :param dst_dir_fd: A directory descriptor a relative dst starts from.
        :param follow_symlinks: False to link a symbolic link itself.

        :raises: OSError
    """
    src_fd = _dir_fd(dir_fd=src_dir_fd)
    dst_fd = _dir_fd(dir_fd=dst_dir_fd)
    old, _ = _path(path=src, what="src")
    new, _ = _path(path=dst, what="dst")
    if src_dir_fd is None and dst_dir_fd is None and follow_symlinks:
        _os.link(old, new)
        return
    if not _AT:
        raise _unavailable(function="link", argument="follow_symlinks")
    _call(name="atlink", args=(src_fd, dst_fd, 1 if follow_symlinks else 0, old, new), path=src, path2=dst)
    return


def chmod(path: object, mode: int, *, dir_fd: object = None, follow_symlinks: bool = True) -> None:
    """
        Changes a file's permission bits.

        :param path: The path, or a descriptor.
        :param mode: The bits.
        :param dir_fd: A directory descriptor a relative path starts from.
        :param follow_symlinks: False to change a symbolic link itself.

        :raises: OSError
    """
    fd = _dir_fd(dir_fd=dir_fd)
    if _is_fd(path=path):
        _check_fd_options(function="chmod", path=path, dir_fd=dir_fd, follow_symlinks=follow_symlinks)
        fchmod(path, mode)
        return
    text, _ = _path(path=path, function="chmod", kinds=_PATH_FD_KINDS)
    mode = _index(mode)
    if dir_fd is None and follow_symlinks:
        _os.chmod(text, mode)
        return
    if not _AT:
        raise _unavailable(function="chmod", argument="follow_symlinks")
    if dir_fd is None:
        _call(name="atlchmod", args=(_AT_FDCWD, mode, text), path=path)
        return
    _call(name="atchmod", args=(fd, mode, 1 if follow_symlinks else 0, text), path=path)
    return


def lchmod(path: object, mode: int) -> None:
    """
        Changes the permission bits of a file, or of a symbolic link
        itself.

        :param path: The path.
        :param mode: The bits.

        :raises: OSError
    """
    chmod(path, mode, follow_symlinks=False)
    return


def _id(value: object, what: str) -> int:
    """
        A uid or gid argument, as CPython converts it (-1 leaves the id as
        it is).

        :param value: The argument.
        :param what: "uid" or "gid".

        :returns: The id.
        :raises: TypeError, OverflowError
    """
    if isinstance(value, float) or not hasattr(type(value), "__index__"):
        raise TypeError(f"{what} should be integer, not {type(value).__name__}")
    number = _index(value)
    if number == -1:
        return -1
    # As CPython's _Py_Uid_Converter words it: a value that fits a C long
    # but not a uid_t is "less than minimum".
    if number >= 1 << 63:
        raise OverflowError(f"{what} is greater than maximum")
    if number < 0 or number > 0xFFFFFFFF:
        raise OverflowError(f"{what} is less than minimum")
    return number


def chown(path: object, uid: int, gid: int, *, dir_fd: object = None, follow_symlinks: bool = True) -> None:
    """
        Changes a file's owner and group (-1 leaves one as it is).

        :param path: The path, or a descriptor.
        :param uid: The owner.
        :param gid: The group.
        :param dir_fd: A directory descriptor a relative path starts from.
        :param follow_symlinks: False to change a symbolic link itself.

        :raises: OSError
    """
    fd = _dir_fd(dir_fd=dir_fd)
    user = _id(value=uid, what="uid")
    group = _id(value=gid, what="gid")
    if _is_fd(path=path):
        _check_fd_options(function="chown", path=path, dir_fd=dir_fd, follow_symlinks=follow_symlinks)
        fchown(path, user, group)
        return
    text, _ = _path(path=path, function="chown", kinds=_PATH_FD_KINDS)
    _need_native(what="chown")
    _call(name="atchown", args=(fd, user, group, 1 if follow_symlinks else 0, text), path=path)
    return


def lchown(path: object, uid: int, gid: int) -> None:
    """
        Changes the owner and group of a file, or of a symbolic link
        itself.

        :param path: The path.
        :param uid: The owner.
        :param gid: The group.

        :raises: OSError
    """
    user = _id(value=uid, what="uid")
    group = _id(value=gid, what="gid")
    text, _ = _path(path=path, function="lchown")
    _need_native(what="lchown")
    _call(name="lchown", args=(user, group, text), path=path)
    return


def fchown(fd: int, uid: int, gid: int) -> None:
    """
        Changes the owner and group of a descriptor's file.

        :param fd: The descriptor.
        :param uid: The owner.
        :param gid: The group.

        :raises: OSError
    """
    descriptor = _index(fd)
    user = _id(value=uid, what="uid")
    group = _id(value=gid, what="gid")
    _need_native(what="fchown")
    _call(name="fchown", args=(descriptor, user, group))
    return


def chflags(path: object, flags: int, follow_symlinks: bool = True) -> None:
    """
        Sets a file's flags (UF_* and SF_* of the stat module).

        :param path: The path.
        :param flags: The flags.
        :param follow_symlinks: False to change a symbolic link itself.

        :raises: OSError
    """
    text, _ = _path(path=path, function="chflags")
    value = _index(flags)
    _need_native(what="chflags")
    _call(name="chflags", args=(value, 1 if follow_symlinks else 0, text), path=path)
    return


def lchflags(path: object, flags: int) -> None:
    """
        Sets the flags of a file, or of a symbolic link itself.

        :param path: The path.
        :param flags: The flags.

        :raises: OSError
    """
    chflags(path, flags, follow_symlinks=False)
    return


def mkfifo(path: object, mode: int = 0o666, *, dir_fd: object = None) -> None:
    """
        Makes a FIFO (a named pipe).

        :param path: The path.
        :param mode: The permission bits (less the umask).
        :param dir_fd: A directory descriptor a relative path starts from.

        :raises: OSError
    """
    fd = _dir_fd(dir_fd=dir_fd)
    text, _ = _path(path=path, function="mkfifo")
    bits = _index(mode)
    _need_native(what="mkfifo")
    # As CPython: the error names no file.
    _call(name="atmkfifo", args=(fd, bits, text))
    return


def mknod(path: object, mode: int = 0o600, device: int = 0, *, dir_fd: object = None) -> None:
    """
        Makes a file system node (a file, device special file or FIFO).

        :param path: The path.
        :param mode: The type and permission bits.
        :param device: The device, for a device special file.
        :param dir_fd: A directory descriptor a relative path starts from.

        :raises: OSError
    """
    fd = _dir_fd(dir_fd=dir_fd)
    text, _ = _path(path=path, function="mknod")
    bits = _index(mode)
    number = _index(device)
    _need_native(what="mknod")
    # As CPython: the error names no file.
    _call(name="atmknod", args=(fd, bits, number, text))
    return


# Darwin's "no device" (sys/types.h).
NODEV = -1


def _dev_t(value: object) -> int:
    """
        A device number argument as C's dev_t (Darwin's int32), checked as
        CPython's _Py_Dev_Converter checks it: -1 is NODEV.

        :param value: The argument.

        :returns: The number.
        :raises: TypeError, OverflowError
    """
    number = _index(value)
    if number == -1:
        return number
    if number < 0:
        raise OverflowError("can't convert negative int to unsigned")
    if number > 0x7FFFFFFF:
        raise OverflowError("Python int too large to convert to C dev_t")
    return number


def major(device: int, /) -> int:
    """Extracts a device major number from a raw device number."""
    number = _dev_t(value=device)
    result = (number >> 24) & 0xFF
    return result


def minor(device: int, /) -> int:
    """Extracts a device minor number from a raw device number."""
    number = _dev_t(value=device)
    result = number & 0xFFFFFF
    return result


def makedev(major: int, minor: int, /) -> int:
    """Composes a raw device number from the major and minor device numbers."""
    high = _dev_t(value=major)
    low = _dev_t(value=minor)
    # Darwin's makedev() in an int32 dev_t.
    result = ((high << 24) | low) & 0xFFFFFFFF
    if result > 0x7FFFFFFF:
        result -= 1 << 32
    return result


def umask(mask: int) -> int:
    """
        Sets the file mode creation mask.

        :param mask: The new mask.

        :returns: The previous mask.
    """
    result = _os.umask(mask)
    return result


# ------------------------------------------------------------ the process

def _read_environ() -> dict:
    """
        The process's environment, as CPython's posix.environ holds it.

        :returns: A dict of bytes names to bytes values.
    """
    result = {}
    for key, value in _os.environ():
        result[key] = value
    return result


environ = _read_environ()


def _create_environ() -> dict:
    """
        A fresh copy of the environment (os.reload_environ).

        :returns: The dict.
    """
    result = _read_environ()
    for key in list(result):
        if key in _unset:
            del result[key]
    result.update(_set)
    return result


# What putenv and unsetenv changed, for _create_environ.
_set = {}
_unset = set()


def _env_bytes(value: object, what: str) -> bytes:
    """
        An environment name or value as bytes (os.fsencode, with CPython's
        check for an embedded null byte).

        :param value: A str, bytes or path-like object.
        :param what: What it is, for errors.

        :returns: The bytes.
        :raises: TypeError, ValueError
    """
    if not isinstance(value, (str, bytes)) and not hasattr(type(value), "__fspath__"):
        msg = f"expected str, bytes or os.PathLike object, not {type(value).__name__}"
        raise TypeError(msg)
    result = _fs_bytes(value=value)
    return result


def putenv(name: object, value: object) -> None:
    """
        Sets an environment variable, for this process only.

        :param name: The name.
        :param value: The value.

        :raises: ValueError
    """
    key = _env_bytes(value=name, what="str")
    data = _env_bytes(value=value, what="str")
    if b"=" in key:
        raise ValueError("illegal environment variable name")
    if len(key) == 0:
        # The C library's setenv() refuses it.
        raise OSError(22, strerror(22))
    _set[key] = data
    _unset.discard(key)
    return


def unsetenv(name: object) -> None:
    """
        Removes an environment variable, for this process only.

        :param name: The name.

        :raises: ValueError
    """
    key = _env_bytes(value=name, what="str")
    if len(key) == 0 or b"=" in key:
        # The C library's unsetenv() refuses them.
        raise OSError(22, strerror(22))
    _set.pop(key, None)
    _unset.add(key)
    return


def _ids() -> tuple:
    """
        (pid, ppid, uid, euid, gid, egid).

        :returns: The ids (zeros under `loup run`).
    """
    result = _os.ids()
    return result


def getpid() -> int:
    """
        The process id.
    """
    pid, _, _, _, _, _ = _ids()
    return pid


def getppid() -> int:
    """
        The parent process's id.
    """
    _, ppid, _, _, _, _ = _ids()
    return ppid


def getuid() -> int:
    """
        The real user id.
    """
    _, _, uid, _, _, _ = _ids()
    return uid


def geteuid() -> int:
    """
        The effective user id.
    """
    _, _, _, euid, _, _ = _ids()
    return euid


def getgid() -> int:
    """
        The real group id.
    """
    _, _, _, _, gid, _ = _ids()
    return gid


def getegid() -> int:
    """
        The effective group id.
    """
    _, _, _, _, _, egid = _ids()
    return egid


def uname() -> uname_result:
    """
        The system's names.

        :returns: The uname_result.
        :raises: OSError
    """
    values = _os.uname()
    if len(values) != 5:
        raise OSError("uname is not available under loup run")
    result = uname_result(values)
    return result


def cpu_count() -> object:
    """
        The number of CPUs.

        :returns: The count, or None if it is not known.
    """
    count = _os.cpu_count()
    if count <= 0:
        return None
    return count


def urandom(size: int) -> bytes:
    """
        size random bytes from the kernel (getentropy; under `loup run`,
        /dev/urandom read with head(1)).

        :param size: The count.

        :returns: The bytes.
        :raises: TypeError, OverflowError, ValueError, OSError
    """
    size = _index(size)
    if size > sys.maxsize or size < -sys.maxsize - 1:
        raise OverflowError("Python int too large to convert to C ssize_t")
    if size < 0:
        raise ValueError("size cannot be negative")
    if size == 0:
        return b""
    data = _os.urandom(size)
    if data is not None:
        return data
    code, out, err = _os.run(["head", "-c", str(size), "/dev/urandom"])
    if code != 0 or len(out) != size:
        raise OSError(5, strerror(5))
    return out


def times() -> times_result:
    """
        Process times: the CPU time used, and the time since an arbitrary
        point.

        :returns: The times_result.
    """
    import time
    result = times_result((time.process_time(), 0.0, 0.0, 0.0, time.monotonic()))
    return result


def system(command: object) -> int:
    """
        Runs a shell command.

        :param command: The command.

        :returns: Its exit status, as wait() reports it.
    """
    text, _ = _path(path=command, what="command")
    if not _NATIVE:
        result = _os.system(text) << 8
        return result
    # As the C library's system() does: /bin/sh -c command, with the
    # environment the program sees, the parent ignoring SIGINT and SIGQUIT
    # while it waits (the child keeps their dispositions: an ignored signal
    # would stay ignored across the exec).
    import _posixsubprocess
    import sys
    argv = [b"/bin/sh", b"-c", text.encode("utf-8")]
    pid = _posixsubprocess._spawn(argv)
    # Ignored without the kqueue watching them (a SIGINT meanwhile must not
    # raise KeyboardInterrupt afterwards).
    _os.sig_unwatch(2, True)
    _os.sig_unwatch(3, True)
    try:
        while True:
            done, status = waitpid(pid, 0)
            if not WIFSTOPPED(status):
                break
    finally:
        # Back to what the program set.
        import _signal
        _signal._reinstall(2)
        _signal._reinstall(3)
    return status


# ioctl() request for a terminal's window size.
_TIOCGWINSZ = 0x40087468 if _DARWIN else 0x5413


def get_terminal_size(fd: int = 1, /) -> terminal_size:
    """Return the size of the terminal window as (columns, lines).

The optional argument fd (default standard output) specifies
which file descriptor should be queried.

If the file descriptor is not connected to a terminal, an OSError
is thrown.

This function will only be defined if an implementation is
available for this system.

shutil.get_terminal_size is the high-level function which should
normally be used, os.get_terminal_size is the low-level implementation."""
    descriptor = _index(fd)
    if not _NATIVE:
        raise OSError(25, strerror(25))
    _, data = _os.control_buffer(descriptor, _TIOCGWINSZ, bytes(8), True)
    lines = int.from_bytes(data[0:2], "little")
    columns = int.from_bytes(data[2:4], "little")
    result = terminal_size((columns, lines))
    return result


def isatty(fd: int) -> bool:
    """
        Whether fd is a terminal.

        :param fd: The descriptor.

        :returns: Whether it is.
    """
    result = _os.isatty(fd)
    return result


def device_encoding(fd: int) -> object:
    """
        The encoding of a terminal: None (not known).

        :returns: None.
    """
    return None


def _exit(status: int) -> None:
    """
        Exits the process at once, without cleanup: buffers are not flushed
        and atexit functions do not run. Under `loup run`, which cannot end
        the process that way, it raises SystemExit.

        :param status: The exit status.

        :raises: SystemExit
    """
    code = _index(status)
    if _NATIVE:
        _os.exit_now(code)
    raise SystemExit(code)


def waitstatus_to_exitcode(status: int) -> int:
    """
        The exit code a wait() status means.

        :param status: The status.

        :returns: The exit code, or minus the signal number.
        :raises: ValueError
    """
    if status & 0x7F == 0:
        result = (status >> 8) & 0xFF
        return result
    if status & 0x7F != 0x7F:
        result = -(status & 0x7F)
        return result
    raise ValueError(f"invalid wait status: {status}")


# ------------------------------------------------------------ processes
#
# Natively these are the C library's (src/posixnative.loup). `loup run`
# cannot start or signal processes: there fork, the exec calls, waitpid and
# kill raise OSError (ENOSYS).

WNOHANG = 1
WUNTRACED = 2
if _DARWIN:
    WEXITED = 4
    WSTOPPED = 8
    WCONTINUED = 16
    WNOWAIT = 32
else:
    WEXITED = 4
    WSTOPPED = 2
    WCONTINUED = 8
    WNOWAIT = 0x1000000
P_ALL = 0
P_PID = 1
P_PGID = 2

_ENOSYS = 78 if _DARWIN else 38


def _need_native(what: str) -> None:
    """
        Raises OSError (ENOSYS) under `loup run`, which cannot call the C
        library's process functions.

        :param what: The function.

        :raises: OSError
    """
    if not _NATIVE:
        raise OSError(_ENOSYS, strerror(_ENOSYS))
    return


def WIFEXITED(status: int) -> bool:
    """Return True if the process returning status exited via the exit() system call."""
    result = _index(status) & 0x7F == 0
    return result


def WEXITSTATUS(status: int) -> int:
    """Return the process return code from status."""
    result = (_index(status) >> 8) & 0xFF
    return result


def WIFSIGNALED(status: int) -> bool:
    """Return True if the process returning status was terminated by a signal."""
    low = _index(status) & 0x7F
    result = low != 0x7F and low != 0
    return result


def WTERMSIG(status: int) -> int:
    """Return the signal that terminated the process that provided the status value."""
    result = _index(status) & 0x7F
    return result


def WIFSTOPPED(status: int) -> bool:
    """Return True if the process returning status was stopped."""
    value = _index(status)
    result = value & 0x7F == 0x7F and (value >> 8) & 0xFF != 0x13
    return result


def WSTOPSIG(status: int) -> int:
    """Return the signal that stopped the process that provided the status value."""
    result = (_index(status) >> 8) & 0xFF
    return result


def WIFCONTINUED(status: int) -> bool:
    """Return True if a particular process was continued from a job control stop.

Return True if the process returning status was continued from a
job control stop."""
    value = _index(status)
    result = value & 0x7F == 0x7F and (value >> 8) & 0xFF == 0x13
    return result


def WCOREDUMP(status: int) -> bool:
    """Return True if the process returning status was dumped to a core file."""
    result = _index(status) & 0x80 != 0
    return result


# register_at_fork()'s callables.
_before_fork = []
_after_fork_child = []
_after_fork_parent = []


# register_at_fork's "not given" (an explicit None is an error, as in C).
_NOT_GIVEN = object()


def register_at_fork(*, before: object = _NOT_GIVEN, after_in_child: object = _NOT_GIVEN,
                     after_in_parent: object = _NOT_GIVEN) -> None:
    """Register callables to be called when forking a new process.

  before
    A callable to be called in the parent before the fork() syscall.
  after_in_child
    A callable to be called in the child after fork().
  after_in_parent
    A callable to be called in the parent after fork().

'before' callbacks are called in reverse order.
'after_in_child' and 'after_in_parent' callbacks are called in order."""
    if before is _NOT_GIVEN and after_in_child is _NOT_GIVEN and after_in_parent is _NOT_GIVEN:
        raise TypeError("At least one argument is required.")
    for label, value in (("before", before), ("after_in_child", after_in_child),
                         ("after_in_parent", after_in_parent)):
        if value is not _NOT_GIVEN and not callable(value):
            msg = f"'{label}' must be callable, not {type(value).__name__}"
            raise TypeError(msg)
    if before is not _NOT_GIVEN:
        _before_fork.append(before)
    if after_in_child is not _NOT_GIVEN:
        _after_fork_child.append(after_in_child)
    if after_in_parent is not _NOT_GIVEN:
        _after_fork_parent.append(after_in_parent)
    return


def _run_fork_hooks(hooks: list) -> None:
    """
        Calls fork hooks; an exception in one is reported and the others
        still run, as CPython does.

        :param hooks: The callables, in the order to call them.
    """
    import sys
    for hook in hooks:
        try:
            hook()
        except BaseException as exc:
            # CPython calls the hooks from C: no entry for this frame.
            tb = exc.__traceback__
            if tb is not None:
                exc.__traceback__ = tb.tb_next
            _loup.unraisable(exc, f"Exception ignored in fork hook {hook!r}")
    return


def _warn_fork_threads(what: str) -> None:
    """
        As CPython: forking while other threads run warns that the child
        (where only the calling thread lives on) may deadlock.

        :param what: The function (fork or forkpty).
    """
    import _loupthread
    if _loupthread.count() == 0:
        return
    import warnings
    msg = (f"This process (pid={getpid()}) is multi-threaded, use of {what}() "
           "may lead to deadlocks in the child.")
    warnings.warn(msg, DeprecationWarning, skip_file_prefixes=("<lib>/",))
    return


def fork() -> int:
    """Fork a child process.

Return 0 to child process and PID of child to parent process."""
    _need_native(what="fork")
    _run_fork_hooks(hooks=list(reversed(_before_fork)))
    _warn_fork_threads(what="fork")
    pid = _os.fork()
    if pid == 0:
        _run_fork_hooks(hooks=list(_after_fork_child))
    else:
        _run_fork_hooks(hooks=list(_after_fork_parent))
    return pid


def _exec_args(argv: object, what: str) -> list:
    """
        execv()'s argument list, as bytes.

        :param argv: A tuple or list of paths.
        :param what: The function, for messages.

        :returns: The arguments.
        :raises: TypeError, ValueError
    """
    if not isinstance(argv, (tuple, list)):
        msg = f"{what}() arg 2 must be a tuple or list"
        raise TypeError(msg)
    if len(argv) == 0:
        msg = f"{what}() arg 2 must not be empty"
        raise ValueError(msg)
    result = [_fs_bytes(value=arg) for arg in argv]
    if len(result[0]) == 0:
        msg = f"{what}() arg 2 first element cannot be empty"
        raise ValueError(msg)
    return result


def _fs_bytes(value: object) -> bytes:
    """
        A path or argument as bytes (os.fsencode, with CPython's check for
        an embedded null byte).

        :param value: A str, bytes or path-like object.

        :returns: The bytes.
        :raises: TypeError, ValueError
    """
    value = fspath(value)
    data = value.encode("utf-8") if isinstance(value, str) else bytes(value)
    if b"\0" in data:
        raise ValueError("embedded null byte")
    return data


def _env_list(env: object) -> list:
    """
        An environment mapping as a list of b"NAME=value", as execve()
        takes it.

        :param env: A mapping of str or bytes.

        :returns: The entries.
        :raises: ValueError
    """
    entries = []
    for key in env.keys():
        name = _fs_bytes(value=key)
        data = _fs_bytes(value=env[key])
        if len(name) == 0 or b"=" in name:
            raise ValueError("illegal environment variable name")
        entries.append(name + b"=" + data)
    return entries


def execv(path: object, argv: object, /) -> None:
    """Execute an executable path with arguments, replacing current process.

  path
    Path of executable file.
  argv
    Tuple or list of strings."""
    target = _fs_bytes(value=path)
    args = _exec_args(argv=argv, what="execv")
    _need_native(what="execv")
    import os
    _os.execv(target, args, os._child_environ())
    return


def execve(path: object, argv: object, env: object) -> None:
    """Execute an executable path with arguments, replacing current process.

  path
    Path of executable file.
  argv
    Tuple or list of strings.
  env
    Dictionary of strings mapping to strings."""
    target = _fs_bytes(value=path)
    args = _exec_args(argv=argv, what="execve")
    entries = _env_list(env=env)
    _need_native(what="execve")
    _os.execv(target, args, entries)
    return


def waitpid(pid: int, options: int, /) -> tuple:
    """Wait for completion of a given child process.

Returns a tuple of information regarding the child process:
    (pid, status)

The options argument is ignored on Windows."""
    child = _index(pid)
    flags = _index(options)
    _need_native(what="waitpid")
    while True:
        try:
            result = _os.waitpid(child, flags)
        except InterruptedError:
            continue
        return result


def wait() -> tuple:
    """Wait for completion of a child process.

Returns a tuple of information about the child process:
    (pid, status)"""
    _need_native(what="wait")
    result = waitpid(-1, 0)
    return result


def kill(pid: int, signal: int, /) -> None:
    """Kill a process with a signal."""
    target = _index(pid)
    number = _index(signal)
    if not _NATIVE and target == getpid() and number != 0:
        # Under `loup run` no C handler catches it: a signal sent to this
        # process runs the handler the program set, as raise_signal() does.
        import _signal
        handler = _signal._handlers.get(number)
        if callable(handler):
            _signal.raise_signal(number)
            return
    _need_native(what="kill")
    _os.kill(target, number, False)
    # As CPython: the handler of a signal sent to this process runs now.
    _os.sig_check()
    return


def killpg(pgid: int, signal: int, /) -> None:
    """Kill a process group with a signal."""
    target = _index(pgid)
    number = _index(signal)
    _need_native(what="killpg")
    _os.kill(target, number, True)
    return


def getpgid(pid: int) -> int:
    """Call the system call getpgid(), and return the result."""
    target = _index(pid)
    _need_native(what="getpgid")
    result = _os.process_group(0, target, 0)
    return result


def setpgid(pid: int, pgrp: int, /) -> None:
    """Call the system call setpgid(pid, pgrp)."""
    target = _index(pid)
    group = _index(pgrp)
    _need_native(what="setpgid")
    _os.process_group(1, target, group)
    return


def getpgrp() -> int:
    """Return the current process group id."""
    _need_native(what="getpgrp")
    result = _os.process_group(2, 0, 0)
    return result


def setpgrp() -> None:
    """Make the current process the leader of its process group."""
    _need_native(what="setpgrp")
    _os.process_group(1, 0, 0)
    return


def setsid() -> None:
    """Call the system call setsid()."""
    _need_native(what="setsid")
    _os.process_group(3, 0, 0)
    return


def getsid(pid: int, /) -> int:
    """Call the system call getsid(pid) and return the result."""
    target = _index(pid)
    _need_native(what="getsid")
    result = _os.process_group(4, target, 0)
    return result


def set_blocking(fd: int, blocking: bool, /) -> None:
    """Set the blocking mode of the specified file descriptor.

Set the O_NONBLOCK flag if blocking is False,
clear the O_NONBLOCK flag otherwise."""
    descriptor = _index(fd)
    if not _NATIVE:
        # Emulated descriptors never block.
        return
    _os.set_blocking(descriptor, bool(blocking))
    return



def pidfd_open(pid: int, flags: int = 0) -> int:
    """Return a file descriptor referring to the process *pid*.

The descriptor can be used to perform process management without races and
signals."""
    # Linux's pidfd_open(), which CPython has only there, made on Darwin
    # from a kqueue watching the process's exit: the descriptor becomes
    # readable when the process ends, which is how asyncio's child watcher
    # uses it (it needs no thread then). Darwin cannot watch a child that
    # has already exited; its descriptor is readable at once.
    target = _index(pid)
    _index(flags)
    _need_native(what="pidfd_open")
    kq = _os.kqueue()
    # struct kevent: ident, EVFILT_PROC, EV_ADD | EV_ONESHOT, NOTE_EXIT.
    change = (target.to_bytes(8, "little") + (-5 & 0xFFFF).to_bytes(2, "little") + (0x11).to_bytes(2, "little")
              + (0x80000000).to_bytes(4, "little") + bytes(16))
    try:
        _os.kevent(kq, change, 1, 0, 0)
    except ProcessLookupError:
        _os.close(kq)
        _os.kill(target, 0, False)
        read_end, write_end = _os.pipe()
        _os.write(write_end, b"x")
        _os.close(write_end)
        return read_end
    return kq


# ------------------------------------------------------------ more of the C library
#
# Natively on Darwin these are the C library's calls, through _os.ccall
# (src/posixextra.loup); elsewhere, and under `loup run`, they raise
# OSError (ENOSYS).

if _DARWIN:
    O_SHLOCK = 0x10
    O_EXLOCK = 0x20
    O_ASYNC = 0x40
    O_FSYNC = 0x80
    O_EVTONLY = 0x8000
    O_DSYNC = 0x400000
    O_SYMLINK = 0x200000
    O_NOFOLLOW_ANY = 0x20000000
    O_EXEC = 0x40000000
    O_SEARCH = O_EXEC | O_DIRECTORY

    PRIO_PROCESS = 0
    PRIO_PGRP = 1
    PRIO_USER = 2
    PRIO_DARWIN_THREAD = 3
    PRIO_DARWIN_PROCESS = 4
    PRIO_DARWIN_BG = 0x1000
    PRIO_DARWIN_NONUI = 0x1001

    CLD_EXITED = 1
    CLD_KILLED = 2
    CLD_DUMPED = 3
    CLD_TRAPPED = 4
    CLD_STOPPED = 5
    CLD_CONTINUED = 6

    POSIX_SPAWN_OPEN = 0
    POSIX_SPAWN_CLOSE = 1
    POSIX_SPAWN_DUP2 = 2

    ST_RDONLY = 1
    ST_NOSUID = 2

    RTLD_LAZY = 1
    RTLD_NOW = 2
    RTLD_LOCAL = 4
    RTLD_GLOBAL = 8
    RTLD_NOLOAD = 16
    RTLD_NODELETE = 128

    SCHED_OTHER = 1
    SCHED_RR = 2
    SCHED_FIFO = 4

    NODEV = -1

    # The HAVE_* features os.supports_dir_fd and friends are made from,
    # as CPython's on macOS.
    _have_functions = ["HAVE_FACCESSAT", "HAVE_FCHDIR", "HAVE_FCHMOD", "HAVE_FCHMODAT", "HAVE_FCHOWN",
                       "HAVE_FCHOWNAT", "HAVE_FDOPENDIR", "HAVE_FPATHCONF", "HAVE_FSTATAT", "HAVE_FSTATVFS",
                       "HAVE_FTRUNCATE", "HAVE_FUTIMENS", "HAVE_FUTIMES", "HAVE_LCHFLAGS", "HAVE_LCHMOD",
                       "HAVE_LCHOWN", "HAVE_LINKAT", "HAVE_LSTAT", "HAVE_LUTIMES", "HAVE_MKDIRAT",
                       "HAVE_MKFIFOAT", "HAVE_MKNODAT", "HAVE_OPENAT", "HAVE_READLINKAT", "HAVE_RENAMEAT",
                       "HAVE_SYMLINKAT", "HAVE_UNLINKAT", "HAVE_UTIMENSAT"]
    if not _NATIVE:
        # `loup run` has no *at() calls: what CPython builds without them.
        _have_functions = ["HAVE_FCHMOD", "HAVE_FTRUNCATE", "HAVE_LSTAT"]


class statvfs_result(tuple):
    """
        statvfs_result: Result from statvfs or fstatvfs.

        This object may be accessed either as a tuple of
          (bsize, frsize, blocks, bfree, bavail, files, ffree, favail, flag, namemax),
        or via the attributes f_bsize, f_frsize, f_blocks, f_bfree, and so on.

        See os.statvfs for more information.
    """

    n_sequence_fields = 10
    n_fields = 11
    n_unnamed_fields = 0
    _fields = ("f_bsize", "f_frsize", "f_blocks", "f_bfree", "f_bavail", "f_files", "f_ffree", "f_favail",
               "f_flag", "f_namemax")
    __match_args__ = _fields

    def __new__(cls, sequence: object, dict: object = None) -> "statvfs_result":
        seq = tuple(sequence)
        if len(seq) < 10:
            msg = f"os.statvfs_result() takes an at least 10-sequence ({len(seq)}-sequence given)"
            raise TypeError(msg)
        if len(seq) > 11:
            msg = f"os.statvfs_result() takes an at most 11-sequence ({len(seq)}-sequence given)"
            raise TypeError(msg)
        self = tuple.__new__(cls, seq[:10])
        if len(seq) > 10:
            self._fsid = seq[10]
        elif dict is not None and "f_fsid" in dict:
            self._fsid = dict["f_fsid"]
        else:
            self._fsid = None
        return self

    @property
    def f_fsid(self) -> object:
        result = self._fsid
        return result

    def __repr__(self) -> str:
        parts = ", ".join(f"{self._fields[i]}={self[i]!r}" for i in range(10))
        text = f"os.statvfs_result({parts})"
        return text

    def __reduce__(self) -> tuple:
        result = (statvfs_result, (tuple(self), {"f_fsid": self._fsid}))
        return result


for _i in range(10):
    setattr(statvfs_result, statvfs_result._fields[_i], property(lambda self, i=_i: self[i]))
del _i
statvfs_result.__module__ = "os"


def statvfs(path: object) -> statvfs_result:
    """Perform a statvfs system call on the given path.

path may always be specified as a string.
On some platforms, path may also be specified as an open file descriptor.
  If this functionality is unavailable, using it raises an exception."""
    if _is_fd(path=path):
        result = fstatvfs(path)
        return result
    text, _ = _path(path=path, function="statvfs", kinds=_PATH_FD_KINDS)
    _need_native(what="statvfs")
    ints, _ = _call(name="statvfs", args=(text,), path=path)
    result = statvfs_result(ints)
    return result


def fstatvfs(fd: int, /) -> statvfs_result:
    """Perform an fstatvfs system call on the given fd.

Equivalent to statvfs(fd)."""
    descriptor = _index(fd)
    _need_native(what="fstatvfs")
    ints, _ = _call(name="fstatvfs", args=(descriptor,))
    result = statvfs_result(ints)
    return result


pathconf_names = {"PC_ALLOC_SIZE_MIN": 16, "PC_ASYNC_IO": 17, "PC_CHOWN_RESTRICTED": 7,
                  "PC_FILESIZEBITS": 18, "PC_LINK_MAX": 1, "PC_MAX_CANON": 2, "PC_MAX_INPUT": 3,
                  "PC_MIN_HOLE_SIZE": 27, "PC_NAME_MAX": 4, "PC_NO_TRUNC": 8, "PC_PATH_MAX": 5,
                  "PC_PIPE_BUF": 6, "PC_PRIO_IO": 19, "PC_REC_INCR_XFER_SIZE": 20,
                  "PC_REC_MAX_XFER_SIZE": 21, "PC_REC_MIN_XFER_SIZE": 22, "PC_REC_XFER_ALIGN": 23,
                  "PC_SYMLINK_MAX": 24, "PC_SYNC_IO": 25, "PC_VDISABLE": 9}


def _conf_name(name: object, table: dict) -> int:
    """
        A configuration name (a key of table) or number.

        :param name: The argument.
        :param table: The names.

        :returns: The number.
        :raises: TypeError, ValueError
    """
    if isinstance(name, str):
        if name not in table:
            raise ValueError("unrecognized configuration name")
        result = table[name]
        return result
    if not isinstance(name, int):
        raise TypeError("configuration names must be strings or integers")
    result = int(name)
    return result


def pathconf(path: object, name: object) -> int:
    """Return the configuration limit name for the file or directory path.

If there is no limit, return -1.
On some platforms, path may also be specified as an open file descriptor.
  If this functionality is unavailable, using it raises an exception."""
    number = _conf_name(name=name, table=pathconf_names)
    if _is_fd(path=path):
        result = fpathconf(path, number)
        return result
    text, _ = _path(path=path, function="pathconf", kinds=_PATH_FD_KINDS)
    _need_native(what="pathconf")
    ints, _ = _call(name="pathconf", args=(number, text), path=path)
    result = ints[0]
    return result


def fpathconf(fd: object, name: object, /) -> int:
    """Return the configuration limit name for the file descriptor fd.

If there is no limit, return -1."""
    number = _conf_name(name=name, table=pathconf_names)
    if not _is_fd(path=fd):
        result = pathconf(fd, number)
        return result
    _need_native(what="fpathconf")
    ints, _ = _call(name="fpathconf", args=(_index(fd), number))
    result = ints[0]
    return result


def getloadavg() -> tuple:
    """Return average recent system load information.

Return the number of processes in the system run queue averaged over
the last 1, 5, and 15 minutes as a tuple of three floats.
Raises OSError if the load average was unobtainable."""
    _need_native(what="getloadavg")
    code, _, blobs = _os.ccall("getloadavg")
    if code != 0:
        raise OSError("Load averages are unobtainable")
    import _struct
    result = _struct.unpack("<3d", blobs[0])
    return result


def nice(increment: int, /) -> int:
    """Add increment to the priority of process and return the new priority."""
    value = _index(increment)
    _need_native(what="nice")
    ints, _ = _call(name="nice", args=(value,))
    result = ints[0]
    return result


def getpriority(which: int, who: int) -> int:
    """Return program scheduling priority."""
    kind = _index(which)
    target = _index(who)
    _need_native(what="getpriority")
    ints, _ = _call(name="getpriority", args=(kind, target))
    result = ints[0]
    return result


def setpriority(which: int, who: int, priority: int) -> None:
    """Set program scheduling priority."""
    kind = _index(which)
    target = _index(who)
    value = _index(priority)
    _need_native(what="setpriority")
    _call(name="setpriority", args=(kind, target, value))
    return


if _NATIVE and _DARWIN:
    _COPYFILE_ACL = 1
    _COPYFILE_STAT = 2
    _COPYFILE_XATTR = 4
    _COPYFILE_DATA = 8

    def _fcopyfile(in_fd: int, out_fd: int, flags: int, /) -> None:
        """Efficiently copy content or metadata of 2 regular file descriptors (macOS)."""
        source = _index(in_fd)
        target = _index(out_fd)
        mode = _index(flags)
        code, _, _ = _os.ccall("fcopyfile", source, target, mode)
        if code != 0:
            raise OSError(code, strerror(code))
        return


def sendfile(out_fd: int, in_fd: int, offset: int, count: int, headers: object = (), trailers: object = (),
             flags: int = 0) -> int:
    """Copy count bytes from file descriptor in_fd to file descriptor out_fd."""
    out_desc = _index(out_fd)
    in_desc = _index(in_fd)
    start = _index(offset)
    sbytes = _index(count)
    mode = _index(flags)
    if sbytes < 0:
        raise ValueError("count cannot be negative")
    parts = []
    for what, items in (("headers", headers), ("trailers", trailers)):
        if not hasattr(type(items), "__len__") or not hasattr(type(items), "__getitem__"):
            raise TypeError(f"sendfile() {what} must be a sequence")
        parts.append([_buffer(data=item) for item in items])
    head, tail = parts
    # Darwin counts the headers in the length.
    for item in head:
        sbytes += len(item)
    _need_native(what="sendfile")
    while True:
        code, ints, _ = _os.ccall("sendfile", out_desc, in_desc, start, sbytes, mode, len(head), len(tail),
                                  *head, *tail)
        if code == _EINTR:
            _os.sig_check()
            continue
        sent = ints[0]
        if code == 0:
            return sent
        if code in (35, 16) and sent != 0:
            # EAGAIN or EBUSY after part was sent.
            return sent
        raise OSError(code, strerror(code))


# ------------------------------------------------------------ waiting

waitid_result = _structseq(name="waitid_result", module="posix",
                           fields=("si_pid", "si_uid", "si_signo", "si_status", "si_code"))


def _rusage(values: tuple) -> object:
    """
        A resource.struct_rusage from wait4's numbers.

        :param values: The user and system times as seconds and
            microseconds, then the 14 other fields.

        :returns: The struct_rusage.
    """
    import resource
    utime = values[0] + values[1] * 1e-6
    stime = values[2] + values[3] * 1e-6
    result = resource.struct_rusage((utime, stime) + tuple(values[4:]))
    return result


def wait4(pid: int, options: int) -> tuple:
    """Wait for completion of a specific child process.

Returns a tuple of information about the child process:
  (pid, status, rusage)"""
    target = _index(pid)
    flags = _index(options)
    _need_native(what="wait4")
    ints, _ = _call(name="wait4", args=(target, flags))
    child = ints[0]
    status = ints[1]
    values = tuple(ints[2:]) if child != 0 else (0,) * 18
    result = (child, status, _rusage(values=values))
    return result


def wait3(options: int) -> tuple:
    """Wait for completion of a child process.

Returns a tuple of information about the child process:
  (pid, status, rusage)"""
    result = wait4(-1, options)
    return result


def waitid(idtype: int, id: int, options: int, /) -> object:
    """Returns the result of waiting for a process or processes.

  idtype
    Must be one of be P_PID, P_PGID or P_ALL.
  id
    The id to wait on.
  options
    Constructed from the ORing of one or more of WEXITED, WSTOPPED
    or WCONTINUED and additionally may be ORed with WNOHANG or WNOWAIT.

Returns either waitid_result or None if WNOHANG is specified and there are
no children in a waitable state."""
    kind = _index(idtype)
    target = _index(id)
    flags = _index(options)
    _need_native(what="waitid")
    ints, _ = _call(name="waitid", args=(kind, target, flags))
    _, child, uid, signo, status, code = ints
    if child == 0:
        return None
    result = waitid_result((child, uid, signo, status, code))
    return result


# ------------------------------------------------------------ terminals

def openpty() -> tuple:
    """Open a pseudo-terminal.

Return a tuple of (master_fd, slave_fd) containing open file descriptors
for both the master and slave ends."""
    _need_native(what="openpty")
    ints, _ = _call(name="ptopen", args=())
    result = (ints[0], ints[1])
    return result


def login_tty(fd: int, /) -> None:
    """Prepare the tty of which fd is a file descriptor for a new login session.

Make the calling process a session leader; make the tty the
controlling tty, the stdin, the stdout, and the stderr of the
calling process; close fd."""
    descriptor = _fileno(fd=fd)
    _need_native(what="login_tty")
    _call(name="ptlogin", args=(descriptor,))
    return


def forkpty() -> tuple:
    """Fork a new process with a new pseudo-terminal as controlling tty.

Returns a tuple of (pid, master_fd).
Like fork(), return pid of 0 to the child process,
and pid of child to the parent process.
To both, return fd of newly opened pseudo-terminal."""
    master, slave = openpty()
    pid = fork()
    if pid == 0:
        close(master)
        login_tty(slave)
        result = (0, -1)
        return result
    close(slave)
    result = (pid, master)
    return result


def ttyname(fd: int, /) -> str:
    """Return the name of the terminal device connected to 'fd'.

  fd
    Integer file descriptor handle."""
    descriptor = _index(fd)
    _need_native(what="ttyname")
    _, blobs = _call(name="ptttyname", args=(descriptor,))
    result = blobs[0].decode("utf-8")
    return result


def posix_openpt(oflag: int, /) -> int:
    """Open and return a file descriptor for a master pseudo-terminal device.

Performs a posix_openpt() C function call. The oflag argument is used to
set file status flags and file access modes as specified in the manual page
of posix_openpt() of your system."""
    flags = _index(oflag)
    _need_native(what="posix_openpt")
    ints, _ = _call(name="ptopenpt", args=(flags | O_CLOEXEC,))
    result = ints[0]
    return result


def grantpt(fd: object, /) -> None:
    """Grant access to the slave pseudo-terminal device.

  fd
    File descriptor of a master pseudo-terminal device.

Performs a grantpt() C function call."""
    descriptor = _fileno(fd=fd)
    _need_native(what="grantpt")
    _call(name="ptgrant", args=(descriptor,))
    return


def unlockpt(fd: object, /) -> None:
    """Unlock a pseudo-terminal master/slave pair.

  fd
    File descriptor of a master pseudo-terminal device.

Performs an unlockpt() C function call."""
    descriptor = _fileno(fd=fd)
    _need_native(what="unlockpt")
    _call(name="ptunlock", args=(descriptor,))
    return


def ptsname(fd: object, /) -> str:
    """Return the name of the slave pseudo-terminal device.

  fd
    File descriptor of a master pseudo-terminal device.

If the ptsname_r() C function is available, it is called;
otherwise, performs a ptsname() C function call."""
    descriptor = _fileno(fd=fd)
    _need_native(what="ptsname")
    _, blobs = _call(name="ptsname", args=(descriptor,))
    result = blobs[0].decode("utf-8")
    return result


# ------------------------------------------------------------ posix_spawn

# The default of setsigmask and setsigdef: CPython sets no mask then (an
# empty tuple passed sets an empty one).
_NO_SIGSET = ()

def _spawn_actions(file_actions: object) -> tuple:
    """
        posix_spawn()'s file_actions, checked as CPython checks them.

        :param file_actions: A sequence of (POSIX_SPAWN_OPEN, fd, path,
            flags, mode), (POSIX_SPAWN_CLOSE, fd) and (POSIX_SPAWN_DUP2,
            fd, new_fd) tuples, or None.

        :returns: (the ints for _os.ccall, the open actions' paths).
        :raises: TypeError
    """
    ints = []
    paths = []
    if file_actions is None:
        result = (ints, paths)
        return result
    try:
        actions = list(file_actions)
    except TypeError:
        raise TypeError("file_actions must be a sequence or None") from None
    for action in actions:
        if not isinstance(action, tuple) or len(action) == 0:
            raise TypeError("Each file_actions element must be a non-empty tuple")
        tag = _index(action[0])
        if tag == POSIX_SPAWN_OPEN:
            if len(action) != 5:
                raise TypeError("A open file_action tuple must have 5 elements")
            _, fd, path, flags, mode = action
            ints.extend([0, _index(fd), _index(flags), _index(mode)])
            paths.append(_fs_bytes(value=path))
        elif tag == POSIX_SPAWN_CLOSE:
            if len(action) != 2:
                raise TypeError("A close file_action tuple must have 2 elements")
            ints.extend([1, _index(action[1])])
        elif tag == POSIX_SPAWN_DUP2:
            if len(action) != 3:
                raise TypeError("A dup2 file_action tuple must have 3 elements")
            ints.extend([2, _index(action[1]), _index(action[2])])
        else:
            raise TypeError("Unknown file_actions identifier")
    result = (ints, paths)
    return result


def _spawn(use_path: bool, path: object, argv: object, env: object, file_actions: object, setpgroup: object,
           resetids: bool, setsid: bool, setsigmask: object, setsigdef: object, scheduler: object) -> int:
    """
        posix_spawn() and posix_spawnp().

        :returns: The child's pid.
        :raises: OSError, TypeError, ValueError, NotImplementedError
    """
    name = "posix_spawnp" if use_path else "posix_spawn"
    target = _fs_bytes(value=path)
    if not isinstance(argv, (tuple, list)):
        raise TypeError(f"{name}: argv must be a tuple or list")
    if len(argv) < 1:
        raise ValueError(f"{name}: argv must not be empty")
    if env is not None and not hasattr(type(env), "keys"):
        raise TypeError(f"{name}: environment must be a mapping object or None")
    if scheduler is not None and not isinstance(scheduler, tuple):
        raise TypeError(f"{name}: scheduler must be a tuple or None")
    args = [_fs_bytes(value=arg) for arg in argv]
    if len(args[0]) == 0:
        raise ValueError(f"{name}: argv first element cannot be empty")
    if env is None:
        import os
        entries = os._child_environ()
    else:
        entries = _env_list(env=env)
    actions, open_paths = _spawn_actions(file_actions=file_actions)
    import _signal
    group = -1 if setpgroup is None else _index(setpgroup)
    mask = -1 if setsigmask is _NO_SIGSET else _signal._sigset_bits(mask=setsigmask)
    defaults = -1 if setsigdef is _NO_SIGSET else _signal._sigset_bits(mask=setsigdef)
    if scheduler is not None:
        raise NotImplementedError("The scheduler option is not supported in this system.")
    _need_native(what=name)
    counts = (len(args), len(entries))
    count_actions = 0
    index = 0
    while index < len(actions):
        kind = actions[index]
        index += 4 if kind == 0 else (2 if kind == 1 else 3)
        count_actions += 1
    code, ints, _ = _os.ccall("spawn", 1 if use_path else 0, group, 1 if resetids else 0, 1 if setsid else 0,
                              mask, defaults, counts[0], counts[1], count_actions, *actions,
                              target, *args, *entries, *open_paths)
    if code != 0:
        raise _os_error(code=code, path=path)
    result = ints[0]
    return result


def posix_spawn(path: object, argv: object, env: object, /, *, file_actions: object = (), setpgroup: object = None,
                resetids: bool = False, setsid: bool = False, setsigmask: object = _NO_SIGSET, setsigdef: object = _NO_SIGSET,
                scheduler: object = None) -> int:
    """Execute the program specified by path in a new process.

  path
    Path of executable file.
  argv
    Tuple or list of strings.
  env
    Dictionary of strings mapping to strings.
  file_actions
    A sequence of file action tuples.
  setpgroup
    The pgroup to use with the POSIX_SPAWN_SETPGROUP flag.
  resetids
    If the value is `true` the POSIX_SPAWN_RESETIDS will be activated.
  setsid
    If the value is `true` the POSIX_SPAWN_SETSID or POSIX_SPAWN_SETSID_NP will be activated.
  setsigmask
    The sigmask to use with the POSIX_SPAWN_SETSIGMASK flag.
  setsigdef
    The sigmask to use with the POSIX_SPAWN_SETSIGDEF flag.
  scheduler
    A tuple with the scheduler policy (optional) and parameters."""
    result = _spawn(use_path=False, path=path, argv=argv, env=env, file_actions=file_actions,
                    setpgroup=setpgroup, resetids=resetids, setsid=setsid, setsigmask=setsigmask,
                    setsigdef=setsigdef, scheduler=scheduler)
    return result


def posix_spawnp(path: object, argv: object, env: object, /, *, file_actions: object = (), setpgroup: object = None,
                 resetids: bool = False, setsid: bool = False, setsigmask: object = _NO_SIGSET, setsigdef: object = _NO_SIGSET,
                 scheduler: object = None) -> int:
    """Execute the program specified by path in a new process.

  path
    Path of executable file.
  argv
    Tuple or list of strings.
  env
    Dictionary of strings mapping to strings.
  file_actions
    A sequence of file action tuples.
  setpgroup
    The pgroup to use with the POSIX_SPAWN_SETPGROUP flag.
  resetids
    If the value is `True` the POSIX_SPAWN_RESETIDS will be activated.
  setsid
    If the value is `True` the POSIX_SPAWN_SETSID or POSIX_SPAWN_SETSID_NP will be activated.
  setsigmask
    The sigmask to use with the POSIX_SPAWN_SETSIGMASK flag.
  setsigdef
    The sigmask to use with the POSIX_SPAWN_SETSIGDEF flag.
  scheduler
    A tuple with the scheduler policy (optional) and parameters."""
    result = _spawn(use_path=True, path=path, argv=argv, env=env, file_actions=file_actions,
                    setpgroup=setpgroup, resetids=resetids, setsid=setsid, setsigmask=setsigmask,
                    setsigdef=setsigdef, scheduler=scheduler)
    return result


# C functions in CPython: they do not bind as methods when a class stores
# them (test_posix's spawn_func = posix.posix_spawn).
import _loup
posix_spawn = _loup.builtin_function(posix_spawn, "posix.posix_spawn")
posix_spawnp = _loup.builtin_function(posix_spawnp, "posix.posix_spawnp")


# ---------------------------------------------------------------- ids, configuration, scheduling
# (src/posixextra.loup's callPosix; Darwin's values.)

NGROUPS_MAX = 16
F_ULOCK = 0
F_LOCK = 1
F_TLOCK = 2
F_TEST = 3

sysconf_names = {
    "SC_2_CHAR_TERM": 20, "SC_2_C_BIND": 18, "SC_2_C_DEV": 19, "SC_2_FORT_DEV": 21, "SC_2_FORT_RUN": 22,
    "SC_2_LOCALEDEF": 23, "SC_2_SW_DEV": 24, "SC_2_UPE": 25, "SC_2_VERSION": 17, "SC_AIO_LISTIO_MAX": 42,
    "SC_AIO_MAX": 43, "SC_AIO_PRIO_DELTA_MAX": 44, "SC_ARG_MAX": 1, "SC_ASYNCHRONOUS_IO": 28, "SC_ATEXIT_MAX": 107,
    "SC_BC_BASE_MAX": 9, "SC_BC_DIM_MAX": 10, "SC_BC_SCALE_MAX": 11, "SC_BC_STRING_MAX": 12, "SC_CHILD_MAX": 2,
    "SC_CLK_TCK": 3, "SC_COLL_WEIGHTS_MAX": 13, "SC_DELAYTIMER_MAX": 45, "SC_EXPR_NEST_MAX": 14, "SC_FSYNC": 38,
    "SC_GETGR_R_SIZE_MAX": 70, "SC_GETPW_R_SIZE_MAX": 71, "SC_IOV_MAX": 56, "SC_JOB_CONTROL": 6, "SC_LINE_MAX": 15,
    "SC_LOGIN_NAME_MAX": 73, "SC_MAPPED_FILES": 47, "SC_MEMLOCK": 30, "SC_MEMLOCK_RANGE": 31,
    "SC_MEMORY_PROTECTION": 32, "SC_MESSAGE_PASSING": 33, "SC_MQ_OPEN_MAX": 46, "SC_MQ_PRIO_MAX": 75,
    "SC_NGROUPS_MAX": 4, "SC_NPROCESSORS_CONF": 57, "SC_NPROCESSORS_ONLN": 58, "SC_OPEN_MAX": 5, "SC_PAGESIZE": 29,
    "SC_PAGE_SIZE": 29, "SC_PASS_MAX": 131, "SC_PHYS_PAGES": 200, "SC_PRIORITIZED_IO": 34,
    "SC_PRIORITY_SCHEDULING": 35, "SC_REALTIME_SIGNALS": 36, "SC_RE_DUP_MAX": 16, "SC_RTSIG_MAX": 48,
    "SC_SAVED_IDS": 7, "SC_SEMAPHORES": 37, "SC_SEM_NSEMS_MAX": 49, "SC_SEM_VALUE_MAX": 50,
    "SC_SHARED_MEMORY_OBJECTS": 39, "SC_SIGQUEUE_MAX": 51, "SC_STREAM_MAX": 26, "SC_SYNCHRONIZED_IO": 40,
    "SC_THREADS": 96, "SC_THREAD_ATTR_STACKADDR": 82, "SC_THREAD_ATTR_STACKSIZE": 83,
    "SC_THREAD_DESTRUCTOR_ITERATIONS": 85, "SC_THREAD_KEYS_MAX": 86, "SC_THREAD_PRIORITY_SCHEDULING": 89,
    "SC_THREAD_PRIO_INHERIT": 87, "SC_THREAD_PRIO_PROTECT": 88, "SC_THREAD_PROCESS_SHARED": 90,
    "SC_THREAD_SAFE_FUNCTIONS": 91, "SC_THREAD_STACK_MIN": 93, "SC_THREAD_THREADS_MAX": 94, "SC_TIMERS": 41,
    "SC_TIMER_MAX": 52, "SC_TTY_NAME_MAX": 101, "SC_TZNAME_MAX": 27, "SC_VERSION": 8, "SC_XBS5_ILP32_OFF32": 122,
    "SC_XBS5_ILP32_OFFBIG": 123, "SC_XBS5_LP64_OFF64": 124, "SC_XBS5_LPBIG_OFFBIG": 125, "SC_XOPEN_CRYPT": 108,
    "SC_XOPEN_ENH_I18N": 109, "SC_XOPEN_LEGACY": 110, "SC_XOPEN_REALTIME": 111, "SC_XOPEN_REALTIME_THREADS": 112,
    "SC_XOPEN_SHM": 113, "SC_XOPEN_UNIX": 115, "SC_XOPEN_VERSION": 116, "SC_XOPEN_XCU_VERSION": 121,
}

confstr_names = {
    "CS_PATH": 1, "CS_XBS5_ILP32_OFF32_CFLAGS": 20, "CS_XBS5_ILP32_OFF32_LDFLAGS": 21,
    "CS_XBS5_ILP32_OFF32_LIBS": 22, "CS_XBS5_ILP32_OFF32_LINTFLAGS": 23, "CS_XBS5_ILP32_OFFBIG_CFLAGS": 24,
    "CS_XBS5_ILP32_OFFBIG_LDFLAGS": 25, "CS_XBS5_ILP32_OFFBIG_LIBS": 26, "CS_XBS5_ILP32_OFFBIG_LINTFLAGS": 27,
    "CS_XBS5_LP64_OFF64_CFLAGS": 28, "CS_XBS5_LP64_OFF64_LDFLAGS": 29, "CS_XBS5_LP64_OFF64_LIBS": 30,
    "CS_XBS5_LP64_OFF64_LINTFLAGS": 31, "CS_XBS5_LPBIG_OFFBIG_CFLAGS": 32, "CS_XBS5_LPBIG_OFFBIG_LDFLAGS": 33,
    "CS_XBS5_LPBIG_OFFBIG_LIBS": 34, "CS_XBS5_LPBIG_OFFBIG_LINTFLAGS": 35,
}


def getgroups():
    """Return list of supplemental group IDs for the process."""
    _need_native(what="getgroups")
    if _DARWIN:
        # CPython calls Darwin's getgroups$DARWIN_EXTSN, which Loup cannot
        # name: the group access list of the effective user, not limited to
        # NGROUPS_MAX, which getgrouplist() gives as well.
        euid = geteuid()
        code, ints, blobs = _os.ccall("pwgetuid", euid)
        if code == 0 and len(blobs) > 0:
            user = blobs[0].decode("utf-8", "surrogateescape")
            ints, _ = _call(name="getgrouplist", args=(getegid(), user))
            result = list(ints)
            return result
    ints, _ = _call(name="getgroups", args=())
    result = list(ints)
    return result


def setgroups(groups, /):
    """Set the groups of the current process to list."""
    if not hasattr(type(groups), "__len__") or not hasattr(type(groups), "__getitem__"):
        raise TypeError("setgroups argument must be a sequence")
    if len(groups) > NGROUPS_MAX:
        raise ValueError("too many groups")
    ids = []
    for item in groups:
        if not hasattr(type(item), "__index__") or isinstance(item, float):
            raise TypeError("groups must be integers")
        ids.append(_id(value=item, what="gid"))
    _need_native(what="setgroups")
    _call(name="setgroups", args=tuple(ids))
    return None


def getgrouplist(user, group, /):
    """Returns a list of groups to which a user belongs.

  user
    username to lookup
  group
    base group id of the user"""
    if not isinstance(user, str):
        raise TypeError(f"getgrouplist() argument 1 must be str, not {type(user).__name__}")
    base = _id(value=group, what="gid")
    _need_native(what="getgrouplist")
    ints, _ = _call(name="getgrouplist", args=(base, user))
    result = list(ints)
    return result


def initgroups(username, gid, /):
    """Initialize the group access list.

Call the system initgroups() to initialize the group access list with
all of the groups of which the specified username is a member, plus the
specified group id."""
    name = _fs_bytes(value=username)
    base = _id(value=gid, what="gid")
    _need_native(what="initgroups")
    _call(name="initgroups", args=(base, name))
    return None


def _set_ids(name: str, values: tuple, what: str) -> None:
    """
        setuid() and its kin.

        :param name: The C function.
        :param values: The ids.
        :param what: "uid" or "gid".
    """
    ids = tuple(_id(value=value, what=what) for value in values)
    _need_native(what=name)
    _call(name=name, args=ids)
    return


def setuid(uid, /):
    """Set the current process's user id."""
    _set_ids(name="setuid", values=(uid,), what="uid")
    return None


def setgid(gid, /):
    """Set the current process's group id."""
    _set_ids(name="setgid", values=(gid,), what="gid")
    return None


def seteuid(euid, /):
    """Set the current process's effective user id."""
    _set_ids(name="seteuid", values=(euid,), what="uid")
    return None


def setegid(egid, /):
    """Set the current process's effective group id."""
    _set_ids(name="setegid", values=(egid,), what="gid")
    return None


def setreuid(ruid, euid, /):
    """Set the current process's real and effective user ids."""
    _set_ids(name="setreuid", values=(ruid, euid), what="uid")
    return None


def setregid(rgid, egid, /):
    """Set the current process's real and effective group ids."""
    _set_ids(name="setregid", values=(rgid, egid), what="gid")
    return None


def sysconf(name, /):
    """Return an integer-valued system configuration variable."""
    number = _conf_name(name=name, table=sysconf_names)
    _need_native(what="sysconf")
    ints, _ = _call(name="sysconf", args=(number,))
    result = ints[0]
    return result


def confstr(name, /):
    """Return a string-valued system configuration variable."""
    number = _conf_name(name=name, table=confstr_names)
    _need_native(what="confstr")
    ints, blobs = _call(name="confstr", args=(number,))
    if ints[0] == 0:
        return None
    result = blobs[0].decode("utf-8", "surrogateescape")
    return result


def sync():
    """Force write of everything to disk."""
    _need_native(what="sync")
    _call(name="sync", args=())
    return None


def getlogin():
    """Return the actual login name."""
    _need_native(what="getlogin")
    code, _, blobs = _os.ccall("getlogin")
    if code == -1:
        raise OSError("unable to determine login name")
    if code != 0:
        raise _os_error(code=code, path=None)
    result = blobs[0].decode("utf-8", "surrogateescape")
    return result


def ctermid():
    """Return the name of the controlling terminal for this process."""
    # Darwin's ctermid() always gives _PATH_TTY.
    return "/dev/tty"


def tcgetpgrp(fd, /):
    """Return the process group associated with the terminal specified by fd."""
    desc = _index(fd)
    _need_native(what="tcgetpgrp")
    ints, _ = _call(name="pgrpget", args=(desc,))
    result = ints[0]
    return result


def tcsetpgrp(fd, pgid, /):
    """Set the process group associated with the terminal specified by fd."""
    desc = _index(fd)
    group = _index(pgid)
    _need_native(what="tcsetpgrp")
    _call(name="pgrpset", args=(desc, group))
    return None


def sched_yield():
    """Voluntarily relinquish the CPU."""
    _need_native(what="sched_yield")
    _call(name="schedyield", args=())
    return None


def sched_get_priority_min(policy):
    """Get the minimum scheduling priority for policy."""
    number = _index(policy)
    _need_native(what="sched_get_priority_min")
    ints, _ = _call(name="schedmin", args=(number,))
    result = ints[0]
    return result


def sched_get_priority_max(policy):
    """Get the maximum scheduling priority for policy."""
    number = _index(policy)
    _need_native(what="sched_get_priority_max")
    ints, _ = _call(name="schedmax", args=(number,))
    result = ints[0]
    return result


def lockf(fd, command, length, /):
    """Apply, test or remove a POSIX lock on an open file descriptor.

  fd
    An open file descriptor.
  command
    One of F_LOCK, F_TLOCK, F_ULOCK or F_TEST.
  length
    The number of bytes to lock, starting at the current position."""
    desc = _index(fd)
    cmd = _index(command)
    size = _index(length)
    _need_native(what="lockf")
    _call(name="lockf", args=(desc, cmd, size))
    return None


def chroot(path):
    """Change root directory to path."""
    text, _ = _path(path=path, function="chroot")
    _need_native(what="chroot")
    _call(name="chroot", args=(text,), path=path)
    return None


def abort():
    """Abort the interpreter immediately.

This function 'dumps core' or otherwise fails in the hardest way
possible on the hosting operating system.  This function never returns."""
    _need_native(what="abort")
    _os.ccall("abort")
    return None


def _writable_buffers(buffers: object) -> list:
    """
        readv()'s buffers, as writable memoryviews of bytes.

        :param buffers: A sequence of mutable bytes-like objects.

        :returns: The views.
        :raises: TypeError, BufferError
    """
    if not hasattr(type(buffers), "__len__") or not hasattr(type(buffers), "__getitem__"):
        raise TypeError("readv() arg 2 must be a sequence")
    views = []
    for item in buffers:
        view = memoryview(item)
        if view.readonly:
            raise BufferError("Object is not writable.")
        views.append(view.cast("B"))
    return views


def _scatter(data: bytes, views: list) -> int:
    """
        Copies data into the buffers in turn, filling each.

        :param data: What was read.
        :param views: The buffers.

        :returns: The number of bytes copied.
    """
    at = 0
    for view in views:
        if at >= len(data):
            break
        chunk = data[at:at + len(view)]
        view[:len(chunk)] = chunk
        at += len(chunk)
    return at


def _gathered(buffers: object) -> bytes:
    """
        writev()'s buffers, joined.

        :param buffers: A sequence of bytes-like objects.

        :returns: The bytes.
        :raises: TypeError
    """
    if not hasattr(type(buffers), "__len__") or not hasattr(type(buffers), "__getitem__"):
        raise TypeError("writev() arg 2 must be a sequence")
    parts = [_buffer(data=item) for item in buffers]
    result = b"".join(parts)
    return result


def readv(fd, buffers, /):
    """Read from a file descriptor fd into an iterable of buffers.

The buffers should be mutable buffers accepting bytes.
readv will transfer data into each buffer until it is full
and then move on to the next buffer in the sequence to hold
the rest of the data.

readv returns the total number of bytes read,
which may be less than the total capacity of all the buffers."""
    views = _writable_buffers(buffers=buffers)
    total = sum(len(view) for view in views)
    data = read(fd, total)
    result = _scatter(data=data, views=views)
    return result


def writev(fd, buffers, /):
    """Iterate over buffers, and write the contents of each to a file descriptor.

Returns the total number of bytes written.
buffers must be a sequence of bytes-like objects."""
    data = _gathered(buffers=buffers)
    result = write(fd, data)
    return result


def preadv(fd, buffers, offset, flags=0, /):
    """Reads from a file descriptor into a number of mutable bytes-like objects.

Combines the functionality of readv() and pread().  As readv(), it will
transfer data into each buffer until it is full and then move on to the
next buffer in the sequence to hold the rest of the data.  Its fourth
argument, specifies the file offset at which the input operation is to
be performed.  It will return the total number of bytes read (which can
be less than the total capacity of all the objects).

The flags argument contains a bitwise OR of zero or more of the
following flags:

- RWF_HIPRI
- RWF_NOWAIT
- RWF_DONTCACHE

Using non-zero flags requires Linux 4.6 or newer."""
    if _index(flags) != 0:
        raise OSError(45, strerror(45))
    views = _writable_buffers(buffers=buffers)
    total = sum(len(view) for view in views)
    data = pread(fd, total, offset)
    result = _scatter(data=data, views=views)
    return result


def pwritev(fd, buffers, offset, flags=0, /):
    """Writes the contents of bytes-like objects to a file descriptor at a given offset.

Combines the functionality of writev() and pwrite(). All buffers must be
a sequence of bytes-like objects.  Buffers are processed in array order.
Entire contents of first buffer is written before proceeding to second,
and so on. The operating system may set a limit (sysconf() value
SC_IOV_MAX) on the number of buffers that can be used.
This function writes the contents of each object to the file descriptor
and returns the total number of bytes written.

The flags argument contains a bitwise OR of zero or more of the
following flags:

- RWF_DSYNC
- RWF_SYNC
- RWF_APPEND
- RWF_DONTCACHE
- RWF_ATOMIC

Using non-zero flags requires Linux 4.7 or newer."""
    if _index(flags) != 0:
        raise OSError(45, strerror(45))
    data = _gathered(buffers=buffers)
    result = pwrite(fd, data, offset)
    return result
