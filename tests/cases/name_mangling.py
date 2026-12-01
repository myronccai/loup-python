# Private names (__x) inside a class are mangled to _Class__x everywhere in
# the class body: assignments, attributes, defs, parameters, imports,
# except and match targets, comprehensions, lambdas and f-strings.
class Base:
    __secret = "base"

    def reveal(self):
        return self.__secret


class Child(Base):
    __secret = "child"

    def reveal_child(self):
        return self.__secret


c = Child()
print(c.reveal(), c.reveal_child(), sorted(k for k in vars(Child) if "secret" in k))
print(Base._Base__secret, Child._Child__secret)


class C:
    def __m(self, __p, *__a, __k=1, **__kw):
        return __p, __a, __k, __kw

    def call(self):
        return self.__m(1, 2, _C__k=3, x=4)

    def lam(self):
        f = lambda __q=5: __q
        return f(), [__i * 2 for __i in range(3)], (__w := 7), __w

    def fstr(self):
        __v = 9
        return f"{__v} {self.__m.__name__}"

    @staticmethod
    def __st():
        return "static"

    def us(self):
        return C.__st(), self._C__st()

    class __Inner:
        __y = 1

        def get(self):
            return self.__y

    def inner(self):
        return self.__Inner().get(), type(self.__Inner()).__name__, self.__Inner.__qualname__

    __ann: int = 3

    def __call__(self):
        return "dunder names are not mangled"

    def exc(self):
        try:
            raise ValueError("v")
        except ValueError as __e:
            return str(__e)

    def glob(self):
        global __gv
        __gv = 11
        return _C__gv

    def match(self, v):
        match v:
            case [__h, *__t]:
                return __h, __t
            case {"k": __val, **__rest}:
                return __val, __rest

    from os import path as __path

    def imported(self):
        return self.__path.__name__


o = C()
print(o.call(), o.lam(), o.fstr(), o.us())
print(o.inner(), o(), o.exc(), o.glob())
print(o.match([1, 2, 3]), o.match({"k": 1, "z": 2}), o.imported())
print(C.__annotations__, C._C__m.__name__, C._C__m.__qualname__)
print(sorted(k for k in vars(C) if k.startswith("_C")))


class _:
    __z = 1


class __A:
    __w = 1


print([k for k in vars(_) if "z" in k], [k for k in vars(__A) if k.endswith("__w")])
try:
    o._C__m(1, __k=2)
except TypeError as e:
    print("TypeError", e)


def outer():
    class Local:
        __n = 1

        def g(self):
            return self.__n
    return Local().g(), [k for k in vars(Local) if k.endswith("__n")]


print(outer())
print(hasattr(o, "__m"), hasattr(o, "_C__m"), getattr(o, "_C__ann"))
