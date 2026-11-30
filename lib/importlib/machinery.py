"""
    loup-python's version of CPython's importlib.machinery: ModuleSpec (as
    in Lib/importlib/_bootstrap.py), the importers and loaders, and the
    suffix lists. loup-python's import system is its own (Interp.loadModule),
    so PathFinder and FileFinder search with it (_loup.find_module) instead
    of being the import system, and SourceFileLoader runs a module's source
    without bytecode files. EmbeddedLoader loads loup-python's own library
    modules, whose files are "<lib>/...".
"""

import sys
import _loup

__all__ = ["ModuleSpec", "BuiltinImporter", "FrozenImporter", "PathFinder", "FileFinder",
           "SourceFileLoader", "SourcelessFileLoader", "ExtensionFileLoader", "NamespaceLoader",
           "EmbeddedLoader", "SOURCE_SUFFIXES", "BYTECODE_SUFFIXES", "DEBUG_BYTECODE_SUFFIXES",
           "OPTIMIZED_BYTECODE_SUFFIXES", "EXTENSION_SUFFIXES", "all_suffixes"]

SOURCE_SUFFIXES = [".py"]
BYTECODE_SUFFIXES = [".pyc"]
DEBUG_BYTECODE_SUFFIXES = BYTECODE_SUFFIXES
OPTIMIZED_BYTECODE_SUFFIXES = BYTECODE_SUFFIXES
# loup-python loads no C extension modules.
EXTENSION_SUFFIXES = []


def all_suffixes():
    """Returns a list of all recognized module suffixes for this process"""
    return SOURCE_SUFFIXES + BYTECODE_SUFFIXES + EXTENSION_SUFFIXES


class ModuleSpec:
    """The specification for a module, used for loading.

    A module's spec is the source for information about the module.  For
    data associated with the module, including source, use the spec's
    loader.

    `name` is the absolute name of the module.  `loader` is the loader
    to use when loading the module.  `parent` is the name of the
    package the module is in.  The parent is derived from the name.

    `is_package` determines if the module is considered a package or
    not.  On modules this is reflected by the `__path__` attribute.

    `origin` is the specific location used by the loader from which to
    load the module, if that information is available.  When filename is
    set, origin will match.

    `has_location` indicates that a spec's "origin" reflects a location.
    When this is True, `__file__` attribute of the module is set.

    `cached` is the location of the cached bytecode file, if any.  It
    corresponds to the `__cached__` attribute.

    `submodule_search_locations` is the sequence of path entries to
    search when importing submodules.  If set, is_package should be
    True--and False otherwise.

    Packages are simply modules that (may) have submodules.  If a spec
    has a non-None value in `submodule_search_locations`, the import
    system will consider modules loaded from the spec as packages.

    Only finders (see importlib.abc.MetaPathFinder and
    importlib.abc.PathEntryFinder) should modify ModuleSpec instances.

    """

    def __init__(self, name, loader, *, origin=None, loader_state=None,
                 is_package=None):
        self.name = name
        self.loader = loader
        self.origin = origin
        self.loader_state = loader_state
        self.submodule_search_locations = [] if is_package else None
        self._uninitialized_submodules = []

        # file-location attributes
        self._set_fileattr = False
        self._cached = None

    def __repr__(self):
        args = [f'name={self.name!r}', f'loader={self.loader!r}']
        if self.origin is not None:
            args.append(f'origin={self.origin!r}')
        if self.submodule_search_locations is not None:
            args.append(f'submodule_search_locations={self.submodule_search_locations}')
        return f'{self.__class__.__name__}({", ".join(args)})'

    def __eq__(self, other):
        smsl = self.submodule_search_locations
        try:
            return (self.name == other.name and
                    self.loader == other.loader and
                    self.origin == other.origin and
                    smsl == other.submodule_search_locations and
                    self.cached == other.cached and
                    self.has_location == other.has_location)
        except AttributeError:
            return NotImplemented

    @property
    def cached(self):
        if self._cached is None and self.origin is not None and self._set_fileattr:
            from importlib.util import cache_from_source
            try:
                self._cached = cache_from_source(self.origin)
            except NotImplementedError:
                pass
        return self._cached

    @cached.setter
    def cached(self, cached):
        self._cached = cached

    @property
    def parent(self):
        """The name of the module's parent."""
        if self.submodule_search_locations is None:
            return self.name.rpartition('.')[0]
        else:
            return self.name

    @property
    def has_location(self):
        return self._set_fileattr

    @has_location.setter
    def has_location(self, value):
        self._set_fileattr = bool(value)


class BuiltinImporter:

    """Meta path import for built-in modules.

    All methods are either class or static methods to avoid the need to
    instantiate the class.

    """

    _ORIGIN = "built-in"

    @classmethod
    def find_spec(cls, fullname, path=None, target=None):
        if path is not None:
            return None
        if fullname in sys.builtin_module_names:
            return ModuleSpec(fullname, cls, origin=cls._ORIGIN)
        return None

    @staticmethod
    def create_module(spec):
        """Create a built-in module"""
        if spec.name not in sys.builtin_module_names:
            raise ImportError(f'{spec.name!r} is not a built-in module', name=spec.name)
        return __import__(spec.name)

    @staticmethod
    def exec_module(module):
        """Exec a built-in module"""
        return None

    @classmethod
    def is_package(cls, fullname):
        """Return False as built-in modules are never packages."""
        return False


class FrozenImporter:

    """Meta path import for frozen modules: loup-python has none."""

    _ORIGIN = "frozen"

    @classmethod
    def find_spec(cls, fullname, path=None, target=None):
        return None

    @classmethod
    def is_package(cls, fullname):
        return False


class SourceFileLoader:

    """Concrete implementation of SourceLoader using the file system."""

    def __init__(self, fullname, path):
        self.name = fullname
        self.path = path

    def __eq__(self, other):
        return (self.__class__ == other.__class__ and
                self.__dict__ == other.__dict__)

    def __hash__(self):
        return hash(self.name) ^ hash(self.path)

    def get_filename(self, fullname=None):
        """Return the path to the source file as found by the finder."""
        return self.path

    def get_data(self, path):
        """Return the data from path as raw bytes."""
        with open(path, "rb") as file:
            return file.read()

    def get_source(self, fullname=None):
        """Concrete implementation of InspectLoader.get_source."""
        from importlib.util import decode_source
        return decode_source(self.get_data(self.path))

    def is_package(self, fullname=None):
        """Concrete implementation of InspectLoader.is_package by checking if
        the path returned by get_filename has a filename of '__init__.py'."""
        filename = self.path.rpartition("/")[2]
        filename_base = filename.rsplit('.', 1)[0]
        tail_name = (fullname or self.name).rpartition('.')[2]
        return filename_base == '__init__' and tail_name != '__init__'

    def create_module(self, spec):
        """Use default semantics for module creation."""
        return None

    def get_code(self, fullname=None):
        """Compile the module's source."""
        return compile(self.get_source(fullname), self.path, "exec")

    def exec_module(self, module):
        """Execute the module."""
        exec(self.get_code(module.__name__), module.__dict__)

    def load_module(self, fullname=None):
        """Load the module from its source (deprecated in CPython)."""
        name = fullname or self.name
        return _load_with(self, name)


SourcelessFileLoader = SourceFileLoader


class ExtensionFileLoader:

    """Loader for extension modules: loup-python has none."""

    def __init__(self, name, path):
        self.name = name
        self.path = path

    def create_module(self, spec):
        raise ImportError(f"loup-python cannot load extension module {spec.name!r}", name=spec.name)

    def exec_module(self, module):
        return None


class EmbeddedLoader:

    """Loader for loup-python's own library modules (embedded in the
    executable; their files are "<lib>/...")."""

    def __init__(self, fullname, path):
        self.name = fullname
        self.path = path

    def __eq__(self, other):
        return (self.__class__ == other.__class__ and
                self.__dict__ == other.__dict__)

    def __hash__(self):
        return hash(self.name) ^ hash(self.path)

    def get_filename(self, fullname=None):
        return self.path

    def get_source(self, fullname=None):
        return _loup.library_source(fullname or self.name)

    def is_package(self, fullname=None):
        return self.path.endswith("/__init__.py")

    def create_module(self, spec):
        return None

    def get_code(self, fullname=None):
        return compile(self.get_source(fullname), self.path, "exec")

    def exec_module(self, module):
        exec(self.get_code(module.__name__), module.__dict__)


class NamespaceLoader:

    """Loader of namespace packages (PEP 420): nothing to run."""

    def __init__(self, name, path, path_finder=None):
        self._name = name
        self._path = path

    def is_package(self, fullname):
        return True

    def get_source(self, fullname):
        return ''

    def get_code(self, fullname):
        return compile('', '<string>', 'exec', dont_inherit=True)

    def create_module(self, spec):
        """Use default semantics for module creation."""

    def exec_module(self, module):
        pass


def _load_with(loader, name):
    """
        Loads a module with a loader as import does: a new module in
        sys.modules, its code run in it.

        :param loader: The loader.
        :param name: The module name.

        :returns: The module (what sys.modules holds afterwards).
    """
    from importlib.util import module_from_spec, spec_from_loader
    spec = spec_from_loader(name, loader)
    module = module_from_spec(spec)
    sys.modules[name] = module
    try:
        loader.exec_module(module)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    result = sys.modules[name]
    return result


def _spec_from_info(fullname, kind, location, portions):
    """
        The ModuleSpec for what _loup.find_module found.

        :param fullname: The module name.
        :param kind: "builtin", "embedded", "source", "namespace" or "".
        :param location: The file, or None.
        :param portions: A namespace package's directories.

        :returns: The spec, or None when nothing was found.
    """
    if kind == "builtin":
        spec = ModuleSpec(fullname, BuiltinImporter, origin="built-in")
        return spec
    if kind == "namespace":
        spec = ModuleSpec(fullname, NamespaceLoader(fullname, portions), origin=None, is_package=True)
        spec.submodule_search_locations = list(portions)
        return spec
    if kind == "source" or kind == "embedded":
        loader_class = SourceFileLoader if kind == "source" else EmbeddedLoader
        loader = loader_class(fullname, location)
        is_package = location.endswith("/__init__.py")
        spec = ModuleSpec(fullname, loader, origin=location, is_package=is_package)
        spec.has_location = True
        if is_package is True:
            spec.submodule_search_locations = [location.rpartition("/")[0]]
        return spec
    return None


class PathFinder:

    """Meta path finder for sys.path and package __path__ attributes."""

    @staticmethod
    def invalidate_caches():
        """Call the invalidate_caches() method on all path entry finders
        stored in sys.path_importer_cache (where implemented)."""
        return None

    @classmethod
    def find_spec(cls, fullname, path=None, target=None):
        """Try to find a spec for 'fullname' on sys.path or 'path'."""
        kind, location, portions = _loup.find_module(fullname, path)
        if kind == "builtin" and path is not None:
            return None
        return _spec_from_info(fullname, kind, location, portions)


class FileFinder:

    """File-based finder: finds the modules of one directory."""

    def __init__(self, path, *loader_details):
        self.path = path or '.'

    def invalidate_caches(self):
        """Invalidate the directory mtime."""
        return None

    def find_spec(self, fullname, target=None):
        """Try to find a spec for the specified module."""
        kind, location, portions = _loup.find_module(fullname, [self.path])
        if kind == "builtin":
            return None
        return _spec_from_info(fullname, kind, location, portions)

    def __repr__(self):
        return f'FileFinder({self.path!r})'
