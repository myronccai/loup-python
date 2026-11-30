# How imports search sys.path and a package's __path__ (CPython's
# PathFinder): the first entry wins, packages and their submodules,
# namespace packages (PEP 420), non-string entries, changing sys.path and
# __path__ at run time, and the "not a package" error. The modules are
# written to a scratch directory first.
import os
import sys

sys.dont_write_bytecode = True
root = "/tmp/lp_import_path_" + str(os.getpid())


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


def write(rel, text):
    path = root + "/" + rel
    parts = rel.split("/")
    folder = root
    for part in parts[:-1]:
        folder = folder + "/" + part
        if os.path.isdir(folder) is False:
            os.mkdir(folder)
    with open(path, "w") as handle:
        handle.write(text)
    return


def shown(path):
    if path is None:
        return None
    return path.replace(root, "<root>")


remove_tree(root)
os.mkdir(root)
write("d1/first.py", "where = 'd1'\n")
write("d2/first.py", "where = 'd2'\n")
write("d2/second.py", "where = 'd2'\n")
write("d1/pkg/__init__.py", "'''The package.'''\nloaded = True\n")
write("d1/pkg/sub.py", "from . import helper\nvalue = helper.VALUE * 2\n")
write("d1/pkg/helper.py", "VALUE = 21\n")
write("d2/pkg/other.py", "where = 'd2'\n")
write("extra/late.py", "where = 'extra'\n")
write("d1/ns/part1.py", "where = 'd1'\n")
write("d2/ns/part2.py", "where = 'd2'\n")
write("d2/ns/deeper/leaf.py", "where = 'd2 deeper'\n")
write("d1/colorsys.py", "where = 'd1, not the library'\n")
write("d1/broken.py", "import does_not_exist_anywhere\n")

print(sys.path[0] == os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, root + "/d2")
sys.path.insert(0, root + "/d1")
sys.path.insert(0, 42)

import first
import second
print(first.where, shown(first.__file__), second.where)

import pkg
import pkg.sub
print(pkg.__doc__, pkg.loaded, [shown(p) for p in pkg.__path__], pkg.__package__)
print(pkg.sub.value, pkg.sub.__package__, shown(pkg.sub.__file__), shown(pkg.helper.__file__))
try:
    import pkg.other
except ModuleNotFoundError as e:
    print("pkg.other:", e, e.name)
pkg.__path__.append(root + "/extra")
import pkg.late
print(pkg.late.where, shown(pkg.late.__file__))

import ns.part1
import ns.part2
import ns.deeper.leaf
print(ns.__file__, ns.__package__, ns.__doc__, [shown(p) for p in ns.__path__])
print(ns.part1.where, ns.part2.where, ns.deeper.leaf.where, ns.deeper.__file__)
print(hasattr(ns, "part1"), "ns" in sys.modules, "ns.deeper" in sys.modules)
print(shown(repr(ns)), shown(repr(pkg)), repr(sys))

import colorsys
print(colorsys.where)

try:
    import first.child
except ModuleNotFoundError as e:
    print(e, "|", e.name)
try:
    from os import nothing_like_this
except ImportError as e:
    print(e.name, e.name_from, shown(e.path) is not None)
try:
    import nothing_like_this
except ModuleNotFoundError as e:
    print(e, "|", e.name)
try:
    from pkg import missing_name
except ImportError as e:
    print(type(e).__name__, e.name, e.name_from, shown(e.path), shown(str(e)))
try:
    import broken
except ModuleNotFoundError as e:
    print("broken:", e, "|", e.name, "|", "broken" in sys.modules)

del sys.modules["first"]
sys.path.remove(root + "/d1")
import first
print(first.where, shown(first.__file__))

sys.path.insert(0, root + "/extra")
import late
print(late.where, late.__name__)

import importlib
import textwrap
print(importlib.import_module("pkg.sub") is pkg.sub, importlib.import_module(".helper", "pkg") is pkg.helper)
print(importlib.import_module("..helper", "pkg.sub").VALUE, importlib.invalidate_caches())
write("d2/second.py", "where = 'd2, rewritten'\nextra = 1\n")
second.kept = "kept"
print(importlib.reload(second) is second, second.where, second.extra, second.kept)
print(importlib.reload(textwrap) is textwrap, textwrap.dedent("  a\n  b"))
for label, call in [
    ("relative without package", lambda: importlib.import_module(".x")),
    ("beyond top level", lambda: importlib.import_module("...x", "pkg.sub")),
    ("not a str", lambda: importlib.import_module(3)),
    ("empty", lambda: importlib.import_module("")),
    ("missing", lambda: importlib.import_module("pkg.nope")),
    ("reload a str", lambda: importlib.reload("x")),
    ("reload unknown", lambda: importlib.reload(type(sys)("not_loaded"))),
]:
    try:
        call()
    except Exception as e:
        print(label, "->", type(e).__name__, e)

# types.ModuleType makes modules by hand; sys.modules entries are imported.
import types
M = types.ModuleType
for label, call in [("none", lambda: M()), ("int", lambda: M(3)), ("three", lambda: M("a", "b", "c")),
                    ("kw", lambda: M("a", foo=1)), ("both", lambda: M("a", name="b")),
                    ("doc kw", lambda: M("a", doc="d")), ("name kw", lambda: M(name="n"))]:
    try:
        m = call()
        print(label, repr(m), m.__name__, m.__doc__, m.__package__, m.__spec__, sorted(m.__dict__))
    except Exception as e:
        print(label, "->", type(e).__name__, e)
made = M("made_by_hand", "Doc.")
made.x = 1
exec("y = x + 1", made.__dict__)
sys.modules["made_by_hand"] = made
import made_by_hand
print(made_by_hand is made, made.y, made.__doc__)
made.__loader__ = "LOADER"
print(repr(made))
made.__file__ = None
print(repr(made))

remove_tree(root)
print(os.path.isdir(root))
