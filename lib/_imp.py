"""
    loup-python's version of CPython's C module _imp (Python/import.c), the
    import system's internals that importlib and test.support call.

    importlib's machinery (lib/_frozen_importlib.py) runs over loup-python's
    native import (Interp.loadModule): there are no frozen modules and no C
    extension modules, the import lock is not needed with one thread, and
    builtin modules are made by the native import (_loup.create_builtin).
"""

import sys
import _loup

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
    module = _loup.create_builtin(spec.name)
    return module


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


_MASK64 = 0xFFFFFFFFFFFFFFFF


def _rotate(x: int, bits: int) -> int:
    """
        Rotates a 64-bit integer left.

        :param x: The integer.
        :param bits: By how many bits.

        :returns: The rotated integer.
    """
    result = ((x << bits) | (x >> (64 - bits))) & _MASK64
    return result


def _sip_round(v: list) -> None:
    """
        One SipHash round over the state v (CPython's SINGLE_ROUND).

        :param v: The four state words, changed in place.
    """
    v0, v1, v2, v3 = v
    v0 = (v0 + v1) & _MASK64
    v2 = (v2 + v3) & _MASK64
    v1 = _rotate(v1, 13) ^ v0
    v3 = _rotate(v3, 16) ^ v2
    v0 = _rotate(v0, 32)
    v2 = (v2 + v1) & _MASK64
    v0 = (v0 + v3) & _MASK64
    v1 = _rotate(v1, 17) ^ v2
    v3 = _rotate(v3, 21) ^ v0
    v2 = _rotate(v2, 32)
    v[0], v[1], v[2], v[3] = v0, v1, v2, v3
    return


def _siphash13(k0: int, k1: int, data: bytes) -> int:
    """
        SipHash-1-3 of data, as CPython's _Py_KeyedHash computes it.

        :param k0: The first key word.
        :param k1: The second key word.
        :param data: The bytes to hash.

        :returns: The 64-bit hash.
    """
    v = [k0 ^ 0x736f6d6570736575, k1 ^ 0x646f72616e646f6d, k0 ^ 0x6c7967656e657261, k1 ^ 0x7465646279746573]
    full = len(data) - len(data) % 8
    for at in range(0, full, 8):
        mi = int.from_bytes(data[at:at + 8], 'little')
        v[3] ^= mi
        _sip_round(v)
        v[0] ^= mi
    b = ((len(data) & 0xFF) << 56) | int.from_bytes(data[full:], 'little')
    v[3] ^= b
    _sip_round(v)
    v[0] ^= b
    v[2] ^= 0xFF
    _sip_round(v)
    _sip_round(v)
    _sip_round(v)
    result = (v[0] ^ v[1]) ^ (v[2] ^ v[3])
    return result


def source_hash(key, source):
    """Return the hash of source for a hash-based .pyc (SipHash-1-3 keyed with key)."""
    data = memoryview(source).tobytes()
    digest = _siphash13(key & _MASK64, 0, data)
    result = digest.to_bytes(8, 'little')
    return result


def _set_lazy_attributes(module, name, /):
    return None
