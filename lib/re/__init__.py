"""
    Regular expressions, following CPython 3.15's re module. Matching is done
    by loup-python's own engine (src/regex.loup) through the native _regex
    module (see _sre for bytes patterns).
"""

import sys

__all__ = ["prefixmatch", "match", "fullmatch", "search", "sub", "subn", "split", "findall",
           "finditer", "compile", "purge", "escape", "error", "PatternError", "Pattern", "Match",
           "A", "I", "L", "M", "S", "X", "U", "ASCII", "IGNORECASE", "LOCALE",
           "MULTILINE", "DOTALL", "VERBOSE", "UNICODE", "NOFLAG", "RegexFlag"]

_FLAG_NAMES = [(256, "ASCII"), (2, "IGNORECASE"), (4, "LOCALE"), (8, "MULTILINE"),
               (16, "DOTALL"), (32, "UNICODE"), (64, "VERBOSE"), (128, "DEBUG"), (1, "TEMPLATE")]


class RegexFlag(int):
    """
        Flag values; combine with |.
    """

    def __repr__(self) -> str:
        value = int(self)
        if value == 0:
            return "re.NOFLAG"
        names = []
        rest = value
        for bit, flag_name in _FLAG_NAMES:
            if value & bit == bit:
                names.append(f"re.{flag_name}")
                rest = rest & ~bit
        if rest != 0:
            names.append(hex(rest))
        text = "|".join(names)
        return text

    __str__ = __repr__

    def __or__(self, other: object) -> "RegexFlag":
        if not isinstance(other, int):
            return NotImplemented
        result = RegexFlag(int(self) | int(other))
        return result

    __ror__ = __or__

    def __and__(self, other: object) -> "RegexFlag":
        if not isinstance(other, int):
            return NotImplemented
        result = RegexFlag(int(self) & int(other))
        return result

    __rand__ = __and__

    def __xor__(self, other: object) -> "RegexFlag":
        if not isinstance(other, int):
            return NotImplemented
        result = RegexFlag(int(self) ^ int(other))
        return result

    def __invert__(self) -> "RegexFlag":
        result = RegexFlag(~int(self) & 0x1FF)
        return result


NOFLAG = RegexFlag(0)
TEMPLATE = T = RegexFlag(1)
IGNORECASE = I = RegexFlag(2)
LOCALE = L = RegexFlag(4)
MULTILINE = M = RegexFlag(8)
DOTALL = S = RegexFlag(16)
UNICODE = U = RegexFlag(32)
VERBOSE = X = RegexFlag(64)
DEBUG = RegexFlag(128)
ASCII = A = RegexFlag(256)


from _sre import error, Pattern, Match


PatternError = error
_MAXSIZE = sys.maxsize


_cache = {}
_MAXCACHE = 512


def compile(pattern: object, flags: int = 0) -> Pattern:
    """
        Compiles a pattern into a Pattern object (cached).

        :raises: error
    """
    if isinstance(pattern, Pattern):
        if flags != 0:
            raise ValueError("cannot process flags argument with a compiled pattern")
        return pattern
    key = (type(pattern), pattern, int(flags))
    cached = _cache.get(key)
    if cached is not None:
        return cached
    compiled = Pattern(pattern, flags)
    if len(_cache) >= _MAXCACHE:
        _cache.clear()
    _cache[key] = compiled
    return compiled


def purge() -> None:
    """
        Clears the pattern cache.
    """
    _cache.clear()
    return


def search(pattern: object, string: str, flags: int = 0) -> object:
    result = compile(pattern, flags).search(string)
    return result


def prefixmatch(pattern: object, string: str, flags: int = 0) -> object:
    result = compile(pattern, flags).prefixmatch(string)
    return result


def match(pattern: object, string: str, flags: int = 0) -> object:
    result = compile(pattern, flags).match(string)
    return result


def fullmatch(pattern: object, string: str, flags: int = 0) -> object:
    result = compile(pattern, flags).fullmatch(string)
    return result


def split(pattern: object, string: str, maxsplit: int = 0, flags: int = 0) -> list:
    result = compile(pattern, flags).split(string, maxsplit)
    return result


def findall(pattern: object, string: str, flags: int = 0) -> list:
    result = compile(pattern, flags).findall(string)
    return result


def finditer(pattern: object, string: str, flags: int = 0) -> object:
    result = compile(pattern, flags).finditer(string)
    return result


def sub(pattern: object, repl: object, string: str, count: int = 0, flags: int = 0) -> str:
    result = compile(pattern, flags).sub(repl, string, count)
    return result


def subn(pattern: object, repl: object, string: str, count: int = 0, flags: int = 0) -> tuple:
    result = compile(pattern, flags).subn(repl, string, count)
    return result


_SPECIAL = frozenset("()[]{}?*+-|^$\\.&~# \t\n\r\v\f")


def escape(pattern: str) -> str:
    """
        Escapes the characters that are special in patterns.
    """
    if isinstance(pattern, str):
        out = ["\\" + ch if ch in _SPECIAL else ch for ch in pattern]
        result = "".join(out)
        return result
    text = str(pattern, "latin-1")
    out = ["\\" + ch if ch in _SPECIAL else ch for ch in text]
    result = "".join(out).encode("latin-1")
    return result


def template(pattern: object, flags: int = 0) -> Pattern:
    result = compile(pattern, flags | TEMPLATE)
    return result
