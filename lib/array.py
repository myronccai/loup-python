"""This module defines an object type which can efficiently represent
an array of basic values: characters, integers, floating-point
numbers, complex numbers.  Arrays are sequence types and behave very much like lists,
except that the type of objects stored in them is constrained.
"""

# loup-python's version of CPython's C module array (Modules/arraymodule.c).
# An array keeps its items packed in a bytearray, in the machine formats of
# Darwin arm64 (and Linux x86-64): 'l' and 'L' are 8 bytes, 'u' is a 4-byte
# wchar_t. Items are converted with CPython's checks and messages and packed
# with struct. Its buffer (__buffer__) is a live view of that bytearray, so
# writing through a memoryview, readinto() and the like change the array.
#
# Deviation (python-subset.md 39): as with bytearray, resizing an array
# while views of it exist never raises BufferError, because loup-python
# frees no memoryview to tell when the last one goes.

import builtins as _builtins
from _loup import builtin_function as _builtin_function
import struct as _struct

typecodes = ("b", "B", "u", "w", "h", "H", "i", "I", "l", "L", "q", "Q", "e", "f", "d", "Zf", "Zd")

# Per typecode: the item size and the struct format of one item (the
# characters are stored as Py_UCS4 code points, the complex types as two
# floats).
_ITEMSIZE = {"b": 1, "B": 1, "u": 4, "w": 4, "h": 2, "H": 2, "i": 4, "I": 4, "l": 8, "L": 8,
             "q": 8, "Q": 8, "e": 2, "f": 4, "d": 8, "Zf": 8, "Zd": 16}
_STRUCT = {"b": "b", "B": "B", "u": "I", "w": "I", "h": "h", "H": "H", "i": "i", "I": "I", "l": "q",
           "L": "Q", "q": "q", "Q": "Q", "e": "e", "f": "f", "d": "d", "Zf": "ff", "Zd": "dd"}
_INTEGER = ("b", "B", "h", "H", "i", "I", "l", "L", "q", "Q")
_UNICODE = ("u", "w")
_FLOAT = ("e", "f", "d")
_COMPLEX = ("Zf", "Zd")

# The machine format codes of the pickle reconstructor (CPython's enum
# machine_format_code), and the size, signedness and byte order of each.
_UNKNOWN_FORMAT = -1
_MFORMATS = (
    (1, False, False), (1, True, False),
    (2, False, False), (2, False, True), (2, True, False), (2, True, True),
    (4, False, False), (4, False, True), (4, True, False), (4, True, True),
    (8, False, False), (8, False, True), (8, True, False), (8, True, True),
    (4, False, False), (4, False, True), (8, False, False), (8, False, True),
    (4, False, False), (4, False, True), (8, False, False), (8, False, True),
    (8, False, False), (8, False, True), (16, False, False), (16, False, True),
    (2, False, False), (2, False, True),
)
_MFORMAT_OF = {"b": 1, "B": 0, "u": 20, "w": 20, "h": 4, "H": 2, "i": 8, "I": 6, "l": 12, "L": 10,
               "q": 12, "Q": 10, "e": 26, "f": 14, "d": 16, "Zf": 22, "Zd": 24}

_SSIZE_MAX = 0x7FFFFFFFFFFFFFFF
_LONG_MIN = -0x8000000000000000
_ULONG_MAX = 0xFFFFFFFFFFFFFFFF

_PACKERS = {}
for _code, _fmt in _STRUCT.items():
    _PACKERS[_code] = _struct.Struct("<" + _fmt)
del _code, _fmt
_F32 = _struct.Struct("<f")


def _type_name(value: object) -> str:
    """
        The name CPython's messages give the type of a value.

        :param value: The value.

        :returns: Its type's name.
    """
    name = type(value).__name__
    return name


def _qualified_name(cls: type) -> str:
    """
        A type's tp_name: 'array.array' for the base type, the name alone
        for builtins and classes CPython would print that way.

        :param cls: The type.

        :returns: The name.
    """
    module = cls.__module__
    if module == "builtins":
        result = cls.__qualname__
        return result
    result = f"{module}.{cls.__qualname__}"
    return result


def _index(value: object) -> int:
    """
        An int through __index__, with CPython's TypeError.

        :param value: The value.

        :returns: The int.
        :raises: TypeError
    """
    if isinstance(value, int):
        result = int(value)
        return result
    method = getattr(type(value), "__index__", None)
    if method is None:
        err_msg = f"'{_type_name(value)}' object cannot be interpreted as an integer"
        raise TypeError(err_msg)
    result = method(value)
    return result


def _ssize(value: object, exc: type) -> int:
    """
        PyNumber_AsSsize_t(): an index that must fit a Py_ssize_t.

        :param value: The value.
        :param exc: The exception for an int that does not fit (None:
            clamp to the Py_ssize_t range).

        :returns: The int.
        :raises: TypeError, IndexError, OverflowError
    """
    number = _index(value)
    if number > _SSIZE_MAX or number < -_SSIZE_MAX - 1:
        if exc is None:
            result = _SSIZE_MAX if number > 0 else -_SSIZE_MAX - 1
            return result
        err_msg = f"cannot fit '{_type_name(value)}' into an index-sized integer"
        raise exc(err_msg)
    return number


def _c_long(value: object) -> int:
    """
        PyLong_AsLong(): an int that must fit a C long.

        :param value: The item.

        :returns: The int.
        :raises: TypeError, OverflowError
    """
    number = _index(value)
    if number > _SSIZE_MAX or number < _LONG_MIN:
        raise OverflowError("Python int too large to convert to C long")
    return number


def _bounded(number: int, low: int, high: int, what: str) -> int:
    """
        A range check with CPython's '<what> is less than minimum' errors.

        :param number: The value.
        :param low: The smallest allowed.
        :param high: The largest allowed.
        :param what: The C type's description.

        :returns: The value.
        :raises: OverflowError
    """
    if number < low:
        raise OverflowError(f"{what} is less than minimum")
    if number > high:
        raise OverflowError(f"{what} is greater than maximum")
    return number


def _c_ulong(value: object, negative_msg: str, big_msg: str) -> int:
    """
        PyLong_AsUnsignedLong() and PyLong_AsUnsignedLongLong().

        :param value: The item.
        :param negative_msg: The OverflowError message for a negative int.
        :param big_msg: The OverflowError message for one past 64 bits.

        :returns: The int.
        :raises: TypeError, OverflowError
    """
    number = _index(value)
    if number < 0:
        raise OverflowError(negative_msg)
    if number > _ULONG_MAX:
        raise OverflowError(big_msg)
    return number


def _real(value: object) -> float:
    """
        PyFloat_AsDouble(): a float through __float__ or __index__.

        :param value: The item.

        :returns: The float.
        :raises: TypeError
    """
    if isinstance(value, float):
        result = float(value)
        return result
    method = getattr(type(value), "__float__", None)
    if method is not None:
        result = method(value)
        return result
    if getattr(type(value), "__index__", None) is not None:
        number = _index(value)
        result = float(number)
        return result
    err_msg = f"must be real number, not {_type_name(value)}"
    raise TypeError(err_msg)


def _to_f32(number: float) -> float:
    """
        A C cast of a double to float: rounded to single precision, inf past
        its range.

        :param number: The double.

        :returns: The float's value.
    """
    try:
        packed = _F32.pack(number)
    except OverflowError:
        result = float("inf") if number > 0 else float("-inf")
        return result
    result = _F32.unpack(packed)[0]
    return result


def _complex(value: object) -> complex:
    """
        PyComplex_AsCComplex(): a complex through __complex__, __float__ or
        __index__.

        :param value: The item.

        :returns: The complex.
        :raises: TypeError
    """
    if isinstance(value, complex):
        result = complex(value)
        return result
    method = getattr(type(value), "__complex__", None)
    if method is not None:
        result = method(value)
        return result
    real = _real(value)
    result = complex(real, 0.0)
    return result


def _convert(typecode: str, value: object) -> object:
    """
        An item checked and converted as the C module's setitem functions
        do, ready to pack.

        :param typecode: The array's typecode.
        :param value: The item.

        :returns: The int, float, code point or (real, imag) pair to pack.
        :raises: TypeError, OverflowError
    """
    if typecode == "b":
        number = _bounded(_c_long(value), -32768, 32767, "signed short integer")
        result = _bounded(number, -128, 127, "signed char")
        return result
    if typecode == "B":
        result = _bounded(_c_long(value), 0, 255, "unsigned byte integer")
        return result
    if typecode == "h":
        result = _bounded(_c_long(value), -32768, 32767, "signed short integer")
        return result
    if typecode == "H":
        number = _bounded(_c_long(value), -2147483648, 2147483647, "signed integer")
        result = _bounded(number, 0, 65535, "unsigned short")
        return result
    if typecode == "i":
        result = _bounded(_c_long(value), -2147483648, 2147483647, "signed integer")
        return result
    if typecode == "I":
        number = _c_ulong(value, "can't convert negative value to unsigned int",
                          "Python int too large to convert to C unsigned long")
        if number > 0xFFFFFFFF:
            raise OverflowError("unsigned int is greater than maximum")
        return number
    if typecode == "l":
        result = _c_long(value)
        return result
    if typecode == "L":
        result = _c_ulong(value, "can't convert negative value to unsigned int",
                          "Python int too large to convert to C unsigned long")
        return result
    if typecode == "q":
        number = _index(value)
        if number > _SSIZE_MAX or number < _LONG_MIN:
            raise OverflowError("int too big to convert")
        return number
    if typecode == "Q":
        result = _c_ulong(value, "can't convert negative int to unsigned", "int too big to convert")
        return result
    if typecode == "u" or typecode == "w":
        if not isinstance(value, str):
            err_msg = f"array item must be a unicode character, not {_type_name(value)}"
            raise TypeError(err_msg)
        if len(value) != 1:
            err_msg = f"array item must be a unicode character, not a string of length {len(value)}"
            raise TypeError(err_msg)
        result = ord(value)
        return result
    if typecode == "e" or typecode == "f":
        result = _to_f32(_real(value))
        return result
    if typecode == "d":
        result = _real(value)
        return result
    number = _complex(value)
    if typecode == "Zf":
        result = (_to_f32(number.real), _to_f32(number.imag))
        return result
    result = (number.real, number.imag)
    return result


def _pack(typecode: str, value: object) -> bytes:
    """
        The machine bytes of one converted item.

        :param typecode: The array's typecode.
        :param value: What _convert() gave.

        :returns: The bytes.
        :raises: OverflowError
    """
    packer = _PACKERS[typecode]
    if typecode in _COMPLEX:
        real, imag = value
        result = packer.pack(real, imag)
        return result
    result = packer.pack(value)
    return result


def _char(code: int) -> str:
    """
        The character of a stored code point (chr()'s ValueError for one
        out of range, as CPython 3.15 raises).

        :param code: The code point.

        :returns: The character.
        :raises: ValueError
    """
    result = chr(code)
    return result


def _unpack_all(typecode: str, data: bytes) -> list:
    """
        The items of packed bytes.

        :param typecode: The array's typecode.
        :param data: Whole items.

        :returns: The items as Python objects.
    """
    size = _ITEMSIZE[typecode]
    count = len(data) // size
    if count == 0:
        return []
    if typecode == "B":
        result = list(data)
        return result
    fmt = _STRUCT[typecode]
    values = _struct.unpack("<" + fmt * count, data)
    if typecode in _UNICODE:
        result = [_char(code) for code in values]
        return result
    if typecode in _COMPLEX:
        result = [complex(values[k], values[k + 1]) for k in range(0, len(values), 2)]
        return result
    result = list(values)
    return result


def _bad_typecode() -> ValueError:
    """
        The error for a typecode array() does not know.

        :returns: The exception.
    """
    exc = ValueError("bad typecode (must be b, B, u, w, h, H, i, I, l, L, q, Q, e, f, d, Zf or Zd)")
    return exc


class array:
    """array(typecode [, initializer]) -> array

Return a new array whose items are restricted by typecode, and
initialized from the optional initializer value, which must be a list,
string or iterable over elements of the appropriate type.

Arrays represent basic values and behave very much like lists, except
the type of objects stored in them is constrained. The type is specified
at object creation time by using a type code, which is a string.
The following type codes are defined:

    Type code   C Type             Minimum size in bytes
    'b'         signed integer     1
    'B'         unsigned integer   1
    'u'         Unicode character  2 (see note)
    'w'         Unicode character  4
    'h'         signed integer     2
    'H'         unsigned integer   2
    'i'         signed integer     2
    'I'         unsigned integer   2
    'l'         signed integer     4
    'L'         unsigned integer   4
    'q'         signed integer     8 (see note)
    'Q'         unsigned integer   8 (see note)
    'e'         16-bit IEEE floats 2
    'f'         floating-point     4
    'd'         floating-point     8
    'Zf'        float complex      8
    'Zd'        double complex     16

NOTE: The 'u' typecode corresponds to Python's unicode character. On
narrow builds this is 2-bytes on wide builds this is 4-bytes.

NOTE: The 'q' and 'Q' type codes are only available if the platform
C compiler used to build Python supports 'long long', or, on Windows,
'__int64'.

Methods:

append() -- append a new item to the end of the array
buffer_info() -- return information giving the current memory info
byteswap() -- byteswap all the items of the array
count() -- return number of occurrences of an object
extend() -- extend array by appending multiple elements from an iterable
fromfile() -- read items from a file object
fromlist() -- append items from the list
frombytes() -- append items from the string
index() -- return index of first occurrence of an object
insert() -- insert a new item into the array at a provided position
pop() -- remove and return item (default last)
remove() -- remove first occurrence of an object
reverse() -- reverse the order of the items in the array
tofile() -- write all items to a file object
tolist() -- return the array converted to an ordinary list
tobytes() -- return the array converted to a string

Attributes:

typecode -- the typecode character used to create the array
itemsize -- the length in bytes of one array item
"""

    __hash__ = None

    def __new__(cls, *args, **kwargs):
        if len(kwargs) > 0 and (cls is array or cls.__init__ is array.__init__):
            raise TypeError("array.array() takes no keyword arguments")
        if len(args) < 1:
            raise TypeError("array() takes at least 1 argument (0 given)")
        if len(args) > 2:
            raise TypeError(f"array() takes at most 2 arguments ({len(args)} given)")
        typecode = args[0]
        if not isinstance(typecode, str):
            err_msg = f"array() argument 1 must be str, not {_type_name(typecode)}"
            raise TypeError(err_msg)
        if "\0" in typecode:
            raise ValueError("embedded null character")
        has_initial = len(args) == 2
        initial = args[1] if has_initial else None
        if typecode == "u":
            import warnings
            warnings.warn("The 'u' type code is deprecated and will be removed in Python 3.16",
                          DeprecationWarning, stacklevel=2)
        is_unicode = typecode in _UNICODE
        if has_initial and not is_unicode:
            if isinstance(initial, str):
                err_msg = f"cannot use a str to initialize an array with typecode '{typecode}'"
                raise TypeError(err_msg)
            if isinstance(initial, array) and initial._typecode in _UNICODE:
                err_msg = f"cannot use a unicode array to initialize an array with typecode '{typecode}'"
                raise TypeError(err_msg)
        iterator = None
        direct = (isinstance(initial, (list, bytearray, bytes, tuple))
                  or (is_unicode and isinstance(initial, str))
                  or (isinstance(initial, array) and initial._typecode == typecode))
        if has_initial and not direct:
            iterator = iter(initial)
            has_initial = False
        if typecode not in _ITEMSIZE:
            raise _bad_typecode()
        self = object.__new__(cls)
        object.__setattr__(self, "_typecode", typecode)
        object.__setattr__(self, "_itemsize", _ITEMSIZE[typecode])
        object.__setattr__(self, "_data", bytearray())
        if has_initial:
            if isinstance(initial, (list, tuple)):
                self._extend_items(list(initial))
            elif isinstance(initial, (bytes, bytearray)):
                self.frombytes(initial)
            elif isinstance(initial, str):
                self.fromunicode(initial)
            else:
                self._data.extend(initial._data)
        if iterator is not None:
            self._extend_items(iterator)
        return self

    def __init__(self, *args, **kwargs):
        pass

    def __setattr__(self, name, value):
        if type(self) is array:
            if name in ("typecode", "itemsize"):
                err_msg = f"attribute '{name}' of 'array.array' objects is not writable"
                raise AttributeError(err_msg)
            err_msg = f"'array.array' object has no attribute '{name}' and no __dict__ for setting new attributes"
            raise AttributeError(err_msg)
        object.__setattr__(self, name, value)
        return

    @property
    def typecode(self):
        """the typecode character used to create the array"""
        return self._typecode

    @property
    def itemsize(self):
        """the size, in bytes, of one array item"""
        return self._itemsize

    # ------------------------------------------------------------ internals

    def _count(self) -> int:
        """
            The number of items.

            :returns: The length.
        """
        result = len(self._data) // self._itemsize
        return result

    def _get(self, i: int) -> object:
        """
            getarrayitem(): item i (in range).

            :param i: The index.

            :returns: The item.
        """
        size = self._itemsize
        typecode = self._typecode
        if typecode == "B":
            result = self._data[i]
            return result
        packer = _PACKERS[typecode]
        values = packer.unpack_from(self._data, i * size)
        if typecode in _UNICODE:
            result = _char(values[0])
            return result
        if typecode in _COMPLEX:
            real, imag = values
            result = complex(real, imag)
            return result
        result = values[0]
        return result

    def _item_bytes(self, value: object) -> bytes:
        """
            The packed bytes of a new item.

            :param value: The item.

            :returns: Its bytes.
            :raises: TypeError, OverflowError
        """
        converted = _convert(self._typecode, value)
        result = _pack(self._typecode, converted)
        return result

    def _insert_item(self, where: int, value: object) -> None:
        """
            ins1(): inserts an item at a position in range. As in CPython,
            the item is checked before the array grows but an 'e' item is
            packed after, so one too large for a half float leaves a zero
            item behind.

            :param where: The position (0 to the length).
            :param value: The item.

            :raises: TypeError, OverflowError
        """
        size = self._itemsize
        converted = _convert(self._typecode, value)
        try:
            packed = _pack(self._typecode, converted)
        except OverflowError:
            if self._typecode != "e":
                raise
            self._data[where * size:where * size] = bytes(size)
            raise
        self._data[where * size:where * size] = packed
        return

    def _extend_items(self, items: object) -> None:
        """
            array_iter_extend(): appends the items of an iterable one by one
            (those before a bad item stay).

            :param items: The iterable.
        """
        for value in items:
            self._insert_item(self._count(), value)
        return

    def _new_like(self, data: bytes) -> "array":
        """
            A new array.array (never a subclass) of this typecode holding
            data.

            :param data: Whole items.

            :returns: The array.
        """
        other = object.__new__(array)
        object.__setattr__(other, "_typecode", self._typecode)
        object.__setattr__(other, "_itemsize", self._itemsize)
        object.__setattr__(other, "_data", bytearray(data))
        return other

    # --------------------------------------------------------- the sequence

    def __len__(self):
        result = self._count()
        return result

    def __repr__(self):
        name = type(self).__name__
        if self._count() == 0:
            result = f"{name}('{self._typecode}')"
            return result
        if self._typecode in _UNICODE:
            items = self.tounicode()
        else:
            items = self.tolist()
        result = f"{name}('{self._typecode}', {items!r})"
        return result

    def __getitem__(self, item):
        n = self._count()
        if not isinstance(item, slice) and getattr(type(item), "__index__", None) is not None:
            i = _ssize(item, IndexError)
            if i < 0:
                i = i + n
            if i < 0 or i >= n:
                raise IndexError("array index out of range")
            result = self._get(i)
            return result
        if isinstance(item, slice):
            start, stop, step = item.indices(n)
            size = self._itemsize
            if step == 1:
                if stop < start:
                    stop = start
                result = self._new_like(self._data[start * size:stop * size])
                return result
            positions = range(start, stop, step)
            pieces = [self._data[k * size:k * size + size] for k in positions]
            result = self._new_like(b"".join(pieces))
            return result
        raise TypeError("array indices must be integers")

    def __setitem__(self, item, value):
        self._assign(item, value, False)
        return

    def __delitem__(self, item):
        self._assign(item, None, True)
        return

    def _assign(self, item: object, value: object, delete: bool) -> None:
        """
            array_ass_subscr(): item or slice assignment and deletion.

            :param item: The index or slice.
            :param value: The new item, or an array for a slice.
            :param delete: Whether this deletes.

            :raises: IndexError, TypeError, ValueError
        """
        n = self._count()
        size = self._itemsize
        if not isinstance(item, slice) and getattr(type(item), "__index__", None) is not None:
            i = _ssize(item, IndexError)
            if i < 0:
                i = i + n
            if i < 0 or i >= n:
                raise IndexError("array assignment index out of range")
            if not delete:
                # As CPython's setitem functions: the bounds are checked
                # again after the conversion, which may have run code that
                # shrank the array.
                packed = self._item_bytes(value)
                if i >= self._count():
                    raise IndexError("array assignment index out of range")
                self._data[i * size:i * size + size] = packed
                return
            del self._data[i * size:i * size + size]
            return
        if not isinstance(item, slice):
            raise TypeError("array indices must be integers")
        start, stop, step = item.indices(n)
        if delete:
            other_data = b""
            needed = 0
        elif isinstance(value, array):
            if value._typecode != self._typecode:
                raise TypeError("bad argument type for built-in operation")
            other_data = bytes(value._data)
            needed = len(other_data) // size
        else:
            err_msg = f"can only assign array (not \"{_qualified_name(type(value))}\") to array slice"
            raise TypeError(err_msg)
        if step == 1:
            if stop < start:
                stop = start
            self._data[start * size:stop * size] = other_data
            return
        positions = list(range(start, stop, step))
        if needed == 0 and delete:
            for k in sorted(positions, reverse=True):
                del self._data[k * size:k * size + size]
            return
        if needed != len(positions):
            err_msg = f"attempt to assign array of size {needed} to extended slice of size {len(positions)}"
            raise ValueError(err_msg)
        for j in range(len(positions)):
            k = positions[j]
            self._data[k * size:k * size + size] = other_data[j * size:j * size + size]
        return

    def __iter__(self):
        it = object.__new__(arrayiterator)
        it._array = self
        it._index = 0
        return it

    def __contains__(self, value):
        for i in range(self._count()):
            if self._get(i) == value:
                return True
        return False

    def _compare(self, other: object, op: str) -> object:
        """
            array_richcompare().

            :param other: The other operand.
            :param op: One of 'lt', 'le', 'eq', 'ne', 'gt', 'ge'.

            :returns: The result, or NotImplemented.
        """
        if not isinstance(other, array):
            return NotImplemented
        n = self._count()
        m = other._count()
        if n != m and op in ("eq", "ne"):
            result = op == "ne"
            return result
        k = 0
        while k < n and k < m:
            mine = self._get(k)
            theirs = other._get(k)
            if not (mine == theirs):
                if op == "eq":
                    return False
                if op == "ne":
                    return True
                if op == "lt":
                    result = mine < theirs
                elif op == "le":
                    result = mine <= theirs
                elif op == "gt":
                    result = mine > theirs
                else:
                    result = mine >= theirs
                return result
            k = k + 1
        if op == "lt":
            result = n < m
        elif op == "le":
            result = n <= m
        elif op == "eq":
            result = True
        elif op == "ne":
            result = False
        elif op == "gt":
            result = n > m
        else:
            result = n >= m
        return result

    def __eq__(self, other):
        result = self._compare(other, "eq")
        return result

    def __ne__(self, other):
        result = self._compare(other, "ne")
        return result

    def __lt__(self, other):
        result = self._compare(other, "lt")
        return result

    def __le__(self, other):
        result = self._compare(other, "le")
        return result

    def __gt__(self, other):
        result = self._compare(other, "gt")
        return result

    def __ge__(self, other):
        result = self._compare(other, "ge")
        return result

    def __add__(self, other):
        if not isinstance(other, array):
            err_msg = f"can only append array (not \"{_qualified_name(type(other))}\") to array"
            raise TypeError(err_msg)
        if other._typecode != self._typecode:
            raise TypeError("bad argument type for built-in operation")
        result = self._new_like(bytes(self._data) + bytes(other._data))
        return result

    def __iadd__(self, other):
        if not isinstance(other, array):
            err_msg = f"can only extend array with array (not \"{_qualified_name(type(other))}\")"
            raise TypeError(err_msg)
        self._extend_array(other)
        return self

    def _repeat_count(self, n: object) -> int:
        """
            The count of a repetition, as sequence repetition takes it.

            :param n: The operand.

            :returns: The count (0 for a negative one).
            :raises: TypeError, OverflowError
        """
        if getattr(type(n), "__index__", None) is None:
            err_msg = f"can't multiply sequence by non-int of type '{_type_name(n)}'"
            raise TypeError(err_msg)
        count = _index(n)
        if count > _SSIZE_MAX:
            err_msg = f"cannot fit '{_type_name(n)}' into an index-sized integer"
            raise OverflowError(err_msg)
        if count < 0:
            count = 0
        if count > 0 and len(self._data) > _SSIZE_MAX // count:
            raise MemoryError()
        return count

    def __mul__(self, n):
        count = self._repeat_count(n)
        result = self._new_like(bytes(self._data) * count)
        return result

    def __rmul__(self, n):
        count = self._repeat_count(n)
        result = self._new_like(bytes(self._data) * count)
        return result

    def __imul__(self, n):
        count = self._repeat_count(n)
        if len(self._data) > 0 and count != 1:
            block = bytes(self._data)
            self._data[:] = block * count
        return self

    def __class_getitem__(cls, item):
        """Arrays are generic over the type of their elements"""
        alias_type = type(list[int])
        result = alias_type(cls, item)
        return result

    # ------------------------------------------------------------- methods

    def append(self, v, /):
        """Append new value v to the end of the array."""
        self._insert_item(self._count(), v)
        return None

    def buffer_info(self):
        """Return a tuple (address, length) giving the current memory address and the length in items of the buffer used to hold array's contents.

The length should be multiplied by the itemsize attribute to
calculate the buffer length in bytes."""
        result = (id(self._data), self._count())
        return result

    def byteswap(self):
        """Byteswap all items of the array.

If the items in the array are not 1, 2, 4, 8 or 16 bytes in size,
RuntimeError is raised.  Note, that for complex types the order of
components (the real part, followed by imaginary part) is preserved."""
        size = self._itemsize
        if size == 1:
            return None
        part = size // 2 if self._typecode in _COMPLEX else size
        data = self._data
        out = bytearray(len(data))
        for at in range(0, len(data), part):
            out[at:at + part] = data[at:at + part][::-1]
        data[:] = out
        return None

    def clear(self):
        """Remove all items from the array."""
        del self._data[:]
        return None

    def __copy__(self):
        """Return a copy of the array."""
        result = self._new_like(bytes(self._data))
        return result

    def __deepcopy__(self, unused, /):
        """Return a copy of the array."""
        result = self._new_like(bytes(self._data))
        return result

    def count(self, v, /):
        """Return number of occurrences of v in the array."""
        found = 0
        for i in range(self._count()):
            if self._get(i) == v:
                found = found + 1
        return found

    def _extend_array(self, other: "array") -> None:
        """
            array_do_extend() for another array.

            :param other: The array.

            :raises: TypeError
        """
        if other._typecode != self._typecode:
            raise TypeError("can only extend with array of same kind")
        data = bytes(other._data)
        self._data.extend(data)
        return

    def extend(self, bb, /):
        """Append items to the end of the array."""
        if isinstance(bb, array):
            self._extend_array(bb)
            return None
        self._extend_items(bb)
        return None

    def fromfile(self, f, n, /):
        """Read n objects from the file object f and append them to the end of the array."""
        count = _ssize(n, OverflowError)
        if count < 0:
            raise ValueError("n cannot be negative")
        nbytes = count * self._itemsize
        data = f.read(nbytes)
        if not isinstance(data, bytes):
            raise TypeError("read() didn't return bytes")
        self.frombytes(data)
        if len(data) != nbytes:
            raise EOFError("read() didn't return enough bytes")
        return None

    def fromlist(self, list, /):
        """Append items to array from list."""
        if not isinstance(list, _builtins.list):
            raise TypeError("arg must be list")
        old_size = len(self._data)
        n = len(list)
        pieces = []
        for k in range(n):
            try:
                pieces.append(self._item_bytes(list[k]))
            except BaseException:
                del self._data[old_size:]
                raise
            if n != len(list):
                raise RuntimeError("list changed size during iteration")
        self._data.extend(b"".join(pieces))
        return None

    def frombytes(self, buffer, /):
        """Appends items from the string, interpreting it as an array of machine values, as if it had been read from a file using the fromfile() method."""
        if isinstance(buffer, str):
            raise TypeError("a bytes-like object is required, not 'str'")
        if isinstance(buffer, (bytes, bytearray)):
            data = bytes(buffer)
        else:
            try:
                view = memoryview(buffer)
            except TypeError:
                err_msg = f"a bytes-like object is required, not '{_type_name(buffer)}'"
                raise TypeError(err_msg) from None
            with view:
                if view.itemsize != 1:
                    raise TypeError("a bytes-like object is required")
                data = view.tobytes()
        if len(data) % self._itemsize != 0:
            raise ValueError("bytes length not a multiple of item size")
        self._data.extend(data)
        return None

    def fromunicode(self, ustr, /):
        """Extends this array with data from the unicode string ustr.

The array must be a unicode type array; otherwise a ValueError is
raised.  Use array.frombytes(ustr.encode(...)) to append Unicode
data to an array of some other type."""
        if not isinstance(ustr, str):
            err_msg = f"fromunicode() argument must be str, not {_type_name(ustr)}"
            raise TypeError(err_msg)
        if self._typecode not in _UNICODE:
            raise ValueError("fromunicode() may only be called on unicode type arrays ('u' or 'w')")
        if len(ustr) > 0:
            codes = [ord(c) for c in ustr]
            data = _struct.pack("<" + "I" * len(codes), *codes)
            self._data.extend(data)
        return None

    def index(self, v, start=0, stop=_SSIZE_MAX, /):
        """Return index of first occurrence of v in the array.

Raise ValueError if the value is not present."""
        first = self._slice_index(start)
        last = self._slice_index(stop)
        n = self._count()
        if first < 0:
            first = first + n
            if first < 0:
                first = 0
        if last < 0:
            last = last + n
        i = first
        while i < last and i < self._count():
            if self._get(i) == v:
                return i
            i = i + 1
        raise ValueError("array.index(x): x not in array")

    def _slice_index(self, value: object) -> int:
        """
            A slice_index(accept={int}) argument, clamped to Py_ssize_t.

            :param value: The argument.

            :returns: The int.
            :raises: TypeError
        """
        if getattr(type(value), "__index__", None) is None:
            raise TypeError("slice indices must be integers or have an __index__ method")
        result = _ssize(value, None)
        return result

    def insert(self, i, v, /):
        """Insert a new item v into the array before position i."""
        where = _ssize(i, OverflowError)
        n = self._count()
        if where < 0:
            where = where + n
            if where < 0:
                where = 0
        if where > n:
            where = n
        self._insert_item(where, v)
        return None

    def pop(self, i=-1, /):
        """Return the i-th element and delete it from the array.

i defaults to -1."""
        where = _ssize(i, OverflowError)
        n = self._count()
        if n == 0:
            raise IndexError("pop from empty array")
        if where < 0:
            where = where + n
        if where < 0 or where >= n:
            raise IndexError("pop index out of range")
        value = self._get(where)
        size = self._itemsize
        del self._data[where * size:where * size + size]
        return value

    def remove(self, v, /):
        """Remove the first occurrence of v in the array."""
        for i in range(self._count()):
            if self._get(i) == v:
                size = self._itemsize
                del self._data[i * size:i * size + size]
                return None
        raise ValueError("array.remove(x): x not in array")

    def reverse(self):
        """Reverse the order of the items in the array."""
        size = self._itemsize
        data = self._data
        n = self._count()
        pieces = [data[k * size:k * size + size] for k in range(n - 1, -1, -1)]
        data[:] = b"".join(pieces)
        return None

    def tofile(self, f, /):
        """Write all items (as machine values) to the file object f."""
        data = bytes(self._data)
        block = 64 * 1024
        for at in range(0, len(data), block):
            f.write(data[at:at + block])
        return None

    def tolist(self):
        """Convert array to an ordinary list with the same items."""
        result = _unpack_all(self._typecode, bytes(self._data))
        return result

    def tobytes(self):
        """Convert the array to an array of machine values and return the bytes representation."""
        result = bytes(self._data)
        return result

    def tounicode(self):
        """Extends this array with data from the unicode string ustr.

Convert the array to a unicode string.  The array must be a unicode
type array; otherwise a ValueError is raised.  Use
array.tobytes().decode() to obtain a unicode string from an array of
some other type."""
        if self._typecode not in _UNICODE:
            raise ValueError("tounicode() may only be called on unicode type arrays ('u' or 'w')")
        items = _unpack_all(self._typecode, bytes(self._data))
        result = "".join(items)
        return result

    def __sizeof__(self):
        """Size of the array in memory, in bytes."""
        result = object.__sizeof__(self) + len(self._data)
        return result

    def __reduce_ex__(self, value, /):
        """Return state information for pickling."""
        if not isinstance(value, int):
            raise TypeError("__reduce_ex__ argument should be an integer")
        protocol = int(value)
        state = None
        if type(self) is not array:
            state = {k: v for k, v in self.__dict__.items() if k not in ("_typecode", "_itemsize", "_data")}
        mformat_code = _MFORMAT_OF[self._typecode]
        if protocol < 3:
            result = (type(self), (self._typecode, self.tolist()), state)
            return result
        result = (_array_reconstructor, (type(self), self._typecode, mformat_code, bytes(self._data)), state)
        return result

    # ------------------------------------------------------- the buffer

    def __buffer__(self, flags, /):
        view = memoryview(self._data)
        if self._typecode in _UNICODE:
            result = view.cast("w", _loup_wide=True)
            return result
        if self._typecode == "B":
            return view
        result = view.cast(self._typecode)
        return result

    def __release_buffer__(self, view, /):
        return None


ArrayType = array


class arrayiterator:
    def __new__(cls, *args, **kwargs):
        raise TypeError("cannot create 'array.arrayiterator' instances")

    def __iter__(self):
        return self

    def __next__(self):
        ao = self._array
        if ao is None:
            raise StopIteration
        if self._index < ao._count():
            value = ao._get(self._index)
            self._index = self._index + 1
            return value
        self._array = None
        raise StopIteration

    def __reduce__(self):
        """Return state information for pickling."""
        if self._array is None:
            result = (iter, ((),))
            return result
        result = (iter, (self._array,), self._index)
        return result

    def __setstate__(self, state, /):
        """Set state information for unpickling."""
        index = _ssize(state, OverflowError)
        ao = self._array
        if ao is not None:
            if index < 0:
                index = 0
            elif index > ao._count():
                index = ao._count()
            self._index = index
        return None


def _decode_items(mformat_code: int, items: bytes) -> tuple:
    """
        The items of pickled bytes in another machine format, and the
        typecode to make them with (array__array_reconstructor_impl).

        :param mformat_code: The machine format code.
        :param items: The bytes.

        :returns: (typecode or None to keep the given one, the items).
    """
    size, signed, big = _MFORMATS[mformat_code]
    order = ">" if big else "<"
    count = len(items) // size
    if mformat_code in (26, 27):
        result = (None, list(_struct.unpack(order + "e" * count, items)))
        return result
    if mformat_code in (14, 15):
        result = (None, list(_struct.unpack(order + "f" * count, items)))
        return result
    if mformat_code in (16, 17):
        result = (None, list(_struct.unpack(order + "d" * count, items)))
        return result
    if mformat_code in (22, 23, 24, 25):
        part = "f" if mformat_code in (22, 23) else "d"
        values = _struct.unpack(order + part * (2 * count), items)
        result = (None, [complex(values[k], values[k + 1]) for k in range(0, len(values), 2)])
        return result
    if mformat_code in (18, 19):
        text = items.decode("utf-16-be" if big else "utf-16-le")
        result = (None, text)
        return result
    if mformat_code in (20, 21):
        text = items.decode("utf-32-be" if big else "utf-32-le")
        result = (None, text)
        return result
    typecode = None
    for code in _INTEGER:
        code_signed = code.islower()
        if _ITEMSIZE[code] == size and code_signed == signed:
            typecode = code
    byteorder = "big" if big else "little"
    values = [int.from_bytes(items[k * size:k * size + size], byteorder, signed=signed) for k in range(count)]
    result = (typecode, values)
    return result


def _array_reconstructor(arraytype, typecode, mformat_code, items, /):
    """Internal. Used for pickling support."""
    if not isinstance(typecode, str):
        err_msg = f"_array_reconstructor() argument 2 must be str, not {_type_name(typecode)}"
        raise TypeError(err_msg)
    code = _c_long(mformat_code)
    if not isinstance(arraytype, type):
        err_msg = f"first argument must be a type object, not {_qualified_name(type(arraytype))}"
        raise TypeError(err_msg)
    if not issubclass(arraytype, array):
        err_msg = f"{_qualified_name(arraytype)} is not a subtype of array.array"
        raise TypeError(err_msg)
    if typecode not in _ITEMSIZE:
        raise ValueError("second argument must be a valid type code")
    if code < 0 or code > 27:
        raise ValueError("third argument must be a valid machine format code.")
    if not isinstance(items, bytes):
        err_msg = f"fourth argument should be bytes, not {_qualified_name(type(items))}"
        raise TypeError(err_msg)
    if code == _MFORMAT_OF[typecode]:
        result = arraytype(typecode, items)
        return result
    size = _MFORMATS[code][0]
    if len(items) % size != 0:
        raise ValueError("string length not a multiple of item size")
    new_code, converted = _decode_items(code, items)
    if new_code is not None:
        typecode = new_code
    result = arraytype(typecode, converted)
    return result


# A C function in CPython: pickles name it as array._array_reconstructor and
# its repr is a built-in function's.
_array_reconstructor = _builtin_function(_array_reconstructor, "_array_reconstructor")


def _register() -> None:
    """
        Registers array with collections.abc.MutableSequence, as the C
        module does when it loads.
    """
    from collections.abc import MutableSequence
    MutableSequence.register(array)
    return


_register()
