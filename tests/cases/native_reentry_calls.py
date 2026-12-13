# Python functions called from native code (dunders, map, filter, sort and
# min/max keys, a class's methods called by name): a compiled function of
# plain parameters gets its arguments with no list or keyword dict
# (PyRuntime.callFuncN, Interp.vmCallN); every other shape is called as
# before.
import sys


class Num:
    def __init__(self, v):
        self.v = v

    def __eq__(self, other):
        if not isinstance(other, Num):
            return NotImplemented
        return self.v == other.v

    def __lt__(self, other):
        return self.v < other.v

    def __hash__(self):
        return hash(self.v)

    def __len__(self):
        return self.v

    def __bool__(self):
        return self.v != 0

    def __repr__(self):
        return "Num(%d)" % self.v


a, b, c = Num(1), Num(1), Num(2)
print(a == b, a == c, a != c, a < c, c < a, a == 1, 1 == a, sorted([c, a, Num(0)]))
print(len(c), hash(a) == hash(1), bool(Num(0)), bool(c), {a: "a"}[b], a in [c, b], max([a, c, Num(-1)]))


# Dunders that are not functions of plain parameters, or that misbehave.
class Odd:
    def __eq__(self, other, *rest):
        return ("eq", len(rest))

    def __lt__(self, other, extra=10):
        return extra

    def __len__(self):
        return -1

    def __bool__(self):
        return "yes"

    def __hash__(self):
        return 2 ** 100


o = Odd()
print(o == 1, o < 2)
for f in (len, bool):
    try:
        f(o)
    except (TypeError, ValueError) as e:
        print(type(e).__name__, e)
print(hash(o) == hash(2 ** 100))


class Raises:
    def __eq__(self, other):
        raise KeyError("in __eq__")

    def __len__(self):
        return len(self.missing)


try:
    Raises() == 1
except KeyError as e:
    print("KeyError", e)
try:
    len(Raises())
except AttributeError as e:
    print("AttributeError", e)


# map, filter, sorted, min and max with functions of every shape.
def double(x):
    return 2 * x


def add(x, y=100):
    return x + y


def star(*args):
    return sum(args)


def gen(x):
    yield x
    yield -x


def outer(k):
    def scaled(x):
        return k * x
    return scaled


def capture(x):
    def inner():
        return x
    return inner() + 1


xs = [3, 1, 2]
print(list(map(double, xs)), list(map(add, xs)), list(map(add, xs, xs)), list(map(star, xs, xs)))
print([list(g) for g in map(gen, xs)], list(map(outer(5), xs)), list(map(capture, xs)), list(map(lambda v: -v, xs)))
print(list(filter(lambda v: v > 1, xs)), list(filter(None, [0, 1, "", "a"])), list(map(str, xs)), list(map(Num, xs)))
print(sorted(xs, key=lambda v: -v), sorted(xs, key=add), min(xs, key=double), max(xs, key=outer(-1)))
print(sorted(["b", "A", "c"], key=str.lower), list(map(a.__eq__, [b, c])), list(map(Num.__repr__, [a])))
try:
    list(map(double, xs, strict=True))
except TypeError as e:
    print("TypeError", e)
try:
    list(map(add, xs, [1], strict=True))
except ValueError as e:
    print("ValueError", e)
try:
    sorted(xs, key=lambda v: 1 / (v - 1))
except ZeroDivisionError as e:
    print("ZeroDivisionError", e)


# Calls made inside calls made from native code.
def nested_key(v):
    return sorted([v, -v, 0], key=lambda w: -w)[0]


print(sorted([2, -3, 1], key=nested_key), list(map(lambda v: list(map(double, [v, v])), xs)))


# User iterators and containers: __next__, __iter__ as a generator,
# __getitem__ to the end, __contains__.
class Countdown:
    def __init__(self, n):
        self.n = n

    def __iter__(self):
        return self

    def __next__(self):
        if self.n <= 0:
            raise StopIteration("done")
        self.n -= 1
        return self.n


class Bag:
    def __init__(self, items):
        self.items = items

    def __iter__(self):
        for x in self.items:
            yield x * 10

    def __contains__(self, x):
        return x in self.items


class Seq:
    def __getitem__(self, i):
        if i >= 3:
            raise IndexError(i)
        return i * i


print(list(Countdown(4)), sum(Countdown(5)), list(Bag([1, 2])), 2 in Bag([1, 2]), 5 in Bag([1]), list(Seq()), 4 in Seq())


# The frame a dunder runs in sees its caller; an exception in one shows
# both frames; tracing sees the call.
class Where:
    def __eq__(self, other):
        return sys._getframe(1).f_code.co_name


def compare_here():
    return Where() == 1


print(compare_here())


class Deep:
    def __lt__(self, other):
        raise RuntimeError("deep")


def sort_them():
    return sorted([Deep(), Deep()])


try:
    sort_them()
except RuntimeError as e:
    tb = e.__traceback__
    names = []
    while tb is not None:
        names.append(tb.tb_frame.f_code.co_name)
        tb = tb.tb_next
    print("RuntimeError", e, names)

events = []


def tracer(frame, event, arg):
    if event in ("call", "return"):
        events.append((event, frame.f_code.co_name))
    return tracer


sys.settrace(tracer)
a == b
len(c)
list(map(double, [1]))
sys.settrace(None)
print(events)


# Recursion through a dunder ends in RecursionError. (A lower limit: under
# `loup run` the Loup interpreter's own stack runs out before 1000 such
# frames, usersguide/loup-notes.md #29.)
class Loop:
    def __eq__(self, other):
        return self == other


limit = sys.getrecursionlimit()
sys.setrecursionlimit(200)
try:
    Loop() == Loop()
except RecursionError:
    print("RecursionError")
finally:
    sys.setrecursionlimit(limit)
