"""
    CPython's _pickle C accelerator: here the pure-Python classes and
    functions of pickle.py itself, so `import _pickle` works (test_inspect,
    and code that checks for the accelerator).

    pickle.py imports from this module twice while it is still running:
    PickleBuffer at its top (there is none: pickle then does without it) and
    the classes and functions at its end, once it has defined them. So the
    names are looked up when asked for (PEP 562), not at import.
"""

import pickle as _pickle_py

_NAMES = {
    "PickleError": "PickleError",
    "PicklingError": "PicklingError",
    "UnpicklingError": "UnpicklingError",
    "Pickler": "_Pickler",
    "Unpickler": "_Unpickler",
    "dump": "_dump",
    "dumps": "_dumps",
    "load": "_load",
    "loads": "_loads",
}


def __getattr__(name: str) -> object:
    """
        A name of pickle.py's pure-Python implementation.

        :param name: The attribute asked for.

        :returns: pickle's class or function for it.
        :raises: AttributeError for any other name (PickleBuffer included).
    """
    if name not in _NAMES:
        err_msg = "module '_pickle' has no attribute '{}'".format(name)
        raise AttributeError(err_msg)
    target = _NAMES[name]
    value = getattr(_pickle_py, target)
    return value


def __dir__() -> list:
    """
        The names this module gives.

        :returns: Their sorted list.
    """
    names = sorted(_NAMES)
    return names
