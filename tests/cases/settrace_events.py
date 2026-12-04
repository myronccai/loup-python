# sys.settrace: the events a trace function sees (call, line, return,
# exception), generators resuming, nested functions, a trace function that
# returns None for a frame, f_trace_lines, one that raises and
# sys.call_tracing (threads: settrace_threads.py).
import sys

log = []


def show(arg, event):
    if event == "exception":
        return (arg[0].__name__, str(arg[1]), type(arg[2]).__name__)
    if event == "return":
        text = repr(arg)
        if " at 0x" in text:
            text = "<" + type(arg).__name__ + ">"
        return text
    return arg


def tracer(frame, event, arg):
    code = frame.f_code
    log.append((event, code.co_name, frame.f_lineno - code.co_firstlineno, show(arg, event)))
    return tracer


def f(x):
    y = x + 1
    for i in range(2):
        y += i
    return y


def g():
    try:
        raise ValueError("boom")
    except ValueError:
        pass
    return 7


def gen():
    yield 1
    x = 2
    yield x


def use_gen():
    total = 0
    for v in gen():
        total += v
    return total


def nested():
    def inner(a):
        return a * 2
    return inner(4)


def raiser():
    1 / 0


def caller():
    try:
        raiser()
    except ZeroDivisionError:
        return "caught"


def whileloop():
    n = 0
    while n < 2:
        n += 1
    return n


def withstmt():
    class Manager:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False
    with Manager():
        x = 1
    return x


def documented():
    """A docstring: no line event of its own."""
    def only_doc():
        """Only a docstring: the def line's."""
    only_doc()
    return 1


def run(func, *args):
    log.clear()
    sys.settrace(tracer)
    try:
        func(*args)
    finally:
        sys.settrace(None)
    print(func.__name__)
    for entry in log:
        if entry[1] != "run":
            print("   ", entry)


run(f, 3)
run(g)
run(use_gen)
run(nested)
run(caller)
run(whileloop)
run(withstmt)
run(documented)


# A trace function returning None for 'call': no local events there.
def quiet():
    a = 1
    b = 2
    return a + b


def selective(frame, event, arg):
    if event == "call" and frame.f_code.co_name == "quiet":
        return None
    return tracer(frame, event, arg)


def both():
    return quiet() + f(1)


log.clear()
sys.settrace(selective)
both()
sys.settrace(None)
print("selective")
for entry in log:
    print("   ", entry)


# f_trace_lines = False: no 'line' events in that frame.
def nolines(frame, event, arg):
    frame.f_trace_lines = False
    return tracer(frame, event, arg)


log.clear()
sys.settrace(nolines)
f(2)
sys.settrace(None)
print("f_trace_lines off", log)


# A trace function that raises: tracing stops and the exception propagates.
def bad(frame, event, arg):
    if event == "line":
        raise RuntimeError("trace error")
    return bad


sys.settrace(bad)
try:
    f(5)
except RuntimeError as e:
    print("raised:", e)
print("gettrace after error:", sys.gettrace())

# Tracing is off inside the trace function; sys.call_tracing turns it on.
inside = []


def watcher(frame, event, arg):
    if event == "call" and frame.f_code.co_name == "f":
        inside.append(sys.gettrace() is watcher)
        quiet()
    return None


sys.settrace(watcher)
f(0)
sys.settrace(None)
print("inside trace function:", inside)

log.clear()
sys.call_tracing(lambda: sys.settrace(tracer) or f(1), ())
sys.settrace(None)
print("call_tracing", log[:3])
