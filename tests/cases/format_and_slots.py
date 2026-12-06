# Format specs, *value errors, dict view comparisons, the ordering slots
# of builtin types and object.__init__'s argument checks, as in CPython
# 3.15.


def show(label, fn):
    try:
        print(label, repr(fn()))
    except Exception as e:
        print(label, type(e).__name__, e)


# --- format specs: grouping characters against the presentation type
show("comma int", lambda: format(1234567, ","))
show("under hex", lambda: format(0xABCDEF, "_x"))
show("comma hex", lambda: format(255, ",x"))
show("under bin", lambda: format(255, "_b"))
show("comma n", lambda: format(1234, ",n"))
show("comma str", lambda: format("abc", ","))
show("comma float", lambda: format(1234.5, ",.2f"))
show("frac group", lambda: format(1234.56789, ",._f"))
show("frac default", lambda: format(1.23456789, "._f"))
show("frac n", lambda: format(1.5, ".2_n"))
# '0' after an explicit fill starts the width
show("fill zero", lambda: format(5, "x<05"))
show("zero fill", lambda: format(-5, "05"))
show("zero str", lambda: format("ab", "05"))
show("zero str right", lambda: format("ab", ">05"))
# string format specifier checks
show("str alt", lambda: format("a", "#"))
show("str eq", lambda: format("a", "=5"))
show("str z", lambda: format("a", "z"))
# 'c' refuses a sign and '#'
show("char", lambda: format(65, "c"))
show("char width", lambda: format(65, "3c"))
show("char sign", lambda: format(65, "+c"))
show("char alt", lambda: format(65, "#c"))

# --- *value must be an iterable


def f(*a):
    return a


show("star call", lambda: f(*1))
show("star list", lambda: [*1])
show("star tuple", lambda: (*1,))
show("star set", lambda: {*1})
show("star ok", lambda: [*"ab", *range(2)])

# --- dict views compared with sets and views
d = {"a": 1, "b": 2}
print("keys eq", d.keys() == {"a", "b"}, d.keys() < {"a", "b", "c"}, d.keys() >= {"a"})
print("items eq", d.items() == {("a", 1), ("b", 2)}, d.items() <= {("a", 1), ("b", 2), ("c", 3)})
print("unhashable values", {"a": []}.items() == {"a": []}.items(), {"a": [1]}.items() <= {"a": [1], "b": 2}.items())
print("views", d.keys() == {"b": 0, "a": 0}.keys(), d.values() == d.values(), d.keys() != {"a"})

# --- the ordering slots of builtin types called directly
print("int lt", int.__lt__(1, 2), int.__lt__(1, "a"), int.__lt__(1, 2.5))
print("float lt", float.__lt__(1.0, 2), float.__ge__(1.0, "x"))
print("complex lt", complex.__lt__(1j, 2j), complex.__eq__(1j, 1j))
print("str lt", str.__lt__("a", "b"), str.__lt__("a", 1))
print("list lt", list.__lt__([1], [2]), list.__lt__([1], (2,)))
print("tuple ge", tuple.__ge__((1,), (1,)), tuple.__ge__((1,), [1]))
show("order mixed", lambda: 1j < 2j)

# --- object.__init__ and object.__new__ argument checks


class Plain:
    pass


class OwnInit:
    def __init__(self, *args):
        self.args = args


class OwnNew:
    def __new__(cls, *args):
        return super().__new__(cls)


show("plain args", lambda: Plain(1))
show("own init", lambda: OwnInit(1, 2).args)
show("own new", lambda: type(OwnNew(1)).__name__)
show("object init extra", lambda: object.__init__(Plain(), 1))
show("object init own new", lambda: object.__init__(OwnNew(), 1))
show("list init foreign", lambda: list.__init__({}, [1]))
show("dict init foreign", lambda: dict.__init__([], {}))
