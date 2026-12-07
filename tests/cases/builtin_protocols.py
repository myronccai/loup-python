# Builtin types' protocols as CPython 3.15 has them: live dict and set
# iterators, frozendict, set construction, the slots of builtin types,
# hashing of None, slices and ranges, slice ordering, `in`, enumerate,
# reversed, and subclasses of the builtin iterator types.
import operator
import pickle
import sys


def show(label, fn):
    try:
        print(label, fn())
    except Exception as e:
        print(label, type(e).__name__, e)


# --- dict and set iterators read the table as they go
d = {1: 1, 2: 2, 3: 3}
seen = []
for k in d:
    seen.append(k)
    if k == 1:
        del d[2]
        d[4] = 4
print("dict delete+insert", seen)

d = {1: 1, 2: 2}
it = iter(d)
next(it)
d[3] = 3
show("dict grow", lambda: next(it))
show("dict grow again", lambda: next(it))

s = {1, 2, 3}
seen = []
for k in s:
    seen.append(k)
    if k == 1:
        s.discard(2)
        s.add(4)
print("set delete+insert", seen)

d = {"a": 1, "b": 2, "c": 3}
it = iter(d.items())
next(it)
print("hint", operator.length_hint(it), it.__reduce__()[1])
r = reversed(d.values())
print("reversed values", list(r), operator.length_hint(r))
print("view mapping", d.keys().mapping, type(d.items().mapping).__name__)

# --- update, setdefault, merge
show("update pair", lambda: {}.update([(1, 2), (3,)]))
show("update int", lambda: {}.update([1]))
d = {}
print("setdefault", d.setdefault("k", []), d.setdefault("k", 5), d)


class Clears:
    def __hash__(self):
        return 0

    def __eq__(self, o):
        other.clear()
        return False


other = dict([(i, 0) for i in range(1, 100)])
other[Clears()] = 0
target = {Clears(): 0, 1: 1}
show("merge mutated", lambda: target.update(other))

# --- frozendict
fd = frozendict(a=1, b=2)
print("frozendict", fd, hash(fd) == hash(frozendict(b=2, a=1)), fd | {} is fd)
print("fromkeys", frozendict.fromkeys("ab", 0), type(frozendict.fromkeys("a")).__name__)


class FD(frozendict):
    pass


print("subclass fromkeys", FD.fromkeys("xy"), type(FD.fromkeys("x")).__name__)
show("frozendict key", lambda: {frozendict(a=[]): 1})

# --- sets
fs = frozenset([1, 2])
print("frozenset copy", fs.copy() is fs, set([1]).copy() == {1})
show("set kwargs", lambda: set(a=1))
show("set args", lambda: set([1], [2]))
print("set iand", {1, 2}.__iand__([1]), {1, 2}.__ior__({3}))

# --- the slots of builtin types
print("int slot", (3).__add__(1.5), (3).__radd__(4), (2.5).__mul__(2), (1j).__add__("x"))
show("str add", lambda: "ab".__add__(1))
print("str slot", "ab".__mul__(2), "%s".__rmod__(3), "a".__rmod__("%s"))
show("str concat", lambda: list.__add__([1], (2,)))
show("list imul", lambda: [1].__imul__("x"))
print("divmod slot", (7).__divmod__(2), (7).__rdivmod__(30), (7.0).__divmod__("x"))
print("dict or", {1: 2}.__or__({3: 4}), {1: 2}.__or__([]), {1}.__or__([2]))
print("eq slots", slice(1).__eq__(3), b"a".__eq__("a"), range(2).__eq__([0, 1]),
      {1}.__eq__([1]), None.__eq__(None), None.__eq__(0))


class S(str):
    pass


print("subclass format", S("a").__format__(">3") + "|", format(S("b"), "^5") + "|")

# --- hashes
print("hash None", hash(None))
print("hash slice", hash(slice(5)), hash(slice(1, 2, 3)), hash(slice(5)) == slice(5).__hash__())
print("hash range", hash(range(0)) == hash(range(5, 5)), hash(range(1, 10, 2)) == hash((5, 1, 2)),
      hash(range(3, 4)) == hash((1, 3, None)), hash(range(0, sys.maxsize * 4, 3)))
print("range keys", {range(3): 1}[range(0, 3)], {slice(1, 2): 3}[slice(1, 2)])
nan = float("nan")


class F(float):
    pass


f = F("nan")
print("nan hash", hash(nan) == object.__hash__(nan), hash(f) == object.__hash__(f))
show("unhashable slice", lambda: hash(slice([])))

# --- slice comparison and indices


class Bad:
    def __eq__(self, other):
        raise ValueError("eq")

    __hash__ = None


s1 = slice(Bad())
print("slice self", s1 == s1, s1 <= s1, s1 != s1)
show("slice other", lambda: s1 == slice(Bad()))
print("slice order", slice(1, 2) < slice(1, 3), slice(1, 2) <= slice(1, 2), slice(2) > slice(1))
print("indices", slice(sys.maxsize * 2, -sys.maxsize * 3, 7).indices(10 ** 30),
      slice(None, None, -1).indices(2 ** 70))
show("indices negative", lambda: slice(1).indices(-1))

# --- in
show("in int", lambda: 1 in 3)


class NoIter:
    def __iter__(self):
        raise TypeError("inner")


show("in no iter", lambda: 1 in NoIter())


class NeverEq:
    def __eq__(self, other):
        return False

    def __hash__(self):
        return 1


n = NeverEq()
print("identity first", n in {n: 1}, n in {n}, n in [n], {n: 1}.get(n), n in {1: 2, n: 3})

# --- enumerate
print("enumerate big", list(enumerate("abc", sys.maxsize - 1)))
e = enumerate("abc", start=sys.maxsize * 3)
print("enumerate start", next(e), e.__reduce__()[1][1], list(e))
show("enumerate str start", lambda: enumerate("a", "x"))
show("enumerate no args", lambda: enumerate())

# --- reversed reads the sequence as it goes
b = bytearray(b"abc")
r = reversed(b)
b[0] = ord("z")
print("reversed bytearray", list(r), operator.length_hint(r))


class Seq:
    def __init__(self):
        self.log = []

    def __len__(self):
        return 4

    def __getitem__(self, i):
        self.log.append(i)
        if i == 1:
            raise IndexError
        return i * 10


s = Seq()
r = reversed(s)
print("reversed seq", operator.length_hint(r), next(r), list(r), s.log, operator.length_hint(r))
for seq in ("hello", tuple("hello"), list("hello"), range(5)):
    r = reversed(seq)
    print("hint", type(seq).__name__, operator.length_hint(r), end=" ")
    list(r)
    print(operator.length_hint(r))


class WeirdLen:
    called = False

    def __len__(self):
        if not self.called:
            self.called = True
            return 10
        raise ZeroDivisionError

    def __getitem__(self, index):
        return index


show("weird len", lambda: operator.length_hint(reversed(WeirdLen())))
show("not reversible", lambda: reversed(object()))
print("empty reduce", reversed(bytearray()).__reduce__()[1:])


class L(list):
    def __getitem__(self, i):
        return "x"


print("list subclass", list(reversed(L([1, 2, 3]))), type(reversed(L([1]))).__name__)

# --- the iterator types' classes, and subclasses of them
for t in (enumerate, zip, map, filter, reversed):
    names = [m for m in ("__next__", "__iter__", "__length_hint__", "__reduce__", "__setstate__")
             if hasattr(t, m)]
    print(t.__name__, names)
show("descriptor", lambda: reversed.__next__(reversed([1, 2])))


class E(enumerate):
    pass


class Z(zip):
    pass


class M(map):
    pass


class Fi(filter):
    pass


class R(reversed):
    pass


e = E("abc", 5)
print("E", type(e).__name__, isinstance(e, enumerate), next(e), list(e), iter(e) is e)
print("subclasses", list(Z("ab", "cd")), list(M(str.upper, "ab")), list(Fi(None, [0, 1, 2])),
      list(R([1, 2, 3])))
r = R("abc")
print("R hint", operator.length_hint(r), r.__length_hint__(), repr(e).startswith("<__main__.E object"))


class E2(enumerate):
    def __init__(self, it, start=0):
        self.extra = 1

    def __next__(self):
        i, v = super().__next__()
        return (i * 10, v)


e2 = E2("xy")
print("E2", list(e2), e2.extra, e2.__dict__)
show("E no args", lambda: E())
red = E("ab").__reduce__()
print("E reduce", red[0] is E, type(red[1][0]).__name__, red[1][1])
print("E pickle", list(pickle.loads(pickle.dumps(E("ab", 3)))))

# --- copies between dicts and sets keep the keys' hashes


class Counted:
    calls = 0

    def __hash__(self):
        Counted.calls += 1
        return 1


def hash_calls(label, fn):
    Counted.calls = 0
    fn()
    print(label, Counted.calls)


src = {Counted(): 1, Counted(): 2}
keys = set(src)
hash_calls("set(dict)", lambda: set(src))
hash_calls("frozenset(set)", lambda: frozenset(keys))
hash_calls("frozenset(keys view)", lambda: frozenset(src.keys()))
hash_calls("dict(dict)", lambda: dict(src))
hash_calls("dict.copy", lambda: src.copy())
hash_calls("fromkeys(set)", lambda: dict.fromkeys(keys, 0))
hash_calls("set.update(dict)", lambda: set().update(src))
hash_calls("set ops", lambda: (keys | keys, keys & keys, keys - keys, keys ^ keys))
hash_calls("difference(dict)", lambda: keys.difference(src))
hash_calls("issubset", lambda: keys.issubset(keys))


# --- operator dispatch
# A slot wrapper called directly checks its arguments: one, or one or two
# for __pow__ and __rpow__, and no keywords.
show("add no args", lambda: (1).__add__())
show("add two args", lambda: (1.0).__sub__(1, 2))
show("add keyword", lambda: (1).__add__(x=1))
show("iadd no args", lambda: [].__iadd__())
show("pow three args", lambda: (2).__pow__(3, 5, 7))
show("pow keyword", lambda: (2).__pow__(3, mod=5))
print("pow with a modulus", (2).__pow__(3, 5), (3).__rpow__(2, 5), (2.0).__pow__(3, None), (2).__pow__(3.0, 5))
show("float pow modulus", lambda: (2.0).__pow__(3, 5))
show("complex pow modulus", lambda: (2j).__pow__(3, 5))


# pow(b, e, m): int's slot takes subclasses of int; the exponent's slot
# goes first when its type is a subclass of the base's.
class PowInt(int):
    def __repr__(self):
        return "PowInt(%r)" % int(self)

    def __pow__(self, other, mod=None):
        return PowInt(pow(int(self), int(other), None if mod is None else int(mod)))

    def __rpow__(self, other, mod=None):
        return PowInt(pow(int(other), int(self), None if mod is None else int(mod)))


print("ternary pow", repr(pow(PowInt(2), 3, 5)), repr(pow(2, PowInt(3), 5)), repr(pow(2, 3, PowInt(5))))


# An augmented assignment's error names the augmented operator.
def augmented(op):
    x = None
    try:
        exec(f"x {op} 2", {"x": x})
    except TypeError as e:
        print("augmented", e)


for op in ["+=", "**=", "@=", "//=", ">>="]:
    augmented(op)
show("int += None", lambda: exec("y = 1\ny += None"))


# The right operand goes first when its class is a proper subclass of the
# left's that overrides the reflected method; never when both are of one
# class.
class Left:
    def __floordiv__(self, other):
        return "Left.__floordiv__"

    def __rfloordiv__(self, other):
        return "Left.__rfloordiv__"


class Right(Left):
    def __rfloordiv__(self, other):
        return "Right.__rfloordiv__"


class Plain(Left):
    pass


class Declines:
    def __floordiv__(self, other):
        return NotImplemented

    def __rfloordiv__(self, other):
        return "Declines.__rfloordiv__"


print("reflected first", Left() // Right(), Right() // Left(), Left() // Plain())
show("same class declines", lambda: Declines() // Declines())


# A builtin subclass's NotImplemented stands when the right operand cannot
# reflect the operator through its builtin value.
class Refuses(int):
    def __add__(self, other):
        return NotImplemented


class Refuses2(int):
    def __add__(self, other):
        return NotImplemented


class RefusingList(list):
    def __add__(self, other):
        return NotImplemented


class ReflectsOnly(list):
    def __rmul__(self, other):
        return NotImplemented


show("subclass declines, same class", lambda: Refuses(1) + Refuses(2))
show("subclass declines, other int", lambda: (Refuses(1) + 2, 2 + Refuses(1), Refuses(1) + Refuses2(2)))
show("list subclass declines", lambda: RefusingList([1]) + RefusingList([2]))
show("list subclass declines, list", lambda: RefusingList([1]) + [2])
show("list subclass reflects only", lambda: ReflectsOnly([1]) * 2)


# list(x) asks x's length first (PyObject_LengthHint): __len__, else
# __length_hint__; tuple(x) does not.
class LenRaises:
    def __len__(self):
        raise ValueError("len")

    def __iter__(self):
        return iter([1])


class LenTypeError:
    def __len__(self):
        raise TypeError("len")

    def __iter__(self):
        return iter([1])

    def __length_hint__(self):
        print("hint asked")
        return 1


class BadHint:
    def __iter__(self):
        return iter([1])

    def __length_hint__(self):
        return "x"


class NegativeHint:
    def __iter__(self):
        return iter([1])

    def __length_hint__(self):
        return -1


for hinted in (LenRaises, LenTypeError, BadHint, NegativeHint):
    show("list " + hinted.__name__, lambda: list(hinted()))
    show("tuple " + hinted.__name__, lambda: tuple(hinted()))

print("== slices whose __index__ changes the sequence")
# CPython unpacks a slice (its __index__ calls) before it reads a list's or
# bytearray's length; a list assignment then takes the value's items, and a
# bytearray assignment of anything but another bytearray unpacks again.


class Clearing:
    def __init__(self, i=0):
        self.i = i

    def __index__(self):
        target[:] = []
        return self.i


def clearing_slices():
    return [slice(Clearing(), None), slice(None, Clearing(2)), slice(0, 2, Clearing(1)), slice(0, 2, Clearing(2)),
            slice(0, 20, Clearing(1)), slice(0, 20, Clearing(2))]


for op in ("get", "set", "set2", "del"):
    for kind in (list, bytearray):
        results = []
        for s in clearing_slices():
            target = kind(range(10))
            try:
                if op == "get":
                    results.append(target[s])
                elif op == "set":
                    target[s] = kind()
                elif op == "set2":
                    target[s] = kind([7, 8])
                else:
                    del target[s]
                results.append(target)
            except ValueError as e:
                results.append(str(e))
        print(op, kind.__name__, results)


class Counting:
    calls = 0

    def __index__(self):
        Counting.calls += 1
        return 1


for value in (b"x", bytearray(b"x"), [1], (1,)):
    Counting.calls = 0
    target = bytearray(5)
    target[Counting():] = value
    print("bytearray[i:] =", type(value).__name__, Counting.calls, target)
for kind in (list, bytearray):
    for s in (slice(None, None, 2), slice(1, 3, 2), slice(None, None, -3)):
        for value in ([], [7], [7, 8]):
            target = kind(range(4))
            try:
                target[s] = kind(value)
                print(kind.__name__, s, value, target)
            except ValueError as e:
                print(kind.__name__, s, value, "ValueError", e)
for s in (slice(None, None, 2), slice(None, None, -2), slice(0, 0, 3)):
    empty = []
    try:
        empty[s] = [7]
    except ValueError as e:
        print("[]", s, "ValueError", e)
    print("[]", s, empty, [][s], bytearray()[s])

print("== list searches whose __eq__ changes the list")
# list.remove, index, count, `in` and ordering read the list's length at
# each step, as CPython does.


class Changing:
    def __init__(self, result, action):
        self.result = result
        self.action = action

    def __eq__(self, other):
        if self.action == "clear":
            target.clear()
        elif self.action == "pop" and len(target) > 0:
            target.pop()
        elif self.action == "append" and len(target) < 6:
            target.append(Changing(False, "none"))
        return self.result

    __hash__ = None

    def __repr__(self):
        return "C"


for action in ("clear", "pop", "append"):
    for result in (False, True):
        row = []
        for op in ("remove", "index", "count", "in", "eq", "lt", "gt-other"):
            target = [Changing(result, action), Changing(result, action), 3]
            probe = object()
            try:
                if op == "remove":
                    value = target.remove(probe)
                elif op == "index":
                    value = target.index(probe)
                elif op == "count":
                    value = target.count(probe)
                elif op == "in":
                    value = probe in target
                elif op == "eq":
                    value = target == [1, 2, 3]
                elif op == "lt":
                    value = target < [1, 2, 3]
                else:
                    value = [1, 2, 3] > target
                row.append((op, value, list(target)))
            except (ValueError, TypeError) as e:
                row.append((op, type(e).__name__ + ": " + str(e), list(target)))
        print(action, result, row)

print("== indices past 64 bits")
# IndexError "cannot fit 'int' into an index-sized integer" for sequences
# (also before tuple's, str's, bytes' and range's "does not support item
# assignment"), "out of range" for range, and OverflowError for the
# Py_ssize_t arguments of list.pop and list.insert.
import array
import collections
huge = 2 ** 70
for label, obj in (("list", [1, 2]), ("tuple", (1, 2)), ("str", "ab"), ("bytes", b"ab"), ("bytearray", bytearray(b"ab")),
                   ("range", range(5)), ("memoryview", memoryview(b"ab")), ("array", array.array("b", [1])),
                   ("deque", collections.deque([1]))):
    row = []
    for idx in (huge, -huge):
        try:
            row.append(obj[idx])
        except Exception as e:
            row.append(type(e).__name__ + ": " + str(e))
        try:
            obj[idx] = 1
            row.append("set")
        except Exception as e:
            row.append(type(e).__name__ + ": " + str(e))
        try:
            del obj[idx]
            row.append("del")
        except Exception as e:
            row.append(type(e).__name__ + ": " + str(e))
    print(label, row)
for label, call in (("[1].pop", lambda: [1].pop(huge)), ("[].pop", lambda: [].pop(huge)), ("[].pop('x')", lambda: [].pop("x")),
                    ("insert", lambda: [1].insert(huge, 0)), ("index", lambda: [1].index(1, huge)),
                    ("writable memoryview del", lambda: memoryview(bytearray(b"ab")).__delitem__(0))):
    try:
        print(label, call())
    except Exception as e:
        print(label, type(e).__name__, e)

print("== a builtin base's __hash__ and a reflected __eq__")


class HashMixin:
    def __hash__(self) -> int:
        return 7


class IntFirst(int, HashMixin):
    pass


class MixinFirst(HashMixin, int):
    pass


class StrFirst(str, HashMixin):
    pass


class TupleFirst(tuple, HashMixin):
    pass


class ListFirst(list, HashMixin):
    pass


class PlainList(list):
    pass


class PlainDict(dict):
    pass


class PlainSet(set):
    pass


class PlainByteArray(bytearray):
    pass


print(hash(IntFirst(5)), hash(MixinFirst(5)), hash(StrFirst("a")) == hash("a"), hash(TupleFirst((1,))) == hash((1,)))
print(5 in {IntFirst(5): 1}, {IntFirst(5)} == {5}, MixinFirst(7) in {7: 1})
for unhashable in (ListFirst, PlainList, PlainDict, PlainSet, PlainByteArray):
    try:
        hash(unhashable())
    except TypeError as exc:
        print(exc)
    try:
        {unhashable(): 1}
    except TypeError as exc:
        print(exc)


class EqualsData:
    def __init__(self, data: object) -> None:
        self.data = data
        return

    def __eq__(self, other: object) -> bool:
        same = self.data == other
        return same


eq_bytes = EqualsData(b"x")
print(b"x" == eq_bytes, eq_bytes == b"x", [b"x"] == [eq_bytes], {"a": b"x"} == {"a": eq_bytes}, (b"x",) == (eq_bytes,))
print(b"x" != eq_bytes, b"y" == eq_bytes, bytearray(b"x") == eq_bytes, [bytearray(b"y")] == [eq_bytes])
print(range(3) == EqualsData(range(3)), [range(3)] == [EqualsData(range(3))], range(3) == EqualsData(range(4)))
