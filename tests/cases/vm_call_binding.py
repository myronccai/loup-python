# Calls the VM binds straight into the callee's locals: defaults, keywords,
# *args, **kwargs, keyword-only and positional-only parameters, and every
# error such a call reports.


def show(label, fn):
    try:
        print(label, fn())
    except TypeError as err:
        print(label, "TypeError:", err)


def dflt(a, b=2, c=3):
    return (a, b, c)


def star(a, *rest):
    return (a, rest)


def kwo(a, *, k=5, m):
    return (a, k, m)


def bare(a, *, k=5):
    return (a, k)


def dstar(a, **kw):
    return (a, sorted(kw.items()))


def both(a, b=1, *rest, k=0, **kw):
    return (a, b, rest, k, sorted(kw.items()))


def posonly(a, b=7, /, c=8):
    return (a, b, c)


def posonly_kw(a, /, **kw):
    return (a, sorted(kw.items()))


show("dflt(1)", lambda: dflt(1))
show("dflt(1, 5)", lambda: dflt(1, 5))
show("dflt(1, 5, 6)", lambda: dflt(1, 5, 6))
show("dflt(1, c=9)", lambda: dflt(1, c=9))
show("dflt(c=9, a=4)", lambda: dflt(c=9, a=4))
show("dflt()", lambda: dflt())
show("dflt(1, 2, 3, 4)", lambda: dflt(1, 2, 3, 4))
show("dflt(1, a=2)", lambda: dflt(1, a=2))
show("dflt(1, z=2)", lambda: dflt(1, z=2))
show("dflt(b=1)", lambda: dflt(b=1))
show("star(1)", lambda: star(1))
show("star(1, 2, 3)", lambda: star(1, 2, 3))
show("star()", lambda: star())
show("star(1, rest=2)", lambda: star(1, rest=2))
show("kwo(1, m=2)", lambda: kwo(1, m=2))
show("kwo(1, k=3, m=2)", lambda: kwo(1, k=3, m=2))
show("kwo(1)", lambda: kwo(1))
show("kwo(1, 2, m=3)", lambda: kwo(1, 2, m=3))
show("bare(1)", lambda: bare(1))
show("bare(1, 2)", lambda: bare(1, 2))
show("bare(1, k=2)", lambda: bare(1, k=2))
show("dstar(1)", lambda: dstar(1))
show("dstar(1, x=2, y=3)", lambda: dstar(1, x=2, y=3))
show("dstar(a=1, x=2)", lambda: dstar(a=1, x=2))
show("dstar(1, a=2)", lambda: dstar(1, a=2))
show("both(1)", lambda: both(1))
show("both(1, 2, 3, 4, k=5, z=6)", lambda: both(1, 2, 3, 4, k=5, z=6))
show("both(b=2, a=1, q=3)", lambda: both(b=2, a=1, q=3))
show("posonly(1)", lambda: posonly(1))
show("posonly(1, 2, c=3)", lambda: posonly(1, 2, c=3))
show("posonly(1, b=2)", lambda: posonly(1, b=2))
show("posonly(a=1)", lambda: posonly(a=1))
show("posonly_kw(1, a=2)", lambda: posonly_kw(1, a=2))
show("unpack", lambda: dflt(*(1, 2), **{"c": 4}))
show("unpack too many", lambda: dflt(*(1, 2, 3, 4)))

# Defaults are evaluated once and replaced through __defaults__.
def acc(x, seen=[]):
    seen.append(x)
    return seen


print(acc(1), acc(2))
acc.__defaults__ = ([9],)
print(acc(3))
dflt.__defaults__ = (20,)
show("after __defaults__", lambda: dflt(1, 2))
show("after __defaults__, missing", lambda: dflt(1))
kwo.__kwdefaults__ = {"k": 50, "m": 60}
show("after __kwdefaults__", lambda: kwo(1))


# Defaults that are cell variables, generators and recursion with defaults.
def outer(n, step=2):
    def inner(m=n):
        return m + step
    return inner


print(outer(5)(), outer(5)(1), outer(5, step=10)())


def gen(n, start=10):
    for i in range(n):
        yield start + i


print(list(gen(3)), list(gen(2, start=0)), list(gen(n=1)))


def depth(n, acc=0):
    if n == 0:
        return acc
    return depth(n - 1, acc + 1)


print(depth(50))


def count(n, total=0):
    return total if n == 0 else count(n - 1) + 1


print(count(30))


# Methods, classmethods, staticmethods and constructors.
class C:
    def __init__(self, v=1, *, w=2):
        self.v = v
        self.w = w

    def m(self, x=3, *more, **kw):
        return (self.v, x, more, sorted(kw.items()))

    @classmethod
    def c(cls, x=4):
        return (cls.__name__, x)

    @staticmethod
    def s(x=5):
        return x


o = C()
print(o.v, o.w, C(7).v, C(w=8).w, C(1, w=2).w)
print(o.m(), o.m(1), o.m(1, 2, k=3), C.m(o, x=9))
print(C.c(), o.c(1), C.s(), o.s(x=2))
show("C(1, 2)", lambda: C(1, 2))
show("o.m(x=1, x2=2)", lambda: o.m(x=1, x2=2))
show("C.m()", lambda: C.m())

# Many calls through the same site, so cached paths are used.
total = 0
for i in range(200):
    total += dflt(i, 1)[2] + dflt(i, 2, c=1)[2] + len(star(i, i)[1]) + kwo(i, m=i)[1]
print(total)
