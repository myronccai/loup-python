# sys.monitoring (PEP 669): the events of calls, returns, generators,
# exceptions, lines and branches, as CPython 3.15 fires them; DISABLE,
# local events, two tools at once and a callback that raises. Offsets
# are left out (loup-python's are its own).
import sys

m = sys.monitoring
E = m.events
NAMES = {getattr(E, n): n for n in dir(E) if n.isupper() and n not in ("NO_EVENTS", "BRANCH")}
log = []


def show(v):
    if v is m.MISSING:
        return "MISSING"
    if isinstance(v, BaseException):
        return type(v).__name__ + repr(v.args)
    if type(v).__name__ in ("generator", "range_iterator", "list_iterator"):
        return type(v).__name__
    if callable(v):
        return getattr(v, "__qualname__", None) or type(v).__name__
    if isinstance(v, Box):
        return "<Box>"
    return repr(v)


def recorder(tool, name):
    def callback(code, *args):
        if code.co_filename != __file__:
            return None
        if name == "LINE":
            log.append(f"{tool} {name} {code.co_name} {args[0]}")
        elif name in ("JUMP", "BRANCH_LEFT", "BRANCH_RIGHT"):
            log.append(f"{tool} {name} {code.co_name}")
        else:
            log.append(f"{tool} {name} {code.co_name} " + " ".join(show(a) for a in args[1:]))
        return None
    return callback


def start(tool, events):
    m.use_tool_id(tool, f"tool{tool}")
    for ev, name in NAMES.items():
        if events & ev:
            m.register_callback(tool, ev, recorder(tool, name))
    m.set_events(tool, events)


def stop(*tools):
    for tool in tools:
        m.set_events(tool, 0)
        m.free_tool_id(tool)
    for line in log:
        if " stop " not in line and not line.endswith(" stop"):
            print(line)
    log.clear()
    print("--")


CALLS = E.PY_START | E.PY_RETURN | E.CALL | E.C_RETURN | E.C_RAISE
EXCS = E.RAISE | E.RERAISE | E.EXCEPTION_HANDLED | E.PY_UNWIND
GENS = E.PY_START | E.PY_RESUME | E.PY_RETURN | E.PY_YIELD | E.PY_THROW | E.STOP_ITERATION


class Box:
    def __init__(self, v):
        self.v = v

    def get(self):
        return self.v


def add(a, b):
    return a + b


def calls():
    b = Box(2)
    t = add(1, b.get())
    t += len([1, 2])
    try:
        int("x")
    except ValueError:
        pass
    return t


def gen(n):
    for i in range(n):
        got = yield i
        if got:
            return got
    return -1


def gens():
    g = gen(3)
    first = next(g)
    second = g.send(None)
    stopped = g.send(9) if False else None
    try:
        g.throw(KeyError("k"))
    except KeyError:
        pass
    total = 0
    for x in gen(2):
        total += x
    return first, second, stopped, total


def fails(n):
    if n:
        raise ValueError("bad")
    return n


def excs():
    try:
        fails(1)
    except ValueError as e:
        handled = str(e)
    try:
        try:
            fails(1)
        finally:
            pass
    except ValueError:
        pass
    try:
        try:
            fails(1)
        except KeyError:
            pass
    except ValueError:
        pass
    try:
        try:
            fails(1)
        except ValueError:
            raise
    except ValueError:
        pass
    return handled


def lines(n):
    total = 0
    for i in range(n):
        if i % 2:
            total += i
        else:
            total -= 1
    while n > 0:
        n -= 1
    k = 0
    while True:
        k += 1
        if k > 1:
            return total


def ternary(x):
    answer = "yes" if x else "no"
    both = x and answer
    either = x or answer
    return answer, both, either


start(3, CALLS)
calls()
stop(3)

start(3, GENS)
gens()
stop(3)

start(3, EXCS | E.PY_START | E.PY_RETURN)
excs()
stop(3)

start(3, E.LINE)
lines(3)
stop(3)

start(3, E.BRANCH_LEFT | E.BRANCH_RIGHT | E.JUMP)
lines(3)
ternary(0)
ternary(1)
stop(3)

# Two tools at once: the higher tool id's callback runs first.
start(1, E.PY_START)
start(4, E.PY_START | E.PY_RETURN)
add(1, 2)
stop(1, 4)

# DISABLE turns a location off until restart_events().
seen = []


def once(code, offset):
    if code is add.__code__:
        seen.append("start")
        return m.DISABLE
    return None


m.use_tool_id(3, "disabler")
m.register_callback(3, E.PY_START, once)
m.set_events(3, E.PY_START)
add(1, 2)
add(3, 4)
m.restart_events()
add(5, 6)
m.set_events(3, 0)
print(seen)

# DISABLE from an exception event is ignored.
def no_disable(code, offset, exc):
    return m.DISABLE


m.register_callback(3, E.RAISE, no_disable)
m.set_events(3, E.RAISE)
try:
    fails(1)
except ValueError as e:
    print(type(e).__name__, e)
print(m.register_callback(3, E.RAISE, None) is no_disable)
m.set_events(3, 0)

# A callback that raises: the exception goes to the code that fired it.
def boom(code, offset, callable, arg0):
    if callable is add:
        raise RuntimeError("from callback")
    return None


m.register_callback(3, E.CALL, boom)
m.set_events(3, E.CALL)
try:
    add(1, 2)
except RuntimeError as e:
    print("caught", e)
m.set_events(3, 0)

# Local events: only in one code object.
m.register_callback(3, E.LINE, recorder(3, "LINE"))
m.set_local_events(3, ternary.__code__, E.LINE)
ternary(1)
add(1, 2)
print(m.get_local_events(3, ternary.__code__) == E.LINE)
m.set_local_events(3, ternary.__code__, 0)
m.free_tool_id(3)
for line in log:
    print(line)

# No events while a callback runs.
inner = []


def outer(code, offset):
    if code is add.__code__:
        inner.append(add(10, 20))
    return None


m.use_tool_id(3, "outer")
m.register_callback(3, E.PY_START, outer)
m.set_events(3, E.PY_START)
add(1, 2)
m.set_events(3, 0)
m.free_tool_id(3)
print(inner)
