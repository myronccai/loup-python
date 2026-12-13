# Assignments of two or three values to as many targets (`a, b = b, a`),
# which the bytecode compiler makes with SWAP and no tuple
# (Compiler.cSwapAssign), next to those it still builds and unpacks: the
# order the values are evaluated and the targets stored in, repeated
# names, attribute, subscript, nested and starred targets, a namespace
# that records its stores, and an exception before any store. Also
# hasattr(), which the VM calls itself (FN_HASATTR).
import sys


def errors(*calls):
    for call in calls:
        try:
            print("ok", repr(call()))
        except Exception as e:
            print(type(e).__name__ + ":", e)


def trace(tag, v):
    print("eval", tag)
    return v


print("--- swaps")
a, b = 1, 2
a, b = b, a
print(a, b)
x, y, z = 1, 2, 3
x, y, z = z, x, y
print(x, y, z)
[p, q] = "pq"
p, q = q, p
print(p, q)
f0, f1 = 0, 1
for _ in range(10):
    f0, f1 = f1, f0 + f1
print(f0, f1)


def inner():
    u, v = 5, 6
    u, v = v, u
    w, u, v = u, v, w0 if False else 9
    return (u, v, w)


print(inner())

print("--- order")
a, b = trace("a", 1), trace("b", 2)
a, b, c = trace("c", 3), trace("d", 4), trace("e", 5)
print(a, b, c)
a, a = 1, 2
print(a)
a, b, a = 1, 2, 3
print(a, b)


class Rec:
    def __setattr__(self, name, value):
        print("set", name, value)
        object.__setattr__(self, name, value)


r = Rec()
r.x, r.y = 1, 2
r.y, r.x = r.x, r.y
print(r.x, r.y)


class LogList(list):
    def __setitem__(self, i, v):
        print("setitem", i, v)
        super().__setitem__(i, v)


ll = LogList([0, 0, 0])
i = 0
ll[i], i = 7, 2
print(ll, i)
i, ll[i] = 1, 8
print(ll, i)
ll[0], ll[1], ll[2] = ll[2], ll[0], ll[1]
print(ll)


class Ns(dict):
    def __setitem__(self, k, v):
        if not k.startswith("__"):
            print("ns", k, v)
        super().__setitem__(k, v)


class Meta(type):
    @classmethod
    def __prepare__(mcs, name, bases):
        return Ns()


class InBody(metaclass=Meta):
    m, n = 1, 2
    n, m = m, n


print(InBody.m, InBody.n)

print("--- nested and starred")
(a, b), c = (1, 2), 3
print(a, b, c)
a, (b, c) = 1, [2, 3]
print(a, b, c)
a, *b = 1, 2, 3
print(a, b)
*a, b = [1, 2]
print(a, b)
a, b = [*range(2)]
print(a, b)
a, b, c, d = 1, 2, 3, 4
d, c, b, a = a, b, c, d
print(a, b, c, d)
errors(lambda: exec("a, b = 1, 2, 3"), lambda: exec("a, b, c = 1, 2"), lambda: exec("(a, b), c = 1, 2"))


def boom():
    raise ValueError("boom")


a, b = 0, 0
try:
    a, b = 5, boom()
except ValueError as e:
    print("ValueError", e, a, b)


def gen():
    a, b = yield 1, 2
    yield (a, b)


g = gen()
print(next(g), g.send(("s", "t")))


def lines():
    a, b = (
        1,
        2,
    )
    return sys._getframe().f_lineno, a, b


print(lines())

print("--- hasattr")


class H:
    cls_attr = 1

    def __init__(self):
        self.own = 2

    @property
    def broken(self):
        raise AttributeError("no")

    @property
    def other(self):
        raise KeyError("k")


class G:
    def __getattr__(self, name):
        if name == "dyn":
            return 3
        raise AttributeError(name)


class Bad:
    def __getattr__(self, name):
        raise RuntimeError("bad " + name)


class S(str):
    pass


h = H()
print(hasattr(h, "own"), hasattr(h, "cls_attr"), hasattr(h, "missing"), hasattr(h, "broken"), hasattr(H, "own"))
print(hasattr(G(), "dyn"), hasattr(G(), "nope"), hasattr(1, "real"), hasattr("s", "upper"), hasattr(None, "x"))
print(hasattr(h, S("own")), hasattr(sys, "path"), hasattr(sys, "nope"), hasattr(len, "__name__"))
errors(lambda: hasattr(h, "other"), lambda: hasattr(Bad(), "x"), lambda: hasattr(h, 1), lambda: hasattr(h),
       lambda: hasattr(h, "a", "b"))
hasattr = lambda o, n: "shadowed"
print(hasattr(h, "own"))
del hasattr
print(hasattr(h, "own"))
