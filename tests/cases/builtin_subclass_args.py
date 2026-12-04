# Subclasses of complex and frozenset take their constructor arguments, an
# immutable base gets every argument, and isinstance follows a __class__ property.
import pickle, copy
class C(complex):
    pass
c = C(1, 2)
print(type(c).__name__, c, C("3+4j"), C(5))
class F(frozenset):
    pass
f = F([1, 2])
print(type(f).__name__, sorted(f), F())
print(pickle.loads(pickle.dumps(c)), sorted(pickle.loads(pickle.dumps(f))), type(copy.copy(f)).__name__)
class G(frozenset):
    def __new__(cls, *a, extra=None):
        o = super().__new__(cls, *a)
        o.extra = extra
        return o
g = G([3], extra=9)
print(sorted(g), g.extra)
class Proxy:
    @property
    def __class__(self):
        return int
p = Proxy()
print(isinstance(p, int), isinstance(p, Proxy), type(p).__name__)
class I(int):
    pass
print(I("ff", 16), I(7), type(I()).__name__)
class S(str):
    pass
print(S(b"ab", "ascii"), S(object=3))
class T(tuple):
    def __init__(self, *a):
        pass
try:
    print(T(1, 2))
except TypeError as e:
    print(e)
print(C(real=1, imag=2))
