# The _thread and threading APIs in the main thread alone (this case also
# runs under `loup run`, where no other thread can start): locks and their
# argument checks, reentrant locks, reprs, thread-local data, the main
# thread's handle, stack_size, and synchronization objects with timeouts.
import _thread
import queue
import re
import threading
import time


def attempt(label, fn):
    try:
        print(label, "->", repr(fn()))
    except Exception as e:
        print(label, "->", type(e).__name__, e)


def addr(text):
    return re.sub(r"0x[0-9a-f]+", "0x...", text).replace(str(threading.get_ident()), "IDENT")


print("TIMEOUT_MAX", _thread.TIMEOUT_MAX, threading.TIMEOUT_MAX)
print("error", _thread.error is RuntimeError, threading.ThreadError is RuntimeError)
print("types", _thread.LockType is _thread.lock, type(threading.Lock()).__name__, type(threading.RLock()).__name__)
print("names", sorted(n for n in dir(_thread) if not n.startswith("__")))

lock = _thread.allocate_lock()
print(addr(repr(lock)))
attempt("acquire", lock.acquire)
print(addr(repr(lock)))
attempt("acquire non-blocking", lambda: lock.acquire(False))
attempt("acquire timeout=0", lambda: lock.acquire(timeout=0))
attempt("acquire timeout=0.01", lambda: lock.acquire(timeout=0.01))
attempt("acquire(False, 1)", lambda: lock.acquire(False, 1))
attempt("acquire(timeout=-2)", lambda: lock.acquire(timeout=-2))
attempt("acquire(timeout=1e20)", lambda: lock.acquire(timeout=1e20))
attempt("acquire(timeout='x')", lambda: lock.acquire(timeout="x"))
attempt("locked", lock.locked)
attempt("release", lock.release)
attempt("release again", lock.release)
attempt("lock(1)", lambda: _thread.lock(1))
with lock:
    print("with lock", lock.locked())
print("after with", lock.locked())
lock.acquire()
lock._at_fork_reinit()
print("after _at_fork_reinit", lock.locked())

rlock = _thread.RLock()
print(addr(repr(rlock)))
attempt("rlock release", rlock.release)
attempt("rlock acquire", rlock.acquire)
attempt("rlock acquire again", lambda: rlock.acquire(timeout=1))
print(addr(repr(rlock)))
print("owned", rlock._is_owned(), rlock._recursion_count(), rlock.locked())
state = rlock._release_save()
print("release_save", state[0], state[1] == threading.get_ident(), rlock.locked(), rlock._recursion_count())
attempt("release_save again", rlock._release_save)
rlock._acquire_restore(state)
print("acquire_restore", rlock._recursion_count())
attempt("acquire_restore(5)", lambda: rlock._acquire_restore(5))
rlock.release()
rlock.release()
print("released", rlock.locked(), rlock._is_owned())

# The main thread and its handle.
main = threading.main_thread()
print("main", main.name, main.is_alive(), main.daemon, main is threading.current_thread())
print("ident", main.ident == threading.get_ident() == _thread.get_ident() == _thread._get_main_thread_ident())
print("native id", isinstance(threading.get_native_id(), int))
print("enumerate", [t.name for t in threading.enumerate()], threading.active_count(), _thread._count())
attempt("join current thread", main.join)
handle = _thread._ThreadHandle()
print(addr(repr(handle)), handle.ident, handle.is_done())
attempt("join unstarted handle", handle.join)
attempt("stack_size()", _thread.stack_size)
attempt("stack_size(1000)", lambda: _thread.stack_size(1000))
attempt("stack_size(65536)", lambda: _thread.stack_size(65536))
attempt("stack_size(0)", lambda: _thread.stack_size(0))
attempt("start_new_thread(1, ())", lambda: _thread.start_new_thread(1, ()))
attempt("start_new_thread(print, (), [])", lambda: _thread.start_new_thread(print, (), []))
attempt("start_joinable_thread(print, handle=1)", lambda: _thread.start_joinable_thread(print, handle=1))
attempt("daemon_threads_allowed", _thread.daemon_threads_allowed)
attempt("_ExceptHookArgs", lambda: _thread._ExceptHookArgs((1, 2, 3, 4)))
attempt("_ExceptHookArgs short", lambda: _thread._ExceptHookArgs((1, 2)))
try:
    _thread.exit()
except SystemExit as e:
    print("exit -> SystemExit", e.args)

# Thread-local data in one thread.
local = threading.local()
local.x = 1
print("local", local.x, local.__dict__)
del local.x
print("deleted", hasattr(local, "x"))
attempt("local(1)", lambda: threading.local(1))


class Slots(threading.local):
    def __init__(self, a):
        self.a = a


print("local subclass", Slots(5).a)

# Synchronization objects that time out with nobody to wake them.
cond = threading.Condition()
with cond:
    attempt("condition wait", lambda: cond.wait(0.01))
    attempt("condition wait_for", lambda: cond.wait_for(lambda: True))
attempt("condition wait unowned", lambda: cond.wait(0))
sem = threading.Semaphore(1)
attempt("semaphore acquire", sem.acquire)
attempt("semaphore timeout", lambda: sem.acquire(timeout=0.01))
sem.release()
bounded = threading.BoundedSemaphore(1)
attempt("bounded release", bounded.release)
event = threading.Event()
attempt("event wait", lambda: event.wait(0.01))
event.set()
attempt("event wait set", event.wait)
barrier = threading.Barrier(1)
attempt("barrier of one", barrier.wait)
q = queue.Queue()
q.put(1)
attempt("queue get", q.get)
attempt("queue get timeout", lambda: q.get(timeout=0.01))
attempt("queue get_nowait", q.get_nowait)
start = time.monotonic()
timer_lock = threading.Lock()
timer_lock.acquire()
attempt("held lock, timeout", lambda: timer_lock.acquire(timeout=0.05))
print("waited", time.monotonic() - start >= 0.04)

# Deleting a thread-local attribute, and an instance's __dict__ replaced
# (CPython's pure-Python _threading_local.local works that way); a name
# in __slots__ keeps its value.
loc = threading.local()
loc.x = 1
del loc.x
print("local del", hasattr(loc, "x"), loc.__dict__)


class Slotted:
    __slots__ = ("tag", "__dict__")


s = Slotted()
s.tag = "kept"
s.old = 1
fresh = {"new": 2}
s.__dict__ = fresh
s.more = 3
print("dict swap", s.__dict__ is fresh, fresh, s.tag, hasattr(s, "old"))
del s.tag
print("slot deleted", hasattr(s, "tag"), s.__dict__)
attempt("dict not a dict", lambda: setattr(s, "__dict__", 5))
import _threading_local

pyloc = _threading_local.local()
pyloc.y = "main"
del pyloc.y
pyloc.z = 1
print("_threading_local", pyloc.__dict__, hasattr(pyloc, "y"))
