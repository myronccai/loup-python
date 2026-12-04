# lanes: native
# The importlib-compatible import system: sys.meta_path finders,
# sys.path_hooks, module specs and loaders, namespace packages, zip
# imports, importlib.util, reload, LazyLoader, importlib.metadata,
# importlib.resources, pkgutil and runpy. (Native only: it needs CPython's
# library on disk, which `loup run` does not have.)
import struct
import sys
import types


def crc32(data, crc=0):
    crc ^= 0xFFFFFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ (0xEDB88320 if crc & 1 else 0)
    return crc ^ 0xFFFFFFFF


try:
    import binascii
except ImportError:
    # importlib.resources imports zipfile, which needs binascii's crc32:
    # a stand-in until loup-python has binascii.
    binascii = types.ModuleType("binascii")
    binascii.crc32 = crc32
    binascii.Error = ValueError
    sys.modules["binascii"] = binascii

import importlib
import importlib.machinery
import importlib.metadata
import importlib.resources
import importlib.util
import os
import pkgutil
import runpy
import tempfile
import zipimport

TMP = tempfile.mkdtemp()
sys.path.insert(0, TMP)


def clean(text):
    text = str(text)
    text = text.replace("/private" + TMP, "<tmp>").replace(TMP, "<tmp>")
    return text


def write(rel, text):
    path = os.path.join(TMP, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)
    return path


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


print("-- the machinery")
print([f.__name__ for f in sys.meta_path])
print([getattr(h, "__name__", type(h).__name__) for h in sys.path_hooks])
print(sys.modules["sys"].__spec__.origin, sys.__loader__.__name__, sys.__spec__.loader is sys.__loader__)
print(importlib.machinery.SOURCE_SUFFIXES, importlib.machinery.BYTECODE_SUFFIXES)
print(__spec__, type(__loader__).__name__, __name__)
print(importlib._bootstrap.__name__, importlib._bootstrap_external.__name__)

print("-- specs of modules from files")
write("pkg/__init__.py", "VALUE = 'pkg'\n")
write("pkg/mod.py", "from . import sib\nNAME = __name__\nSIB = sib.X\n")
write("pkg/sib.py", "X = __spec__.parent\n")
write("pkg/data.txt", "some data\n")
write("pkg/sub/__init__.py", "")
write("pkg/sub/leaf.py", "LEAF = __package__\n")
import pkg.mod
import pkg.sub.leaf
for m in (pkg, pkg.mod, pkg.sub.leaf):
    s = m.__spec__
    print(s.name, s.parent, clean(s.origin), type(s.loader).__name__, s.loader is m.__loader__, s.has_location,
          s.cached is not None, s.submodule_search_locations is not None and clean(s.submodule_search_locations))
print(pkg.mod.NAME, pkg.mod.SIB, pkg.sub.leaf.LEAF, clean(pkg.__path__), clean(pkg.mod.__file__))
print(clean(repr(pkg.mod)))
print(importlib.util.find_spec("pkg.sub.leaf").name, importlib.util.find_spec("pkg.nothing"))
print(importlib.import_module(".sib", "pkg").X, importlib.util.resolve_name("..x", "pkg.sub"))
try:
    from pkg import missing_name
except ImportError as e:
    print(type(e).__name__, clean(e), e.name, clean(e.path))
try:
    import pkg.no_such
except ModuleNotFoundError as e:
    print(type(e).__name__, e, e.name)

print("-- sys.meta_path finders")


class Loader:
    def create_module(self, spec):
        return None

    def exec_module(self, module):
        module.origin = "virtual " + module.__name__


class Finder:
    calls = []

    @classmethod
    def find_spec(cls, name, path=None, target=None):
        cls.calls.append(name)
        if name in ("virtual_mod", "pkg_shadowed"):
            return importlib.util.spec_from_loader(name, Loader())
        return None


write("pkg_shadowed.py", "origin = 'file'\n")
sys.meta_path.insert(0, Finder)
import virtual_mod
import pkg_shadowed
print(virtual_mod.origin, pkg_shadowed.origin, type(virtual_mod.__loader__).__name__, virtual_mod.__spec__.origin)
import colorsys
print("colorsys" in Finder.calls, colorsys.__name__)
sys.meta_path.remove(Finder)
sys.modules["blocked"] = None
try:
    import blocked
except ModuleNotFoundError as e:
    print(e)
del sys.modules["blocked"]


class Fallback:
    # A finder at the end of sys.meta_path sees only what the path finder misses.
    @classmethod
    def find_spec(cls, name, path=None, target=None):
        if name == "late_mod":
            return importlib.util.spec_from_loader(name, Loader())
        return None


sys.meta_path.append(Fallback)
import late_mod
print(late_mod.origin)
sys.meta_path.remove(Fallback)

print("-- sys.path_hooks")


class Hook:
    def __init__(self, path):
        if not path.startswith("virtual::"):
            raise ImportError("not mine")
        self.path = path

    def find_spec(self, name, target=None):
        if name == "hooked_mod":
            return importlib.util.spec_from_loader(name, self)
        return None

    def create_module(self, spec):
        return None

    def exec_module(self, module):
        module.where = self.path


sys.path_hooks.insert(0, Hook)
sys.path.append("virtual::here")
import hooked_mod
print(hooked_mod.where, type(sys.path_importer_cache["virtual::here"]).__name__)
sys.path.remove("virtual::here")
sys.path_hooks.remove(Hook)

print("-- namespace packages")
for part in ("a", "b"):
    write(f"{part}/nspkg/mod_{part}.py", f"NAME = {part!r}\n")
    sys.path.append(os.path.join(TMP, part))
import nspkg.mod_a
import nspkg.mod_b
print(type(nspkg.__path__).__name__, [clean(p) for p in nspkg.__path__], nspkg.__spec__.origin,
      type(nspkg.__loader__).__name__, nspkg.__file__, nspkg.mod_a.NAME, nspkg.mod_b.NAME)
print(clean(repr(nspkg)))
write("c/nspkg/mod_c.py", "NAME = 'c'\n")
sys.path.append(os.path.join(TMP, "c"))
import nspkg.mod_c
print(nspkg.mod_c.NAME, len(nspkg.__path__))

print("-- zip archives")
zpath = os.path.join(TMP, "lib.zip")
write_zip(zpath, {"zmod.py": "X = 'from zip'\n", "zpkg/__init__.py": "Y = 1\n", "zpkg/sub.py": "Z = __name__\n",
                  "zpkg/data.txt": "zip data\n"})
sys.path.insert(0, zpath)
import zmod
import zpkg.sub
print(zmod.X, type(zmod.__loader__).__name__, clean(zmod.__file__), zpkg.sub.Z, clean(zpkg.__path__))
print(zpkg.__loader__.get_data(os.path.join(zpath, "zpkg", "data.txt")))
print(sorted(m.name for m in pkgutil.iter_modules([zpath])))
zi = zipimport.zipimporter(zpath)
print(zi.find_spec("zmod").name, zi.is_package("zpkg"), zi.get_source("zmod"), clean(zi.archive), zi.prefix == "")
try:
    zipimport.zipimporter(os.path.join(TMP, "pkg", "data.txt"))
except zipimport.ZipImportError as e:
    print(type(e).__name__, clean(e))
sys.path.remove(zpath)

print("-- importlib.util")
loose = write("loose.py", "def f():\n    return 'loose ' + __name__\n")
spec = importlib.util.spec_from_file_location("loose_name", loose)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
print(mod.f(), mod.__spec__ is spec, clean(mod.__file__), "loose_name" in sys.modules)
m2 = importlib.util.module_from_spec(importlib.machinery.ModuleSpec("bare", None))
print(m2.__name__, m2.__loader__, m2.__spec__.name)
lazy_spec = importlib.util.find_spec("calendar")
lazy_spec.loader = importlib.util.LazyLoader(lazy_spec.loader)
lazy = importlib.util.module_from_spec(lazy_spec)
sys.modules["calendar"] = lazy
lazy_spec.loader.exec_module(lazy)
print(type(lazy).__name__)
print(lazy.isleap(2024), type(lazy).__name__)
print(importlib.util.source_hash(b"x = 1") == importlib.util.source_hash(b"x = 1"))
print(importlib.util.decode_source(b"# coding: latin-1\nx = '\xe9'\n"))

print("-- reload")
write("rel.py", "V = 1\n")
import rel
before = rel
write("rel.py", "V = 2  # changed\n")
importlib.invalidate_caches()
rel = importlib.reload(rel)
print(rel.V, rel is before)
try:
    importlib.reload(types.ModuleType("never_imported"))
except ImportError as e:
    print(type(e).__name__, e)

print("-- importlib.metadata")
dist = os.path.join(TMP, "fakepkg-1.2.3.dist-info")
os.makedirs(dist)
with open(os.path.join(dist, "METADATA"), "w") as f:
    f.write("Metadata-Version: 2.1\nName: fakepkg\nVersion: 1.2.3\nSummary: A fake package\n"
            "Requires-Dist: other>=1.0\n\nLong description.\n")
with open(os.path.join(dist, "entry_points.txt"), "w") as f:
    f.write("[console_scripts]\nfake-tool = fakepkg.cli:main\n\n[fake.plugins]\none = fakepkg:one\n")
with open(os.path.join(dist, "top_level.txt"), "w") as f:
    f.write("fakepkg\n")
importlib.invalidate_caches()
# (Reading METADATA itself goes through the email package.)
d = next(iter(importlib.metadata.distributions(path=[TMP])))
print(type(d).__name__, d.read_text("top_level.txt"), d.read_text("missing.txt"))
print([(e.name, e.value, e.group) for e in importlib.metadata.entry_points(group="fake.plugins")])
print([e.name for e in importlib.metadata.entry_points(group="console_scripts") if e.name == "fake-tool"])
print([e.name for e in d.entry_points], clean(d.locate_file("x")))
try:
    importlib.metadata.version("no-such-dist-anywhere")
except importlib.metadata.PackageNotFoundError as e:
    print(type(e).__name__, e)

print("-- importlib.resources")
files = importlib.resources.files("pkg")
print(files.joinpath("data.txt").read_text(), files.joinpath("data.txt").is_file(),
      sorted(p.name for p in files.iterdir() if not p.name.startswith("__")))
with importlib.resources.as_file(files / "data.txt") as p:
    print(clean(p))
print(importlib.resources.read_text("pkg", "data.txt"), importlib.resources.is_resource("pkg", "data.txt"))

print("-- pkgutil")
print(sorted(m.name for m in pkgutil.iter_modules([os.path.join(TMP, "pkg")])))
print(sorted(m.name for m in pkgutil.walk_packages([os.path.join(TMP, "pkg")], "pkg.")))
print(pkgutil.get_data("pkg", "data.txt"), pkgutil.resolve_name("os.path:join").__name__)
print(type(pkgutil.get_importer(TMP)).__name__)

print("-- runpy")
write("runme.py", "import sys\nresult = (__name__, __spec__ and __spec__.name, sys.argv[0] == __file__)\n")
print(runpy.run_module("runme", run_name="xx")["result"])
print(runpy.run_module("runme", alter_sys=True)["result"][:2])
try:
    runpy.run_module("no_such_mod_for_runpy")
except ImportError as e:
    print(type(e).__name__, e)

print("-- __import__ and module types")
m = __import__("pkg.sub.leaf", fromlist=["LEAF"])
print(m.__name__, __import__("pkg.sub").__name__)
print(type(types.ModuleType("x").__spec__), types.ModuleType("x").__loader__)


class Lazy(types.ModuleType):
    @property
    def answer(self):
        return 42


this = sys.modules[__name__]
this.__class__ = Lazy
print(this.answer, type(this).__name__, isinstance(this, types.ModuleType))
