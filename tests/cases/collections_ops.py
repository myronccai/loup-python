lst = [5, 3, 8, 1, 9, 2]
lst.sort()
print(lst, lst.index(8), lst.count(3), 8 in lst)
lst.append(7)
lst.extend([0, 4])
lst.insert(2, 99)
print(lst, lst.pop(), lst.pop(0), lst)
lst.remove(99)
lst.reverse()
print(lst, lst[1:4], lst[::-2], lst[-1])
lst[1:3] = ["a", "b", "c"]
print(lst)
del lst[0]
del lst[::2]
print(lst)
matrix = [[i * 3 + j for j in range(3)] for i in range(3)]
print(matrix, [row[1] for row in matrix], list(zip(*matrix)))
print([x for row in matrix for x in row if x % 2 == 0])
nums = [3, 1, 4, 1, 5, 9, 2, 6, 5, 3, 5]
print(sorted(nums), sorted(nums, reverse=True), sorted(set(nums)), len(set(nums)))
d = {"one": 1, "two": 2, "three": 3}
d["four"] = 4
print(d, list(d.keys()), list(d.values()), list(d.items()))
print(d.get("five"), d.get("five", 5), d.pop("one"), d.setdefault("two", 22), d.setdefault("six", 6))
print(d, len(d), "two" in d, 2 in d)
for k, v in sorted(d.items(), key=lambda kv: kv[1]):
    print(k, v, end="; ")
print()
d2 = dict(a=1, b=2)
d2.update({"c": 3}, d=4)
print(d2, {**d2, "a": 100}, dict.fromkeys("xy", 0), d2 | {"z": 26})
del d2["a"]
print(d2, d2.popitem(), d2)
inv = {v: k for k, v in d2.items()}
print(inv)
counts = {}
for ch in "mississippi":
    counts[ch] = counts.get(ch, 0) + 1
print(counts, max(counts, key=counts.get))
s1 = {1, 2, 3, 4}
s2 = {3, 4, 5}
print(sorted(s1 | s2), sorted(s1 & s2), sorted(s1 - s2), sorted(s1 ^ s2), s1 <= s2, {3} < s1)
s1.add(10)
s1.discard(1)
s1.remove(2)
print(sorted(s1), len(s1), 10 in s1, frozenset([1, 2]) == frozenset([2, 1]))
t = (1, 2, 3)
a, b, c = t
print(t, t[1:], t + (4,), t * 2, t.index(2), t.count(1), len(t), (1,), ())
first, *rest = "hello"
*init, last = [1, 2, 3]
print(first, rest, init, last)
for i, (x, y) in enumerate([(1, 2), (3, 4)]):
    print(i, x, y)
stack = []
stack.append(1)
stack.append(2)
print(stack.pop(), stack)
print([1, 2, 3] + [4], [[0] * 2 for _ in range(2)], list("abc"), list(range(3)), list((1, 2)))
print(sum([[1], [2, 3]], []), [i for i in range(20) if i % 3 == 0 if i % 2 == 0])
print({x % 3 for x in range(10)} == {0, 1, 2}, {(i, j): i * j for i in range(2) for j in range(2)})
nested = {"a": {"b": {"c": 42}}}
print(nested["a"]["b"]["c"], nested.get("x", {}).get("y"))
copy = lst[:]
copy.append("new")
print(len(lst) != len(copy), lst == lst[:], [1, [2]] == [1, [2]], [1, 2] < [1, 3])
l2 = [3, 1, 2]
print(sorted(l2), l2, l2.sort(), l2, list(reversed(l2)))
words = ["banana", "Apple", "cherry"]
print(sorted(words), sorted(words, key=str.lower), sorted(words, key=len))
print(list(map(lambda x, y: x + y, [1, 2], [10, 20])), list(filter(lambda w: "a" in w, words)))
print(dict(sorted({"b": 1, "a": 2}.items())), list({"x": 1}), {1: 2}.items())
print(any(x > 8 for x in nums), all(x > 0 for x in nums), min(nums), max(nums), sum(nums) / len(nums))
