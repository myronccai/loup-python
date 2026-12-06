# Async generators, async for, async with, asynchronous comprehensions,
# aiter/anext, and where the async syntax is allowed. Async generators left
# unfinished are closed explicitly (loup-python never finalizes them).


def run(coro):
    try:
        while True:
            coro.send(None)
    except StopIteration as e:
        return e.value


def attempt(label, fn):
    try:
        result = fn()
        print(label, "->", result)
    except BaseException as e:
        print(label, "->", type(e).__name__ + ":", e)


class Pause:
    def __await__(self):
        yield "tick"


async def agen(n):
    for i in range(n):
        await Pause()
        yield i
    print("  agen done")


async def consume():
    out = []
    async for x in agen(3):
        out.append(x)
    else:
        out.append("else")
    return out


print(run(consume()))
g = agen(2)
print(type(g).__name__, repr(g).split(" at ")[0], g.__aiter__() is g, g.__name__, g.ag_running)
a = g.__anext__()
print(type(a).__name__, repr(a).split(" at ")[0])
print(a.send(None))
attempt("asend done", lambda: a.send(None))
attempt("reuse anext", lambda: a.send(None))
run(g.aclose())


async def asq(x):
    return x * x


async def comps():
    xs = [x * 2 async for x in agen(3)]
    ys = [await asq(x) for x in range(3)]
    zs = {x: await asq(x) for x in range(2)}
    ss = {x async for x in agen(2)}
    nested = [[await asq(x * y) for y in range(2)] for x in range(3)]
    filtered = [x async for x in agen(4) if await asq(x) % 2 == 0]
    return xs, ys, zs, ss, nested, filtered


print(run(comps()))


async def genexp():
    ge = (x + 1 async for x in agen(2))
    print("  ", type(ge).__name__)
    return [v async for v in ge]


print(run(genexp()))
sync_made = (x async for x in agen(1))
print("made in sync code:", type(sync_made).__name__)
print(run(sync_made.aclose()))


class ACM:
    def __init__(self, name, log, suppress=False):
        self.name = name
        self.log = log
        self.suppress = suppress

    async def __aenter__(self):
        await Pause()
        self.log.append("enter " + self.name)
        return self.name

    async def __aexit__(self, t, v, tb):
        await Pause()
        self.log.append("exit " + self.name + " " + (t.__name__ if t else "-"))
        return self.suppress


async def gen_with_finally(n, log):
    try:
        for i in range(n):
            await Pause()
            yield i
    finally:
        log.append("agen finally")


async def flows():
    log = []
    async with ACM("a", log) as a, ACM("b", log) as b:
        log.append("body " + a + b)
    for i in range(3):
        async with ACM("loop" + str(i), log):
            if i == 0:
                continue
            if i == 1:
                break
    it = gen_with_finally(5, log)
    async for x in it:
        if x == 1:
            continue
        if x == 3:
            break
        log.append("item " + str(x))
    await it.aclose()
    async with ACM("sup", log, suppress=True):
        raise KeyError("gone")
    try:
        async with ACM("nosup", log):
            1 / 0
    except ZeroDivisionError as e:
        log.append("caught " + str(e))
    try:
        log.append("try")
        await Pause()
        raise IndexError("ix")
    except IndexError:
        v = await asq(7)
        log.append("handled " + str(v))
    finally:
        v = await asq(8)
        log.append("finally " + str(v))

    async def inner():
        try:
            async with ACM("ret", log):
                return await asq(5)
        finally:
            log.append("inner finally")

    log.append("inner returned " + str(await inner()))
    return log


for line in run(flows()):
    print(line)


async def bad_for():
    async for x in [1, 2]:
        pass


attempt("async for over a list", lambda: run(bad_for()))


class BadANext:
    def __aiter__(self):
        return self

    def __anext__(self):
        return 5


async def bad_anext():
    async for x in BadANext():
        pass


attempt("__anext__ not awaitable", lambda: run(bad_anext()))


async def bad_with():
    async with object():
        pass


attempt("async with object()", lambda: run(bad_with()))


class OnlyAenter:
    async def __aenter__(self):
        return 1


async def bad_with2():
    async with OnlyAenter():
        pass


attempt("async with, no __aexit__", lambda: run(bad_with2()))


class SyncOnly:
    def __enter__(self): ...
    def __exit__(self, *a): ...


async def bad_with3():
    async with SyncOnly():
        pass


def local_async_manager():
    class Local:
        async def __aenter__(self): ...
    return Local()


async def bad_with4():
    async with local_async_manager():
        pass


attempt("async with, a sync manager", lambda: run(bad_with3()))
attempt("async with, a local class", lambda: run(bad_with4()))


class Countdown:
    def __init__(self):
        self.i = 0

    def __aiter__(self):
        return self

    async def __anext__(self):
        self.i += 1
        if self.i > 2:
            raise StopAsyncIteration
        return self.i


async def classic():
    return [x async for x in Countdown()]


print(run(classic()))


async def closable():
    try:
        yield 1
        yield 2
    finally:
        print("  finally ran")


def drive_close():
    g = closable()
    print("  got", run(g.__anext__()))
    return run(g.aclose())


attempt("aclose", drive_close)


async def ignores_exit():
    try:
        yield 1
    except GeneratorExit:
        yield 2


def drive_ignore():
    g = ignores_exit()
    run(g.__anext__())
    try:
        return run(g.aclose())
    finally:
        run(g.aclose())


attempt("aclose ignored", drive_ignore)


async def echo():
    got = yield "first"
    while True:
        got = yield ("echo", got)


def drive_asend():
    g = echo()
    a = run(g.asend(None))
    b = run(g.asend("hello"))
    run(g.aclose())
    return a, b


attempt("asend", drive_asend)


def drive_athrow():
    g = echo()
    run(g.__anext__())
    return run(g.athrow(ValueError("thrown")))


attempt("athrow", drive_athrow)


async def raises_sai():
    yield 1
    raise StopAsyncIteration


def drive_sai():
    g = raises_sai()
    run(g.__anext__())
    return run(g.__anext__())


attempt("raises StopAsyncIteration", drive_sai)


def drive_after_end():
    g = agen(0)
    attempt("  first anext", lambda: run(g.__anext__()))
    return run(g.__anext__())


attempt("anext after the end", drive_after_end)


async def builtins_test():
    g = agen(2)
    a = await anext(g)
    b = await anext(g)
    c = await anext(g, "default")
    it = aiter(agen(1))
    d = await it.__anext__()
    await it.aclose()
    return a, b, c, d


print(run(builtins_test()))
attempt("aiter(list)", lambda: aiter([1]))
attempt("anext(list)", lambda: anext([1]))

# Python 3.10's parenthesized context managers, sync and async.
class CM:
    def __init__(self, n):
        self.n = n

    def __enter__(self):
        print("  enter", self.n)
        return self.n

    def __exit__(self, *exc):
        print("  exit", self.n)
        return False


with (CM(1) as one, CM(2) as two,):
    print("  body", one, two)
with (CM(3)) as three:
    print("  parenthesized expression", three)


async def paren_async():
    log = []
    async with (
        ACM("p1", log) as p1,
        ACM("p2", log)
    ):
        log.append("body " + p1)
    return log


print(run(paren_async()))

for code in [
    "await x\n",
    "def f():\n    await x\n",
    "def f():\n    async for x in y:\n        pass\n",
    "async with x:\n    pass\n",
    "async def f():\n    yield from x\n",
    "async def f():\n    yield 1\n    return 2\n",
    "def f():\n    return [x async for x in y]\n",
    "x = [await y for y in z]\n",
    "async def f():\n    return lambda: await x\n",
    "async def f():\n    class C:\n        await x\n",
    "async def f():\n    def g():\n        await x\n",
    "async def f():\n    return (await x for x in y)\n",
    "def f():\n    return (x async for x in y)\n",
    "async def f():\n    yield 1\n    return\n",
    "async def f():\n    return -await x ** 2\n",
    "@dec\nasync def f():\n    async with a as b, c as d:\n        pass\n",
]:
    try:
        compile(code, "<async>", "exec")
        print("compiled")
    except SyntaxError as e:
        print("SyntaxError:", e.msg, "(line", str(e.lineno) + ")")
