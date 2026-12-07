"""
    loup-python's version of CPython's C module _csv (Modules/_csv.c): the
    Dialect type, the dialect registry, field_size_limit, and the reader and
    writer objects that CPython's csv module is built on.

    The classes stand in for C types: reader and writer objects cannot be
    made directly or pickled, their attributes and a Dialect's are read-only,
    and the errors and their messages are those of the C module.
"""

QUOTE_MINIMAL = 0
QUOTE_ALL = 1
QUOTE_NONNUMERIC = 2
QUOTE_NONE = 3
QUOTE_STRINGS = 4
QUOTE_NOTNULL = 5

_QUOTE_LAST = QUOTE_NOTNULL

# The largest C int: a "quoting" past it is an OverflowError.
_INT_MAX = 2147483647
# The largest C long (64 bits): a field size limit past it is an OverflowError.
_LONG_MAX = 9223372036854775807

_MISSING = object()

# The registered dialects, by name (the module's _dialects in CPython too).
_dialects = {}

# The longest field a reader accepts, in a list so that field_size_limit
# changes it for the readers that exist.
_field_limit = [131072]

_DIALECT_FIELDS = ("delimiter", "doublequote", "escapechar", "lineterminator", "quotechar", "quoting",
                   "skipinitialspace", "strict")
_DIALECT_PARAMETERS = ("dialect",) + _DIALECT_FIELDS

# The reader's states (ParserState in _csv.c).
_START_RECORD = 0
_START_FIELD = 1
_ESCAPED_CHAR = 2
_IN_FIELD = 3
_IN_QUOTED_FIELD = 4
_ESCAPE_IN_QUOTED_FIELD = 5
_QUOTE_IN_QUOTED_FIELD = 6
_EAT_CRNL = 7
_AFTER_ESCAPED_CRNL = 8

# What the reader is given after the last character of each line. No
# character equals it, a dialect's missing quotechar or escapechar (None)
# included.
_EOL = "<end of line>"


class Error(Exception):
    # (CPython's _csv.Error has no docstring.)
    pass


def _type_name(value: object) -> str:
    """
        The name of a value's type as C's %T prints it: qualified by its
        module unless that is builtins.

        :param value: The value.

        :returns: The type's name.
    """
    cls = type(value)
    name = cls.__qualname__
    module = cls.__module__
    if module != "builtins" and module != "__main__":
        name = f"{module}.{name}"
    return name


def _char_or_none(name: str, value: object, default: object, allow_none: bool) -> object:
    """
        A dialect's one-character parameter (_set_char and
        _set_char_or_none).

        :param name: The parameter's name, for the errors.
        :param value: The value given, or _MISSING.
        :param default: The value when none was given.
        :param allow_none: Whether None (no such character) is accepted.

        :returns: The character, or None.
        :raises: TypeError
    """
    result = default
    if value is not _MISSING:
        expected = "a unicode character"
        if allow_none:
            expected = "a unicode character or None"
        if value is None and allow_none:
            result = None
        elif not isinstance(value, str):
            raise TypeError(f'"{name}" must be {expected}, not {_type_name(value=value)}')
        elif len(value) != 1:
            raise TypeError(f'"{name}" must be {expected}, not a string of length {len(value)}')
        else:
            result = str(value)
    return result


def _check_char(name: str, char: object, lineterminator: str, allow_space: bool) -> None:
    """
        Refuses a delimiter, escapechar or quotechar that a line ending
        would be taken for (dialect_check_char).

        :param name: The parameter's name, for the errors.
        :param char: The character, or None.
        :param lineterminator: The dialect's line terminator.
        :param allow_space: Whether a space is accepted.

        :raises: ValueError
    """
    if char is None:
        return
    if char == "\r" or char == "\n" or (char == " " and not allow_space):
        raise ValueError(f"bad {name} value")
    if char in lineterminator:
        raise ValueError(f"bad {name} or lineterminator value")
    return


def _check_chars(name1: str, name2: str, char1: object, char2: object) -> None:
    """
        Refuses two of a dialect's characters being the same
        (dialect_check_chars).

        :param name1: The first parameter's name.
        :param name2: The second parameter's name.
        :param char1: The first character, or None.
        :param char2: The second character, or None.

        :raises: ValueError
    """
    if char1 is not None and char1 == char2:
        raise ValueError(f"bad {name1} or {name2} value")
    return


class Dialect:
    # (The C type's docstring, kept as it is.)
    __doc__ = "CSV dialect\n\nThe Dialect type records CSV parsing and generation options.\n"

    __slots__ = _DIALECT_FIELDS

    def __new__(cls, *args: object, **kwargs: object) -> "Dialect":
        """
            Dialect(dialect=None, delimiter=..., doublequote=...,
            escapechar=..., lineterminator=..., quotechar=..., quoting=...,
            skipinitialspace=..., strict=...): a dialect with the
            parameters given, the others taken from the dialect given (a
            registered name or any object with such attributes) or else the
            defaults. A Dialect given alone is returned as it is.

            :param args: The parameters given by position.
            :param kwargs: The parameters given by name.

            :returns: The dialect.
            :raises: TypeError, ValueError, Error
        """
        nargs = len(args)
        if nargs + len(kwargs) > len(_DIALECT_PARAMETERS):
            raise TypeError(f"function takes at most {len(_DIALECT_PARAMETERS)} arguments ({nargs + len(kwargs)} given)")
        given = {}
        index = 0
        while index < nargs:
            given[_DIALECT_PARAMETERS[index]] = args[index]
            index += 1
        for key, value in kwargs.items():
            if key not in _DIALECT_PARAMETERS:
                raise TypeError(f"this function got an unexpected keyword argument '{key}'")
            if key in given:
                position = _DIALECT_PARAMETERS.index(key) + 1
                raise TypeError(f"argument for function given by name ('{key}') and position ({position})")
            given[key] = value

        dialect = given.pop("dialect", _MISSING)
        if dialect is not _MISSING:
            if isinstance(dialect, str):
                dialect = get_dialect(dialect)
            if isinstance(dialect, Dialect) and len(given) == 0:
                # Dialects are immutable: the one given will do.
                return dialect

        values = {}
        for name in _DIALECT_FIELDS:
            value = given.get(name, _MISSING)
            if value is _MISSING and dialect is not _MISSING:
                # (Only a missing attribute is passed over.)
                value = getattr(dialect, name, _MISSING)
            values[name] = value

        delimiter = _char_or_none(name="delimiter", value=values["delimiter"], default=",", allow_none=False)
        doublequote = True
        if values["doublequote"] is not _MISSING:
            doublequote = bool(values["doublequote"])
        escapechar = _char_or_none(name="escapechar", value=values["escapechar"], default=None, allow_none=True)
        lineterminator = "\r\n"
        if values["lineterminator"] is not _MISSING:
            lineterminator = values["lineterminator"]
            if not isinstance(lineterminator, str):
                raise TypeError(f'"lineterminator" must be a string, not {_type_name(value=lineterminator)}')
        quotechar = _char_or_none(name="quotechar", value=values["quotechar"], default='"', allow_none=True)
        quoting = QUOTE_MINIMAL
        quoting_given = values["quoting"] is not _MISSING
        if quoting_given:
            quoting = values["quoting"]
            if type(quoting) is not int:
                raise TypeError(f'"quoting" must be an integer, not {_type_name(value=quoting)}')
            if quoting > _INT_MAX or quoting < -_INT_MAX - 1:
                raise OverflowError("Python int too large to convert to C int")
        skipinitialspace = False
        if values["skipinitialspace"] is not _MISSING:
            skipinitialspace = bool(values["skipinitialspace"])
        strict = False
        if values["strict"] is not _MISSING:
            strict = bool(values["strict"])

        if quoting < QUOTE_MINIMAL or quoting > _QUOTE_LAST:
            raise TypeError('bad "quoting" value')
        if quotechar is None and not quoting_given:
            quoting = QUOTE_NONE
        if quoting != QUOTE_NONE and quotechar is None:
            raise TypeError("quotechar must be set if quoting enabled")
        _check_char(name="delimiter", char=delimiter, lineterminator=lineterminator, allow_space=True)
        _check_char(name="escapechar", char=escapechar, lineterminator=lineterminator,
                    allow_space=not skipinitialspace)
        _check_char(name="quotechar", char=quotechar, lineterminator=lineterminator,
                    allow_space=not skipinitialspace)
        _check_chars(name1="delimiter", name2="escapechar", char1=delimiter, char2=escapechar)
        _check_chars(name1="delimiter", name2="quotechar", char1=delimiter, char2=quotechar)
        _check_chars(name1="escapechar", name2="quotechar", char1=escapechar, char2=quotechar)

        self = object.__new__(cls)
        store = object.__setattr__
        store(self, "delimiter", delimiter)
        store(self, "doublequote", doublequote)
        store(self, "escapechar", escapechar)
        store(self, "lineterminator", lineterminator)
        store(self, "quotechar", quotechar)
        store(self, "quoting", quoting)
        store(self, "skipinitialspace", skipinitialspace)
        store(self, "strict", strict)
        return self

    def __setattr__(self, name: str, value: object) -> None:
        """
            Refuses to change a parameter, as the C type's read-only members
            do.

            :param name: The attribute's name.
            :param value: The value.

            :raises: AttributeError
        """
        if name in _DIALECT_FIELDS:
            raise AttributeError(f"attribute '{name}' of '_csv.Dialect' objects is not writable")
        if not hasattr(self, "__dict__"):
            raise AttributeError(f"'_csv.Dialect' object has no attribute '{name}' and no __dict__ for setting "
                                 "new attributes")
        object.__setattr__(self, name, value)
        return

    def __delattr__(self, name: str) -> None:
        """
            Refuses to delete a parameter.

            :param name: The attribute's name.

            :raises: AttributeError
        """
        if name in _DIALECT_FIELDS:
            raise AttributeError(f"attribute '{name}' of '_csv.Dialect' objects is not writable")
        object.__delattr__(self, name)
        return

    def __reduce_ex__(self, protocol: int) -> object:
        """
            Dialects cannot be pickled or copied.

            :param protocol: The pickle protocol.

            :raises: TypeError
        """
        raise TypeError(f"cannot pickle '{type(self).__name__}' instances")


def _call_dialect(dialect: object, kwargs: dict) -> Dialect:
    """
        The Dialect for a reader, a writer or the registry: the one given
        (or the defaults) with the format parameters over it.

        :param dialect: The dialect given, or _MISSING.
        :param kwargs: The format parameters.

        :returns: The dialect.
    """
    if dialect is _MISSING:
        made = Dialect(**kwargs)
    else:
        made = Dialect(dialect, **kwargs)
    return made


def _positional(fname: str, args: tuple, least: int, most: int) -> None:
    """
        Checks a count of positional arguments as PyArg_UnpackTuple does.

        :param fname: The function's name, for the error.
        :param args: The arguments given.
        :param least: The fewest accepted.
        :param most: The most accepted.

        :raises: TypeError
    """
    nargs = len(args)
    if nargs < least:
        noun = "argument" if least == 1 else "arguments"
        raise TypeError(f"{fname} expected at least {least} {noun}, got {nargs}")
    if nargs > most:
        noun = "argument" if most == 1 else "arguments"
        raise TypeError(f"{fname} expected at most {most} {noun}, got {nargs}")
    return


def _save_field(fields: list, chars: list, unquoted: bool, quoting: int) -> None:
    """
        Adds the field read so far to a record (parse_save_field): an
        unquoted empty field is None under QUOTE_NOTNULL and QUOTE_STRINGS,
        and an unquoted field that is not empty is a float under
        QUOTE_NONNUMERIC and QUOTE_STRINGS.

        :param fields: The record's fields so far.
        :param chars: The field's text in pieces (none for an empty field), emptied here.
        :param unquoted: Whether the field had no quotes.
        :param quoting: The dialect's quoting.

        :raises: ValueError
    """
    if unquoted and len(chars) == 0 and (quoting == QUOTE_NOTNULL or quoting == QUOTE_STRINGS):
        fields.append(None)
        return
    field = "".join(chars)
    if unquoted and len(chars) != 0 and (quoting == QUOTE_NONNUMERIC or quoting == QUOTE_STRINGS):
        chars.clear()
        number = float(field)
        fields.append(number)
        return
    chars.clear()
    fields.append(field)
    return


class Reader:
    # (The C type's docstring, kept as it is.)
    __doc__ = ("CSV reader\n\nReader objects are responsible for reading and parsing tabular data\n"
               "in CSV format.\n")

    # _counts holds the lines read (line_num) and the calls of __next__;
    # _params the dialect's parameters as __next__ uses them.
    __slots__ = ("dialect", "_input_iter", "_counts", "_params")

    def __new__(cls, *args: object, **kwargs: object) -> "Reader":
        """
            Reader objects are made by reader() only.

            :param args: Ignored.
            :param kwargs: Ignored.

            :raises: TypeError
        """
        raise TypeError("cannot create '_csv.reader' instances")

    def __setattr__(self, name: str, value: object) -> None:
        """
            Refuses to change dialect or line_num, as the C type's read-only
            members do.

            :param name: The attribute's name.
            :param value: The value.

            :raises: AttributeError
        """
        if name == "dialect" or name == "line_num":
            raise AttributeError("readonly attribute")
        if not hasattr(self, "__dict__"):
            raise AttributeError(f"'_csv.reader' object has no attribute '{name}' and no __dict__ for setting "
                                 "new attributes")
        object.__setattr__(self, name, value)
        return

    def __delattr__(self, name: str) -> None:
        """
            Refuses to delete dialect or line_num.

            :param name: The attribute's name.

            :raises: AttributeError
        """
        if name == "dialect" or name == "line_num":
            raise AttributeError("readonly attribute")
        object.__delattr__(self, name)
        return

    def __reduce_ex__(self, protocol: int) -> object:
        """
            Reader objects cannot be pickled or copied.

            :param protocol: The pickle protocol.

            :raises: TypeError
        """
        raise TypeError("cannot pickle '_csv.reader' object")

    @property
    def line_num(self) -> int:
        """
            The number of lines read from the input so far.

            :returns: The count.
        """
        count = self._counts[0]
        return count

    def __iter__(self) -> "Reader":
        """
            A reader is its own iterator.

            :returns: The reader.
        """
        return self

    def __next__(self) -> list:
        """
            The next record: the fields of one or more lines of the input
            (Reader_iternext and parse_process_char).

            :returns: The record's fields.
            :raises: StopIteration, Error, ValueError
        """
        delimiter, quotechar, escapechar, quoting, doublequote, skipinitialspace, strict, splittable = self._params
        limit = _field_limit[0]
        input_iter = self._input_iter
        # Counts the calls, to notice the input's iterator reading from
        # this reader while the reader asks it for a line.
        counts = self._counts
        calls = counts[1] + 1
        counts[1] = calls

        fields = []
        # The field being read, in pieces, and its length so far.
        chars = []
        flen = 0
        state = _START_RECORD
        unquoted = False
        while True:
            exhausted = False
            line = None
            try:
                line = next(input_iter)
            except StopIteration:
                exhausted = True
            if counts[1] != calls and (not exhausted or flen != 0 or state == _IN_QUOTED_FIELD):
                raise Error("iterator has already advanced the reader")
            if exhausted:
                if flen != 0 or state == _IN_QUOTED_FIELD:
                    if strict:
                        raise Error("unexpected end of data")
                    _save_field(fields=fields, chars=chars, unquoted=unquoted, quoting=quoting)
                    flen = 0
                    break
                raise StopIteration
            if not isinstance(line, str):
                raise Error(f"iterator should return strings, not {type(line).__name__} "
                            "(the file should be opened in text mode)")
            counts[0] += 1
            linelen = len(line)

            if splittable and state == _START_RECORD and linelen <= limit:
                body = line.rstrip("\r\n")
                plain = len(body) > 0 and "\r" not in body and "\n" not in body
                if plain and quotechar is not None and quotechar in body:
                    plain = False
                if plain and escapechar is not None and escapechar in body:
                    plain = False
                if plain:
                    fields = body.split(delimiter)
                    break

            pos = 0
            while pos <= linelen:
                if pos < linelen:
                    c = line[pos]
                else:
                    c = _EOL
                pos += 1

                if state == _IN_QUOTED_FIELD and c is not _EOL and c != quotechar and c != escapechar:
                    # Everything up to the next quote or escape is the
                    # field's text: taken in one piece.
                    end = line.find(quotechar, pos)
                    if end < 0:
                        end = linelen
                    if escapechar is not None:
                        found = line.find(escapechar, pos, end)
                        if found >= 0:
                            end = found
                    if flen + end - pos + 1 > limit:
                        raise Error(f"field larger than field limit ({limit})")
                    chars.append(line[pos - 1:end])
                    flen += end - pos + 1
                    pos = end
                    continue
                if (state == _IN_FIELD and c is not _EOL and c != delimiter and c != "\n" and c != "\r"
                        and c != escapechar):
                    # The same for an unquoted field, up to the next
                    # delimiter, line ending or escape.
                    end = line.find(delimiter, pos)
                    if end < 0:
                        end = linelen
                    found = line.find("\n", pos, end)
                    if found >= 0:
                        end = found
                    found = line.find("\r", pos, end)
                    if found >= 0:
                        end = found
                    if escapechar is not None:
                        found = line.find(escapechar, pos, end)
                        if found >= 0:
                            end = found
                    if flen + end - pos + 1 > limit:
                        raise Error(f"field larger than field limit ({limit})")
                    chars.append(line[pos - 1:end])
                    flen += end - pos + 1
                    pos = end
                    continue

                if state == _IN_FIELD or (state == _AFTER_ESCAPED_CRNL and c is not _EOL):
                    # In an unquoted field.
                    if c == "\n" or c == "\r" or c is _EOL:
                        _save_field(fields=fields, chars=chars, unquoted=unquoted, quoting=quoting)
                        flen = 0
                        state = _START_RECORD if c is _EOL else _EAT_CRNL
                    elif c == escapechar:
                        state = _ESCAPED_CHAR
                    elif c == delimiter:
                        _save_field(fields=fields, chars=chars, unquoted=unquoted, quoting=quoting)
                        flen = 0
                        state = _START_FIELD
                    else:
                        # (After an escaped line ending the state stays as
                        # it is: the end of the line then ends no record.)
                        if flen >= limit:
                            raise Error(f"field larger than field limit ({limit})")
                        chars.append(c)
                        flen += 1
                elif state == _START_RECORD or state == _START_FIELD:
                    if state == _START_RECORD:
                        if c is _EOL:
                            # An empty line: an empty record.
                            continue
                        if c == "\n" or c == "\r":
                            state = _EAT_CRNL
                            continue
                        state = _START_FIELD
                    unquoted = True
                    if c == "\n" or c == "\r" or c is _EOL:
                        _save_field(fields=fields, chars=chars, unquoted=unquoted, quoting=quoting)
                        flen = 0
                        state = _START_RECORD if c is _EOL else _EAT_CRNL
                    elif c == quotechar:
                        unquoted = False
                        state = _IN_QUOTED_FIELD
                    elif c == escapechar:
                        state = _ESCAPED_CHAR
                    elif c == " " and skipinitialspace:
                        pass
                    elif c == delimiter:
                        _save_field(fields=fields, chars=chars, unquoted=unquoted, quoting=quoting)
                        flen = 0
                    else:
                        if flen >= limit:
                            raise Error(f"field larger than field limit ({limit})")
                        chars.append(c)
                        flen += 1
                        state = _IN_FIELD
                elif state == _IN_QUOTED_FIELD:
                    if c is _EOL:
                        pass
                    elif c == escapechar:
                        state = _ESCAPE_IN_QUOTED_FIELD
                    elif c == quotechar:
                        if doublequote:
                            state = _QUOTE_IN_QUOTED_FIELD
                        else:
                            state = _IN_FIELD
                    else:
                        if flen >= limit:
                            raise Error(f"field larger than field limit ({limit})")
                        chars.append(c)
                        flen += 1
                elif state == _ESCAPED_CHAR:
                    if c == "\n" or c == "\r":
                        if flen >= limit:
                            raise Error(f"field larger than field limit ({limit})")
                        chars.append(c)
                        flen += 1
                        state = _AFTER_ESCAPED_CRNL
                    else:
                        if c is _EOL:
                            c = "\n"
                        if flen >= limit:
                            raise Error(f"field larger than field limit ({limit})")
                        chars.append(c)
                        flen += 1
                        state = _IN_FIELD
                elif state == _AFTER_ESCAPED_CRNL:
                    # (Only the end of the line gets here: it changes nothing.)
                    pass
                elif state == _ESCAPE_IN_QUOTED_FIELD:
                    if c is _EOL:
                        c = "\n"
                    if flen >= limit:
                        raise Error(f"field larger than field limit ({limit})")
                    chars.append(c)
                    flen += 1
                    state = _IN_QUOTED_FIELD
                elif state == _QUOTE_IN_QUOTED_FIELD:
                    # A quote was seen in a quoted field.
                    if c == quotechar:
                        # Two quotes stand for one.
                        if flen >= limit:
                            raise Error(f"field larger than field limit ({limit})")
                        chars.append(c)
                        flen += 1
                        state = _IN_QUOTED_FIELD
                    elif c == delimiter:
                        _save_field(fields=fields, chars=chars, unquoted=unquoted, quoting=quoting)
                        flen = 0
                        state = _START_FIELD
                    elif c == "\n" or c == "\r" or c is _EOL:
                        _save_field(fields=fields, chars=chars, unquoted=unquoted, quoting=quoting)
                        flen = 0
                        state = _START_RECORD if c is _EOL else _EAT_CRNL
                    elif not strict:
                        if flen >= limit:
                            raise Error(f"field larger than field limit ({limit})")
                        chars.append(c)
                        flen += 1
                        state = _IN_FIELD
                    else:
                        raise Error(f"'{delimiter}' expected after '{quotechar}'")
                else:
                    # _EAT_CRNL
                    if c == "\n" or c == "\r":
                        pass
                    elif c is _EOL:
                        state = _START_RECORD
                    else:
                        raise Error("new-line character seen in unquoted field - do you need to open the file "
                                    "with newline=''?")

            if state == _START_RECORD:
                break
        return fields


class Writer:
    # (The C type's docstring, kept as it is.)
    __doc__ = ("CSV writer\n\nWriter objects are responsible for generating tabular data\n"
               "in CSV format from sequence input.\n")

    # _special holds the characters that make a field need quoting or
    # escaping; _plain says whether a record without them is its fields
    # joined (QUOTE_MINIMAL or QUOTE_NONE, and no empty field to quote).
    __slots__ = ("dialect", "_write", "_special", "_plain")

    def __new__(cls, *args: object, **kwargs: object) -> "Writer":
        """
            Writer objects are made by writer() only.

            :param args: Ignored.
            :param kwargs: Ignored.

            :raises: TypeError
        """
        raise TypeError("cannot create '_csv.writer' instances")

    def __setattr__(self, name: str, value: object) -> None:
        """
            Refuses to change dialect, as the C type's read-only member
            does.

            :param name: The attribute's name.
            :param value: The value.

            :raises: AttributeError
        """
        if name == "dialect":
            raise AttributeError("readonly attribute")
        if not hasattr(self, "__dict__"):
            raise AttributeError(f"'_csv.writer' object has no attribute '{name}' and no __dict__ for setting "
                                 "new attributes")
        object.__setattr__(self, name, value)
        return

    def __delattr__(self, name: str) -> None:
        """
            Refuses to delete dialect.

            :param name: The attribute's name.

            :raises: AttributeError
        """
        if name == "dialect":
            raise AttributeError("readonly attribute")
        object.__delattr__(self, name)
        return

    def __reduce_ex__(self, protocol: int) -> object:
        """
            Writer objects cannot be pickled or copied.

            :param protocol: The pickle protocol.

            :raises: TypeError
        """
        raise TypeError("cannot pickle '_csv.writer' object")

    def _field_text(self, text: object, quoted: bool) -> str:
        """
            One field as it is written (join_append_data): quoted when asked
            or when a character needs it, with the characters that need it
            escaped or doubled.

            :param text: The field's text, or None for no data.
            :param quoted: Whether the field is quoted whatever it holds.

            :returns: The field's text in the record.
            :raises: Error
        """
        dialect = self.dialect
        quotechar = dialect.quotechar
        body = ""
        if (text is None or len(text) == 0) and dialect.delimiter == " " and dialect.skipinitialspace:
            # A reader would skip the delimiter after an empty field.
            quoting = dialect.quoting
            if quoting == QUOTE_NONE or (text is None and (quoting == QUOTE_STRINGS or quoting == QUOTE_NOTNULL)):
                raise Error("empty field must be quoted if delimiter is a space and skipinitialspace is true")
            quoted = True
        if text is not None and len(text) > 0:
            special = False
            for char in self._special:
                if char in text:
                    special = True
                    break
            if not special:
                body = text
            else:
                delimiter = dialect.delimiter
                escapechar = dialect.escapechar
                lineterminator = dialect.lineterminator
                quoting = dialect.quoting
                doublequote = dialect.doublequote
                out = []
                for c in text:
                    if (c == delimiter or c == escapechar or c == quotechar or c == "\n" or c == "\r"
                            or c in lineterminator):
                        want_escape = False
                        if quoting == QUOTE_NONE:
                            want_escape = True
                        else:
                            if c == quotechar:
                                if doublequote:
                                    out.append(quotechar)
                                else:
                                    want_escape = True
                            elif c == escapechar:
                                want_escape = True
                            if not want_escape:
                                quoted = True
                        if want_escape:
                            if escapechar is None:
                                raise Error("need to escape, but no escapechar set")
                            out.append(escapechar)
                    out.append(c)
                body = "".join(out)
        if quoted:
            body = quotechar + body + quotechar
        return body

    def writerow(self, row: object, /) -> object:
        # (The C method's docstring, kept as it is.)
        dialect = self.dialect
        quoting = dialect.quoting
        failed = False
        fields = None
        try:
            fields = iter(row)
        except TypeError:
            failed = True
        if failed:
            raise Error(f"iterable expected, not {type(row).__name__}")

        if self._plain:
            # None is written as an empty field in these quoting modes.
            texts = []
            try:
                for field in fields:
                    if isinstance(field, str):
                        texts.append(field)
                    elif field is None:
                        texts.append("")
                    else:
                        texts.append(str(field))
            except BaseException:
                # An earlier field's own error comes first, as when the
                # fields are written one by one.
                for text in texts:
                    self._field_text(text=text, quoted=False)
                raise
            count = len(texts)
            if count > 1 or (count == 1 and len(texts[0]) > 0):
                delimiter = dialect.delimiter
                joined = delimiter.join(texts)
                clean = joined.count(delimiter) == count - 1
                if clean:
                    for char in self._special:
                        if char != delimiter and char in joined:
                            clean = False
                            break
                if clean:
                    result = self._write(joined + dialect.lineterminator)
                    return result
            fields = texts

        parts = []
        null_field = False
        for field in fields:
            if quoting == QUOTE_NONNUMERIC:
                quoted = not _is_number(value=field)
            elif quoting == QUOTE_ALL:
                quoted = True
            elif quoting == QUOTE_STRINGS:
                quoted = isinstance(field, str)
            elif quoting == QUOTE_NOTNULL:
                quoted = field is not None
            else:
                quoted = False
            null_field = field is None
            if isinstance(field, str):
                text = field
            elif null_field:
                text = None
            else:
                text = str(field)
            part = self._field_text(text=text, quoted=quoted)
            parts.append(part)

        if len(parts) == 1 and len(parts[0]) == 0:
            # A record of one empty field would be an empty line.
            if quoting == QUOTE_NONE or (null_field and (quoting == QUOTE_STRINGS or quoting == QUOTE_NOTNULL)):
                raise Error("single empty field record must be quoted")
            parts[0] = self._field_text(text=None, quoted=True)

        line = dialect.delimiter.join(parts) + dialect.lineterminator
        result = self._write(line)
        return result

    def writerows(self, rows: object, /) -> None:
        # (The C method's docstring, kept as it is.)
        for row in iter(rows):
            Writer.writerow(self, row)
        return


Reader.__name__ = "reader"
Reader.__qualname__ = "reader"
Writer.__name__ = "writer"
Writer.__qualname__ = "writer"
Writer.writerow.__doc__ = ("Construct and write a CSV record from an iterable of fields.\n\n"
                           "Non-string elements will be converted to string.")
Writer.writerows.__doc__ = ("Construct and write a series of iterables to a csv file.\n\n"
                            "Non-string elements will be converted to string.")


def _is_number(value: object) -> bool:
    """
        Whether a value is a number as C's PyNumber_Check has it: its type
        has __index__, __int__ or __float__, or it is a complex.

        :param value: The value.

        :returns: Whether it is a number.
    """
    cls = type(value)
    result = (hasattr(cls, "__index__") or hasattr(cls, "__int__") or hasattr(cls, "__float__")
              or isinstance(value, complex))
    return result


def reader(*args: object, **kwargs: object) -> Reader:
    # (The C function's docstring is set below.)
    _positional(fname="reader", args=args, least=1, most=2)
    input_iter = iter(args[0])
    dialect = _MISSING
    if len(args) == 2:
        dialect = args[1]
    made = _call_dialect(dialect=dialect, kwargs=kwargs)
    quoting = made.quoting
    quotechar = made.quotechar
    if quoting == QUOTE_NONE:
        # No character starts or ends a quoted field.
        quotechar = None
    # Whether a line without quotes or escapes can be split at its
    # delimiters in one step.
    splittable = (not made.skipinitialspace and quoting != QUOTE_NONNUMERIC and quoting != QUOTE_STRINGS
                  and quoting != QUOTE_NOTNULL)
    params = (made.delimiter, quotechar, made.escapechar, quoting, made.doublequote, made.skipinitialspace,
              made.strict, splittable)
    self = object.__new__(Reader)
    object.__setattr__(self, "_input_iter", input_iter)
    object.__setattr__(self, "dialect", made)
    object.__setattr__(self, "_counts", [0, 0])
    object.__setattr__(self, "_params", params)
    return self


def writer(*args: object, **kwargs: object) -> Writer:
    # (The C function's docstring is set below.)
    _positional(fname="writer", args=args, least=1, most=2)
    write = getattr(args[0], "write", None)
    if write is None or not callable(write):
        raise TypeError('argument 1 must have a "write" method')
    dialect = _MISSING
    if len(args) == 2:
        dialect = args[1]
    made = _call_dialect(dialect=dialect, kwargs=kwargs)
    # The characters that make a field need quoting or escaping.
    special = {made.delimiter, "\n", "\r"}
    if made.escapechar is not None:
        special.add(made.escapechar)
    if made.quotechar is not None:
        special.add(made.quotechar)
    for char in made.lineterminator:
        special.add(char)
    plain = ((made.quoting == QUOTE_MINIMAL or made.quoting == QUOTE_NONE)
             and not (made.delimiter == " " and made.skipinitialspace))
    self = object.__new__(Writer)
    object.__setattr__(self, "_write", write)
    object.__setattr__(self, "_special", tuple(special))
    object.__setattr__(self, "_plain", plain)
    object.__setattr__(self, "dialect", made)
    return self


def register_dialect(*args: object, **kwargs: object) -> None:
    # (The C function's docstring is set below.)
    _positional(fname="register_dialect", args=args, least=1, most=2)
    name = args[0]
    if not isinstance(name, str):
        raise TypeError("dialect name must be a string")
    dialect = _MISSING
    if len(args) == 2:
        dialect = args[1]
    made = _call_dialect(dialect=dialect, kwargs=kwargs)
    _dialects[name] = made
    return


def unregister_dialect(name: object) -> None:
    # (The C function's docstring is set below.)
    if name not in _dialects:
        raise Error("unknown dialect")
    del _dialects[name]
    return


def get_dialect(name: object) -> Dialect:
    # (The C function's docstring is set below.)
    found = _dialects.get(name, _MISSING)
    if found is _MISSING:
        raise Error("unknown dialect")
    return found


def list_dialects() -> list:
    # (The C function's docstring is set below.)
    names = list(_dialects)
    return names


def field_size_limit(new_limit: object = _MISSING) -> int:
    # (The C function's docstring is set below.)
    old_limit = _field_limit[0]
    if new_limit is not _MISSING:
        if type(new_limit) is not int:
            raise TypeError("limit must be an integer")
        if new_limit > _LONG_MAX or new_limit < -_LONG_MAX - 1:
            raise OverflowError("Python int too large to convert to C ssize_t")
        _field_limit[0] = new_limit
    return old_limit


reader.__doc__ = (
    "Return a reader object that will process lines from the given iterable.\n\n"
    'The "iterable" argument can be any object that returns a line\n'
    "of input for each iteration, such as a file object or a list.  The\n"
    'optional "dialect" argument defines a CSV dialect.  The function\n'
    "also accepts optional keyword arguments which override settings\n"
    "provided by the dialect.\n\n"
    "The returned object is an iterator.  Each iteration returns a row\n"
    "of the CSV file (which can span multiple input lines).\n")
writer.__doc__ = (
    "Return a writer object that will write user data on the given file object.\n\n"
    'The "fileobj" argument can be any object that supports the file API.\n'
    'The optional "dialect" argument defines a CSV dialect.  The function\n'
    "also accepts optional keyword arguments which override settings\n"
    "provided by the dialect.\n")
register_dialect.__doc__ = (
    "Create a mapping from a string name to a CVS dialect.\n\n"
    'The optional "dialect" argument specifies the base dialect instance\n'
    "or the name of the registered dialect.  The function also accepts\n"
    "optional keyword arguments which override settings provided by the\n"
    "dialect.\n")
unregister_dialect.__doc__ = "Delete the name/dialect mapping associated with a string name."
get_dialect.__doc__ = "Return the dialect instance associated with name."
list_dialects.__doc__ = "Return a list of all known dialect names."
field_size_limit.__doc__ = (
    "Sets an upper limit on parsed fields.\n\n"
    "Returns old limit. If limit is not given, no new limit is set and\n"
    "the old limit is returned")

__doc__ = "CSV parsing and writing.\n"
