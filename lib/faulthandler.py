"""faulthandler module."""

# faulthandler for loup-python: CPython's Modules/faulthandler.c in
# Python. Tracebacks are written in CPython's format, from the frames the
# interpreter keeps for each thread (_loupmon.thread_frames). The
# differences:
#
# - enable() installs no handler for fatal signals (SIGSEGV, SIGFPE,
#   SIGABRT, SIGBUS, SIGILL): Loup cannot make a C function to install,
#   and interpreter code cannot run while one is delivered. A real fatal
#   signal kills the process as without faulthandler. The _sigsegv(),
#   _sigabrt(), _sigfpe() and _stack_overflow() helpers write the report
#   enable() asked for, then die by their signal.
# - There is no C stack to dump: dump_c_stack() writes CPython's
#   "<cannot get C stack on this system>".
# - register() installs a Python signal handler (signal.signal), so the
#   traceback is written when the interpreter next checks for signals,
#   and signal.getsignal() shows it.
# - dump_traceback_later() runs its watchdog as an interpreter thread,
#   left out of the dumps.
# - The frames of loup-python's own modules that stand in for CPython's C
#   modules (<lib>/_thread.py, <lib>/posix.py, ...) are left out, as
#   CPython's C functions have none.

import sys
import os
import _loup
import _loupmon
import _thread

# Calls of these functions report as calls of C functions.
_loupmon.hide(__file__)

_MAX_STRING_LENGTH = 500
_MAX_FRAME_DEPTH = 100
_DEFAULT_MAX_THREADS = 100
_NSIG = 32
_SIGILL = 4
_SIGABRT = 6
_SIGFPE = 8
_SIGBUS = 10
_SIGSEGV = 11
_FATAL_SIGNALS = {
    _SIGBUS: "Bus error",
    _SIGILL: "Illegal instruction",
    _SIGFPE: "Floating-point exception",
    _SIGABRT: "Aborted",
    _SIGSEGV: "Segmentation fault",
}
_C_STACK = "Current thread's C stack trace (most recent call first):\n  <cannot get C stack on this system>\n"
# The frames of the code that writes a traceback, left out of it.
_OWN_FILES = (__file__, "<lib>/_signal.py")
# CPython's module names (sys.stdlib_module_names may be changed later).
_CPYTHON_MODULES = frozenset(sys.stdlib_module_names)
# File name -> whether it is loup-python's stand-in for a C module.
_stand_ins = {}


class _FatalState:
    """
        What enable() set up.
    """

    def __init__(self) -> None:
        self.enabled = False
        self.fd = 2
        self.file = None
        self.all_threads = True
        self.c_stack = True
        self.max_threads = _DEFAULT_MAX_THREADS
        return


class _Watchdog:
    """
        dump_traceback_later()'s thread: cancel is held until
        cancel_dump_traceback_later(); running until the thread ends.
    """

    def __init__(self) -> None:
        self.cancel = None
        self.running = None
        self.ident = 0
        return


class _UserSignal:
    """
        What register() set up for one signal.
    """

    def __init__(self, fd: int, file: object, all_threads: bool, chain: bool, max_threads: int,
                 previous: object) -> None:
        self.fd = fd
        self.file = file
        self.all_threads = all_threads
        self.chain = chain
        self.max_threads = max_threads
        self.previous = previous
        return


_fatal = _FatalState()
_watchdog = _Watchdog()
_user_signals = {}


# ------------------------------------------------------------------ output

def _get_fileno(file: object) -> tuple:
    """
        The file descriptor to write to (faulthandler_get_fileno): sys.stderr
        for None, an int as is, else file.fileno() (after file.flush()).

        :param file: The file argument.

        :returns: (fd, the file object to keep alive, or None).
        :raises: RuntimeError, ValueError
    """
    if file is None:
        if not hasattr(sys, "stderr"):
            raise RuntimeError("lost sys.stderr")
        file = sys.stderr
        if file is None:
            raise RuntimeError("sys.stderr is None")
    elif isinstance(file, int):
        if isinstance(file, bool):
            import warnings
            warnings.warn("bool is used as a file descriptor", RuntimeWarning, stacklevel=3)
        fd = int(file)
        if fd < 0:
            raise ValueError("file is not a valid file descriptor")
        result = (fd, None)
        return result
    fd = file.fileno()
    if not isinstance(fd, int):
        raise RuntimeError("file.fileno() is not a valid file descriptor")
    if fd < 0:
        raise ValueError("file is not a valid file descriptor")
    try:
        file.flush()
    except Exception:
        pass
    result = (fd, file)
    return result


def _write(fd: int, text: str) -> None:
    """
        Writes text to fd, as ASCII with backslash escapes.

        :param fd: The file descriptor.
        :param text: The text.
    """
    data = text.encode("ascii", "backslashreplace")
    while len(data) > 0:
        try:
            count = os.write(fd, data)
        except OSError:
            return
        data = data[count:]
    return


def _ascii(text: str) -> str:
    """
        A name or file name as _Py_DumpASCII writes it: at most 500
        characters, then "...".

        :param text: The text.

        :returns: The text to write.
    """
    if len(text) > _MAX_STRING_LENGTH:
        result = text[:_MAX_STRING_LENGTH] + "..."
        return result
    return text


def _is_stand_in(file: str) -> bool:
    """
        Whether file is one of loup-python's own modules that stands in for
        a C module of CPython: "<lib>/name.py" when CPython's library has
        no such file.

        :param file: A frame's file name.

        :returns: Whether it is.
    """
    if not file.startswith("<lib>/"):
        return False
    known = _stand_ins.get(file)
    if known is not None:
        return known
    path = os.path.join(_loup.stdlib_dir(), file[len("<lib>/"):])
    result = not os.path.exists(path)
    _stand_ins[file] = result
    return result


def _own_frames_dropped(frames: list) -> list:
    """
        A thread's frames without those of the code writing the traceback
        and those of the modules that stand in for C modules.

        :param frames: (file, line, name) tuples, innermost first.

        :returns: The frames left.
    """
    index = 0
    while index < len(frames) and frames[index][0] in _OWN_FILES:
        index += 1
    result = [frame for frame in frames[index:] if not _is_stand_in(file=frame[0])]
    return result


def _frames_text(frames: list) -> str:
    """
        A thread's frames as dump_traceback writes them.

        :param frames: (file, line, name) tuples, innermost first.

        :returns: The lines.
    """
    frames = _own_frames_dropped(frames=frames)
    if len(frames) == 0:
        return "  <no Python frame>\n"
    lines = []
    for file, line, name in frames[:_MAX_FRAME_DEPTH]:
        shown_line = str(line) if line >= 0 else "???"
        lines.append(f'  File "{_ascii(text=file)}", line {shown_line} in {_ascii(text=name)}\n')
    result = "".join(lines)
    return result


def _thread_name(ident: int) -> str:
    """
        The name a thread started by threading has (the main thread has
        none, as its OS-level name is not set).

        :param ident: The thread's identifier.

        :returns: " [name]", or "".
    """
    threading = sys.modules.get("threading")
    if threading is None:
        return ""
    try:
        thread = threading._active.get(ident)
        if thread is None or thread is threading.main_thread():
            return ""
        name = thread.name
    except Exception:
        return ""
    if not isinstance(name, str) or name == "":
        return ""
    result = f" [{name}]"
    return result


def _current_stack() -> str:
    """
        The running thread's traceback under "Stack (most recent call
        first):".

        :returns: The text.
    """
    me = _thread.get_ident()
    frames = []
    for ident, _is_current, thread_frames in _loupmon.thread_frames():
        if ident == me:
            frames = thread_frames
    result = "Stack (most recent call first):\n" + _frames_text(frames=frames)
    return result


def _all_threads(max_threads: int, mark_current: bool) -> str:
    """
        Every thread's traceback, the most recently started first
        (_Py_DumpTracebackThreads); the watchdog's is left out.

        :param max_threads: How many threads at most ("..." after them).
        :param mark_current: Whether the running thread is "Current thread".

        :returns: The text.
    """
    threads = list(_loupmon.thread_frames())
    threads.reverse()
    parts = []
    count = 0
    for ident, is_current, frames in threads:
        if ident == _watchdog.ident:
            continue
        if count != 0:
            parts.append("\n")
        if count >= max_threads:
            parts.append("...\n")
            break
        kind = "Current thread" if is_current and mark_current else "Thread"
        parts.append(f"{kind} 0x{ident:016x}{_thread_name(ident=ident)} (most recent call first):\n")
        parts.append(_frames_text(frames=frames))
        count += 1
    result = "".join(parts)
    return result


def _check_max_threads(max_threads: object) -> int:
    """
        The max_threads argument.

        :param max_threads: The argument.

        :returns: The number.
        :raises: TypeError
    """
    if not isinstance(max_threads, int):
        msg = f"'{type(max_threads).__name__}' object cannot be interpreted as an integer"
        raise TypeError(msg)
    result = int(max_threads)
    return result


# ------------------------------------------------------- dump_traceback()

def dump_traceback(file: object = None, all_threads: bool = True, *, max_threads: int = 100) -> None:
    """Dump the traceback of the current thread into file.

Dump the traceback of all threads if all_threads is true. max_threads
caps the number of threads dumped."""
    max_threads = _check_max_threads(max_threads=max_threads)
    fd, _file = _get_fileno(file=file)
    if all_threads:
        text = _all_threads(max_threads=max_threads, mark_current=True)
    else:
        text = _current_stack()
    _write(fd=fd, text=text)
    return None


def dump_c_stack(file: object = None) -> None:
    """Dump the C stack of the current thread."""
    fd, _file = _get_fileno(file=file)
    _write(fd=fd, text=_C_STACK)
    return None


# ---------------------------------------------------- enable() / disable()

def enable(file: object = None, all_threads: bool = True, c_stack: bool = True, *,
           max_threads: int = 100) -> None:
    """Enable the fault handler."""
    max_threads = _check_max_threads(max_threads=max_threads)
    fd, file_object = _get_fileno(file=file)
    _fatal.fd = fd
    _fatal.file = file_object
    _fatal.all_threads = bool(all_threads)
    _fatal.c_stack = bool(c_stack)
    _fatal.max_threads = max_threads
    _fatal.enabled = True
    return None


def disable() -> bool:
    """Disable the fault handler."""
    was_enabled = _fatal.enabled
    _fatal.enabled = False
    _fatal.file = None
    return was_enabled


def is_enabled() -> bool:
    """Check if the handler is enabled."""
    result = _fatal.enabled
    return result


def _extension_modules() -> str:
    """
        The "Extension modules:" line of a fatal error: the imported modules
        that are C modules in CPython (loup-python's native ones and its
        stand-ins), but not those of sys.stdlib_module_names.

        :returns: The text ("" for none).
    """
    try:
        stdlib = sys.stdlib_module_names
    except AttributeError:
        stdlib = frozenset()
    names = []
    for name, module in list(sys.modules.items()):
        if name.partition(".")[0] not in _CPYTHON_MODULES:
            continue
        spec = getattr(module, "__spec__", None)
        origin = getattr(spec, "origin", None)
        native = origin == "built-in" or (isinstance(origin, str) and _is_stand_in(file=origin))
        if not native:
            continue
        if name in stdlib or name.partition(".")[0] in stdlib:
            continue
        names.append(name)
    if len(names) == 0:
        return ""
    result = f"\nExtension modules: {', '.join(names)} (total: {len(names)})\n"
    return result


def _fatal_report(title: str, fd: int, all_threads: bool, c_stack: bool, max_threads: int,
                  know_current: bool) -> None:
    """
        Writes the report of a fatal error (faulthandler_fatal_error).

        :param title: What happened ("Segmentation fault", ...).
        :param fd: Where to write it.
        :param all_threads: Whether every thread's traceback is written.
        :param c_stack: Whether the C stack is written.
        :param max_threads: How many threads at most.
        :param know_current: Whether the running thread is marked current.
    """
    parts = [f"Fatal Python error: {title}\n\n"]
    if all_threads:
        parts.append(_all_threads(max_threads=max_threads, mark_current=know_current))
    else:
        parts.append(_current_stack())
    if c_stack:
        parts.append("\n" + _C_STACK)
    parts.append(_extension_modules())
    _write(fd=fd, text="".join(parts))
    return


def _die(signum: int) -> None:
    """
        Ends the process by signal signum, with its default action.

        :param signum: The signal.
    """
    import signal
    try:
        signal.signal(signum, signal.SIG_DFL)
    except (OSError, ValueError):
        pass
    if signum == _SIGABRT:
        os.abort()
    os.kill(os.getpid(), signum)
    os._exit(128 + signum)
    return


def _fatal_signal(signum: int) -> None:
    """
        What a fatal signal does: the report enable() asked for, then the
        signal's default action.

        :param signum: The signal.
    """
    if _fatal.enabled:
        _fatal.enabled = False
        _fatal_report(title=_FATAL_SIGNALS[signum], fd=_fatal.fd, all_threads=_fatal.all_threads,
                      c_stack=_fatal.c_stack, max_threads=_fatal.max_threads, know_current=True)
    _die(signum=signum)
    return


def _sigsegv(release_gil: bool = False, /) -> None:
    """Raise a SIGSEGV signal."""
    _fatal_signal(signum=_SIGSEGV)
    return None


def _sigabrt() -> None:
    """Raise a SIGABRT signal."""
    _fatal_signal(signum=_SIGABRT)
    return None


def _sigfpe() -> None:
    """Raise a SIGFPE signal."""
    _fatal_signal(signum=_SIGFPE)
    return None


def _stack_overflow() -> None:
    """Recursive call to raise a stack overflow."""
    _fatal_signal(signum=_SIGSEGV)
    return None


def _fatal_error_c_thread() -> None:
    """Call Py_FatalError() in a new C thread."""
    title = "faulthandler_fatal_error_thread: in new thread\nPython runtime state: initialized"
    _fatal_report(title=title, fd=2, all_threads=True, c_stack=True, max_threads=_DEFAULT_MAX_THREADS,
                  know_current=False)
    _die(signum=_SIGABRT)
    return None


# ------------------------------------------------- dump_traceback_later()

def _timeout_us(timeout: object) -> int:
    """
        dump_traceback_later()'s timeout in microseconds, rounded up.

        :param timeout: The timeout in seconds.

        :returns: The microseconds.
        :raises: TypeError, ValueError, OverflowError
    """
    if isinstance(timeout, float):
        if timeout != timeout:
            raise ValueError("Invalid value NaN (not a number)")
        if abs(timeout) * 1e9 >= 9.223372036854776e18:
            raise OverflowError("timestamp out of range for C PyTime_t")
        nanoseconds = int(timeout * 1e9)
        if nanoseconds < timeout * 1e9:
            nanoseconds += 1
    else:
        index = getattr(type(timeout), "__index__", None)
        if index is None:
            msg = f"'{type(timeout).__name__}' object cannot be interpreted as an integer or float"
            raise TypeError(msg)
        nanoseconds = index(timeout) * 1000000000
        if abs(nanoseconds) >= 2 ** 63:
            raise OverflowError("timestamp out of range for C PyTime_t")
    microseconds = -((-nanoseconds) // 1000)
    if microseconds <= 0:
        raise ValueError("timeout must be greater than 0")
    return microseconds


def _format_timeout(microseconds: int) -> str:
    """
        The header of a timeout's dump (format_timeout).

        :param microseconds: The timeout.

        :returns: "Timeout (H:MM:SS[.ffffff])!\\n".
    """
    seconds, fraction = divmod(microseconds, 1000000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    if fraction != 0:
        result = f"Timeout ({hours}:{minutes:02d}:{seconds:02d}.{fraction:06d})!\n"
        return result
    result = f"Timeout ({hours}:{minutes:02d}:{seconds:02d})!\n"
    return result


def _watch(cancel: object, running: object, seconds: float, repeat: bool, fd: int, header: str,
           exit: bool, max_threads: int, file: object) -> None:
    """
        The watchdog thread: every timeout (once unless repeat), every
        thread's traceback, until cancelled.

        :param cancel: The lock held until cancelled.
        :param running: The lock released when the thread ends.
        :param seconds: The timeout.
        :param repeat: Whether to go on after the first dump.
        :param fd: Where to write.
        :param header: The "Timeout (...)!" line.
        :param exit: Whether to end the process after the dump.
        :param max_threads: How many threads at most.
        :param file: The file object kept alive meanwhile.
    """
    try:
        while True:
            if cancel.acquire(True, seconds):
                cancel.release()
                break
            text = header + _all_threads(max_threads=max_threads, mark_current=False)
            _write(fd=fd, text=text)
            if exit:
                os._exit(1)
            if not repeat:
                break
    finally:
        running.release()
    return


def dump_traceback_later(timeout: object, repeat: bool = False, file: object = None, exit: bool = False, *,
                         max_threads: int = 100) -> None:
    """Dump the traceback of all threads in timeout seconds.

If repeat is true, the tracebacks of all threads are dumped every
timeout seconds.  If exit is true, call _exit(1) which is not safe.
max_threads caps the number of threads dumped."""
    microseconds = _timeout_us(timeout=timeout)
    max_threads = _check_max_threads(max_threads=max_threads)
    fd, file_object = _get_fileno(file=file)
    cancel_dump_traceback_later()
    header = _format_timeout(microseconds=microseconds)
    cancel = _thread.allocate_lock()
    running = _thread.allocate_lock()
    cancel.acquire()
    running.acquire()
    _watchdog.cancel = cancel
    _watchdog.running = running
    args = (cancel, running, microseconds / 1e6, bool(repeat), fd, header, bool(exit), max_threads, file_object)
    _watchdog.ident = _thread.start_new_thread(_watch, args)
    return None


def cancel_dump_traceback_later() -> None:
    """Cancel the previous call to dump_traceback_later()."""
    cancel = _watchdog.cancel
    if cancel is None:
        return None
    running = _watchdog.running
    _watchdog.cancel = None
    _watchdog.running = None
    cancel.release()
    running.acquire()
    running.release()
    _watchdog.ident = 0
    return None


# ---------------------------------------------------- register() / ...

def _check_signum(signum: object) -> int:
    """
        A signal register() and unregister() accept.

        :param signum: The signal number.

        :returns: The number.
        :raises: TypeError, ValueError, RuntimeError
    """
    if not isinstance(signum, int):
        msg = f"'{type(signum).__name__}' object cannot be interpreted as an integer"
        raise TypeError(msg)
    number = int(signum)
    if number in _FATAL_SIGNALS:
        msg = f"signal {number} cannot be registered, use enable() instead"
        raise RuntimeError(msg)
    if number < 1 or number >= _NSIG:
        raise ValueError("signal number out of range")
    return number


def _user_handler(signum: int, frame: object) -> None:
    """
        The handler register() installs: the traceback, then the previous
        handler when chained.

        :param signum: The signal.
        :param frame: The interrupted frame.
    """
    user = _user_signals.get(signum)
    if user is None:
        return
    if user.all_threads:
        text = _all_threads(max_threads=user.max_threads, mark_current=True)
    else:
        text = _current_stack()
    _write(fd=user.fd, text=text)
    if not user.chain:
        return
    previous = user.previous
    if callable(previous):
        previous(signum, frame)
        return
    import signal
    if previous == signal.SIG_DFL:
        signal.signal(signum, signal.SIG_DFL)
        try:
            os.kill(os.getpid(), signum)
        finally:
            signal.signal(signum, _user_handler)
    return


def register(signum: int, file: object = None, all_threads: bool = True, chain: bool = False, *,
             max_threads: int = 100) -> None:
    """Register a handler for the signal 'signum'.

Dump the traceback of the current thread, or of all threads if
all_threads is True, into file. max_threads caps the number of threads
dumped."""
    number = _check_signum(signum=signum)
    max_threads = _check_max_threads(max_threads=max_threads)
    fd, file_object = _get_fileno(file=file)
    import signal
    previous = _user_signals[number].previous if number in _user_signals else None
    old = signal.signal(number, _user_handler)
    if number not in _user_signals:
        previous = old
    _user_signals[number] = _UserSignal(fd=fd, file=file_object, all_threads=bool(all_threads),
                                        chain=bool(chain), max_threads=max_threads, previous=previous)
    return None


def unregister(signum: int, /) -> bool:
    """Unregister the handler of the signal 'signum' registered by register()."""
    number = _check_signum(signum=signum)
    user = _user_signals.pop(number, None)
    if user is None:
        return False
    import signal
    previous = user.previous
    if previous is None:
        previous = signal.SIG_DFL
    signal.signal(number, previous)
    return True
