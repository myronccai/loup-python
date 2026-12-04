"""This module supports asynchronous I/O on multiple file descriptors.

*** IMPORTANT NOTICE ***
On Windows, only sockets are supported; on Unix, all file descriptors."""

# loup-python's version of CPython's C module select
# (Modules/selectmodule.c): select(), poll objects and kqueue objects over
# the C library's select(), poll() and kqueue()/kevent()
# (src/posixnative.loup), with Darwin's constants. Under `loup run`, whose
# descriptors are emulated and never block, select() and poll() report
# every descriptor asked about as ready at once, and kqueue() raises
# OSError (ENOSYS).

import math as _math
import _os

_NATIVE = _os.native()

error = OSError

PIPE_BUF = 512
POLLIN = 1
POLLPRI = 2
POLLOUT = 4
POLLERR = 8
POLLHUP = 16
POLLNVAL = 32
POLLRDNORM = 64
POLLRDBAND = 128
POLLWRNORM = 4
POLLWRBAND = 256

_FD_SETSIZE = 1024
_EINTR = 4
_INT_MAX = 0x7FFFFFFF


def _fileno(obj: object) -> int:
    """
        A descriptor, as PyObject_AsFileDescriptor takes it.

        :param obj: An int or an object with a fileno() method.

        :returns: The descriptor.
        :raises: TypeError, ValueError
    """
    if isinstance(obj, int):
        fd = int(obj)
    else:
        method = getattr(type(obj), "fileno", None)
        if method is None:
            raise TypeError("argument must be an int, or have a fileno() method.")
        fd = method(obj)
        if not isinstance(fd, int):
            raise TypeError("fileno() returned a non-integer")
    if fd < 0:
        msg = f"file descriptor cannot be a negative integer ({fd})"
        raise ValueError(msg)
    return fd


def _seconds(timeout: object) -> object:
    """
        select()'s timeout in seconds, or None.

        :param timeout: None or a real number.

        :returns: The timeout as a float, or None.
        :raises: TypeError, ValueError
    """
    if timeout is None:
        return None
    if isinstance(timeout, float):
        value = timeout
    elif isinstance(timeout, int):
        value = float(timeout)
    else:
        method = getattr(type(timeout), "__float__", None)
        if method is None:
            method = getattr(type(timeout), "__index__", None)
        if method is None:
            msg = f"timeout must be a real number or None, not {type(timeout).__name__}"
            raise TypeError(msg)
        value = float(method(timeout))
    if _math.isnan(value):
        raise ValueError("Invalid value NaN (not a number)")
    return value


def _milliseconds(seconds: object) -> int:
    """
        A timeout for poll(): milliseconds rounded up, or -1 for none.

        :param seconds: The timeout in seconds, or None.

        :returns: The milliseconds.
    """
    if seconds is None:
        return -1
    ms = _math.ceil(seconds * 1000.0)
    result = min(ms, _INT_MAX)
    return result


def _poll(fds: list, events: list, timeout_ms: int) -> list:
    """
        The C library's poll(), retried after EINTR with what is left of the
        timeout (PEP 475).

        :param fds: The descriptors.
        :param events: The events asked for each.
        :param timeout_ms: The timeout in milliseconds, negative for none.

        :returns: Each descriptor's revents.
        :raises: OSError
    """
    if not _NATIVE:
        result = [event & (POLLIN | POLLOUT) for event in events]
        return result
    import time
    deadline = None if timeout_ms < 0 else time.monotonic() + timeout_ms / 1000.0
    while True:
        try:
            result = _os.poll(fds, events, timeout_ms)
            return result
        except InterruptedError:
            if deadline is not None:
                timeout_ms = max(0, _math.ceil((deadline - time.monotonic()) * 1000.0))


def select(rlist: object, wlist: object, xlist: object, timeout: object = None, /) -> tuple:
    """Wait until one or more file descriptors are ready for some kind of I/O.

The first three arguments are iterables of file descriptors to be waited
for:
rlist -- wait until ready for reading
wlist -- wait until ready for writing
xlist -- wait for an "exceptional condition"
If only one kind of condition is required, pass [] for the other lists.

A file descriptor is either a socket or file object, or a small integer
gotten from a fileno() method call on one of those.

The optional 4th argument specifies a timeout in seconds; it may be
a non-integer to specify fractions of seconds.  If it is absent
or None, the call will never time out.

The return value is a tuple of three lists corresponding to the first
three arguments; each contains the subset of the corresponding file
descriptors that are ready.

*** IMPORTANT NOTICE ***
On Windows, only sockets are supported; on Unix, all file descriptors
can be used."""
    seconds = _seconds(timeout=timeout)
    if seconds is not None and seconds < 0:
        raise ValueError("timeout must be non-negative")
    groups = []
    for objects in (rlist, wlist, xlist):
        if not isinstance(objects, (list, tuple)):
            try:
                objects = list(objects)
            except TypeError:
                raise TypeError("arguments 1-3 must be sequences") from None
        pairs = []
        for obj in objects:
            fd = _fileno(obj=obj)
            if fd >= _FD_SETSIZE:
                raise ValueError("filedescriptor out of range in select()")
            pairs.append((fd, obj))
        groups.append(pairs)
    if not _NATIVE:
        result = (list(obj for fd, obj in groups[0]), list(obj for fd, obj in groups[1]), [])
        return result
    import time
    fd_lists = [[fd for fd, _ in pairs] for pairs in groups]
    micros = -1 if seconds is None else _math.ceil(seconds * 1000000.0)
    deadline = None if seconds is None else time.monotonic() + seconds
    while True:
        try:
            ready = _os.select(fd_lists[0], fd_lists[1], fd_lists[2], micros)
            break
        except InterruptedError:
            if deadline is not None:
                micros = max(0, _math.ceil((deadline - time.monotonic()) * 1000000.0))
    result = tuple([obj for fd, obj in pairs if fd in set(fds)] for pairs, fds in zip(groups, ready))
    return result


class poll:
    """
        A polling object: descriptors registered with the events to wait
        for (select.poll()).
    """

    def __init__(self):
        self._fds = {}

    def register(self, fd: object, eventmask: int = POLLIN | POLLPRI | POLLOUT, /) -> None:
        """Register a file descriptor with the polling object.

  fd
    either an integer, or an object with a fileno() method returning an int
  eventmask
    an optional bitmask describing the type of events to check for"""
        number = _fileno(obj=fd)
        self._fds[number] = _event_mask(value=eventmask)
        return

    def modify(self, fd: object, eventmask: int, /) -> None:
        """Modify an already registered file descriptor.

  fd
    either an integer, or an object with a fileno() method returning
    an int
  eventmask
    a bitmask describing the type of events to check for"""
        number = _fileno(obj=fd)
        mask = _event_mask(value=eventmask)
        if number not in self._fds:
            raise FileNotFoundError(2, "No such file or directory")
        self._fds[number] = mask
        return

    def unregister(self, fd: object, /) -> None:
        """Remove a file descriptor being tracked by the polling object."""
        number = _fileno(obj=fd)
        if number not in self._fds:
            raise KeyError(number)
        del self._fds[number]
        return

    def poll(self, timeout: object = None, /) -> list:
        """Polls the set of registered file descriptors.

  timeout
    The maximum time to wait in milliseconds, or else None (or a negative
    value) to wait indefinitely.

Returns a list containing any descriptors that have events or errors
to report, as a list of (fd, event) 2-tuples."""
        ms = -1
        if timeout is not None:
            seconds = _seconds(timeout=timeout)
            if seconds > 9.2e15:
                raise OverflowError("timestamp out of range for C PyTime_t")
            ms = _math.ceil(seconds) if seconds >= 0 else -1
            if ms > _INT_MAX:
                raise OverflowError("timeout is too large")
        fds = list(self._fds)
        revents = _poll(fds=fds, events=[self._fds[fd] for fd in fds], timeout_ms=ms)
        result = [(fd, event) for fd, event in zip(fds, revents) if event != 0]
        return result


poll.__module__ = "select"


def _event_mask(value: object) -> int:
    """
        A poll event mask (a C unsigned short).

        :param value: The mask.

        :returns: The mask.
        :raises: TypeError, ValueError, OverflowError
    """
    if not isinstance(value, int):
        index = getattr(type(value), "__index__", None)
        if index is None:
            msg = f"'{type(value).__name__}' object cannot be interpreted as an integer"
            raise TypeError(msg)
        value = index(value)
    if value < 0:
        raise ValueError("Cannot convert negative int")
    if value > 0xFFFF:
        raise OverflowError("Python int too large for C unsigned short")
    result = int(value)
    return result


# ------------------------------------------------------------ kqueue

KQ_EV_ADD = 1
KQ_EV_CLEAR = 32
KQ_EV_DELETE = 2
KQ_EV_DISABLE = 8
KQ_EV_ENABLE = 4
KQ_EV_EOF = 32768
KQ_EV_ERROR = 16384
KQ_EV_FLAG1 = 8192
KQ_EV_ONESHOT = 16
KQ_EV_SYSFLAGS = 61440
KQ_FILTER_AIO = -3
KQ_FILTER_PROC = -5
KQ_FILTER_READ = -1
KQ_FILTER_SIGNAL = -6
KQ_FILTER_TIMER = -7
KQ_FILTER_VNODE = -4
KQ_FILTER_WRITE = -2
KQ_NOTE_ATTRIB = 8
KQ_NOTE_CHILD = 4
KQ_NOTE_DELETE = 1
KQ_NOTE_EXEC = 536870912
KQ_NOTE_EXIT = 2147483648
KQ_NOTE_EXTEND = 4
KQ_NOTE_FORK = 1073741824
KQ_NOTE_LINK = 16
KQ_NOTE_LOWAT = 1
KQ_NOTE_PCTRLMASK = -1048576
KQ_NOTE_PDATAMASK = 1048575
KQ_NOTE_RENAME = 32
KQ_NOTE_REVOKE = 64
KQ_NOTE_TRACK = 1
KQ_NOTE_TRACKERR = 2
KQ_NOTE_WRITE = 2


def _c_integer(value: object, bits: int, signed: bool) -> int:
    """
        An integer stored in a C field of a kevent, wrapped to its width as
        CPython's member conversion leaves it.

        :param value: The value.
        :param bits: The field's width.
        :param signed: Whether the field is signed.

        :returns: The int.
        :raises: TypeError
    """
    if not isinstance(value, int):
        index = getattr(type(value), "__index__", None)
        if index is None:
            msg = f"'{type(value).__name__}' object cannot be interpreted as an integer"
            raise TypeError(msg)
        value = index(value)
    mask = (1 << bits) - 1
    result = value & mask
    if signed and result >= 1 << (bits - 1):
        result -= 1 << bits
    return result


class kevent:
    """kevent(ident, filter=KQ_FILTER_READ, flags=KQ_EV_ADD, fflags=0, data=0, udata=0)

This object is the equivalent of the struct kevent for the C API.

See the kqueue manpage for more detailed information about the meaning
of the arguments.

One minor note: while you might hope that udata could store a
reference to a python object, it cannot, because it is impossible to
keep a proper reference count of the object once it's passed into the
kernel. Therefore, I have restricted it to only storing an integer.  I
recommend ignoring it and simply using the 'ident' field to key off
of. You could also set up a dictionary on the python side to store a
udata->object mapping."""

    __hash__ = None

    def __init__(self, ident: object, filter: int = KQ_FILTER_READ, flags: int = KQ_EV_ADD, fflags: int = 0,
                 data: int = 0, udata: int = 0):
        if isinstance(ident, int):
            self.ident = _c_integer(value=ident, bits=64, signed=False)
        else:
            self.ident = _fileno(obj=ident)
        self.filter = _c_integer(value=filter, bits=16, signed=True)
        self.flags = _c_integer(value=flags, bits=16, signed=False)
        self.fflags = _c_integer(value=fflags, bits=32, signed=False)
        self.data = _c_integer(value=data, bits=64, signed=True)
        self.udata = _c_integer(value=udata, bits=64, signed=False)

    def _key(self) -> tuple:
        result = (self.ident, self.filter, self.flags, self.fflags, self.data, self.udata)
        return result

    def _pack(self) -> bytes:
        """
            The struct kevent (Darwin's, 32 bytes).
        """
        data = (self.ident.to_bytes(8, "little") + (self.filter & 0xFFFF).to_bytes(2, "little")
                + self.flags.to_bytes(2, "little") + self.fflags.to_bytes(4, "little")
                + (self.data & 0xFFFFFFFFFFFFFFFF).to_bytes(8, "little") + self.udata.to_bytes(8, "little"))
        return data

    def __eq__(self, other: object) -> object:
        if not isinstance(other, kevent):
            return NotImplemented
        result = self._key() == other._key()
        return result

    def __ne__(self, other: object) -> object:
        if not isinstance(other, kevent):
            return NotImplemented
        result = self._key() != other._key()
        return result

    def __lt__(self, other: object) -> object:
        if not isinstance(other, kevent):
            return NotImplemented
        result = self._key() < other._key()
        return result

    def __le__(self, other: object) -> object:
        if not isinstance(other, kevent):
            return NotImplemented
        result = self._key() <= other._key()
        return result

    def __gt__(self, other: object) -> object:
        if not isinstance(other, kevent):
            return NotImplemented
        result = self._key() > other._key()
        return result

    def __ge__(self, other: object) -> object:
        if not isinstance(other, kevent):
            return NotImplemented
        result = self._key() >= other._key()
        return result

    def __repr__(self) -> str:
        text = (f"<select.kevent ident={self.ident} filter={self.filter} flags=0x{self.flags:x} "
                f"fflags=0x{self.fflags:x} data=0x{self.data & 0xFFFFFFFFFFFFFFFF:x} udata=0x{self.udata:x}>")
        return text


def _unpack_kevent(data: bytes) -> kevent:
    """
        A kevent from the 32 bytes of a struct kevent.

        :param data: The bytes.

        :returns: The kevent.
    """
    event = kevent(int.from_bytes(data[0:8], "little"), int.from_bytes(data[8:10], "little", signed=True),
                   int.from_bytes(data[10:12], "little"), int.from_bytes(data[12:16], "little"),
                   int.from_bytes(data[16:24], "little", signed=True), int.from_bytes(data[24:32], "little"))
    return event


class kqueue:
    """Kqueue syscall wrapper.

For example, to start watching a socket for input:
>>> kq = kqueue()
>>> sock = socket()
>>> sock.connect((host, port))
>>> kq.control([kevent(sock, KQ_FILTER_WRITE, KQ_EV_ADD)], 0)

To wait one second for it to become writeable:
>>> kq.control(None, 1, 1000)

To stop listening:
>>> kq.control([kevent(sock, KQ_FILTER_WRITE, KQ_EV_DELETE)], 0)"""

    def __new__(cls, *args: object, **kwargs: object) -> "kqueue":
        if len(args) > 0:
            raise TypeError("kqueue() takes no arguments")
        if len(kwargs) > 0:
            raise TypeError("kqueue() takes no keyword arguments")
        if not _NATIVE:
            raise OSError(78, "Function not implemented")
        self = object.__new__(cls)
        self._fd = _os.kqueue()
        return self

    @property
    def closed(self) -> bool:
        """True if the kqueue handler is closed"""
        result = self._fd < 0
        return result

    def _check(self) -> None:
        if self._fd < 0:
            raise ValueError("I/O operation on closed kqueue object")
        return

    def close(self) -> None:
        """Close the kqueue control file descriptor.

Further operations on the kqueue object will raise an exception."""
        if self._fd >= 0:
            fd = self._fd
            self._fd = -1
            _os.close(fd)
        return

    def fileno(self) -> int:
        """Return the kqueue control file descriptor."""
        self._check()
        result = self._fd
        return result

    @classmethod
    def fromfd(cls, fd: object, /) -> "kqueue":
        """Create a kqueue object from a given control fd."""
        number = _fileno(obj=fd)
        self = object.__new__(cls)
        self._fd = number
        return self

    def control(self, changelist: object, maxevents: int, timeout: object = None, /) -> list:
        """Calls the kernel kevent function.

  changelist
    Must be an iterable of kevent objects describing the changes to be made
    to the kernel's watch list or None.
  maxevents
    The maximum number of events that the kernel will return.
  timeout
    The maximum time to wait in seconds, or else None to wait forever.
    This accepts non-integers for smaller timeouts, too."""
        if not isinstance(maxevents, int):
            maxevents = _c_integer(value=maxevents, bits=32, signed=True)
        if maxevents < 0:
            msg = f"Length of eventlist must be 0 or positive, got {maxevents}"
            raise ValueError(msg)
        seconds = None
        if timeout is not None:
            seconds = _seconds(timeout=timeout)
            if seconds < 0:
                raise ValueError("timeout must be positive or None")
        changes = []
        if changelist is not None:
            try:
                items = list(changelist)
            except TypeError:
                raise TypeError("changelist must be an iterable of select.kevent objects") from None
            for item in items:
                if not isinstance(item, kevent):
                    raise TypeError("changelist must be an iterable of select.kevent objects")
                changes.append(item)
        self._check()
        packed = b"".join(item._pack() for item in changes)
        import time
        nanos = -1 if seconds is None else _math.ceil(seconds * 1000000000.0)
        deadline = None if seconds is None else time.monotonic() + seconds
        while True:
            try:
                data = _os.kevent(self._fd, packed, len(changes), maxevents, nanos)
                break
            except InterruptedError:
                if deadline is not None:
                    nanos = max(0, _math.ceil((deadline - time.monotonic()) * 1000000000.0))
        result = [_unpack_kevent(data=data[i:i + 32]) for i in range(0, len(data), 32)]
        return result


kevent.__module__ = "select"
kqueue.__module__ = "select"

# A C function in CPython: it does not bind as a method when a class
# stores it (selectors.SelectSelector._select = select.select).
import _loup
select = _loup.builtin_function(select, "select.select")
