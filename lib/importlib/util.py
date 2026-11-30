"""
    loup-python's version of CPython's importlib.util: find_spec,
    module_from_spec, spec_from_file_location, spec_from_loader,
    resolve_name, decode_source, cache_from_source and source_from_cache,
    over importlib.machinery (loup-python's own). Modules loup-python
    imports have no __spec__, so find_spec makes one for a module already in
    sys.modules from its __file__ and __path__.
"""

import sys

from importlib.machinery import (ModuleSpec, SourceFileLoader, PathFinder, BuiltinImporter,
                                 EmbeddedLoader, NamespaceLoader)

__all__ = ["MAGIC_NUMBER", "cache_from_source", "decode_source", "find_spec", "module_from_spec",
           "resolve_name", "source_from_cache", "spec_from_file_location", "spec_from_loader"]

# CPython 3.15's: the cache files of loup-python are not .pyc files, but
# tools that compare magic numbers see CPython's.
MAGIC_NUMBER = b'R\x0e\r\n'

_POPULATE = object()


def resolve_name(name, package):
    """Resolve a relative module name to an absolute one."""
    if not name.startswith('.'):
        return name
    elif not package:
        raise ImportError(f'no package specified for {repr(name)} '
                          '(required for relative module names)')
    level = 0
    for character in name:
        if character != '.':
            break
        level += 1
    bits = package.rsplit('.', level - 1)
    if len(bits) < level:
        raise ImportError('attempted relative import beyond top-level package')
    base = bits[0]
    return f'{base}.{name[level:]}' if name[level:] else base


def _spec_of_loaded(name, module):
    """
        The spec of a module already imported: its __spec__, or one made from
        its __file__ and __path__ (loup-python's modules have no __spec__).

        :param name: The module name.
        :param module: The module.

        :returns: The spec.
        :raises: ValueError
    """
    if "__spec__" in getattr(module, "__dict__", {}):
        spec = module.__spec__
        if spec is None:
            raise ValueError(f'{name}.__spec__ is None')
        return spec
    filename = getattr(module, "__file__", None)
    path = getattr(module, "__path__", None)
    if name in sys.builtin_module_names and filename is None:
        spec = ModuleSpec(name, BuiltinImporter, origin="built-in")
        return spec
    if isinstance(filename, str):
        loader_class = EmbeddedLoader if filename.startswith("<lib>/") else SourceFileLoader
        spec = ModuleSpec(name, loader_class(name, filename), origin=filename,
                          is_package=path is not None)
        spec.has_location = True
    else:
        spec = ModuleSpec(name, NamespaceLoader(name, path), is_package=path is not None)
    if path is not None:
        spec.submodule_search_locations = list(path)
    return spec


def find_spec(name, package=None):
    """Return the spec for the specified module.

    First, sys.modules is checked to see if the module was already imported. If
    so, then sys.modules[name].__spec__ is returned. If that happens to be
    set to None, then ValueError is raised. If the module is not in
    sys.modules, then sys.meta_path is searched for a suitable spec with the
    value of 'path' given to the finders. None is returned if no spec could
    be found.

    If the name is for submodule (contains a dot), the parent module is
    automatically imported.

    The name and package arguments work the same as importlib.import_module().
    In other words, relative module names (with leading dots) work.

    """
    fullname = resolve_name(name, package) if name.startswith('.') else name
    if fullname in sys.modules:
        spec = _spec_of_loaded(fullname, sys.modules[fullname])
        return spec
    parent_path = None
    if '.' in fullname:
        parent_name = fullname.rpartition('.')[0]
        parent = __import__(parent_name, fromlist=['__path__'])
        try:
            parent_path = parent.__path__
        except AttributeError as e:
            raise ModuleNotFoundError(
                f"__path__ attribute not found on {parent_name!r} "
                f"while trying to find {fullname!r}", name=fullname) from e
    spec = PathFinder.find_spec(fullname, parent_path)
    return spec


def spec_from_loader(name, loader, *, origin=None, is_package=None):
    """Return a module spec based on various loader methods."""
    if origin is None:
        origin = getattr(loader, '_ORIGIN', None)
    if not origin and hasattr(loader, 'get_filename'):
        if is_package is None:
            return spec_from_file_location(name, loader=loader)
        search = [] if is_package else None
        return spec_from_file_location(name, loader=loader,
                                       submodule_search_locations=search)
    if is_package is None:
        if hasattr(loader, 'is_package'):
            try:
                is_package = loader.is_package(name)
            except ImportError:
                is_package = None
        else:
            is_package = False
    return ModuleSpec(name, loader, origin=origin, is_package=is_package)


def spec_from_file_location(name, location=None, *, loader=None,
                            submodule_search_locations=_POPULATE):
    """Return a module spec based on a file location.

    To indicate that the module is a package, set
    submodule_search_locations to a list of directory paths.  An
    empty list is sufficient, though its not otherwise useful to the
    import system.

    The loader must take a spec as its only __init__() arg.

    """
    if location is None:
        location = '<unknown>'
        if hasattr(loader, 'get_filename'):
            try:
                location = loader.get_filename(name)
            except ImportError:
                pass
    else:
        import os
        location = os.fspath(location)
    spec = ModuleSpec(name, loader, origin=location)
    spec._set_fileattr = True
    if loader is None:
        if not str(location).endswith(".py"):
            return None
        loader = SourceFileLoader(name, location)
        spec.loader = loader
    if submodule_search_locations is _POPULATE:
        if hasattr(loader, 'is_package'):
            try:
                is_package = loader.is_package(name)
            except ImportError:
                pass
            else:
                if is_package:
                    spec.submodule_search_locations = []
    else:
        spec.submodule_search_locations = submodule_search_locations
    if spec.submodule_search_locations == []:
        if location:
            dirname = location.rpartition("/")[0]
            spec.submodule_search_locations.append(dirname)
    return spec


def module_from_spec(spec):
    """Create a module based on the provided spec."""
    module = None
    if hasattr(spec.loader, 'create_module'):
        module = spec.loader.create_module(spec)
    elif hasattr(spec.loader, 'exec_module'):
        raise ImportError('loaders that define exec_module() '
                          'must also define create_module()')
    if module is None:
        module = type(sys)(spec.name)
    try:
        module.__name__ = spec.name
        module.__loader__ = spec.loader
        module.__package__ = spec.parent
        module.__spec__ = spec
        if spec.submodule_search_locations is not None:
            module.__path__ = spec.submodule_search_locations
        if spec.has_location:
            module.__file__ = spec.origin
    except AttributeError:
        pass
    return module


def decode_source(source_bytes):
    """Decode bytes representing source code and return the string.

    Universal newline support is used in the decoding.
    """
    import io
    encoding = _source_encoding(source_bytes)
    if encoding == "utf-8-sig":
        source_bytes = source_bytes[3:]
        encoding = "utf-8"
    newline_decoder = io.IncrementalNewlineDecoder(None, True)
    return newline_decoder.decode(source_bytes.decode(encoding))


def _source_encoding(source_bytes):
    """
        The encoding of Python source as tokenize.detect_encoding finds it
        (PEP 263): a UTF-8 byte order mark, else a coding comment on the
        first line, or on the second when the first is blank or a comment,
        else UTF-8. (Not through tokenize, which the library on disk has.)

        :param source_bytes: The source.

        :returns: The encoding name ("utf-8-sig" for a byte order mark).
    """
    import re
    if source_bytes.startswith(b"\xef\xbb\xbf"):
        return "utf-8-sig"
    cookie = re.compile(rb"^[ \t\f]*#.*?coding[:=][ \t]*([-\w.]+)")
    lines = source_bytes.split(b"\n", 2)[:2]
    for index, line in enumerate(lines):
        match = cookie.match(line)
        if match is not None:
            return match.group(1).decode("ascii")
        stripped = line.strip()
        if index == 0 and stripped != b"" and not stripped.startswith(b"#"):
            break
    return "utf-8"


def cache_from_source(path, debug_override=None, *, optimization=None):
    """Given the path to a .py file, return the path to its .pyc file.

    The .py file does not need to exist; this simply returns the path to the
    .pyc file calculated as if the .py file were imported.

    loup-python writes no .pyc files; this gives the path CPython would use,
    with loup-python's cache tag.
    """
    import os
    path = os.fspath(path)
    head, _, tail = path.rpartition('/')
    base, sep, rest = tail.rpartition('.')
    tag = sys.implementation.cache_tag
    if tag is None:
        raise NotImplementedError('sys.implementation.cache_tag is None')
    almost_filename = ''.join([(base if base else rest), sep, tag])
    if optimization is None:
        optimization = '' if sys.flags.optimize == 0 else sys.flags.optimize
    optimization = str(optimization)
    if optimization != '':
        if not optimization.isalnum():
            raise ValueError(f'{optimization!r} is not alphanumeric')
        almost_filename = f'{almost_filename}.opt-{optimization}'
    filename = almost_filename + BYTECODE_SUFFIX
    if sys.pycache_prefix is not None:
        return os.path.join(sys.pycache_prefix, head.lstrip('/'), filename)
    return (head + '/' if head else '') + '__pycache__/' + filename


def source_from_cache(path):
    """Given the path to a .pyc. file, return the path to its .py file.

    The .pyc file does not need to exist; this simply returns the path to
    the .py file calculated to correspond to the .pyc file.  If path does
    not conform to PEP 3147/488 format, ValueError will be raised. If
    sys.implementation.cache_tag is None then NotImplementedError is raised.
    """
    import os
    path = os.fspath(path)
    head, pycache_filename = os.path.split(path)
    head, pycache = os.path.split(head)
    if pycache != '__pycache__':
        raise ValueError(f'__pycache__ not bottom-level directory in {path!r}')
    dot_count = pycache_filename.count('.')
    if dot_count not in {2, 3}:
        raise ValueError(f'expected only 2 or 3 dots in {pycache_filename!r}')
    elif dot_count == 3:
        optimization = pycache_filename.rsplit('.', 2)[-2]
        if not optimization.startswith('opt-'):
            raise ValueError("optimization portion of filename does not start "
                             f"with 'opt-'")
        opt_level = optimization[len('opt-'):]
        if not opt_level.isalnum():
            raise ValueError(f"optimization level {optimization!r} is not an "
                             "alphanumeric value")
    base_filename = pycache_filename.partition('.')[0]
    return os.path.join(head, base_filename + '.py')


BYTECODE_SUFFIX = '.pyc'
