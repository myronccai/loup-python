"""
    Runs CPython 3.15's own test suite (Lib/test) on loup-python, module by
    module, and records the results in specs/cpython-tests.md.

    The suite comes from the library on disk: install it with
    `python3 tools/install_stdlib.py --tests-from <Python-3.15.x>/Lib` (a
    CPython source release's Lib holds test/). Each test module runs in a
    loup-python process of its own, through a small driver that loads it with
    unittest (as `python -m test` would, honoring load_tests) and prints one
    JSON line of counts. A module that cannot be imported, crashes or runs
    past the timeout is recorded with what happened.

    With --baseline, the same driver runs on CPython 3.15 over the same
    files, so failures CPython shares (a test that needs a resource, or a
    platform) are told apart from loup-python's.

    Usage:
        python3 tools/run_cpython_tests.py                     # the default modules
        python3 tools/run_cpython_tests.py test_bool test_int  # some modules
        python3 tools/run_cpython_tests.py --all --baseline    # every test module, with CPython's counts
"""

import argparse
import json
import os
import signal
import subprocess
import sys
import tempfile
import time


# The modules run by default: the core language and builtins, the parser and
# compiler, tracing and debugging, and library modules loup-python imports
# from CPython's sources.
DEFAULT_MODULES = [
    "test_augassign", "test_binop", "test_bool", "test_class", "test_compare", "test_contains",
    "test_dict", "test_enumerate", "test_exceptions", "test_float", "test_generators", "test_grammar",
    "test_int", "test_list", "test_opcodes", "test_raise", "test_range", "test_scope", "test_set",
    "test_slice", "test_sort", "test_string", "test_tuple", "test_unary", "test_with", "test_bisect",
    "test_heapq", "test_keyword", "test_operator", "test_textwrap", "test_copy", "test_colorsys",
    "test_contextlib", "test_functools", "test_itertools", "test_collections", "test_json",
    "test_re", "test_enum", "test_types", "test_typing", "test_dataclasses", "test_difflib",
    "test_fnmatch", "test_glob", "test_shlex", "test_statistics", "test_fractions", "test_decimal",
    "test_builtin", "test_coroutines", "test_yield_from", "test_exception_group", "test_traceback",
    "test_pickle", "test_syntax", "test_compile", "test_ast", "test_symtable", "test_global",
    "test_named_expressions", "test_positional_only_arg", "test_unpack_ex", "test_genexps",
    "test_listcomps", "test_setcomps", "test_dictcomps", "test_fstring", "test_string_literals",
    "test_eof", "test_type_params", "test_unparse", "test_tokenize", "test_sys_settrace",
    "test_sys_setprofile", "test_bdb", "test_pdb", "test_trace", "test_profile", "test_monitoring",
    "test_threading", "test_pyexpat", "test_sax", "test_minidom", "test_pulldom",
    "test_xml_dom_minicompat", "test_xml_dom_xmlbuilder", "test_xml_etree", "test_xmlrpc",
    "test_plistlib", "test_csv",
]

RESULT_TAG = "LOUP-RESULT "

DRIVER = r'''
import io, json, sys, time, types, unittest
library, name, tag = sys.argv[1], sys.argv[2], sys.argv[3]
if library not in sys.path:
    sys.path.insert(1, library)
# Test modules that import a few names of a CPython-internal module at
# their top, for one class of tests of CPython's internals (test_class's
# object layout, test_with's interrupt inside the C code of a with), and
# cannot be loaded without it. When the internal module is missing, a
# stand-in whose names skip the test that calls them is in sys.modules while
# the test module loads, and only then: test.support is imported first and
# the stand-in is taken away after, so everything else still finds the
# module missing.
STAND_INS = {
    "test_class": {"_testinternalcapi": ["has_inline_values"]},
    "test_with": {"_testinternalcapi": ["SelfInterruptingContextManager"]},
}
def skipping(module, function):
    def skip(*args, **kwargs):
        raise unittest.SkipTest(f"{module}.{function} is CPython-internal")
    return skip
stood_in = []
for module, functions in STAND_INS.get(name, {}).items():
    try:
        __import__(module)
    except ImportError:
        import test.support
        stand_in = types.ModuleType(module)
        for function in functions:
            setattr(stand_in, function, skipping(module, function))
        sys.modules[module] = stand_in
        stood_in.append(module)
started = time.time()
try:
    suite = unittest.TestLoader().loadTestsFromName("test." + name)
except BaseException as exc:
    text = f"{type(exc).__name__}: {exc}".splitlines()[0] if str(exc) else type(exc).__name__
    print(tag + json.dumps({"status": "import error", "detail": text[:200]}), flush=True)
    raise SystemExit(0)
finally:
    for module in stood_in:
        del sys.modules[module]
stream = io.StringIO()
runner = unittest.TextTestRunner(stream=stream, verbosity=0)
try:
    result = runner.run(suite)
except BaseException as exc:
    text = f"{type(exc).__name__}: {exc}".splitlines()[0] if str(exc) else type(exc).__name__
    print(tag + json.dumps({"status": "run error", "detail": text[:200]}), flush=True)
    raise SystemExit(0)
failed_imports = [trace for test, trace in result.errors if type(test).__name__ == "_FailedTest"]
if len(failed_imports) > 0 and len(failed_imports) == result.testsRun:
    # unittest turns a module that cannot be imported into a test that fails.
    lines = [line for line in failed_imports[0].strip().splitlines() if line.strip()]
    print(tag + json.dumps({"status": "import error", "detail": lines[-1].strip()[:200] if lines else ""}), flush=True)
    raise SystemExit(0)
# A setUpModule or setUpClass failure is an _ErrorHolder, which is not a
# test unittest ran: it is reported apart. Each failing subTest is an
# entry of its own, so tests are counted by id, a subtest as its test.
def base_id(test):
    if type(test).__name__ == "_SubTest":
        return test.test_case.id()
    return test.id()
test_errors = [(test, trace) for test, trace in result.errors if type(test).__name__ != "_ErrorHolder"]
setup_errors = len(result.errors) - len(test_errors)
failed_ids = {base_id(test) for test, trace in result.failures}
errored_ids = {base_id(test) for test, trace in test_errors} - failed_ids
# Skips are counted the same way: a test whose subtests skip counts once,
# and not at all when it failed or raised. A setUpClass or setUpModule that
# skips is an _ErrorHolder too, and the tests it skips did not run.
skipped_ids = {base_id(test) for test, reason in result.skipped
               if type(test).__name__ != "_ErrorHolder"} - failed_ids - errored_ids
first = ""
for test, trace in result.errors + result.failures:
    lines = [line for line in trace.strip().splitlines() if line.strip()]
    if lines:
        first = f"{test.id().rpartition('.')[2]}: {lines[-1].strip()}"[:200]
        break
print(tag + json.dumps({
    "status": "ran", "run": result.testsRun, "failures": len(failed_ids),
    "errors": len(errored_ids), "setup_errors": setup_errors, "skipped": len(skipped_ids),
    "expected_failures": len(result.expectedFailures),
    "unexpected_successes": len(result.unexpectedSuccesses),
    "seconds": round(time.time() - started, 2), "detail": first,
}), flush=True)
'''


class RunnerError(Exception):
    """
        The suite cannot be run: no library with a test suite, or no
        interpreter.
    """


def find_python315(given: str) -> str:
    """
        Finds CPython 3.15: the given path, else `uv python find 3.15`, else
        python3.15 on PATH.

        :param given: The --python argument ("" when not given).

        :returns: The interpreter path.
        :raises: RunnerError
    """
    if given != "":
        return given
    try:
        proc = subprocess.run(["uv", "python", "find", "3.15"], capture_output=True, text=True)
        found_by_uv = proc.stdout.strip()
        if proc.returncode == 0 and found_by_uv != "":
            return found_by_uv
    except OSError:
        pass
    err_msg = "run_cpython_tests: no CPython 3.15 for --baseline: pass --python or run `uv python install 3.15`"
    raise RunnerError(err_msg)


def all_test_modules(library: str) -> list:
    """
        Every test module of the suite: test_*.py files and test_* packages.

        :param library: The library directory holding test/.

        :returns: Their names, sorted.
    """
    test_dir = os.path.join(library, "test")
    names = []
    for entry in sorted(os.listdir(test_dir)):
        path = os.path.join(test_dir, entry)
        if entry.startswith("test_") is False:
            continue
        if entry.endswith(".py") is True:
            names.append(entry[:-3])
        elif os.path.isdir(path) is True and os.path.isfile(os.path.join(path, "__init__.py")) is True:
            names.append(entry)
    return names


def kill_group(pid: int) -> None:
    """
        Stops what is left of a process group: the processes a test module
        started and did not wait for.

        :param pid: The group's leader (the test run's process id).
    """
    try:
        os.killpg(pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    except PermissionError:
        pass
    return


def run_module(interpreter: list, driver: str, library: str, name: str, timeout: int) -> dict:
    """
        Runs one test module and reads its result line.

        :param interpreter: The command that runs a script.
        :param driver: The driver script's path.
        :param library: The library directory holding test/.
        :param name: The test module.
        :param timeout: Seconds before the run is stopped.

        :returns: The result: status, counts and a detail.
    """
    command = interpreter + [driver, library, name, RESULT_TAG.strip() + " "]
    started = time.time()
    # Its own process group, so the subprocesses a test starts are stopped
    # with it instead of being left running.
    proc = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                            stdin=subprocess.DEVNULL, cwd=tempfile.gettempdir(), start_new_session=True)
    try:
        stdout, stderr = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        kill_group(pid=proc.pid)
        proc.communicate()
        result = {"status": "timeout", "detail": f"over {timeout} s"}
        return result
    kill_group(pid=proc.pid)
    proc.stdout = stdout
    proc.stderr = stderr
    for line in proc.stdout.splitlines():
        # A test that prints without a final newline (test_format's
        # verbose output) leaves the tag in the middle of a line.
        at = line.rfind(RESULT_TAG)
        if at >= 0:
            result = json.loads(line[at + len(RESULT_TAG):])
            return result
    tail = [line for line in (proc.stderr or proc.stdout).strip().splitlines() if line.strip()]
    detail = tail[-1].strip()[:200] if len(tail) > 0 else f"exit status {proc.returncode}"
    elapsed = round(time.time() - started, 2)
    result = {"status": "crash", "detail": detail, "seconds": elapsed}
    return result


def summary_cell(result: dict) -> str:
    """
        A result as one table cell: "passed/run", or the status.

        :param result: The result of run_module.

        :returns: The cell text.
    """
    if result.get("status") != "ran":
        cell = result.get("status", "")
        return cell
    run = result["run"]
    bad = result["failures"] + result["errors"]
    passed = run - bad - result["skipped"] - result["expected_failures"]
    cell = f"{passed}/{run}"
    return cell


def write_report(path: str, rows: list, baseline: bool) -> None:
    """
        Writes the Markdown report.

        :param path: specs/cpython-tests.md.
        :param rows: (name, loup-python result, CPython result or None) for each module.
        :param baseline: Whether CPython's results are included.
    """
    ran = [r for name, r, b in rows if r.get("status") == "ran"]
    total_run = sum(r["run"] for r in ran)
    total_bad = sum(r["failures"] + r["errors"] for r in ran)
    total_skipped = sum(r["skipped"] + r["expected_failures"] for r in ran)
    lines = [
        "# CPython's test suite on loup-python",
        "",
        "Generated by `python3 tools/run_cpython_tests.py`; do not edit by hand.",
        "",
        f"{len(rows)} test modules: {len(ran)} ran, {len(rows) - len(ran)} did not (import error, crash or timeout).",
        f"Of the {total_run} tests that ran, {total_run - total_bad - total_skipped} passed, "
        f"{total_bad} failed or raised, and {total_skipped} were skipped or expected to fail.",
        "",
        "A cell is passed/run tests, or what stopped the module. Skipped tests count in run but not in",
        "passed. *Failed*, *Errors* and *Skipped* count tests: a test whose subtests fail or skip counts",
        "once, a test that both fails and raises counts as failed, and one that fails or raises is not",
        "also skipped. Errors in setUpModule or setUpClass are shown apart. test_class and test_with",
        "load with a stand-in for the few `_testinternalcapi` names they import, which skips the tests",
        "of CPython's internals that call them.",
        "*Detail* is the first failure's last line, or the error that stopped the module.",
        "",
    ]
    if baseline is True:
        lines.append("| Module | loup-python | CPython 3.15 | Failed | Errors | Skipped | Detail |")
        lines.append("|---|---|---|---|---|---|---|")
    else:
        lines.append("| Module | loup-python | Failed | Errors | Skipped | Detail |")
        lines.append("|---|---|---|---|---|---|")
    for name, result, base in rows:
        cells = [f"`{name}`", summary_cell(result=result)]
        if baseline is True:
            cells.append(summary_cell(result=base) if base is not None else "")
        if result.get("status") == "ran":
            errors = str(result["errors"])
            setup = result.get("setup_errors", 0)
            if setup > 0:
                errors = f"{errors} (+{setup} in setup)"
            cells += [str(result["failures"]), errors, str(result["skipped"])]
        else:
            cells += ["", "", ""]
        detail = result.get("detail", "").replace("|", "\\|").replace("\n", " ")
        cells.append(detail)
        lines.append("| " + " | ".join(cells) + " |")
    lines.append("")
    text = "\n".join(lines)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)
    return


def main() -> int:
    """
        Entry point.

        :returns: The process exit status.
    """
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    parser = argparse.ArgumentParser(description="Run CPython's test suite on loup-python.")
    parser.add_argument("modules", nargs="*", help="test modules (default: a core set)")
    parser.add_argument("--all", action="store_true", help="every test module of the suite")
    parser.add_argument("--bin", default=os.path.join(root, "build", "loup-python"), help="the loup-python executable")
    parser.add_argument("--library", default=os.path.join(root, "build", "lib", "loup-python3.15"),
                        help="the library directory holding test/")
    parser.add_argument("--timeout", type=int, default=120, help="seconds per module")
    parser.add_argument("--baseline", action="store_true", help="also run each module on CPython 3.15")
    parser.add_argument("--python", default="", help="CPython 3.15 for --baseline")
    parser.add_argument("--report", default=os.path.join(root, "specs", "cpython-tests.md"),
                        help="where to write the report ('-' for none)")
    args = parser.parse_args()
    try:
        if os.path.isdir(os.path.join(args.library, "test")) is False:
            err_msg = (f"run_cpython_tests: {args.library} has no test/: install it with "
                       "`python3 tools/install_stdlib.py --tests-from <Python-3.15.x>/Lib`")
            raise RunnerError(err_msg)
        if args.all is True:
            modules = all_test_modules(library=args.library)
        elif len(args.modules) > 0:
            modules = args.modules
        else:
            modules = DEFAULT_MODULES
        cpython = [find_python315(given=args.python), "-I"] if args.baseline is True else None
    except RunnerError as err:
        print(err, file=sys.stderr)
        status = 1
        return status
    with tempfile.TemporaryDirectory() as scratch:
        driver = os.path.join(scratch, "loup_test_driver.py")
        with open(driver, "w", encoding="utf-8") as handle:
            handle.write(DRIVER)
        rows = []
        for name in modules:
            result = run_module(interpreter=[args.bin], driver=driver, library=args.library,
                                name=name, timeout=args.timeout)
            base = None
            if cpython is not None:
                base = run_module(interpreter=cpython, driver=driver, library=args.library,
                                  name=name, timeout=args.timeout)
            rows.append((name, result, base))
            shown = summary_cell(result=result)
            if base is not None:
                shown = f"{shown} (CPython {summary_cell(result=base)})"
            print(f"{name:32} {shown:24} {result.get('detail', '')[:90]}", flush=True)
    if args.report != "-":
        write_report(path=args.report, rows=rows, baseline=args.baseline)
        print("wrote " + os.path.relpath(args.report, root))
    status = 0
    return status


if __name__ == "__main__":
    sys.exit(main())
