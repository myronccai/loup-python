# getattr(obj, name, default) and hasattr(obj, name) on an instance that
# lacks the attribute answer without the whole lookup
# (Interp.vmInstMiss); everything that can still give the name a value
# takes the lookup.
class Base:
    kind = "base"

    def method(self):
        return "method"


class Plain(Base):
    def __init__(self):
        self.own = 1


p = Plain()
print(getattr(p, "missing", "dflt"), hasattr(p, "missing"), getattr(p, "own", 0), getattr(p, "kind", 0))
print(getattr(p, "method", None)(), hasattr(p, "method"), hasattr(p, "own"), getattr(p, "missing", None))

# Given a value after a miss: on the instance, its class, a base, by
# setattr, through the class's __dict__ of a new base.
p.later = 2
Plain.on_class = 3
Base.on_base = 4
setattr(p, "set_later", 5)
print([getattr(p, n, "-") for n in ("later", "on_class", "on_base", "set_later")])
del Plain.on_class
del p.later
print(getattr(p, "on_class", "gone"), hasattr(p, "later"), getattr(p, "on_base", "-"))


class Extra:
    extra = "from Extra"


Plain.__bases__ = (Extra,)
print(getattr(p, "extra", "-"), getattr(p, "kind", "no kind now"), hasattr(p, "method"))
Plain.__bases__ = (Base,)
print(getattr(p, "extra", "gone again"), getattr(p, "kind", "-"))


# __getattr__ on the class or a base, added and removed later.
class Hooked:
    def __getattr__(self, name):
        if name == "boom":
            raise KeyError(name)
        if name.startswith("no_"):
            raise AttributeError(name)
        return "hook:" + name


class HookedChild(Hooked):
    pass


h = HookedChild()
print(getattr(h, "anything", "-"), hasattr(h, "no_such"), getattr(h, "no_such", "dflt"))
try:
    getattr(h, "boom", None)
except KeyError as e:
    print("KeyError", e)
try:
    hasattr(h, "boom")
except KeyError as e:
    print("KeyError", e)


class Later:
    pass


lt = Later()
print(getattr(lt, "x", "miss"))
Later.__getattr__ = lambda self, name: "late hook " + name
print(getattr(lt, "x", "miss"), hasattr(lt, "y"))
del Later.__getattr__
print(getattr(lt, "x", "miss"), hasattr(lt, "y"))


# __getattribute__ decides everything.
class Gate:
    def __getattribute__(self, name):
        if name == "secret":
            return "let in"
        raise AttributeError(name)


g = Gate()
print(getattr(g, "secret", "-"), getattr(g, "other", "-"), hasattr(g, "secret"), hasattr(g, "other"))


# Properties: a value, an AttributeError (the default), another error.
class Props:
    @property
    def good(self):
        return "good"

    @property
    def missing_inside(self):
        return self.nothing_here

    @property
    def bad(self):
        raise ValueError("bad property")


pr = Props()
print(getattr(pr, "good", "-"), getattr(pr, "missing_inside", "dflt"), hasattr(pr, "missing_inside"))
try:
    getattr(pr, "bad", None)
except ValueError as e:
    print("ValueError", e)


# __slots__, set and unset; a __dict__ slot; a replaced __dict__.
class Slotted:
    __slots__ = ("a", "b")


s = Slotted()
s.a = 1
print(getattr(s, "a", "-"), getattr(s, "b", "unset"), hasattr(s, "b"), getattr(s, "c", "no slot"), hasattr(s, "c"))


class SlottedDict:
    __slots__ = ("a", "__dict__")


sd = SlottedDict()
sd.free = "in the dict"
print(getattr(sd, "free", "-"), getattr(sd, "a", "unset"), getattr(sd, "zzz", "miss"))


class Swapped:
    pass


sw = Swapped()
sw.__dict__ = {"from_dict": 1}
print(getattr(sw, "from_dict", "-"), hasattr(sw, "nope"), getattr(sw, "nope", "miss"))


# Exceptions' fields have values even when never set.
e1 = StopIteration()
e2 = OSError(2, "No such file")
e3 = AttributeError("msg")
e4 = ImportError("mod")
print(getattr(e1, "value", "-"), getattr(e2, "filename", "-"), getattr(e2, "errno", "-"), getattr(e3, "name", "-"), getattr(e3, "obj", "-"))
print(getattr(e4, "msg", "-"), getattr(e4, "path", "-"), getattr(e1, "missing", "miss"), hasattr(e1, "args"))


class MyError(Exception):
    pass


print(getattr(MyError("x"), "args", "-"), getattr(MyError(), "nothing", "miss"), getattr(MyError(), "__cause__", "-"))


# Subclasses of builtins: the builtin's attributes and methods.
class MyInt(int):
    pass


class MyList(list):
    pass


print(getattr(MyInt(5), "real", "-"), getattr(MyInt(5), "nope", "miss"), hasattr(MyList(), "append"), hasattr(MyList(), "nope"))


# Dunder names: the class and dict of every object, pickling, and a
# __dict__ of a class that has none.
print(getattr(p, "__class__", None) is Plain, hasattr(p, "__dict__"), hasattr(p, "__reduce_ex__"), getattr(p, "__nothing__", "miss"))
print(hasattr(s, "__dict__"), hasattr(object(), "__dict__"), getattr(p, "__module__", "-"), hasattr(p, "__weakref__"))

# Not an instance; a name that is not a str.
print(getattr(Plain, "missing", "cls miss"), getattr(1, "real", "-"), getattr("s", "nope", "str miss"), hasattr(len, "__call__"))
try:
    getattr(p, 1, None)
except TypeError as e:
    print("TypeError", e)
try:
    hasattr(p, None)
except TypeError as e:
    print("TypeError", e)


# On classes: builtin types' getset and member descriptors (looked up
# through every class of the MRO, PyRuntime.builtinDescriptor), a class's
# own attributes and its bases', and misses.
class MyIntClass(int):
    pass


print(hasattr(int, "real"), getattr(MyIntClass, "real", None) is getattr(int, "real", None), getattr(MyIntClass, "nope", "miss"))
print(hasattr(slice, "start"), hasattr(StopIteration, "value"), hasattr(MyError, "args"), hasattr(type, "__mro__"), hasattr(object, "real"))
print(getattr(Plain, "kind", "-"), getattr(Plain, "missing", "miss"), hasattr(Plain, "real"), hasattr(MyIntClass, "numerator"), hasattr(MyList, "start"))
print(getattr(MyIntClass, "real", None).__get__(MyIntClass(7)), getattr(range, "stop", None).__get__(range(3)), getattr(OSError, "errno", None).__get__(OSError(5, "x")))
