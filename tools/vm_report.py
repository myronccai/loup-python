"""
    Reports what loup-python's bytecode compiler makes of a body of Python
    source: for every function (nested ones, lambdas and methods included)
    whether it compiles to bytecode or falls back to the tree walker, and
    why, and every top-level statement a module body hands to the tree
    walker. The counts are grouped by reason.

    The work is done by `_loup.compile_report(source, filename)` inside
    loup-python (compiler.compileReport); this script finds the files,
    runs loup-python over them in batches and adds the results up.

    Usage:
        python3 tools/vm_report.py                       # CPython's library and the golden tests
        python3 tools/vm_report.py path/to/dir file.py   # chosen files and directories
        python3 tools/vm_report.py --bin other/loup-python --top 40
"""

import argparse
import collections
import json
import os
import subprocess
import sys
import tempfile


DRIVER = r'''
import json, sys, _loup
for path in sys.argv[1:]:
    try:
        with open(path, encoding="utf-8") as f:
            src = f.read()
    except Exception as exc:
        print(json.dumps({"file": path, "error": type(exc).__name__}))
        continue
    try:
        lines = _loup.compile_report(src, path)
    except BaseException as exc:
        print(json.dumps({"file": path, "error": type(exc).__name__ + ": " + str(exc)[:100]}))
        continue
    print(json.dumps({"file": path, "lines": lines}))
'''

BATCH = 60


def find_sources(roots: list) -> list:
    """
        Lists the .py files under each root (a file is taken as is).

        :param roots: Files and directories.

        :returns: The paths of the Python files, sorted.
    """
    found = []
    for root in roots:
        if os.path.isfile(root):
            found.append(root)
            continue
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames.sort()
            for name in sorted(filenames):
                if name.endswith(".py"):
                    path = os.path.join(dirpath, name)
                    found.append(path)
    return found


def run_batches(binary: str, files: list) -> list:
    """
        Runs the report driver on loup-python over the files, a batch per
        process.

        :param binary: The loup-python executable.
        :param files: The source files.

        :returns: One decoded JSON record per file.
    """
    records = []
    with tempfile.TemporaryDirectory() as tmp:
        driver = os.path.join(tmp, "vm_report_driver.py")
        with open(driver, "w", encoding="utf-8") as f:
            f.write(DRIVER)
        start = 0
        while start < len(files):
            batch = files[start:start + BATCH]
            start += BATCH
            command = [binary, driver] + batch
            proc = subprocess.run(command, capture_output=True, text=True, timeout=600)
            for line in proc.stdout.splitlines():
                if line.startswith("{"):
                    record = json.loads(line)
                    records.append(record)
    return records


def summarize(records: list, top: int) -> str:
    """
        Adds up the report lines.

        :param records: The per-file records from run_batches.
        :param top: How many reasons to list.

        :returns: The summary text.
    """
    functions = 0
    compiled = 0
    reasons = collections.Counter()
    module_reasons = collections.Counter()
    examples = {}
    errors = 0
    for record in records:
        if "error" in record:
            errors += 1
            continue
        for line in record["lines"]:
            kind, reason, qualname = line.split("\t")
            if kind == "module":
                module_reasons[reason] += 1
                continue
            functions += 1
            if kind == "ok":
                compiled += 1
                continue
            reasons[reason] += 1
            if reason not in examples:
                examples[reason] = record["file"] + ": " + qualname
    out = []
    nfiles = len(records)
    out.append("files: {} ({} could not be read or parsed)".format(nfiles, errors))
    share = 0.0
    if functions > 0:
        share = 100.0 * compiled / functions
    out.append("functions: {}, compiled: {} ({:.1f}%), tree walker: {}".format(functions, compiled, share, functions - compiled))
    out.append("")
    out.append("functions on the tree walker, by first reason:")
    for reason, count in reasons.most_common(top):
        out.append("  {:6d}  {}   (e.g. {})".format(count, reason, examples[reason]))
    out.append("")
    module_counts = module_reasons.values()
    total_module = sum(module_counts)
    out.append("top-level statements run by EXEC_STMT: {}".format(total_module))
    for reason, count in module_reasons.most_common(top):
        out.append("  {:6d}  {}".format(count, reason))
    text = os.linesep.join(out)
    return text


def main() -> int:
    """
        Parses the command line, runs the report and prints the summary.

        :returns: The exit status.
    """
    script = os.path.abspath(__file__)
    tools_dir = os.path.dirname(script)
    root = os.path.dirname(tools_dir)
    parser = argparse.ArgumentParser(description="Report what loup-python's bytecode compiler covers.")
    parser.add_argument("paths", nargs="*", help="files and directories (default: CPython's library and the golden tests)")
    parser.add_argument("--bin", default=os.path.join(root, "build", "loup-python"), help="the loup-python executable")
    parser.add_argument("--top", type=int, default=30, help="how many reasons to list")
    args = parser.parse_args()
    paths = args.paths
    if len(paths) == 0:
        library = os.path.join(root, "build", "lib", "loup-python3.15")
        paths = [library, os.path.join(root, "tests", "cases")]
    files = find_sources(roots=paths)
    records = run_batches(binary=args.bin, files=files)
    text = summarize(records=records, top=args.top)
    print(text)
    return 0


if __name__ == "__main__":
    status = main()
    sys.exit(status)
