# faulthandler (tracebacks in CPython's format, to a file or an fd) and
# tracemalloc (start/stop; loup-python traces nothing).
import faulthandler
import os
import sys
import tempfile
import tracemalloc


def tidy(text):
    """The dump with this file's path cut to its name."""
    return text.replace(__file__, os.path.basename(__file__))


def inner(out):
    faulthandler.dump_traceback(out, all_threads=False)


def outer(out):
    inner(out)


handle, path = tempfile.mkstemp()
os.close(handle)
with open(path, "w+b") as f:
    outer(f)
    f.seek(0)
    print(tidy(f.read().decode()), end="")

with open(path, "w+b") as f:
    faulthandler.dump_traceback(f.fileno())
    f.seek(0)
    lines = tidy(f.read().decode()).splitlines()
    print(lines[0].startswith("Current thread 0x"), lines[0].endswith("(most recent call first):"))
    print(lines[1:])
os.remove(path)

print(faulthandler.is_enabled())
faulthandler.enable(file=sys.stdout)
print(faulthandler.is_enabled())
print(faulthandler.disable(), faulthandler.disable(), faulthandler.is_enabled())
faulthandler.cancel_dump_traceback_later()
for bad in (-1, 2.5):
    try:
        faulthandler.dump_traceback(bad)
    except (ValueError, AttributeError) as exc:
        print(type(exc).__name__, exc)
try:
    faulthandler.dump_traceback_later(0)
except ValueError as exc:
    print("ValueError", exc)
for signum in (11, 0):
    try:
        faulthandler.register(signum)
    except (RuntimeError, ValueError) as exc:
        print(type(exc).__name__, exc)
print(faulthandler.unregister(12))

print(tracemalloc.is_tracing(), tracemalloc.get_traceback_limit())
tracemalloc.start(5)
data = [bytes(64) for i in range(10)]
print(tracemalloc.is_tracing(), tracemalloc.get_traceback_limit())
snapshot = tracemalloc.take_snapshot()
print(type(snapshot).__name__, snapshot.traceback_limit)
current, peak = tracemalloc.get_traced_memory()
print(current >= 0, peak >= current)
tracemalloc.reset_peak()
tracemalloc.clear_traces()
tracemalloc.stop()
print(tracemalloc.is_tracing(), tracemalloc.get_traced_memory(), tracemalloc.get_object_traceback(data))
try:
    tracemalloc.start(0)
except ValueError as exc:
    print("ValueError", exc)
