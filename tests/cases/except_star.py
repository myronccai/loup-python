# except* (PEP 654): splitting a group across clauses, naked exceptions,
# re-raises and new exceptions combined as CPython's _PyExc_PrepReraiseStar
# combines them, nesting, else and finally, the handled exception, the
# type checks and the syntax errors.
import sys


def show(label, fn):
    try:
        result = fn()
        print(label, "-> returned", repr(result))
    except BaseException as e:
        print(label, "->", type(e).__name__, repr(e), "context:", repr(e.__context__))


def handled_all():
    log = []
    try:
        raise ExceptionGroup("eg", [ValueError(1), TypeError(2), ValueError(3)])
    except* ValueError as e:
        log.append(("V", repr(e), repr(sys.exception())))
    except* TypeError as e:
        log.append(("T", repr(e)))
    return log


def partial():
    try:
        raise ExceptionGroup("eg", [ValueError(1), KeyError(2)])
    except* ValueError as e:
        print("  handler", repr(e))


def naked_handled():
    try:
        raise ValueError("naked")
    except* ValueError as e:
        print("  handler", repr(e), type(e).__name__)
    return "done"


def naked_unhandled():
    try:
        raise KeyError("k")
    except* ValueError:
        print("  never")


def naked_reraise():
    try:
        raise ValueError("naked")
    except* ValueError:
        raise


def reraise_group():
    try:
        raise ExceptionGroup("eg", [ValueError(1), TypeError(2)])
    except* ValueError:
        raise


def raise_new():
    try:
        raise ExceptionGroup("eg", [ValueError(1), TypeError(2)])
    except* ValueError:
        raise KeyError("new")


def raise_new_and_rest():
    try:
        raise ExceptionGroup("eg", [ValueError(1), TypeError(2), OSError(3)])
    except* ValueError:
        raise KeyError("new")
    except* TypeError:
        raise


def two_new():
    try:
        raise ExceptionGroup("eg", [ValueError(1), TypeError(2)])
    except* ValueError:
        raise KeyError("a")
    except* TypeError:
        raise IndexError("b")


def nested():
    try:
        raise ExceptionGroup("outer", [ValueError(1), ExceptionGroup("inner", [TypeError(2), ValueError(3)])])
    except* ValueError as e:
        print("  V", repr(e))
    except* TypeError as e:
        print("  T", repr(e))


def nested_rest():
    try:
        raise ExceptionGroup("outer", [ValueError(1), ExceptionGroup("inner", [TypeError(2), ValueError(3)])])
    except* TypeError as e:
        print("  T", repr(e))


def tuple_types():
    try:
        raise ExceptionGroup("eg", [ValueError(1), TypeError(2), KeyError(3)])
    except* (ValueError, TypeError) as e:
        print("  VT", repr(e))
    except* LookupError as e:
        print("  L", repr(e))


def bad_type():
    try:
        raise ExceptionGroup("eg", [ValueError(1)])
    except* ExceptionGroup:
        pass


def bad_type2():
    try:
        raise ValueError(1)
    except* (ValueError, ExceptionGroup):
        pass


def not_exception_type():
    try:
        raise ValueError(1)
    except* int:
        pass


def else_finally():
    log = []
    try:
        log.append("body")
    except* ValueError:
        log.append("handler")
    else:
        log.append("else")
    finally:
        log.append("finally")
    try:
        raise ExceptionGroup("eg", [ValueError(1)])
    except* ValueError:
        log.append("handler2")
    else:
        log.append("else2")
    finally:
        log.append("finally2")
    return log


def finally_unhandled():
    try:
        raise ExceptionGroup("eg", [KeyError(1)])
    except* ValueError:
        pass
    finally:
        print("  finally runs")


def base_group():
    try:
        raise BaseExceptionGroup("beg", [KeyboardInterrupt(), ValueError(1)])
    except* ValueError as e:
        print("  V", repr(e))


def name_cleared():
    try:
        raise ExceptionGroup("eg", [ValueError(1)])
    except* ValueError as e:
        pass
    try:
        return e
    except NameError as err:
        return "NameError " + str(err)


def in_loop():
    out = []
    for i in range(3):
        try:
            if i == 1:
                raise ExceptionGroup("eg", [ValueError(i)])
            out.append(i)
        except* ValueError as e:
            out.append(("caught", e.exceptions[0].args))
    return out


def nested_try():
    try:
        try:
            raise ExceptionGroup("eg", [ValueError(1), TypeError(2)])
        except* ValueError as e:
            print("  inner V", repr(e))
    except* TypeError as e:
        print("  outer T", repr(e))


def with_notes():
    eg = ExceptionGroup("eg", [ValueError(1), TypeError(2)])
    eg.add_note("note")
    try:
        raise eg
    except* ValueError as e:
        print("  notes", e.__notes__)


def in_generator():
    # (A yield inside the try statement itself is deviation 46.)
    def gen():
        yield 1
        caught = None
        try:
            raise ExceptionGroup("eg", [ValueError(1)])
        except* ValueError as e:
            caught = repr(e)
        yield caught
    return list(gen())


def handler_context():
    found = None
    try:
        raise ExceptionGroup("eg", [ValueError(1)])
    except* ValueError as e:
        try:
            raise KeyError("inner")
        except KeyError as k:
            found = repr(k.__context__)
    return found


for name, fn in list(globals().items()):
    if callable(fn) and name != "show" and not name.startswith("_") and fn.__module__ == "__main__":
        show(name, fn)

for src in ["try:\n    pass\nexcept* ValueError:\n    pass\nexcept TypeError:\n    pass\n",
            "try:\n    pass\nexcept*:\n    pass\n",
            "for x in y:\n    try:\n        pass\n    except* ValueError:\n        break\n",
            "for x in y:\n    try:\n        pass\n    except* ValueError:\n        continue\n",
            "def f():\n    try:\n        pass\n    except* ValueError:\n        return 1\n",
            "try:\n    pass\nexcept *ValueError as e:\n    pass\n",
            "try:\n    pass\nexcept* ValueError, TypeError:\n    pass\n",
            "try:\n    pass\nexcept* (ValueError, TypeError) as e:\n    pass\n",
            "try:\n    pass\nexcept* ValueError:\n    for x in y:\n        break\n"]:
    try:
        compile(src, "<s>", "exec")
        print("compiles", repr(src[:50]))
    except SyntaxError as e:
        print("SyntaxError", e.msg, e.lineno)
