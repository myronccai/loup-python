"""
    The pyexpat module of CPython 3.15 (Modules/pyexpat.c), which
    xml.parsers.expat re-exports: Python's binding of the expat XML parser.

    loup-python does not bind expat. Its parser is data.xmlparser, written in
    Loup to behave as expat 2.11.0 does, which the _loupxml extension
    (src/ext/loupxml.loup) exposes as a pull parser. This module gives it
    pyexpat's API: it pulls each event and calls the Python handler, with
    pyexpat's buffering, interning, return value checks and error handling.
    See specs/loup-xml.md.
"""

import sys as _sys
import _loup
import _loupxml
import _operator

# The handler attributes, in pyexpat's order (its handler_info table).
_HANDLER_NAMES = (
    "StartElementHandler", "EndElementHandler", "ProcessingInstructionHandler", "CharacterDataHandler",
    "UnparsedEntityDeclHandler", "NotationDeclHandler", "StartNamespaceDeclHandler", "EndNamespaceDeclHandler",
    "CommentHandler", "StartCdataSectionHandler", "EndCdataSectionHandler", "DefaultHandler",
    "DefaultHandlerExpand", "NotStandaloneHandler", "ExternalEntityRefHandler", "StartDoctypeDeclHandler",
    "EndDoctypeDeclHandler", "EntityDeclHandler", "XmlDeclHandler", "ElementDeclHandler", "AttlistDeclHandler",
    "SkippedEntityHandler")

_START_ELEMENT = 0
_END_ELEMENT = 1
_PROCESSING_INSTRUCTION = 2
_CHARACTER_DATA = 3
_UNPARSED_ENTITY_DECL = 4
_NOTATION_DECL = 5
_START_NAMESPACE_DECL = 6
_END_NAMESPACE_DECL = 7
_COMMENT = 8
_START_CDATA = 9
_END_CDATA = 10
_DEFAULT = 11
_DEFAULT_EXPAND = 12
_NOT_STANDALONE = 13
_EXTERNAL_ENTITY_REF = 14
_START_DOCTYPE_DECL = 15
_END_DOCTYPE_DECL = 16
_ENTITY_DECL = 17
_XML_DECL = 18
_ELEMENT_DECL = 19
_ATTLIST_DECL = 20
_SKIPPED_ENTITY = 21

# The _loupxml event kind each handler reports (-1: the default handlers,
# which share expat's one default handler slot).
_HANDLER_KINDS = (0, 1, 3, 2, 13, 14, 7, 8, 4, 5, 6, -1, -1, 19, 17, 10, 11, 12, 9, 15, 16, 18)

# _loupxml's event kinds.
_KIND_NEED_INPUT = -1
_KIND_DONE = -2
_KIND_FAILED = -3
_KIND_CHARACTERS = 2
_KIND_EXTERNAL_ENTITY_REF = 17
_KIND_NOT_STANDALONE = 19
_KIND_UNKNOWN_ENCODING = 20
_KIND_DEFAULT = 21

# Expat's error codes this module reports itself.
_ERROR_EXTERNAL_ENTITY_HANDLING = 21
_ERROR_NOT_STANDALONE = 22
_ERROR_ABORTED = 35
_ERROR_INVALID_ARGUMENT = 41

# Parse() hands expat at most this much at a time (MAX_CHUNK_SIZE).
_MAX_CHUNK_SIZE = 1 << 20

# ParseFile() reads this much at a time (BUF_SIZE).
_BUF_SIZE = 2048

_INT_MAX = 2147483647
_LONG_MIN = -(1 << 63)
_LONG_MAX = (1 << 63) - 1
_ULLONG_LIMIT = 1 << 64

# The bytes an unknown encoding's map is decoded from.
_ENCODING_TEMPLATE = bytes(range(256))

# Marks an argument that was not passed, and a dict key that is missing.
_NOARG = object()

_READONLY_NAMES = frozenset([
    "CurrentByteIndex", "CurrentColumnNumber", "CurrentLineNumber", "ErrorByteIndex", "ErrorCode",
    "ErrorColumnNumber", "ErrorLineNumber", "buffer_used"])

_FLAG_NAMES = frozenset(["buffer_text", "buffer_size", "ordered_attributes", "specified_attributes",
                         "namespace_prefixes"])

_ERROR_NAMES = (
    "XML_ERROR_NO_MEMORY", "XML_ERROR_SYNTAX", "XML_ERROR_NO_ELEMENTS", "XML_ERROR_INVALID_TOKEN",
    "XML_ERROR_UNCLOSED_TOKEN", "XML_ERROR_PARTIAL_CHAR", "XML_ERROR_TAG_MISMATCH",
    "XML_ERROR_DUPLICATE_ATTRIBUTE", "XML_ERROR_JUNK_AFTER_DOC_ELEMENT", "XML_ERROR_PARAM_ENTITY_REF",
    "XML_ERROR_UNDEFINED_ENTITY", "XML_ERROR_RECURSIVE_ENTITY_REF", "XML_ERROR_ASYNC_ENTITY",
    "XML_ERROR_BAD_CHAR_REF", "XML_ERROR_BINARY_ENTITY_REF", "XML_ERROR_ATTRIBUTE_EXTERNAL_ENTITY_REF",
    "XML_ERROR_MISPLACED_XML_PI", "XML_ERROR_UNKNOWN_ENCODING", "XML_ERROR_INCORRECT_ENCODING",
    "XML_ERROR_UNCLOSED_CDATA_SECTION", "XML_ERROR_EXTERNAL_ENTITY_HANDLING", "XML_ERROR_NOT_STANDALONE",
    "XML_ERROR_UNEXPECTED_STATE", "XML_ERROR_ENTITY_DECLARED_IN_PE", "XML_ERROR_FEATURE_REQUIRES_XML_DTD",
    "XML_ERROR_CANT_CHANGE_FEATURE_ONCE_PARSING", "XML_ERROR_UNBOUND_PREFIX", "XML_ERROR_UNDECLARING_PREFIX",
    "XML_ERROR_INCOMPLETE_PE", "XML_ERROR_XML_DECL", "XML_ERROR_TEXT_DECL", "XML_ERROR_PUBLICID",
    "XML_ERROR_SUSPENDED", "XML_ERROR_NOT_SUSPENDED", "XML_ERROR_ABORTED", "XML_ERROR_FINISHED",
    "XML_ERROR_SUSPEND_PE", "XML_ERROR_RESERVED_PREFIX_XML", "XML_ERROR_RESERVED_PREFIX_XMLNS",
    "XML_ERROR_RESERVED_NAMESPACE_URI", "XML_ERROR_INVALID_ARGUMENT", "XML_ERROR_NO_BUFFER",
    "XML_ERROR_AMPLIFICATION_LIMIT_BREACH", "XML_ERROR_NOT_STARTED")


class _State:
    """
        What a pyexpat parser object holds (CPython's xmlparseobject), apart
        from the object, so that its attributes are set without the object's
        __setattr__.
    """

    __slots__ = ("core", "handlers", "intern", "buffer", "buffer_size", "buffer_used", "ordered", "specified",
                 "ns_prefixes", "in_callback", "running", "stopped", "pending", "default_slot", "extref_error",
                 "deferral")

    def __init__(self, core: object, intern: dict | None):
        """
            A parser's state.

            :param core: Its _loupxml.Parser.
            :param intern: The dict that interns names, or None.
        """
        self.core = core
        self.handlers = [None] * len(_HANDLER_NAMES)
        self.intern = intern
        # The text buffered for the character data handler (buffer_text),
        # or None when buffering is off; buffer_used counts its UTF-8 bytes.
        self.buffer = None
        self.buffer_size = 8192
        self.buffer_used = 0
        self.ordered = False
        self.specified = False
        self.ns_prefixes = False
        self.in_callback = False
        # Inside this parser's event loop; a handler stopped the parser
        # there (XML_StopParser), which the loop is to act on.
        self.running = False
        self.stopped = False
        # The exception a handler's result raised: no handler is called
        # until the Parse call ends, which raises it.
        self.pending = None
        # Which handler expat's default slot calls (_DEFAULT,
        # _DEFAULT_EXPAND or None).
        self.default_slot = None
        # A handler raised: expat's external entity handler is the one that
        # refuses every entity.
        self.extref_error = False
        self.deferral = True
        return


class ExpatError(Exception):
    pass


ExpatError.__module__ = "xml.parsers.expat"


def _new_error(core: object, code: int, message: str | None = None) -> ExpatError:
    """
        The ExpatError for an error code, at the parser's current position
        (pyexpat's set_error).

        :param core: The _loupxml.Parser.
        :param code: The expat error code.
        :param message: The message, when it is not the code's own with the
            position.

        :returns: The error.
    """
    lineno = core.line()
    column = core.column()
    if message is None:
        text = _loupxml.error_string(code=code)
        if text is None:
            text = "(null)"
        message = text + ": line " + str(lineno) + ", column " + str(column)
    err = ExpatError(message)
    err.code = code
    err.lineno = lineno
    err.offset = column
    return err


def _intern(table: dict | None, name: str | None) -> str | None:
    """
        A name, interned in the parser's intern dict (pyexpat's
        string_intern): its first occurrence becomes the entry. None is
        interned too.

        :param table: The intern dict, or None.
        :param name: The name.

        :returns: The interned name.
    """
    if table is None:
        return name
    value = dict.get(table, name, _NOARG)
    if value is _NOARG:
        dict.__setitem__(table, name, name)
        return name
    return value


def _c_long(value: object) -> int:
    """
        A handler's result as expat's int handlers take it: as a C long
        (PyLong_AsLong), then truncated to a C int.

        :param value: The result.

        :returns: The int.
        :raises: TypeError, OverflowError
    """
    number = _operator.index(value)
    if number < _LONG_MIN or number > _LONG_MAX:
        raise OverflowError("Python int too large to convert to C long")
    low = number & 0xFFFFFFFF
    return low


def _encoding_map(name: str) -> list:
    """
        The map of an encoding expat does not know (pyexpat's
        PyUnknownEncodingHandler): each byte's code point by Python's codec,
        -1 for a byte it cannot decode.

        :param name: The encoding's name.

        :returns: 256 code points.
        :raises: LookupError, ValueError
    """
    text = _ENCODING_TEMPLATE.decode(name, "replace")
    if len(text) != 256:
        raise ValueError("multi-byte encodings are not supported")
    codes = [ord(c) if c != "�" else -1 for c in text]
    return codes


def _bytes_of(data: object) -> bytes:
    """
        The bytes of a bytes-like object (PyObject_GetBuffer).

        :param data: The object.

        :returns: Its bytes.
        :raises: TypeError
    """
    if type(data) is bytes:
        return data
    if isinstance(data, (bytes, bytearray)):
        raw = bytes(data)
        return raw
    try:
        view = memoryview(data)
    except TypeError:
        raise TypeError("a bytes-like object is required, not '" + type(data).__name__ + "'") from None
    raw = view.tobytes()
    return raw


def _c_float(value: object) -> float:
    """
        A float argument as Argument Clinic's float converter takes it.

        :param value: The argument.

        :returns: Its value.
        :raises: TypeError
    """
    if isinstance(value, float):
        return value
    kind = type(value)
    if hasattr(kind, "__float__"):
        number = float(value)
        return number
    if hasattr(kind, "__index__"):
        number = float(_operator.index(value))
        return number
    raise TypeError("must be real number, not " + kind.__name__)


def _c_unsigned_long_long(value: object) -> int:
    """
        An unsigned long long argument as Argument Clinic takes it.

        :param value: The argument.

        :returns: Its value.
        :raises: TypeError, ValueError, OverflowError
    """
    number = _operator.index(value)
    if number < 0:
        raise ValueError("Cannot convert negative int")
    if number >= _ULLONG_LIMIT:
        raise OverflowError("Python int too large for C unsigned long long")
    return number


def _str_arg(value: object, func: str, which: str, none_ok: bool) -> str | None:
    """
        A str argument, as Argument Clinic's str converter checks it.

        :param value: The argument.
        :param func: The function's name, for the message.
        :param which: "argument 'name'" or "argument N", for the message.
        :param none_ok: Whether None is accepted.

        :returns: The str, or None.
        :raises: TypeError, ValueError
    """
    if value is None and none_ok:
        return None
    if not isinstance(value, str):
        wanted = "str or None" if none_ok else "str"
        # Argument Clinic names None itself, not its type
        given = type(value).__name__
        if value is None:
            given = "None"
        raise TypeError(func + "() " + which + " must be " + wanted + ", not " + given)
    if "\0" in value:
        raise ValueError("embedded null character")
    return value


class xmlparser:
    # The docstrings of this class and its methods are CPython's, which
    # pydoc and the tests read.
    """XML parser"""

    __slots__ = ("_st",)

    def __new__(cls, *args, **kwargs):
        raise TypeError("cannot create 'pyexpat.xmlparser' instances")

    def __init_subclass__(cls, **kwargs):
        raise TypeError("type 'pyexpat.xmlparser' is not an acceptable base type")

    # ------------------------------------------------------------ parsing

    def Parse(self, data, isfinal=False, /):
        """Parse XML data.

'data' can be a bytes-like object or a string.  If it is a string,
the encoding declaration in the XML data is ignored.
'isfinal' should be true at end of input."""
        final = bool(isfinal)
        st = self._st
        if st.in_callback:
            raise RuntimeError("cannot call Parse() from within a handler")
        core = st.core
        if isinstance(data, str):
            raw = data.encode("utf-8")
            core.set_encoding(name="utf-8")
        else:
            raw = _bytes_of(data=data)
        ok = True
        start = 0
        while len(raw) - start > _MAX_CHUNK_SIZE:
            core.feed(data=raw[start:start + _MAX_CHUNK_SIZE], final=False)
            ok = self._run()
            if not ok:
                break
            start = start + _MAX_CHUNK_SIZE
        if ok:
            if start > 0:
                raw = raw[start:]
            core.feed(data=raw, final=final)
            ok = self._run()
        result = self._parse_result(ok=ok)
        return result

    def ParseFile(self, file, /):
        """Parse XML data from a binary file-like object.

Its read() method should return bytes."""
        st = self._st
        if st.in_callback:
            raise RuntimeError("cannot call ParseFile() from within a handler")
        read = getattr(file, "read", _NOARG)
        if read is _NOARG:
            raise TypeError("argument must have 'read' attribute")
        core = st.core
        ok = True
        while True:
            if core.is_finished():
                # XML_GetBuffer refuses a finished parser
                core.feed_buffer(data=b"", request=_BUF_SIZE, final=False)
                ok = self._run()
                break
            data = read(_BUF_SIZE)
            if not isinstance(data, (bytes, bytearray)):
                raise TypeError("read() did not return a bytes object (type=" + type(data).__name__ + ")")
            if len(data) > _BUF_SIZE:
                raise ValueError("read() returned too much data: " + str(_BUF_SIZE) + " bytes requested, "
                                 + str(len(data)) + " returned")
            core.feed_buffer(data=bytes(data), request=_BUF_SIZE, final=len(data) == 0)
            ok = self._run()
            if not ok or len(data) == 0:
                break
        result = self._parse_result(ok=ok)
        return result

    def _parse_result(self, ok: bool) -> int:
        """
            The result of a parse (pyexpat's get_parse_result): its error, or
            1 once the buffered text is flushed.

            :param ok: Whether the parse succeeded.

            :returns: 1.
            :raises: ExpatError
        """
        st = self._st
        if not ok:
            err = _new_error(core=st.core, code=st.core.error_code())
            raise err
        self._flush_between()
        return 1

    def _run(self) -> bool:
        """
            Delivers the events of what was fed until the parser needs input,
            is done or fails.

            :returns: False when it failed.
        """
        st = self._st
        core = st.core
        st.running = True
        try:
            while True:
                try:
                    ev = core.next()
                except BaseException:
                    # making the event's arguments failed (a content model
                    # too deep): pyexpat makes them in the handler's call
                    self._flag_error()
                    st.stopped = False
                    core.abort(code=_ERROR_ABORTED)
                    raise
                kind = ev[0]
                if kind < 0:
                    break
                if st.pending is not None:
                    self._drain(kind=kind)
                    continue
                try:
                    if kind == _KIND_CHARACTERS:
                        self._characters(text=ev[1], size=ev[2])
                    else:
                        _DISPATCH[kind](self, ev)
                except BaseException:
                    self._flag_error()
                    code = _ERROR_ABORTED
                    if kind == _KIND_EXTERNAL_ENTITY_REF:
                        code = _ERROR_EXTERNAL_ENTITY_HANDLING
                    elif kind == _KIND_NOT_STANDALONE:
                        code = _ERROR_NOT_STANDALONE
                    st.stopped = False
                    core.abort(code=code)
                    raise
                if st.stopped:
                    # a handler stopped the parser and went on
                    st.stopped = False
                    core.abort(code=_ERROR_ABORTED)
        finally:
            st.running = False
        if st.pending is not None:
            exc = st.pending
            st.pending = None
            raise exc
        ok = kind != _KIND_FAILED
        return ok

    def _drain(self, kind: int) -> None:
        """
            An event after a handler's result raised: expat goes on with the
            input, but each handler returns at once. An int handler returns
            0, which refuses an external entity or a document that is not
            standalone; an unknown encoding is not known.

            :param kind: The event's kind.
        """
        st = self._st
        if kind == _KIND_EXTERNAL_ENTITY_REF:
            if st.handlers[_EXTERNAL_ENTITY_REF] is not None or st.extref_error:
                st.core.fail(code=_ERROR_EXTERNAL_ENTITY_HANDLING)
        elif kind == _KIND_NOT_STANDALONE:
            if st.handlers[_NOT_STANDALONE] is not None:
                st.core.fail(code=_ERROR_NOT_STANDALONE)
        return

    def _flag_error(self) -> None:
        """
            A handler raised (pyexpat's flag_error): every handler is cleared
            and external entities are refused from now on.
        """
        st = self._st
        core = st.core
        for index in range(len(st.handlers)):
            st.handlers[index] = None
            kind = _HANDLER_KINDS[index]
            if kind >= 0:
                core.set_interest(kind=kind, on=False)
        core.set_default(on=False, expand=True)
        st.default_slot = None
        core.set_interest(kind=_KIND_EXTERNAL_ENTITY_REF, on=True)
        st.extref_error = True
        return

    def _stop(self) -> None:
        """
            XML_StopParser(parser, XML_FALSE), after a handler raised outside
            the delivery of an event: in the event loop, the loop stops the
            parse after the event; otherwise the parser is finished.
        """
        st = self._st
        if st.running:
            st.stopped = True
        else:
            st.core.stop()
        return

    def _call(self, handler: object, args: tuple) -> object:
        """
            Calls a handler with the parser marked as in a callback.

            :param handler: The handler.
            :param args: Its arguments.

            :returns: Its result.
        """
        st = self._st
        st.in_callback = True
        try:
            result = handler(*args)
        finally:
            st.in_callback = False
        return result

    # ------------------------------------------------------ character data

    def _characters(self, text: str, size: int) -> None:
        """
            Character data (pyexpat's my_CharacterDataHandler): to the
            handler, or into the buffer when buffer_text is on.

            :param text: The text.
            :param size: Its UTF-8 length.
        """
        st = self._st
        if st.handlers[_CHARACTER_DATA] is None:
            return
        if st.buffer is None:
            self._call_characters(text=text)
            return
        if st.buffer_used + size > st.buffer_size:
            self._flush()
            if st.handlers[_CHARACTER_DATA] is None:
                return
            if st.buffer is None:
                self._call_characters(text=text)
                return
        if size > st.buffer_size:
            self._call_characters(text=text)
            st.buffer_used = 0
        else:
            st.buffer.append(text)
            st.buffer_used = st.buffer_used + size
        return

    def _call_characters(self, text: str) -> None:
        """
            Calls the character data handler, if any.

            :param text: The text.
        """
        handler = self._st.handlers[_CHARACTER_DATA]
        if handler is None:
            return
        self._call(handler=handler, args=(text,))
        return

    def _flush(self) -> None:
        """
            Passes the buffered text to the character data handler (pyexpat's
            flush_character_buffer).
        """
        st = self._st
        if st.buffer is None or st.buffer_used == 0:
            return
        text = "".join(st.buffer)
        st.buffer.clear()
        st.buffer_used = 0
        self._call_characters(text=text)
        return

    def _flush_between(self) -> None:
        """
            Flushes the buffered text outside the delivery of an event (a
            setter, the end of a parse): a handler that raises stops the
            parser.
        """
        st = self._st
        if st.buffer is None or st.buffer_used == 0:
            return
        try:
            self._flush()
        except BaseException:
            self._flag_error()
            self._stop()
            raise
        return

    def _handler_result(self, name: str, value: object) -> int:
        """
            The result of an int handler as expat takes it. A result that is
            no int raises when the parse call ends, with a note; until then
            no handler is called.

            :param name: The handler's event name, for the note.
            :param value: The result.

            :returns: The C int, nonzero after an invalid result.
        """
        try:
            number = _c_long(value=value)
        except BaseException as exc:
            exc.add_note("invalid '" + name + "' event handler return value")
            self._st.pending = exc
            return -1
        return number

    # ------------------------------------------------------------- events

    def _start_element(self, ev: tuple) -> None:
        st = self._st
        handler = self._ready(index=_START_ELEMENT)
        if handler is None:
            return
        table = st.intern
        attrs = ev[2]
        count = len(attrs)
        if st.specified:
            count = ev[3]
        if st.ordered:
            if count < len(attrs):
                del attrs[count:]
            if table is not None:
                for i in range(0, count, 2):
                    attrs[i] = _intern(table=table, name=attrs[i])
            container = attrs
        else:
            container = {}
            for i in range(0, count, 2):
                container[_intern(table=table, name=attrs[i])] = attrs[i + 1]
        name = _intern(table=table, name=ev[1])
        self._call(handler=handler, args=(name, container))
        return

    def _end_element(self, ev: tuple) -> None:
        st = self._st
        handler = self._ready(index=_END_ELEMENT)
        if handler is None:
            return
        self._call(handler=handler, args=(_intern(table=st.intern, name=ev[1]),))
        return

    def _processing_instruction(self, ev: tuple) -> None:
        st = self._st
        handler = self._ready(index=_PROCESSING_INSTRUCTION)
        if handler is None:
            return
        self._call(handler=handler, args=(_intern(table=st.intern, name=ev[1]), ev[2]))
        return

    def _comment(self, ev: tuple) -> None:
        self._plain(index=_COMMENT, args=(ev[1],))
        return

    def _start_cdata(self, ev: tuple) -> None:
        self._plain(index=_START_CDATA, args=())
        return

    def _end_cdata(self, ev: tuple) -> None:
        self._plain(index=_END_CDATA, args=())
        return

    def _start_namespace(self, ev: tuple) -> None:
        st = self._st
        handler = self._ready(index=_START_NAMESPACE_DECL)
        if handler is None:
            return
        table = st.intern
        prefix = _intern(table=table, name=ev[1])
        uri = _intern(table=table, name=ev[2])
        self._call(handler=handler, args=(prefix, uri))
        return

    def _end_namespace(self, ev: tuple) -> None:
        st = self._st
        handler = self._ready(index=_END_NAMESPACE_DECL)
        if handler is None:
            return
        self._call(handler=handler, args=(_intern(table=st.intern, name=ev[1]),))
        return

    def _xml_decl(self, ev: tuple) -> None:
        self._plain(index=_XML_DECL, args=(ev[1], ev[2], ev[3]))
        return

    def _start_doctype(self, ev: tuple) -> None:
        st = self._st
        handler = self._ready(index=_START_DOCTYPE_DECL)
        if handler is None:
            return
        table = st.intern
        name = _intern(table=table, name=ev[1])
        sysid = _intern(table=table, name=ev[2])
        pubid = _intern(table=table, name=ev[3])
        self._call(handler=handler, args=(name, sysid, pubid, ev[4]))
        return

    def _end_doctype(self, ev: tuple) -> None:
        self._plain(index=_END_DOCTYPE_DECL, args=())
        return

    def _entity_decl(self, ev: tuple) -> None:
        st = self._st
        handler = self._ready(index=_ENTITY_DECL)
        if handler is None:
            return
        table = st.intern
        name = _intern(table=table, name=ev[1])
        base = _intern(table=table, name=ev[4])
        sysid = _intern(table=table, name=ev[5])
        pubid = _intern(table=table, name=ev[6])
        notation = _intern(table=table, name=ev[7])
        self._call(handler=handler, args=(name, ev[2], ev[3], base, sysid, pubid, notation))
        return

    def _unparsed_entity_decl(self, ev: tuple) -> None:
        st = self._st
        handler = self._ready(index=_UNPARSED_ENTITY_DECL)
        if handler is None:
            return
        table = st.intern
        args = tuple([_intern(table=table, name=x) for x in ev[1:6]])
        self._call(handler=handler, args=args)
        return

    def _notation_decl(self, ev: tuple) -> None:
        st = self._st
        handler = self._ready(index=_NOTATION_DECL)
        if handler is None:
            return
        table = st.intern
        args = tuple([_intern(table=table, name=x) for x in ev[1:5]])
        self._call(handler=handler, args=args)
        return

    def _element_decl(self, ev: tuple) -> None:
        st = self._st
        handler = self._ready(index=_ELEMENT_DECL)
        if handler is None:
            return
        model = ev[2]
        name = _intern(table=st.intern, name=ev[1])
        self._call(handler=handler, args=(name, model))
        return

    def _attlist_decl(self, ev: tuple) -> None:
        st = self._st
        handler = self._ready(index=_ATTLIST_DECL)
        if handler is None:
            return
        table = st.intern
        element = _intern(table=table, name=ev[1])
        attr = _intern(table=table, name=ev[2])
        self._call(handler=handler, args=(element, attr, ev[3], ev[4], ev[5]))
        return

    def _external_entity_ref(self, ev: tuple) -> None:
        st = self._st
        if st.handlers[_EXTERNAL_ENTITY_REF] is None:
            if st.extref_error:
                st.core.fail(code=_ERROR_EXTERNAL_ENTITY_HANDLING)
            return
        handler = self._ready(index=_EXTERNAL_ENTITY_REF)
        if handler is None:
            # cleared while the text was flushed: pyexpat's handler then
            # returns 0, which refuses the entity
            st.core.fail(code=_ERROR_EXTERNAL_ENTITY_HANDLING)
            return
        table = st.intern
        base = _intern(table=table, name=ev[2])
        sysid = _intern(table=table, name=ev[3])
        pubid = _intern(table=table, name=ev[4])
        result = self._call(handler=handler, args=(ev[1], base, sysid, pubid))
        number = self._handler_result(name="ExternalEntityRef", value=result)
        if number == 0:
            st.core.fail(code=_ERROR_EXTERNAL_ENTITY_HANDLING)
        return

    def _skipped_entity(self, ev: tuple) -> None:
        st = self._st
        handler = self._ready(index=_SKIPPED_ENTITY)
        if handler is None:
            return
        self._call(handler=handler, args=(_intern(table=st.intern, name=ev[1]), ev[2]))
        return

    def _not_standalone(self, ev: tuple) -> None:
        st = self._st
        if st.handlers[_NOT_STANDALONE] is None:
            return
        handler = self._ready(index=_NOT_STANDALONE)
        if handler is None:
            # cleared while the text was flushed: pyexpat's handler then
            # returns 0
            st.core.fail(code=_ERROR_NOT_STANDALONE)
            return
        result = self._call(handler=handler, args=())
        number = self._handler_result(name="NotStandalone", value=result)
        if number == 0:
            st.core.fail(code=_ERROR_NOT_STANDALONE)
        return

    def _unknown_encoding(self, ev: tuple) -> None:
        """
            An encoding the parser does not know: its map from Python's codec
            (pyexpat's PyUnknownEncodingHandler). When there is none, the
            parse fails with XML_ERROR_UNKNOWN_ENCODING and raises the codec's
            error.
        """
        try:
            codes = _encoding_map(name=ev[1])
        except BaseException as exc:
            self._st.pending = exc
            return
        self._st.core.set_encoding_map(map=codes)
        return

    def _default(self, ev: tuple) -> None:
        st = self._st
        slot = st.default_slot
        if slot is None:
            return
        self._plain(index=slot, args=(ev[1],))
        return

    def _plain(self, index: int, args: tuple) -> None:
        """
            Calls handler `index` with `args`, after flushing the buffered
            text (pyexpat's VOID_HANDLER).

            :param index: The handler.
            :param args: Its arguments.
        """
        handler = self._ready(index=index)
        if handler is None:
            return
        self._call(handler=handler, args=args)
        return

    def _ready(self, index: int) -> object:
        """
            The handler to call for an event, after flushing the buffered
            text (pyexpat's have_handler and flush_character_buffer). The
            flush runs the character data handler, which can change this
            one, so it is read again after it.

            :param index: The handler.

            :returns: The handler, or None when there is none.
        """
        st = self._st
        handler = st.handlers[index]
        if handler is None:
            return None
        if st.buffer_used > 0:
            self._flush()
            handler = st.handlers[index]
        return handler

    # ------------------------------------------------------------ methods

    def SetBase(self, base, /):
        """Set the base URL for the parser."""
        value = _str_arg(value=base, func="SetBase", which="argument", none_ok=False)
        self._st.core.set_base(base=value)
        return None

    def GetBase(self, /):
        """Return base URL string for the parser."""
        base = self._st.core.get_base()
        return base

    def GetInputContext(self, /):
        """Return the input which generated the current event as bytes.

The data is in the encoding of the entity which contains the text.
It extends to the end of the currently buffered input, therefore it
can contain also the data of the following events, and if the event
was generated by a large amount of text, not all of it may be
available."""
        st = self._st
        if not st.in_callback:
            return None
        context = st.core.input_context()
        return context

    def ExternalEntityParserCreate(self, context, encoding=_NOARG, /):
        """Create a parser for parsing an external entity based on the information passed to the ExternalEntityRefHandler."""
        ctx = _str_arg(value=context, func="ExternalEntityParserCreate", which="argument 1", none_ok=True)
        enc = None
        if encoding is not _NOARG:
            enc = _str_arg(value=encoding, func="ExternalEntityParserCreate", which="argument 2", none_ok=False)
        st = self._st
        core = st.core.external_parser(context=ctx, encoding=enc)
        child = _State(core=core, intern=st.intern)
        child.buffer_size = st.buffer_size
        if st.buffer is not None:
            child.buffer = []
        child.ordered = st.ordered
        child.specified = st.specified
        child.ns_prefixes = st.ns_prefixes
        child.deferral = st.deferral
        child.handlers = list(st.handlers)
        child.default_slot = st.default_slot
        child.extref_error = st.extref_error
        parser = _new_parser(st=child)
        return parser

    def SetParamEntityParsing(self, flag, /):
        """Controls parsing of parameter entities (including the external DTD subset).

Possible flag values are XML_PARAM_ENTITY_PARSING_NEVER,
XML_PARAM_ENTITY_PARSING_UNLESS_STANDALONE and
XML_PARAM_ENTITY_PARSING_ALWAYS. Returns true if setting the flag
was successful."""
        number = _operator.index(flag)
        if number < -_INT_MAX - 1 or number > _INT_MAX:
            raise OverflowError("Python int too large to convert to C int")
        mode = 2
        if number == 0 or number == 1:
            mode = number
        done = self._st.core.set_pe_parsing(mode=mode)
        result = 1 if done else 0
        return result

    def UseForeignDTD(self, flag=True, /):
        """Allows the application to provide an artificial external subset if one is not specified as part of the document instance.

This readily allows the use of a 'default' document type controlled
by the application, while still getting the advantage of providing
document type information to the parser.  'flag' defaults to True if
not provided."""
        on = bool(flag)
        core = self._st.core
        code = core.use_foreign_dtd(on=on)
        if code != 0:
            err = _new_error(core=core, code=code)
            raise err
        return None

    def SetReparseDeferralEnabled(self, enabled, /):
        """Enable/Disable reparse deferral; enabled by default with Expat >=2.6.0."""
        on = bool(enabled)
        st = self._st
        st.core.set_deferral(on=on)
        st.deferral = on
        return None

    def GetReparseDeferralEnabled(self, /):
        """Retrieve reparse deferral enabled status; always returns false with Expat <2.6.0."""
        return self._st.deferral

    def SetBillionLaughsAttackProtectionActivationThreshold(self, threshold, /):
        """Sets the number of output bytes needed to activate protection against billion laughs attacks.

The number of output bytes includes amplification from entity
expansion and reading DTD files.

Parser objects usually have a protection activation threshold of
8 MiB, but the actual default value depends on the underlying Expat
library.

Activation thresholds below 4 MiB are known to break support for
DITA 1.3 payload and are hence not recommended."""
        number = _c_unsigned_long_long(value=threshold)
        core = self._st.core
        if not core.set_amplification_threshold(n=min(number, _LONG_MAX)):
            raise _new_error(core=core, code=_ERROR_INVALID_ARGUMENT, message="parser must be a root parser")
        return None

    def SetBillionLaughsAttackProtectionMaximumAmplification(self, max_factor, /):
        """Sets the maximum tolerated amplification factor for protection against billion laughs attacks.

The amplification factor is calculated as "(direct + indirect) /
direct" while parsing, where "direct" is the number of bytes read
from the primary document in parsing and "indirect" is the number of
bytes added by expanding entities and reading external DTD files,
combined.

The 'max_factor' value must be a non-NaN floating point value
greater than or equal to 1.0.  Amplification factors greater than
30,000 can be observed in the middle of parsing even with benign
files in practice.  In particular, the activation threshold should
be carefully chosen to avoid false positives.

Parser objects usually have a maximum amplification factor of 100,
but the actual default value depends on the underlying Expat
library."""
        factor = _c_float(value=max_factor)
        self._set_factor(factor=factor, memory=False)
        return None

    def SetAllocTrackerActivationThreshold(self, threshold, /):
        """Sets the number of allocated bytes of dynamic memory needed to activate protection against disproportionate use of RAM.

Parser objects usually have an allocation activation threshold of
64 MiB, but the actual default value depends on the underlying Expat
library."""
        number = _c_unsigned_long_long(value=threshold)
        core = self._st.core
        if not core.set_memory_threshold(n=min(number, _LONG_MAX)):
            raise _new_error(core=core, code=_ERROR_INVALID_ARGUMENT, message="parser must be a root parser")
        return None

    def SetAllocTrackerMaximumAmplification(self, max_factor, /):
        """Sets the maximum amplification factor between direct input and bytes of dynamic memory allocated.

The amplification factor is calculated as "allocated / direct" while
parsing, where "direct" is the number of bytes read from the primary
document in parsing and "allocated" is the number of bytes of
dynamic memory allocated in the parser hierarchy.

The 'max_factor' value must be a non-NaN floating point value
greater than or equal to 1.0.  Amplification factors greater than
100.0 can be observed near the start of parsing even with benign
files in practice.  In particular, the activation threshold should
be carefully chosen to avoid false positives.

Parser objects usually have a maximum amplification factor of 100,
but the actual default value depends on the underlying Expat
library."""
        factor = _c_float(value=max_factor)
        self._set_factor(factor=factor, memory=True)
        return None

    def _set_factor(self, factor: float, memory: bool) -> None:
        """
            Sets a maximum amplification factor (pyexpat's
            set_maximum_amplification).

            :param factor: The factor.
            :param memory: The allocation tracker's, not the billion laughs
                protection's.

            :raises: ExpatError
        """
        core = self._st.core
        if memory:
            done = core.set_memory_factor(f=factor)
        else:
            done = core.set_amplification_factor(f=factor)
        if done:
            return
        if factor != factor or factor < 1.0:
            raise _new_error(core=core, code=_ERROR_INVALID_ARGUMENT, message="'max_factor' must be at least 1.0")
        raise _new_error(core=core, code=_ERROR_INVALID_ARGUMENT, message="parser must be a root parser")

    # --------------------------------------------------------- attributes

    def __getattr__(self, name):
        raise AttributeError("'pyexpat.xmlparser' object has no attribute '" + name + "'", name=name, obj=self)

    def __dir__(self):
        """
            The parser's attributes as CPython lists them: the helpers this
            Python class has and the C type does not are left out.

            :returns: The names.
        """
        names = []
        for name in object.__dir__(self):
            if name.startswith("_") and not name.startswith("__"):
                continue
            names.append(name)
        return names

    def __setattr__(self, name, value):
        index = _HANDLER_INDEX.get(name)
        if index is not None:
            self._set_handler(index=index, value=value)
            return
        setter = _FLAG_SETTERS.get(name)
        if setter is not None:
            setter(self, value=value)
            return
        if name in _READONLY_NAMES:
            raise AttributeError("attribute '" + name + "' of 'pyexpat.xmlparser' objects is not writable")
        if name == "intern":
            raise AttributeError("readonly attribute")
        raise AttributeError("'pyexpat.xmlparser' object has no attribute '" + name
                             + "' and no __dict__ for setting new attributes", name=name, obj=self)

    def __delattr__(self, name):
        if name in _HANDLER_INDEX or name in _FLAG_NAMES:
            raise RuntimeError("Cannot delete attribute")
        if name in _READONLY_NAMES:
            raise AttributeError("attribute '" + name + "' of 'pyexpat.xmlparser' objects is not writable")
        if name == "intern":
            raise AttributeError("readonly attribute")
        raise AttributeError("'pyexpat.xmlparser' object has no attribute '" + name
                             + "' and no __dict__ for setting new attributes", name=name, obj=self)

    def _set_handler(self, index: int, value: object) -> None:
        """
            Sets handler `index` (pyexpat's xmlparse_handler_setter). The
            character data handler flushes the buffer first; set to None in a
            callback, it leaves expat a handler that does nothing.

            :param index: The handler.
            :param value: The handler, or None.
        """
        st = self._st
        if index == _CHARACTER_DATA:
            self._flush_between()
        on = value is not None
        if not on and index == _CHARACTER_DATA and st.in_callback:
            on = True
        st.handlers[index] = value
        core = st.core
        if index == _DEFAULT or index == _DEFAULT_EXPAND:
            core.set_default(on=on, expand=index == _DEFAULT_EXPAND)
            st.default_slot = index if on else None
            return
        if index == _EXTERNAL_ENTITY_REF:
            st.extref_error = False
        core.set_interest(kind=_HANDLER_KINDS[index], on=on)
        return

    def _set_buffer_text(self, value: object) -> None:
        on = bool(value)
        st = self._st
        if on:
            if st.buffer is None:
                st.buffer = []
                st.buffer_used = 0
        elif st.buffer is not None:
            self._flush_between()
            st.buffer = None
        return

    def _set_buffer_size(self, value: object) -> None:
        if not isinstance(value, int):
            raise TypeError("buffer_size must be an integer")
        if value < _LONG_MIN or value > _LONG_MAX:
            raise OverflowError("Python int too large to convert to C long")
        if value <= 0:
            raise ValueError("buffer_size must be greater than zero")
        st = self._st
        if value == st.buffer_size:
            return
        if value > _INT_MAX:
            raise ValueError("buffer_size must not be greater than " + str(_INT_MAX))
        if st.buffer is not None and st.buffer_used != 0:
            self._flush_between()
        st.buffer = []
        st.buffer_size = int(value)
        return

    def _set_ordered(self, value: object) -> None:
        self._st.ordered = bool(value)
        return

    def _set_specified(self, value: object) -> None:
        self._st.specified = bool(value)
        return

    def _set_ns_prefixes(self, value: object) -> None:
        on = bool(value)
        st = self._st
        st.ns_prefixes = on
        st.core.set_triplets(on=on)
        return

    @property
    def buffer_text(self):
        return self._st.buffer is not None

    @property
    def buffer_size(self):
        return self._st.buffer_size

    @property
    def buffer_used(self):
        return self._st.buffer_used

    @property
    def ordered_attributes(self):
        return self._st.ordered

    @property
    def specified_attributes(self):
        return self._st.specified

    @property
    def namespace_prefixes(self):
        return self._st.ns_prefixes

    @property
    def intern(self):
        return self._st.intern

    @property
    def ErrorCode(self):
        return self._st.core.error_code()

    @property
    def ErrorLineNumber(self):
        return self._st.core.line()

    @property
    def ErrorColumnNumber(self):
        return self._st.core.column()

    @property
    def ErrorByteIndex(self):
        return self._st.core.byte_index()

    @property
    def CurrentLineNumber(self):
        return self._st.core.line()

    @property
    def CurrentColumnNumber(self):
        return self._st.core.column()

    @property
    def CurrentByteIndex(self):
        return self._st.core.byte_index()


def _handler_property(index: int) -> property:
    """
        The property of handler `index`.

        :param index: The handler.

        :returns: The property.
    """
    def get(self: "XMLParserType") -> object:
        handler = self._st.handlers[index]
        return handler
    prop = property(get)
    return prop


for _index, _name in enumerate(_HANDLER_NAMES):
    setattr(xmlparser, _name, _handler_property(index=_index))
del _index, _name

_HANDLER_INDEX = {name: i for i, name in enumerate(_HANDLER_NAMES)}

_FLAG_SETTERS = {
    "buffer_text": xmlparser._set_buffer_text,
    "buffer_size": xmlparser._set_buffer_size,
    "ordered_attributes": xmlparser._set_ordered,
    "specified_attributes": xmlparser._set_specified,
    "namespace_prefixes": xmlparser._set_ns_prefixes,
}

# The method each event kind calls (Characters has its own path).
_DISPATCH = (
    xmlparser._start_element, xmlparser._end_element, None, xmlparser._processing_instruction,
    xmlparser._comment, xmlparser._start_cdata, xmlparser._end_cdata, xmlparser._start_namespace,
    xmlparser._end_namespace, xmlparser._xml_decl, xmlparser._start_doctype, xmlparser._end_doctype,
    xmlparser._entity_decl, xmlparser._unparsed_entity_decl, xmlparser._notation_decl,
    xmlparser._element_decl, xmlparser._attlist_decl, xmlparser._external_entity_ref,
    xmlparser._skipped_entity, xmlparser._not_standalone, xmlparser._unknown_encoding, xmlparser._default)


def _new_parser(st: _State) -> "XMLParserType":
    """
        A parser object with the given state.

        :param st: Its state.

        :returns: The parser.
    """
    parser = object.__new__(XMLParserType)
    object.__setattr__(parser, "_st", st)
    return parser


# ------------------------------------------------------------ the module

def ParserCreate(encoding=None, namespace_separator=None, intern=_NOARG):
    """Return a new XML parser object."""
    enc = _str_arg(value=encoding, func="ParserCreate", which="argument 'encoding'", none_ok=True)
    sep = _str_arg(value=namespace_separator, func="ParserCreate", which="argument 'namespace_separator'",
                   none_ok=True)
    if sep is not None and len(sep.encode("utf-8")) > 1:
        raise ValueError("namespace_separator must be at most one character, omitted, or None")
    if intern is None:
        table = None
    elif intern is _NOARG:
        table = {}
    elif not isinstance(intern, dict):
        raise TypeError("intern must be a dictionary")
    else:
        table = intern
    core = _loupxml.Parser(encoding=enc, separator=sep)
    core.set_interest(kind=_KIND_UNKNOWN_ENCODING, on=True)
    st = _State(core=core, intern=table)
    parser = _new_parser(st=st)
    return parser


def ErrorString(code, /):
    """Returns string error for given number."""
    number = _operator.index(code)
    if number < _LONG_MIN or number > _LONG_MAX:
        raise OverflowError("Python int too large to convert to C long")
    # XML_ErrorString takes an enum: a C int
    number = ((number + (1 << 31)) & 0xFFFFFFFF) - (1 << 31)
    message = _loupxml.error_string(code=number)
    return message


error = ExpatError
# pyexpat names the type only XMLParserType
XMLParserType = xmlparser
del xmlparser
EXPAT_VERSION = "expat_2.11.0"
version_info = (2, 11, 0)
native_encoding = "UTF-8"


def _make_errors() -> object:
    """
        The pyexpat.errors module: each error's message by its name, and
        the codes and messages dicts.

        :returns: The module.
    """
    module = type(_sys)("pyexpat.errors", "Constants used to describe error conditions.")
    codes = {}
    messages = {}
    for i, name in enumerate(_ERROR_NAMES):
        code = i + 1
        message = _loupxml.error_string(code=code)
        setattr(module, name, message)
        codes[message] = code
        messages[code] = message
    module.codes = codes
    module.messages = messages
    return module


def _make_model() -> object:
    """
        The pyexpat.model module: the content model constants.

        :returns: The module.
    """
    module = type(_sys)("pyexpat.model", "Constants used to interpret content model information.")
    module.XML_CTYPE_EMPTY = 1
    module.XML_CTYPE_ANY = 2
    module.XML_CTYPE_MIXED = 3
    module.XML_CTYPE_NAME = 4
    module.XML_CTYPE_CHOICE = 5
    module.XML_CTYPE_SEQ = 6
    module.XML_CQUANT_NONE = 0
    module.XML_CQUANT_OPT = 1
    module.XML_CQUANT_REP = 2
    module.XML_CQUANT_PLUS = 3
    return module


errors = _make_errors()
model = _make_model()
_sys.modules["pyexpat.errors"] = errors
_sys.modules["pyexpat.model"] = model

features = [("sizeof(XML_Char)", 1), ("sizeof(XML_LChar)", 1), ("XML_DTD", 0), ("XML_CONTEXT_BYTES", 1024),
            ("XML_NS", 0), ("XML_BLAP_MAX_AMP", 100), ("XML_BLAP_ACT_THRES", 8388608), ("XML_GE", 0),
            ("XML_AT_MAX_AMP", 100), ("XML_AT_ACT_THRES", 67108864)]

XML_PARAM_ENTITY_PARSING_NEVER = 0
XML_PARAM_ENTITY_PARSING_UNLESS_STANDALONE = 1
XML_PARAM_ENTITY_PARSING_ALWAYS = 2

ParserCreate = _loup.builtin_function(ParserCreate, "pyexpat.ParserCreate")
ErrorString = _loup.builtin_function(ErrorString, "pyexpat.ErrorString")
