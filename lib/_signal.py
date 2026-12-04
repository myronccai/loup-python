"""
    loup-python's version of CPython's C module _signal
    (Modules/signalmodule.c), which CPython's signal module is built on.

    Natively, a signal that has a Python handler is caught by a C function
    that does nothing (loup-python cannot make a Loup function a C signal
    handler) and watched with a kqueue EVFILT_SIGNAL filter
    (src/posixnative.loup). The interpreter polls that kqueue at its check
    points, as CPython's eval loop checks its tripped flags, and calls
    _dispatch, which writes the wakeup file descriptor's bytes and runs the
    handlers. Blocking calls are interrupted as in CPython (EINTR), run the
    handlers, and are retried unless one raises (PEP 475); time.sleep and
    pause wait on the kqueue. SIGINT raises KeyboardInterrupt from the start
    (default_int_handler), unless the process started with it ignored.

    Under `loup run`, which cannot call the C library, a handler runs only
    when the program raises its signal itself (raise_signal, os.kill to its
    own pid, pthread_kill to the main thread), and alarm, pause, setitimer
    (with a timer) and sigwait raise NotImplementedError.

    The constants are Darwin's, or Linux's elsewhere.
"""

import sys
import _os
import _loupthread

SIG_DFL = 0
SIG_IGN = 1

if sys.platform == "darwin":
    _NUMBERS = {
        "SIGHUP": 1, "SIGINT": 2, "SIGQUIT": 3, "SIGILL": 4, "SIGTRAP": 5, "SIGABRT": 6,
        "SIGIOT": 6, "SIGEMT": 7, "SIGFPE": 8, "SIGKILL": 9, "SIGBUS": 10, "SIGSEGV": 11,
        "SIGSYS": 12, "SIGPIPE": 13, "SIGALRM": 14, "SIGTERM": 15, "SIGURG": 16, "SIGSTOP": 17,
        "SIGTSTP": 18, "SIGCONT": 19, "SIGCHLD": 20, "SIGTTIN": 21, "SIGTTOU": 22, "SIGIO": 23,
        "SIGXCPU": 24, "SIGXFSZ": 25, "SIGVTALRM": 26, "SIGPROF": 27, "SIGWINCH": 28,
        "SIGINFO": 29, "SIGUSR1": 30, "SIGUSR2": 31,
    }
    NSIG = 32
    _TEXTS = {
        1: "Hangup", 2: "Interrupt", 3: "Quit", 4: "Illegal instruction", 5: "Trace/BPT trap",
        6: "Abort trap", 7: "EMT trap", 8: "Floating point exception", 9: "Killed",
        10: "Bus error", 11: "Segmentation fault", 12: "Bad system call", 13: "Broken pipe",
        14: "Alarm clock", 15: "Terminated", 16: "Urgent I/O condition",
        17: "Suspended (signal)", 18: "Suspended", 19: "Continued", 20: "Child exited",
        21: "Stopped (tty input)", 22: "Stopped (tty output)", 23: "I/O possible",
        24: "Cputime limit exceeded", 25: "Filesize limit exceeded",
        26: "Virtual timer expired", 27: "Profiling timer expired", 28: "Window size changes",
        29: "Information request", 30: "User defined signal 1", 31: "User defined signal 2",
    }
    # Darwin's strsignal() appends the number.
    _TEXTS = {number: f"{text}: {number}" for number, text in _TEXTS.items()}
else:
    _NUMBERS = {
        "SIGHUP": 1, "SIGINT": 2, "SIGQUIT": 3, "SIGILL": 4, "SIGTRAP": 5, "SIGABRT": 6,
        "SIGIOT": 6, "SIGBUS": 7, "SIGFPE": 8, "SIGKILL": 9, "SIGUSR1": 10, "SIGSEGV": 11,
        "SIGUSR2": 12, "SIGPIPE": 13, "SIGALRM": 14, "SIGTERM": 15, "SIGSTKFLT": 16,
        "SIGCHLD": 17, "SIGCONT": 18, "SIGSTOP": 19, "SIGTSTP": 20, "SIGTTIN": 21,
        "SIGTTOU": 22, "SIGURG": 23, "SIGXCPU": 24, "SIGXFSZ": 25, "SIGVTALRM": 26,
        "SIGPROF": 27, "SIGWINCH": 28, "SIGIO": 29, "SIGPOLL": 29, "SIGPWR": 30, "SIGSYS": 31,
        "SIGRTMIN": 34, "SIGRTMAX": 64,
    }
    NSIG = 65
    _TEXTS = {}

globals().update(_NUMBERS)

SIG_BLOCK = 1
SIG_UNBLOCK = 2
SIG_SETMASK = 3
ITIMER_REAL = 0
ITIMER_VIRTUAL = 1
ITIMER_PROF = 2

# Whether _os reaches the C library (not under `loup run`).
_NATIVE = _os.native()
_EINTR = 4


class ItimerError(OSError):
    pass


ItimerError.__module__ = "signal"


def default_int_handler(signalnum, frame, /):
    """The default handler for SIGINT installed by Python.

It raises KeyboardInterrupt."""
    raise KeyboardInterrupt


from _loup import builtin_function as _builtin_function

default_int_handler = _builtin_function(default_int_handler, "_signal.default_int_handler")


def _initial_handlers() -> dict:
    """
        The handlers as CPython starts: each signal's C disposition (SIG_DFL,
        SIG_IGN, or None for a handler Python did not set), and SIGINT
        raising KeyboardInterrupt unless the process started with it
        ignored (the interpreter caught it at startup).

        :returns: The table, by signal number.
    """
    table = {number: SIG_DFL for number in range(1, NSIG)}
    if _NATIVE:
        codes = _os.sig_dispositions()
        for number in range(1, NSIG):
            code = codes[number - 1] if number - 1 < len(codes) else 0
            if code == 1:
                table[number] = SIG_IGN
            elif code == 2:
                table[number] = None
        if table[_NUMBERS["SIGINT"]] is None:
            table[_NUMBERS["SIGINT"]] = default_int_handler
        return table
    table[_NUMBERS["SIGINT"]] = default_int_handler
    table[_NUMBERS["SIGPIPE"]] = SIG_IGN
    table[_NUMBERS["SIGXFSZ"]] = SIG_IGN
    return table


_handlers = _initial_handlers()

# The signals whose default action does nothing.
_IGNORED_BY_DEFAULT = {_NUMBERS[name] for name in ("SIGCHLD", "SIGURG", "SIGWINCH", "SIGCONT")
                       if name in _NUMBERS}
if "SIGINFO" in _NUMBERS:
    _IGNORED_BY_DEFAULT.add(_NUMBERS["SIGINFO"])

_wakeup_fd = -1
_wakeup_warn = True


def _int_arg(value) -> int:
    """
        An int argument, converted as CPython's "i" format does.

        :param value: The argument.

        :returns: The int.
        :raises: TypeError
    """
    if isinstance(value, float) or not hasattr(type(value), "__index__"):
        raise TypeError(f"'{type(value).__name__}' object cannot be interpreted as an integer")
    result = int(type(value).__index__(value))
    return result


def _signal_number(signalnum) -> int:
    """
        A signal number argument, checked as CPython checks it.

        :param signalnum: The argument.

        :returns: The number.
        :raises: TypeError, ValueError
    """
    number = _int_arg(signalnum)
    if number < 1 or number >= NSIG:
        raise ValueError("signal number out of range")
    return number


def _check_signals() -> None:
    """
        Runs the handlers of the signals delivered so far
        (PyErr_CheckSignals).
    """
    if _NATIVE:
        _os.sig_check()
    return


def _write_wakeup(numbers: list) -> None:
    """
        Writes a byte with each signal's number to the wakeup file
        descriptor, as CPython's C handler does; a failure is reported as
        CPython reports it (unraisable).

        :param numbers: The signals.
    """
    for number in numbers:
        try:
            _os.write(_wakeup_fd, bytes([number]))
        except InterruptedError:
            continue
        except OSError as exc:
            if isinstance(exc, BlockingIOError) and _wakeup_warn is False:
                continue
            _report_unraisable(exc=exc, message="Exception ignored while trying to write to the signal wakeup fd")
    return


def _report_unraisable(exc: BaseException, message: str) -> None:
    """
        Reports an exception that cannot be raised, as sys.unraisablehook
        does by default.

        :param exc: The exception.
        :param message: What was being done.
    """
    import _loup
    # CPython reports it from C: no entry for the caller's frame.
    tb = exc.__traceback__
    if tb is not None:
        exc.__traceback__ = tb.tb_next
    _loup.unraisable(exc, message)
    return


def _dispatch(numbers: list) -> None:
    """
        Runs the Python handlers of signals the interpreter saw delivered
        (Builtins.runSignalHandlers), in number order, after writing the
        wakeup bytes. If a handler raises, the signals after it are sent
        again, to be handled at the next check point, as CPython leaves
        them tripped.

        :param numbers: The signals.
    """
    if _wakeup_fd != -1:
        _write_wakeup(numbers=numbers)
    try:
        frame = sys._getframe(1)
    except ValueError:
        frame = None
    for index in range(len(numbers)):
        number = numbers[index]
        handler = _handlers.get(number)
        if not callable(handler):
            continue
        try:
            handler(number, frame)
        except BaseException:
            for later in numbers[index + 1:]:
                _os.kill(_os.ids()[0], later, False)
            raise
    return


def signal(signalnum, handler, /):
    """Set the action for the given signal.

The action can be SIG_DFL, SIG_IGN, or a callable Python object.
The previous action is returned.  See getsignal() for possible return values.

*** IMPORTANT NOTICE ***
A signal handler function is called with two arguments:
the first is the signal number, the second is the interrupted stack frame."""
    if _loupthread.is_main() is False:
        raise ValueError("signal only works in main thread of the main interpreter")
    number = _signal_number(signalnum)
    if callable(handler):
        kind = 2
    elif type(handler) is int and handler == SIG_IGN:
        kind = 1
    elif type(handler) is int and handler == SIG_DFL:
        kind = 0
    else:
        raise TypeError("signal handler must be signal.SIG_IGN, signal.SIG_DFL, or a callable object")
    _check_signals()
    if _NATIVE:
        if kind == 2:
            _os.sig_watch(number)
        else:
            _os.sig_unwatch(number, kind == 1)
    elif number in (_NUMBERS["SIGKILL"], _NUMBERS["SIGSTOP"]):
        raise OSError(22, "Invalid argument")
    previous = _handlers[number]
    _handlers[number] = handler
    return previous


def _reinstall(signalnum: int) -> None:
    """
        Gives a signal back the C disposition its handler needs (after
        os.system ignored it while it waited).

        :param signalnum: The signal.
    """
    handler = _handlers[signalnum]
    if callable(handler):
        _os.sig_watch(signalnum)
    else:
        _os.sig_unwatch(signalnum, handler == SIG_IGN)
    return


def getsignal(signalnum, /):
    """Return the current action for the given signal.

The return value can be:
  SIG_IGN -- if the signal is being ignored
  SIG_DFL -- if the default action for the signal is in effect
  None    -- if an unknown handler is in effect
  anything else -- the callable Python object used as a handler"""
    number = _signal_number(signalnum)
    return _handlers[number]


def raise_signal(signalnum, /):
    """Send a signal to the executing process."""
    number = _signal_number(signalnum)
    if _NATIVE:
        _os.kill(_os.ids()[0], number, False)
        _check_signals()
        return None
    handler = _handlers[number]
    if callable(handler):
        handler(number, sys._getframe(1))
        return None
    if handler == SIG_IGN or number in _IGNORED_BY_DEFAULT:
        return None
    raise NotImplementedError(f"raise_signal: loup-python cannot give signal {number} its default action")


def strsignal(signalnum, /):
    """Return the system description of the given signal.

Returns the description of signal *signalnum*, such as "Interrupt"
for :const:`SIGINT`. Returns :const:`None` if *signalnum* has no
description. Raises :exc:`ValueError` if *signalnum* is invalid."""
    number = _signal_number(signalnum)
    return _TEXTS.get(number)


def valid_signals():
    """Return a set of valid signal numbers on this platform.

The signal numbers returned by this function can be safely passed to
functions like `pthread_sigmask`."""
    return set(range(1, NSIG))


def _ccall(name: str, *args) -> tuple:
    """
        A call of the C library through _os.ccall, raising OSError for its
        errno.

        :param name: The call.
        :param args: Its arguments.

        :returns: The ints it gives back.
        :raises: OSError
    """
    code, ints, _ = _os.ccall(name, *args)
    if code != 0:
        raise OSError(code, _os.strerror(code))
    return ints


def _need_native(what: str) -> None:
    """
        Raises NotImplementedError under `loup run`.

        :param what: The function.

        :raises: NotImplementedError
    """
    if not _NATIVE:
        raise NotImplementedError(f"{what}: loup-python cannot do this under loup run")
    return


def siginterrupt(signalnum, flag, /):
    """Change system call restart behaviour.

If flag is False, system calls will be restarted when interrupted by
signal sig, else system calls will be interrupted."""
    number = _signal_number(signalnum)
    value = _int_arg(flag)
    if _NATIVE:
        _ccall("sginterrupt", number, 1 if value != 0 else 0)
    return None


def set_wakeup_fd(fd, /, *, warn_on_full_buffer=True):
    """Sets the fd to be written to (with the signal number) when a signal comes in.

A library can use this to wakeup select or poll.
The previous fd or -1 is returned.

The fd must be non-blocking."""
    global _wakeup_fd, _wakeup_warn
    number = _int_arg(fd)
    if number < -2147483648 or number > 2147483647:
        raise OverflowError("Python int too large to convert to C int")
    if _loupthread.is_main() is False:
        raise ValueError("set_wakeup_fd only works in main thread of the main interpreter")
    if number != -1 and _NATIVE:
        _os.fstat(number)
        if _os.get_blocking(number):
            raise ValueError(f"the fd {number} must be in non-blocking mode")
    previous = _wakeup_fd
    _wakeup_fd = number
    _wakeup_warn = bool(warn_on_full_buffer)
    return previous


def alarm(seconds, /):
    """Arrange for SIGALRM to arrive after the given number of seconds."""
    value = _int_arg(seconds)
    if not _NATIVE:
        if value == 0:
            return 0
        raise NotImplementedError("alarm: loup-python cannot deliver SIGALRM under loup run")
    ints = _ccall("sgalarm", value & 0xFFFFFFFF)
    return ints[0]


def pause():
    """Wait until a signal arrives."""
    _need_native(what="pause")
    if _os.sig_wait(-1) is False:
        # No signal has a Python handler: only a signal that ends the
        # process (or a handler set meanwhile) ends the wait.
        _ccall("sgpause")
        _check_signals()
    return None


def _timeval(seconds) -> tuple:
    """
        A number of seconds as a struct timeval, rounded up to the next
        microsecond as CPython rounds it.

        :param seconds: An int or float.

        :returns: (seconds, microseconds).
        :raises: TypeError
    """
    if not isinstance(seconds, (int, float)):
        if hasattr(type(seconds), "__float__"):
            seconds = float(seconds)
        else:
            raise TypeError(f"must be real number, not {type(seconds).__name__}")
    if isinstance(seconds, int):
        result = (int(seconds), 0)
        return result
    micros = int(-((-seconds * 1e6) // 1))
    result = (micros // 1000000, micros % 1000000)
    return result


def setitimer(which, seconds, interval=0.0, /):
    """Sets given itimer (one of ITIMER_REAL, ITIMER_VIRTUAL or ITIMER_PROF).

The timer will fire after value seconds and after that every interval seconds.
The itimer can be cleared by setting seconds to zero.

Returns old values as a tuple: (delay, interval)."""
    kind = _int_arg(which)
    value_s, value_us = _timeval(seconds=seconds)
    interval_s, interval_us = _timeval(seconds=interval)
    if not _NATIVE:
        if value_s == 0 and value_us == 0:
            return (0.0, 0.0)
        raise NotImplementedError("setitimer: loup-python cannot deliver timer signals under loup run")
    code, ints, _ = _os.ccall("sgsetitimer", kind, value_s, value_us, interval_s, interval_us)
    if code != 0:
        raise ItimerError(code, _os.strerror(code))
    result = (ints[0] + ints[1] / 1000000.0, ints[2] + ints[3] / 1000000.0)
    return result


def getitimer(which, /):
    """Returns current value of given itimer."""
    kind = _int_arg(which)
    if not _NATIVE:
        return (0.0, 0.0)
    code, ints, _ = _os.ccall("sggetitimer", kind)
    if code != 0:
        raise ItimerError(code, _os.strerror(code))
    result = (ints[0] + ints[1] / 1000000.0, ints[2] + ints[3] / 1000000.0)
    return result


def _sigset_bits(mask) -> int:
    """
        A set of signals as a sigset_t's bits (bit signum - 1), checked as
        CPython's sigset converter checks it.

        :param mask: An iterable of signal numbers.

        :returns: The bits.
        :raises: TypeError, ValueError
    """
    bits = 0
    for item in mask:
        number = _int_arg(item)
        if number < 1 or number >= NSIG:
            if number < -(1 << 63) or number >= (1 << 63):
                number = -1
            raise ValueError(f"signal number {number} out of range [1; {NSIG - 1}]")
        bits |= 1 << (number - 1)
    return bits


def _bits_set(bits: int) -> set:
    """
        The signal numbers of a sigset_t's bits.

        :param bits: The bits.

        :returns: The set.
    """
    result = {number for number in range(1, NSIG) if bits & (1 << (number - 1)) != 0}
    return result


def pthread_sigmask(how, mask, /):
    """Fetch and/or change the signal mask of the calling thread."""
    kind = _int_arg(how)
    bits = _sigset_bits(mask=mask)
    if not _NATIVE:
        if kind not in (SIG_BLOCK, SIG_UNBLOCK, SIG_SETMASK):
            raise OSError(22, "Invalid argument")
        return set()
    old = _os.sig_mask(kind, bits)
    result = _bits_set(bits=old)
    return result


def pthread_kill(thread_id, signalnum, /):
    """Send a signal to a thread."""
    import _thread
    number = _int_arg(signalnum)
    if thread_id != _thread.get_ident():
        raise ProcessLookupError(3, "No such process")
    if number == 0:
        return None
    if number < 0 or number >= NSIG:
        raise OSError(22, "Invalid argument")
    if _NATIVE:
        _os.kill(_os.ids()[0], number, False)
        _check_signals()
        return None
    raise_signal(number)
    return None


def sigpending():
    """Examine pending signals.

Returns a set of signal numbers that are pending for delivery to
the calling thread."""
    if not _NATIVE:
        return set()
    ints = _ccall("sgpending")
    result = _bits_set(bits=ints[0])
    return result


def sigwait(sigset, /):
    """Wait for a signal.

Suspend execution of the calling thread until the delivery of one of the
signals specified in the signal set sigset.  The function accepts the signal
and removes it from the pending list of signals.  Returns the signal number."""
    bits = _sigset_bits(mask=sigset)
    _need_native(what="sigwait")
    while True:
        code, ints, _ = _os.ccall("sgwait", bits)
        if code == _EINTR:
            _check_signals()
            continue
        if code != 0:
            raise OSError(code, _os.strerror(code))
        return ints[0]
