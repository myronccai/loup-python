# trace.Trace (line counts, called functions, callers, the trace listing)
# and profile with pstats, on top of sys.settrace and sys.setprofile.
import io
import os
import profile
import pstats
import sys
import trace

here = os.path.basename(__file__)


def work(n):
    total = 0
    for i in range(n):
        if i % 2:
            total += sq(i)
        else:
            total -= 1
    return total


def sq(x):
    return x * x


t = trace.Trace(count=1, trace=0, countfuncs=0, countcallers=0)
r = t.runfunc(work, 5)
print("result", r)
counts = t.results().counts
mine = sorted((ln, c) for (fn, ln), c in counts.items() if fn == __file__)
print(mine)

t2 = trace.Trace(count=0, trace=0, countfuncs=1)
t2.runfunc(work, 3)
funcs = sorted((mod, name) for (fn, mod, name) in t2.results().calledfuncs if fn == __file__)
print(funcs)

t3 = trace.Trace(count=0, trace=0, countcallers=1)
t3.runfunc(work, 3)
callers = sorted((a[2], b[2]) for (a, b) in t3.results().callers if a[0] == __file__ and b[0] == __file__)
print(callers)

old = sys.stdout
sys.stdout = buf = io.StringIO()
try:
    t4 = trace.Trace(count=0, trace=1)
    t4.runfunc(sq, 3)
finally:
    sys.stdout = old
print(buf.getvalue().replace(here, "FILE"))

pr = profile.Profile()
pr.runcall(work, 6)
st = pstats.Stats(pr, stream=io.StringIO())
rows = []
for (fn, ln, name), (cc, nc, tt, ct, callers) in st.stats.items():
    if fn == __file__ or fn == "~":
        rows.append((name, cc, nc))
print(sorted(rows))

sys.stdout = buf = io.StringIO()
try:
    profile.run("work(4)", sort="ncalls")
finally:
    sys.stdout = old
lines = buf.getvalue().splitlines()
print([line.split()[0:1] + line.split()[-1:] for line in lines if here in line or "{built-in" in line])
