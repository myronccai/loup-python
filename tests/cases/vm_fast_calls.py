# Builtin functions and methods the VM calls by number with their
# arguments on its stack (Interp.vmBuiltinFast, vmMethodFast): each one
# with the arguments it takes there, the arguments it leaves to the
# general call, their errors, and the same calls where something else
# answers to the name (a global, a subclass, a replaced builtin).
import builtins
import sys


def errors(*calls):
    for call in calls:
        try:
            r = call()
            print("ok", repr(r))
        except Exception as e:
            print(type(e).__name__ + ":", e)


print("--- len, abs, repr, ord")


class Sized:
    def __len__(self):
        return 2000


class BadLen:
    def __len__(self):
        return -1


class Absolute:
    def __abs__(self):
        return "abs called"


print(len([1, 2]), len("héllo"), len(Sized()), len({}), len(range(10 ** 6)))
print(abs(-3), abs(3), abs(-2 ** 63), abs(-1.5), abs(-0.0), abs(True), abs(-10 ** 30), abs(3 - 4j), abs(Absolute()))
print(repr(1), repr("a'b"), repr([1, "x"]), repr(None), repr(Absolute)[:8])
print(ord("a"), ord("é"), ord("€"), ord("😀"), ord(b"a"), ord(bytearray(b"z")))
errors(lambda: len(5), lambda: len(BadLen()), lambda: abs("x"), lambda: ord("ab"), lambda: ord(""), lambda: ord(5),
       lambda: len(), lambda: abs(1, 2), lambda: repr())

print("--- isinstance, min, max, getattr, next")


class Meta(type):
    def __instancecheck__(cls, obj):
        return obj == 42


class Any(metaclass=Meta):
    pass


print(isinstance(1, int), isinstance(True, int), isinstance("a", (int, str)), isinstance(42, Any), isinstance(41, Any),
      isinstance(1, int | str), isinstance([], list))
nan = float("nan")
print(min(3, 2), max(3, 2), min(2, 2), max(-1, 1), min(1.5, 0.5), max(1.5, 0.5), min(nan, 1.0), min(1.0, nan), max(nan, 1.0), max(1.0, nan))
print(min(1, 2.5), max(1, 2.5), min("b", "a"), max([1], [2]), min(True, 0), max(10 ** 30, 1), min(-0.0, 0.0), max(0.0, -0.0))
a, b = 1, 1.0
print(min(a, b) is a, max(b, a) is b, min(3, 2, 1), max([4, 5]), min(3, 4, key=lambda x: -x))


class Point:
    x = 1

    def __getattr__(self, name):
        return "dyn " + name


print(getattr(Point(), "x"), getattr(Point(), "y"), getattr(1, "real"), getattr(Point, "x"), getattr([], "nope", "dflt"))
it = iter([1, 2])
print(next(it), next(it), next(it, "end"), next(it, None))


def gen():
    yield 1
    return 5


g = gen()
print(next(g))
errors(lambda: next(g), lambda: next([1]), lambda: getattr(1, 5), lambda: getattr(1, "nope"), lambda: isinstance(1, 2),
       lambda: min(1, "a"), lambda: max(), lambda: min(1), lambda: isinstance(1))

print("--- str methods")
s = "  Hello, World  "
print(repr(s.upper()), repr(s.lower()), repr(s.strip()), repr(s.lstrip()), repr(s.rstrip()), repr("ßtraße".upper()), repr("İ".lower()))
print(repr("xxhixx".strip("x")), repr("xxhixx".lstrip("x")), repr("xxhixx".rstrip("x")), repr("abc".strip("")), repr("　a\x85".strip()))
print("a b  c\td\n".split(), "a,b,,c".split(","), "a::b".split("::"), "".split(), "".split(","), " ".split(" "), "abc".split("abc"))
print(",".join(["a", "b"]), "-".join(("x", "y", "z")), "".join([]), ", ".join(("only",)), "x".join("abc"), "+".join(map(str, [1, 2])))
print("aaa".replace("a", "b"), "abc".replace("", "-"), "abc".replace("x", "y"), "aaa".replace("a", "b", 2), "aaa".replace("aa", ""))
long = "é" * 300 + "needle" + "x" * 3000
print("hello".find("l"), "hello".find("z"), "hello".find(""), long.find("needle"), long.find("nope"), "hello".find("l", 3), "hello".find("lo", 0, 4))
print("123".isdigit(), "".isdigit(), "١٢".isdigit(), "abc".isalpha(), "ab1".isalnum(), " \t".isspace(), "".isascii(), "é".isascii(),
      "\x00".isprintable(), "½".isnumeric(), "½".isdecimal())
print("hello".startswith("he"), "hello".endswith("lo"), "hello".startswith(""), "".endswith("a"), "hello".startswith(("x", "h")))
errors(lambda: "a".split(""), lambda: ",".join(["a", 1]), lambda: ",".join([b"a"]), lambda: "a".find(1), lambda: "a".replace(1, "b"),
       lambda: "a".strip(1), lambda: "a".upper(1), lambda: "a".startswith(1), lambda: "a".isdigit(1), lambda: ",".join(5),
       lambda: "a".join(), lambda: "a".replace("a"))
print("a b".split(None), "a,b".split(",", 1), "a b".split(maxsplit=1), " x ".strip(None), "a".join(["b"]))


class S(str):
    def upper(self):
        return "S.upper"


class T(str):
    pass


print(S("x").upper(), S("x").lower(), T("ab").split("b"), ",".join([T("a"), "b"]), type(",".join([T("a")])).__name__, "a".join([S("q"), "r"]))

print("--- list methods")
l = [1, 2, 3, 4, 5]
print(l.pop(), l.pop(0), l.pop(-1), l.pop(True), l, l.pop(-1), l)
m = [1, 2]
m.extend(m)
m.extend((7, 8))
m.extend(x for x in [9])
m.extend("ab")
m.extend(range(2))
m.append(m[0])
print(m)
errors(lambda: [].pop(), lambda: [1].pop(5), lambda: [1].pop(-5), lambda: [1].pop(2 ** 70), lambda: [1].pop("a"), lambda: [1].pop(1.0),
       lambda: [].extend(5), lambda: [].extend(), lambda: [].pop(1, 2), lambda: [].append())


class L(list):
    def pop(self):
        return "L.pop"

    def append(self, x):
        print("L.append", x)


ll = L([1])
print(ll.pop(), ll.extend([2]), ll, ll.append(3), ll)

print("--- dict methods")


class Key:
    hashes = 0

    def __init__(self, k):
        self.k = k

    def __hash__(self):
        Key.hashes += 1
        return hash(self.k)

    def __eq__(self, other):
        return isinstance(other, Key) and other.k == self.k

    def __repr__(self):
        return "Key(%r)" % self.k


d = {"a": 1, Key(1): "one"}
print(d.get("a"), d.get("z"), d.get("z", 0), d.get(Key(1)), list(d.keys()), list(d.values()), list(d.items()), type(d.items()).__name__)
Key.hashes = 0
print(d.setdefault(Key(2), "two"), d.setdefault(Key(2), "again"), d.setdefault("n"), d.pop(Key(1)), d.pop(Key(9), "gone"), Key.hashes)
Key.hashes = 0
errors(lambda: d.pop(Key(3)), lambda: d.pop([]), lambda: d.get([]), lambda: d.setdefault({}), lambda: d.items(1), lambda: d.pop())
print(Key.hashes, d)
ks = d.keys()
d["new"] = 1
print(len(ks), "new" in ks, list(d.items())[-1])


class D(dict):
    def get(self, k, default=None):
        return "D.get"

    def __missing__(self, k):
        return "missing"


dd = D(a=1)
print(dd.get("a"), dd.pop("a"), dd.setdefault("b", 2), list(dd.items()))
g2 = globals()
print(g2.setdefault("made_by_setdefault", 5), made_by_setdefault, g2.pop("made_by_setdefault"), "made_by_setdefault" in g2)
st = {1, 2}
print(st.pop(), sorted(st))

print("--- the names answered by something else")


def run():
    print(abs(-1), len([1]), min(1, 2))


abs = lambda x: "global abs"
run()
del abs
orig_len = builtins.len
builtins.len = lambda x: "builtins len"
run()
builtins.len = orig_len
run()
print(len("abc"))
sys.settrace(lambda *a: None)
print(abs(-2), min(4, 3), "ab".upper(), [1, 2].pop(), {"k": 1}.get("k"))
sys.settrace(None)

print("--- in generators, comprehensions and handlers")


def walk(words):
    for w in words:
        yield w.strip().upper(), len(w), w.find("b"), isinstance(w, str)


print(list(walk([" ab ", "b"])), [abs(x) for x in (-1, 2)], {k: v for k, v in {"a": 1}.items()}, sum(min(i, 2) for i in range(5)))
try:
    x = [1].pop(
        3)
except IndexError as e:
    print("line", e.__traceback__.tb_lineno, e)
try:
    ord(
        "xy")
except TypeError as e:
    print("line", e.__traceback__.tb_lineno, e)

print("--- argument errors of the general path")


class Plain:
    pass


errors(lambda: "a".index(1), lambda: "a".rfind(1), lambda: "a".rindex(1), lambda: "a".count(1), lambda: "a".lstrip(1),
       lambda: "a".rstrip(2.0), lambda: ",".join(None), lambda: "a".replace(), lambda: "a".replace(1, 2, 3, 4),
       lambda: "a".replace("a", count=1), lambda: issubclass(int), lambda: isinstance(), lambda: isinstance(1, 2, 3),
       lambda: hasattr(1), lambda: setattr(1), lambda: delattr(1), lambda: divmod(1), lambda: [].insert(1),
       lambda: object.__setattr__(Plain()), lambda: object.__setattr__(Plain(), "a"), lambda: object.__delattr__(Plain()),
       lambda: object.__getattribute__(Plain()), lambda: Plain().__setattr__("a"), lambda: object.__setattr__(1, "a", 2))
print("a".replace("a", "b", count=1), "xax".strip(T("x")), ",".join(iter(["p", "q"])), " a ".strip(None))
p = Plain()
for n in ["__eq__", "__ne__", "__lt__", "__le__", "__gt__", "__ge__", "__setattr__", "__delattr__", "__getattribute__",
          "__format__", "__reduce_ex__", "__hash__", "__repr__", "__str__", "__dir__", "__sizeof__", "__init_subclass__",
          "__getstate__"]:
    f = getattr(object, n)
    for args in ((p,), (p, 1, 2, 3)):
        try:
            r = f(*args)
            print(n, len(args), "ok", type(r).__name__)
        except TypeError as e:
            print(n, len(args), "TypeError:", e)


class B:
    def __init_subclass__(cls, **kw):
        super().__init_subclass__(**kw)


errors(lambda: type("C", (B,), {}, x=1), lambda: object.__init_subclass__(1), lambda: B.__init_subclass__(), lambda: object.__init_subclass__())

print("--- builtin types and sum, hash: the arguments converted in the VM, the others the general way")


class IntSub(int):
    pass


class HasInt:
    def __int__(self):
        print("  __int__")
        return 4

    def __float__(self):
        print("  __float__")
        return 4.5

    def __str__(self):
        print("  __str__")
        return "S"

    def __hash__(self):
        print("  __hash__")
        return 99


h = HasInt()
print(int(5), int(True), int(False), int(2.7), int(-2.7), int(2 ** 70), int(IntSub(3)), type(int(IntSub(3))).__name__, int(h))
print(int("123"), int("-0"), int("+7"), int(" 12 "), int("1_000"), int("٣"), int("9" * 18), int("-" + "9" * 18), int("9" * 19), int("0" * 30 + "5"))
errors(lambda: int("12a"), lambda: int(""), lambda: int("-"), lambda: int("+"), lambda: int("0x10"), lambda: int(float("inf")),
       lambda: int(float("nan")), lambda: int([]), lambda: int(None), lambda: int("1__0"), lambda: int("²"))
print(float(3), float(True), float(2 ** 70), float("1.5"), float(" nan "), float(h), float(-0.0), float(IntSub(2)))
errors(lambda: float("x"), lambda: float(2 ** 2000), lambda: float([]))
print(str(5), str(True), str(None), str(1.5), str(1e100), str(-0.0), str("s"), str(b"x"), str(h), str([1]), repr(str(IntSub(9))))
t0 = (1, 2)
l0 = [1, 2]
print(list(t0), list(l0), list(l0) is l0, list(l0) == l0, list("ab"), list(range(3)), tuple(l0), tuple(t0) is t0, tuple("ab"), tuple([]))
print(type(1), type(h), type(type), type(IntSub(1)), type(None), type(1) is int, type(True) is bool, type(sum))
print(hash("abc") == hash("abc"), hash(1), hash(-1), hash(1.0) == hash(1), hash(h), hash((1, 2)) == hash((1, 2)), hash(None) == hash(None))
errors(lambda: hash([]), lambda: hash({}), lambda: type(), lambda: int(1, 2, 3))
print(sum([1, 2, 3]), sum((1, 2)), sum([]), sum([1, 2.5]), sum([True, 1]), sum([2 ** 62, 2 ** 62]), sum([-2 ** 63, -1]), sum([[1], [2]], []),
      sum(x for x in range(4)), sum(range(5)), sum([IntSub(1), 2]), sum([0.1] * 10))
errors(lambda: sum(["a"]), lambda: sum([1, "a"]), lambda: sum(5))


def shadowed():
    int = lambda x: "my int"
    type = lambda x: "my type"
    return int("5"), type(1)


print(shadowed())
builtins.sum, saved_sum = (lambda x: "replaced sum"), builtins.sum
print(sum([1]))
builtins.sum = saved_sum
print(sum([1]))
sys.settrace(lambda *a: None)
print(int("8"), type(2), sum([3]), str(4), list((5,)), float(6), hash(7))
sys.settrace(None)
try:
    int(
        "bad")
except ValueError as e:
    print("line", e.__traceback__.tb_lineno, e)

print("--- float arithmetic the VM does itself: +, -, * and / of floats and ints")
fa, fb, ia = 1.5, 0.25, 3
print(fa + fb, fa - fb, fa * fb, fa / fb, fa + ia, fa - ia, fa * ia, fa / ia, ia + fa, ia - fa, ia * fa, ia / fa)
print(1e308 * 10, -1e308 * 10, float("inf") - float("inf"), 0.1 + 0.2, 2 ** 62 * 1.0, (2 ** 63 - 1) + 0.5, -0.0 + 0.0, 0.0 * -1, -0.0 - 0.0)
xf = 0.5
xf += 1
xf *= 3
xf -= 0.25
xf /= 2
print(xf, 7 / 2.0, -7 / 2.0, 1 / 3.0, 2.0 ** 0.5, 7.0 // 2, 7.0 % 2, -7.0 % 2)
errors(lambda: 1.0 / 0.0, lambda: 1.0 / 0, lambda: 1 / 0.0, lambda: 1.0 / -0.0, lambda: 1.0 // 0.0, lambda: 1.0 % 0.0, lambda: 1.0 + "a", lambda: "a" * 1.5)


class F(float):
    def __add__(self, o):
        return "F.__add__"

    def __radd__(self, o):
        return "F.__radd__"


print(F(1.0) + 1.0, 1.0 + F(1.0), 2 + F(1.0), F(2.0) * 2.0, type(F(2.0) * 2.0).__name__)
print(1.5 + True, True + 1.5, 1.5 * 10 ** 30, 10 ** 30 * 1.5, 2 ** 70 / 2.0)

print("--- set.add and set.discard the VM calls itself")
st = set()
for k in range(5):
    st.add(k % 3)
st.add((1, 2))
st.add(frozenset({9}))
st.discard(0)
st.discard(42)
st.discard({9})
print(sorted(st, key=repr), len(st))
fz = frozenset([1])


class SetSub(set):
    def add(self, x):
        print("SetSub.add", x)


class Hashy:
    def __hash__(self):
        raise ValueError("no hash")


SetSub().add(5)
errors(lambda: fz.add(1), lambda: st.add([]), lambda: st.discard([]), lambda: "x".add(1), lambda: [].discard(1), lambda: {}.add(1),
       lambda: st.add(), lambda: st.add(1, 2), lambda: st.discard(), lambda: st.add(Hashy()), lambda: st.add(x=1))
seen = set()
for w in "the cat and the hat and the bat".split():
    seen.add(w)
print(sorted(seen))
