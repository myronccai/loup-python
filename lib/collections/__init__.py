"""
    Container datatypes: deque, defaultdict, Counter, OrderedDict, ChainMap
    and namedtuple, following CPython 3.12's collections module.
"""

__all__ = ["ChainMap", "Counter", "OrderedDict", "UserDict", "UserList",
           "UserString", "defaultdict", "deque", "namedtuple"]

_KEYWORDS = frozenset([
    "False", "None", "True", "and", "as", "assert", "async", "await", "break",
    "class", "continue", "def", "del", "elif", "else", "except", "finally",
    "for", "from", "global", "if", "import", "in", "is", "lambda", "nonlocal",
    "not", "or", "pass", "raise", "return", "try", "while", "with", "yield"])


def _dict_body_repr(mapping: object) -> str:
    """
        Formats the items of a mapping the way dict.__repr__ does.

        :param mapping: The mapping.

        :returns: The text between and including the braces.
    """
    parts = [f"{key!r}: {value!r}" for key, value in mapping.items()]
    text = "{" + ", ".join(parts) + "}"
    return text


class deque:
    """
        Double-ended queue backed by a list. appendleft and popleft are O(n).
    """

    def __init__(self, iterable: object = (), maxlen: object = None):
        """
            Creates a deque from an iterable.

            :param iterable: Initial items.
            :param maxlen: Maximum length, or None for unbounded.

            :raises: ValueError
        """
        if maxlen is not None:
            if not isinstance(maxlen, int):
                raise TypeError("an integer is required")
            if maxlen < 0:
                raise ValueError("maxlen must be non-negative")
        self._items = []
        self._maxlen = maxlen
        self.extend(iterable)

    @property
    def maxlen(self) -> object:
        """
            The maximum size of the deque, or None.
        """
        result = self._maxlen
        return result

    def _trim_left(self) -> None:
        """
            Drops items from the left while the deque is over maxlen.
        """
        if self._maxlen is not None:
            while len(self._items) > self._maxlen:
                self._items.pop(0)
        return

    def _trim_right(self) -> None:
        """
            Drops items from the right while the deque is over maxlen.
        """
        if self._maxlen is not None:
            while len(self._items) > self._maxlen:
                self._items.pop()
        return

    def append(self, x: object) -> None:
        """
            Adds x to the right end.

            :param x: The item.
        """
        self._items.append(x)
        self._trim_left()
        return

    def appendleft(self, x: object) -> None:
        """
            Adds x to the left end.

            :param x: The item.
        """
        self._items.insert(0, x)
        self._trim_right()
        return

    def pop(self) -> object:
        """
            Removes and returns the rightmost item.

            :returns: The item.
            :raises: IndexError
        """
        if len(self._items) == 0:
            raise IndexError("pop from an empty deque")
        result = self._items.pop()
        return result

    def popleft(self) -> object:
        """
            Removes and returns the leftmost item.

            :returns: The item.
            :raises: IndexError
        """
        if len(self._items) == 0:
            raise IndexError("pop from an empty deque")
        result = self._items.pop(0)
        return result

    def extend(self, iterable: object) -> None:
        """
            Appends the items of an iterable on the right.

            :param iterable: The items.
        """
        if iterable is self:
            iterable = list(self._items)
        for x in iterable:
            self._items.append(x)
        self._trim_left()
        return

    def extendleft(self, iterable: object) -> None:
        """
            Prepends the items of an iterable one by one on the left (so they
            end up reversed).

            :param iterable: The items.
        """
        if iterable is self:
            iterable = list(self._items)
        for x in iterable:
            self._items.insert(0, x)
        self._trim_right()
        return

    def rotate(self, n: int = 1) -> None:
        """
            Rotates the deque n steps to the right (left if n is negative).

            :param n: Number of steps.
        """
        length = len(self._items)
        if length > 0:
            n = n % length
            if n != 0:
                self._items = self._items[-n:] + self._items[:-n]
        return

    def clear(self) -> None:
        """
            Removes all items.
        """
        self._items = []
        return

    def copy(self) -> "deque":
        """
            Returns a shallow copy.

            :returns: The new deque.
        """
        result = deque(iterable=self._items, maxlen=self._maxlen)
        return result

    def count(self, x: object) -> int:
        """
            Counts the items equal to x.

            :param x: The value.

            :returns: The count.
        """
        result = self._items.count(x)
        return result

    def index(self, x: object, start: int = 0, stop: object = None) -> int:
        """
            Returns the position of the first item equal to x.

            :param x: The value.
            :param start: First position to search.
            :param stop: End position.

            :returns: The index.
            :raises: ValueError
        """
        if stop is None:
            stop = len(self._items)
        for i in range(start, min(stop, len(self._items))):
            if self._items[i] == x:
                return i
        err_msg = f"{x!r} is not in deque"
        raise ValueError(err_msg)

    def insert(self, i: int, x: object) -> None:
        """
            Inserts x before position i.

            :param i: The position.
            :param x: The item.

            :raises: IndexError
        """
        if self._maxlen is not None and len(self._items) >= self._maxlen:
            raise IndexError("deque already at its maximum size")
        self._items.insert(i, x)
        return

    def remove(self, value: object) -> None:
        """
            Removes the first item equal to value.

            :param value: The value.

            :raises: ValueError
        """
        if value not in self._items:
            raise ValueError("deque.remove(x): x not in deque")
        self._items.remove(value)
        return

    def reverse(self) -> None:
        """
            Reverses the deque in place.
        """
        self._items.reverse()
        return

    def __len__(self) -> int:
        result = len(self._items)
        return result

    def __bool__(self) -> bool:
        result = len(self._items) > 0
        return result

    def __iter__(self):
        for x in list(self._items):
            yield x

    def __reversed__(self):
        for x in list(reversed(self._items)):
            yield x

    def __contains__(self, x: object) -> bool:
        result = x in self._items
        return result

    def __getitem__(self, i: int) -> object:
        if isinstance(i, slice):
            raise TypeError("sequence index must be integer, not 'slice'")
        result = self._items[i]
        return result

    def __setitem__(self, i: int, value: object) -> None:
        self._items[i] = value
        return

    def __delitem__(self, i: int) -> None:
        del self._items[i]
        return

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, deque):
            return NotImplemented
        result = self._items == other._items
        return result

    def __lt__(self, other: object) -> bool:
        if not isinstance(other, deque):
            return NotImplemented
        result = self._items < other._items
        return result

    def __add__(self, other: object) -> "deque":
        if not isinstance(other, deque):
            err_msg = f'can only concatenate deque (not "{type(other).__name__}") to deque'
            raise TypeError(err_msg)
        result = deque(iterable=self._items + other._items, maxlen=self._maxlen)
        return result

    def __iadd__(self, other: object) -> "deque":
        self.extend(iterable=other)
        return self

    def __mul__(self, n: int) -> "deque":
        result = deque(iterable=self._items * n, maxlen=self._maxlen)
        return result

    def __copy__(self) -> "deque":
        result = self.copy()
        return result

    def __repr__(self) -> str:
        if self._maxlen is None:
            text = f"deque({self._items!r})"
        else:
            text = f"deque({self._items!r}, maxlen={self._maxlen})"
        return text

    __hash__ = None


class defaultdict(dict):
    """
        dict subclass that calls a factory function to supply missing values.
    """

    def __init__(self, default_factory: object = None, *args: object, **kwargs: object):
        """
            Creates the dict.

            :param default_factory: Callable producing default values, or None.
            :param args: Passed on to dict().
            :param kwargs: Passed on to dict().

            :raises: TypeError
        """
        if default_factory is not None and not callable(default_factory):
            raise TypeError("first argument must be callable or None")
        super().__init__(*args, **kwargs)
        self.default_factory = default_factory

    def __missing__(self, key: object) -> object:
        if self.default_factory is None:
            raise KeyError(key)
        value = self.default_factory()
        self[key] = value
        return value

    def copy(self) -> "defaultdict":
        """
            Returns a shallow copy.

            :returns: The new defaultdict.
        """
        result = defaultdict(self.default_factory, self)
        return result

    __copy__ = copy

    def __repr__(self) -> str:
        if self.default_factory is None:
            factory = "None"
        else:
            factory = repr(self.default_factory)
        text = f"{type(self).__name__}({factory}, {_dict_body_repr(mapping=self)})"
        return text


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
                for elem in iterable:
                    self[elem] = self[elem] + 1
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


class ChainMap:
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
        importing collections does not load collections.abc (the classes
        derive from its ABCs).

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

    def _replace(self: object, **kwds: object) -> object:
        values = [kwds.pop(name, self[index]) for index, name in enumerate(field_tuple)]
        if len(kwds) > 0:
            err_msg = f"Got unexpected field names: {list(kwds)!r}"
            raise ValueError(err_msg)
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
