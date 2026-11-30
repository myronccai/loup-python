"""
    Installs CPython 3.15's standard library as files for loup-python ("the
    library on disk", specs/stdlib-plan.md section 6).

    loup-python searches <prefix>/lib/loup-python3.15 after its own embedded
    modules, so CPython's modules that loup-python has no version of are
    found there. A development build (build/loup-python) uses
    build/lib/loup-python3.15, the default destination.

    Everything in CPython's library directory is copied except compiled
    files, site-packages, lib-dynload, the build configuration and the Tk
    packages (out of scope: specs/stdlib-plan.md section 8). The test suite
    (Lib/test) is copied when the source has it and --with-tests is given,
    or from another library with --tests-from (an installed CPython, which
    has the generated _sysconfigdata module, usually has no test suite; a
    source release has the suite but not that module).

    Usage:
        python3 tools/install_stdlib.py                    # into build/lib/loup-python3.15
        python3 tools/install_stdlib.py --prefix /opt/lp   # into /opt/lp/lib/loup-python3.15
        python3 tools/install_stdlib.py --from ~/cpython/Lib --with-tests
        python3 tools/install_stdlib.py --tests-from ~/Python-3.15.2/Lib   # uv's CPython plus the source's Lib/test
"""

import argparse
import os
import shutil
import subprocess
import sys


MARKER = "LOUP-PYTHON-STDLIB.txt"
LIB_NAME = "loup-python3.15"
SKIP_DIRS = {"__pycache__", "site-packages", "lib-dynload", "tkinter", "idlelib", "turtledemo"}
TEST_DIRS = {"test", "tests", "idle_test"}


class InstallError(Exception):
    """
        The library cannot be installed: a missing source or a destination
        this tool did not make.
    """


def find_python315(given: str) -> str:
    """
        Finds CPython 3.15: the given path, else `uv python find 3.15`, else
        python3.15 on PATH.

        :param given: The --python argument ("" when not given).

        :returns: The interpreter path.
        :raises: InstallError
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
    found = shutil.which("python3.15")
    if found is not None:
        return found
    err_msg = "install_stdlib: no CPython 3.15: pass --python or --from, or run `uv python install 3.15`"
    raise InstallError(err_msg)


def library_of(python: str) -> tuple:
    """
        Asks a CPython interpreter for its library directory and version.

        :param python: The interpreter.

        :returns: (library directory, version string such as "3.15.2").
        :raises: InstallError
    """
    probe = "import sys, sysconfig; print(sysconfig.get_path('stdlib')); print(sys.version.split()[0])"
    proc = subprocess.run([python, "-I", "-c", probe], capture_output=True, text=True)
    if proc.returncode != 0:
        err_msg = "install_stdlib: {} failed: {}".format(python, proc.stderr.strip())
        raise InstallError(err_msg)
    lines = proc.stdout.strip().splitlines()
    libdir, version = lines
    if version.startswith("3.15.") is False:
        err_msg = "install_stdlib: {} is Python {}, not 3.15".format(python, version)
        raise InstallError(err_msg)
    result = (libdir, version)
    return result


def check_destination(dest: str) -> None:
    """
        Refuses a destination that holds files this tool did not install.

        :param dest: The destination directory.

        :raises: InstallError
    """
    if os.path.exists(dest) is False:
        return
    if os.path.isdir(dest) is False:
        err_msg = "install_stdlib: {} exists and is not a directory".format(dest)
        raise InstallError(err_msg)
    entries = os.listdir(dest)
    marker_path = os.path.join(dest, MARKER)
    if len(entries) > 0 and os.path.isfile(marker_path) is False:
        err_msg = "install_stdlib: {} is not a library this tool installed: remove it or pick another --prefix".format(dest)
        raise InstallError(err_msg)
    return


def skipped_dir(name: str, with_tests: bool) -> bool:
    """
        Whether a directory of the library is left out.

        :param name: The directory's name.
        :param with_tests: Whether the test suites are copied.

        :returns: True to leave it out.
    """
    if name in SKIP_DIRS:
        return True
    if name.startswith("config-") is True:
        return True
    if with_tests is False and name in TEST_DIRS:
        return True
    return False


def copy_library(source: str, target: str, with_tests: bool) -> tuple:
    """
        Copies the library's files from source to target.

        :param source: CPython's library directory.
        :param target: The new directory to fill (it must not exist).
        :param with_tests: Whether the test suites are copied.

        :returns: (number of files, total bytes).
    """
    count = 0
    total = 0
    for dirpath, dirnames, filenames in os.walk(source):
        kept = [d for d in sorted(dirnames) if skipped_dir(name=d, with_tests=with_tests) is False]
        dirnames[:] = kept
        rel_dir = os.path.relpath(dirpath, source)
        out_dir = os.path.normpath(os.path.join(target, rel_dir))
        os.makedirs(out_dir, exist_ok=True)
        for filename in sorted(filenames):
            if filename.endswith(".pyc") is True:
                continue
            from_path = os.path.join(dirpath, filename)
            if os.path.islink(from_path) is True:
                continue
            to_path = os.path.join(out_dir, filename)
            shutil.copyfile(from_path, to_path)
            count += 1
            total += os.path.getsize(to_path)
    result = (count, total)
    return result


def copy_tests(tests_root: str, target: str) -> tuple:
    """
        Copies the test suite (tests_root/test) into target/test.

        :param tests_root: A library directory holding test/ (a CPython
            source release's Lib).
        :param target: The library directory being filled.

        :returns: (number of files, total bytes).
        :raises: InstallError
    """
    source = os.path.join(tests_root, "test")
    if os.path.isdir(source) is False:
        err_msg = "install_stdlib: {} has no test/ directory".format(tests_root)
        raise InstallError(err_msg)
    counts = copy_library(source=source, target=os.path.join(target, "test"), with_tests=True)
    return counts


def install(source: str, dest: str, version: str, with_tests: bool, tests_from: str) -> tuple:
    """
        Replaces dest with a copy of the library at source.

        :param source: CPython's library directory.
        :param dest: The destination directory.
        :param version: The CPython version, for the marker file.
        :param with_tests: Whether the test suites are copied.

        :returns: (number of files, total bytes).
        :raises: InstallError
    """
    landmark = os.path.join(source, "os.py")
    if os.path.isfile(landmark) is False:
        err_msg = "install_stdlib: {} is not a Python library directory (no os.py)".format(source)
        raise InstallError(err_msg)
    check_destination(dest=dest)
    staging = dest + ".new"
    if os.path.exists(staging) is True:
        shutil.rmtree(staging)
    counts = copy_library(source=source, target=staging, with_tests=with_tests)
    if tests_from != "":
        test_count, test_total = copy_tests(tests_root=tests_from, target=staging)
        files, total = counts
        counts = (files + test_count, total + test_total)
    marker_lines = [
        "CPython {} standard library, installed for loup-python by tools/install_stdlib.py.".format(version),
        "CPython's license: LICENSE.txt in this directory, or the PSF license in loup-python's LICENSE.",
        "",
    ]
    marker_text = "\n".join(marker_lines)
    with open(os.path.join(staging, MARKER), "w", encoding="utf-8") as handle:
        handle.write(marker_text)
    if os.path.exists(dest) is True:
        shutil.rmtree(dest)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    os.rename(staging, dest)
    return counts


def main() -> int:
    """
        Entry point.

        :returns: The process exit status.
    """
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    parser = argparse.ArgumentParser(description="Install CPython 3.15's library for loup-python.")
    parser.add_argument("--python", default="", help="CPython 3.15 to copy from (default: uv python find 3.15)")
    parser.add_argument("--from", dest="source", default="", help="a library directory to copy instead, such as a CPython checkout's Lib")
    parser.add_argument("--prefix", default="", help="install into PREFIX/lib/" + LIB_NAME + " (default: build/lib/" + LIB_NAME + ")")
    parser.add_argument("--with-tests", action="store_true", help="also copy the test suite (Lib/test), when the source has it")
    parser.add_argument("--tests-from", default="", help="copy the test suite from this library directory (a source release's Lib)")
    args = parser.parse_args()
    try:
        if args.source != "":
            source = os.path.abspath(os.path.expanduser(args.source))
            version = "3.15"
        else:
            python = find_python315(given=args.python)
            source, version = library_of(python=python)
        if args.prefix != "":
            prefix = os.path.abspath(os.path.expanduser(args.prefix))
            dest = os.path.join(prefix, "lib", LIB_NAME)
        else:
            dest = os.path.join(root, "build", "lib", LIB_NAME)
        tests_from = os.path.abspath(os.path.expanduser(args.tests_from)) if args.tests_from != "" else ""
        count, total = install(source=source, dest=dest, version=version, with_tests=args.with_tests,
                               tests_from=tests_from)
    except InstallError as err:
        print(err, file=sys.stderr)
        status = 1
        return status
    megabytes = total / (1024 * 1024)
    print("installed {} files ({:.1f} MB) of CPython {}'s library into {}".format(count, megabytes, version, dest))
    status = 0
    return status


if __name__ == "__main__":
    sys.exit(main())
