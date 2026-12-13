# Slices with no step, which the compiler makes BINARY_SLICE (no slice
# object) and the VM cuts itself for strs, lists and tuples; calls of
# functions with plain parameters and then *args, whose tuple the VM
# packs where the arguments are; and re's Match methods, which read group
# 0 and int groups in range directly: each next to the general path.
import re
import sys

s = "héllo wörld"
l = [0, 1, 2, 3, 4, 5]
t = (0, 1, 2, 3, 4, 5)
b = b"bytes!"
ba = bytearray(b"array")
r = range(10)
bounds = [None, 0, 1, 3, -1, -3, 6, 100, -100, True, False, 2 ** 70, -(2 ** 70)]
for seq in (s, l, t, b, ba, r, "", [], ()):
    out = []
    for lo in bounds:
        for hi in bounds:
            out.append(seq[lo:hi])
            out.append(seq[lo:])
            out.append(seq[:hi])
    print(type(seq).__name__, len(out), out[:12], out[-6:])
print(s[:], s[2:4], s[-3:], s[:-3], s[4:2], l[:], l[1:-1], t[2:2])

# a tuple sliced whole is the tuple itself; a list never is
print(t[:] is t, t[0:6] is t, t[-100:100] is t, t[0:5] is t, t[None:None] is t, l[:] is l)
u = (1,)
print(u[0:] is u, u[:1] is u, u[1:] == ())


class Idx:
    def __init__(self, v):
        self.v = v

    def __index__(self):
        print("index", self.v)
        return self.v


print(s[Idx(1):Idx(3)], l[Idx(2):], t[:Idx(-2)])


class Seq:
    def __getitem__(self, k):
        return ("getitem", type(k).__name__, k.start, k.stop, k.step)


q = Seq()
print(q[1:2], q[:], q["a":], q[:None], q[1:2:3], q[1:2:None])


class MyStr(str):
    def __getitem__(self, k):
        return "MyStr" + repr(k)


class SubList(list):
    pass


print(MyStr("abc")[1:2], type(SubList([1, 2, 3])[1:]).__name__, SubList([1, 2, 3])[1:])
print(type(str.__getitem__(MyStr("abc"), slice(0, 2))).__name__)

log = []


def v(x, tag):
    log.append(tag)
    return x


print(v(l, "obj")[v(1, "lo"):v(3, "hi")], log)

d = {slice(1, 2): "slice key"}
print(d[1:2])
try:
    d[2:3]
except KeyError as e:
    print("KeyError", e)
for bad in (lambda: 5[1:2], lambda: None[:], lambda: s[1.5:], lambda: l["a":], lambda: t[:[]]):
    try:
        bad()
    except TypeError as e:
        print("TypeError", e)

x = [1, 2, 3, 4]
x[1:3] = ["a"]
print(x)
x[1:2] += ["b", "c"]
print(x)
del x[:1]
print(x)
y = "abcdef"
y = y[1:] + y[:1]
print(y, [c[1:] for c in ("ab", "cd")], (lambda z: z[-2:])("xyz"))


def gen():
    yield "abc"[1:]
    yield [1, 2, 3][:-1]


print(list(gen()))
print(memoryview(b"abcdef")[1:3].tobytes(), "abc"[sys.maxsize:], "abc"[-sys.maxsize:1])
import array
print(array.array("i", [1, 2, 3])[1:])

# --- calls of functions with plain parameters and then *args, packed
# where the arguments are (vmStarOnly), next to those that bind generally
def f0(*args):
    return args


def f2(a, b, *rest):
    return a, b, rest


def fdef(a, b=2, *rest):
    return a, b, rest


def fpos(a, /, *rest):
    return a, rest


def fkw(a, *rest, k=0):
    return a, rest, k


def fdk(a, *rest, **kw):
    return a, rest, kw


print(f0(), f0(1), f0(1, 2, 3), f0(*[4, 5]), f2(1, 2), f2(1, 2, 3, 4), fdef(1), fdef(1, 5), fdef(1, 5, 6))
print(fpos(1), fpos(1, 2), fkw(1, 2, 3), fkw(1, 2, k=3), fdk(1, 2, x=3), f2(1, b=2), f2(*range(5)))
for bad in (lambda: f2(1), lambda: f2(), lambda: f2(1, 2, a=3), lambda: fpos(a=1), lambda: f0(x=1)):
    try:
        bad()
    except TypeError as e:
        print("TypeError", e)


class C:
    def __init__(self, first, *more):
        self.first = first
        self.more = more

    def m(self, *args):
        return self.first, args

    @staticmethod
    def s(*args):
        return args

    @classmethod
    def k(cls, x, *args):
        return cls.__name__, x, args


class AllArgs:
    def __init__(*args):
        args[0].got = args[1:]


c = C(1, 2, 3)
print(c.first, c.more, C(9).more, c.m(), c.m(4, 5), C.m(c, 6), c.s(), c.s(7), C.k(1, 2), c.k(3))
print(AllArgs(1, 2).got, AllArgs().got)


def outer(*args):
    def inner():
        return args, len(args)
    return inner()


def rec(n, *acc):
    if n == 0:
        return acc
    return rec(n - 1, n, *acc)


def gen(*args):
    yield from args


def frame_args(a, *args):
    import sys
    f = sys._getframe()
    return sorted(f.f_locals), f.f_locals["args"], f.f_code.co_flags & 4 != 0


def boom(a, *args):
    raise ValueError(args)


print(outer(), outer(1, 2), rec(4), list(gen(1, 2)), frame_args(1, 2, 3), (lambda *a: a)(1, 2))
try:
    boom(1, 2, 3)
except ValueError as e:
    tb = e.__traceback__
    while tb.tb_next is not None:
        tb = tb.tb_next
    print("ValueError", e, tb.tb_frame.f_code.co_name, sorted(tb.tb_frame.f_locals))
t = (1, 2)
print(f0(*t) == t, f0(*t) is t, type(f0()).__name__, f0() == ())


# --- re's Match methods: group 0 and int groups in range read directly


class I(int):
    def __le__(self, other):
        print("I.__le__ called")
        return int(self) <= other

    def __ge__(self, other):
        print("I.__ge__ called")
        return int(self) >= other


class Ix:
    def __index__(self):
        return 2


m = re.compile(r"(?P<a>\w)(\d)?(x)?").search("-- b1 --")
for args in [(), (0,), (1,), (2,), (3,), (True,), (False,), (I(1),), ("a",), (1, 2), (0, "a", 3)]:
    print(args, repr(m.group(*args)))
for g in [0, 1, 2, 3, True, I(2), "a"]:
    print(repr(g), repr(m[g]), m.start(g), m.end(g), m.span(g))
print(m.start(), m.end(), m.span(), m.groups(), m.groups("d"), m.groupdict(), m.lastindex, m.lastgroup, m.regs)
for bad in [-1, 4, 99, 2 ** 70, -(2 ** 70), "nope", 1.0, None, [1]]:
    for fn in (m.group, m.__getitem__, m.start, m.end, m.span):
        try:
            fn(bad)
            print("no error", fn.__name__, repr(bad))
        except IndexError as e:
            print("IndexError", fn.__name__, e)
        except TypeError as e:
            print("TypeError", fn.__name__, e)
mb = re.compile(rb"(a)(b)?").match(b"ac")
print(mb.group(), mb.group(1), mb.group(2), mb[0], mb.span(2), mb.start(1), mb.end(0))
e = re.compile(r"").match("")
print(repr(e.group()), e.span(), e.start(), e.end(), repr(e[0]))
mm = re.compile(r"(\w)(\w)").match("héllo")
print(mm.group(), mm.group(2), mm.span(2), mm[1])
it = [x.group(1) + x[2] + str(x.start(2)) for x in re.finditer(r"(\w)(\d)", "a1 b2 c3")]
print(it)
print("Ix", m.group(Ix()), m[Ix()], m.span(Ix()), m.start(Ix()), m.end(Ix()))
