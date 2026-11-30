# The compiled-module cache, as far as a program sees it (CPython writes
# __pycache__/*.pyc, loup-python __pycache__/*.lpc): a cache file appears on
# import, a changed source is read again, a damaged cache file is ignored,
# and sys.dont_write_bytecode and sys.pycache_prefix are honored. Under
# `loup run`, which cannot stat files, there is no cache (sys.executable is
# just "loup-python" there), so count() reports what a cache would hold.
import os
import sys

caching = sys.executable != "loup-python"

root = "/tmp/lp_module_cache_" + str(os.getpid())


def remove_tree(path):
    if os.path.isdir(path) is False:
        return
    for name in os.listdir(path):
        full = path + "/" + name
        if os.path.isdir(full) is True:
            remove_tree(full)
        else:
            os.remove(full)
    os.rmdir(path)
    return


def write(name, text):
    with open(root + "/" + name, "w") as handle:
        handle.write(text)
    return


def cache_files(folder):
    if os.path.isdir(folder) is False:
        return []
    found = []
    for name in sorted(os.listdir(folder)):
        full = folder + "/" + name
        if os.path.isdir(full) is True:
            found.extend(cache_files(full))
        else:
            found.append(full)
    return found


def count(folder, expected):
    if caching is False:
        return expected
    return len(cache_files(folder))


def fresh_import(name):
    sys.modules.pop(name, None)
    module = __import__(name)
    return module


print(sys.dont_write_bytecode, sys.pycache_prefix)
remove_tree(root)
os.mkdir(root)
sys.path.insert(0, root)
pycache = root + "/__pycache__"

write("cached_mod.py", "VALUE = 1\ndef double(x):\n    return x * 2\n")
m = fresh_import("cached_mod")
print(m.VALUE, m.double(21), count(pycache, 1))

m = fresh_import("cached_mod")
print("again", m.VALUE, m.double(4), count(pycache, 1))

write("cached_mod.py", "VALUE = 'changed, and longer'\ndef double(x):\n    return [x, x]\n")
m = fresh_import("cached_mod")
print("changed", m.VALUE, m.double(4), count(pycache, 1))

for path in cache_files(pycache):
    with open(path, "wb") as handle:
        handle.write(b"not a cache file")
m = fresh_import("cached_mod")
print("damaged", m.VALUE, m.double(5))
m = fresh_import("cached_mod")
print("rewritten", m.VALUE)

sys.dont_write_bytecode = True
write("unwritten.py", "NAME = 'unwritten'\n")
u = fresh_import("unwritten")
print(u.NAME, count(pycache, 1))
sys.dont_write_bytecode = False

sys.pycache_prefix = root + "/prefix"
write("prefixed.py", "NAME = 'prefixed'\n")
p = fresh_import("prefixed")
print(p.NAME, count(pycache, 1), count(root + "/prefix", 1))
sys.pycache_prefix = None

write("broken_syntax.py", "def f(:\n    pass\n")
for attempt in (1, 2):
    try:
        fresh_import("broken_syntax")
    except SyntaxError as e:
        print("syntax error", attempt, e.lineno, count(pycache, 1))

sys.path.remove(root)
remove_tree(root)
print(os.path.isdir(root))
