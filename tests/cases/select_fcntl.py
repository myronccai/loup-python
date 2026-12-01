# lanes: native
# select, poll, kqueue and selectors on pipes; fcntl, flock and lockf;
# resource limits and usage.
import fcntl
import os
import resource
import select
import selectors
import tempfile
import time


def attempt(label, fn):
    try:
        print(label, "->", repr(fn()))
    except Exception as e:
        print(label, "->", type(e).__name__, e)


r, w = os.pipe()
names = {r: "r", w: "w"}


def show(res):
    return tuple([names.get(x, x) for x in group] for group in res)


print(show(select.select([r], [w], [], 0)))
os.write(w, b"abc")
print(show(select.select([r], [w], [r], 0.05)))
p = select.poll()
p.register(r, select.POLLIN)
p.register(w, select.POLLOUT)
print(sorted((names[fd], ev) for fd, ev in p.poll(0)))
p.modify(w, select.POLLIN)
print([(names[fd], ev) for fd, ev in p.poll(10)])
p.unregister(w)
try:
    p.unregister(w)
except KeyError as e:
    print("unregister twice -> KeyError", e.args[0] == w)
attempt("modify unknown", lambda: p.modify(w, 1))
attempt("negative fd", lambda: select.select([-1], [], []))
attempt("fd too big", lambda: select.select([5000], [], [], 0))
attempt("negative timeout", lambda: select.select([], [], [], -1))
attempt("not a sequence", lambda: select.select(1, [], []))
attempt("event mask", lambda: p.register(r, 70000))
start = time.monotonic()
select.select([], [], [], 0.1)
print("slept", round(time.monotonic() - start, 1))
sel = selectors.DefaultSelector()
print(type(sel).__name__)
sel.register(r, selectors.EVENT_READ, "data")
print([(names[key.fd], key.data, events) for key, events in sel.select(0)])
sel.close()
kq = select.kqueue()
events = kq.control([select.kevent(r), select.kevent(w, select.KQ_FILTER_WRITE)], 4, 0)
print(sorted((names[e.ident], e.filter, e.flags) for e in events))
print(select.kevent(3), select.kevent(1) == select.kevent(1), select.kevent(1) < select.kevent(2))
attempt("changelist", lambda: kq.control([1], 1))
attempt("maxevents", lambda: kq.control(None, -1))
attempt("kq timeout", lambda: kq.control(None, 1, -1))
kq.close()
attempt("closed kqueue", lambda: kq.control(None, 1, 0))
print(kq.closed)
flags = fcntl.fcntl(w, fcntl.F_GETFL)
fcntl.fcntl(w, fcntl.F_SETFL, flags | os.O_NONBLOCK)
print(fcntl.fcntl(w, fcntl.F_GETFL) & os.O_NONBLOCK != 0, os.get_blocking(w))
os.set_blocking(w, True)
print(os.get_blocking(w))
dup = fcntl.fcntl(r, fcntl.F_DUPFD_CLOEXEC, 50)
print(dup >= 50, fcntl.fcntl(dup, fcntl.F_GETFD))
attempt("fcntl float", lambda: fcntl.fcntl(r, fcntl.F_GETFL, 1.5))
attempt("fcntl EBADF", lambda: fcntl.fcntl(999, fcntl.F_GETFL))
fd = os.open("/etc/hosts", os.O_RDONLY)
print(fcntl.fcntl(fd, fcntl.F_GETPATH, bytes(1024)).rstrip(b"\0"))
os.close(fd)
with tempfile.TemporaryFile() as f:
    fcntl.flock(f, fcntl.LOCK_EX)
    fcntl.flock(f, fcntl.LOCK_UN)
    fcntl.lockf(f, fcntl.LOCK_EX | fcntl.LOCK_NB, 10)
    fcntl.lockf(f, fcntl.LOCK_UN, 10)
    attempt("lockf", lambda: fcntl.lockf(f, 0))
attempt("terminal size of a pipe", lambda: os.get_terminal_size(r))
print(resource.getrlimit(resource.RLIMIT_STACK)[0] > 0, resource.getpagesize())
usage = resource.getrusage(resource.RUSAGE_SELF)
print(type(usage).__name__, len(usage), usage.ru_utime >= 0, usage.ru_maxrss > 0, usage[2] == usage.ru_maxrss)
attempt("bad resource", lambda: resource.getrlimit(99))
attempt("bad who", lambda: resource.getrusage(5))
soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
resource.setrlimit(resource.RLIMIT_NOFILE, (min(soft, 4096), hard))
print(resource.getrlimit(resource.RLIMIT_NOFILE)[0] <= 4096)
attempt("not a pair", lambda: resource.setrlimit(resource.RLIMIT_NOFILE, (1,)))
attempt("negative", lambda: resource.setrlimit(resource.RLIMIT_NOFILE, (-5, 10)))
