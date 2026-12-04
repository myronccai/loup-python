"""
    The builtins CPython's site module adds: help, copyright, credits and
    license (site.sethelper and site.setcopyright). loup-python imports
    site only when it has something to do at startup (specs/python-subset.md,
    section 1), so the interpreter makes these the first time a program
    names one, unless -S or -I turned site off.
"""

import builtins
import os
import sys


def install() -> bool:
    """
        Sets builtins.help, copyright, credits and license as site does.

        :returns: False when site is off (-S, -I) or CPython's
            _sitebuiltins is not in the library, True otherwise.
    """
    if sys.flags.no_site != 0:
        return False
    try:
        import _sitebuiltins
    except ImportError:
        return False

    builtins.help = _sitebuiltins._Helper()
    builtins.copyright = _sitebuiltins._Printer("copyright", sys.copyright)
    credits_text = "\n".join([
        "Thanks to CWI, CNRI, BeOpen, Zope Corporation, the Python Software",
        "Foundation, and a cast of thousands for supporting Python",
        "development.  See www.python.org for more information.",
    ])
    builtins.credits = _sitebuiltins._Printer("credits", credits_text)
    files = []
    dirs = []
    here = getattr(sys, "_stdlib_dir", None)
    if (here is None or len(here) == 0) and hasattr(os, "__file__"):
        here = os.path.dirname(os.__file__)
    if here is not None and len(here) > 0:
        files.extend(["LICENSE.txt", "LICENSE"])
        dirs.extend([os.path.join(here, os.pardir), here, os.curdir])
    builtins.license = _sitebuiltins._Printer("license", "See https://www.python.org/psf/license/", files=files, dirs=dirs)
    return True
