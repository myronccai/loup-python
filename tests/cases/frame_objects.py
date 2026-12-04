# Frame objects: sys._getframe() and inspect.currentframe() for module,
# function, class-body, exec/eval, generator and coroutine frames, f_back
# chains, live f_lineno, f_locals (PEP 667: a write-through proxy in a
# function, the namespace elsewhere), locals() snapshots, eval/exec/locals
# called as values, gi_frame/cr_frame/ag_frame, and the inspect, traceback,
# warnings and logging code that walks frames.
import inspect
import io
import logging
import sys
import traceback
import types
import warnings


def attempt(label, fn):
    try:
        print(label, "->", fn())
    except Exception as e:
        print(label, "->", type(e).__name__ + ":", e)


def where(f):
    return (f.f_code.co_name, f.f_lineno)


# --- the frame chain
def inner(a, b=2):
    x = a + b
    f = sys._getframe()
    print("inner", where(f), where(f.f_back), where(f.f_back.f_back))
    print("same object", sys._getframe() is f, f.f_back is sys._getframe(1))
    print("locals", sorted(f.f_locals), sorted(f.f_back.f_locals))
    return f


def outer(n):
    y = n * 2
    return inner(y)


fr = outer(3)
print("finished", fr.f_lineno, where(fr.f_back), dict(fr.f_locals) == {"a": 6, "b": 2, "x": 8, "f": fr})
print("chain ends here", fr.f_back.f_back is sys._getframe())
top = sys._getframe()
print("module", top.f_code.co_name, top.f_back, top.f_globals is globals(), top.f_locals is globals())
print("builtins", top.f_builtins is __builtins__.__dict__, type(top) is types.FrameType)
print("lasti", type(top.f_lasti).__name__, top.f_trace, top.f_trace_lines, top.f_trace_opcodes)
print("currentframe", inspect.currentframe() is top)
attempt("too deep", lambda: sys._getframe(1000))
attempt("set f_lineno", lambda: setattr(top, "f_lineno", 3))
attempt("set f_globals", lambda: setattr(top, "f_globals", {}))
attempt("new attribute", lambda: setattr(top, "spam", 1))
attempt("clear running", lambda: top.clear())
top.f_trace = print
print("f_trace kept", top.f_trace is print)
top.f_trace = None


def live():
    f = sys._getframe()
    first = f.f_lineno
    second = f.f_lineno
    return second - first


print("live f_lineno", live())


# --- f_locals writes through to the function's variables (PEP 667)
def write_through():
    x = 1
    proxy = sys._getframe().f_locals
    proxy["x"] = 42
    proxy["extra"] = "e"
    print("wrote", x, proxy["extra"], "extra" in proxy, len(proxy), type(proxy).__name__)
    attempt("del variable", lambda: proxy.__delitem__("x"))
    del proxy["extra"]
    print("extra gone", "extra" in proxy, sorted(proxy.keys()))
    attempt("missing", lambda: proxy["nope"])
    print("get", proxy.get("x"), proxy.get("nope", 0), proxy.setdefault("x", 9))
    print("copy is a dict", type(proxy.copy()).__name__, proxy == proxy.copy())
    attempt("hash", lambda: hash(proxy))


write_through()


def closure_write():
    v = 10

    def k():
        nonlocal v
        proxy = sys._getframe().f_locals
        print("closure sees", proxy["v"])
        proxy["v"] = 11
    k()
    print("closure wrote", v)


closure_write()


def callers_variables():
    xs = [1, 2, 3]
    peek()
    return xs


def peek():
    sys._getframe(1).f_locals["xs"] = "replaced"


print("caller's variable", callers_variables())


def snapshot():
    a = 1
    d = locals()
    a = 2
    sys._getframe().f_locals["b"] = 3
    print("snapshot", d, locals())


snapshot()


# --- class bodies, exec and eval run in frames of their own
class C:
    f = sys._getframe()
    print("class body", f.f_code.co_name, f.f_locals is locals(), f.f_back.f_code.co_name)
    sys._getframe().f_locals["added"] = "yes"


print("class attribute", C.added, C.f.f_lineno)
print("eval frame", eval("sys._getframe().f_code.co_name"), eval("sys._getframe(1).f_code.co_name"))
exec("print('exec frame', sys._getframe().f_code.co_filename, sys._getframe().f_back.f_code.co_name)")


def uses_eval():
    q = 5
    return eval("q + 1"), [eval(s) for s in ["q"]]


print("eval sees locals", uses_eval())
my_eval = eval
my_locals = locals
my_vars = vars
my_dir = dir
my_exec = exec


def builtins_as_values():
    q = 7
    my_exec("print('exec as value', q)")
    return my_eval("q * 2"), list(map(eval, ["q"])), my_locals(), my_vars(), my_dir()


print("as values", builtins_as_values())
ns = {}
exec("a = 1\ndef f():\n    return a\nb = f()", ns)
print("exec namespace", ns["b"], ns["f"].__globals__ is ns)
g = {}
l = {}
exec("x = 1\ny = x + 1", g, l)
print("separate locals", sorted(k for k in g if k != "__builtins__"), sorted(l))
exec("z = top is not None", locals=l)
print("locals keyword", l["z"], eval("z", None, l), eval("x + 1", globals={"x": 1}))
attempt("function skips exec locals", lambda: exec("a = 1\ndef f():\n    return a\nf()", {}, {}))
exec("print('comprehension sees exec locals', [q for _ in range(2)])", {}, {"q": 1})


def exec_snapshot():
    q = 5
    exec("q = 6\ndef k():\n    return __name__\nprint('exec in function', q, k(), k.__code__.co_filename)")
    print("function keeps", q, [eval("q + i") for i in range(2)], [sorted(locals()) for i in range(1)])
    exec("x_g = 7\ndef f():\n    global x_g\n    return x_g\nprint('declared global', f())")


exec_snapshot()
print("stored in globals", x_g)


# --- generator and coroutine frames
def gen():
    x = 1
    yield sys._getframe()
    yield 2


g = gen()
print("gen created", g.gi_frame is not None, g.gi_running, g.gi_suspended, g.gi_code.co_name)
gf = next(g)
print("gen frame", gf is g.gi_frame, gf.f_back, g.gi_suspended, gf.f_generator is g, gf.f_lineno)
print("gen state", inspect.getgeneratorstate(g), inspect.getgeneratorlocals(g))
attempt("clear suspended", lambda: gf.clear())
list(g)
print("gen finished", g.gi_frame, inspect.getgeneratorstate(g), inspect.getgeneratorlocals(g))


def gen_running():
    yield g2.gi_running, g2.gi_frame is sys._getframe(), inspect.getgeneratorstate(g2)


g2 = gen_running()
print("gen running", next(g2))


def delegate():
    print("yieldfrom while running", outer_gen.gi_yieldfrom)
    yield


def delegating():
    yield from delegate()


outer_gen = delegating()
outer_gen.send(None)
print("yieldfrom", outer_gen.gi_yieldfrom.gi_code.co_name)


async def coro():
    return 1


c = coro()
print("coro", inspect.getcoroutinestate(c), c.cr_frame.f_code.co_name, c.cr_running, c.cr_await,
      c.cr_origin, c.cr_suspended, c.cr_code.co_name)
try:
    c.send(None)
except StopIteration as e:
    print("coro done", e.value, inspect.getcoroutinestate(c), c.cr_frame)


async def agen():
    yield 1


ag = agen()
print("async gen", ag.ag_frame.f_code.co_name, ag.ag_running, ag.ag_await, inspect.getasyncgenstate(ag))


# --- tools that walk frames
def tools():
    fr = inspect.currentframe()
    info = inspect.getframeinfo(fr)
    print("frameinfo", info.function, info.lineno, info.code_context, info.index)
    print("outer frames", [(f.function, f.lineno) for f in inspect.getouterframes(fr)][:3])
    print("stack", [f.function for f in inspect.stack()][:3])
    print("extract_stack", [(s.name, s.lineno, s.line) for s in traceback.extract_stack()][-2:])
    print("walk_stack", [(f.f_code.co_name, n) for f, n in traceback.walk_stack(None)][:2])
    buf = io.StringIO()
    traceback.print_stack(limit=1, file=buf)
    print("print_stack", buf.getvalue().replace(__file__, "FILE").strip())


def call_tools():
    tools()


call_tools()


def warn_here():
    warnings.warn("careful", UserWarning, stacklevel=2)


with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")
    warn_here()
print("warning", caught[0].lineno, caught[0].filename == __file__, caught[0].message)
stream = io.StringIO()
log = logging.getLogger("frames")
handler = logging.StreamHandler(stream)
handler.setFormatter(logging.Formatter("%(funcName)s:%(lineno)d:%(module)s:%(message)s"))
log.addHandler(handler)
log.propagate = False


def log_here():
    log.warning("hi")


log_here()
print("logging", stream.getvalue().strip())


def module_names():
    return sys._getframemodulename(), sys._getframemodulename(1), sys._getframe(1).f_globals["__name__"]


print("module names", module_names())
print("repr", repr(sys._getframe()).replace(__file__, "FILE")[:6])
