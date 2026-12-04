# CPython's checks around unpacking and argument merging: a dict or set
# that changes size while it is iterated, keys() that returns no iterable,
# a keyword given twice through ** (named after the function), unpacking a
# non-iterable, the star-unpacking size limit, and BlockingIOError's
# characters_written.
from collections.abc import MutableMapping


def attempt(label, make, mutate):
    d = {"a": 1, "b": 2, "c": 3}
    s = {1, 2, 3}
    obj = s if "set" in label else d
    out = []
    try:
        for x in make(obj):
            out.append(x)
            if len(out) == 2:
                mutate(obj)
        print(label, "no error", out)
    except RuntimeError as e:
        print(label, e, out)


add = lambda o: o.__setitem__("z", 9)
for label, make in [("for d", lambda d: d), ("iter(d)", iter), ("d.keys()", lambda d: d.keys()),
                    ("d.values()", lambda d: d.values()), ("d.items()", lambda d: d.items()),
                    ("reversed(d)", reversed), ("reversed(d.items())", lambda d: reversed(d.items()))]:
    attempt(label, make, add)
attempt("for set", lambda s: s, lambda s: s.add(9))
attempt("pop d", lambda d: d, lambda d: d.pop("c"))
it = iter({"a": 1, "b": 2})
d2 = {"a": 1, "b": 2}
it = iter(d2)
next(it)
d2["c"] = 3
for _ in range(2):
    try:
        next(it)
    except RuntimeError as e:
        print("sticky", e)


class CrazyDict(MutableMapping):
    def __init__(self):
        self.d = {}

    def __iter__(self):
        for x in self.d.__iter__():
            if x == "c":
                self.d["z"] = 10
            yield x

    def __getitem__(self, k):
        return self.d[k]

    def __len__(self):
        return len(self.d)

    def __setitem__(self, k, v):
        self.d[k] = v

    def __delitem__(self, k):
        del self.d[k]


cd = CrazyDict()
cd.d = {chr(ord("a") + x): x for x in range(5)}
try:
    print({**cd})
except RuntimeError as e:
    print("merge", e)


class BrokenKeys:
    def keys(self):
        return 1


def f(**kwargs):
    return kwargs


class C:
    def m(self, **k):
        return k


for code in ["{**BrokenKeys()}", "f(**BrokenKeys())", "{}.update(BrokenKeys())", "dict(BrokenKeys())",
             "f(x=5, **{'x': 3}, y=2)", "f(**{'x': 3}, x=5, y=2)", "f(**{'x': 3}, **{'x': 5}, y=2)",
             "f(**{1: 3}, **{1: 5})", "f(**{1: 3})", "print(**{'sep': 1}, sep=2)", "C().m(**{'x': 1}, x=2)",
             "C.m(C(), x=1, **{'x': 2})", "dict(**{'a': 1}, a=2)", "(lambda **k: k)(**{'a': 1}, a=2)"]:
    try:
        print(code, "->", eval(code))
    except TypeError as e:
        print(code, "->", e)

for code in ["a, *b = 7", "a, b = 7", "*a, = 7", "[a, *b] = None", "a, *b = 1,"]:
    try:
        exec(code)
    except (TypeError, ValueError) as e:
        print(code, "->", type(e).__name__, e)

for n in [255, 256]:
    s = ", ".join("a%d" % i for i in range(n)) + ", *rest = range(%d)" % (n + 1)
    try:
        compile(s, "test", "exec")
        print(n, "ok")
    except SyntaxError as e:
        print(n, e.msg, e.lineno, e.offset)
ns = {}
exec("*a, " + ", ".join("b%d" % i for i in range(300)) + " = range(310)", ns)
print(ns["a"], ns["b0"], ns["b299"])
exec(", ".join("c%d" % i for i in range(255)) + ", *rest, last = range(300)", ns)
print(ns["c254"], len(ns["rest"]), ns["last"])

e = BlockingIOError(11, "busy", 5)
print(e.characters_written, e.args, e)
for args in [(), ("a",), ("a", "b"), ("a", "b", "c")]:
    try:
        BlockingIOError(*args).characters_written
    except AttributeError as x:
        print("no characters_written", args, x)
e.characters_written = 7
del e.characters_written
try:
    del e.characters_written
except AttributeError as x:
    print("del twice", x)
