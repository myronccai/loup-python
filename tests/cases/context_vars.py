# contextvars over loup-python's _contextvars (Python/context.c, PEP 567):
# ContextVar get/set/reset and their errors, Token (also as a context
# manager), Context as a mapping, Context.run and its re-entry check,
# copy_context, the reprs, and Context registered as a Mapping.
import collections.abc
import contextvars
import re


def addr(value):
    return re.sub(r"0x[0-9a-f]+", "0xADDR", str(value))


def attempt(label, fn):
    try:
        print(label, "->", addr(repr(fn())))
    except Exception as e:
        print(label, "->", type(e).__name__, addr(e))


CV = contextvars.ContextVar
print(CV.__module__, CV.__qualname__, contextvars.Context.__module__, contextvars.Token.__qualname__, contextvars.__all__)
v = CV("v", default=1)
w = CV("w")
print(addr(repr(v)), addr(repr(w)), v.name, v.get(), v.get(5), w.get(7))
try:
    w.get()
except LookupError as e:
    print("LookupError", addr(e.args), type(e.args[0]).__name__)

t = v.set(10)
print(addr(repr(t)), t.var is v, t.old_value is contextvars.Token.MISSING, repr(contextvars.Token.MISSING), v.get())
v.reset(t)
print(v.get(), addr(repr(t)))
attempt("reset twice", lambda: v.reset(t))
attempt("other var", lambda: w.reset(v.set(3)))
attempt("name int", lambda: CV(1))
attempt("no name", lambda: CV())
attempt("positional default", lambda: CV("x", 1))
attempt("bad keyword", lambda: CV("x", foo=1))
attempt("set name", lambda: setattr(v, "name", "z"))
attempt("set other", lambda: setattr(v, "other", 1))
attempt("token ctor", lambda: contextvars.Token())
attempt("subclass", lambda: type("S", (CV,), {}))
attempt("context subclass", lambda: type("S", (contextvars.Context,), {}))
attempt("context args", lambda: contextvars.Context(1))
attempt("context key", lambda: contextvars.copy_context()[1])
attempt("context missing", lambda: contextvars.copy_context()[w])
attempt("get two", lambda: v.get(1, 2))
attempt("reset non-token", lambda: v.reset(1))
print(contextvars.Context.__hash__ is None, isinstance(contextvars.Context(), collections.abc.Hashable))

ctx = contextvars.copy_context()
print(type(ctx).__name__, len(ctx), v in ctx, w in ctx, list(ctx.keys()) == [v], ctx[v], ctx.get(w), ctx.get(w, 9))
print(type(ctx.keys()).__name__, type(ctx.values()).__name__, type(ctx.items()).__name__, type(iter(ctx)).__name__)


def inner(a, b=2):
    v.set(99)
    return a + b, v.get()


print(ctx.run(inner, 1, b=3), v.get(), ctx[v])


def reenter():
    return ctx.run(lambda: 1)


try:
    ctx.run(reenter)
except RuntimeError as e:
    print("RuntimeError", addr(e))
copied = ctx.copy()
print(copied == ctx, copied is ctx, dict(copied.items()) == {v: 99}, list(copied.values()), list(iter(copied)) == [v])
print(ctx == {v: 99}, ctx != contextvars.Context())
empty = contextvars.Context()
print(len(empty), empty.run(v.get), empty == contextvars.Context())

x = CV("x", default=0)
with x.set(5) as tok:
    print("inside", x.get(), tok.var is x)
print("after", x.get())
t2 = x.set(1)


def in_other():
    try:
        x.reset(t2)
    except ValueError as e:
        print("ValueError", addr(e))


contextvars.copy_context().run(in_other)
print(CV[int], contextvars.Token[int], hash(v) == hash(v), v == v, v != w)
print(isinstance(ctx, collections.abc.Mapping), issubclass(contextvars.Context, collections.abc.Mapping))

# A copied context keeps its values while the current one changes.
y = CV("y")
y.set("before")
snapshot = contextvars.copy_context()
y.set("after")
print(y.get(), snapshot[y], snapshot.run(y.get))
