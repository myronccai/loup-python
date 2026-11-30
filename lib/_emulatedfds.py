"""
    File descriptors emulated in Python, for posix under `loup run`, which
    cannot call the C library. It has the same calls as the native _os
    module's descriptor functions (open, read, pread, write, pwrite, lseek,
    fstat, close, closerange, ftruncate, fsync, fchmod, dup, pipe,
    get_inheritable, set_inheritable, get_blocking), and posix uses one or
    the other.

    A descriptor refers to an open file, which dup() shares: a regular
    file's path, open flags and offset, or one end of a pipe. Every read
    and write of a regular file goes to the file through the builtin
    open(). Descriptors 0, 1 and 2 start as the standard streams. A pipe is a buffer: a read of an empty
    pipe whose write end is open would wait forever (there is only one
    thread), so it fails with EAGAIN. Permission bits and times cannot be
    set under `loup run`, and fchmod() changes nothing.
"""

import builtins
import sys
import _os

_O_ACCMODE = 3
_O_RDONLY = 0
_O_WRONLY = 1
_O_APPEND = 0x8 if sys.platform == "darwin" else 0o2000
_O_CREAT = 0x200 if sys.platform == "darwin" else 0o100
_O_TRUNC = 0x400 if sys.platform == "darwin" else 0o1000
_O_EXCL = 0x800 if sys.platform == "darwin" else 0o200

_EAGAIN = 35 if sys.platform == "darwin" else 11
_EBADF = 9
_EEXIST = 17
_EINVAL = 22
_EISDIR = 21
_ENOENT = 2
_ESPIPE = 29


def _error(code: int, path: object = None) -> OSError:
    """
        The OSError posix raises for errno code (posix is loaded: it is
        what imports this module).

        :param code: The errno value.
        :param path: The file name, or None.

        :returns: The exception (not raised).
    """
    import posix
    result = posix._os_error(code=code, path=path)
    return result


class _Pipe:
    """
        A pipe's buffer.
    """

    def __init__(self):
        self.data = b""


class _OpenFile:
    """
        What descriptors refer to: a regular file (path, flags, offset), one
        end of a pipe (pipe set), or a standard stream (std 0, 1 or 2).
    """

    def __init__(self, path: object, flags: int, pipe: object, std: int = -1):
        self.path = path
        self.flags = flags
        self.offset = 0
        self.pipe = pipe
        self.std = std

    def readable(self) -> bool:
        result = (self.flags & _O_ACCMODE) != _O_WRONLY
        return result

    def writable(self) -> bool:
        result = (self.flags & _O_ACCMODE) != _O_RDONLY
        return result

    def contents(self) -> bytes:
        with builtins.open(self.path, "rb") as fh:
            data = fh.read()
        return data

    def store(self, data: bytes) -> None:
        with builtins.open(self.path, "wb") as fh:
            fh.write(data)
        return


class _Descriptor:
    """
        One descriptor: the open file it refers to and whether programs
        this one runs would inherit it.
    """

    def __init__(self, target: _OpenFile, inheritable: bool):
        self.target = target
        self.inheritable = inheritable


# The emulated descriptors, by number.
_TABLE = {
    0: _Descriptor(target=_OpenFile(path=None, flags=_O_RDONLY, pipe=None, std=0), inheritable=True),
    1: _Descriptor(target=_OpenFile(path=None, flags=_O_WRONLY, pipe=None, std=1), inheritable=True),
    2: _Descriptor(target=_OpenFile(path=None, flags=_O_WRONLY, pipe=None, std=2), inheritable=True),
}


def _lookup(fd: int) -> _Descriptor:
    """
        The descriptor fd.

        :param fd: The descriptor.

        :returns: Its entry.
        :raises: OSError (EBADF)
    """
    entry = _TABLE.get(fd)
    if entry is None:
        raise _error(code=_EBADF)
    return entry


def _lowest_free() -> int:
    """
        The lowest descriptor number not in use.

        :returns: The number.
    """
    fd = 0
    while fd in _TABLE:
        fd += 1
    return fd


def _install(fd: int, entry: _Descriptor) -> int:
    """
        Puts entry in the table as fd.

        :param fd: The number.
        :param entry: The descriptor.

        :returns: fd.
    """
    _TABLE[fd] = entry
    return fd


def open(path: str, flags: int, mode: int) -> int:
    """
        Opens a regular file or a directory.

        :param path: The path.
        :param flags: The open flags.
        :param mode: Ignored (bits cannot be set under `loup run`).

        :returns: The descriptor.
        :raises: OSError
    """
    exists = _os.exists(path)
    if exists and flags & _O_CREAT != 0 and flags & _O_EXCL != 0:
        raise _error(code=_EEXIST, path=path)
    if exists and _os.isdir(path):
        if flags & _O_ACCMODE != _O_RDONLY:
            raise _error(code=_EISDIR, path=path)
    elif not exists:
        if flags & _O_CREAT == 0:
            raise _error(code=_ENOENT, path=path)
        parent = path.rpartition("/")[0]
        if parent != "" and not _os.isdir(parent):
            raise _error(code=_ENOENT, path=path)
    target = _OpenFile(path=path, flags=flags, pipe=None)
    if not exists or (flags & _O_TRUNC != 0 and target.writable()):
        target.store(data=b"")
    entry = _Descriptor(target=target, inheritable=False)
    result = _install(fd=_lowest_free(), entry=entry)
    return result


def _read(fd: int, n: int, at: object) -> bytes:
    """
        read(), or pread() when at is an offset.

        :param fd: The descriptor.
        :param n: The most bytes to read.
        :param at: None, or the offset.

        :returns: The bytes read.
        :raises: OSError
    """
    target = _lookup(fd=fd).target
    if not target.readable():
        raise _error(code=_EBADF)
    if target.std >= 0:
        if at is not None:
            raise _error(code=_ESPIPE)
        text = sys.stdin.read(n)
        result = text.encode("utf-8")
        return result
    if target.pipe is not None:
        if at is not None:
            raise _error(code=_ESPIPE)
        if len(target.pipe.data) == 0 and _writers(pipe=target.pipe) > 0:
            raise _error(code=_EAGAIN)
        result = target.pipe.data[:n]
        target.pipe.data = target.pipe.data[n:]
        return result
    if _os.isdir(target.path):
        raise _error(code=_EISDIR)
    data = target.contents()
    start = target.offset if at is None else at
    result = data[start:start + n]
    if at is None:
        target.offset = start + len(result)
    return result


def read(fd: int, n: int) -> bytes:
    result = _read(fd=fd, n=n, at=None)
    return result


def pread(fd: int, n: int, offset: int) -> bytes:
    result = _read(fd=fd, n=n, at=offset)
    return result


def _writers(pipe: _Pipe) -> int:
    """
        The open descriptors of a pipe's write end.

        :param pipe: The pipe.

        :returns: Their number.
    """
    count = 0
    for entry in _TABLE.values():
        if entry.target.pipe is pipe and entry.target.writable():
            count += 1
    return count


def _write(fd: int, data: bytes, at: object) -> int:
    """
        write(), or pwrite() when at is an offset.

        :param fd: The descriptor.
        :param data: The bytes.
        :param at: None, or the offset.

        :returns: The number of bytes written.
        :raises: OSError
    """
    target = _lookup(fd=fd).target
    if not target.writable():
        raise _error(code=_EBADF)
    if target.std >= 0:
        if at is not None:
            raise _error(code=_ESPIPE)
        stream = sys.stdout if target.std == 1 else sys.stderr
        stream.write(data.decode("utf-8", "replace"))
        result = len(data)
        return result
    if target.pipe is not None:
        if at is not None:
            raise _error(code=_ESPIPE)
        target.pipe.data = target.pipe.data + data
        result = len(data)
        return result
    old = target.contents()
    if at is not None:
        start = at
    elif target.flags & _O_APPEND != 0:
        start = len(old)
    else:
        start = target.offset
    if start > len(old):
        old = old + bytes(start - len(old))
    target.store(data=old[:start] + data + old[start + len(data):])
    if at is None:
        target.offset = start + len(data)
    result = len(data)
    return result


def write(fd: int, data: bytes) -> int:
    result = _write(fd=fd, data=data, at=None)
    return result


def pwrite(fd: int, data: bytes, offset: int) -> int:
    result = _write(fd=fd, data=data, at=offset)
    return result


def lseek(fd: int, position: int, whence: int) -> int:
    """
        Moves a descriptor's offset.

        :param fd: The descriptor.
        :param position: The offset, from where whence says.
        :param whence: 0 (the start), 1 (the offset) or 2 (the end).

        :returns: The new offset.
        :raises: OSError
    """
    target = _lookup(fd=fd).target
    if target.std >= 0 or target.pipe is not None:
        raise _error(code=_ESPIPE)
    if whence == 0:
        base = 0
    elif whence == 1:
        base = target.offset
    elif whence == 2:
        base = len(target.contents())
    else:
        raise _error(code=_EINVAL)
    if base + position < 0:
        raise _error(code=_EINVAL)
    target.offset = base + position
    result = target.offset
    return result


def fstat(fd: int) -> tuple:
    """
        What _os.stat reports, for a descriptor: a standard stream is a
        character device, a pipe a FIFO.

        :param fd: The descriptor.

        :returns: The fields.
        :raises: OSError
    """
    entry = _lookup(fd=fd)
    if entry.target.std >= 0:
        result = (0o020620, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 65536, 0, 0, 0, 0)
        return result
    if entry.target.pipe is not None:
        size = len(entry.target.pipe.data)
        result = (0o010600, 0, 0, 1, 0, 0, size, 0, 0, 0, 0, 0, 0, 0, 0, 512, 0, 0, 0, 0)
        return result
    result = _os.stat(entry.target.path, True)
    return result


def close(fd: int) -> None:
    """
        Closes a descriptor.

        :param fd: The descriptor.

        :raises: OSError
    """
    _lookup(fd=fd)
    del _TABLE[fd]
    return


def closerange(low: int, high: int) -> None:
    """
        Closes the descriptors from low up to high (not included).

        :param low: The first.
        :param high: The end.
    """
    for fd in list(_TABLE):
        if low <= fd and fd < high:
            del _TABLE[fd]
    return


def ftruncate(fd: int, length: int) -> None:
    """
        Cuts (or extends with zeros) a descriptor's file to length bytes.

        :param fd: The descriptor.
        :param length: The new length.

        :raises: OSError
    """
    target = _lookup(fd=fd).target
    if target.std >= 0 or target.pipe is not None or not target.writable() or length < 0:
        raise _error(code=_EINVAL)
    data = target.contents()
    if length <= len(data):
        target.store(data=data[:length])
    else:
        target.store(data=data + bytes(length - len(data)))
    return


def truncate(path: str, length: int) -> None:
    """
        Cuts (or extends with zeros) a file to length bytes.

        :param path: The path.
        :param length: The new length.

        :raises: OSError
    """
    fd = open(path=path, flags=_O_WRONLY, mode=0)
    try:
        ftruncate(fd=fd, length=length)
    finally:
        close(fd=fd)
    return


def fsync(fd: int) -> None:
    _lookup(fd=fd)
    return


def fchmod(fd: int, mode: int) -> None:
    _lookup(fd=fd)
    return


def dup(fd: int, fd2: int, inheritable: bool) -> int:
    """
        dup() (fd2 -1) or dup2(): a descriptor for fd's open file.

        :param fd: The descriptor.
        :param fd2: -1, or the descriptor to replace.
        :param inheritable: Whether the new one is inheritable.

        :returns: The new descriptor.
        :raises: OSError
    """
    target = _lookup(fd=fd).target
    if fd2 == fd:
        return fd
    if fd2 < 0:
        number = _lowest_free()
    else:
        number = fd2
    result = _install(fd=number, entry=_Descriptor(target=target, inheritable=inheritable))
    return result


def pipe() -> tuple:
    """
        A pipe: (read end, write end).

        :returns: The descriptors.
    """
    buffer = _Pipe()
    reader = _install(fd=_lowest_free(), entry=_Descriptor(target=_OpenFile(path=None, flags=_O_RDONLY, pipe=buffer),
                                                           inheritable=False))
    writer = _install(fd=_lowest_free(), entry=_Descriptor(target=_OpenFile(path=None, flags=_O_WRONLY, pipe=buffer),
                                                           inheritable=False))
    result = (reader, writer)
    return result


def get_inheritable(fd: int) -> bool:
    entry = _lookup(fd=fd)
    result = entry.inheritable
    return result


def set_inheritable(fd: int, inheritable: bool) -> None:
    entry = _lookup(fd=fd)
    entry.inheritable = inheritable
    return


def get_blocking(fd: int) -> bool:
    _lookup(fd=fd)
    return True
