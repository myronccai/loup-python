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
    _os.set_signal(2, True)
    _os.set_signal(3, True)
    try:
        while True:
            done, status = _os.waitpid(pid, 0)
            if not WIFSTOPPED(status):
                break
    finally:
        # Back to what the program set (signal.SIG_IGN stays ignored).
        handlers = getattr(sys.modules.get("_signal"), "_handlers", {})
        _os.set_signal(2, handlers.get(2) == 1)
        _os.set_signal(3, handlers.get(3) == 1)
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


def register_at_fork(*, before: object = None, after_in_child: object = None,
                     after_in_parent: object = None) -> None:
    """Register callables to be called when forking a new process.

  before
    A callable to be called in the parent before the fork() syscall.
  after_in_child
    A callable to be called in the child after fork().
  after_in_parent
    A callable to be called in the parent after fork().

'before' callbacks are called in reverse order.
'after_in_child' and 'after_in_parent' callbacks are called in order."""
    if before is None and after_in_child is None and after_in_parent is None:
        raise TypeError("At least one argument is required.")
    for label, value in (("before", before), ("after_in_child", after_in_child),
                         ("after_in_parent", after_in_parent)):
        if value is not None and not callable(value):
            msg = f"'{label}' must be callable, not {type(value).__name__}"
            raise TypeError(msg)
    if before is not None:
        _before_fork.append(before)
    if after_in_child is not None:
        _after_fork_child.append(after_in_child)
    if after_in_parent is not None:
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
            print(f"Exception ignored in fork hook {hook!r}:", file=sys.stderr)
            print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
    return


def fork() -> int:
    """Fork a child process.

Return 0 to child process and PID of child to parent process."""
    _need_native(what="fork")
    _run_fork_hooks(hooks=list(reversed(_before_fork)))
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
    result = _os.waitpid(child, flags)
    return result


def wait() -> tuple:
    """Wait for completion of a child process.

Returns a tuple of information about the child process:
    (pid, status)"""
    _need_native(what="wait")
    result = _os.waitpid(-1, 0)
    return result


def kill(pid: int, signal: int, /) -> None:
    """Kill a process with a signal."""
    target = _index(pid)
    number = _index(signal)
    if target == getpid() and number != 0:
        # A Python handler cannot be called from C: a signal sent to this
        # process runs the handler the program set, as raise_signal() does.
        import _signal
        handler = _signal._handlers.get(number)
        if callable(handler):
            _signal.raise_signal(number)
            return
    _need_native(what="kill")
    _os.kill(target, number, False)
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
