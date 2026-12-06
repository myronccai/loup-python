class AppError(Exception):
    pass


class DbError(AppError):
    def __init__(self, table, msg):
        super().__init__(f"{table}: {msg}")
        self.table = table


def risky(n):
    if n == 0:
        raise ValueError("zero")
    if n == 1:
        raise DbError("users", "locked")
    if n == 2:
        return 1 / 0
    if n == 3:
        return [][5]
    if n == 4:
        return {}["k"]
    if n == 5:
        return int("abc")
    if n == 6:
        return undefined_name
    if n == 7:
        return "a" + 1
    if n == 8:
        return None.attr
    return n


for i in range(10):
    try:
        print(i, risky(i))
    except AppError as e:
        print(i, "AppError", type(e).__name__, e, e.table, e.args)
    except (ZeroDivisionError, IndexError) as e:
        print(i, "arith/index", type(e).__name__, e)
    except Exception as e:
        print(i, type(e).__name__, e)


def finally_order():
    log = []
    try:
        try:
            log.append("try")
            raise RuntimeError("inner")
        except RuntimeError:
            log.append("except")
            raise
        finally:
            log.append("finally")
    except RuntimeError as e:
        log.append(f"outer {e}")
    else:
        log.append("else")
    return log


print(finally_order())


def return_in_finally():
    try:
        return "try"
    finally:
        print("finally runs")


print(return_in_finally())


def chained():
    try:
        {}["x"]
    except KeyError as e:
        raise ValueError("converted") from e


try:
    chained()
except ValueError as e:
    print(repr(e), repr(e.__cause__))

try:
    try:
        raise TypeError("first")
    except TypeError:
        raise KeyError("second")
except KeyError as e:
    print(repr(e), repr(e.__context__))


class Resource:
    def __init__(self, name):
        self.name = name

    def __enter__(self):
        print("enter", self.name)
        return self

    def __exit__(self, exc_type, exc, tb):
        print("exit", self.name, exc_type.__name__ if exc_type else None)
        return exc_type is KeyError


with Resource("a") as r1, Resource("b") as r2:
    print("body", r1.name, r2.name)

with Resource("suppress"):
    raise KeyError("hidden")
print("after suppressed")

try:
    with Resource("propagate"):
        raise ValueError("visible")
except ValueError as e:
    print("propagated", e)


# A with statement looks up __exit__, then __enter__, on the manager's type
# (not the instance) before calling __enter__; a missing one is a TypeError
# naming the type by its qualified name, suggesting `async with` when the
# type has both asynchronous methods.
class EnterOnly:
    def __enter__(self):
        print("entered EnterOnly")


class AsyncOnly:
    async def __aenter__(self): ...
    async def __aexit__(self, *a): ...


class AenterOnly:
    async def __aenter__(self): ...


class ExitOnly:
    def __exit__(self, *a): ...


class OnInstance:
    pass


class ManagerMeta(type):
    def __enter__(cls):
        return cls.__name__

    def __exit__(cls, *a):
        return None


class ManagedClass(metaclass=ManagerMeta):
    pass


def local_manager():
    class Local:
        def __exit__(self, *a): ...
    return Local()


on_instance = OnInstance()
on_instance.__enter__ = lambda: None
on_instance.__exit__ = lambda *a: None
for label, mgr in [("object", object()), ("int", 1), ("EnterOnly", EnterOnly()), ("AsyncOnly", AsyncOnly()),
                   ("AenterOnly", AenterOnly()), ("ExitOnly", ExitOnly()), ("local", local_manager()),
                   ("instance attrs", on_instance), ("class", ManagedClass), ("instance", ManagedClass())]:
    try:
        with mgr as got:
            print("with", label, "->", got)
    except TypeError as e:
        print("with", label, "->", e)

try:
    assert 1 == 2, "math is broken"
except AssertionError as e:
    print("assert:", e)

try:
    raise StopIteration
except Exception as e:
    print(type(e).__name__, repr(e), str(e) == "")

e = ValueError("a", 1)
print(e.args, str(e), repr(e))
print(issubclass(KeyError, LookupError), issubclass(ZeroDivisionError, ArithmeticError))
print(isinstance(FileNotFoundError(), OSError))


def deep(n):
    return deep(n + 1)


try:
    deep(0)
except RecursionError as e:
    print("recursion:", e)

x = 5
try:
    del x
    print(x)
except NameError as e:
    print(e)


def unbound():
    print(y)
    y = 1


try:
    unbound()
except UnboundLocalError as e:
    print(e)

try:
    a, b = [1, 2, 3]
except ValueError as e:
    print(e)

try:
    a, b, c = [1, 2]
except ValueError as e:
    print(e)


def kw(a, b, *, c):
    return a + b + c


for args, kwargs in [((1,), {}), ((1, 2, 3), {}), ((1, 2), {"c": 3, "d": 4}), ((1, 2), {"a": 1, "c": 3}), ((1, 2), {})]:
    try:
        print(kw(*args, **kwargs))
    except TypeError as e:
        print("TypeError:", e)


# Exception fields are members: deleting one leaves None (a numeric one
# cannot be deleted), and args takes any iterable.
member_cases = [(SyntaxError, ('m',), n) for n in ['msg', 'filename', 'lineno', 'offset', 'end_lineno', 'end_offset', 'text', 'print_file_and_line', '_metadata']]
member_cases += [(ImportError, ('m',), n) for n in ['msg', 'name', 'path', 'name_from']]
member_cases += [(SystemExit, (1,), 'code'), (StopIteration, (), 'value'), (NameError, ('m',), 'name'),
          (AttributeError, ('m',), 'name'), (AttributeError, ('m',), 'obj'),
          (UnicodeDecodeError, ('utf-8', b'\xff', 0, 1, 'r'), 'reason'),
          (UnicodeDecodeError, ('utf-8', b'\xff', 0, 1, 'r'), 'start'),
          (StopAsyncIteration, (), 'value'), (KeyError, (), 'args')]
member_cases += [(OSError, (2, 'm'), n) for n in ['errno', 'strerror', 'filename', 'filename2', 'characters_written']]
for cls, cargs, name in member_cases:
    e = cls(*cargs)
    before = getattr(e, name, "MISSING")
    try:
        setattr(e, name, 42)
        mid = getattr(e, name)
        delattr(e, name)
        after = getattr(e, name, "MISSING")
    except Exception as ex:
        after = f"{type(ex).__name__}: {ex}"
        mid = None
    try:
        delattr(e, name)
        again = getattr(e, name, "MISSING")
    except Exception as ex:
        again = f"{type(ex).__name__}: {ex}"
    print(cls.__name__, name, repr(before), mid, repr(after), repr(again))


class SubSyntaxError(SyntaxError):
    pass


se = SubSyntaxError("x")
se.msg = 3
del se.msg
print("sub", se.msg)
