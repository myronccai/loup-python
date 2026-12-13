# namedtuple fields read in the VM (Interp.vmPropGetter): the item of the
# tuple, the class's own attributes first, and the descriptor's refusals.
import _collections
from collections import namedtuple

P = namedtuple("P", "x y z")


def read_fields(p):
    total = 0
    for _ in range(3):
        total = total + p.x + p.y + p.z
    return total


p = P(1, 2, 3)
print(read_fields(p), p.x, p.y, p.z)
print(read_fields(P(x=10, y=20, z=30)))
print(P(0, 0, 0).x, P(None, "", ()).y)

# A subclass with an instance dict: the field is a data descriptor and wins.
class Sub(P):
    def total(self):
        return self.x + self.y + self.z

s = Sub(4, 5, 6)
s.__dict__["x"] = 99
print(s.x, s.total(), s.__dict__)

# A subclass replacing one field with a property, another with a plain value.
class Over(P):
    __slots__ = ()

    @property
    def x(self):
        return "over"

    y = "class value"

o = Over(7, 8, 9)
print(o.x, o.y, o.z, tuple(o))

# A field replaced on the class after reads were kept.
Q = namedtuple("Q", "a b")
q = Q("first", "second")

def read_a(v):
    return v.a

print(read_a(q), read_a(q))
Q.a = property(lambda self: "replaced")
print(read_a(q))
del Q.a
try:
    read_a(q)
except AttributeError as e:
    print("AttributeError", e)

# A tuple subclass holding fewer items than the field's index.
class Short(tuple):
    __slots__ = ()
    far = _collections._tuplegetter(5, "the sixth")

def read_far(v):
    return v.far

try:
    read_far(Short((1, 2)))
except IndexError as e:
    print("IndexError", e)
print(read_far(Short(range(10))))

# The descriptor's own answers.
print(P.x.__doc__, P.y.__get__((10, 20)), P.z.__get__(None, P) is P.z)
try:
    P.x.__get__(object())
except TypeError as e:
    print("TypeError", e)
for action in ("set", "delete"):
    try:
        if action == "set":
            p.x = 5
        else:
            del p.y
    except AttributeError as e:
        print(action, "AttributeError", e)

# Matching by position reads the fields too.
match p:
    case P(a, b, c):
        print("matched", a, b, c)

print(p._replace(y=50), p._asdict(), Sub._fields)
