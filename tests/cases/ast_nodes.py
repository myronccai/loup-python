# The AST node classes of _ast (CPython's C module, generated from CPython
# 3.15 by tools/gen_ast.py): hierarchy, _fields, _attributes, field types,
# docstrings, the constructor's defaults and errors, repr, __reduce__,
# __replace__, pattern matching and the PyCF_* flags.
import _ast
import warnings

print(_ast.PyCF_ONLY_AST, _ast.PyCF_TYPE_COMMENTS, _ast.PyCF_ALLOW_TOP_LEVEL_AWAIT, _ast.PyCF_OPTIMIZED_AST)
print(_ast.BinOp.__bases__, _ast.expr.__bases__, _ast.AST.__bases__, _ast.Load.__bases__)
print(_ast.BinOp.__module__, _ast.BinOp.__qualname__, _ast.BinOp.__doc__)
print(_ast.BinOp._fields, _ast.BinOp._attributes, _ast.BinOp.__match_args__)
print(_ast.BinOp._field_types)
print(_ast.FunctionDef._field_types)
print(_ast.arguments.__doc__)
print(_ast.expr_context.__doc__, _ast.Load.__doc__)
print(_ast.expr.end_lineno, _ast.Constant.kind, _ast.FunctionDef.returns, _ast.arguments.vararg)
print([c.__name__ for c in _ast.mod.__subclasses__()])
print(_ast._is_abstract(_ast.expr), _ast._is_abstract(_ast.Name), _ast._is_abstract(_ast.AST))

tree = _ast.BinOp(_ast.Constant(1), _ast.Add(), _ast.Name("x"))
print(repr(tree))
print(tree.left.value, tree.right.id, type(tree.right.ctx).__name__, tree.left.kind)
fn = _ast.FunctionDef("f", _ast.arguments(), [_ast.Pass()])
print(fn.decorator_list, fn.returns, fn.type_params, fn.args.args, fn.args.vararg)
print(repr(_ast.List([_ast.Constant(i) for i in range(5)])))
deep = _ast.Module([_ast.Expr(_ast.BinOp(_ast.BinOp(_ast.Constant(1), _ast.Add(), _ast.Constant(2)), _ast.Add(), _ast.Constant(3)))])
print(repr(deep))
print(repr(_ast.List([])), repr(_ast.Constant("s")), repr(_ast.Load()))
print(_ast.Load() is _ast.Load(), _ast.Name("x", lineno=3).lineno)
print(_ast.Constant(1).__reduce__())
print(_ast.Name("x").__reduce__())
print(repr(_ast.Constant(1).__replace__(value=2)), repr(_ast.Name("x", lineno=4).__replace__(id="y")))

match tree:
    case _ast.BinOp(_ast.Constant(value=v), _ast.Add(), _ast.Name(id=name)):
        print("matched", v, name)


def attempt(label, fn):
    try:
        print(label, "->", repr(fn()))
    except Exception as e:
        print(label, "->", type(e).__name__, e)


attempt("missing one", lambda: _ast.Name())
attempt("missing three", lambda: _ast.BinOp())
attempt("missing two", lambda: _ast.Compare())
attempt("unknown keyword", lambda: _ast.Name("x", foo=1))
attempt("too many", lambda: _ast.Name("x", _ast.Load(), 3))
attempt("too many for one", lambda: _ast.Expr(1, 2))
attempt("twice", lambda: _ast.Name("x", id="y"))
attempt("no lineno", lambda: _ast.Name("x").lineno)
attempt("replace unknown", lambda: _ast.Constant(1).__replace__(foo=2))
attempt("AST args", lambda: _ast.AST(1))
with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")
    print(repr(_ast.expr()), repr(_ast.AST()))
    print([str(w.message) for w in caught], [w.category.__name__ for w in caught])
