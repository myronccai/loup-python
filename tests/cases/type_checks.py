# type(name, bases, namespace) and class attributes as CPython 3.15 checks
# them: the name and __qualname__, the namespace's type and order, the
# metaclass of non-class bases, instance lay-out conflicts and __base__,
# the special attributes a class cannot lose, and builtin types, which
# Python code cannot change.
import collections
import types


def show(label, fn):
    try:
        print(label, fn())
    except Exception as e:
        print(label, type(e).__name__, e)


def run(stmt):
    try:
        exec(stmt, globals())
        print(stmt, "ok")
    except Exception as e:
        print(stmt, type(e).__name__, e)


# --- the name and __qualname__
show("nul name", lambda: type("A\x00B", (), {}))
show("bytes name", lambda: type(b"A", (), {}))
A = type("C", (), {})
run("A.__name__ = 'A\\x00B'")
run("A.__name__ = b'A'")
print("name kept", A.__name__)
Q = type("Q", (), {"__qualname__": "B.C"})
print("qualname", Q.__name__, Q.__qualname__, "__qualname__" in Q.__dict__)
show("qualname bytes", lambda: type("A", (), {"__qualname__": b"B"}))
run("Q.__qualname__ = b'B'")
print("qualname kept", Q.__qualname__)

# --- __firstlineno__ goes with __module__
F = type("F", (), {"__firstlineno__": 42})
print("firstlineno", F.__dict__["__firstlineno__"])
F.__module__ = "testmodule"
print("after module", F.__module__, "__firstlineno__" in F.__dict__)
F.__firstlineno__ = 43
print("set again", F.__dict__["__firstlineno__"])

# --- the namespace
show("proxy ns", lambda: type("A", (), types.MappingProxyType({})))
show("list bases", lambda: type("A", [], {}))
od = collections.OrderedDict([("a", 1), ("b", 2)])
od.move_to_end("a")
print("ordered ns", list(type("O", (), od).__dict__.items())[:2])
print("frozendict ns", type("A", (), frozendict({"x": 4})).x)
for doc in "x", b"x", 42, None:
    print("doc", repr(type("D", (), {"__doc__": doc}).__doc__))

# --- bases: metaclass, layout, __base__
show("None base", lambda: type("A", (None,), {}))
show("bool base", lambda: type("A", (bool,), {}))
try:
    class N(None):
        pass
except TypeError as e:
    print("class N(None)", e)


class B:
    def ham(self):
        return "ham%d" % self


class S:
    __slots__ = ("a",)


class E:
    __slots__ = ()


C = type("C", (B, int), {"spam": lambda self: "spam%s" % self})
x = C(42)
print("best base", C.__base__, C.__bases__, x.ham(), x.spam(), x.to_bytes(2, "little"))
print("slots base", S.__base__, type("X", (S,), {}).__base__)
for bases in ((S, int), (int, str), (list, dict), (Exception, int), (B, S), (OSError, ValueError)):
    try:
        print("bases", [b.__name__ for b in bases], type("Z", bases, {}).__base__)
    except TypeError as e:
        print("bases", [b.__name__ for b in bases], e)


class M(E, B):
    __slots__ = ()


m = M()
m.x = 2
print("dict from a later base", m.__dict__, hasattr(M, "__weakref__"), M.__base__)

deep = object
for i in range(40):
    deep = type("Deep%d" % i, (deep,), {})
print("deep", deep.__name__, deep.__base__.__name__, len(deep.__mro__))

# --- special attributes cannot be deleted


class P[T]:
    pass


P.__type_params__ = "whatever"
print("type params", P.__type_params__)
for name in ("__name__", "__qualname__", "__module__", "__type_params__", "__doc__", "__bases__",
             "__annotations__", "__abstractmethods__", "__firstlineno__"):
    run("del P." + name)

# --- builtin types cannot be changed
for stmt in ("int.foo = 1", "del int.foo", "del int.real", "int.__name__ = 'x'", "list.append = 1",
             "type.__doc__ = 1", "object.x = 1", "int.__type_params__ = ()", "del int.__name__",
             "ValueError.x = 1"):
    run(stmt)
print("int unchanged", int.__name__, hasattr(int, "foo"))
