"""
    Generates src/unidata.loup, the Unicode character database tables of
    loup-python's unicodedata module, from CPython 3.15's own unicodedata.

    Every value comes from the running CPython (unidata_version 17.0.0 and
    ucd_3_2_0), so the tables match CPython exactly; the alias and named
    sequence names come from its _ucnhash_CAPI capsule (through ctypes). The
    tables are packed into printable ASCII string constants that the Loup
    code reads with byteAt: numbers are little-endian base-95 digits, one
    byte each (the digit plus 32), so indexing them is O(1) and the literals
    need no escapes but \\" and \\\\.

    The generator checks itself: it decodes every table the way
    src/unicodedb.loup does and compares the result with CPython for every
    code point, and it runs a Python port of the normalization code over
    every character.

    Usage: python3.15 tools/gen_unicodedata.py   (or: uv run --python 3.15 ...)
"""

import ctypes
import os
import sys
import unicodedata


EXPECTED_VERSION = "17.0.0"
MAX_CP = 0x110000

# Numbers in the tables are base-95 digits stored as the characters 32 to 126.
BASE = 95
DIGIT_OFFSET = 32

# The algorithmic name prefixes CPython 3.15 knows (Modules/unicodedata.c,
# derived_name_prefixes). Hangul syllables (index 0) are spelled from their
# jamo; the others are the prefix followed by the code point in hex.
DERIVED_PREFIXES = [
    "HANGUL SYLLABLE ",
    "CJK UNIFIED IDEOGRAPH-",
    "TANGUT IDEOGRAPH-",
    "CJK COMPATIBILITY IDEOGRAPH-",
    "EGYPTIAN HIEROGLYPH-",
    "KHITAN SMALL SCRIPT CHARACTER-",
    "NUSHU CHARACTER-",
]

HANGUL_FIRST = 0xAC00
HANGUL_LAST = 0xD7A3
ALIASES_START = 0xF0000

# Names are front-coded in groups of 2**NAME_CHUNK_SHIFT. A name starts
# with one byte, shared * NAME_NEW_LIMIT + new (the number of leading words
# it shares with the previous name, and of words that follow), or BASE - 1
# followed by the two numbers when they are too large.
NAME_CHUNK_SHIFT = 5
NAME_SHARED_LIMIT = 8
NAME_NEW_LIMIT = 11

# Record layout (bytes per record) of the current database.
REC_CATEGORY = 0
REC_COMBINING_LO = 1
REC_COMBINING_HI = 2
REC_BIDI = 3
REC_EAW = 4
REC_GCB = 5
REC_INCB = 6
REC_FLAGS = 7
REC_QC = 8
REC_DECIMAL = 9
REC_DIGIT = 10
REC_NUMERIC_LO = 11
REC_NUMERIC_HI = 12
REC_SIZE = 13

FLAG_MIRRORED = 1
FLAG_EXT_PICT = 2
FLAG_XID_START = 4
FLAG_XID_CONTINUE = 8
FLAG_COMP_FIRST = 16
FLAG_COMP_LAST = 32

QC_NFD = 1
QC_NFKD = 2
QC_NFC = 4
QC_NFKC = 8

# Record layout of the Unicode 3.2.0 changes.
OLD_FLAGS = 0
OLD_CATEGORY = 1
OLD_BIDI = 2
OLD_EAW = 3
OLD_MIRRORED = 4
OLD_DECIMAL = 5
OLD_DIGIT = 6
OLD_NUMERIC_LO = 7
OLD_NUMERIC_HI = 8
OLD_SIZE = 9

OLD_ZERO_COMBINING = 1
OLD_NO_DECOMP = 2
OLD_NO_NAME = 4


class NameCAPI(ctypes.Structure):
    """
        CPython's _PyUnicode_Name_CAPI: the functions behind \\N{...}.
    """

    _fields_ = [
        ("getname", ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_uint32, ctypes.c_char_p, ctypes.c_int,
                                     ctypes.c_int)),
        ("getcode", ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_char_p, ctypes.c_int,
                                     ctypes.POINTER(ctypes.c_uint32), ctypes.c_int)),
    ]


def name_capi() -> NameCAPI:
    """
        Opens unicodedata's _ucnhash_CAPI capsule.

        :returns: The C API structure.
    """
    get_pointer = ctypes.pythonapi.PyCapsule_GetPointer
    get_pointer.restype = ctypes.c_void_p
    get_pointer.argtypes = [ctypes.py_object, ctypes.c_char_p]
    address = get_pointer(unicodedata._ucnhash_CAPI, b"unicodedata._ucnhash_CAPI")
    capi = NameCAPI.from_address(address)
    return capi


def pua_names(capi: NameCAPI, start: int) -> list:
    """
        Reads the names CPython keeps in plane 15's private use area (aliases
        or named sequences), from start until the first code point without
        one.

        :param capi: The C API.
        :param start: The first code point.

        :returns: The names, in code point order.
    """
    buffer = ctypes.create_string_buffer(300)
    names = []
    code = start
    while capi.getname(code, buffer, 300, 1) != 0:
        names.append(buffer.value.decode("ascii"))
        code = code + 1
    return names


def named_sequences_start(capi: NameCAPI, after: int) -> int:
    """
        Finds where the named sequences start in plane 15's private use area.

        :param capi: The C API.
        :param after: The first code point past the aliases.

        :returns: The first named sequence's code point.
        :raises: RuntimeError
    """
    buffer = ctypes.create_string_buffer(300)
    found = -1
    code = after
    while code < 0xF1000 and found < 0:
        if capi.getname(code, buffer, 300, 1) != 0:
            found = code
        code = code + 1
    if found < 0:
        raise RuntimeError("no named sequences found in plane 15")
    return found


class Encoder:
    """
        Builds the base-95 string tables.
    """

    def __init__(self) -> None:
        """
            Starts an empty table.
        """
        self.data = []
        return

    def num(self, value: int, width: int) -> None:
        """
            Appends a non-negative number as width base-95 digits.

            :param value: The number.
            :param width: Its width in bytes.

            :raises: ValueError
        """
        if value < 0 or value >= BASE ** width:
            raise ValueError("{} does not fit in {} bytes".format(value, width))
        rest = value
        for _ in range(width):
            self.data.append(rest % BASE)
            rest = rest // BASE
        return

    def size(self) -> int:
        """
            :returns: The number of bytes so far.
        """
        count = len(self.data)
        return count


def width_of(values: list) -> int:
    """
        :param values: Non-negative numbers.

        :returns: How many base-95 digits the largest needs (at least 1).
    """
    largest = max(values)
    width = 1
    while largest >= BASE ** width:
        width = width + 1
    return width


def encode_list(values: list, width: int) -> list:
    """
        :param values: Non-negative numbers.
        :param width: Bytes per number.

        :returns: The bytes.
    """
    enc = Encoder()
    for value in values:
        enc.num(value=value, width=width)
    data = enc.data
    return data


def read_num(data: list, offset: int, width: int) -> int:
    """
        Reads a number the way unicodedb.loup does.

        :param data: The bytes.
        :param offset: Where the number starts.
        :param width: Its width.

        :returns: The number.
    """
    value = 0
    k = width - 1
    while k >= 0:
        value = value * BASE + data[offset + k]
        k = k - 1
    return value


class Table3:
    """
        A three-level lookup table from code points to small numbers.
    """

    def __init__(self, values: list) -> None:
        """
            Packs values (one per code point) with the shifts that make the
            table smallest.

            :param values: The number of each code point.
        """
        best = None
        for shift3 in range(3, 9):
            level2, level3 = split_blocks(values=values, shift=shift3)
            for shift2 in range(2, 9):
                level1, level2b = split_blocks(values=level2, shift=shift2)
                w1 = width_of(values=level1)
                w2 = width_of(values=level2b)
                w3 = width_of(values=level3)
                total = len(level1) * w1 + len(level2b) * w2 + len(level3) * w3
                if best is None or total < best[0]:
                    best = (total, shift2, shift3, level1, level2b, level3, w1, w2, w3)
        total, shift2, shift3, level1, level2, level3, w1, w2, w3 = best
        self.total = total
        self.shift2 = shift2
        self.shift3 = shift3
        self.level1 = encode_list(values=level1, width=w1)
        self.level2 = encode_list(values=level2, width=w2)
        self.level3 = encode_list(values=level3, width=w3)
        self.w1 = w1
        self.w2 = w2
        self.w3 = w3
        return

    def get(self, code: int) -> int:
        """
            Looks a code point up the way unicodedb.loup does.

            :param code: The code point.

            :returns: Its number.
        """
        i1 = read_num(data=self.level1, offset=(code >> (self.shift2 + self.shift3)) * self.w1, width=self.w1)
        mask2 = (1 << self.shift2) - 1
        i2 = read_num(data=self.level2, offset=((i1 << self.shift2) + ((code >> self.shift3) & mask2)) * self.w2,
                      width=self.w2)
        mask3 = (1 << self.shift3) - 1
        value = read_num(data=self.level3, offset=((i2 << self.shift3) + (code & mask3)) * self.w3, width=self.w3)
        return value


def split_blocks(values: list, shift: int) -> tuple:
    """
        Splits a list into blocks of 2**shift, sharing equal blocks.

        :param values: The list (its length a multiple of 2**shift).
        :param shift: The block size's log2.

        :returns: (index of each block, the distinct blocks concatenated).
    """
    size = 1 << shift
    seen = {}
    index = []
    blocks = []
    for start in range(0, len(values), size):
        block = tuple(values[start:start + size])
        number = seen.get(block)
        if number is None:
            number = len(seen)
            seen[block] = number
            blocks.extend(block)
        index.append(number)
    result = (index, blocks)
    return result


def parse_decomposition(text: str) -> tuple:
    """
        :param text: A decomposition() result such as "<compat> 0020 0301".

        :returns: (prefix, list of code points).
    """
    prefix = ""
    rest = text
    if text.startswith("<"):
        end = text.index(">")
        prefix = text[:end + 1]
        rest = text[end + 1:]
    codes = [int(part, 16) for part in rest.split()]
    result = (prefix, codes)
    return result


def index_of(items: list, value: object) -> int:
    """
        :param items: A list that grows with new values.
        :param value: The value.

        :returns: Its index, appending it first when it is new.
    """
    if value not in items:
        items.append(value)
    position = items.index(value)
    return position


class Database:
    """
        Everything the tables hold, read from CPython.
    """

    def __init__(self) -> None:
        """
            Reads every code point's properties.
        """
        self.categories = ["Cn"]
        self.bidis = [""]
        self.widths = []
        self.gcbs = []
        self.incbs = []
        self.prefixes = [""]
        self.numerics = [None]
        self.records = []
        self.record_ids = {}
        self.record_of = []
        self.decomp = {}
        self.comp_pairs = []
        self.old_records = [None]
        self.old_record_ids = {}
        self.old_of = []
        self.old_corrections = []
        self.blocks = []
        self.block_names = []
        self.names = {}
        self.derived_ranges = []
        self.aliases = []
        self.alias_targets = []
        self.sequences = []
        self.sequence_values = []
        self.sequences_start = 0
        self.read_decompositions()
        self.read_compositions()
        self.read_records()
        self.read_old()
        self.read_blocks()
        self.read_names()
        return

    def read_decompositions(self) -> None:
        """
            Reads the decomposition mappings (Hangul syllables are
            algorithmic and left out).
        """
        for code in range(MAX_CP):
            if HANGUL_FIRST <= code <= HANGUL_LAST:
                continue
            text = unicodedata.decomposition(chr(code))
            if text != "":
                prefix, codes = parse_decomposition(text=text)
                index_of(items=self.prefixes, value=prefix)
                self.decomp[code] = (prefix, codes)
        return

    def read_compositions(self) -> None:
        """
            Derives the canonical composition pairs: a two-character canonical
            decomposition starting with a starter, whose character survives
            NFC (so it is not a composition exclusion).
        """
        for code, (prefix, codes) in sorted(self.decomp.items()):
            if prefix != "" or len(codes) != 2:
                continue
            first, last = codes
            if unicodedata.combining(chr(first)) != 0:
                continue
            if unicodedata.normalize("NFC", chr(code)) != chr(code):
                continue
            self.comp_pairs.append((first, last, code))
        self.comp_pairs.sort()
        return

    def read_records(self) -> None:
        """
            Reads the per-character properties into shared records.
        """
        firsts = set(first for first, _, _ in self.comp_pairs)
        lasts = set(last for _, last, _ in self.comp_pairs)
        for code in range(MAX_CP):
            ch = chr(code)
            flags = 0
            if unicodedata.mirrored(ch) != 0:
                flags = flags | FLAG_MIRRORED
            if unicodedata.extended_pictographic(ch):
                flags = flags | FLAG_EXT_PICT
            if unicodedata.isxidstart(ch):
                flags = flags | FLAG_XID_START
            if unicodedata.isxidcontinue(ch):
                flags = flags | FLAG_XID_CONTINUE
            if code in firsts:
                flags = flags | FLAG_COMP_FIRST
            if code in lasts:
                flags = flags | FLAG_COMP_LAST
            maybe = code in lasts or 0x1161 <= code <= 0x1175 or 0x11A8 <= code <= 0x11C2
            qc = 0
            if unicodedata.is_normalized("NFD", ch):
                qc = qc | QC_NFD
            if unicodedata.is_normalized("NFKD", ch):
                qc = qc | QC_NFKD
            if unicodedata.is_normalized("NFC", ch) and not maybe:
                qc = qc | QC_NFC
            if unicodedata.is_normalized("NFKC", ch) and not maybe:
                qc = qc | QC_NFKC
            decimal = unicodedata.decimal(ch, None)
            digit = unicodedata.digit(ch, None)
            numeric = unicodedata.numeric(ch, None)
            record = (
                index_of(items=self.categories, value=unicodedata.category(ch)),
                unicodedata.combining(ch),
                index_of(items=self.bidis, value=unicodedata.bidirectional(ch)),
                index_of(items=self.widths, value=unicodedata.east_asian_width(ch)),
                index_of(items=self.gcbs, value=unicodedata.grapheme_cluster_break(ch)),
                index_of(items=self.incbs, value=unicodedata.indic_conjunct_break(ch)),
                flags,
                qc,
                0 if decimal is None else decimal + 1,
                0 if digit is None else digit + 1,
                index_of(items=self.numerics, value=numeric),
            )
            number = self.record_ids.get(record)
            if number is None:
                number = len(self.records)
                self.record_ids[record] = number
                self.records.append(record)
            self.record_of.append(number)
        return

    def read_old(self) -> None:
        """
            Reads what ucd_3_2_0 answers differently from the current
            database.
        """
        old = unicodedata.ucd_3_2_0
        for code in range(MAX_CP):
            ch = chr(code)
            flags = 0
            if old.combining(ch) != unicodedata.combining(ch):
                if old.combining(ch) != 0:
                    raise RuntimeError("3.2.0 combining class changed for U+{:04X}".format(code))
                flags = flags | OLD_ZERO_COMBINING
            if old.decomposition(ch) != unicodedata.decomposition(ch):
                if old.decomposition(ch) != "":
                    raise RuntimeError("3.2.0 decomposition changed for U+{:04X}".format(code))
                flags = flags | OLD_NO_DECOMP
            if old.name(ch, None) != unicodedata.name(ch, None):
                if old.name(ch, None) is not None:
                    raise RuntimeError("3.2.0 name changed for U+{:04X}".format(code))
                flags = flags | OLD_NO_NAME
            decimal = old.decimal(ch, None)
            digit = old.digit(ch, None)
            numeric = old.numeric(ch, None)
            values = (old.category(ch), old.bidirectional(ch), old.east_asian_width(ch), old.mirrored(ch),
                      decimal, digit, numeric)
            current = (unicodedata.category(ch), unicodedata.bidirectional(ch),
                       unicodedata.east_asian_width(ch), unicodedata.mirrored(ch),
                       unicodedata.decimal(ch, None), unicodedata.digit(ch, None),
                       unicodedata.numeric(ch, None))
            if flags == 0 and values == current:
                self.old_of.append(0)
                continue
            record = (
                flags,
                index_of(items=self.categories, value=values[0]),
                index_of(items=self.bidis, value=values[1]),
                index_of(items=self.widths, value=values[2]),
                values[3],
                0 if decimal is None else decimal + 1,
                0 if digit is None else digit + 1,
                index_of(items=self.numerics, value=numeric),
            )
            number = self.old_record_ids.get(record)
            if number is None:
                number = len(self.old_records)
                self.old_record_ids[record] = number
                self.old_records.append(record)
            self.old_of.append(number)
        self.read_old_corrections()
        return

    def read_old_corrections(self) -> None:
        """
            Finds the normalization corrections ucd_3_2_0 undoes: characters
            whose 3.2.0 NFD is another single character than the current
            decomposition gives.
        """
        old = unicodedata.ucd_3_2_0
        for code in sorted(self.decomp):
            prefix, codes = self.decomp[code]
            if prefix != "" or self.old_of[code] != 0 and self.old_records[self.old_of[code]][0] != 0:
                continue
            got = old.normalize("NFD", chr(code))
            want = unicodedata.normalize("NFD", chr(code))
            if got != want:
                if len(got) != 1:
                    raise RuntimeError("unexpected 3.2.0 normalization of U+{:04X}".format(code))
                self.old_corrections.append((code, ord(got)))
        return

    def read_blocks(self) -> None:
        """
            Reads the block ranges.
        """
        current = None
        start = 0
        for code in range(MAX_CP + 1):
            name = unicodedata.block(chr(code)) if code < MAX_CP else None
            if name != current:
                if current is not None and current != "No_Block":
                    number = index_of(items=self.block_names, value=current)
                    self.blocks.append((start, code - 1, number))
                current = name
                start = code
        return

    def read_names(self) -> None:
        """
            Reads the character names, the algorithmic name ranges, the
            aliases and the named sequences.

            :raises: RuntimeError
        """
        derived_run = None
        for code in range(MAX_CP):
            name = unicodedata.name(chr(code), None)
            if name is None:
                continue
            prefix_id = -1
            if HANGUL_FIRST <= code <= HANGUL_LAST:
                prefix_id = 0
            else:
                for number in range(1, len(DERIVED_PREFIXES)):
                    if name == DERIVED_PREFIXES[number] + "{:04X}".format(code):
                        prefix_id = number
            if prefix_id < 0:
                upper = name.upper()
                for prefix in DERIVED_PREFIXES:
                    if upper.startswith(prefix):
                        raise RuntimeError("a regular name starts with an algorithmic prefix: " + name)
                self.names[code] = name
                continue
            if derived_run is not None and derived_run[1] == code - 1 and derived_run[2] == prefix_id:
                derived_run = (derived_run[0], code, prefix_id)
            else:
                if derived_run is not None:
                    self.derived_ranges.append(derived_run)
                derived_run = (code, code, prefix_id)
        self.derived_ranges.append(derived_run)
        capi = name_capi()
        self.aliases = pua_names(capi=capi, start=ALIASES_START)
        self.sequences_start = named_sequences_start(capi=capi, after=ALIASES_START + len(self.aliases))
        self.sequences = pua_names(capi=capi, start=self.sequences_start)
        for number, alias in enumerate(self.aliases):
            target = unicodedata.lookup(alias)
            if len(target) != 1:
                raise RuntimeError("alias of more than one character: " + alias)
            self.alias_targets.append(ord(target))
            self.names[ALIASES_START + number] = alias
        for number, sequence in enumerate(self.sequences):
            value = unicodedata.lookup(sequence)
            self.sequence_values.append([ord(ch) for ch in value])
            self.names[self.sequences_start + number] = sequence
        return


def loup_literal(data: list) -> str:
    """
        :param data: Base-95 digits.

        :returns: A Loup string literal holding them, each as the character
            digit + 32.
    """
    parts = ['"']
    for digit in data:
        byte = digit + DIGIT_OFFSET
        if byte == 34:
            parts.append('\\"')
        elif byte == 92:
            parts.append("\\\\")
        else:
            parts.append(chr(byte))
    parts.append('"')
    literal = "".join(parts)
    return literal


def loup_text(text: str) -> str:
    """
        :param text: Printable ASCII text.

        :returns: A Loup string literal for it.
    """
    data = [ord(ch) - DIGIT_OFFSET for ch in text]
    literal = loup_literal(data=data)
    return literal


class Writer:
    """
        Collects the lines of src/unidata.loup.
    """

    def __init__(self) -> None:
        """
            Starts the file with its header.
        """
        self.lines = [
            "@mode(host.native)",
            "",
            "## The Unicode {} character database of loup-python's unicodedata".format(EXPECTED_VERSION),
            "## module (src/unicodedb.loup), and the Unicode 3.2.0 changes of",
            "## unicodedata.ucd_3_2_0. Generated by tools/gen_unicodedata.py from",
            "## CPython 3.15's own unicodedata; do not edit by hand.",
            "##",
            "## The tables are printable strings read with byteAt: a number is stored",
            "## as little-endian base-95 digits (each the byte minus 32), its width",
            "## fixed per table.",
            "",
        ]
        self.data_bytes = 0
        return

    def const_int(self, name: str, value: int) -> None:
        """
            :param name: The constant's name.
            :param value: Its value.
        """
        self.lines.append("pub const {}: int = {};".format(name, value))
        return

    def const_str(self, name: str, text: str) -> None:
        """
            :param name: The constant's name.
            :param text: ASCII text.
        """
        self.lines.append("pub const {}: string = {};".format(name, loup_text(text=text)))
        return

    def const_data(self, name: str, doc: str, data: list) -> None:
        """
            :param name: The constant's name.
            :param doc: Its doc comment.
            :param data: Its bytes.
        """
        self.lines.append("")
        self.lines.append("## " + doc)
        if len(data) == 0:
            data = [0]
        self.lines.append("pub const {}: string = {};".format(name, loup_literal(data=data)))
        self.data_bytes = self.data_bytes + len(data)
        return

    def table3(self, prefix: str, doc: str, table: Table3) -> None:
        """
            :param prefix: The constants' prefix.
            :param doc: What the table maps.
            :param table: The table.
        """
        self.lines.append("")
        self.lines.append("## " + doc)
        self.const_int(name=prefix + "_SHIFT2", value=table.shift2)
        self.const_int(name=prefix + "_SHIFT3", value=table.shift3)
        self.const_int(name=prefix + "_W1", value=table.w1)
        self.const_int(name=prefix + "_W2", value=table.w2)
        self.const_int(name=prefix + "_W3", value=table.w3)
        self.const_data(name=prefix + "_L1", doc=doc + ": level 1.", data=table.level1)
        self.const_data(name=prefix + "_L2", doc=doc + ": level 2.", data=table.level2)
        self.const_data(name=prefix + "_L3", doc=doc + ": level 3.", data=table.level3)
        return

    def names_func(self, func: str, doc: str, names: list) -> None:
        """
            Writes a function returning the name with a given index.

            :param func: The function's name.
            :param doc: Its doc comment.
            :param names: The names.
        """
        self.lines.append("")
        self.lines.append("## " + doc)
        self.lines.append("pub func {}(i: int): string {{".format(func))
        self.lines.append("    return match i {")
        for number, name in enumerate(names):
            self.lines.append("        {} => {},".format(number, loup_text(text=name)))
        self.lines.append('        _ => "",')
        self.lines.append("    };")
        self.lines.append("}")
        return

    def text(self) -> str:
        """
            :returns: The file's text.
        """
        content = "\n".join(self.lines) + "\n"
        return content


def numeric_fraction(value: float) -> tuple:
    """
        Finds the fraction a numeric value was computed from.

        :param value: The value.

        :returns: (numerator, denominator) with numerator / denominator ==
            value in floating point.
        :raises: RuntimeError
    """
    import fractions
    fraction = fractions.Fraction(value).limit_denominator(100000)
    numerator = fraction.numerator
    denominator = fraction.denominator
    if float(numerator) / float(denominator) != value or int(float(numerator)) != numerator:
        raise RuntimeError("numeric value {!r} is not a small fraction".format(value))
    result = (numerator, denominator)
    return result


def big_integer_expr(value: int) -> str:
    """
        A Loup float expression for an integer too large for an int literal:
        its significant part times powers of ten, each factor exact.

        :param value: The integer (a float's exact value).

        :returns: The expression.
        :raises: RuntimeError
    """
    mantissa = value
    exponent = 0
    while mantissa % 10 == 0:
        mantissa = mantissa // 10
        exponent = exponent + 1
    factors = ["({} as float)".format(mantissa)]
    result = float(mantissa)
    while exponent > 0:
        step = min(exponent, 15)
        factors.append("({} as float)".format(10 ** step))
        result = result * float(10 ** step)
        exponent = exponent - step
    if result != float(value) or abs(mantissa) >= 2 ** 53:
        raise RuntimeError("cannot write {} exactly".format(value))
    expr = " * ".join(factors)
    return expr


def write_numerics(writer: Writer, numerics: list) -> None:
    """
        Writes numericValue(i): the numeric value with index i (index 0 means
        none), computed as numerator / denominator like CPython's
        `(double) 1.0/3.0`.

        :param writer: The writer.
        :param numerics: The values (numerics[0] is None).
    """
    writer.lines.append("")
    writer.lines.append("## The numeric value with index i (numeric() of the records).")
    writer.lines.append("pub func numericValue(i: int): float {")
    writer.lines.append("    return match i {")
    for number in range(1, len(numerics)):
        numerator, denominator = numeric_fraction(value=numerics[number])
        if denominator == 1 and abs(numerator) >= 2 ** 62:
            writer.lines.append("        {} => {},".format(number, big_integer_expr(value=numerator)))
        elif denominator == 1:
            writer.lines.append("        {} => {} as float,".format(number, numerator))
        else:
            writer.lines.append("        {} => ({} as float) / ({} as float),".format(number, numerator, denominator))
    writer.lines.append("        _ => -1.0,")
    writer.lines.append("    };")
    writer.lines.append("}")
    return


class NameTables:
    """
        The front-coded name tables.
    """

    def __init__(self, names: dict) -> None:
        """
            Encodes names (code point to name) in code point order.

            :param names: The names.
        """
        codes = sorted(names)
        counts = {}
        word_lists = []
        previous = []
        for number, code in enumerate(codes):
            words = names[code].split(" ")
            shared = 0
            if number % (1 << NAME_CHUNK_SHIFT) != 0:
                while shared < len(words) and shared < len(previous) and words[shared] == previous[shared]:
                    shared = shared + 1
            word_lists.append((shared, words[shared:]))
            for word in words[shared:]:
                counts[word] = counts.get(word, 0) + 1
            previous = words
        ranked = sorted(counts, key=lambda word: (-counts[word], word))
        self.words = ranked
        word_id = {word: number for number, word in enumerate(ranked)}
        best = None
        for one in range(16, BASE - 1):
            two = one + (BASE - 1 - one) * BASE
            if two + BASE * BASE < len(ranked):
                continue
            cost = 0
            for word, count in counts.items():
                number = word_id[word]
                if number < one:
                    cost = cost + count
                elif number < two:
                    cost = cost + 2 * count
                else:
                    cost = cost + 3 * count
            if best is None or cost < best[0]:
                best = (cost, one)
        self.one_byte = best[1]
        self.two_byte = self.one_byte + (BASE - 1 - self.one_byte) * BASE
        enc = Encoder()
        chunks = []
        for number, (shared, new_words) in enumerate(word_lists):
            if number % (1 << NAME_CHUNK_SHIFT) == 0:
                chunks.append(enc.size())
            if shared < NAME_SHARED_LIMIT and len(new_words) < NAME_NEW_LIMIT:
                enc.num(value=shared * NAME_NEW_LIMIT + len(new_words), width=1)
            else:
                enc.num(value=BASE - 1, width=1)
                enc.num(value=shared, width=1)
                enc.num(value=len(new_words), width=1)
            for word in new_words:
                self.put_word(enc=enc, number=word_id[word])
        self.data = enc.data
        self.chunks = encode_list(values=chunks, width=3)
        runs = []
        base = 0
        for code in codes:
            if len(runs) > 0 and runs[-1][1] == code - 1:
                runs[-1][1] = code
            else:
                runs.append([code, code, base])
            base = base + 1
        self.runs = []
        for start, end, first in runs:
            self.runs.extend(encode_list(values=[start, end, first], width=4))
        self.run_count = len(runs)
        self.codes = codes
        return

    def put_word(self, enc: Encoder, number: int) -> None:
        """
            Appends a word id: one byte below one_byte, two bytes below
            two_byte (the first BASE - 1 > b >= one_byte), else BASE - 1 and two
            more.

            :param enc: The encoder.
            :param number: The word id.
        """
        if number < self.one_byte:
            enc.num(value=number, width=1)
            return
        if number < self.two_byte:
            rest = number - self.one_byte
            enc.num(value=self.one_byte + rest // BASE, width=1)
            enc.num(value=rest % BASE, width=1)
            return
        enc.num(value=BASE - 1, width=1)
        enc.num(value=number - self.two_byte, width=2)
        return

    def decode_all(self) -> dict:
        """
            Decodes every name the way unicodedb.loup does.

            :returns: Code point to name.
        """
        result = {}
        position = 0
        words = []
        for code in self.codes:
            header = self.data[position]
            if header < BASE - 1:
                shared = header // NAME_NEW_LIMIT
                count = header % NAME_NEW_LIMIT
                position = position + 1
            else:
                shared = self.data[position + 1]
                count = self.data[position + 2]
                position = position + 3
            words = words[:shared]
            for _ in range(count):
                byte = self.data[position]
                if byte < self.one_byte:
                    number = byte
                    position = position + 1
                elif byte < BASE - 1:
                    number = self.one_byte + (byte - self.one_byte) * BASE + self.data[position + 1]
                    position = position + 2
                else:
                    number = self.two_byte + read_num(data=self.data, offset=position + 1, width=2)
                    position = position + 3
                words.append(self.words[number])
            result[code] = " ".join(words)
        return result


CASED_CATEGORIES = ("Lu", "Ll", "Lt")
IGNORABLE_CATEGORIES = ("Mn", "Me", "Cf", "Lm", "Sk")


def is_surrogate(code: int) -> bool:
    """
        :param code: A code point.

        :returns: Whether it is a surrogate (CPython's str can hold one, but
            loup-python's case tables skip them).
    """
    result = code >= 0xD800 and code < 0xE000
    return result


def to_ranges(codes: list) -> list:
    """
        :param codes: Sorted code points.

        :returns: [first, last] runs of consecutive code points.
    """
    runs = []
    for code in codes:
        if len(runs) > 0 and runs[-1][1] == code - 1:
            runs[-1][1] = code
        else:
            runs.append([code, code])
    return runs


def mapping_table(kind: str) -> tuple:
    """
        The characters whose titlecase mapping (kind "title", CPython's
        _PyUnicode_ToTitleFull) is not their uppercase mapping, or whose
        case folding (kind "fold", _PyUnicode_ToFoldedFull) is not their
        lowercase mapping.

        :param kind: "title" or "fold".

        :returns: (count, bytes): per entry the code point, the length of
            the mapping and up to three code points, 4 bytes each.
        :raises: RuntimeError
    """
    values = []
    count = 0
    for code in range(MAX_CP):
        if is_surrogate(code=code):
            continue
        char = chr(code)
        if kind == "title":
            mapped = char.title()
            plain = char.upper()
        else:
            mapped = char.casefold()
            plain = char.lower()
        if mapped == plain:
            continue
        codes = [ord(part) for part in mapped]
        if len(codes) > 3:
            err_msg = "{} mapping of U+{:04X} is longer than 3 code points".format(kind, code)
            raise RuntimeError(err_msg)
        padded = codes + [0] * (3 - len(codes))
        values.extend([code, len(codes)] + padded)
        count = count + 1
    data = encode_list(values=values, width=4)
    result = (count, data)
    return result


def case_extras() -> tuple:
    """
        What str.islower, str.isupper and the final-sigma rule of
        str.lower need beyond the case mappings and general categories:
        the Other_Lowercase and Other_Uppercase characters without a case
        mapping, and the Case_Ignorable characters outside the categories
        Mn, Me, Cf, Lm and Sk (derived from CPython's own behavior).

        :returns: (lower runs, upper runs, ignorable runs).
        :raises: RuntimeError
    """
    lower_extra = []
    upper_extra = []
    ignorable_extra = []
    for code in range(MAX_CP):
        if is_surrogate(code=code):
            continue
        char = chr(code)
        category = unicodedata.category(char)
        approx_lower = category != "Lt" and (char != char.upper() or category == "Ll")
        approx_upper = category != "Lt" and (char != char.lower() or category == "Lu")
        if char.islower() != approx_lower:
            if not char.islower():
                err_msg = "U+{:04X} looks lowercase but str.islower() is false".format(code)
                raise RuntimeError(err_msg)
            lower_extra.append(code)
        if char.isupper() != approx_upper:
            if not char.isupper():
                err_msg = "U+{:04X} looks uppercase but str.isupper() is false".format(code)
                raise RuntimeError(err_msg)
            upper_extra.append(code)
        cased = char.islower() or char.isupper() or category == "Lt"
        if cased:
            continue
        # Case_Ignorable: a capital sigma after a cased letter and this
        # character, at the end, becomes the final form.
        probe = "\u0391" + char + "\u03a3"
        ignorable = probe.lower()[-1] == "\u03c2"
        if category in IGNORABLE_CATEGORIES and not ignorable:
            err_msg = "U+{:04X} ({}) is not case-ignorable".format(code, category)
            raise RuntimeError(err_msg)
        if ignorable and category not in IGNORABLE_CATEGORIES:
            ignorable_extra.append(code)
    result = (to_ranges(codes=lower_extra), to_ranges(codes=upper_extra), to_ranges(codes=ignorable_extra))
    return result


def write_case_tables(writer: "Writer") -> None:
    """
        Writes the tables of str's case operations (titlecase, the derived
        Lowercase and Uppercase properties, Case_Ignorable).

        :param writer: The file being written.
    """
    title_count, title_data = mapping_table(kind="title")
    fold_count, fold_data = mapping_table(kind="fold")
    writer.lines.append("")
    writer.lines.append("## Case data of str.title, str.capitalize, str.casefold, str.islower, str.isupper and the")
    writer.lines.append("## final sigma of the per-character lowercasing (Objects/unicodectype.c).")
    writer.const_int(name="TITLE_COUNT", value=title_count)
    writer.const_data(name="TITLE_CASES",
                      doc="Titlecase mappings that differ from the uppercase ones: code point, length, three code points (4 bytes each), sorted.",
                      data=title_data)
    writer.const_int(name="FOLD_COUNT", value=fold_count)
    writer.const_data(name="FOLD_CASES",
                      doc="Case foldings that differ from the lowercase mappings: code point, length, three code points (4 bytes each), sorted.",
                      data=fold_data)
    lower_runs, upper_runs, ignorable_runs = case_extras()
    tables = [("LOWER_EXTRA", "Lowercase characters without a case mapping outside Ll", lower_runs),
              ("UPPER_EXTRA", "Uppercase characters without a case mapping outside Lu", upper_runs),
              ("IGNORABLE_EXTRA", "Case_Ignorable characters outside Mn, Me, Cf, Lm and Sk", ignorable_runs)]
    for name, doc, runs in tables:
        flat = []
        for first, last in runs:
            flat.extend([first, last])
        writer.const_int(name=name + "_COUNT", value=len(runs))
        writer.const_data(name=name, doc=doc + " (first, last; 4 bytes each), sorted.",
                          data=encode_list(values=flat, width=4))
    return


def build(out_path: str) -> None:
    """
        Reads CPython's database, writes src/unidata.loup and checks it.

        :param out_path: The Loup file to write.

        :raises: RuntimeError
    """
    db = Database()
    writer = Writer()
    writer.const_str(name="UNIDATA_VERSION", text=unicodedata.unidata_version)
    writer.const_int(name="REC_SIZE", value=REC_SIZE)
    writer.const_int(name="OLD_SIZE", value=OLD_SIZE)

    rec_bytes = []
    for record in db.records:
        cat, comb, bidi, eaw, gcb, incb, flags, qc, dec, dig, num = record
        rec_bytes.extend([cat, comb % BASE, comb // BASE, bidi, eaw, gcb, incb, flags, qc, dec, dig,
                          num % BASE, num // BASE])
    writer.const_data(name="RECORDS", doc="The distinct property records, REC_SIZE bytes each.", data=rec_bytes)
    rec_table = Table3(values=db.record_of)
    writer.table3(prefix="REC", doc="Code point to property record", table=rec_table)

    decomp_codes = sorted(db.decomp)
    entry_of = [0] * MAX_CP
    enc = Encoder()
    offsets = [0]
    enc.num(value=0, width=1)
    enc.num(value=0, width=1)
    for number, code in enumerate(decomp_codes):
        prefix, codes = db.decomp[code]
        entry_of[code] = number + 1
        offsets.append(enc.size())
        enc.num(value=db.prefixes.index(prefix), width=1)
        enc.num(value=len(codes), width=1)
        for item in codes:
            enc.num(value=item, width=3)
    decomp_table = Table3(values=entry_of)
    writer.table3(prefix="DECOMP", doc="Code point to decomposition entry (0: none)", table=decomp_table)
    writer.const_data(name="DECOMP_OFFSETS", doc="Where each decomposition entry starts (3 bytes each).",
                      data=encode_list(values=offsets, width=3))
    writer.const_data(name="DECOMP_DATA", doc="Decomposition entries: prefix index, count, code points (3 bytes each).",
                      data=enc.data)

    comp = []
    for first, last, code in db.comp_pairs:
        comp.extend(encode_list(values=[first, last, code], width=3))
    writer.const_int(name="COMP_COUNT", value=len(db.comp_pairs))
    writer.const_data(name="COMP_PAIRS", doc="Canonical composition pairs (first, last, composite; 3 bytes each), sorted.",
                      data=comp)

    old_bytes = []
    for record in db.old_records[1:]:
        flags, cat, bidi, eaw, mirrored, dec, dig, num = record
        old_bytes.extend([flags, cat, bidi, eaw, mirrored, dec, dig, num % BASE, num // BASE])
    writer.const_data(name="OLD_RECORDS", doc="Unicode 3.2.0 change records (record 1 first), OLD_SIZE bytes each.",
                      data=old_bytes)
    old_table = Table3(values=db.old_of)
    writer.table3(prefix="OLD", doc="Code point to Unicode 3.2.0 change record (0: as now)", table=old_table)
    writer.lines.append("")
    writer.lines.append("## Unicode 3.2.0's normalization corrections: the character NFD of")
    writer.lines.append("## ucd_3_2_0 puts in place of cp, or 0.")
    writer.lines.append("pub func oldNormalization(cp: int): int {")
    writer.lines.append("    return match cp {")
    for code, value in db.old_corrections:
        writer.lines.append("        {} => {},".format(code, value))
    writer.lines.append("        _ => 0,")
    writer.lines.append("    };")
    writer.lines.append("}")

    block_bytes = []
    for start, end, number in db.blocks:
        block_bytes.extend(encode_list(values=[start, end, number], width=4))
    writer.const_int(name="BLOCK_COUNT", value=len(db.blocks))
    writer.const_data(name="BLOCKS", doc="Block ranges (first, last, name index; 4 bytes each), sorted.",
                      data=block_bytes)

    names = NameTables(names=db.names)
    writer.lines.append("")
    writer.lines.append("## Character names, front-coded by words in code point order.")
    writer.const_int(name="NAME_CHUNK_SHIFT", value=NAME_CHUNK_SHIFT)
    writer.const_int(name="NAME_NEW_LIMIT", value=NAME_NEW_LIMIT)
    writer.const_int(name="NAME_ONE_BYTE", value=names.one_byte)
    writer.const_int(name="NAME_TWO_BYTE", value=names.two_byte)
    writer.const_int(name="NAME_RUN_COUNT", value=names.run_count)
    writer.const_int(name="NAME_COUNT", value=len(names.codes))
    writer.const_data(name="NAME_WORDS", doc="The words of the names, most frequent first, separated by spaces.",
                      data=[ord(ch) - DIGIT_OFFSET for ch in " ".join(names.words)])
    writer.const_data(name="NAME_DATA", doc="Per name: its header (shared leading words, new words), then the new words' ids.", data=names.data)
    writer.const_data(name="NAME_CHUNKS", doc="Where every 2**NAME_CHUNK_SHIFT-th name starts (3 bytes each).",
                      data=names.chunks)
    writer.const_data(name="NAME_RUNS", doc="Runs of named code points (first, last, index of the first's name; 4 bytes each).",
                      data=names.runs)
    writer.const_int(name="ALIASES_START", value=ALIASES_START)
    writer.const_int(name="ALIASES_END", value=ALIASES_START + len(db.aliases))
    writer.const_int(name="SEQUENCES_START", value=db.sequences_start)
    writer.const_int(name="SEQUENCES_END", value=db.sequences_start + len(db.sequences))
    writer.const_data(name="ALIAS_TARGETS", doc="The character of each name alias (4 bytes each).",
                      data=encode_list(values=db.alias_targets, width=4))
    seq_bytes = []
    for value in db.sequence_values:
        seq_bytes.append(len(value))
        seq_bytes.extend(encode_list(values=value, width=3))
    writer.const_data(name="SEQUENCES", doc="Named sequences: length, then the code points (3 bytes each).",
                      data=seq_bytes)
    ranges = []
    for first, last, prefix_id in db.derived_ranges:
        ranges.extend(encode_list(values=[first, last, prefix_id], width=4))
    writer.const_int(name="DERIVED_COUNT", value=len(db.derived_ranges))
    writer.const_data(name="DERIVED_RANGES", doc="Algorithmic name ranges (first, last, prefix index; 4 bytes each).",
                      data=ranges)
    writer.names_func(func="derivedPrefix", doc="The algorithmic name prefixes.", names=DERIVED_PREFIXES)
    writer.const_int(name="DERIVED_PREFIX_COUNT", value=len(DERIVED_PREFIXES))

    writer.names_func(func="categoryName", doc="General category names.", names=db.categories)
    writer.names_func(func="bidiName", doc="Bidirectional class names.", names=db.bidis)
    writer.names_func(func="widthName", doc="East Asian width names.", names=db.widths)
    writer.names_func(func="gcbName", doc="Grapheme_Cluster_Break names.", names=db.gcbs)
    writer.names_func(func="incbName", doc="Indic_Conjunct_Break names.", names=db.incbs)
    writer.names_func(func="decompPrefix", doc="Decomposition prefixes.", names=db.prefixes)
    writer.names_func(func="blockName", doc="Block names.", names=db.block_names)
    write_numerics(writer=writer, numerics=db.numerics)
    enum_consts = [("GCB_", db.gcbs), ("INCB_", db.incbs), ("GC_", db.categories), ("BIDI_", db.bidis)]
    writer.lines.append("")
    writer.lines.append("## Indexes of the property values the algorithms test.")
    for prefix, values in enum_consts:
        for number, value in enumerate(values):
            if value == "":
                continue
            writer.const_int(name=prefix + value.upper(), value=number)

    write_case_tables(writer=writer)

    verify(db=db, rec_table=rec_table, decomp_table=decomp_table, old_table=old_table, names=names)
    content = writer.text()
    with open(out_path, "w", encoding="ascii") as handle:
        handle.write(content)
    print("records {}, old records {}, decompositions {}, pairs {}, names {}, words {}, blocks {}".format(
        len(db.records), len(db.old_records), len(db.decomp), len(db.comp_pairs), len(names.codes),
        len(names.words), len(db.blocks)))
    print("data bytes {}, file bytes {}".format(writer.data_bytes, len(content)))
    return


def verify(db: Database, rec_table: Table3, decomp_table: Table3, old_table: Table3, names: NameTables) -> None:
    """
        Checks the packed tables against the database for every code point.

        :param db: The database.
        :param rec_table: The record table.
        :param decomp_table: The decomposition table.
        :param old_table: The 3.2.0 table.
        :param names: The name tables.

        :raises: RuntimeError
    """
    for code in range(MAX_CP):
        if rec_table.get(code=code) != db.record_of[code]:
            raise RuntimeError("record table wrong at U+{:04X}".format(code))
        if old_table.get(code=code) != db.old_of[code]:
            raise RuntimeError("3.2.0 table wrong at U+{:04X}".format(code))
        entry = decomp_table.get(code=code)
        if (entry != 0) != (code in db.decomp):
            raise RuntimeError("decomposition table wrong at U+{:04X}".format(code))
    decoded = names.decode_all()
    if decoded != db.names:
        raise RuntimeError("name tables do not decode to the names")
    return


def main() -> int:
    """
        Entry point.

        :returns: The process exit status.
    """
    if sys.version_info[:2] != (3, 15) or unicodedata.unidata_version != EXPECTED_VERSION:
        err_lines = ["gen_unicodedata.py must run on CPython 3.15 (unidata_version {}).".format(EXPECTED_VERSION)]
        err_lines.append("RUNNING: {} (unidata_version {})".format(sys.version.split()[0], unicodedata.unidata_version))
        err_lines.append("Try: uv run --python 3.15 python tools/gen_unicodedata.py")
        print(os.linesep.join(err_lines), file=sys.stderr)
        status = 2
        return status
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out_path = os.path.join(root, "src", "unidata.loup")
    build(out_path=out_path)
    print("wrote {}".format(os.path.relpath(out_path, root)))
    status = 0
    return status


if __name__ == "__main__":
    sys.exit(main())
