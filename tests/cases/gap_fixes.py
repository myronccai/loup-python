# Gaps found while checking the remaining work against CPython's tests:
# _operator._compare_digest (hmac, secrets), every class's __doc__,
# unbound methods of builtin types (self checks, subclass instances,
# __class_getitem__), a recursive __call__, str keys equal to str subclass
# keys with their own __hash__ (StrEnum), linear-time substring search,
# clamped huge indices, impossible repeats, container dunder arity.
import enum
import hmac
import secrets
import sys
from collections import UserString

import _operator

print(_operator._compare_digest(b"ab", b"ab"), _operator._compare_digest("a", "b"))
for args in [("é", "é"), ("a", b"a"), (1, 2)]:
    try:
        _operator._compare_digest(*args)
    except TypeError as e:
        print("TypeError", e)


class Holder:
    compare = _operator._compare_digest


print(Holder().compare is _operator._compare_digest)
print(hmac.new(b"key", b"msg", "sha256").hexdigest())
print(hmac.compare_digest(b"x", b"x"), len(secrets.token_hex(8)))


class NoDoc:
    pass


class Doc:
    "documented"


class SubDoc(Doc):
    pass


print(NoDoc().__doc__, Doc().__doc__, SubDoc.__doc__, SubDoc().__doc__, "__doc__" in vars(NoDoc))
import email.message

m = email.message.EmailMessage()
m["Subject"] = "hi"
m.set_content("body")
print(m.as_string().splitlines()[0])


class StrSub(str):
    pass


cases = [
    (str.upper, (5,)), (str.__eq__, (5, 5)), (list.append, ("x", 1)), (int.__add__, (True, 1)),
    (list.__getitem__, (5, 0)), (dict.get, ({}.items(), 1)), (str.upper, (StrSub("a"),)),
    (dict.fromkeys, ([1, 2],)), (list.__class_getitem__, (int,)), (str.maketrans, ("a", "b")),
]
for f, a in cases:
    try:
        print("ok", f(*a))
    except TypeError as e:
        print("TypeError", e)


class WrongSlot(int):
    __eq__ = str.__eq__


try:
    WrongSlot() == WrongSlot()
except TypeError as e:
    print("TypeError", e)


class SelfCall:
    pass


SelfCall.__call__ = SelfCall()
try:
    SelfCall()()
except RecursionError:
    print("RecursionError")


class Kind(enum.StrEnum):
    md5 = enum.auto()


d = {Kind.md5: 1}
print("md5" in d, d.get("md5"), Kind.md5 in {"md5": 2}, "md5" in {Kind.md5}, d.keys() == {"md5"})

for n in (1000, 100_000):
    a, b = "a" * n, "b" * n
    hay = a + a + b + a + a
    needle = a + b + b + a
    print(hay.find(needle), hay.count(needle), (hay + needle).find(needle), needle in hay, (hay + needle).rfind(needle))
h = "é" * 3000 + "x" + "€" * 40 + "ü" * 3000 + "x" + "€" * 40
print(h.find("x" + "€" * 40), h.rfind("x" + "€" * 40), h.count("x" + "€" * 40))
print(UserString("a").encode(), complex(UserString("1j")))

print("abc".find("a", 0, sys.maxsize + 1), "abc"[0:2**70], [1, 2, 3][::2**70], "abcd"[::-2**70])
for expr in ["[0] * sys.maxsize", '"ab" * (sys.maxsize // 2 + 1)', 'b"a" * sys.maxsize']:
    try:
        eval(expr)
    except (MemoryError, OverflowError) as e:
        print(type(e).__name__, e)
for f, a in [([].__setitem__, ()), ([].__delitem__, ()), ([].__len__, (1,))]:
    try:
        f(*a)
    except TypeError as e:
        print("TypeError", e)

# Top-level await (PyCF_ALLOW_TOP_LEVEL_AWAIT, the asyncio REPL), functions
# made from module code, compile() of one statement.
# (Coroutines run by hand: under `loup run` asyncio's event loop needs
# sockets.)
import ast
import io
import types


async def give(v: object) -> object:
    return v


def run_coroutine(coro: object) -> object:
    while True:
        try:
            coro.send(None)
        except StopIteration as stop:
            result = stop.value
            return result


tla_ns = {"give": give}
code = compile("a = await give(3)\ndef f():\n    return a\nawait give(a + 1)", "<tla>", "exec",
               flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
print(hex(code.co_flags & 0x80), run_coroutine(eval(code, tla_ns)), tla_ns["a"], tla_ns["f"](), tla_ns["f"].__qualname__)
print(run_coroutine(eval(compile("await give(9)", "<tla>", "eval", flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT), tla_ns)))
run_coroutine(types.FunctionType(compile("[await give(1), a]", "<tla>", "single", flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT), tla_ns)())
print(types.FunctionType(compile("b = a * 2", "<m>", "exec"), tla_ns)(), tla_ns["b"])
try:
    compile("x = 1\ny = 2", "<s>", "single")
except SyntaxError as e:
    print("SyntaxError", e.msg, e.lineno, e.offset)


def gen_x():
    yield x_value


print(list(types.FunctionType(gen_x.__code__, {"x_value": 5})()))

# exec() and eval(): their own __builtins__, locals that are a mapping.
print(eval("len('ab')", {"__builtins__": {"len": len}}))
for builtins_value in [{}, None]:
    try:
        eval("abs(1)", {"__builtins__": builtins_value})
    except (NameError, TypeError) as e:
        print(type(e).__name__, e)


class Names:
    def __getitem__(self, key: str) -> object:
        if key == "a":
            return 12
        raise KeyError(key)


print(eval("a + 1", {}, Names()))

# Builtins' edge cases.
print(list(map(pow, [2, 3], [2, 2], strict=True)), (-8) ** 0.5, round(number=2.5))
for expr in ["list(map(pow, [1, 2], [3], strict=True))", "iter(42, 42)", "type(None)(1)", "bool(NotImplemented)",
             "sum([b'a'], b'')", "chr(2 ** 70)", "dir(type('F', (), {'__dir__': lambda self: 7})())"]:
    try:
        eval(expr)
    except (TypeError, ValueError) as e:
        print(type(e).__name__, e)
print((1).__ne__("a"), object().__ne__(object()), eval(compile(memoryview(b"1 + 1"), "<s>", "eval")))
saved = sys.stdin, sys.stdout
sys.stdin, sys.stdout = io.StringIO("typed\n"), io.StringIO()
answer = input("prompt> ")
captured = sys.stdout.getvalue()
sys.stdin, sys.stdout = saved
print(repr(answer), repr(captured))
sys.stdout.flush()
sys.stdout.buffer.write(b"binary \xc3\xa9\n")
sys.stdout.buffer.flush()
print(type(sys.stdout.buffer).__name__, type(sys.stdin.buffer).__name__)
