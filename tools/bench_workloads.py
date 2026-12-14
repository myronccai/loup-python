"""
    Performance workloads for comparing Python interpreters. Runs under any
    Python 3 interpreter (CPython, loup-python, RustPython), times each
    workload inside the script and prints one line per workload:
    the name, a tab, and the best time in milliseconds. A workload that
    fails prints "ERROR" and the exception instead of a time.

    tools/bench_compare.py runs this script on several interpreters and
    builds the README's comparison table from its output.

    The measured code passes arguments by position on purpose: a call by
    keyword takes a different and slower path in loup-python, and these
    workloads measure plain calls, as the README's tables do.

    usage: <python> tools/bench_workloads.py [REPEATS]
"""

import re
import sys
import time

DEFAULT_REPEATS = 5

WORDS = ("alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu " * 1500).split()

TEXT = ("lorem   ipsum\tdolor  sit\n amet " * 280)[:7700]
WHITESPACE = re.compile(r"\s+")

MODULE_LOOP_SOURCE = "for i in range(100000):\n    acc = acc + i * 2 - 1\n"


class Point:
    """
        A small class for the method, attribute, property and constructor
        workloads.
    """

    def __init__(self, v: int) -> None:
        """
            Stores one value.

            :param v: The value kept in the instance attribute.
        """
        self.v = v
        return

    def m(self, x: int) -> int:
        """
            Returns its argument: the cost measured is the call.

            :param x: Any int.

            :returns: x
        """
        return x

    @property
    def p(self) -> int:
        """
            Reads the instance attribute through a property.

            :returns: The stored value.
        """
        rtnval = self.v
        return rtnval


def fib(n: int) -> int:
    """
        Computes a Fibonacci number by plain recursion.

        :param n: The index of the Fibonacci number.

        :returns: The n-th Fibonacci number.
    """
    if n < 2:
        return n
    left = fib(n - 1)
    right = fib(n - 2)
    rtnval = left + right
    return rtnval


def count_up(n: int):
    """
        Yields the ints 0 to n - 1.

        :param n: How many ints to yield.
    """
    for i in range(n):
        yield i


async def echo(x: int) -> int:
    """
        A coroutine that returns its argument without suspending.

        :param x: Any int.

        :returns: x
    """
    return x


async def await_many(n: int) -> int:
    """
        Awaits n calls of echo and sums their results.

        :param n: How many awaits to run.

        :returns: The sum of 0 to n - 1.
    """
    total = 0
    for i in range(n):
        value = await echo(i)
        total += value
    return total


def w_fib() -> None:
    """
        fib(20), recursive.
    """
    fib(20)
    return


def w_loop_module() -> None:
    """
        A 100k-iteration arithmetic loop at module level, so the loop
        variable and the accumulator are globals.
    """
    scope = {"acc": 0}
    exec(MODULE_LOOP_SOURCE, scope)
    return


def w_loop_func() -> None:
    """
        The same loop with locals.
    """
    acc = 0
    for i in range(100000):
        acc = acc + i * 2 - 1
    return


def w_dict_count() -> None:
    """
        Counts 18k words in a dict with get.
    """
    counts = {}
    for w in WORDS:
        counts[w] = counts.get(w, 0) + 1
    return


def w_generators() -> None:
    """
        A 100k-item generator in a for loop and a 50k-item sum(genexp).
    """
    total = 0
    for x in count_up(100000):
        total += x
    gen_sum = sum(i for i in range(50000))
    total += gen_sum
    return


def w_coroutines() -> None:
    """
        100k awaits of an async def call, driven by send without an event
        loop, so asyncio's cost is left out.
    """
    coro = await_many(100000)
    try:
        coro.send(None)
    except StopIteration:
        pass
    return


def w_regex() -> None:
    """
        re.sub(r"\\s+", " ", ...) on 7.7k characters.
    """
    WHITESPACE.sub(" ", TEXT)
    return


def w_method_calls() -> None:
    """
        100k method calls o.m(i).
    """
    o = Point(v=1)
    for i in range(100000):
        o.m(i)
    return


def w_attr_reads() -> None:
    """
        100k instance attribute reads o.v.
    """
    o = Point(v=1)
    for i in range(100000):
        o.v
    return


def w_property_reads() -> None:
    """
        100k property reads o.p.
    """
    o = Point(v=1)
    for i in range(100000):
        o.p
    return


def w_constructors() -> None:
    """
        100k constructions of a class with an __init__.
    """
    for i in range(100000):
        Point(i)
    return


def w_str_ops() -> None:
    """
        20k str(i).zfill(6).upper(), then a join and a split.
    """
    parts = []
    for i in range(20000):
        text = str(i)
        padded = text.zfill(6)
        parts.append(padded.upper())
    joined = ",".join(parts)
    joined.split(",")
    return


def w_list_sort() -> None:
    """
        Builds a list of 100k ints in scrambled order and sorts it.
    """
    xs = [(i * 7919) % 100003 for i in range(100000)]
    xs.sort()
    return


WORKLOADS = [
    ("fib(20), recursive", w_fib),
    ("100k-iteration arithmetic loop, module level", w_loop_module),
    ("The same loop inside a function", w_loop_func),
    ("Counting 18k words in a dict", w_dict_count),
    ("Generators: a 100k-item generator and a 50k-item sum(genexp)", w_generators),
    ("Coroutines: 100k awaits of an async def call", w_coroutines),
    ("re.sub(r\"\\s+\", \" \", ...) on 7.7k characters", w_regex),
    ("100k method calls o.m(i)", w_method_calls),
    ("100k instance attribute reads o.v", w_attr_reads),
    ("100k property reads o.p", w_property_reads),
    ("100k C(i) with an __init__", w_constructors),
    ("20k str(i).zfill(6).upper(), then join and split", w_str_ops),
    ("Sorting 100k ints", w_list_sort),
]


def best_time(workload, repeats: int) -> float:
    """
        Runs a workload several times and keeps the fastest run.

        :param workload: A function taking no arguments.
        :param repeats: How many times to run it.

        :returns: The fastest run's time in seconds.
    """
    best = None
    for _ in range(repeats):
        start = time.perf_counter()
        workload()
        elapsed = time.perf_counter() - start
        if best is None or elapsed < best:
            best = elapsed
    return best


def main() -> int:
    """
        Runs every workload and prints its best time.

        :returns: The exit status.
    """
    repeats = DEFAULT_REPEATS
    if len(sys.argv) > 1:
        repeats = int(sys.argv[1])

    for name, workload in WORKLOADS:
        try:
            seconds = best_time(workload=workload, repeats=repeats)
            line = "{}\t{:.3f}".format(name, seconds * 1000.0)
        except Exception as e:
            line = "{}\tERROR {}: {}".format(name, type(e).__name__, e)
        print(line)

    status = 0
    return status


if __name__ == "__main__":
    sys.exit(main())
