# Method calls with positional arguments (the VM's CALL_METHOD), which
# keep a place under the receiver for the method (PUSH_NULL): plain
# methods, staticmethods and classmethods through an instance or the
# class, functions called through their class, the builtin methods the VM
# calls itself, the general way, and calls the stack is unwound through.
import sys


class Calls:
    def __init__(self, tag):
        self.tag = tag

    def none(self):
        return self.tag

    def one(self, a):
        return (self.tag, a)

    def two(self, a, b):
        return (self.tag, a, b)

    def three(self, a, b, c):
        return (self.tag, a, b, c)

    @staticmethod
    def s0():
        return "s0"

    @staticmethod
    def s1(a):
        return ("s1", a)

    @staticmethod
    def s2(a, b):
        return ("s2", a, b)

    @staticmethod
    def s3(a, b, c):
        return ("s3", a, b, c)

    @classmethod
    def c1(cls, a):
        return (cls.__name__, a)

    @classmethod
    def c2(cls, a, b):
        return (cls.__name__, a, b)


class Sub(Calls):
    def one(self, a):
        return ("sub",) + super().one(a)

    def two(self, a, b):
        return ("sub2",) + Calls.two(self, a, b)


def plain_static_class():
    c = Calls("c")
    s = Sub("s")
    print(c.none(), c.one(1), c.two(1, 2), c.three(1, 2, 3))
    print(c.s0(), c.s1(1), c.s2(1, 2), c.s3(1, 2, 3))
    print(Calls.s0(), Calls.s1(1), Calls.s2(1, 2), Calls.s3(1, 2, 3))
    print(c.c1(1), c.c2(1, 2), Sub.c1(1), s.c2(1, 2))
    print(s.one(1), s.two(1, 2), Calls.one(s, 9), Calls.three(c, 1, 2, 3))
    # Results used in larger expressions, nested calls as arguments, calls
    # on receivers that are not locals.
    pair = [c, s]
    print(c.one(s.one(c.none())), pair[1].two(c.s1(0), Calls.c1(2)), len(c.three(1, 2, 3)) + len(s.one(4)))
    total = 0
    for i in range(1000):
        total += c.one(i)[1] + Calls.s1(i)[1] + s.c1(i)[1]
    print(total)


plain_static_class()


def builtin_methods():
    xs = [3, 1, 2]
    d = {"a": 1}
    st = {1, 2}
    s = "a-b-c"
    xs.append(4)
    popped = xs.pop()
    got = d.get("a")
    missing = d.get("z", "dflt")
    st.add(3)
    st.discard(1)
    parts = s.split("-")
    up = s.upper()
    print(xs, popped, got, missing, sorted(st), parts, up, s.replace("-", "+", 1), s.startswith("a"))

    def gen():
        got = yield "first"
        while True:
            try:
                got = yield ("got", got)
            except ValueError as exc:
                got = "thrown " + str(exc)

    g = gen()
    first = g.send(None)
    second = g.send(5)
    third = g.throw(ValueError("v"))
    closed = g.close()
    print(first, second, third, closed)
    # Many in a row, the values used: the stack stays as it was.
    acc = []
    for i in range(500):
        acc.append(d.get("a", 0) + xs.index(1) + len(s.split("-")))
    print(sum(acc), len(acc), acc[-1])


builtin_methods()


class Odd:
    """
        Methods found other ways than on the class: an instance's own
        function, __getattr__, a callable class attribute.
    """

    class Caller:
        def __call__(self, *args):
            return ("caller", args)

    via_call = Caller()

    def __init__(self):
        self.own = lambda a: ("own", a)

    def __getattr__(self, name):
        def made(*args):
            return ("made", name, args)
        return made


class Meta(type):
    def meta_method(cls, a):
        return ("meta", cls.__name__, a)


class WithMeta(metaclass=Meta):
    @staticmethod
    def st(a):
        return ("st", a)


class Guarded:
    def __getattribute__(self, name):
        if name == "secret":
            return lambda a: ("guarded", a)
        return object.__getattribute__(self, name)

    def plain(self, a):
        return ("plain", a)


def other_ways():
    o = Odd()
    print(o.own(1), o.anything(1, 2), o.via_call(3), WithMeta.meta_method(4), WithMeta.st(5))
    g = Guarded()
    print(g.secret(1), g.plain(2))
    import math
    print(math.sqrt(16.0), math.pow(2, 3), str.upper("x"), "-".join(["a", "b"]))
    print(sys._getframe(0).f_code.co_name)


other_ways()


class Raises:
    def boom(self, a):
        raise ValueError("boom " + str(a))

    def ok(self, a):
        return a


def bad_arg():
    raise KeyError("in the argument")


def unwinding():
    r = Raises()
    caught = []
    for i in range(50):
        try:
            r.ok(r.boom(i))
        except ValueError as exc:
            caught.append(str(exc))
        try:
            r.ok(bad_arg())
        except KeyError as exc:
            caught.append(str(exc))
        try:
            Calls.s2(i, bad_arg())
        except KeyError as exc:
            caught.append("s2 " + str(exc))
    print(len(caught), caught[:3], caught[-1])
    try:
        none = None
        none.method(1)
    except AttributeError as exc:
        print("AttributeError", exc)
    try:
        later.method(1)
    except UnboundLocalError as exc:
        print("UnboundLocalError", exc)
    later = r
    # The values around a failed call are still right.
    x = [1, 2]
    try:
        y = x.index(1) + r.boom(0)
    except ValueError:
        y = x.index(2) + r.ok(10)
    print(y, later.ok("after"))


unwinding()


def with_yield():
    c = Calls("y")
    got = c.two((yield "a"), (yield "b"))
    yield got
    yield c.one((yield from iter(["c"])))


def run_with_yield():
    g = with_yield()
    out = [next(g), g.send(1), g.send(2), next(g), g.send(None)]
    print(out)


run_with_yield()


def deep(o, n):
    if n == 0:
        return 0
    return 1 + o.step(n)


class Deep:
    def step(self, n):
        return deep(self, n - 1)


def recursion():
    print(deep(Deep(), 200))
    try:
        deep(Deep(), 100000)
    except RecursionError:
        print("RecursionError")


recursion()


# Line events around method calls. (One line each: a call over several
# lines reports the receiver's line again at the call in the VM, and the
# tree walker reports no lines inside an expression; both predate the
# place for the method.)
def traced():
    c = Calls("t")
    r = c.two(1, Calls.s1(2))
    q = c.one(r)
    return r, q


events = []


def tracer(frame, event, arg):
    if frame.f_code.co_name == "traced" and event == "line":
        events.append(frame.f_lineno - frame.f_code.co_firstlineno)
    return tracer


sys.settrace(tracer)
traced_value = traced()
sys.settrace(None)
print(events, traced_value)

# Calls seen by sys.monitoring (the VM then makes them the general way).
mon = sys.monitoring
TOOL = 3
seen = []


def on_call(code, offset, callable_, arg0):
    name = getattr(callable_, "__name__", type(callable_).__name__)
    if name in ("one", "s1", "c1", "append", "get"):
        seen.append(name)


def monitored():
    c = Calls("m")
    xs = []
    d = {"k": 1}
    a = c.one(1)
    b = c.s1(2)
    e = Calls.c1(3)
    xs.append(d.get("k"))
    return a, b, e, xs


mon.use_tool_id(TOOL, "case")
mon.register_callback(TOOL, mon.events.CALL, on_call)
mon.set_events(TOOL, mon.events.CALL)
mon_value = monitored()
mon.set_events(TOOL, 0)
mon.register_callback(TOOL, mon.events.CALL, None)
mon.free_tool_id(TOOL)
print(seen, mon_value, monitored())
