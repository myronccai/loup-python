from enum import Enum, IntEnum, StrEnum, Flag, IntFlag, auto, unique
class Color(Enum):
    RED = 1
    GREEN = 2
    BLUE = 3
    CRIMSON = 1
    def describe(self):
        return f"{self.name} is {self.value}"
print(Color.RED, repr(Color.RED), Color(2), Color["BLUE"], Color.CRIMSON is Color.RED)
print(list(Color), len(Color), Color.RED in Color, 2 in Color, repr(Color), list(reversed(Color)))
print(Color.RED.describe(), Color.RED == Color.RED, Color.RED != Color.GREEN, isinstance(Color.RED, Color), type(Color.GREEN))
print({Color.RED: "r"}[Color.CRIMSON], f"{Color.BLUE}", format(Color.BLUE), Color._member_names_, Color.__members__ if hasattr(Color, "__members__") else "")
try:
    Color(9)
except ValueError as e:
    print("ValueError:", e)
class Num(IntEnum):
    ONE = 1
    TWO = 2
print(Num.ONE, repr(Num.TWO), Num.ONE + 1, Num.TWO * 3, Num(1) is Num.ONE, Num.ONE == 1, sorted([Num.TWO, Num.ONE]), f"{Num.TWO:>3}", str(Num.ONE))
class Auto(Enum):
    A = auto()
    B = auto()
    C = 10
    D = auto()
print([(m.name, m.value) for m in Auto])
class S(StrEnum):
    X = auto()
    Y = "why"
print(S.X, repr(S.X), S.Y.upper(), S.X == "x", f"{S.Y}")
class Perm(Flag):
    R = 4
    W = 2
    X = 1
rw = Perm.R | Perm.W
print(rw, repr(rw), Perm.R in rw, Perm.X in rw, list(rw), bool(Perm.R & Perm.X), repr(Perm(0)))
class IP(IntFlag):
    A = 1
    B = 2
print(IP.A | IP.B, repr(IP.A | IP.B), IP.A | 4 if False else (IP.A | IP.B) + 1)
try:
    @unique
    class Dup(Enum):
        A = 1
        B = 1
except ValueError as e:
    print("ValueError:", e)
class Planet(Enum):
    EARTH = (5.97e24, 6.37e6)
    def __init__(self, mass, radius):
        self.mass = mass
        self.radius = radius
print(Planet.EARTH.mass, Planet.EARTH.value)

print("== an IntEnum member hashes as its int")
import http


class HashedCode(IntEnum):
    BAD = 400


print(hash(HashedCode.BAD), 400 in {HashedCode.BAD: 1}, HashedCode.BAD in {400: 1}, {HashedCode.BAD: "bad"}[400])
status_phrases = {member: member.phrase for member in http.HTTPStatus.__members__.values()}
print(len(status_phrases), status_phrases[404], hash(http.HTTPStatus.NOT_FOUND))
