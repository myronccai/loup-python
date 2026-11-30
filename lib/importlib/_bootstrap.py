"""
    loup-python's stand-in for CPython's importlib._bootstrap, the core of
    the import machinery. loup-python's import system is its own
    (specs/python-subset.md, deviation 39); this module holds what the
    library uses from CPython's: _load (pkgutil, pydoc), module creation
    and spec helpers, the name resolution, and the importers of
    importlib.machinery. There are no import locks: loup-python runs one
    thread.
"""

import sys

from importlib import _resolve_name, _sanity_check
from importlib.machinery import BuiltinImporter, FrozenImporter, ModuleSpec

_ERR_MSG_PREFIX = 'No module named '
_bootstrap_external = None


def _new_module(name):
    return type(sys)(name)


def _object_name(obj):
    try:
        return obj.__qualname__
    except AttributeError:
        return type(obj).__qualname__


def _wrap(new, old):
    """Simple substitute for functools.update_wrapper."""
    for replace in ['__module__', '__name__', '__qualname__', '__doc__']:
        if hasattr(old, replace):
            setattr(new, replace, getattr(old, replace))
    new.__dict__.update(old.__dict__)


def _verbose_message(message, *args, verbosity=1):
    """Print the message to stderr if -v/PYTHONVERBOSE is turned on."""
    if sys.flags.verbose >= verbosity:
        if not message.startswith(('#', 'import ')):
            message = '# ' + message
        print(message.format(*args), file=sys.stderr)


def _call_with_frames_removed(f, *args, **kwds):
    """remove_importlib_frames in import.c will always remove sequences
    of importlib frames that end with a call to this function."""
    return f(*args, **kwds)


def _lock_unlock_module(name):
    """Acquires then releases the module lock for a given module name
    (loup-python has none)."""


def module_from_spec(spec):
    """Create a module based on the provided spec."""
    import importlib.util
    module = importlib.util.module_from_spec(spec)
    return module


def spec_from_loader(name, loader, *, origin=None, is_package=None):
    """Return a module spec based on various loader methods."""
    import importlib.util
    spec = importlib.util.spec_from_loader(name, loader, origin=origin, is_package=is_package)
    return spec


def _init_module_attrs(spec, module, *, override=False):
    """Set the import attributes of a module from its spec."""
    if override or getattr(module, '__name__', None) is None:
        module.__name__ = spec.name
    if override or getattr(module, '__loader__', None) is None:
        module.__loader__ = spec.loader
    if override or getattr(module, '__package__', None) is None:
        module.__package__ = spec.parent
    module.__spec__ = spec
    if spec.submodule_search_locations is not None:
        if override or getattr(module, '__path__', None) is None:
            module.__path__ = spec.submodule_search_locations
    if spec.has_location:
        if override or getattr(module, '__file__', None) is None:
            module.__file__ = spec.origin
        if override or getattr(module, '__cached__', None) is None:
            if spec.cached is not None:
                module.__cached__ = spec.cached
    return module


def _load(spec):
    """Return a new module object, loaded by the spec's loader.

    The module is not added to its parent.

    If a module is already in sys.modules, that existing module gets
    clobbered.

    """
    module = module_from_spec(spec)
    sys.modules[spec.name] = module
    try:
        if spec.loader is not None:
            spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(spec.name, None)
        raise
    module = sys.modules.pop(spec.name)
    sys.modules[spec.name] = module
    return module


def _find_spec(name, path, target=None):
    """Find a module's spec."""
    import importlib.util
    spec = importlib.util.find_spec(name)
    return spec


def _gcd_import(name, package=None, level=0):
    """Import and return the module based on its name, the package the call is
    being made from, and the level adjustment."""
    _sanity_check(name, package, level)
    if level > 0:
        name = _resolve_name(name, package, level)
    module = __import__(name, fromlist=['*'] if level == 0 else [], level=0)
    return sys.modules[name]


def __import__(name, globals=None, locals=None, fromlist=(), level=0):
    import builtins
    module = builtins.__import__(name, globals, locals, fromlist, level)
    return module
