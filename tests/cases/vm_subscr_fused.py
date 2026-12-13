# `xs[i]`, `t[0]` and `d["k"]` of locals (the VM's FUSED_SUBSCR): a list's
# or tuple's item at an int index in range, or a dict's value under an int
# or str key it has, is read in place; everything else runs the
# instructions one by one.
import sys


def attempt(c, k):
    """
        c[k], or the error it raises (both operands are locals, so the
        read is fused).
    """
    try:
        return c[k]
    except (IndexError, KeyError, TypeError) as exc:
        return type(exc).__name__ + " " + str(exc)


# (No lambda or inner function in these: a local one captures is a cell,
# read by LOAD_DEREF, which is not fused.)
def reads():
    xs = [10, 20, 30]
    t = (1, 2, 3)
    d = {1: "one", "k": "kay", 2.5: "float", True: "true?"}
    i = 1
    j = -1
    s = "k"
    a = xs[i]
    b = xs[j]
    c = t[0]
    e = t[-3]
    f = d[i]
    g = d["k"]
    h = d[s]
    print(a, b, c, e, f, g, h, xs[0] + xs[2], [xs[i], t[i]], d[2.5], d[True], t[j], xs[-3])
    # Out of range and missing keys raise where they are.
    print(attempt(xs, 3), attempt(xs, -4), attempt(t, -4), attempt(t, 3), attempt(d, 7), attempt(d, "nope"))


reads()


def edges():
    xs = [10, 20, 30]
    one = True
    big = 2 ** 70
    neg_big = -(2 ** 70)
    st = "abc"
    k = 1
    print(xs[one], st[k], st[-1], attempt(xs, k), attempt(xs, -1), attempt(xs, -3))
    print(attempt(xs, big), attempt(xs, neg_big), attempt(xs, "1"), attempt(xs, 1.0), attempt(st, 9), attempt(1, 0))


edges()


def keys():
    # Keys that compare equal to the index: a float, a bool, an int
    # subclass, a user object hashing and comparing as 1.
    class Same:
        def __hash__(self):
            return hash(1)

        def __eq__(self, other):
            return other == 1

    class MyInt(int):
        pass

    d1 = {1.0: "float key"}
    d2 = {True: "bool key"}
    d3 = {Same(): "user key"}
    d4 = {MyInt(1): "int subclass key"}
    one = 1
    mi = MyInt(1)
    flt = 1.0
    print(d1[one], d2[one], d3[one], d4[one], {1: "x"}[mi], {1: "y"}[flt])


keys()


# Subclasses and other containers keep their own __getitem__ and
# __missing__.
class Missing(dict):
    def __missing__(self, key):
        return ("missing", key)


class OwnGet(list):
    def __getitem__(self, i):
        return ("OwnGet", i)


class OwnTuple(tuple):
    def __getitem__(self, i):
        return ("OwnTuple", i)


class Seq:
    def __getitem__(self, i):
        return i * 2


def subclasses():
    m = Missing(a=1)
    og = OwnGet([1, 2])
    ot = OwnTuple((1, 2))
    sq = Seq()
    k = "zz"
    i = 0
    print(m["a"], m[k], og[i], ot[i], og[0], sq[i], sq[5], m[i])


subclasses()


# A local not bound yet, a store into the same local, and the item
# kept after the container changes.
def unbound():
    try:
        return later[0]
    except UnboundLocalError as exc:
        print("UnboundLocalError", exc)
    later = [1]
    return None


unbound()


def same_local():
    xs = [5, 6, 7]
    i = 2
    i = xs[i]
    xs = xs[0]
    item = [9, 8]
    keep = item[0]
    item[0] = 100
    print(i, xs, keep, item)


same_local()


# Loops over indexes, augmented assignment through an index, nested
# subscripts.
def loops():
    xs = list(range(10))
    total = 0
    for i in range(len(xs)):
        total += xs[i]
    rows = [[1, 2], [3, 4]]
    r = 1
    c = 0
    xs[r] += 5
    rows[r][c] = rows[r][c] * 10
    print(total, xs[r], rows[r][c], rows[c][r])


loops()


# With tracing on, every line still reports (the first instruction of
# each is the fused one).
def traced():
    xs = [1, 2]
    i = 0
    a = xs[i]
    b = xs[1]
    return a + b


events = []


def tracer(frame, event, arg):
    if frame.f_code.co_name == "traced" and event == "line":
        events.append(frame.f_lineno - frame.f_code.co_firstlineno)
    return tracer


sys.settrace(tracer)
traced()
sys.settrace(None)
print(events, traced())
