# abc and collections.abc: abstract methods, register, structural checks,
# mixin methods, the User* wrappers, and compile().
import abc
import collections
import collections.abc as cabc
from abc import ABC, abstractmethod

print("iterable", [isinstance(x, cabc.Iterable) for x in ([], (), "", {}, set(), 3, iter([]), range(2), (i for i in []))])
print("sized", [isinstance(x, cabc.Sized) for x in ([], 3, "x")])
print("hashable", [isinstance(x, cabc.Hashable) for x in (1, [], {}, (1,), "s", set(), frozenset())])
print("sequence", [isinstance(x, cabc.Sequence) for x in ([], (), "", range(1), {}, 0)])
print("mutable seq", isinstance([], cabc.MutableSequence), isinstance((), cabc.MutableSequence))
print("mapping", [isinstance(x, cabc.Mapping) for x in ({}, [], collections.OrderedDict(), collections.Counter(), collections.ChainMap())])
print("views", isinstance({}.keys(), cabc.KeysView), isinstance({}.keys(), cabc.Set), isinstance({}.values(), cabc.ValuesView))
print("misc", issubclass(list, cabc.Reversible), issubclass(dict, cabc.Collection), issubclass(collections.deque, cabc.MutableSequence))
print("callable", isinstance(len, cabc.Callable), isinstance(lambda: 0, cabc.Callable), isinstance(int, cabc.Callable), isinstance(3, cabc.Callable))
print("iterator", isinstance(iter([]), cabc.Iterator), isinstance([], cabc.Iterator), isinstance((i for i in []), cabc.Generator))
print("hash attr", list.__hash__, dict.__hash__, set.__hash__, frozenset.__hash__ is not None)


class Store(cabc.MutableMapping):
    def __init__(self):
        self._d = {}

    def __getitem__(self, k):
        return self._d[k.lower()]

    def __setitem__(self, k, v):
        self._d[k.lower()] = v

    def __delitem__(self, k):
        del self._d[k.lower()]

    def __iter__(self):
        return iter(self._d)

    def __len__(self):
        return len(self._d)


s = Store()
s["A"] = 1
s.update(B=2)
s.setdefault("c", 3)
print(dict(s), s.get("a"), "B" in s, list(s.keys()), list(s.items()), list(s.values()))
print(s.pop("a"), len(s), s == {"b": 2, "c": 3}, isinstance(s, cabc.Mapping), s.popitem(), dict(s))


class Bad(cabc.Sequence):
    pass


try:
    Bad()
except TypeError as e:
    print("TypeError", e)


class Seq(cabc.Sequence):
    def __getitem__(self, i):
        return [5, 6, 7][i]

    def __len__(self):
        return 3


q = Seq()
print(list(q), 6 in q, list(reversed(q)), q.index(7), q.count(5))


class Bits(cabc.MutableSet):
    def __init__(self, items=()):
        self._s = set(items)

    def __contains__(self, x):
        return x in self._s

    def __iter__(self):
        return iter(sorted(self._s))

    def __len__(self):
        return len(self._s)

    def add(self, x):
        self._s.add(x)

    def discard(self, x):
        self._s.discard(x)


b = Bits([1, 2, 3])
b |= [4]
b -= {1}
print(list(b), list(b & {2, 4, 9}), list(b | {7}), b <= Bits([2, 3, 4, 5]), b.isdisjoint([8]), b == Bits([2, 3, 4]))


class Plugin(ABC):
    @abstractmethod
    def run(self):
        ...


class Ext:
    pass


token = abc.get_cache_token()
Plugin.register(Ext)
print("register", isinstance(Ext(), Plugin), issubclass(Ext, Plugin), issubclass(int, Plugin), abc.get_cache_token() != token)
try:
    Plugin.register(3)
except TypeError as e:
    print("TypeError", e)


class ByHook(ABC):
    @classmethod
    def __subclasshook__(cls, C):
        return hasattr(C, "quack")


class Duck:
    def quack(self):
        pass


print("hook", isinstance(Duck(), ByHook), isinstance(3, ByHook))


class CI(collections.UserDict):
    def __getitem__(self, key):
        return super().__getitem__(key.lower())

    def __setitem__(self, key, value):
        super().__setitem__(key.lower(), value)

    def __contains__(self, key):
        return key.lower() in self.data


d = CI(Hello=1)
d["WORLD"] = 2
print(d, d.get("HELLO"), "World" in d, d.data, len(d), isinstance(d, cabc.MutableMapping), d | {"x": 3})
ul = collections.UserList([3, 1, 2])
ul.sort()
ul.append(4)
print(ul, ul[1:], ul + [9], len(ul), ul.data, isinstance(ul, cabc.MutableSequence), type(ul[1:]).__name__)
us = collections.UserString("Hello")
print(us.upper(), us + "!", us[1:3], "ell" in us, len(us), us.data, type(us.lower()).__name__)
print(cabc.Iterable[int], sorted(cabc.Mapping.__abstractmethods__))


class Eq:
    def __eq__(self, other):
        return True


print("eq only", Eq.__hash__)
try:
    hash(Eq())
except TypeError as e:
    print("TypeError", e)

code = compile("x * 2 + 1", "<expr>", "eval")
print(type(code).__name__, code.co_filename, eval(code, {"x": 20}))
ns = {}
exec(compile("a = 4\nb = a * 3\n", "<gen>", "exec"), ns)
print(ns["a"], ns["b"])
try:
    compile("a = 1", "<s>", "eval")
except SyntaxError:
    print("SyntaxError for a statement in eval mode")
try:
    compile("1", "<s>", "bogus")
except ValueError as e:
    print("ValueError", e)
