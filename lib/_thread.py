"""
    loup-python's version of CPython's C module _thread. loup-python runs
    one thread, so this module has the thread API with single-thread
    behaviour: locks and reentrant locks work, the current thread is the
    only thread, and starting another raises RuntimeError. Acquiring, with
    no timeout, a lock that is already held could never succeed, so it
    raises RuntimeError where CPython would block forever.
"""

import time

error = RuntimeError
TIMEOUT_MAX = 4294967.0

# The one thread's identifier.
_MAIN_IDENT = 1


def get_ident() -> int:
    """
        The current thread's identifier.

        :returns: The identifier (the same for the whole run).
    """
    return _MAIN_IDENT


def get_native_id() -> int:
    """
        The current thread's native identifier.

        :returns: The identifier.
    """
    return _MAIN_IDENT


def _get_main_thread_ident() -> int:
    """
        The main thread's identifier.

        :returns: The identifier.
    """
    return _MAIN_IDENT


def _is_main_interpreter() -> bool:
    """
        Whether this is the main interpreter.

        :returns: True.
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

        :returns: 0.
    """
    return 0


def stack_size(size: int = 0) -> int:
    """
        The thread stack size used for new threads.

        :param size: A new size (ignored: no thread is ever started).

        :returns: 0, the default.
    """
    return 0


def _no_threads(*args: object, **kwargs: object) -> None:
    """
        Starting a thread: loup-python has none.

        :raises: RuntimeError
    """
    raise RuntimeError("can't start new thread: loup-python runs a single thread")


start_new_thread = _no_threads
start_new = _no_threads
start_joinable_thread = _no_threads


class _ThreadHandle:
    """
        A thread's handle, which threading.Thread joins and asks whether
        the thread is done. Only the main thread's ever runs.
    """

    def __init__(self) -> None:
        self._ident = 0
        self._done = False
        return

    @property
    def ident(self) -> int:
        return self._ident

    def is_done(self) -> bool:
        return self._done

    def _set_done(self) -> None:
        self._done = True
        return

    def join(self, timeout: object = None) -> None:
        if self._done is False:
            raise RuntimeError("Cannot join current thread")
        return


_ThreadHandle.__module__ = "_thread"


def _make_thread_handle(ident: int) -> _ThreadHandle:
    """
        The handle of a thread that is already running (the main thread).

        :param ident: Its identifier.

        :returns: The handle.
    """
    handle = _ThreadHandle()
    handle._ident = ident
    return handle


def _shutdown() -> None:
    """
        Waits for the threads that are not daemons: there are none.
    """
    return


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
    import sys
    if args.thread is not None:
        name = args.thread.name
    else:
        name = get_ident()
    print(f"Exception in thread {name}:", file=sys.stderr, flush=True)
    # loup-python cannot print another thread's traceback; only one thread
    # runs, so this is never reached in practice.
    print(f"{args.exc_type.__name__}: {args.exc_value}", file=sys.stderr, flush=True)
    return


def set_name(name: str) -> None:
    """
        Names the current thread for the operating system; a no-op here.

        :param name: The name.
    """
    return


def exit() -> None:
    """
        Exits the current thread (SystemExit, as in CPython).

        :raises: SystemExit
    """
    raise SystemExit


exit_thread = exit


def interrupt_main(signum: int = 2) -> None:
    """
        Raises KeyboardInterrupt in the main thread, which is this one.

        :param signum: The signal (only SIGINT's KeyboardInterrupt is raised).

        :raises: KeyboardInterrupt
    """
    raise KeyboardInterrupt


def _wait_held(blocking: bool, timeout: float) -> bool:
    """
        What acquiring a lock this thread already holds does: with no other
        thread to release it, waiting cannot succeed.

        :param blocking: Whether to wait.
        :param timeout: How long to wait (-1: forever).

        :returns: False (the lock was not acquired).
        :raises: RuntimeError, ValueError
    """
    if not blocking:
        if timeout != -1:
            raise ValueError("can't specify a timeout for a non-blocking call")
        return False
    if timeout < 0 and timeout != -1:
        raise ValueError("timeout value must be a non-negative number")
    if timeout == -1:
        raise RuntimeError("deadlock: acquiring a lock this thread holds, with no other thread to release it")
    time.sleep(timeout)
    return False


class LockType:
    """
        A lock (CPython's _thread.lock).
    """

    def __init__(self):
        self._held = False

    def acquire(self, blocking: bool = True, timeout: float = -1) -> bool:
        if not self._held:
            self._held = True
            return True
        result = _wait_held(blocking=blocking, timeout=timeout)
        return result

    acquire_lock = acquire

    def release(self) -> None:
        if not self._held:
            raise RuntimeError("release unlocked lock")
        self._held = False
        return

    release_lock = release

    def locked(self) -> bool:
        result = self._held
        return result

    locked_lock = locked

    def _at_fork_reinit(self) -> None:
        self._held = False
        return

    def __enter__(self) -> bool:
        result = self.acquire()
        return result

    def __exit__(self, *exc_info: object) -> None:
        self.release()
        return

    def __repr__(self) -> str:
        state = "locked" if self._held else "unlocked"
        result = f"<{state} _thread.lock object at {hex(id(self))}>"
        return result


LockType.__module__ = "_thread"
LockType.__name__ = "lock"
LockType.__qualname__ = "lock"
lock = LockType


def allocate_lock() -> LockType:
    """
        A new lock.

        :returns: The lock, unlocked.
    """
    result = LockType()
    return result


allocate = allocate_lock


class RLock:
    """
        A reentrant lock: the owning thread may acquire it again.
    """

    def __init__(self):
        self._count = 0

    def acquire(self, blocking: bool = True, timeout: float = -1) -> bool:
        # The only thread always owns it when it is held.
        self._count += 1
        return True

    def release(self) -> None:
        if self._count == 0:
            raise RuntimeError("cannot release un-acquired lock")
        self._count -= 1
        return

    def locked(self) -> bool:
        result = self._count > 0
        return result

    def _is_owned(self) -> bool:
        result = self._count > 0
        return result

    def _recursion_count(self) -> int:
        result = self._count
        return result

    def _at_fork_reinit(self) -> None:
        self._count = 0
        return

    def __enter__(self) -> bool:
        result = self.acquire()
        return result

    def __exit__(self, *exc_info: object) -> None:
        self.release()
        return

    def __repr__(self) -> str:
        state = "locked" if self._count > 0 else "unlocked"
        owner = _MAIN_IDENT if self._count > 0 else 0
        result = f"<{state} _thread.RLock object owner={owner} count={self._count} at {hex(id(self))}>"
        return result


RLock.__module__ = "_thread"


class _local:
    """
        Thread-local data: with one thread, an object's own attributes.
    """

    pass


_local.__module__ = "_thread"
