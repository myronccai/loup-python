# `with` statements whose manager's __enter__ and __exit__ are functions on
# its class (the VM calls them as it calls methods) and the managers it
# leaves to the general code: each against what CPython does.
import contextlib
import sys
import traceback

log = []


class Mgr:
    def __init__(self, name, ret=None, exit_ret=None):
        self.name = name
        self.ret = ret
        self.exit_ret = exit_ret

    def __enter__(self):
        log.append(("enter", self.name))
        return self.ret if self.ret is not None else self

    def __exit__(self, et, ev, tb):
        log.append(("exit", self.name, et.__name__ if et is not None else None, sys.exc_info()[0] is not None))
        return self.exit_ret


def plain():
    with Mgr("a", ret=5) as v:
        log.append(("body", v))
    with Mgr("b", exit_ret=True):
        log.append("truthy exit, no exception")
    with Mgr("c") as m:
        log.append(("self", m.name))
    return log[-6:]


def returns():
    def f():
        with Mgr("r"):
            return "returned"
    def g():
        for i in range(3):
            with Mgr("loop" + str(i)):
                if i == 0:
                    continue
                if i == 1:
                    break
        return "after loop"
    del log[:]
    out = [f(), g()]
    out.append(list(log))
    return out


def exceptions():
    del log[:]
    out = []
    try:
        with Mgr("x"):
            raise ValueError("inside")
    except ValueError as e:
        out.append(("caught", str(e)))
    with Mgr("s", exit_ret=1):
        raise KeyError("suppressed")
    out.append("after suppressed")

    class BadEnter:
        def __enter__(self):
            raise RuntimeError("enter failed")

        def __exit__(self, *a):
            log.append("bad exit ran")

    try:
        with BadEnter():
            out.append("not reached")
    except RuntimeError as e:
        out.append(("enter raised", str(e)))

    class BadExit:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            raise OSError("exit failed")

    try:
        with BadExit():
            out.append("body ran")
    except OSError as e:
        out.append(("exit raised", str(e), e.__context__))
    out.append(list(log))
    return out


def signatures():
    out = []

    class TwoArgEnter:
        def __enter__(self, extra):
            return extra

        def __exit__(self, *a):
            return False

    class FewExit:
        def __enter__(self):
            return 1

        def __exit__(self):
            return False

    class Defaults:
        def __enter__(self, extra=7):
            return extra

        def __exit__(self, a, b, c, d=None):
            log.append(("defaults exit", d))

    for cls in (TwoArgEnter, FewExit):
        try:
            with cls() as v:
                out.append(("body", cls.__name__, v))
        except TypeError as e:
            out.append(("TypeError", str(e)))
    with Defaults() as v:
        out.append(("defaults", v))
    return out


def other_callables():
    out = []

    class Static:
        @staticmethod
        def __enter__():
            return "static enter"

        @classmethod
        def __exit__(cls, *a):
            log.append(("classmethod exit", cls.__name__))

    class Builtin(dict):
        __enter__ = dict.copy
        __exit__ = lambda self, *a: log.append("lambda exit")

    class CallableObj:
        def __call__(self, *a):
            return ("callable obj", len(a))

    class WithCallable:
        __enter__ = CallableObj()

        def __exit__(self, *a):
            return None

    del log[:]
    with Static() as v:
        out.append(v)
    with Builtin(a=1) as v:
        out.append(v)
    with WithCallable() as v:
        out.append(v)
    out.append(list(log))
    return out


def lookup_rules():
    out = []

    class OnlyInstance:
        pass

    o = OnlyInstance()
    o.__enter__ = lambda: 1
    o.__exit__ = lambda *a: None
    try:
        with o:
            out.append("instance methods used")
    except TypeError as e:
        out.append(("TypeError", str(e)))

    class NoExit:
        def __enter__(self):
            return 1

    try:
        with NoExit():
            pass
    except TypeError as e:
        out.append(("TypeError", str(e)))

    class GA:
        def __getattribute__(self, name):
            raise AttributeError(name)

        def __enter__(self):
            return "special lookup"

        def __exit__(self, *a):
            return None

    with GA() as v:
        out.append(v)

    class Swapped:
        def __enter__(self):
            return "first"

        def __exit__(self, *a):
            log.append("first exit")

    del log[:]
    m = Swapped()
    with m as v:
        out.append(v)
    Swapped.__enter__ = lambda self: "second"
    with m as v:
        out.append(v)
    out.append(list(log))
    return out


def frames():
    out = []

    class Peek:
        def __enter__(self):
            f = sys._getframe(1)
            out.append(("enter caller", f.f_code.co_name, f.f_lineno - first_line))
            return self

        def __exit__(self, *a):
            f = sys._getframe(1)
            out.append(("exit caller", f.f_code.co_name, f.f_lineno - first_line))
            out.append(("exit stack", [s.name for s in traceback.extract_stack(limit=3)][:2]))

    first_line = sys._getframe().f_lineno
    with Peek():
        pass
    return out


def nested_and_multi():
    del log[:]
    with Mgr("outer"), Mgr("inner") as i:
        with Mgr("deepest"):
            log.append(("inner is", i.name))
    return list(log)


@contextlib.contextmanager
def cm(tag):
    log.append(("cm before", tag))
    try:
        yield tag
    finally:
        log.append(("cm after", tag))


def generator_managers():
    del log[:]
    out = []
    with cm("one") as t:
        out.append(t)
    try:
        with cm("two"):
            raise ValueError("into cm")
    except ValueError:
        out.append("cm passed it on")
    with contextlib.suppress(ZeroDivisionError):
        1 / 0
    out.append("suppressed by contextlib")

    def gen():
        with Mgr("in gen"):
            yield 1
            yield 2
    out.append(list(gen()))
    out.append(list(log))
    return out


def recursion(n):
    with Mgr("rec" + str(n)):
        if n > 0:
            return recursion(n - 1) + 1
        return 0


def tracebacks():
    class Boom:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            raise LookupError("from exit")

    def run():
        with Boom():
            pass

    try:
        run()
    except LookupError:
        names = [fs.name for fs in traceback.extract_tb(sys.exc_info()[2])]
        return names
    return None


print("plain", plain())
print("returns", returns())
print("exceptions", exceptions())
print("signatures", signatures())
print("other callables", other_callables())
print("lookup rules", lookup_rules())
print("frames", frames())
print("nested", nested_and_multi())
print("generators", generator_managers())
del log[:]
print("recursion", recursion(3), log)
print("tracebacks", tracebacks())
