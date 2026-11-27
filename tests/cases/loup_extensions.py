# Loup extension modules (specs/loup-extensions.md): _loupext_demo is written
# in Loup (src/ext/loupext_demo.loup). CPython imports its pure-Python twin
# from support/ instead, so the expected output is CPython's.
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "support"))

import _loupext_demo as demo


def attempt(label, f, *args, **kwargs):
    try:
        print(label, "->", repr(f(*args, **kwargs)))
    except Exception as e:
        print(label, "->", type(e).__name__ + ":", e)


print(demo.__name__, demo.VERSION, demo.ANSWER)

# Binding: positional, keyword, defaults, errors
attempt("add", demo.add, 2, 3)
attempt("add kw", demo.add, b=10, a=1)
attempt("add bool", demo.add, True, 4)
attempt("add missing", demo.add, 1)
attempt("add missing both", demo.add)
attempt("add extra", demo.add, 1, 2, 3)
attempt("add bad kw", demo.add, 1, c=2)
attempt("add twice", demo.add, 1, a=2)
attempt("add str", demo.add, "1", 2)
attempt("add float", demo.add, 1.5, 2)
attempt("scale", demo.scale, 3)
attempt("scale int factor", demo.scale, 3, 4)
attempt("scale kw", demo.scale, x=1.5, factor=-2)
attempt("scale str", demo.scale, "x")
attempt("scale extra", demo.scale, 1, 2, 3)

# Positional-only and keyword-only
attempt("greet", demo.greet, "Ada")
attempt("greet punct", demo.greet, "Ada", punct="?")
attempt("greet name kw", demo.greet, name="Ada")
attempt("greet punct pos", demo.greet, "Ada", "?")
attempt("greet int", demo.greet, 5)
attempt("greet int punct", demo.greet, "x", punct=1)

# *args and **kwargs
attempt("join", demo.join, "a", "b", "c")
attempt("join sep", demo.join, "a", "b", sep="-")
attempt("join none", demo.join)
attempt("join bad", demo.join, "a", 1)
attempt("count_kwargs", demo.count_kwargs, x=1, y=2, z=3)
attempt("count_kwargs none", demo.count_kwargs)
attempt("count_kwargs pos", demo.count_kwargs, 1)

# Lists, None, defaults and truthiness
attempt("total list", demo.total, [1, 2, 3])
attempt("total tuple", demo.total, (4, 5))
attempt("total range", demo.total, range(10))
attempt("total gen", demo.total, (x * x for x in range(4)))
attempt("total bad", demo.total, [1, "x"])
attempt("squares", demo.squares, 5)
attempt("is_none", demo.is_none)
attempt("is_none 0", demo.is_none, 0)
attempt("passed", demo.passed)
attempt("passed None", demo.passed, None)
attempt("truthy", demo.truthy, [])
attempt("truthy 1", demo.truthy, [0])


class Idx:
    def __index__(self):
        return 7


attempt("add __index__", demo.add, Idx(), 1)

# Callbacks into Python, and exceptions both ways
attempt("apply", demo.apply, lambda v: v * 2, 21)
attempt("apply len", demo.apply, len, "abcd")


def boom(v):
    raise RuntimeError("from Python " + str(v))


attempt("apply raises", demo.apply, boom, 1)
attempt("checked", demo.checked, 17)
attempt("checked negative", demo.checked, -4)
attempt("raise_key", demo.raise_key, "k")
try:
    demo.item([1, 2, 3], 5)
except IndexError:
    print("item -> IndexError")
attempt("item", demo.item, [1, 2, 3], 1)

# An extension type
c = demo.Counter()
print(type(c).__name__, type(c).__module__, isinstance(c, demo.Counter), repr(c))
print(demo.Counter.__doc__.strip())
print(c.incr(), c.incr(5), c.value, c.steps)
c.value = 100
print(c.value, c.steps, repr(c))
attempt("set steps", setattr, c, "steps", 3)
attempt("Counter extra", demo.Counter, 1, 2)
attempt("Counter bad", demo.Counter, "x")
attempt("incr extra", c.incr, 1, 2)
attempt("incr kw", c.incr, by=10)
d = demo.Counter(start=7)
print(repr(d), d is not c, c == c, c == d)
m = demo.make_counter(3)
print(repr(m), isinstance(m, demo.Counter), m.incr(2))
attempt("counter_value", demo.counter_value, m)
attempt("counter_value bad", demo.counter_value, 5)
counters = [demo.Counter(i) for i in range(3)]
print([k.incr(10) for k in counters], sorted(k.value for k in counters))
