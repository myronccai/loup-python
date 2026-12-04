"""
    PEP 657 positions: the column ranges of traceback entries and the
    ~~~^^^ carets traceback prints under them, where CPython shows them and
    where it leaves them out.
"""
import contextlib
import os
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))


def show(label: str, fn: object) -> None:
    """
        Calls fn, which raises, and prints its formatted traceback with the
        directory of this file left out, then the positions of its entries.

        :param label: What the case shows.
        :param fn: A function of no arguments.
    """
    print("=====", label)
    try:
        fn()
    except BaseException as e:
        text = "".join(traceback.format_exception(e)).replace(HERE, "HERE")
        print(text, end="")
        summary = traceback.extract_tb(e.__traceback__)[1:]
        print([(f.name, f.lineno, f.end_lineno, f.colno, f.end_colno) for f in summary])
    return


class Plain:
    """
        An object with one attribute.
    """

    def __init__(self) -> None:
        """
            Sets the attribute.
        """
        self.attr = Plain if False else None
        return


def binop() -> object:
    a = 1
    b = "two"
    return a + b


def binop_nested() -> object:
    values = {"x": 1}
    return values["x"] * 2 + values["y"] * 3


def subscript() -> object:
    d = {"a": {}}
    return d["a"]["b"]


def call_result() -> object:
    def make() -> object:
        return None
    return make()(1)


def missing_attr() -> object:
    o = Plain()
    return o.attr.missing


def missing_method() -> object:
    text = "abc"
    return text.nomethod(1, 2)


def missing_method_kw() -> object:
    items = [3, 1, 2]
    return items.sorted(key=None)


def compare() -> object:
    left = 1
    right = "x"
    return left < right


def unary() -> object:
    s = "text"
    return -s


def name_error() -> object:
    total = 1
    return total + undefined_name_q


def aug_assign() -> None:
    counts = {}
    counts["k"] += 1
    return


def aug_attr() -> None:
    o = Plain()
    o.count += 1
    return


def assert_fails() -> None:
    x = 1
    assert x == 2
    return


def assert_message() -> None:
    x = 1
    assert x > 5, "too small"
    return


def for_not_iterable() -> None:
    n = 5
    for i in n:
        print(i)
    return


def multi_line() -> object:
    data = {"key": 1}
    return (data["key"] +
            data["other"])


def call_args() -> object:
    def inner(a: int, b: int) -> int:
        return a // b
    return inner(1,
                 0)


def whole_line() -> None:
    1 / 0
    return


def raise_stmt() -> None:
    raise ValueError("plain raise")


def non_ascii() -> object:
    word = "été"
    return word + 1


def lambda_call() -> object:
    f = lambda: 1 / 0
    return f()


def comprehension() -> object:
    return [1 / x for x in [0]]


def generator_expression() -> object:
    def consume(items: object) -> list:
        return [x for x in items]
    return consume(1 / x for x in [0])


def generator_body() -> object:
    def gen() -> object:
        yield 1
        yield {}["missing"]
    return list(gen())


def chained_call() -> object:
    return int("1").bit_length().nope


def deep() -> object:
    def level(n: int) -> int:
        if n == 0:
            return 1 // n
        return level(n - 1) + 1
    return level(2)


def with_exit() -> None:
    class Manager:
        def __enter__(self) -> object:
            return self

        def __exit__(self, *args: object) -> bool:
            raise KeyError("exit")
    with Manager():
        pass
    return


def delete_missing() -> None:
    d = {}
    del d["k"]
    return


def store_attr() -> None:
    class Frozen:
        def __setattr__(self, name: str, value: object) -> None:
            raise AttributeError(f"{name} is read-only")
    t = Frozen()
    t.x = 5
    return


def unpack() -> None:
    a, b = (1, 2, 3)
    return


def assert_parenthesized() -> None:
    a = 1
    assert (
        a > 2
    )
    return


def assert_multi_line() -> None:
    a = 1
    assert (
        a < 2 and
        a > 4
    ), "both"
    return


def assert_inner_parens() -> None:
    a = 1
    assert ((a) > (2))
    return


def assert_parens_apart() -> None:
    a = 1
    assert (a) > (2)
    return


def bad_except_type() -> None:
    try:
        1 / 0
    except 5:
        pass
    return


def star_naked() -> None:
    try:
        raise Exception(42)
    except* Exception:
        raise
    return


def star_naked_later() -> None:
    try:
        raise ValueError(1)
    except* TypeError:
        pass
    except* ValueError as e:
        x = e
        raise
    return


def star_naked_new() -> None:
    try:
        raise ValueError(1)
    except* ValueError:
        raise KeyError(2)
    return


def star_group() -> None:
    try:
        raise ExceptionGroup("g", [ValueError(1), TypeError(2)])
    except* ValueError:
        raise
    return


@contextlib.contextmanager
def managed() -> object:
    yield


@contextlib.asynccontextmanager
async def async_managed() -> object:
    yield


def through_contextmanager() -> None:
    with managed():
        with managed():
            raise_stmt()
    return


async def async_body() -> None:
    async with async_managed():
        raise_stmt()
    return


def through_async_contextmanager() -> None:
    coro = async_body()
    coro.send(None)
    return


for case in [binop, binop_nested, subscript, call_result, missing_attr, missing_method,
             missing_method_kw, compare, unary, name_error, aug_assign, aug_attr, assert_fails,
             assert_message, for_not_iterable, multi_line, call_args, whole_line, raise_stmt,
             non_ascii, lambda_call, comprehension, generator_expression, generator_body,
             chained_call, deep, with_exit, delete_missing, store_attr, unpack, assert_parenthesized,
             assert_multi_line, assert_inner_parens, assert_parens_apart, bad_except_type,
             star_naked, star_naked_later, star_naked_new, star_group, through_contextmanager,
             through_async_contextmanager]:
    show(case.__name__, case)
