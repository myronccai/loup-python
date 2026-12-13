# Exceptions made and caught on the VM's direct paths: the constructor of
# an exception class (kept per class, and forgotten when __new__ or the
# bases change), the families whose constructors set attributes, except
# clauses tested in place, the frame of a traceback entry, and the
# exception being handled across a yield.
import sys


def show(e):
    attrs = {}
    for name in ("errno", "strerror", "filename", "filename2", "msg", "lineno", "name", "obj", "path",
                 "encoding", "object", "start", "end", "reason", "characters_written"):
        if hasattr(e, name):
            attrs[name] = getattr(e, name)
    return "%s %r %r" % (type(e).__name__, e.args, attrs)


print("--- builtin exceptions")
for make in (lambda: ValueError(), lambda: ValueError("x"), lambda: KeyError("k", 2),
             lambda: OSError(2, "No such file"), lambda: OSError(2, "No such file", "f.txt"),
             lambda: OSError(13, "denied", "a", None, "b"), lambda: OSError("one"),
             lambda: BlockingIOError(11, "again", 5), lambda: SyntaxError("bad"),
             lambda: SyntaxError("bad", ("f.py", 3, 4, "x = (", 3, 6)), lambda: IndentationError("ind"),
             lambda: UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid"),
             lambda: UnicodeEncodeError("ascii", "é", 0, 1, "nope"),
             lambda: UnicodeTranslateError("é", 0, 1, "nope"),
             lambda: ImportError("msg", name="m", path="p"), lambda: ModuleNotFoundError("no", name="q"),
             lambda: AttributeError("a", name="n", obj=3), lambda: NameError("x", name="x"),
             lambda: StopIteration(5), lambda: SystemExit(2), lambda: ExceptionGroup("g", [ValueError(1)])):
    try:
        print(show(make()))
    except Exception as x:
        print("error", type(x).__name__, x)
for bad in (lambda: ValueError(x=1), lambda: AttributeError(nope=1), lambda: ImportError(bogus=1),
            lambda: UnicodeDecodeError("utf-8"), lambda: SyntaxError("m", (1, 2)), lambda: Exception(x=1),
            lambda: KeyError(x=1), lambda: OSError(2, "m", x=1), lambda: FileNotFoundError(x=1),
            lambda: SyntaxError("m", x=1), lambda: UnicodeDecodeError(x=1), lambda: StopIteration(x=1),
            lambda: BaseExceptionGroup("g", [ValueError()], x=1), lambda: ExceptionGroup("g", [ValueError()], x=1),
            lambda: NameError(x=1), lambda: NameError(name=None)):
    try:
        bad()
        print("no error")
    except TypeError as x:
        print("TypeError", x)


print("--- subclasses")
class Plain(ValueError):
    pass


class WithInit(Exception):
    def __init__(self, a, b=2):
        self.total = a + b


class SuperInit(LookupError):
    def __init__(self, *args):
        super().__init__(*args)
        self.n = len(args)


class Both(ValueError, AttributeError):
    pass


class MyOS(OSError):
    pass


class NotNone(Exception):
    def __init__(self):
        return 1


class KwInit(ValueError):
    def __init__(self, **kw):
        self.kw = kw


class KwNew(ValueError):
    def __new__(cls, *a, **kw):
        return super().__new__(cls)


class KwSuper(Exception):
    def __init__(self, **kw):
        super().__init__(**kw)


for make in (lambda: Plain(1, 2), lambda: WithInit(1), lambda: WithInit(1, b=5), lambda: SuperInit("a", "b"),
             lambda: Both("v", name="nm", obj=None), lambda: MyOS(2, "gone", "f"), lambda: OSError(2, "gone", "f")):
    e = make()
    print(show(e), vars(e))
for bad in (lambda: NotNone(), lambda: Plain(x=1), lambda: KwNew(x=1), lambda: KwSuper(y=2)):
    try:
        bad()
        print("no error")
    except TypeError as x:
        print("TypeError", x)
print(KwInit(x=1).kw)

made = []


def counting_new(cls, *args):
    made.append(args)
    return Exception.__new__(cls, *args)


print(show(Plain("before")))
Plain.__new__ = counting_new
print(show(Plain("after")), made)
del Plain.__new__
print(show(Plain("deleted")), made)


class Late(Exception):
    pass


print(show(Late(1)))
Late.__init__ = lambda self, *a: setattr(self, "late", a)
e = Late(2)
print(show(e), e.late)


class A(Exception):
    pass


class B(Exception):
    def __init__(self, *a):
        self.fromB = a


class C(A):
    pass


print(show(C(1)), vars(C(1)))
C.__bases__ = (B,)
print(show(C(1)), vars(C(1)), C.__mro__[1].__name__)


class Meta(type):
    def __call__(cls, *args):
        print("Meta.__call__", args)
        return super().__call__(*args)


class Metered(Exception, metaclass=Meta):
    pass


print(show(Metered(7)))


print("--- except clauses")
def classify(exc):
    try:
        raise exc
    except (KeyError, IndexError) as e:
        return "lookup " + type(e).__name__
    except ValueError:
        return "value"
    except BaseException as e:
        return "base " + type(e).__name__


for exc in (KeyError, IndexError(1), ValueError, Plain, Both, TypeError("t"), KeyboardInterrupt):
    print(classify(exc))


def bad_clause():
    try:
        raise ValueError("inner")
    except 42:
        pass


try:
    bad_clause()
except TypeError as e:
    print("TypeError", e, "| context:", repr(e.__context__))


def match_flag():
    out = []
    for exc in (ValueError, KeyError):
        try:
            raise exc
        except ValueError:
            out.append("v")
        except Exception:
            out.append("other")
        finally:
            out.append("f")
    return out


print(match_flag())


print("--- the frame of a traceback entry")
def fails(a, b):
    c = a + b
    unused = [c] * 2
    raise RuntimeError(c)


def outer():
    x = "outer local"
    fails(1, 2)


try:
    outer()
except RuntimeError as e:
    tb = e.__traceback__
    while tb is not None:
        f = tb.tb_frame
        names = sorted(f.f_locals) if f.f_code.co_name != "<module>" else "(module)"
        print(f.f_code.co_name, tb.tb_lineno - f.f_code.co_firstlineno, names,
              f.f_locals.get("c"), f.f_locals.get("x"))
        tb = tb.tb_next


def cells():
    shared = "cell"
    def inner():
        return shared
    raise KeyError(inner())


try:
    cells()
except KeyError as e:
    f = e.__traceback__.tb_next.tb_frame
    print(f.f_code.co_name, sorted(f.f_locals), f.f_locals["shared"])


print("--- handled exceptions across a yield")
def gen():
    try:
        raise ValueError("in gen")
    except ValueError:
        yield repr(sys.exception())
        yield repr(sys.exception())
    yield repr(sys.exception())


g = gen()
print(next(g), repr(sys.exception()))
try:
    raise KeyError("outside")
except KeyError:
    print(next(g), repr(sys.exception()))
print(next(g), repr(sys.exception()))


def reraise():
    try:
        raise IndexError("first")
    except IndexError:
        try:
            raise
        except IndexError as e:
            return repr(e), e.__context__


print(reraise())


def stop_in_gen():
    yield 1
    raise StopIteration("leak")


try:
    list(stop_in_gen())
except RuntimeError as e:
    print("RuntimeError", e, repr(e.__cause__))


print("--- getattr with a default")
class G:
    plain = 1

    @property
    def gone(self):
        raise AttributeError("from the property")

    @property
    def broken(self):
        raise KeyError("not an AttributeError")

    def __getattr__(self, name):
        if name.startswith("dyn"):
            return "made " + name
        raise AttributeError(name)


class Name(str):
    pass


g = G()
for name in ("plain", "gone", "dynamic", "absent", Name("plain"), Name("dynx")):
    print(repr(name), getattr(g, name, "default"), hasattr(g, name))
try:
    getattr(g, "broken", "default")
except KeyError as e:
    print("KeyError", e)
for bad in (lambda: getattr(g, 1, None), lambda: getattr(g, None)):
    try:
        bad()
    except TypeError as e:
        print("TypeError", e)
print(getattr(1, "real", None), getattr(1, "nope", "d"), getattr(G, "plain", None), getattr(G, "gone", None) is not None)
