# lanes: native
# (Under `loup run`, this deep a recursion overflows the Loup interpreter's
# own stack, usersguide/loup-notes.md #29.)
# Hashing, repr and comparison of deeply nested containers raise
# RecursionError (CPython's message names the stack; loup-python's the depth).
def nested(depth, make):
    value = make(())
    for _ in range(depth):
        value = make(value)
    return value


for label, depth, make, op in [("hash", 100000, lambda v: (v,), hash), ("repr", 100000, lambda v: [v], repr),
                               ("eq", 100000, lambda v: [v], lambda v: v == nested(100000, lambda w: [w]))]:
    try:
        op(nested(depth, make))
        print(label, "ok")
    except RecursionError as e:
        print(label, "RecursionError", any(w in str(e) for w in ("hashing a tuple", "repr", "comparison")))
x = {}
x["foo"] = x
y = {"foo": None}
y["foo"] = y
print(x == x)
try:
    x == y
except RecursionError as e:
    print("reflexive dicts RecursionError", "comparison" in str(e))
