"""
    Container datatypes: deque, defaultdict, Counter, OrderedDict, ChainMap
    and namedtuple, following CPython 3.15's collections module. deque and
    defaultdict come from _collections, as in CPython.
"""

__all__ = ["ChainMap", "Counter", "OrderedDict", "UserDict", "UserList",
           "UserString", "defaultdict", "deque", "namedtuple"]

import sys as _sys
import _collections_abc
from _collections import deque, defaultdict, _dict_body_repr

# collections.abc is CPython's _collections_abc itself, as in CPython.
_sys.modules["collections.abc"] = _collections_abc
abc = _collections_abc
_collections_abc.MutableSequence.register(deque)

_KEYWORDS = frozenset([
    "False", "None", "True", "and", "as", "assert", "async", "await", "break",
    "class", "continue", "def", "del", "elif", "else", "except", "finally",
    "for", "from", "global", "if", "import", "in", "is", "lambda", "nonlocal",
    "not", "or", "pass", "raise", "return", "try", "while", "with", "yield"])


def _count_elements(mapping: object, iterable: object) -> None:
    """
        Tallies the elements of an iterable into a mapping (CPython's
        helper, which Counter.update uses and tests import).

        :param mapping: The mapping of counts.
        :param iterable: The elements.
    """
    mapping_get = mapping.get
    for elem in iterable:
        count = mapping_get(elem, 0)
        mapping[elem] = count + 1
    return


class Counter(dict):
    """
        dict subclass for counting hashable items.
    """

    def __init__(self, iterable: object = None, **kwds: object):
        """
            Creates a counter from an iterable or mapping of counts.

            :param iterable: Items to count, or a mapping of counts.
            :param kwds: Counts given as keyword arguments.
        """
        super().__init__()
        self.update(iterable, **kwds)

    def __missing__(self, key: object) -> int:
        return 0

    def total(self) -> int:
        """
            Sum of the counts.

            :returns: The total.
        """
        result = sum(self.values())
        return result

    def most_common(self, n: object = None) -> list:
        """
            Lists the n most common elements and their counts.

            :param n: How many to return (all when None).

            :returns: A list of (element, count) pairs.
        """
        ordered = sorted(self.items(), key=lambda pair: pair[1], reverse=True)
        if n is None:
            return ordered
        result = ordered[:n]
        return result

    def elements(self):
        """
            Iterates over elements repeating each as many times as its count.
        """
        for elem, count in self.items():
            for _ in range(count):
                yield elem

    @classmethod
    def fromkeys(cls, iterable: object, v: object = None) -> None:
        raise NotImplementedError("Counter.fromkeys() is undefined.  Use Counter(iterable) instead.")

    def update(self, iterable: object = None, **kwds: object) -> None:
        """
            Adds counts from an iterable or mapping.

            :param iterable: Items to count, or a mapping of counts.
            :param kwds: Counts given as keyword arguments.
        """
        if iterable is not None:
            if isinstance(iterable, dict):
                for elem, count in iterable.items():
                    self[elem] = self[elem] + count
            else:
                _count_elements(mapping=self, iterable=iterable)
        if len(kwds) > 0:
            self.update(kwds)
        return

    def subtract(self, iterable: object = None, **kwds: object) -> None:
        """
            Subtracts counts from an iterable or mapping.

            :param iterable: Items to uncount, or a mapping of counts.
            :param kwds: Counts given as keyword arguments.
        """
        if iterable is not None:
            if isinstance(iterable, dict):
                for elem, count in iterable.items():
                    self[elem] = self[elem] - count
            else:
                for elem in iterable:
                    self[elem] = self[elem] - 1
        if len(kwds) > 0:
            self.subtract(kwds)
        return

    def copy(self) -> "Counter":
        """
            Returns a shallow copy.

            :returns: The new counter.
        """
        result = type(self)(self)
        return result

    def __reduce__(self) -> tuple:
        """
            For pickle and copy: (cls, (dict(self),)), as CPython's.

            :returns: The reduce tuple.
        """
        result = (type(self), (dict(self),))
        return result

    def __delitem__(self, elem: object) -> None:
        if elem in self:
            super().__delitem__(elem)
        return

    def __repr__(self) -> str:
        if len(self) == 0:
            text = f"{type(self).__name__}()"
            return text
        parts = [f"{key!r}: {value!r}" for key, value in self.most_common()]
        text = f"{type(self).__name__}({{{', '.join(parts)}}})"
        return text

    def __add__(self, other: object) -> "Counter":
        if not isinstance(other, Counter):
            return NotImplemented
        result = Counter()
        for elem, count in self.items():
            new_count = count + other[elem]
            if new_count > 0:
                result[elem] = new_count
        for elem, count in other.items():
            if elem not in self and count > 0:
                result[elem] = count
        return result

    def __sub__(self, other: object) -> "Counter":
        if not isinstance(other, Counter):
            return NotImplemented
        result = Counter()
        for elem, count in self.items():
            new_count = count - other[elem]
            if new_count > 0:
                result[elem] = new_count
        for elem, count in other.items():
            if elem not in self and count < 0:
                result[elem] = 0 - count
        return result

    def __or__(self, other: object) -> "Counter":
        if not isinstance(other, Counter):
            return NotImplemented
        result = Counter()
        for elem, count in self.items():
            other_count = other[elem]
            new_count = other_count if count < other_count else count
            if new_count > 0:
                result[elem] = new_count
        for elem, count in other.items():
            if elem not in self and count > 0:
                result[elem] = count
        return result

    def __and__(self, other: object) -> "Counter":
        if not isinstance(other, Counter):
            return NotImplemented
        result = Counter()
        for elem, count in self.items():
            other_count = other[elem]
            new_count = count if count < other_count else other_count
            if new_count > 0:
                result[elem] = new_count
        return result

    def __pos__(self) -> "Counter":
        result = Counter()
        for elem, count in self.items():
            if count > 0:
                result[elem] = count
        return result

    def __neg__(self) -> "Counter":
        result = Counter()
        for elem, count in self.items():
            if count < 0:
                result[elem] = 0 - count
        return result


class OrderedDict(dict):
    """
        dict subclass with order-aware operations (plain dicts keep insertion
        order already).
    """

    def move_to_end(self, key: object, last: bool = True) -> None:
        """
            Moves an existing key to either end.

            :param key: The key.
            :param last: Move to the end when true, to the front otherwise.

            :raises: KeyError
        """
        value = self[key]
        if last:
            del self[key]
            self[key] = value
            return
        items = [(k, v) for k, v in self.items() if k != key]
        self.clear()
        self[key] = value
        for k, v in items:
            self[k] = v
        return

    def popitem(self, last: bool = True) -> tuple:
        """
            Removes and returns a (key, value) pair from either end.

            :param last: LIFO order when true, FIFO otherwise.

            :returns: The pair.
            :raises: KeyError
        """
        if len(self) == 0:
            raise KeyError("dictionary is empty")
        keys = list(self.keys())
        key = keys[-1] if last else keys[0]
        value = self.pop(key)
        result = (key, value)
        return result

    def copy(self) -> "OrderedDict":
        """
            Returns a shallow copy.

            :returns: The new OrderedDict.
        """
        result = type(self)(self)
        return result

    def __reduce__(self) -> tuple:
        """
            CPython's odict_reduce: (cls, (), state or None, None, iterator
            over the items).

            :returns: The reduce tuple.
        """
        import _reduce
        state = _reduce.object_state(obj=self, hidden=())
        result = (type(self), (), state, None, iter(self.items()))
        return result

    def __reversed__(self):
        for key in list(reversed(list(self.keys()))):
            yield key

    def __eq__(self, other: object) -> bool:
        if isinstance(other, OrderedDict):
            result = list(self.items()) == list(other.items())
            return result
        result = dict(self) == other
        return result

    def __repr__(self) -> str:
        if len(self) == 0:
            text = f"{type(self).__name__}()"
            return text
        text = f"{type(self).__name__}({_dict_body_repr(mapping=self)})"
        return text


class ChainMap(_collections_abc.MutableMapping):
    """
        Groups several mappings into a single view; lookups search them in order
        and writes go to the first one.
    """

    def __init__(self, *maps: object):
        """
            Creates the view.

            :param maps: The mappings (an empty dict when none are given).
        """
        self.maps = list(maps) if len(maps) > 0 else [{}]

    def __getitem__(self, key: object) -> object:
        for mapping in self.maps:
            if key in mapping:
                result = mapping[key]
                return result
        raise KeyError(key)

    def get(self, key: object, default: object = None) -> object:
        """
            Returns the value for key, or default.

            :param key: The key.
            :param default: Returned when key is missing.

            :returns: The value.
        """
        for mapping in self.maps:
            if key in mapping:
                result = mapping[key]
                return result
        return default

    def __setitem__(self, key: object, value: object) -> None:
        self.maps[0][key] = value
        return

    def __delitem__(self, key: object) -> None:
        del self.maps[0][key]
        return

    def __contains__(self, key: object) -> bool:
        for mapping in self.maps:
            if key in mapping:
                return True
        return False

    def __len__(self) -> int:
        result = len(self._merged())
        return result

    def _merged(self) -> dict:
        """
            Builds a dict of the visible items in iteration order.

            :returns: The dict.
        """
        merged = {}
        for mapping in reversed(self.maps):
            merged.update(mapping)
        return merged

    def __iter__(self):
        for key in self._merged():
            yield key

    def keys(self) -> object:
        """
            The visible keys.

            :returns: A keys view.
        """
        result = self._merged().keys()
        return result

    def values(self) -> list:
        """
            The visible values.

            :returns: The values.
        """
        merged = self._merged()
        result = [self[key] for key in merged]
        return result

    def items(self) -> list:
        """
            The visible (key, value) pairs.

            :returns: The pairs.
        """
        merged = self._merged()
        result = [(key, self[key]) for key in merged]
        return result

    def new_child(self, m: object = None) -> "ChainMap":
        """
            Returns a new ChainMap with a new mapping in front.

            :param m: The new first mapping (an empty dict when None).

            :returns: The new ChainMap.
        """
        if m is None:
            m = {}
        result = ChainMap(m, *self.maps)
        return result

    @property
    def parents(self) -> "ChainMap":
        """
            A ChainMap of all mappings except the first.
        """
        result = ChainMap(*self.maps[1:])
        return result

    def __repr__(self) -> str:
        inner = ", ".join(repr(m) for m in self.maps)
        text = f"{type(self).__name__}({inner})"
        return text


_LAZY_NAMES = ("UserDict", "UserList", "UserString")


def __getattr__(name: str) -> object:
    """
        Loads UserDict, UserList and UserString on first use, so that
        importing collections does not run collections._userclasses.

        :param name: The missing attribute.

        :returns: The class.
        :raises: AttributeError
    """
    if name not in _LAZY_NAMES:
        err_msg = f"module {__name__!r} has no attribute {name!r}"
        raise AttributeError(err_msg)
    import collections._userclasses as user_classes
    value = getattr(user_classes, name)
    globals()[name] = value
    return value


def namedtuple(typename: str, field_names: object, *, rename: bool = False,
               defaults: object = None, module: object = None) -> type:
    """
        Creates a tuple subclass with named fields.

        :param typename: Name of the new class.
        :param field_names: A sequence of names or a string of names separated
            by spaces and/or commas.
        :param rename: Replace invalid field names with positional names.
        :param defaults: Default values for the rightmost fields.
        :param module: Value for the class's __module__.

        :returns: The new class.
        :raises: ValueError, TypeError
    """
    if isinstance(field_names, str):
        field_names = field_names.replace(",", " ").split()
    field_names = [str(name) for name in field_names]
    if rename:
        seen = set()
        for index, name in enumerate(field_names):
            bad = (not name.isidentifier() or name in _KEYWORDS
                   or name.startswith("_") or name in seen)
            if bad:
                field_names[index] = f"_{index}"
            seen.add(name)
    for name in [typename] + field_names:
        if not isinstance(name, str):
            raise TypeError("Type names and field names must be strings")
        if not name.isidentifier():
            err_msg = f"Type names and field names must be valid identifiers: {name!r}"
            raise ValueError(err_msg)
        if name in _KEYWORDS:
            err_msg = f"Type names and field names cannot be a keyword: {name!r}"
            raise ValueError(err_msg)
    seen = set()
    for name in field_names:
        if name.startswith("_") and not rename:
            err_msg = f"Field names cannot start with an underscore: {name!r}"
            raise ValueError(err_msg)
        if name in seen:
            err_msg = f"Encountered duplicate field name: {name!r}"
            raise ValueError(err_msg)
        seen.add(name)
    field_defaults = {}
    if defaults is not None:
        defaults = tuple(defaults)
        if len(defaults) > len(field_names):
            raise TypeError("Got more default values than field names")
        offset = len(field_names) - len(defaults)
        for index, value in enumerate(defaults):
            field_defaults[field_names[offset + index]] = value
    params = []
    namespace = {"_tuple_new": tuple.__new__, "__name__": f"namedtuple_{typename}"}
    for name in field_names:
        if name in field_defaults:
            namespace[f"_dflt_{name}"] = field_defaults[name]
            params.append(f"{name}=_dflt_{name}")
        else:
            params.append(name)
    arg_list = ", ".join(field_names)
    tuple_expr = f"({arg_list},)" if len(field_names) > 0 else "()"
    source = f"def __new__(_cls, {', '.join(params)}):\n    return _tuple_new(_cls, {tuple_expr})\n"
    exec(source, namespace)
    new_fn = namespace["__new__"]
    new_fn.__qualname__ = f"{typename}.__new__"
    num_fields = len(field_names)
    field_tuple = tuple(field_names)

    def _make(cls: type, iterable: object) -> object:
        values = tuple(iterable)
        if len(values) != num_fields:
            err_msg = f"Expected {num_fields} arguments, got {len(values)}"
            raise TypeError(err_msg)
        result = tuple.__new__(cls, values)
        return result

    def _replace(self: object, /, **kwds: object) -> object:
        values = [kwds.pop(name, self[index]) for index, name in enumerate(field_tuple)]
        if len(kwds) > 0:
            err_msg = f"Got unexpected field names: {list(kwds)!r}"
            raise TypeError(err_msg)
        result = tuple.__new__(type(self), tuple(values))
        return result

    def __repr__(self: object) -> str:
        inner = ", ".join(f"{name}={self[index]!r}" for index, name in enumerate(field_tuple))
        text = f"{type(self).__name__}({inner})"
        return text

    def _asdict(self: object) -> dict:
        result = {name: self[index] for index, name in enumerate(field_tuple)}
        return result

    def __getnewargs__(self: object) -> tuple:
        result = tuple(self)
        return result

    class_namespace = {
        "__doc__": f"{typename}({arg_list})",
        "__slots__": (),
        "_fields": field_tuple,
        "_field_defaults": field_defaults,
        "__new__": new_fn,
        "_make": classmethod(_make),
        "_replace": _replace,
        "__replace__": _replace,
        "__repr__": __repr__,
        "_asdict": _asdict,
        "__getnewargs__": __getnewargs__,
        "__match_args__": field_tuple,
    }
    for index, name in enumerate(field_names):
        class_namespace[name] = property(lambda self, i=index: self[i], doc=f"Alias for field number {index}")
    result = type(typename, (tuple,), class_namespace)
    if module is None:
        module = "__main__"
    result.__module__ = module
    return result
