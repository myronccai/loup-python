"""The functions in this module allow compression and decompression using the
zlib library, which is based on GNU zip.

adler32(string[, start]) -- Compute an Adler-32 checksum.
adler32_combine(adler1, adler2, len2, /) -- Combine two Adler-32 checksums.
compress(data[, level]) -- Compress data, with compression level 0-9 or -1.
compressobj([level[, ...]]) -- Return a compressor object.
crc32(string[, start]) -- Compute a CRC-32 checksum.
crc32_combine(crc1, crc2, len2, /) -- Combine two CRC-32 checksums.
decompress(string,[wbits],[bufsize]) -- Decompresses a compressed string.
decompressobj([wbits[, zdict]]) -- Return a decompressor object.

'wbits' is window buffer size and container format.
Compressor objects support compress() and flush() methods; decompressor
objects support decompress() and flush()."""

# loup-python's version of CPython's C module zlib (Modules/zlibmodule.c),
# over the system's libz: the "zl_" calls of _os.ccall
# (src/zlibnative.loup) run deflate() and inflate(), and this module keeps
# CPython's loops, attributes and errors around them. Under `loup run`,
# which cannot call C libraries, importing it raises ImportError, as when
# CPython is built without zlib.

import _os

MAX_WBITS = 15
DEFLATED = 8
DEF_MEM_LEVEL = 8
DEF_BUF_SIZE = 16384
Z_NO_COMPRESSION = 0
Z_BEST_SPEED = 1
Z_BEST_COMPRESSION = 9
Z_DEFAULT_COMPRESSION = -1
Z_FILTERED = 1
Z_HUFFMAN_ONLY = 2
Z_RLE = 3
Z_FIXED = 4
Z_DEFAULT_STRATEGY = 0
Z_NO_FLUSH = 0
Z_PARTIAL_FLUSH = 1
Z_SYNC_FLUSH = 2
Z_FULL_FLUSH = 3
Z_FINISH = 4
Z_BLOCK = 5
Z_TREES = 6

# zlib's return codes.
_Z_OK = 0
_Z_STREAM_END = 1
_Z_NEED_DICT = 2
_Z_STREAM_ERROR = -2
_Z_DATA_ERROR = -3
_Z_MEM_ERROR = -4
_Z_BUF_ERROR = -5
_Z_VERSION_ERROR = -6

# The stream kinds of the zl_ calls.
_DEFLATE = 0
_INFLATE = 1

# The output chunk zl_run collects in.
_CHUNK = 262144

_UINT_MAX = 0xFFFFFFFF
_INT_MAX = 0x7FFFFFFF
_INT_MIN = -0x80000000


def _version() -> str:
    """
        zlibVersion(), or ImportError when libz cannot be called.

        :returns: The version text.
        :raises: ImportError
    """
    code, _, blobs = _os.ccall("zl_version")
    if code != 0:
        err_msg = "zlib is not available: loup-python cannot call libz under loup run"
        raise ImportError(err_msg, name="zlib")
    text = blobs[0].decode("ascii")
    return text


ZLIB_VERSION = _version()
ZLIB_RUNTIME_VERSION = ZLIB_VERSION


class error(Exception):
    pass


def _type_name(value: object) -> str:
    """
        The name CPython's messages give the type of a value.

        :param value: The value.

        :returns: Its type's name.
    """
    name = type(value).__name__
    return name


def _index(value: object) -> int:
    """
        An int argument, through __index__.

        :param value: The argument.

        :returns: The int.
        :raises: TypeError
    """
    if isinstance(value, int):
        result = int(value)
        return result
    method = getattr(type(value), "__index__", None)
    if method is None:
        err_msg = f"'{_type_name(value)}' object cannot be interpreted as an integer"
        raise TypeError(err_msg)
    result = method(value)
    return result


def _c_int(value: object) -> int:
    """
        An argument CPython converts to a C int.

        :param value: The argument.

        :returns: The int.
        :raises: TypeError, OverflowError
    """
    number = _index(value)
    if number > _INT_MAX:
        raise OverflowError("signed integer is greater than maximum")
    if number < _INT_MIN:
        raise OverflowError("signed integer is less than minimum")
    return number


def _c_ssize(value: object) -> int:
    """
        An argument CPython converts to a Py_ssize_t.

        :param value: The argument.

        :returns: The int.
        :raises: TypeError, OverflowError
    """
    number = _index(value)
    if number > 0x7FFFFFFFFFFFFFFF or number < -0x8000000000000000:
        raise OverflowError("Python int too large to convert to C ssize_t")
    return number


def _c_uint_mask(value: object) -> int:
    """
        An argument CPython converts to an unsigned int, keeping the low 32
        bits (unsigned_int(bitwise=True)).

        :param value: The argument.

        :returns: The int.
        :raises: TypeError
    """
    number = _index(value)
    result = number & _UINT_MAX
    return result


def _buffer(value: object) -> bytes:
    """
        The bytes of a bytes-like argument (a Py_buffer).

        :param value: The argument.

        :returns: A copy of its bytes.
        :raises: TypeError
    """
    if isinstance(value, bytes):
        return value
    err_msg = f"a bytes-like object is required, not '{_type_name(value)}'"
    if isinstance(value, str):
        raise TypeError(err_msg)
    try:
        view = memoryview(value)
    except TypeError:
        raise TypeError(err_msg) from None
    result = view.tobytes()
    return result


def _zlib_error(code: int, msg: bytes, what: str) -> error:
    """
        CPython's zlib_error(): the zlib.error for a return code, with the
        stream's message or a description of the code.

        :param code: The return code.
        :param msg: strm->msg (empty when it was NULL).
        :param what: What was being done ("while compressing data", ...).

        :returns: The exception to raise.
    """
    zmsg = None
    if code == _Z_VERSION_ERROR:
        zmsg = "library version mismatch"
    if zmsg is None and len(msg) > 0:
        zmsg = msg.decode("latin-1")
    if zmsg is None:
        if code == _Z_BUF_ERROR:
            zmsg = "incomplete or truncated stream"
        elif code == _Z_STREAM_ERROR:
            zmsg = "inconsistent stream state"
        elif code == _Z_DATA_ERROR:
            zmsg = "invalid input data"
    if zmsg is None:
        text = f"Error {code} {what}"
    else:
        text = f"Error {code} {what}: {zmsg[:200]}"
    exc = error(text)
    return exc


def _new_deflate(level: int, method: int, wbits: int, mem_level: int, strategy: int) -> tuple:
    """
        deflateInit2() on a new stream.

        :param level: The compression level.
        :param method: The method (DEFLATED).
        :param wbits: The window size and container.
        :param mem_level: The memory level.
        :param strategy: The strategy.

        :returns: (return code, handle or 0, message).
    """
    code, ints, blobs = _os.ccall("zl_deflate_new", level, method, wbits, mem_level, strategy)
    if code != _Z_OK:
        msg = blobs[0] if len(blobs) > 0 else b""
        result = (code, 0, msg)
        return result
    result = (code, ints[0], b"")
    return result


def _new_inflate(wbits: int) -> tuple:
    """
        inflateInit2() on a new stream.

        :param wbits: The window size and container.

        :returns: (return code, handle or 0, message).
    """
    code, ints, blobs = _os.ccall("zl_inflate_new", wbits)
    if code != _Z_OK:
        msg = blobs[0] if len(blobs) > 0 else b""
        result = (code, 0, msg)
        return result
    result = (code, ints[0], b"")
    return result


def _set_dict(handle: int, kind: int, zdict: bytes) -> tuple:
    """
        deflateSetDictionary() or inflateSetDictionary().

        :param handle: The stream.
        :param kind: _DEFLATE or _INFLATE.
        :param zdict: The dictionary.

        :returns: (return code, message).
    """
    if len(zdict) > _UINT_MAX:
        raise OverflowError("zdict length does not fit in an unsigned int")
    code, _, blobs = _os.ccall("zl_set_dict", handle, kind, zdict)
    msg = blobs[0] if len(blobs) > 0 else b""
    result = (code, msg)
    return result


def _run(handle: int, kind: int, data: bytes, flush: int, limit: int) -> tuple:
    """
        Feeds data through deflate() or inflate() (src/zlibnative.loup's
        zl_run).

        :param handle: The stream.
        :param kind: _DEFLATE or _INFLATE.
        :param data: The input.
        :param flush: The flush mode.
        :param limit: The most output wanted (-1: no limit).

        :returns: (last return code, output, bytes of data not used, message).
    """
    code, ints, blobs = _os.ccall("zl_run", handle, kind, flush, limit, _CHUNK, data)
    if code == _Z_MEM_ERROR and len(ints) == 0:
        raise MemoryError("Insufficient memory for buffer allocation")
    left = ints[0]
    msg = blobs[0]
    output = b"".join(blobs[1:])
    result = (code, output, left, msg)
    return result


def _end(handle: int, kind: int) -> int:
    """
        deflateEnd() or inflateEnd().

        :param handle: The stream.
        :param kind: _DEFLATE or _INFLATE.

        :returns: The return code.
    """
    code, _, _ = _os.ccall("zl_end", handle, kind)
    return code


def _copy(handle: int, kind: int) -> tuple:
    """
        deflateCopy() or inflateCopy() into a new stream.

        :param handle: The stream.
        :param kind: _DEFLATE or _INFLATE.

        :returns: (return code, the new handle or 0).
    """
    code, ints, _ = _os.ccall("zl_copy", handle, kind)
    if code != _Z_OK:
        result = (code, 0)
        return result
    result = (code, ints[0])
    return result


def compress(data, /, level=Z_DEFAULT_COMPRESSION, wbits=MAX_WBITS):
    """Returns a bytes object containing compressed data.

  data
    Binary data to be compressed.
  level
    Compression level, in 0-9 or -1.
  wbits
    The window buffer size and container format."""
    buf = _buffer(data)
    level_value = _c_int(level)
    wbits_value = _c_int(wbits)
    code, handle, msg = _new_deflate(level_value, DEFLATED, wbits_value, DEF_MEM_LEVEL, Z_DEFAULT_STRATEGY)
    if code == _Z_MEM_ERROR:
        raise MemoryError("Out of memory while compressing data")
    if code == _Z_STREAM_ERROR:
        raise error("Bad compression level")
    if code != _Z_OK:
        raise _zlib_error(code, msg, "while compressing data")
    code, output, _, msg = _run(handle, _DEFLATE, buf, Z_FINISH, -1)
    if code == _Z_STREAM_ERROR:
        _end(handle, _DEFLATE)
        raise _zlib_error(code, msg, "while compressing data")
    code = _end(handle, _DEFLATE)
    if code != _Z_OK:
        raise _zlib_error(code, b"", "while finishing compression")
    return output


def decompress(data, /, wbits=MAX_WBITS, bufsize=DEF_BUF_SIZE):
    """Returns a bytes object containing the uncompressed data.

  data
    Compressed data.
  wbits
    The window buffer size and container format.
  bufsize
    The initial output buffer size."""
    buf = _buffer(data)
    wbits_value = _c_int(wbits)
    size = _c_ssize(bufsize)
    if size < 0:
        raise ValueError("bufsize cannot be negative")
    code, handle, msg = _new_inflate(wbits_value)
    if code == _Z_MEM_ERROR:
        raise MemoryError("Out of memory while decompressing data")
    if code != _Z_OK:
        raise _zlib_error(code, msg, "while preparing to decompress data")
    code, output, _, msg = _run(handle, _INFLATE, buf, Z_FINISH, -1)
    if code == _Z_MEM_ERROR:
        _end(handle, _INFLATE)
        raise MemoryError("Out of memory while decompressing data")
    if code != _Z_STREAM_END:
        _end(handle, _INFLATE)
        raise _zlib_error(code, msg, "while decompressing data")
    code = _end(handle, _INFLATE)
    if code != _Z_OK:
        raise _zlib_error(code, b"", "while finishing decompression")
    return output


def _no_instances(cls: type) -> None:
    """
        The TypeError for creating an instance of a type CPython does not
        let Python code instantiate.

        :param cls: The type.

        :raises: TypeError
    """
    err_msg = f"cannot create '{cls.__module__}.{cls.__qualname__}' instances"
    raise TypeError(err_msg)


class Compress:

    def __new__(cls, *args, **kwargs):
        _no_instances(cls)
        return None

    def __init_subclass__(cls, **kwargs):
        err_msg = "type 'zlib.Compress' is not an acceptable base type"
        raise TypeError(err_msg)

    def __reduce_ex__(self, protocol, /):
        raise TypeError("cannot pickle 'zlib.Compress' object")

    def compress(self, data, /):
        """Returns a bytes object containing compressed data.

  data
    Binary data to be compressed.

After calling this function, some of the input data may still
be stored in internal buffers for later processing.
Call the flush() method to clear these buffers."""
        buf = _buffer(data)
        code, output, _, msg = _run(self._handle, _DEFLATE, buf, Z_NO_FLUSH, -1)
        if code == _Z_STREAM_ERROR:
            raise _zlib_error(code, msg, "while compressing data")
        return output

    def flush(self, mode=Z_FINISH, /):
        """Return a bytes object containing any remaining compressed data.

  mode
    One of the constants Z_SYNC_FLUSH, Z_FULL_FLUSH, Z_FINISH.
    If mode == Z_FINISH, the compressor object can no longer be
    used after calling the flush() method.  Otherwise, more data
    can still be compressed."""
        mode_value = _c_int(mode)
        if mode_value == Z_NO_FLUSH:
            return b""
        code, output, _, msg = _run(self._handle, _DEFLATE, b"", mode_value, -1)
        if code == _Z_STREAM_ERROR:
            raise _zlib_error(code, msg, "while flushing")
        if code == _Z_STREAM_END and mode_value == Z_FINISH:
            code = _end(self._handle, _DEFLATE)
            if code != _Z_OK:
                raise _zlib_error(code, b"", "while finishing compression")
            self._live = False
        elif code != _Z_OK and code != _Z_BUF_ERROR:
            raise _zlib_error(code, msg, "while flushing")
        return output

    def copy(self, /):
        """Return a copy of the compression object."""
        code, handle = _copy(self._handle, _DEFLATE)
        if code == _Z_STREAM_ERROR:
            raise ValueError("Inconsistent stream state")
        if code == _Z_MEM_ERROR:
            raise MemoryError("Can't allocate memory for compression object")
        if code != _Z_OK:
            raise _zlib_error(code, b"", "while copying compression object")
        other = object.__new__(type(self))
        other._handle = handle
        other._live = True
        return other

    def __copy__(self, /):
        result = self.copy()
        return result

    def __deepcopy__(self, memo, /):
        result = self.copy()
        return result


class Decompress:

    def __new__(cls, *args, **kwargs):
        _no_instances(cls)
        return None

    def __init_subclass__(cls, **kwargs):
        err_msg = "type 'zlib.Decompress' is not an acceptable base type"
        raise TypeError(err_msg)

    def __reduce_ex__(self, protocol, /):
        raise TypeError("cannot pickle 'zlib.Decompress' object")

    @property
    def unused_data(self):
        return self._unused_data

    @property
    def unconsumed_tail(self):
        return self._unconsumed_tail

    @property
    def eof(self):
        return self._eof

    def _save_unconsumed(self, data: bytes, left: int, code: int) -> None:
        """
            CPython's save_unconsumed_input(): input after the end of the
            stream goes to unused_data, input the output limit left over to
            unconsumed_tail.

            :param data: The input of the call.
            :param left: How many bytes at its end were not used.
            :param code: The call's last return code.
        """
        remaining = left
        if code == _Z_STREAM_END and remaining > 0:
            self._unused_data = self._unused_data + data[len(data) - remaining:]
            remaining = 0
        if remaining > 0 or len(self._unconsumed_tail) > 0:
            self._unconsumed_tail = data[len(data) - remaining:]
        return

    def decompress(self, data, /, max_length=0):
        """Return a bytes object containing the decompressed version of the data.

  data
    The binary data to decompress.
  max_length
    The maximum allowable length of the decompressed data.
    Unconsumed input data will be stored in
    the unconsumed_tail attribute.

After calling this function, some of the input data may still be
stored in internal buffers for later processing.
Call the flush() method to clear these buffers."""
        buf = _buffer(data)
        limit = _c_ssize(max_length)
        if limit < 0:
            raise ValueError("max_length cannot be negative")
        if limit == 0:
            limit = -1
        pieces = []
        produced = 0
        current = buf
        while True:
            room = -1 if limit < 0 else limit - produced
            code, output, left, msg = _run(self._handle, _INFLATE, current, Z_SYNC_FLUSH, room)
            pieces.append(output)
            produced = produced + len(output)
            if code == _Z_NEED_DICT and self._zdict is not None:
                code, msg = _set_dict(self._handle, _INFLATE, _buffer(self._zdict))
                if code != _Z_OK:
                    raise _zlib_error(code, msg, "while setting zdict")
                current = current[len(current) - left:]
                continue
            break
        self._save_unconsumed(current, left, code)
        if code == _Z_STREAM_END:
            self._eof = True
        elif code != _Z_OK and code != _Z_BUF_ERROR:
            raise _zlib_error(code, msg, "while decompressing data")
        result = b"".join(pieces)
        return result

    def flush(self, length=DEF_BUF_SIZE, /):
        """Return a bytes object containing any remaining decompressed data.

  length
    the initial size of the output buffer."""
        size = _c_ssize(length)
        if size <= 0:
            raise ValueError("length must be greater than zero")
        if not self._live:
            return b""
        data = self._unconsumed_tail
        code, output, left, msg = _run(self._handle, _INFLATE, data, Z_FINISH, -1)
        self._save_unconsumed(data, left, code)
        if code == _Z_STREAM_END:
            self._eof = True
            self._live = False
            code = _end(self._handle, _INFLATE)
            if code != _Z_OK:
                raise _zlib_error(code, b"", "while finishing decompression")
        elif code != _Z_OK and code != _Z_BUF_ERROR:
            raise _zlib_error(code, msg, "while decompressing data")
        return output

    def copy(self, /):
        """Return a copy of the decompression object."""
        code, handle = _copy(self._handle, _INFLATE)
        if code == _Z_STREAM_ERROR:
            raise ValueError("Inconsistent stream state")
        if code == _Z_MEM_ERROR:
            raise MemoryError("Can't allocate memory for decompression object")
        if code != _Z_OK:
            raise _zlib_error(code, b"", "while copying decompression object")
        other = object.__new__(type(self))
        other._handle = handle
        other._live = True
        other._zdict = self._zdict
        other._unused_data = self._unused_data
        other._unconsumed_tail = self._unconsumed_tail
        other._eof = self._eof
        return other

    def __copy__(self, /):
        result = self.copy()
        return result

    def __deepcopy__(self, memo, /):
        result = self.copy()
        return result


# CPython's module does not name its stream types: compressobj() and
# decompressobj() are the only way to make them.
_CompressType = Compress
_DecompressType = Decompress
del Compress, Decompress

_NO_ZDICT = object()


def compressobj(level=Z_DEFAULT_COMPRESSION, method=DEFLATED, wbits=MAX_WBITS, memLevel=DEF_MEM_LEVEL,
                strategy=Z_DEFAULT_STRATEGY, zdict=_NO_ZDICT):
    """Return a compressor object.

  level
    The compression level (an integer in the range 0-9 or -1; default is
    currently equivalent to 6).  Higher compression levels are slower,
    but produce smaller results.
  method
    The compression algorithm.  If given, this must be DEFLATED.
  wbits
    +9 to +15: The base-two logarithm of the window size.  Include a zlib
        container.
    -9 to -15: Generate a raw stream.
    +25 to +31: Include a gzip container.
  memLevel
    Controls the amount of memory used for internal compression state.
    Valid values range from 1 to 9.  Higher values result in higher memory
    usage, faster compression, and smaller output.
  strategy
    Used to tune the compression algorithm.  Possible values are
    Z_DEFAULT_STRATEGY, Z_FILTERED, and Z_HUFFMAN_ONLY.
  zdict
    The predefined compression dictionary - a sequence of bytes
    containing subsequences that are likely to occur in the input data."""
    level_value = _c_int(level)
    method_value = _c_int(method)
    wbits_value = _c_int(wbits)
    mem_value = _c_int(memLevel)
    strategy_value = _c_int(strategy)
    dict_bytes = None
    if zdict is not _NO_ZDICT:
        dict_bytes = _buffer(zdict)
        if len(dict_bytes) > _UINT_MAX:
            raise OverflowError("zdict length does not fit in an unsigned int")
    code, handle, msg = _new_deflate(level_value, method_value, wbits_value, mem_value, strategy_value)
    if code == _Z_MEM_ERROR:
        raise MemoryError("Can't allocate memory for compression object")
    if code == _Z_STREAM_ERROR:
        raise ValueError("Invalid initialization option")
    if code != _Z_OK:
        raise _zlib_error(code, msg, "while creating compression object")
    if dict_bytes is not None:
        code, msg = _set_dict(handle, _DEFLATE, dict_bytes)
        if code == _Z_STREAM_ERROR:
            raise ValueError("Invalid dictionary")
        if code != _Z_OK:
            raise ValueError("deflateSetDictionary()")
    obj = object.__new__(_CompressType)
    obj._handle = handle
    obj._live = True
    return obj


def _check_zdict(zdict: object) -> None:
    """
        decompressobj()'s check that zdict is bytes-like.

        :param zdict: The argument.

        :raises: TypeError
    """
    if isinstance(zdict, (bytes, bytearray, memoryview)):
        return
    try:
        memoryview(zdict)
    except TypeError:
        raise TypeError("zdict argument must support the buffer protocol") from None
    return


def decompressobj(wbits=MAX_WBITS, zdict=_NO_ZDICT):
    """Return a decompressor object.

  wbits
    The window buffer size and container format.
  zdict
    The predefined compression dictionary.  This must be the same
    dictionary as used by the compressor that produced the input data."""
    wbits_value = _c_int(wbits)
    stored = None
    if zdict is not _NO_ZDICT:
        _check_zdict(zdict)
        stored = zdict
    code, handle, msg = _new_inflate(wbits_value)
    if code == _Z_STREAM_ERROR:
        raise ValueError("Invalid initialization option")
    if code == _Z_MEM_ERROR:
        raise MemoryError("Can't allocate memory for decompression object")
    if code != _Z_OK:
        raise _zlib_error(code, msg, "while creating decompression object")
    if stored is not None and wbits_value < 0:
        code, msg = _set_dict(handle, _INFLATE, _buffer(stored))
        if code != _Z_OK:
            raise _zlib_error(code, msg, "while setting zdict")
    obj = object.__new__(_DecompressType)
    obj._handle = handle
    obj._live = True
    obj._zdict = stored
    obj._unused_data = b""
    obj._unconsumed_tail = b""
    obj._eof = False
    return obj


class _ZlibDecompressor:
    """Create a decompressor object for decompressing data incrementally.

  zdict
    The predefined compression dictionary. This is a sequence of bytes
    (such as a bytes object) containing subsequences that are expected
    to occur frequently in the data that is to be compressed. Those
    subsequences that are expected to be most common should come at the
    end of the dictionary. This must be the same dictionary as used by the
    compressor that produced the input data."""


    def __new__(cls, wbits=MAX_WBITS, zdict=_NO_ZDICT):
        wbits_value = _c_int(wbits)
        stored = None if zdict is _NO_ZDICT else zdict
        code, handle, msg = _new_inflate(wbits_value)
        if code == _Z_STREAM_ERROR:
            raise ValueError("Invalid initialization option")
        if code == _Z_MEM_ERROR:
            raise MemoryError("Can't allocate memory for decompression object")
        if code != _Z_OK:
            raise _zlib_error(code, msg, "while creating decompression object")
        if stored is not None and wbits_value < 0:
            code, msg = _set_dict(handle, _INFLATE, _buffer(stored))
            if code != _Z_OK:
                raise _zlib_error(code, msg, "while setting zdict")
        self = object.__new__(cls)
        self._handle = handle
        self._live = True
        self._zdict = stored
        self._unused_data = b""
        self._pending = b""
        self._eof = False
        self._needs_input = True
        return self

    def __init_subclass__(cls, **kwargs):
        err_msg = "type 'zlib._ZlibDecompressor' is not an acceptable base type"
        raise TypeError(err_msg)

    def __reduce_ex__(self, protocol, /):
        raise TypeError("cannot pickle 'zlib._ZlibDecompressor' object")

    @property
    def eof(self):
        """True if the end-of-stream marker has been reached."""
        return self._eof

    @property
    def unused_data(self):
        """Data found after the end of the compressed stream."""
        return self._unused_data

    @property
    def needs_input(self):
        """True if more input is needed before more decompressed data can be produced."""
        return self._needs_input

    def decompress(self, data, max_length=-1):
        """Decompress *data*, returning uncompressed data as bytes.

If *max_length* is nonnegative, returns at most *max_length* bytes
of decompressed data.  If this limit is reached and further output
can be produced, *self.needs_input* will be set to ``False``.  In
this case, the next call to *decompress()* may provide *data* as b''
to obtain more of the output.

If all of the input data was decompressed and returned (either
because this was less than *max_length* bytes, or because
*max_length* was negative), *self.needs_input* will be set to True.

Attempting to decompress data after the end of stream is reached
raises an EOFError.  Any data found after the end of the stream is
ignored and saved in the unused_data attribute."""
        buf = _buffer(data)
        limit = _c_ssize(max_length)
        if self._eof:
            raise EOFError("End of stream already reached")
        if limit < 0 or limit == 0x7FFFFFFFFFFFFFFF:
            limit = -1
        current = self._pending + buf
        code, output, left, msg = _run(self._handle, _INFLATE, current, Z_SYNC_FLUSH, limit)
        if code == _Z_NEED_DICT:
            self._pending = b""
            raise _zlib_error(code, msg, "while decompressing data")
        if code == _Z_STREAM_END:
            self._eof = True
            self._live = False
            code = _end(self._handle, _INFLATE)
            if code != _Z_OK:
                self._pending = b""
                raise _zlib_error(code, b"", "while finishing decompression")
        elif code != _Z_OK and code != _Z_BUF_ERROR:
            self._pending = b""
            raise _zlib_error(code, msg, "while decompressing data")
        tail = current[len(current) - left:]
        if self._eof:
            self._needs_input = False
            if left > 0:
                self._unused_data = tail
            self._pending = b""
        elif left == 0:
            self._pending = b""
            self._needs_input = True
        else:
            self._needs_input = False
            self._pending = tail
        return output


def adler32(data, value=1, /):
    """Compute an Adler-32 checksum of data.

  value
    Starting value of the checksum.

The returned checksum is an integer."""
    buf = _buffer(data)
    start = _c_uint_mask(value)
    _, ints, _ = _os.ccall("zl_adler32", start, buf)
    result = ints[0] & _UINT_MAX
    return result


def crc32(data, value=0, /):
    """Compute a CRC-32 checksum of data.

  value
    Starting value of the checksum.

The returned checksum is an integer."""
    buf = _buffer(data)
    start = _c_uint_mask(value)
    _, ints, _ = _os.ccall("zl_crc32", start, buf)
    result = ints[0] & _UINT_MAX
    return result


def _combine_length(name: str, len2: object) -> int:
    """
        The len2 argument of crc32_combine() and adler32_combine().

        :param name: The function.
        :param len2: The argument.

        :returns: The length.
        :raises: TypeError, ValueError, OverflowError
    """
    if not isinstance(len2, int):
        err_msg = f"{name}() argument 3 must be int, not {_type_name(len2)}"
        raise TypeError(err_msg)
    number = int(len2)
    if number > 0x7FFFFFFFFFFFFFFF or number < -0x8000000000000000:
        raise OverflowError("Python int too large to convert to C ssize_t")
    if number < 0:
        raise ValueError("len2 must be non-negative")
    return number


def adler32_combine(adler1, adler2, len2, /):
    """Combine two Adler-32 checksums into one.

  adler1
    Adler-32 checksum for sequence A
  adler2
    Adler-32 checksum for sequence B
  len2
    Length of sequence B

Given the Adler-32 checksum 'adler1' of a sequence A and the
Adler-32 checksum 'adler2' of a sequence B of length 'len2',
return the Adler-32 checksum of A and B concatenated."""
    first = _c_uint_mask(adler1)
    second = _c_uint_mask(adler2)
    length = _combine_length("adler32_combine", len2)
    _, ints, _ = _os.ccall("zl_adler32_combine", first, second, length)
    result = ints[0] & _UINT_MAX
    return result


def crc32_combine(crc1, crc2, len2, /):
    """Combine two CRC-32 checksums into one.

  crc1
    CRC-32 checksum for sequence A
  crc2
    CRC-32 checksum for sequence B
  len2
    Length of sequence B

Given the CRC-32 checksum 'crc1' of a sequence A and the
CRC-32 checksum 'crc2' of a sequence B of length 'len2',
return the CRC-32 checksum of A and B concatenated."""
    first = _c_uint_mask(crc1)
    second = _c_uint_mask(crc2)
    length = _combine_length("crc32_combine", len2)
    _, ints, _ = _os.ccall("zl_crc32_combine", first, second, length)
    result = ints[0] & _UINT_MAX
    return result


def __getattr__(name):
    """Module __getattr__"""
    if name == "__version__":
        import warnings
        warnings.warn("'__version__' is deprecated and slated for removal in Python 3.20",
                      DeprecationWarning, stacklevel=2)
        return "1.0"
    err_msg = f"module 'zlib' has no attribute {name!r}"
    raise AttributeError(err_msg)
