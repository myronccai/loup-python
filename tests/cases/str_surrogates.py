# Lone surrogates in str: chr/ord, escapes, repr, predicates, unicodedata,
# the codecs and their surrogateescape and surrogatepass handlers, json,
# re, os.fsencode/fsdecode, source decoding and the standard streams.
import codecs
import json
import os
import re
import sys
import unicodedata

HIGH = "\ud83d"
LOW = "\ude00"


def show(label, f):
    try:
        r = f()
        print(label, "->", ascii(r))
    except Exception as e:
        print(label, "!!", type(e).__name__, ascii(str(e)), getattr(e, "start", None), getattr(e, "end", None))


# The basics.
s = "\ud800"
print(len(s), hex(ord(s)), ascii(s), repr(s) == "'\\ud800'", s == chr(0xD800), chr(0xdfff) == "\udfff")
t = "a" + HIGH + LOW + "b"
print(len(t), [hex(ord(c)) for c in t], ascii(t), t[1] == HIGH, t[1:3] == HIGH + LOW, t[::-1] == "b" + LOW + HIGH + "a")
print(repr("x\udc80y"), ascii("x\udc80y"), str(["\udfff"]), f"{s!r}", "%r" % s, "{0!a}".format(s))
print(ascii(chr(0x10ffff)), hex(ord(chr(0x10ffff))), hex(ord("\U0010f800")), ascii("\U00010000"))
print(s.isprintable(), s.isidentifier(), s.isalpha(), s.isspace(), s.isascii(), s.isdecimal(), "a\ud800".isprintable())
print(unicodedata.category(s), unicodedata.category("\udc00"), unicodedata.name(s, "noname"), unicodedata.bidirectional(s))
print(unicodedata.normalize("NFC", "a\ud800b") == "a\ud800b", unicodedata.normalize("NFKD", "\udc80") == "\udc80")
print(s.upper() == s, (s * 3).count(s), "ab\ud800cd".find(s), "ab\ud800cd".index("\ud800c"), "x\ud800y".split(s))
print(format(s, "^5").replace(s, "S"), hash(s) == hash(chr(0xd800)), {s: 1}[chr(0xd800)], s in "a\ud800", "\udc00" in s)
print(ascii("".join(map(chr, range(0xd7fe, 0xd802)))), ascii(min("\ud800", "\ud801")))

# str.encode and bytes.decode with each handler.
texts = ["a\ud800b", "\udc80\udcff", "\udc41", "a\udc80\ud800b", "x" + chr(0x10000)]
for enc in ["utf-8", "utf-16", "utf-16-be", "utf-32-le", "latin-1", "ascii", "utf-8-sig"]:
    for errors in ["strict", "ignore", "replace", "backslashreplace", "xmlcharrefreplace", "surrogateescape",
                   "surrogatepass", "namereplace"]:
        for text in texts:
            show(f"{enc} {errors} {ascii(text)}", lambda: text.encode(enc, errors))
datas = [b"a\xed\xa0\x80b", b"\xed\xb2\x80", b"\x80\xff", b"a\xe2\x82", b"\xed\xa0", b"\xed\xa0\xbd\xed\xb8\x80"]
for enc in ["utf-8", "ascii"]:
    for errors in ["strict", "replace", "surrogateescape", "surrogatepass"]:
        for data in datas:
            show(f"{enc} {errors} {data!r}", lambda: data.decode(enc, errors))
datas16 = [b"\x00\xd8", b"\x00\xdc", b"\x00\xd8a\x00", b"\x00\xd8\x00", b"\x00\xd8\x00\xdc", b"a\x00\x80", b"\x80\xdc"]
for enc in ["utf-16-le", "utf-16"]:
    for errors in ["strict", "surrogateescape", "surrogatepass"]:
        for data in datas16:
            show(f"{enc} {errors} {data!r}", lambda: data.decode(enc, errors))
datas32 = [b"\x00\xd8\x00\x00", b"a\x00\x00\x00\x00\xdc\x00\x00", b"\x00\x00\x11\x00", b"\x80\x00\x00"]
for enc in ["utf-32-le", "utf-32-be"]:
    for errors in ["strict", "surrogateescape", "surrogatepass"]:
        for data in datas32:
            show(f"{enc} {errors} {data!r}", lambda: data.decode(enc, errors))

# The handlers called directly.
h = codecs.lookup_error("surrogateescape")
show("escape decode", lambda: h(UnicodeDecodeError("utf-8", b"a\xff\xfe\x80\x81\x82", 1, 6, "x")))
show("escape encode", lambda: h(UnicodeEncodeError("utf-8", "a\udcff\udc80", 1, 3, "x")))
show("escape refuses", lambda: h(UnicodeEncodeError("utf-8", "a\ud800", 1, 2, "x")))
show("escape ascii", lambda: h(UnicodeDecodeError("ascii", b"\x41", 0, 1, "x")))
h = codecs.lookup_error("surrogatepass")
show("pass utf-16-be", lambda: h(UnicodeEncodeError("utf-16-be", "a" + "\ud800" + "\udc80", 1, 3, "x")))
show("pass utf8", lambda: h(UnicodeEncodeError("utf8", "\udfff", 0, 1, "x")))
show("pass utf-32-le", lambda: h(UnicodeDecodeError("utf-32-le", b"\x00\xd8\x00\x00", 0, 4, "x")))
show("pass latin-1", lambda: h(UnicodeEncodeError("latin-1", "\ud800", 0, 1, "x")))
show("pass bad bytes", lambda: h(UnicodeDecodeError("utf-8", b"\xff", 0, 1, "x")))
show("pass type", lambda: h(ValueError("x")))
show("utf_8_encode", lambda: codecs.utf_8_encode("a\ud800", "surrogatepass"))
show("utf_16_le_decode", lambda: codecs.utf_16_le_decode(b"\x00\xd8", "surrogatepass", True))
show("utf_16_encode", lambda: codecs.utf_16_encode("\udc80", "backslashreplace"))
show("utf_32_be_encode", lambda: codecs.utf_32_be_encode("\udc80", "surrogatepass"))
try:
    "\ud800".encode()
except UnicodeEncodeError as e:
    print(e, e.encoding, ascii(e.object), e.start, e.end, e.reason)
print(s.encode("unicode_escape"), s.encode("raw_unicode_escape"), ascii(b"\\ud800".decode("unicode_escape")))
print(s.encode("utf-7"), ascii(b"+2AA-".decode("utf-7")), ascii(b"a+IKwgrNgBA-b".decode("utf-7", "replace")))
print(ascii(str(b"\xff", "utf-8", "surrogateescape")), ascii(bytes("\udcff", "utf-8", "surrogateescape")))

# json, re, os.
print(json.dumps(s), json.dumps(HIGH + LOW), json.dumps(s, ensure_ascii=False) == '"\ud800"')
print(ascii(json.loads('"\\ud83d\\ude00"')), ascii(json.loads('"\\ud800"')), ascii(json.loads('"\\udc00\\ud800"')))
print(re.match("\ud800+", "\ud800\ud800x").group() == "\ud800\ud800", re.findall("[\ud800-\udbff]", "a\ud801x\udc00"))
print(re.sub("\udc80", "X", "a\udc80b"), re.escape("\ud800") == "\ud800", re.fullmatch(".", "\udfff") is not None)
print(ascii(os.fsdecode(b"a\xff\x80")), os.fsencode("a\udcff\udc80"), sys.getfilesystemencodeerrors())
show("fsencode", lambda: os.fsencode("\ud800"))

# Source code that is not UTF-8.
for source in [b"x = 1\nprint('b\xf6se')\n", b"# coding: foobar\nx = 1\n"]:
    try:
        compile(source, "f.py", "exec")
    except SyntaxError as e:
        print(e.msg, e.lineno)
ns = {}
exec(b"# -*- coding: latin-1 -*-\nu = '\xc7'\n", ns)
print(ascii(ns["u"]))

# The standard streams: stdout escapes U+DC80..U+DCFF to bytes and refuses
# other surrogates; stderr writes backslash escapes.
print(sys.stdout.errors, sys.stderr.errors)
sys.stdout.flush()
print("\udcc3\udca9 escaped")
try:
    print("bad \ud800 here")
except UnicodeEncodeError as e:
    print("print:", e)
print("done")
sys.stderr.write("err \ud800\n")
