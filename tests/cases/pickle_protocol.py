# lanes: native
# CPython's pickle.py (the pure-Python _Pickler and _Unpickler) at every
# protocol: round trips of builtin, library and user objects, shared and
# recursive references, __getstate__/__setstate__, __reduce__, copyreg's
# extension registry, persistent ids, refusals, and pickletools.dis output.
import collections
import copyreg
import datetime
import decimal
import enum
import fractions
import functools
import io
import math
import pickle
import pickletools
import shelve
import sys
import types
import weakref


class Point:
    def __init__(self, x, y):
        self.x = x
        self.y = y

    def __eq__(self, other):
        return type(other) is Point and (self.x, self.y) == (other.x, other.y)

    def __repr__(self):
        return f"Point({self.x}, {self.y})"


class Slotted:
    __slots__ = ("a", "b")

    def __init__(self, a, b):
        self.a = a
        self.b = b

    def __eq__(self, other):
        return type(other) is Slotted and (self.a, self.b) == (other.a, other.b)

    def __repr__(self):
        return f"Slotted({self.a}, {self.b})"


class Outer:
    class Inner:
        def __init__(self, v):
            self.v = v

        def __eq__(self, other):
            return type(other) is Outer.Inner and self.v == other.v

        def __repr__(self):
            return f"Inner({self.v})"


class Color(enum.Enum):
    RED = 1
    GREEN = 2


class MyList(list):
    pass


class MyDict(dict):
    pass


class MyInt(int):
    pass


class MyStr(str):
    pass


class MyTuple(tuple):
    pass


class WithState:
    def __init__(self):
        self.a = 1
        self.cache = "big"

    def __getstate__(self):
        state = self.__dict__.copy()
        del state["cache"]
        return state

    def __setstate__(self, state):
        self.__dict__.update(state)
        self.cache = "rebuilt"


class Reduced:
    def __init__(self, v):
        self.v = v

    def __reduce__(self):
        return (Reduced, (self.v + 1,))


class NewArgs:
    def __new__(cls, a, b=0):
        obj = super().__new__(cls)
        obj.a = a
        obj.b = b
        return obj

    def __getnewargs__(self):
        return (self.a,)


class NewArgsEx:
    def __new__(cls, *, k):
        obj = super().__new__(cls)
        obj.k = k
        return obj

    def __getnewargs_ex__(self):
        return ((), {"k": self.k})


class Err(Exception):
    def __init__(self, code, msg):
        super().__init__(code, msg)
        self.code = code


def func():
    return 1


values = [
    None, True, False, 0, 1, -1, 255, 256, 65535, 65536, 2**31, -2**31, 2**63, -2**100, 1.5, -0.0,
    float("inf"), 1j, "", "abc", "ሴ€", b"", b"bytes", bytearray(b"ba"), (), (1,), (1, 2),
    (1, 2, 3), (1, 2, 3, 4), [], [1, [2]], {}, {"a": 1, 2: "b"}, set(), {1, 2}, frozenset({3}),
    range(1, 10, 2), slice(1, 2, 3), Ellipsis, NotImplemented, Point(1, 2), Slotted(3, [4]),
    Outer.Inner(5), Color.GREEN, MyList([1, 2]), MyDict(a=1), MyInt(7), MyStr("s"), MyTuple((1, 2)),
    len, math.floor, func, Point, Outer.Inner, int, type(None), type(Ellipsis),
    collections.OrderedDict(a=1), collections.deque([1, 2], 5), collections.defaultdict(list, {1: [2]}),
    collections.Counter("abba"), types.SimpleNamespace(q=1), datetime.date(2024, 2, 29),
    datetime.datetime(2024, 1, 2, 3, 4, 5, 6), datetime.timedelta(days=1, seconds=2),
    decimal.Decimal("3.14"), fractions.Fraction(2, 3), copyreg.__newobj__,
]
for proto in range(pickle.HIGHEST_PROTOCOL + 1):
    bad = []
    for v in values:
        try:
            back = pickle.loads(pickle.dumps(v, proto))
        except Exception as exc:
            bad.append(f"{v!r}: {type(exc).__name__}: {exc}")
            continue
        if not (back == v or back is v) or type(back) is not type(v):
            bad.append(f"{v!r} -> {back!r}")
    print("protocol", proto, "round trips:", len(values) - len(bad), "of", len(values), bad)

print("-- exceptions")
for exc in [ValueError("bad", 1), KeyError("k"), OSError(2, "No such file", "f.txt"),
            OSError(2, "nf", "a", None, "b"), Err(3, "boom"), StopIteration(9),
            ImportError("m", name="n", path="p"), AttributeError("x", name="n"),
            UnicodeDecodeError("utf-8", b"ab", 0, 1, "bad"), SystemExit(3)]:
    for proto in (0, 2, 5):
        back = pickle.loads(pickle.dumps(exc, proto))
        if type(back) is not type(exc) or back.args != exc.args or str(back) != str(exc):
            print("mismatch", proto, repr(exc), repr(back))
    print(type(back).__name__, back.args, str(back))
e = pickle.loads(pickle.dumps(Err(5, "x"), 4))
print(e.code)
o = pickle.loads(pickle.dumps(OSError(2, "nf", "a", None, "b"), 2))
print(o.errno, o.strerror, o.filename, o.filename2)
i = pickle.loads(pickle.dumps(ImportError("m", name="n", path="p"), 2))
print(i.msg, i.name, i.path)
withnote = ValueError(1)
withnote.add_note("note")
withnote.extra = [2]
print(pickle.loads(pickle.dumps(withnote)).__notes__, pickle.loads(pickle.dumps(withnote)).extra)

print("-- references and state")
shared = [1]
both = pickle.loads(pickle.dumps([shared, shared], 2))
print(both[0] is both[1])
rec = []
rec.append(rec)
r2 = pickle.loads(pickle.dumps(rec, 4))
print(r2[0] is r2)
d = {}
d["self"] = d
print(pickle.loads(pickle.dumps(d, 1))["self"] is not None)
w = pickle.loads(pickle.dumps(WithState(), 3))
print(w.a, w.cache)
print(pickle.loads(pickle.dumps(Reduced(1), 2)).v)
na = pickle.loads(pickle.dumps(NewArgs(5, 7), 2))
print(na.a, na.b)
nx = pickle.loads(pickle.dumps(NewArgsEx(k=3), 4))
print(nx.k)
for proto in (0, 1, 2):
    try:
        pickle.dumps(NewArgsEx(k=3), proto)
        print(proto, "ok")
    except Exception as exc:
        print(proto, type(exc).__name__, exc)
ml = MyList([1, 2])
ml.tag = "t"
back = pickle.loads(pickle.dumps(ml, 2))
print(type(back).__name__, back, back.tag)

print("-- iterators")
it = iter([1, 2, 3])
next(it)
print(list(pickle.loads(pickle.dumps(it, 2))))
en = enumerate("abc", 3)
next(en)
print(list(pickle.loads(pickle.dumps(en))))
print(list(pickle.loads(pickle.dumps(zip("ab", [1, 2])))), list(pickle.loads(pickle.dumps(map(abs, [-1, -2])))))
print(list(pickle.loads(pickle.dumps(reversed([1, 2, 3])))), list(pickle.loads(pickle.dumps(iter(range(5))))))
print(list(pickle.loads(pickle.dumps(filter(None, [0, 1, 2])))), list(pickle.loads(pickle.dumps(iter({1: 2}.items())))))
it = iter("hello")
next(it)
next(it)
print("".join(pickle.loads(pickle.dumps(it))))
print(pickle.loads(pickle.dumps([7].append)).__self__)

print("-- library objects")
p = pickle.loads(pickle.dumps(functools.partial(max, 1, key=abs), 2))
print(p(-5, 3), p.args, p.keywords)
dq = pickle.loads(pickle.dumps(collections.deque([1, 2, 3], 2)))
print(dq, dq.maxlen)
dd = pickle.loads(pickle.dumps(collections.defaultdict(list, a=[1])))
dd["b"].append(2)
print(sorted(dd.items()))
print(pickle.loads(pickle.dumps(types.SimpleNamespace(a=1, b=[2]))))

print("-- refusals")
for bad in [lambda: 0, (x for x in []), memoryview(b"a"), property(), staticmethod(len), sys, weakref.ref(Point)]:
    try:
        pickle.dumps(bad)
        print("pickled", type(bad).__name__)
    except Exception as exc:
        print(type(exc).__name__, str(exc).replace(" at 0x", " at ").split(" at ")[0])

proxied = Point(1, 2)
for proto in range(6):
    back = pickle.loads(pickle.dumps(weakref.proxy(proxied), proto))
    print("proxy", proto, type(back).__name__, back.x, back.y)

print("-- copyreg and Pickler hooks")


def reduce_point(pt):
    return (Point, (pt.y, pt.x))


copyreg.pickle(Point, reduce_point)
print(pickle.loads(pickle.dumps(Point(1, 2))))
del copyreg.dispatch_table[Point]
copyreg.add_extension(__name__, "Point", 240)
data = pickle.dumps(Point(3, 4), 2)
print(b"\x82\xf0" in data, pickle.loads(data))
copyreg.remove_extension(__name__, "Point", 240)
copyreg.clear_extension_cache()


class Persist(pickle.Pickler):
    def persistent_id(self, obj):
        if isinstance(obj, Point):
            return ("pt", obj.x, obj.y)
        return None


class Unpersist(pickle.Unpickler):
    def persistent_load(self, pid):
        return f"loaded {pid}"


buf = io.BytesIO()
Persist(buf, 2).dump([Point(1, 2), 3])
print(Unpersist(io.BytesIO(buf.getvalue())).load())
buf = io.BytesIO()
pickler = pickle.Pickler(buf, 2)
pickler.dispatch_table = {Point: lambda pt: (str, (f"point {pt.x}",))}
pickler.dump(Point(9, 9))
print(pickle.loads(buf.getvalue()))
buf = io.BytesIO()
pickle.Pickler(buf, 2).dump(Slotted(1, 2))
print(pickle.Unpickler(io.BytesIO(buf.getvalue())).load())
try:
    pickle.loads(b"\x80\x02K\x01")
except Exception as exc:
    # (CPython's C unpickler words this one "Ran out of input".)
    print(type(exc).__name__)
try:
    pickle.loads(b"cbuiltins\nnope\n.")
except Exception as exc:
    print(type(exc).__name__, exc)

print("-- shelve over a dict")
store = {}
with shelve.Shelf(store, protocol=2) as sh:
    sh["a"] = [1, 2, {"x": (3, 4)}]
    sh["p"] = Point(5, 6)
print(sorted(store), pickle.loads(store[b"a"]), pickle.loads(store[b"p"]))

print("-- pickletools")
pickletools.dis(pickle.dumps(Point(1, 2), 0))
pickletools.dis(pickle.dumps({"k": (1, 2.5, "s", b"b")}, 4))
pickletools.dis(pickletools.optimize(pickle.dumps([Point(1, 2)] * 2, 2)))
pickletools.dis(pickle.dumps(Slotted(1, 2), 2))
pickletools.dis(pickle.dumps([MyInt(3), range(2)], 5))
out = io.StringIO()
pickletools.dis(pickle.dumps([1, "a"], 1), out=out, annotate=1)
print(out.getvalue().splitlines()[2])
print([op.name for op, arg, pos in pickletools.genops(pickle.dumps((1, None), 2))])
