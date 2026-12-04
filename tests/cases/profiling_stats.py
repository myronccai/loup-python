# cProfile (profiling.tracing over _lsprof) and pstats: call counts and
# function names, as CPython 3.15 reports them (times left out).
import cProfile
import io
import pstats
import _lsprof
import sys


def fib(n):
    if n < 2:
        return n
    return fib(n - 1) + fib(n - 2)


class Acc:
    def __init__(self):
        self.items = []

    def add(self, x):
        self.items.append(x)


def work():
    acc = Acc()
    for i in range(5):
        acc.add(fib(i))
    try:
        int("x")
    except ValueError:
        pass
    return sorted(acc.items), len(acc.items)


def gen(n):
    yield from range(n)


def rows(stats):
    out = []
    for (file, line, name), (cc, nc, tt, ct, callers) in stats.stats.items():
        if file != "~" and not file.endswith("profiling_stats.py"):
            continue
        callers_named = sorted(f"{c[2]}:{v[0]}" for c, v in callers.items()
                               if c[0] == "~" or c[0].endswith("profiling_stats.py"))
        out.append(f"{name} ncalls={nc} primitive={cc} callers={callers_named}")
    return sorted(out)


def report(stats):
    stream = io.StringIO()
    stats.stream = stream
    stats.strip_dirs().sort_stats("calls", "name").print_stats()
    for text in stream.getvalue().splitlines():
        fields = text.split()
        if len(fields) >= 6 and fields[-1].startswith("profiling_stats.py"):
            print(" ", fields[0], fields[-1])


p = cProfile.Profile()
p.enable()
print(work())
total = sum(gen(4))
p.disable()
stats = pstats.Stats(p)
for row in rows(stats):
    print(row)
report(stats)

# runcall and runctx
p = cProfile.Profile()
print(p.runcall(fib, 6))
p.runctx("fib(3)", globals(), {})
for row in rows(pstats.Stats(p)):
    print(row)

# The profiler object itself.
prof = _lsprof.Profiler()
prof.enable()
len("abc")
[].append(1)
prof.disable()
entries = sorted(e.code if isinstance(e.code, str) else e.code.co_name for e in prof.getstats())
print(entries)
e = prof.getstats()[0]
print(type(e).__name__, len(e), type(e.totaltime).__name__, e.calls is None or isinstance(e.calls, list))
prof.clear()
print(prof.getstats())

# One profiler at a time (sys.monitoring.PROFILER_ID).
first = cProfile.Profile()
second = cProfile.Profile()
first.enable()
try:
    second.enable()
except ValueError as exc:
    print("ValueError", exc)
first.disable()
print(sys.monitoring.get_tool(sys.monitoring.PROFILER_ID))

# Without subcalls or builtins.
p = cProfile.Profile(subcalls=False, builtins=False)
p.enable()
fib(4)
len("x")
p.disable()
for row in rows(pstats.Stats(p)):
    print(row)
