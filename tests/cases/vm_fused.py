# The VM's fused instructions (a local with a local or a constant, then an
# operation, a store or a branch) and every way out of them.
import sys


def arith(a, b):
    x = a + b
    y = a - 1
    z = b * 3
    q = a // 2
    r = a % 7
    a += 1
    b -= a
    return x, y, z, q, r, a, b


def compare(a, b):
    out = []
    if a < b:
        out.append("lt")
    if a <= 2:
        out.append("le2")
    if a == b:
        out.append("eq")
    if a != 0:
        out.append("ne0")
    if a > b:
        out.append("gt")
    if a >= 10:
        out.append("ge10")
    t = a < b
    u = a is b
    v = a in (1, 2, 3)
    return out, t, u, v


def moves(a, b):
    x = a
    y = 1
    z = b if a else y
    w = a if not a else 7
    x, y = y, x
    return x, y, z, w


def loops(n):
    total = 0
    i = 0
    while i < n:
        total += i * 2 % 7
        i += 1
    for j in range(n):
        total -= j
    for k in [3, 4, 5]:
        total = total + k
    for m in range(10, 0, -3):
        total = total * 2 - m
    return total, i


print("== ints")
print(arith(7, 5), arith(-7, 5), arith(0, 0), arith(1, -1))
print(compare(1, 2), compare(2, 1), compare(10, 10), compare(0, 0))
print(moves(1, 2), moves(0, 2), moves([], "s"))
print(loops(0), loops(1), loops(25))

print("== overflow goes to big ints, zero and negative division to the general path")
big = 2 ** 62
print(arith(big, big)[:3], arith(-big, -big)[:3], arith(big * 2, 3)[2], arith(3037000500, 3037000500)[2])
print(arith(-7, 2)[3:5], arith(7, -2)[2:5], (-7) % 7)
for bad in ((1, 0),):
    def div(a, b):
        return a // b

    def mod(a, b):
        c = a % b
        return c
    for fn in (div, mod):
        try:
            fn(*bad)
        except ZeroDivisionError as e:
            print(fn.__name__, type(e).__name__, e)

print("== other types take the same instructions")


class Num:
    def __init__(self, v):
        self.v = v

    def __add__(self, other):
        return ("add", self.v, other)

    def __radd__(self, other):
        return ("radd", other, self.v)

    def __sub__(self, other):
        return ("sub", self.v, other)

    def __rsub__(self, other):
        return ("rsub", other, self.v)

    def __mul__(self, other):
        return ("mul", self.v, other)

    def __floordiv__(self, other):
        return 1

    def __mod__(self, other):
        return 2

    def __iadd__(self, other):
        self.v += other
        return self

    def __lt__(self, other):
        print("lt called")
        return False

    def __eq__(self, other):
        print("eq called")
        return True

    __hash__ = None


def add(a, b):
    c = a + b
    return c


def lt(a, b):
    if a < b:
        return "yes"
    return "no"


n = Num(4)
print(add(n, 1), add(1, n), add(1.5, 2), add("a", "b"), add(True, True), add([1], [2]), add(2, 2.5))
print(lt(n, 1), lt(1.0, 2), lt("a", "b"), lt(True, 2), lt(2, True), lt((1,), (2,)))
r = arith(1.5, 2)
print(r)
m = Num(1)
res = arith(m, 3)
print(res[0], res[1], res[2], res[5].v)
for args in ((1, "x"), ("x", 1), (None, 1)):
    for fn in (add, lt):
        try:
            print(fn(*args))
        except TypeError as e:
            print(fn.__name__, "TypeError:", e)

print("== an unbound local in a fused position")


def unbound(flag):
    if flag:
        a = 1
    b = 2
    try:
        c = a + b
    except UnboundLocalError as e:
        return str(e)
    d = a
    return c, d


print(unbound(True), unbound(False))


def deleted():
    a = 1
    del a
    try:
        x = a
    except UnboundLocalError as e:
        return str(e)


print(deleted())

print("== tracing sees every line of fused code")
seen = []


def tracer(frame, event, arg):
    if frame.f_code.co_name in ("traced", "loops"):
        seen.append((event, frame.f_lineno - frame.f_code.co_firstlineno))
    return tracer


def traced(a, b):
    x = a + b
    y = a
    if x < y:
        y = 1
    while a < b:
        a += 1
    return x, y, a


sys.settrace(tracer)
got = traced(1, 4)
sys.settrace(None)
print(got)
print(seen)

if hasattr(sys, "monitoring"):
    mon = sys.monitoring
    TOOL = 3
    events = []
    mon.use_tool_id(TOOL, "fused")
    code = traced.__code__

    def on_line(co, line):
        events.append(("line", line - co.co_firstlineno))

    def on_branch(co, src, dst):
        events.append("branch")

    def on_instr(co, off):
        events.append("i")

    mon.register_callback(TOOL, mon.events.LINE, on_line)
    mon.register_callback(TOOL, mon.events.BRANCH_LEFT, on_branch)
    mon.register_callback(TOOL, mon.events.BRANCH_RIGHT, on_branch)
    mon.set_local_events(TOOL, code, mon.events.LINE | mon.events.BRANCH_LEFT | mon.events.BRANCH_RIGHT)
    print(traced(2, 4))
    mon.set_local_events(TOOL, code, 0)
    print([e for e in events if e != "branch"], events.count("branch"))
    events.clear()
    mon.register_callback(TOOL, mon.events.INSTRUCTION, on_instr)
    mon.set_local_events(TOOL, code, mon.events.INSTRUCTION)
    print(traced(2, 4))
    mon.set_local_events(TOOL, code, 0)
    mon.free_tool_id(TOOL)
    print(traced(5, 5), traced(-1, 1))

print("== generators and closures")


def gen(n):
    i = 0
    while i < n:
        j = i * i
        yield j
        i += 1


def outer(a):
    def inner(b):
        c = a + b
        return c
    return inner


print(list(gen(5)), outer(3)(4), outer("x")("y"))

print("--- chains of int operations")


class MyInt(int):
    def __add__(self, other):
        return "MyInt.__add__"


def chain(a, b, c):
    r1 = a * 2 % 7
    r2 = a + b - c + 1
    r3 = a * b * c
    r4 = a // 3 * 3 + a % 3
    r5 = (a + b) * c
    pushed = [a * 2 + 1, b - a - c]
    return r1, r2, r3, r4, r5, pushed


for args in ((5, 3, 2), (0, 0, 0), (1023, 1, 1), (-5, 3, 2), (2 ** 31, 3, 2), (2 ** 62, 2 ** 62, 1), (9223372036854775807, 1, 0),
             (-9223372036854775807, -1, 5), (True, 2, 3), (MyInt(4), 1, 2), (4, MyInt(1), 2), (2.5, 1, 2), (4, 1.5, 2), (3, 4, 10 ** 20)):
    try:
        print(args, chain(*args))
    except Exception as e:
        print(args, type(e).__name__, e)


def chain_consts(n):
    a = n * 3 - 1 + 2
    b = n % 5 * 2.5
    c = n // 2 // 0
    return a, b, c


for n in (4, -4, 2 ** 40):
    try:
        print(n, chain_consts(n))
    except ZeroDivisionError as e:
        print(n, "ZeroDivisionError", e)


def long_chain(i):
    total = 0
    k = 0
    while k < i:
        total += k * 2 % 7
        k += 1
    return total, k * k * k * k * k


print(long_chain(1000), long_chain(0))


def multiline(a, b):
    r = (a
         * 2
         + b)
    return r


calls = []


def call_tracer(frame, event, arg):
    if frame.f_code.co_name == "multiline":
        calls.append(event)
    return call_tracer


print(multiline(3, 4))
sys.settrace(call_tracer)
print(multiline(3, 4), multiline(10, -3), long_chain(5))
sys.settrace(None)
print(calls[0], calls[-1], calls.count("call"), calls.count("return"))
