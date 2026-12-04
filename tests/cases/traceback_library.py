"""
    The traceback module and its users, on real traceback objects:
    StackSummary, FrameSummary, TracebackException, walk_tb, extract_tb,
    format_exception, print_exc, format_exc, exception groups and notes,
    logging.exception, unittest failure output and warnings' source lines.
"""
import io
import logging
import os
import sys
import traceback
import unittest
import warnings

HERE = os.path.dirname(os.path.abspath(__file__))


def clean(text: str) -> str:
    """
        The text with this file's directory left out.

        :param text: Formatted output.

        :returns: The cleaned text.
    """
    cleaned = text.replace(HERE, "HERE")
    return cleaned


def a() -> None:
    b()
    return


def b() -> None:
    c = 1
    raise ValueError("deep %d" % c)


def module_apis() -> None:
    try:
        a()
    except ValueError as e:
        for frame, lineno in traceback.walk_tb(e.__traceback__):
            print("walk", frame.f_code.co_name, lineno)
        summary = traceback.extract_tb(e.__traceback__)
        print([(f.name, f.lineno, f.line, f.colno, f.end_colno) for f in summary])
        print(type(summary).__name__, len(summary), summary[-1].name)
        print(traceback.format_exception_only(e))
        print(clean("".join(traceback.format_tb(e.__traceback__))), end="")
        print(clean(traceback.format_exc()), end="")
        out = io.StringIO()
        traceback.print_exc(file=out)
        print(clean(out.getvalue()) == clean(traceback.format_exc()))
        te = traceback.TracebackException.from_exception(e, capture_locals=True)
        print(te.exc_type_str, str(te), len(te.stack))
        # The frames that have returned (a frame without locals has None).
        print([sorted(f.locals or {}) for f in te.stack[1:]])
        stack = traceback.StackSummary.extract(traceback.walk_tb(e.__traceback__), lookup_lines=True)
        print(clean("".join(stack.format())), end="")
        frame_summary = traceback.FrameSummary("file.py", 3, "func", line="x = 1")
        print(frame_summary, frame_summary.line, frame_summary.lineno)
    return


def chains_and_groups() -> None:
    try:
        try:
            {}["key"]
        except KeyError as err:
            raise RuntimeError("wrapped") from err
    except RuntimeError as e:
        print(clean("".join(traceback.format_exception(e))), end="")
        print(traceback.format_exception(e, chain=False)[-1], end="")
    eg = ExceptionGroup("several", [ValueError("one"), TypeError("two")])
    eg.add_note("a note")
    try:
        raise eg
    except ExceptionGroup as e:
        print(clean("".join(traceback.format_exception(e))), end="")
        print(clean("".join(traceback.format_exception(e, max_group_width=1))), end="")
    return


def logging_exception() -> None:
    stream = io.StringIO()
    logger = logging.getLogger("tbtest")
    handler = logging.StreamHandler(stream)
    handler.setFormatter(logging.Formatter("%(levelname)s %(message)s"))
    logger.addHandler(handler)
    logger.propagate = False
    try:
        int("nope")
    except ValueError:
        logger.exception("could not parse")
    print(clean(stream.getvalue()), end="")
    return


class Failing(unittest.TestCase):
    """
        Tests that fail in different ways.
    """

    def test_assert(self) -> None:
        """
            A failed assertion.
        """
        self.assertEqual(1 + 1, 3)
        return

    def test_error(self) -> None:
        """
            An error.
        """
        d = {}
        d["missing"]
        return

    def test_message(self) -> None:
        """
            A failed assertion with a message.
        """
        self.assertIn(3, [1, 2], "not there")
        return


def unittest_output() -> None:
    stream = io.StringIO()
    runner = unittest.TextTestRunner(stream=stream, verbosity=0)
    runner.run(unittest.defaultTestLoader.loadTestsFromTestCase(Failing))
    lines = [ln for ln in clean(stream.getvalue()).splitlines() if not ln.startswith("Ran ")]
    print("\n".join(lines))
    return


def warnings_output() -> None:
    def careful() -> None:
        warnings.warn("careful now", UserWarning)
        return

    out = io.StringIO()
    original = warnings.showwarning

    def show(message: Warning, category: type, filename: str, lineno: int, file: object = None,
             line: str | None = None) -> None:
        out.write(warnings.formatwarning(message, category, filename, lineno, line))
        return

    warnings.showwarning = show
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("always")
            careful()
    finally:
        warnings.showwarning = original
    print(clean(out.getvalue()), end="")
    return


def clearing_frames() -> None:
    def inner() -> None:
        value = 1
        raise KeyError(value)

    tb = None
    try:
        inner()
    except KeyError as e:
        tb = e.__traceback__
    frame = tb.tb_next.tb_frame
    print("before", sorted(frame.f_locals))
    traceback.clear_frames(tb)
    print("after", sorted(frame.f_locals))
    case = unittest.TestCase()
    with case.assertRaises(ZeroDivisionError) as cm:
        1 / 0
    print("assertRaises", type(cm.exception).__name__, cm.exception.__traceback__)
    return


class Hooked:
    """
        A class whose __getattr__ raises a bare AttributeError.
    """

    blech = None

    def __getattr__(self, attr: str) -> object:
        raise AttributeError()


class HookedArgs:
    """
        A class whose __getattr__ raises an AttributeError with odd args.
    """

    blech = None

    def __getattr__(self, attr: str) -> object:
        raise AttributeError("Error", 23)


def suggestions() -> None:
    cases = [(Hooked(), "bluch"), (HookedArgs(), "bluch"), ("", "trim"), ([], "push"),
             ("", "toUpperCase"), ({}, "kees"), (1, "bit_lenght"), ("", "ünïcode")]
    for obj, name in cases:
        try:
            getattr(obj, name)
        except AttributeError as e:
            print(traceback.format_exception_only(e)[-1], end="")
    try:
        delattr(Hooked(), "bluch")
    except AttributeError as e:
        print(traceback.format_exception_only(e)[-1], end="")
    import _suggestions
    print(_suggestions._generate_suggestions(["append", "extend", "insert"], "apend"))
    print(_suggestions._generate_suggestions(["naïve", "native"], "naive"))
    return


module_apis()
suggestions()
clearing_frames()
chains_and_groups()
logging_exception()
unittest_output()
warnings_output()
