# PEP 810 lazy imports (Python 3.15): the module is imported on the name's
# first use, and the name is then rebound to the real object.
import sys

lazy from support.lazy_target import VALUE, describe as desc
lazy import support.lazy_target as target
lazy import support.lazy_broken
lazy import collections.abc

print("bound, not imported:", "support.lazy_target" in sys.modules)
print(type(globals()["target"]).__name__, repr(globals()["VALUE"]), repr(globals()["target"]))
print(VALUE)
print("after first use:", "support.lazy_target" in sys.modules, type(globals()["VALUE"]).__name__)
print(desc(3), target.VALUE, type(globals()["target"]).__name__)
print(collections.abc.Sequence.__name__, type(globals()["collections"]).__name__)


def use():
    return target.describe(5)


print(use())

# A package that lazily imports its own submodule.
import support.lazypkg

print("support.lazypkg.part" in sys.modules)
print(support.lazypkg.get())
try:
    support.lazy_broken
except ImportError as e:
    print("ImportError:", e)
    print("cause:", repr(e.__cause__))
# A failed import is retried on the next read (the module is not kept).
try:
    support.lazy_broken
except ImportError as e:
    print("again:", e)

# Reading another name bound to the same placeholder resolves and rebinds
# only that name.
lazy import string
alias = globals()["string"]
print(type(alias).__name__, type(globals()["alias"]).__name__, type(globals()["string"]).__name__)


def local_read():
    x = globals()["string"]
    result = type(x).__name__
    return result


# A function local is not resolved, except by resolve().
print(local_read())


def resolve_local():
    x = globals()["string"]
    try:
        x.ascii_letters
    except AttributeError as e:
        print("AttributeError:", e)
    resolved = x.resolve()
    print(type(resolved).__name__, resolved.digits, type(globals()["string"]).__name__)
    return


resolve_local()

import types

print(types.LazyImportType, isinstance(globals()["string"], types.LazyImportType))

lazy = "lazy is still an ordinary name"
print(lazy)

for code in [
    "def f():\n    lazy import os\n",
    "class C:\n    lazy import os\n",
    "try:\n    lazy import os\nfinally:\n    pass\n",
    "if True:\n    try:\n        pass\n    except Exception:\n        lazy import os\n",
    "lazy from os import *\n",
    "lazy from __future__ import annotations\n",
]:
    try:
        compile(code, "<lazy>", "exec")
        print("compiled")
    except SyntaxError as e:
        print("SyntaxError:", e.msg)
if True:
    lazy import json
print(json.dumps([1, 2]))
