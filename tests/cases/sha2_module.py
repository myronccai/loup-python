# _sha2 (src/ext/sha2.loup): SHA-224, SHA-256, SHA-384 and SHA-512 with
# CPython 3.15's interface and errors (random.py seeds str and bytes with
# _sha2.sha512).
import _sha2


def show(label, f, *args, **kwargs):
    try:
        print(label, "->", repr(f(*args, **kwargs)))
    except Exception as e:
        print(label, "!!", type(e).__name__, e)


print(sorted(n for n in dir(_sha2) if not n.startswith("__")))
block = bytes(range(256)) * 8
for name in ("sha224", "sha256", "sha384", "sha512"):
    f = getattr(_sha2, name)
    h = f()
    t = type(h)
    print(t.__name__, t.__module__, sorted(n for n in dir(t) if not n.startswith("__")))
    print(h.name, h.digest_size, h.block_size, h.hexdigest())
    h.update(b"abc")
    print(h.hexdigest())
    h2 = h.copy()
    h2.update(bytearray(b"def" * 100))
    print(h.hexdigest(), h2.hexdigest(), type(h2).__name__)
    print(f(b"a" * 1000).digest())
    for n in (55, 56, 63, 64, 65, 111, 112, 127, 128, 129, 1000):
        print(n, f(block[:n]).hexdigest())
    show("str", f, "abc")
    show("str update", h.update, "abc")
    show("int", f, 5)
    show("data and string", f, b"a", string=b"b")
    show("usedforsecurity", lambda: f(b"x", usedforsecurity=False).hexdigest())
    show("data=", lambda: f(data=b"abc").hexdigest())
    show("memoryview", lambda: f(memoryview(b"abc")).hexdigest())
    show("update(None)", h.update, None)
    show("update(obj=)", h.update, obj=b"x")
    show("two arguments", f, b"a", b"b")
    show("unknown keyword", f, foo=1)
    show("type()", t)
h = _sha2.sha512()
for i in range(300):
    h.update(bytes([i % 256]) * (i % 7))
print(h.hexdigest())
