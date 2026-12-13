"""
    loup-python's version of CPython's C module _collections: deque,
    defaultdict and _count_elements, which the collections module (both
    loup-python's and CPython's) takes from here.
"""

import _loup

__all__ = ["deque", "defaultdict"]

# collections.namedtuple's field descriptors (CPython's _tuplegetter type),
# made by the runtime, which reads them in place.
_tuplegetter = _loup.tuplegetter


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

    def __reduce__(self) -> tuple:
        """
            CPython's deque___reduce___impl: (cls, () or ((), maxlen),
            state, iterator over the items).

            :returns: The reduce tuple.
        """
        import _reduce
        state = _reduce.object_state(obj=self, hidden=("_items", "_maxlen"))
        items = iter(list(self._items))
        if self._maxlen is None:
            result = (type(self), (), state, items)
        else:
            result = (type(self), ((), self._maxlen), state, items)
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

    def __reduce__(self) -> tuple:
        """
            CPython's defdict_reduce: (cls, (default_factory,) or (), None,
            None, iterator over the items).

            :returns: The reduce tuple.
        """
        args = ()
        if self.default_factory is not None:
            args = (self.default_factory,)
        result = (type(self), args, None, None, iter(self.items()))
        return result

    def __repr__(self) -> str:
        if self.default_factory is None:
            factory = "None"
        else:
            factory = repr(self.default_factory)
        text = f"{type(self).__name__}({factory}, {_dict_body_repr(mapping=self)})"
        return text


deque.__module__ = "collections"
defaultdict.__module__ = "collections"


def _count_elements(mapping: object, iterable: object) -> None:
    """
        Count elements in the iterable, updating the mapping.

        :param mapping: The counts, by element.
        :param iterable: The elements.
    """
    mapping_get = mapping.get
    for elem in iterable:
        count = mapping_get(elem, 0)
        mapping[elem] = count + 1
    return
