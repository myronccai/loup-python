"""
    loup-python's version of CPython's C module _struct (Modules/_struct.c),
    which CPython's struct.py imports: Struct, pack, pack_into, unpack,
    unpack_from, iter_unpack, calcsize, error and _clearcache.

    It follows the C module: the format grammar and its native ('@') and
    standard ('=', '<', '>', '!') tables, with the native sizes and
    alignments of a 64-bit (LP64) little-endian host, the same packing rules
    for every code (the complex codes F, D, Zf and Zd of 3.15 included) and
    the same error messages. Floats are packed through their IEEE 754 bit
    patterns, which _loup.double_bits and _loup.single_bits give; the
    half-precision code 'e' is rounded here as PyFloat_Pack2 rounds it, and
    signaling NaNs keep their payload as in PyFloat_Pack4.
"""

import sys as _sys
import _loup

__doc__ = """Functions to convert between Python values and C structs.
Python bytes objects are used to hold the data representing the C struct.
The format string (explained below) describes the layout of data
in the C struct.

The optional first format char indicates byte order, size and alignment:
  @: native order, size & alignment (default)
  =: native order, std. size & alignment
  <: little-endian, std. size & alignment
  >: big-endian, std. size & alignment
  !: same as >

The remaining characters indicate types of args and must match exactly;
these can be preceded by a decimal repeat count:
  x: pad byte (no data); c: char; b: signed byte; B: unsigned byte;
  ?: _Bool; h: short; H: unsigned short; i: int; I: unsigned int;
  l: long; L: unsigned long; q: long long; Q: unsigned long long;
  f: float; d: double; e: half-float;
  F: float complex; D: double complex.
Special cases (preceding decimal count indicates length):
  s: byte string (array of char); p: Pascal string (with count byte).
Special cases (only available in native format):
  n: ssize_t; N: size_t;
  P: an integer type that is wide enough to hold a pointer.
Whitespace between formats is ignored.

The variable struct.error is an exception raised on errors.
"""


class error(Exception):
    __module__ = "struct"


# Each table maps a code to (size, alignment). The native table is an LP64
# host's (macOS and Linux on arm64 and x86_64).
_NATIVE_TABLE = {
    "x": (1, 0), "b": (1, 0), "B": (1, 0), "c": (1, 0), "s": (1, 0), "p": (1, 0),
    "h": (2, 2), "H": (2, 2), "i": (4, 4), "I": (4, 4), "l": (8, 8), "L": (8, 8),
    "n": (8, 8), "N": (8, 8), "q": (8, 8), "Q": (8, 8), "?": (1, 1), "e": (2, 2),
    "f": (4, 4), "d": (8, 8), "F": (8, 4), "D": (16, 8), "Zf": (8, 4), "Zd": (16, 8),
    "P": (8, 8),
}
_STANDARD_TABLE = {
    "x": (1, 0), "b": (1, 0), "B": (1, 0), "c": (1, 0), "s": (1, 0), "p": (1, 0),
    "h": (2, 0), "H": (2, 0), "i": (4, 0), "I": (4, 0), "l": (4, 0), "L": (4, 0),
    "q": (8, 0), "Q": (8, 0), "?": (1, 0), "e": (2, 0), "f": (4, 0), "d": (8, 0),
    "F": (8, 0), "D": (16, 0), "Zf": (8, 0), "Zd": (16, 0),
}
_SIGNED = frozenset("bhilqn")
_UNSIGNED = frozenset("BHILQNP")
_SPACES = frozenset(" \t\n\r\x0b\x0c")
_COMPLEX = {"F": "f", "Zf": "f", "D": "d", "Zd": "d"}
_MAXCACHE = 100
_cache = {}


def _range_message(code, size, unsigned):
    """
        The message of a value out of range for an integer code of the given
        size (CPython's _range_error).
    """
    if unsigned:
        largest = (1 << (size * 8)) - 1
        message = f"'{code}' format requires 0 <= number <= {largest}"
        return message
    largest = (1 << (size * 8 - 1)) - 1
    message = f"'{code}' format requires {-largest - 1} <= number <= {largest}"
    return message


def _as_integer(value):
    """
        value as an int, through __index__ (CPython's get_pylong).
    """
    if isinstance(value, int):
        return value
    index = getattr(type(value), "__index__", None)
    if index is None:
        raise error("required argument is not an integer")
    result = index(value)
    if not isinstance(result, int):
        raise TypeError(f"__index__ returned non-int (type {type(result).__name__})")
    return result


def _as_double(value):
    """
        value as a float, as PyFloat_AsDouble converts it; any failure is
        struct.error.
    """
    if isinstance(value, float):
        return float(value)
    try:
        kind = type(value)
        to_float = getattr(kind, "__float__", None)
        if to_float is not None:
            result = to_float(value)
            if not isinstance(result, float):
                raise TypeError("__float__ returned non-float")
            return float(result)
        index = getattr(kind, "__index__", None)
        if index is None:
            raise TypeError("must be real number")
        number = float(index(value))
        return number
    except Exception:
        raise error("required argument is not a float") from None


def _as_complex(value):
    """
        value as (real, imag), as PyComplex_AsCComplex converts it; any
        failure is struct.error.
    """
    if isinstance(value, complex):
        return (value.real, value.imag)
    kind = type(value)
    to_complex = getattr(kind, "__complex__", None)
    try:
        if to_complex is not None:
            result = to_complex(value)
            if not isinstance(result, complex):
                raise TypeError("__complex__ returned non-complex")
            return (result.real, result.imag)
        real = _as_double(value)
        return (real, 0.0)
    except Exception:
        raise error("required argument is not a complex") from None


def _is_nan(x):
    return x != x


def _pack_double_bits(x):
    """
        The binary64 bit pattern of x, unsigned.
    """
    bits = _loup.double_bits(x) & 0xFFFFFFFFFFFFFFFF
    return bits


def _pack_single_bits(x, check):
    """
        The binary32 bit pattern of x, unsigned (PyFloat_Pack4): an overflow
        is OverflowError when check is set, and a signaling NaN stays one.
    """
    bits = _loup.single_bits(x) & 0xFFFFFFFF
    if check and (bits & 0x7FFFFFFF) == 0x7F800000 and x - x == 0.0:
        raise OverflowError("float too large to pack with f format")
    if _is_nan(x):
        double = _pack_double_bits(x)
        if (double & (1 << 51)) == 0 and (bits & 0x3FFFFF) != 0:
            bits &= ~(1 << 22)
    return bits


def _unpack_single(bits, keep_signaling):
    """
        The float of a binary32 bit pattern. With keep_signaling (the
        big-endian codes, PyFloat_Unpack4) a signaling NaN gives a signaling
        NaN double; the native and little-endian codes convert as C does,
        which makes it quiet (init_endian_tables gives them nu_float).
    """
    signed = bits - (1 << 32) if bits >= (1 << 31) else bits
    x = _loup.bits_single(signed)
    if keep_signaling and _is_nan(x) and (bits & (1 << 22)) == 0:
        double = _pack_double_bits(x) & ~(1 << 51)
        if double >= (1 << 63):
            double -= 1 << 64
        x = _loup.bits_double(double)
    return x


def _unpack_double(bits):
    signed = bits - (1 << 64) if bits >= (1 << 63) else bits
    x = _loup.bits_double(signed)
    return x


def _pack_half_bits(x):
    """
        The binary16 bit pattern of x (PyFloat_Pack2), rounded half to even.
    """
    if x == 0.0:
        sign = 1 if _loup.double_bits(x) < 0 else 0
        exponent = 0
        bits = 0
    elif x - x != 0.0 and not _is_nan(x):
        sign = 1 if x < 0.0 else 0
        exponent = 0x1F
        bits = 0
    elif _is_nan(x):
        double = _pack_double_bits(x)
        sign = double >> 63
        exponent = 0x1F
        bits = (double & 0xFFC0000000000) >> 42
        if bits == 0:
            bits |= 1 << 9
    else:
        sign = 1 if x < 0.0 else 0
        if sign:
            x = -x
        f, exponent = _frexp(x)
        f *= 2.0
        exponent -= 1
        if exponent >= 16:
            raise OverflowError("float too large to pack with e format")
        if exponent < -25:
            f = 0.0
            exponent = 0
        elif exponent < -14:
            f = f * (2.0 ** (14 + exponent))
            exponent = 0
        else:
            exponent += 15
            f -= 1.0
        f *= 1024.0
        bits = int(f)
        if (f - bits > 0.5) or (f - bits == 0.5 and bits % 2 == 1):
            bits += 1
            if bits == 1024:
                bits = 0
                exponent += 1
                if exponent == 31:
                    raise OverflowError("float too large to pack with e format")
    result = bits | (exponent << 10) | (sign << 15)
    return result


def _frexp(x):
    """
        (mantissa, exponent) of a positive finite x, mantissa in [0.5, 1),
        from its bit pattern (exact for subnormals too).
    """
    bits = _pack_double_bits(x)
    biased = (bits >> 52) & 0x7FF
    fraction = bits & 0xFFFFFFFFFFFFF
    if biased == 0:
        # A subnormal: shift the fraction up to a normal mantissa.
        shift = 53 - fraction.bit_length()
        fraction <<= shift
        biased = 1 - shift
        fraction &= 0xFFFFFFFFFFFFF
    mantissa = _unpack_double((1022 << 52) | fraction)
    result = (mantissa, biased - 1022)
    return result


def _unpack_half(bits):
    """
        The float of a binary16 bit pattern (PyFloat_Unpack2).
    """
    sign = (bits >> 15) & 1
    exponent = (bits >> 10) & 0x1F
    fraction = bits & 0x3FF
    if exponent == 0x1F:
        if fraction == 0:
            infinity = float("-inf") if sign else float("inf")
            return infinity
        double = (0xFFF0000000000000 if sign else 0x7FF0000000000000) + (fraction << 42)
        nan = _unpack_double(double)
        return nan
    x = fraction / 1024.0
    if exponent == 0:
        exponent = -14
    else:
        x += 1.0
        exponent -= 15
    x = x * (2.0 ** exponent)
    if sign:
        x = -x
    return x


def _bytes_like(obj):
    """
        The bytes of a bytes-like object (a buffer argument).
    """
    if isinstance(obj, (bytes, bytearray)):
        return obj
    if isinstance(obj, memoryview):
        data = obj.tobytes()
        return data
    if isinstance(obj, str) or getattr(type(obj), "__buffer__", None) is None:
        raise TypeError(f"a bytes-like object is required, not '{type(obj).__name__}'")
    data = memoryview(obj).tobytes()
    return data


def _writable(obj, function, argument):
    """
        obj, which must be a writable buffer (a bytearray or a writable
        memoryview).
    """
    if isinstance(obj, bytearray):
        return obj
    if isinstance(obj, memoryview) and not obj.readonly:
        return obj
    message = f"{function}() argument {argument} must be read-write bytes-like object, not {type(obj).__name__}"
    raise TypeError(message)


def _ssize(value):
    """
        An offset argument as an int (Py_ssize_t).
    """
    if isinstance(value, int):
        return value
    index = getattr(type(value), "__index__", None)
    if index is None:
        raise TypeError(f"'{type(value).__name__}' object cannot be interpreted as an integer")
    result = index(value)
    return result


def _compile(fmt):
    """
        The codes of a format string (CPython's prepare_s): (codes, size,
        number of values, byte order, native). Each code is (code, offset,
        item size, repeat); 's' and 'p' have their length as the item size
        and a repeat of 1.
    """
    if not fmt.isascii():
        raise ValueError("non-ASCII character in struct format")
    if "\0" in fmt:
        raise error("embedded null character")
    position = 0
    end = len(fmt)
    order = "@"
    if end > 0 and fmt[0] in "@=<>!":
        order = fmt[0]
        position = 1
    native = order == "@"
    table = _NATIVE_TABLE if native else _STANDARD_TABLE
    byteorder = "big" if order in ">!" else "little"
    codes = []
    size = 0
    count = 0
    while position < end:
        c = fmt[position]
        if c in _SPACES:
            position += 1
            continue
        if "0" <= c <= "9":
            start = position
            while position < end and "0" <= fmt[position] <= "9":
                position += 1
            num = int(fmt[start:position])
            if num > _sys.maxsize:
                raise error("total struct size too long")
            if position == end:
                raise error("repeat count given without format specifier")
            c = fmt[position]
        else:
            num = 1
        code = c
        if c == "Z" and position + 1 < end and fmt[position + 1] in "fd":
            code = fmt[position:position + 2]
        entry = table.get(code)
        if entry is None:
            raise error("bad char in struct format")
        itemsize, alignment = entry
        if alignment and size > 0:
            size += (alignment - 1) - (size - 1) % alignment
        position += len(code)
        if code == "s" or code == "p":
            codes.append((code, size, num, 1))
            count += 1
            size += num
        elif code == "x":
            size += num
        else:
            if num:
                codes.append((code, size, itemsize, num))
            count += num
            size += itemsize * num
        if size > _sys.maxsize:
            raise error("total struct size too long")
    result = (tuple(codes), size, count, byteorder, native)
    return result


def _pack_value(code, value, itemsize, byteorder, native):
    """
        The bytes of one value for a code other than 's', 'p' and 'x'.
    """
    if code in _SIGNED or code in _UNSIGNED:
        if code == "P":
            number = _as_integer(value)
            if number < -(1 << 63) or number >= (1 << 64):
                raise OverflowError("Python int too large to convert to C long")
            data = (number & 0xFFFFFFFFFFFFFFFF).to_bytes(8, byteorder)
            return data
        try:
            number = _as_integer(value)
        except OverflowError:
            raise error(_range_message(code, itemsize, code in _UNSIGNED)) from None
        if code in _UNSIGNED:
            if number < 0 or number >= (1 << (itemsize * 8)):
                raise error(_range_message(code, itemsize, True))
            data = number.to_bytes(itemsize, byteorder)
            return data
        limit = 1 << (itemsize * 8 - 1)
        if number < -limit or number >= limit:
            raise error(_range_message(code, itemsize, False))
        data = number.to_bytes(itemsize, byteorder, signed=True)
        return data
    if code == "?":
        data = b"\x01" if value else b"\x00"
        return data
    if code == "c":
        if not isinstance(value, bytes) or len(value) != 1:
            raise error("char format requires a bytes object of length 1")
        return bytes(value)
    if code == "d":
        data = _pack_double_bits(_as_double(value)).to_bytes(8, byteorder)
        return data
    if code == "f":
        data = _pack_single_bits(_as_double(value), True).to_bytes(4, byteorder)
        return data
    if code == "e":
        data = _pack_half_bits(_as_double(value)).to_bytes(2, byteorder)
        return data
    real, imag = _as_complex(value)
    if _COMPLEX[code] == "d":
        data = _pack_double_bits(real).to_bytes(8, byteorder) + _pack_double_bits(imag).to_bytes(8, byteorder)
        return data
    # C's native float complex is a cast, with no overflow check; the
    # little-endian standard code uses the native routine (init_endian_tables).
    check = not native and byteorder == "big"
    data = (_pack_single_bits(real, check).to_bytes(4, byteorder)
            + _pack_single_bits(imag, check).to_bytes(4, byteorder))
    return data


def _unpack_value(code, data, offset, itemsize, byteorder):
    """
        One value of a code other than 's', 'p' and 'x', from data at offset.
    """
    chunk = data[offset:offset + itemsize]
    if code in _SIGNED:
        number = int.from_bytes(chunk, byteorder, signed=True)
        return number
    if code in _UNSIGNED:
        number = int.from_bytes(chunk, byteorder)
        return number
    if code == "?":
        flag = chunk[0] != 0
        return flag
    if code == "c":
        return bytes(chunk)
    if code == "d":
        x = _unpack_double(int.from_bytes(chunk, byteorder))
        return x
    if code == "f":
        x = _unpack_single(int.from_bytes(chunk, byteorder), byteorder == "big")
        return x
    if code == "e":
        x = _unpack_half(int.from_bytes(chunk, byteorder))
        return x
    half = itemsize // 2
    if _COMPLEX[code] == "d":
        real = _unpack_double(int.from_bytes(chunk[:half], byteorder))
        imag = _unpack_double(int.from_bytes(chunk[half:], byteorder))
    else:
        real = _unpack_single(int.from_bytes(chunk[:half], byteorder), byteorder == "big")
        imag = _unpack_single(int.from_bytes(chunk[half:], byteorder), byteorder == "big")
    number = complex(real, imag)
    return number


class _ReadOnly:
    """
        A read-only attribute of Struct, as a C member descriptor behaves.
    """

    def __init__(self, field, doc):
        self._field = field
        self.__doc__ = doc

    def __get__(self, instance, owner=None):
        if instance is None:
            return self
        value = getattr(instance, self._field)
        return value

    def __set__(self, instance, value):
        raise AttributeError("readonly attribute")

    def __delete__(self, instance):
        raise AttributeError("readonly attribute")


class Struct:
    """Struct(format)
--

Create a compiled struct object.

Return a new Struct object which writes and reads binary data according
to the format string.  See help(struct) for more on format strings."""

    def __new__(cls, *args, **kwargs):
        self = object.__new__(cls)
        self._format = None
        self._codes = None
        self._size = -1
        self._count = -1
        self._byteorder = "little"
        self._native = True
        format = _MISSING
        if len(args) == 1 and len(kwargs) == 0:
            format = args[0]
        elif len(args) == 0 and len(kwargs) == 1 and "format" in kwargs:
            format = kwargs["format"]
        elif cls.__init__ is Struct.__init__:
            if len(args) + len(kwargs) > 1:
                raise TypeError(f"Struct() takes at most 1 argument ({len(args) + len(kwargs)} given)")
            raise TypeError("Struct() missing required argument 'format' (pos 1)")
        if format is not _MISSING:
            self._set_format(format)
        return self

    def __init__(self, format):
        if self._format is None or self._format != _format_text(format):
            self._set_format(format)

    def _set_format(self, format):
        text = _format_text(format)
        codes, size, count, byteorder, native = _compile(text)
        self._format = text
        self._codes = codes
        self._size = size
        self._count = count
        self._byteorder = byteorder
        self._native = native

    def _ready(self):
        if self._codes is None:
            raise RuntimeError("Struct object is not initialized")

    format = _ReadOnly("_format", "struct format string")
    size = _ReadOnly("_size", "struct size in bytes")

    def __repr__(self):
        self._ready()
        text = f"{type(self).__name__}({self._format!r})"
        return text

    def __sizeof__(self):
        self._ready()
        size = 72 + 32 * (len(self._codes) + 1)
        return size

    def _pack_into(self, buffer, offset, values):
        byteorder = self._byteorder
        native = self._native
        index = 0
        for code, start, itemsize, repeat in self._codes:
            if code == "s" or code == "p":
                value = values[index]
                index += 1
                if not isinstance(value, (bytes, bytearray)):
                    raise error(f"argument for '{code}' must be a bytes object")
                if code == "s":
                    data = bytes(value[:itemsize])
                    buffer[offset + start:offset + start + len(data)] = data
                    continue
                n = len(value)
                if itemsize == 0:
                    n = 0
                elif n > itemsize - 1:
                    n = itemsize - 1
                if n > 0:
                    buffer[offset + start + 1:offset + start + 1 + n] = bytes(value[:n])
                    buffer[offset + start] = n if n <= 255 else 255
                continue
            position = offset + start
            for _ in range(repeat):
                value = values[index]
                index += 1
                try:
                    data = _pack_value(code, value, itemsize, byteorder, native)
                except OverflowError:
                    if isinstance(value, int):
                        raise error("int too large to convert") from None
                    raise
                buffer[position:position + itemsize] = data
                position += itemsize

    def _unpack(self, data, offset):
        byteorder = self._byteorder
        values = []
        for code, start, itemsize, repeat in self._codes:
            position = offset + start
            if code == "s":
                values.append(bytes(data[position:position + itemsize]))
                continue
            if code == "p":
                n = 0
                if itemsize > 0:
                    n = data[position]
                    if n >= itemsize:
                        n = itemsize - 1
                values.append(bytes(data[position + 1:position + 1 + n]))
                continue
            for _ in range(repeat):
                values.append(_unpack_value(code, data, position, itemsize, byteorder))
                position += itemsize
        result = tuple(values)
        return result

    def pack(self, *values):
        """Pack values and return the packed bytes.

Return a bytes object containing the provided values packed
according to the struct format string.  See help(struct) for more on
format strings."""
        self._ready()
        if len(values) != self._count:
            raise error(f"pack expected {self._count} items for packing (got {len(values)})")
        buffer = bytearray(self._size)
        self._pack_into(buffer, 0, values)
        result = bytes(buffer)
        return result

    def pack_into(self, buffer, offset, /, *values):
        """Pack values and write the packed bytes into the buffer.

Pack the provided values according to the struct format string
and write the packed bytes into the writable buffer starting at
offset.  Note that the offset is a required argument.  A negative
offset counts from the end of the buffer.  See help(struct) for
more on format strings."""
        target = _writable(buffer, "pack_into", 1)
        self._pack_into_checked(target, _ssize(offset), values)

    def _pack_into_checked(self, target, offset, values):
        self._ready()
        size = self._size
        if len(values) != self._count:
            raise error(f"pack_into expected {self._count} items for packing (got {len(values)})")
        length = len(target) if not isinstance(target, memoryview) else target.nbytes
        if offset < 0:
            if offset + size > 0:
                raise error(f"no space to pack {size} bytes at offset {offset}")
            if offset + length < 0:
                raise error(f"offset {offset} out of range for {length}-byte buffer")
            offset += length
        if length - offset < size:
            raise error(f"pack_into requires a buffer of at least {size + offset} bytes for packing "
                        f"{size} bytes at offset {offset} (actual buffer size is {length})")
        scratch = bytearray(size)
        self._pack_into(scratch, 0, values)
        target[offset:offset + size] = scratch

    def unpack(self, buffer, /):
        """Return a tuple containing unpacked values.

Unpack according to the struct format string.  The buffer's
size in bytes must be the struct size.  See help(struct) for more on
format strings."""
        data = _bytes_like(buffer)
        self._ready()
        if len(data) != self._size:
            raise error(f"unpack requires a buffer of {self._size} bytes")
        result = self._unpack(data, 0)
        return result

    def unpack_from(self, buffer, offset=0):
        """Return a tuple containing unpacked values.

Values are unpacked according to the struct format string.  The
buffer's size in bytes, starting at position offset, must be at
least the struct size.  A negative offset counts from the end of
the buffer.  See help(struct) for more on format strings."""
        data = _bytes_like(buffer)
        offset = _ssize(offset)
        self._ready()
        size = self._size
        length = len(data)
        if offset < 0:
            if offset + size > 0:
                raise error(f"not enough data to unpack {size} bytes at offset {offset}")
            if offset + length < 0:
                raise error(f"offset {offset} out of range for {length}-byte buffer")
            offset += length
        if length - offset < size:
            raise error(f"unpack_from requires a buffer of at least {size + offset} bytes for unpacking "
                        f"{size} bytes at offset {offset} (actual buffer size is {length})")
        result = self._unpack(data, offset)
        return result

    def iter_unpack(self, buffer, /):
        """Return an iterator yielding tuples.

Tuples are unpacked from the given bytes source, like a repeated
invocation of unpack_from().  Requires that the bytes length be
a multiple of the struct size."""
        self._ready()
        if self._size == 0:
            raise error("cannot iteratively unpack with a struct of length 0")
        data = _bytes_like(buffer)
        if len(data) % self._size != 0:
            raise error(f"iterative unpacking requires a buffer of a multiple of {self._size} bytes")
        iterator = _new_unpack_iterator(self, data)
        return iterator


_MISSING = object()


def _format_text(format):
    """
        A format argument as a str: bytes are decoded as ASCII with
        surrogateescape.
    """
    if isinstance(format, str):
        return str(format)
    if isinstance(format, bytes):
        text = format.decode("ascii", "surrogateescape")
        return text
    raise TypeError(f"Struct() argument 1 must be a str or bytes object, not {type(format).__name__}")


class _UnpackIterator:
    def __new__(cls, *args, **kwargs):
        raise TypeError("cannot create '_struct.unpack_iterator' instances")

    def __iter__(self):
        return self

    def __next__(self):
        if self._struct is None:
            raise StopIteration
        if self._index >= len(self._data):
            self._struct = None
            self._data = b""
            raise StopIteration
        result = self._struct._unpack(self._data, self._index)
        self._index += self._struct._size
        return result

    def __length_hint__(self):
        if self._struct is None:
            return 0
        length = (len(self._data) - self._index) // self._struct._size
        return length


_UnpackIterator.__name__ = "unpack_iterator"
_UnpackIterator.__qualname__ = "unpack_iterator"


def _new_unpack_iterator(struct, data):
    iterator = object.__new__(_UnpackIterator)
    iterator._struct = struct
    iterator._data = data
    iterator._index = 0
    return iterator


def _get_struct(format):
    """
        The cached Struct of a format (CPython's cache_struct_converter).
    """
    key = format
    if isinstance(format, bytes):
        key = format.decode("ascii", "surrogateescape")
    if isinstance(key, str):
        found = _cache.get(key)
        if found is not None:
            return found
    struct = Struct(key)
    if len(_cache) >= _MAXCACHE:
        _cache.clear()
    try:
        _cache[key] = struct
    except TypeError:
        pass
    return struct


def _clearcache():
    """Clear the internal cache."""
    _cache.clear()


def calcsize(format, /):
    """Return size in bytes of the struct described by the format string."""
    size = _get_struct(format).size
    return size


def pack(format, /, *values):
    """Pack values and return the packed bytes.

Return a bytes object containing the provided values packed according
to the format string.  See help(struct) for more on format strings."""
    result = _get_struct(format).pack(*values)
    return result


def pack_into(format, buffer, offset, /, *values):
    """Pack values and write the packed bytes into the buffer.

Pack the provided values according to the format string and write the
packed bytes into the writable buffer starting at offset.  Note that the
offset is a required argument.  A negative offset counts from the end of
the buffer.  See help(struct) for more on format strings."""
    struct = _get_struct(format)
    target = _writable(buffer, "pack_into", 2)
    struct._pack_into_checked(target, _ssize(offset), values)


def unpack(format, buffer, /):
    """Return a tuple containing values unpacked according to the format string.

The buffer's size in bytes must be calcsize(format).  See help(struct)
for more on format strings."""
    result = _get_struct(format).unpack(buffer)
    return result


def unpack_from(format, /, buffer, offset=0):
    """Return a tuple containing values unpacked according to the format string.

The buffer must contain at least calcsize(format) bytes starting at
offset.  A negative offset counts from the end of the buffer.  See
help(struct) for more on format strings."""
    result = _get_struct(format).unpack_from(buffer, offset)
    return result


def iter_unpack(format, buffer, /):
    """Return an iterator yielding tuples unpacked from the given bytes.

The bytes are unpacked according to the format string, like a repeated
invocation of unpack_from().  Requires that the bytes length be
a multiple of calcsize(format)."""
    result = _get_struct(format).iter_unpack(buffer)
    return result
