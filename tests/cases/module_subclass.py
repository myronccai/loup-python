# types.ModuleType subclasses: construction, properties, __getattr__, __class__
# assignment, repr through the class, ImportError keywords.
import sys, types
class M(types.ModuleType):
    @property
    def p(self):
        return "prop"
    def meth(self):
        return self.__name__
    def __getattr__(self, n):
        return "ga:" + n
m = M("mm", "doc")
print(m.__name__, m.__doc__, m.p, m.meth(), m.zz, repr(m)[:20])
print(sorted(k for k in m.__dict__))
mod = types.ModuleType("plain")
mod.__class__ = M
print(type(mod).__name__, mod.p, mod.missing)
mod.__class__ = types.ModuleType
print(type(mod).__name__)
try:
    mod.__class__ = int
except TypeError as e:
    print("TE", e)
class N(types.ModuleType):
    def __init__(self):
        pass
print(sorted(N().__dict__))
try:
    ImportError(foo=1)
except TypeError as e:
    print(e)
e = ImportError("x", name="n", path="p")
print(e.name, e.path, e.msg)
class P(types.ModuleType):
    pass
p = P("pp")
print(repr(p))
p.__file__ = "/x/pp.py"
print(repr(p))
q = P("qq")
q.__loader__ = "LDR"
print(repr(q))
import importlib.util
spec = importlib.util.spec_from_loader("zz", loader=None, origin="here")
z = P("zz")
z.__spec__ = spec
print(repr(z))
