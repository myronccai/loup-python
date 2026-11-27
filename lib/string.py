"""
    Common string operations, following CPython 3.12's string module.
"""

__all__ = ["ascii_letters", "ascii_lowercase", "ascii_uppercase", "capwords",
           "digits", "hexdigits", "octdigits", "printable", "punctuation",
           "whitespace", "Formatter", "Template"]

whitespace = " \t\n\r\x0b\x0c"
ascii_lowercase = "abcdefghijklmnopqrstuvwxyz"
ascii_uppercase = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
ascii_letters = ascii_lowercase + ascii_uppercase
digits = "0123456789"
hexdigits = digits + "abcdef" + "ABCDEF"
octdigits = "01234567"
punctuation = r"""!"#$%&'()*+,-./:;<=>?@[\]^_`{|}~"""
printable = digits + ascii_letters + punctuation + whitespace


def capwords(s: str, sep: object = None) -> str:
    """
        Capitalizes each word: split, capitalize, join.

        :param s: The text.
        :param sep: Separator (whitespace runs when None).

        :returns: The new text.
    """
    words = [word.capitalize() for word in s.split(sep)]
    joiner = " " if sep is None else sep
    result = joiner.join(words)
    return result


def _is_id_start(ch: str) -> bool:
    result = ch == "_" or ("a" <= ch <= "z") or ("A" <= ch <= "Z")
    return result


def _is_id_char(ch: str) -> bool:
    result = _is_id_start(ch=ch) or ("0" <= ch <= "9")
    return result


class Template:
    """
        String with $-substitutions: $name, ${name} and $$ for a literal $.
    """

    delimiter = "$"
    braceidpattern = None
    flags = None

    def __init__(self, template: str):
        self.template = template

    def _scan(self):
        """
            Yields (literal_text, kind, name, position) tuples; kind is one of
            "named", "braced", "escaped", "invalid" or None at the end.
        """
        text = self.template
        delim = self.delimiter
        n = len(text)
        i = 0
        start = 0
        while i < n:
            if not text.startswith(delim, i):
                i += 1
                continue
            literal = text[start:i]
            j = i + len(delim)
            if text.startswith(delim, j):
                yield literal, "escaped", None, i
                i = j + len(delim)
                start = i
                continue
            if j < n and text[j] == "{":
                k = j + 1
                if k < n and _is_id_start(ch=text[k]):
                    m = k + 1
                    while m < n and _is_id_char(ch=text[m]):
                        m += 1
                    if m < n and text[m] == "}":
                        yield literal, "braced", text[k:m], i
                        i = m + 1
                        start = i
                        continue
                yield literal, "invalid", None, i
                i = j
                start = i
                continue
            if j < n and _is_id_start(ch=text[j]):
                m = j + 1
                while m < n and _is_id_char(ch=text[m]):
                    m += 1
                yield literal, "named", text[j:m], i
                i = m
                start = i
                continue
            yield literal, "invalid", None, i
            i = j
            start = i
        yield text[start:], None, None, n

    def _invalid(self, position: int) -> None:
        lines = self.template[:position].splitlines(keepends=True)
        if len(lines) == 0:
            colno = 1
            lineno = 1
        else:
            colno = position - len("".join(lines[:-1]))
            lineno = len(lines)
        err_msg = f"Invalid placeholder in string: line {lineno}, col {colno}"
        raise ValueError(err_msg)

    def substitute(self, mapping: object = None, /, **kws: object) -> str:
        """
            Substitutes placeholders; missing names raise KeyError.

            :raises: KeyError, ValueError
        """
        values = {} if mapping is None else mapping
        if len(kws) > 0:
            merged = dict(values)
            merged.update(kws)
            values = merged
        out = []
        for literal, kind, name, position in self._scan():
            out.append(literal)
            if kind == "escaped":
                out.append(self.delimiter)
            elif kind == "invalid":
                self._invalid(position=position + len(self.delimiter))
            elif kind is not None:
                out.append(str(values[name]))
        result = "".join(out)
        return result

    def safe_substitute(self, mapping: object = None, /, **kws: object) -> str:
        """
            Like substitute() but leaves unknown or invalid placeholders as is.
        """
        values = {} if mapping is None else mapping
        if len(kws) > 0:
            merged = dict(values)
            merged.update(kws)
            values = merged
        out = []
        for literal, kind, name, position in self._scan():
            out.append(literal)
            if kind == "escaped":
                out.append(self.delimiter)
            elif kind == "invalid":
                out.append(self.delimiter)
            elif kind == "named":
                out.append(str(values[name]) if name in values else self.delimiter + name)
            elif kind == "braced":
                out.append(str(values[name]) if name in values else self.delimiter + "{" + name + "}")
        result = "".join(out)
        return result

    def is_valid(self) -> bool:
        """
            True when the template has no invalid placeholders.
        """
        for literal, kind, name, position in self._scan():
            if kind == "invalid":
                return False
        return True

    def get_identifiers(self) -> list:
        """
            Names of the valid placeholders, in order, without duplicates.
        """
        names = []
        for literal, kind, name, position in self._scan():
            if kind in ("named", "braced") and name not in names:
                names.append(name)
        return names


class Formatter:
    """
        The str.format() machinery as overridable methods.
    """

    def format(self, format_string: str, /, *args: object, **kwargs: object) -> str:
        result = self.vformat(format_string, args, kwargs)
        return result

    def vformat(self, format_string: str, args: object, kwargs: object) -> str:
        out = []
        auto_index = 0
        for literal, field_name, spec, conversion in self.parse(format_string):
            out.append(literal)
            if field_name is None:
                continue
            if field_name == "":
                field_name = str(auto_index)
                auto_index += 1
            obj, _ = self.get_field(field_name, args, kwargs)
            obj = self.convert_field(obj, conversion)
            if "{" in spec:
                spec = self.vformat(spec, args, kwargs)
            out.append(self.format_field(obj, spec))
        result = "".join(out)
        return result

    def parse(self, format_string: str) -> list:
        """
            Splits a format string into (literal, field_name, format_spec,
            conversion) tuples.

            :raises: ValueError
        """
        items = []
        literal = []
        i = 0
        n = len(format_string)
        while i < n:
            ch = format_string[i]
            if ch == "{":
                if i + 1 < n and format_string[i + 1] == "{":
                    literal.append("{")
                    i += 2
                    continue
                depth = 1
                j = i + 1
                while j < n and depth > 0:
                    if format_string[j] == "{":
                        depth += 1
                    elif format_string[j] == "}":
                        depth -= 1
                    j += 1
                if depth != 0:
                    raise ValueError("expected '}' before end of string")
                body = format_string[i + 1:j - 1]
                conversion = None
                spec = ""
                colon = body.find(":")
                head = body if colon < 0 else body[:colon]
                if colon >= 0:
                    spec = body[colon + 1:]
                bang = head.find("!")
                if bang >= 0:
                    conversion = head[bang + 1:]
                    head = head[:bang]
                items.append(("".join(literal), head, spec, conversion))
                literal = []
                i = j
                continue
            if ch == "}":
                if i + 1 < n and format_string[i + 1] == "}":
                    literal.append("}")
                    i += 2
                    continue
                raise ValueError("Single '}' encountered in format string")
            literal.append(ch)
            i += 1
        if len(literal) > 0:
            items.append(("".join(literal), None, None, None))
        return items

    def get_field(self, field_name: str, args: object, kwargs: object) -> tuple:
        first = field_name
        rest = ""
        for k, ch in enumerate(field_name):
            if ch in ".[":
                first = field_name[:k]
                rest = field_name[k:]
                break
        obj = self.get_value(int(first) if first.isdigit() else first, args, kwargs)
        while rest != "":
            if rest.startswith("."):
                end = len(rest)
                for k in range(1, len(rest)):
                    if rest[k] in ".[":
                        end = k
                        break
                obj = getattr(obj, rest[1:end])
                rest = rest[end:]
            else:
                end = rest.index("]")
                key = rest[1:end]
                obj = obj[int(key) if key.isdigit() else key]
                rest = rest[end + 1:]
        result = (obj, first)
        return result

    def get_value(self, key: object, args: object, kwargs: object) -> object:
        if isinstance(key, int):
            result = args[key]
            return result
        result = kwargs[key]
        return result

    def check_unused_args(self, used_args: object, args: object, kwargs: object) -> None:
        return

    def format_field(self, value: object, format_spec: str) -> str:
        result = format(value, format_spec)
        return result

    def convert_field(self, value: object, conversion: object) -> object:
        if conversion is None:
            return value
        if conversion == "s":
            result = str(value)
            return result
        if conversion == "r":
            result = repr(value)
            return result
        if conversion == "a":
            result = ascii(value)
            return result
        err_msg = f"Unknown conversion specifier {conversion}"
        raise ValueError(err_msg)
