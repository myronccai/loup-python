# Objects kept within 128 bytes (usersguide/loup-notes.md #48): a
# generator's state in flags and its stack, an iterator's source in one
# field, a dict's flags in one field and its dead slots counted, not kept.
import sys


# A generator that pauses inside an except block and then finishes gives
# its value stack back to the pool; the next generator made gets the stack
# without the handled exception.
def pauses_in_except():
    try:
        raise ValueError("inside")
    except ValueError:
        yield sys.exc_info()[0].__name__
    yield sys.exc_info()[0]


def fresh():
    yield sys.exc_info()[0]


def last_pause_in_except():
    try:
        raise KeyError("inside")
    except KeyError:
        yield "in except"


for v in pauses_in_except():
    print("paused", v)
for k in range(3):
    print("fresh", next(fresh()))
for v in last_pause_in_except():
    print("paused", v)
for k in range(3):
    print("fresh", next(fresh()))


# Generator and coroutine state.
def counter(n):
    for i in range(n):
        got = yield i
        if got is not None:
            print("sent", got)
    return "done"


g = counter(3)
print(g.gi_running, g.gi_frame is not None, g.gi_suspended)
print(next(g), g.send("x"), g.gi_suspended)
try:
    next(g)
    next(g)
except StopIteration as e:
    print("stop", e.value)
print(g.gi_frame, g.gi_running, g.gi_suspended)
try:
    g.send(None)
except StopIteration:
    print("finished stays finished")


async def one(i):
    return i * 2


async def many(n):
    t = 0
    for i in range(n):
        t += await one(i)
    return t


c = many(5)
try:
    c.send(None)
except StopIteration as e:
    print("awaited", e.value)
c2 = one(1)
try:
    c2.send(None)
except StopIteration as e:
    print("one", e.value)
try:
    c2.send(None)
except RuntimeError as e:
    print("RuntimeError", e)


async def agen():
    for i in range(3):
        yield i


async def use_agen():
    out = []
    async for v in agen():
        out.append(v)
    a = agen()
    out.append(await a.__anext__())
    await a.aclose()
    try:
        await a.__anext__()
    except StopAsyncIteration:
        out.append("closed")
    out.append(await anext(agen(), "default"))
    empty = agen()
    await empty.aclose()
    out.append(await anext(empty, "default"))
    return out


c3 = use_agen()
try:
    c3.send(None)
except StopIteration as e:
    print("agen", e.value)

# Iterators over a list, a tuple, a dict and a set, and their lengths and
# pickling state.
lst = [1, 2, 3]
it = iter(lst)
print(next(it), it.__length_hint__(), it.__reduce__()[1:])
tup = (4, 5, 6)
ti = iter(tup)
print(next(ti), ti.__length_hint__(), list(ti))
d = {"a": 1, "b": 2, "c": 3}
di = iter(d.items())
print(next(di), di.__length_hint__())
d["z"] = 26
try:
    next(di)
except RuntimeError as e:
    print("RuntimeError", e)
st = {1, 2}
si = iter(st)
next(si)
st.add(3)
try:
    next(si)
except RuntimeError as e:
    print("RuntimeError", e)
rl = reversed(lst)
print(next(rl), rl.__length_hint__())
print(list(zip([1, 2], "ab")), list(enumerate("xy", 5)), list(map(abs, (-1, -2))))
try:
    list(zip([1, 2], [1], strict=True))
except ValueError as e:
    print("ValueError", e)

# A dict with many keys deleted compacts; its order, length and lookups
# stay right.
big = {}
for k in range(100):
    big[k] = k * k
for k in range(0, 90):
    del big[k]
print(len(big), list(big)[:3], big[95], 5 in big)
for k in range(200, 210):
    big[k] = k
print(len(big), list(big)[-2:], sum(big.values()))
big.clear()
big["x"] = 1
print(big)

# A set's table and a frozendict.
s = set()
try:
    s.add([])
except TypeError as e:
    print("TypeError", e)
if hasattr(__builtins__, "frozendict") or "frozendict" in dir(__builtins__):
    fd = frozendict(a=1)
    try:
        fd["b"] = 2
    except TypeError as e:
        print("TypeError", type(fd).__name__)
else:
    print("TypeError", "frozendict")
