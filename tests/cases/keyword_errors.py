# The TypeErrors of bad arguments as CPython 3.15 words them: an unexpected
# keyword argument with its "Did you mean" suggestion (Python functions,
# builtin functions and types, the methods of builtin types, exceptions),
# a method that takes no keywords, and the messages of the code Argument
# Clinic generates for extension modules (binascii, cmath, _bisect, the
# methods of _sha2's hash types) and
# for builtins such as round() and pow().
import _bisect
import _random
import _sha2
import binascii
import cmath
import math


def attempt(label: str, call: object) -> None:
    """
        Prints the TypeError call() raises, or what it returns.

        :param label: What is called.
        :param call: A function of no arguments.
    """
    try:
        result = call()
    except TypeError as e:
        print(label, "->", e)
        return
    print(label, "-> returned", repr(result))
    return


def plain(data: object = None, *, usedforsecurity: bool = True) -> None:
    return


def positional_only(a: int, b: int, /, c: int = 0) -> None:
    return


def with_kwargs(data: object = None, **rest: object) -> None:
    return


class Box:
    def put(self, value: object, *, label: str = "") -> None:
        return


print("== Python functions")
attempt("near", lambda: plain(dat=1))
attempt("near keyword-only", lambda: plain(usedforsecurty=False))
attempt("far", lambda: plain(zzzz=1))
attempt("case", lambda: plain(DATA=1))
attempt("positional-only name", lambda: positional_only(1, 2, a=3))
attempt("near after positional-only", lambda: positional_only(1, 2, d=3))
attempt("**kwargs takes any", lambda: with_kwargs(dat=1))
attempt("method", lambda: Box().put(1, lable="x"))
attempt("lambda", lambda: (lambda value: 0)(valu=1))

print("== builtin functions and types")
attempt("print", lambda: print(sepp=""))
attempt("print sep first", lambda: print(sep=1, sepp=2))
attempt("sum", lambda: sum([], strat=0))
attempt("sorted", lambda: sorted([], kee=None))
attempt("max", lambda: max([1], kee=None))
attempt("min", lambda: min([1], defualt=None))
attempt("round missing first", lambda: round(numbr=1))
attempt("round", lambda: round(1.5, ndigit=1))
attempt("round too many", lambda: round(1, 2, 3))
attempt("round by name and position", lambda: round(1.5, number=2))
attempt("pow missing first", lambda: pow(base=2, exq=3))
attempt("pow", lambda: pow(2, 3, mood=5))
attempt("int", lambda: int("1", bas=10))
attempt("complex", lambda: complex(rea=1))
attempt("zip", lambda: zip([], strikt=True))
attempt("map", lambda: map(len, [], strikt=True))
attempt("bytes", lambda: bytes(sorce=b""))
attempt("str", lambda: str(objct=1))
attempt("open", lambda: open("x", mod="r"))
attempt("module", lambda: type(math)("m", dc=""))
attempt("len", lambda: len(obj=[]))
attempt("isclose", lambda: math.isclose(1, 2, rel_tl=1))
attempt("prod", lambda: math.prod([], strt=1))
attempt("nextafter", lambda: math.nextafter(1, 2, step=1))

print("== methods of builtin types")
attempt("str.replace", lambda: "a".replace("a", "b", cont=1))
attempt("str.replace old", lambda: "a".replace(old="a", new="b"))
attempt("str.split", lambda: "a".split(sepp=","))
attempt("str.split ok", lambda: "a,b".split(sep=",", maxsplit=1))
attempt("list.sort", lambda: [].sort(revers=True))
attempt("int.to_bytes", lambda: (1).to_bytes(lenght=1))
attempt("int.to_bytes ok", lambda: (1).to_bytes(length=2, byteorder="little", signed=True))
attempt("dict.pop", lambda: {}.pop(1, defalt=2))
attempt("dict.get", lambda: {}.get(key=1))
attempt("list.index", lambda: [1].index(value=1))
attempt("dict.update ok", lambda: {}.update(a=1))
attempt("slot wrapper", lambda: (1).__add__(other=2))

print("== exceptions")
attempt("NameError", lambda: NameError(nme=1))
attempt("AttributeError", lambda: AttributeError(nam=1))
attempt("ImportError", lambda: ImportError(nam=1))

print("== Argument Clinic in extension modules")
attempt("a2b_uu()", lambda: binascii.a2b_uu())
attempt("a2b_uu(x, y)", lambda: binascii.a2b_uu(b"", b""))
attempt("a2b_uu(data=)", lambda: binascii.a2b_uu(data=b""))
attempt("b2a_uu()", lambda: binascii.b2a_uu())
attempt("b2a_uu(backtic=)", lambda: binascii.b2a_uu(b"", backtic=1))
attempt("b2a_uu(data=)", lambda: binascii.b2a_uu(data=b""))
attempt("hexlify()", lambda: binascii.hexlify())
attempt("hexlify(4 args)", lambda: binascii.hexlify(b"", b"", 1, 2))
attempt("hexlify(x, data=)", lambda: binascii.hexlify(b"", data=b""))
attempt("hexlify(datum=)", lambda: binascii.hexlify(datum=b""))
attempt("crc32(data=)", lambda: binascii.crc32(data=b""))
attempt("b2a_qp(5 args)", lambda: binascii.b2a_qp(b"", 1, 1, 1, 1))
attempt("cmath.sqrt()", lambda: cmath.sqrt())
attempt("cmath.sqrt(z=)", lambda: cmath.sqrt(z=1))
attempt("cmath.log()", lambda: cmath.log())
attempt("cmath.log(3 args)", lambda: cmath.log(1, 2, 3))
attempt("cmath.rect(1)", lambda: cmath.rect(1))
attempt("cmath.isclose(1)", lambda: cmath.isclose(1))
attempt("cmath.isclose(3 args)", lambda: cmath.isclose(1, 2, 3))
attempt("cmath.isclose(rel_tl=)", lambda: cmath.isclose(1, 2, rel_tl=1))
attempt("bisect_left(kee=)", lambda: _bisect.bisect_left([1], 1, kee=None))
attempt("bisect_left(7 args)", lambda: _bisect.bisect_left([1], 1, 0, None, None, None, None))
attempt("sha256().digest(1)", lambda: _sha2.sha256().digest(1))
attempt("sha256().hexdigest(x=)", lambda: _sha2.sha256().hexdigest(x=1))
attempt("sha256().copy(1)", lambda: _sha2.sha256().copy(1))
attempt("sha256(dat=)", lambda: _sha2.sha256(dat=b""))
attempt("Random().random(1)", lambda: _random.Random().random(1))
attempt("Random().random(x=)", lambda: _random.Random().random(x=1))
