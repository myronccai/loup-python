# Loops that unpack pairs from enumerate(), zip() and dict.items() without a
# tuple, UNPACK_SEQUENCE of a tuple, slices of ints with no step, and index
# conversion, against the cases that take the general way.
import sys
import warnings


def errors(*fns):
    for fn in fns:
        try:
            print("   ", repr(fn()))
        except Exception as e:
            print("   ", type(e).__name__ + ":", e)


def gen(n):
    for k in range(n):
        yield k * 10


class Idx:
    def __init__(self, v, target=None):
        self.v = v
        self.target = target

    def __index__(self):
        if self.target is not None:
            self.target.append("added by __index__")
        return self.v


class BadIdx:
    def __index__(self):
        return "no"


class BoolIdx:
    def __index__(self):
        return True


print("--- enumerate")
l = ["a", "b", "c"]
print([(i, x) for i, x in enumerate(l)], [(i, x) for i, x in enumerate(l, 5)], [(i, x) for i, x in enumerate(l, -2)])
out = []
for i, x in enumerate(l, sys.maxsize - 1):
    out.append(i)
print(out, [i for i, x in enumerate("ab", 2 ** 70)], [i for i, x in enumerate(gen(3))])
for i, x in enumerate(gen(4)):
    if i == 2:
        break
print(i, x)
for i, (a, b) in enumerate([(1, 2), (3, 4)]):
    print(i, a, b, end="; ")
print()
e = enumerate([7, 8])
for i, x in e:
    pass
print(list(e), i, x)
grow = [1, 2]
for i, x in enumerate(grow):
    if i < 3:
        grow.append(x)
print(grow)
for i, x in enumerate([]):
    print("never")
errors(lambda: [(a, b, c) for a, b, c in enumerate("ab")], lambda: [a for (a,) in enumerate("ab")])
total = 0
for i, x in enumerate(range(1000)):
    total += i * x
print(total)

print("--- zip")
print([(a, b) for a, b in zip("abc", [1, 2, 3])], [(a, b) for a, b in zip("abcd", [1, 2])], [(a, b) for a, b in zip([], "x")])
print([(a, b, c) for a, b, c in zip("ab", "cd", "ef")], [p for p in zip("ab", "cd")])
for a, b in zip(gen(2), gen(5)):
    print(a, b, end="; ")
print()
z = zip("ab", "cd")
for a, b in z:
    pass
print(list(z), a, b)
errors(lambda: [(a, b) for a, b in zip("ab", "abc", strict=True)], lambda: [(a, b) for a, b in zip("abc", "ab", strict=True)],
       lambda: [(a, b) for a, b in zip("ab", "ab", strict=True)], lambda: [(a, b) for a, b in zip(1, "ab")],
       lambda: [(a, b) for a, b, c in zip("ab", "ab")])


def boom():
    yield 1
    raise ValueError("from the generator")


errors(lambda: [(a, b) for a, b in zip("abc", boom())], lambda: [(a, b) for a, b in zip(boom(), "abc")])

print("--- dict.items()")
d = {"x": 1, "y": 2, "z": 3}
print([(k, v) for k, v in d.items()], [(k, v) for k, v in reversed(d.items())], [(k, v) for k, v in {}.items()])
for k, v in d.items():
    d[k] = v * 10
print(d)


def grow_dict():
    dd = {"a": 1}
    for k, v in dd.items():
        dd["b" + k] = v


def swap_keys2():
    dd = {"a": 1, "b": 2}
    for k, v in dd.items():
        if k == "a":
            del dd["b"]
            dd["c"] = 3


errors(grow_dict, swap_keys2, lambda: [(k, v) for k, v in {"ab": 1}.keys()], lambda: [(k, v) for k, v in {1: 2}.items() for _ in "x"])
it = iter(d.items())
print(next(it), [(k, v) for k, v in it], list(it))
s = {(1, 2)}
print([(a, b) for a, b in s], [(a, b) for a, b in {(3, 4): 0}])

print("--- tracing on")


def tracer(frame, event, arg):
    return tracer


sys.settrace(tracer)
print([(i, x) for i, x in enumerate("ab")], [(a, b) for a, b in zip("ab", "cd")], [(k, v) for k, v in {1: 2}.items()])
sys.settrace(None)

print("--- unpacking")
t = (1, 2)
a, b = t
c, d2 = [3, 4]
e1, f1 = "ef"
g, *h = (5, 6, 7)
print(a, b, c, d2, e1, f1, g, h)
errors(lambda: [x for x, y in [(1, 2, 3)]], lambda: [x for x, y in [(1,)]], lambda: [x for x, y in [1]], lambda: [x for x, y in [()]])


class T(tuple):
    def __iter__(self):
        return iter(("from", "__iter__"))


a, b = T((1, 2))
print(a, b)

print("--- slices")
l = list(range(10))
tu = tuple(l)
s = "abcdéfghij"
for sl in [slice(1, 3), slice(None, 3), slice(7, None), slice(-3, None), slice(None, -8), slice(-100, 100), slice(5, 2),
           slice(2 ** 70, None), slice(-2 ** 70, 2), slice(1, 3, 1), slice(None, None, -1), slice(1, 8, 3), slice(True, 3),
           slice(None, None), slice(3, 3), slice(10, 20), slice(-1, -1), slice(Idx(2), Idx(5))]:
    print(repr(sl) if "Idx" not in repr(sl) else "slice(Idx, Idx)", l[sl], tu[sl], repr(s[sl]))
print(tu[:] is tu, tu[0:10] is tu, tu[0:] is tu, l[:] is l, l[:] == l, s[:] == s, (1, 2)[0:1], ()[1:5])
grow = [1, 2, 3, 4]
print(grow[Idx(0, grow):Idx(9)], len(grow))
errors(lambda: l[1:"a"], lambda: l["a":], lambda: l[1:2:0], lambda: s[None:1.5], lambda: tu[BadIdx():], lambda: l[::Idx(0)],
       lambda: l[::"x"], lambda: "ab".find("a", "x"), lambda: [1].index(1, 1.5), lambda: b"ab".count(b"a", None, "x"),
       lambda: "ab".find("a", BadIdx()), lambda: chr("a"), lambda: "abc".find("c", Idx(1), Idx(9)), lambda: l[[]:])

print("--- index conversion")
fl, st = 1.5, "a"
l = [1, 2, 3]
l[1] = 20
l[-1] = 30
l[True] = 21
l[Idx(0)] = 10
print(l, l[-1], l[False], l[Idx(2)], "abc"[Idx(1)], (1, 2)[Idx(-1)], range(10)[Idx(3)], bytearray(b"xy")[Idx(1)])
errors(lambda: l[3], lambda: l[-4], lambda: l[fl], lambda: l[st], lambda: l[None], lambda: (1,)[fl], lambda: "ab"[fl],
       lambda: "ab"[st], lambda: b"ab"[fl], lambda: bytearray(b"a")[fl], lambda: l[2 ** 70], lambda: l[BadIdx()],
       lambda: range(1.5), lambda: [0] * 1.5, lambda: "ab" * Idx(2), lambda: l.__setitem__(1.5, 0),
       lambda: l.__setitem__(5, 0), lambda: l.pop(1.5), lambda: l.insert("x", 0), lambda: bytes(Idx(2)))
with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")
    print(l[BoolIdx()], [str(w.message) for w in caught])
