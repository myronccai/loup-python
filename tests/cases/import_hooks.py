# The import machinery with the embedded library only (so it runs under
# `loup run` too): sys.meta_path finders and their precedence, path entry
# hooks, specs and loaders of modules the native import loaded, namespace
# package paths, a hand-made zip archive on sys.path, module subclasses and
# importlib.util's spec helpers.
import importlib
import importlib.machinery
import importlib.util
import os
import struct
import sys
import types
import zipimport

sys.dont_write_bytecode = True
root = "/tmp/lp_import_hooks_" + str(os.getpid())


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
    parts = rel.split("/")
    folder = root
    for part in parts[:-1]:
        folder = folder + "/" + part
        if os.path.isdir(folder) is False:
            os.makedirs(folder)
    with open(root + "/" + rel, "w") as handle:
        handle.write(text)
    return


def shown(value):
    return str(value).replace(root, "<root>")


def crc32(data):
    crc = 0xFFFFFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ (0xEDB88320 if crc & 1 else 0)
    return crc ^ 0xFFFFFFFF


def write_zip(path, files):
    # A zip archive with stored (uncompressed) entries.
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


remove_tree(root)
os.makedirs(root)
sys.path.insert(0, root)

print("-- specs")
write("hpkg/__init__.py", "")
write("hpkg/inner.py", "PARENT = __spec__.parent\nLOADER = type(__loader__).__name__\n")
import hpkg.inner
print(hpkg.inner.PARENT, hpkg.inner.LOADER, hpkg.__spec__.submodule_search_locations == hpkg.__path__)
print(shown(hpkg.inner.__spec__.origin), hpkg.inner.__spec__.name, hpkg.__spec__.parent)
print(os.__spec__.name, os.__loader__ is os.__spec__.loader, sys.__spec__.origin)
print(importlib.util.find_spec("hpkg.inner") is not None, importlib.util.find_spec("hpkg.absent"))
try:
    importlib.util.find_spec("os.path.nothing")
except ModuleNotFoundError as e:
    print(type(e).__name__, e)

print("-- meta_path")


class Loader:
    def create_module(self, spec):
        return None

    def exec_module(self, module):
        module.made_by = "Loader for " + module.__name__


class First:
    seen = []

    @classmethod
    def find_spec(cls, name, path=None, target=None):
        cls.seen.append(name)
        if name.startswith("meta_"):
            return importlib.util.spec_from_loader(name, Loader())
        if name == "hpkg.virtual":
            return importlib.util.spec_from_loader(name, Loader())
        return None


write("meta_real.py", "made_by = 'file'\n")
sys.meta_path.insert(0, First)
import meta_real
import meta_one
import hpkg.virtual
print(meta_real.made_by, meta_one.made_by, hpkg.virtual.made_by, hpkg.virtual.__spec__.parent)
import textwrap
print("textwrap" in First.seen, textwrap.__name__)
sys.meta_path.remove(First)
sys.modules["blocked_mod"] = None
try:
    import blocked_mod
except ImportError as e:
    print(type(e).__name__, e)
del sys.modules["blocked_mod"]


class Raising:
    @classmethod
    def find_spec(cls, name, path=None, target=None):
        if name == "boom":
            raise ImportError("finder refused " + name)
        return None


sys.meta_path.insert(0, Raising)
try:
    import boom
except ImportError as e:
    print(type(e).__name__, e)
sys.meta_path.remove(Raising)

print("-- path hooks")


class Hook:
    def __init__(self, path):
        if not path.startswith("mem::"):
            raise ImportError("not mine")
        self.path = path

    def find_spec(self, name, target=None):
        if name in ("mem_mod", "mem_pkg"):
            spec = importlib.util.spec_from_loader(name, self, is_package=name == "mem_pkg")
            return spec
        return None

    def create_module(self, spec):
        return None

    def exec_module(self, module):
        module.where = self.path

    def invalidate_caches(self):
        print("invalidated", self.path)


sys.path_hooks.insert(0, Hook)
sys.path.append("mem::one")
import mem_mod
import mem_pkg
print(mem_mod.where, type(sys.path_importer_cache["mem::one"]).__name__, mem_pkg.__path__)
importlib.invalidate_caches()
sys.path.remove("mem::one")
sys.path_hooks.remove(Hook)

print("-- namespace packages")
write("p1/hns/one.py", "X = 1\n")
write("p2/hns/two.py", "X = 2\n")
sys.path.append(root + "/p1")
sys.path.append(root + "/p2")
import hns.one
import hns.two
print(type(hns.__path__).__name__, shown(list(hns.__path__)), hns.__spec__.origin, hns.one.X + hns.two.X)
print(shown(repr(hns)))
write("p3/hns/three.py", "X = 3\n")
sys.path.append(root + "/p3")
import hns.three
print(hns.three.X, len(hns.__path__))

print("-- zip archive")
zpath = root + "/arch.zip"
write_zip(zpath, {"zmodule.py": "WHO = __name__\n", "zp/__init__.py": "", "zp/deep.py": "WHO = __name__\n"})
sys.path.insert(0, zpath)
import zmodule
import zp.deep
print(zmodule.WHO, type(zmodule.__loader__).__name__, shown(zmodule.__file__), zp.deep.WHO, shown(zp.__path__))
print(zipimport.zipimporter(zpath).get_source("zmodule"), zipimport.zipimporter(zpath + "/zp").find_spec("deep").name)
sys.path.remove(zpath)

print("-- module subclasses")


class Mod(types.ModuleType):
    @property
    def computed(self):
        return "computed " + self.__name__

    def __getattr__(self, name):
        return "fallback " + name


m = Mod("custom", "its doc")
m.plain = 1
print(type(m).__name__, m.computed, m.other, m.plain, m.__doc__, isinstance(m, types.ModuleType))
plain = types.ModuleType("plain")
plain.__class__ = Mod
print(type(plain).__name__, plain.computed)
plain.__class__ = types.ModuleType
print(type(plain).__name__, hasattr(plain, "computed"))
try:
    plain.__class__ = int
except TypeError as e:
    print(type(e).__name__, e)

print("-- importlib.util")
path = root + "/loose.py"
write("loose.py", "def hello():\n    return 'hello from ' + __name__\n")
spec = importlib.util.spec_from_file_location("loose_alias", path)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
print(mod.hello(), mod.__spec__ is spec, type(spec.loader).__name__, "loose_alias" in sys.modules)
print(importlib.util.resolve_name(".sib", "hpkg"), importlib.util.decode_source(b"a\r\nb\rc\n"))
bare = importlib.util.module_from_spec(importlib.machinery.ModuleSpec("bare", None))
print(bare.__name__, bare.__loader__, bare.__spec__.name, bare.__spec__.origin)

print("-- builtins.__import__")
import builtins

original_import = builtins.__import__
seen = []


def recording_import(name, globals=None, locals=None, fromlist=(), level=0):
    # Only this file's imports and hpkg's: the library's own differ.
    if globals is not None and globals.get("__name__") in (__name__, "hpkg.rel"):
        seen.append((name, fromlist, level, type(globals).__name__, locals is globals))
    return original_import(name, globals, locals, fromlist, level)


def import_inside():
    import os.path as osp
    from json import dumps
    return osp.__name__, dumps([1])


def no_json(name, *args, **kwargs):
    if name == "json":
        raise ImportError("blocked json")
    return original_import(name, *args, **kwargs)


builtins.__import__ = recording_import
try:
    import textwrap
    import os.path
    from collections import abc, OrderedDict
    print(import_inside())
    write("hpkg/rel.py", "from . import inner\nfrom .inner import PARENT\n")
    import hpkg.rel
    print(hpkg.rel.PARENT)
finally:
    builtins.__import__ = original_import
for entry in seen:
    print(entry)
print(textwrap.__name__, os.path.__name__, abc.__name__, OrderedDict.__name__)
builtins.__import__ = no_json
try:
    try:
        import json
    except ImportError as e:
        print("ImportError", e)
    import string
    print(string.__name__)
finally:
    builtins.__import__ = original_import
print(original_import("os.path", fromlist=["join"]).__name__, original_import("json").__name__)

print("-- ImportError's attributes, fromlist entries a finder does not find")
print(repr(ImportError("m", name="y", path="p").name), repr(ImportError("m", path="p").path),
      repr(ImportError("m").msg), ImportError("a", "b").msg, ModuleNotFoundError("m", name="q").name)
try:
    ImportError("m", foo=1)
except TypeError as e:
    print(e)


class NoFinder:
    @classmethod
    def find_spec(cls, fullname, path=None, target=None):
        print("find_spec", fullname)
        return None


fake = types.ModuleType("fakepkg")
fake.__path__ = ["XXX"]
fake.__all__ = ["*", "absent"]
sys.meta_path.insert(0, NoFinder)
sys.modules["fakepkg"] = fake
try:
    print(__import__("fakepkg", fromlist=["not_here"]).__name__)
    print(__import__("fakepkg", fromlist=["*"]).__name__)
    try:
        __import__("fakepkg", fromlist=[b"x"])
    except TypeError as e:
        print(e)
finally:
    sys.meta_path.remove(NoFinder)
    del sys.modules["fakepkg"]
remove_tree(root)
