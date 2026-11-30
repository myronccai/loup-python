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

    Not provided: processes (fork, exec, kill, wait) and signals. putenv()
    and unsetenv() change environ for this process only. Paths given as
    bytes must be UTF-8 (loup-python has no surrogateescape).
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
# and truncate() take descriptors, and stat() can describe a symbolic link.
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


def _os_error(code: int, path: object) -> OSError:
    """
        The OSError subclass CPython raises for code, about path.

        :param code: The errno value.
        :param path: The path, or None.

        :returns: The exception (not raised).
    """
    if path is None:
        result = OSError(code, strerror(code))
        return result
    result = OSError(code, strerror(code), path)
    return result


# ------------------------------------------------------------ structures

def _structseq(name: str, module: str, fields: tuple) -> type:
    """
        A class like CPython's structseq types (os.terminal_size,
        posix.uname_result): a tuple whose items are also attributes.

        :param name: The class name.
        :param module: Its module.
        :param fields: The field names.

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
        result = (type(self), (tuple(self),))
        return result

    namespace = {"__new__": __new__, "__repr__": __repr__, "__reduce__": __reduce__,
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


def _path(path: object, what: str = "path") -> tuple:
    """
        A path argument as text for _os, and whether it was bytes.

        :param path: A str, bytes or path-like object.
        :param what: The parameter, for errors.

        :returns: (text, is_bytes).
        :raises: TypeError
    """
    if isinstance(path, int) and not isinstance(path, bool):
        raise OSError(9, strerror(9))
    try:
        value = fspath(path)
    except TypeError:
        msg = f"{what} should be string, bytes or os.PathLike, not {type(path).__name__}"
        raise TypeError(msg) from None
    if isinstance(value, bytes):
        result = (value.decode("utf-8"), True)
        return result
    if "\0" in value:
        raise ValueError(f"{what}: embedded null character in {what}")
    result = (value, False)
    return result


def _no_dir_fd(dir_fd: object) -> None:
    """
        Refuses a dir_fd argument, as CPython does where it is unavailable.

        :param dir_fd: The argument.

        :raises: NotImplementedError
    """
    if dir_fd is not None:
        raise NotImplementedError("dir_fd unavailable on this platform")
    return


def stat(path: object, *, dir_fd: object = None, follow_symlinks: bool = True) -> stat_result:
    """
        Information about a file (see the module's notes for what is known).

        :param path: The path.
        :param dir_fd: Unsupported.
        :param follow_symlinks: False to describe a symbolic link itself.

        :returns: The stat_result.
        :raises: OSError
    """
    _no_dir_fd(dir_fd=dir_fd)
    if isinstance(path, int) and not isinstance(path, bool):
        try:
            result = fstat(path)
        except OSError as e:
            raise _os_error(code=e.errno, path=path) from None
        return result
    text, _ = _path(path=path)
    fields = _os.stat(text, follow_symlinks)
    result = _stat_of(path=text, fields=fields)
    return result


def lstat(path: object, *, dir_fd: object = None) -> stat_result:
    """
        stat() without following a final symbolic link.

        :param path: The path.

        :returns: The stat_result.
        :raises: OSError
    """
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
        :param dir_fd: Unsupported.

        :returns: The descriptor.
        :raises: OSError
    """
    _no_dir_fd(dir_fd=dir_fd)
    text, is_bytes = _path(path=path)
    flags = _index(flags)
    mode = _index(mode)
    try:
        result = _fds.open(text, flags | O_CLOEXEC, mode)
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
    result = _fds.read(fd, length)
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
    data = _fds.read(fd, size)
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
    result = _fds.pread(fd, length, offset)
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
    result = _fds.write(fd, data)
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
    result = _fds.pwrite(fd, data, offset)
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
    text, _ = _path(path=path)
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

        :param path: The path.
        :param times: None for now, or (atime, mtime) in seconds.
        :param ns: (atime, mtime) in nanoseconds, instead of times.
        :param dir_fd: Unsupported.
        :param follow_symlinks: False to change a symbolic link itself.

        :raises: OSError, TypeError, ValueError
    """
    _no_dir_fd(dir_fd=dir_fd)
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
    text, _ = _path(path=path)
    _os.utime(text, stamps, follow_symlinks)
    return


def access(path: object, mode: int, *, dir_fd: object = None, effective_ids: bool = False,
           follow_symlinks: bool = True) -> bool:
    """
        Whether path may be used with mode (under `loup run`, whether it
        exists).

        :param path: The path.
        :param mode: F_OK, or R_OK, W_OK and X_OK combined.

        :returns: Whether it may.
    """
    _no_dir_fd(dir_fd=dir_fd)
    text, _ = _path(path=path)
    result = _os.access(text, mode)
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

        :param path: The directory.

        :raises: OSError
    """
    text, _ = _path(path=path)
    _os.chdir(text)
    return


def getcwdb() -> bytes:
    """
        getcwd() as bytes.

        :returns: The path.
    """
    result = _os.getcwd().encode("utf-8")
    return result


def listdir(path: object = None) -> list:
    """
        The names of the entries in a directory, without '.' and '..'.

        :param path: The directory (default '.'); bytes give bytes names.

        :returns: The names.
        :raises: OSError
    """
    if path is None:
        path = "."
    text, is_bytes = _path(path=path)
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

    def __init__(self, directory: str, name: str, kind: int, is_bytes: bool):
        if directory == ".":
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
                self._stat = stat(self._text)
            result = self._stat
            return result
        if self._lstat is None:
            self._lstat = lstat(self._text)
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

        :param path: The directory (default '.').

        :returns: The iterator.
        :raises: OSError
    """
    if path is None:
        path = "."
    text, is_bytes = _path(path=path)
    entries = [DirEntry(directory=text, name=name, kind=kind, is_bytes=is_bytes)
               for name, kind in _os.scandir(text)]
    result = _ScandirIterator(entries=entries)
    return result


def mkdir(path: object, mode: int = 0o777, *, dir_fd: object = None) -> None:
    """
        Creates a directory (its parent must exist).

        :param path: The path.
        :param mode: The permission bits (less the umask).

        :raises: OSError
    """
    _no_dir_fd(dir_fd=dir_fd)
    text, _ = _path(path=path)
    if not _NATIVE:
        # io.fs makes the missing parents too; the C library does not.
        if _os.exists(text):
            raise _os_error(code=17, path=path)
        parent = text.rstrip("/").rpartition("/")[0]
        if parent != "" and not _os.isdir(parent):
            code = 20 if _os.exists(parent) else 2
            raise _os_error(code=code, path=path)
    _os.mkdir(text, mode)
    return


def rmdir(path: object, *, dir_fd: object = None) -> None:
    """
        Removes an empty directory.

        :param path: The path.

        :raises: OSError
    """
    _no_dir_fd(dir_fd=dir_fd)
    text, _ = _path(path=path)
    _os.rmdir(text)
    return


def remove(path: object, *, dir_fd: object = None) -> None:
    """
        Removes a file.

        :param path: The path.

        :raises: OSError
    """
    _no_dir_fd(dir_fd=dir_fd)
    text, _ = _path(path=path)
    if not _NATIVE and _os.isdir(text):
        raise _os_error(code=1 if _DARWIN else 21, path=path)
    _os.remove(text)
    return


unlink = remove


def rename(src: object, dst: object, *, src_dir_fd: object = None, dst_dir_fd: object = None) -> None:
    """
        Renames a file or directory.

        :param src: The old path.
        :param dst: The new path.

        :raises: OSError
    """
    _no_dir_fd(dir_fd=src_dir_fd)
    _no_dir_fd(dir_fd=dst_dir_fd)
    old, _ = _path(path=src, what="src")
    new, _ = _path(path=dst, what="dst")
    _os.rename(old, new)
    return


replace = rename


def readlink(path: object, *, dir_fd: object = None) -> object:
    """
        The target a symbolic link points to.

        :param path: The link.

        :returns: The target, bytes for a bytes path.
        :raises: OSError
    """
    _no_dir_fd(dir_fd=dir_fd)
    text, is_bytes = _path(path=path)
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

        :raises: OSError
    """
    _no_dir_fd(dir_fd=dir_fd)
    target, _ = _path(path=src, what="src")
    link_path, _ = _path(path=dst, what="dst")
    _os.symlink(target, link_path)
    return


def link(src: object, dst: object, *, src_dir_fd: object = None, dst_dir_fd: object = None,
         follow_symlinks: bool = True) -> None:
    """
        Makes dst a hard link to src.

        :param src: The existing file.
        :param dst: The link to make.

        :raises: OSError
    """
    _no_dir_fd(dir_fd=src_dir_fd)
    _no_dir_fd(dir_fd=dst_dir_fd)
    old, _ = _path(path=src, what="src")
    new, _ = _path(path=dst, what="dst")
    _os.link(old, new)
    return


def chmod(path: object, mode: int, *, dir_fd: object = None, follow_symlinks: bool = True) -> None:
    """
        Changes a file's permission bits.

        :param path: The path.
        :param mode: The bits.

        :raises: OSError
    """
    _no_dir_fd(dir_fd=dir_fd)
    if isinstance(path, int) and not isinstance(path, bool):
        fchmod(path, mode)
        return
    text, _ = _path(path=path)
    _os.chmod(text, mode)
    return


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
        An environment name or value as bytes.

        :param value: A str or bytes.
        :param what: What it is, for errors.

        :returns: The bytes.
        :raises: TypeError
    """
    if isinstance(value, str):
        result = value.encode("utf-8")
        return result
    if isinstance(value, bytes):
        return value
    msg = f"{what} should be string, bytes or os.PathLike, not {type(value).__name__}"
    raise TypeError(msg)


def putenv(name: object, value: object) -> None:
    """
        Sets an environment variable, for this process only.

        :param name: The name.
        :param value: The value.

        :raises: ValueError
    """
    key = _env_bytes(value=name, what="str")
    data = _env_bytes(value=value, what="str")
    if len(key) == 0 or b"=" in key:
        raise ValueError("illegal environment variable name")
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
        raise ValueError("illegal environment variable name")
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
        :raises: ValueError, OSError
    """
    if size < 0:
        raise ValueError("negative argument not allowed")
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
    result = _os.system(text) << 8
    return result


def get_terminal_size(fd: int = 1) -> terminal_size:
    """
        The terminal's size: not known (there is no ioctl).

        :raises: OSError
    """
    raise OSError(25, strerror(25))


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
        Exits the process with status (as SystemExit: loup-python cannot end
        the process without its cleanup).

        :param status: The exit status.

        :raises: SystemExit
    """
    raise SystemExit(status)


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
