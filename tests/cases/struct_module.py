# CPython's struct over loup-python's _struct (lib/_struct.py): the native and
# standard tables, sizes and alignment, every code (the complex codes of 3.15
# included), float rounding and NaNs, buffers, offsets, Struct, iter_unpack
# and the C module's error messages.
import struct
import math


def attempt(label, fn):
    try:
        print(label, "->", repr(fn()))
    except Exception as e:
        print(label, "->", type(e).__name__, e)


for fmt in ["i", "@i", "=i", "<i", ">i", "!i", "bhilq", "@bhilq", "=bhilq", "cbxhxxi", "3s2xp", "0s", "10p",
            "?", "e", "f", "d", "F", "D", "Zf", "Zd", "@cF", "@cD", "n N P", "  2i  3h ", "", "x", "5x", "@bq", "<bq"]:
    attempt("calcsize " + repr(fmt), lambda: struct.calcsize(fmt))

for fmt, values in [
    ("<bBhHiIlLqQ", (-1, 255, -2, 65535, -3, 4294967295, -4, 4294967295, -5, 2**64 - 1)),
    (">bBhHiIlLqQ", (-1, 255, -2, 65535, -3, 4294967295, -4, 4294967295, -5, 2**64 - 1)),
    ("@bBhHiIlLqQnNP", (-1, 255, -2, 65535, -3, 4294967295, -4, 2**64 - 1, -5, 2**64 - 1, -6, 7, 8)),
    ("<?c3s3p", (True, b"z", b"abcdef", b"abcdef")),
    ("<5s5p0p", (b"ab", b"ab", b"xyz")),
    ("<efd", (1.5, 0.1, -2.25)),
    (">efd", (65504.0, 3.4e38, 1e308)),
    ("<eee", (6e-8, 5.96e-8, 1e-10)),
    ("<FD", (1 + 2j, -0.5 + 1e300j)),
    ("<ZfZd", (3j, 4.5)),
    ("i?", (7, [])),
    ("<4e", (0.0, -0.0, float("inf"), float("-inf"))),
    ("<2f", (float("inf"), -0.0)),
    ("<h", (True,)),
]:
    attempt("pack " + fmt, lambda: struct.pack(fmt, *values))
    try:
        data = struct.pack(fmt, *values)
        attempt("unpack " + fmt, lambda: struct.unpack(fmt, data))
    except Exception:
        pass

print(struct.unpack("<e", struct.pack("<e", float("nan")))[0], struct.pack("<e", float("nan")), struct.pack(">d", float("nan")))
print(struct.pack("<f", float("nan")), struct.pack("<d", -float("nan")))
print(struct.unpack("<f", b"\x01\x00\x80\x7f"), struct.pack("<d", struct.unpack("<f", b"\x01\x00\x80\x7f")[0]).hex())
print(struct.pack("<f", struct.unpack("<f", b"\x01\x00\x80\x7f")[0]).hex())
print(struct.unpack("<e", b"\x01\x7c")[0], struct.pack("<e", struct.unpack("<e", b"\x01\x7c")[0]).hex())
for x in [1.0, 0.5, 1e-5, 6.1e-5, 65519.0, 65520.0, 2049.0, 2051.0, 1.0009765625, 1.00048828125, 1.00146484375]:
    attempt("e " + repr(x), lambda: struct.unpack("<e", struct.pack("<e", x))[0])
for x in [1e-45, 1.4e-45, 3.4028235e38, 3.4028236e38, 1e-40, 0.1, 1 / 3]:
    attempt("f " + repr(x), lambda: struct.unpack("<f", struct.pack("<f", x))[0])
print(struct.unpack("<d", struct.pack("<d", 5e-324)), struct.unpack(">d", struct.pack(">d", math.pi)))

# Errors.
attempt("range b", lambda: struct.pack("b", 128))
attempt("range B", lambda: struct.pack("B", -1))
attempt("range h", lambda: struct.pack("<h", 40000))
attempt("range H", lambda: struct.pack(">H", -1))
attempt("range i", lambda: struct.pack("i", 2**31))
attempt("range <i", lambda: struct.pack("<i", 2**31))
attempt("range I", lambda: struct.pack("I", -1))
attempt("range l", lambda: struct.pack("l", 2**63))
attempt("range <l", lambda: struct.pack("<l", 2**31))
attempt("range L", lambda: struct.pack("L", -1))
attempt("range <L", lambda: struct.pack("<L", 2**32))
attempt("range q", lambda: struct.pack("q", 2**63))
attempt("range Q", lambda: struct.pack(">Q", -1))
attempt("range n", lambda: struct.pack("n", 2**63))
attempt("range N", lambda: struct.pack("N", -1))
attempt("range P", lambda: struct.pack("P", 2**64))
attempt("P negative", lambda: struct.pack("P", -1))
attempt("not int", lambda: struct.pack("i", 1.5))
attempt("not int str", lambda: struct.pack("i", "1"))
attempt("not float", lambda: struct.pack("d", "1"))
attempt("not complex", lambda: struct.pack("D", "1"))
attempt("float overflow", lambda: struct.pack("<f", 1e39))
attempt("float overflow int", lambda: struct.pack("<f", 10**39))
attempt("half overflow", lambda: struct.pack("<e", 65520.0))
attempt("half overflow int", lambda: struct.pack("<e", 70000))
attempt("char", lambda: struct.pack("c", b"ab"))
attempt("char str", lambda: struct.pack("c", "a"))
attempt("s str", lambda: struct.pack("3s", "abc"))
attempt("p str", lambda: struct.pack("3p", "abc"))
attempt("count", lambda: struct.pack("2i", 1))
attempt("count into", lambda: struct.pack_into("2i", bytearray(8), 0, 1))
attempt("bad char", lambda: struct.calcsize("y"))
attempt("Z alone", lambda: struct.calcsize("Z"))
attempt("Zx", lambda: struct.calcsize("Zx"))
attempt("repeat", lambda: struct.calcsize("12"))
attempt("repeat space", lambda: struct.calcsize("1 2i"))
attempt("n std", lambda: struct.calcsize("<n"))
attempt("non-ascii", lambda: struct.calcsize("é"))
attempt("null", lambda: struct.calcsize("i\0"))
attempt("too long", lambda: struct.calcsize("9223372036854775807q"))
attempt("big repeat", lambda: struct.calcsize("99999999999999999999i"))
attempt("format type", lambda: struct.calcsize(5))
attempt("bytes format", lambda: struct.calcsize(b"<hh"))
attempt("unpack size", lambda: struct.unpack("i", b"abc"))
attempt("unpack str", lambda: struct.unpack("i", "abcd"))
attempt("unpack memoryview", lambda: struct.unpack("<i", memoryview(b"\x01\x00\x00\x00")))
attempt("unpack bytearray", lambda: struct.unpack("<2h", bytearray(b"\x01\x00\x02\x00")))
attempt("unpack_from", lambda: struct.unpack_from("<h", b"\x00\x01\x02\x03", 1))
attempt("unpack_from neg", lambda: struct.unpack_from("<h", b"\x00\x01\x02\x03", -2))
attempt("unpack_from kw", lambda: struct.unpack_from("<h", buffer=b"\x00\x01\x02\x03", offset=2))
attempt("unpack_from short", lambda: struct.unpack_from("<i", b"\x00\x01\x02", 0))
attempt("unpack_from off", lambda: struct.unpack_from("<h", b"\x00\x01\x02\x03", 3))
attempt("unpack_from neg small", lambda: struct.unpack_from("<i", b"\x00\x01", -1))
attempt("unpack_from neg range", lambda: struct.unpack_from("<h", b"\x00\x01", -5))
buf = bytearray(b"\xff" * 10)
struct.pack_into("<hi", buf, 2, 1, 2)
print(buf)
struct.pack_into("<h", buf, -2, 7)
print(buf)
attempt("pack_into bytes", lambda: struct.pack_into("<h", b"xx", 0, 1))
attempt("pack_into short", lambda: struct.pack_into("<i", bytearray(3), 0, 1))
attempt("pack_into neg", lambda: struct.pack_into("<i", bytearray(3), -2, 1))
attempt("pack_into neg range", lambda: struct.pack_into("<h", bytearray(3), -5, 1))
attempt("pack_into float offset", lambda: struct.pack_into("<h", bytearray(3), 1.0, 1))
view = memoryview(bytearray(4))
struct.pack_into(">H", view, 1, 0x1234)
print(view.tobytes())
print(list(struct.iter_unpack("<h", b"\x01\x00\x02\x00\x03\x00")))
it = struct.iter_unpack("<h", b"\x01\x00\x02\x00")
print(it.__length_hint__(), next(it), it.__length_hint__(), type(it).__name__)
attempt("iter zero", lambda: struct.iter_unpack("", b""))
attempt("iter multiple", lambda: struct.iter_unpack("<h", b"\x01\x00\x02"))
attempt("iter new", lambda: type(it)())

s = struct.Struct("<ih")
print(s, repr(s), s.format, s.size, s.pack(1, 2), s.unpack(b"\x01\x00\x00\x00\x02\x00"))
print(struct.Struct(b">q").format, struct.Struct(format="h").size)
attempt("Struct type", lambda: struct.Struct(5))
attempt("Struct none", lambda: struct.Struct())
attempt("Struct two", lambda: struct.Struct("i", "h"))
attempt("Struct format set", lambda: setattr(s, "format", "i"))


class Sub(struct.Struct):
    pass


print(repr(Sub("<i")), isinstance(Sub("<i"), struct.Struct))


class Index:
    def __index__(self):
        return 5


class Float:
    def __float__(self):
        return 2.5


class Complex:
    def __complex__(self):
        return 1 + 1j


print(struct.pack("<b", Index()), struct.pack("<d", Float()), struct.pack("<d", Index()), struct.pack("<F", Complex()), struct.pack("<D", 2))
print(struct.error, struct.error.__module__, struct.error.__qualname__, issubclass(struct.error, Exception))
print(struct.__doc__.splitlines()[0], struct.pack.__doc__.splitlines()[0])
struct._clearcache()
print(sorted(n for n in dir(struct) if not n.startswith("__")))
