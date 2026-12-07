#!/usr/bin/env python3
"""
    Compares lib/_csv.py with CPython's C module _csv on random dialects,
    inputs and rows.

    Run it with CPython 3.15, which loads lib/_csv.py as a second module:

        python3.15 tools/csv_fuzz.py --seed 1 --count 60000

    Each case builds a dialect from random format parameters (valid or
    not), then either reads random lines with a random field size limit or
    writes random rows, with both modules. The records, line numbers,
    return values, written text and errors must be the same. A difference
    is printed with the case that shows it; the exit status is 1 when there
    is one.
"""

import _csv
import argparse
import importlib.util
import io
import os
import random
import sys

ALPHABET = ["a", "b", "1", ".", ",", ";", '"', "'", "\\", " ", "\n", "\r", "\t", "|", "x", "5", "-", "e"]
DELIMITERS = [",", ";", "|", "\t", " ", "a", '"', "\\", "'"]
QUOTECHARS = ['"', "'", "|", None, "a", " ", "\\"]
ESCAPECHARS = ["\\", None, "|", "'", "x", " ", '"']
LINETERMINATORS = ["\r\n", "\n", "", "x", "|\n", "ab", "\r", " ", '"']
LIMITS = [131072, 131072, 131072, 0, 1, 2, 5]
LENGTHS = [0, 1, 2, 3, 5, 8, 13, 30]
MAX_SHOWN = 6
MAX_ERRORS = 40


class Sink:
    """
        A file that keeps what a writer writes to it.
    """

    def __init__(self) -> None:
        self.rows = []
        return

    def write(self, text: str) -> int:
        """
            Keeps one written record.

            :param text: The record.

            :returns: The record's length.
        """
        self.rows.append(text)
        written = len(text)
        return written


def load_library(path: str) -> object:
    """
        Loads lib/_csv.py under another name, beside the C module.

        :param path: The file to load.

        :returns: The module.
    """
    spec = importlib.util.spec_from_file_location(name="loup_csv", location=path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def random_text(rnd: random.Random) -> str:
    """
        Random text over the alphabet of delimiters, quotes, escapes and
        line endings.

        :param rnd: The random source.

        :returns: The text.
    """
    length = rnd.choice(LENGTHS)
    chars = [rnd.choice(ALPHABET) for _ in range(length)]
    text = "".join(chars)
    return text


def random_dialect(rnd: random.Random) -> dict:
    """
        Random format parameters, some combinations of which are invalid.

        :param rnd: The random source.

        :returns: The parameters.
    """
    params = {}
    if rnd.random() < 0.6:
        params["delimiter"] = rnd.choice(DELIMITERS)
    if rnd.random() < 0.5:
        params["quotechar"] = rnd.choice(QUOTECHARS)
    if rnd.random() < 0.5:
        params["escapechar"] = rnd.choice(ESCAPECHARS)
    if rnd.random() < 0.6:
        params["quoting"] = rnd.choice([0, 1, 2, 3, 4, 5])
    if rnd.random() < 0.4:
        params["doublequote"] = rnd.choice([True, False])
    if rnd.random() < 0.4:
        params["skipinitialspace"] = rnd.choice([True, False])
    if rnd.random() < 0.4:
        params["strict"] = rnd.choice([True, False])
    if rnd.random() < 0.4:
        params["lineterminator"] = rnd.choice(LINETERMINATORS)
    return params


def random_lines(rnd: random.Random) -> list:
    """
        Random input lines: text split as a file would be, with or without
        newline translation, or unrelated pieces.

        :param rnd: The random source.

        :returns: The lines.
    """
    kind = rnd.random()
    text = random_text(rnd=rnd)
    if kind < 0.4:
        lines = text.splitlines(True)
    elif kind < 0.7:
        lines = io.StringIO(text, newline="").readlines()
    elif kind < 0.85:
        lines = [random_text(rnd=rnd) for _ in range(rnd.randrange(4))]
    else:
        lines = text.split("\n")
    return lines


def random_field(rnd: random.Random) -> object:
    """
        A random field for a writer: text, None, numbers and other objects.

        :param rnd: The random source.

        :returns: The field.
    """
    kind = rnd.random()
    if kind < 0.5:
        text = random_text(rnd=rnd)
        field = text[:rnd.randrange(6)]
    elif kind < 0.6:
        field = None
    elif kind < 0.7:
        field = rnd.choice([0, 1, -5, 10 ** 20, True])
    elif kind < 0.8:
        field = rnd.choice([1.5, -0.0, float("inf"), 1e100])
    elif kind < 0.85:
        field = ""
    elif kind < 0.9:
        field = 2 + 3j
    elif kind < 0.95:
        field = rnd.choice([b"b", (1, 2), [","], {"a": 1}])
    else:
        field = rnd.choice(ALPHABET)
    return field


def run_reader(module: object, lines: list, params: dict, limit: int) -> list:
    """
        Reads lines with one module's reader.

        :param module: The _csv module to use.
        :param lines: The input lines.
        :param params: The format parameters.
        :param limit: The field size limit while reading.

        :returns: The records with their line numbers, and the errors.
    """
    seen = []
    old_limit = module.field_size_limit(limit)
    try:
        reader = None
        try:
            reader = module.reader(lines, **params)
        except Exception as err:
            seen.append(("constructor", type(err).__name__, str(err)))
        while reader is not None:
            try:
                row = next(reader)
                seen.append((row, reader.line_num))
            except StopIteration:
                seen.append(("stop", reader.line_num))
                break
            except Exception as err:
                seen.append(("error", type(err).__name__, str(err), reader.line_num))
                if len(seen) > MAX_ERRORS:
                    break
    finally:
        module.field_size_limit(old_limit)
    return seen


def run_writer(module: object, rows: list, params: dict) -> list:
    """
        Writes rows with one module's writer.

        :param module: The _csv module to use.
        :param rows: The rows.
        :param params: The format parameters.

        :returns: What writerow returned or raised for each row, then the
                  text written.
    """
    sink = Sink()
    seen = []
    writer = None
    try:
        writer = module.writer(sink, **params)
    except Exception as err:
        seen.append(("constructor", type(err).__name__, str(err)))
    if writer is not None:
        for row in rows:
            try:
                returned = writer.writerow(row)
                seen.append(returned)
            except Exception as err:
                seen.append(("error", type(err).__name__, str(err)))
    seen.extend(sink.rows)
    return seen


def run_case(rnd: random.Random, library: object) -> tuple:
    """
        Runs one random case with both modules.

        :param rnd: The random source.
        :param library: lib/_csv.py as a module.

        :returns: The case's description, the C module's result and the
                  library's.
    """
    params = random_dialect(rnd=rnd)
    if rnd.random() < 0.6:
        lines = random_lines(rnd=rnd)
        limit = rnd.choice(LIMITS)
        expected = run_reader(module=_csv, lines=lines, params=params, limit=limit)
        found = run_reader(module=library, lines=lines, params=params, limit=limit)
        what = ("read", lines, params, limit)
    else:
        rows = []
        for _ in range(rnd.randrange(1, 4)):
            row = [random_field(rnd=rnd) for _ in range(rnd.randrange(5))]
            rows.append(row)
        if rnd.random() < 0.1:
            rows.append(rnd.choice([5, None, "ab,c", {"k": 1}]))
        expected = run_writer(module=_csv, rows=rows, params=params)
        found = run_writer(module=library, rows=rows, params=params)
        what = ("write", rows, params)
    result = (what, expected, found)
    return result


def main() -> int:
    """
        Runs the cases and prints the differences.

        :returns: The exit status: 0 when the modules agree, 1 otherwise.
    """
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    parser = argparse.ArgumentParser(description="Compare lib/_csv.py with CPython's _csv.")
    parser.add_argument("--seed", type=int, default=1, help="the random seed")
    parser.add_argument("--count", type=int, default=20000, help="how many cases to run")
    parser.add_argument("--library", default=os.path.join(root, "lib", "_csv.py"), help="the _csv.py to test")
    args = parser.parse_args()

    library = load_library(path=args.library)
    rnd = random.Random(args.seed)
    differences = 0
    for _ in range(args.count):
        what, expected, found = run_case(rnd=rnd, library=library)
        if repr(expected) != repr(found):
            differences += 1
            if differences <= MAX_SHOWN:
                print("DIFFERENT", what)
                print("  _csv (C):    ", expected)
                print("  lib/_csv.py: ", found)
    print(f"seed {args.seed}: {args.count} cases, {differences} differences")
    status = 0
    if differences > 0:
        status = 1
    return status


if __name__ == "__main__":
    sys.exit(main())
