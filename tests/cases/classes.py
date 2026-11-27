class Vector:
    def __init__(self, x, y):
        self.x = x
        self.y = y

    def __add__(self, other):
        return Vector(self.x + other.x, self.y + other.y)

    def __sub__(self, other):
        return Vector(self.x - other.x, self.y - other.y)

    def __mul__(self, k):
        return Vector(self.x * k, self.y * k)

    def __rmul__(self, k):
        return self * k

    def __eq__(self, other):
        return isinstance(other, Vector) and self.x == other.x and self.y == other.y

    def __hash__(self):
        return hash((self.x, self.y))

    def __repr__(self):
        return f"Vector({self.x}, {self.y})"

    def __len__(self):
        return 2

    def __getitem__(self, i):
        return (self.x, self.y)[i]

    def __iter__(self):
        yield self.x
        yield self.y

    def __bool__(self):
        return self.x != 0 or self.y != 0

    def __lt__(self, other):
        return (self.x, self.y) < (other.x, other.y)


v = Vector(1, 2)
w = Vector(3, 4)
print(v + w, w - v, v * 3, 2 * v, v == Vector(1, 2), v != w)
print(len(v), v[0], v[-1], list(v), bool(Vector(0, 0)), {v: "a"}[Vector(1, 2)])
print(sorted([w, v, Vector(0, 9)]), max(v, w), tuple(w))


class Temperature:
    unit = "C"

    def __init__(self, celsius):
        self._celsius = celsius

    @property
    def fahrenheit(self):
        return self._celsius * 9 / 5 + 32

    @fahrenheit.setter
    def fahrenheit(self, value):
        self._celsius = (value - 32) * 5 / 9

    @staticmethod
    def describe():
        return "temperature"

    @classmethod
    def freezing(cls):
        return cls(0)


t = Temperature(100)
print(t.fahrenheit)
t.fahrenheit = 32
print(t._celsius, Temperature.describe(), Temperature.freezing().fahrenheit, t.unit)


class Base:
    def __init__(self):
        self.log = ["Base"]

    def hello(self):
        return "Base.hello"


class Left(Base):
    def __init__(self):
        super().__init__()
        self.log.append("Left")

    def hello(self):
        return "Left>" + super().hello()


class Right(Base):
    def __init__(self):
        super().__init__()
        self.log.append("Right")

    def hello(self):
        return "Right>" + super().hello()


class Diamond(Left, Right):
    def __init__(self):
        super().__init__()
        self.log.append("Diamond")


d = Diamond()
print(d.log, d.hello())
print([c.__name__ for c in Diamond.__mro__])
print(isinstance(d, Base), issubclass(Diamond, Right), issubclass(Base, Diamond))


class Counter:
    count = 0

    def __init__(self):
        Counter.count += 1
        self.id = Counter.count

    def __call__(self, x):
        return x * self.id

    def __contains__(self, item):
        return item == self.id

    def __str__(self):
        return f"Counter#{self.id}"


a = Counter()
b = Counter()
print(Counter.count, a(10), b(10), 2 in b, 1 in b, str(a), [str(b)])
print(hasattr(a, "id"), getattr(a, "missing", "dflt"), type(a).__name__)
setattr(a, "extra", 5)
print(a.extra, vars(a))
delattr(a, "extra")
print(hasattr(a, "extra"))


class Stack:
    def __init__(self):
        self.items = []

    def push(self, x):
        self.items.append(x)
        return self

    def pop(self):
        if not self.items:
            raise IndexError("pop from empty stack")
        return self.items.pop()


s = Stack().push(1).push(2).push(3)
print(s.pop(), s.pop(), s.items)
try:
    Stack().pop()
except IndexError as e:
    print("error:", e)


class Meta:
    __slots__ = ()

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__()
        cls.registered = True


class Plugin(Meta):
    pass


print(Plugin.registered)


class WithClassAttr:
    items = [1, 2, 3]
    doubled = [x * 2 for x in items]


print(WithClassAttr.doubled)


class Node:
    def __init__(self, value, children=None):
        self.value = value
        self.children = children or []

    def walk(self):
        yield self.value
        for child in self.children:
            yield from child.walk()


tree = Node(1, [Node(2, [Node(4)]), Node(3)])
print(list(tree.walk()))
print(Vector.__name__, Vector.__qualname__, Node.walk.__name__)


class Shape:
    def area(self):
        raise NotImplementedError

    def __repr__(self):
        return f"{type(self).__name__}(area={self.area():.2f})"


class Circle(Shape):
    def __init__(self, r):
        self.r = r

    def area(self):
        return 3.141592653589793 * self.r ** 2


class Square(Shape):
    def __init__(self, s):
        self.s = s

    def area(self):
        return self.s * self.s


print([Circle(1), Square(2)], sorted([Circle(2), Square(3)], key=lambda s: s.area()))
