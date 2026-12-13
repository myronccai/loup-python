# Calling exception classes: the classes the VM makes itself (BaseException's
# __init__ and __new__, no family with attributes of its own) and every kind
# it must leave to the general call, with the instances' state compared
# against CPython.
import copy
import pickle


def state(e):
    d = {k: v for k, v in vars(e).items()}
    return (type(e).__name__, e.args, str(e), repr(e), e.__traceback__, e.__context__, e.__cause__,
            e.__suppress_context__, sorted(d))


class Plain(Exception):
    pass


class PlainChild(Plain):
    kind = "child"


class WithInit(Exception):
    def __init__(self, a, b=2):
        super().__init__(a)
        self.b = b


class WithNew(Exception):
    def __new__(cls, *args):
        inst = super().__new__(cls, *args)
        inst.made = len(args)
        return inst


class Meta(type):
    pass


class WithMeta(Exception, metaclass=Meta):
    pass


class Later(Exception):
    pass


class LaterChild(Later):
    pass


class MyOS(OSError):
    pass


class MyKey(KeyError):
    pass


def basics():
    out = []
    for cls in [Exception, ValueError, TypeError, KeyError, IndexError, RuntimeError, StopIteration,
                ZeroDivisionError, ArithmeticError, LookupError, UserWarning, DeprecationWarning,
                NotImplementedError, AssertionError, Plain, PlainChild, MyKey]:
        out.append(state(cls()))
        out.append(state(cls("x")))
        out.append(state(cls(1, "two", None)))
    out.append(state(ValueError(*range(10))))
    out.append(StopIteration(5).value)
    out.append(StopIteration().value)
    out.append(SystemExit(3).code)
    out.append(SystemExit().code)
    out.append(SystemExit(1, 2).code)
    out.append(KeyError("k").args)
    out.append(str(KeyError("k")))
    out.append(PlainChild("y").kind)
    return out


def leaves_to_general():
    out = []
    w = WithInit(1)
    out.append((w.args, w.b))
    w2 = WithInit(1, b=5)
    out.append((w2.args, w2.b))
    n = WithNew(1, 2)
    out.append((n.args, n.made))
    m = WithMeta("m")
    out.append((type(type(m)).__name__, m.args))
    o = OSError(2, "No such file", "f.txt")
    out.append((type(o).__name__, o.args, o.errno, o.strerror, o.filename))
    out.append((type(OSError("one")).__name__, OSError("one").errno))
    out.append(type(MyOS(2, "x")).__name__)
    ie = ImportError("msg", name="mod", path="/p")
    out.append((ie.args, ie.name, ie.path, ie.msg))
    ae = AttributeError("a", name="n", obj=1)
    out.append((ae.args, ae.name, ae.obj))
    ne = NameError("nm", name="q")
    out.append((ne.args, ne.name))
    ue = UnicodeDecodeError("utf-8", b"\xff", 0, 1, "bad")
    out.append((ue.args, ue.start, ue.reason))
    se = SyntaxError("bad", ("f.py", 1, 2, "x y", 1, 3))
    out.append((se.args[0], se.lineno, se.offset, se.text))
    try:
        ValueError(x=1)
    except TypeError as e:
        out.append(("TypeError", str(e)))
    args = ("a", "b")
    out.append(ValueError(*args).args)
    kw = {}
    out.append(ValueError("k", **kw).args)
    eg = ExceptionGroup("grp", [ValueError(1), TypeError(2)])
    out.append((eg.message, [type(x).__name__ for x in eg.exceptions]))
    return out


def changed_classes():
    out = []
    a = Later(1)
    out.append((a.args, vars(a)))

    def init(self, *args):
        Exception.__init__(self, *args)
        self.seen = args

    Later.__init__ = init
    b = Later(2)
    c = LaterChild(3)
    out.append((b.args, b.seen, c.args, c.seen))
    del Later.__init__
    d = Later(4)
    e = LaterChild(5)
    out.append((d.args, vars(d), e.args, vars(e)))

    def new(cls, *args):
        inst = Exception.__new__(cls, *args)
        inst.via_new = True
        return inst

    LaterChild.__new__ = new
    f = LaterChild(6)
    out.append((f.args, f.via_new))
    del LaterChild.__new__
    g = LaterChild(7)
    out.append((g.args, vars(g)))
    Plain.__init__ = lambda self, *a: setattr(self, "lam", a)
    h = PlainChild(8)
    out.append((h.args, h.lam))
    del Plain.__init__
    out.append(PlainChild(9).args)
    return out


def raising():
    out = []
    for cls in [ValueError, Plain, KeyError, WithInit, Later]:
        try:
            raise cls(1)
        except Exception as e:
            out.append((type(e).__name__, e.args, e.__traceback__ is not None, e.__traceback__.tb_lineno > 0))
    for cls in [ValueError, Plain, StopIteration]:
        try:
            raise cls
        except Exception as e:
            out.append((type(e).__name__, e.args))
    try:
        try:
            raise ValueError("inner")
        except ValueError:
            raise TypeError("outer")
    except TypeError as e:
        out.append((e.args, type(e.__context__).__name__, e.__context__.args))
    try:
        raise RuntimeError("r") from KeyError("cause")
    except RuntimeError as e:
        out.append((e.args, e.__cause__.args, e.__suppress_context__))
    return out


def instances():
    out = []
    e1 = ValueError("same")
    e2 = ValueError("same")
    out.append((e1 is e2, e1 == e2, e1.args == e2.args))
    e1.args = (1, 2)
    out.append((e1.args, str(e1)))
    e1.extra = "x"
    out.append(vars(e1))
    e1.add_note("note")
    out.append(e1.__notes__)
    out.append(e2.with_traceback(None) is e2)
    p = pickle.loads(pickle.dumps(Plain("pick", 2)))
    out.append((type(p).__name__, p.args))
    c = copy.copy(ValueError("cp"))
    out.append(c.args)
    out.append(ValueError("r").__reduce__())
    out.append({KeyError("a"): 1}.__len__())
    classes = [ValueError, KeyError, Plain]
    out.append([classes[i](i).args for i in range(3)])
    out.append([type(x)(*x.args).args for x in [ValueError(1), Plain(2, 3)]])
    gen = (ValueError(i) for i in range(3))
    out.append([x.args for x in gen])
    out.append([IndexError(j, j).args for j in range(2)])
    return out


print("basics", basics())
print("general", leaves_to_general())
print("changed", changed_classes())
print("raising", raising())
print("instances", instances())
