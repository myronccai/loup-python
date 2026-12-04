# compile() of a syntax tree: code objects that exec() and eval() run, and
# the errors CPython's obj2ast and AST validator give for bad trees.
import ast

ns = {}
src = """
import math
def fib(n):
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a
class P:
    def __init__(self, x):
        self.x = x
    def __repr__(self):
        return f"P({self.x!r})"
total = sum(fib(i) for i in range(10))
match P(3):
    case P(x=3):
        kind = "three"
    case _:
        kind = "other"
try:
    1 / 0
except ZeroDivisionError as e:
    err = type(e).__name__
"""
code = compile(ast.parse(src), "<tree>", "exec")
print(type(code).__name__, code.co_filename)
exec(code, ns)
print(ns["fib"](20), ns["total"], ns["kind"], ns["err"], ns["P"](5))
print(eval(compile(ast.parse("[x * 2 for x in range(4)]", mode="eval"), "<e>", "eval")))
exec(compile(ast.parse("print('single', 1 + 1)", mode="single"), "<s>", "single"))
expr = ast.Expression(ast.BinOp(ast.Constant(6), ast.Mult(), ast.Constant(7)))
print(eval(compile(ast.fix_missing_locations(expr), "<b>", "eval")))

# A transformed tree.
class Double(ast.NodeTransformer):
    def visit_Constant(self, node):
        if isinstance(node.value, int):
            return ast.copy_location(ast.Constant(node.value * 2), node)
        return node

tree = Double().visit(ast.parse("y = 1 + 20"))
exec(compile(tree, "<t>", "exec"), ns)
print(ns["y"])

# A tree built by hand, positions filled in.
mod = ast.Module([ast.Assign([ast.Name("z", ast.Store())], ast.Call(ast.Name("len", ast.Load()), [ast.Constant("abc")], []))], [])
exec(compile(ast.fix_missing_locations(mod), "<m>", "exec"), ns)
print(ns["z"])

# Optimized trees compile too.
print(eval(compile(ast.parse("2 ** 8 + 1", mode="eval", optimize=2), "<o>", "eval")))


def attempt(label, tree, mode="exec"):
    try:
        compile(tree, "<bad>", mode)
        print(label, "ok")
    except (TypeError, ValueError, SyntaxError) as e:
        print(label, type(e).__name__, e)


def loc(node):
    return ast.fix_missing_locations(node)


attempt("wrong mode", ast.parse("x"), "eval")
attempt("not a mod", ast.Name("x", ast.Load()))
bare = ast.Expr(ast.Constant(1), lineno=1, col_offset=0)
del bare.value
attempt("missing field", ast.Module([bare], []))
attempt("missing lineno", ast.Module([ast.Expr(ast.Name("x", ast.Load()))], []))
attempt("store in load", loc(ast.Module([ast.Expr(ast.Name("x", ast.Store()))], [])))
attempt("load target", loc(ast.Module([ast.Assign([ast.Name("x", ast.Load())], ast.Constant(1))], [])))
attempt("empty body", loc(ast.Module([ast.If(ast.Constant(1), [], [])], [])))
attempt("bad constant", loc(ast.Module([ast.Expr(ast.Constant([1]))], [])))
attempt("wrong type", loc(ast.Module([ast.Expr(ast.Constant(1))], 5)))
attempt("bad name", loc(ast.Module([ast.Expr(ast.Name("None", ast.Load()))], [])))
attempt("empty targets", loc(ast.Module([ast.Assign([], ast.Constant(1))], [])))
attempt("compare", loc(ast.Module([ast.Expr(ast.Compare(ast.Name("a", ast.Load()), [ast.Lt()], []))], [])))
attempt("bad pattern", loc(ast.Module([ast.Match(ast.Name("a", ast.Load()), [
    ast.match_case(ast.MatchValue(ast.Name("b", ast.Load())), None, [ast.Pass()])])], [])))
attempt("bad import level", loc(ast.Module([ast.ImportFrom("m", [ast.alias("x")], -1)], [])))
attempt("empty with", loc(ast.Module([ast.With([], [ast.Pass()])], [])))
attempt("starred dict", loc(ast.Module([ast.Expr(ast.Dict([ast.Constant(1)], []))], [])))
attempt("ok", loc(ast.Module([ast.Expr(ast.Constant(1))], [])))

# Optimized trees: '%s' % (a,) as an f-string, docstrings dropped at level 2;
# both from ast.parse(optimize=...) and from compile(tree, PyCF_OPTIMIZED_AST).
a, b = "A", [1]
folded = ast.parse("x = '%s|%-4r|%.1a %%' % (a, b, 'é')\n", optimize=1)
print(ast.dump(folded))
ns = {"a": a, "b": b}
exec(compile(folded, "<opt>", "exec"), ns)
print(ns["x"])
for code in ['"""Doc."""\n"""Two."""\nx = 1\n', 'def f():\n    "D"\n    "E"\n', 'class C:\n    "D"\n']:
    tree = ast.parse(code)
    for level in [1, 2]:
        opt = compile(tree, "<t>", "exec", ast.PyCF_OPTIMIZED_AST, optimize=level)
        print(level, ast.dump(opt, include_attributes=True))
    print(ast.dump(ast.parse(code, optimize=2)) == ast.dump(compile(tree, "<t>", "exec", ast.PyCF_OPTIMIZED_AST, optimize=2)))
    ns = {}
    exec(compile(ast.parse(code, optimize=2), "<t>", "exec"), ns)
    print(sorted(k for k in ns if k != "__builtins__"))
opt = compile(ast.parse("y = '%s:%5s' % (p, q)"), "<t>", "exec", ast.PyCF_OPTIMIZED_AST, optimize=1)
print(ast.dump(opt, include_attributes=True))
ns = {"p": 1, "q": 2}
exec(compile(opt, "<t>", "exec"), ns)
print(repr(ns["y"]))
