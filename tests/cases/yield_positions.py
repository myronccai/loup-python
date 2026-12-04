# yield and await in every position CPython allows, with generator bodies
# running as bytecode: chained comparisons, match guards, del targets,
# decorators, defaults and bases of nested definitions, try/except*,
# comprehensions inside generators and the generator protocol around them.
import sys
import traceback
import types


def show(label, gen, sends):
    """Drives gen: next(), then each value of sends; prints what it yields."""
    out = [next(gen)]
    try:
        for s in sends:
            out.append(gen.send(s))
    except StopIteration as e:
        out.append(("return", e.value))
    print(label, out)


# A chained comparison with a yield in the middle.
def chained():
    x = 1 < (yield "a") < 10
    y = (yield "b") == 2 == (yield "c")
    return x, y


show("chained", chained(), [5, 2, 2])


# A match guard and a match subject that yield.
def matching():
    match (yield "subject"):
        case [a, b] if (yield ("guard", a)):
            return "pair", a, b
        case {"k": v} if v > (yield "limit"):
            return "map", v
        case _:
            return "other"


show("match-pair", matching(), [[1, 2], True])
show("match-map", matching(), [{"k": 9}, 3])
show("match-other", matching(), [{"k": 1}, 5])


# del targets computed with yields.
def deleting():
    d = {"a": 1, "b": 2, "c": 3}
    del d[(yield "key")]
    lst = [10, 20, 30, 40]
    del lst[(yield "start"):(yield "stop")]
    return d, lst


show("del", deleting(), ["b", 1, 3])


# Decorators, defaults, bases and keywords of nested definitions.
def nested_defs():
    def deco(f):
        f.tag = "decorated"
        return f

    @(yield "decorator")
    def inner(a=(yield "default"), *, b=(yield "kwdefault")):
        return a, b

    class Base:
        pass

    class C((yield "base"), metaclass=(yield "meta")):
        attr = 1

    lam = lambda q=(yield "lambda default"): q
    return inner.tag, inner(), C.__mro__[1].__name__, type(C).__name__, lam()


g = nested_defs()
print(next(g))
print(g.send(lambda f: (setattr(f, "tag", "via yield"), f)[1]))
print(g.send(1))
print(g.send(2))


class Base0:
    pass


print(g.send(Base0))
print(g.send(type))
try:
    g.send(42)
except StopIteration as e:
    print("nested", e.value)


# yield inside try/except* and finally.
def star():
    try:
        yield "before"
        raise ExceptionGroup("eg", [ValueError("v"), TypeError("t")])
    except* ValueError as eg:
        got = yield ("value", [str(e) for e in eg.exceptions])
        print("  sent into except*:", got)
    except* TypeError as eg:
        yield ("type", [str(e) for e in eg.exceptions])
    finally:
        yield "finally"
    yield "after"


print(list(x for x in star()))
s = star()
print(next(s), next(s), s.send("hello"))
print(next(s), next(s))
try:
    next(s)
except StopIteration:
    print("star done")


# except* re-raising what no clause handles, through a generator.
def star_unhandled():
    try:
        yield 1
        raise ExceptionGroup("eg", [KeyError("k"), OSError("o")])
    except* KeyError:
        yield "handled KeyError"


try:
    for v in star_unhandled():
        print("star_unhandled", v)
except ExceptionGroup as eg:
    print("left over:", repr(eg.exceptions))


# yield in an except block keeps sys.exception() per frame.
def handling():
    try:
        raise KeyError("inner")
    except KeyError:
        yield repr(sys.exception())
        yield repr(sys.exception())


h = handling()
print(next(h))
print("outside:", sys.exception())
print(next(h))


# Comprehensions in a generator (inlined, PEP 709) see its locals; a
# yield in a comprehension's own scope is a SyntaxError.
def comps():
    base = yield "base"
    squares = [base * i for i in range(4)]
    evens = {i for i in squares if i % 2 == 0}
    table = {i: base for i in [(yield "first iterable")]}
    yield squares, sorted(evens), table


c = comps()
print(next(c), c.send(3), c.send("t0"))
for src in ["[(yield) for x in y]", "{(yield) for x in y}", "{x: (yield) for x in y}",
            "((yield) for x in y)", "[x for x in y if (yield from z)]",
            "[x for x in (yield)]", "[lambda: (yield) for x in y]",
            "[{(yield) for a in b} for x in y]"]:
    try:
        compile("def f():\n    " + src, "<src>", "exec")
        print("compiles:", src)
    except SyntaxError as e:
        print(src, "->", e.msg)


# Generator expressions: lazily evaluated beyond the first iterable.
def first_iter_eager():
    try:
        gen = (1 / x for x in 1 / 0)
    except ZeroDivisionError:
        print("first iterable evaluated at once")
    gen = (x for x in range(3) if 1 / x)
    try:
        print(list(gen))
    except ZeroDivisionError:
        print("condition evaluated lazily")


first_iter_eager()


# close() and throw() run finally blocks; gi_running and PEP 479.
def closing():
    try:
        yield 1
        yield 2
    finally:
        print("  finally ran")


cl = closing()
next(cl)
cl.close()
print("closed", cl.gi_running, cl.gi_suspended)
th = closing()
next(th)
try:
    th.throw(ValueError("thrown"))
except ValueError as e:
    print("throw re-raised", e)


def reentrant():
    yield me.gi_running
    try:
        next(me)
    except ValueError as e:
        yield str(e)


me = reentrant()
print(list(me))


def stops():
    yield 1
    raise StopIteration("inside")


try:
    list(stops())
except RuntimeError as e:
    print("PEP 479:", e, "| cause:", repr(e.__cause__))


# yield from: delegation of send, throw and the return value.
def sub():
    try:
        got = yield "sub1"
        yield ("sub got", got)
    except KeyError as e:
        yield ("sub caught", str(e))
    return "sub result"


def outer():
    r = yield from sub()
    yield ("outer got", r)


o = outer()
print(next(o), o.send("x"), o.throw(KeyError("k")))
print(next(o))


# Frames of generator bodies have their lines and names.
def where():
    yield sys._getframe().f_lineno
    x = 1
    yield sys._getframe().f_lineno, sys._getframe().f_code.co_name
    yield sys._getframe(1).f_code.co_name


print(list(where()))


# await in the same positions inside coroutines, and async comprehensions
# (driven by a minimal loop: each step is a bare yield of sleep0).
@types.coroutine
def sleep0():
    yield


def run(coro):
    try:
        while True:
            coro.send(None)
    except StopIteration as e:
        return e.value


class Managed:
    async def __aenter__(self):
        await sleep0()
        return self

    async def __aexit__(self, *exc):
        await sleep0()
        return False


async def value(v):
    await sleep0()
    return v


async def agen(n):
    for i in range(n):
        await sleep0()
        yield i


async def main():
    ok = 0 < await value(5) < 10
    match await value([1, 2]):
        case [a, b] if await value(True):
            m = ("pair", a, b)
        case _:
            m = None
    d = {"k": 1, "j": 2}
    del d[await value("k")]
    squares = [i * i async for i in agen(4)]
    evens = {i async for i in agen(6) if i % 2 == 0}
    mapping = {i: await value(i * 10) for i in range(3)}
    awaited = [await value(i) for i in range(3)]
    nested = [[j async for j in agen(i)] for i in range(3)]
    gen_values = [x async for x in (await value(i) for i in range(3))]
    try:
        async with Managed():
            raise ExceptionGroup("eg", [ValueError(1)])
    except* ValueError as eg:
        caught = await value(len(eg.exceptions))
    return ok, m, d, squares, sorted(evens), mapping, awaited, nested, gen_values, caught


print(run(main()))


# Async generator protocol: asend/athrow/aclose step objects.
async def ag_protocol():
    g = agen2()
    print(await g.asend(None))
    print(await g.asend("sent"))
    print(await g.athrow(KeyError("ag")))
    await g.aclose()
    try:
        await g.asend(None)
    except StopAsyncIteration:
        print("exhausted after aclose")


async def agen2():
    try:
        got = yield "first"
        yield ("got", got)
        yield "unreached"
    except KeyError as e:
        yield ("caught", str(e))
    finally:
        print("  agen2 finally")


run(ag_protocol())


# types.coroutine generators are awaitable.
@types.coroutine
def legacy():
    v = yield "legacy-step"
    return ("legacy", v)


async def use_legacy():
    return await legacy()


co = use_legacy()
print(co.send(None))
try:
    co.send("resumed")
except StopIteration as e:
    print(e.value)


# gi_frame / cr_frame (None once finished), gi_code, the value close()
# returns when the generator returns on GeneratorExit, and throw() of an
# exception class whose construction fails.
def closing():
    x = 1
    try:
        yield x
        yield 2
    except GeneratorExit:
        return 7


cg = closing()
print(cg.gi_frame.f_lineno, cg.gi_code.co_name, cg.gi_frame.f_locals)
next(cg)
print(cg.gi_frame.f_lineno, sorted(cg.gi_frame.f_locals))
print(cg.close())
print(cg.gi_frame, cg.close())


async def framed():
    return 1


fc = framed()
print(fc.cr_frame.f_code.co_name, fc.cr_code.co_name)
fc.close()
print(fc.cr_frame)


class BadNew(Exception):
    def __new__(cls, *args):
        raise KeyError("bad")


def catching():
    try:
        yield 1
    except KeyError as e:
        yield "caught " + repr(e)


tg = catching()
next(tg)
print(tg.throw(BadNew))


# A lambda's defaults run in the enclosing generator.
def lambda_default():
    lam = lambda a=(yield "default"), *, k=(n := (yield "kwdefault")): (a, k)
    return lam(), n


show("lambda default", lambda_default(), [1, 2])


async def lambda_default_await():
    lam = lambda a=await legacy(): a
    return lam()


lc = lambda_default_await()
print(lc.send(None))
try:
    lc.send("lambda resumed")
except StopIteration as e:
    print("lambda await default", e.value)
