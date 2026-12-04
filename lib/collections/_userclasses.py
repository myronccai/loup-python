"""
    UserDict, UserList and UserString, ported from CPython 3.12's collections
    module. collections loads this module on first use of one of the names.
"""

import collections.abc as abc
from sys import maxsize as sys_maxsize

__all__ = ["UserDict", "UserList", "UserString"]


class UserDict(abc.MutableMapping):
    """
        A dict wrapper that keeps its contents in self.data, so subclasses can
        override __getitem__ and friends and every mixin method follows.
    """

    def __init__(self, dict: object = None, /, **kwargs: object):
        self.data = {}
        if dict is not None:
            self.update(dict)
        if len(kwargs) > 0:
            self.update(kwargs)

    def __len__(self) -> int:
        result = len(self.data)
        return result

    def __getitem__(self, key: object) -> object:
        if key in self.data:
            result = self.data[key]
            return result
        if hasattr(self.__class__, "__missing__"):
            result = self.__class__.__missing__(self, key)
            return result
        raise KeyError(key)

    def __setitem__(self, key: object, item: object) -> None:
        self.data[key] = item
        return

    def __delitem__(self, key: object) -> None:
        del self.data[key]
        return

    def __iter__(self):
        result = iter(self.data)
        return result

    def __contains__(self, key: object) -> bool:
        result = key in self.data
        return result

    def get(self, key: object, default: object = None) -> object:
        if key in self:
            result = self[key]
            return result
        return default

    def __repr__(self) -> str:
        result = repr(self.data)
        return result

    def __or__(self, other: object) -> object:
        if isinstance(other, UserDict):
            result = self.__class__(self.data | other.data)
            return result
        if isinstance(other, dict):
            result = self.__class__(self.data | other)
            return result
        return NotImplemented

    def __ror__(self, other: object) -> object:
        if isinstance(other, UserDict):
            result = self.__class__(other.data | self.data)
            return result
        if isinstance(other, dict):
            result = self.__class__(other | self.data)
            return result
        return NotImplemented

    def __ior__(self, other: object) -> "UserDict":
        if isinstance(other, UserDict):
            self.data |= other.data
        else:
            self.data |= other
        return self

    def __copy__(self) -> "UserDict":
        inst = self.__class__.__new__(self.__class__)
        inst.__dict__.update(self.__dict__)
        inst.__dict__["data"] = self.__dict__["data"].copy()
        return inst

    def copy(self) -> "UserDict":
        if self.__class__ is UserDict:
            result = UserDict(self.data.copy())
            return result
        import copy
        data = self.data
        try:
            self.data = {}
            c = copy.copy(self)
        finally:
            self.data = data
        c.update(self)
        return c

    @classmethod
    def fromkeys(cls, iterable: object, value: object = None) -> "UserDict":
        d = cls()
        for key in iterable:
            d[key] = value
        return d


class UserList(abc.MutableSequence):
    """
        A list wrapper that keeps its contents in self.data.
    """

    def __init__(self, initlist: object = None):
        self.data = []
        if initlist is not None:
            if type(initlist) == type(self.data):
                self.data[:] = initlist
            elif isinstance(initlist, UserList):
                self.data[:] = initlist.data[:]
            else:
                self.data = list(initlist)

    def __repr__(self) -> str:
        result = repr(self.data)
        return result

    def __cast(self, other: object) -> object:
        result = other.data if isinstance(other, UserList) else other
        return result

    def __lt__(self, other: object) -> bool:
        result = self.data < self.__cast(other)
        return result

    def __le__(self, other: object) -> bool:
        result = self.data <= self.__cast(other)
        return result

    def __eq__(self, other: object) -> bool:
        result = self.data == self.__cast(other)
        return result

    def __gt__(self, other: object) -> bool:
        result = self.data > self.__cast(other)
        return result

    def __ge__(self, other: object) -> bool:
        result = self.data >= self.__cast(other)
        return result

    def __contains__(self, item: object) -> bool:
        result = item in self.data
        return result

    def __len__(self) -> int:
        result = len(self.data)
        return result

    def __getitem__(self, i: object) -> object:
        if isinstance(i, slice):
            result = self.__class__(self.data[i])
            return result
        result = self.data[i]
        return result

    def __setitem__(self, i: object, item: object) -> None:
        self.data[i] = item
        return

    def __delitem__(self, i: object) -> None:
        del self.data[i]
        return

    def __add__(self, other: object) -> "UserList":
        if isinstance(other, UserList):
            result = self.__class__(self.data + other.data)
            return result
        if isinstance(other, type(self.data)):
            result = self.__class__(self.data + other)
            return result
        result = self.__class__(self.data + list(other))
        return result

    def __radd__(self, other: object) -> "UserList":
        if isinstance(other, UserList):
            result = self.__class__(other.data + self.data)
            return result
        if isinstance(other, type(self.data)):
            result = self.__class__(other + self.data)
            return result
        result = self.__class__(list(other) + self.data)
        return result

    def __iadd__(self, other: object) -> "UserList":
        if isinstance(other, UserList):
            self.data += other.data
        elif isinstance(other, type(self.data)):
            self.data += other
        else:
            self.data += list(other)
        return self

    def __mul__(self, n: int) -> "UserList":
        result = self.__class__(self.data * n)
        return result

    __rmul__ = __mul__

    def __imul__(self, n: int) -> "UserList":
        self.data *= n
        return self

    def __copy__(self) -> "UserList":
        inst = self.__class__.__new__(self.__class__)
        inst.__dict__.update(self.__dict__)
        inst.__dict__["data"] = self.__dict__["data"][:]
        return inst

    def append(self, item: object) -> None:
        self.data.append(item)
        return

    def insert(self, i: int, item: object) -> None:
        self.data.insert(i, item)
        return

    def pop(self, i: int = -1) -> object:
        result = self.data.pop(i)
        return result

    def remove(self, item: object) -> None:
        self.data.remove(item)
        return

    def clear(self) -> None:
        self.data.clear()
        return

    def copy(self) -> "UserList":
        result = self.__class__(self)
        return result

    def count(self, item: object) -> int:
        result = self.data.count(item)
        return result

    def index(self, item: object, *args: object) -> int:
        result = self.data.index(item, *args)
        return result

    def reverse(self) -> None:
        self.data.reverse()
        return

    def sort(self, /, *args: object, **kwds: object) -> None:
        self.data.sort(*args, **kwds)
        return

    def extend(self, other: object) -> None:
        if isinstance(other, UserList):
            self.data.extend(other.data)
        else:
            self.data.extend(other)
        return


class UserString(abc.Sequence):
    """
        A str wrapper that keeps its value in self.data. Methods returning
        strings return instances of the (sub)class.
    """

    def __init__(self, seq: object):
        if isinstance(seq, str):
            self.data = seq
        elif isinstance(seq, UserString):
            self.data = seq.data[:]
        else:
            self.data = str(seq)

    def __str__(self) -> str:
        result = str(self.data)
        return result

    def __repr__(self) -> str:
        result = repr(self.data)
        return result

    def __int__(self) -> int:
        result = int(self.data)
        return result

    def __float__(self) -> float:
        result = float(self.data)
        return result

    def __complex__(self) -> complex:
        result = complex(self.data)
        return result

    def __hash__(self) -> int:
        result = hash(self.data)
        return result

    def __getnewargs__(self) -> tuple:
        result = (self.data[:],)
        return result

    def __eq__(self, string: object) -> bool:
        if isinstance(string, UserString):
            result = self.data == string.data
            return result
        result = self.data == string
        return result

    def __lt__(self, string: object) -> bool:
        if isinstance(string, UserString):
            result = self.data < string.data
            return result
        result = self.data < string
        return result

    def __le__(self, string: object) -> bool:
        if isinstance(string, UserString):
            result = self.data <= string.data
            return result
        result = self.data <= string
        return result

    def __gt__(self, string: object) -> bool:
        if isinstance(string, UserString):
            result = self.data > string.data
            return result
        result = self.data > string
        return result

    def __ge__(self, string: object) -> bool:
        if isinstance(string, UserString):
            result = self.data >= string.data
            return result
        result = self.data >= string
        return result

    def __contains__(self, char: object) -> bool:
        if isinstance(char, UserString):
            char = char.data
        result = char in self.data
        return result

    def __len__(self) -> int:
        result = len(self.data)
        return result

    def __getitem__(self, index: object) -> "UserString":
        result = self.__class__(self.data[index])
        return result

    def __add__(self, other: object) -> "UserString":
        if isinstance(other, UserString):
            result = self.__class__(self.data + other.data)
            return result
        if isinstance(other, str):
            result = self.__class__(self.data + other)
            return result
        result = self.__class__(self.data + str(other))
        return result

    def __radd__(self, other: object) -> "UserString":
        if isinstance(other, str):
            result = self.__class__(other + self.data)
            return result
        result = self.__class__(str(other) + self.data)
        return result

    def __mul__(self, n: int) -> "UserString":
        result = self.__class__(self.data * n)
        return result

    __rmul__ = __mul__

    def __mod__(self, args: object) -> "UserString":
        result = self.__class__(self.data % args)
        return result

    def __rmod__(self, template: object) -> "UserString":
        result = self.__class__(str(template) % self)
        return result

    def capitalize(self) -> "UserString":
        result = self.__class__(self.data.capitalize())
        return result

    def casefold(self) -> "UserString":
        result = self.__class__(self.data.casefold())
        return result

    def center(self, width: int, *args: object) -> "UserString":
        result = self.__class__(self.data.center(width, *args))
        return result

    def count(self, sub: object, start: int = 0, end: int = sys_maxsize) -> int:
        if isinstance(sub, UserString):
            sub = sub.data
        result = self.data.count(sub, start, end)
        return result

    def removeprefix(self, prefix: object, /) -> "UserString":
        if isinstance(prefix, UserString):
            prefix = prefix.data
        result = self.__class__(self.data.removeprefix(prefix))
        return result

    def removesuffix(self, suffix: object, /) -> "UserString":
        if isinstance(suffix, UserString):
            suffix = suffix.data
        result = self.__class__(self.data.removesuffix(suffix))
        return result

    def encode(self, encoding: str = "utf-8", errors: str = "strict") -> bytes:
        if encoding is None:
            encoding = "utf-8"
        if errors is None:
            errors = "strict"
        result = self.data.encode(encoding, errors)
        return result

    def endswith(self, suffix: object, start: int = 0, end: int = sys_maxsize) -> bool:
        result = self.data.endswith(suffix, start, end)
        return result

    def expandtabs(self, tabsize: int = 8) -> "UserString":
        result = self.__class__(self.data.expandtabs(tabsize))
        return result

    def find(self, sub: object, start: int = 0, end: int = sys_maxsize) -> int:
        if isinstance(sub, UserString):
            sub = sub.data
        result = self.data.find(sub, start, end)
        return result

    def format(self, /, *args: object, **kwds: object) -> str:
        result = self.data.format(*args, **kwds)
        return result

    def format_map(self, mapping: object) -> str:
        result = self.data.format_map(mapping)
        return result

    def index(self, sub: object, start: int = 0, end: int = sys_maxsize) -> int:
        result = self.data.index(sub, start, end)
        return result

    def isalpha(self) -> bool:
        result = self.data.isalpha()
        return result

    def isalnum(self) -> bool:
        result = self.data.isalnum()
        return result

    def isascii(self) -> bool:
        result = self.data.isascii()
        return result

    def isdecimal(self) -> bool:
        result = self.data.isdecimal()
        return result

    def isdigit(self) -> bool:
        result = self.data.isdigit()
        return result

    def isidentifier(self) -> bool:
        result = self.data.isidentifier()
        return result

    def islower(self) -> bool:
        result = self.data.islower()
        return result

    def isnumeric(self) -> bool:
        result = self.data.isnumeric()
        return result

    def isprintable(self) -> bool:
        result = self.data.isprintable()
        return result

    def isspace(self) -> bool:
        result = self.data.isspace()
        return result

    def istitle(self) -> bool:
        result = self.data.istitle()
        return result

    def isupper(self) -> bool:
        result = self.data.isupper()
        return result

    def join(self, seq: object) -> str:
        result = self.data.join(seq)
        return result

    def ljust(self, width: int, *args: object) -> "UserString":
        result = self.__class__(self.data.ljust(width, *args))
        return result

    def lower(self) -> "UserString":
        result = self.__class__(self.data.lower())
        return result

    def lstrip(self, chars: object = None) -> "UserString":
        result = self.__class__(self.data.lstrip(chars))
        return result

    maketrans = str.maketrans

    def partition(self, sep: str) -> tuple:
        result = self.data.partition(sep)
        return result

    def replace(self, old: object, new: object, maxsplit: int = -1) -> "UserString":
        if isinstance(old, UserString):
            old = old.data
        if isinstance(new, UserString):
            new = new.data
        result = self.__class__(self.data.replace(old, new, maxsplit))
        return result

    def rfind(self, sub: object, start: int = 0, end: int = sys_maxsize) -> int:
        if isinstance(sub, UserString):
            sub = sub.data
        result = self.data.rfind(sub, start, end)
        return result

    def rindex(self, sub: object, start: int = 0, end: int = sys_maxsize) -> int:
        result = self.data.rindex(sub, start, end)
        return result

    def rjust(self, width: int, *args: object) -> "UserString":
        result = self.__class__(self.data.rjust(width, *args))
        return result

    def rpartition(self, sep: str) -> tuple:
        result = self.data.rpartition(sep)
        return result

    def rstrip(self, chars: object = None) -> "UserString":
        result = self.__class__(self.data.rstrip(chars))
        return result

    def split(self, sep: object = None, maxsplit: int = -1) -> list:
        result = self.data.split(sep, maxsplit)
        return result

    def rsplit(self, sep: object = None, maxsplit: int = -1) -> list:
        result = self.data.rsplit(sep, maxsplit)
        return result

    def splitlines(self, keepends: bool = False) -> list:
        result = self.data.splitlines(keepends)
        return result

    def startswith(self, prefix: object, start: int = 0, end: int = sys_maxsize) -> bool:
        result = self.data.startswith(prefix, start, end)
        return result

    def strip(self, chars: object = None) -> "UserString":
        result = self.__class__(self.data.strip(chars))
        return result

    def swapcase(self) -> "UserString":
        result = self.__class__(self.data.swapcase())
        return result

    def title(self) -> "UserString":
        result = self.__class__(self.data.title())
        return result

    def translate(self, *args: object) -> "UserString":
        result = self.__class__(self.data.translate(*args))
        return result

    def upper(self) -> "UserString":
        result = self.__class__(self.data.upper())
        return result

    def zfill(self, width: int) -> "UserString":
        result = self.__class__(self.data.zfill(width))
        return result


for _public_class in (UserDict, UserList, UserString):
    _public_class.__module__ = "collections"
