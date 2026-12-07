# lanes: native
"""
    What an uncaught exception prints, run through sys.executable: chains,
    exception groups, notes, repeated lines, suggestions, SyntaxError,
    KeyboardInterrupt and SystemExit, sys.excepthook, colors and
    -X no_debug_ranges.
"""
import os
import re
import subprocess
import sys
import tempfile

EXE = sys.executable
TMP = tempfile.mkdtemp()
BASE_ENV = {k: v for k, v in os.environ.items()
            if not k.startswith("PYTHON") and k not in ("FORCE_COLOR", "NO_COLOR", "TERM")}

SCRIPTS = [
    ("chain_cause", "try:\n    1/0\nexcept Exception as e:\n    raise ValueError('v') from e\n"),
    ("chain_context", "def f():\n    try:\n        {}['k']\n    except Exception:\n        raise ValueError('v')\nf()\n"),
    ("chain_suppressed", "try:\n    1/0\nexcept Exception:\n    raise ValueError('quiet') from None\n"),
    ("group", "raise ExceptionGroup('eg', [ValueError(1), TypeError(2)])\n"),
    ("nested_group", "raise ExceptionGroup('outer', [ExceptionGroup('inner', [KeyError('k')]), OSError('o')])\n"),
    ("wide_group", "raise ExceptionGroup('many', [ValueError(i) for i in range(20)])\n"),
    ("notes", "e = ValueError('v')\ne.add_note('note one')\ne.add_note('note two')\nraise e\n"),
    ("repeat", "def g(n):\n    if n == 0:\n        raise ValueError('bottom')\n    g(n - 1)\ng(30)\n"),
    ("str_failed", "class E(Exception):\n    def __str__(self):\n        raise RuntimeError('no')\nraise E()\n"),
    ("name_suggestion", "def f():\n    prnt('x')\nf()\n"),
    ("attr_suggestion", "import sys\nsys.exc_infox\n"),
    ("import_suggestion", "with open('helpermod.py', 'w') as f:\n    f.write('path = 1\\n')\nfrom helpermod import pathx\n"),
    ("forgot_import", "def f():\n    return sys.argv\nf()\n"),
    ("local_suggestion", "def f():\n    counter = 1\n    return countr\nf()\n"),
    ("keyboard", "raise KeyboardInterrupt\n"),
    ("systemexit_str", "raise SystemExit('bye')\n"),
    ("systemexit_int", "raise SystemExit(3)\n"),
    ("syntax_main", "x = (1,\ny = 2\n"),
    ("syntax_def", "def f(:\n    pass\n"),
    ("syntax_indent", "if True:\nprint(1)\n"),
    ("excepthook", "import sys\ndef hook(t, v, tb):\n    print('hook', t.__name__, v, tb.tb_lineno)\nsys.excepthook = hook\nraise ValueError('x')\n"),
    ("excepthook_raises", "import sys\ndef h(*a):\n    raise TypeError('in hook')\nsys.excepthook = h\nraise ValueError('v')\n"),
    ("excepthook_missing", "import sys\ndel sys.excepthook\nraise ValueError('v')\n"),
    ("atexit_error", "import atexit\ndef bye():\n    raise ValueError('at exit')\natexit.register(bye)\nprint('end')\n"),
    ("thread", "import threading\ndef work():\n    return {}['missing']\nt = threading.Thread(target=work, name='worker')\nt.start()\nt.join()\n"),
    ("thread_unraisable", "import _thread, time\ndone = []\ndef work():\n    try:\n        raise ValueError('in thread')\n    finally:\n        done.append(1)\n_thread.start_new_thread(work, ())\nwhile not done:\n    time.sleep(0.01)\nwhile _thread._count() > 0:\n    time.sleep(0.01)\n"),
    ("carets", "def f(a, b):\n    return a['x'] + b['y']\nf({'x': 1}, {})\n"),
    ("long_line", "x = {'a': 1}\nresult = x['a'] + x['b'] + x['a'] + x['a'] + x['a'] + x['a'] + x['a'] + x['a']\n"),
]


def clean(text: str) -> str:
    """
        The text with the temporary directory and the executable left out.

        :param text: What a run printed.

        :returns: The cleaned text.
    """
    # macOS's temporary directory is behind a symlink (/var -> /private/var).
    real = os.path.realpath(TMP)
    cleaned = text.replace(real, "<tmp>").replace(TMP, "<tmp>").replace(EXE, "PYTHON")
    cleaned = re.sub(" at 0x[0-9a-f]+", " at 0x...", cleaned)
    cleaned = re.sub('"[^"<]*/threading.py"', '"<stdlib>/threading.py"', cleaned)
    return cleaned


def report(label: str, proc: subprocess.CompletedProcess) -> None:
    """
        Prints a run's exit status and output.

        :param label: The run's name.
        :param proc: The finished run.
    """
    print("=====", label, "rc", proc.returncode)
    for line in clean(proc.stdout).splitlines():
        print("  out:", line)
    for line in clean(proc.stderr).splitlines():
        print("  err:", line)
    return


def run(args: list, env: dict | None = None) -> subprocess.CompletedProcess:
    """
        Runs the interpreter.

        :param args: Its arguments.
        :param env: Environment variables to add.

        :returns: The finished run.
    """
    full_env = dict(BASE_ENV)
    if env is not None:
        full_env.update(env)
    proc = subprocess.run([EXE, *args], capture_output=True, text=True, env=full_env, cwd=TMP)
    return proc


for name, src in SCRIPTS:
    path = os.path.join(TMP, name + ".py")
    with open(path, "w") as fh:
        fh.write(src)
    report(name, run([path]))

# A SyntaxError in an imported module.
with open(os.path.join(TMP, "badmod.py"), "w") as fh:
    fh.write("x = = 1\n")
with open(os.path.join(TMP, "importer.py"), "w") as fh:
    fh.write("import badmod\n")
report("syntax_import", run([os.path.join(TMP, "importer.py")]))

# Colors, and -X no_debug_ranges.
COLOR_SRC = "def f(d):\n    return d['a'] + d['b']\nf({'a': 1})\n"
color_path = os.path.join(TMP, "colors.py")
with open(color_path, "w") as fh:
    fh.write(COLOR_SRC)
for label, extra, flags in [
    ("force_color", {"FORCE_COLOR": "1"}, []),
    ("python_colors", {"PYTHON_COLORS": "1"}, []),
    ("python_colors_off", {"PYTHON_COLORS": "0", "FORCE_COLOR": "1"}, []),
    ("no_color", {"NO_COLOR": "1", "FORCE_COLOR": "1"}, []),
    ("term_dumb", {"TERM": "dumb", "FORCE_COLOR": "1"}, []),
    ("no_debug_ranges", {}, ["-X", "no_debug_ranges"]),
    ("env_no_debug_ranges", {"PYTHONNODEBUGRANGES": "1"}, []),
]:
    proc = run([*flags, color_path], env=extra)
    print("=====", label, "rc", proc.returncode)
    print(repr(clean(proc.stderr)))

# -c commands.
for label, code in [
    ("dash_c", "x = 1\ny = x / 0"),
    ("dash_c_function", "def g():\n    return undefined_q\ng()"),
    ("dash_c_syntax", "x = (1,"),
    ("module_not_found", "import nosuchmodule_xyz"),
    ("print_last", "import sys, traceback\ntry:\n    1/0\nexcept Exception as e:\n    sys.last_exc = e\ntraceback.print_last(file=sys.stdout)"),
    ("excepthook_restored", "import sys\nsys.excepthook = sys.__excepthook__\nraise ValueError('v')"),
]:
    report(label, run(["-c", code]))
