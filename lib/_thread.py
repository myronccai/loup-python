"""
    loup-python's version of CPython's C module _thread
    (Modules/_threadmodule.c): threads, locks and thread-local data. The
    interpreter's native module _loupthread (src/threads.loup) does the
    work: each thread is an OS thread, and a global interpreter lock (the
    GIL, src/gil.loup) lets one run Python code at a time, as in CPython's
    default build.

    Under `loup run`, which cannot make the C calls threads need, no thread
    starts (RuntimeError), and acquiring with no timeout a lock that is
    already held raises RuntimeError where it would block forever.
"""

import sys
import _loupthread
from _loup import builtin_function as _builtin_function

error = RuntimeError
TIMEOUT_MAX = 9223372036.0
_NAME_MAXLEN = 63

# The smallest stack threading.stack_size() accepts (THREAD_STACK_MIN of
# CPython on macOS).
_STACK_MIN = 53248
# The largest timeout a C PyTime_t holds, in seconds.
_PYTIME_MAX = 9223372036.854775807

# The stack size new threads get (0: the default, 16 MiB).
_stack_size = 0
# Handles of the threads that are not daemons, which _shutdown() joins.
_shutdown_handles = []

get_ident = _builtin_function(_loupthread.get_ident, "_thread.get_ident")
_acquire = _loupthread.acquire
_release = _loupthread.release
_racquire = _loupthread.racquire
_rrelease = _loupthread.rrelease
_local_enter = _loupthread.local_enter


def get_native_id() -> int:
    """
        The current thread's native identifier (its system thread id).

        :returns: The identifier.
    """
    result = _loupthread.native_id()
    return result


def _get_main_thread_ident() -> int:
    """
        The main thread's identifier.

        :returns: The identifier.
    """
    result = _loupthread.main_ident()
    return result


def _is_main_interpreter() -> bool:
    """
        Whether this is the main interpreter.

        :returns: True (loup-python has one interpreter).
    """
    return True


def daemon_threads_allowed() -> bool:
    """
        Whether daemon threads are allowed.

        :returns: True.
    """
    return True


def _count() -> int:
    """
        The number of threads started by this module that are still alive.

        :returns: The number.
    """
    result = _loupthread.count()
    return result


def _as_index(value: object) -> int:
    """
        An integer argument, as operator.index() gives it.

        :param value: The argument.

        :returns: The integer.
        :raises: TypeError
    """
    if isinstance(value, int):
        result = int(value)
        return result
    method = getattr(type(value), "__index__", None)
    if method is None:
        msg = f"'{type(value).__name__}' object cannot be interpreted as an integer"
        raise TypeError(msg)
    result = method(value)
    return result


def stack_size(size: int = 0) -> int:
    """
        The stack size new threads get, and optionally a new one.

        :param size: The new size in bytes (0: the default), at least 53248.

        :returns: The previous size (0 for the default).
        :raises: ValueError, TypeError
    """
    global _stack_size
    new = _as_index(value=size)
    old = _stack_size
    if new == 0:
        _stack_size = 0
        return old
    if new < _STACK_MIN:
        msg = f"size must be at least {_STACK_MIN} bytes"
        raise ValueError(msg)
    if _loupthread.stack_ok(new) is False:
        msg = f"size not valid: {new} bytes"
        raise ValueError(msg)
    _stack_size = new
    return old


def _thread_context() -> object:
    """
        The contextvars context a new thread starts with: an empty one
        (threading.Thread runs its target in a context of its own).

        :returns: The context.
    """
    import _contextvars
    result = _contextvars.Context()
    return result


# Files whose frames a thread's traceback leaves out: CPython runs their
# code in C.
_HIDDEN_FILES = ("<lib>/_thread.py", "<lib>/_contextvars.py")


def _visible_tb(tb: object) -> object:
    """
        A traceback without the entries of the frames that CPython runs in
        C (_HIDDEN_FILES).

        :param tb: The first entry, or None.

        :returns: The first entry kept (tb itself when none is left out),
            or None.
    """
    import types
    entries = []
    kept = []
    while tb is not None:
        entries.append(tb)
        if tb.tb_frame.f_code.co_filename not in _HIDDEN_FILES:
            kept.append(tb)
        tb = tb.tb_next
    if len(kept) == len(entries):
        result = entries[0] if len(entries) > 0 else None
        return result
    result = None
    for entry in reversed(kept):
        result = types.TracebackType(result, entry.tb_frame, entry.tb_lasti, entry.tb_lineno)
    return result


def _display(exc: BaseException, stream: object) -> None:
    """
        Prints an exception and its traceback to stream, as an uncaught
        one is printed (CPython's _PyErr_Display).

        :param exc: The exception.
        :param stream: Where to print it.
    """
    import traceback
    original = exc.__traceback__
    exc.__traceback__ = _visible_tb(tb=original)
    try:
        traceback._print_exception_bltin(exc, stream)
    finally:
        exc.__traceback__ = original
    return


def _report_unraisable(exc: BaseException, message: str) -> None:
    """
        Reports an exception that cannot be raised, as sys.unraisablehook
        does by default.

        :param exc: The exception.
        :param message: What was being done.
    """
    import _loup
    # CPython calls the function from C: no entry for the thread's own frame.
    exc.__traceback__ = _visible_tb(tb=exc.__traceback__)
    _loup.unraisable(exc, message)
    return


class _ThreadHandle:
    """
        A thread's handle, which threading.Thread joins and asks whether
        the thread is done. Its lock is held while the thread runs; the
        interpreter releases it, and sets _done, when the thread ends.
    """

    def __init__(self) -> None:
        self._ident = 0
        self._started = False
        self._done = False
        self._lock = lock()
        return

    @property
    def ident(self) -> int:
        return self._ident

    def is_done(self) -> bool:
        """
            Whether the thread has finished.

            :returns: True once it has.
        """
        result = self._done
        return result

    def _set_done(self) -> None:
        """
            Marks the thread finished (the main thread's, at exit).

            :raises: RuntimeError
        """
        if self._started is False:
            raise RuntimeError("thread not started")
        self._done = True
        if self._lock.locked() is True:
            self._lock.release()
        return

    def join(self, timeout: object = None) -> None:
        """
            Waits for the thread to finish.

            :param timeout: At most this many seconds (None: no limit).

            :raises: RuntimeError
        """
        if self._started is False:
            raise RuntimeError("thread not started")
        if self._done is True:
            return
        if self._ident == get_ident():
            raise RuntimeError("Cannot join current thread")
        if timeout is None:
            wait = -1
        else:
            seconds = float(timeout)
            if seconds != seconds:
                raise ValueError("Invalid value NaN (not a number)")
            if seconds > _PYTIME_MAX:
                raise OverflowError("timestamp out of range for C PyTime_t")
            wait = int(seconds * 1e9) if seconds > 0 else 0
        if _acquire(self._lock, True, wait) is True:
            _release(self._lock)
        return

    def __repr__(self) -> str:
        result = f"<_thread._ThreadHandle object: ident={self._ident}>"
        return result


_ThreadHandle.__module__ = "_thread"


def _make_thread_handle(ident: int) -> _ThreadHandle:
    """
        The handle of a thread that is already running (the main thread,
        or a thread threading did not start).

        :param ident: Its identifier.

        :returns: The handle.
    """
    handle = _ThreadHandle()
    handle._ident = ident
    handle._started = True
    handle._lock.acquire()
    _loupthread.adopt(handle, ident)
    return handle


def _shutdown() -> None:
    """
        Waits for the threads that are not daemons to finish (at exit,
        from threading._shutdown).
    """
    me = get_ident()
    while True:
        pending = None
        for handle in list(_shutdown_handles):
            if handle._done is True:
                _shutdown_handles.remove(handle)
            elif handle._ident != me and pending is None:
                pending = handle
        if pending is None:
            break
        # An exception (a KeyboardInterrupt) goes to threading._shutdown's
        # caller, which reports it, as CPython 3.15 does.
        pending.join()
    return


def _start(boot: object, handle: _ThreadHandle, daemon: bool) -> None:
    """
        Starts a thread that calls boot().

        :param boot: What the thread runs.
        :param handle: Its handle.
        :param daemon: Whether exit leaves it running instead of joining it.

        :raises: RuntimeError
    """
    if handle._started is True:
        raise RuntimeError("thread already started")
    handle._lock.acquire()
    handle._started = True
    if daemon is False:
        _shutdown_handles.append(handle)
    try:
        _loupthread.start(boot, handle, daemon, _thread_context(), _stack_size)
    except BaseException:
        handle._started = False
        handle._lock.release()
        if daemon is False:
            _shutdown_handles.remove(handle)
        raise
    return


def start_joinable_thread(function: object, handle: object = None, daemon: bool = True) -> _ThreadHandle:
    """
        Starts a thread that calls function(), which can be joined.

        :param function: What the thread runs.
        :param handle: Its handle (a new one when None).
        :param daemon: Whether exit leaves it running instead of joining it.

        :returns: The handle.
        :raises: TypeError, RuntimeError
    """
    if callable(function) is False:
        raise TypeError("thread function must be callable")
    if handle is None:
        handle = _ThreadHandle()
    elif isinstance(handle, _ThreadHandle) is False:
        raise TypeError("'handle' must be a _ThreadHandle")
    _start(boot=function, handle=handle, daemon=bool(daemon))
    return handle


def _boot_new(function: object, args: tuple, kwargs: dict) -> object:
    """
        What a thread start_new_thread() starts runs: function(*args,
        **kwargs), reporting an exception it raises (except SystemExit) as
        unraisable.

        :param function: The function.
        :param args: Its positional arguments.
        :param kwargs: Its keyword arguments.

        :returns: The thread's callable.
    """

    def boot() -> None:
        try:
            function(*args, **kwargs)
        except SystemExit:
            pass
        except BaseException as exc:
            _report_unraisable(exc=exc, message=f"Exception ignored in thread started by {function!r}")
        return

    return boot


# start_new_thread()'s kwargs when none is given (an explicit None is an
# error, as in CPython).
_NO_KWARGS = object()


def start_new_thread(function: object, args: object, kwargs: object = _NO_KWARGS) -> int:
    """
        Starts a thread that calls function(*args, **kwargs).

        :param function: What the thread runs.
        :param args: A tuple of positional arguments.
        :param kwargs: A dict of keyword arguments.

        :returns: The new thread's identifier.
        :raises: TypeError, RuntimeError
    """
    if callable(function) is False:
        raise TypeError("first arg must be callable")
    if isinstance(args, tuple) is False:
        raise TypeError("2nd arg must be a tuple")
    if kwargs is _NO_KWARGS:
        kwargs = {}
    elif isinstance(kwargs, dict) is False:
        raise TypeError("optional 3rd arg must be a dictionary")
    handle = _ThreadHandle()
    boot = _boot_new(function=function, args=args, kwargs=kwargs)
    _start(boot=boot, handle=handle, daemon=True)
    result = handle._ident
    return result


start_new = start_new_thread


class _ExceptHookArgs(tuple):
    """
        The argument of threading.excepthook: exc_type, exc_value,
        exc_traceback and thread (a struct sequence in CPython).
    """

    n_fields = 4
    n_sequence_fields = 4
    n_unnamed_fields = 0

    def __new__(cls, args: tuple) -> "_ExceptHookArgs":
        values = tuple(args)
        if len(values) != 4:
            msg = f"_thread._ExceptHookArgs() takes a 4-sequence ({len(values)}-sequence given)"
            raise TypeError(msg)
        result = tuple.__new__(cls, values)
        return result

    @property
    def exc_type(self) -> object:
        return self[0]

    @property
    def exc_value(self) -> object:
        return self[1]

    @property
    def exc_traceback(self) -> object:
        return self[2]

    @property
    def thread(self) -> object:
        return self[3]

    def __repr__(self) -> str:
        text = (f"_thread._ExceptHookArgs(exc_type={self[0]!r}, exc_value={self[1]!r}, "
                f"exc_traceback={self[2]!r}, thread={self[3]!r})")
        return text


_ExceptHookArgs.__module__ = "_thread"


def _excepthook(args: _ExceptHookArgs) -> None:
    """
        Handle uncaught Thread.run() exception.
    """
    if args.exc_type is SystemExit:
        return
    stream = sys.stderr
    if stream is None:
        stream = getattr(args.thread, "_stderr", None)
        if stream is None:
            return
    if args.thread is not None:
        name = getattr(args.thread, "name", None)
    else:
        name = None
    if name is None:
        name = f"<thread {get_ident()}>"
    stream.write(f"Exception in thread {name}:\n")
    stream.flush()
    if isinstance(args.exc_value, BaseException):
        _display(exc=args.exc_value, stream=stream)
    else:
        stream.write(f"{args.exc_type.__name__}: {args.exc_value}\n")
    stream.flush()
    return


def set_name(name: str) -> None:
    """
        Names the current thread for the operating system, truncated to
        _NAME_MAXLEN bytes.

        :param name: The name.

        :raises: TypeError, OSError
    """
    if isinstance(name, str) is False:
        msg = f"set_name() argument 'name' must be str, not {type(name).__name__}"
        raise TypeError(msg)
    encoded = name.encode(sys.getfilesystemencoding(), "replace")
    cut = encoded.find(b"\0")
    if cut >= 0:
        encoded = encoded[:cut]
    if len(encoded) > _NAME_MAXLEN:
        encoded = encoded[:_NAME_MAXLEN]
    code = _loupthread.set_name(encoded)
    if code != 0:
        import os
        raise OSError(code, os.strerror(code))
    return


def _get_name() -> object:
    """
        The current thread's name for the operating system.

        :returns: The name (None when it cannot be read).
    """
    raw = _loupthread.get_name()
    if raw is None:
        return None
    # A name truncated to _NAME_MAXLEN bytes may end inside a UTF-8
    # sequence. CPython makes those bytes surrogates; loup-python text holds
    # none (its surrogateescape raises), so they become what chr() makes of
    # a lone surrogate.
    end = len(raw)
    while True:
        try:
            result = raw[:end].decode(sys.getfilesystemencoding(), "surrogateescape")
            break
        except UnicodeDecodeError:
            end -= 1
    for byte in raw[end:]:
        result += chr(0xDC00 + byte)
    return result


def exit() -> None:
    """
        Exits the current thread (SystemExit, as in CPython).

        :raises: SystemExit
    """
    raise SystemExit


exit_thread = exit


def interrupt_main(signum: int = 2) -> None:
    """
        Has the main thread handle signal signum as if it had been
        delivered (its Python handler runs; SIG_DFL and SIG_IGN do
        nothing). SIGINT's default handler raises KeyboardInterrupt.

        :param signum: The signal.

        :raises: ValueError
    """
    number = _as_index(value=signum)
    if number < 1 or number >= 32:
        raise ValueError("signal number out of range")
    # The main thread runs the handler through _signal: import it here,
    # where the stack is shallow, not there, where an import at the
    # recursion limit would raise RecursionError and lose the signal.
    import _signal
    _loupthread.interrupt_main(number)
    return


def _acquire_wait(blocking: object, timeout: object) -> int:
    """
        How long acquire(blocking, timeout) waits, checked as CPython's
        lock_acquire_parse_args() does.

        :param blocking: Whether to wait (its truth value).
        :param timeout: At most this many seconds (-1: no limit).

        :returns: Nanoseconds to wait: -1 for no limit, 0 for none.
        :raises: ValueError, OverflowError, TypeError
    """
    block = bool(blocking)
    if isinstance(timeout, (int, float)) is False:
        method = getattr(type(timeout), "__float__", None)
        if method is None:
            method = getattr(type(timeout), "__index__", None)
        if method is None:
            msg = f"must be real number, not {type(timeout).__name__}"
            raise TypeError(msg)
        timeout = method(timeout)
    seconds = float(timeout)
    if seconds != seconds:
        raise ValueError("Invalid value NaN (not a number)")
    if seconds > _PYTIME_MAX or seconds < -_PYTIME_MAX:
        raise OverflowError("timestamp out of range for C PyTime_t")
    unset = seconds == -1.0
    if block is False:
        if unset is False:
            raise ValueError("can't specify a timeout for a non-blocking call")
        return 0
    if unset is True:
        return -1
    if seconds < 0:
        raise ValueError("timeout value must be a non-negative number")
    if seconds > TIMEOUT_MAX:
        raise OverflowError("timeout value is too large")
    nanos = int(seconds * 1e9)
    if nanos < seconds * 1e9:
        nanos += 1
    return nanos


class lock:
    """
        A lock (CPython's _thread.lock): one thread at a time holds it, and
        any thread may release it.
    """

    def __init_subclass__(cls, **kwargs: object) -> None:
        raise TypeError("type '_thread.lock' is not an acceptable base type")

    def __init__(self, *args: object, **kwargs: object) -> None:
        if len(args) > 0:
            raise TypeError("lock() takes no positional arguments")
        if len(kwargs) > 0:
            raise TypeError("lock() takes no keyword arguments")
        _loupthread.lock_new(self, False)
        return

    def acquire(self, blocking: bool = True, timeout: float = -1) -> bool:
        """
            Acquires the lock, waiting for it unless blocking is false, at
            most timeout seconds when it is not -1.

            :returns: Whether it was acquired.
        """
        if blocking is True and timeout == -1:
            result = _acquire(self, True, -1)
            return result
        wait = _acquire_wait(blocking=blocking, timeout=timeout)
        result = _acquire(self, wait != 0, wait)
        return result

    acquire_lock = acquire

    def release(self) -> None:
        """
            Releases the lock.

            :raises: RuntimeError
        """
        _release(self)
        return

    release_lock = release

    def locked(self) -> bool:
        """
            Whether the lock is held.

            :returns: True when it is.
        """
        result = _loupthread.locked(self)
        return result

    locked_lock = locked

    def _at_fork_reinit(self) -> None:
        _loupthread.reinit(self)
        return

    def __enter__(self) -> bool:
        result = _acquire(self, True, -1)
        return result

    def __exit__(self, *exc_info: object) -> None:
        _release(self)
        return

    def __repr__(self) -> str:
        state = "locked" if _loupthread.locked(self) is True else "unlocked"
        result = f"<{state} _thread.lock object at {hex(id(self))}>"
        return result


lock.__module__ = "_thread"
LockType = lock


def allocate_lock() -> lock:
    """
        A new lock.

        :returns: The lock, unlocked.
    """
    result = lock()
    return result


allocate = allocate_lock


class RLock:
    """
        A reentrant lock: the thread that holds it may acquire it again,
        and must release it as many times.
    """

    def __init__(self, *args: object, **kwargs: object) -> None:
        if len(args) > 0:
            raise TypeError("RLock() takes no positional arguments")
        if len(kwargs) > 0:
            raise TypeError("RLock() takes no keyword arguments")
        _loupthread.lock_new(self, True)
        return

    def acquire(self, blocking: bool = True, timeout: float = -1) -> bool:
        """
            Acquires the lock, waiting for it unless blocking is false, at
            most timeout seconds when it is not -1.

            :returns: Whether it was acquired.
        """
        if blocking is True and timeout == -1:
            result = _racquire(self, True, -1)
            return result
        wait = _acquire_wait(blocking=blocking, timeout=timeout)
        result = _racquire(self, wait != 0, wait)
        return result

    def release(self) -> None:
        """
            Releases the lock once.

            :raises: RuntimeError
        """
        _rrelease(self)
        return

    def locked(self) -> bool:
        """
            Whether some thread holds the lock.

            :returns: True when one does.
        """
        result = _loupthread.locked(self)
        return result

    def _is_owned(self) -> bool:
        owner, count = _loupthread.rinfo(self)
        result = count > 0 and owner == get_ident()
        return result

    def _recursion_count(self) -> int:
        owner, count = _loupthread.rinfo(self)
        result = count if owner == get_ident() else 0
        return result

    def _release_save(self) -> tuple:
        result = _loupthread.release_save(self)
        return result

    def _acquire_restore(self, state: tuple) -> None:
        if isinstance(state, tuple) is False or len(state) != 2:
            msg = f"_acquire_restore() argument must be 2-item tuple, not {type(state).__name__}"
            raise TypeError(msg)
        count, owner = state
        _loupthread.acquire_restore(self, count, owner)
        return

    def _at_fork_reinit(self) -> None:
        _loupthread.reinit(self)
        return

    def __enter__(self) -> bool:
        result = _racquire(self, True, -1)
        return result

    def __exit__(self, *exc_info: object) -> None:
        _rrelease(self)
        return

    def __repr__(self) -> str:
        owner, count = _loupthread.rinfo(self)
        state = "locked" if _loupthread.locked(self) is True else "unlocked"
        cls = type(self)
        name = "_thread.RLock" if cls is RLock else cls.__qualname__
        result = f"<{state} {name} object owner={owner} count={count} at {hex(id(self))}>"
        return result


RLock.__module__ = "_thread"


class _local:
    """
        Thread-local data: each thread sees attributes of its own. A
        subclass's __init__ runs again, with the constructor's arguments,
        in each thread that uses the object.
    """

    def __new__(cls, *args: object, **kwargs: object) -> "_local":
        if len(args) > 0 or len(kwargs) > 0:
            if cls.__init__ is object.__init__:
                raise TypeError("Initialization arguments are not supported")
        self = object.__new__(cls)
        _loupthread.local_init(self, args, kwargs)
        return self

    def __getattribute__(self, name: str) -> object:
        _local_enter(self)
        result = object.__getattribute__(self, name)
        return result

    def __setattr__(self, name: str, value: object) -> None:
        if name == "__dict__":
            msg = f"'{type(self).__name__}' object attribute '__dict__' is read-only"
            raise AttributeError(msg)
        _local_enter(self)
        object.__setattr__(self, name, value)
        return

    def __delattr__(self, name: str) -> None:
        if name == "__dict__":
            msg = f"'{type(self).__name__}' object attribute '__dict__' is read-only"
            raise AttributeError(msg)
        _local_enter(self)
        object.__delattr__(self, name)
        return


_local.__module__ = "_thread"



# The module's names, as CPython's C module has them (dir() leaves out
# this version's helpers).
_NAMES = ("LockType", "RLock", "TIMEOUT_MAX", "_ExceptHookArgs", "_NAME_MAXLEN", "_ThreadHandle", "_count",
          "_excepthook", "_get_main_thread_ident", "_get_name", "_is_main_interpreter", "_local",
          "_make_thread_handle", "_shutdown", "allocate", "allocate_lock", "daemon_threads_allowed", "error",
          "exit", "exit_thread", "get_ident", "get_native_id", "interrupt_main", "lock", "set_name",
          "stack_size", "start_joinable_thread", "start_new", "start_new_thread")


# The module's functions are built-in functions in CPython: they do not
# bind as methods when a class holds them (lock_tests' locktype).
for _name in ("allocate_lock", "allocate", "get_native_id", "start_new_thread", "start_new",
              "start_joinable_thread", "interrupt_main", "exit", "exit_thread", "stack_size", "_count",
              "daemon_threads_allowed", "_get_main_thread_ident", "_is_main_interpreter",
              "_make_thread_handle", "_shutdown", "set_name", "_get_name", "_excepthook"):
    globals()[_name] = _builtin_function(globals()[_name], "_thread." + _name)
del _name


def __dir__() -> list:
    """
        The module's names, without the helpers of this version.

        :returns: The sorted names.
    """
    names = [name for name in globals() if name.startswith("__") and name != "__dir__"]
    names.extend(_NAMES)
    result = sorted(names)
    return result
