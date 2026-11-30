"""
    loup-python's version of CPython's C module _imp (Python/import.c), the
    import system's internals that importlib and test.support call.

    loup-python's import system is its own (Interp.loadModule): there are
    no frozen modules and no C extension modules, the import lock is not
    needed with one thread, and builtin modules are made by importing them.
"""

import sys

check_hash_based_pycs = "default"

# CPython 3.15's (MAGIC_NUMBER as an int), for the code that reads it.
pyc_magic_number_token = 168627794

_override_frozen = 0
_override_multi_interp = -1


def lock_held():
    """Return True if the import lock is currently held, else False.

On platforms without threads, return False."""
    return False


def acquire_lock():
    """Acquires the interpreter's import lock for the current thread.

This lock should be used by import hooks to ensure thread-safety when importing
modules. On platforms without threads, this function does nothing."""
    return None


def release_lock():
    """Release the interpreter's import lock.

On platforms without threads, this function does nothing."""
    return None


def is_builtin(name, /):
    """Returns True if the module name corresponds to a built-in module."""
    return -1 if name in sys.builtin_module_names else 0


def create_builtin(spec, /):
    """Create an extension module."""
    if spec.name not in sys.builtin_module_names:
        return None
    return __import__(spec.name)


def exec_builtin(mod, /):
    """Initialize a built-in module."""
    return 0


def is_frozen(name, /):
    """Returns True if the module name corresponds to a frozen module."""
    return False


def is_frozen_package(name, /):
    """Returns True if the module name is of a frozen package."""
    raise ImportError(f"No such frozen object named {name!r}", name=name)


def find_frozen(name, /, *, withdata=False):
    """Return info about the corresponding frozen module (if there is one) or None."""
    return None


def get_frozen_object(name, data=None, /):
    """Create a code object for a frozen module."""
    raise ImportError(f"No such frozen object named {name!r}", name=name)


def init_frozen(name, /):
    """Initializes a frozen module."""
    raise ImportError(f"No such frozen object named {name!r}", name=name)


def _frozen_module_names():
    """Returns the list of available frozen modules."""
    return []


def _override_frozen_modules_for_tests(override, /):
    """(internal-only) Override PyConfig.use_frozen_modules.

(-1: "off", 1: "on", 0: no override)
See frozen_modules() in Lib/test/support/import_helper.py."""
    global _override_frozen
    _override_frozen = override
    return None


def _override_multi_interp_extensions_check(override, /):
    """(internal-only) Override PyInterpreterConfig.check_multi_interp_extensions.

(-1: "never", 1: "always", 0: no override)"""
    global _override_multi_interp
    previous = _override_multi_interp
    _override_multi_interp = override
    return previous


def extension_suffixes():
    """Returns the list of file suffixes used to identify extension modules."""
    return []


def create_dynamic(spec, file=None, /):
    """Create an extension module."""
    raise ImportError(f"loup-python cannot load extension module {spec.name!r}", name=spec.name)


def exec_dynamic(mod, /):
    """Initialize an extension module."""
    return 0


def _fix_co_filename(code, path, /):
    """Changes code.co_filename to specify the passed-in file path."""
    return None


def source_hash(key, source):
    raise NotImplementedError("source_hash: loup-python writes no hash-based .pyc files")


def _set_lazy_attributes(module, name, /):
    return None
