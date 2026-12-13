# Iterators over tuples (they read the tuple where it is) and everything
# that looks at their state: pickling, __setstate__, length hints, copies,
# exhaustion, and the builtins that iterate tuples: each against CPython.
import copy
import itertools
import operator
import pickle


class MyTuple(tuple):
    pass


def stepping():
    t = (1, "two", 3.0, None, (5,))
    out = []
    it = iter(t)
    out.append(type(it).__name__)
    out.append(iter(it) is it)
    out.append([next(it), next(it)])
    out.append(operator.length_hint(it))
    out.append(it.__length_hint__())
    out.append(list(it))
    out.append(list(it))
    out.append(next(it, "done"))
    out.append(operator.length_hint(it))
    e = iter(())
    out.append([next(e, "empty"), operator.length_hint(e)])
    out.append([x for x in t for y in t if y is None])
    a, *b = iter(t)
    out.append([a, b])
    return out


def state():
    t = (10, 20, 30, 40)
    out = []
    it = iter(t)
    out.append(it.__reduce__()[1:])
    next(it)
    out.append(it.__reduce__()[1:])
    it.__setstate__(3)
    out.append(list(it))
    out.append(it.__reduce__()[1:])
    it2 = iter(t)
    next(it2)
    it2.__setstate__(-5)
    out.append(next(it2))
    it3 = iter(t)
    it3.__setstate__(99)
    out.append(list(it3))
    it4 = iter(t)
    next(it4)
    it4.__setstate__(0)
    out.append(list(it4))
    it5 = iter(t)
    next(it5)
    out.append(list(pickle.loads(pickle.dumps(it5))))
    out.append(list(it5))
    it6 = iter(t)
    next(it6)
    c = copy.copy(it6)
    out.append([list(c), list(it6)])
    return out


def builtins_over_tuples():
    t = (3, 1, 2)
    u = ("a", "b", "c")
    out = []
    out.append(list(zip(t, u)))
    out.append(list(zip(t, u, strict=True)))
    try:
        list(zip(t, (1,), strict=True))
    except ValueError as e:
        out.append(("ValueError", str(e)))
    out.append(list(enumerate(u, 1)))
    out.append(list(map(str, t)))
    out.append(list(filter(None, (0, 1, "", "x"))))
    out.append([sorted(t), max(t), min(t), sum(t), any(t), all(t)])
    out.append(tuple(iter(t)))
    out.append(dict(zip(u, t)))
    out.append(list(itertools.islice(iter(t), 1, None)))
    out.append(list(itertools.chain(t, u)))
    out.append(list(reversed(t)))
    out.append(2 in iter(t))
    out.append("".join(u))
    out.append(list(MyTuple((7, 8))))
    out.append(type(iter(MyTuple((7, 8)))).__name__)
    out.append(set(t) == {1, 2, 3})
    out.append([x * 2 for x in t])
    out.append(list(t[i] for i in range(3)))
    return out


def loops():
    pairs = ((1, 2), (3, 4), (5, 6))
    total = 0
    for a, b in pairs:
        total += a * b
    names = ("x", "y")
    seen = []
    for _ in range(3):
        for n in names:
            seen.append(n)
    nested = []
    t = (1, 2)
    for a in t:
        for b in t:
            nested.append((a, b))
    return [total, seen, nested]


print("stepping", stepping())
print("state", state())
print("builtins", builtins_over_tuples())
print("loops", loops())
