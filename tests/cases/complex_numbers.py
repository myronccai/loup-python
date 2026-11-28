# The complex type: literals, reprs (signed zeros, inf), arithmetic with
# CPython 3.14's mixed-mode rules, division, powers, hashing, equality with
# other numbers, the constructor and its string syntax, format(), errors.


def attempt(label, fn):
    try:
        print(label, "->", repr(fn()))
    except Exception as e:
        print(label, "->", type(e).__name__ + ":", e)


vals = [1j, 2.5j, 1+2j, 1-2j, -1-2j, complex(0, -0.0), complex(-0.0, 0.0), complex(-0.0, -0.0),
        complex(1e20, 1e-20), complex(0, float("inf")), complex(3, 0), 0j, -0j, complex(-1, 0),
        1e100j, 1.5e-7j, 1_000j, .5j, 1e3J, 00j]
for v in vals:
    print(repr(v), str(v), v.real, v.imag, hash(v), bool(v), abs(v))
print(repr(complex(float("inf"), float("nan"))), abs(complex(float("nan"), float("inf"))))
a, b = 3+4j, 1-2j
print(a + b, a - b, a * b, a / b, -a, +a, a.conjugate(), a == b, a != b, a == 3+4j)
print(a + 1, 1 + a, a * 2.5, 2.5 * a, a / 2, 2 / a, a - True, (1+0j) == 1, (1+0j) == 1.0, 1j == 1j)
print(complex(1, -0.0) + 1.0, 1.0 - complex(0, -0.0), complex(-0.0, 1) * 2, complex(float("inf"), 0) * 2)
print(a ** 2, a ** 0.5, a ** b, (1j) ** 2, 2 ** (1j), (0j) ** 0, a ** -1, (1+1j) ** 10, pow(a, 3))
print(complex(), complex(1), complex(1, 2), complex(1.5, -2), complex("1+2j"), complex(" (3-4j) "),
      complex("j"), complex("-1.5e3j"), complex("nan+infj"), complex(True), complex(real=1, imag=2),
      complex("1e-3+2.5e2j"), complex("+j"), complex("-j"), complex("1_0j"))
attempt("ordering", lambda: a < b)
attempt("floordiv", lambda: a // b)
attempt("mod", lambda: a % b)
attempt("divmod", lambda: divmod(a, b))
attempt("zero div", lambda: a / 0)
attempt("zero div c", lambda: a / 0j)
attempt("zero pow neg", lambda: 0j ** -1)
attempt("pow overflow", lambda: complex(1e200, 1e200) ** 2)
attempt("abs overflow", lambda: abs(complex(1e308, 1e308)))
attempt("int()", lambda: int(a))
attempt("float()", lambda: float(a))
attempt("round", lambda: round(a))
attempt("bad str", lambda: complex("1+2"))
attempt("bad str2", lambda: complex("abc"))
attempt("inner space", lambda: complex("1 + 2j"))
attempt("str and imag", lambda: complex("1", 2))
attempt("imag str", lambda: complex(1, "2"))
attempt("bad type", lambda: complex([1]))
attempt("math", lambda: __import__("math").sqrt(1j))
attempt("zero pad", lambda: format(a, "010"))
attempt("bad code", lambda: format(a, "d"))
print(format(a), format(a, ""), format(a, ".2f"), format(a, "g"), format(1j, ".3e"), format(a, ">20"),
      f"{a:+.1f}", format(complex(1, 0), ""), format(1j, ""), format(a, "^12"), format(a, ".3"), f"{1j:*<8}")
print(isinstance(1j, complex), type(1j).__name__, complex.__name__, (1j).real, (2+3j).imag,
      sum([1j, 2, 3.5]), [1j] * 2, 1j in [1j], sorted([1, 2]) == [1, 2])


class C:
    def __complex__(self):
        return 5+6j


class F:
    def __float__(self):
        return 2.5


class Bad:
    def __complex__(self):
        return 1


print(complex(C()), complex(F()), 1e3j, 0.5j * 2, 1j * 1j)
attempt("__complex__ non-complex", lambda: complex(Bad()))
print({1j: "a", complex(1, 0): "b", 1: "c"}, len({1j, complex(1, 0), 1, 1.0}), (1j).__getnewargs__(), (3+4j).__abs__())
