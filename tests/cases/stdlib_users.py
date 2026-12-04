# lanes: native
# (Under `loup run` CPython's library is not on the path: these modules come
# from it.)
# CPython 3.15's modules over the small C modules: statistics (over the
# _statistics extension module, src/ext/statisticsmod.loup), tempfile (over
# random), pickle of random.Random, and base64 and quopri (over binascii).
import binascii
import os
import pickle
import random
import statistics as st
import tempfile
from decimal import Decimal
from fractions import Fraction

data = [2.5, 3.25, 5.5, 11.25, 11.75]
print(st.mean(data), st.median(data), st.mode([1, 1, 2]), st.stdev(data), st.variance(data), st.pstdev(data))
print(st.fmean(data), st.geometric_mean(data), st.harmonic_mean(data), st.median_low([1, 3, 5, 7]), st.median_high([1, 3, 5, 7]))
print(st.quantiles([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], n=4), st.multimode("aabbbbccddddeeffffgg"))
print(st.mean([Fraction(1, 3), Fraction(2, 3)]), st.mean([Decimal("0.5"), Decimal("0.75")]), st.median_grouped([1, 2, 2, 3, 4, 4, 4, 4, 4, 5]))
nd = st.NormalDist(5, 2)
print(nd.cdf(6), nd.pdf(5), nd.inv_cdf(0.9), nd.inv_cdf(0.999), nd.inv_cdf(1e-9), nd.mean, nd.stdev, nd + 3, nd * 2)
print(st.NormalDist.from_samples([1, 2, 3, 4]), nd.overlap(st.NormalDist(6, 1)), nd.quantiles(4))
print(st.correlation([1, 2, 3, 4], [2, 4, 5, 9]), st.covariance([1, 2, 3], [1, 3, 2]), st.linear_regression([1, 2, 3, 4], [2, 4, 5, 9]))
print(st.kde([1, 2, 3], h=1.5)(2.0), st.NormalDist(0, 1).samples(3, seed=42))
try:
    st.mean([])
except st.StatisticsError as e:
    print("StatisticsError", e)
try:
    nd.inv_cdf(1.0)
except st.StatisticsError as e:
    print("StatisticsError", e)
import _statistics
print(_statistics._normal_dist_inv_cdf(0.3, 1.0, 2.0))
for args in [(0.0, 0, 1), (1.0, 0, 1), (0.5, 0, 1, 2), ("x", 0, 1)]:
    try:
        print(_statistics._normal_dist_inv_cdf(*args))
    except Exception as e:
        print(type(e).__name__, e)

with tempfile.TemporaryDirectory() as d:
    print(os.path.isdir(d))
    with tempfile.NamedTemporaryFile("w+", dir=d, suffix=".txt", delete=False) as f:
        f.write("hello")
        name = f.name
    print(os.path.basename(name).endswith(".txt"), open(name).read())
    fd, path = tempfile.mkstemp(dir=d, prefix="pre")
    os.write(fd, b"abc")
    os.close(fd)
    print(os.path.basename(path).startswith("pre"), open(path, "rb").read())
    sub = tempfile.mkdtemp(dir=d)
    os.makedirs(os.path.join(sub, "a", "b"))
    print(os.path.isdir(sub))
    with tempfile.TemporaryFile() as tf:
        tf.write(b"xyz")
        tf.seek(0)
        print(tf.read())
    with tempfile.SpooledTemporaryFile(max_size=10) as sf:
        sf.write(b"abc")
        print(sf._rolled)
        sf.write(b"x" * 20)
        print(sf._rolled)
    names = tempfile._get_candidate_names()
    print(len(next(names)), type(tempfile._RandomNameSequence().rng).__name__)
print(os.path.exists(d))
outside = tempfile.mkdtemp()
open(os.path.join(outside, "keep"), "w").close()
with tempfile.TemporaryDirectory() as d2:
    os.makedirs(os.path.join(d2, "x", "y"))
    os.symlink(outside, os.path.join(d2, "x", "link"))
print(os.path.exists(os.path.join(outside, "keep")), os.path.exists(d2))
print(sorted(os.path.relpath(p, outside) for p, ds, fs in os.walk(outside)))
import shutil
shutil.rmtree(outside)
print(os.path.exists(outside))

g = random.Random(9)
g2 = pickle.loads(pickle.dumps(g))
print(g2.random() == g.random(), g2.getrandbits(70) == g.getrandbits(70))

data = bytes(range(256))
print("-- base64 and quopri")
import base64
import quopri
print(base64.b64encode(b"hello"), base64.b64decode(b"aGVsbG8="), base64.urlsafe_b64encode(b"\xfb\xff"))
print(base64.b32encode(b"hello"), base64.b32decode(b"NBSWY3DP"), base64.b32hexencode(b"hi"))
print(base64.b16encode(b"hi"), base64.b16decode(b"6869"), base64.b85encode(b"hello"), base64.a85encode(b"hello"))
print(base64.z85encode(b"hello"), base64.z85decode(base64.z85encode(b"hello")))
print(base64.encodebytes(data[:60]), base64.decodebytes(base64.encodebytes(b"abc")))
print(quopri.encodestring(b"caf\xc3\xa9 = ok\n"), quopri.decodestring(b"caf=C3=A9 =3D ok\n"))
try:
    base64.b64decode(b"abc", validate=True)
except binascii.Error as e:
    print("Error", e)

print("-- functools.singledispatchmethod (statistics uses it), listdir errors")
import functools


class A:
    @functools.singledispatchmethod
    def f(self, x):
        return "obj"

    @f.register
    def _(self, x: int):
        return "int"

    @f.register(str)
    def _s(self, x):
        return "str"

    @functools.singledispatchmethod
    @classmethod
    def g(cls, x):
        return ("cls", cls.__name__)

    @g.register(int)
    @classmethod
    def _g(cls, x):
        return ("clsint", cls.__name__)


a = A()
print(a.f(1), a.f("x"), a.f(1.5), A.f(a, 2), A.g(3), A.g(3.0), a.g(1))
print(A.__dict__["f"], a.f.__name__, repr(a.f)[:40])
d = tempfile.mkdtemp()
os.chmod(d, 0)
try:
    os.listdir(d)
except PermissionError as e:
    print("PermissionError", e.errno)
try:
    list(os.scandir(d))
except PermissionError as e:
    print("PermissionError", e.errno)
os.chmod(d, 0o700)
os.rmdir(d)

print("-- what statistics' tests and doctests rely on")
import sys
import types
from decimal import Decimal
from fractions import Fraction

print("%s|%r|%s" % (Fraction(1, 3), Decimal("2.50"), Fraction(5)), "x=%r" % Fraction(-1, 2))
print(isinstance(sys.modules[__name__], types.CodeType), isinstance((lambda: 0).__code__, types.CodeType), isinstance(1, object))


class Ten:
    def __eq__(self, other):
        return 10


class NoEq:
    def __eq__(self, other):
        return NotImplemented


print(NoEq() == Ten(), 3 == Ten(), Ten() == 3)
print(1 / 2**1074, st.mean([5e-324] * 3), st.harmonic_mean([40, 60]))

print("-- doctest: 'single' mode and sys.displayhook")
import doctest


def doc_examples():
    """
    >>> 1 + 1
    2
    >>> x = [1, 2]
    >>> x
    [1, 2]
    >>> None
    >>> _
    [1, 2]
    >>> st.median([3, 1, 2])
    2
    """


print(doctest.run_docstring_examples(doc_examples, {"st": st}), sys.displayhook is sys.__displayhook__)
for src in ["3 * 3", "None", "y = 4", "y"]:
    exec(compile(src, "<s>", "single"))
