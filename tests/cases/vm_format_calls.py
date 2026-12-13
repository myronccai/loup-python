# str.format through the paths the VM takes itself (up to two arguments,
# no keywords: vmStrFast), the cached simple formats (one or two fields put
# together, more joined), and everything they leave to the general reader:
# each against CPython.
import traceback


class Fmt:
    def __format__(self, spec):
        return "Fmt<" + spec + ">"

    def __str__(self):
        return "Fmt-str"

    def __repr__(self):
        return "Fmt-repr"


class BadFmt:
    def __format__(self, spec):
        return 5


class Boom:
    def __format__(self, spec):
        raise ValueError("boom " + spec)


class MyStr(str):
    def __str__(self):
        return "MyStr.__str__"


class MyInt(int):
    def __str__(self):
        return "MyInt.__str__"

    def __format__(self, spec):
        return "MyInt.__format__(" + spec + ")"


class Point:
    def __init__(self, x, y):
        self.x = x
        self.y = y


def simple():
    out = []
    for i in (0, 7, -12, 10 ** 20, 2 ** 64):
        out.append("{}-{}".format(i, i))
        out.append("<{}>".format(i))
    out.append("{}".format("text"))
    out.append("[{}]".format(""))
    out.append("{} {}".format(1.5, None))
    out.append("{}|{}".format(True, False))
    out.append("{!r} {!s}".format("a'b", "c"))
    out.append("{!r}".format(Fmt()))
    out.append("{}".format(Fmt()))
    out.append("{:x>4}".format(Fmt()))
    out.append("{}".format(MyStr("m")))
    out.append("{} {:>3}".format(MyInt(4), MyInt(5)))
    out.append("{:05d}|{:<4}|{:^7}".format(42, "ab", "mid"))
    out.append("{:.3f} {:e} {:%}".format(3.14159, 12345.678, 0.25))
    out.append("{:,} {:_x} {:#b}".format(1234567, 255, 5))
    out.append("{}{}{}{}".format(1, 2, 3, 4))
    out.append("a{}b{}c{}d".format("x", "y", "z"))
    out.append("{{}} {} {{x}}".format(1))
    out.append("".format())
    out.append("no fields".format(1, 2))
    out.append("{}".format(1, 2, 3))
    out.append("é{}ü{}".format("ß", "→"))
    return out


def general():
    out = []
    p = Point(1, 2)
    out.append("{0} {1} {0}".format("a", "b"))
    out.append("{x}-{y}".format(x=1, y=2))
    out.append("{0.x},{0.y}".format(p))
    out.append("{p.x}".format(p=p))
    out.append("{0[1]} {d[k]}".format([5, 6], d={"k": "v"}))
    out.append("{:{}}".format("w", 5))
    out.append("{:>{w}}".format("r", w=4))
    out.append("{} {} {}".format("three", "args", "here"))
    out.append("{a}{}".format(1, a=2))
    out.append("{x}".format_map({"x": "mapped"}))
    f = "<{}>".format
    out.append(f(9))
    out.append(str.format("{}+{}", 1, 2))
    out.append(MyStr("{}!").format(3))
    out.append(list(map("{}#".format, range(3))))
    return out


def local_bad():
    class Inner:
        def __format__(self, spec):
            return None

    return Inner()


def errors():
    out = []
    cases = [
        lambda: "{} {}".format(1),
        lambda: "{}".format(),
        lambda: "{0}{}".format(1, 2),
        lambda: "{}{0}".format(1, 2),
        lambda: "{".format(1),
        lambda: "}".format(1),
        lambda: "{!x}".format(1),
        lambda: "{:d}".format("s"),
        lambda: "{:q}".format(1),
        lambda: "{}".format(BadFmt()),
        lambda: "{:>3}".format(Boom()),
        lambda: "{x}".format(1),
        lambda: "{:,s}".format("a"),
        lambda: "x{".format(1),
        lambda: "a{b".format(1),
        lambda: "{}".format(local_bad()),
        lambda: format(BadFmt()),
    ]
    for c in cases:
        try:
            out.append(c())
        except Exception as e:
            out.append((type(e).__name__, str(e)))
    return out


def raised_where():
    try:
        "{:z}".format(Boom())
    except ValueError:
        return [f.name for f in traceback.extract_tb(__import__("sys").exc_info()[2])]
    return None


def many_formats():
    # More distinct formats than the cache keeps: each still right.
    out = []
    for i in range(300):
        fmt = "f" + str(i) + ":{}"
        out.append(fmt.format(i))
    return [out[0], out[150], out[299], len(set(out))]


def loops():
    rows = []
    for i in range(5):
        rows.append("{}:{}".format(i, i * i))
    names = ["a", "bb", "ccc"]
    return [rows, ["<{}>".format(n) for n in names], "-".join("{}".format(k) for k in range(4))]


class FStr(str):
    def __format__(self, spec):
        return "FStr!" + spec


def fstrings():
    out = []
    a = "α"
    b = 22
    c = 3.5
    out.append(f"{a}{b}")
    out.append(f"{a}-{b}")
    out.append(f"<{b}>")
    out.append(f"{a}-{b}-{c}")
    out.append(f"{a}{b}{c}{a}{b}")
    out.append(f"{a!r}|{b:>4}")
    out.append(f"{''}{b}")
    out.append(f"{b}{''}")
    out.append(f"{FStr('x')}-{b}")
    out.append(f"{FStr('x'):sp}")
    out.append(f"{Fmt()}{Fmt()!s}")
    out.append(f"{f'{b}'}{a}")
    out.append([f"{i}:{i * i}" for i in range(4)])
    try:
        out.append(f"{b}{BadFmt()}")
    except TypeError as e:
        out.append(("TypeError", str(e)))
    return out


print("fstrings", fstrings())
print("simple", simple())
print("general", general())
print("errors", errors())
print("raised where", raised_where())
print("many formats", many_formats())
print("loops", loops())
