# Calls that unpack an iterable (`f(*args)`): with no keyword arguments the
# VM calls the items as CALL would (Interp.vmExArrange), with them it
# builds the keyword dict. Every kind of callee, the errors, and method
# calls that unpack, including `x.__class__(*args)` on a builtin value.
import sys


def errors(*calls):
    for call in calls:
        try:
            print("ok", repr(call()))
        except Exception as e:
            print(type(e).__name__ + ":", e)


def f(a, b=2, *rest):
    return (a, b, rest)


def g(a, b):
    return a + b


def kwonly(a, *, k=3):
    return (a, k)


def anykw(*a, **kw):
    return (a, kw)


t = (1, 2)
print(f(*t), f(*[1]), f(*range(4)), f(*()) if False else "", g(*t), g(*"ab"), g(*iter([3, 4])), g(*{5: 0, 6: 0}))
print(kwonly(*[1]), anykw(*t), anykw(*t, **{}), anykw(*t, k=1), anykw(*[], **{"x": 2}), f(*t, *t), f(0, *t), f(*[0], 9))
print(max(*t), min(*[3, 1, 2]), len(*[t]), abs(*[-3]), isinstance(*[1, int]), sum(*[t]), print(*t, sep="-"), print(*[]))
print(list(map(abs, *[[-1, 2]])), sorted(*[[3, 1]]), str(*[5]), int(*["7"]), tuple(*[t]), dict(*[[("a", 1)]]))


class C:
    def __init__(self, *a):
        self.a = a

    def m(self, *a):
        return a

    @staticmethod
    def s(*a):
        return a

    @classmethod
    def c(cls, *a):
        return (cls.__name__, a)


class Plain:
    def __init__(self, x, y=0):
        self.xy = (x, y)


print(C(*t).a, C().m(*t), C.s(*t), C.c(*t), C().c(*t), Plain(*[1]).xy, Plain(*t).xy, (lambda *a: a)(*t), (lambda a, b: b)(*t))
print([].__class__(*[[1]]), "a".__class__(*[5]), {}.__class__(*[[("k", 1)]]), (1).__class__(*["8"]), [].__class__([2]))


def gen(*a):
    yield from a


async def co(*a):
    return a


c = co(*t)
try:
    c.send(None)
except StopIteration as e:
    print("coroutine", e.value)
print(list(gen(*t)), next(gen(*"xy")))


def outer(*a):
    def inner(*b):
        return g(*b) + g(*a)
    return inner(*a)


def rec(n, *acc):
    return acc if n == 0 else rec(n - 1, *acc, n)


print(outer(*t), rec(*[5]), [g(*p) for p in [(1, 2), (3, 4)]], {g(*p) for p in [(1, 1)]})
errors(lambda: g(*t, *t), lambda: g(*5), lambda: g(*[1]), lambda: (5)(*t), lambda: f(*t, c=1), lambda: g(*t, b=1),
       lambda: kwonly(*t), lambda: C.m(*[]), lambda: Plain(*[]), lambda: len(*[]), lambda: g(*None), lambda: abs(*["x"]))
sys.settrace(lambda *a: None)
print(g(*t), C(*t).a, max(*t))
sys.settrace(None)
try:
    g(
        *[1])
except TypeError as e:
    print("line", e.__traceback__.tb_lineno, e)

print("--- functions with *args, keyword-only parameters or **kwargs, run as frames of the caller")


def star(a, *rest):
    return (a, rest)


def kwo(a, *, k=1, m):
    return (a, k, m)


def kwo2(a, *, k=1):
    return (a, k)


def dkw(a, **kw):
    kw["seen"] = True
    return (a, kw)


def mixed(a, b=2, /, *rest, k=3, **kw):
    return (a, b, rest, k, kw)


def locs(*a, **k):
    return sorted(sys._getframe().f_locals.items())


def cells(*a):
    def inner():
        return a
    return inner()


def deep(n, *acc):
    return len(acc) if n == 0 else deep(n - 1, *acc, n)


def raiser(*a):
    x = 1
    raise ValueError(a)


print(star(1), star(1, 2, 3), kwo2(1), dkw(1), dkw(2), mixed(1), mixed(1, 9, 8, 7), locs(1, 2), cells(4, 5), deep(50))
print([star(i) for i in range(2)], list(map(star, [1, 2])), kwo2(*[7]), dkw(*[3]))
kwo2.__kwdefaults__ = {"k": 99}
print(kwo2(1))
kwo2.__kwdefaults__ = None
errors(lambda: kwo(1), lambda: kwo2(1), lambda: star(), lambda: dkw(1, 2), lambda: mixed(), lambda: kwo2(1, 2))
try:
    raiser(1,
           2)
except ValueError as e:
    tb = e.__traceback__
    lines = []
    while tb is not None:
        lines.append(tb.tb_lineno)
        tb = tb.tb_next
    print("raised", e, lines)


class Init:
    def __init__(self, *a, **k):
        self.got = (a, k)


class NoSelf:
    def __init__(*a):
        a[0].got = len(a)


class Sub(Init):
    def __init__(self, *a, key=0):
        super().__init__(*a, key=key)


print(Init(1, 2).got, Init().got, NoSelf(1).got, Sub(5).got, Sub(5, key=1).got)
errors(lambda: Init.__init__(), lambda: Sub(1, k=2))
# (Recursion through a plain call of a function with *args: CPython 3.15
# does not count recursion through `f(*args)` itself against the limit.)


def countdown(n, *acc, k=0):
    return n if n == 0 else countdown(n - 1)


limit = sys.getrecursionlimit()
sys.setrecursionlimit(150)
try:
    countdown(1000)
except RecursionError as e:
    print("RecursionError", e)
sys.setrecursionlimit(limit)
print(countdown(100))
