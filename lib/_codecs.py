"""
    loup-python's version of CPython's C module _codecs
    (Modules/_codecsmodule.c, with the registries of Python/codecs.c),
    which CPython's codecs module and encodings package are built on: the
    registries of codec search functions and error handlers, and the
    functions of the built-in codecs.

    The UTF-8, UTF-16, UTF-32, Latin-1 and ASCII conversions run in
    loup-python's native str.encode and bytes.decode, which apply the
    strict, ignore, replace, backslashreplace and xmlcharrefreplace
    handlers themselves. This module adds what CPython's C codecs do
    around them: partial input (final=False), byte order marks, and error
    handlers registered with register_error(). The charmap, escape and
    UTF-7 codecs are written here in full. str.encode and bytes.decode
    call _encode_text and _decode_text here for an encoding they do not
    know, or an error handler they cannot apply.

    The native codecs also apply surrogateescape and surrogatepass; the
    handlers here are CPython's for the other codecs and for direct calls.
    namereplace and \\N{...} escapes use the unicodedata module.
"""

from _loup import builtin_function as _builtin_function

# ---------------------------------------------------------------- registry

# The codec search functions, in the order they were registered.
_search_functions = []

# The codecs found so far, by normalized encoding name.
_search_cache = {}

# The error handlers by name, the built-in ones included.
_error_handlers = {}

# The error handlers _unregister_error() refuses to remove.
_BUILTIN_ERRORS = ("strict", "ignore", "replace", "xmlcharrefreplace", "backslashreplace",
                   "namereplace", "surrogateescape", "surrogatepass")

# The error handlers the native decoders and encoders apply themselves.
_NATIVE_DECODE_ERRORS = ("strict", "ignore", "replace", "backslashreplace", "surrogateescape",
                         "surrogatepass")
_NATIVE_ENCODE_ERRORS = ("strict", "ignore", "replace", "backslashreplace", "xmlcharrefreplace",
                         "surrogateescape", "surrogatepass")

# codecs.lookup() keys: ASCII letters in lower case, spaces as hyphens.
_LOOKUP_KEY = {ord(" "): "-"}
for _code in range(ord("A"), ord("Z") + 1):
    _LOOKUP_KEY[_code] = chr(_code + 32)

# Whether the encodings package has been imported, which registers the
# search function every lookup tries first (CPython imports it at startup).
_registry_ready = False

# The value of an argument that was not given.
_MISSING = object()


def _init_registry() -> None:
    """
        Imports the encodings package the first time a codec is looked up or
        a search function registered, so that its search function comes
        first, as in CPython. Without the package only the registered
        search functions are searched.
    """
    global _registry_ready
    if _registry_ready is True:
        return
    _registry_ready = True
    try:
        import encodings
    except ModuleNotFoundError as exc:
        if exc.name != "encodings":
            raise
    return


# ---------------------------------------------------------------- arguments


def _check_positional(name: str, args: tuple, kwargs: dict, low: int, high: int) -> None:
    """
        Checks the arguments of a function that takes positional arguments
        only, with CPython's messages.

        :param name: The function's name.
        :param args: The positional arguments.
        :param kwargs: The keyword arguments (there must be none).
        :param low: The fewest arguments allowed.
        :param high: The most arguments allowed.

        :raises: TypeError
    """
    if len(kwargs) > 0:
        err_msg = f"_codecs.{name}() takes no keyword arguments"
        raise TypeError(err_msg)
    count = len(args)
    if count >= low and count <= high:
        return
    if low == high:
        limit = low
        qualifier = ""
    elif count < low:
        limit = low
        qualifier = "at least "
    else:
        limit = high
        qualifier = "at most "
    plural = "" if limit == 1 else "s"
    err_msg = f"{name} expected {qualifier}{limit} argument{plural}, got {count}"
    raise TypeError(err_msg)


def _single_argument(name: str, args: tuple, kwargs: dict) -> object:
    """
        The argument of a function that takes exactly one, checked with
        CPython's messages.

        :param name: The function's name.
        :param args: The positional arguments.
        :param kwargs: The keyword arguments (there must be none).

        :returns: The argument.
        :raises: TypeError
    """
    if len(kwargs) > 0:
        err_msg = f"_codecs.{name}() takes no keyword arguments"
        raise TypeError(err_msg)
    if len(args) != 1:
        err_msg = f"_codecs.{name}() takes exactly one argument ({len(args)} given)"
        raise TypeError(err_msg)
    result = args[0]
    return result


def _keyword_arguments(name: str, args: tuple, kwargs: dict, names: tuple, required: int) -> list:
    """
        The arguments of a function whose parameters may be given by
        position or by name, checked with CPython's messages.

        :param name: The function's name.
        :param args: The positional arguments.
        :param kwargs: The keyword arguments.
        :param names: The parameter names.
        :param required: How many leading parameters must be given.

        :returns: The values, with _MISSING for those not given.
        :raises: TypeError
    """
    total = len(args) + len(kwargs)
    if total > len(names):
        plural = "" if len(names) == 1 else "s"
        err_msg = f"{name}() takes at most {len(names)} argument{plural} ({total} given)"
        raise TypeError(err_msg)
    values = list(args)
    while len(values) < len(names):
        values.append(_MISSING)
    for key, value in kwargs.items():
        if key not in names:
            err_msg = f"{name}() got an unexpected keyword argument '{key}'"
            raise TypeError(err_msg)
        index = names.index(key)
        if index < len(args):
            err_msg = f"argument for {name}() given by name ('{key}') and position ({index + 1})"
            raise TypeError(err_msg)
        values[index] = value
    for index in range(required):
        if values[index] is _MISSING:
            err_msg = f"{name}() missing required argument '{names[index]}' (pos {index + 1})"
            raise TypeError(err_msg)
    return values


def _errors_argument(name: str, args: tuple, index: int) -> str:
    """
        The errors argument of a codec function: a handler name, or None
        for strict.

        :param name: The function's name.
        :param args: The positional arguments.
        :param index: The argument's position.

        :returns: The handler name.
        :raises: TypeError
    """
    if index >= len(args):
        return "strict"
    errors = args[index]
    if errors is None:
        return "strict"
    if isinstance(errors, str):
        return errors
    err_msg = f"{name}() argument {index + 1} must be str or None, not {_type_name(value=errors)}"
    raise TypeError(err_msg)


def _text_argument(name: str, value: object) -> str:
    """
        The text argument of an encoder.

        :param name: The function's name.
        :param value: The argument.

        :returns: The text.
        :raises: TypeError
    """
    if isinstance(value, str):
        return value
    err_msg = f"{name}() argument 1 must be str, not {_type_name(value=value)}"
    raise TypeError(err_msg)


def _bytes_argument(value: object) -> bytes:
    """
        The data argument of a decoder: any bytes-like object.

        :param value: The argument.

        :returns: The data as bytes.
        :raises: TypeError
    """
    if type(value) is bytes:
        return value
    if isinstance(value, (bytes, bytearray, memoryview)):
        result = bytes(value)
        return result
    err_msg = f"a bytes-like object is required, not '{type(value).__name__}'"
    raise TypeError(err_msg)


def _bytes_or_text_argument(value: object) -> bytes:
    """
        The data argument of a decoder that also takes text (as UTF-8).

        :param value: The argument.

        :returns: The data as bytes.
        :raises: TypeError
    """
    if isinstance(value, str):
        result = value.encode("utf-8")
        return result
    result = _bytes_argument(value=value)
    return result


def _flag_argument(args: tuple, index: int, default: bool) -> bool:
    """
        A true-or-false argument (final), which may be any object.

        :param args: The positional arguments.
        :param index: The argument's position.
        :param default: The value when it is not given.

        :returns: The flag.
    """
    if index >= len(args):
        return default
    result = bool(args[index])
    return result


def _int_argument(value: object) -> int:
    """
        An integer argument (byteorder): an int, or an object with
        __index__.

        :param value: The argument.

        :returns: The integer.
        :raises: TypeError
    """
    if isinstance(value, int):
        result = int(value)
        return result
    index = getattr(type(value), "__index__", None)
    if index is None:
        err_msg = f"'{type(value).__name__}' object cannot be interpreted as an integer"
        raise TypeError(err_msg)
    result = index(value)
    return result


def _type_name(value: object) -> str:
    """
        A value's type as CPython's argument errors name it ("None" for
        None).

        :param value: The value.

        :returns: The name.
    """
    if value is None:
        return "None"
    result = type(value).__name__
    return result


# ------------------------------------------------------------ error handlers


def _cannot_handle(exc: object) -> TypeError:
    """
        The error a handler raises for an exception it cannot handle.

        :param exc: What the handler was given.

        :returns: The TypeError to raise.
    """
    err_msg = f"don't know how to handle {type(exc).__name__} in error callback"
    result = TypeError(err_msg)
    return result


def _error_span(exc: object) -> tuple:
    """
        The start and end of a UnicodeError, kept inside its object as
        CPython's PyUnicode*Error_GetStart and GetEnd keep them.

        :param exc: The UnicodeEncodeError, UnicodeDecodeError or
            UnicodeTranslateError.

        :returns: (start, end).
    """
    size = len(exc.object)
    start = exc.start
    if start < 0:
        start = 0
    if start >= size:
        start = 0 if size == 0 else size - 1
    end = exc.end
    if end < 1:
        end = 1
    if end > size:
        end = size
    result = (start, end)
    return result


def _escape_code_point(code: int) -> str:
    """
        A code point as backslashreplace writes it.

        :param code: The code point.

        :returns: \\xhh, \\uhhhh or \\Uhhhhhhhh.
    """
    if code < 0x100:
        result = f"\\x{code:02x}"
        return result
    if code < 0x10000:
        result = f"\\u{code:04x}"
        return result
    result = f"\\U{code:08x}"
    return result


def _strict_errors(exc: object) -> tuple:
    """
        The strict error handler: raises the exception it is given.

        :param exc: The exception.

        :raises: The exception, or TypeError for something that is not one.
    """
    if isinstance(exc, BaseException):
        raise exc
    raise TypeError("codec must pass exception instance")


def _ignore_errors(exc: object) -> tuple:
    """
        The ignore error handler: leaves out what could not be converted.

        :param exc: The UnicodeError.

        :returns: ("", where to go on).
        :raises: TypeError
    """
    if not isinstance(exc, (UnicodeEncodeError, UnicodeDecodeError, UnicodeTranslateError)):
        raise _cannot_handle(exc=exc)
    start, end = _error_span(exc=exc)
    result = ("", end)
    return result


def _replace_errors(exc: object) -> tuple:
    """
        The replace error handler: "?" for each character an encoder could
        not convert, one U+FFFD for what a decoder could not.

        :param exc: The UnicodeError.

        :returns: (replacement, where to go on).
        :raises: TypeError
    """
    if isinstance(exc, UnicodeEncodeError):
        start, end = _error_span(exc=exc)
        result = ("?" * max(end - start, 0), end)
        return result
    if isinstance(exc, UnicodeDecodeError):
        start, end = _error_span(exc=exc)
        result = ("\ufffd", end)
        return result
    if isinstance(exc, UnicodeTranslateError):
        start, end = _error_span(exc=exc)
        result = ("\ufffd" * max(end - start, 0), end)
        return result
    raise _cannot_handle(exc=exc)


def _xmlcharrefreplace_errors(exc: object) -> tuple:
    """
        The xmlcharrefreplace error handler: an XML character reference for
        each character an encoder could not convert.

        :param exc: The UnicodeEncodeError.

        :returns: (replacement, where to go on).
        :raises: TypeError
    """
    if not isinstance(exc, UnicodeEncodeError):
        raise _cannot_handle(exc=exc)
    start, end = _error_span(exc=exc)
    parts = [f"&#{ord(ch)};" for ch in exc.object[start:end]]
    result = ("".join(parts), end)
    return result


def _backslashreplace_errors(exc: object) -> tuple:
    """
        The backslashreplace error handler: a Python escape for each
        character or byte that could not be converted.

        :param exc: The UnicodeError.

        :returns: (replacement, where to go on).
        :raises: TypeError
    """
    if isinstance(exc, UnicodeDecodeError):
        start, end = _error_span(exc=exc)
        parts = [f"\\x{byte:02x}" for byte in exc.object[start:end]]
        result = ("".join(parts), end)
        return result
    if isinstance(exc, (UnicodeEncodeError, UnicodeTranslateError)):
        start, end = _error_span(exc=exc)
        parts = [_escape_code_point(code=ord(ch)) for ch in exc.object[start:end]]
        result = ("".join(parts), end)
        return result
    raise _cannot_handle(exc=exc)


def _namereplace_errors(exc: object) -> tuple:
    """
        The namereplace error handler: \\N{name} for each character an
        encoder could not convert, or its backslash escape when it has no
        name. Like CPython's, it names characters through unicodedata's
        _ucnhash_CAPI, which also names the private-use code points
        unicodedata stands for name aliases and named sequences with.

        :param exc: The UnicodeEncodeError.

        :returns: (replacement, where to go on).
        :raises: TypeError
    """
    if not isinstance(exc, UnicodeEncodeError):
        raise _cannot_handle(exc=exc)
    from unicodedata import _ucnhash_CAPI
    start, end = _error_span(exc=exc)
    parts = []
    for ch in exc.object[start:end]:
        name = _ucnhash_CAPI.getname(ord(ch), True)
        if name is None:
            parts.append(_escape_code_point(code=ord(ch)))
        else:
            parts.append("\\N{" + name + "}")
    result = ("".join(parts), end)
    return result


def _standard_encoding(name: object) -> tuple:
    """
        The UTF codec an exception's encoding names, as CPython's
        get_standard_encoding reads it for surrogatepass.

        :param name: The encoding attribute.

        :returns: (width, little-endian): width 1 for UTF-8, 2 for UTF-16, 4
            for UTF-32, 0 for any other codec.
    """
    if not isinstance(name, str):
        result = (0, True)
        return result
    key = name.lower()
    if key.startswith("utf") is False:
        result = (0, True)
        return result
    key = key[3:]
    if key.startswith("-") or key.startswith("_"):
        key = key[1:]
    table = {"8": (1, True), "16": (2, True), "16-le": (2, True), "16le": (2, True), "16_le": (2, True),
             "16-be": (2, False), "16be": (2, False), "16_be": (2, False),
             "32": (4, True), "32-le": (4, True), "32le": (4, True), "32_le": (4, True),
             "32-be": (4, False), "32be": (4, False), "32_be": (4, False)}
    result = table.get(key, (0, True))
    return result


def _surrogateescape(exc: object) -> tuple:
    """
        The surrogateescape error handler (PEP 383): an encoder writes
        U+DC80..U+DCFF as the bytes 0x80..0xFF, a decoder reads up to four
        bytes from 0x80 on as U+DC80..U+DCFF.

        :param exc: The UnicodeError.

        :returns: (replacement, where to go on).
        :raises: The exception, or TypeError.
    """
    if isinstance(exc, UnicodeEncodeError):
        start, end = _error_span(exc=exc)
        out = []
        for ch in exc.object[start:end]:
            code = ord(ch)
            if code < 0xDC80 or code > 0xDCFF:
                raise exc
            out.append(code - 0xDC00)
        result = (bytes(out), end)
        return result
    if isinstance(exc, UnicodeDecodeError):
        start, end = _error_span(exc=exc)
        data = exc.object
        parts = []
        consumed = 0
        while consumed < 4 and consumed < end - start:
            byte = data[start + consumed]
            if byte < 128:
                break
            parts.append(chr(0xDC00 + byte))
            consumed = consumed + 1
        if consumed == 0:
            raise exc
        result = ("".join(parts), start + consumed)
        return result
    raise _cannot_handle(exc=exc)


def _surrogatepass(exc: object) -> tuple:
    """
        The surrogatepass error handler: a UTF-8, UTF-16 or UTF-32 encoder
        writes lone surrogates as any other code point, and a decoder reads
        one back.

        :param exc: The UnicodeError.

        :returns: (replacement, where to go on).
        :raises: The exception, or TypeError.
    """
    if isinstance(exc, UnicodeEncodeError):
        start, end = _error_span(exc=exc)
        width, little = _standard_encoding(name=exc.encoding)
        if width == 0:
            raise exc
        out = bytearray()
        for ch in exc.object[start:end]:
            code = ord(ch)
            if code < 0xD800 or code > 0xDFFF:
                raise exc
            if width == 1:
                out += bytes((0xE0 | (code >> 12), 0x80 | ((code >> 6) & 0x3F), 0x80 | (code & 0x3F)))
            else:
                order = "little" if little is True else "big"
                out += code.to_bytes(width, order)
        result = (bytes(out), end)
        return result
    if isinstance(exc, UnicodeDecodeError):
        start, end = _error_span(exc=exc)
        width, little = _standard_encoding(name=exc.encoding)
        if width == 0:
            raise exc
        data = exc.object
        size = 3 if width == 1 else width
        code = 0
        if len(data) - start >= size:
            piece = data[start:start + size]
            if width == 1:
                if (piece[0] & 0xF0) == 0xE0 and (piece[1] & 0xC0) == 0x80 and (piece[2] & 0xC0) == 0x80:
                    code = ((piece[0] & 0x0F) << 12) + ((piece[1] & 0x3F) << 6) + (piece[2] & 0x3F)
            else:
                order = "little" if little is True else "big"
                code = int.from_bytes(piece, order)
        if code < 0xD800 or code > 0xDFFF:
            raise exc
        result = (chr(code), start + size)
        return result
    raise _cannot_handle(exc=exc)


_error_handlers["strict"] = _builtin_function(_strict_errors, "strict_errors")
_error_handlers["ignore"] = _builtin_function(_ignore_errors, "ignore_errors")
_error_handlers["replace"] = _builtin_function(_replace_errors, "replace_errors")
_error_handlers["xmlcharrefreplace"] = _builtin_function(_xmlcharrefreplace_errors, "xmlcharrefreplace_errors")
_error_handlers["backslashreplace"] = _builtin_function(_backslashreplace_errors, "backslashreplace_errors")
_error_handlers["namereplace"] = _builtin_function(_namereplace_errors, "namereplace_errors")
_error_handlers["surrogateescape"] = _builtin_function(_surrogateescape, "surrogateescape")
_error_handlers["surrogatepass"] = _builtin_function(_surrogatepass, "surrogatepass")


def _find_error_handler(name: str) -> object:
    """
        The error handler registered under a name.

        :param name: The name.

        :returns: The handler.
        :raises: LookupError
    """
    handler = _error_handlers.get(name)
    if handler is None:
        err_msg = f"unknown error handler name '{name}'"
        raise LookupError(err_msg)
    return handler


def _call_decode_handler(errors: str, encoding: str, data: bytes, start: int, end: int,
                         reason: str) -> tuple:
    """
        Calls a decoding error handler as CPython's decoders do.

        :param errors: The handler's name.
        :param encoding: The codec name the UnicodeDecodeError names.
        :param data: All of the input.
        :param start: Where the undecodable bytes start.
        :param end: Where they end.
        :param reason: Why they could not be decoded.

        :returns: (replacement text, position to go on from).
        :raises: TypeError, IndexError, LookupError
    """
    handler = _find_error_handler(name=errors)
    exc = UnicodeDecodeError(encoding, data, start, end, reason)
    outcome = handler(exc)
    if not isinstance(outcome, tuple) or len(outcome) != 2 or not isinstance(outcome[0], str) \
            or not isinstance(outcome[1], int):
        raise TypeError("decoding error handler must return (str, int) tuple")
    replacement, position = outcome
    size = len(data)
    if position < 0:
        position = size + position
    if position < 0 or position > size:
        err_msg = f"position {position} from error handler out of bounds"
        raise IndexError(err_msg)
    result = (replacement, position)
    return result


def _call_encode_handler(errors: str, encoding: str, text: str, start: int, end: int,
                         reason: str) -> tuple:
    """
        Calls an encoding error handler as CPython's encoders do.

        :param errors: The handler's name.
        :param encoding: The codec name the UnicodeEncodeError names.
        :param text: All of the input.
        :param start: Where the unencodable characters start.
        :param end: Where they end.
        :param reason: Why they could not be encoded.

        :returns: (replacement text or bytes, position to go on from).
        :raises: TypeError, IndexError, LookupError
    """
    handler = _find_error_handler(name=errors)
    exc = UnicodeEncodeError(encoding, text, start, end, reason)
    outcome = handler(exc)
    if not isinstance(outcome, tuple) or len(outcome) != 2 or not isinstance(outcome[0], (str, bytes)) \
            or not isinstance(outcome[1], int):
        raise TypeError("encoding error handler must return (str/bytes, int) tuple")
    replacement, position = outcome
    size = len(text)
    if position < 0:
        position = size + position
    if position < 0 or position > size:
        err_msg = f"position {position} from error handler out of bounds"
        raise IndexError(err_msg)
    result = (replacement, position)
    return result


def register_error(*args: object, **kwargs: object) -> None:
    """
        register_error(errors, handler): registers an error handler, a
        function of a UnicodeError returning (replacement, position), under
        a name codecs then accept as errors.
    """
    _check_positional(name="register_error", args=args, kwargs=kwargs, low=2, high=2)
    name, handler = args
    if not isinstance(name, str):
        err_msg = f"register_error() argument 1 must be str, not {_type_name(value=name)}"
        raise TypeError(err_msg)
    if not callable(handler):
        raise TypeError("handler must be callable")
    _error_handlers[name] = handler
    return


def lookup_error(*args: object, **kwargs: object) -> object:
    """
        lookup_error(name): the error handler registered under name.
    """
    name = _single_argument(name="lookup_error", args=args, kwargs=kwargs)
    if not isinstance(name, str):
        err_msg = f"lookup_error() argument must be str, not {_type_name(value=name)}"
        raise TypeError(err_msg)
    result = _find_error_handler(name=name)
    return result


def _unregister_error(*args: object, **kwargs: object) -> bool:
    """
        _unregister_error(errors): removes an error handler registered with
        register_error(); the built-in ones cannot be removed.

        :returns: Whether one was registered under that name.
    """
    name = _single_argument(name="_unregister_error", args=args, kwargs=kwargs)
    if not isinstance(name, str):
        err_msg = f"_unregister_error() argument must be str, not {_type_name(value=name)}"
        raise TypeError(err_msg)
    if name in _BUILTIN_ERRORS:
        err_msg = f"cannot un-register built-in error handler '{name}'"
        raise ValueError(err_msg)
    if name not in _error_handlers:
        return False
    del _error_handlers[name]
    return True


# ---------------------------------------------------------------- the registry


def register(*args: object, **kwargs: object) -> None:
    """
        register(search_function): registers a codec search function, which
        is called with a normalized encoding name and returns a CodecInfo,
        or None when it does not know the encoding.
    """
    search = _single_argument(name="register", args=args, kwargs=kwargs)
    if not callable(search):
        raise TypeError("argument must be callable")
    _init_registry()
    _search_functions.append(search)
    return


def unregister(*args: object, **kwargs: object) -> None:
    """
        unregister(search_function): removes a codec search function, and
        forgets the codecs found so far.
    """
    search = _single_argument(name="unregister", args=args, kwargs=kwargs)
    for index in range(len(_search_functions)):
        if _search_functions[index] is search:
            _search_cache.clear()
            del _search_functions[index]
            return
    return


def _lookup(encoding: str) -> object:
    """
        The codec for an encoding, from the search functions.

        :param encoding: The encoding name.

        :returns: Its CodecInfo (or 4-tuple).
        :raises: LookupError, TypeError, ValueError
    """
    if "\x00" in encoding:
        raise ValueError("embedded null character")
    _init_registry()
    key = encoding.translate(_LOOKUP_KEY)
    cached = _search_cache.get(key)
    if cached is not None:
        return cached
    for search in list(_search_functions):
        found = search(key)
        if found is None:
            continue
        if not isinstance(found, tuple) or len(found) != 4:
            raise TypeError("codec search functions must return 4-tuples")
        _search_cache[key] = found
        return found
    err_msg = f"unknown encoding: {encoding}"
    raise LookupError(err_msg)


def lookup(*args: object, **kwargs: object) -> object:
    """
        lookup(encoding): the CodecInfo of an encoding, from the registered
        search functions.
    """
    encoding = _single_argument(name="lookup", args=args, kwargs=kwargs)
    if not isinstance(encoding, str):
        err_msg = f"lookup() argument must be str, not {_type_name(value=encoding)}"
        raise TypeError(err_msg)
    result = _lookup(encoding=encoding)
    return result


def _normalize_encoding(*args: object, **kwargs: object) -> str:
    """
        _normalize_encoding(encoding): an encoding name as the encodings
        package names its modules: each run of characters other than ASCII
        letters, digits and dots becomes one underscore, and none is left at
        either end.
    """
    values = _keyword_arguments(name="_normalize_encoding", args=args, kwargs=kwargs,
                                names=("encoding",), required=1)
    encoding = values[0]
    if not isinstance(encoding, str):
        err_msg = f"_normalize_encoding() argument 'encoding' must be str, not {_type_name(value=encoding)}"
        raise TypeError(err_msg)
    chars = []
    pending = False
    for ch in encoding:
        if ("a" <= ch <= "z") or ("A" <= ch <= "Z") or ("0" <= ch <= "9") or ch == ".":
            if pending is True and len(chars) > 0:
                chars.append("_")
            chars.append(ch)
            pending = False
        else:
            pending = True
    result = "".join(chars)
    return result


def _call_codec(function: object, obj: object, errors: object, operation: str, encoding: str) -> object:
    """
        Calls a codec's encoder or decoder, adding CPython's note to an
        exception it raises.

        :param function: The encoder or decoder.
        :param obj: What to convert.
        :param errors: The error handler name, or None to leave it out.
        :param operation: "encoding" or "decoding".
        :param encoding: The encoding name, for the note.

        :returns: What the function returned.
    """
    try:
        if errors is None:
            outcome = function(obj)
        else:
            outcome = function(obj, errors)
    except Exception as exc:
        exc.add_note(f"{operation} with '{encoding}' codec failed")
        raise
    return outcome


def _codec_arguments(name: str, args: tuple, kwargs: dict) -> tuple:
    """
        The arguments of encode() and decode(): obj, encoding='utf-8',
        errors='strict', by position or by name.

        :param name: "encode" or "decode".
        :param args: The positional arguments.
        :param kwargs: The keyword arguments.

        :returns: (obj, encoding, errors or None when not given).
        :raises: TypeError
    """
    obj, encoding, errors = _keyword_arguments(name=name, args=args, kwargs=kwargs,
                                               names=("obj", "encoding", "errors"), required=1)
    if encoding is _MISSING:
        encoding = "utf-8"
    elif not isinstance(encoding, str):
        err_msg = f"{name}() argument 'encoding' must be str, not {_type_name(value=encoding)}"
        raise TypeError(err_msg)
    if errors is _MISSING:
        errors = None
    elif not isinstance(errors, str):
        err_msg = f"{name}() argument 'errors' must be str, not {_type_name(value=errors)}"
        raise TypeError(err_msg)
    result = (obj, encoding, errors)
    return result


def encode(*args: object, **kwargs: object) -> object:
    """
        encode(obj, encoding='utf-8', errors='strict'): obj encoded with the
        registered codec for encoding, which may be any kind of codec.
    """
    obj, encoding, errors = _codec_arguments(name="encode", args=args, kwargs=kwargs)
    codec = _lookup(encoding=encoding)
    outcome = _call_codec(function=codec[0], obj=obj, errors=errors, operation="encoding", encoding=encoding)
    if not isinstance(outcome, tuple) or len(outcome) != 2:
        raise TypeError("encoder must return a tuple (object, integer)")
    result = outcome[0]
    return result


def decode(*args: object, **kwargs: object) -> object:
    """
        decode(obj, encoding='utf-8', errors='strict'): obj decoded with the
        registered codec for encoding, which may be any kind of codec.
    """
    obj, encoding, errors = _codec_arguments(name="decode", args=args, kwargs=kwargs)
    codec = _lookup(encoding=encoding)
    outcome = _call_codec(function=codec[1], obj=obj, errors=errors, operation="decoding", encoding=encoding)
    if not isinstance(outcome, tuple) or len(outcome) != 2:
        raise TypeError("decoder must return a tuple (object,integer)")
    result = outcome[0]
    return result


def _text_codec(encoding: str, alternative: str) -> object:
    """
        The codec str.encode and bytes.decode use: one that converts between
        text and bytes.

        :param encoding: The encoding name.
        :param alternative: The function the error suggests instead.

        :returns: Its CodecInfo.
        :raises: LookupError
    """
    codec = _lookup(encoding=encoding)
    if type(codec) is not tuple:
        is_text = bool(getattr(codec, "_is_text_encoding", True))
        if is_text is False:
            err_msg = f"'{encoding}' is not a text encoding; use {alternative} to handle arbitrary codecs"
            raise LookupError(err_msg)
    return codec


def _encode_text(text: str, encoding: str, errors: object) -> bytes:
    """
        str.encode for an encoding or error handler the native encoder does
        not know: the registered codec's encoder.

        :param text: The text.
        :param encoding: The encoding name.
        :param errors: The error handler name, or None when not given.

        :returns: The bytes.
        :raises: LookupError, TypeError
    """
    codec = _text_codec(encoding=encoding, alternative="codecs.encode()")
    outcome = _call_codec(function=codec[0], obj=text, errors=errors, operation="encoding", encoding=encoding)
    if not isinstance(outcome, tuple) or len(outcome) != 2:
        raise TypeError("encoder must return a tuple (object, integer)")
    value = outcome[0]
    if isinstance(value, bytes):
        return value
    if isinstance(value, bytearray):
        import warnings
        warnings.warn(f"encoder {encoding} returned bytearray instead of bytes; use codecs.encode() "
                      "to encode to arbitrary types", RuntimeWarning, stacklevel=2)
        result = bytes(value)
        return result
    err_msg = (f"'{encoding}' encoder returned '{type(value).__name__}' instead of 'bytes'; "
               "use codecs.encode() to encode to arbitrary types")
    raise TypeError(err_msg)


def _decode_text(data: object, encoding: str, errors: object) -> str:
    """
        bytes.decode and str(data, encoding) for an encoding or error
        handler the native decoder does not know: the registered codec's
        decoder, given a memoryview of the data as in CPython.

        :param data: The bytes-like data.
        :param encoding: The encoding name.
        :param errors: The error handler name, or None when not given.

        :returns: The text.
        :raises: LookupError, TypeError
    """
    codec = _text_codec(encoding=encoding, alternative="codecs.decode()")
    view = memoryview(data)
    outcome = _call_codec(function=codec[1], obj=view, errors=errors, operation="decoding", encoding=encoding)
    if not isinstance(outcome, tuple) or len(outcome) != 2:
        raise TypeError("decoder must return a tuple (object,integer)")
    value = outcome[0]
    if not isinstance(value, str):
        err_msg = (f"'{encoding}' decoder returned '{type(value).__name__}' instead of 'str'; "
                   "use codecs.decode() to decode to arbitrary types")
        raise TypeError(err_msg)
    return value


def _decode_builtin(data: object, codec: str, errors: str) -> str:
    """
        bytes.decode with a codec the native decoders know (named as they
        name it) and an error handler they do not apply: decoded here, as
        CPython decodes its built-in codecs, without the registry.

        :param data: The bytes-like data.
        :param codec: utf-8, utf-8-sig, ascii, latin-1, utf-16, utf-16-le,
            utf-16-be, utf-32, utf-32-le or utf-32-be.
        :param errors: The error handler name.

        :returns: The text.
    """
    data = _bytes_argument(value=data)
    if codec == "utf-8-sig":
        if data[:3] == b"\xef\xbb\xbf":
            data = data[3:]
        codec = "utf-8"
    wide = {"utf-16": (2, 0), "utf-16-le": (2, -1), "utf-16-be": (2, 1),
            "utf-32": (4, 0), "utf-32-le": (4, -1), "utf-32-be": (4, 1)}.get(codec)
    if wide is not None:
        width, order = wide
        text, consumed, order = _wide_decode_data(data=data, errors=errors, order=order, final=True, width=width)
        return text
    text, consumed = _decode_span(data=data, begin=0, stop=len(data), codec=codec, errors=errors)
    return text


def _encode_builtin(text: str, codec: str, errors: str) -> bytes:
    """
        str.encode with a codec the native encoders know and an error
        handler they do not apply (only ASCII and Latin-1 can fail).

        :param text: The text.
        :param codec: The native codec name.
        :param errors: The error handler name.

        :returns: The bytes.
    """
    bodies = {"utf-16": "utf-16-le", "utf-32": "utf-32-le", "utf-8-sig": "utf-8"}
    body_codec = bodies.get(codec)
    if body_codec is None:
        result = _encode_span(text=text, codec=codec, errors=errors)
        return result
    # The signature once, then the text (each piece encoded alone would
    # carry one).
    body = _encode_span(text=text, codec=body_codec, errors=errors)
    result = "".encode(codec) + body
    return result


# ------------------------------------------------------- native conversions


def _decode_span(data: bytes, begin: int, stop: int, codec: str, errors: str) -> tuple:
    """
        Decodes data[begin:stop] with one of the native codecs, reporting an
        error against all of data as CPython does, and calling an error
        handler the native decoder does not apply itself.

        :param data: The input.
        :param begin: Where to start.
        :param stop: Where to stop.
        :param codec: The native codec (utf-8, ascii, latin-1, utf-16-le,
            utf-16-be, utf-32-le or utf-32-be), which errors also name.
        :param errors: The error handler name.

        :returns: (text, the position decoding ended at).
        :raises: UnicodeDecodeError
    """
    if errors in _NATIVE_DECODE_ERRORS:
        whole = begin == 0 and stop == len(data)
        failure = None
        try:
            text = data.decode(codec, errors) if whole is True else data[begin:stop].decode(codec, errors)
        except UnicodeDecodeError as exc:
            failure = exc
        if failure is not None:
            # The native decoder notes a codec name CPython would look up
            # in the registry (utf-16-le); these functions are the codec.
            if hasattr(failure, "__notes__"):
                del failure.__notes__
            if whole is False:
                failure.object = data
                failure.start = failure.start + begin
                failure.end = failure.end + begin
            raise failure
        result = (text, stop)
        return result
    parts = []
    position = begin
    while position < stop:
        problem = None
        try:
            parts.append(data[position:stop].decode(codec, "strict"))
        except UnicodeDecodeError as exc:
            problem = (position + exc.start, position + exc.end, exc.reason)
        if problem is None:
            position = stop
            break
        start, end, reason = problem
        parts.append(data[position:start].decode(codec, "strict"))
        replacement, position = _call_decode_handler(errors=errors, encoding=codec, data=data, start=start,
                                                     end=end, reason=reason)
        parts.append(replacement)
    result = ("".join(parts), max(position, stop))
    return result


def _encode_span(text: str, codec: str, errors: str) -> bytes:
    """
        Encodes text with one of the native codecs, calling an error handler
        the native encoder does not apply itself.

        :param text: The text.
        :param codec: The native codec, which errors also name.
        :param errors: The error handler name.

        :returns: The bytes.
        :raises: UnicodeEncodeError
    """
    if errors in _NATIVE_ENCODE_ERRORS:
        result = text.encode(codec, errors)
        return result
    parts = []
    position = 0
    size = len(text)
    while position < size:
        problem = None
        try:
            parts.append(text[position:].encode(codec, "strict"))
        except UnicodeEncodeError as exc:
            problem = (position + exc.start, position + exc.end, exc.reason)
        if problem is None:
            break
        start, end, reason = problem
        parts.append(text[position:start].encode(codec, "strict"))
        replacement, position = _call_encode_handler(errors=errors, encoding=codec, text=text, start=start,
                                                     end=end, reason=reason)
        if isinstance(replacement, bytes):
            parts.append(replacement)
            continue
        encoded = None
        try:
            encoded = replacement.encode(codec, "strict")
        except UnicodeEncodeError:
            encoded = None
        if encoded is None:
            raise UnicodeEncodeError(codec, text, start, end, reason)
        parts.append(encoded)
    result = b"".join(parts)
    return result


# ---------------------------------------------------------------- UTF-8


def _utf8_prefix(data: bytes, start: int, count: int) -> bool:
    """
        Whether data[start:start + count], at the end of the data, is the
        start of a longer UTF-8 sequence, which a decoder that is not final
        keeps for the next call. As in CPython, that includes the first two
        bytes of an encoded surrogate.

        :param data: The input.
        :param start: Where the lead byte is.
        :param count: How many bytes there are from it to the end.

        :returns: Whether to hold them back.
    """
    lead = data[start]
    if lead >= 0xC2 and lead <= 0xDF:
        need = 2
    elif lead >= 0xE0 and lead <= 0xEF:
        need = 3
    elif lead >= 0xF0 and lead <= 0xF4:
        need = 4
    else:
        return False
    if count >= need:
        return False
    if count >= 2:
        low = 0x80
        high = 0xBF
        if lead == 0xE0:
            low = 0xA0
        elif lead == 0xF0:
            low = 0x90
        elif lead == 0xF4:
            high = 0x8F
        second = data[start + 1]
        if second < low or second > high:
            return False
    if count == 3:
        third = data[start + 2]
        if third < 0x80 or third > 0xBF:
            return False
    return True


def _utf8_held(data: bytes) -> int:
    """
        How many bytes at the end of data start a UTF-8 sequence the data
        cuts short.

        :param data: The input.

        :returns: The count (0 to 3).
    """
    size = len(data)
    back = 1
    while back <= 3 and back <= size:
        byte = data[size - back]
        if byte < 0x80:
            return 0
        if byte >= 0xC0:
            if _utf8_prefix(data=data, start=size - back, count=back):
                return back
            return 0
        back += 1
    return 0


def utf_8_encode(*args: object, **kwargs: object) -> tuple:
    """
        utf_8_encode(str, errors=None): (the UTF-8 bytes, characters used).
    """
    _check_positional(name="utf_8_encode", args=args, kwargs=kwargs, low=1, high=2)
    text = _text_argument(name="utf_8_encode", value=args[0])
    errors = _errors_argument(name="utf_8_encode", args=args, index=1)
    result = (_encode_span(text=text, codec="utf-8", errors=errors), len(text))
    return result


def utf_8_decode(*args: object, **kwargs: object) -> tuple:
    """
        utf_8_decode(data, errors=None, final=False): (text, bytes used); a
        sequence cut short at the end waits for more unless final.
    """
    _check_positional(name="utf_8_decode", args=args, kwargs=kwargs, low=1, high=3)
    data = _bytes_argument(value=args[0])
    errors = _errors_argument(name="utf_8_decode", args=args, index=1)
    final = _flag_argument(args=args, index=2, default=False)
    stop = len(data)
    if final is False:
        stop = stop - _utf8_held(data=data)
    result = _decode_span(data=data, begin=0, stop=stop, codec="utf-8", errors=errors)
    return result


# ------------------------------------------------------- Latin-1 and ASCII


def latin_1_encode(*args: object, **kwargs: object) -> tuple:
    """
        latin_1_encode(str, errors=None): (the bytes, characters used).
    """
    _check_positional(name="latin_1_encode", args=args, kwargs=kwargs, low=1, high=2)
    text = _text_argument(name="latin_1_encode", value=args[0])
    errors = _errors_argument(name="latin_1_encode", args=args, index=1)
    result = (_encode_span(text=text, codec="latin-1", errors=errors), len(text))
    return result


def latin_1_decode(*args: object, **kwargs: object) -> tuple:
    """
        latin_1_decode(data, errors=None): (text, bytes used).
    """
    _check_positional(name="latin_1_decode", args=args, kwargs=kwargs, low=1, high=2)
    data = _bytes_argument(value=args[0])
    _errors_argument(name="latin_1_decode", args=args, index=1)
    result = (data.decode("latin-1"), len(data))
    return result


def ascii_encode(*args: object, **kwargs: object) -> tuple:
    """
        ascii_encode(str, errors=None): (the bytes, characters used).
    """
    _check_positional(name="ascii_encode", args=args, kwargs=kwargs, low=1, high=2)
    text = _text_argument(name="ascii_encode", value=args[0])
    errors = _errors_argument(name="ascii_encode", args=args, index=1)
    result = (_encode_span(text=text, codec="ascii", errors=errors), len(text))
    return result


def ascii_decode(*args: object, **kwargs: object) -> tuple:
    """
        ascii_decode(data, errors=None): (text, bytes used).
    """
    _check_positional(name="ascii_decode", args=args, kwargs=kwargs, low=1, high=2)
    data = _bytes_argument(value=args[0])
    errors = _errors_argument(name="ascii_decode", args=args, index=1)
    result = _decode_span(data=data, begin=0, stop=len(data), codec="ascii", errors=errors)
    return result


# ------------------------------------------------------- UTF-16 and UTF-32


def _wide_encode(name: str, args: tuple, kwargs: dict, base: str, order: object) -> tuple:
    """
        A UTF-16 or UTF-32 encoder.

        :param name: The function's name.
        :param args: Its positional arguments.
        :param kwargs: Its keyword arguments.
        :param base: "utf-16" or "utf-32".
        :param order: -1 for little-endian, 1 for big-endian, or None to
            take the byteorder argument (0: little-endian with a BOM).

        :returns: (the bytes, characters used).
    """
    high = 3 if order is None else 2
    _check_positional(name=name, args=args, kwargs=kwargs, low=1, high=high)
    text = _text_argument(name=name, value=args[0])
    errors = _errors_argument(name=name, args=args, index=1)
    if order is None:
        order = 0
        if len(args) > 2:
            order = _int_argument(value=args[2])
    if order == 0:
        codec = base
    elif order < 0:
        codec = base + "-le"
    else:
        codec = base + "-be"
    if errors in _NATIVE_ENCODE_ERRORS or codec != base:
        result = (_encode_span(text=text, codec=codec, errors=errors), len(text))
        return result
    # A handler of Python's: the BOM, then the pieces in little-endian
    # order (each encoded alone would carry a BOM of its own).
    body = _encode_span(text=text, codec=base + "-le", errors=errors)
    result = ("".encode(base) + body, len(text))
    return result


def _wide_held(data: bytes, begin: int, stop: int, width: int, big: bool) -> int:
    """
        How many bytes at the end of UTF-16 or UTF-32 data a decoder that is
        not final keeps for the next call: a partial code unit, and for
        UTF-16 a high surrogate before it.

        :param data: The input.
        :param begin: Where decoding starts.
        :param stop: Where the data ends.
        :param width: 2 or 4.
        :param big: Whether the data is big-endian.

        :returns: The count.
    """
    held = (stop - begin) % width
    if width == 4 or stop - begin - held < 2:
        return held
    unit_start = stop - held - 2
    first = data[unit_start]
    second = data[unit_start + 1]
    unit = first * 256 + second if big is True else second * 256 + first
    if unit >= 0xD800 and unit <= 0xDBFF:
        held = held + 2
    return held


def _wide_decode(name: str, args: tuple, kwargs: dict, width: int, mode: str) -> tuple:
    """
        A UTF-16 or UTF-32 decoder, as CPython's PyUnicode_DecodeUTF16Stateful
        and PyUnicode_DecodeUTF32Stateful decode.

        :param name: The function's name.
        :param args: Its positional arguments.
        :param kwargs: Its keyword arguments.
        :param width: 2 or 4.
        :param mode: "bom" (the byte order from a BOM, else little-endian),
            "le", "be", or "ex" (a byteorder argument, and the byte order
            returned too).

        :returns: (text, bytes used), or (text, bytes used, byte order).
    """
    high = 4 if mode == "ex" else 3
    _check_positional(name=name, args=args, kwargs=kwargs, low=1, high=high)
    data = _bytes_argument(value=args[0])
    errors = _errors_argument(name=name, args=args, index=1)
    if mode == "ex":
        order = 0
        if len(args) > 2:
            order = _int_argument(value=args[2])
        final = _flag_argument(args=args, index=3, default=False)
    else:
        order = {"bom": 0, "le": -1, "be": 1}[mode]
        final = _flag_argument(args=args, index=2, default=False)
    text, consumed, order = _wide_decode_data(data=data, errors=errors, order=order, final=final, width=width)
    if mode == "ex":
        result = (text, consumed, order)
        return result
    result = (text, consumed)
    return result


def _wide_decode_data(data: bytes, errors: str, order: int, final: bool, width: int) -> tuple:
    """
        UTF-16 or UTF-32 data decoded in a byte order, or the one a BOM
        gives when order is 0.

        :param data: The input.
        :param errors: The error handler name.
        :param order: -1 little-endian, 1 big-endian, 0 from a BOM.
        :param final: Whether more input may follow.
        :param width: 2 or 4.

        :returns: (text, bytes used, byte order).
    """
    size = len(data)
    begin = 0
    if order == 0 and size >= width:
        if width == 2 and data[0] == 0xFF and data[1] == 0xFE:
            order = -1
            begin = 2
        elif width == 2 and data[0] == 0xFE and data[1] == 0xFF:
            order = 1
            begin = 2
        elif width == 4 and data[:4] == b"\xff\xfe\x00\x00":
            order = -1
            begin = 4
        elif width == 4 and data[:4] == b"\x00\x00\xfe\xff":
            order = 1
            begin = 4
    big = order > 0 if width == 2 else order == 1
    base = "utf-16" if width == 2 else "utf-32"
    codec = base + "-be" if big is True else base + "-le"
    stop = size
    if final is False:
        stop = size - _wide_held(data=data, begin=begin, stop=size, width=width, big=big)
    text, consumed = _decode_span(data=data, begin=begin, stop=stop, codec=codec, errors=errors)
    if begin == size:
        consumed = size
    result = (text, consumed, order)
    return result


def utf_16_encode(*args: object, **kwargs: object) -> tuple:
    """
        utf_16_encode(str, errors=None, byteorder=0): (the bytes, characters
        used); byteorder 0 writes a BOM and little-endian data.
    """
    result = _wide_encode(name="utf_16_encode", args=args, kwargs=kwargs, base="utf-16", order=None)
    return result


def utf_16_le_encode(*args: object, **kwargs: object) -> tuple:
    """
        utf_16_le_encode(str, errors=None): (the bytes, characters used).
    """
    result = _wide_encode(name="utf_16_le_encode", args=args, kwargs=kwargs, base="utf-16", order=-1)
    return result


def utf_16_be_encode(*args: object, **kwargs: object) -> tuple:
    """
        utf_16_be_encode(str, errors=None): (the bytes, characters used).
    """
    result = _wide_encode(name="utf_16_be_encode", args=args, kwargs=kwargs, base="utf-16", order=1)
    return result


def utf_16_decode(*args: object, **kwargs: object) -> tuple:
    """
        utf_16_decode(data, errors=None, final=False): (text, bytes used),
        in the byte order a BOM gives, else little-endian.
    """
    result = _wide_decode(name="utf_16_decode", args=args, kwargs=kwargs, width=2, mode="bom")
    return result


def utf_16_le_decode(*args: object, **kwargs: object) -> tuple:
    """
        utf_16_le_decode(data, errors=None, final=False): (text, bytes used).
    """
    result = _wide_decode(name="utf_16_le_decode", args=args, kwargs=kwargs, width=2, mode="le")
    return result


def utf_16_be_decode(*args: object, **kwargs: object) -> tuple:
    """
        utf_16_be_decode(data, errors=None, final=False): (text, bytes used).
    """
    result = _wide_decode(name="utf_16_be_decode", args=args, kwargs=kwargs, width=2, mode="be")
    return result


def utf_16_ex_decode(*args: object, **kwargs: object) -> tuple:
    """
        utf_16_ex_decode(data, errors=None, byteorder=0, final=False):
        (text, bytes used, byte order: -1 little, 1 big, 0 not known).
    """
    result = _wide_decode(name="utf_16_ex_decode", args=args, kwargs=kwargs, width=2, mode="ex")
    return result


def utf_32_encode(*args: object, **kwargs: object) -> tuple:
    """
        utf_32_encode(str, errors=None, byteorder=0): (the bytes, characters
        used); byteorder 0 writes a BOM and little-endian data.
    """
    result = _wide_encode(name="utf_32_encode", args=args, kwargs=kwargs, base="utf-32", order=None)
    return result


def utf_32_le_encode(*args: object, **kwargs: object) -> tuple:
    """
        utf_32_le_encode(str, errors=None): (the bytes, characters used).
    """
    result = _wide_encode(name="utf_32_le_encode", args=args, kwargs=kwargs, base="utf-32", order=-1)
    return result


def utf_32_be_encode(*args: object, **kwargs: object) -> tuple:
    """
        utf_32_be_encode(str, errors=None): (the bytes, characters used).
    """
    result = _wide_encode(name="utf_32_be_encode", args=args, kwargs=kwargs, base="utf-32", order=1)
    return result


def utf_32_decode(*args: object, **kwargs: object) -> tuple:
    """
        utf_32_decode(data, errors=None, final=False): (text, bytes used),
        in the byte order a BOM gives, else little-endian.
    """
    result = _wide_decode(name="utf_32_decode", args=args, kwargs=kwargs, width=4, mode="bom")
    return result


def utf_32_le_decode(*args: object, **kwargs: object) -> tuple:
    """
        utf_32_le_decode(data, errors=None, final=False): (text, bytes used).
    """
    result = _wide_decode(name="utf_32_le_decode", args=args, kwargs=kwargs, width=4, mode="le")
    return result


def utf_32_be_decode(*args: object, **kwargs: object) -> tuple:
    """
        utf_32_be_decode(data, errors=None, final=False): (text, bytes used).
    """
    result = _wide_decode(name="utf_32_be_decode", args=args, kwargs=kwargs, width=4, mode="be")
    return result


def utf_32_ex_decode(*args: object, **kwargs: object) -> tuple:
    """
        utf_32_ex_decode(data, errors=None, byteorder=0, final=False):
        (text, bytes used, byte order: -1 little, 1 big, 0 not known).
    """
    result = _wide_decode(name="utf_32_ex_decode", args=args, kwargs=kwargs, width=4, mode="ex")
    return result


# ---------------------------------------------------------------- UTF-7

_BASE64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
_BASE64_VALUE = {}
for _index in range(64):
    _BASE64_VALUE[ord(_BASE64[_index])] = _index

# The characters UTF-7 never writes as themselves (CPython's utf7_category
# 3): control characters other than tab, newline and return, "+", "\\",
# "~" and DEL.
_UTF7_SPECIAL = set(range(0, 9)) | {11, 12} | set(range(14, 32)) | {ord("+"), ord("\\"), ord("~"), 127}


def _utf7_direct(code: int) -> bool:
    """
        Whether the UTF-7 encoder writes a character as itself.

        :param code: The code point.

        :returns: True for ASCII other than NUL and the special characters.
    """
    result = code > 0 and code < 128 and code not in _UTF7_SPECIAL
    return result


def _utf7_encode(text: str) -> bytes:
    """
        Text in UTF-7, as CPython's _PyUnicode_EncodeUTF7 writes it (set O
        and whitespace as themselves).

        :param text: The text.

        :returns: The bytes.
    """
    out = []
    in_shift = False
    bits = 0
    buffer = 0
    for ch in text:
        code = ord(ch)
        if in_shift is True:
            if _utf7_direct(code=code):
                if bits > 0:
                    out.append(_BASE64[(buffer << (6 - bits)) & 0x3F])
                    buffer = 0
                    bits = 0
                in_shift = False
                if ord(ch) in _BASE64_VALUE or ch == "-":
                    out.append("-")
                out.append(ch)
                continue
        elif ch == "+":
            out.append("+-")
            continue
        elif _utf7_direct(code=code):
            out.append(ch)
            continue
        else:
            out.append("+")
            in_shift = True
        units = [code]
        if code >= 0x10000:
            units = [0xD800 + ((code - 0x10000) >> 10), 0xDC00 + ((code - 0x10000) & 0x3FF)]
        for unit in units:
            bits = bits + 16
            buffer = (buffer << 16) | unit
            while bits >= 6:
                out.append(_BASE64[(buffer >> (bits - 6)) & 0x3F])
                bits = bits - 6
            buffer = buffer & ((1 << bits) - 1)
    if bits > 0:
        out.append(_BASE64[(buffer << (6 - bits)) & 0x3F])
    if in_shift is True:
        out.append("-")
    result = "".join(out).encode("ascii")
    return result


def _utf7_decode(data: bytes, errors: str, final: bool) -> tuple:
    """
        UTF-7 data as text, as CPython's PyUnicode_DecodeUTF7Stateful
        decodes it.

        :param data: The input.
        :param errors: The error handler name.
        :param final: Whether more input may follow.

        :returns: (text, bytes used).
    """
    size = len(data)
    out = []
    in_shift = False
    bits = 0
    buffer = 0
    surrogate = 0
    shift_start = 0
    shift_out = 0
    position = 0
    while True:
        while position < size:
            byte = data[position]
            problem = None
            if in_shift is True:
                if byte in _BASE64_VALUE:
                    buffer = (buffer << 6) | _BASE64_VALUE[byte]
                    bits = bits + 6
                    position = position + 1
                    if bits >= 16:
                        unit = buffer >> (bits - 16)
                        bits = bits - 16
                        buffer = buffer & ((1 << bits) - 1)
                        if surrogate != 0:
                            if unit >= 0xDC00 and unit <= 0xDFFF:
                                out.append(chr(0x10000 + ((surrogate - 0xD800) << 10) + (unit - 0xDC00)))
                                surrogate = 0
                                continue
                            out.append(chr(surrogate))
                            surrogate = 0
                        if unit >= 0xD800 and unit <= 0xDBFF:
                            surrogate = unit
                        else:
                            out.append(chr(unit))
                    continue
                in_shift = False
                if bits >= 6:
                    position = position + 1
                    problem = (shift_start, position, "partial character in shift sequence")
                elif buffer != 0:
                    position = position + 1
                    problem = (shift_start, position, "non-zero padding bits in shift sequence")
                else:
                    if surrogate != 0 and byte <= 127 and byte != 43:
                        out.append(chr(surrogate))
                    surrogate = 0
                    if byte == 45:
                        position = position + 1
                    continue
            elif byte == 43:
                shift_start = position
                position = position + 1
                if position < size and data[position] == 45:
                    position = position + 1
                    out.append("+")
                    continue
                if position < size and data[position] not in _BASE64_VALUE:
                    position = position + 1
                    problem = (shift_start, position, "ill-formed sequence")
                else:
                    in_shift = True
                    surrogate = 0
                    shift_out = len(out)
                    bits = 0
                    buffer = 0
                    continue
            elif byte <= 127:
                position = position + 1
                out.append(chr(byte))
                continue
            else:
                problem = (position, position + 1, "unexpected special character")
                position = position + 1
            start, end, reason = problem
            replacement, position = _call_decode_handler(errors=errors, encoding="utf7", data=data, start=start,
                                                         end=end, reason=reason)
            out.append(replacement)
        if in_shift is False or final is False:
            break
        in_shift = False
        if surrogate == 0 and bits < 6 and (bits == 0 or buffer == 0):
            break
        replacement, position = _call_decode_handler(errors=errors, encoding="utf7", data=data,
                                                     start=shift_start, end=size,
                                                     reason="unterminated shift sequence")
        out.append(replacement)
        if position >= size:
            break
    consumed = size
    if final is False:
        consumed = position
        if in_shift is True:
            consumed = shift_start
            out = out[:shift_out]
    result = ("".join(out), consumed)
    return result


def utf_7_encode(*args: object, **kwargs: object) -> tuple:
    """
        utf_7_encode(str, errors=None): (the UTF-7 bytes, characters used).
    """
    _check_positional(name="utf_7_encode", args=args, kwargs=kwargs, low=1, high=2)
    text = _text_argument(name="utf_7_encode", value=args[0])
    _errors_argument(name="utf_7_encode", args=args, index=1)
    result = (_utf7_encode(text=text), len(text))
    return result


def utf_7_decode(*args: object, **kwargs: object) -> tuple:
    """
        utf_7_decode(data, errors=None, final=False): (text, bytes used).
    """
    _check_positional(name="utf_7_decode", args=args, kwargs=kwargs, low=1, high=3)
    data = _bytes_argument(value=args[0])
    errors = _errors_argument(name="utf_7_decode", args=args, index=1)
    final = _flag_argument(args=args, index=2, default=False)
    result = _utf7_decode(data=data, errors=errors, final=final)
    return result


# ---------------------------------------------------------------- charmap

# Each byte value as a bytes object of length one, made on first use.
_BYTES = []


def _byte(value: int) -> bytes:
    """
        The bytes object of length one holding a byte.

        :param value: The byte (0 to 255).

        :returns: The bytes.
    """
    if len(_BYTES) == 0:
        _BYTES.extend([bytes((index,)) for index in range(256)])
    result = _BYTES[value]
    return result


class _EncodingMap:
    """
        The encoding table charmap_build() makes from a decoding table:
        CPython's EncodingMap, from which charmap_encode() looks up the
        byte for each character.
    """

    def __new__(cls, *args: object, **kwargs: object) -> object:
        raise TypeError("cannot create 'EncodingMap' instances")

    def size(self) -> int:
        """
            The memory CPython's table of this map takes.

            :returns: The size in bytes.
        """
        result = self._size
        return result


_EncodingMap.__name__ = "EncodingMap"
_EncodingMap.__qualname__ = "EncodingMap"
_EncodingMap.__module__ = "builtins"


def charmap_build(*args: object, **kwargs: object) -> object:
    """
        charmap_build(map): the encoding table for a decoding table (a str
        of up to 256 characters, U+FFFE for bytes it leaves undefined): an
        EncodingMap, or a dict when CPython's compact table cannot hold it.
    """
    table = _single_argument(name="charmap_build", args=args, kwargs=kwargs)
    if not isinstance(table, str):
        err_msg = f"charmap_build() argument must be str, not {_type_name(value=table)}"
        raise TypeError(err_msg)
    if len(table) == 0:
        raise TypeError("bad argument type for built-in operation")
    length = min(len(table), 256)
    need_dict = ord(table[0]) != 0
    level1 = set()
    level2 = set()
    for index in range(1, length):
        code = ord(table[index])
        if code == 0 or code > 0xFFFF:
            need_dict = True
            break
        if code == 0xFFFE:
            continue
        level1.add(code >> 11)
        level2.add(code >> 7)
    if len(level1) >= 0xFF or len(level2) >= 0xFF:
        need_dict = True
    if need_dict is True:
        result = {}
        for index in range(length):
            result[ord(table[index])] = index
        return result
    codes = {0: 0}
    for index in range(1, length):
        code = ord(table[index])
        if code != 0xFFFE:
            codes[code] = index
    made = object.__new__(_EncodingMap)
    made._map = codes
    made._chars = {code: chr(byte) for code, byte in codes.items()}
    made._size = 63 + 16 * len(level1) + 128 * len(level2)
    return made


def _charmap_decode_table(table: str) -> dict:
    """
        A decoding table as a str.translate() table over the bytes decoded as
        Latin-1, with U+FFFE for bytes past its end. Tables are module
        constants of the encodings package, so each is made once.

        :param table: The decoding table.

        :returns: The translate table.
    """
    found = _decode_tables.get(id(table))
    if found is not None and found[0] is table:
        result = found[1]
        return result
    translation = {}
    for index in range(256):
        translation[index] = table[index] if index < len(table) else "\ufffe"
    _decode_tables[id(table)] = (table, translation)
    return translation


# id(decoding table) -> (the table, its translate table).
_decode_tables = {}


def _charmap_decode_byte(mapping: object, byte: int) -> object:
    """
        What a decoding mapping that is not a str gives for a byte.

        :param mapping: The mapping (a dict, list or other object with
            __getitem__).
        :param byte: The byte.

        :returns: The text, or None when the byte is undefined.
        :raises: TypeError
    """
    try:
        value = mapping[byte]
    except LookupError:
        return None
    if value is None:
        return None
    if isinstance(value, int):
        if value == 0xFFFE:
            return None
        if value < 0 or value > 0x10FFFF:
            raise TypeError("character mapping must be in range(0x110000)")
        result = chr(value)
        return result
    if isinstance(value, str):
        if value == "\ufffe":
            return None
        return value
    raise TypeError("character mapping must return integer, None or str")


def _charmap_decode(data: bytes, errors: str, mapping: object) -> str:
    """
        Bytes decoded through a mapping, as CPython's PyUnicode_DecodeCharmap
        decodes them.

        :param data: The input.
        :param errors: The error handler name.
        :param mapping: A decoding table (str) or a mapping of bytes.

        :returns: The text.
    """
    is_table = type(mapping) is str
    if is_table is True:
        translated = data.decode("latin-1").translate(_charmap_decode_table(table=mapping))
        if "\ufffe" not in translated:
            return translated
    parts = []
    position = 0
    size = len(data)
    while position < size:
        byte = data[position]
        if is_table is True:
            value = mapping[byte] if byte < len(mapping) else "\ufffe"
            if value == "\ufffe":
                value = None
        else:
            value = _charmap_decode_byte(mapping=mapping, byte=byte)
        if value is not None:
            parts.append(value)
            position = position + 1
            continue
        replacement, position = _call_decode_handler(errors=errors, encoding="charmap", data=data,
                                                     start=position, end=position + 1,
                                                     reason="character maps to <undefined>")
        parts.append(replacement)
    result = "".join(parts)
    return result


def _charmap_encode_char(mapping: object, ch: str) -> object:
    """
        The bytes an encoding mapping gives for a character.

        :param mapping: An EncodingMap or a mapping of code points.
        :param ch: The character.

        :returns: The bytes, or None when the character is undefined.
        :raises: TypeError
    """
    if type(mapping) is _EncodingMap:
        byte = mapping._map.get(ord(ch))
        if byte is None:
            return None
        result = _byte(value=byte)
        return result
    try:
        value = mapping[ord(ch)]
    except LookupError:
        return None
    if value is None:
        return None
    if isinstance(value, int):
        if value < 0 or value > 255:
            raise TypeError("character mapping must be in range(256)")
        result = _byte(value=value)
        return result
    if isinstance(value, bytes):
        return value
    err_msg = f"character mapping must return integer, bytes or None, not {type(value).__name__}"
    raise TypeError(err_msg)


def _charmap_encode_all(mapping: object, text: str) -> object:
    """
        Text encoded through a mapping when every character is defined.

        :param mapping: An EncodingMap or a mapping of code points.
        :param text: The replacement text.

        :returns: The bytes, or None when some character is undefined.
    """
    parts = []
    for ch in text:
        encoded = _charmap_encode_char(mapping=mapping, ch=ch)
        if encoded is None:
            return None
        parts.append(encoded)
    result = b"".join(parts)
    return result


def _charmap_encode(text: str, errors: str, mapping: object) -> bytes:
    """
        Text encoded through a mapping, as CPython's PyUnicode_EncodeCharmap
        encodes it: strict, replace, ignore and xmlcharrefreplace are applied
        with the mapping, other handlers are called, and a replacement the
        mapping cannot encode raises the error.

        :param text: The text.
        :param errors: The error handler name.
        :param mapping: An EncodingMap or a mapping of code points.

        :returns: The bytes.
        :raises: UnicodeEncodeError, TypeError
    """
    if type(mapping) is _EncodingMap:
        known = mapping._map
        complete = True
        for ch in set(text):
            if ord(ch) not in known:
                complete = False
                break
        if complete is True:
            result = text.translate(mapping._chars).encode("latin-1")
            return result
    reason = "character maps to <undefined>"
    parts = []
    position = 0
    size = len(text)
    while position < size:
        encoded = _charmap_encode_char(mapping=mapping, ch=text[position])
        if encoded is not None:
            parts.append(encoded)
            position = position + 1
            continue
        start = position
        end = position + 1
        while end < size and _charmap_encode_char(mapping=mapping, ch=text[end]) is None:
            end = end + 1
        if errors == "strict":
            raise UnicodeEncodeError("charmap", text, start, end, reason)
        if errors == "ignore" or errors == "replace" or errors == "xmlcharrefreplace":
            if errors == "ignore":
                replacement = ""
            elif errors == "replace":
                replacement = "?" * (end - start)
            else:
                replacement = "".join([f"&#{ord(ch)};" for ch in text[start:end]])
            encoded = _charmap_encode_all(mapping=mapping, text=replacement)
            if encoded is None:
                raise UnicodeEncodeError("charmap", text, start, end, reason)
            parts.append(encoded)
            position = end
            continue
        replacement, position = _call_encode_handler(errors=errors, encoding="charmap", text=text, start=start,
                                                     end=end, reason=reason)
        if isinstance(replacement, bytes):
            parts.append(replacement)
            continue
        encoded = _charmap_encode_all(mapping=mapping, text=replacement)
        if encoded is None:
            raise UnicodeEncodeError("charmap", text, start, end, reason)
        parts.append(encoded)
    result = b"".join(parts)
    return result


def charmap_encode(*args: object, **kwargs: object) -> tuple:
    """
        charmap_encode(str, errors=None, mapping=None): (the bytes,
        characters used), through an EncodingMap or a mapping of code points
        to byte values, bytes or None; Latin-1 without a mapping.
    """
    _check_positional(name="charmap_encode", args=args, kwargs=kwargs, low=1, high=3)
    text = _text_argument(name="charmap_encode", value=args[0])
    errors = _errors_argument(name="charmap_encode", args=args, index=1)
    mapping = args[2] if len(args) > 2 else None
    if mapping is None:
        result = (_encode_span(text=text, codec="latin-1", errors=errors), len(text))
        return result
    result = (_charmap_encode(text=text, errors=errors, mapping=mapping), len(text))
    return result


def charmap_decode(*args: object, **kwargs: object) -> tuple:
    """
        charmap_decode(data, errors=None, mapping=None): (text, bytes used),
        through a decoding table (str) or a mapping of byte values to code
        points, text or None; Latin-1 without a mapping.
    """
    _check_positional(name="charmap_decode", args=args, kwargs=kwargs, low=1, high=3)
    data = _bytes_argument(value=args[0])
    errors = _errors_argument(name="charmap_decode", args=args, index=1)
    mapping = args[2] if len(args) > 2 else None
    if mapping is None:
        result = (data.decode("latin-1"), len(data))
        return result
    result = (_charmap_decode(data=data, errors=errors, mapping=mapping), len(data))
    return result


# ---------------------------------------------------------------- escapes

_HEX_DIGITS = {}
for _index in range(10):
    _HEX_DIGITS[ord("0") + _index] = _index
for _index in range(6):
    _HEX_DIGITS[ord("a") + _index] = 10 + _index
    _HEX_DIGITS[ord("A") + _index] = 10 + _index

# The escapes that stand for one character (a backslash and newline for
# none), by the byte after the backslash.
_SIMPLE_ESCAPES = {ord("\n"): "", ord("\\"): "\\", ord("'"): "'", ord('"'): '"', ord("b"): "\b",
                   ord("f"): "\f", ord("t"): "\t", ord("n"): "\n", ord("r"): "\r", ord("v"): "\v",
                   ord("a"): "\a"}


def _byte_escape(byte: int, quote: bool) -> str:
    """
        A byte as repr() of bytes writes it (escape_encode), or as the
        unicode_escape encoder writes a character below U+0100.

        :param byte: The byte or code point.
        :param quote: Whether a single quote is escaped too.

        :returns: The text.
    """
    if byte == 92:
        return "\\\\"
    if byte == 39 and quote is True:
        return "\\'"
    if byte == 9:
        return "\\t"
    if byte == 10:
        return "\\n"
    if byte == 13:
        return "\\r"
    if byte < 32 or byte >= 127:
        result = f"\\x{byte:02x}"
        return result
    result = chr(byte)
    return result


# The escape of each byte for escape_encode and unicode_escape_encode,
# made on first use (building them costs a millisecond at import).
_escape_tables = []


def _escape_table(quote: bool) -> list:
    """
        The table of byte escapes for escape_encode (quote true: as bytes,
        a single quote escaped) or unicode_escape_encode (as str).

        :param quote: Which table.

        :returns: The 256 escapes.
    """
    if len(_escape_tables) == 0:
        _escape_tables.append([_byte_escape(byte=index, quote=True).encode("ascii") for index in range(256)])
        _escape_tables.append([_byte_escape(byte=index, quote=False) for index in range(256)])
    if quote is True:
        result = _escape_tables[0]
        return result
    result = _escape_tables[1]
    return result


def escape_encode(*args: object, **kwargs: object) -> tuple:
    """
        escape_encode(data, errors=None): (bytes as Python writes them in a
        bytes literal, bytes used).
    """
    _check_positional(name="escape_encode", args=args, kwargs=kwargs, low=1, high=2)
    data = args[0]
    if not isinstance(data, bytes):
        err_msg = f"escape_encode() argument 1 must be bytes, not {_type_name(value=data)}"
        raise TypeError(err_msg)
    _errors_argument(name="escape_encode", args=args, index=1)
    table = _escape_table(quote=True)
    result = (b"".join([table[byte] for byte in data]), len(data))
    return result


def _invalid_escape_warning(prefix: str, code: int) -> str:
    """
        The DeprecationWarning text for an invalid escape sequence.

        :param prefix: "b" for bytes escapes, "" for unicode_escape.
        :param code: The character after the backslash, or an octal value
            above 0o377.

        :returns: The message.
    """
    if code > 0o377:
        result = (f"{prefix}\"\\{code:o}\" is an invalid octal escape sequence. "
                  "Such sequences will not work in the future. ")
        return result
    result = (f"{prefix}\"\\{chr(code)}\" is an invalid escape sequence. "
              "Such sequences will not work in the future. ")
    return result


def _octal_escape(data: bytes, position: int, size: int) -> tuple:
    """
        Reads an octal escape: its first digit is at position, and up to two
        more may follow.

        :param data: The input.
        :param position: Where the first digit is.
        :param size: Where the input ends.

        :returns: (value, position after it).
    """
    value = data[position] - 48
    position = position + 1
    count = 1
    while count < 3 and position < size and data[position] >= 48 and data[position] <= 55:
        value = value * 8 + data[position] - 48
        position = position + 1
        count = count + 1
    result = (value, position)
    return result


def _escape_decode(data: bytes, errors: str) -> tuple:
    """
        Bytes with Python's escape sequences replaced, as CPython's
        _PyBytes_DecodeEscape2 replaces them.

        :param data: The input.
        :param errors: strict, ignore or replace (for bad \\x escapes).

        :returns: (the bytes, the first invalid escape or None).
        :raises: ValueError
    """
    out = bytearray()
    first_invalid = None
    position = 0
    size = len(data)
    while position < size:
        byte = data[position]
        if byte != 92:
            out.append(byte)
            position = position + 1
            continue
        start = position
        position = position + 1
        if position >= size:
            raise ValueError("Trailing \\ in string")
        byte = data[position]
        simple = _SIMPLE_ESCAPES.get(byte)
        if simple is not None:
            out.extend(simple.encode("latin-1"))
            position = position + 1
            continue
        if byte >= 48 and byte <= 55:
            value, position = _octal_escape(data=data, position=position, size=size)
            if value > 0o377 and first_invalid is None:
                first_invalid = value
            out.append(value & 0xFF)
            continue
        if byte == 120:
            position = position + 1
            if position + 1 < size:
                high = _HEX_DIGITS.get(data[position])
                low = _HEX_DIGITS.get(data[position + 1])
                if high is not None and low is not None:
                    out.append(high * 16 + low)
                    position = position + 2
                    continue
            if errors == "strict":
                err_msg = f"invalid \\x escape at position {start}"
                raise ValueError(err_msg)
            if errors == "replace":
                out.append(63)
            elif errors != "ignore":
                err_msg = f"decoding error; unknown error handling code: {errors}"
                raise ValueError(err_msg)
            if position < size and data[position] in _HEX_DIGITS:
                position = position + 1
            continue
        if first_invalid is None:
            first_invalid = byte
        out.append(92)
    result = (bytes(out), first_invalid)
    return result


def escape_decode(*args: object, **kwargs: object) -> tuple:
    """
        escape_decode(data, errors=None): (the bytes Python's escape
        sequences in data stand for, bytes used); text is taken as UTF-8.
    """
    _check_positional(name="escape_decode", args=args, kwargs=kwargs, low=1, high=2)
    data = _bytes_or_text_argument(value=args[0])
    errors = _errors_argument(name="escape_decode", args=args, index=1)
    decoded, first_invalid = _escape_decode(data=data, errors=errors)
    if first_invalid is not None:
        import warnings
        warnings.warn(_invalid_escape_warning(prefix="b", code=first_invalid), DeprecationWarning, stacklevel=2)
    result = (decoded, len(data))
    return result


def _hex_escape(data: bytes, position: int, size: int, count: int) -> tuple:
    """
        Reads the hex digits of a \\x, \\u or \\U escape.

        :param data: The input.
        :param position: Where the first digit should be.
        :param size: Where the input ends.
        :param count: How many digits there must be.

        :returns: ("ok", value, position after them), ("short", 0, end of
            input) or ("bad", 0, position of the bad digit).
    """
    value = 0
    while count > 0:
        if position >= size:
            result = ("short", 0, position)
            return result
        digit = _HEX_DIGITS.get(data[position])
        if digit is None:
            result = ("bad", 0, position)
            return result
        value = value * 16 + digit
        position = position + 1
        count = count - 1
    result = ("ok", value, position)
    return result


def _unicode_name(data: bytes, position: int, size: int) -> tuple:
    """
        Reads the {name} of a \\N escape, which needs unicodedata.

        :param data: The input.
        :param position: Where the "{" should be.
        :param size: Where the input ends.

        :returns: ("ok", character, position after "}"), ("short", "", end
            of input) or ("bad", reason, where the error ends).
        :raises: UnicodeError
    """
    try:
        import unicodedata
    except ImportError:
        unicodedata = None
    if unicodedata is None:
        raise UnicodeError("\\N escapes not supported (can't load unicodedata module)")
    malformed = "malformed \\N character escape"
    if position >= size:
        result = ("short", "", position)
        return result
    if data[position] != 123:
        result = ("bad", malformed, position)
        return result
    position = position + 1
    name_start = position
    while position < size and data[position] != 125:
        position = position + 1
    if position >= size:
        result = ("short", "", position)
        return result
    if position == name_start:
        result = ("bad", malformed, position)
        return result
    name = data[name_start:position].decode("latin-1")
    position = position + 1
    found = None
    try:
        found = unicodedata.lookup(name)
    except KeyError:
        found = None
    if found is None or len(found) != 1:
        result = ("bad", "unknown Unicode character name", position)
        return result
    result = ("ok", found, position)
    return result


def _unicode_escape_decode(data: bytes, errors: str, final: bool) -> tuple:
    """
        Text from bytes with Python's string escapes, other bytes standing
        for the first 256 code points, as CPython's
        _PyUnicode_DecodeUnicodeEscapeInternal2 decodes it.

        :param data: The input.
        :param errors: The error handler name.
        :param final: Whether more input may follow.

        :returns: (text, bytes used, the first invalid escape or None).
    """
    out = []
    first_invalid = None
    position = 0
    size = len(data)
    consumed = size
    while position < size:
        byte = data[position]
        position = position + 1
        if byte != 92:
            out.append(chr(byte))
            continue
        start = position - 1
        status = "bad"
        reason = "\\ at end of string"
        if position >= size:
            status = "short"
        else:
            byte = data[position]
            position = position + 1
            simple = _SIMPLE_ESCAPES.get(byte)
            if simple is not None:
                out.append(simple)
                continue
            if byte >= 48 and byte <= 55:
                value, position = _octal_escape(data=data, position=position - 1, size=size)
                if value > 0o377 and first_invalid is None:
                    first_invalid = value
                out.append(chr(value))
                continue
            if byte == 120 or byte == 117 or byte == 85:
                count = {120: 2, 117: 4, 85: 8}[byte]
                reason = {120: "truncated \\xXX escape", 117: "truncated \\uXXXX escape",
                          85: "truncated \\UXXXXXXXX escape"}[byte]
                status, value, position = _hex_escape(data=data, position=position, size=size, count=count)
                if status == "ok":
                    if value <= 0x10FFFF:
                        out.append(chr(value))
                        continue
                    status = "bad"
                    reason = "illegal Unicode character"
            elif byte == 78:
                status, found, position = _unicode_name(data=data, position=position, size=size)
                if status == "ok":
                    out.append(found)
                    continue
                reason = "malformed \\N character escape" if status == "short" else found
            else:
                if first_invalid is None:
                    first_invalid = byte
                out.append("\\" + chr(byte))
                continue
        if status == "short" and final is False:
            consumed = start
            break
        replacement, position = _call_decode_handler(errors=errors, encoding="unicodeescape", data=data,
                                                     start=start, end=position, reason=reason)
        out.append(replacement)
    result = ("".join(out), consumed, first_invalid)
    return result


def unicode_escape_decode(*args: object, **kwargs: object) -> tuple:
    """
        unicode_escape_decode(data, errors=None, final=True): (the text
        Python's string escapes in data stand for, bytes used); text is
        taken as UTF-8.
    """
    _check_positional(name="unicode_escape_decode", args=args, kwargs=kwargs, low=1, high=3)
    data = _bytes_or_text_argument(value=args[0])
    errors = _errors_argument(name="unicode_escape_decode", args=args, index=1)
    final = _flag_argument(args=args, index=2, default=True)
    text, consumed, first_invalid = _unicode_escape_decode(data=data, errors=errors, final=final)
    if first_invalid is not None:
        import warnings
        warnings.warn(_invalid_escape_warning(prefix="", code=first_invalid), DeprecationWarning, stacklevel=2)
    result = (text, consumed)
    return result


def unicode_escape_encode(*args: object, **kwargs: object) -> tuple:
    """
        unicode_escape_encode(str, errors=None): (the text with Python's
        escapes for everything but printable ASCII, bytes used).
    """
    _check_positional(name="unicode_escape_encode", args=args, kwargs=kwargs, low=1, high=2)
    text = _text_argument(name="unicode_escape_encode", value=args[0])
    _errors_argument(name="unicode_escape_encode", args=args, index=1)
    parts = []
    table = _escape_table(quote=False)
    for ch in text:
        code = ord(ch)
        if code < 256:
            parts.append(table[code])
        elif code < 0x10000:
            parts.append(f"\\u{code:04x}")
        else:
            parts.append(f"\\U{code:08x}")
    result = ("".join(parts).encode("ascii"), len(text))
    return result


def _raw_unicode_escape_decode(data: bytes, errors: str, final: bool) -> tuple:
    """
        Text from bytes where only \\u and \\U escapes are escapes, as
        CPython's _PyUnicode_DecodeRawUnicodeEscapeStateful decodes it.

        :param data: The input.
        :param errors: The error handler name.
        :param final: Whether more input may follow.

        :returns: (text, bytes used).
    """
    out = []
    position = 0
    size = len(data)
    consumed = size
    while position < size:
        byte = data[position]
        position = position + 1
        if byte != 92 or (position >= size and final is True):
            out.append(chr(byte))
            continue
        start = position - 1
        status = "short"
        reason = "\\ at end of string"
        if position < size:
            byte = data[position]
            position = position + 1
            if byte != 117 and byte != 85:
                out.append("\\" + chr(byte))
                continue
            count = 4 if byte == 117 else 8
            reason = "truncated \\uXXXX escape" if byte == 117 else "truncated \\UXXXXXXXX escape"
            status, value, position = _hex_escape(data=data, position=position, size=size, count=count)
            if status == "ok":
                if value <= 0x10FFFF:
                    out.append(chr(value))
                    continue
                status = "bad"
                reason = "\\Uxxxxxxxx out of range"
        if status == "short" and final is False:
            consumed = start
            break
        replacement, position = _call_decode_handler(errors=errors, encoding="rawunicodeescape", data=data,
                                                     start=start, end=position, reason=reason)
        out.append(replacement)
    result = ("".join(out), consumed)
    return result


def raw_unicode_escape_decode(*args: object, **kwargs: object) -> tuple:
    """
        raw_unicode_escape_decode(data, errors=None, final=True): (text,
        bytes used): \\uXXXX and \\UXXXXXXXX are escapes, every other byte
        stands for the code point of its value. Text is taken as UTF-8.
    """
    _check_positional(name="raw_unicode_escape_decode", args=args, kwargs=kwargs, low=1, high=3)
    data = _bytes_or_text_argument(value=args[0])
    errors = _errors_argument(name="raw_unicode_escape_decode", args=args, index=1)
    final = _flag_argument(args=args, index=2, default=True)
    result = _raw_unicode_escape_decode(data=data, errors=errors, final=final)
    return result


def raw_unicode_escape_encode(*args: object, **kwargs: object) -> tuple:
    """
        raw_unicode_escape_encode(str, errors=None): (the text with
        characters above U+00FF as \\u or \\U escapes, characters used).
    """
    _check_positional(name="raw_unicode_escape_encode", args=args, kwargs=kwargs, low=1, high=2)
    text = _text_argument(name="raw_unicode_escape_encode", value=args[0])
    _errors_argument(name="raw_unicode_escape_encode", args=args, index=1)
    parts = []
    for ch in text:
        code = ord(ch)
        if code < 256:
            parts.append(ch)
        elif code < 0x10000:
            parts.append(f"\\u{code:04x}")
        else:
            parts.append(f"\\U{code:08x}")
    result = ("".join(parts).encode("latin-1"), len(text))
    return result


def readbuffer_encode(*args: object, **kwargs: object) -> tuple:
    """
        readbuffer_encode(data, errors=None): (the bytes of data, their
        count); text is taken as UTF-8.
    """
    _check_positional(name="readbuffer_encode", args=args, kwargs=kwargs, low=1, high=2)
    data = _bytes_or_text_argument(value=args[0])
    _errors_argument(name="readbuffer_encode", args=args, index=1)
    result = (data, len(data))
    return result


# The functions act as CPython's C functions do: they do not bind as
# methods when a codec class stores one (encode = codecs.utf_8_encode).
# globals() is read once: each call copies the module's namespace.
_module_globals = globals()
for _name in ("register", "unregister", "lookup", "encode", "decode", "_normalize_encoding",
              "register_error", "lookup_error", "_unregister_error",
              "utf_8_encode", "utf_8_decode", "utf_7_encode", "utf_7_decode",
              "latin_1_encode", "latin_1_decode", "ascii_encode", "ascii_decode",
              "utf_16_encode", "utf_16_le_encode", "utf_16_be_encode", "utf_16_decode",
              "utf_16_le_decode", "utf_16_be_decode", "utf_16_ex_decode",
              "utf_32_encode", "utf_32_le_encode", "utf_32_be_encode", "utf_32_decode",
              "utf_32_le_decode", "utf_32_be_decode", "utf_32_ex_decode",
              "charmap_build", "charmap_encode", "charmap_decode",
              "escape_encode", "escape_decode", "unicode_escape_encode", "unicode_escape_decode",
              "raw_unicode_escape_encode", "raw_unicode_escape_decode", "readbuffer_encode"):
    _module_globals[_name] = _builtin_function(_module_globals[_name], "_codecs." + _name)
del _name
del _module_globals
del _code
del _index
