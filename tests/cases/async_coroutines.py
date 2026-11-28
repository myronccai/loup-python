# Coroutines (async def / await), driven by hand and by a small scheduler.
# Every coroutine made here is finished or closed, so CPython prints no
# "never awaited" warnings.
import types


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


async def add(a, b):
    return a + b


async def main():
    x = await add(1, 2)
    return x * 10


c = main()
print(type(c).__name__, repr(c).split(" at ")[0], c.__name__, c.__qualname__)
print(c.cr_running, c.cr_await, c.cr_suspended)
print(run(c))
attempt("reuse", lambda: run(c))


class Holder:
    async def method(self, v):
        return await add(v, v)


h = Holder().method(4)
print(h.__qualname__, run(h))


async def await_it(x):
    return await x


def await_value(x):
    co = await_it(x)
    try:
        return run(co)
    finally:
        co.close()


attempt("await int", lambda: await_value(1))
attempt("await generator", lambda: await_value(i for i in []))


class BadAwait:
    def __await__(self):
        return 5


class CoroAwait:
    def __init__(self):
        self.inner = add(1, 2)

    def __await__(self):
        return self.inner


attempt("await non-iterator", lambda: await_value(BadAwait()))
ca = CoroAwait()
attempt("await returns coroutine", lambda: await_value(ca))
ca.inner.close()


class Pause:
    def __await__(self):
        got = yield "pause"
        return ("resumed with", got)


def drive_custom():
    co = await_it(Pause())
    print("  first:", co.send(None))
    try:
        co.send(7)
    except StopIteration as e:
        return e.value


attempt("await custom", drive_custom)


class IterAwait:
    def __await__(self):
        return iter([1, 2])


def drive_list_iter():
    co = await_it(IterAwait())
    out = [co.send(None), co.send(None)]
    try:
        co.send(None)
    except StopIteration as e:
        out.append(e.value)
    return out


attempt("await list iterator", drive_list_iter)

fresh = add(1, 2)
attempt("send non-None first", lambda: fresh.send(5))
fresh.close()
fresh = add(1, 2)
attempt("iter(coroutine)", lambda: iter(fresh))
attempt("next(coroutine)", lambda: next(fresh))
fresh.close()


async def stopper():
    raise StopIteration(3)


attempt("raise StopIteration", lambda: run(stopper()))


async def ignorer():
    try:
        await Pause()
    except GeneratorExit:
        await Pause()


def close_ignored():
    co = ignorer()
    co.send(None)
    try:
        co.close()
    finally:
        co.send(None)


attempt("close ignored", close_ignored)


def close_ok():
    co = await_it(Pause())
    co.send(None)
    return co.close()


attempt("close while awaiting", close_ok)


def throw_in():
    co = await_it(Pause())
    co.send(None)
    return co.throw(ValueError("boom"))


attempt("throw", throw_in)

unstarted = add(5, 5)
attempt("throw unstarted", lambda: unstarted.throw(KeyError("k")))

w = add(2, 3).__await__()
print(type(w).__name__, iter(w) is w)
attempt("wrapper next", lambda: next(w))


@types.coroutine
def legacy():
    v = yield "legacy-pause"
    return v


async def uses_legacy():
    return await legacy()


def drive_legacy():
    co = uses_legacy()
    print("  first:", co.send(None))
    try:
        co.send("L")
    except StopIteration as e:
        return e.value


attempt("types.coroutine", drive_legacy)
probe = add(0, 0)
print(type(add).__name__, types.CoroutineType.__name__, isinstance(probe, types.CoroutineType))
probe.close()


# A round-robin scheduler: each task runs until its next Sleep.
class Sleep:
    def __init__(self, label):
        self.label = label

    def __await__(self):
        got = yield self.label
        return got


class Loop:
    def __init__(self):
        self.ready = []
        self.log = []

    def spawn(self, coro, name):
        self.ready.append((name, coro, None))

    def run(self):
        results = {}
        while len(self.ready) > 0:
            name, coro, val = self.ready.pop(0)
            try:
                label = coro.send(val)
                self.log.append(name + ":" + str(label))
                self.ready.append((name, coro, label + "!"))
            except StopIteration as e:
                results[name] = e.value
        return results


async def worker(name, n):
    total = 0
    for i in range(n):
        got = await Sleep(name + str(i))
        total += len(got)
    return name, total


loop = Loop()
loop.spawn(worker("a", 2), "A")
loop.spawn(worker("bb", 3), "B")
print(loop.run())
print(loop.log)


async def raiser():
    await Sleep("r")
    raise KeyError("deep")


async def middle():
    try:
        return await raiser()
    except KeyError as e:
        return "middle caught " + str(e)


print(run(middle()))


async def cleanup_on_close(log):
    try:
        await Sleep("wait")
    finally:
        log.append("cleanup")


log = []
co = cleanup_on_close(log)
print(co.send(None), type(co.cr_await).__name__)
co.close()
print(log, co.cr_await)
co = cleanup_on_close(log)
co.send(None)
try:
    co.throw(RuntimeError("stop"))
except RuntimeError as e:
    print("thrown through:", e, log)


# await in every kind of expression and statement, in CPython's order.
async def val(x):
    await Sleep("v" + str(x))
    return x


def kw(a, b=0, *rest, **opts):
    return (a, b, rest, sorted(opts.items()))


class Box:
    def __init__(self):
        self.n = 1
        self.items = {"k": 10}


async def exprs():
    out = []
    out.append(kw(await val(1), b=await val(2)))
    out.append(kw(*[await val(3), 4], **{"z": await val(5)}))
    out.append({"a": await val(6), **{"b": await val(7)}})
    out.append({await val(8), 9})
    out.append(f"x={await val(10)} y={await val(11):>4}")
    xs = list(range(10))
    out.append(xs[await val(2):await val(5)])
    out.append([*range(await val(2)), await val(9)])
    out.append((y := await val(12)) + y)
    out.append(~(await val(1)))
    out.append(await val(3) ** 2)
    out.append(-await val(4))
    out.append(await val(1) if await val(0) else await val(2))
    out.append(await val(1) and await val(0))
    b = Box()
    b.n += await val(5)
    b.items["k"] += await val(5)
    out.append((b.n, b.items))
    try:
        raise ValueError(await val(13))
    except ValueError as e:
        out.append(("raised", e.args))
    try:
        assert await val(0), await val(14)
    except AssertionError as e:
        out.append(("assert", e.args))
    assert await val(1), await val(99)
    i = 0
    while await val(i) < 3:
        i += 1
    out.append(("while", i))
    return out


loop = Loop()
loop.spawn(exprs(), "exprs")
for item in loop.run()["exprs"]:
    print(item)
print(len(loop.log), loop.log[:4])
