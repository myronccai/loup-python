"""
    Traceback objects: __traceback__, sys.exc_info(), tb_next chains,
    types.TracebackType, re-raising, chaining and generator.throw().
"""
import sys
import types
import warnings


def entries(tb: types.TracebackType) -> list:
    """
        The (function, line) of each entry of a traceback.

        :param tb: The first entry.

        :returns: The list, outermost first.
    """
    out = []
    while tb is not None:
        out.append((tb.tb_frame.f_code.co_name, tb.tb_lineno))
        tb = tb.tb_next
    return out


def inner() -> None:
    raise ValueError("inner")


def middle() -> None:
    inner()


def outer() -> None:
    middle()


def show_basic() -> None:
    try:
        outer()
    except ValueError as e:
        tb = e.__traceback__
        print(type(tb).__name__, type(tb) is types.TracebackType)
        print(entries(tb))
        print(sys.exc_info()[2] is tb, sys.exception() is e)
        print(sys.exception().__traceback__ is tb)
        print(isinstance(tb.tb_lasti, int), isinstance(tb.tb_lineno, int))
        last = tb
        while last.tb_next is not None:
            last = last.tb_next
        print(last.tb_frame.f_code.co_name, last.tb_frame.f_code.co_filename == __file__)
        print(sorted(last.tb_frame.f_globals) == sorted(globals()))
    print(sys.exc_info(), sys.exception())
    return


def show_reraise() -> None:
    def fail() -> None:
        raise KeyError("k")

    def again() -> None:
        try:
            fail()
        except KeyError:
            raise

    def explicit() -> None:
        try:
            fail()
        except KeyError as e:
            raise e

    for fn in (again, explicit):
        try:
            fn()
        except KeyError as e:
            print(fn.__name__, entries(e.__traceback__))
    return


def show_chaining() -> None:
    try:
        try:
            {}["x"]
        except KeyError as e:
            raise ValueError("from") from e
    except ValueError as v:
        print(type(v.__cause__).__name__, v.__suppress_context__, type(v.__context__).__name__)
    try:
        try:
            1 / 0
        except ZeroDivisionError:
            raise TypeError("during")
    except TypeError as t:
        print(t.__cause__, t.__suppress_context__, type(t.__context__).__name__)
    try:
        try:
            1 / 0
        except ZeroDivisionError:
            raise TypeError("none") from None
    except TypeError as t:
        print(t.__cause__, t.__suppress_context__, type(t.__context__).__name__)
    try:
        try:
            raise OSError("a")
        finally:
            print("finally")
    except OSError as o:
        print("context in finally:", o.__context__)
    return


def show_construct() -> None:
    try:
        raise RuntimeError("x")
    except RuntimeError as e:
        tb = e.__traceback__
    made = types.TracebackType(None, tb.tb_frame, tb.tb_lasti, tb.tb_lineno)
    print(made.tb_next, made.tb_lineno == tb.tb_lineno, made.tb_frame is tb.tb_frame)
    made.tb_next = tb
    print(made.tb_next is tb)
    for bad in (5, made):
        try:
            tb.tb_next = bad
        except (TypeError, ValueError) as err:
            print(type(err).__name__, err)
    try:
        del made.tb_next
    except TypeError as err:
        print(type(err).__name__, err)
    try:
        types.TracebackType(None, None, 0, 1)
    except TypeError as err:
        print(type(err).__name__, err)
    e2 = ValueError("w").with_traceback(made)
    print(e2.__traceback__ is made)
    try:
        raise e2
    except ValueError as caught:
        print(entries(caught.__traceback__)[0][0], len(entries(caught.__traceback__)))
    e3 = KeyError("t")
    e3.__traceback__ = None
    try:
        e3.__traceback__ = 5
    except TypeError as err:
        print(type(err).__name__, err)
    try:
        del e3.__traceback__
    except TypeError as err:
        print(type(err).__name__, err)
    return


def gen():
    try:
        yield 1
    except ValueError as e:
        print("gen caught", entries(e.__traceback__))
        yield 2


def show_throw() -> None:
    g = gen()
    next(g)
    try:
        raise ValueError("thrown")
    except ValueError as e:
        tb = e.__traceback__
    print(g.throw(ValueError("again").with_traceback(tb)))
    g2 = gen()
    next(g2)
    with warnings.catch_warnings():
        # The (type, value, tb) form is deprecated.
        warnings.simplefilter("ignore", DeprecationWarning)
        try:
            g2.throw(ValueError, ValueError("x"), 5)
        except TypeError as err:
            print(type(err).__name__, err)
    return


def show_walk() -> None:
    def level(n: int) -> None:
        if n == 0:
            local_marker = "bottom"
            raise LookupError(local_marker)
        level(n - 1)

    try:
        level(3)
    except LookupError as e:
        # The entries of the frames that have returned (this frame's own
        # locals are still changing).
        tb = e.__traceback__.tb_next
        names = []
        while tb is not None:
            names.append((tb.tb_frame.f_code.co_name, sorted(tb.tb_frame.f_locals)))
            tb = tb.tb_next
        print(names)
    return


show_basic()
show_reraise()
show_chaining()
show_construct()
show_throw()
show_walk()
