"""
    loup-python's version of CPython's marshal module (Python/marshal.c):
    dumps, loads, dump, load and version, in CPython 3.15's format
    (version 6), with the C module's errors.

    Every type CPython writes is written the same way: None, bools,
    StopIteration, Ellipsis, ints (TYPE_INT, or TYPE_LONG with 15-bit
    digits), floats and complex numbers (binary from version 2, text before),
    str (the short, ASCII, interned and UTF-8 forms), bytes and other
    bytes-like objects, tuples (small tuples from version 4), lists, dicts,
    sets and frozensets (in the order of their elements' own dumps, as
    CPython sorts them), slices (version 5) and frozendicts (version 6), and
    shared references (version 3). Reading accepts all of these and the
    older TYPE_INT64. Both directions are iterative, so nesting is limited
    by CPython's MAX_MARSHAL_STACK_DEPTH (2000), not by the recursion limit.

    Differences from CPython:
    - Code objects cannot be written ("unmarshallable object") or read
      (ValueError once read through): loup-python's code objects hold no
      bytecode in CPython's format.
    - CPython flags an object for reference sharing (FLAG_REF) when its
      reference count is above one, which loup-python cannot see, so it is
      guessed as a literal written in the source would have it (see
      _write_object): strs, bytes, small ints and literal-looking numbers
      are shared, as are numbers and tuples of constants inside another
      object, which are constants of the code (equal ones are written
      once); other containers are shared when they occur twice, and set
      elements always. A str counts as interned when it is all ASCII
      letters, digits and underscores, or one Latin-1 character, as
      CPython interns such constants. So a value built at run time (str(5)
      in a fresh list), or held in a module variable, can come out flagged
      differently. The output reads back the same either way.
    - A reference to a tuple from inside itself is read back through lists
      and dict values only (a tuple cannot be changed once made).
"""

import sys as _sys
import _loup

__doc__ = """This module contains functions that can read and write Python values in
a binary format. The format is specific to Python, but independent of
machine architecture issues.

Not all Python object types are supported; in general, only objects
whose value is independent from a particular invocation of Python can be
written and read by this module. The following types are supported:
None, integers, floating-point numbers, strings, bytes, bytearrays,
tuples, lists, sets, dictionaries, and code objects, where it
should be understood that tuples, lists and dictionaries are only
supported as long as the values contained therein are themselves
supported; and recursive lists and dictionaries should not be written
(they will cause infinite loops).

Variables:

version -- indicates the format that the module uses. Version 0 is the
    historical format, version 1 shares interned strings and version 2
    uses a binary format for floating-point numbers.
    Version 3 shares common object references (New in version 3.4).

Functions:

dump() -- write value to a file
load() -- read value from a file
dumps() -- marshal value as a bytes object
loads() -- read value from a bytes-like object"""

version = 6

# Python/marshal.c's limits.
_MAX_DEPTH = 2000
_SIZE32_MAX = 0x7FFFFFFF
_FLAG_REF = 0x80

# Why writing stopped: marshal.c's WFERR_* codes.
_ERR_UNMARSHALLABLE = 1
_ERR_NESTED = 2
_ERR_CODE = 4
_ERR_SET_CHANGED = 5

# What the writer does after a container's last item: nothing, write the
# NULL that ends a dict, mark an object CPython keeps incomplete while it
# is written (a slice or frozendict) as done, or both.
_AFTER_NOTHING = 0
_AFTER_NULL = 1
_AFTER_DONE = 2
_AFTER_NULL_DONE = 3

# The reader's frames: containers whose items are being read.
_R_TUPLE = 0
_R_LIST = 1
_R_DICT = 2
_R_FROZENDICT = 3
_R_SET = 4
_R_FROZENSET = 5
_R_SLICE = 6
_R_CODE = 7

# What the reader was reading when the data ran out: a type code, a single
# byte, or a run of bytes (they are reported differently).
_EOF_OBJECT = 0
_EOF_BYTE = 1
_EOF_DATA = 2


def _code_probe() -> None:
    """
        A function whose __code__ gives the type of code objects.
    """
    return


_CodeType = type(_code_probe.__code__)

# Types whose values the reference table keys by value; the pre-pass that
# counts occurrences skips them.
_ATOM_TYPES = frozenset([int, float, complex, str, bytes, bool, type(None), type(Ellipsis)])


class _WriteError(Exception):
    """
        Why writing stopped (one of the _ERR_* codes); dumps turns it into
        the exception CPython raises.
    """

    def __init__(self, code: int) -> None:
        """
            Records the error code.

            :param code: One of the _ERR_* codes.
        """
        super().__init__(code)
        self.code = code
        return


class _Null:
    """
        The NULL object of the format (TYPE_NULL), which ends a dict.
    """

    def __repr__(self) -> str:
        """
            :returns: A name for debugging.
        """
        text = "<marshal NULL>"
        return text


class _Reserved:
    """
        The placeholder of a reference whose object is still being read
        (a frozenset, frozendict, slice or code object): referring to it is
        invalid data, as in CPython.
    """

    def __repr__(self) -> str:
        """
            :returns: A name for debugging.
        """
        text = "<marshal reserved>"
        return text


class _PendingTuple:
    """
        The placeholder of a tuple whose items are being read. A reference
        to it from a list or a dict value is patched when the tuple is made.
    """

    def __init__(self) -> None:
        """
            Starts with no places to patch.
        """
        self.patches = []
        return


_NULL = _Null()
_RESERVED = _Reserved()


# ------------------------------------------------------------------ helpers

def _as_c_int(value: object) -> int:
    """
        Converts an argument the way Argument Clinic's int converter does.

        :param value: The argument.

        :returns: The value as an int.
        :raises: TypeError, OverflowError
    """
    if isinstance(value, int):
        result = int(value)
    else:
        result = _as_index(value=value)
    if result > 2147483647 or result < -2147483648:
        raise OverflowError("Python int too large to convert to C int")
    return result


def _as_index(value: object) -> int:
    """
        Converts a value with __index__ to an int, as operator.index does.

        :param value: The value.

        :returns: The int.
        :raises: TypeError
    """
    if isinstance(value, int):
        result = int(value)
        return result
    method = getattr(type(value), "__index__", None)
    if method is None:
        err_msg = f"'{type(value).__name__}' object cannot be interpreted as an integer"
        raise TypeError(err_msg)
    result = method(value)
    return result


def _buffer_bytes(value: object) -> bytes:
    """
        The bytes of a bytes-like argument (Argument Clinic's Py_buffer).

        :param value: The argument.

        :returns: Its bytes.
        :raises: TypeError
    """
    kind = type(value)
    if kind is bytes:
        return value
    if kind is bytearray or kind is memoryview or isinstance(value, (bytes, bytearray, memoryview)):
        result = bytes(value)
        return result
    method = getattr(kind, "__buffer__", None)
    if method is None:
        err_msg = f"a bytes-like object is required, not '{kind.__name__}'"
        raise TypeError(err_msg)
    view = method(value, 0)
    result = bytes(view)
    return result


def _is_interned(text: str) -> bool:
    """
        Whether CPython would hold this str interned: a constant made only
        of ASCII letters, digits and underscores, or a one-character
        Latin-1 string (a static singleton).

        :param text: The str.

        :returns: True when it counts as interned.
    """
    n = len(text)
    if n == 1:
        result = ord(text) < 256
        return result
    if n == 0:
        return True
    if text.isascii() is False:
        return False
    result = text.replace("_", "a").isalnum()
    return result


def _const_key(value: tuple, depth: int) -> object:
    """
        The reference-table key of a tuple of constants (ints, floats,
        complex numbers, strs, bytes, None, bools, Ellipsis and such tuples),
        which CPython's compiler makes one constant per distinct value; None
        when the tuple holds anything else. The key pairs each item's type
        with its value (a float's bit pattern), so that 1, 1.0 and True,
        and 0.0 and -0.0, stay apart.

        :param value: The tuple.
        :param depth: How deep it is nested in the tuple keyed first.

        :returns: A hashable key, or None.
    """
    if depth > 20:
        return None
    parts = []
    for item in value:
        kind = type(item)
        parts.append(kind)
        if kind is int or kind is str or kind is bytes or kind is bool:
            parts.append(item)
        elif kind is float:
            if item != item:
                return None
            parts.append(_loup.double_bits(item))
        elif item is None or item is Ellipsis:
            parts.append(None)
        elif kind is complex:
            real = item.real
            imag = item.imag
            if real != real or imag != imag:
                return None
            parts.append((_loup.double_bits(real), _loup.double_bits(imag)))
        elif kind is tuple:
            sub = _const_key(value=item, depth=depth + 1)
            if sub is None:
                return None
            parts.append(sub)
        else:
            return None
    result = tuple(parts)
    return result


def _count_occurrences(value: object) -> dict:
    """
        Counts how often each container occurs in a value, by identity, so
        that one met twice is written once and referenced after (CPython
        sees that as a reference count above one), and how often each
        tuple of constants occurs in a tuple, by value (_const_key).

        :param value: The value to be written.

        :returns: A dict from id() or a constant key to the number of
            occurrences.
    """
    counts = {}
    stack = [value]
    while len(stack) > 0:
        item = stack.pop()
        kind = type(item)
        key = id(item)
        seen = counts.get(key, 0)
        counts[key] = seen + 1
        if seen > 0:
            continue
        children = ()
        if kind is tuple:
            children = item
            # Tuples of constants in a tuple are counted by value too.
            for child in item:
                if type(child) is tuple:
                    const = _const_key(value=child, depth=0)
                    if const is not None:
                        counts[const] = counts.get(const, 0) + 1
        elif kind is list or kind is set or kind is frozenset:
            children = item
        elif kind is dict or kind is frozendict:
            children = []
            for entry_key, entry_value in item.items():
                children.append(entry_key)
                children.append(entry_value)
        elif kind is slice:
            children = (item.start, item.stop, item.step)
        for child in children:
            if type(child) not in _ATOM_TYPES:
                stack.append(child)
    return counts


def _write_exception(code: int) -> Exception:
    """
        The exception dumps raises for a write error, as
        _PyMarshal_WriteObjectToString sets it.

        :param code: One of the _ERR_* codes.

        :returns: The exception to raise.
    """
    if code == _ERR_NESTED:
        result = ValueError("object too deeply nested to marshal")
    elif code == _ERR_CODE:
        result = ValueError("marshalling code objects is disallowed")
    elif code == _ERR_SET_CHANGED:
        result = RuntimeError("set changed size during iteration")
    else:
        result = ValueError("unmarshallable object")
    return result


# ------------------------------------------------------------------ writing

def _write_float(out: bytearray, value: float, ver: int) -> None:
    """
        Appends a float's payload: 8 bytes from version 2, else its text.

        :param out: The output.
        :param value: The float.
        :param ver: The format version.
    """
    if ver > 1:
        bits = _loup.double_bits(value)
        out += bits.to_bytes(8, "little", signed=True)
        return
    text = "%.17g" % value
    data = text.encode("ascii")
    out.append(len(data))
    out += data
    return


def _write_long(out: bytearray, value: int, flag: int) -> None:
    """
        Appends an int as TYPE_LONG: its size in 15-bit digits (negative for
        a negative int), then the digits from the least significant.

        :param out: The output.
        :param value: The int (outside the 32-bit range).
        :param flag: FLAG_REF or 0.
    """
    out.append(0x6C | flag)
    rest = abs(value)
    digits = bytearray()
    count = 0
    while rest != 0:
        digits += (rest & 0x7FFF).to_bytes(2, "little")
        rest >>= 15
        count += 1
    if count > _SIZE32_MAX:
        raise _WriteError(_ERR_UNMARSHALLABLE)
    size = count if value > 0 else -count
    out += size.to_bytes(4, "little", signed=True)
    out += digits
    return


def _write_str(out: bytearray, value: str, ver: int, flag: int) -> None:
    """
        Appends a str: ASCII text as TYPE_SHORT_ASCII or TYPE_ASCII from
        version 4 (interned or not), else UTF-8 as TYPE_UNICODE or, from
        version 3, TYPE_INTERNED.

        :param out: The output.
        :param value: The str.
        :param ver: The format version.
        :param flag: FLAG_REF or 0.
    """
    n = len(value)
    if ver >= 4 and value.isascii():
        interned = _is_interned(text=value)
        if n < 256:
            out.append((0x5A if interned else 0x7A) | flag)
            out.append(n)
        else:
            if n > _SIZE32_MAX:
                raise _WriteError(_ERR_UNMARSHALLABLE)
            out.append((0x41 if interned else 0x61) | flag)
            out += n.to_bytes(4, "little")
        out += value.encode("latin-1")
        return
    data = value.encode("utf-8", "surrogatepass")
    if len(data) > _SIZE32_MAX:
        raise _WriteError(_ERR_UNMARSHALLABLE)
    interned = ver >= 3 and _is_interned(text=value)
    out.append((0x74 if interned else 0x75) | flag)
    out += len(data).to_bytes(4, "little")
    out += data
    return


def _buffer_data(value: object) -> object:
    """
        The bytes of an object CPython writes through the buffer protocol
        (a bytes subclass, bytearray, memoryview, or a class with
        __buffer__), else None.

        :param value: The object.

        :returns: Its bytes, or None when it has no buffer.
        :raises: _WriteError
    """
    if isinstance(value, (bytes, bytearray, memoryview)):
        try:
            result = bytes(value)
        except (TypeError, ValueError, BufferError):
            raise _WriteError(_ERR_UNMARSHALLABLE) from None
        return result
    method = getattr(type(value), "__buffer__", None)
    if method is None:
        return None
    view = method(value, 0)
    result = bytes(view)
    return result


def _sorted_set_items(value: object, ver: int, allow_code: bool, counts: dict) -> list:
    """
        A set's elements in the order CPython writes them: sorted by their
        own dumps (bpo-37596), each element's position breaking ties, so
        elements are never compared.

        :param value: The set or frozenset.
        :param ver: The format version.
        :param allow_code: Whether code objects may be written.
        :param counts: The occurrence counts of the whole value.

        :returns: The elements, sorted.
        :raises: _WriteError
    """
    n = len(value)
    keyed = []
    index = 0
    for item in list(value):
        _sys.audit("marshal.dumps", item, ver)
        failed = False
        try:
            dump = _write_object(value=item, ver=ver, allow_code=allow_code, counts=counts, top_shared=True)
        except _WriteError:
            failed = True
        if failed:
            raise _WriteError(_ERR_UNMARSHALLABLE)
        keyed.append((dump, index, item))
        index += 1
    if len(value) != n:
        raise _WriteError(_ERR_SET_CHANGED)
    keyed.sort(key=_first_two)
    result = [entry[2] for entry in keyed]
    return result


def _first_two(entry: tuple) -> tuple:
    """
        The sort key of a set element: its dump and its position.

        :param entry: (dump, position, element).

        :returns: (dump, position).
    """
    result = (entry[0], entry[1])
    return result


def _write_object(value: object, ver: int, allow_code: bool, counts: object, top_shared: bool) -> bytes:
    """
        Writes a value in the marshal format (marshal.c's w_object), with
        a stack of the containers being written instead of recursion.

        Whether an object is flagged for sharing (FLAG_REF) follows
        CPython's reference counts as far as they can be guessed: a small
        int or a literal-looking number or str is a constant of the code
        (shared); a number that only an expression makes (a negative or
        large int, a negative float, 1+2j) is shared inside another object,
        where it is a constant, but not on its own; infinities and NaNs
        come from calls and are not shared; a container is shared when it
        occurs twice; a set's elements and the value given top_shared are.

        :param value: The value.
        :param ver: The format version.
        :param allow_code: Whether code objects may be written.
        :param counts: Occurrence counts by id() (None to compute them).
        :param top_shared: Whether the value itself counts as shared.

        :returns: The bytes.
        :raises: _WriteError
    """
    out = bytearray()
    use_refs = ver >= 3
    if use_refs and counts is None:
        counts = _count_occurrences(value=value)
    ref_ids = {}
    ref_ints = {}
    ref_strs = {}
    ref_floats = {}
    ref_bytes = {}
    ref_complex = {}
    ref_consts = {}
    incomplete = set()
    nrefs = 0
    # The container being written: its items, the next one to write, the
    # items' depth, whether they count as shared, whether the container is
    # a tuple, and what follows the last item (the NULL that ends a dict,
    # and the end of an incomplete object).
    items = (value,)
    index = 0
    depth = 1
    shared = top_shared
    in_tuple = False
    after = _AFTER_NOTHING
    after_ref = 0
    saved = []
    while True:
        if index >= len(items):
            if after != _AFTER_NOTHING:
                if after != _AFTER_DONE:
                    out.append(0x30)
                if after != _AFTER_NULL:
                    incomplete.discard(after_ref)
            if len(saved) == 0:
                break
            items, index, depth, shared, in_tuple, after, after_ref = saved.pop()
            continue
        v = items[index]
        index += 1
        kind = type(v)
        flag = 0
        if kind is int:
            if use_refs:
                idx = ref_ints.get(v)
                if idx is not None:
                    out.append(0x72)
                    out += idx.to_bytes(4, "little")
                    continue
                if depth > 1 or shared or -5 <= v <= 0x7FFFFFFF:
                    ref_ints[v] = nrefs
                    nrefs += 1
                    flag = _FLAG_REF
            if -2147483648 <= v <= 2147483647:
                out.append(0x69 | flag)
                out += (v & 0xFFFFFFFF).to_bytes(4, "little")
            else:
                _write_long(out=out, value=v, flag=flag)
            continue
        if kind is str:
            if use_refs:
                idx = ref_strs.get(v)
                if idx is not None:
                    out.append(0x72)
                    out += idx.to_bytes(4, "little")
                    continue
                ref_strs[v] = nrefs
                nrefs += 1
                flag = _FLAG_REF
            n = len(v)
            if ver >= 4 and n < 256 and v.isascii():
                # Short ASCII text, in line as it is the most common.
                if n < 2 or v.replace("_", "a").isalnum():
                    out.append(0x5A | flag)
                else:
                    out.append(0x7A | flag)
                out.append(n)
                out += v.encode("latin-1")
            else:
                _write_str(out=out, value=v, ver=ver, flag=flag)
            continue
        if v is None:
            out.append(0x4E)
            continue
        if v is True:
            out.append(0x54)
            continue
        if v is False:
            out.append(0x46)
            continue
        if kind is float:
            bits = _loup.double_bits(v)
            if use_refs:
                if v - v == 0:
                    idx = ref_floats.get(bits)
                    if idx is not None:
                        out.append(0x72)
                        out += idx.to_bytes(4, "little")
                        continue
                    if bits >= 0 or depth > 1 or shared:
                        ref_floats[bits] = nrefs
                        nrefs += 1
                        flag = _FLAG_REF
                elif shared:
                    nrefs += 1
                    flag = _FLAG_REF
            if ver > 1:
                out.append(0x67 | flag)
                out += (bits & 0xFFFFFFFFFFFFFFFF).to_bytes(8, "little")
            else:
                out.append(0x66 | flag)
                _write_float(out=out, value=v, ver=ver)
            continue
        if kind is bytes:
            if use_refs:
                idx = ref_bytes.get(v)
                if idx is not None:
                    out.append(0x72)
                    out += idx.to_bytes(4, "little")
                    continue
                ref_bytes[v] = nrefs
                nrefs += 1
                flag = _FLAG_REF
            n = len(v)
            if n > _SIZE32_MAX:
                raise _WriteError(_ERR_UNMARSHALLABLE)
            out.append(0x73 | flag)
            out += n.to_bytes(4, "little")
            out += v
            continue
        if v is Ellipsis:
            out.append(0x2E)
            continue
        if v is StopIteration:
            out.append(0x53)
            continue
        if kind is complex:
            real = v.real
            imag = v.imag
            if use_refs:
                if real - real == 0 and imag - imag == 0:
                    real_bits = _loup.double_bits(real)
                    imag_bits = _loup.double_bits(imag)
                    idx = ref_complex.get((real_bits, imag_bits))
                    if idx is not None:
                        out.append(0x72)
                        out += idx.to_bytes(4, "little")
                        continue
                    # A plain imaginary literal such as 2j is a constant.
                    literal = real_bits == 0 and imag_bits >= 0
                    if literal or depth > 1 or shared:
                        ref_complex[(real_bits, imag_bits)] = nrefs
                        nrefs += 1
                        flag = _FLAG_REF
                elif shared:
                    nrefs += 1
                    flag = _FLAG_REF
            out.append((0x79 if ver > 1 else 0x78) | flag)
            _write_float(out=out, value=real, ver=ver)
            _write_float(out=out, value=imag, ver=ver)
            continue
        if use_refs:
            key = None
            # A tuple of constants inside another object is a constant of
            # the code that built it; the empty tuple is a singleton.
            if kind is tuple and (depth > 1 or shared or len(v) == 0):
                key = _const_key(value=v, depth=0)
            if key is not None:
                idx = ref_consts.get(key)
                if idx is not None:
                    out.append(0x72)
                    out += idx.to_bytes(4, "little")
                    continue
                # One inside a constant tuple is held by that tuple only,
                # unless it occurs again (the compiler makes equal
                # constants one).
                if in_tuple is False or shared or len(v) == 0 or counts.get(key, 0) > 1:
                    ref_consts[key] = nrefs
                    nrefs += 1
                    flag = _FLAG_REF
            else:
                key = id(v)
                idx = ref_ids.get(key)
                if idx is not None:
                    if idx in incomplete:
                        raise _WriteError(_ERR_UNMARSHALLABLE)
                    out.append(0x72)
                    out += idx.to_bytes(4, "little")
                    continue
                if shared or counts.get(key, 0) > 1:
                    ref_ids[key] = nrefs
                    if kind is slice or kind is frozendict:
                        incomplete.add(nrefs)
                    nrefs += 1
                    flag = _FLAG_REF
        if kind is tuple:
            n = len(v)
            if ver >= 4 and n < 256:
                out.append(0x29 | flag)
                out.append(n)
            else:
                if n > _SIZE32_MAX:
                    raise _WriteError(_ERR_UNMARSHALLABLE)
                out.append(0x28 | flag)
                out += n.to_bytes(4, "little")
            saved.append((items, index, depth, shared, in_tuple, after, after_ref))
            items = v
            after = _AFTER_NOTHING
        elif kind is list:
            n = len(v)
            if n > _SIZE32_MAX:
                raise _WriteError(_ERR_UNMARSHALLABLE)
            out.append(0x5B | flag)
            out += n.to_bytes(4, "little")
            saved.append((items, index, depth, shared, in_tuple, after, after_ref))
            items = list(v)
            after = _AFTER_NOTHING
        elif kind is dict or kind is frozendict:
            if kind is frozendict:
                if ver < 6:
                    raise _WriteError(_ERR_UNMARSHALLABLE)
                out.append(0x7D | flag)
            else:
                out.append(0x7B | flag)
            flat = []
            for entry_key, entry_value in v.items():
                flat.append(entry_key)
                flat.append(entry_value)
            saved.append((items, index, depth, shared, in_tuple, after, after_ref))
            items = flat
            if kind is frozendict and flag != 0:
                after = _AFTER_NULL_DONE
                after_ref = nrefs - 1
            else:
                after = _AFTER_NULL
        elif kind is set or kind is frozenset:
            n = len(v)
            if n > _SIZE32_MAX:
                raise _WriteError(_ERR_UNMARSHALLABLE)
            out.append((0x3E if kind is frozenset else 0x3C) | flag)
            out += n.to_bytes(4, "little")
            ordered = _sorted_set_items(value=v, ver=ver, allow_code=allow_code, counts=counts)
            saved.append((items, index, depth, shared, in_tuple, after, after_ref))
            items = ordered
            after = _AFTER_NOTHING
        elif kind is _CodeType:
            if allow_code is False:
                raise _WriteError(_ERR_CODE)
            raise _WriteError(_ERR_UNMARSHALLABLE)
        else:
            data = _buffer_data(value=v)
            if data is not None:
                n = len(data)
                if n > _SIZE32_MAX:
                    raise _WriteError(_ERR_UNMARSHALLABLE)
                out.append(0x73 | flag)
                out += n.to_bytes(4, "little")
                out += data
                continue
            if kind is not slice:
                raise _WriteError(_ERR_UNMARSHALLABLE)
            if ver < 5:
                raise _WriteError(_ERR_UNMARSHALLABLE)
            out.append(0x3A | flag)
            saved.append((items, index, depth, shared, in_tuple, after, after_ref))
            items = (v.start, v.stop, v.step)
            if flag != 0:
                after = _AFTER_DONE
                after_ref = nrefs - 1
            else:
                after = _AFTER_NOTHING
        # Go into the container. Its items, and the NULL that ends a dict,
        # are one level deeper.
        index = 0
        depth += 1
        shared = kind is set or kind is frozenset
        in_tuple = kind is tuple
        if depth > _MAX_DEPTH:
            if len(items) > 0 or after == _AFTER_NULL or after == _AFTER_NULL_DONE:
                raise _WriteError(_ERR_NESTED)
    result = bytes(out)
    return result


def _dumps(value: object, ver: int, allow_code: bool) -> bytes:
    """
        marshal.c's _PyMarshal_WriteObjectToString: the dump, or the
        exception CPython raises for the first error met.

        :param value: The value.
        :param ver: The format version.
        :param allow_code: Whether code objects may be written.

        :returns: The bytes.
        :raises: ValueError, RuntimeError
    """
    _sys.audit("marshal.dumps", value, ver)
    failure = 0
    result = b""
    try:
        result = _write_object(value=value, ver=ver, allow_code=allow_code, counts=None, top_shared=False)
    except _WriteError as exc:
        failure = exc.code
    if failure != 0:
        err = _write_exception(code=failure)
        raise err
    return result


# ------------------------------------------------------------------ reading
#
# The reader keeps the bytes it reads from (all of loads()'s data, or the
# last bytes load() read from its file) and its position in local
# variables, and reads the common objects in line. _more() is called only
# when the bytes run out: loads() then reports the end of the data, and
# load() reads exactly as many bytes as are needed, as CPython does.

def _read_file(file: object, n: int) -> bytes:
    """
        Reads exactly n bytes from a binary file with readinto(), as
        marshal.c's r_string does.

        :param file: The file.
        :param n: How many bytes.

        :returns: The bytes.
        :raises: EOFError, ValueError
    """
    buf = bytearray(n)
    got = file.readinto(buf)
    if type(got) is not int:
        got = _as_index(value=got)
    if got != n:
        if got > n:
            err_msg = f"read() returned too much data: {n} bytes requested, {got} returned"
            raise ValueError(err_msg)
        raise EOFError("EOF read where not expected")
    result = bytes(buf)
    return result


def _more(file: object, data: bytes, pos: int, n: int, what: int) -> tuple:
    """
        Makes n bytes available when fewer than n are left in data from
        pos: reads the rest from the file, or reports the end of the data
        as CPython reports it.

        :param file: The file load() reads, or None for loads().
        :param data: The bytes being read.
        :param pos: The position in them.
        :param n: How many bytes are needed.
        :param what: What is read (_EOF_OBJECT, _EOF_BYTE or _EOF_DATA).

        :returns: (data, pos, end) to go on with.
        :raises: EOFError, ValueError
    """
    if file is None:
        if what == _EOF_OBJECT:
            raise EOFError("EOF read where object expected")
        if what == _EOF_BYTE:
            raise EOFError("EOF read where not expected")
        raise EOFError("marshal data too short")
    left = data[pos:]
    chunk = b""
    failed = False
    try:
        chunk = _read_file(file=file, n=n - len(left))
    except EOFError:
        failed = True
    if failed:
        if what == _EOF_OBJECT:
            raise EOFError("EOF read where object expected")
        raise EOFError("EOF read where not expected")
    new_data = left + chunk
    result = (new_data, 0, len(new_data))
    return result


def _take(file: object, data: bytes, pos: int, end: int, n: int) -> tuple:
    """
        Reads n bytes (marshal.c's r_string).

        :param file: The file load() reads, or None for loads().
        :param data: The bytes being read.
        :param pos: The position in them.
        :param end: The length of data.
        :param n: How many bytes.

        :returns: (the bytes, data, pos, end).
        :raises: EOFError, ValueError
    """
    if end - pos < n:
        data, pos, end = _more(file=file, data=data, pos=pos, n=n, what=_EOF_DATA)
    chunk = data[pos:pos + n]
    result = (chunk, data, pos + n, end)
    return result


def _take_size(file: object, data: bytes, pos: int, end: int, what: str) -> tuple:
    """
        Reads a 32-bit size and checks it is in range.

        :param file: The file load() reads, or None for loads().
        :param data: The bytes being read.
        :param pos: The position in them.
        :param end: The length of data.
        :param what: What the size counts, for the error message.

        :returns: (the size, data, pos, end).
        :raises: ValueError, EOFError
    """
    chunk, data, pos, end = _take(file=file, data=data, pos=pos, end=end, n=4)
    n = int.from_bytes(chunk, "little", signed=True)
    if n < 0:
        err_msg = f"bad marshal data ({what} size out of range)"
        raise ValueError(err_msg)
    result = (n, data, pos, end)
    return result


def _take_long(file: object, data: bytes, pos: int, end: int) -> tuple:
    """
        Reads TYPE_LONG's payload: the signed digit count, then 15-bit
        digits from the least significant.

        :param file: The file load() reads, or None for loads().
        :param data: The bytes being read.
        :param pos: The position in them.
        :param end: The length of data.

        :returns: (the int, data, pos, end).
        :raises: ValueError, EOFError
    """
    chunk, data, pos, end = _take(file=file, data=data, pos=pos, end=end, n=4)
    n = int.from_bytes(chunk, "little", signed=True)
    if n < -_SIZE32_MAX or n > _SIZE32_MAX:
        raise ValueError("bad marshal data (long size out of range)")
    size = abs(n)
    digits = []
    i = 0
    while i < size:
        chunk, data, pos, end = _take(file=file, data=data, pos=pos, end=end, n=2)
        digit = int.from_bytes(chunk, "little", signed=True)
        if digit < 0 or digit > 0x8000:
            raise ValueError("bad marshal data (digit out of range in long)")
        if digit == 0 and i == size - 1:
            raise ValueError("bad marshal data (unnormalized long data)")
        digits.append(digit)
        i += 1
    value = 0
    i = size - 1
    while i >= 0:
        value = (value << 15) | digits[i]
        i -= 1
    if n < 0:
        value = -value
    result = (value, data, pos, end)
    return result


def _take_float_text(file: object, data: bytes, pos: int, end: int) -> tuple:
    """
        Reads a float written as text (versions 0 and 1): a length byte and
        the text, parsed as PyOS_string_to_double parses it (no spaces or
        underscores).

        :param file: The file load() reads, or None for loads().
        :param data: The bytes being read.
        :param pos: The position in them.
        :param end: The length of data.

        :returns: (the float, data, pos, end).
        :raises: ValueError, EOFError
    """
    if pos >= end:
        data, pos, end = _more(file=file, data=data, pos=pos, n=1, what=_EOF_BYTE)
    n = data[pos]
    chunk, data, pos, end = _take(file=file, data=data, pos=pos + 1, end=end, n=n)
    text = chunk.decode("latin-1")
    value = 0.0
    bad = False
    if text.strip() != text or "_" in text:
        bad = True
    else:
        try:
            value = float(text)
        except ValueError:
            bad = True
    if bad:
        err_msg = "could not convert string to float: '" + text[:200] + "'"
        raise ValueError(err_msg)
    result = (value, data, pos, end)
    return result


def _take_double(file: object, data: bytes, pos: int, end: int) -> tuple:
    """
        Reads a float written as its 8 IEEE 754 bytes.

        :param file: The file load() reads, or None for loads().
        :param data: The bytes being read.
        :param pos: The position in them.
        :param end: The length of data.

        :returns: (the float, data, pos, end).
        :raises: EOFError
    """
    chunk, data, pos, end = _take(file=file, data=data, pos=pos, end=end, n=8)
    bits = int.from_bytes(chunk, "little", signed=True)
    value = _loup.bits_double(bits)
    result = (value, data, pos, end)
    return result


def _invalid_reference() -> ValueError:
    """
        :returns: The error for a reference to nothing usable.
    """
    result = ValueError("bad marshal data (invalid reference)")
    return result


def _read_object(data: bytes, file: object, allow_code: bool) -> object:
    """
        Reads one value (marshal.c's r_object), with a stack of the
        containers being filled instead of recursion.

        :param data: The bytes to read (loads), or b"" (load).
        :param file: The file to read (load), or None (loads).
        :param allow_code: Whether code objects may be read.

        :returns: The value.
        :raises: EOFError, ValueError, TypeError
    """
    refs = []
    frames = []
    pos = 0
    end = len(data)
    while True:
        if pos >= end:
            data, pos, end = _more(file=file, data=data, pos=pos, n=1, what=_EOF_OBJECT)
        code = data[pos]
        pos += 1
        if len(frames) >= _MAX_DEPTH:
            raise ValueError("recursion limit exceeded")
        flag = code & _FLAG_REF
        kind = code & 0x7F
        v = _NULL
        if kind == 0x69:
            if end - pos < 4:
                data, pos, end = _more(file=file, data=data, pos=pos, n=4, what=_EOF_DATA)
            v = data[pos] | data[pos + 1] << 8 | data[pos + 2] << 16 | data[pos + 3] << 24
            pos += 4
            if v > 0x7FFFFFFF:
                v -= 0x100000000
            if flag != 0:
                refs.append(v)
        elif kind == 0x7A or kind == 0x5A:
            if pos >= end:
                data, pos, end = _more(file=file, data=data, pos=pos, n=1, what=_EOF_BYTE)
            n = data[pos]
            pos += 1
            if end - pos < n:
                data, pos, end = _more(file=file, data=data, pos=pos, n=n, what=_EOF_DATA)
            v = data[pos:pos + n].decode("latin-1")
            pos += n
            if kind == 0x5A:
                v = _sys.intern(v)
            if flag != 0:
                refs.append(v)
        elif kind == 0x72:
            if end - pos < 4:
                data, pos, end = _more(file=file, data=data, pos=pos, n=4, what=_EOF_DATA)
            n = data[pos] | data[pos + 1] << 8 | data[pos + 2] << 16 | data[pos + 3] << 24
            pos += 4
            if n >= len(refs):
                raise _invalid_reference()
            v = refs[n]
            if v is _RESERVED:
                raise _invalid_reference()
        elif kind == 0x29 or kind == 0x28:
            if kind == 0x29:
                if pos >= end:
                    data, pos, end = _more(file=file, data=data, pos=pos, n=1, what=_EOF_BYTE)
                n = data[pos]
                pos += 1
            else:
                n, data, pos, end = _take_size(file=file, data=data, pos=pos, end=end, what="tuple")
            pending = None
            idx = 0
            if flag != 0:
                idx = len(refs)
                if n == 0:
                    refs.append(())
                else:
                    pending = _PendingTuple()
                    refs.append(pending)
            if n == 0:
                v = ()
            else:
                frames.append([_R_TUPLE, [], n, pending, idx])
                continue
        elif kind == 0x4E:
            v = None
        elif kind == 0x67:
            if end - pos < 8:
                data, pos, end = _more(file=file, data=data, pos=pos, n=8, what=_EOF_DATA)
            bits = int.from_bytes(data[pos:pos + 8], "little")
            pos += 8
            if bits > 0x7FFFFFFFFFFFFFFF:
                bits -= 0x10000000000000000
            v = _loup.bits_double(bits)
            if flag != 0:
                refs.append(v)
        elif kind == 0x54:
            v = True
        elif kind == 0x46:
            v = False
        elif kind == 0x75 or kind == 0x74:
            n, data, pos, end = _take_size(file=file, data=data, pos=pos, end=end, what="string")
            if n == 0:
                v = ""
            else:
                chunk, data, pos, end = _take(file=file, data=data, pos=pos, end=end, n=n)
                v = chunk.decode("utf-8", "surrogatepass")
            if kind == 0x74:
                v = _sys.intern(v)
            if flag != 0:
                refs.append(v)
        elif kind == 0x61 or kind == 0x41:
            n, data, pos, end = _take_size(file=file, data=data, pos=pos, end=end, what="string")
            chunk, data, pos, end = _take(file=file, data=data, pos=pos, end=end, n=n)
            v = chunk.decode("latin-1")
            if kind == 0x41:
                v = _sys.intern(v)
            if flag != 0:
                refs.append(v)
        elif kind == 0x73:
            n, data, pos, end = _take_size(file=file, data=data, pos=pos, end=end, what="bytes object")
            chunk, data, pos, end = _take(file=file, data=data, pos=pos, end=end, n=n)
            v = bytes(chunk)
            if flag != 0:
                refs.append(v)
        elif kind == 0x5B:
            n, data, pos, end = _take_size(file=file, data=data, pos=pos, end=end, what="list")
            v = []
            if flag != 0:
                refs.append(v)
            if n != 0:
                frames.append([_R_LIST, v, n])
                continue
        elif kind == 0x7B:
            v = {}
            if flag != 0:
                refs.append(v)
            frames.append([_R_DICT, v, _NULL, 0, 0])
            continue
        elif kind == 0x6C:
            v, data, pos, end = _take_long(file=file, data=data, pos=pos, end=end)
            if flag != 0:
                refs.append(v)
        elif kind == 0x3C or kind == 0x3E:
            n, data, pos, end = _take_size(file=file, data=data, pos=pos, end=end, what="set")
            if kind == 0x3C:
                v = set()
                if flag != 0:
                    refs.append(v)
                if n != 0:
                    frames.append([_R_SET, v, n, 0, 0])
                    continue
            elif n == 0:
                v = frozenset()
                if flag != 0:
                    refs.append(v)
            else:
                idx = len(refs)
                if flag != 0:
                    refs.append(_RESERVED)
                frames.append([_R_FROZENSET, set(), n, flag, idx])
                continue
        elif kind == 0x79:
            real, data, pos, end = _take_double(file=file, data=data, pos=pos, end=end)
            imag, data, pos, end = _take_double(file=file, data=data, pos=pos, end=end)
            v = complex(real, imag)
            if flag != 0:
                refs.append(v)
        elif kind == 0x66:
            v, data, pos, end = _take_float_text(file=file, data=data, pos=pos, end=end)
            if flag != 0:
                refs.append(v)
        elif kind == 0x78:
            real, data, pos, end = _take_float_text(file=file, data=data, pos=pos, end=end)
            imag, data, pos, end = _take_float_text(file=file, data=data, pos=pos, end=end)
            v = complex(real, imag)
            if flag != 0:
                refs.append(v)
        elif kind == 0x49:
            chunk, data, pos, end = _take(file=file, data=data, pos=pos, end=end, n=8)
            v = int.from_bytes(chunk, "little", signed=True)
            if flag != 0:
                refs.append(v)
        elif kind == 0x2E:
            v = Ellipsis
        elif kind == 0x53:
            v = StopIteration
        elif kind == 0x30:
            v = _NULL
        elif kind == 0x7D:
            idx = len(refs)
            if flag != 0:
                refs.append(_RESERVED)
            frames.append([_R_FROZENDICT, {}, _NULL, flag, idx])
            continue
        elif kind == 0x3A:
            idx = len(refs)
            if flag != 0:
                refs.append(_RESERVED)
            frames.append([_R_SLICE, [], 0, flag, idx])
            continue
        elif kind == 0x63:
            if allow_code is False:
                raise ValueError("unmarshalling code objects is disallowed")
            if flag != 0:
                refs.append(_RESERVED)
            # argcount, posonlyargcount, kwonlyargcount, stacksize, flags
            chunk, data, pos, end = _take(file=file, data=data, pos=pos, end=end, n=20)
            frames.append([_R_CODE, 0])
            continue
        else:
            raise ValueError("bad marshal data (unknown type code)")
        # Hand the value to the containers waiting for it.
        while True:
            if len(frames) == 0:
                if v is _NULL:
                    raise TypeError("NULL object in marshal data for object")
                return v
            frame = frames[-1]
            fkind = frame[0]
            pending_item = type(v) is _PendingTuple
            if fkind == _R_LIST:
                if v is _NULL:
                    raise TypeError("NULL object in marshal data for list")
                target = frame[1]
                target.append(v)
                if pending_item:
                    v.patches.append((target, len(target) - 1))
                if len(target) < frame[2]:
                    break
                frames.pop()
                v = target
                continue
            if fkind == _R_TUPLE:
                if v is _NULL:
                    raise TypeError("NULL object in marshal data for tuple")
                if pending_item:
                    raise _invalid_reference()
                items = frame[1]
                items.append(v)
                if len(items) < frame[2]:
                    break
                frames.pop()
                made = tuple(items)
                pending = frame[3]
                if pending is not None:
                    refs[frame[4]] = made
                    for container, place in pending.patches:
                        container[place] = made
                v = made
                continue
            if fkind == _R_DICT or fkind == _R_FROZENDICT:
                if v is not _NULL:
                    if frame[2] is _NULL:
                        if pending_item:
                            raise _invalid_reference()
                        frame[2] = v
                        break
                    if pending_item and fkind == _R_FROZENDICT:
                        raise _invalid_reference()
                    target = frame[1]
                    entry_key = frame[2]
                    frame[2] = _NULL
                    target[entry_key] = v
                    if pending_item:
                        v.patches.append((target, entry_key))
                    break
                # A NULL key or value ends the dict.
                frames.pop()
                if fkind == _R_DICT:
                    v = frame[1]
                else:
                    v = frozendict(frame[1])
                    if frame[3] != 0:
                        refs[frame[4]] = v
                continue
            if fkind == _R_SET or fkind == _R_FROZENSET:
                if v is _NULL:
                    raise TypeError("NULL object in marshal data for set")
                if pending_item:
                    raise _invalid_reference()
                target = frame[1]
                target.add(v)
                frame[2] -= 1
                if frame[2] > 0:
                    break
                frames.pop()
                if fkind == _R_SET:
                    v = target
                else:
                    v = frozenset(target)
                    if frame[3] != 0:
                        refs[frame[4]] = v
                continue
            if fkind == _R_CODE:
                # The fields are read as CPython reads them (co_code,
                # co_consts, co_names, co_localsplusnames,
                # co_localspluskinds, co_filename, co_name, co_qualname,
                # co_firstlineno, co_linetable, co_exceptiontable), but
                # loup-python cannot make a code object of them.
                if v is _NULL:
                    raise TypeError("NULL object in marshal data for code object")
                frame[1] += 1
                if frame[1] == 8:
                    chunk, data, pos, end = _take(file=file, data=data, pos=pos, end=end, n=4)
                if frame[1] < 10:
                    break
                raise ValueError("unmarshalling code objects is not supported by loup-python")
            # A slice: a NULL part makes the whole slice NULL, unread parts
            # and all, as in CPython.
            if v is _NULL:
                frames.pop()
                continue
            if pending_item:
                raise _invalid_reference()
            parts = frame[1]
            parts.append(v)
            if len(parts) < 3:
                break
            frames.pop()
            v = slice(parts[0], parts[1], parts[2])
            if frame[3] != 0:
                refs[frame[4]] = v
            continue


# ------------------------------------------------------------------ the API

def dumps(value, version=version, /, *, allow_code=True):
    """Return the bytes object that would be written to a file by dump(value, file).

  value
    Must be a supported type.
  version
    Indicates the data format that dumps should use.
  allow_code
    Allow to write code objects.

Raise a ValueError exception if value has (or contains an object that
has) an unsupported type."""
    ver = _as_c_int(value=version)
    allow = bool(allow_code)
    result = _dumps(value=value, ver=ver, allow_code=allow)
    return result


def dump(value, file, version=version, /, *, allow_code=True):
    """Write the value on the open file.

  value
    Must be a supported type.
  file
    Must be a writeable binary file.
  version
    Indicates the data format that dump should use.
  allow_code
    Allow to write code objects.

If the value has (or contains an object that has) an unsupported type, a
ValueError exception is raised - but garbage data will also be written
to the file. The object will not be properly read back by load()."""
    ver = _as_c_int(value=version)
    allow = bool(allow_code)
    data = _dumps(value=value, ver=ver, allow_code=allow)
    result = file.write(data)
    return result


def loads(bytes, /, *, allow_code=True):
    """Convert the bytes-like object to a value.

  allow_code
    Allow to load code objects.

If no valid value is found, raise EOFError, ValueError or TypeError.
Extra bytes in the input are ignored."""
    data = _buffer_bytes(value=bytes)
    allow = bool(allow_code)
    _sys.audit("marshal.loads", data)
    result = _read_object(data=data, file=None, allow_code=allow)
    return result


def load(file, /, *, allow_code=True):
    """Read one value from the open file and return it.

  file
    Must be readable binary file.
  allow_code
    Allow to load code objects.

If no valid value is read (e.g. because the data has a different Python
version's incompatible marshal format), raise EOFError, ValueError or
TypeError.

Note: If an object containing an unsupported type was marshalled with
dump(), load() will substitute None for the unmarshallable type."""
    allow = bool(allow_code)
    probe = file.read(0)
    if isinstance(probe, bytes) is False:
        err_msg = "file.read() returned not bytes but " + type(probe).__name__[:100]
        raise TypeError(err_msg)
    _sys.audit("marshal.load")
    result = _read_object(data=b"", file=file, allow_code=allow)
    return result
