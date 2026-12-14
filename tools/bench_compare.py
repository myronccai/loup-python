"""
    Compares loup-python's performance with CPython and, optionally,
    RustPython. Runs tools/bench_workloads.py on each interpreter, taking
    turns for several rounds, keeps each workload's best time and prints
    a markdown table like the README's "Compared with RustPython" one.
    Startup times (print(1), and importing typing, dataclasses, enum and
    collections) are measured from here, best of five.

    RustPython is not installed with the repo. Build a release with, for
    example:

        cargo install rustpython --version 0.5.0 --locked \\
            --no-default-features \\
            --features stdlib,stdio,host_env,freeze-stdlib,importlib,threading \\
            --root <dir>

    and pass <dir>/bin/rustpython with --rustpython. Without the stdio and
    host_env features RustPython starts with no sys.stdout.

    usage: python3 tools/bench_compare.py [--python PATH] [--loup PATH]
                                          [--rustpython PATH] [--rounds N]
                                          [--repeats N]
"""

import argparse
import os
import shutil
import subprocess
import sys
import time

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORKLOADS_SCRIPT = os.path.join(REPO_ROOT, "tools", "bench_workloads.py")
DEFAULT_LOUP = os.path.join(REPO_ROOT, "build", "loup-python")

STARTUP_RUNS = 5
STARTUP_CASES = [
    ("Startup: print(1)", "print(1)"),
    ("Startup with import typing, dataclasses, enum, collections", "import typing, dataclasses, enum, collections"),
]


def find_cpython() -> str:
    """
        Finds CPython 3.15: $PYTHON when it is set, else what uv finds.

        :returns: The path of the CPython executable.
        :raises: FileNotFoundError when neither finds one.
    """
    from_env = os.environ.get("PYTHON")
    if from_env is not None and len(from_env) > 0:
        return from_env

    uv_path = shutil.which("uv")
    if uv_path is None:
        err_msg = "CPython 3.15 not found: set $PYTHON or pass --python (uv is not installed)."
        raise FileNotFoundError(err_msg)

    proc = subprocess.run([uv_path, "python", "find", "3.15"], capture_output=True, text=True)
    found = proc.stdout.strip()
    if proc.returncode != 0 or len(found) == 0:
        err_msg_lines = ["CPython 3.15 not found: set $PYTHON or pass --python."]
        err_msg_lines.append("UV OUTPUT:")
        err_msg_lines.append("    {}".format(proc.stderr.strip()))
        err_msg = os.linesep.join(err_msg_lines)
        raise FileNotFoundError(err_msg)

    return found


def run_workloads(interpreter: str, repeats: int) -> dict:
    """
        Runs the workload script on one interpreter.

        :param interpreter: The interpreter's executable.
        :param repeats: How many times the script runs each workload.

        :returns: A dict from workload name to milliseconds (float), or to
                  the error text (str) for a workload that failed.
        :raises: RuntimeError when the script itself fails.
    """
    command = [interpreter, WORKLOADS_SCRIPT, str(repeats)]
    proc = subprocess.run(command, capture_output=True, text=True)
    if proc.returncode != 0:
        err_msg_lines = ["The workload script failed on {}.".format(interpreter)]
        err_msg_lines.append("EXIT STATUS: {}".format(proc.returncode))
        err_msg_lines.append("STDERR:")
        for line in proc.stderr.splitlines():
            err_msg_lines.append("    {}".format(line))
        err_msg = os.linesep.join(err_msg_lines)
        raise RuntimeError(err_msg)

    results = {}
    for line in proc.stdout.splitlines():
        name, value = line.split("\t", 1)
        if value.startswith("ERROR"):
            results[name] = value
        else:
            results[name] = float(value)
    return results


def time_startup(interpreter: str, source: str) -> float:
    """
        Times a whole interpreter run of a one-line program, best of
        STARTUP_RUNS.

        :param interpreter: The interpreter's executable.
        :param source: The program, passed with -c.

        :returns: The fastest run in milliseconds.
    """
    best = None
    for _ in range(STARTUP_RUNS):
        start = time.perf_counter()
        subprocess.run([interpreter, "-c", source], capture_output=True)
        elapsed = time.perf_counter() - start
        if best is None or elapsed < best:
            best = elapsed
    best_ms = best * 1000.0
    return best_ms


def merge_best(best: dict, results: dict) -> None:
    """
        Folds one round's results into the best times so far. An error
        is kept only when there is no time.

        :param best: Workload name to best result so far; updated in place.
        :param results: One round's results from run_workloads.
    """
    for name, value in results.items():
        previous = best.get(name)
        if previous is None:
            best[name] = value
        elif isinstance(value, float):
            if isinstance(previous, str) or value < previous:
                best[name] = value
    return


def format_ms(value) -> str:
    """
        Formats a time for the table.

        :param value: Milliseconds (float), an error (str) or None.

        :returns: The cell text.
    """
    if value is None:
        text = "-"
    elif isinstance(value, str):
        text = "error"
    elif value >= 100.0:
        text = "{:.0f}".format(value)
    else:
        text = "{:.2f}".format(value)
    return text


def format_ratio(numerator, denominator) -> str:
    """
        Formats how many times slower or faster one time is than another.

        :param numerator: The time compared (float), or an error or None.
        :param denominator: The time it is compared with.

        :returns: "2.5x" style text, or "-" when either is not a time.
    """
    if not isinstance(numerator, float) or not isinstance(denominator, float):
        text = "-"
    elif denominator <= 0.0:
        text = "-"
    else:
        ratio = numerator / denominator
        text = "{:.1f}x".format(ratio)
    return text


def main() -> int:
    """
        Runs the comparison and prints the table.

        :returns: The exit status.
    """
    parser = argparse.ArgumentParser(description="Compare loup-python with CPython and RustPython.")
    parser.add_argument("--python", default=None, help="CPython executable (default: $PYTHON, else uv's 3.15)")
    parser.add_argument("--loup", default=DEFAULT_LOUP, help="loup-python executable (default: build/loup-python)")
    parser.add_argument("--rustpython", default=None, help="RustPython executable (column left out when absent)")
    parser.add_argument("--rounds", type=int, default=3, help="rounds of taking turns (default 3)")
    parser.add_argument("--repeats", type=int, default=5, help="runs of each workload per round (default 5)")
    args = parser.parse_args()

    cpython = args.python
    if cpython is None:
        cpython = find_cpython()

    columns = [("CPython 3.15", cpython), ("loup-python", args.loup)]
    if args.rustpython is not None:
        columns.append(("RustPython", args.rustpython))

    for label, path in columns:
        if not os.path.exists(path):
            err_msg = "{} not found at {}".format(label, path)
            raise FileNotFoundError(err_msg)

    best = {}
    for label, _ in columns:
        best[label] = {}

    for round_index in range(args.rounds):
        print("round {} of {}".format(round_index + 1, args.rounds), file=sys.stderr)
        for label, path in columns:
            results = run_workloads(interpreter=path, repeats=args.repeats)
            merge_best(best=best[label], results=results)

    for label, path in columns:
        for name, source in STARTUP_CASES:
            best[label][name] = time_startup(interpreter=path, source=source)

    has_rustpython = args.rustpython is not None
    header = ["Workload"]
    for label, _ in columns:
        header.append(label)
    header.append("loup vs CPython")
    if has_rustpython:
        header.append("RustPython vs CPython")
        header.append("RustPython / loup")

    print("Times in milliseconds, best of {} rounds x {} runs.".format(args.rounds, args.repeats))
    print("")
    print("| " + " | ".join(header) + " |")
    print("|" + "---|" * len(header))

    names = list(best["CPython 3.15"].keys())
    for name in names:
        cp_value = best["CPython 3.15"].get(name)
        loup_value = best["loup-python"].get(name)
        row = [name]
        for label, _ in columns:
            cell = format_ms(value=best[label].get(name))
            row.append(cell)
        row.append(format_ratio(numerator=loup_value, denominator=cp_value))
        if has_rustpython:
            rp_value = best["RustPython"].get(name)
            row.append(format_ratio(numerator=rp_value, denominator=cp_value))
            row.append(format_ratio(numerator=rp_value, denominator=loup_value))
        print("| " + " | ".join(row) + " |")

    status = 0
    return status


if __name__ == "__main__":
    sys.exit(main())
