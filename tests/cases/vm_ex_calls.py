# Calls with *args and **mapping (CALL_EX, CALL_METHOD_EX): no keywords (an
# empty dict) run as plain calls of the loop; a call's only **mapping is
# its keyword value (DICT_MERGE with DM_SOLE) when it is a plain dict of
# str keys, else it is merged into a new dict, with the same errors.
import collections
import functools


def show(*args, **kwargs):
    return (args, sorted(kwargs.items()))


def two(a, b=2):
    return (a, b)


def wrap(func):
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        return func(*args, **kwargs)
    return wrapper


wtwo = wrap(two)
wshow = wrap(show)
total = 0
for i in range(5):
    total = total + wtwo(i)[0] + wtwo(i, b=i)[1] + wtwo(a=i)[0]
print(total, wtwo(1), wtwo(1, 3), wtwo(b=5, a=4), wshow(), wshow(1, x=2))

empty = {}
print(two(*(1,), **empty), two(**{"a": 1}), two(1, **{}), show(**{}), show(*[], **empty))

# The callee's **kwargs is its own dict, never the caller's.
def keep(**kwargs):
    kwargs["added"] = True
    return kwargs


d = {"a": 1}
got = keep(**d)
print(got is d, d, sorted(got.items()))
e = {}
got = keep(**e)
print(got is e, e, got)

# Mappings that are not plain dicts of str keys.
class Mapping:
    def keys(self):
        return ["b", "a"]

    def __getitem__(self, key):
        return key.upper()


class DictSub(dict):
    pass


class IterDict(dict):
    def __iter__(self):
        return iter(["a"])

    def keys(self):
        return ["a"]


class S(str):
    pass


od = collections.OrderedDict([("b", 1), ("a", 2)])
print(two(**Mapping()), two(**DictSub(a=7)), two(**IterDict(a=1, b=9)), two(**od))
print(show(**{S("a"): 1}), two(**{S("a"): 3}))

# Errors: a value that is no mapping, keys that are not str, keywords the
# function does not take, given twice, or missing.
class NotMapping:
    pass


tests = [
    lambda: two(**1),
    lambda: two(**NotMapping()),
    lambda: two(**{1: 2}),
    lambda: show(**{1: 2}),
    lambda: two(**{"c": 1}),
    lambda: two(1, **{"a": 2}),
    lambda: two(a=1, **{"a": 2}),
    lambda: two(**{"b": 1}),
    lambda: two(*1),
    lambda: wtwo(**{"c": 3}),
]
for t in tests:
    try:
        print(t())
    except TypeError as ex:
        print("TypeError", ex)

# Methods: obj.m(*args, **kwargs).
class Obj:
    def __init__(self):
        self.attr_fn = show

    def meth(self, a, b=0):
        return ("meth", a, b)

    @staticmethod
    def stat(*args):
        return ("static", args)

    @classmethod
    def clsm(cls, **kwargs):
        return ("classmethod", cls.__name__, sorted(kwargs))

    @property
    def prop(self):
        return two


class Slotted:
    __slots__ = ("fn",)

    def __init__(self):
        self.fn = two


class Dynamic:
    def __getattr__(self, name):
        return lambda *a, **k: ("getattr", name, a, sorted(k))


class Logged:
    def __getattribute__(self, name):
        if name == "meth":
            return lambda *a, **k: ("getattribute", a, sorted(k))
        return object.__getattribute__(self, name)


o = Obj()
args = (1,)
kw = {}
print(o.meth(*args, **kw), o.meth(*args, **{"b": 5}), o.attr_fn(*args, **kw), o.stat(*args, **kw))
print(o.clsm(*(), **kw), o.clsm(**{"z": 1}), o.prop(*args, **kw), Slotted().fn(*args, **kw))
print(Dynamic().anything(*args, **kw), Logged().meth(*args, **kw), [].copy(*(), **{}))
for t in (lambda: o.meth(*(), **{}), lambda: o.missing(*args, **kw), lambda: o.meth(*args, **{"q": 1})):
    try:
        print(t())
    except (TypeError, AttributeError) as ex:
        print(type(ex).__name__, ex)

# functools.partial, which calls its function with both.
p = functools.partial(two, 1)
q = functools.partial(show, 1, k=2)
print(p(), p(3), p(b=4), q(), q(5, k=6, j=7))
