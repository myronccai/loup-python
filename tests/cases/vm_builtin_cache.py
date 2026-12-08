# The VM keeps the builtin a function read last time: a global of the same
# name, a changed builtin or other globals must still be seen.
import builtins
import sys


def size(x):
    return len(x)


def many(x):
    total = 0
    for _ in range(3):
        total += len(x)
    return total


print("plain", size("abc"), many("ab"))


def len(x):
    return 100


print("global added", size("abc"), many("ab"))
del len
print("global deleted", size("abc"), many("ab"))

globals()["len"] = lambda x: 200
print("through globals()", size("abc"))
del globals()["len"]
print("deleted through globals()", size("abc"))

setattr(sys.modules[__name__], "len", lambda x: 300)
print("through the module", size("abc"))
delattr(sys.modules[__name__], "len")
print("deleted through the module", size("abc"))

real_len = builtins.len
builtins.len = lambda x: 400
print("builtin replaced", size("abc"), many("ab"))
builtins.len = real_len
print("builtin restored", size("abc"), many("ab"))

builtins.extra_name = 5


def extra():
    return extra_name


print("builtin added", extra())
extra_name = 6
print("hidden by a global", extra())
del extra_name
print("seen again", extra())
del builtins.extra_name
try:
    extra()
except NameError as err:
    print("NameError", err)


# A loop that stores other globals between calls.
counter = 0
for i in range(5):
    counter = counter + size("x" * i)
print("counter", counter)


# The same code with other globals.
def probe():
    return abs(-3)


other = {"abs": lambda x: "other abs"}
print(eval(probe.__code__, other))
print(probe())
print(eval(probe.__code__, {}))
print(eval(probe.__code__, {"__builtins__": {"abs": lambda x: "own builtins"}}))
print(probe())


# exec defining a name in the function's globals.
def late():
    return sorted([2, 1])


print(late())
exec("def sorted(x): return 'shadowed'")
print(late())
exec("del sorted")
print(late())
