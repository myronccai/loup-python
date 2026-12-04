# The marshal module: dumps and loads of every type it writes, in each
# format version, the shared references of version 3 and later, sets in
# their sorted order, slices and frozendicts, dump and load with files,
# and the errors of reading bad data. The dumps are made inside functions
# from literals, where CPython's reference counts (which decide which
# objects it flags as shared) are the ones loup-python's marshal assumes.
import io
import marshal


def attempt(label, fn, *args, **kwargs):
    try:
        print(label, "->", repr(fn(*args, **kwargs)))
    except Exception as e:
        print(label, "->", type(e).__name__ + ":", e)


def roundtrip(value, version=marshal.version):
    data = marshal.dumps(value, version)
    back = marshal.loads(data)
    return type(back).__name__, back == value or repr(back) == repr(value)


def scalars():
    d = marshal.dumps
    print(marshal.version)
    print(d(None), d(True), d(False), d(...), d(StopIteration))
    print(d(0), d(1), d(-1), d(-5), d(256), d(1000), d(-1001))
    # Numbers that expressions make are shared only inside a container;
    # version 2 has no sharing.
    for value in (-1000, 2**31, -2**31, 2**40, -(2**40), 10**30, -1.5, -0.0, 1+2j, -2j):
        print(repr(value), d(value, 2))
    print(d(-(2**41)), d(-2**31 + 1), d(-7.5), d(5+6j))
    print(d([2**31, -2**31 - 1, 10**20, -(10**20)]))
    print(d(1.5), d(0.0), d(float("inf")), d(float("-inf")), d([float("nan")]))
    print(d([1.5, -1.5, -0.0, 1e300]))
    print(d(2j), d([2j, 1+2j, 1.5-0.5j]))
    print(d("abc"), d("a b"), d(""), d("a_1"), d(" "), d("é"), d("€"), d("x" * 300))
    print(d("é€ unicode text"), d("ab" * 200))
    print(d(b""), d(b"ab\x00"), d(bytearray(b"xy")), d(memoryview(b"mv")))


def containers():
    d = marshal.dumps
    print(d(()), d((11,)), d((1, "a", None)), d([]), d([1, [2, [3]]]), d({}))
    print(d({"a": 1, "b": [2]}), d({1: 2}))
    print(d({3, 1, 2}), d(frozenset({"b", "a", "c"})), d(set()), d(frozenset()))
    print(d({("a", 1), ("a", 0), "a", 1.5}))
    print(d(slice(1, 2, 3)), d(slice(None, "a")), d(frozendict({1: 2, "k": [3]})))
    print(d([(1, 2), (1, 2)]), d([(1, 2.5), (1, 2.5, None)]))
    print(d(((21, 22), (23, (24, 25)), (21, 22))), d([((26, 27), 28), ((26, 27), 29)]))
    x = [1000]
    print(d(x), d([x, x]), d({"k": x, "j": x}))
    s = "shared text"
    print(d([s, s]), d([s, "shared text"]))
    print(d([1.5, 1.5, 1, 1, "z", "z", b"q", b"q"]))
    print(d([1, 1.0, True, 0, 0.0, -0.0, False]))
    lst = []
    lst.append(lst)
    print(d(lst))
    t = ([],)
    t[0].append(t)
    print(d(t))
    dd = {}
    dd["me"] = dd
    print(d(dd))


def versions():
    d = marshal.dumps
    for version in range(7):
        print(version, d("abc", version), d("é", version), d(1.25, version), d(3-4j, version))
        print(version, d((31, 32), version), d([(1, 2), (1, 2)], version))
    for version in range(7):
        attempt(f"slice v{version}", d, slice(1, 2), version)
        attempt(f"frozendict v{version}", d, frozendict({1: 2}), version)
    print(d(1.5, -1), d(1.5, True), d([(1,), (1,)], 100))
    attempt("version str", d, 1, "6")
    attempt("version float", d, 1, 6.0)
    attempt("version huge", d, 1, 2**40)
    print(marshal.dumps(1, allow_code=False))


def round_trips():
    values = [0, -1, 2**31, -2**31 - 1, 2**100, -(2**200), 7 * 2**15, 1.5, -0.0, 1e-310,
              float("inf"), 3+4j, "", "abc", "é€😀", "x" * 300, "é" * 300, b"", b"\x00\xff",
              (), (1,), (1, (2, (3,))), [], [1, [2, [3]]], {}, {1: {2: {3: 4}}}, set(), {1, 2},
              frozenset(), frozenset({(1, 2)}), None, True, False, ..., StopIteration,
              slice(1, 2), frozendict({"a": [1]}), [1.5, 1.5, "s", "s", (1, 2), (1, 2)]]
    for value in values:
        results = set()
        for version in range(7):
            try:
                results.add(roundtrip(value, version))
            except ValueError as e:
                results.add(("ValueError", str(e)))
        print(repr(value)[:40], sorted(results, key=repr))
    nan = marshal.loads(marshal.dumps(float("nan")))
    print(nan != nan, type(nan).__name__)
    back = marshal.loads(marshal.dumps(bytearray(b"ab")))
    print(type(back).__name__, back)
    big = list(range(-300, 300)) + [str(i) for i in range(300)]
    print(marshal.loads(marshal.dumps(big)) == big)


def identity():
    lst = []
    lst.append(lst)
    back = marshal.loads(marshal.dumps(lst))
    print(back[0] is back, len(back))
    t = ([],)
    t[0].append(t)
    back = marshal.loads(marshal.dumps(t))
    print(type(back).__name__, back[0][0] is back)
    dd = {}
    dd["me"] = dd
    back = marshal.loads(marshal.dumps(dd))
    print(back["me"] is back)
    inner = [1]
    back = marshal.loads(marshal.dumps([inner, inner, {"x": inner}]))
    print(back[0] is back[1], back[2]["x"] is back[0])
    back = marshal.loads(marshal.dumps([inner, inner], 2))
    print(back[0] is back[1], back[0] == back[1])
    # A dict value that refers to the tuple holding the dict.
    back = marshal.loads(b"\xa9\x01{\xda\x01kr\x00\x00\x00\x000")
    print(back[0]["k"] is back)
    back = marshal.loads(b"\xa9\x01[\x01\x00\x00\x00r\x00\x00\x00\x00")
    print(back[0][0] is back)


def bad_data():
    ld = marshal.loads
    attempt("empty", ld, b"")
    attempt("str arg", ld, "N")
    attempt("int arg", ld, 3)
    attempt("bytearray", ld, bytearray(b"\xe9\x05\x00\x00\x00"))
    attempt("memoryview", ld, memoryview(b"N"))
    attempt("trailing", ld, b"Nxyz")
    attempt("unknown", ld, b"\x01")
    attempt("short int", ld, b"i\x01\x00")
    attempt("short small tuple", ld, b")")
    attempt("short str", ld, b"z\x05ab")
    attempt("short list", ld, b"[\x02\x00\x00\x00N")
    attempt("short float", ld, b"g\x00\x00")
    attempt("text float", ld, b"f\x041.25")
    attempt("text float space", ld, b"f\x03 12")
    attempt("text float junk", ld, b"f\x02zz")
    attempt("text complex", ld, b"x\x011\x03-.5")
    attempt("null", ld, b"0")
    attempt("null in list", ld, b"[\x01\x00\x00\x000")
    attempt("null in tuple", ld, b")\x010")
    attempt("null in set", ld, b"<\x01\x00\x00\x000")
    attempt("null dict value", ld, b"{NN" + b"i\x01\x00\x00\x000" + b"N0")
    attempt("null dict key", ld, b"{0")
    attempt("null slice", ld, b":N0N")
    attempt("bad ref", ld, b"r\x00\x00\x00\x00")
    attempt("negative ref", ld, b"[\x01\x00\x00\x00r\xff\xff\xff\xff")
    attempt("ref to frozenset", ld, b"\xbe\x01\x00\x00\x00r\x00\x00\x00\x00")
    attempt("ref to slice", ld, b"\xbaNr\x00\x00\x00\x00N")
    attempt("ref to frozendict", ld, b"\xfdNr\x00\x00\x00\x000")
    attempt("dict as own key", ld, b"\xfbr\x00\x00\x00\x00N0")
    attempt("set in itself", ld, b"\xbc\x01\x00\x00\x00r\x00\x00\x00\x00")
    attempt("slice in list in slice", ld, b"\xbaN[\x01\x00\x00\x00r\x00\x00\x00\x00N")
    attempt("negative size", ld, b"(\xff\xff\xff\xff")
    attempt("negative list size", ld, b"[\xff\xff\xff\xff")
    attempt("negative str size", ld, b"u\xff\xff\xff\xff")
    attempt("negative bytes size", ld, b"s\xff\xff\xff\xff")
    attempt("negative set size", ld, b"<\xff\xff\xff\xff")
    attempt("long", ld, b"l\x02\x00\x00\x00\x01\x00\x01\x00")
    attempt("long zero size", ld, b"l\x00\x00\x00\x00")
    attempt("unnormalized long", ld, b"l\x02\x00\x00\x00\x01\x00\x00\x00")
    attempt("long bad digit", ld, b"l\x01\x00\x00\x00\x00\x80")
    attempt("long short", ld, b"l\x02\x00\x00\x00\x01\x00")
    attempt("int64", ld, b"I\x00\x00\x00\x00\x01\x00\x00\x00")
    attempt("ascii", ld, b"a\x03\x00\x00\x00abc")
    attempt("interned", ld, b"t\x02\x00\x00\x00\xc3\xa9")
    attempt("flagged none", ld, b"\xce")
    attempt("code disallowed", ld, b"c", allow_code=False)
    attempt("deep", ld, b"[\x01\x00\x00\x00" * 2001 + b"N")
    print(len(ld(b"[\x01\x00\x00\x00" * 1999 + b"N")))
    attempt("deep dict", ld, b"{N" * 3000 + b"N" + b"0" * 3000)


def writing_errors():
    d = marshal.dumps

    class Sub(int):
        pass

    class Text(str):
        pass

    class Blob(bytes):
        pass

    def func():
        return None

    attempt("int subclass", d, Sub(3))
    attempt("str subclass", d, Text("a"))
    attempt("bytes subclass", d, Blob(b"ab"))
    attempt("object", d, object())
    attempt("nested object", d, [1, {"a": object()}])
    attempt("code", d, func.__code__, allow_code=False)
    attempt("code in list", d, [func.__code__], allow_code=False)
    attempt("set with object", d, {1, object()})
    fset = frozenset([int])
    for arg in ((fset,), [fset], fset, {fset: "x"}, {"x": fset}):
        attempt("fset", d, (arg, memoryview(b"")))
    head = last = []
    for i in range(1998):
        last.append([0])
        last = last[-1]
    print(len(d(head)))
    last.append([0])
    attempt("too deep", d, head)
    deep = {}
    node = deep
    for i in range(1999):
        node["k"] = {}
        node = node["k"]
    attempt("deep empty dict", d, deep)


def files():
    f = io.BytesIO()
    print(marshal.dump([1, "two", 3.0], f), marshal.dump("abc", f, 2), marshal.dump(None, f))
    f.write(b"tail")
    f.seek(0)
    print(marshal.load(f), marshal.load(f), marshal.load(f), f.read())
    f = io.BytesIO(marshal.dumps((1, 2)) + b"rest")
    print(marshal.load(f), f.tell())
    attempt("load empty", marshal.load, io.BytesIO(b""))
    attempt("load short", marshal.load, io.BytesIO(b"i\x01"))
    attempt("load short list", marshal.load, io.BytesIO(b"[\x02\x00\x00\x00N"))
    attempt("load text file", marshal.load, io.StringIO("N"))

    class Reads:
        def __init__(self, data, extra):
            self.inner = io.BytesIO(data)
            self.extra = extra
            self.sizes = []

        def read(self, n=-1):
            return self.inner.read(n)

        def readinto(self, buf):
            self.sizes.append(len(buf))
            got = self.inner.readinto(buf)
            if got > 4:
                got += self.extra
            return got

    reader = Reads(marshal.dumps([1, "abcdef", 2.5, (None,)]), 0)
    print(marshal.load(reader), reader.sizes)
    for value in (1.0, 1j, b"0123456789", "0123456789"):
        attempt("too much", marshal.load, Reads(marshal.dumps(value), 10))

    class Writer:
        def write(self, data):
            print("write", data)
            return "done"

    print(marshal.dump((1, "x"), Writer()))


scalars()
containers()
versions()
round_trips()
identity()
bad_data()
writing_errors()
files()
