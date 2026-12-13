# Builtin methods the VM calls itself (str.count, list.reverse, list.sort),
# ASCII paths (the str predicates, str.encode), round(x, n) by exact
# arithmetic, and method calls on ints, floats, tuples and sets
# (Interp.builtinMethodKind).


def show(label, fn):
    try:
        print(label, fn())
    except Exception as e:
        print(label, type(e).__name__, e)
    return None


def predicates():
    print("-- predicates")
    samples = ["", "123", "12a", "abc", "aBc", "a1", " \t\n", "\x1c\x1f", "\x0b\x0c\r",
               "~!", "\x7f", "a b", "\x00", "١٢٣", "²", "Ⅻ", "é", "ﬁ", " ", " ",
               "abcé", "123٠", "A" * 50]
    names = ["isdigit", "isnumeric", "isdecimal", "isalpha", "isalnum", "isspace", "isascii", "isprintable"]
    for s in samples:
        row = []
        for name in names:
            row.append("1" if getattr(s, name)() else "0")
        print(repr(s)[:20], "".join(row))
    for c in range(128):
        ch = chr(c)
        bits = (ch.isdigit(), ch.isalpha(), ch.isalnum(), ch.isspace(), ch.isprintable(), ch.isascii())
        print(c, "".join("1" if b else "0" for b in bits), end="  ")
        if c % 8 == 7:
            print()
    return None


def counting():
    print("-- count")
    s = "banana"
    show("count a", lambda: s.count("a"))
    show("count an", lambda: s.count("an"))
    show("count ana", lambda: s.count("ana"))
    show("count empty", lambda: s.count(""))
    show("count missing", lambda: s.count("x"))
    show("count longer", lambda: s.count("bananas"))
    show("count whole", lambda: s.count("banana"))
    show("count aaaa/aa", lambda: "aaaa".count("aa"))
    show("count aaaaa/aa", lambda: "aaaaa".count("aa"))
    show("count unicode", lambda: "héllo héllo".count("é"))
    show("count unicode word", lambda: "naïve naïve".count("ïv"))
    show("count start", lambda: s.count("a", 2))
    show("count start end", lambda: s.count("a", 2, 4))
    show("count int", lambda: s.count(1))
    show("count none", lambda: s.count())
    show("empty in empty", lambda: "".count(""))
    show("long", lambda: ("ab" * 2000).count("ab"))
    show("long needle", lambda: ("x" * 3000 + "y" * 40).count("y" * 33))
    return None


def encoding():
    print("-- encode")
    show("ascii", lambda: "abc".encode())
    show("ascii utf-8", lambda: "abc".encode("utf-8"))
    show("ascii utf8", lambda: "abc".encode("utf8"))
    show("ascii ascii", lambda: "abc".encode("ascii"))
    show("ascii latin-1", lambda: "abc".encode("latin-1"))
    show("ascii UTF-8", lambda: "abc".encode("UTF-8"))
    show("ascii utf-16", lambda: "ab".encode("utf-16-le"))
    show("ascii bad handler", lambda: "abc".encode("utf-8", "bogus"))
    show("empty", lambda: "".encode())
    show("control", lambda: "a\x00\x7f".encode())
    show("non-ascii", lambda: "héllo".encode())
    show("non-ascii ascii", lambda: "héllo".encode("ascii"))
    show("non-ascii latin-1", lambda: "héllo".encode("latin-1"))
    show("surrogate", lambda: "a\ud800".encode())
    show("bad codec", lambda: "abc".encode("nope"))
    show("type", lambda: type("abc".encode()).__name__)
    show("len", lambda: len("abc".encode()))
    show("item", lambda: "abc".encode()[1])
    return None


def rounding():
    print("-- round")
    vals = [2.675, 0.125, 0.375, 1.5, 2.5, 0.5, -0.5, 1.005, 0.045, 0.055, -2.675, 1234.5678,
            0.0009765625, 0.0009765624, 0.001, -0.004, 549755813887.75, 549755813888.5,
            9999.99995, 1e-5, 1e15, 0.1, 0.7, 3.14159, -0.0]
    for v in vals:
        print(repr(v), [round(v, n) for n in range(-1, 6)])
    show("round(2.5)", lambda: round(2.5))
    show("round(-0.004, 2)", lambda: round(-0.004, 2))
    show("round(inf, 2)", lambda: round(float("inf"), 2))
    show("round(nan, 2)", lambda: round(float("nan"), 2))
    show("round(1e308, -308)", lambda: round(1e308, -308))
    show("round(1.5, 2**70)", lambda: round(1.5, 2 ** 70))
    show("round(1.5, 'x')", lambda: round(1.5, "x"))
    show("round(7, 2)", lambda: round(7, 2))
    show("round(True, 1)", lambda: round(True, 1))
    show("type", lambda: type(round(2.5, 1)).__name__)
    return None


class Key:
    def __init__(self, v):
        self.v = v

    def __lt__(self, other):
        return self.v < other.v

    def __repr__(self):
        return "K" + str(self.v)


class Meddle:
    def __init__(self, v, target):
        self.v = v
        self.target = target

    def __lt__(self, other):
        self.target.append(0)
        return self.v < other.v


class Boom:
    def __lt__(self, other):
        raise ValueError("boom")


def lists():
    print("-- list.sort, list.reverse")
    for xs in ([], [1], [2, 1], [3, 1, 2], [5, 4, 3, 2, 1, 0], ["b", "a", "c"], [1.5, -2, 3]):
        a = list(xs)
        r = a.sort()
        b = list(xs)
        b.reverse()
        print(xs, a, r, b)
    pairs = [(1, "b"), (0, "z"), (1, "a"), (0, "y")]
    pairs.sort()
    print("tuples", pairs)
    ks = [Key(3), Key(1), Key(2), Key(1)]
    ks.sort()
    print("keys", ks)
    mixed = [1, "a", 2]
    show("mixed", lambda: mixed.sort())
    print("mixed after", mixed)
    boom = [Boom(), Boom()]
    show("boom", lambda: boom.sort())
    print("boom kept", len(boom))
    target = []
    m = [Meddle(2, target), Meddle(1, target)]
    target2 = m
    show("meddle", lambda: m.sort())
    show("sort(1)", lambda: [2, 1].sort(1))
    show("sort reverse", lambda: sorted([2, 3, 1], reverse=True))
    k = [3, 1, 2]
    k.sort(reverse=True)
    print("kw sort", k)
    it_list = [1, 2, 3, 4]
    seen = []
    for x in it_list:
        seen.append(x)
        if x == 2:
            it_list.reverse()
    print("reverse while iterating", seen)
    alias = [1, 2, 3]
    other = alias
    alias.reverse()
    print("alias", other)
    show("reverse(1)", lambda: [1].reverse(1))
    return None


def int_str_sorts():
    print("-- list.sort of ints and strs")
    seq = [(i * 7919) % 23 - 11 for i in range(23)]
    cases = [seq, sorted(seq), sorted(seq, reverse=True), [5, 5, 5, 1, 1], [2 ** 62, -2 ** 62, 0, 2 ** 70, -2 ** 70, 3],
             [10 ** 20, 10 ** 19, 1], list(range(20, 0, -1)), [0] * 9 + [-1], [True, False, 2, 1], [1, 2.5, 0, -1.5],
             ["pear", "apple", "fig", "apple", "", "Z", "é", "a\x00", "a"], ["b", "a"] * 6, ["x"], []]
    for xs in cases:
        a = list(xs)
        r = a.sort()
        print(r, a)
    s1 = "".join(["ab", "c"])
    s2 = "".join(["a", "bc"])
    names = [s2, "zz", s1, "aa"]
    names.sort()
    print("str order", names, names[1] is s2, names[2] is s1)
    b1 = 10 ** 20 + 1 - 1
    b2 = 10 ** 20 + 2 - 2
    bigs = [b2, 5, b1]
    bigs.sort()
    print("big order", bigs, bigs[1] is b2, bigs[2] is b1)
    alias = [3, 1, 2]
    other = alias
    alias.sort()
    print("alias", other)
    mixed = [3, "a", 1]
    show("int str mix", lambda: mixed.sort())
    print("mix after", mixed)
    it = [3, 2, 1]
    seen = []
    for x in it:
        seen.append(x)
        if len(seen) == 1:
            it.sort()
    print("sort while iterating", seen)
    return None


class MyInt(int):
    def bit_length(self):
        return "mine"


def other_types():
    print("-- int, float, tuple, set methods")
    x = 12345
    f = 2.5
    t = (1, 2, 2, 3)
    st = {1, 2}
    fs = frozenset({3, 4})
    show("bit_length", lambda: x.bit_length())
    show("to_bytes", lambda: x.to_bytes(2, "big"))
    show("to_bytes kw", lambda: x.to_bytes(2, byteorder="little"))
    show("as_integer_ratio", lambda: x.as_integer_ratio())
    show("conjugate", lambda: x.conjugate())
    show("__add__", lambda: x.__add__(1))
    show("__radd__ float", lambda: x.__add__(1.5))
    show("real()", lambda: x.real())
    show("numerator()", lambda: x.numerator())
    show("nope()", lambda: x.nope())
    show("bit_length(1)", lambda: x.bit_length(1))
    show("bool bit_length", lambda: True.bit_length())
    show("MyInt", lambda: MyInt(5).bit_length())
    show("is_integer", lambda: f.is_integer())
    show("hex", lambda: f.hex())
    show("float as_integer_ratio", lambda: f.as_integer_ratio())
    show("float imag()", lambda: f.imag())
    show("float nope()", lambda: f.nope())
    show("tuple count", lambda: t.count(2))
    show("tuple index", lambda: t.index(3))
    show("tuple index missing", lambda: t.index(9))
    show("tuple nope", lambda: t.nope())
    show("set union", lambda: sorted(st.union({5})))
    show("set update", lambda: (st.update([7]), sorted(st)))
    show("set issubset", lambda: st.issubset({1, 2, 7, 9}))
    show("set copy", lambda: sorted(st.copy()))
    show("frozenset union", lambda: sorted(fs.union({5})))
    show("frozenset copy is", lambda: fs.copy() is fs)
    show("frozenset add", lambda: fs.add(1))
    show("set add frozen name", lambda: st.add(fs))
    show("__class__()", lambda: (5).__class__("7"))
    show("__len__ tuple", lambda: t.__len__())
    show("__contains__ set", lambda: st.__contains__(1))
    big = 2 ** 80
    show("big bit_length", lambda: big.bit_length())
    return None


predicates()
counting()
encoding()
rounding()
lists()
int_str_sorts()
other_types()


print("-- unbound and arity")

show("int.bit_length(5)", lambda: int.bit_length(5))
show("int.bit_length(5, 1)", lambda: int.bit_length(5, 1))
show("int.bit_length()", lambda: int.bit_length())
show("float.hex(2.5)", lambda: float.hex(2.5))
show("float.is_integer(2.0)", lambda: float.is_integer(2.0))
show("int.conjugate(3)", lambda: int.conjugate(3))
show("int.as_integer_ratio(4)", lambda: int.as_integer_ratio(4))
show("int.__trunc__(4)", lambda: int.__trunc__(4))
show("float.__floor__(4.5)", lambda: float.__floor__(4.5))
show("(4.5).__ceil__()", lambda: (4.5).__ceil__())
show("(4).__sizeof__() > 0", lambda: (4).__sizeof__() > 0)
show("(4).__getnewargs__()", lambda: (4).__getnewargs__())
show("True.bit_length()", lambda: True.bit_length())
show("True.bit_length(1)", lambda: True.bit_length(1))
show("map", lambda: list(map(int.bit_length, [1, 255, 256])))
show("str.upper('a')", lambda: str.upper("a"))
m = (12).bit_length
show("bound m()", lambda: m())
show("bound m(1)", lambda: m(1))
show("is_integer kw", lambda: (2.0).is_integer(x=1))
for expr in ["int.bit_length()", "str.upper()", "list.append()", "int.__add__()", "dict.get()", "float.hex()", "set.add()", "int.to_bytes()", "bytes.hex()", "str.__len__()", "dict.fromkeys()"]:
    try:
        eval(expr)
        print(expr, "ok")
    except TypeError as e:
        print(expr, "|", e)
