# lanes: native
# site at startup in a hand-made virtual environment: pyvenv.cfg, the
# venv's site-packages, .pth files (paths and import lines),
# sitecustomize, -S / -I / -s, and the prefixes sys reports.
import os
import subprocess
import sys
import tempfile

TMP = os.path.realpath(tempfile.mkdtemp())
VENV = os.path.join(TMP, "venv")
SITE = os.path.join(VENV, "lib", f"python{sys.version_info[0]}.{sys.version_info[1]}", "site-packages")
os.makedirs(os.path.join(VENV, "bin"))
os.makedirs(SITE)
EXE = os.path.join(VENV, "bin", "python")
os.symlink(sys.executable, EXE)
real_prefix = sys.base_prefix
BASE_ENV = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}


def clean(text):
    text = text.replace(TMP, "<tmp>").replace("/private" + TMP, "<tmp>")
    text = text.replace(real_prefix, "<base>")
    return text


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)


def run(*args, env=None):
    full_env = dict(BASE_ENV)
    if env:
        full_env.update(env)
    proc = subprocess.run([EXE, *args], capture_output=True, text=True, env=full_env, cwd=TMP)
    print(f"### {' '.join(args[:-1]) if args and args[-1].startswith('import') else ' '.join(args)} -> {proc.returncode}")
    for line in clean(proc.stdout).splitlines():
        print("  out:", line)
    for line in clean(proc.stderr).splitlines()[-3:]:
        print("  err:", line)


def cfg(include_system):
    write(os.path.join(VENV, "pyvenv.cfg"),
          f"home = {os.path.dirname(sys.executable)}\ninclude-system-site-packages = {include_system}\n"
          "version = 3.15.2\n")


SHOW = ("import sys; print(sys.prefix, sys.exec_prefix, sys.base_prefix == sys.base_exec_prefix, "
        "sys.executable, [p for p in sys.path if 'venv' in p], 'site' in sys.modules)")

cfg("false")
write(os.path.join(SITE, "venvmod.py"), "WHERE = 'venv site-packages'\n")
write(os.path.join(SITE, "extra.pth"), "# a comment\n\nextra_dir\nimport sys; sys.pth_ran = True\nmissing_dir\n")
os.makedirs(os.path.join(SITE, "extra_dir"))
write(os.path.join(SITE, "extra_dir", "extramod.py"), "WHERE = 'from a .pth path'\n")
run("-c", SHOW)
run("-c", "import venvmod, extramod, sys; print(venvmod.WHERE, extramod.WHERE, sys.pth_ran)")
run("-S", "-c", SHOW)
run("-I", "-c", "import sys; print(sys.prefix, hasattr(sys, 'pth_ran'))")
run("-s", "-c", "import sys; print(sys.flags.no_user_site, sys.pth_ran)")
write(os.path.join(SITE, "sitecustomize.py"), "import sys\nsys.customized = 'yes'\n")
run("-c", "import sys; print(sys.customized, sys.modules['sitecustomize'].__name__)")
os.remove(os.path.join(SITE, "sitecustomize.py"))
cfg("true")
run("-c", "import sys, venvmod; print(sys.prefix != sys.base_prefix, sys.flags.no_user_site, sys.pth_ran)")

# The builtins site adds (help, copyright, credits, license), also where
# loup-python had no reason to import site; none with -S.
print(repr(help), type(copyright).__name__, type(credits).__name__, type(license).__name__)
run("-S", "-c", "print(repr(help))")
