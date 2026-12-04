"""
    The _string module of CPython 3.15 (Objects/stringlib/unicode_format.h):
    the format-string parsers behind string.Formatter.

    formatter_parser(s) iterates over (literal, field_name, format_spec,
    conversion) tuples, and formatter_field_name_split(name) splits a field
    name into its first part and an iterator over the attribute and index
    lookups that follow, with CPython's errors. Both iterators parse lazily,
    as CPython's do, so an error is raised by the step that reaches it.
"""

_SSIZE_MAX = 9223372036854775807


def _get_integer(text: str) -> int:
    """
        The value of a field name made of decimal digits, as CPython's
        get_integer reads it.

        :param text: The field name or index.

        :returns: Its value, or -1 when it is empty or not all digits.
        :raises: ValueError
    """
    if len(text) == 0:
        return -1
    accumulator = 0
    for ch in text:
        if not ch.isdecimal():
            return -1
        digit = int(ch)
        if accumulator > (_SSIZE_MAX - digit) // 10:
            raise ValueError("Too many decimal digits in format string")
        accumulator = accumulator * 10 + digit
    return accumulator


class formatteriterator:
    """
        The iterator formatter_parser returns.
    """

    def __init__(self, text: str) -> None:
        """
            Starts parsing a format string.

            :param text: The format string.
        """
        self._text = text
        self._pos = 0
        return

    def __iter__(self) -> "formatteriterator":
        return self

    def __next__(self) -> tuple:
        text = self._text
        end = len(text)
        start = self._pos
        if start >= end:
            raise StopIteration
        pos = start
        ch = ""
        markup_follows = False
        while pos < end:
            ch = text[pos]
            pos += 1
            if ch == "{" or ch == "}":
                markup_follows = True
                break
        at_end = pos >= end
        length = pos - start
        if ch == "}" and markup_follows and (at_end or text[pos] != "}"):
            self._pos = end
            raise ValueError("Single '}' encountered in format string")
        if at_end and ch == "{" and markup_follows:
            self._pos = end
            raise ValueError("Single '{' encountered in format string")
        if not at_end and markup_follows:
            if text[pos] == ch:
                # An escaped brace: the literal ends with one copy of it.
                pos += 1
                markup_follows = False
            else:
                length -= 1
        literal = text[start:start + length]
        if not markup_follows:
            self._pos = pos
            result = (literal, None, None, None)
            return result
        self._pos = pos
        field = self._parse_field()
        result = (literal,) + field
        return result

    def _parse_field(self) -> tuple:
        """
            Parses a replacement field after its '{' (CPython's
            parse_field).

            :returns: (field_name, format_spec, conversion).
            :raises: ValueError
        """
        text = self._text
        end = len(text)
        pos = self._pos
        name_start = pos
        ch = ""
        while pos < end:
            ch = text[pos]
            pos += 1
            if ch == "{":
                self._pos = end
                raise ValueError("unexpected '{' in field name")
            if ch == "[":
                while pos < end and text[pos] != "]":
                    pos += 1
                continue
            if ch == "}" or ch == ":" or ch == "!":
                break
        field_name = text[name_start:pos - 1]
        conversion = None
        if ch == "!" or ch == ":":
            if ch == "!":
                if pos >= end:
                    self._pos = end
                    raise ValueError("end of string while looking for conversion specifier")
                conversion = text[pos]
                pos += 1
                if pos < end:
                    ch = text[pos]
                    pos += 1
                    if ch == "}":
                        self._pos = pos
                        result = (field_name, "", conversion)
                        return result
                    if ch != ":":
                        self._pos = end
                        raise ValueError("expected ':' after conversion specifier")
            spec_start = pos
            count = 1
            while pos < end:
                ch = text[pos]
                pos += 1
                if ch == "{":
                    count += 1
                elif ch == "}":
                    count -= 1
                    if count == 0:
                        self._pos = pos
                        result = (field_name, text[spec_start:pos - 1], conversion)
                        return result
            self._pos = end
            raise ValueError("unmatched '{' in format spec")
        if ch != "}":
            self._pos = end
            raise ValueError("expected '}' before end of string")
        self._pos = pos
        result = (field_name, "", conversion)
        return result


class fieldnameiterator:
    """
        The iterator over the rest of a field name that
        formatter_field_name_split returns: (is_attribute, name or index)
        pairs.
    """

    def __init__(self, text: str, start: int) -> None:
        """
            Starts iterating over the lookups of a field name.

            :param text: The whole field name.
            :param start: Where the part after the first name starts.
        """
        self._text = text
        self._pos = start
        return

    def __iter__(self) -> "fieldnameiterator":
        return self

    def __next__(self) -> tuple:
        text = self._text
        end = len(text)
        pos = self._pos
        if pos >= end:
            raise StopIteration
        ch = text[pos]
        pos += 1
        name_start = pos
        if ch == ".":
            is_attribute = True
            while pos < end and text[pos] != "[" and text[pos] != ".":
                pos += 1
            name = text[name_start:pos]
            self._pos = pos
            index = -1
        elif ch == "[":
            is_attribute = False
            while pos < end and text[pos] != "]":
                pos += 1
            if pos >= end:
                self._pos = end
                raise ValueError("Missing ']' in format string")
            name = text[name_start:pos]
            self._pos = pos + 1
            index = _get_integer(text=name)
        else:
            self._pos = pos
            raise ValueError("Only '.' or '[' may follow ']' in format field specifier")
        if len(name) == 0:
            raise ValueError("Empty attribute in format string")
        if index != -1:
            result = (is_attribute, index)
            return result
        result = (is_attribute, name)
        return result


def formatter_parser(object, /) -> formatteriterator:
    """
        Iterates over a format string's literal text and replacement fields.

        :param object: The format string.

        :returns: An iterator of (literal, field_name, format_spec,
            conversion) tuples.
        :raises: TypeError
    """
    if not isinstance(object, str):
        err_msg = f"expected str, got {type(object).__name__}"
        raise TypeError(err_msg)
    result = formatteriterator(str(object))
    return result


def formatter_field_name_split(object, /) -> tuple:
    """
        Splits a field name into its first part and its lookups.

        :param object: The field name.

        :returns: (first, rest): first is an int when it is all digits,
            else a str; rest iterates over (is_attribute, value) pairs.
        :raises: TypeError, ValueError
    """
    if not isinstance(object, str):
        err_msg = f"expected str, got {type(object).__name__}"
        raise TypeError(err_msg)
    text = str(object)
    pos = 0
    end = len(text)
    while pos < end and text[pos] != "." and text[pos] != "[":
        pos += 1
    first_text = text[:pos]
    first_index = _get_integer(text=first_text)
    first = first_text if first_index == -1 else first_index
    rest = fieldnameiterator(text, pos)
    result = (first, rest)
    return result
