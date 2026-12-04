# The ast module's helpers on parsed trees: unparse (round trips), dump's
# options, literal_eval, walk, NodeVisitor/NodeTransformer,
# get_source_segment, increment_lineno, fix_missing_locations,
# copy_location, iter_fields, iter_child_nodes and compare.
import ast

ROUND_TRIPS = [
    "def f(a, /, b=1, *c, d, e=2, **g) -> int:\n    return a\n",
    "@d\nclass C(B, metaclass=M):\n    x: int = 1\n",
    "x = f'{a!r:>{w}} {b=}'\n",
    "y = t'{name}!'\n",
    "type A[T, *Ts, **P] = dict[T, P]\n",
    "match p:\n    case [1, *r] if r:\n        pass\n    case {'k': v, **kw}:\n        pass\n    case C(x=0) | None:\n        pass\n",
    "try:\n    pass\nexcept ValueError, TypeError:\n    pass\n",
    "lazy import a.b as c\nlazy from d import e\n",
    "async def g():\n    async with a as b:\n        await x\n    return [i async for i in y]\n",
    "x = (yield)\nz = lambda *a, k=1: (a, k)\nw = -x ** 2 if not a else b\n",
    "del a[1:2, ::3], b.c\nglobal q\nraise E from F\nassert x, 'm'\n",
    "with (open(a) as f, open(b) as g):\n    pass\n",
    "print(*a, **k, sep='')\nx = {**a, 'b': 1}\ny = {*s}\n",
    "if a:\n    pass\nelif b:\n    pass\nelse:\n    pass\n",
    "x = 1_000 + 0x1f + 1e10 + 1j + 'a' 'b' + b'c' + ...\n",
]
for src in ROUND_TRIPS:
    tree = ast.parse(src)
    text = ast.unparse(tree)
    print(text)
    again = ast.parse(text)
    print(ast.dump(again) == ast.dump(tree), ast.compare(again, tree))

tree = ast.parse("x = [1, (2, 3)]\nprint(x)\n")
print(ast.dump(tree, indent=2))
print(ast.dump(tree.body[0], annotate_fields=False))
print(ast.dump(ast.parse("def f(): pass"), show_empty=True))

for literal in ["1", "-2.5", "1+2j", "'s'", "b'b'", "[1, (2, 3), {4: {5}}]", "None", "True", "set()", "{'a': [1]}"]:
    print(repr(ast.literal_eval(literal)))
for bad in ["x", "1 + x", "f()", "[1, a]", "{**a}", "1 if 2 else 3"]:
    try:
        ast.literal_eval(bad)
    except ValueError as e:
        print("ValueError", e)
print(ast.literal_eval(ast.parse("(1, 'two')", mode="eval")))

print(sorted(type(n).__name__ for n in ast.walk(ast.parse("f(a, b=1)"))))
print([type(n).__name__ for n in ast.iter_child_nodes(ast.parse("x = y + 1").body[0])])
print([(name, type(value).__name__) for name, value in ast.iter_fields(ast.parse("x = 1").body[0])])


class Names(ast.NodeVisitor):
    def __init__(self):
        self.seen = []

    def visit_Name(self, node):
        self.seen.append((node.id, type(node.ctx).__name__, node.lineno, node.col_offset))
        self.generic_visit(node)


visitor = Names()
visitor.visit(ast.parse("a = b + c\nfor i in d:\n    e.f = i\n"))
print(visitor.seen)


class Rename(ast.NodeTransformer):
    def visit_Name(self, node):
        return ast.Name(id=node.id.upper(), ctx=node.ctx)

    def visit_Pass(self, node):
        return None


renamed = ast.fix_missing_locations(Rename().visit(ast.parse("def f(x):\n    pass\n    return x + y\n")))
print(ast.unparse(renamed))
print(renamed.body[0].body[0].value.left.lineno, renamed.body[0].body[0].value.left.col_offset)

source = "x = 1\nresult = compute(a,\n                 b) + 'é'\n"
tree = ast.parse(source)
call = tree.body[1].value.left
print(repr(ast.get_source_segment(source, call)))
print(repr(ast.get_source_segment(source, call, padded=True)))
print(repr(ast.get_source_segment(source, tree.body[1].value.right)))
print(repr(ast.get_source_segment(source, tree.body[1])))

moved = ast.increment_lineno(ast.parse("a\nb\n"), 10)
print([(n.lineno, n.end_lineno) for n in moved.body])
new = ast.copy_location(ast.Constant(5), tree.body[0].value)
print(new.lineno, new.col_offset, new.end_lineno, new.end_col_offset)
bare = ast.Module([ast.Expr(ast.BinOp(ast.Constant(1), ast.Add(), ast.Constant(2)))], [])
ast.fix_missing_locations(bare)
print(bare.body[0].lineno, bare.body[0].value.right.col_offset, bare.body[0].value.end_lineno)
print(eval(compile(ast.Expression(bare.body[0].value), "<f>", "eval")))

# Universal newlines: \r\n and \r end lines too.
crlf = "v = 1\r\nw = 1\nx = 1\n\ry = 1\rz = 1\r\n"
print([ast.get_source_segment(crlf, n) for n in ast.parse(crlf).body])

# optimize=2 drops docstrings (a Pass when the body would be empty);
# optimize>0 turns '...' % (a, b) with %s/%r/%a into an f-string.
for code in ['"""Module."""\n', 'class A:\n    """Doc."""\n', 'def f():\n    """Doc."""\n    return 1\n']:
    print(ast.dump(ast.parse(code, optimize=2), include_attributes=True))
for code in ["'%s and %-5r|%.2a %%' % (a, b, c)", "'%d' % (a,)", "'%s %s' % (a,)", "'%12.34s' % (a,)",
             "'%100s' % (a,)", "'%.100s' % (a,)", "'%s' % (*a,)"]:
    print(ast.dump(ast.parse(code, optimize=1).body[0].value))


# A subclass of AST with its own _fields and _field_types.
class Point(ast.AST):
    _fields = ("x", "y", "tags")
    _field_types = {"x": int, "y": int | None, "tags": list[str]}


print(ast.dump(Point(x=1)), Point(x=1).tags)
for make in [lambda: Point(), lambda: Point(1, x=2)]:
    try:
        make()
    except TypeError as e:
        print("TypeError:", e)
print(ast.arguments.__annotations__ == ast.arguments._field_types, ast.Name.__annotations__)
