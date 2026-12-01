# What crashed the interpreter in CPython's test suite: ranges near the ends
# of int64 (iteration, reversal, slicing, ranges longer than sys.maxsize),
# exec() and eval() of a function's code object, and dict and set lookups
# whose __eq__ changes the table being searched.
import sys


def attempt(label, fn):
    try:
        print(label, "->", repr(fn()))
    except Exception as e:
        print(label, "->", type(e).__name__, e)


M = 2**63
for bounds in [(M - 3, M - 1), (M - 2, M - 1, 2), (-M + 1, -M, -2), (1, M - 1, M - 1), (-1, -M, -M),
               (M - 5, M + 2, 3), (-M, -M + 3)]:
    r = range(*bounds)
    print(bounds, list(r), list(reversed(r)), len(r), r[-1] if len(r) > 0 else None)
big = range(-sys.maxsize, sys.maxsize)
print(big[0], big[-1], big[sys.maxsize + 1], (sys.maxsize - 1) in big, sys.maxsize in big)
attempt("len", lambda: len(big))
print(big[::2**62], len(big[::2**62]), list(big[::2**62]), big[2:5], list(range(10)[::2**62]))
print(range(0, 2 * sys.maxsize)[sys.maxsize], range(5)[1:2**70], list(range(5)[::-2**70]))


# exec() and eval() of a function's code object.
def outer(x):
    return lambda: x + 1


closure = outer(3)
attempt("eval free vars", lambda: eval(closure.__code__))
attempt("exec free vars", lambda: exec(closure.__code__, {}))


def plain():
    print("  plain ran")
    return 5


print(eval(plain.__code__), exec(plain.__code__))


def setter():
    global made
    made = 41 + 1


namespace = {}
exec(setter.__code__, namespace)
print(namespace["made"], "made" in globals())


# A lookup whose __eq__ changes the dict or set it searches starts again.
class Clearing:
    def __init__(self, name, target):
        self.name = name
        self.target = target

    def __hash__(self):
        return 1

    def __eq__(self, other):
        self.target.clear()
        return False

    def __repr__(self):
        return self.name


s = set()
s.add(Clearing("a", s))
probe = Clearing("b", s)
print(probe in s, s)
s.add(Clearing("c", s))
s.add(probe)
print(sorted(map(repr, s)))
d = {}
d[Clearing("k1", d)] = 1
d[Clearing("k2", d)] = 2
print(d)
other = set()
first = {Clearing("x", other), Clearing("y", other)}
other.add(Clearing("z", other))
print(len(first & other) <= 1, len(first | other) >= 1, len(first - other) <= 2)

