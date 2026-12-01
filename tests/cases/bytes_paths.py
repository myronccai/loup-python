# os.path and os.fsencode/fsdecode on bytes paths, and os.environ as a full
# mapping of the environment.
import os
import os.path

print(os.fsencode("a/é"), os.fsdecode(b"a/\xc3\xa9"), os.fsencode(b"x"), os.fsdecode("y"))
print(os.path.join(b"/a", b"b", b"c"), os.path.join(b"/a", b"/b"), os.path.dirname(b"/x/y/z"), os.path.basename(b"/x/y"))
print(os.path.split(b"/x/y"), os.path.splitext(b"f.tar.gz"), os.path.splitext(b".rc"), os.path.splitroot(b"//a/b"))
print(os.path.normpath(b"a//./b/../c"), os.path.normpath(b""), os.path.isabs(b"/x"), os.path.isabs(b"x"))
print(os.path.relpath(b"/a/b/c", b"/a/d"), os.path.commonpath([b"/a/b/c", b"/a/b/d"]), os.path.abspath(b"/a/../b"))
print(os.path.expanduser(b"/no/tilde"), os.path.expandvars(b"plain"), os.path.ismount(b"/"))
for args in [("a", b"b"), (b"a", "b")]:
    try:
        os.path.join(*args)
    except TypeError as e:
        print("TypeError", e)
try:
    os.path.relpath(b"a", "b")
except TypeError as e:
    print("TypeError", e)


class P:
    def __fspath__(self):
        return b"/from/fspath"


print(os.fspath(P()), os.path.dirname(P()), os.fsdecode(P()))
os.environ["LOUP_GOLDEN_VAR"] = "set here"
print("LOUP_GOLDEN_VAR" in os.environ, "LOUP_GOLDEN_VAR" in list(os.environ), os.environ.copy()["LOUP_GOLDEN_VAR"])
print(len(os.environ) == len(list(os.environ.keys())), len(os.environ.items()) == len(os.environ))
os.environ.update({"LOUP_GOLDEN_2": "two"}, LOUP_GOLDEN_3="three")
print(os.environ.pop("LOUP_GOLDEN_2"), os.environ.get("LOUP_GOLDEN_2"), os.environ["LOUP_GOLDEN_3"])
del os.environ["LOUP_GOLDEN_VAR"]
print("LOUP_GOLDEN_VAR" in os.environ, "LOUP_GOLDEN_VAR" in os.environ.keys(), isinstance(os.environ.copy(), dict))
print(os.get_exec_path({"PATH": "/x:/y"}), os.get_exec_path({b"PATH": b"/b1"}))
try:
    os.get_exec_path({"PATH": "/x", b"PATH": b"/y"})
except ValueError as e:
    print("ValueError", e)
