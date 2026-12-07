# lanes: native
# (Under `loup run`, the Loup interpreter's own stack overflows first,
# usersguide/loup-notes.md #29.)
# A Python call that native code makes (an object's __call__, a property,
# __getattr__, a builtin calling back, an lru_cache wrapper) nests the
# interpreter on the native stack. With the recursion limit out of the way,
# recursing that way raises RecursionError "Stack overflow (used N kB)"
# when the stack runs low, as CPython 3.15 measures its C stack, and the
# program carries on. (CPython runs a property's getter as an inlined
# Python frame, which reaches the recursion limit instead: only the
# exception is shown for it.)
import functools
import sys

sys.setrecursionlimit(1000000)


def attempt(label: str, call: object, stack: bool = True) -> None:
    """
        Prints whether call() ran out of stack.

        :param label: What recurses.
        :param call: A function of no arguments.
        :param stack: Whether to show that the message names the stack.
    """
    try:
        call()
    except RecursionError as e:
        if stack:
            print(label, "RecursionError", str(e).startswith("Stack overflow (used "))
        else:
            print(label, "RecursionError")
        return
    print(label, "returned")
    return


class Caller:
    def __call__(self, n: int) -> int:
        result = caller(n + 1)
        return result


caller = Caller()


class Prop:
    @property
    def value(self) -> int:
        result = self.value
        return result


class Missing:
    def __getattr__(self, name: str) -> object:
        result = getattr(self, name + "x")
        return result


def via_map(n: int) -> list:
    result = list(map(via_map, [n + 1]))
    return result


@functools.lru_cache
def fib(n: int) -> int:
    if n <= 1:
        return n
    result = fib(n - 1) + fib(n - 2)
    return result


attempt("__call__", lambda: caller(0))
attempt("property", lambda: Prop().value, stack=False)
attempt("__getattr__", lambda: Missing().a)
attempt("map", lambda: via_map(0))
attempt("lru_cache", lambda: fib(1000000))
print("fib(300) after", fib(300) % 1000003)
attempt("__call__ again", lambda: caller(0))


def deep_model(depth: int) -> object:
    """
        Parses an element declaration whose content model nests `depth`
        groups: pyexpat converts it recursively (conv_content_model).

        :param depth: The nesting.

        :returns: The model's name, or the parse's result.
    """
    import pyexpat
    data = b"<!DOCTYPE root [<!ELEMENT root " + b"(a, " * depth + b"a" + b")" * depth + b">]><root/>"
    parser = pyexpat.ParserCreate()
    models = []
    parser.ElementDeclHandler = lambda name, model: models.append(model[0])
    result = parser.Parse(data, True)
    return (result, models)


print("content model 1000", deep_model(depth=1000))
try:
    deep_model(depth=500000)
except RecursionError as e:
    print("content model 500000 RecursionError", str(e).startswith("Stack overflow (used "),
          str(e).endswith(" in conv_content_model"))
print("done")
