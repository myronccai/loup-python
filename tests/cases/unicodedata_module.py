# unicodedata (src/ext/unicodedata.loup over src/unicodedb.loup): every
# function of the module and of ucd_3_2_0, their errors, grapheme
# clusters, and what uses the database: \N{...} escapes in literals,
# regular expressions and unicode_escape, the namereplace handler, str's
# Unicode predicates and repr().
import codecs
import re
import sys
import unicodedata as ud
import warnings

ucd = ud.ucd_3_2_0


def attempt(label, f, *args, **kwargs):
    try:
        print(label, "->", ascii(f(*args, **kwargs)))
    except Exception as e:
        print(label, "->", type(e).__name__ + ":", ascii(str(e)))


print(ud.unidata_version, ucd.unidata_version, type(ucd).__name__, type(ucd).__module__)
print(ud.__doc__.splitlines()[0])
print(sorted(n for n in dir(ud) if not n.startswith("__")))

# Properties of the current database and of Unicode 3.2.0
sample = "A\u00e9\u0301\u0661\u00b2\u2155\u216b\u4e00\uac01\u05d0 \u200f\u00ad\U0001F600\U00010FFF\u1b06\u0378"
for name in ("category", "bidirectional", "combining", "mirrored", "east_asian_width", "decomposition"):
    print(name, [getattr(ud, name)(c) for c in sample])
    print("  3.2", [getattr(ucd, name)(c) for c in sample])
for name in ("decimal", "digit", "numeric", "name"):
    print(name, [getattr(ud, name)(c, None) for c in sample])
    print("  3.2", [getattr(ucd, name)(c, None) for c in sample])
for name in ("block", "grapheme_cluster_break", "indic_conjunct_break", "extended_pictographic",
             "isxidstart", "isxidcontinue"):
    print(name, [getattr(ud, name)(c) for c in sample])
print(ud.numeric("\u0f33"), ud.numeric("\u5146"), ud.numeric("\U00016b61"), ud.numeric("\u2189"))
print(ud.block("\U0010ffff"), ud.block("\U000e0080"), ud.block("\u0000"), ud.block("\U0001fbff"))
print(ud.decomposition("\uac00"), "|", ud.decomposition("\uac01"), "|", ucd.decomposition("\u1b06"))

# Names: algorithmic, aliases, named sequences, case-insensitive lookup
for cp in (0x41, 0xAC00, 0xD7A3, 0x4E00, 0x2A6D6, 0x17000, 0x18B00, 0x1B170, 0x13460, 0xF900, 0x18800, 0x0, 0xE000):
    print(hex(cp), ud.name(chr(cp), None), ucd.name(chr(cp), None))
for n in ("LATIN SMALL LETTER A", "latin small letter a", "hangul syllable gag", "HANGUL SYLLABLE HIH",
          "CJK UNIFIED IDEOGRAPH-4E00", "cjk unified ideograph-2a6d6", "TANGUT IDEOGRAPH-17000",
          "NULL", "BYTE ORDER MARK", "LATIN CAPITAL LETTER A WITH MACRON AND GRAVE", "KEYCAP NUMBER SIGN",
          "GRINNING FACE", "EGYPTIAN HIEROGLYPH-13460", "NUSHU CHARACTER-1B170", b"EURO SIGN"):
    attempt("lookup " + ascii(n), ud.lookup, n)
    attempt("  3.2", ucd.lookup, n)
for n in ("FOO", "CJK UNIFIED IDEOGRAPH-04E00", "CJK UNIFIED IDEOGRAPH-4DC0", "CJK UNIFIED IDEOGRAPH-",
          "HANGUL SYLLABLE XX", "HANGUL SYLLABLE ", " LATIN SMALL LETTER A", "LATIN  SMALL LETTER A",
          "A\0B", "\u00e9", "A" * 256, "A" * 257, b"\xff\xfeA", b"A" * 300):
    attempt("lookup bad " + ascii(n)[:40], ud.lookup, n)
attempt("name PUA alias", ud.name, "\U000f0000")
attempt("name unassigned", ud.name, "\u0378")
attempt("3.2 name new", ucd.name, "\U0001F600")

# Normalization, including Hangul, composition exclusions and 3.2.0
texts = ["", "abc", "e\u0301", "\u00e9", "\u1e9b\u0323", "\ufb01", "\u2126", "\u0344", "\u0958",
         "\u1100\u1161\u11a8", "\uac00\u11a8", "a\u0328\u0301\u0328", "\u2f868", "\U0002f868",
         "\u1b05\u1b35", "x" + "\u0300" * 40 + "\u0327"]
for form in ("NFC", "NFD", "NFKC", "NFKD"):
    print(form, [ascii(ud.normalize(form, t)) for t in texts])
    print("  is", [ud.is_normalized(form, t) for t in texts])
    print("  3.2", [ascii(ucd.normalize(form, t)) for t in texts])
    print("  3.2 is", [ucd.is_normalized(form, t) for t in texts])


class MyStr(str):
    pass


print(type(ud.normalize("NFC", MyStr("abc"))).__name__, type(ud.normalize("NFD", MyStr("\u00e9"))).__name__)
attempt("normalize bad form", ud.normalize, "NFX", "abc")
attempt("normalize bad form empty", ud.normalize, "NFX", "")
attempt("is_normalized bad form", ud.is_normalized, "nfc", "abc")
attempt("normalize bytes form", ud.normalize, b"NFC", "abc")
attempt("normalize bytes text", ud.normalize, "NFC", b"abc")
attempt("normalize one arg", ud.normalize, "NFC")
attempt("normalize kw", ud.normalize, "NFC", unistr="a")
attempt("3.2 normalize kw", ucd.normalize, form="NFC")

# Argument errors, CPython's messages
for name in ("category", "combining", "decomposition", "block", "isxidstart", "grapheme_cluster_break"):
    f = getattr(ud, name)
    attempt(name + "()", f)
    attempt(name + "(1)", f, 1)
    attempt(name + "('ab')", f, "ab")
    attempt(name + "('')", f, "")
    attempt(name + "(chr=)", f, chr="a")
    attempt(name + "('a', 'b')", f, "a", "b")
for name in ("decimal", "digit", "numeric", "name"):
    f = getattr(ud, name)
    attempt(name + "()", f)
    attempt(name + "('a')", f, "a")
    attempt(name + "('a', 7)", f, "a", 7)
    attempt(name + "(1)", f, 1)
    attempt(name + "('ab')", f, "ab")
    attempt(name + "(3 args)", f, "a", "b", "c")
    attempt(name + "(kw)", f, "a", default=1)
    attempt("3.2 " + name + "(kw)", getattr(ucd, name), "a", default=1)
attempt("lookup(1)", ud.lookup, 1)
attempt("lookup(bytearray)", ud.lookup, bytearray(b"A"))
attempt("lookup()", ud.lookup)
attempt("3.2 category()", ucd.category)
attempt("unbound", ud.UCD.category, ucd, "a")
attempt("unbound none", ud.UCD.category)
attempt("unbound wrong", ud.UCD.category, 1, "a")

# The UCD type and its instance
attempt("UCD()", ud.UCD)
attempt("set version", setattr, ucd, "unidata_version", "x")
attempt("del version", delattr, ucd, "unidata_version")
attempt("set other", setattr, ucd, "foo", 1)
attempt("get other", getattr, ucd, "foo")
print(isinstance(ucd, ud.UCD), ud.UCD.__name__, ud.UCD.__qualname__, ud.UCD.__module__)
print(ud.category.__name__, ud.category.__qualname__, ud.category.__module__, ud.category.__self__ is ud)
print(ucd.category.__qualname__, ud.UCD.category.__qualname__, ucd.category.__self__ is ucd)
print(ud.category.__doc__)
print(ud.decimal.__text_signature__, ud.block.__text_signature__, ud.iter_graphemes.__text_signature__)
print(repr(ucd.category).split(" at ")[0])

# Grapheme clusters
text = "e\u0301x\r\n\U0001F1EB\U0001F1F7\U0001F1EB\U0001F469\u200d\U0001F4BB\u0915\u094d\u0937a"
print([str(s) for s in ud.iter_graphemes(text)])
print([(s.start, s.end) for s in ud.iter_graphemes(text)])
print([(s.start, s.end) for s in ud.iter_graphemes("abcdef", 2, 4)])
print([(s.start, s.end) for s in ud.iter_graphemes("abcdef", -2)])
print([(s.start, s.end) for s in ud.iter_graphemes("abcdef", 4, 2)])
print([(s.start, s.end) for s in ud.iter_graphemes("abcdef", 1, -1)])
print([(s.start, s.end) for s in ud.iter_graphemes("abcdef", -100, 100)])
print(list(ud.iter_graphemes("")))
it = ud.iter_graphemes("ab")
seg = next(it)
print(type(it).__name__, type(seg).__name__, type(seg).__module__, iter(it) is it, str(seg), repr(seg),
      seg.start, seg.end)
print(list(it), list(it))
attempt("next empty", next, it)
attempt("set start", setattr, seg, "start", 1)
attempt("set foo", setattr, seg, "foo", 1)
attempt("Segment()", type(seg))
attempt("iterator()", type(it))
attempt("iter_graphemes()", ud.iter_graphemes)
attempt("iter_graphemes(1)", ud.iter_graphemes, 1)
attempt("iter_graphemes(4 args)", ud.iter_graphemes, "a", 1, 2, 3)
attempt("iter_graphemes(str start)", ud.iter_graphemes, "a", "1")
attempt("iter_graphemes(None end)", ud.iter_graphemes, "a", 0, None)
attempt("iter_graphemes(big)", ud.iter_graphemes, "a", 10 ** 30)
attempt("iter_graphemes(kw)", ud.iter_graphemes, "a", start=1)
print("dir", [n for n in ud.__dict__ if n in ("Segment", "GraphemeBreakIterator")])

# \N{...} in string literals
print(ascii("\N{LATIN SMALL LETTER A}\N{latin capital letter b}\N{EURO SIGN}\N{NULL}\N{BYTE ORDER MARK}"))
print(ascii("\N{HANGUL SYLLABLE GAG}\N{CJK UNIFIED IDEOGRAPH-4E00}\N{GRINNING FACE}"))
print(ascii(f"{1}\N{LATIN SMALL LETTER A}{2}\\N{3}"), ascii(rf"\N{4}"))
with warnings.catch_warnings():
    # CPython warns that \N is no escape in bytes; loup-python does not.
    warnings.simplefilter("ignore")
    print(ascii(eval(r'b"\N{NULL}"')))
for src in [r'"\N{FOO}"', r'"ab\N{FOO}"', '"\u00e9\\N{FOO}"', r'"\N"', r'"\N{"', r'"\N{}"', r'"\Nx"',
            r'"\N{LATIN SMALL LETTER A"', r'"\N{LATIN CAPITAL LETTER A WITH MACRON AND GRAVE}"',
            r'f"{1}\N{FOO}"', '"""\\N{NULL}\n\\N{FOO}"""']:
    try:
        print(ascii(src), "->", ascii(eval(src)))
    except SyntaxError as e:
        print(ascii(src), "->", ascii(e.msg), e.lineno)

# Regular expressions: \N{...}, \d and \w
print(re.findall(r"\N{LATIN SMALL LETTER A}+|[\N{DIGIT ONE}-\N{DIGIT THREE}]", "aa12x3"))
for pat in [r"\N", r"\Nx", r"\N{", r"\N{}", r"\N{FOO", r"x\N{FOO}y", r"[\N{FOO}]",
            r"\N{LATIN CAPITAL LETTER A WITH MACRON AND GRAVE}"]:
    try:
        re.compile(pat)
        print(ascii(pat), "compiled")
    except re.error as e:
        print(ascii(pat), "->", ascii(e.msg), e.pos)
attempt("bytes \\N", re.compile, rb"\N{NULL}")
print(ascii(re.findall(r"\d+", "12\u0661\u0662 \U0001D7CE\u00b2\u2155")))
print(ascii(re.findall(r"\w+", "a\u00aab\u02b0 \u0300x \U00011000\u2155 \u00b2")))
print(ascii(re.findall(r"(?a)\w+", "a\u00aab \u0661")))

# Codecs: unicode_escape's \N{...} and the namereplace handler
for raw in [b"\\N{LATIN SMALL LETTER A}", b"\\N{FOO}", b"\\N", b"\\N{", b"x\\N{NULL}y"]:
    attempt("unicode_escape " + ascii(raw), codecs.decode, raw, "unicode_escape")
for s in ["a\xe9\u20ac\U0001F600\U000f0000\U000f0200\U000E0000\uffff", "\ud7a3\u4e00\U0002a6d6"]:
    print(s.encode("ascii", "namereplace"), s.encode("latin-1", "namereplace"))
print(codecs.namereplace_errors(UnicodeEncodeError("ascii", "\u20ac\uffffx", 0, 3, "x")))

# str predicates and repr() follow the database
chars = "a\u00aa\u02b0\u01c5\u0661\u00b2\u2155\u216b\u0378\u0600\u00ad\u200b\u2028\u3000\u4e00\u1885\u2118\u0300"
for name in ("isprintable", "isalpha", "isdecimal", "isdigit", "isnumeric", "isalnum", "isspace",
             "isidentifier"):
    print(name, "".join("1" if getattr(c, name)() else "0" for c in chars))
print(ascii(repr("\u0378\u0600\u00ad\u00e9\U0001F600\U000e0001\u4e00")))
print("\u2118x".isidentifier(), "x\u0300".isidentifier(), "\u0300x".isidentifier(), "_\u00b7".isidentifier())
print(sys.maxunicode)
