# Dict and set keys with a Python __hash__, whose function is called with
# the instance and no argument list (PyRuntime.hashKeySlow) and whose
# result's key text is kept for the last hash of each of 256 buckets
# (userHashKey): hashes sharing a bucket looked up in turn, bool,
# negative, -1, big and int-subclass results, the number of calls,
# errors, and __hash__ as a builtin, inherited, a lambda given later.


class H:
    calls = 0

    def __init__(self, h, name):
        self.h = h
        self.name = name

    def __hash__(self):
        H.calls += 1
        return self.h

    def __eq__(self, other):
        return isinstance(other, H) and self.name == other.name

    def __repr__(self):
        return "H(%r, %s)" % (self.h, self.name)


class MyInt(int):
    pass


same_bucket = [H(1, "a"), H(257, "b"), H(513, "c"), H(-255, "d"), H(1, "e"), H(2 ** 70, "f"), H(2 ** 70 + 1, "g")]
odd = [H(True, "t"), H(False, "u"), H(-1, "v"), H(-2, "w"), H(MyInt(257), "x"), H(0, "y")]
keys = same_bucket + odd
d = {}
for i, k in enumerate(keys):
    d[k] = i
H.calls = 0
got = []
for _ in range(3):
    for k in keys:
        got.append(d[k])
    for k in reversed(keys):
        got.append(d[k])
print(got[:len(keys)], got == (list(range(len(keys))) + list(reversed(range(len(keys))))) * 3, H.calls)
print(all(d[k] == i for i, k in enumerate(keys)), len(d), len(set(keys)))
print(sorted(hash(k) for k in keys) == sorted(hash(k.h) for k in keys))
print([d.get(H(k.h, k.name)) for k in keys])
print([H(k.h, k.name + "?") in d for k in keys[:5]])
print(d.get(H(1, "zz"), "absent"), d.get(H(257, "b")), d.get(H(1, "e")), d.get(H(-1, "v")), d.get(H(-2, "w")))
H.calls = 0
s = set()
for k in keys:
    s.add(k)
for k in keys:
    s.discard(H(k.h, k.name))
print(len(s), H.calls)

# Equal by __eq__ but hashed apart, in one bucket: CPython keeps them
# apart (keys of different hashes are never compared), so __eq__ is not
# called between them.
class E2:
    eqs = 0

    def __init__(self, h):
        self.h = h

    def __hash__(self):
        return self.h

    def __eq__(self, other):
        E2.eqs += 1
        return True


apart = {E2(1): "one", E2(257): "two", E2(513): "three", E2(-255): "four"}
print(len(apart), sorted(apart.values()), E2.eqs, len({E2(1), E2(257), E2(1)}), E2.eqs)

# Equal to builtin keys: an H whose hash equals an int's is not equal to it.
mixed = {1: "int one", H(1, "a"): "H a", "s": "str", True: "true"}
print(len(mixed), mixed[1], mixed[H(1, "a")], mixed[True])


class Bad:
    def __init__(self, r):
        self.r = r

    def __hash__(self):
        if self.r == "raise":
            raise KeyError("from hash")
        return self.r


for r in ("raise", "text", 1.5, None):
    try:
        print({Bad(r): 1})
    except Exception as e:
        print(type(e).__name__, e)


class Base:
    def __hash__(self):
        return 42

    def __eq__(self, other):
        return type(other) is type(self)


class Child(Base):
    pass


class Builtin:
    __hash__ = int.__hash__


cd = {Child(): "c", Base(): "b"}
print(len(cd), cd[Child()], cd[Base()])
try:
    print({Builtin(): 1})
except TypeError as e:
    print("TypeError", e)


class Later:
    def __init__(self, v):
        self.v = v

    def __eq__(self, other):
        return isinstance(other, Later) and self.v == other.v


try:
    {Later(1): 1}
except TypeError as e:
    print("TypeError", e)
Later.__hash__ = lambda self: self.v % 3
ld = {Later(i): i for i in range(7)}
print(len(ld), [ld[Later(i)] for i in range(7)], Later(9) in ld)
Later.__hash__ = lambda self: 1000 + self.v
print([Later(i) in ld for i in range(3)])
