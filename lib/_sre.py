"""
    loup-python's version of CPython's C module _sre, the regular-expression
    engine under the re module. Matching is done by loup-python's own engine
    (src/regex.loup, through the native _regex module), which compiles the
    pattern text itself: compile() ignores the SRE code CPython's
    re._compiler produced. Both loup-python's re and CPython's run on it.

    The engine works on text. A bytes pattern, and the bytes-like strings
    it is used on, are given to it as latin-1 text (one character per byte)
    with ASCII matching rules, as CPython uses for bytes; the results are
    bytes again.
"""

import _regex
import sys

MAGIC = 20230612
CODESIZE = 4
MAXREPEAT = 4294967295
MAXGROUPS = 1073741823
copyright = "loup-python's _sre, over its own regular-expression engine"
_MAXSIZE = sys.maxsize

_FLAG_NAMES = [(256, "ASCII"), (2, "IGNORECASE"), (4, "LOCALE"), (8, "MULTILINE"),
               (16, "DOTALL"), (32, "UNICODE"), (64, "VERBOSE"), (128, "DEBUG"), (1, "TEMPLATE")]


def getcodesize() -> int:
    """
        The size of an SRE code word.

        :returns: 4.
    """
    return CODESIZE


def ascii_iscased(ch: int) -> bool:
    """
        True for an ASCII letter.

        :param ch: A code point.

        :returns: Whether it has case.
    """
    result = ch < 128 and chr(ch).isalpha()
    return result


def unicode_iscased(ch: int) -> bool:
    """
        True for a character whose lower or upper case differs from it.

        :param ch: A code point.

        :returns: Whether it has case.
    """
    c = chr(ch)
    result = c != c.lower() or c != c.upper()
    return result


def ascii_tolower(ch: int) -> int:
    """
        The lower case of an ASCII letter (other code points unchanged).

        :param ch: A code point.

        :returns: The code point.
    """
    if ch < 128:
        result = ord(chr(ch).lower())
        return result
    return ch


def unicode_tolower(ch: int) -> int:
    """
        The lower case of a character, when it is a single character.

        :param ch: A code point.

        :returns: The code point.
    """
    lower = chr(ch).lower()
    if len(lower) == 1:
        result = ord(lower)
        return result
    return ch


def _flags_repr(flags: int) -> str:
    """
        Flags as Pattern.__repr__ shows them: re.IGNORECASE|re.MULTILINE.

        :param flags: The flag bits.

        :returns: The text.
    """
    names = []
    rest = flags
    for bit, flag_name in _FLAG_NAMES:
        if flags & bit == bit:
            names.append(f"re.{flag_name}")
            rest = rest & ~bit
    if rest != 0:
        names.append(hex(rest))
    text = "|".join(names)
    return text


class PatternError(Exception):
    """
        Raised for invalid regular expressions (re.error before 3.13).
    """

    def __init__(self, msg: str, pattern: object = None, pos: object = None):
        self.msg = msg
        self.pattern = pattern
        self.pos = pos
        self.lineno = None
        self.colno = None
        if pattern is not None and pos is not None:
            newline = "\n" if isinstance(pattern, str) else b"\n"
            self.lineno = pattern.count(newline, 0, pos) + 1
            self.colno = pos - pattern.rfind(newline, 0, pos)
            if newline in pattern:
                msg = f"{msg} at position {pos} (line {self.lineno}, column {self.colno})"
            else:
                msg = f"{msg} at position {pos}"
        super().__init__(msg)


PatternError.__module__ = "re"
error = PatternError


def _error_class() -> type:
    """
        The error class of the re module in use (CPython's or loup-python's),
        so its callers can catch what this module raises.

        :returns: The class.
    """
    re_mod = sys.modules.get("re")
    cls = getattr(re_mod, "error", None)
    if isinstance(cls, type) and issubclass(cls, Exception):
        return cls
    return error


class Match:
    """
        The result of a successful match.
    """

    def __init_subclass__(cls, **kwargs: object) -> None:
        # CPython's re.Match is a final C type.
        raise TypeError("type 're.Match' is not an acceptable base type")

    def __init__(self, pattern: "Pattern", string: str, pos: int, endpos: int, spans: tuple,
                 subject: object = None):
        self.re = pattern
        self.string = string
        self.pos = pos
        self.endpos = endpos
        self._spans = spans
        # What groups are sliced from: the string, or the bytes of a
        # bytes-like one.
        self._subject = string if subject is None else subject

    def _index(self, group: object) -> int:
        if isinstance(group, int) and not isinstance(group, bool):
            # (An int subclass is read as its int value, with none of its
            # own methods called, as CPython reads it.)
            number = int.__pos__(group)
            if 0 <= number <= self.re.groups:
                return number
            raise IndexError("no such group")
        if isinstance(group, str):
            index = self.re.groupindex.get(group)
            if index is None:
                raise IndexError("no such group")
            return index
        if hasattr(group, "__index__"):
            result = self._index(group=group.__index__())
            return result
        # (Any other key is looked up as CPython looks it up: an
        # unhashable one raises the dict's TypeError.)
        index = self.re.groupindex.get(group)
        if index is None:
            raise IndexError("no such group")
        return index

    def _group(self, index: int, default: object = None) -> object:
        start = self._spans[2 * index]
        end = self._spans[2 * index + 1]
        if start < 0 or end < 0:
            return default
        result = self._subject[start:end]
        return result

    def group(self, *groups: object) -> object:
        """
            One or more subgroups of the match (group 0 by default).
        """
        # (Group 0 and an int group in range are read here: a call of
        # _index and of _group cost more than the rest.)
        count = len(groups)
        if count == 0:
            spans = self._spans
            start = spans[0]
            end = spans[1]
            result = self._subject[start:end]
            return result
        if count == 1:
            group = groups[0]
            if type(group) is int and 0 <= group <= self.re.groups:
                spans = self._spans
                start = spans[2 * group]
                end = spans[2 * group + 1]
                if start < 0 or end < 0:
                    return None
                result = self._subject[start:end]
                return result
            index = self._index(group=group)
            result = self._group(index=index)
            return result
        result = tuple(self._group(index=self._index(group=g)) for g in groups)
        return result

    def __getitem__(self, group: object) -> object:
        # (An int group in range is read here, as in group().)
        if type(group) is int and 0 <= group <= self.re.groups:
            spans = self._spans
            start = spans[2 * group]
            end = spans[2 * group + 1]
            if start < 0 or end < 0:
                return None
            result = self._subject[start:end]
            return result
        index = self._index(group=group)
        result = self._group(index=index)
        return result

    def groups(self, default: object = None) -> tuple:
        """
            All subgroups, with default for groups that did not participate.
        """
        result = tuple(self._group(index=k, default=default) for k in range(1, self.re.groups + 1))
        return result

    def groupdict(self, default: object = None) -> dict:
        """
            Named subgroups as a dict.
        """
        result = {name: self._group(index=index, default=default) for name, index in self.re.groupindex.items()}
        return result

    def start(self, group: object = 0) -> int:
        # (An int group in range needs no call of _index.)
        if type(group) is int and 0 <= group <= self.re.groups:
            index = group
        else:
            index = self._index(group=group)
        result = self._spans[2 * index]
        return result

    def end(self, group: object = 0) -> int:
        if type(group) is int and 0 <= group <= self.re.groups:
            index = group
        else:
            index = self._index(group=group)
        result = self._spans[2 * index + 1]
        return result

    def span(self, group: object = 0) -> tuple:
        if type(group) is int and 0 <= group <= self.re.groups:
            index = group
        else:
            index = self._index(group=group)
        spans = self._spans
        start = spans[2 * index]
        end = spans[2 * index + 1]
        result = (start, end)
        return result

    @property
    def regs(self) -> tuple:
        result = tuple((self._spans[2 * k], self._spans[2 * k + 1]) for k in range(self.re.groups + 1))
        return result

    @property
    def lastindex(self) -> object:
        last = self._spans[-1]
        if last < 1:
            return None
        return last

    @property
    def lastgroup(self) -> object:
        index = self.lastindex
        if index is None:
            return None
        for name, value in self.re.groupindex.items():
            if value == index:
                return name
        return None

    def expand(self, template: str) -> str:
        """
            The template with backslash escapes and group references replaced.
        """
        if self.re._bytes:
            text = _template_text(template=template)
            parts = _parse_template(template=text, pattern=self.re)
        else:
            parts = _parse_template(template=template, pattern=self.re)
        result = _expand(parts=parts, match=self)
        return result

    def __bool__(self) -> bool:
        return True

    def __repr__(self) -> str:
        text = f"<re.Match object; span={self.span()!r}, match={self.group()!r}>"
        return text

    def __copy__(self) -> "Match":
        return self

    def __deepcopy__(self, memo: object) -> "Match":
        return self


def _parse_template(template: str, pattern: "Pattern") -> list:
    """
        Splits a replacement template into literal strings and group indexes.

        :raises: error
    """
    if type(template) is str and "\\" not in template:
        # (No escape and no group reference: the template is one literal.
        # The literal must be an exact str, as the parts joined below are.)
        parts = [template]
        return parts
    parts = []
    literal = []
    i = 0
    n = len(template)
    escapes = {"n": "\n", "t": "\t", "r": "\r", "f": "\f", "v": "\v", "a": "\a", "b": "\b", "\\": "\\"}
    while i < n:
        ch = template[i]
        if ch != "\\":
            literal.append(ch)
            i += 1
            continue
        if i + 1 >= n:
            raise _error_class()("bad escape (end of pattern)", template, i)
        nxt = template[i + 1]
        if nxt == "g":
            if i + 2 >= n or template[i + 2] != "<":
                raise _error_class()("missing <", template, i + 2)
            close = template.find(">", i + 3)
            if close < 0:
                raise _error_class()("missing >, unterminated name", template, i + 3)
            name = template[i + 3:close]
            if name == "":
                raise _error_class()("missing group name", template, i + 3)
            if name.isdigit():
                index = int(name)
                if index > pattern.groups:
                    err_msg = f"invalid group reference {index}"
                    raise _error_class()(err_msg, template, i + 3)
            else:
                if not name.isidentifier():
                    err_msg = f"bad character in group name {name!r}"
                    raise _error_class()(err_msg, template, i + 3)
                if name not in pattern.groupindex:
                    err_msg = f"unknown group name {name!r}"
                    raise IndexError(err_msg)
                index = pattern.groupindex[name]
            parts.append("".join(literal))
            literal = []
            parts.append(index)
            i = close + 1
            continue
        if nxt == "0":
            value = 0
            j = i + 2
            while j < n and j < i + 4 and template[j] in "01234567":
                value = value * 8 + int(template[j])
                j += 1
            literal.append(chr(value))
            i = j
            continue
        if nxt.isdigit():
            j = i + 2
            if j < n and template[j].isdigit():
                if nxt in "01234567" and template[j] in "01234567" and j + 1 < n and template[j + 1] in "01234567":
                    value = int(template[i + 1:j + 2], 8)
                    if value > 0o377:
                        err_msg = f"octal escape value \\{template[i + 1:j + 2]} outside of range 0-0o377"
                        raise _error_class()(err_msg, template, i)
                    literal.append(chr(value))
                    i = j + 2
                    continue
                j += 1
            index = int(template[i + 1:j])
            if index > pattern.groups:
                err_msg = f"invalid group reference {index}"
                raise _error_class()(err_msg, template, i + 1)
            parts.append("".join(literal))
            literal = []
            parts.append(index)
            i = j
            continue
        if nxt in escapes:
            literal.append(escapes[nxt])
            i += 2
            continue
        if nxt.isascii() and nxt.isalpha():
            err_msg = f"bad escape \\{nxt}"
            raise _error_class()(err_msg, template, i)
        literal.append("\\" + nxt)
        i += 2
    parts.append("".join(literal))
    return parts


def _expand(parts: list, match: Match) -> str:
    is_bytes = match.re._bytes
    empty = b"" if is_bytes else ""
    out = []
    for part in parts:
        if isinstance(part, str):
            out.append(part.encode("latin-1") if is_bytes else part)
        else:
            value = match._group(index=part, default=empty)
            out.append(value)
    result = empty.join(out)
    return result


def _template_text(template: object) -> str:
    """
        A replacement template for a bytes pattern, as the latin-1 text the
        template parser reads.

        :param template: The template.

        :returns: The text.
        :raises: TypeError
    """
    if isinstance(template, str):
        err_msg = "sequence item 0: expected a bytes-like object, str found"
        raise TypeError(err_msg)
    if not _is_bytes_like(value=template):
        err_msg = f"decoding to str: need a bytes-like object, {type(template).__name__} found"
        raise TypeError(err_msg)
    result = bytes(template).decode("latin-1")
    return result


def _is_bytes_like(value: object) -> bool:
    """
        Whether a replacement template is bytes-like (CPython's template
        tokenizer decodes it with str(value, "latin1")).

        :param value: The template.

        :returns: True for bytes, bytearray, memoryview and other objects
            with the buffer protocol.
    """
    if isinstance(value, (bytes, bytearray, memoryview)):
        return True
    result = hasattr(type(value), "__buffer__")
    return result


def _bytes_flags(flags: int) -> int:
    """
        The flags of a bytes pattern, checked as CPython's re does.

        :param flags: The flags given.

        :returns: The flags.
        :raises: ValueError
    """
    if flags & 32:
        raise ValueError("cannot use UNICODE flag with a bytes pattern")
    if flags & 4 and flags & 256:
        raise ValueError("ASCII and LOCALE flags are incompatible")
    return flags


def _ssize(value: object) -> int:
    """
        A Py_ssize_t argument (pos, endpos) as CPython converts it: an
        int, or what its type's __index__ gives.

        :param value: The argument.

        :returns: The int.
        :raises: TypeError if it is no int and has no __index__, or its
            __index__ gives no int.
    """
    if type(value) is int:
        return value
    index = getattr(type(value), "__index__", None)
    if index is None:
        err_msg = f"'{type(value).__name__}' object cannot be interpreted as an integer"
        raise TypeError(err_msg)
    result = index(value)
    if not isinstance(result, int):
        err_msg = f"__index__ returned non-int (type {type(result).__name__})"
        raise TypeError(err_msg)
    return result


class Pattern:
    """
        A compiled regular expression.
    """

    def __init_subclass__(cls, **kwargs: object) -> None:
        # CPython's re.Pattern is a final C type.
        raise TypeError("type 're.Pattern' is not an acceptable base type")

    def __init__(self, pattern: str, flags: int):
        flags = int(flags)
        if isinstance(pattern, str):
            self._bytes = False
            text = pattern
            engine_flags = flags
        elif isinstance(pattern, bytes):
            self._bytes = True
            text = pattern.decode("latin-1")
            # Bytes match by ASCII rules, which LOCALE gets too; the engine's
            # bit 2**30 marks a bytes pattern, in which \N{...} is no escape.
            engine_flags = (_bytes_flags(flags=flags) & ~4) | 256 | (1 << 30)
        else:
            err_msg = "first argument must be string or compiled pattern"
            raise TypeError(err_msg)
        handle = _regex.compile(text, engine_flags)
        if isinstance(handle, tuple):
            msg, pos = handle
            if pos == -2:
                raise OverflowError(msg)
            if pos < 0:
                raise _error_class()(msg)
            raise _error_class()(msg, pattern, pos)
        groups, groupindex, real_flags = _regex.info(handle)
        if self._bytes:
            real_flags = (real_flags & ~(256 | 32)) | (flags & (256 | 4))
        self._handle = handle
        self.pattern = pattern
        self.flags = real_flags
        self.groups = groups
        self.groupindex = groupindex

    def _subject(self, string: object) -> tuple:
        """
            The engine's text for a string to match, and what results are
            sliced from.

            :param string: The str, or bytes-like object for a bytes pattern.

            :returns: (text, subject).
            :raises: TypeError
        """
        # Another object with the buffer protocol (an mmap) is bytes-like.
        # (Asked only past the str and bytes checks, which most calls stop
        # at.)
        if self._bytes:
            if isinstance(string, str):
                raise TypeError("cannot use a bytes pattern on a string-like object")
            if isinstance(string, (bytes, bytearray, memoryview)):
                data = string if type(string) is bytes else bytes(string)
                result = (data.decode("latin-1"), data)
                return result
            if hasattr(type(string), "__buffer__"):
                data = bytes(memoryview(string))
                result = (data.decode("latin-1"), data)
                return result
        else:
            if isinstance(string, str):
                result = (string, string)
                return result
            if isinstance(string, (bytes, bytearray, memoryview)) or hasattr(type(string), "__buffer__"):
                raise TypeError("cannot use a string pattern on a bytes-like object")
        err_msg = f"expected string or bytes-like object, got '{type(string).__name__}'"
        raise TypeError(err_msg)

    def _exec(self, string: str, pos: int, endpos: int, mode: int, not_empty_at: int) -> object:
        if self._bytes or not isinstance(string, str):
            text, subject = self._subject(string=string)
        else:
            text = string
            subject = string
        if type(pos) is not int:
            pos = _ssize(value=pos)
        if type(endpos) is not int:
            endpos = _ssize(value=endpos)
        spans = _regex.exec(self._handle, text, pos, endpos, mode, not_empty_at)
        if spans is None:
            return None
        if pos < 0:
            pos = 0
        elif pos > len(text):
            pos = len(text)
        if endpos > len(text):
            endpos = len(text)
        result = _regex.matchobj(Match, self, string, pos, endpos, spans, subject)
        return result

    def search(self, string: str, pos: int = 0, endpos: int = _MAXSIZE) -> object:
        """
            First match anywhere in string[pos:endpos], or None.
        """
        # (A str and int bounds, the commonest call, are matched and the
        # Match made natively; anything else is NotImplemented there.)
        result = _regex.match(self, string, pos, endpos, 0, Match)
        if result is NotImplemented:
            result = self._exec(string=string, pos=pos, endpos=endpos, mode=0, not_empty_at=-1)
        return result

    def prefixmatch(self, string: str, pos: int = 0, endpos: int = _MAXSIZE) -> object:
        """
            Match at the start of string[pos:endpos], or None (3.15's name
            for match).
        """
        # (A str and int bounds, the commonest call, are matched and the
        # Match made natively; anything else is NotImplemented there.)
        result = _regex.match(self, string, pos, endpos, 1, Match)
        if result is NotImplemented:
            result = self._exec(string=string, pos=pos, endpos=endpos, mode=1, not_empty_at=-1)
        return result

    def match(self, string: str, pos: int = 0, endpos: int = _MAXSIZE) -> object:
        """
            Match at the start of string[pos:endpos], or None.
        """
        # (A str and int bounds, the commonest call, are matched and the
        # Match made natively; anything else is NotImplemented there.)
        result = _regex.match(self, string, pos, endpos, 1, Match)
        if result is NotImplemented:
            result = self._exec(string=string, pos=pos, endpos=endpos, mode=1, not_empty_at=-1)
        return result

    def fullmatch(self, string: str, pos: int = 0, endpos: int = _MAXSIZE) -> object:
        """
            Match of the whole of string[pos:endpos], or None.
        """
        # (A str and int bounds, the commonest call, are matched and the
        # Match made natively; anything else is NotImplemented there.)
        result = _regex.match(self, string, pos, endpos, 2, Match)
        if result is NotImplemented:
            result = self._exec(string=string, pos=pos, endpos=endpos, mode=2, not_empty_at=-1)
        return result

    def _scan(self, text: str, pos: int, endpos: int, maxcount: int) -> list:
        """
            Flat span tuples of all non-overlapping matches (native).
        """
        spans = _regex.scan(self._handle, text, pos, endpos, maxcount)
        return spans

    def finditer(self, string: str, pos: int = 0, endpos: int = _MAXSIZE):
        """
            Iterator over all non-overlapping matches.
        """
        # (A str and int bounds, the commonest call, get their Match
        # objects in one native call; anything else is NotImplemented
        # there and runs as the generator below.)
        matches = _regex.matchlist(self, string, pos, endpos, Match)
        if matches is not NotImplemented:
            it = iter(matches)
            return it
        it = self._finditer(string=string, pos=pos, endpos=endpos)
        return it

    def _finditer(self, string: str, pos: int, endpos: int):
        """
            finditer() of what _regex.matchlist leaves: a bytes pattern or
            subject, a str subclass, bounds that need __index__.
        """
        text, subject = self._subject(string=string)
        if type(pos) is not int:
            pos = _ssize(value=pos)
        if type(endpos) is not int:
            endpos = _ssize(value=endpos)
        all_spans = self._scan(text=text, pos=pos, endpos=endpos, maxcount=0)
        if pos < 0:
            pos = 0
        elif pos > len(text):
            pos = len(text)
        if endpos > len(text):
            endpos = len(text)
        for spans in all_spans:
            m = _regex.matchobj(Match, self, string, pos, endpos, spans, subject)
            yield m

    def findall(self, string: str, pos: int = 0, endpos: int = _MAXSIZE) -> list:
        """
            All non-overlapping matches: strings, or tuples when the pattern
            has several groups.
        """
        # (A str and int bounds, the commonest call, are scanned natively;
        # anything else is NotImplemented there.)
        out = _regex.findall(self, string, pos, endpos)
        if out is not NotImplemented:
            return out
        text, subject = self._subject(string=string)
        all_spans = self._scan(text=text, pos=pos, endpos=endpos, maxcount=0)
        empty = subject[:0]
        ngroups = self.groups
        if ngroups == 0:
            out = [subject[spans[0]:spans[1]] for spans in all_spans]
            return out
        if ngroups == 1:
            out = [subject[spans[2]:spans[3]] if spans[2] >= 0 else empty for spans in all_spans]
            return out
        out = []
        for spans in all_spans:
            row = []
            for k in range(1, ngroups + 1):
                start = spans[2 * k]
                end = spans[2 * k + 1]
                if start >= 0 and end >= 0:
                    row.append(subject[start:end])
                else:
                    row.append(empty)
            out.append(tuple(row))
        return out

    def split(self, string: str, maxsplit: int = 0) -> list:
        """
            Splits string by the matches, including the groups' text.
        """
        # (A str and an int maxsplit, the commonest call, are split
        # natively; anything else is NotImplemented there.)
        out = _regex.split(self, string, maxsplit)
        if out is not NotImplemented:
            return out
        # (maxsplit is a Py_ssize_t, converted before the string is
        # looked at, as CPython's argument parsing does.)
        maxsplit = _ssize(value=maxsplit)
        text, subject = self._subject(string=string)
        if maxsplit < 0:
            out = [subject]
            return out
        all_spans = self._scan(text=text, pos=0, endpos=_MAXSIZE, maxcount=maxsplit)
        out = []
        last = 0
        for spans in all_spans:
            out.append(subject[last:spans[0]])
            for k in range(1, self.groups + 1):
                start = spans[2 * k]
                end = spans[2 * k + 1]
                if start >= 0 and end >= 0:
                    out.append(subject[start:end])
                else:
                    out.append(None)
            last = spans[1]
        out.append(subject[last:])
        return out

    def subn(self, repl: object, string: str, count: int = 0) -> tuple:
        """
            Like sub() but also returns the number of replacements.
        """
        text, subject = self._subject(string=string)
        if count < 0:
            result = (subject, 0)
            return result
        if not callable(repl):
            if self._bytes:
                parts = _parse_template(template=_template_text(template=repl), pattern=self)
                new_text, done = _regex.subst(self._handle, text, 0, _MAXSIZE, parts, count)
                result = (new_text.encode("latin-1"), done)
                return result
            if not isinstance(repl, str):
                if not _is_bytes_like(value=repl):
                    err_msg = f"decoding to str: need a bytes-like object, {type(repl).__name__} found"
                    raise TypeError(err_msg)
                err_msg = f"expected str instance, {type(repl).__name__} found"
                raise TypeError(err_msg)
            parts = _parse_template(template=repl, pattern=self)
            result = _regex.subst(self._handle, text, 0, _MAXSIZE, parts, count)
            return result
        out = []
        last = 0
        done = 0
        for m in self.finditer(string):
            if count > 0 and done >= count:
                break
            start, end = m.span()
            if start > last:
                out.append(subject[last:start])
            value = repl(m)
            if self._bytes:
                if isinstance(value, str):
                    err_msg = f"sequence item {len(out)}: expected a bytes-like object, str found"
                    raise TypeError(err_msg)
                value = bytes(value)
            elif not isinstance(value, str):
                err_msg = f"expected str instance, {type(value).__name__} found"
                raise TypeError(err_msg)
            out.append(value)
            last = end
            done += 1
        out.append(subject[last:])
        result = (subject[:0].join(out), done)
        return result

    def sub(self, repl: object, string: str, count: int = 0) -> str:
        """
            string with matches replaced by repl (a template or a function).
        """
        text, _ = self.subn(repl, string, count)
        return text

    def scanner(self, string: str, pos: int = 0, endpos: int = _MAXSIZE) -> object:
        result = _Scanner(pattern=self, string=string, pos=pos, endpos=endpos)
        return result

    def __repr__(self) -> str:
        flags = self.flags & ~32 if self.flags & 256 == 0 else self.flags
        text = repr(self.pattern)
        if len(text) > 200:
            text = text[:200]
        if flags != 0:
            text = f"re.compile({text}, {_flags_repr(flags=flags)})"
        else:
            text = f"re.compile({text})"
        return text

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Pattern):
            return NotImplemented
        result = self.pattern == other.pattern and self.flags == other.flags
        return result

    def __hash__(self) -> int:
        result = hash((self.pattern, self.flags))
        return result

    def __copy__(self) -> "Pattern":
        return self

    def __deepcopy__(self, memo: object) -> "Pattern":
        return self

    @classmethod
    def __class_getitem__(cls, item: object) -> type:
        return cls


class _Scanner:
    """
        The SRE scanner (Pattern.scanner): successive matches from where the
        last one ended, as search() (what finditer uses) or as match(),
        anchored there. After an empty match the next one must advance; a
        failed match ends the scan.
    """

    def __init__(self, pattern: Pattern, string: str, pos: int, endpos: int):
        self.pattern = pattern
        self._string = string
        self._iter = None
        self._pos = pos
        self._endpos = endpos
        self._must_advance = False
        self._done = False

    def search(self) -> object:
        if self._iter is None:
            self._iter = self.pattern.finditer(self._string, self._pos, self._endpos)
        result = next(self._iter, None)
        return result

    def match(self) -> object:
        if self._done:
            return None
        m = self.pattern.prefixmatch(self._string, self._pos, self._endpos)
        if m is None or (self._must_advance and m.end() == self._pos):
            self._done = True
            return None
        self._must_advance = m.end() == self._pos
        self._pos = m.end()
        return m

    prefixmatch = match


Pattern.__module__ = "re"
Match.__module__ = "re"


def compile(pattern: object, flags: int, code: object = None, groups: int = 0,
            groupindex: object = None, indexgroup: object = None) -> Pattern:
    """
        CPython's _sre.compile: makes the Pattern of the pattern text. The SRE
        code and group tables CPython's compiler made are not needed: the
        engine works them out from the text.

        :param pattern: The pattern text.
        :param flags: The flags, inline ones included.

        :returns: The Pattern.
        :raises: error
    """
    if pattern is None:
        raise NotImplementedError("loup-python's _sre compiles pattern text only")
    result = Pattern(pattern, flags)
    return result


class _Template:
    """
        CPython's _sre.template: a replacement template, as literal strings
        and group indexes interleaved.
    """

    def __init__(self, pattern: object, template: list):
        self.pattern = pattern
        self.template = template

    def expand(self, match: object) -> str:
        parts = []
        for index, item in enumerate(self.template):
            if index % 2 == 0:
                parts.append(item)
                continue
            value = match.group(item)
            if value is not None:
                parts.append(value)
        empty = b"" if getattr(self.pattern, "_bytes", False) else ""
        result = empty.join(parts)
        return result


def template(pattern: object, template: list) -> _Template:
    """
        A replacement template object (re._compile_template).

        :param pattern: The Pattern.
        :param template: Literal strings and group indexes, interleaved.

        :returns: The template.
    """
    result = _Template(pattern, template)
    return result
