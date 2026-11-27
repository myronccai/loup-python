import copy
from abc import ABC, abstractmethod
from dataclasses import dataclass, field, fields, asdict, astuple, replace, is_dataclass, FrozenInstanceError, InitVar, KW_ONLY, make_dataclass
from typing import (Any, ClassVar, Dict, List, Optional, Tuple, Union, Callable, TypeVar, Generic,
                    NamedTuple, TypedDict, Literal, cast, get_args, get_origin, Protocol, Iterator, Annotated)


@dataclass(order=True)
class Item:
    name: str
    price: float = 0.0
    tags: list = field(default_factory=list)
    count: ClassVar[int] = 0


a = Item("apple", 1.5)
b = Item("banana", 0.5, ["yellow"])
print(a, b, a == Item("apple", 1.5), a < b, sorted([b, a])[0].name)
print([f.name for f in fields(Item)], asdict(b), astuple(a), replace(a, price=2.0))
print(is_dataclass(a), is_dataclass(Item), is_dataclass(3), Item.__match_args__, Item.count)
try:
    Item()
except TypeError as e:
    print("TypeError:", e)
try:
    @dataclass
    class Bad:
        xs: list = []
except ValueError as e:
    print("ValueError:", e)


@dataclass(frozen=True)
class Point:
    x: int
    y: int = 0

    def dist(self):
        return abs(self.x) + abs(self.y)


p = Point(3, -4)
print(p, p.dist(), hash(p) == hash(Point(3, -4)), {p: 1}[Point(3, -4)])
try:
    p.x = 5
except FrozenInstanceError as e:
    print("FrozenInstanceError:", e)


@dataclass
class Rect:
    w: int
    h: int
    scale: InitVar[int] = 1
    area: int = field(init=False, repr=False)

    def __post_init__(self, scale):
        self.w *= scale
        self.h *= scale
        self.area = self.w * self.h


r = Rect(2, 3, scale=2)
print(r, r.area, Rect.__doc__ is not None)


@dataclass
class Base:
    a: int
    b: int = 2


@dataclass
class Child(Base):
    c: int = 3
    _: KW_ONLY
    d: int = 4


print(Child(1), Child(1, 5, 6, d=7), [f.name for f in fields(Child)])
Dyn = make_dataclass("Dyn", [("x", int), ("y", int, field(default=5))])
print(Dyn(1), Dyn.__name__)


@dataclass(eq=False)
class Node:
    val: int
    children: list = field(default_factory=list)


n = Node(1, [Node(2)])
n2 = copy.deepcopy(n)
print(n2, n2.children[0] is not n.children[0], copy.copy(n).children is n.children, n == n2)
nested = {"a": [1, [2, 3]], "b": (4, [5])}
dc = copy.deepcopy(nested)
dc["a"][1].append(9)
print(nested, dc, copy.copy([1, [2]])[1] is nested["a"][1])


class Shape(ABC):
    @abstractmethod
    def area(self):
        pass

    @abstractmethod
    def perimeter(self):
        pass


class Square(Shape):
    def __init__(self, s):
        self.s = s

    def area(self):
        return self.s * self.s

    def perimeter(self):
        return 4 * self.s


print(Square(3).area(), Square(2).perimeter(), isinstance(Square(1), Shape))
try:
    Shape()
except TypeError as e:
    print("TypeError:", e)


class Half(Shape):
    def area(self):
        return 0


try:
    Half()
except TypeError as e:
    print("TypeError:", e)

T = TypeVar("T")


class Box(Generic[T]):
    def __init__(self, item: T):
        self.item = item

    def get(self) -> T:
        return self.item


print(Box(5).get(), Box[int], T, List[int], Dict[str, int], Optional[int], Union[int, str], Union[int])
print(Tuple[int, ...], Callable[[int, str], bool], Literal["a", 1], List, Any, Annotated[int, "meta"])
print(get_origin(List[int]), get_args(Dict[str, int]), get_args(Optional[str]), get_origin(list[int]), get_args(list[int]))
print(cast(int, "x"), list[int], dict[str, list[int]], tuple[int, ...])


class Emp(NamedTuple):
    name: str
    id: int = 0

    def greet(self):
        return "hi " + self.name


e = Emp("bob")
print(e, e.id, e.greet(), e._asdict(), Emp._fields, isinstance(e, tuple), e._replace(id=3))


class Movie(TypedDict):
    title: str
    year: int


m = Movie(title="X", year=1999)
print(m, m["year"], Movie.__required_keys__ == {"title", "year"})


def annotated(x: int, y: "Undefined" = 1) -> List[int]:
    return [x]


print(annotated.__annotations__)


class Closeable(Protocol):
    def close(self) -> None:
        ...


def gen() -> Iterator[int]:
    yield 1


print(list(gen()), Closeable.__name__)
