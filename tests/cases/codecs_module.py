# The codec machinery: _codecs (the registries and the built-in codec
# functions), CPython's codecs module and encodings package over it, and
# str.encode and bytes.decode through the registry for encodings and error
# handlers they do not convert themselves. Also UnicodeTranslateError, the
# Unicode errors' attributes, __import__ with a fromlist, and del of a
# nonlocal name, which CPython's codec and json modules rely on.
import _codecs
import codecs


def attempt(label, fn, *args, **kwargs):
    try:
        print(label, "->", repr(fn(*args, **kwargs)))
    except Exception as e:
        print(label, "->", type(e).__name__ + ":", e, getattr(e, "__notes__", ""))


# ---------------------------------------------------------------- lookup

info = codecs.lookup("UTF8")
print(type(info).__name__, info.name, codecs.lookup("Latin-1").name, codecs.lookup("utf_16_le").name, codecs.lookup("cp1252").name)
print(codecs.utf_8_encode, type(codecs.utf_8_decode).__name__, codecs.utf_8_encode.__module__)
seen = []
codecs.register(lambda name: seen.append(name))
attempt("lookup normalizes", codecs.lookup, "Hello World")
print(seen, _codecs._normalize_encoding("Hello  World-x.y"))
attempt("lookup(3)", codecs.lookup, 3)
attempt("lookup()", codecs.lookup)
attempt("embedded null", codecs.lookup, "a\x00b")
attempt("register(3)", codecs.register, 3)


def mine_encode(text, errors="strict"):
    return (text.upper().encode("ascii"), len(text))


def mine_decode(data, errors="strict"):
    return (bytes(data).decode("ascii").lower() + "/" + type(data).__name__, len(data))


def search(name):
    if name == "mine":
        return codecs.CodecInfo(mine_encode, mine_decode, name="mine")
    if name == "tuple":
        return (mine_encode, mine_decode, None, None)
    if name == "short":
        return (mine_encode,)
    if name == "nontext":
        return codecs.CodecInfo(mine_encode, mine_decode, name="nontext", _is_text_encoding=False)
    if name == "badresult":
        return codecs.CodecInfo(lambda t, e="strict": ("text", 1), lambda d, e="strict": (b"bytes", 1), name="badresult")
    if name == "raises":
        return codecs.CodecInfo(lambda t, e="strict": 1 / 0, lambda d, e="strict": 1 / 0, name="raises")
    return None


codecs.register(search)
print("abc".encode("mine"), b"ABC".decode("mine"), str(b"XY", "mine"), codecs.decode(b"Q", "mine"))
print("x".encode("tuple"), codecs.encode("abc", "mine"), bytes("hi", "mine"))
attempt("4-tuples", "x".encode, "short")
attempt("not text", "x".encode, "nontext")
attempt("not text decode", b"x".decode, "nontext")
print(codecs.encode("x", "nontext"))
attempt("encoder result", "x".encode, "badresult")
attempt("decoder result", b"x".decode, "badresult")
attempt("raises", "x".encode, "raises")
attempt("unknown", "x".encode, "no-such-codec")
codecs.unregister(search)
attempt("unregistered", "x".encode, "mine")
print(codecs.encode("Hello", "rot13"), codecs.decode("Uryyb", "rot_13"))
attempt("rot13 str.encode", "Hello".encode, "rot13")

# ---------------------------------------------------------------- the codecs

attempt("utf-8 partial", _codecs.utf_8_decode, b"a\xe2\x82", None, False)
attempt("utf-8 final", _codecs.utf_8_decode, b"a\xe2\x82", None, True)
attempt("utf-8 surrogate", _codecs.utf_8_decode, b"a\xed\xa0", None, False)
attempt("utf-8 invalid", _codecs.utf_8_decode, b"a\xe2\x41", None, False)
attempt("utf-8 keyword", _codecs.utf_8_decode, b"a", final=True)
attempt("utf-8 no args", _codecs.utf_8_decode)
attempt("utf-8 bytes", _codecs.utf_8_encode, b"x")
attempt("utf-8 errors", _codecs.utf_8_decode, b"x", 3)
attempt("utf-16", _codecs.utf_16_decode, b"\xff\xfea\x00b", None, True)
attempt("utf-16 partial", _codecs.utf_16_decode, b"\xff\xfea\x00b", None, False)
attempt("utf-16 ex", _codecs.utf_16_ex_decode, b"\xfe\xff\x00a", None, 0, True)
attempt("utf-16 surrogate", _codecs.utf_16_decode, b"\x00\xd8\x00", None, False)
attempt("utf-16 be", _codecs.utf_16_encode, "ab", None, 1)
attempt("utf-16 byteorder", _codecs.utf_16_encode, "ab", None, "x")
attempt("utf-32 ex", _codecs.utf_32_ex_decode, b"\x00\x00\xfe\xff\x00\x00\x00a", None, 0, True)
attempt("utf-32 range", _codecs.utf_32_decode, b"\x00\x00\x11\x00", None, True)
attempt("utf-7 encode", _codecs.utf_7_encode, "a+b\u20ac-c~\\\n !\U0001f600")
attempt("utf-7 decode", _codecs.utf_7_decode, b"a+-b+IKw-c+IKwA-")
attempt("utf-7 partial", _codecs.utf_7_decode, b"+AGEAY", None, False)
attempt("utf-7 round trip", _codecs.utf_7_decode, _codecs.utf_7_encode("x\U0001f600y\u20ac")[0])
attempt("ascii replace", _codecs.ascii_decode, b"a\xe9b", "replace")
attempt("latin-1 xml", _codecs.latin_1_encode, "a\u20acb", "xmlcharrefreplace")
attempt("readbuffer", _codecs.readbuffer_encode, "ab")
attempt("charmap table", _codecs.charmap_decode, b"\x00\x01", "replace", "a\ufffe")
attempt("charmap dict", _codecs.charmap_decode, b"\x00\x01", "strict", {0: "xy", 1: None})
attempt("charmap range", _codecs.charmap_decode, b"\x00", "strict", {0: 0x110000})
attempt("charmap encode", _codecs.charmap_encode, "abc", "replace", {97: 1, 63: 2})
attempt("charmap unmapped ?", _codecs.charmap_encode, "ab", "replace", {97: 1})
attempt("charmap value", _codecs.charmap_encode, "a", "strict", {97: "x"})
encoding_map = _codecs.charmap_build("".join(map(chr, range(256))))
print(type(encoding_map).__name__, encoding_map.size(), _codecs.charmap_build("abc"))
attempt("escape encode", _codecs.escape_encode, b"a'b\"c\\\t\n\r\x00\x7f\x80\xff ~")
attempt("escape decode", _codecs.escape_decode, b"a\\n\\x41\\101\\\nz")
attempt("escape bad", _codecs.escape_decode, b"\\x4", "replace")
attempt("escape strict", _codecs.escape_decode, b"ab\\x4")
attempt("escape trailing", _codecs.escape_decode, b"ab\\")
attempt("unicode_escape encode", _codecs.unicode_escape_encode, "a'\"\\\t\xe9\u20ac\U0001f600")
attempt("unicode_escape decode", _codecs.unicode_escape_decode, b"a\\u20ac\\U0001F600\\xe9\\n\xe9")
attempt("unicode_escape short", _codecs.unicode_escape_decode, b"\\u20")
attempt("unicode_escape partial", _codecs.unicode_escape_decode, b"\\u20", "strict", False)
attempt("unicode_escape replace", _codecs.unicode_escape_decode, b"\\x4g", "backslashreplace")
attempt("raw decode", _codecs.raw_unicode_escape_decode, b"a\\u20ac\\n\\\\u20ac")
attempt("raw encode", _codecs.raw_unicode_escape_encode, "a\\\xe9\u20ac\U0001f600")
print("\u20ac".encode("unicode_escape"), b"\\u20ac".decode("unicode_escape"), "\u20ac".encode("utf-7"))
print("x\u20ac".encode("cp1252"), b"\x80\x9f".decode("cp1252"), "\u20ac".encode("Windows-1252"))
attempt("cp1252 decode", b"a\x81".decode, "cp1252")
attempt("cp1252 encode", "a\u0100".encode, "cp1252")
print("\u0100x".encode("cp1252", "xmlcharrefreplace"), "\u0100".encode("cp1252", "backslashreplace"))
attempt("alias note", b"\xff".decode, "u8")
attempt("main name", b"\xff".decode, "UTF-8")

# ---------------------------------------------------------------- error handlers


def bracket(exc):
    return ("<%d:%d>" % (exc.start, exc.end), exc.end)


codecs.register_error("bracket", bracket)
print(b"a\xffb\xfe".decode("utf-8", "bracket"), "a\xe9b".encode("ascii", "bracket"), b"a\x81".decode("cp1252", "bracket"))
print(b"\xff\xfe\x00\xd8".decode("utf-16", "bracket"), "\xe9".encode("latin-1", "bracket"))
attempt("unknown handler", b"\xff".decode, "utf-8", "bogus")
print(b"ok".decode("utf-8", "bogus"))
codecs.register_error("bad", lambda e: 3)
attempt("bad result", b"\xff".decode, "utf-8", "bad")
codecs.register_error("far", lambda e: ("?", 99))
attempt("out of bounds", b"\xff".decode, "utf-8", "far")
codecs.register_error("back", lambda e: ("?", -1))
print(b"\xffab".decode("utf-8", "back"))
codecs.register_error("unencodable", lambda e: ("\xe9", e.end))
attempt("unencodable replacement", "\u20ac".encode, "ascii", "unencodable")
attempt("register_error(3)", codecs.register_error, 3, len)
attempt("handler not callable", codecs.register_error, "x", 3)
print(_codecs._unregister_error("bracket"), _codecs._unregister_error("bracket"))
attempt("unregister builtin", _codecs._unregister_error, "strict")
attempt("lookup_error", codecs.lookup_error, "nope")
for name in ["strict", "ignore", "replace", "xmlcharrefreplace", "backslashreplace"]:
    handler = codecs.lookup_error(name)
    print(name, handler.__name__, type(handler).__name__, handler is getattr(codecs, name + "_errors"))
    attempt(" encode", handler, UnicodeEncodeError("ascii", "a\xe9\u20acb", 1, 3, "bad"))
    attempt(" decode", handler, UnicodeDecodeError("utf-8", b"a\xff\xfeb", 1, 3, "bad"))
    attempt(" translate", handler, UnicodeTranslateError("a\xe9\u20acb", 1, 3, "bad"))
    attempt(" str", handler, "text")

# ---------------------------------------------------------------- Unicode errors

e = UnicodeDecodeError("utf-8", bytearray(b"a\xffb"), 1, 2, "r")
print(str(e), type(e.object).__name__, e.args[1])
e.start = 0
e.end = 3
e.reason = "changed"
print(str(e))
t = UnicodeTranslateError("a\xe9", 1, 2, "r")
print(str(t), t.encoding, t.object, issubclass(UnicodeTranslateError, UnicodeError))
print(str(UnicodeEncodeError("x", "ab", 0, 0, "r")), str(UnicodeDecodeError("x", b"ab", 5, 9, "r")))
attempt("five arguments", UnicodeDecodeError, "x")
attempt("object type", UnicodeEncodeError, "x", 1, 2, 3, 4)
attempt("bytes object", UnicodeDecodeError, "x", "text", 1, 2, "r")
attempt("encoding None", UnicodeEncodeError, None, "a", 0, 1, "r")

# ---------------------------------------------------------------- incremental

decoder = codecs.getincrementaldecoder("utf-8")()
print([decoder.decode(b) for b in (b"a\xe2", b"\x82", b"\xac!")], repr(decoder.decode(b"", final=True)))
decoder16 = codecs.getincrementaldecoder("utf-16")()
print([decoder16.decode(b) for b in (b"\xfe", b"\xff\x00", b"a\x00b")])
encoder16 = codecs.getincrementalencoder("utf-16")()
print(encoder16.encode("a"), encoder16.encode("b"))
print(list(codecs.iterdecode([b"\xe2\x82", b"\xac"], "utf-8")), list(codecs.iterencode(["a", "\u20ac"], "utf-8-sig")))


class Stream:
    def __init__(self, data):
        self.data = data

    def read(self, size=-1):
        if size < 0:
            size = len(self.data)
        chunk = self.data[:size]
        self.data = self.data[size:]
        return chunk


reader = codecs.getreader("utf-8")(Stream("h\xe9llo\nw\u20acrld\n".encode()))
print(repr(reader.readline()), repr(reader.read()))
print(codecs.BOM_UTF8, codecs.BOM_UTF16_LE, b"\xef\xbb\xbfhi".decode("utf-8-sig"))

# ---------------------------------------------------------------- the language


def outer():
    x = 1

    def inner():
        nonlocal x
        del x

    inner()
    try:
        return x
    except NameError as exc:
        return type(exc).__name__


print(outer())
utf8 = __import__("encodings.utf_8", fromlist=["*"])
package = __import__("encodings.utf_8")
print(utf8.__name__, package.__name__, __import__("encodings", fromlist=["ascii"]).ascii.__name__)
