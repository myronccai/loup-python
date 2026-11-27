"""
    JSON decoder: a recursive-descent parser with CPython's error messages.
"""

__all__ = ["JSONDecoder", "JSONDecodeError"]

_WS = " \t\n\r"
_ESCAPES = {'"': '"', "\\": "\\", "/": "/", "b": "\b", "f": "\f", "n": "\n", "r": "\r", "t": "\t"}
_CONSTANTS = {"NaN": float("nan"), "Infinity": float("inf"), "-Infinity": float("-inf")}


class JSONDecodeError(ValueError):
    """
        Subclass of ValueError with the position of the problem.
    """

    def __init__(self, msg: str, doc: str, pos: int):
        lineno = doc.count("\n", 0, pos) + 1
        colno = pos - doc.rfind("\n", 0, pos)
        errmsg = f"{msg}: line {lineno} column {colno} (char {pos})"
        ValueError.__init__(self, errmsg)
        self.msg = msg
        self.doc = doc
        self.pos = pos
        self.lineno = lineno
        self.colno = colno

    def __reduce__(self) -> tuple:
        result = (self.__class__, (self.msg, self.doc, self.pos))
        return result


class JSONDecoder:
    """
        Decodes JSON documents into Python values.
    """

    def __init__(self, *, object_hook: object = None, parse_float: object = None,
                 parse_int: object = None, parse_constant: object = None, strict: bool = True,
                 object_pairs_hook: object = None):
        self.object_hook = object_hook
        self.parse_float = float if parse_float is None else parse_float
        self.parse_int = int if parse_int is None else parse_int
        self.parse_constant = _CONSTANTS.__getitem__ if parse_constant is None else parse_constant
        self.strict = strict
        self.object_pairs_hook = object_pairs_hook

    def decode(self, s: str) -> object:
        """
            Decodes a whole document.

            :raises: JSONDecodeError
        """
        start = self._skip(s=s, i=0)
        value, end = self.raw_decode(s, start)
        end = self._skip(s=s, i=end)
        if end != len(s):
            raise JSONDecodeError("Extra data", s, end)
        return value

    def raw_decode(self, s: str, idx: int = 0) -> tuple:
        """
            Decodes one value starting at idx.

            :returns: (value, end index).
            :raises: JSONDecodeError
        """
        result = self._value(s=s, i=idx)
        return result

    def _skip(self, s: str, i: int) -> int:
        n = len(s)
        while i < n and s[i] in _WS:
            i += 1
        return i

    def _value(self, s: str, i: int) -> tuple:
        if i >= len(s):
            raise JSONDecodeError("Expecting value", s, i)
        ch = s[i]
        if ch == '"':
            result = self._string(s=s, start=i + 1)
            return result
        if ch == "{":
            result = self._object(s=s, i=i + 1)
            return result
        if ch == "[":
            result = self._array(s=s, i=i + 1)
            return result
        if ch == "n" and s.startswith("null", i):
            result = (None, i + 4)
            return result
        if ch == "t" and s.startswith("true", i):
            result = (True, i + 4)
            return result
        if ch == "f" and s.startswith("false", i):
            result = (False, i + 5)
            return result
        if ch == "N" and s.startswith("NaN", i):
            result = (self.parse_constant("NaN"), i + 3)
            return result
        if ch == "I" and s.startswith("Infinity", i):
            result = (self.parse_constant("Infinity"), i + 8)
            return result
        if ch == "-" and s.startswith("-Infinity", i):
            result = (self.parse_constant("-Infinity"), i + 9)
            return result
        if ch == "-" or "0" <= ch <= "9":
            result = self._number(s=s, i=i)
            return result
        raise JSONDecodeError("Expecting value", s, i)

    def _number(self, s: str, i: int) -> tuple:
        n = len(s)
        start = i
        if s[i] == "-":
            i += 1
        if i >= n or not ("0" <= s[i] <= "9"):
            raise JSONDecodeError("Expecting value", s, start)
        if s[i] == "0":
            i += 1
        else:
            while i < n and "0" <= s[i] <= "9":
                i += 1
        is_float = False
        if i + 1 < n and s[i] == "." and "0" <= s[i + 1] <= "9":
            is_float = True
            i += 2
            while i < n and "0" <= s[i] <= "9":
                i += 1
        if i < n and s[i] in "eE":
            j = i + 1
            if j < n and s[j] in "+-":
                j += 1
            if j < n and "0" <= s[j] <= "9":
                is_float = True
                i = j
                while i < n and "0" <= s[i] <= "9":
                    i += 1
        text = s[start:i]
        if is_float:
            value = self.parse_float(text)
        else:
            value = self.parse_int(text)
        result = (value, i)
        return result

    def _string(self, s: str, start: int) -> tuple:
        n = len(s)
        chunks = []
        i = start
        while True:
            j = i
            while j < n and s[j] != '"' and s[j] != "\\" and (s[j] >= " " or not self.strict):
                j += 1
            chunks.append(s[i:j])
            if j >= n:
                raise JSONDecodeError("Unterminated string starting at", s, start - 1)
            ch = s[j]
            if ch == '"':
                result = ("".join(chunks), j + 1)
                return result
            if ch != "\\":
                raise JSONDecodeError("Invalid control character at", s, j)
            if j + 1 >= n:
                raise JSONDecodeError("Unterminated string starting at", s, start - 1)
            esc = s[j + 1]
            if esc != "u":
                if esc not in _ESCAPES:
                    raise JSONDecodeError("Invalid \\escape", s, j)
                chunks.append(_ESCAPES[esc])
                i = j + 2
                continue
            code = self._hex4(s=s, pos=j + 2, esc_pos=j)
            i = j + 6
            if 0xD800 <= code <= 0xDBFF and s.startswith("\\u", i):
                low = self._hex4(s=s, pos=i + 2, esc_pos=i)
                if 0xDC00 <= low <= 0xDFFF:
                    code = 0x10000 + (((code - 0xD800) << 10) | (low - 0xDC00))
                    i += 6
            chunks.append(chr(code))

    def _hex4(self, s: str, pos: int, esc_pos: int) -> int:
        digits = s[pos:pos + 4]
        valid = len(digits) == 4 and all(c in "0123456789abcdefABCDEF" for c in digits)
        if not valid:
            raise JSONDecodeError("Invalid \\uXXXX escape", s, esc_pos)
        result = int(digits, 16)
        return result

    def _object(self, s: str, i: int) -> tuple:
        pairs = []
        i = self._skip(s=s, i=i)
        if i < len(s) and s[i] == "}":
            result = (self._finish_object(pairs=pairs), i + 1)
            return result
        while True:
            if i >= len(s) or s[i] != '"':
                raise JSONDecodeError("Expecting property name enclosed in double quotes", s, i)
            key, i = self._string(s=s, start=i + 1)
            i = self._skip(s=s, i=i)
            if i >= len(s) or s[i] != ":":
                raise JSONDecodeError("Expecting ':' delimiter", s, i)
            i = self._skip(s=s, i=i + 1)
            value, i = self._value(s=s, i=i)
            pairs.append((key, value))
            i = self._skip(s=s, i=i)
            if i < len(s) and s[i] == "}":
                result = (self._finish_object(pairs=pairs), i + 1)
                return result
            if i >= len(s) or s[i] != ",":
                raise JSONDecodeError("Expecting ',' delimiter", s, i)
            comma = i
            i = self._skip(s=s, i=i + 1)
            if i < len(s) and s[i] == "}":
                raise JSONDecodeError("Illegal trailing comma before end of object", s, comma)

    def _finish_object(self, pairs: list) -> object:
        if self.object_pairs_hook is not None:
            result = self.object_pairs_hook(pairs)
            return result
        obj = dict(pairs)
        if self.object_hook is not None:
            result = self.object_hook(obj)
            return result
        return obj

    def _array(self, s: str, i: int) -> tuple:
        values = []
        i = self._skip(s=s, i=i)
        if i < len(s) and s[i] == "]":
            result = (values, i + 1)
            return result
        while True:
            value, i = self._value(s=s, i=i)
            values.append(value)
            i = self._skip(s=s, i=i)
            if i < len(s) and s[i] == "]":
                result = (values, i + 1)
                return result
            if i >= len(s) or s[i] != ",":
                raise JSONDecodeError("Expecting ',' delimiter", s, i)
            comma = i
            i = self._skip(s=s, i=i + 1)
            if i < len(s) and s[i] == "]":
                raise JSONDecodeError("Illegal trailing comma before end of array", s, comma)
