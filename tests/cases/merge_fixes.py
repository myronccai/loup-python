# Fixes made while merging the lang, json, frames and traceback packages:
# dict keys of different kinds that are equal, a dict changed by a key's
# __eq__ during ==, builtin dunders on a builtin's subclass, huge format
# widths, deep frozendict hashing, locals() in module and class
# comprehensions, the buffer protocol (PEP 688), sys.intern, closures,
# __class__ cells and traceback frames.
import sys
import traceback


class Key:
    def __init__(self, n):
        self.n = n

    def __eq__(self, other):
        print("eq", self.n, other if isinstance(other, int) else other.n)
        return other == self.n if isinstance(other, int) else other.n == self.n

    def __hash__(self):
        return hash(self.n)


d = {1: "int"}
print(d.get(Key(1)), Key(1) in d, Key(2) in d)
d2 = {Key(3): "key"}
print(d2.get(3), 3 in d2)
d2[3] = "replaced"
print(len(d2), list(d2.values()))
print({1, 2} == {Key(1), 2})


class Clear:
    def __eq__(self, other):
        a.clear()
        return True

    def __hash__(self):
        return 13


a = {Clear(): 0}
b = {Clear(): Clear()}
print(a == b)


class D(dict):
    pass


dd = D({None: None})
D.__getitem__ = lambda self, item: 42
print(dd[None])
D.__getitem__ = dict.__getitem__
print(dd[None], dict.__len__(dd), list(dict.__iter__(dd)), dict.__contains__(dd, None))

for spec in ["1" * 30 + "d", "." + "9" * 25 + "f"]:
    try:
        format(0, spec)
    except ValueError as e:
        print("ValueError", e)

fd = frozendict({0: 0})
for _ in range(100_000):
    fd = frozendict({0: fd})
try:
    hash(fd)
except RecursionError as e:
    print("RecursionError", "frozendict" in str(e))

r = [locals() for z in [1]][0]
print(sorted(k for k in r if not k.startswith("__")), [eval("z + 1") for z in [5]])


class K:
    a = 2
    r = [sorted(locals()) for z in [1]]


print(K.r)


class Buf:
    def __init__(self):
        self.data = bytearray(b"hello")

    def __buffer__(self, flags):
        return memoryview(self.data)

    def __release_buffer__(self, view):
        print("released")


buf = Buf()
print(bytes(buf))
with memoryview(buf) as m:
    print(m[1], m.nbytes)
print(memoryview(b"abc").__buffer__(0).tobytes(), bytearray(b"xy").__buffer__(0).tolist())

for args in [(), (b"abc",), ("a", "b")]:
    try:
        sys.intern(*args)
    except TypeError as e:
        print("TypeError", e)


def outer():
    x = 1

    def inner():
        return x
    try:
        del inner.__closure__
    except AttributeError as e:
        print("AttributeError", e)
    return inner.__closure__[0].cell_contents


print(outer())


class A:
    def m(self):
        def nested():
            return __class__
        return nested()


print(A().m() is A)


def f():
    x = 41
    raise ValueError("boom")


def g():
    try:
        f()
    except ValueError as e:
        tb = e.__traceback__
        print(tb.tb_frame is sys._getframe(), tb.tb_frame.f_code.co_name)
        inner = tb.tb_next
        fr = inner.tb_frame
        print(fr.f_code.co_name, dict(fr.f_locals), fr.f_back is sys._getframe(), inner.tb_lineno == fr.f_lineno)


g()
try:
    exec("def h():\n    return 1 / 0\nh()", {})
except ZeroDivisionError as e:
    print([(fs.name, fs.filename) for fs in traceback.extract_tb(e.__traceback__)][1:])
try:
    class Bad:
        x = 1 + "a"
except TypeError as e:
    print([(fs.name, fs.lineno) for fs in traceback.extract_tb(e.__traceback__)])


# __exit__ and __aexit__ run while the exception is being handled; an
# exception they raise has it as its context. (Coroutines run by hand, as
# asyncio's event loop needs sockets under `loup run`.)
import types


def suspend_once():
    # What asyncio.sleep(0) does: give control back to the runner once.
    yield
    return


sleep0 = types.coroutine(suspend_once)


def run_coroutine(coro: object) -> object:
    while True:
        try:
            coro.send(None)
        except StopIteration as stop:
            result = stop.value
            return result


class CM:
    def __enter__(self):
        return self

    def __exit__(self, t, v, tb):
        print("exit handling", sys.exception() is v)
        if t is KeyError:
            raise ValueError("from exit")


def with_raise():
    with CM():
        raise KeyError(1)


try:
    with_raise()
except ValueError as e:
    print(repr(e), repr(e.__context__))


class ACM:
    async def __aenter__(self):
        return self

    async def __aexit__(self, t, v, tb):
        print("aexit handling", sys.exception() is v)
        await sleep0()
        print("after await", sys.exception() is v)
        if t is KeyError:
            raise RuntimeError("in aexit")


async def async_with():
    for i in [IndexError, KeyError]:
        try:
            async with ACM():
                raise i(2)
        except (IndexError, RuntimeError) as e:
            print(repr(e), repr(e.__context__), sys.exception() is e)
    print("after", sys.exception())


run_coroutine(async_with())
