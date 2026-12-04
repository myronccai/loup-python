# lanes: native
# The command line, run through sys.executable: options, environment
# variables, what sys holds, how the main program is found, and CPython's
# messages and exit statuses for bad usage.
import os
import struct
import subprocess
import sys
import tempfile

EXE = sys.executable
TMP = tempfile.mkdtemp()
BASE_ENV = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}


def crc32(data):
    crc = 0xFFFFFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ (0xEDB88320 if crc & 1 else 0)
    return crc ^ 0xFFFFFFFF


def write_zip(path, files):
    out = bytearray()
    central = bytearray()
    for name, text in files.items():
        data = text.encode()
        raw_name = name.encode()
        crc = crc32(data)
        offset = len(out)
        out += struct.pack("<4s5H3L2H", b"PK\x03\x04", 20, 0, 0, 0, 0x21, crc, len(data), len(data), len(raw_name), 0)
        out += raw_name + data
        central += struct.pack("<4s6H3L5H2L", b"PK\x01\x02", 20, 20, 0, 0, 0, 0x21, crc, len(data), len(data),
                               len(raw_name), 0, 0, 0, 0, 0, offset)
        central += raw_name
    start = len(out)
    out += central
    out += struct.pack("<4s4H2LH", b"PK\x05\x06", 0, 0, len(files), len(files), len(central), start, 0)
    with open(path, "wb") as f:
        f.write(out)


def clean(text):
    # macOS's temporary directory is behind a symlink (/var -> /private/var).
    text = text.replace("/private" + TMP, "<tmp>").replace(os.path.realpath(TMP), "<tmp>").replace(TMP, "<tmp>")
    text = text.replace(EXE, "PYTHON")
    return text


def run(*args, stdin="", env=None, cwd=None):
    full_env = dict(BASE_ENV)
    if env:
        full_env.update(env)
    proc = subprocess.run([EXE, *args], input=stdin, capture_output=True, text=True, env=full_env, cwd=cwd or TMP)
    label = " ".join(a if "\n" not in a else a.split("\n")[0] + " ..." for a in args)
    print(f"### {clean(label)} -> {proc.returncode}")
    for line in clean(proc.stdout).splitlines():
        print("  out:", line)
    for line in clean(proc.stderr).splitlines():
        print("  err:", line)


def write(rel, text):
    path = os.path.join(TMP, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)
    return path


SHOW = "import sys; print(sys.argv, repr(sys.path[0]), __name__)"
FLAGS = ("import sys; f = sys.flags; print(f.debug, f.inspect, f.interactive, f.optimize, f.dont_write_bytecode, "
         "f.no_user_site, f.no_site, f.ignore_environment, f.verbose, f.bytes_warning, f.quiet, f.isolated, "
         "f.dev_mode, f.utf8_mode, f.safe_path, f.int_max_str_digits, sys.dont_write_bytecode)")

write("s.py", "import sys\nprint(sys.argv, __name__, __spec__ and __spec__.name, __package__, __file__ == sys.argv[0] or __file__)\n")
write("pkg/__init__.py", "")
write("pkg/__main__.py", "import sys\nprint('pkg main', __name__, __package__, __spec__.name, sys.argv[1:])\n")
write("pkg/mod.py", "import sys\nprint('mod', __name__, __package__, __spec__.name, sys.argv[1:])\n")
write("app/__main__.py", "import sys\nprint('app main', __name__, __spec__.name, sys.argv[0] == sys.path[0])\n")
write("doc.py", '"""Module doc."""\ndef f():\n    """Function doc."""\nprint(__doc__, f.__doc__, __debug__)\n'
      'try:\n    assert False, "assertion ran"\nexcept AssertionError as e:\n    print("AssertionError", e)\n'
      'print("after assert")\n')
write("skip.py", "this line is skipped\nimport sys\nraise SystemExit(sys._getframe().f_lineno)\n")
write("exits.py", "import sys\nsys.exit(sys.argv[1] if sys.argv[1] != 'int' else 7)\n")
write_zip(os.path.join(TMP, "app.zip"), {"__main__.py": "import sys\nprint('zip main', __name__, sys.argv[1:])\n"})

# -c, argv and sys.path[0]
run("-c", SHOW, "a", "-b")
run("-c", FLAGS)
run("-I", "-c", FLAGS)
run("-E", "-s", "-S", "-B", "-q", "-b", "-d", "-c", FLAGS)
run("-bb", "-OO", "-c", "import sys; print(sys.flags.bytes_warning, sys.flags.optimize)")
run("-P", "-c", "import sys; print(sys.path[0] == '', sys.flags.safe_path)")
run("-Wd", "-W", "ignore::DeprecationWarning", "-c", "import sys; print(sys.warnoptions)")
run("-X", "dev", "-X", "a=b", "-X", "utf8", "-c", "import sys; print(sorted(sys._xoptions.items()), sys.flags.dev_mode)")
run("-X", "int_max_str_digits=640", "-c", "import sys; print(sys.flags.int_max_str_digits)")
WARN = ("import warnings\nfor cat in (UserWarning, DeprecationWarning):\n    try:\n        warnings.warn('w', cat)\n"
        "    except Warning as e:\n        print('raised', type(e).__name__)\nprint([f[0] for f in warnings.filters][:3])")
run("-W", "error", "-c", WARN)
run("-W", "ignore::UserWarning", "-W", "always::DeprecationWarning", "-c", WARN)
run("-c", WARN, env={"PYTHONWARNINGS": "error::DeprecationWarning"})
run("-W", "bogus", "-W", "error:x:NoSuchWarning", "-W", "a:b:c:d:e:f", "-c", "pass")
run("-c", "import sys; print(sys.orig_argv[1:])", "x")

# The main program: a script, a module, a package, a directory, a zip file.
run("s.py", "x", "y")
run("-m", "s", "q")
run("-m", "pkg", "arg")
run("-m", "pkg.mod", "arg")
run("app")
run("app.zip", "z")
run("-", "one", stdin="import sys\nprint('stdin', sys.argv, __name__, __file__)\n")
run(stdin="print('no args', __name__)\n")
run("-x", "skip.py")
run("doc.py")
run("-O", "doc.py")
run("-OO", "doc.py")
run("exits.py", "message")
run("exits.py", "int")

# Environment variables, and -E / -I ignoring them.
run("-c", "import sys; print(sys.flags.optimize, sys.dont_write_bytecode, sys.warnoptions)",
    env={"PYTHONOPTIMIZE": "2", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONWARNINGS": "error,ignore::UserWarning"})
run("-E", "-c", "import sys; print(sys.flags.optimize, sys.dont_write_bytecode, sys.warnoptions)",
    env={"PYTHONOPTIMIZE": "2", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONWARNINGS": "error"})
run("-c", "import sys; print(sys.path[1] == sys.argv[1])", os.path.join(TMP, "extra"),
    env={"PYTHONPATH": os.path.join(TMP, "extra")})
run("-I", "-c", "import sys; print(sys.path[0] != sys.argv[1])", os.path.join(TMP, "extra"),
    env={"PYTHONPATH": os.path.join(TMP, "extra")})
run("-c", "import sys; print(sys.path[0] != '', sys.flags.safe_path)", env={"PYTHONSAFEPATH": "1"})
run("-c", "import sys; print(sys.flags.inspect)", env={"PYTHONINSPECT": "1"})

# Bad usage: CPython's messages and status 2.
run("-c")
run("-m")
run("-Z")
run("--unknown")
run("-X")
run("nonexistent.py")
run("-m", "no_such_module_here")
run("-X", "int_max_str_digits=5", "-c", "pass")
run("--version")
run("-c", "raise SystemExit(3)")
run("-c", "raise KeyError('k')")

# The interactive loop (-i), reading piped stdin: prompts go to stderr.
run("-i", "-c", "x = 5", stdin="x * 2\nprint('hi')\n")
run("-q", "-i", stdin="def f(a):\n    return a + 1\n\nf(2)\n'abc'\n_\n(1 +\n 2)\nNone\n")
run("-q", "-i", stdin="if True:\n  1\nx = 3\nx = 4\nx\n")
run("-q", "-i", stdin="import sys\nsys.ps1 = '$ '\nsys.ps2 = '> '\nfor i in []:\n  pass\n\n7\n")
run("-q", "-i", stdin="import sys; sys.exit(4)\nprint('not reached')\n")
run("-q", "-i", "-c", "raise ValueError('v')", stdin="2\n")
run("-i", "-c", "pass", env={"PYTHONSTARTUP": os.path.join(TMP, "s.py")}, stdin="1\n")
