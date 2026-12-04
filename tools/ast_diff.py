"""
    Compares the syntax trees loup-python's ast.parse makes with CPython
    3.15's, file by file: for each Python source, the output of
    `ast.dump(ast.parse(source), include_attributes=True, indent=1)` (or the
    SyntaxError's message and positions) under both interpreters.

    By default it checks every .py file of build/lib/loup-python3.15
    (CPython's library and test suite). Each interpreter runs a small worker
    over a batch of files and writes one dump per file into a temporary
    directory; the dumps are compared and removed batch by batch, so the
    whole library never sits on disk at once.

    Usage:
        python3 tools/ast_diff.py                      # the whole library
        python3 tools/ast_diff.py --limit 200          # the first 200 files
        python3 tools/ast_diff.py --sample 7           # every 7th file
        python3 tools/ast_diff.py path/a.py path/b.py  # some files
        python3 tools/ast_diff.py --show 3             # print the first 3 differences in full
"""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile


WORKER = r'''
import ast, sys
out_dir = sys.argv[1]
with open(sys.argv[2], encoding="utf-8") as listing:
    paths = [line.rstrip("\n") for line in listing]
for index, path in enumerate(paths):
    try:
        with open(path, "rb") as f:
            source = f.read()
        try:
            tree = ast.parse(source, path)
            text = ast.dump(tree, include_attributes=True, indent=1)
        except SyntaxError as exc:
            text = "SyntaxError %s: %r %r %r %r %r" % (type(exc).__name__, exc.msg, exc.lineno, exc.offset,
                                                      exc.end_lineno, exc.end_offset)
    except BaseException as exc:
        text = "ERROR %s: %s" % (type(exc).__name__, str(exc)[:300])
    with open("%s/%d.txt" % (out_dir, index), "w", encoding="utf-8", errors="backslashreplace") as f:
        f.write(text)
'''


def find_python() -> str:
    """
        CPython 3.15: $PYTHON, else what `uv python find 3.15` names.

        :returns: The interpreter's path.
    """
    env_python = os.environ.get("PYTHON", "")
    if env_python != "":
        return env_python
    found = subprocess.run(["uv", "python", "find", "3.15"], capture_output=True, text=True, check=True)
    path = found.stdout.strip()
    return path


def library_files(library: str) -> list:
    """
        Every .py file under the library directory, sorted.

        :param library: The directory.

        :returns: The paths.
    """
    paths = []
    for root, dirs, files in os.walk(library):
        dirs.sort()
        if "__pycache__" in dirs:
            dirs.remove("__pycache__")
        for name in sorted(files):
            if name.endswith(".py"):
                paths.append(os.path.join(root, name))
    return paths


def run_worker(interpreter: str, worker: str, out_dir: str, listing: str, timeout: int) -> str:
    """
        Runs the worker over the files of a listing.

        :param interpreter: The Python executable.
        :param worker: The worker script's path.
        :param out_dir: Where the dumps go.
        :param listing: The file holding the paths, one per line.
        :param timeout: Seconds before the run is abandoned.

        :returns: "" when the worker finished, else what went wrong.
    """
    try:
        done = subprocess.run([interpreter, worker, out_dir, listing], capture_output=True, text=True,
                              timeout=timeout)
    except subprocess.TimeoutExpired:
        problem = "timed out"
        return problem
    if done.returncode != 0:
        tail = done.stderr.strip().splitlines()[-3:]
        problem = "exit %d: %s" % (done.returncode, " | ".join(tail))
        return problem
    problem = ""
    return problem


def read_dump(path: str) -> str:
    """
        A worker's dump, or a marker when the worker wrote none.

        :param path: The dump's path.

        :returns: Its text.
    """
    if not os.path.exists(path):
        text = "<no output>"
        return text
    with open(path, encoding="utf-8") as f:
        text = f.read()
    return text


def first_difference(expected: str, actual: str) -> str:
    """
        The first line where two dumps differ, with a little context.

        :param expected: CPython's dump.
        :param actual: loup-python's dump.

        :returns: A short description.
    """
    exp_lines = expected.splitlines()
    act_lines = actual.splitlines()
    index = 0
    while index < len(exp_lines) and index < len(act_lines) and exp_lines[index] == act_lines[index]:
        index += 1
    start = max(0, index - 3)
    lines = ["  at dump line %d" % (index + 1)]
    for k in range(start, index):
        lines.append("    = " + exp_lines[k][:160])
    if index < len(exp_lines):
        lines.append("    - " + exp_lines[index][:160])
    if index < len(act_lines):
        lines.append("    + " + act_lines[index][:160])
    text = os.linesep.join(lines)
    return text


def main() -> int:
    """
        Runs the comparison and prints a summary.

        :returns: 0 when every file matches, else 1.
    """
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    parser = argparse.ArgumentParser(description="Compare ast.parse between CPython 3.15 and loup-python.")
    parser.add_argument("files", nargs="*", help="files to compare (default: the whole library)")
    parser.add_argument("--bin", default=os.path.join(root, "build", "loup-python"), help="the loup-python executable")
    parser.add_argument("--library", default=os.path.join(root, "build", "lib", "loup-python3.15"),
                        help="the library to scan when no files are given")
    parser.add_argument("--python", default="", help="CPython 3.15 (default: $PYTHON or uv)")
    parser.add_argument("--limit", type=int, default=0, help="compare at most this many files")
    parser.add_argument("--sample", type=int, default=1, help="compare every Nth file")
    parser.add_argument("--batch", type=int, default=40, help="files per worker run")
    parser.add_argument("--timeout", type=int, default=600, help="seconds per worker run")
    parser.add_argument("--show", type=int, default=20, help="differences to print")
    parser.add_argument("--list", default="", help="write the names of the differing files here")
    args = parser.parse_args()

    python = args.python
    if python == "":
        python = find_python()
    paths = args.files
    if len(paths) == 0:
        paths = library_files(library=args.library)
    if args.sample > 1:
        paths = paths[::args.sample]
    if args.limit > 0:
        paths = paths[:args.limit]

    work = tempfile.mkdtemp(prefix="ast_diff_")
    worker = os.path.join(work, "worker.py")
    with open(worker, "w", encoding="utf-8") as f:
        f.write(WORKER)
    matched = 0
    differing = []
    shown = 0
    try:
        for start in range(0, len(paths), args.batch):
            batch = paths[start:start + args.batch]
            listing = os.path.join(work, "files.txt")
            with open(listing, "w", encoding="utf-8") as f:
                f.write("\n".join(batch) + "\n")
            cpython_dir = os.path.join(work, "cpython")
            loup_dir = os.path.join(work, "loup")
            for d in (cpython_dir, loup_dir):
                shutil.rmtree(d, ignore_errors=True)
                os.makedirs(d)
            run_worker(interpreter=python, worker=worker, out_dir=cpython_dir, listing=listing, timeout=args.timeout)
            problem = run_worker(interpreter=args.bin, worker=worker, out_dir=loup_dir, listing=listing,
                                 timeout=args.timeout)
            if problem != "":
                print("worker problem in batch at %d: %s" % (start, problem), flush=True)
            for index, path in enumerate(batch):
                expected = read_dump(path=os.path.join(cpython_dir, "%d.txt" % index))
                actual = read_dump(path=os.path.join(loup_dir, "%d.txt" % index))
                if expected == actual:
                    matched += 1
                    continue
                differing.append(path)
                if shown < args.show:
                    shown += 1
                    print("DIFF " + path, flush=True)
                    print(first_difference(expected=expected, actual=actual), flush=True)
            done = min(start + args.batch, len(paths))
            print("progress: %d/%d files, %d match" % (done, len(paths), matched), file=sys.stderr, flush=True)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    if args.list != "":
        with open(args.list, "w", encoding="utf-8") as f:
            f.write("\n".join(differing) + "\n")
    print("%d of %d files match (%d differ)" % (matched, len(paths), len(differing)))
    status = 0 if len(differing) == 0 else 1
    return status


if __name__ == "__main__":
    sys.exit(main())
