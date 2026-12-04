"""
    loup-python's version of CPython's C module mmap (Modules/mmapmodule.c),
    over the C library's mmap(), munmap(), msync() and madvise()
    (src/posixextra.loup, through _os.ccall). The memory is read and written
    through _os, a copy at a time: slicing, find() and the buffer a mmap
    gives (bytes(m), m used where bytes are taken) are copies made when
    asked, so a memoryview of a mmap does not write through to it. The
    constants are Darwin's; like CPython's on macOS, a mmap has no resize().
    Under `loup run`, which cannot call the C library, mmap() raises OSError
    (ENOSYS).
"""

import _os
import sys

ACCESS_DEFAULT = 0
ACCESS_READ = 1
ACCESS_WRITE = 2
ACCESS_COPY = 3

PROT_READ = 1
PROT_WRITE = 2
PROT_EXEC = 4

MAP_SHARED = 1
MAP_PRIVATE = 2
MAP_NORESERVE = 64
MAP_NOEXTEND = 256
MAP_HASSEMAPHORE = 512
MAP_NOCACHE = 1024
MAP_JIT = 2048
MAP_ANON = 4096
MAP_ANONYMOUS = 4096
MAP_RESILIENT_CODESIGN = 8192
MAP_RESILIENT_MEDIA = 16384
MAP_32BIT = 32768
MAP_TRANSLATED_ALLOW_EXECUTE = 131072
MAP_UNIX03 = 262144
MAP_TPRO = 524288

MADV_NORMAL = 0
MADV_RANDOM = 1
MADV_SEQUENTIAL = 2
MADV_WILLNEED = 3
MADV_DONTNEED = 4
MADV_FREE = 5
MADV_FREE_REUSABLE = 7
MADV_FREE_REUSE = 8

MS_ASYNC = 1
MS_INVALIDATE = 2
MS_SYNC = 16

PAGESIZE = 16384 if sys.platform == "darwin" else 4096
ALLOCATIONGRANULARITY = PAGESIZE

error = OSError

_SSIZE_MAX = (1 << 63) - 1

_ACCESS_NAMES = {ACCESS_DEFAULT: "ACCESS_DEFAULT", ACCESS_READ: "ACCESS_READ", ACCESS_WRITE: "ACCESS_WRITE",
                 ACCESS_COPY: "ACCESS_COPY"}


def _ssize(value: object) -> int:
    """
        A Py_ssize_t argument.

        :param value: The argument.

        :returns: The int.
        :raises: TypeError, OverflowError
    """
    if not hasattr(type(value), "__index__"):
        raise TypeError(f"'{type(value).__name__}' object cannot be interpreted as an integer")
    result = int(type(value).__index__(value))
    if result < -(1 << 63) or result >= 1 << 63:
        raise OverflowError("Python int too large to convert to C ssize_t")
    return result


def _cint(value: object) -> int:
    """
        A C int argument.

        :param value: The argument.

        :returns: The int.
        :raises: TypeError, OverflowError
    """
    result = _ssize(value=value)
    if result < -(1 << 31) or result >= 1 << 31:
        raise OverflowError("signed integer is greater than maximum" if result > 0
                            else "signed integer is less than minimum")
    return result


def _data(value: object) -> bytes:
    """
        A bytes-like argument's bytes.

        :param value: The argument.

        :returns: The bytes.
        :raises: TypeError
    """
    if isinstance(value, bytes):
        return value
    if isinstance(value, (bytearray, memoryview, mmap)):
        result = bytes(value)
        return result
    raise TypeError(f"a bytes-like object is required, not '{type(value).__name__}'")


def _call(name: str, *args: object) -> tuple:
    """
        A C library call through _os.ccall, raising OSError for its errno.

        :param name: The call.
        :param args: Its arguments.

        :returns: (ints, blobs).
        :raises: OSError
    """
    code, ints, blobs = _os.ccall(name, *args)
    if code != 0:
        raise OSError(code, _os.strerror(code))
    result = (ints, blobs)
    return result


class mmap:
    """Windows: mmap(fileno, length[, tagname[, access[, offset[, trackfd]]]])

Maps length bytes from the file specified by the file handle fileno,
and returns a mmap object.  If length is larger than the current size
of the file, the file is extended to contain length bytes.  If length
is 0, the maximum length of the map is the current size of the file,
except that if the file is empty Windows raises an exception (you cannot
create an empty mapping on Windows).

Unix: mmap(fileno, length[, flags[, prot[, access[, offset[, trackfd]]]]])

Maps length bytes from the file specified by the file descriptor fileno,
and returns a mmap object.  If length is 0, the maximum length of the map
will be the current size of the file when mmap is called.
flags specifies the nature of the mapping. MAP_PRIVATE creates a
private copy-on-write mapping, so changes to the contents of the mmap
object will be private to this process, and MAP_SHARED creates a mapping
that's shared with all other processes mapping the same areas of the file.
The default value is MAP_SHARED.

To map anonymous memory, pass -1 as the fileno (both versions)."""

    def __new__(cls, fileno, length, flags=MAP_SHARED, prot=PROT_WRITE | PROT_READ, access=ACCESS_DEFAULT,
                offset=0, *, trackfd=True):
        fd = _cint(value=fileno)
        size = _ssize(value=length)
        flags = _cint(value=flags)
        prot = _cint(value=prot)
        access = _cint(value=access)
        offset = _ssize(value=offset)
        if size < 0:
            raise OverflowError("memory mapped length must be positive")
        if offset < 0:
            raise OverflowError("memory mapped offset must be positive")
        if access != ACCESS_DEFAULT and (flags != MAP_SHARED or prot != PROT_WRITE | PROT_READ):
            raise ValueError("mmap can't specify both access and flags, prot.")
        if access == ACCESS_READ:
            flags = MAP_SHARED
            prot = PROT_READ
        elif access == ACCESS_WRITE:
            flags = MAP_SHARED
            prot = PROT_READ | PROT_WRITE
        elif access == ACCESS_COPY:
            flags = MAP_PRIVATE
            prot = PROT_READ | PROT_WRITE
        elif access == ACCESS_DEFAULT:
            if prot & PROT_READ != 0 and prot & PROT_WRITE != 0:
                pass
            elif prot & PROT_WRITE != 0:
                access = ACCESS_WRITE
            else:
                access = ACCESS_READ
        else:
            raise ValueError("mmap invalid access parameter.")
        if not _os.native():
            raise OSError(78, _os.strerror(78))
        import posix
        if fd != -1:
            try:
                info = posix.fstat(fd)
            except OSError:
                info = None
            if info is not None and info.st_mode & 0o170000 == 0o100000:
                if size == 0:
                    if info.st_size == 0:
                        raise ValueError("cannot mmap an empty file")
                    if offset >= info.st_size:
                        raise ValueError("mmap offset is greater than file size")
                    size = info.st_size - offset
                elif offset > info.st_size or info.st_size - offset < size:
                    raise ValueError("mmap length is greater than file size")
        self = object.__new__(cls)
        self._address = 0
        self._size = size
        self._pos = 0
        self._offset = offset
        self._access = access
        self._trackfd = bool(trackfd)
        self._fd = -1
        if fd == -1:
            flags |= MAP_ANONYMOUS
        elif trackfd:
            self._fd = posix.dup(fd)
        code, ints, _ = _os.ccall("mmmap", size, prot, flags, fd, offset)
        if code != 0:
            if self._fd != -1:
                posix.close(self._fd)
                self._fd = -1
            raise OSError(code, _os.strerror(code))
        self._address = ints[0]
        return self

    # -------------------------------------------------- helpers

    def _check(self) -> None:
        """
            Raises ValueError for a closed mmap.

            :raises: ValueError
        """
        if self._address == 0:
            raise ValueError("mmap closed or invalid")
        return

    def _writable(self) -> None:
        """
            Raises TypeError for a read-only mmap.

            :raises: TypeError
        """
        if self._access == ACCESS_READ:
            raise TypeError("mmap can't modify a readonly memory map.")
        return

    def _read(self, start: int, count: int) -> bytes:
        """
            count bytes of the memory from start.

            :param start: The offset.
            :param count: How many.

            :returns: The bytes.
        """
        if count <= 0:
            return b""
        _, blobs = _call("mmread", self._address + start, count)
        result = blobs[0]
        return result

    def _write(self, start: int, data: bytes) -> None:
        """
            Writes data into the memory at start.

            :param start: The offset.
            :param data: The bytes.
        """
        if len(data) > 0:
            _call("mmwrite", self._address + start, data)
        return

    # -------------------------------------------------- methods

    @property
    def closed(self) -> bool:
        result = self._address == 0
        return result

    def close(self):
        if self._address != 0:
            address = self._address
            self._address = 0
            _os.ccall("mmunmap", address, self._size)
        if self._fd != -1:
            fd = self._fd
            self._fd = -1
            import posix
            posix.close(fd)
        return None

    def __del__(self):
        try:
            self.close()
        except Exception:
            pass
        return

    def __enter__(self):
        self._check()
        return self

    def __exit__(self, *args):
        self.close()
        return None

    def __len__(self):
        self._check()
        return self._size

    def size(self):
        self._check()
        if self._fd != -1:
            import posix
            result = posix.fstat(self._fd).st_size
            return result
        if self._trackfd:
            return self._size
        raise ValueError("can't get size with trackfd=False")

    def tell(self):
        self._check()
        return self._pos

    def seekable(self):
        return True

    def seek(self, pos, whence=0, /):
        self._check()
        distance = _ssize(value=pos)
        how = _cint(value=whence)
        if how == 0:
            where = distance
        elif how == 1:
            where = self._pos + distance
        elif how == 2:
            where = self._size + distance
        else:
            raise ValueError("unknown seek type")
        if where > self._size or where < 0:
            raise ValueError("seek out of range")
        self._pos = where
        return where

    def read(self, n=None, /):
        self._check()
        count = (1 << 63) - 1 if n is None else _ssize(value=n)
        remaining = self._size - self._pos if self._pos < self._size else 0
        if count < 0 or count > remaining:
            count = remaining
        result = self._read(start=self._pos, count=count)
        self._pos += count
        return result

    def read_byte(self):
        self._check()
        if self._pos >= self._size:
            raise ValueError("read byte out of range")
        value = self._read(start=self._pos, count=1)[0]
        self._pos += 1
        return value

    def readline(self):
        self._check()
        remaining = self._size - self._pos if self._pos < self._size else 0
        if remaining == 0:
            return b""
        rest = self._read(start=self._pos, count=remaining)
        end = rest.find(b"\n")
        line = rest if end < 0 else rest[:end + 1]
        self._pos += len(line)
        return line

    def write(self, bytes, /):
        self._check()
        self._writable()
        data = _data(value=bytes)
        if self._pos > self._size or self._size - self._pos < len(data):
            raise ValueError("data out of range")
        self._write(start=self._pos, data=data)
        self._pos += len(data)
        return len(data)

    def write_byte(self, byte, /):
        self._check()
        value = _ssize(value=byte)
        if value < 0:
            raise OverflowError("unsigned byte integer is less than minimum")
        if value > 255:
            raise OverflowError("unsigned byte integer is greater than maximum")
        self._writable()
        if self._pos >= self._size:
            raise ValueError("write byte out of range")
        self._write(start=self._pos, data=_bytes_of(value=value))
        self._pos += 1
        return None

    def _find(self, sub: object, start: object, end: object, reverse: bool) -> int:
        """
            find() and rfind().

            :returns: The index, or -1.
        """
        needle = _data(value=sub)
        self._check()
        first = self._pos
        last = self._size
        if start is not None:
            first = _ssize(value=start)
            if end is not None:
                last = _ssize(value=end)
        if first < 0:
            first += self._size
        if first < 0:
            first = 0
        if last < 0:
            last += self._size
        if last < 0:
            last = 0
        elif last > self._size:
            last = self._size
        if last < first:
            return -1
        haystack = self._read(start=first, count=last - first)
        index = haystack.rfind(needle) if reverse else haystack.find(needle)
        if index < 0:
            return -1
        result = first + index
        return result

    def find(self, view, start=None, end=None, /):
        result = self._find(sub=view, start=start, end=end, reverse=False)
        return result

    def rfind(self, view, start=None, end=None, /):
        result = self._find(sub=view, start=start, end=end, reverse=True)
        return result

    def flush(self, offset=0, size=-1, /, *, flags=0):
        self._check()
        first = _ssize(value=offset)
        count = _ssize(value=size)
        mode = _cint(value=flags)
        if count == -1:
            count = self._size - first
        if count < 0 or first < 0 or self._size - first < count:
            raise ValueError("flush values out of range")
        if self._access == ACCESS_READ or self._access == ACCESS_COPY:
            return None
        if mode == 0:
            mode = MS_SYNC
        _call("mmsync", self._address + first, count, mode)
        return None

    def madvise(self, option, start=0, length=None, /):
        self._check()
        advice = _cint(value=option)
        first = _ssize(value=start)
        count = self._size if length is None else _ssize(value=length)
        if first < 0 or first >= self._size:
            raise ValueError("madvise start out of bounds")
        if count < 0:
            raise ValueError("madvise length invalid")
        if count > _SSIZE_MAX - first:
            raise OverflowError("madvise length too large")
        if first + count > self._size:
            count = self._size - first
        _call("mmadvise", self._address + first, count, advice)
        return None

    def move(self, dest, src, count, /):
        self._check()
        target = _ssize(value=dest)
        source = _ssize(value=src)
        number = _ssize(value=count)
        self._writable()
        if target < 0 or source < 0 or number < 0 \
                or self._size - target < number or self._size - source < number:
            raise ValueError("source, destination, or count out of range")
        if number > 0:
            _call("mmmove", self._address + target, self._address + source, number)
        return None

    def set_name(self, name, /):
        if not isinstance(name, str):
            raise TypeError(f"set_name() argument must be str, not {type(name).__name__}")
        raise NotImplementedError("Annotation of mmap is not supported on this platform")

    # -------------------------------------------------- sequence and buffer

    def __getitem__(self, item):
        self._check()
        if hasattr(type(item), "__index__"):
            index = _ssize(value=item)
            if index < 0:
                index += self._size
            if index < 0 or index >= self._size:
                raise IndexError("mmap index out of range")
            result = self._read(start=index, count=1)[0]
            return result
        if isinstance(item, slice):
            start, stop, step = item.indices(self._size)
            if step == 1:
                result = self._read(start=start, count=stop - start)
                return result
            positions = range(start, stop, step)
            if len(positions) == 0:
                return b""
            low = min(positions[0], positions[-1])
            high = max(positions[0], positions[-1])
            data = self._read(start=low, count=high - low + 1)
            result = b"".join(data[i - low:i - low + 1] for i in positions)
            return result
        raise TypeError("mmap indices must be integers")

    def __setitem__(self, item, value):
        self._check()
        self._writable()
        if hasattr(type(item), "__index__"):
            index = _ssize(value=item)
            if not hasattr(type(value), "__index__"):
                raise TypeError("mmap item value must be an int")
            number = _ssize(value=value)
            if number < 0 or number > 255:
                raise ValueError("mmap item value must be in range(0, 256)")
            if index < 0:
                index += self._size
            if index < 0 or index >= self._size:
                raise IndexError("mmap index out of range")
            self._write(start=index, data=_bytes_of(value=number))
            return
        if isinstance(item, slice):
            data = _data(value=value)
            start, stop, step = item.indices(self._size)
            positions = range(start, stop, step)
            if len(data) != len(positions):
                raise IndexError("mmap slice assignment is wrong size")
            if len(positions) == 0:
                return
            if step == 1:
                self._write(start=start, data=data)
                return
            for k in range(len(positions)):
                self._write(start=positions[k], data=data[k:k + 1])
            return
        raise TypeError("mmap indices must be integer")

    def __delitem__(self, item):
        if isinstance(item, slice):
            raise TypeError("mmap object doesn't support slice deletion")
        raise TypeError("mmap doesn't support item deletion")

    def __iter__(self):
        index = 0
        while index < len(self):
            yield self._read(start=index, count=1)
            index += 1
        return

    def __bytes__(self):
        self._check()
        result = self._read(start=0, count=self._size)
        return result

    def __buffer__(self, flags, /):
        # A copy: see the module's notes.
        result = memoryview(self.__bytes__())
        return result

    def __repr__(self):
        if self._address == 0:
            return "<mmap.mmap closed=True>"
        name = _ACCESS_NAMES.get(self._access, str(self._access))
        text = (f"<mmap.mmap closed=False, access={name}, length={self._size}, pos={self._pos}, "
                f"offset={self._offset}>")
        return text

    def __getstate__(self):
        raise TypeError("cannot pickle 'mmap.mmap' object")

    def __reduce__(self):
        raise TypeError("cannot pickle 'mmap.mmap' object")

    def __reduce_ex__(self, protocol, /):
        raise TypeError("cannot pickle 'mmap.mmap' object")

    def __getattr__(self, name):
        # CPython names the type 'mmap.mmap' (on macOS there is no resize).
        raise AttributeError(f"'mmap.mmap' object has no attribute '{name}'", name=name, obj=self)


mmap.__module__ = "mmap"


def _bytes_of(value: int) -> bytes:
    """
        One byte.

        :param value: Its value (0 to 255).

        :returns: The bytes.
    """
    result = bytes([value])
    return result
