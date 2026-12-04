# __slots__ values live outside the instance __dict__ (as in CPython):
# __dict__, vars(), copy, pickle and functools.partial's __reduce__.
import copy, pickle, functools
class A:
    __slots__ = ("x", "__y", "__dict__")
    def __init__(self):
        self.x = 1
        self.__y = 2
        self.z = 3
a = A()
print(sorted(a.__dict__.items()))
a.__dict__["w"] = 4
print(a.w, a.x, a._A__y)
a.x = 10
print(sorted(a.__dict__.items()), a.x)
del a.x
print(hasattr(a, "x"), sorted(vars(a)))
a.x = 5
b = copy.copy(a)
print(b.x, b._A__y, sorted(b.__dict__.items()))
c = pickle.loads(pickle.dumps(a))
print(c.x, c._A__y, sorted(c.__dict__.items()))
print(a.__reduce_ex__(2)[2])
p = functools.partial(max, 1, key=abs)
print(p.__reduce__()[2][3])
p.attr = 7
print(p.__reduce__()[2][3])
class B(A):
    __slots__ = ("q",)
bb = B(); bb.q = 9
print(sorted(bb.__dict__.items()), bb.q)
