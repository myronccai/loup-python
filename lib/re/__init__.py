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


class _ZeroSentinel(int):
    pass


_zero_sentinel = _ZeroSentinel()


def _legacy_args(fname: str, name: str, value: object, flags: object, args: tuple,
                 most: int) -> tuple:
    """
        CPython's handling of sub(), subn() and split() arguments passed by
        position after the string (deprecated): the count or maxsplit and
        the flags.

        :param fname: The function's name.
        :param name: The name of its count argument.
        :param value: The count passed by keyword, or _zero_sentinel.
        :param flags: The flags passed by keyword, or _zero_sentinel.
        :param args: The extra positional arguments.
        :param most: The most positional arguments the function takes.

        :returns: (count, flags).
        :raises: TypeError
    """
    if value is not _zero_sentinel:
        raise TypeError(f"{fname}() got multiple values for argument '{name}'")
    value, *rest = args
    if len(rest) > 0:
        if flags is not _zero_sentinel:
            raise TypeError(f"{fname}() got multiple values for argument 'flags'")
        flags, *rest = rest
        if len(rest) > 0:
            raise TypeError("%s() takes from %d to %d positional arguments but %d were given"
                            % (fname, most - 2, most, most + len(rest)))
    import warnings
    warnings.warn(f"'{name}' is passed as positional argument", DeprecationWarning, stacklevel=3)
    result = (value, flags)
    return result


def split(pattern: object, string: str, *args: object, maxsplit: int = _zero_sentinel,
          flags: int = _zero_sentinel) -> list:
    if len(args) > 0:
        maxsplit, flags = _legacy_args("split", "maxsplit", maxsplit, flags, args, 4)
    result = compile(pattern, flags).split(string, maxsplit)
    return result


def findall(pattern: object, string: str, flags: int = 0) -> list:
    result = compile(pattern, flags).findall(string)
    return result


def finditer(pattern: object, string: str, flags: int = 0) -> object:
    result = compile(pattern, flags).finditer(string)
    return result


def sub(pattern: object, repl: object, string: str, *args: object, count: int = _zero_sentinel,
        flags: int = _zero_sentinel) -> str:
    if len(args) > 0:
        count, flags = _legacy_args("sub", "count", count, flags, args, 5)
    result = compile(pattern, flags).sub(repl, string, count)
    return result


def subn(pattern: object, repl: object, string: str, *args: object, count: int = _zero_sentinel,
         flags: int = _zero_sentinel) -> tuple:
    if len(args) > 0:
        count, flags = _legacy_args("subn", "count", count, flags, args, 5)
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


_compile = compile


class Scanner:
    """
        CPython's experimental lexical scanner: each (phrase, action) of the
        lexicon is tried in order at the current position; scan() returns
        the actions' results and the text left unmatched. The phrases are
        joined into one pattern, one group each.
    """

    def __init__(self, lexicon: list, flags: int = 0) -> None:
        self.lexicon = lexicon
        parts = []
        for phrase, action in lexicon:
            if compile(phrase, flags).groups != 0:
                raise ValueError("Cannot use capturing groups in re.Scanner")
            parts.append("(" + phrase + ")")
        if len(parts) > 0 and isinstance(parts[0], bytes):
            joined = b"|".join(parts)
        else:
            joined = "|".join(parts)
        self.scanner = compile(joined, flags)
        self.match = None
        return

    def scan(self, string: str) -> tuple:
        result = []
        _match = self.scanner.scanner(string).prefixmatch
        i = 0
        while True:
            m = _match()
            if m is None:
                break
            j = m.end()
            if i == j:
                break
            action = self.lexicon[m.lastindex - 1][1]
            if callable(action):
                self.match = m
                action = action(self, m.group())
            if action is not None:
                result.append(action)
            i = j
        scanned = (result, string[i:])
        return scanned


def __getattr__(name: str) -> object:
    if name == "__version__":
        from warnings import _deprecated
        _deprecated("__version__", remove=(3, 20))
        return "2.2.1"
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
