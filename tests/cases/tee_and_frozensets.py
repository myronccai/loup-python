# itertools.tee as CPython's _tee type (shared values, copies, re-entry
# raises), a set looked up as a frozenset in a set's `in`, remove and
# discard, and frozensets of frozensets that hash in linear time (von
# Neumann numerals; their keys used to double with each level).
import copy
from itertools import tee

a, b = tee("abc")
print(type(a).__name__, type(a).__module__, list(a), list(b), list(type(a)("def")))
a, b = tee(range(200))
print([next(a) for _ in range(100)][-1], list(b)[-1], next(a))
c, d = tee(a)
print(len({a, b, c, d}), next(c), next(d), next(a))
print(list(copy.copy(c))[:3], next(c))
print([len(tee("ab", n)) for n in range(4)], tee("ab", 0))
for args in [([1, 2], "x"), ([], -1)]:
    try:
        tee(*args)
    except (TypeError, ValueError) as e:
        print(type(e).__name__, e)


class Reenter:
    first = True

    def __iter__(self):
        return self

    def __next__(self):
        first = self.first
        self.first = False
        if first:
            return next(b)
        return None


a, b = tee(Reenter())
try:
    next(a)
except RuntimeError as e:
    print("RuntimeError", e)
a, b, c = tee(range(2000), 3)
print([next(a) for _ in range(100)][-1], len(list(b)), [next(c), next(c)], len(list(a)), len(list(c)))

s = {frozenset({1}), frozenset({2, 3}), frozenset()}
print({1} in s, {3, 2} in s, {9} in s, set() in s, s.__contains__({2, 3}))
s.discard({1})
s.remove({2, 3})
print(s)
try:
    s.remove({7})
except KeyError as e:
    print("KeyError", e.args)


class SetSub(set):
    pass


class HashedSet(set):
    def __hash__(self):
        return 5


print(SetSub([2, 3]) in {frozenset({2, 3})}, HashedSet([2, 3]) in {frozenset({2, 3})})
for container in [{frozenset({1}): "a"}, [frozenset({1})]]:
    try:
        print({1} in container)
    except TypeError as e:
        print("TypeError", e)

nums = [frozenset()]
for i in range(39):
    nums.append(frozenset(nums))
again = frozenset(frozenset(n) for n in nums)
print(len(nums[-1]), hash(nums[-1]) == hash(frozenset(nums[:-1])), frozenset(nums) == again,
      len({h & 1023 for h in map(hash, nums)}) > 30)
