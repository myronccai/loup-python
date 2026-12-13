# The direct paths the VM takes for common lookups, next to the cases
# that must still go the general way: defaults filled from a list kept in
# parameter order (PyFunction.pdefs) and what changes them, attributes of
# a plain module (Interp.getAttrOpt) and of module subclasses, lazy names
# and module __getattr__, isinstance's exact-type answer before
# __instancecheck__, instance stores of __dict__ and __weakref__ (which no
# longer mark every class as having properties), the regex VM kept per
# pattern (an __index__ that matches with the same pattern while it is
# read), and generators and coroutines made from the caller's stack.
import re
import sys
import threading
import types
import weakref


def show(f):
    try:
        print("ok", repr(f()))
    except Exception as e:
        print(type(e).__name__ + ":", e)


print("--- defaults")


def f(a, b=1, c=2, d=3):
    return (a, b, c, d)


print(f(0), f(0, 9), f(0, 9, 8), f(0, 9, 8, 7))
print(f(0, d=5), f(a=0, c=6), f(0, 1, d=4))
f.__defaults__ = (10, 20)
print(f(0, 1), f(0, 1, 2), f(0, 1, c=5))
show(lambda: f(0))
show(lambda: f(0, c=5))
f.__defaults__ = (4, 5, 6)
print(f(0), f(0, d=1))
f.__defaults__ = None
show(lambda: f(0, 1, 2))
print(f(0, 1, 2, 3))
f.__defaults__ = (7, 8, 9, 10)
print(f(), f(c=0))
del f.__defaults__
show(lambda: f(1))


def g(a, b=[]):
    b.append(a)
    return b


print(g(1), g(2), g(3, []))


class C:
    def __init__(self, x, y=0, z=None):
        self.v = (x, y, z)

    def m(self, p, q="q"):
        return (p, q)


print(C(1).v, C(1, 2).v, C(1, z=3).v, C(1).m(5), C(1).m(5, q=6))
C.__init__.__defaults__ = ("Y", "Z")
print(C(1).v, C(1, z=0).v)


def kwo(a, *, b=2, c):
    return (a, b, c)


print(kwo(1, c=3))
kwo.__kwdefaults__ = {"b": 2, "c": 9}
print(kwo(1), kwo(1, b=0))
kwo.__kwdefaults__ = {"c": 9}
show(lambda: kwo(1))


def gdef(n=3, step=1):
    i = 0
    while i < n:
        yield i
        i += step


print(list(gdef()), list(gdef(5, 2)), list(gdef(step=2)))
gdef.__defaults__ = (2, 1)
print(list(gdef()))

print("--- modules")
mod = types.ModuleType("mod")
mod.x = 1
mod.f = lambda: "f"
print(mod.x, mod.f(), mod.__name__)
mod.x = 2
del mod.f
show(lambda: mod.f)
mod.__getattr__ = lambda name: "dyn-" + name
print(mod.x, mod.missing)


class MyMod(types.ModuleType):
    @property
    def x(self):
        return "prop"


mm = MyMod("mm")
mm.__dict__["x"] = "dict"
print(mm.x)
mod.__class__ = MyMod
print(mod.x)
print(sys.maxsize > 0, re.compile is re.compile, type(sys.path).__name__)
b = __builtins__
print(type(b).__name__, (b.len if hasattr(b, "len") else b["len"])("abc"))

print("--- isinstance")


class Meta(type):
    def __instancecheck__(cls, obj):
        print("check", type(obj).__name__)
        return obj == "yes"


class K(metaclass=Meta):
    pass


k = K()
print(isinstance(k, K), isinstance("yes", K), isinstance("no", K))
print(isinstance(True, int), isinstance(1, bool), isinstance(int, type), isinstance(K, Meta), isinstance(K, type))
print(isinstance([], list), isinstance((), (list, tuple)), isinstance(None, type(None)), isinstance(1.0, int))


class Fake:
    @property
    def __class__(self):
        return int


print(isinstance(Fake(), int), isinstance(Fake(), Fake), type(Fake()).__name__)

print("--- __dict__ and __weakref__")


class P:
    pass


o = P()
o.a = 1
show(lambda: o.__weakref__)
show(lambda: setattr(o, "__weakref__", 1))
r = weakref.ref(o)
print(o.__weakref__ is r)
o.__dict__["__weakref__"] = 5
print(o.__weakref__ is r, sorted(o.__dict__))
o.__dict__ = {"b": 2}
print(o.b, hasattr(o, "a"))


class S:
    __slots__ = ("a",)


s = S()
s.a = 3
show(lambda: setattr(s, "__weakref__", 1))
show(lambda: setattr(s, "b", 1))


class W:
    @property
    def __weakref__(self):
        return "mine"

    __dict__ = property(lambda self: {"fake": True})


w = W()
w.v = 1
print(w.__weakref__, w.v, w.__dict__)
show(lambda: setattr(w, "__weakref__", 2))

print("--- regex")
pat = re.compile(r"(\d+)")


class Pos:
    def __index__(self):
        m = pat.search("zz 42")
        print("inner", m.group(1), m.span())
        return 1


print(pat.search("a 7 b", Pos()).span(), pat.search("a 7 b", Pos(), 4))
print(pat.match("99x").group(), pat.fullmatch("123").group(), pat.findall("1 2 3"), pat.sub("#", "a1b22"))
print([m.span() for m in pat.finditer("1 22 333")], pat.split("a1b2c"), pat.subn(r"<\1>", "x1y2", 1))
results = []


def worker(t):
    p = re.compile(r"(\w)(\d)")
    out = []
    for i in range(200):
        m = p.search("ab%dc%d" % (i % 10, t))
        out.append(m.group(0))
    results.append((t, len(set(out)), out[0]))


# (Under `loup run`, where no thread can start, the workers run in turn.)
ts = [threading.Thread(target=worker, args=(t,)) for t in range(3)]
for i, t in enumerate(ts):
    try:
        t.start()
    except RuntimeError:
        ts[i] = None
        worker(i)
for t in ts:
    if t is not None:
        t.join()
print(sorted(results))
show(lambda: pat.search("1", 1 << 70))
show(lambda: pat.search("1", 0, "x"))

print("--- generators and coroutines")


def gen(a, b):
    yield a
    yield b


def outer():
    x = 5
    return list(gen(x, x + 1)), list(gen(b=1, a=0))


print(outer())


async def co(a, b=2):
    return a + b


def run(c):
    try:
        c.send(None)
    except StopIteration as e:
        return e.value


async def many():
    t = 0
    for i in range(5):
        t += await co(i)
        t += await co(i, b=0)
    return t


print(run(many()), run(co(1)), run(co(1, 5)))
c1 = co(1)
print(c1.cr_frame.f_locals, c1.cr_code.co_name)
c1.close()
gg = gen(1, 2)
print(gg.gi_frame.f_locals, next(gg), gg.gi_frame.f_lineno)


def cellgen(a):
    def inner():
        return a
    yield inner()
    a += 1
    yield inner()


print(list(cellgen(3)))

print("--- regex results made natively, and what is not")


class S(str):
    pass


class Idx:
    def __init__(self, v):
        self.v = v

    def __index__(self):
        return self.v


def desc(m):
    if m is None:
        return None
    return (type(m).__name__, m.span(), m.group(), m.groups(), m.pos, m.endpos, type(m.string).__name__, m.re.pattern)


w = re.compile(r"(\w)(\d)?")
text = "a1 b c3 d"
for meth in ("match", "search", "fullmatch", "prefixmatch"):
    f = getattr(w, meth)
    print(meth, desc(f(text)), desc(f(text, 3)), desc(f(text, 3, 4)), desc(f("a1", 0)))
    print(" ", desc(f(text, -5)), desc(f(text, 50)), desc(f(text, 2, -1)), desc(f(text, 5, 2)))
    print(" ", desc(f(S(text))), desc(f(text, True)), desc(f(text, Idx(3))), desc(f(text, 0, Idx(2))))
    show(lambda: f(text, 1 << 70))
    show(lambda: f(text, "1"))
    show(lambda: f(b"a1"))
    show(lambda: f(text, 0, 1.5))
wb = re.compile(rb"(\w)(\d)?")
print(desc(wb.match(b"a1 b")), desc(wb.search(bytearray(b"  c3"))), desc(wb.fullmatch(memoryview(b"d"))))
m = w.search("xx é9 yy", 1)
print(desc(m), m.start(2), m.end(), m[0], m.regs, m.lastindex, m.expand(r"<\2\1>"))
print([desc(m) for m in w.finditer(text)], [desc(m) for m in w.finditer(text, 2, 7)], [desc(m) for m in w.finditer(S(text))])
print("findall", w.findall(text), re.findall(r"\w", text), re.findall(r"(\w)", text), re.findall(r"(\w)(\d)(x)?", text))
print(" ", w.findall(text, 3), w.findall(text, 3, 5), w.findall(text, 6, 2), w.findall(text, -3, 100), re.findall(r"", "ab"), re.findall(r"\b", "a b"))
print(" ", w.findall(S(text)), w.findall(text, Idx(5)), wb.findall(b"q7 r"), re.findall(r"(é)(\d)?", "é1 é"), re.findall(r"x*", "axxb"))
show(lambda: w.findall(text, 1 << 70))
show(lambda: w.findall(123))
show(lambda: w.findall(b"a1"))
print("sub", w.sub("_", text), w.sub("", text), w.sub(r"[\2\1]", text), w.sub(r"\n", "a1"), w.sub(r"\g<1>-", text, 2), w.subn("#", text, 1))
print(" ", re.sub(r"a|", "-", "baac"), re.sub("x", r"\\", "axb"), re.sub("x", "é\t", "axb"), wb.sub(b"!", b"a1 b"), w.sub("_", S(text)))
show(lambda: w.sub(r"\q", text))
show(lambda: w.sub(r"\3", text))
show(lambda: w.sub(1, text))
print(w.split(text), w.split(S(text), 1), re.split(r"\s", text))
print([type(x).__name__ for x in (re.sub("y", S("a"), S("xyz")), re.sub("y", S("a"), "xyz"), re.sub("y", "a", S("xyz")), re.sub("q", "a", S("xyz")))])
