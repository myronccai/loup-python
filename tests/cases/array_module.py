# array (lib/array.py): every typecode with CPython's conversions and
# errors, the sequence and slice operations, bytes, files, unicode, the
# buffer (a live view), pickling with the reconstructor, iterators, and the
# memoryview formats 'w', 'Zf' and 'Zd'.
import array
import copy
import io
import pickle
import sys
import warnings

warnings.simplefilter("ignore", DeprecationWarning)
print(array.typecodes, array.ArrayType is array.array)

for tc in array.typecodes:
    a = array.array(tc)
    print(tc, a.itemsize, repr(a))
    for v in (0, -1, 2**7, 2**8, -2**7 - 1, 2**15, 2**16, -2**15 - 1, 2**31, 2**32, -2**31 - 1, 2**63, 2**64,
              -2**63 - 1, 1.5, "a", "ab", None, 1 + 2j, True, 1e300):
        try:
            a.append(v)
            r = repr(a[-1])
        except Exception as e:
            r = f"{type(e).__name__}: {e}"
        print("  ", repr(v)[:12], r)
    # A failed 'e' append leaves an item of uninitialized memory in CPython.
    print("  ", len(a), "" if tc == "e" else a.tobytes().hex()[:48])

a = array.array("i", range(10))
print(a, a[2], a[-1], a[2:5], a[::3], a[::-2], a[5:2])
a[1:3] = array.array("i", [100, 200, 300])
print(a)
a[::2] = array.array("i", [7] * 6)
print(a)
del a[::3]
print(a)
del a[1:3]
print(a)
for bad in (lambda: a.__setitem__(slice(None, None, 2), array.array("i", [1])),
            lambda: a.__setitem__(slice(0, 2), [1, 2]),
            lambda: a.__setitem__(slice(0, 2), array.array("h", [1])),
            lambda: a["x"], lambda: a[100], lambda: a.__setitem__(100, 1),
            lambda: a + [1], lambda: a + array.array("d"), lambda: a * "x",
            lambda: a.pop(100), lambda: array.array("i").pop(), lambda: a.index(-999),
            lambda: a.remove(-999), lambda: a.fromlist((1,)), lambda: a.frombytes(b"abc"),
            lambda: a.tounicode(), lambda: a.fromunicode("x"), lambda: array.array("x"),
            lambda: array.array("i", "abc"), lambda: array.array("i", array.array("w", "ab")),
            lambda: array.array(), lambda: array.array("i", [], 1), lambda: array.array("i", x=1),
            lambda: a.extend(array.array("h")), lambda: a.fromfile(io.BytesIO(b"\0" * 6), 2),
            lambda: setattr(a, "color", 1), lambda: setattr(a, "typecode", "b"), lambda: array.array("e", [1e10])):
    try:
        bad()
        print("no error")
    except Exception as e:
        print(type(e).__name__, e)
print(a)

b = array.array("h", [5, 1, 4])
b.append(9)
b.insert(0, -3)
b.insert(-1, 8)
b.insert(100, 2)
b.extend([6, 6])
b.extend(array.array("h", [7]))
b.fromlist([0])
b += array.array("h", [1])
print(b, b.count(6), b.index(6), b.index(6, 8), 6 in b, 99 in b, b.pop(), b.pop(0))
b.remove(6)
b.reverse()
print(b, len(b), b.tolist(), list(reversed(b)))
c = b * 2
c *= 2
print(len(c), 3 * array.array("b", [1]), b == b[:], b < b + array.array("h", [0]), b != c, b > array.array("h", [9]))
print(array.array("i", [1, 2]) == array.array("d", [1.0, 2.0]), array.array("d", [float("nan")]) == array.array("d", [float("nan")]))
b.byteswap()
print(b.tobytes().hex())
b.byteswap()
z = array.array("Zf", [1 + 2j, 3])
z.byteswap()
print(z.tobytes().hex())
b.clear()
print(b, b.buffer_info()[1])

u = array.array("w", "héllo €")
print(u, u.tounicode(), u[1], u.tobytes()[:8].hex())
u.fromunicode("!")
print(repr(u), u.itemsize, array.array("u", "ab"))
try:
    array.array("w", b"\xff\xff\xff\xff")[0]
except ValueError as e:
    print("ValueError", e)

f = io.BytesIO()
d = array.array("d", [1.5, -2.25, 1e100])
d.tofile(f)
f.seek(0)
d2 = array.array("d")
d2.fromfile(f, 3)
print(d2, d2 == d, array.array("d", d.tobytes()), array.array("d", bytearray(d.tobytes())))
try:
    d2.fromfile(io.BytesIO(b"\0" * 8), 2)
except EOFError as e:
    print("EOFError", e, d2)
print(array.array("e", [1.0, 65504, 0.1]), array.array("f", [0.1, 1e39]), array.array("Zd", [1j, 2]))

g = array.array("i", [1, 2, 3])
m = memoryview(g)
print(m.format, m.itemsize, m.nbytes, m.tolist(), m[1], bytes(m).hex())
m[1] = 50
print(g, bytearray(g), bytes(array.array("B", [1, 2])))
buf = io.BytesIO(bytes(array.array("i", [9, 8, 7])))
print(buf.readinto(g), g)
mz = memoryview(array.array("Zf", [1 + 2j]))
mw = memoryview(array.array("w", "ab"))
print(mz.format, mz.itemsize, mz.tolist(), mw.format, mw.itemsize, mw.tobytes()[:4])
try:
    mw[0]
except NotImplementedError as e:
    print("NotImplementedError", e)

for proto in range(pickle.HIGHEST_PROTOCOL + 1):
    for x in (array.array("i", [1, -2]), array.array("w", "xy"), array.array("Zd", [1j]), array.array("B")):
        y = pickle.loads(pickle.dumps(x, proto))
        assert y == x and y.typecode == x.typecode, (x, y, proto)
print(array.array("i", [1]).__reduce_ex__(2), array.array("i", [1]).__reduce_ex__(3))
print(array._array_reconstructor(array.array, "h", 13, b"\x00\x00\x00\x00\x00\x00\x00\x07"))
print(array._array_reconstructor(array.array, "d", 15, b"?\xf0\x00\x00"))
for args in ((list, "i", 1, b""), (array.array, "x", 1, b""), (array.array, "i", 99, b""),
             (array.array, "i", 8, "s"), (array.array, "i", 9, b"abc")):
    try:
        array._array_reconstructor(*args)
    except Exception as e:
        print(type(e).__name__, e)


class Sub(array.array):
    pass


s = Sub("i", [1, 2])
s.color = "red"
t = pickle.loads(pickle.dumps(s, 4))
print(type(t).__name__, t, t.color, repr(s), type(s[:1]).__name__, type(copy.copy(s)).__name__)
it = iter(array.array("b", [1, 2, 3]))
next(it)
print(type(it).__name__, list(pickle.loads(pickle.dumps(it))), it.__reduce__()[2])
it.__setstate__(0)
print(list(it), list(it))
print(array.array[int], isinstance(array.array("b"), __import__("collections.abc").abc.MutableSequence))
print(copy.deepcopy(array.array("q", [2**62])), sys.getsizeof(array.array("b", [1])) > 0)
