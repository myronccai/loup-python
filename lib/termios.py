"""This module provides an interface to the Posix calls for tty I/O control.
For a complete description of these calls, see the Posix or Unix manual
pages. It is only available for those Unix versions that support Posix
termios style tty I/O control.

All functions in this module take a file descriptor fd as their first
argument. This can be an integer file descriptor, such as returned by
sys.stdin.fileno(), or a file object, such as sys.stdin itself."""

# loup-python's version of CPython's C module termios (Modules/termios.c),
# over the C library's tcgetattr(), tcsetattr() and friends
# (src/posixextra.loup, through _os.ccall). The constants are Darwin's.
# Under `loup run`, which cannot call the C library, every call raises
# termios.error (ENOSYS).

import _os


class error(Exception):
    pass


error.__module__ = "termios"

ALTWERASE = 512
B0 = 0
B110 = 110
B115200 = 115200
B1200 = 1200
B134 = 134
B14400 = 14400
B150 = 150
B1800 = 1800
B19200 = 19200
B200 = 200
B230400 = 230400
B2400 = 2400
B28800 = 28800
B300 = 300
B38400 = 38400
B4800 = 4800
B50 = 50
B57600 = 57600
B600 = 600
B7200 = 7200
B75 = 75
B76800 = 76800
B9600 = 9600
BRKINT = 2
BS0 = 0
BS1 = 32768
BSDLY = 32768
CCAR_OFLOW = 1048576
CCTS_OFLOW = 65536
CDSR_OFLOW = 524288
CDSUSP = 25
CDTR_IFLOW = 262144
CEOF = 4
CEOL = 255
CEOT = 4
CERASE = 127
CFLUSH = 15
CIGNORE = 1
CINTR = 3
CKILL = 21
CLNEXT = 22
CLOCAL = 32768
CQUIT = 28
CR0 = 0
CR1 = 4096
CR2 = 8192
CR3 = 12288
CRDLY = 12288
CREAD = 2048
CRPRNT = 18
CRTSCTS = 196608
CRTS_IFLOW = 131072
CS5 = 0
CS6 = 256
CS7 = 512
CS8 = 768
CSIZE = 768
CSTART = 17
CSTOP = 19
CSTOPB = 1024
CSUSP = 26
CWERASE = 23
ECHO = 8
ECHOCTL = 64
ECHOE = 2
ECHOK = 4
ECHOKE = 1
ECHONL = 16
ECHOPRT = 32
EXTA = 19200
EXTB = 38400
EXTPROC = 2048
FF0 = 0
FF1 = 16384
FFDLY = 16384
FIOASYNC = 2147772029
FIOCLEX = 536897025
FIONBIO = 2147772030
FIONCLEX = 536897026
FIONREAD = 1074030207
FLUSHO = 8388608
HUPCL = 16384
ICANON = 256
ICRNL = 256
IEXTEN = 1024
IGNBRK = 1
IGNCR = 128
IGNPAR = 4
IMAXBEL = 8192
INLCR = 64
INPCK = 16
ISIG = 128
ISTRIP = 32
IUTF8 = 16384
IXANY = 2048
IXOFF = 1024
IXON = 512
MDMBUF = 1048576
NCCS = 20
NL0 = 0
NL1 = 256
NL2 = 512
NL3 = 768
NLDLY = 768
NOFLSH = 2147483648
NOKERNINFO = 33554432
OCRNL = 16
OFDEL = 131072
OFILL = 128
ONLCR = 2
ONLRET = 64
ONOCR = 32
ONOEOT = 8
OPOST = 1
OXTABS = 4
PARENB = 4096
PARMRK = 8
PARODD = 8192
PENDIN = 536870912
TAB0 = 0
TAB1 = 1024
TAB2 = 2048
TAB3 = 4
TABDLY = 3076
TCIFLUSH = 1
TCIOFF = 3
TCIOFLUSH = 3
TCION = 4
TCOFLUSH = 2
TCOOFF = 1
TCOON = 2
TCSADRAIN = 1
TCSAFLUSH = 2
TCSANOW = 0
TCSASOFT = 16
TIOCCONS = 2147775586
TIOCEXCL = 536900621
TIOCGETD = 1074033690
TIOCGPGRP = 1074033783
TIOCGSIZE = 1074295912
TIOCGWINSZ = 1074295912
TIOCMBIC = 2147775595
TIOCMBIS = 2147775596
TIOCMGET = 1074033770
TIOCMSET = 2147775597
TIOCM_CAR = 64
TIOCM_CD = 64
TIOCM_CTS = 32
TIOCM_DSR = 256
TIOCM_DTR = 2
TIOCM_LE = 1
TIOCM_RI = 128
TIOCM_RNG = 128
TIOCM_RTS = 4
TIOCM_SR = 16
TIOCM_ST = 8
TIOCNOTTY = 536900721
TIOCNXCL = 536900622
TIOCOUTQ = 1074033779
TIOCPKT = 2147775600
TIOCPKT_DATA = 0
TIOCPKT_DOSTOP = 32
TIOCPKT_FLUSHREAD = 1
TIOCPKT_FLUSHWRITE = 2
TIOCPKT_NOSTOP = 16
TIOCPKT_START = 8
TIOCPKT_STOP = 4
TIOCSCTTY = 536900705
TIOCSETD = 2147775515
TIOCSPGRP = 2147775606
TIOCSSIZE = 2148037735
TIOCSTI = 2147578994
TIOCSWINSZ = 2148037735
TOSTOP = 4194304
VDISCARD = 15
VDSUSP = 11
VEOF = 0
VEOL = 1
VEOL2 = 2
VERASE = 3
VINTR = 8
VKILL = 5
VLNEXT = 14
VMIN = 16
VQUIT = 9
VREPRINT = 6
VSTART = 12
VSTATUS = 18
VSTOP = 13
VSUSP = 10
VT0 = 0
VT1 = 65536
VTDLY = 65536
VTIME = 17
VWERASE = 4
_POSIX_VDISABLE = 255


def _fd(fd: object) -> int:
    """
        A descriptor argument: an int, or an object with a fileno() method.

        :param fd: The argument.

        :returns: The descriptor.
        :raises: TypeError, ValueError
    """
    import posix
    result = posix._fileno(fd=fd)
    return result


def _long(value: object) -> int:
    """
        An int argument, converted as CPython's PyLong_AsLong converts it.

        :param value: The argument.

        :returns: The int.
        :raises: TypeError, OverflowError
    """
    if not hasattr(type(value), "__index__"):
        raise TypeError(f"'{type(value).__name__}' object cannot be interpreted as an integer")
    result = int(type(value).__index__(value))
    if result < -(1 << 63) or result >= 1 << 63:
        raise OverflowError("Python int too large to convert to C long")
    return result


def _int(value: object) -> int:
    """
        A C int argument.

        :param value: The argument.

        :returns: The int.
        :raises: TypeError, OverflowError
    """
    result = _long(value=value)
    if result < -(1 << 31) or result >= 1 << 31:
        raise OverflowError("Python int too large to convert to C int")
    return result


def _call(name: str, *args: object) -> tuple:
    """
        A C library call through _os.ccall, raising termios.error for its
        errno (after running the handlers of a signal that interrupted it,
        as CPython does: the call is not retried).

        :param name: The call.
        :param args: Its arguments.

        :returns: (ints, blobs).
        :raises: error
    """
    code, ints, blobs = _os.ccall(name, *args)
    if code == 4:
        _os.sig_check()
    if code != 0:
        raise error(code, _os.strerror(code))
    result = (ints, blobs)
    return result


def tcgetattr(fd, /):
    """Get the tty attributes for file descriptor fd.

Returns a list [iflag, oflag, cflag, lflag, ispeed, ospeed, cc]
where cc is a list of the tty special characters (each a string of
length 1, except the items with indices VMIN and VTIME, which are
integers when these fields are defined).  The interpretation of the
flags and the speeds as well as the indexing in the cc array must be
done using the symbolic constants defined in this module."""
    descriptor = _fd(fd=fd)
    ints, blobs = _call("tcgetattr", descriptor)
    iflag, oflag, cflag, lflag, ispeed, ospeed = ints
    data = blobs[0]
    cc = [data[i:i + 1] for i in range(NCCS)]
    if lflag & ICANON == 0:
        # MIN and TIME share slots with EOF and EOL on some systems: they
        # are numbers only in noncanonical mode.
        cc[VMIN] = data[VMIN]
        cc[VTIME] = data[VTIME]
    result = [iflag, oflag, cflag, lflag, ispeed, ospeed, cc]
    return result


def tcsetattr(fd, when, attributes, /):
    """Set the tty attributes for file descriptor fd.

The attributes to be set are taken from the attributes argument, which
is a list like the one returned by tcgetattr(). The when argument
determines when the attributes are changed: termios.TCSANOW to
change immediately, termios.TCSADRAIN to change after transmitting all
queued output, or termios.TCSAFLUSH to change after transmitting all
queued output and discarding all queued input."""
    descriptor = _fd(fd=fd)
    action = _int(value=when)
    if not isinstance(attributes, list) or len(attributes) != 7:
        raise TypeError("tcsetattr, arg 3: must be 7 element list")
    # As CPython: the current settings are read first (an error there
    # comes before one in the attributes).
    _call("tcgetattr", descriptor)
    flags = [_long(value=attributes[i]) for i in range(6)]
    cc = attributes[6]
    if not isinstance(cc, list) or len(cc) != NCCS:
        raise TypeError(f"tcsetattr: attributes[6] must be {NCCS} element list")
    chars = []
    for item in cc:
        if isinstance(item, bytes) and len(item) == 1:
            chars.append(item[0])
        elif isinstance(item, int):
            chars.append(_long(value=item) & 0xFF)
        else:
            raise TypeError("tcsetattr: elements of attributes must be bytes objects of length 1 or integers")
    iflag, oflag, cflag, lflag, ispeed, ospeed = flags
    _call("tcsetattr", descriptor, action, iflag, oflag, cflag, lflag, ispeed, ospeed,
          bytes(chars))
    return None


def tcsendbreak(fd, duration, /):
    """Send a break on file descriptor fd.

A zero duration sends a break for 0.25-0.5 seconds; a nonzero duration
has a system dependent meaning."""
    descriptor = _fd(fd=fd)
    _call("tcsendbreak", descriptor, _int(value=duration))
    return None


def tcdrain(fd, /):
    """Wait until all output written to file descriptor fd has been transmitted."""
    descriptor = _fd(fd=fd)
    _call("tcdrain", descriptor)
    return None


def tcflush(fd, queue, /):
    """Discard queued data on file descriptor fd.

The queue selector specifies which queue: termios.TCIFLUSH for the input
queue, termios.TCOFLUSH for the output queue, or termios.TCIOFLUSH for
both queues."""
    descriptor = _fd(fd=fd)
    _call("tcflush", descriptor, _int(value=queue))
    return None


def tcflow(fd, action, /):
    """Suspend or resume input or output on file descriptor fd.

The action argument can be termios.TCOOFF to suspend output,
termios.TCOON to restart output, termios.TCIOFF to suspend input,
or termios.TCION to restart input."""
    descriptor = _fd(fd=fd)
    _call("tcflow", descriptor, _int(value=action))
    return None


def _winsize(fd: int) -> bytes:
    """
        A terminal's struct winsize (ws_row, ws_col, ws_xpixel, ws_ypixel).

        :param fd: The descriptor.

        :returns: Its 8 bytes.
        :raises: error
    """
    if not _os.native():
        raise error(78, _os.strerror(78))
    try:
        _, data = _os.control_buffer(fd, TIOCGWINSZ, bytes(8), True)
    except OSError as e:
        raise error(e.errno, e.strerror) from None
    return data


def tcgetwinsize(fd, /):
    """Get the tty winsize for file descriptor fd.

Returns a tuple (ws_row, ws_col)."""
    descriptor = _fd(fd=fd)
    data = _winsize(fd=descriptor)
    rows = int.from_bytes(data[0:2], "little")
    columns = int.from_bytes(data[2:4], "little")
    result = (rows, columns)
    return result


def tcsetwinsize(fd, winsize, /):
    """Set the tty winsize for file descriptor fd.

The winsize to be set is taken from the winsize argument, which
is a two-item tuple (ws_row, ws_col) like the one returned by
tcgetwinsize()."""
    descriptor = _fd(fd=fd)
    if not hasattr(type(winsize), "__getitem__") or not hasattr(type(winsize), "__len__") \
            or isinstance(winsize, dict) or len(winsize) != 2:
        raise TypeError("tcsetwinsize, arg 2: must be a two-item sequence")
    rows = _long(value=winsize[0])
    columns = _long(value=winsize[1])
    # The current size first, to keep the pixel sizes.
    data = _winsize(fd=descriptor)
    if rows < 0 or rows > 0xFFFF or columns < 0 or columns > 0xFFFF:
        raise OverflowError("winsize value(s) out of range.")
    new = rows.to_bytes(2, "little") + columns.to_bytes(2, "little") + data[4:8]
    try:
        _os.control_buffer(descriptor, TIOCSWINSZ, new, True)
    except OSError as e:
        raise error(e.errno, e.strerror) from None
    return None
