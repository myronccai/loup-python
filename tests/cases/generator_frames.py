"""Generators as paused frames: try/except/finally, with, break/continue/return
through cleanup, close() and throw() (also through yield from), match, PEP 479,
yield inside expressions, and the exception being handled across a yield."""
import sys


class CM:
    def __init__(self, name, swallow=False):
        self.name = name
        self.swallow = swallow

    def __enter__(self):
        print("enter", self.name)
        return self.name

    def __exit__(self, t, v, tb):
        print("exit", self.name, t.__name__ if t is not None else None, v)
        return self.swallow


def g_finally_break():
    for i in range(5):
        try:
            yield i
            if i == 2:
                break
        finally:
            print("finally", i)
    yield "after"


print(list(g_finally_break()))


def g_continue_finally():
    for i in range(4):
        try:
            if i % 2 == 0:
                continue
            yield i
        finally:
            print("fin", i)


print(list(g_continue_finally()))


def g_return_in_try():
    try:
        yield 1
        return "rv"
    finally:
        print("cleanup on return")


it = g_return_in_try()
print(next(it))
try:
    next(it)
except StopIteration as e:
    print("stop value", e.value)


def g_with():
    with CM("a") as a:
        yield a
        with CM("b") as b:
            yield b
    yield "done"


print(list(g_with()))


def g_with_exc():
    with CM("s", swallow=True):
        yield 1
        raise ValueError("inside with")
    yield 2


print(list(g_with_exc()))


def g_close():
    try:
        yield 1
        yield 2
    finally:
        print("closing finally")


c = g_close()
print(next(c))
c.close()
print("closed", list(c))


def g_close_catch():
    try:
        yield 1
    except GeneratorExit:
        print("got GeneratorExit")
        raise


c2 = g_close_catch()
next(c2)
c2.close()


def sub():
    try:
        yield "s1"
        yield "s2"
    except KeyError as e:
        print("sub caught", repr(e))
        yield "s-recovered"
    return "sub-ret"


def deleg():
    r = yield from sub()
    print("deleg got", r)
    yield "d-end"


d = deleg()
print(next(d))
print(d.throw(KeyError("k")))
print(next(d))
print(next(d, "exhausted"))


def g_match(items):
    for x in items:
        match x:
            case int(n) if n > 10:
                yield "big", n
            case int(n):
                yield "small", n
            case [a, b]:
                yield "pair", a + b
            case _:
                yield "other", x


print(list(g_match([1, 50, [2, 3], "z"])))


def g_stopiter():
    yield 1
    raise StopIteration("bad")


try:
    print(list(g_stopiter()))
except RuntimeError as e:
    print("RuntimeError:", e, "| cause:", repr(e.__cause__))


def g_expr_yield():
    total = 0
    while True:
        x = yield total
        if x is None:
            break
        total += x
    print("total", total, (yield "last"))


ge = g_expr_yield()
next(ge)
ge.send(3)
ge.send(4)
print(ge.send(None))
try:
    ge.send("final")
except StopIteration:
    print("ge done")


def g_handler_yield():
    try:
        raise ValueError("v1")
    except ValueError as e:
        yield "in handler " + str(e)
        print("exc info", repr(sys.exception()))
    print("after handler", repr(sys.exception()))
    yield "end"


h = g_handler_yield()
print(next(h))
print("outside", repr(sys.exception()))
print(next(h))


def g_nested_try():
    try:
        try:
            yield 1
            raise KeyError("inner")
        except KeyError:
            yield 2
            raise IndexError("from handler")
        finally:
            print("inner finally")
    except IndexError as e:
        print("outer caught", repr(e), "context", repr(e.__context__))
        yield 3


print(list(g_nested_try()))


def g_while_else():
    n = 0
    while n < 3:
        yield n
        n += 1
    else:
        yield "else"


print(list(g_while_else()))


def g_for_else_break():
    for i in range(3):
        if i == 5:
            break
        yield i
    else:
        yield "no-break"


print(list(g_for_else_break()))

print(list((a, b) for a in range(3) if a != 1 for b in "xy" if b != "x"))
print(sum(i * i for i in range(10) if i % 2))
gx = (x for x in [1, 2, 3])
print(next(gx), list(gx))


def g_aug():
    acc = 10
    acc += yield acc
    yield acc


ga = g_aug()
print(next(ga), ga.send(5))


def g_unpack():
    a, b = yield "go"
    yield a * b


gu = g_unpack()
print(next(gu), gu.send((6, 7)))


def g_raise_after_finally():
    try:
        yield 1
    finally:
        print("finally before error propagates")
    raise TypeError("late")


try:
    for v in g_raise_after_finally():
        print("v", v)
except TypeError as e:
    print("caught", e)

gen_state = g_close()
print(type(gen_state).__name__, gen_state.__name__)


def g_call_arg():
    print("arg got", (yield "first"), "and", (yield "second"))
    return (yield "third")


gc = g_call_arg()
print(next(gc))
print(gc.send("A"))
print(gc.send("B"))
try:
    gc.send("C")
except StopIteration as e:
    print("return (yield) ->", e.value)


def g_operands():
    total = 10 + (yield "need")
    pair = ((yield "x"), (yield "y"))
    lst = [(yield "p"), 0]
    flag = not (yield "flag")
    yield total, pair, lst, flag, -(yield "neg")


go = g_operands()
print(next(go))
print(go.send(5))
print(go.send(1))
print(go.send(2))
print(go.send(9))
print(go.send(""))
print(go.send(4))


def g_method_call():
    items = []
    items.append((yield "want"))
    items.append((yield "more"))
    yield items


gm = g_method_call()
print(next(gm), gm.send(1), gm.send(2))


def g_match_subject():
    match (yield "subject?"):
        case {"k": v}:
            yield "dict", v
        case [a, *rest]:
            yield "seq", a, rest
        case _:
            yield "other"


gs = g_match_subject()
print(next(gs), gs.send([1, 2, 3]))
gs = g_match_subject()
print(next(gs), gs.send({"k": 9}))
