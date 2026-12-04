# binascii (src/ext/binascii.loup): every function of CPython 3.15's
# binascii, with its alphabets, strict modes, padding, wrapping, separators
# and errors (stdlib_users checks the base64 and quopri modules on it).
import binascii
import warnings


def show(f, *args, **kwargs):
    name = getattr(f, "__name__", repr(f))
    try:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            result = f(*args, **kwargs)
        notes = [f"{w.category.__name__}: {w.message}" for w in caught]
        print(name, args, kwargs, "->", repr(result), *notes)
    except Exception as e:
        print(name, args, kwargs, "!!", type(e).__name__, e)


print(binascii.__name__, binascii.__doc__)
print(sorted(n for n in dir(binascii) if not n.startswith("_")))
print(binascii.Error.__mro__, binascii.Incomplete.__mro__)
print(binascii.Error.__module__, binascii.Incomplete.__module__)
for name in ("BASE64_ALPHABET", "URLSAFE_BASE64_ALPHABET", "CRYPT_ALPHABET", "BCRYPT_ALPHABET",
             "UU_ALPHABET", "BINHEX_ALPHABET", "BASE32_ALPHABET", "BASE32HEX_ALPHABET",
             "BASE85_ALPHABET", "ASCII85_ALPHABET", "Z85_ALPHABET"):
    print(name, getattr(binascii, name, None))

data = bytes(range(256))
samples = [b"", b"f", b"fo", b"foo", b"foob", b"fooba", b"foobar", b"\x00\xff\x10\x80", data[:57]]

print("-- base64")
for s in samples:
    enc = binascii.b2a_base64(s)
    print(enc, binascii.b2a_base64(s, newline=False), binascii.a2b_base64(enc) == s)
show(binascii.b2a_base64, data[:40], wrapcol=16)
show(binascii.b2a_base64, data[:40], wrapcol=4, newline=False)
show(binascii.b2a_base64, b"ab", padded=False)
show(binascii.b2a_base64, b"\xfb\xff\xfe", alphabet=binascii.URLSAFE_BASE64_ALPHABET)
show(binascii.a2b_base64, b"YWJj")
show(binascii.a2b_base64, "YWJj\n")
show(binascii.a2b_base64, b"YW Jj\n")
show(binascii.a2b_base64, b"YW=")
show(binascii.a2b_base64, b"YW")
show(binascii.a2b_base64, b"YWJjZ")
show(binascii.a2b_base64, b"YWJj=")
show(binascii.a2b_base64, b"YW==", padded=False)
show(binascii.a2b_base64, b"YW", padded=False)
show(binascii.a2b_base64, b"YW==", strict_mode=True)
show(binascii.a2b_base64, b"YW=", strict_mode=True)
show(binascii.a2b_base64, b"=YW==", strict_mode=True)
show(binascii.a2b_base64, b"YW==YW==", strict_mode=True)
show(binascii.a2b_base64, b"YW\nJj", strict_mode=True)
show(binascii.a2b_base64, b"YWJ=", strict_mode=True)
show(binascii.a2b_base64, b"YW\nJj", ignorechars=b"\n")
show(binascii.a2b_base64, b"YW Jj", ignorechars=b"\n")
show(binascii.a2b_base64, b"YW=", canonical=True)
show(binascii.a2b_base64, b"YR==", canonical=True)
show(binascii.a2b_base64, b"-_8=", alphabet=binascii.URLSAFE_BASE64_ALPHABET)
show(binascii.a2b_base64, "é")
show(binascii.a2b_base64, 5)
show(binascii.b2a_base64, "abc")
show(binascii.b2a_base64, b"abc", wrapcol=-1)
show(binascii.b2a_base64, b"abc", alphabet=b"x" * 63)
show(binascii.b2a_base64, bytearray(b"abc"))
print(binascii.b2a_base64(memoryview(b"abcdef")[1:4]))

print("-- base32")
for s in samples[:8]:
    enc = binascii.b2a_base32(s)
    print(enc, binascii.a2b_base32(enc) == s)
show(binascii.b2a_base32, b"abcd", padded=False)
show(binascii.b2a_base32, b"abcdef", wrapcol=8)
show(binascii.b2a_base32, b"abcde", alphabet=binascii.BASE32HEX_ALPHABET)
show(binascii.a2b_base32, b"MFRGG===")
show(binascii.a2b_base32, b"mfrgg===")
show(binascii.a2b_base32, b"MFRGG")
show(binascii.a2b_base32, b"MFRGG", padded=False)
show(binascii.a2b_base32, b"MFRG G===", ignorechars=b" ")
show(binascii.a2b_base32, b"MFRGG==")
show(binascii.a2b_base32, b"M1RGG===")
show(binascii.a2b_base32, b"MFRGH===", canonical=True)

print("-- base85, ascii85, z85")
for s in samples[:8]:
    b85 = binascii.b2a_base85(s)
    a85 = binascii.b2a_ascii85(s)
    print(b85, a85, binascii.a2b_base85(b85) == s, binascii.a2b_ascii85(a85) == s)
show(binascii.b2a_base85, b"abcd", pad=True)
show(binascii.b2a_base85, b"ab", padded=True)
show(binascii.b2a_ascii85, b"\0\0\0\0hello")
show(binascii.b2a_ascii85, b"\0\0\0\0", foldspaces=True)
show(binascii.b2a_ascii85, b"    ", foldspaces=True)
show(binascii.b2a_ascii85, b"hello", adobe=True)
show(binascii.b2a_ascii85, data[:30], wrapcol=10)
show(binascii.b2a_ascii85, data[:30], wrapcol=10, adobe=True)
show(binascii.a2b_ascii85, b"<~BOu!rDZ~>", adobe=True)
show(binascii.a2b_ascii85, b"BOu!rDZ~>", adobe=True)
show(binascii.a2b_ascii85, b"z")
show(binascii.a2b_ascii85, b"y", foldspaces=True)
show(binascii.a2b_ascii85, b"Bz")
show(binascii.a2b_ascii85, b"s8W-\"")
show(binascii.a2b_ascii85, b"BO u!", ignorechars=b" ")
show(binascii.a2b_base85, b"Xk~0{")
show(binascii.a2b_base85, b"|NsC0")
show(binascii.a2b_base85, b"Xk~0")
show(binascii.b2a_base85, b"hello", alphabet=binascii.Z85_ALPHABET)
show(binascii.a2b_base85, b"xK#0@zY", alphabet=binascii.Z85_ALPHABET)

print("-- uu")
for s in samples[:8]:
    enc = binascii.b2a_uu(s)
    print(enc, binascii.b2a_uu(s, backtick=True), binascii.a2b_uu(enc) == s)
show(binascii.b2a_uu, b"x" * 46)
show(binascii.a2b_uu, b"")
show(binascii.a2b_uu, b"\n")
show(binascii.a2b_uu, b"#86)C\n")
show(binascii.a2b_uu, b"$86)C\n")
show(binascii.a2b_uu, b"#86)CXX\n")
show(binascii.a2b_uu, b"#86)C  \n")

print("-- hex")
for s in samples:
    h = binascii.hexlify(s)
    print(h, binascii.b2a_hex(s), binascii.unhexlify(h) == s, binascii.a2b_hex(h.upper()) == s)
show(binascii.hexlify, b"\x01\x02\x03\x04\x05", "-")
show(binascii.hexlify, b"\x01\x02\x03\x04\x05", b":", 2)
show(binascii.hexlify, b"\x01\x02\x03\x04\x05", ":", -2)
show(binascii.hexlify, b"\x01\x02\x03", ":", 5)
show(binascii.hexlify, b"\x01\x02", "ab")
show(binascii.hexlify, b"\x01\x02", "é")
show(binascii.hexlify, b"\x01\x02", 3)
show(binascii.unhexlify, b"abc")
show(binascii.unhexlify, b"zz")
show(binascii.unhexlify, "abcd")
show(binascii.unhexlify, "éé")
show(binascii.a2b_hex, b"ab cd\n", ignorechars=b" \n")

print("-- quoted-printable")
show(binascii.b2a_qp, b"hello=world\tend \nline\r\n")
show(binascii.b2a_qp, b"tabs\tand spaces ", quotetabs=True)
show(binascii.b2a_qp, b"a_b c", header=True)
show(binascii.b2a_qp, b"x" * 80)
show(binascii.b2a_qp, b"caf\xc3\xa9\n.\nFrom here\n")
show(binascii.b2a_qp, b"line\rbreak\n", istext=False)
show(binascii.a2b_qp, b"hello=3Dworld=\nmore=41=4a=zz")
show(binascii.a2b_qp, b"a_b=5F", header=True)
show(binascii.a2b_qp, b"soft=\r\nbreak")

print("-- crc")
for s in samples:
    print(binascii.crc32(s), binascii.crc32(s, 12345), binascii.crc_hqx(s, 0), binascii.crc_hqx(s, 0xFFFF))
print(binascii.crc32(b"hello ", 0) == binascii.crc32(b"hello "), binascii.crc32(b"world", binascii.crc32(b"hello ")) == binascii.crc32(b"hello world"))
show(binascii.crc32, b"a", -1)
show(binascii.crc32, b"a", 2**40)
show(binascii.crc32, b"a", 1.5)
show(binascii.crc32, "a")
show(binascii.crc32)
show(binascii.crc_hqx, b"a")
show(binascii.crc_hqx, b"abc", 2**20)
