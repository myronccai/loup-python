# send, close and throw of generators and coroutines, which the VM calls
# itself (Interp.vmGenFast), and the same names on other objects.
import io
import types


def echo():
    received = []
    try:
        while True:
            value = yield len(received)
            received.append(value)
    except GeneratorExit:
        received.append("closed")
        raise
    finally:
        print("echo finally", received)


g = echo()
print(g.send(None), g.send("a"), g.send("b"), next(g))
print(g.close(), g.close())
try:
    g.send(1)
except StopIteration as e:
    print("StopIteration", e.value)

# A just-started generator takes only None.
g = echo()
try:
    g.send(5)
except TypeError as e:
    print("TypeError", e)
print(g.close())

# close() of a generator that never started runs nothing.
def never():
    print("never runs")
    yield 1


never().close()

# close() gives what the generator returns on GeneratorExit (3.13+), and
# refuses a generator that yields again.
def returns_on_close():
    try:
        yield 1
    except GeneratorExit:
        return "returned"


g = returns_on_close()
next(g)
print(g.close())


def stubborn():
    # (Yields once after GeneratorExit; the close when it is dropped then
    # ends it.)
    try:
        yield 1
    except GeneratorExit:
        pass
    yield 2


g = stubborn()
next(g)
try:
    g.close()
except RuntimeError as e:
    print("RuntimeError", e)

# throw(): caught and yielding, caught and returning, not caught, into a
# generator that has not started or has finished, by class or instance.
def catcher():
    while True:
        try:
            yield "waiting"
        except ValueError as e:
            yield "caught " + str(e)
        except KeyError:
            return "done"


g = catcher()
next(g)
print(g.throw(ValueError("one")), next(g), g.throw(ValueError), next(g))
try:
    g.throw(KeyError("k"))
except StopIteration as e:
    print("StopIteration", e.value)
for target in (catcher(), echo()):
    try:
        target.throw(IndexError("at start"))
    except IndexError as e:
        print("IndexError", e)
try:
    g.throw(TypeError("after the end"))
except TypeError as e:
    print("TypeError", e)
# throw() of what is no exception refuses it itself: the generator does
# not see it.
def catches_type_error():
    try:
        yield 1
    except TypeError:
        yield "caught inside"


g = catches_type_error()
next(g)
for bad in (42, int, "text"):
    try:
        print(g.throw(bad))
    except TypeError as e:
        print("TypeError", e)
print(next(g, "exhausted"))

# A generator that sends to itself while running.
def selfish():
    yield me.send(None)


me = selfish()
try:
    next(me)
except ValueError as e:
    print("ValueError", e)

# Coroutines.
async def answer(x):
    return x * 2


c = answer(21)
try:
    c.send(None)
except StopIteration as e:
    print("coroutine returned", e.value)
try:
    c.send(None)
except RuntimeError as e:
    print("RuntimeError", e)
c = answer(1)
print(c.close())
c = answer(2)
try:
    c.throw(ValueError("into a coroutine"))
except ValueError as e:
    print("ValueError", e)


@types.coroutine
def pause():
    got = yield "paused"
    return got


async def waits():
    return await pause()


c = waits()
print(c.send(None))
try:
    c.send("resumed")
except StopIteration as e:
    print("StopIteration", e.value)
w = answer(5).__await__()
try:
    w.send(None)
except StopIteration as e:
    print("wrapper StopIteration", e.value)

# An async generator has asend, athrow and aclose, not these.
async def agen():
    yield 1


ag = agen()
for call in (lambda: ag.send(None), lambda: ag.close(), lambda: ag.throw(ValueError())):
    try:
        call()
    except AttributeError as e:
        print("AttributeError", e)

# The same names on other objects.
class Channel:
    def __init__(self):
        self.log = []

    def send(self, v):
        self.log.append(v)
        return len(self.log)

    def close(self):
        return "channel closed"

    def throw(self, e):
        return "threw " + type(e).__name__


ch = Channel()
print(ch.send("x"), ch.send("y"), ch.close(), ch.throw(KeyError()))
f = io.StringIO("text")
print(f.close(), f.closed)
for v in ("str", [1], {"a": 1}, {1}):
    try:
        v.close()
    except AttributeError as e:
        print("AttributeError", e)
