# A class body's code object is its statement's (ClassDef.codeIdx): the
# same each time one statement runs, as CPython's is a constant of the
# code around it, and another for another statement even when the name,
# line and file are alike, as exec'd sources' are. A traceback through
# each body is formatted from its own body's positions (codePosBase).
import sys
import traceback


def make():
    class K:
        code = sys._getframe().f_code
    return K


a, b = make(), make()
print(a is b, a.code is b.code, a.code.co_name, a.code.co_qualname)

codes = []
for i in range(3):
    src = "class C:\n    code = __import__('sys')._getframe().f_code\n" + "    z = 1\n" * i
    ns = {}
    exec(src, ns)
    codes.append(ns["C"].code)
print([c.co_name for c in codes], len({id(c) for c in codes}), codes[0] is codes[1])


# Bodies of different lengths that raise, alike in name, line and file.
for i in range(4):
    src = "class C:\n" + "    w = [n * 2 for n in range(3)]\n" * i + "    raise ValueError('body %d')\n" % i
    try:
        exec(src, {})
    except ValueError as e:
        lines = traceback.format_exception(e)
        print(i, lines[-1].strip(), len(lines), lines[-2].strip().splitlines()[0])
for i in range(3):
    src = "def f():\n    class C:\n" + "        y = 0\n" * i + "        raise KeyError(%d)\n    return C\nf()\n" % i
    try:
        exec(src, {})
    except KeyError as e:
        frames = traceback.extract_tb(e.__traceback__)
        print(i, [(fr.name, fr.lineno) for fr in frames])
