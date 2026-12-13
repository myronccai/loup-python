# `xs[i] = v` and `d["k"] = v` of locals (the VM's FUSED_STORE_SUBSCR): a
# list's item at an int index in range, or a dict's value under an int or
# str key, is stored in place; everything else runs the instructions one
# by one. (No lambda or inner function captures the containers below: a
# captured local is a cell, read by LOAD_DEREF, which is not fused.)
import sys
import traceback


def store(c, k, v):
    """
        c[k] = v, or the error it raises (both operands are locals, so the
        store is fused).
    """
    try:
        c[k] = v
    except (IndexError, KeyError, TypeError, ValueError) as exc:
        return type(exc).__name__ + " " + str(exc)
    return c


def lists():
    xs = [0, 0, 0]
    i = 1
    j = -1
    xs[i] = "i"
    xs[j] = "j"
    xs[0] = "zero"
    xs[i] = xs[0] + "!"
    print(xs, store([1, 2], 2, "x"), store([1, 2], -3, "x"), store([1, 2], -2, "first"))
    print(store([1, 2], True, "bool"), store([1, 2], 2 ** 70, "big"), store([1, 2], "0", "str"), store([1, 2], 1.0, "float"))
    print(store((1, 2), 0, "tuple"), store("ab", 0, "str"), store(frozenset(), 0, "x"))


lists()


def dicts():
    d = {"a": 1, 2: "two"}
    k = "a"
    n = 2
    d[k] = 10
    d[n] = 20
    d["new"] = 30
    d[3] = 40
    d[k] = d[k] + 1
    print(d, store({}, (1, 2), "tuple key"), store({}, [1], "list key"), store(frozendict(a=1), "a", 2))
    # Keys equal to an int: a float, a bool; the key kept is the first.
    e = {1.0: "float", True: "bool"}
    one = 1
    e[one] = "int"
    print(e, store({True: 0}, 1, "one"))


dicts()


class Collide:
    """
        Hashes as "a" and refuses to compare.
    """

    def __hash__(self):
        return hash("a")

    def __eq__(self, other):
        raise ValueError("no comparing")


def collide():
    d = {Collide(): 1}
    k = "a"
    try:
        d[k] = 2
    except ValueError as exc:
        tb = traceback.extract_tb(exc.__traceback__)
        print("ValueError", exc, [(f.name, f.lineno - collide.__code__.co_firstlineno) for f in tb])


collide()


# Subclasses and other containers keep their own __setitem__.
class LoudDict(dict):
    def __setitem__(self, key, value):
        print("LoudDict set", key, value)
        super().__setitem__(key, value)


class LoudList(list):
    def __setitem__(self, i, value):
        print("LoudList set", i, value)
        super().__setitem__(i, value)


class Box:
    def __setitem__(self, key, value):
        print("Box set", key, value)


def subclasses():
    ld = LoudDict()
    ll = LoudList([0, 0])
    b = Box()
    k = "x"
    i = 1
    ld[k] = 1
    ll[i] = 2
    b[k] = 3
    ld["y"] = 4
    ll[0] = 5
    b[0] = 6
    print(ld, ll)


subclasses()


# A local not bound yet; the store seen through other names; a module's
# globals; changes during a loop.
def unbound():
    try:
        later[0] = 1
    except UnboundLocalError as exc:
        print("UnboundLocalError", exc)
    later = [0]
    return later


unbound()


def aliases():
    xs = [1, 2, 3]
    alias = xs
    i = 0
    xs[i] = "changed"
    g = globals()
    g["made_here"] = "global"
    name = "made_too"
    g[name] = 2
    print(alias, made_here, made_too)


aliases()


def loops():
    xs = [1, 2, 3, 4]
    for i in range(len(xs)):
        xs[i] = xs[i] * 10
    seen = []
    for x in xs:
        seen.append(x)
        if x == 10:
            xs[1] = "late"
    d = {"a": 1, "b": 2}
    for key in d:
        d[key] = d[key] + 100
    try:
        for key in d:
            d["c" + key] = 0
    except RuntimeError as exc:
        print("RuntimeError", exc)
    print(xs, seen, d)


loops()


# With tracing on, every line still reports.
def traced():
    xs = [0, 0]
    d = {}
    i = 0
    xs[i] = 1
    d["k"] = 2
    return xs, d


events = []


def tracer(frame, event, arg):
    if frame.f_code.co_name == "traced" and event == "line":
        events.append(frame.f_lineno - frame.f_code.co_firstlineno)
    return tracer


sys.settrace(tracer)
traced()
sys.settrace(None)
print(events, traced())
