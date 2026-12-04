# lanes: native
# Threads: start and join, results through queue.Queue, names and idents,
# start_new_thread, exceptions in threads (threading.excepthook and
# _thread's unraisable report), daemon threads, join timeouts, and the
# per-thread state the interpreter switches (the frames of tracebacks, the
# exception being handled, sys.exc_info, recursion).
import _thread
import queue
import sys
import threading
import time


def square(n, out):
    out.put((n, n * n))


results = queue.Queue()
workers = [threading.Thread(target=square, args=(n, results), name=f"sq-{n}") for n in range(8)]
for w in workers:
    w.start()
for w in workers:
    w.join()
got = sorted(results.get() for _ in range(8))
print("squares", got)
print("alive after join", [w.is_alive() for w in workers])
print("names", [w.name for w in workers][:3])
print("main", threading.current_thread().name, threading.current_thread() is threading.main_thread())
print("main ident", threading.main_thread().ident == threading.get_ident() == _thread.get_ident())


# Each thread has its own ident and native id, and its name (idents of
# threads that run at the same time differ; an ended thread's may be
# reused).
seen = {}
together = threading.Barrier(3)


def who():
    me = threading.current_thread()
    together.wait()
    seen[me.name] = (me.ident == threading.get_ident(), me.native_id == threading.get_native_id(),
                     me is not threading.main_thread())
    together.wait()


ts = [threading.Thread(target=who, name=f"who-{i}") for i in range(3)]
for t in ts:
    t.start()
idents = {t.ident for t in ts}
natives = {t.native_id for t in ts}
for t in ts:
    t.join()
print("who", sorted(seen.items()))
print("distinct idents", len(idents) == 3, len(natives) == 3, threading.get_ident() not in idents)

# A subclass overriding run().


class Counter(threading.Thread):
    def __init__(self, n):
        super().__init__()
        self.n = n
        self.total = 0

    def run(self):
        for i in range(self.n):
            self.total += i


c = Counter(1000)
c.start()
c.join()
print("subclass total", c.total)

# start_new_thread, with a lock as the join.
done = _thread.allocate_lock()
done.acquire()
box = []


def raw(a, b, *, c):
    box.append(a + b + c)
    done.release()


tid = _thread.start_new_thread(raw, (1, 2), {"c": 3})
done.acquire()
print("start_new_thread", box, isinstance(tid, int))

# Exceptions: threading.excepthook gets them; the default prints to stderr.
hooked = []


def hook(args):
    hooked.append((args.exc_type.__name__, str(args.exc_value), args.thread.name))


threading.excepthook = hook
bad = threading.Thread(target=lambda: int("x"), name="bad")
bad.start()
bad.join()
print("hooked", hooked)
threading.excepthook = threading.__excepthook__

# SystemExit ends a thread silently.
quiet = threading.Thread(target=sys.exit, args=(3,))
quiet.start()
quiet.join()
print("SystemExit in thread ends it", quiet.is_alive())

# Join timeouts.
slow = threading.Thread(target=time.sleep, args=(0.3,))
slow.start()
slow.join(0.02)
print("after a short join", slow.is_alive())
slow.join()
print("after a full join", slow.is_alive())

# Errors.
t = threading.Thread(target=print)
try:
    t.join()
except RuntimeError as e:
    print("join before start:", e)
t.start()
t.join()
try:
    t.start()
except RuntimeError as e:
    print("second start:", e)
try:
    threading.current_thread().join()
except RuntimeError as e:
    print("join self:", e)
try:
    _thread.start_new_thread(print, [])
except TypeError as e:
    print("start_new_thread:", e)

# Per-thread interpreter state: the exception being handled, tracebacks,
# deep recursion.
states = {}


def handler(n):
    try:
        raise KeyError(n)
    except KeyError:
        time.sleep(0.02)
        states[n] = repr(sys.exc_info()[1])


hs = [threading.Thread(target=handler, args=(i,)) for i in range(3)]
for h in hs:
    h.start()
for h in hs:
    h.join()
print("exc_info per thread", sorted(states.items()))
print("main exc_info", sys.exc_info())


def depth(n):
    return 0 if n == 0 else 1 + depth(n - 1)


deep = []
dt = threading.Thread(target=lambda: deep.append(depth(800)))
dt.start()
dt.join()
print("deep recursion in a thread", deep)

# A daemon thread is abandoned at exit; this one never ends.


def forever():
    while True:
        time.sleep(0.01)


d = threading.Thread(target=forever, daemon=True)
d.start()
print("daemon", d.daemon, d.is_alive(), threading.active_count())

# The default excepthook prints the traceback to stderr.
last = threading.Thread(target=lambda: 1 / 0, name="last")
last.start()
last.join()
print("done")
