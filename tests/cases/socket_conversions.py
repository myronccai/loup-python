# _socket's address conversions and constants, which need no network (the
# embedded _socket: CPython's socket.py is only in the library on disk).
import _socket as socket


def attempt(label, fn):
    try:
        print(label, "->", repr(fn()))
    except Exception as e:
        print(label, "->", type(e).__name__, e)


print(socket.AF_INET, socket.SOCK_STREAM, socket.AF_INET6, socket.SOCK_DGRAM, socket.has_ipv6)
print(socket.htons(1), socket.htonl(1), socket.ntohs(256), socket.ntohl(16777216))
attempt("htons big", lambda: socket.htons(70000))
attempt("htons neg", lambda: socket.htons(-1))
attempt("htonl big", lambda: socket.htonl(2 ** 32))
for text in ["1", "1.2", "1.2.3", "0x7f.1", "0177.0.0.1", "1.2.3.4.5", "256.1.1.1", "1.0x100.1", "4294967295",
             " 1.2.3.4", "1.2.3.4 ", "x"]:
    attempt("aton " + repr(text), lambda: socket.inet_aton(text))
attempt("ntoa", lambda: socket.inet_ntoa(b"\x7f\x00\x00\x01"))
attempt("ntoa short", lambda: socket.inet_ntoa(b"abc"))
attempt("ntoa str", lambda: socket.inet_ntoa("abcd"))
for text in ["::", "::1", "::ffff:1.2.3.4", "::1.2.3.4", "1:0:0:2:0:0:0:3", "1::2:0:0:3", "fe80::1:2", "2001:db8::",
             "0:0:1::", "::ffff:0:1.2.3.4", "1:2:3:4:5:6:7:8", "1:0:2:0:3:0:4:0", "ABCD::EF"]:
    packed = socket.inet_pton(socket.AF_INET6, text)
    print(text, "->", socket.inet_ntop(socket.AF_INET6, packed), len(packed))
for text in ["1::2::3", "12345::", "::1.2.3", ":1::", "1:2:3:4:5:6:7:8:9"]:
    attempt("pton6 " + text, lambda: socket.inet_pton(socket.AF_INET6, text))
attempt("pton4", lambda: socket.inet_pton(socket.AF_INET, "01.2.3.4"))
attempt("pton4 bad", lambda: socket.inet_pton(socket.AF_INET, "1.2.3.256"))
attempt("pton family", lambda: socket.inet_pton(99, "x"))
attempt("ntop length", lambda: socket.inet_ntop(socket.AF_INET, b"123"))
attempt("ntop family", lambda: socket.inet_ntop(99, b"1234"))
print(socket.CMSG_LEN(0), socket.CMSG_LEN(5), socket.CMSG_SPACE(0), socket.CMSG_SPACE(5))
print(socket.getdefaulttimeout())
attempt("default timeout", lambda: socket.setdefaulttimeout(-2))
print(socket.error is OSError, socket.timeout is TimeoutError, issubclass(socket.gaierror, OSError),
      socket.herror.__module__, socket.gaierror.__name__)
