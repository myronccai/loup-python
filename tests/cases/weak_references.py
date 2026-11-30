# Weak references (weakref over _weakref), _thread's single-thread locks
# and atexit. Every referent stays alive: CPython would free the
# unreferenced ones, and loup-python frees no object yet.
import _thread
import _weakref
import atexit
import re
import types
import weakref


def clean(text):
    return re.sub(r"0x[0-9a-f]+", "ADDR", text)


def attempt(label, fn):
    try:
        print(label, "->", fn())
    except Exception as e:
        print(label, "->", type(e).__name__ + ":", e)


class Node:
    def __init__(self, name):
        self.name = name

    def greet(self):
        return "hi " + self.name

    def __repr__(self):
        return f"Node({self.name!r})"


def plain():
    return 1


a = Node("a")
b = Node("b")
r = weakref.ref(a)
print(type(r), weakref.ref is weakref.ReferenceType, r() is a, weakref.ref(a) is r, clean(repr(r)), clean(repr(weakref.ref(plain))))
print(hash(r) == hash(a), r == weakref.ref(a), r != weakref.ref(b), r.__callback__, weakref.ref[int], isinstance(r, weakref.ref))
counted = Node("counted")
cb = weakref.ref(counted, print)
cb2 = weakref.ref(counted, print)
print(cb.__callback__ is print, cb is not cb2, weakref.getweakrefcount(counted), len(weakref.getweakrefs(counted)), weakref.getweakrefcount(Node("fresh")))

p = weakref.proxy(a)
print(type(p), type(weakref.proxy(plain)), p.name, p.greet(), clean(repr(p)), str(p), weakref.proxy(a) is p, weakref.ProxyTypes)
p.extra = 5
print(a.extra, hasattr(p, "extra"))
del p.extra
print(hasattr(a, "extra"), weakref.proxy(plain)())


class Bag(list):
    pass


bag = Bag([3, 1, 2])
pb = weakref.proxy(bag)
print(len(pb), pb[0], 2 in pb, list(pb), sorted(pb), pb + [9], [0] + pb, pb == [3, 1, 2], pb < [4], bool(pb))
pb[0] = 7
del pb[1]
pb += [8]
print(bag, type(pb).__name__)

for x in [1, "s", b"b", (1,), [1], {}, None, 1.5, object(), set(), frozenset(), plain, Node, len]:
    try:
        weakref.ref(x)
        print("ok", type(x).__name__, end="; ")
    except TypeError as e:
        print("\nTypeError:", e, end="; ")
print()


class Slotted:
    __slots__ = ("v",)


class SlottedWeak:
    __slots__ = ("v", "__weakref__")


for x in [Slotted(), SlottedWeak(), Bag(), p]:
    try:
        weakref.ref(x)
        print("ok", type(x).__name__)
    except TypeError as e:
        print("TypeError:", e)
attempt("hash proxy", lambda: hash(p))
attempt("ref no args", lambda: weakref.ref())
attempt("ref three args", lambda: weakref.ref(a, None, 1))

# WeakMethod, KeyedRef and the containers, with their referents alive.
wm = weakref.WeakMethod(a.greet)
print(wm()(), type(wm()).__name__, wm == weakref.WeakMethod(a.greet), isinstance(wm, weakref.ref))
attempt("WeakMethod of a function", lambda: weakref.WeakMethod(plain))
kr = weakref.KeyedRef(a, None, "key")
print(kr.key, kr() is a, isinstance(kr, weakref.ref))

nodes = [Node(n) for n in "xyz"]
wvd = weakref.WeakValueDictionary({"x": nodes[0]})
wvd["y"] = nodes[1]
print(sorted(wvd.keys()), wvd["x"], "y" in wvd, wvd.get("q", "none"), len(wvd), clean(repr(wvd)), sorted(wvd.items(), key=lambda kv: kv[0]))
print(wvd.setdefault("z", nodes[2]), wvd.pop("z"), len(wvd), len(wvd.valuerefs()), sorted(wvd.copy().keys()))
attempt("missing value key", lambda: wvd["nope"])
wkd = weakref.WeakKeyDictionary()
wkd[nodes[0]] = 1
wkd[nodes[1]] = 2
print(wkd[nodes[0]], nodes[1] in wkd, "str" in wkd, len(wkd), sorted(n.name for n in wkd), sorted(wkd.values()), len(wkd.keyrefs()), clean(repr(wkd)))
attempt("unweakrefable key", lambda: wkd.__setitem__(1, 2))
ws = weakref.WeakSet(nodes[:2])
ws.add(nodes[2])
ws.discard(nodes[0])
print(len(ws), nodes[1] in ws, nodes[0] in ws, 5 in ws, sorted(n.name for n in ws), sorted(n.name for n in ws | weakref.WeakSet([nodes[0]])), ws == weakref.WeakSet(nodes[1:]))

# finalize: called explicitly, detached, and left for interpreter exit.
f1 = weakref.finalize(nodes[0], print, "finalize called")
print(f1.alive, f1.atexit, f1.peek()[0] is nodes[0], clean(repr(f1)))
print(f1(), f1.alive, f1(), clean(repr(f1)))
f2 = weakref.finalize(nodes[1], print, "never runs")
print(f2.detach()[0] is nodes[1], f2.alive)
weakref.finalize(nodes[2], print, "finalize at exit")

# _thread: one thread, so locks work and no thread starts.
lock = _thread.allocate_lock()
print(lock.acquire(), lock.locked(), lock.acquire(False), clean(repr(lock)))
lock.release()
print(lock.locked(), type(lock).__name__, _thread.get_ident() == _thread.get_ident(), _thread.TIMEOUT_MAX > 0)
with lock:
    print("inside", lock.locked())
rl = _thread.RLock()
with rl:
    with rl:
        print("reentrant", rl._is_owned(), clean(repr(rl)).split(" owner")[0])
attempt("release unlocked", lambda: lock.release())
local = _thread._local()
local.value = 3
print(local.value)

# atexit: last registered runs first, after the main module.
atexit.register(print, "atexit registered first")
atexit.register(print, "atexit registered second")
atexit.register(print, "unregistered")
atexit.unregister(print)
atexit.register(lambda: print("atexit lambda"))
print("main module done")
