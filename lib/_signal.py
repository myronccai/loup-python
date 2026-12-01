"""
    loup-python's version of CPython's C module _signal
    (Modules/signalmodule.c), which CPython's signal module is built on.

    loup-python cannot install C signal handlers (C cannot call back into
    Loup code), so this module keeps the table of handlers Python code sets
    and runs a handler only when the program raises its signal itself
    (raise_signal, pthread_kill to the main thread). The default SIGINT
    handler raises KeyboardInterrupt. Signals from outside the process get
    the operating system's default action: Ctrl-C ends the program without a
    KeyboardInterrupt. Calls that would wait for a signal (pause, sigwait) or
    set a timer that delivers one (alarm, setitimer) raise
    NotImplementedError.

    The constants are Darwin's, or Linux's elsewhere.
"""

import sys
import _os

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


class ItimerError(OSError):
    pass


ItimerError.__module__ = "signal"


def default_int_handler(signalnum, frame, /):
    """The default handler for SIGINT installed by Python.

It raises KeyboardInterrupt."""
    raise KeyboardInterrupt


from _loup import builtin_function as _builtin_function

default_int_handler = _builtin_function(default_int_handler, "_signal.default_int_handler")

# The handlers, as CPython starts: SIGINT raises KeyboardInterrupt, and
# SIGPIPE and SIGXFSZ are ignored.
_handlers = {number: SIG_DFL for number in range(1, NSIG)}
_handlers[_NUMBERS["SIGINT"]] = default_int_handler
_handlers[_NUMBERS["SIGPIPE"]] = SIG_IGN
_handlers[_NUMBERS["SIGXFSZ"]] = SIG_IGN

# The signals whose default action does nothing.
_IGNORED_BY_DEFAULT = {_NUMBERS[name] for name in ("SIGCHLD", "SIGURG", "SIGWINCH", "SIGCONT")
                       if name in _NUMBERS}
if "SIGINFO" in _NUMBERS:
    _IGNORED_BY_DEFAULT.add(_NUMBERS["SIGINFO"])

_wakeup_fd = -1


def _signal_number(signalnum):
    """
        A signal number argument, checked as CPython checks it.

        :param signalnum: The argument.

        :returns: The number.
        :raises: TypeError, ValueError
    """
    if not hasattr(signalnum, "__index__"):
        raise TypeError(f"'{type(signalnum).__name__}' object cannot be interpreted as an integer")
    number = signalnum.__index__()
    if number < 1 or number >= NSIG:
        raise ValueError("signal number out of range")
    return number


def signal(signalnum, handler, /):
    """Set the action for the given signal.

The action can be SIG_DFL, SIG_IGN, or a callable Python object.
The previous action is returned.  See getsignal() for possible return values.

*** IMPORTANT NOTICE ***
A signal handler function is called with two arguments:
the first is the signal number, the second is the interrupted stack frame."""
    number = _signal_number(signalnum)
    if not callable(handler) and handler not in (SIG_DFL, SIG_IGN):
        raise TypeError("signal handler must be signal.SIG_IGN, signal.SIG_DFL, or a callable object")
    if number in (_NUMBERS["SIGKILL"], _NUMBERS["SIGSTOP"]):
        raise OSError(22, "Invalid argument")
    previous = _handlers[number]
    _handlers[number] = handler
    if handler in (SIG_DFL, SIG_IGN) and _os.native():
        # SIG_DFL and SIG_IGN reach the C library; a Python handler cannot.
        _os.set_signal(number, handler == SIG_IGN)
    return previous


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
    handler = _handlers[number]
    if callable(handler):
        handler(number, sys._getframe(1))
        return None
    if handler == SIG_IGN or number in _IGNORED_BY_DEFAULT:
        return None
    if _os.native():
        # The default action, from the C library.
        _os.kill(_os.ids()[0], number, False)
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


def siginterrupt(signalnum, flag, /):
    """Change system call restart behaviour.

If flag is False, system calls will be restarted when interrupted by
signal sig, else system calls will be interrupted."""
    _signal_number(signalnum)
    return None


def set_wakeup_fd(fd, /, *, warn_on_full_buffer=True):
    """Sets the fd to be written to (with the signal number) when a signal comes in.

A library can use this to wakeup select or poll.
The previous fd or -1 is returned.

The fd must be non-blocking."""
    global _wakeup_fd
    previous = _wakeup_fd
    _wakeup_fd = fd.__index__()
    return previous


def alarm(seconds, /):
    """Arrange for SIGALRM to arrive after the given number of seconds."""
    if seconds.__index__() == 0:
        return 0
    raise NotImplementedError("alarm: loup-python cannot deliver SIGALRM")


def pause():
    """Wait until a signal arrives."""
    raise NotImplementedError("pause: loup-python cannot wait for a signal")


def setitimer(which, seconds, interval=0.0, /):
    """Sets given itimer (one of ITIMER_REAL, ITIMER_VIRTUAL or ITIMER_PROF).

The timer will fire after value seconds and after that every interval seconds.
The itimer can be cleared by setting seconds to zero.

Returns old values as a tuple: (delay, interval)."""
    if seconds == 0:
        return (0.0, 0.0)
    raise NotImplementedError("setitimer: loup-python cannot deliver timer signals")


def getitimer(which, /):
    """Returns current value of given itimer."""
    return (0.0, 0.0)


def pthread_sigmask(how, mask, /):
    """Fetch and/or change the signal mask of the calling thread."""
    if how not in (SIG_BLOCK, SIG_UNBLOCK, SIG_SETMASK):
        raise OSError(22, "Invalid argument")
    return set()


def pthread_kill(thread_id, signalnum, /):
    """Send a signal to a thread."""
    import _thread
    if thread_id != _thread.get_ident():
        raise ProcessLookupError(3, "No such process")
    if signalnum.__index__() == 0:
        return None
    raise_signal(signalnum)
    return None


def sigpending():
    """Examine pending signals.

Returns a set of signal numbers that are pending for delivery to
the calling thread."""
    return set()


def sigwait(sigset, /):
    """Wait for a signal."""
    raise NotImplementedError("sigwait: loup-python cannot wait for a signal")
