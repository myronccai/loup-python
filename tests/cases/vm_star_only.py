# A call whose only arguments are *x, or *x and **y: x is passed as it is
# (Compiler.cStarOnlyArgs), spread when it is an exact tuple or list and
# checked and iterated otherwise once **y is evaluated, as CPython's
# CALL_FUNCTION_EX does. And a function of plain parameters with *args,
# **kwargs or both, called with positional arguments only: its tuple and
# a new dict made where the call is (Interp.vmStarOnly).
import functools


def f(*args, **kw):
    return args, kw


class Obj:
    def m(self, *args, **kw):
        return args, kw


def gen():
    yield 1
    yield 2


class Seq:
    def __getitem__(self, i):
        if i < 3:
            return i * 10
        raise IndexError(i)


class MyTuple(tuple):
    def __iter__(self):
        return iter(("overridden",))


class MyList(list):
    pass


t, lst = (1, 2), [3, 4]
o = Obj()
for value in (t, lst, range(3), gen(), {"k": 1}, "ab", Seq(), MyTuple((9, 9)), MyList([5]), frozenset([7])):
    print(type(value).__name__, f(*value), o.m(*value), f(*value, **{"z": 0}) if not isinstance(value, type(gen())) else "")
print(f(*t), f(*t), lst, [].append(*[1]), "-".join(*[["a", "b"]]), {"a": 1}.get(*("a",)))
print(f(*(), **{}), o.m(*[], **{"x": 1}), f(*t, **dict(a=1)))


# The order of what is checked: the mapping is evaluated before the
# iterable is checked; a mapping that is not one is refused first.
def mapping(label, value):
    print("evaluated", label)
    return value


def attempt(label, call):
    try:
        print(label, call())
    except TypeError as e:
        print(label, "TypeError", e)


attempt("not iterable", lambda: f(*1))
attempt("None", lambda: o.m(*None))
attempt("then mapping", lambda: f(*1, **mapping("m1", {})))
attempt("method then mapping", lambda: o.m(*2, **mapping("m2", {"q": 1})))
attempt("bad mapping", lambda: f(*1, **mapping("m3", 5)))
attempt("bad keys", lambda: f(*1, **mapping("m4", {1: 2})))
attempt("bad keys only", lambda: f(*(), **{1: 2}))


class Raising:
    def __iter__(self):
        raise TypeError("from __iter__")


attempt("raising iter", lambda: f(*Raising()))


def two(a, b):
    return a + b


attempt("too many", lambda: two(*(1, 2, 3)))
attempt("too few", lambda: two(*[1]))
attempt("repeated", lambda: two(*(1,), **{"a": 2}))
print(two(*(1, 2)), two(*[3, 4]), two(*"ab"), two(*(1,), **{"b": 5}))


# **kwargs when the call passes no keywords: a new dict each call.
def collect(a, **kw):
    kw.setdefault("calls", 0)
    kw["calls"] += 1
    return a, kw


print(collect(1), collect(2), collect(3, x=1))
attempt("positional extra", lambda: collect(1, 2))
attempt("missing", lambda: collect())


def both(a, b, *rest, **kw):
    return a, b, rest, kw


print(both(1, 2), both(1, 2, 3, 4), both(*range(5)), both(1, 2, **{"k": 3}))
attempt("both missing", lambda: both(1))


def only_kw(**kw):
    return kw


print(only_kw(), only_kw() is only_kw(), only_kw(a=1))
attempt("only kw positional", lambda: only_kw(1))


def pos_only(a, /, **kw):
    return a, kw


print(pos_only(1), pos_only(1, a=2))


# Kept by a closure; a generator's; a constructor's __init__.
def keeper(**kw):
    def get():
        return kw
    kw["n"] = len(kw)
    return get


k1, k2 = keeper(), keeper()
print(k1(), k2(), k1() is k2())


def gen_kw(*args, **kw):
    yield args
    yield kw


print(list(gen_kw(1, 2)))


class Made:
    def __init__(self, *args, **kw):
        self.args = args
        self.kw = kw


class MadeKw:
    def __init__(self, **kw):
        self.kw = kw


class NoSelf:
    def __init__(*args, **kw):
        args[0].got = (len(args), kw)


class NoSelfKw:
    def __init__(**kw):
        pass


print(NoSelf(1, 2).got, NoSelf().got)
attempt("init without self", lambda: NoSelfKw())
m1, m2 = Made(1, 2), Made()
print(m1.args, m1.kw, m2.args, m2.kw, MadeKw().kw, MadeKw(a=1).kw)
attempt("init positional", lambda: MadeKw(1))


# Wrappers that pass everything on.
def logged(func):
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        return ("logged", func(*args, **kwargs))
    return wrapper


@logged
def add(a, b=10):
    return a + b


print(add(1), add(1, 2), add(1, b=3), add.__name__)


def depth(n, **kw):
    if n == 0:
        return kw
    return depth(n - 1, **kw)


print(depth(3), depth(2, x=1))
