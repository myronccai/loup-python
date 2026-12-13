# Dict and set keys that are instances of classes keyed by identity, whose
# key is kept on the instance (PyInstance.keyStr) while no class has
# changed since the class was found to key them so (PyClass.idHashVer),
# against classes that hash otherwise: __hash__ given and deleted later on
# the class or a base, __class__ assigned, unhashable classes, builtin
# subclasses, other objects as keys, and many instances.
import sys
from dataclasses import dataclass


class Node:
    def __init__(self, name):
        self.name = name

    def __repr__(self):
        return "Node(%s)" % self.name


nodes = [Node(i) for i in range(50)]
d = {n: n.name for n in nodes}
s = set(nodes)
print(len(d), len(s), all(d[n] == n.name for n in nodes), all(n in s for n in nodes), Node(0) in s, Node(0) in d)
for n in nodes[::3]:
    del d[n]
    s.discard(n)
print(len(d), len(s), nodes[3] in d, nodes[4] in d, sorted(x.name for x in s)[:5])
for n in nodes[::3]:
    d[n] = -1
print(len(d), d[nodes[3]], list(d)[-1], d.get(Node(1), "absent"))

edges = {nodes[i]: [nodes[(i * 7 + 1) % 50], nodes[(i * 3 + 2) % 50]] for i in range(50)}
seen = set()
stack = [nodes[0]]
order = []
while stack:
    x = stack.pop()
    if x in seen:
        continue
    seen.add(x)
    order.append(x.name)
    stack.extend(edges[x])
print(len(seen), order[:10])


class Late:
    pass


a, b = Late(), Late()
ld = {a: "a", b: "b"}
print(ld[a], ld[b], a in ld)
Late.__hash__ = lambda self: 7
print(hash(a), a in ld, b in ld)
try:
    ld[a]
except KeyError:
    print("KeyError after __hash__")
ld2 = {a: 1}
print(ld2[a], a in ld2, b in ld2)
del Late.__hash__
print(a in ld, ld[a], a in ld2)


class Base:
    pass


class Sub(Base):
    pass


x = Sub()
sd = {x: 1}
print(sd[x])
Base.__hash__ = lambda self: 11
print(hash(x), x in sd)
del Base.__hash__
print(x in sd, sd[x])


class P1:
    pass


class P2:
    def __hash__(self):
        return 5

    def __eq__(self, o):
        return isinstance(o, P2)


p = P1()
pd = {p: "p1"}
p.__class__ = P2
print(hash(p), p in pd)
p.__class__ = P1
print(p in pd, pd[p])


class E:
    def __eq__(self, o):
        return True


try:
    print({E(): 1})
except TypeError as e:
    print("TypeError", e)


class MyInt(int):
    pass


class MyStr(str):
    pass


class MyList(list):
    pass


md = {MyInt(3): "i", MyStr("k"): "s", 3.0: "f"}
print(md[3], md["k"], len(md), MyInt(3) in md)
try:
    print({MyList(): 1})
except TypeError as e:
    print("TypeError", e)

keys = [ValueError("x"), len, Node, sys, object(), lambda: 0, Node.__init__]
kd = {v: i for i, v in enumerate(keys)}
print([kd[v] for v in keys], len(set(keys)), len(set(keys + keys)))


@dataclass(eq=False)
class DNoEq:
    v: int


@dataclass(frozen=True)
class DFrozen:
    v: int


print(len({DNoEq(1), DNoEq(1)}), len({DFrozen(1), DFrozen(1)}))

many = [Node(i) for i in range(2000)]
md2 = dict.fromkeys(many, 0)
for n in many[::2]:
    md2[n] += 1
print(sum(md2.values()), len(md2), md2 == dict(md2), len(set(many) & set(many[:10])), len(set(many) | {Node(-1)}))
print(frozenset(many[:3]) == frozenset(reversed(many[:3])), {many[0]: 1} == {many[0]: 1}, {many[0]: 1} == {many[1]: 1})
