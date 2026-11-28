# bytes and bytearray: literals, operators, methods, constructors, the
# codecs of str.encode and bytes.decode, int.to_bytes and from_bytes,
# binary files and io.BytesIO.
import io
import json
import os


def attempt(label, fn):
    try:
        print(label, "->", fn())
    except Exception as e:
        print(label, "->", type(e).__name__ + ":", e)


# Literals and repr.
print(b"plain", b'q"uote', b"it's", b'both\'"', rb"\d+\n", b"\x00\x7f\x80\xff", b"\t\n\r\\", b"\101\0", rb"\u00e9")
print(b"con" b"cat", repr(b""), str(b"x"), f"{b'f'}", f"{b'f'!r}", "%s|%r" % (b"a", b"b"), bytes, bytearray)
for code in ['b"é"', 'b"\\x4"', 'b"a" "b"']:
    try:
        compile(code, "<t>", "eval")
        print("compiled", code)
    except SyntaxError as e:
        print("SyntaxError:", e.msg)

# Sequence behaviour.
b = b"hello world"
print(len(b), b[0], b[-1], b[1:4], b[::-1], b[::3], list(b[:3]), b"o" in b, 111 in b, b"" in b, 300 in b"" if False else None)
print(b + b"!", b * 2, 3 * b"ab", b"" * 5, b"a" == b"a", b"a" != b"b", b"a" == "a", b"a" == bytearray(b"a"))
print(b"abc" < b"abd", b"ab" < b"abc", b"b" > b"abc", sorted([b"b", b"a", b"ab"]), max(b"az"), min(b"az"), sum(b"\x01\x02"))
print(hash(b"key") == hash(b"key"), {b"k": 1, "k": 2}, {b"a", b"a", bytes(b"a")}, b"ab".__len__(), b"ab".__getitem__(0), bool(b""), bool(b"\x00"))
print([x for x in b"abc"], list(reversed(b"abc")), tuple(bytearray(b"xy")), b"abc".__contains__(b"b"), dict.fromkeys(b"ab"))


def in_function(data):
    total = 0
    for byte in data:
        total += byte
    return total, data[1:], data.upper(), b"lit" + data


print(in_function(b"ab"), in_function(bytearray(b"cd")))

# Methods.
print(b"a,b,,c".split(b","), b"a,b,c".split(b",", 1), b"  a  b ".split(), b" a b ".split(None, 1), b" a b ".rsplit(None, 1), b"a  b".split(maxsplit=0), b"a,b,c".rsplit(b",", 1), b"x y z".rsplit(maxsplit=1))
print(b"  pad \t\n".strip(), b"xxhixx".strip(b"x"), b"  l".lstrip(), b"r  ".rstrip(), b"abc".lstrip(b"ab"), b"a\nb\r\nc\rd".splitlines(), b"a\nb\n".splitlines(True))
print(b"Hello".upper(), b"Hello".lower(), b"Hello".swapcase(), b"hello world".title(), b"hELLO".capitalize(), b"\xe9a".upper())
print(b"abc".isalpha(), b"a1".isalnum(), b"12".isdigit(), b" \t".isspace(), b"ab".islower(), b"AB".isupper(), b"Ab Cd".istitle(), b"\x80".isascii(), b"".isalpha())
print(b"hello".find(b"l"), b"hello".rfind(b"l"), b"hello".find(108), b"hello".index(b"e"), b"hello".rindex(b"l"), b"hello".count(b"l"), b"hello".count(108), b"hello".find(b"l", 3))
print(b"hello".startswith(b"he"), b"hello".endswith((b"x", b"lo")), b"hello".startswith(b"l", 2), b"hello".replace(b"l", b"L"), b"hello".replace(b"l", b"L", 1))
print(b"a=b=c".partition(b"="), b"a=b=c".rpartition(b"="), b"abc".partition(b"x"), b"pre-x".removeprefix(b"pre-"), b"x.py".removesuffix(b".py"))
print(b"ab".center(6, b"*"), b"ab".ljust(4), b"ab".rjust(4, b"0"), b"-7".zfill(4), b"a\tb".expandtabs(4), b", ".join([b"a", bytearray(b"b")]))
print(b"\x00\x0f\xff".hex(), b"\x01\x02\x03\x04".hex(":", 2), b"\x01\x02\x03".hex("-", -2), bytes.fromhex("de ad be ef"), bytearray.fromhex("00ff"))
table = bytes.maketrans(b"abc", b"xyz")
print(len(table), b"aabbcc".translate(table), b"abc".translate(None, b"b"), b"hello".translate(table, b"l"))

# bytearray.
ba = bytearray(b"abc")
ba.append(100)
ba.extend(b"ef")
ba.extend([103, 104])
ba[0] = 65
ba += b"!"
print(ba, len(ba), ba[1], ba[1:3], type(ba[1:3]).__name__, ba.upper(), type(ba.upper()).__name__, ba == b"Abcdefgh!", bytes(ba))
print(ba.pop(), ba.pop(0), ba, ba.split(b"d"))
ba.insert(1, 48)
ba.remove(ord("e"))
ba[1:3] = b"XYZ"
del ba[0]
del ba[-2:]
print(ba, ba.copy(), ba.count(b"Z"), ba.find(b"Y"))
ba.reverse()
print(ba)
ba.clear()
print(ba, len(ba))
ba2 = bytearray(b"xy")
ba2 *= 3
print(ba2, bytearray(3), bytearray(b"q") + b"r", b"q" + bytearray(b"r"))
ba3 = bytearray(b"0123456789")
ba3[::2] = b"abcde"
print(ba3)

# Constructors.
print(bytes(), bytes(3), bytes([65, 66, 255]), bytes(range(3)), bytes(b"copy"), bytes(bytearray(b"ba")), bytes("é€", "utf-8"), bytes("x", encoding="ascii"))
print(bytearray(), bytearray([1, 2]), bytearray("hé", "latin-1"), bytes(x for x in [1, 2]), bytes((3,)))


class WithBytes:
    def __bytes__(self):
        return b"custom"


class Sub(bytes):
    pass


print(bytes(WithBytes()), Sub(b"sub"), type(Sub(b"x")).__name__, Sub(b"ab") == b"ab", len(Sub(b"abc")), Sub(b"abc")[1], Sub(b"a b").split())

# str.encode and bytes.decode.
text = "héllo €"
print(text.encode(), text.encode("utf-8"), "abc".encode("ascii"), "é".encode("latin-1"), "é".encode("UTF8"), "x".encode("us-ascii"))
print("hi".encode("utf-16"), "hi".encode("utf-16-le"), "hi".encode("utf-16-be"), "😀".encode("utf-16-le"), "hi".encode("utf-32"), "a".encode("utf-8-sig"))
print(b"h\xc3\xa9llo".decode(), b"\xe9".decode("latin-1"), b"\xff\xfeh\x00".decode("utf-16"), b"\x00h".decode("utf-16-be"), b"\xef\xbb\xbfx".decode("utf-8-sig"), str(b"\xc3\xa9", "utf-8"))
print("😀".encode("utf-16").decode("utf-16"), "😀€".encode().decode(), "é".encode("utf-32").decode("utf-32"), b"\xf0\x9f\x98\x80".decode())
print(b"a\xffb".decode("utf-8", "replace"), b"a\xffb".decode("ascii", "ignore"), b"\xff".decode("utf-8", "backslashreplace"), b"\xe2\x82".decode(errors="replace"))
print("é€x".encode("ascii", "replace"), "é€x".encode("ascii", "ignore"), "é€".encode("ascii", "xmlcharrefreplace"), "é€😀".encode("latin-1", "backslashreplace"))
try:
    b"ab\xff".decode()
except UnicodeDecodeError as e:
    print(type(e).__name__, e.encoding, e.object, e.start, e.end, e.reason, isinstance(e, ValueError))
try:
    "aé€".encode("ascii")
except UnicodeEncodeError as e:
    print(type(e).__name__, e.encoding, e.object, e.start, e.end, e.reason)
print(UnicodeDecodeError("utf-8", b"\x80\x81", 0, 2, "boom"))

# int.to_bytes and int.from_bytes.
print((1024).to_bytes(2), (1024).to_bytes(2, "little"), (0).to_bytes(0), (-2).to_bytes(2, signed=True), (255).to_bytes(), (2 ** 64).to_bytes(9))
print(int.from_bytes(b"\x04\x00"), int.from_bytes(b"\x00\x04", "little"), int.from_bytes(b"\xff\xfe", signed=True), int.from_bytes([1, 0, 0]), int.from_bytes(bytes(9) + b"\x01", "little"))

# printf-style formatting of bytes.
print(b"%s and %b" % (b"one", bytearray(b"two")), b"%d|%5.2f|%x|%c|%c" % (42, 3.14159, 255, 65, b"z"), b"%r" % "é", b"%a" % b"x", b"%(k)s" % {b"k": b"v"}, b"%-4s|" % b"ab")

# Binary files and BytesIO.
path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bytes_ops.tmp")
with open(path, "wb") as f:
    print(type(f).__name__, f.write(bytes(range(256))), f.write(b"\nline\n"))
with open(path, "rb") as f:
    data = f.read()
print(type(data).__name__, len(data), data[:4], data[-6:], data == bytes(range(256)) + b"\nline\n")
with open(path, "ab") as f:
    f.write(bytearray(b"tail"))
with open(path, "rb") as f:
    print(type(f).__name__, f.read(2), f.readline()[-3:], [line[-4:] for line in f])
with open(path, "w", encoding="utf-8") as f:
    f.write("é€\n")
with open(path, "rb") as f:
    print(f.read())
os.remove(path)
stream = io.BytesIO(b"first\nsecond")
print(type(stream).__name__, stream.readline(), stream.read(), stream.getvalue())
out = io.BytesIO()
out.write(b"x")
out.write(bytearray(b"yz"))
print(out.getvalue())
print(json.loads(b'{"a": [1, "\xc3\xa9"]}'), json.loads("[1]".encode("utf-16")), json.loads(bytearray(b"true")))

# Errors.
attempt("bytes + str", lambda: b"a" + "b")
attempt("str + bytes", lambda: "a" + b"b")
attempt("bytes * str", lambda: b"a" * "b")
attempt("index range", lambda: b"a"[5])
attempt("bytearray index range", lambda: bytearray(b"a")[5])
attempt("bytes from str", lambda: bytes("x"))
attempt("encoding without str", lambda: bytes(b"x", "ascii"))
attempt("negative count", lambda: bytes(-1))
attempt("bytes item range", lambda: bytes([256]))
attempt("bytearray item range", lambda: bytearray([256]))
attempt("bytes from float", lambda: bytes(1.5))
attempt("bytes from str item", lambda: bytes(["a"]))
attempt("set item range", lambda: bytearray(b"a").__setitem__(0, 300))
attempt("slice assign int", lambda: bytearray(b"ab").__setitem__(slice(0, 1), 5))
attempt("append str", lambda: bytearray().append("a"))
attempt("extend str", lambda: bytearray().extend("ab"))
attempt("pop empty", lambda: bytearray().pop())
attempt("remove missing", lambda: bytearray(b"a").remove(98))
attempt("hash bytearray", lambda: hash(bytearray()))
attempt("bytearray key", lambda: {bytearray(): 1})
attempt("list key", lambda: {[]: 1})
attempt("tuple of list key", lambda: {([],): 1})
attempt("list in set", lambda: {[]})
attempt("in str", lambda: "a" in b"abc")
attempt("in range", lambda: 300 in b"abc")
attempt("find str", lambda: b"a".find("a"))
attempt("startswith str", lambda: b"a".startswith("a"))
attempt("replace str", lambda: b"a".replace("a", "b"))
attempt("join str", lambda: b"".join(["a"]))
attempt("center fill", lambda: b"a".center(3, "x"))
attempt("index missing", lambda: b"abc".index(b"z"))
attempt("fromhex bad", lambda: bytes.fromhex("0g"))
attempt("fromhex odd", lambda: bytes.fromhex("abc"))
attempt("decode bad", lambda: b"\xff".decode())
attempt("decode cut", lambda: b"\xe2\x82".decode())
attempt("decode continuation", lambda: b"\xe2(\xa1".decode())
attempt("decode ascii", lambda: b"a\x80".decode("ascii"))
attempt("decode utf-16 odd", lambda: b"a".decode("utf-16-le"))
attempt("encode ascii", lambda: "é".encode("ascii"))
attempt("encode run", lambda: "a€€b".encode("latin-1"))
attempt("unknown codec", lambda: b"x".decode("nope"))
attempt("unknown handler", lambda: b"\xff".decode("utf-8", "bogus"))
attempt("decode str", lambda: str("x", "utf-8"))
attempt("str decode", lambda: "x".decode())
attempt("to_bytes overflow", lambda: (256).to_bytes(1))
attempt("to_bytes negative", lambda: (-1).to_bytes(1))
attempt("to_bytes order", lambda: (1).to_bytes(1, "middle"))
attempt("format %s str", lambda: b"%s" % "x")
attempt("format extra", lambda: b"%s" % (b"a", b"b"))
attempt("write str to binary", lambda: io.BytesIO().write("x"))
attempt("write bytes to text", lambda: io.StringIO().write(b"x"))
attempt("ord bytes", lambda: ord(b"ab"))

# Subclasses, copies and the builtin methods seen through a subclass.
import copy


class B(bytes):
    def first(self):
        return self[0]


class BA(bytearray):
    pass


sb = B(b"hi there")
print(sb, type(sb).__name__, sb.first(), sb.upper(), type(sb.upper()).__name__, sb + b"!", sb.split(), B.fromhex("6869"), type(B.fromhex("6869")).__name__)
print({sb: 1}[b"hi there"], sb == b"hi there", repr(sb), hash(sb) == hash(b"hi there"))
sba = BA(b"xy")
sba.append(122)
sba[0] = 88
print(sba, repr(sba), type(sba).__name__, len(sba), sba.upper(), bytes(sba))
print(copy.copy(bytearray(b"c")), copy.deepcopy([b"d", bytearray(b"e")]), copy.copy(b"f"), copy.deepcopy(1j))


class S(str):
    pass


class D(dict):
    pass


print(S.upper("a"), S.maketrans("a", "b"), D.fromkeys("ab", 0), type(D.fromkeys("a")).__name__, hasattr(S, "nope"))
