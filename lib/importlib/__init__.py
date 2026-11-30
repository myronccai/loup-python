"""
    loup-python's version of CPython's importlib package
    (Lib/importlib/__init__.py): import_module, reload and invalidate_caches,
    over loup-python's own import system.

    CPython's importlib.util, importlib.machinery, importlib.metadata and
    importlib.resources build on importlib's bootstrap (_imp, module specs,
    sys.meta_path), which loup-python does not have yet: importing them raises
    ModuleNotFoundError for _imp.
"""

import sys

__all__ = ["__import__", "import_module", "invalidate_caches", "reload"]

_RELOADING = {}


def _resolve_name(name: str, package: str, level: int) -> str:
    """
        Resolves a relative module name to an absolute one, as
        importlib._bootstrap._resolve_name does.

        :param name: The name without its leading dots.
        :param package: The package the import is relative to.
        :param level: The number of leading dots.

        :returns: The absolute module name.
        :raises: ImportError
    """
    bits = package.rsplit(".", level - 1)
    if len(bits) < level:
        raise ImportError("attempted relative import beyond top-level package")
    base = bits[0]
    if name != "":
        resolved = base + "." + name
    else:
        resolved = base
    return resolved


def _sanity_check(name: object, package: object, level: int) -> None:
    """
        Checks import_module's arguments with CPython's messages
        (importlib._bootstrap._sanity_check).

        :param name: The module name.
        :param package: The package of a relative import.
        :param level: The number of leading dots.

        :raises: TypeError, ValueError, ImportError
    """
    if isinstance(name, str) is False:
        raise TypeError(f"module name must be str, not {type(name)}")
    if level < 0:
        raise ValueError("level must be >= 0")
    if level > 0:
        if isinstance(package, str) is False:
            raise TypeError("__package__ not set to a string")
        if package == "":
            raise ImportError("attempted relative import with no known parent package")
    if name == "" and level == 0:
        raise ValueError("Empty module name")
    return


def import_module(name, package=None):
    """
        Import a module.

        The 'package' argument is required when performing a relative import. It
        specifies the package to use as the anchor point from which to resolve the
        relative import to an absolute import.
    """
    level = 0
    if name.startswith(".") is True:
        if package is None or package == "":
            raise TypeError("the 'package' argument is required to perform a "
                            f"relative import for {name!r}")
        for character in name:
            if character != ".":
                break
            level += 1
    short_name = name[level:]
    _sanity_check(name=short_name, package=package, level=level)
    if level > 0:
        full_name = _resolve_name(name=short_name, package=package, level=level)
    else:
        full_name = short_name
    __import__(full_name)
    module = sys.modules[full_name]
    return module


def invalidate_caches():
    """Call the invalidate_caches() method on all meta path finders stored in
    sys.meta_path (where implemented)."""
    # loup-python's import system keeps no directory caches.
    return


def _source_of(module: object, name: str) -> tuple:
    """
        The source and file name a module was loaded from.

        :param module: The module.
        :param name: Its name.

        :returns: (source text, file name).
        :raises: ModuleNotFoundError
    """
    filename = getattr(module, "__file__", None)
    if isinstance(filename, str) is False:
        raise ModuleNotFoundError(f"spec not found for the module {name!r}", name=name)
    if filename.startswith("<lib>/") is True:
        import _loup
        source = _loup.library_source(name)
        if source is None:
            raise ModuleNotFoundError(f"spec not found for the module {name!r}", name=name)
    else:
        with open(filename, encoding="utf-8") as handle:
            source = handle.read()
    result = (source, filename)
    return result


def reload(module):
    """Reload the module and return it.

    The module must have been successfully imported before.

    """
    try:
        name = module.__name__
    except AttributeError:
        raise TypeError("reload() argument must be a module") from None
    if sys.modules.get(name) is not module:
        raise ImportError(f"module {name} not in sys.modules", name=name)
    if name in _RELOADING:
        return _RELOADING[name]
    _RELOADING[name] = module
    try:
        parent_name = name.rpartition(".")[0]
        if parent_name != "" and parent_name not in sys.modules:
            msg = "parent {!r} not in sys.modules"
            raise ImportError(msg.format(parent_name), name=parent_name)
        source, filename = _source_of(module=module, name=name)
        code = compile(source, filename, "exec")
        exec(code, module.__dict__)
        # The module may have replaced itself in sys.modules!
        reloaded = sys.modules[name]
        return reloaded
    finally:
        _RELOADING.pop(name, None)
