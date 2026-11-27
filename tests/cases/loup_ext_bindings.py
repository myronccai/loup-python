# Generated Loup bindings (specs/loup-extensions.md, section 3.1):
# _loupext_api is the plain Loup module src/ext/loupext_api.loup, bound by
# tools/gen_loup_bindings.py. CPython imports its pure-Python twin from
# support/ instead, so the expected output is CPython's.
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "support"))

import _loupext_api as api


def attempt(label, f, *args, **kwargs):
    try:
        print(label, "->", repr(f(*args, **kwargs)))
    except Exception as e:
        print(label, "->", type(e).__name__ + ":", e)


print(api.__name__, api.__doc__.split(".")[0].split()[0])
attempt("area", api.area, 3, 4.5)
attempt("area kw", api.area, h=2, w=8)
attempt("area missing", api.area, 1)
attempt("area bad", api.area, 1, "2")
attempt("repeat", api.repeat, "ab")
attempt("repeat 3", api.repeat, "ab", 3)
attempt("repeat sep", api.repeat, "ab", 3, sep="-")
attempt("repeat zero", api.repeat, "ab", 0)
attempt("repeat bad", api.repeat, 1)
attempt("total", api.total, [1, 2, 3, 4])
attempt("total range", api.total, range(5))
attempt("evens", api.evens, 9)
attempt("firstOr", api.firstOr, ["a", "b"])
attempt("firstOr empty", api.firstOr, [])
attempt("firstOr fallback", api.firstOr, [], "z")
attempt("firstOr kw", api.firstOr, xs=(), fallback="q")
attempt("isPositive", api.isPositive, 2)
attempt("isPositive neg", api.isPositive, -0.5)

v = api.Vec(3, 4)
print(type(v).__name__, type(v).__module__, api.Vec.__doc__.strip())
print(v.x, v.y, v.dims, v.norm2())
v.x = 6
v.shift(1)
v.shift(1, dy=2)
print(v.x, v.y)
attempt("set dims", setattr, v, "dims", 3)
attempt("set x bad", setattr, v, "x", "no")
w = v.scaled(0.5)
print(w.x, w.y, isinstance(w, api.Vec), w is not v)
p = v.plus(w)
print(p.x, p.y)
attempt("plus bad", v.plus, 5)
o = api.origin()
print(o.x, o.y, o.norm2())
attempt("dot", api.dot, v, w)
attempt("dot bad", api.dot, v, (1, 2))
attempt("Vec missing", api.Vec, 1)
attempt("Vec bad", api.Vec, 1, None)
attempt("norm2 extra", v.norm2, 1)
