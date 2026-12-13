# Reads of __slots__ members through the VM's attribute read
# (vmPropGetter, slotMemberFor): set, unset, deleted, inherited, and the
# class attributes and hooks that come before or after the member.


def show(label, fn):
    try:
        print(label, fn())
    except Exception as e:
        print(label, type(e).__name__, e)
    return None


class S:
    __slots__ = ("a", "b")

    def __init__(self):
        self.a = 1

    def get_a(self):
        return self.a

    def get_b(self):
        return self.b


s = S()
show("set", lambda: s.a)
show("set, in a method", s.get_a)
show("unset", lambda: s.b)
show("unset, in a method", s.get_b)
s.b = 2
show("then set", s.get_b)
del s.b
show("deleted", s.get_b)
for i in range(3):
    s.a = i
    show("in a loop", s.get_a)


class Sub(S):
    __slots__ = ("c",)

    def __init__(self):
        super().__init__()
        self.c = 3

    def get_c(self):
        return self.c


u = Sub()
show("inherited", u.get_a)
show("own", u.get_c)
show("inherited unset", u.get_b)


class WithDict(S):
    pass


w = WithDict()
w.extra = 5
show("with a __dict__", lambda: (w.a, w.extra, sorted(w.__dict__)))
w.__dict__["a"] = 99
show("__dict__ entry of a slot's name", lambda: w.a)


class Getattr:
    __slots__ = ("x",)

    def __getattr__(self, name):
        return "getattr " + name

    def get_x(self):
        return self.x


g = Getattr()
show("unset, __getattr__", g.get_x)
g.x = 1
show("set, __getattr__", g.get_x)


class PropOver(S):
    def __init__(self):
        self.b = 2

    @property
    def a(self):
        return "property"


show("a property over the slot", lambda: PropOver().a)


class PlainOver(S):
    b = "class attribute"


show("a class attribute over the slot", lambda: PlainOver().b)


class Alias:
    __slots__ = ("x",)


Alias.y = Alias.x
al = Alias()
al.x = 7
show("the member under another name", lambda: (al.y, al.x))


class Descr:
    def __get__(self, obj, objtype=None):
        return "descriptor"


class Shadowed(S):
    a = Descr()


show("a non-data descriptor over the slot", lambda: Shadowed().a)


class Other:
    __slots__ = ("a",)


show("another class's member", lambda: S.a.__get__(Other()))
show("member repr", lambda: (repr(S.a), type(S.a).__name__))


class Same(S):
    __slots__ = ()

    def get_both(self):
        return (self.a, self.b)


o1 = S()
o1.b = 4
o1.__class__ = Same
show("after __class__ assignment", lambda: (o1.get_both(), type(o1).__name__))
S.a = property(lambda self: "replaced")
show("the member replaced on the class", lambda: (s.a, u.a))
