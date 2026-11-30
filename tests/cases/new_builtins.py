# Python 3.15's frozendict, memoryview, ranges past 64 bits, sys._getframe
# and frame objects, types.MethodType, dir() of builtin types, and the
# in-place operators of builtin subclasses.
import copy
import re
import sys
import types


def clean(text):
    return re.sub(r"0x[0-9a-f]+", "ADDR", text)


def attempt(label, fn):
    try:
        print(label, "->", fn())
    except Exception as e:
        print(label, "->", type(e).__name__ + ":", e)


# frozendict (PEP 814).
fd = frozendict({"a": 1, "b": 2}, c=3)
print(frozendict, frozendict.__mro__, [n for n in dir(frozendict) if not n.startswith("__")])
print(fd, len(fd), fd["a"], fd.get("z", 0), list(fd), list(fd.items()), "a" in fd, fd == {"a": 1, "b": 2, "c": 3}, frozendict(), bool(frozendict()))
print(hash(fd) == hash(frozendict(c=3, b=2, a=1)), {fd: "key"}[frozendict(a=1, b=2, c=3)], fd | {"d": 4}, type(fd | {}).__name__, {"x": 0} | fd, type({} | fd).__name__)
print(isinstance(fd, dict), frozendict.fromkeys("ab"), fd.copy() is fd, frozendict(fd) is fd, frozendict([("k", "v")]), dict(fd), {**fd}, sorted(fd), fd.values())
alias = fd
alias |= {"e": 5}
print(alias, fd, alias is fd)
for label, code in [("set item", 'fd["x"] = 1'), ("del item", 'del fd["a"]'), ("update", "fd.update({})"), ("pop", 'fd.pop("a")'), ("unhashable value", "hash(frozendict(a=[]))"), ("not iterable", "frozendict(1)")]:
    try:
        exec(code)
        print(label, "ok")
    except Exception as e:
        print(label, "->", type(e).__name__ + ":", e)


class FD(frozendict):
    pass


print(FD(a=1), str(FD(b=2)), type(FD(a=1).copy()).__name__, FD.fromkeys("x"), type(FD.fromkeys("x")).__name__, copy.copy(fd) is fd, copy.deepcopy(frozendict(k=[1])))

# memoryview.
m = memoryview(b"hello")
print(type(m).__name__, len(m), m[0], m[-1], m[1:3].tobytes(), bytes(m), m.tolist(), list(m), m.readonly, m.nbytes, m.format, m.itemsize, m.ndim, m.shape, m.strides, m.obj, m.contiguous)
print(m == b"hello", m == memoryview(b"hello"), m != b"x", b"x" + m, bytes(m[::2]), m[::-1].tobytes(), m.hex(), m[1:4].hex(":"), hash(m) == hash(b"hello"), clean(repr(m)), isinstance(m, memoryview))
data = bytearray(b"abcdef")
w = memoryview(data)
w[0] = 65
w[1:3] = b"XY"
tail = w[3:]
tail[0] = 100
print(data, w.readonly, w.tobytes(), tail.tobytes(), bytes(w[::2]), w.count(88), w.index(89), w.toreadonly().readonly, w.cast("B").tobytes())
with memoryview(b"ctx") as c:
    print(c.tobytes())
print(clean(repr(c)), b"-".join([memoryview(b"a"), b"b"]), bytearray(memoryview(b"zz")), int.from_bytes(memoryview(b"\x01\x00")), memoryview(memoryview(b"q")).tobytes())
attempt("memoryview of str", lambda: memoryview("str"))
attempt("write read-only", lambda: m.__setitem__(0, 1))
attempt("hash writable", lambda: hash(w))
attempt("size mismatch", lambda: w.__setitem__(slice(0, 2), b"abc"))
attempt("byte range", lambda: w.__setitem__(0, 300))
attempt("released", lambda: c.tobytes())
attempt("index range", lambda: m[10])
attempt("key type", lambda: m["a"])

# range with bounds past 64 bits.
big = 1 << 70
r = range(big, big + 10, 3)
print(r, len(r), list(r), r[0], r[-1], r[1:3], big + 3 in r, big + 4 in r, 5 in r, r.start, r.stop, r.step, bool(r), bool(range(big, big)))
print(list(reversed(r)), r.index(big + 6), r.count(big + 9), r == range(big, big + 12, 3), r == range(big, big + 10, 3), range(-big, 0, big), range(big, -big, -big))
print([x for x in range(big, big + 2)], sum(range(big, big + 3)), list(range(10)[2:5]))
attempt("len past maxsize", lambda: len(range(1 << 100)))
attempt("long index range", lambda: range(big)[big])
attempt("long index missing", lambda: range(big).index(-1))
attempt("index missing", lambda: range(10).index(-1))
attempt("index of str", lambda: range(10).index("a"))
attempt("zero step", lambda: range(0, big, 0))
attempt("float bound", lambda: range(1.5))


# sys._getframe and frame objects.
def inner(first, second=2):
    third = first + second
    frame = sys._getframe()
    return (type(frame).__name__, type(frame) is types.FrameType, sorted((k, v) for k, v in frame.f_locals.items() if k != "frame"),
            frame.f_code.co_name, frame.f_back.f_code.co_name, frame.f_globals["__name__"], frame.f_back.f_back.f_code.co_name)


def outer():
    return inner(1)


print(outer())
top = sys._getframe()
print(top.f_code.co_name, top.f_back, "inner" in top.f_locals, sys._getframemodulename(), isinstance(top.f_builtins, dict))


def caller_name():
    return sys._getframe(1).f_code.co_name, sys._getframemodulename(1)


def calls_caller_name():
    return caller_name()


print(calls_caller_name())
attempt("too deep", lambda: sys._getframe(500))
attempt("FrameType()", lambda: types.FrameType())


def gen_frame():
    local = 5
    yield sys._getframe().f_locals["local"], sys._getframe().f_code.co_name


print(next(gen_frame()))


def chain():
    names = []
    fr = sys._getframe()
    while fr is not None:
        names.append(fr.f_code.co_name)
        fr = fr.f_back
    return names


def via():
    return chain()


print(via())


# types.MethodType, dir() of builtin types, and subclasses of mutable
# builtins under in-place operators.
class Greeter:
    def hello(self):
        return "hello from " + type(self).__name__


g = Greeter()
bound = types.MethodType(Greeter.hello, g)
print(bound(), bound.__self__ is g, type(g.hello)(Greeter.hello, g)())
attempt("method of None", lambda: types.MethodType(Greeter.hello, None))
attempt("method of non-callable", lambda: types.MethodType(1, g))
attempt("method arity", lambda: types.MethodType(Greeter.hello))
print("append" in dir(list), "upper" in dir(str), "keys" in dir(dict), "count" in dir(tuple))


class Stack(list):
    pass


class Registry(dict):
    pass


class Tags(set):
    pass


stack = Stack([1])
same = stack
stack += [2]
stack *= 2
registry = Registry(a=1)
alias_registry = registry
registry |= {"b": 2}
tags = Tags({1})
alias_tags = tags
tags |= {2}
tags -= {1}
print(stack, stack is same, type(stack).__name__, registry, registry is alias_registry, tags, tags is alias_tags)


class Hashed:
    def __init__(self, value):
        self.value = value

    def __hash__(self):
        return self.value


print([hash(Hashed(v)) for v in [2 ** 62, -1, -2 ** 63, 2 ** 64, 7]])
