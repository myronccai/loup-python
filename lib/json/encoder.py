"""
    JSON encoder with CPython's output format.
"""

__all__ = ["JSONEncoder"]

_SIMPLE_ESCAPES = {'"': '\\"', "\\": "\\\\", "\n": "\\n", "\r": "\\r", "\t": "\\t",
                   "\b": "\\b", "\f": "\\f"}


def _escape(s: str, ensure_ascii: bool) -> str:
    """
        Quotes a string as a JSON string literal.

        :param s: The text.
        :param ensure_ascii: Escape every non-ASCII character.

        :returns: The literal, including quotes.
    """
    out = ['"']
    for ch in s:
        if ch in _SIMPLE_ESCAPES:
            out.append(_SIMPLE_ESCAPES[ch])
            continue
        code = ord(ch)
        if code < 0x20:
            out.append(f"\\u{code:04x}")
        elif code < 0x7F or not ensure_ascii:
            out.append(ch)
        elif code == 0x7F:
            out.append(ch if not ensure_ascii else "\\u007f")
        elif code > 0xFFFF:
            v = code - 0x10000
            high = 0xD800 | ((v >> 10) & 0x3FF)
            low = 0xDC00 | (v & 0x3FF)
            out.append(f"\\u{high:04x}\\u{low:04x}")
        else:
            out.append(f"\\u{code:04x}")
    out.append('"')
    result = "".join(out)
    return result


class JSONEncoder:
    """
        Encodes Python values as JSON text.
    """

    item_separator = ", "
    key_separator = ": "

    def __init__(self, *, skipkeys: bool = False, ensure_ascii: bool = True,
                 check_circular: bool = True, allow_nan: bool = True, sort_keys: bool = False,
                 indent: object = None, separators: object = None, default: object = None):
        self.skipkeys = skipkeys
        self.ensure_ascii = ensure_ascii
        self.check_circular = check_circular
        self.allow_nan = allow_nan
        self.sort_keys = sort_keys
        self.indent = indent
        if separators is not None:
            self.item_separator, self.key_separator = separators
        elif indent is not None:
            self.item_separator = ","
        if default is not None:
            self.default = default

    def default(self, o: object) -> object:
        """
            Hook for unsupported types; raises TypeError.

            :raises: TypeError
        """
        err_msg = f"Object of type {o.__class__.__name__} is not JSON serializable"
        raise TypeError(err_msg)

    def encode(self, o: object) -> str:
        """
            Returns the JSON text for o.
        """
        if isinstance(o, str):
            result = _escape(s=o, ensure_ascii=self.ensure_ascii)
            return result
        chunks = []
        self._encode(o=o, chunks=chunks, level=0, markers={})
        result = "".join(chunks)
        return result

    def iterencode(self, o: object, _one_shot: bool = False) -> list:
        """
            The JSON text as a list of chunks.
        """
        chunks = []
        self._encode(o=o, chunks=chunks, level=0, markers={})
        return chunks

    def _float(self, o: float) -> str:
        if o != o:
            text = "NaN"
        elif o == float("inf"):
            text = "Infinity"
        elif o == float("-inf"):
            text = "-Infinity"
        else:
            result = float.__repr__(o)
            return result
        if not self.allow_nan:
            err_msg = f"Out of range float values are not JSON compliant: {o!r}"
            raise ValueError(err_msg)
        return text

    def _newline(self, level: int) -> str:
        if self.indent is None:
            return ""
        unit = self.indent if isinstance(self.indent, str) else " " * self.indent
        result = "\n" + unit * level
        return result

    def _key(self, key: object) -> object:
        if isinstance(key, str):
            return key
        if isinstance(key, bool):
            result = "true" if key else "false"
            return result
        if isinstance(key, float):
            result = self._float(o=key)
            return result
        if isinstance(key, int):
            result = int.__repr__(key)
            return result
        if key is None:
            return "null"
        if self.skipkeys:
            return None
        err_msg = f"keys must be str, int, float, bool or None, not {key.__class__.__name__}"
        raise TypeError(err_msg)

    def _encode(self, o: object, chunks: list, level: int, markers: dict) -> None:
        if isinstance(o, str):
            chunks.append(_escape(s=o, ensure_ascii=self.ensure_ascii))
            return
        if o is None:
            chunks.append("null")
            return
        if o is True:
            chunks.append("true")
            return
        if o is False:
            chunks.append("false")
            return
        if isinstance(o, int):
            chunks.append(int.__repr__(o))
            return
        if isinstance(o, float):
            chunks.append(self._float(o=o))
            return
        if isinstance(o, (list, tuple, dict)):
            if self.check_circular:
                marker = id(o)
                if marker in markers:
                    raise ValueError("Circular reference detected")
                markers[marker] = o
            if isinstance(o, dict):
                self._encode_dict(o=o, chunks=chunks, level=level, markers=markers)
            else:
                self._encode_list(o=o, chunks=chunks, level=level, markers=markers)
            if self.check_circular:
                del markers[id(o)]
            return
        if self.check_circular:
            marker = id(o)
            if marker in markers:
                raise ValueError("Circular reference detected")
            markers[marker] = o
        converted = self.default(o)
        self._encode(o=converted, chunks=chunks, level=level, markers=markers)
        if self.check_circular:
            del markers[id(o)]
        return

    def _encode_list(self, o: object, chunks: list, level: int, markers: dict) -> None:
        if len(o) == 0:
            chunks.append("[]")
            return
        chunks.append("[")
        inner = self._newline(level=level + 1)
        separator = self.item_separator + inner
        first = True
        for value in o:
            chunks.append(inner if first else separator)
            first = False
            self._encode(o=value, chunks=chunks, level=level + 1, markers=markers)
        chunks.append(self._newline(level=level))
        chunks.append("]")
        return

    def _encode_dict(self, o: dict, chunks: list, level: int, markers: dict) -> None:
        if len(o) == 0:
            chunks.append("{}")
            return
        items = list(o.items())
        if self.sort_keys:
            items = sorted(items, key=lambda kv: kv[0])
        chunks.append("{")
        inner = self._newline(level=level + 1)
        separator = self.item_separator + inner
        first = True
        for key, value in items:
            key_text = self._key(key=key)
            if key_text is None:
                continue
            chunks.append(inner if first else separator)
            first = False
            chunks.append(_escape(s=key_text, ensure_ascii=self.ensure_ascii))
            chunks.append(self.key_separator)
            self._encode(o=value, chunks=chunks, level=level + 1, markers=markers)
        chunks.append(self._newline(level=level))
        chunks.append("}")
        return
