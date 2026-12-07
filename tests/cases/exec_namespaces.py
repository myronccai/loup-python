# exec() and eval() with namespaces that are not plain dicts, as CPython
# 3.15 runs them: frozendict globals and locals, dict subclasses with their
# own item methods, __builtins__ mappings without __build_class__ or with
# their own __import__; builtins.__build_class__ called directly; and
# compile()'s flags check.
import builtins
import types


def show(label, fn):
    try:
        print(label, fn())
    except Exception as e:
        print(label, type(e).__name__, e)


# --- frozendict namespaces
ns = frozendict(x=1, data=[], __builtins__=builtins)
exec("data.append(x)", ns, ns)
print("frozendict read", ns["data"], eval("x + 1", ns, ns))
show("eval no builtins", lambda: eval("", frozendict(), frozendict()))
show("exec no builtins", lambda: exec("x = 1", frozendict({})))
show("exec assign", lambda: exec("x = 1", ns, ns))
show("exec assign locals", lambda: exec("y = 2", {}, frozendict(a=1)))
show("exec read locals", lambda: exec("print('locals a', a)", {}, frozendict(a=1)))


# --- dict subclasses with their own item methods
class Refused(Exception):
    pass


class GetRefused(dict):
    def __getitem__(self, key):
        raise Refused(key)


class Logged(dict):
    def __setitem__(self, key, value):
        print("  set", key, value)
        super().__setitem__(key, value)


show("globals getitem", lambda: exec("globalname", GetRefused({"globalname": 1})))
show("builtins getitem", lambda: exec("superglobal", {"__builtins__": GetRefused({"superglobal": 1})}))
logged = Logged()
exec("a = 1\nb = a + 1", logged)
print("logged", sorted(k for k in logged if k != "__builtins__"))

# --- the code's own __builtins__
frozen_builtins = frozendict(builtins.__dict__)
show("no build_class", lambda: exec("class A: pass", {"__builtins__": {}}))
show("frozen build_class", lambda: exec("class A: pass\nprint('made', A.__name__)", {"__builtins__": frozen_builtins}))
show("frozen builtins set", lambda: exec("__builtins__['g'] = 2", {"__builtins__": frozen_builtins}))
show("no import", lambda: exec("import foo.bar", {"__builtins__": types.MappingProxyType({})}))
ns = {"__builtins__": types.MappingProxyType({"__import__": lambda *args: args})}
exec("import foo.bar", ns)
print("own import", ns["foo"][0], ns["foo"][1] is ns, ns["foo"][3:])
show("own from import", lambda: exec("from a.b import c", {"__builtins__": types.MappingProxyType({"__import__": lambda *args: args})}))

# --- __build_class__ called directly
build = builtins.__build_class__


def body():
    print("  body runs")
    x = 1


A = build(body, "A")
print("built", A.__name__, A.__qualname__, A.__module__, sorted(A.__dict__))


class Meta(type):
    pass


B = build(body, "B", int, metaclass=Meta)
print("built meta", type(B).__name__, B.__bases__)
for args in ((), (body,), (1, "A"), (body, 1)):
    show("build args %d" % len(args), lambda: build(*args))
show("build kwargs", lambda: build(body, "C", metaclass=Meta, extra=1))

# --- compile's flags
show("flags 0xff", lambda: compile("print(42)\n", "<string>", "single", 0xff))
show("flags negative", lambda: compile("1", "<string>", "eval", -1))
show("flags big", lambda: compile("1", "<string>", "eval", 2 ** 31))
show("flags float", lambda: compile("1", "<string>", "eval", 1.5))
print("flags known", type(compile("1", "<string>", "eval", 0x2000 | 0x200)).__name__)

# A function's __builtins__ is its globals' (a module's __dict__), and a
# function types.FunctionType makes with globals that have none takes the
# builtins of the code that made it, for its lookups too.
import builtins as _builtins_module


def _module_level():
    pass


print("function __builtins__", _module_level.__builtins__ is _builtins_module.__dict__)
_fake_builtins = {"None": None, "len": lambda s: 42, "type": type}
_made_ns = {"__builtins__": _fake_builtins}
exec("def made(s): return len(s)\n"
     "copied = type(made)(made.__code__, {})\n"
     "results = (made('abc'), copied('abc'))", _made_ns)
print("exec builtins", _made_ns["results"], _made_ns["made"].__builtins__ is _fake_builtins,
      _made_ns["copied"].__builtins__ is _fake_builtins, "__builtins__" in _made_ns["copied"].__globals__)
