"""
    Regenerates specs/stdlib-modules.md: the status of every public module
    of CPython 3.15's standard library on loup-python (specs/stdlib-plan.md).

    Four measurements:
    1. Import sweep. CPython's own library sources, unmodified, are copied
       to a work directory. For each public module, loup-python runs a
       script there that imports it, so CPython's source is the one found.
    2. C modules. For each module, CPython clears its loaded modules down to
       the import machinery, imports the module with an `__import__` hook,
       and lists the C modules whose import statements ran.
    3. Syntax. CPython's `ast` finds the newer syntax each module's own
       files use.
    4. Parsing. loup-python compiles every library file and counts those it
       parses.

    `antigravity` is never imported in CPython, because importing it opens a
    web browser. `this` prints the Zen of Python when imported, so only the
    last line of a probe's output is read.

    Usage: python3 tools/stdlib_survey.py [--python PYTHON3.15] [--bin LOUP_PYTHON]
                                          [--jobs N] [--work DIR] [--out FILE]
"""

import argparse
import concurrent.futures
import datetime
import json
import os
import re
import shutil
import subprocess
import sys


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# The plan milestone that provides each C module (specs/stdlib-plan.md, section 5).
MILESTONE_OF = {}
for _level, _names in (
    (1, "builtins _weakref _abc _types _typing sys"),
    (2, "_codecs _collections _functools _operator itertools _io _sre _struct binascii unicodedata math "
        "_math_integer cmath time _random _json _heapq _bisect _datetime _decimal _pickle _statistics _locale "
        "_string _stat errno atexit gc _contextvars _imp marshal _signal _thread _warnings _tokenize _ast "
        "_opcode _sysconfig posix zipimport"),
    (3, "pwd grp fcntl termios select _socket _posixsubprocess resource syslog mmap _posixshmem "
        "_multiprocessing _queue _asyncio _uuid readline _interpreters"),
    (4, "zlib _bz2 _lzma _zstd _hashlib _md5 _sha1 _sha2 _sha3 _blake2 _hmac _ssl _sqlite3 pyexpat "
        "_elementtree _csv array _ctypes _curses _curses_panel _dbm _zoneinfo _scproxy _multibytecodec "
        "_codecs_cn _codecs_hk _codecs_iso2022 _codecs_jp _codecs_kr _codecs_tw"),
    (5, "_symtable _lsprof _tracemalloc faulthandler _suggestions _remote_debugging _interpqueues _interpchannels"),
):
    for _name in _names.split():
        MILESTONE_OF[_name] = _level

# C modules that almost every module needs, left out of the table's column.
CORE = set("builtins sys _io _abc _thread _types _weakref _collections _operator itertools _functools "
           "_codecs _sre _stat posix errno time".split())

# C modules CPython can do without, because a pure-Python fallback exists.
FALLBACK = set("_heapq _bisect _json _pickle _datetime _decimal _operator _abc _warnings _statistics "
               "_locale _asyncio _queue _uuid _zoneinfo _elementtree".split())

SKIP = {"msvcrt": "Windows only", "nt": "Windows only", "winreg": "Windows only", "winsound": "Windows only",
        "tkinter": "Tk GUI", "idlelib": "Tk GUI", "turtle": "Tk GUI", "turtledemo": "Tk GUI"}

# Modules whose milestone is set by what they are, not by their imports.
FLOOR = {"dis": 5, "opcode": 5, "profiling": 5, "pdb": 5, "bdb": 5, "trace": 5, "cProfile": 5,
         "profile": 5, "symtable": 5, "tracemalloc": 5, "faulthandler": 5, "ctypes": 4,
         "antigravity": 3, "webbrowser": 3}

# Never imported in CPython by the survey.
NO_CPYTHON_IMPORT = {"antigravity"}

DEP_PROBE = r'''
import builtins
import json
import sys

target = sys.argv[1]
KEEP = {"sys", "builtins", "_imp", "_frozen_importlib", "_frozen_importlib_external", "__main__",
        "_thread", "_warnings", "_weakref", "_io", "marshal", "posix", "time", "_codecs", "zipimport"}
for k in list(sys.modules):
    if k not in KEEP:
        del sys.modules[k]
seen = set()
orig = builtins.__import__


def record(n):
    parts = n.split(".")
    for i in range(1, len(parts) + 1):
        seen.add(".".join(parts[:i]))


def hook(name, globals=None, locals=None, fromlist=(), level=0):
    m = orig(name, globals, locals, fromlist, level)
    if level == 0:
        absname = name
    else:
        pkg = (globals or {}).get("__package__") or ""
        base = pkg.rsplit(".", level - 1)[0] if level > 1 else pkg
        absname = base + ("." + name if name else "")
    if absname:
        record(absname)
    for f in fromlist or ():
        if absname + "." + f in sys.modules:
            record(absname + "." + f)
    return m


builtins.__import__ = hook
err = None
try:
    __import__(target)
except Exception as e:
    err = repr(e)
builtins.__import__ = orig
c = []
for n in sorted(seen):
    mod = sys.modules.get(n)
    f = getattr(mod, "__file__", None) if mod is not None else None
    if n in sys.builtin_module_names or (f is not None and f.endswith(".so")):
        c.append(n)
print(json.dumps({"c": c, "err": err}))
'''

SYNTAX_PROBE = r"""
import ast
import json
import re
import sys


def features(path):
    out = set()
    src = open(path, encoding="utf-8", errors="replace").read()
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return out
    for node in ast.walk(tree):
        if hasattr(ast, "TemplateStr") and isinstance(node, ast.TemplateStr):
            out.add("t-strings")
        elif isinstance(node, ast.TypeAlias) or getattr(node, "type_params", None):
            out.add("type params")
        elif isinstance(node, ast.TryStar):
            out.add("except*")
        elif isinstance(node, ast.JoinedStr):
            seg = ast.get_source_segment(src, node) or ""
            m = re.match(r"[rRbBfFuU]*('''|\"\"\"|'|\")", seg)
            if m:
                q = m.group(1)[0]
                for v in node.values:
                    if isinstance(v, ast.FormattedValue):
                        vs = ast.get_source_segment(src, v.value) or ""
                        if q in vs or "\\" in vs or ("\n" in vs and len(m.group(1)) == 1):
                            out.add("3.12 f-strings")
    return out


result = {}
for item in json.load(sys.stdin):
    name, files = item
    found = set()
    for f in files:
        found |= features(f)
    result[name] = sorted(found)
print(json.dumps(result))
"""

# One sample of each syntax feature SYNTAX_PROBE reports, compiled on
# loup-python to see which it still lacks.
FEATURE_SAMPLES = {
    "t-strings": 't"{1}"\n',
    "type params": "def f[T](x: T) -> T:\n    return x\ntype A[K] = list[K]\nclass C[V]:\n    pass\n",
    "except*": "try:\n    pass\nexcept* ValueError:\n    pass\n",
    "3.12 f-strings": 'f"{"a"}" + f"{\'\\n\'}" + f"{1 +\n 2}"\n',
}

FEATURE_PROBE = """
import json
import sys
samples = json.loads(sys.stdin.read())
lacking = []
for name, source in sorted(samples.items()):
    try:
        compile(source, "<" + name + ">", "exec")
    except SyntaxError:
        lacking.append(name)
print(json.dumps(lacking))
"""


def lacking_features(loup_python: str) -> set:
    """
        The syntax features of FEATURE_SAMPLES loup-python cannot compile.

        :param loup_python: The loup-python executable.

        :returns: The names of the features it lacks.
    """
    proc = subprocess.run([loup_python, "-I", "-S", "-c", FEATURE_PROBE], input=json.dumps(FEATURE_SAMPLES),
                          capture_output=True, text=True, timeout=120)
    lines = proc.stdout.strip().splitlines()
    if len(lines) == 0:
        err_msg = "the feature probe printed nothing: " + proc.stderr.strip()
        raise RuntimeError(err_msg)
    lacking = set(json.loads(lines[-1]))
    return lacking


PARSE_PROBE = r'''
import sys

ok = 0
failures = {}
files = [l.strip() for l in open(sys.argv[1]) if l.strip()]
for f in files:
    try:
        compile(open(f).read(), f, "exec")
        ok += 1
    except SyntaxError as e:
        msg = str(e).split(" (")[0]
        failures[msg] = failures.get(msg, 0) + 1
    except Exception as e:
        k = type(e).__name__
        failures[k] = failures.get(k, 0) + 1
print("PARSED", ok, len(files))
for k in failures:
    print("FAIL", failures[k], k)
'''


class SurveyError(Exception):
    """
        A survey step that could not run.
    """


def find_python315(given: str) -> str:
    """
        Finds CPython 3.15: the given path, else `uv python find 3.15`, else python3.15 on PATH.

        :param given: The --python argument ("" when not given).

        :returns: The interpreter path.
        :raises: SurveyError
    """
    if given != "":
        return given
    try:
        proc = subprocess.run(["uv", "python", "find", "3.15"], capture_output=True, text=True)
        if proc.returncode == 0 and proc.stdout.strip() != "":
            path = proc.stdout.strip()
            return path
    except OSError:
        pass
    found = shutil.which("python3.15")
    if found is not None:
        return found
    err_msg = "stdlib_survey: no CPython 3.15: pass --python, or install it with `uv python install 3.15`"
    raise SurveyError(err_msg)


def run_python(python: str, code: str, args: list, stdin_text: str = "", timeout: int = 120) -> str:
    """
        Runs a probe in CPython, isolated (-I -S).

        :param python: The interpreter.
        :param code: The probe's source.
        :param args: Its arguments.
        :param stdin_text: Text for its standard input.
        :param timeout: Seconds before it is stopped.

        :returns: Its standard output.
    """
    proc = subprocess.run([python, "-I", "-S", "-c", code] + args, input=stdin_text,
                          capture_output=True, text=True, timeout=timeout)
    output = proc.stdout
    return output


def stdlib_layout(python: str) -> tuple:
    """
        Asks CPython for its library directory and its public module names.

        :param python: The interpreter.

        :returns: (library directory, sorted public module names, version text).
    """
    code = ("import json, sys, sysconfig; print(json.dumps([sysconfig.get_paths()['stdlib'], "
            "sorted(n for n in sys.stdlib_module_names if not n.startswith('_')), sys.version.split()[0]]))")
    data = json.loads(run_python(python=python, code=code, args=[]).strip().splitlines()[-1])
    result = (data[0], data[1], data[2])
    return result


def copy_library(libdir: str, dest: str) -> list:
    """
        Copies CPython's library .py files (no tests, no site-packages) to dest.

        :param libdir: CPython's library directory.
        :param dest: The destination directory, emptied first.

        :returns: The copied files, relative to dest.
    """
    if os.path.isdir(dest) is True:
        shutil.rmtree(dest)
    skip_dirs = {"test", "tests", "idle_test", "__pycache__", "site-packages"}
    copied = []
    for dirpath, dirnames, filenames in os.walk(libdir):
        dirnames[:] = sorted(d for d in dirnames if d not in skip_dirs)
        rel_dir = os.path.relpath(dirpath, libdir)
        for filename in sorted(filenames):
            if filename.endswith(".py") is False:
                continue
            rel = os.path.normpath(os.path.join(rel_dir, filename))
            target = os.path.join(dest, rel)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            shutil.copyfile(os.path.join(dirpath, filename), target)
            copied.append(rel)
    return copied


def sweep_one(loup_python: str, lib: str, name: str) -> tuple:
    """
        Imports one module on loup-python from CPython's copied sources.

        :param loup_python: The loup-python executable.
        :param lib: The copied library directory.
        :param name: The module name.

        :returns: (name, imported, combined output).
    """
    script = os.path.join(lib, "_survey_" + name + ".py")
    with open(script, "w", encoding="utf-8") as fh:
        # os first, as CPython's site has imported it before any script
        # runs (otherwise genericpath -> os -> posixpath -> genericpath is
        # a circular import, in CPython too).
        fh.write("import os\nimport " + name + "\nprint('IMPORTED')\n")
    try:
        proc = subprocess.run([loup_python, script], capture_output=True, text=True, timeout=30, cwd=lib)
        output = proc.stdout + proc.stderr
    except subprocess.TimeoutExpired:
        output = "TimeoutError: no result in 30 s"
    os.remove(script)
    imported = "IMPORTED" in output
    result = (name, imported, output)
    return result


IMPORTABLE_PROBE = """
import importlib
import sys
for name in sys.argv[1:]:
    try:
        importlib.import_module(name)
    except Exception:
        continue
    print("HAS " + name)
"""


def importable_modules(loup_python: str, work: str, names: list) -> set:
    """
        The modules among names that loup-python imports by itself (its
        lib/ files, its Loup extension modules and the modules built into
        the interpreter), without CPython's library on the path.

        :param loup_python: The loup-python executable.
        :param work: A scratch directory to run in.
        :param names: The module names to try.

        :returns: The names that imported.
    """
    script = os.path.join(work, "importable_probe.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(IMPORTABLE_PROBE)
    proc = subprocess.run([loup_python, "-I", "-S", script] + sorted(names), capture_output=True, text=True,
                          timeout=300, cwd=work)
    found = set()
    for line in proc.stdout.splitlines():
        if line.startswith("HAS ") is True:
            found.add(line[4:])
    return found


def first_blocker(output: str) -> str:
    """
        Summarizes why an import failed, from loup-python's output.

        :param output: The output of the import script.

        :returns: Text for the table's "Today" column.
    """
    lines = output.strip().splitlines()
    last = ""
    for line in reversed(lines):
        if line.startswith(" ") is False and line.startswith("Traceback") is False and line.strip() != "":
            last = line
            break
    # "No module named 'x'", or CPython 3.15's "Standard library module 'x'
    # was not found" (and "Unsupported platform for ..." left as it is).
    m = re.match(r"ModuleNotFoundError: (?:No module named|Standard library module) '([^']+)'", last)
    if m is not None:
        result = "needs `" + m.group(1) + "`"
        return result
    source_line = ""
    for i, line in enumerate(lines):
        if line.startswith("SyntaxError") and i > 0:
            source_line = lines[i - 1]
    if re.search(r"(?<![\w'\"])t['\"]", source_line) is not None:
        return "syntax: t-string"
    if "f-string" in last or re.search(r"(?<![\w'\"])f['\"]", source_line) is not None:
        return "syntax: 3.12 f-string"
    if last.startswith("NameError") and "'" in last:
        result = "no `" + last.split("'")[1] + "` builtin"
        return result
    if last.startswith("ImportError"):
        return "import error"
    if last.startswith("TimeoutError"):
        return "timed out"
    result = last[:40]
    return result


def own_modules() -> dict:
    """
        The modules loup-python ships its own version of.

        :returns: A dict from top-level module name to "Python" or "Loup".
    """
    own = {}
    lib = os.path.join(ROOT, "lib")
    for dirpath, dirnames, filenames in os.walk(lib):
        for filename in filenames:
            if filename.endswith(".py") is True:
                rel = os.path.relpath(os.path.join(dirpath, filename), lib)
                own[rel.split(os.sep)[0].replace(".py", "")] = "Python"
    for name in ("math", "sys", "time"):
        own[name] = "Loup"
    return own


def module_files(lib: str, name: str) -> list:
    """
        The source files of one module: its file, or every file of its package.

        :param lib: The copied library directory.
        :param name: The module name.

        :returns: Absolute paths.
    """
    path = os.path.join(lib, name)
    files = []
    if os.path.isdir(path) is True:
        for dirpath, dirnames, filenames in os.walk(path):
            files.extend(os.path.join(dirpath, f) for f in filenames if f.endswith(".py"))
    elif os.path.isfile(path + ".py") is True:
        files.append(path + ".py")
    return files


def milestone(name: str, imported: bool, feats: list, c_mods: list, provided: set) -> str:
    """
        The milestone that should make a module work (specs/stdlib-plan.md).

        :param name: The module name.
        :param imported: Whether it imports on loup-python today.
        :param feats: The newer syntax its files use.
        :param c_mods: The C modules it loads in CPython.
        :param provided: The C modules loup-python has its own version of.

        :returns: "works", "skip: <reason>" or the milestone number.
    """
    if name in SKIP:
        result = "skip: " + SKIP[name]
        return result
    needed = [c for c in c_mods if c not in ("builtins", "sys") and c not in CORE and c not in FALLBACK
              and c not in provided]
    if imported is True and len(feats) == 0 and len(needed) == 0:
        return "works"
    level = 1
    for c in c_mods:
        if c in ("builtins", "sys"):
            continue
        level = max(level, MILESTONE_OF.get(c, 2))
    level = max(level, FLOOR.get(name, 0))
    result = str(level)
    return result


def render(version: str, rows: list, parse_line: str, parse_failures: list) -> str:
    """
        The text of specs/stdlib-modules.md.

        :param version: The CPython version measured.
        :param rows: Per module: (name, own, today, feats, extra C modules, milestone).
        :param parse_line: "N of M" library files parsed.
        :param parse_failures: (count, message) of files that did not parse.

        :returns: The document.
    """
    counts = {}
    for row in rows:
        counts[row[5]] = counts.get(row[5], 0) + 1
    today = datetime.date.today().isoformat()
    lines = [
        "# Standard library module status",
        "",
        "The status of each public module of CPython " + version + "'s standard library on",
        "loup-python: the " + str(len(rows)) + " names in `sys.stdlib_module_names` without a leading",
        "underscore. The plan this tracks is [stdlib-plan.md](stdlib-plan.md).",
        "Generated by `python3 tools/stdlib_survey.py` on " + today + " with the native build.",
        "",
        "## Columns",
        "",
        "- **loup-python's own:** loup-python ships its own version of the module,",
        "  written in Python (`lib/`) or in Loup. In the plan's approach these are",
        "  replaced by CPython's sources.",
        "- **Today:** what happens when a script imports the module (after `os`, which",
        "  CPython's `site` has imported by then) and CPython's own source for it,",
        "  unmodified, is the one found. \"imports\" means the import",
        "  succeeded. Otherwise the column gives the first thing that stopped it: a",
        "  missing C module, or syntax loup-python cannot parse yet. A package row",
        "  covers `import package` only, which for some packages (such as `email`,",
        "  `urllib` and `concurrent`) is an almost empty `__init__.py`.",
        "- **New syntax:** syntax loup-python lacks, used by the module's own source",
        "  files. Found with CPython's `ast`; a sample of each kind (t-strings, type",
        "  parameters, `except*`, 3.12 f-strings) is compiled on loup-python, and only",
        "  the kinds it rejects are listed.",
        "- **C modules:** the C modules that importing the module really loads in",
        "  CPython. They are measured by clearing CPython's loaded modules down to",
        "  the import machinery, re-executing everything, and logging each import",
        "  statement that runs. The core set that almost every module needs is",
        "  left out: " + ", ".join("`" + c + "`" for c in sorted(CORE - {"builtins", "sys"})) + " (plus `builtins`",
        "  and `sys`). Modules that load only on first use (`lazy import`) are not",
        "  counted, and `antigravity` is not imported in CPython (it opens a web",
        "  browser).",
        "- **Milestone:** the plan milestone after which the module should import",
        "  and work: the latest milestone among its syntax and C-module needs.",
        "  \"works\" means it already imports from CPython's source, with no C",
        "  module missing that lacks a pure-Python fallback (a C module",
        "  loup-python has its own version of, in `lib/`, as a Loup extension module",
        "  or in the interpreter, is not missing, even where that version is",
        "  partial: see python-subset.md). \"skip\" means out of scope.",
        "",
        "## Summary",
        "",
        "| Milestone | Modules |",
        "|---|---|",
        "| works today | " + str(counts.get("works", 0)) + " |",
        "| 1: language and the Loup extension interface | " + str(counts.get("1", 0)) + " |",
        "| 2: core runtime modules | " + str(counts.get("2", 0)) + " |",
        "| 3: operating-system services | " + str(counts.get("3", 0)) + " |",
        "| 4: C library bindings | " + str(counts.get("4", 0)) + " |",
        "| 5: introspection and tooling | " + str(counts.get("5", 0)) + " |",
        "| out of scope (Windows only, Tk GUI) | " + str(sum(v for k, v in counts.items() if k.startswith("skip"))) + " |",
        "",
        "loup-python parses " + parse_line + " library source files.",
    ]
    if len(parse_failures) > 0:
        lines.append("The rest fail on:")
        lines.append("")
        lines.append("| Error | Files |")
        lines.append("|---|---|")
        for count, message in parse_failures:
            lines.append("| " + message.replace("|", "\\|") + " | " + str(count) + " |")
    lines.extend([
        "",
        "## Modules",
        "",
        "| Module | loup-python's own | Today (CPython's source, unmodified) | New syntax | C modules beyond the core set | Milestone |",
        "|---|---|---|---|---|---|",
    ])
    for name, own, today_text, feats, extra, ms in rows:
        lines.append("| `" + name + "` | " + own + " | " + today_text + " | " + ", ".join(feats) + " | "
                     + ", ".join("`" + c + "`" for c in extra) + " | " + ms + " |")
    text = os.linesep.join(lines) + os.linesep
    return text


def main() -> int:
    """
        Command-line entry point.

        :returns: The process exit status.
    """
    parser = argparse.ArgumentParser(description="Regenerate specs/stdlib-modules.md.")
    parser.add_argument("--python", default="", help="CPython 3.15 (default: uv python find 3.15)")
    parser.add_argument("--bin", default=os.path.join(ROOT, "build", "loup-python"), help="the loup-python executable")
    parser.add_argument("--jobs", type=int, default=8, help="parallel probes")
    parser.add_argument("--work", default=os.path.join(ROOT, ".temp", "stdlib-survey"), help="work directory")
    parser.add_argument("--out", default=os.path.join(ROOT, "specs", "stdlib-modules.md"), help="output file")
    opts = parser.parse_args()
    try:
        python = find_python315(given=opts.python)
    except SurveyError as e:
        print(str(e), file=sys.stderr)
        return 2
    if os.path.isfile(opts.bin) is False:
        print("stdlib_survey: no loup-python at " + opts.bin + " (run tools/build_native.sh)", file=sys.stderr)
        return 2
    libdir, names, version = stdlib_layout(python=python)
    lib = os.path.join(opts.work, "lib")
    print("copying " + libdir)
    files = copy_library(libdir=libdir, dest=lib)
    print("import sweep: " + str(len(names)) + " modules")
    sweep = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=opts.jobs) as pool:
        for name, imported, output in pool.map(lambda n: sweep_one(loup_python=opts.bin, lib=lib, name=n), names):
            sweep[name] = (imported, output)
    print("C-module probes")
    deps = {}

    def probe(name: str) -> tuple:
        """
            Runs the C-module probe for one module in CPython.

            :param name: The module name.

            :returns: (name, the C modules it loads).
        """
        if name in NO_CPYTHON_IMPORT:
            result = (name, [])
            return result
        try:
            out = run_python(python=python, code=DEP_PROBE, args=[name], timeout=120)
            data = json.loads(out.strip().splitlines()[-1])
            result = (name, data["c"])
        except (subprocess.TimeoutExpired, IndexError, ValueError):
            result = (name, [])
        return result

    with concurrent.futures.ThreadPoolExecutor(max_workers=opts.jobs) as pool:
        for name, c_mods in pool.map(probe, names):
            deps[name] = c_mods
    print("syntax scan")
    items = [[name, module_files(lib=lib, name=name)] for name in names]
    used = json.loads(run_python(python=python, code=SYNTAX_PROBE, args=[], stdin_text=json.dumps(items), timeout=600).strip().splitlines()[-1])
    # Only the syntax loup-python still lacks counts.
    lacking = lacking_features(loup_python=opts.bin)
    feats = {name: [f for f in found if f in lacking] for name, found in used.items()}
    print("parse count")
    listing = os.path.join(opts.work, "files.txt")
    with open(listing, "w", encoding="utf-8") as fh:
        fh.write("\n".join(os.path.join(lib, f) for f in files) + "\n")
    probe_script = os.path.join(opts.work, "parse_probe.py")
    with open(probe_script, "w", encoding="utf-8") as fh:
        fh.write(PARSE_PROBE)
    proc = subprocess.run([opts.bin, probe_script, listing], capture_output=True, text=True, timeout=1200)
    parse_line = "?"
    parse_failures = []
    for line in proc.stdout.splitlines():
        if line.startswith("PARSED "):
            parts = line.split()
            parse_line = parts[1] + " of " + parts[2]
        elif line.startswith("FAIL "):
            parts = line.split(" ", 2)
            parse_failures.append((int(parts[1]), parts[2]))
    parse_failures.sort(key=lambda item: -item[0])
    own = own_modules()
    # A C module loup-python has its own version of (in lib/, a Loup
    # extension module or built into the interpreter) is not missing.
    measured = set()
    for c_mods in deps.values():
        measured.update(c_mods)
    importable = importable_modules(loup_python=opts.bin, work=opts.work, names=sorted(measured))
    provided = set(own) | {"_random", "_os", "_regex", "_loup"} | importable
    rows = []
    for name in names:
        imported, output = sweep[name]
        today_text = "imports" if imported is True else first_blocker(output=output)
        module_feats = feats.get(name, [])
        c_mods = deps.get(name, [])
        extra = sorted(c for c in c_mods if c not in CORE)
        ms = milestone(name=name, imported=imported, feats=module_feats, c_mods=c_mods, provided=provided)
        if own.get(name, "") == "Loup" and imported is True:
            ms = "works"
        missing = [c for c in extra if c not in FALLBACK and c not in provided]
        if imported is True and ms.isdigit() is True and len(module_feats) == 0 and len(missing) > 0:
            today_text = "imports, but without " + ", ".join("`" + c + "`" for c in missing)
        rows.append((name, own.get(name, ""), today_text, module_feats, extra, ms))
    text = render(version=version, rows=rows, parse_line=parse_line, parse_failures=parse_failures)
    with open(opts.out, "w", encoding="utf-8") as fh:
        fh.write(text)
    print("wrote " + os.path.relpath(opts.out, ROOT))
    return 0


if __name__ == "__main__":
    status = main()
    sys.exit(status)
