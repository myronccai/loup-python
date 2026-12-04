# PEP 798: unpacking in comprehensions. [*a for ...] and {*a for ...} add
# a's items, {**d for ...} merges the mappings, and (*a for ...) yields the
# items with a loop (not yield from: send() does not reach the inner
# generator). Errors: a non-iterable or non-mapping element; dict
# unpacking in a display or call needs a mapping.
import ast


def inner():
    x = yield 1
    print("got", x)
    yield 2
    return 9


g = (*a for a in [inner()])
print(next(g), g.send(5))
print([*a for a in [[1], (2, 3), "xy"]], {*a for a in [[1, 2], [2, 3]]}, {**d for d in [{1: 2}, {1: 3, 4: 5}]})
print(list(*a for a in [[1], [2, 3]]), [*a for a in [[1, 2], [3]] if len(a) > 1], [*(a, b) for a in [1, 2] for b in "x"])
print((*a if a else [0] for a in [[], [1]]).__next__(), sorted((*a for a in [{3, 4}])))
for bad in [[1, 2], 5]:
    for f in [lambda: [*a for a in [bad]], lambda: {*a for a in [bad]}, lambda: list(*a for a in [bad]),
              lambda: {**a for a in [bad]}, lambda: {**bad}, lambda: dict(**bad)]:
        try:
            print(f())
        except TypeError as e:
            print("TypeError", e)


class Keys:
    def keys(self) -> list:
        return ["k"]

    def __getitem__(self, key: str) -> int:
        return 7


print({**m for m in [Keys()]}, {**Keys()})


async def agen():
    for i in range(2):
        yield [i, i]


async def main() -> None:
    print([*a async for a in agen()], [x async for x in (*a async for a in agen())])
    print({*a async for a in agen()}, {**{i[0]: i[1]} async for i in agen()})


def run_to_end(coro) -> None:
    # Nothing here suspends, so one send() runs the coroutine to its end
    # (no event loop: under `loup run` asyncio's needs sockets).
    try:
        coro.send(None)
    except StopIteration:
        pass
    else:
        raise AssertionError("the coroutine suspended")
    return


run_to_end(main())
x = [[1], [2]]
print((lambda: [*a for a in x])(), (lambda: list(*a for a in x))())


class C:
    v = [[1]]
    r = [*a for a in v]


print(C.r)
for src in ["{**a for a in b}", "[*a for a in b]", "(*a for a in b)", "f(*a for a in b)"]:
    tree = ast.parse(src)
    print(ast.unparse(tree), eval(compile(ast.parse(src.replace("f(", "list("), mode="eval"), "<s>", "eval"),
                                  {"b": [[1], [2]] if "**" not in src else [{1: 2}]}) if "(*" not in src else "")
for src in ["{*a: 1 for a in b}", "[**a for a in b]", "(**a for a in b)", "f(x, *a for a in b)", "[*a if b else c for a in d]"]:
    try:
        compile(src, "<s>", "exec")
    except SyntaxError as e:
        print("SyntaxError", e.msg, e.offset)

# A dict comprehension's ** takes a conditional expression; a display's
# does not, and an unpacking cannot be one branch of a conditional.
zs = [{"a": 1}, {}, {"b": 2}]
print({**x if x else {"empty": 0} for x in zs})
print(ast.unparse(ast.parse("{**x if x else y for x in z}")))
for src in ["[x if x else *y for x in z]", "(x if x else *y)", "f(x if x else *y)", "x if x else *y",
            "{x if x else **y}", "{1: x if x else **y}", "{**x if x else y}", "{**x if x}",
            "{a: 1, **x if x else y}", "{**a for a in {1: 2}.items(): b}", "{**a for a in b, c}",
            "{**a: b}", "a = x if x else *y", "x = 1 if 2 else pass"]:
    for fn in (ast.parse, lambda s: compile(s, "<s>", "exec")):
        try:
            fn(src)
            print(repr(src), "ok")
        except SyntaxError as e:
            print(repr(src), e.msg, (e.lineno, e.offset, e.end_lineno, e.end_offset))
