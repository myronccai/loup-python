# inspect.signature of builtins: their __text_signature__ is CPython's, for
# builtin functions, the methods of builtin types (bound and unbound) and
# the types themselves; a class's comes from type's getset, which reads a
# "Name(...)\n--\n\n" docstring and ignores the class's own attribute.
import binascii
import inspect
import math
import sys
import time


def show(label: str, obj: object) -> None:
    """
        Prints obj's __text_signature__ and inspect.signature.

        :param label: What obj is.
        :param obj: The callable.
    """
    try:
        text = obj.__text_signature__
    except AttributeError:
        text = "<no __text_signature__>"
    try:
        sig = str(inspect.signature(obj))
    except (ValueError, TypeError) as e:
        sig = type(e).__name__ + ": " + str(e)
    print(label, "|", text, "|", sig)
    return


show("len", len)
show("print", print)
show("str.join", str.join)
show("'a'.join", "a".join)
show("int.__pow__", int.__pow__)
show("(1).__pow__", (1).__pow__)
show("dict.fromkeys", dict.fromkeys)
show("list.append", list.append)
show("object.__init__", object.__init__)
show("int.__new__", int.__new__)
show("object", object)
show("classmethod", classmethod)
show("staticmethod", staticmethod)
show("int", int)
show("math.copysign", math.copysign)
show("time.sleep", time.sleep)
show("sys.getsizeof", sys.getsizeof)
show("binascii.hexlify", binascii.hexlify)


class Plain:
    pass


class Documented:
    "Documented(x, y=1)\n--\n\nA class with a signature in its docstring."


class BlankFirst:
    "BlankFirst(x)\n\n--\n\nA blank line before the marker: no signature."


class OwnAttr:
    __text_signature__ = "(a, b)"


class SubInt(int):
    pass


show("Plain", Plain)
show("Documented", Documented)
show("BlankFirst", BlankFirst)
show("OwnAttr", OwnAttr)
show("SubInt", SubInt)
print("Documented doc", repr(Documented.__doc__))
print("type getset", type.__dict__["__text_signature__"].__get__(object), type.__dict__["__text_signature__"].__get__(Documented))

# Builtins' docstrings are CPython's, without the signature that
# __text_signature__ holds: builtin functions, methods (bound and unbound),
# slot wrappers, class and static methods, types, exceptions and the
# functions of builtin modules; a class written in Python has its own.
print("docs", repr(len.__doc__), repr(max.__doc__.splitlines()[0]), repr(print.__doc__.splitlines()[0]))
print("method docs", repr(list.append.__doc__), repr([].append.__doc__), repr(int.__add__.__doc__),
      repr(dict.fromkeys.__doc__), repr(str.maketrans.__doc__.splitlines()[0]))
print("type docs", repr(int.__doc__.splitlines()[0]), repr(object.__doc__), repr(type(None).__doc__),
      repr(ValueError.__doc__), repr(range.__doc__.splitlines()[0]))
print("module docs", repr(math.sqrt.__doc__), repr(binascii.crc32.__doc__), repr(sys.getrecursionlimit.__doc__.splitlines()[0]))
print("getdoc", repr(inspect.getdoc(len)), repr(inspect.getdoc(SubInt)[:20]), repr(SubInt.__doc__), repr(Plain.__doc__))
