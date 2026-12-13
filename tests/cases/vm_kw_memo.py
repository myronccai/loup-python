# Keyword calls repeated from the same site (the VM keeps the parameter
# order it found and then moves the values in place): keywords in and out
# of their parameters' order, defaults between and after them, methods,
# constructors, functions whose defaults change between calls,
# one function called from sites with different keywords, and the errors
# (loup-python sets __code__ only to a code object of the function's own):
# each against CPython.


def k(a, b=2, c=3):
    return (a, b, c)


def k5(a, b, c=3, d=4, e=5):
    return (a, b, c, d, e)


def kd(a, b=[], c=None):
    b.append(a)
    return (a, len(b), c)


def other(a, b=20, c=30):
    return ("other", a, b, c)


class O:
    def m(self, a, b=2, c=3):
        return (type(self).__name__, a, b, c)

    @staticmethod
    def s(a, b=2, c=3):
        return ("s", a, b, c)

    @classmethod
    def cm(cls, a, b=2):
        return (cls.__name__, a, b)


class P:
    def __init__(self, x, y=0, z=0):
        self.v = (x, y, z)


class Q(P):
    pass


def loops():
    out = []
    for i in range(4):
        out.append(k(i, c=i * 10))
        out.append(k(i, b=i, c=-i))
        out.append(k(i, c=i, b=-i))
        out.append(k(a=i))
        out.append(k(c=1, a=i))
        out.append(k(a=i, b=2, c=3))
        out.append(k5(i, i + 1, e=9))
        out.append(k5(i, i + 1, d=8, e=9))
        out.append(k5(i, b=0, d=1))
        out.append(k5(e=5, d=4, c=3, b=2, a=i))
    return out


def methods():
    out = []
    o = O()
    for i in range(3):
        out.append(o.m(i, c=5))
        out.append(o.m(i, b=1, c=2))
        out.append(O.m(o, i, c=7))
        out.append(o.s(i, c=1))
        out.append(O.s(i, b=4))
        out.append(o.cm(i, b=3))
        out.append(P(i, z=2).v)
        out.append(P(i, y=1, z=2).v)
        out.append(Q(x=i, z=9).v)
    return out


def changes():
    out = []
    for i in range(3):
        out.append(k(i, c=1))
    k.__defaults__ = (200, 300)
    for i in range(3):
        out.append(k(i, c=1))
    k.__defaults__ = (2, 3)
    for i in range(2):
        out.append(k(i, c=1))
    k.__defaults__ = (3,)
    for i in range(2):
        try:
            out.append(k(i, c=1))
        except TypeError as e:
            out.append(("TypeError", str(e)))
    k.__defaults__ = None
    try:
        out.append(k(5, c=6))
    except TypeError as e:
        out.append(("TypeError", str(e)))
    k.__defaults__ = (2, 3)
    out.append(k(5, c=6))
    for i in range(3):
        out.append(kd(i, c=i))
    k5.__defaults__ = (30, 40, 50)
    out.append(k5(1, 2, e=0))
    k5.__defaults__ = (50,)
    try:
        out.append(k5(1, 2, e=0))
    except TypeError as e:
        out.append(("TypeError", str(e)))
    out.append(k5(1, 2, c=0, d=0))
    k5.__defaults__ = (3, 4, 5)
    return out


def sites():
    out = []
    for i in range(3):
        out.append(k(i, c=i))
        out.append(k(i, b=i))
        out.append(k(i, b=i, c=i))
    f = k
    for i in range(2):
        out.append(f(i, c=0))
    calls = [k, other]
    for fn in calls * 2:
        out.append(fn(9, c=8))
    return out


def errors():
    out = []
    for call in [lambda: k(1, a=2), lambda: k(1, d=4), lambda: k(b=1), lambda: k5(1, e=2),
                 lambda: O().m(1, self=2), lambda: P(1, w=2), lambda: k(1, 2, 3, c=4)]:
        for _ in range(2):
            try:
                out.append(call())
            except TypeError as e:
                out.append(("TypeError", str(e)))
    return out


def values():
    out = []
    x = [1]
    for _ in range(2):
        r = k(x, c=x)
        out.append((r[0] is x, r[2] is x, r[1]))
    s = "shared"
    r = k(s, b=s, c=s)
    out.append(r)
    out.append(k(1, c=k(2, c=k(3, b=4))))
    out.append([k(i, c=j)[2] for i in range(2) for j in range(2)])

    def rec(n, acc=0, step=1):
        if n == 0:
            return acc
        return rec(n - 1, acc=acc + step, step=step)

    out.append(rec(50, step=2))
    return out


print("loops", loops())
print("methods", methods())
print("changes", changes())
print("sites", sites())
print("errors", errors())
print("values", values())
