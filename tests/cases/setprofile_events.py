# sys.setprofile: call and return of Python functions, c_call, c_return and
# c_exception of builtins (whose function is the argument), the profile
# function's result ignored (threads: settrace_threads.py).
import sys

log = []


def name_of(arg):
    return getattr(arg, "__qualname__", None) or type(arg).__name__


def profiler(frame, event, arg):
    if event.startswith("c_"):
        log.append((event, frame.f_code.co_name, name_of(arg)))
    elif event == "return":
        log.append((event, frame.f_code.co_name, repr(arg)))
    else:
        log.append((event, frame.f_code.co_name))
    return "ignored"


def square(x):
    return x * x


def work():
    items = [3, 1, 2]
    n = len(items)
    items.append(4)
    s = sorted(items)
    total = sum(square(v) for v in s)
    try:
        int("nope")
    except ValueError:
        pass
    try:
        divmod(1, 0)
    except ZeroDivisionError:
        pass
    return n + total


def run():
    sys.setprofile(profiler)
    try:
        work()
    finally:
        sys.setprofile(None)


run()
for entry in log:
    if entry[1] not in ("run",):
        print(entry)
print("getprofile after:", sys.getprofile())
