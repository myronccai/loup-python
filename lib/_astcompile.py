"""
    compile() of an ast tree, for loup-python. CPython does it in C:
    Python/Python-ast.c's obj2ast converts the tree, Python/ast.c's
    _PyAST_Validate checks it, and the compiler makes the code.

    compile_tree() takes compile()'s arguments with a tree as the source. It
    converts the tree as obj2ast does, into a fresh copy whose missing list
    fields are [], missing optional fields None and missing ctx Load(), with
    CPython's TypeError for a node of the wrong kind or a missing required
    field; then it checks the copy as _PyAST_Validate does, with its
    ValueErrors. With PyCF_ONLY_AST it returns the copy. Otherwise it writes
    the copy out as the tokens loup-python's parser reads, each with the
    line of its node, and returns them as three lists (kinds, texts, lines):
    the interpreter parses them into a code object (src/astcompile.loup), so
    the parser's own work (scopes, name mangling, docstrings, type parameter
    scopes) is done once, in one place.
"""

import _ast

PyCF_ONLY_AST = 1024
PyCF_OPTIMIZED_AST = 0x8000 | PyCF_ONLY_AST

# The token kinds of src/lexer.loup (TK_*).
_NAME = 1
_INT = 2
_FLOAT = 3
_STRING = 4
_RFSTRING = 6
_BYTES = 7
_OP = 8
_NEWLINE = 9
_INDENT = 10
_DEDENT = 11
_EOF = 12
_IMAG = 13
_RTSTRING = 15

_MODES = {"exec": "Module", "eval": "Expression", "single": "Interactive", "func_type": "FunctionType"}

# The sum types of the ASDL (the abstract classes whose subclasses are the
# node kinds); every other node class is a product type.
_SUM_NAMES = ("mod", "stmt", "expr", "expr_context", "boolop", "operator", "unaryop", "cmpop", "excepthandler",
              "pattern", "type_ignore", "type_param")

# The str fields that are `string` in the ASDL rather than `identifier`.
_STRING_FIELDS = ("type_comment", "kind", "tag")

_BINOPS = {"Add": "+", "Sub": "-", "Mult": "*", "MatMult": "@", "Div": "/", "Mod": "%", "Pow": "**",
           "LShift": "<<", "RShift": ">>", "BitOr": "|", "BitXor": "^", "BitAnd": "&", "FloorDiv": "//"}

_UNARYOPS = {"Invert": "~", "UAdd": "+", "USub": "-"}

_CMPOPS = {"Eq": ("==",), "NotEq": ("!=",), "Lt": ("<",), "LtE": ("<=",), "Gt": (">",), "GtE": (">=",),
           "Is": ("is",), "IsNot": ("is", "not"), "In": ("in",), "NotIn": ("not", "in")}

_CONVERSIONS = {-1: "", 115: "!s", 114: "!r", 97: "!a"}
# How deeply converted nodes may nest: CPython's obj2ast stops at its C
# stack limit with a RecursionError, which loup-python's native stack would
# not reach first.
_MAX_DEPTH = 1200

# Expressions written without parentheses wherever an operand goes.
_ATOMS = ("Name", "Attribute", "Subscript", "Call", "List", "Tuple", "Set", "Dict", "ListComp", "SetComp",
          "DictComp", "GeneratorExp", "JoinedStr", "TemplateStr", "NamedExpr", "Yield", "YieldFrom", "Starred")

_MISSING = object()


def _node_classes() -> tuple:
    """
        The node classes of _ast, by name, and the kinds of each sum type.

        :returns: (classes, sums): name -> class, and sum name -> its
            constructor classes.
    """
    classes = {}
    for name in _ast.__all__:
        value = getattr(_ast, name)
        if isinstance(value, type) and issubclass(value, _ast.AST):
            classes[name] = value
    sums = {}
    for sum_name in _SUM_NAMES:
        sums[sum_name] = []
    for name, cls in classes.items():
        base = cls.__bases__[0].__name__
        if base in sums:
            sums[base].append(cls)
    result = (classes, sums)
    return result


_CLASSES, _SUMS = _node_classes()
_SINGLETONS = {}


def _singleton(cls: type) -> object:
    """
        The shared instance of a field-less node class (Load(), Add(), ...).

        :param cls: The class.

        :returns: Its instance.
    """
    node = _SINGLETONS.get(cls)
    if node is None:
        node = cls()
        _SINGLETONS[cls] = node
    return node


class _Converter:
    """
        Copies a tree as obj2ast converts it, checking each field's type.
    """

    def __init__(self, optimize: int) -> None:
        """
            :param optimize: The optimization level of an optimized AST
                (PyCF_OPTIMIZED_AST), or -1: __debug__ becomes a constant.
        """
        self.optimize = optimize
        self.depth = 0
        return

    def sum_node(self, obj: object, sum_name: str) -> object:
        """
            Converts a node of a sum type (stmt, expr, operator, ...).

            :param obj: The node.
            :param sum_name: The sum type.

            :returns: The copy, or None for None.
            :raises: TypeError, RecursionError
        """
        if obj is None:
            result = None
            return result
        if self.depth >= _MAX_DEPTH:
            raise RecursionError("maximum recursion depth exceeded during ast construction")
        self.depth += 1
        try:
            result = self.sum_node_inner(obj=obj, sum_name=sum_name)
        finally:
            self.depth -= 1
        return result

    def sum_node_inner(self, obj: object, sum_name: str) -> object:
        """
            sum_node for a node that is not None.

            :param obj: The node.
            :param sum_name: The sum type.

            :returns: The copy.
            :raises: TypeError
        """
        sum_cls = _CLASSES[sum_name]
        attrs = {}
        if len(sum_cls._attributes) > 0:
            attrs = self.attributes(obj=obj, owner=sum_name, all_required=(sum_name == "pattern"))
        for cls in _SUMS[sum_name]:
            if isinstance(obj, cls):
                if len(cls._fields) == 0 and len(attrs) == 0:
                    result = _singleton(cls=cls)
                    return result
                node = self.fields(obj=obj, cls=cls)
                for key, value in attrs.items():
                    setattr(node, key, value)
                result = self.fold(node=node)
                return result
        msg = "expected some sort of %s, but got %r" % (sum_name, obj)
        raise TypeError(msg)

    def product_node(self, obj: object, cls: type) -> object:
        """
            Converts a node of a product type (arguments, arg, keyword, ...):
            its fields, then its attributes, read by name whatever its class.

            :param obj: The node.
            :param cls: The product type.

            :returns: The copy.
        """
        node = self.fields(obj=obj, cls=cls)
        if len(cls._attributes) > 0:
            attrs = self.attributes(obj=obj, owner=cls.__name__, all_required=False)
            for key, value in attrs.items():
                setattr(node, key, value)
        return node

    def attributes(self, obj: object, owner: str, all_required: bool) -> dict:
        """
            Reads a node's positions: lineno and col_offset are required,
            the end positions default to the start (patterns need all four).

            :param obj: The node.
            :param owner: The type named in errors.
            :param all_required: Whether the end positions are required.

            :returns: The four positions.
            :raises: TypeError, ValueError
        """
        values = {}
        for name in ("lineno", "col_offset", "end_lineno", "end_col_offset"):
            value = getattr(obj, name, _MISSING)
            optional = name.startswith("end_") and all_required is False
            if value is _MISSING or (optional and value is None):
                if optional:
                    values[name] = values[name[4:]]
                    continue
                msg = 'required field "%s" missing from %s' % (name, owner)
                raise TypeError(msg)
            values[name] = self.int_value(value=value)
        return values

    def int_value(self, value: object) -> int:
        """
            An int field's value.

            :param value: The value.

            :returns: It.
            :raises: ValueError
        """
        if not isinstance(value, int):
            msg = "invalid integer value: %r" % (value,)
            raise ValueError(msg)
        return value

    def fields(self, obj: object, cls: type) -> object:
        """
            Copies the fields of a node of class cls.

            :param obj: The node.
            :param cls: Its node class.

            :returns: The copy.
            :raises: TypeError, ValueError
        """
        node = cls.__new__(cls)
        kinds = cls._kinds
        for field in cls._fields:
            kind, type_name = kinds[field]
            value = getattr(obj, field, _MISSING)
            if value is _MISSING:
                if kind == "list":
                    setattr(node, field, [])
                    continue
                if kind == "opt":
                    setattr(node, field, None)
                    continue
                if type_name == "expr_context":
                    setattr(node, field, _singleton(cls=_CLASSES["Load"]))
                    continue
                msg = 'required field "%s" missing from %s' % (field, cls.__name__)
                raise TypeError(msg)
            if kind == "list":
                if not isinstance(value, list):
                    msg = '%s field "%s" must be a list, not a %.200s' % (cls.__name__, field, type(value).__name__)
                    raise TypeError(msg)
                items = []
                for item in value:
                    converted = self.value(value=item, type_name=type_name, field=field)
                    items.append(converted)
                setattr(node, field, items)
                continue
            if value is None and kind == "opt":
                setattr(node, field, None)
                continue
            converted = self.value(value=value, type_name=type_name, field=field)
            if converted is None and kind == "one" and type_name != "object":
                msg = "field '%s' is required for %s" % (field, cls.__name__)
                raise ValueError(msg)
            setattr(node, field, converted)
        return node

    def value(self, value: object, type_name: str, field: str) -> object:
        """
            Converts one field value of the ASDL type type_name.

            :param value: The value.
            :param type_name: Its type: a node type, str, int or object.
            :param field: The field's name (str fields are identifiers or
                strings).

            :returns: The converted value.
            :raises: TypeError, ValueError
        """
        if type_name in _SUMS:
            result = self.sum_node(obj=value, sum_name=type_name)
            return result
        if type_name in _CLASSES:
            result = self.product_node(obj=value, cls=_CLASSES[type_name])
            return result
        if type_name == "int":
            result = self.int_value(value=value)
            return result
        if type_name == "str":
            if value is not None and type(value) is not str:
                what = "string" if field in _STRING_FIELDS else "identifier"
                msg = "AST %s must be of type str" % (what,)
                raise TypeError(msg)
            return value
        return value

    def fold(self, node: object) -> object:
        """
            The folding of an optimized AST (PyCF_OPTIMIZED_AST), as
            Python/ast_preprocess.c does it: __debug__, the negative and
            complex numbers of match patterns, '...' % (a, b) as an f-string
            and, at level 2, the docstrings.

            :param node: A converted node.

            :returns: The node, or the constant it folds to.
        """
        if self.optimize < 0:
            return node
        name = type(node).__name__
        if name == "Name" and node.id == "__debug__" and type(node.ctx).__name__ == "Load":
            folded = _CLASSES["Constant"](value=(self.optimize == 0), kind=None)
            _copy_location(target=folded, source=node)
            return folded
        if name == "MatchValue":
            node.value = _fold_number(node=node.value)
        if name == "MatchMapping":
            node.keys = [_fold_number(node=key) for key in node.keys]
        if name == "BinOp":
            result = _optimize_format(node=node)
            return result
        if self.optimize >= 2 and name in ("Module", "FunctionDef", "AsyncFunctionDef", "ClassDef"):
            node.body = _without_docstring(body=node.body)
        return node


def _docstring_expr(stmt: object) -> bool:
    """
        Whether a statement is a docstring: an Expr of a str Constant
        (_PyAST_GetDocString).

        :param stmt: The statement.

        :returns: True for a docstring.
    """
    if type(stmt).__name__ != "Expr":
        return False
    value = stmt.value
    result = type(value).__name__ == "Constant" and type(value.value) is str
    return result


def _without_docstring(body: list) -> list:
    """
        astfold_body at optimization level 2: the body without its
        docstring, a Pass placed like it when nothing else is left, and a
        string that would become the docstring wrapped in a JoinedStr.

        :param body: The statements of a module, class or function.

        :returns: The new statements.
    """
    if len(body) == 0 or _docstring_expr(stmt=body[0]) is False:
        return body
    doc = body[0]
    rest = list(body[1:])
    if len(rest) == 0:
        stand_in = _CLASSES["Pass"]()
        stand_in.lineno = doc.lineno
        stand_in.col_offset = doc.col_offset
        stand_in.end_lineno = doc.lineno
        stand_in.end_col_offset = doc.col_offset + 4
        rest.append(stand_in)
        return rest
    if _docstring_expr(stmt=rest[0]) is True:
        first = rest[0]
        joined = _CLASSES["JoinedStr"](values=[first.value])
        _copy_location(target=joined, source=first)
        first.value = joined
    return rest


def _unplaced_constant(value: str) -> object:
    """
        A str Constant made by the optimizer, whose positions are -1.

        :param value: The string.

        :returns: The Constant.
    """
    node = _CLASSES["Constant"](value=value, kind=None)
    for name in ("lineno", "col_offset", "end_lineno", "end_col_offset"):
        setattr(node, name, -1)
    return node


def _format_literal(fmt: str, pos: int, values: list) -> int:
    """
        parse_literal of optimize_format: the text of a %-format from pos to
        the next conversion, with %% as %, appended to values when there is
        some.

        :param fmt: The format.
        :param pos: Where to start.
        :param values: The JoinedStr values made so far.

        :returns: The index of the next conversion's %, or the length.
    """
    parts = []
    index = pos
    while index < len(fmt):
        if fmt[index] != "%":
            parts.append(fmt[index])
            index += 1
        elif index + 1 < len(fmt) and fmt[index + 1] == "%":
            parts.append("%")
            index += 2
        else:
            break
    if index > pos:
        values.append(_unplaced_constant(value="".join(parts)))
    return index


def _format_number(fmt: str, pos: int) -> tuple:
    """
        The digits of a conversion's width or precision, at most two
        (MAXDIGITS is 3 and counts the character after them).

        :param fmt: The format.
        :param pos: The index of the first digit.

        :returns: (the number or -1 when there are no digits, the index
            after it), or None when there are too many digits or the format
            ends.
    """
    number = -1
    index = pos
    digits = 0
    while index < len(fmt) and fmt[index].isdigit() and fmt[index].isascii():
        number = (0 if number < 0 else number * 10) + int(fmt[index])
        index += 1
        digits += 1
        if digits >= 3 or index >= len(fmt):
            return None
    result = (number, index)
    return result


def _format_conversion(fmt: str, pos: int) -> tuple:
    """
        simple_format_arg_parse and parse_format of optimize_format: one
        conversion after its %, with its flags, width and precision.

        :param fmt: The format.
        :param pos: The index after the %.

        :returns: (the conversion character's code, the format spec, the
            index after the conversion), or None when it is not a %s, %r or
            %a that an f-string can express.
    """
    index = pos
    left_justify = False
    while index < len(fmt) and fmt[index] in "-+ #0":
        if fmt[index] == "-":
            left_justify = True
        index += 1
    if index >= len(fmt):
        return None
    parsed = _format_number(fmt=fmt, pos=index)
    if parsed is None:
        return None
    width, index = parsed
    precision = -1
    if fmt[index] == ".":
        index += 1
        if index >= len(fmt):
            return None
        parsed = _format_number(fmt=fmt, pos=index)
        if parsed is None:
            return None
        precision, index = parsed
        precision = max(precision, 0)
    kind = fmt[index]
    if kind not in "sra":
        return None
    spec = ""
    if left_justify is False and width > 0:
        spec = ">"
    if width >= 0:
        spec = spec + str(width)
    if precision >= 0:
        spec = spec + "." + str(precision)
    result = (ord(kind), spec, index + 1)
    return result


def _optimize_format(node: object) -> object:
    """
        optimize_format of Python/ast_preprocess.c: '...' % (a, b) whose
        conversions are all %s, %r or %a (with flags, a width and a
        precision) as the equivalent f-string.

        :param node: A BinOp.

        :returns: The JoinedStr, or node unchanged.
    """
    left = node.left
    right = node.right
    if type(node.op).__name__ != "Mod" or type(left).__name__ != "Constant" or type(right).__name__ != "Tuple":
        return node
    fmt = left.value
    if not isinstance(fmt, str):
        return node
    for elt in right.elts:
        if type(elt).__name__ == "Starred":
            return node
    values = []
    pos = 0
    for arg in right.elts:
        pos = _format_literal(fmt=fmt, pos=pos, values=values)
        if pos >= len(fmt):
            return node
        parsed = _format_conversion(fmt=fmt, pos=pos + 1)
        if parsed is None:
            return node
        conversion, spec, pos = parsed
        format_spec = None if spec == "" else _unplaced_constant(value=spec)
        field = _CLASSES["FormattedValue"](value=arg, conversion=conversion, format_spec=format_spec)
        _copy_location(target=field, source=arg)
        values.append(field)
    pos = _format_literal(fmt=fmt, pos=pos, values=values)
    if pos < len(fmt):
        return node
    result = _CLASSES["JoinedStr"](values=values)
    _copy_location(target=result, source=node)
    return result


def _copy_location(target: object, source: object) -> None:
    """
        Gives target the four positions of source.

        :param target: The node to change.
        :param source: The node whose positions it takes.
    """
    for name in ("lineno", "col_offset", "end_lineno", "end_col_offset"):
        setattr(target, name, getattr(source, name))
    return


def _fold_number(node: object) -> object:
    """
        A negative or complex number of a match pattern (-1, 1+2j) folded
        to one constant, as CPython's optimized AST has it.

        :param node: The pattern's value.

        :returns: The constant, or node when it is not such a number.
    """
    name = type(node).__name__
    numbers = (int, float, complex)
    if name == "UnaryOp" and type(node.op).__name__ in ("USub", "UAdd") and type(node.operand).__name__ == "Constant":
        value = node.operand.value
        if isinstance(value, numbers) and not isinstance(value, bool):
            if type(node.op).__name__ == "USub":
                value = -value
            folded = _CLASSES["Constant"](value=value, kind=None)
            _copy_location(target=folded, source=node)
            return folded
    if name == "BinOp" and type(node.op).__name__ in ("Add", "Sub"):
        left = _fold_number(node=node.left)
        right = node.right
        if type(left).__name__ == "Constant" and type(right).__name__ == "Constant":
            if isinstance(right.value, complex):
                value = left.value + right.value if type(node.op).__name__ == "Add" else left.value - right.value
                folded = _CLASSES["Constant"](value=value, kind=None)
                _copy_location(target=folded, source=node)
                return folded
    return node


def _literal_number(node: object, real: bool, imaginary: bool) -> bool:
    """
        Python/ast.c ensure_literal_number: a Constant holding exactly an
        int or float (when real) or a complex (when imaginary).

        :param node: A Constant node.
        :param real: Whether int and float values are allowed.
        :param imaginary: Whether complex values are allowed.

        :returns: Whether the constant is such a number.
    """
    kind = type(node.value)
    result = (real is True and kind in (int, float)) or (imaginary is True and kind is complex)
    return result


def _signed_number(node: object, real: bool, imaginary: bool) -> bool:
    """
        Python/ast.c ensure_literal_negative, with 3.15's unary plus: -n or
        +n of a literal number.

        :param node: A UnaryOp node.
        :param real: Whether int and float operands are allowed.
        :param imaginary: Whether complex operands are allowed.

        :returns: Whether the node is such a signed number.
    """
    if type(node.op).__name__ not in ("USub", "UAdd"):
        return False
    if type(node.operand).__name__ != "Constant":
        return False
    result = _literal_number(node=node.operand, real=real, imaginary=imaginary)
    return result


def _complex_literal(node: object) -> bool:
    """
        Python/ast.c ensure_literal_complex: a (signed) real number plus or
        minus an imaginary one.

        :param node: A BinOp node.

        :returns: Whether the node is such a complex literal.
    """
    if type(node.op).__name__ not in ("Add", "Sub"):
        return False
    left = node.left
    left_name = type(left).__name__
    if left_name == "Constant":
        if _literal_number(node=left, real=True, imaginary=False) is False:
            return False
    elif left_name == "UnaryOp":
        if _signed_number(node=left, real=True, imaginary=False) is False:
            return False
    else:
        return False
    right = node.right
    if type(right).__name__ != "Constant":
        return False
    result = _literal_number(node=right, real=False, imaginary=True)
    return result


class _Validator:
    """
        The checks of Python/ast.c (_PyAST_Validate), with its messages.
    """

    def positions(self, node: object) -> None:
        """
            VALIDATE_POSITIONS: a node's range must not run backwards.

            :param node: The node.
            :raises: ValueError
        """
        lineno = node.lineno
        end_lineno = node.end_lineno
        col = node.col_offset
        end_col = node.end_col_offset
        if lineno > end_lineno:
            msg = "AST node line range (%d, %d) is not valid" % (lineno, end_lineno)
            raise ValueError(msg)
        if (lineno < 0 and end_lineno != lineno) or (col < 0 and col != end_col):
            msg = "AST node column range (%d, %d) for line range (%d, %d) is not valid" % (col, end_col, lineno,
                                                                                         end_lineno)
            raise ValueError(msg)
        if lineno == end_lineno and col > end_col:
            msg = "line %d, column %d-%d is not a valid range" % (lineno, col, end_col)
            raise ValueError(msg)
        return

    def mod(self, node: object) -> None:
        """
            :param node: The Module, Interactive, Expression or FunctionType.
        """
        name = type(node).__name__
        if name == "Expression":
            self.expr(node=node.body, ctx="Load")
        elif name == "FunctionType":
            self.exprs(nodes=node.argtypes, ctx="Load", null_ok=False)
            self.expr(node=node.returns, ctx="Load")
        else:
            self.stmts(nodes=node.body)
        return

    def nonempty(self, seq: list, what: str, owner: str) -> None:
        """
            :param seq: The list.
            :param what: Its field.
            :param owner: Its node's kind.
            :raises: ValueError
        """
        if len(seq) == 0:
            msg = "empty %s on %s" % (what, owner)
            raise ValueError(msg)
        return

    def body(self, nodes: list, owner: str) -> None:
        """
            :param nodes: A body, which must not be empty.
            :param owner: Its node's kind.
        """
        self.nonempty(seq=nodes, what="body", owner=owner)
        self.stmts(nodes=nodes)
        return

    def stmts(self, nodes: list) -> None:
        """
            :param nodes: Statements.
            :raises: ValueError
        """
        for node in nodes:
            if node is None:
                msg = "None disallowed in statement list"
                raise ValueError(msg)
            self.stmt(node=node)
        return

    def exprs(self, nodes: list, ctx: str, null_ok: bool) -> None:
        """
            :param nodes: Expressions.
            :param ctx: The context they must have.
            :param null_ok: Whether None may stand in the list.
            :raises: ValueError
        """
        for node in nodes:
            if node is None:
                if null_ok is False:
                    msg = "None disallowed in expression list"
                    raise ValueError(msg)
                continue
            self.expr(node=node, ctx=ctx)
        return

    def opt(self, node: object, ctx: str) -> None:
        """
            :param node: An optional expression.
            :param ctx: Its context.
        """
        if node is not None:
            self.expr(node=node, ctx=ctx)
        return

    def stmt(self, node: object) -> None:
        """
            :param node: A statement.
            :raises: ValueError, TypeError
        """
        self.positions(node=node)
        name = type(node).__name__
        if name in ("FunctionDef", "AsyncFunctionDef"):
            self.name(name=node.name)
            self.body(nodes=node.body, owner=name)
            self.type_params(nodes=node.type_params)
            self.arguments(node=node.args)
            self.exprs(nodes=node.decorator_list, ctx="Load", null_ok=False)
            self.opt(node=node.returns, ctx="Load")
        elif name == "ClassDef":
            self.name(name=node.name)
            self.body(nodes=node.body, owner=name)
            self.type_params(nodes=node.type_params)
            self.exprs(nodes=node.bases, ctx="Load", null_ok=False)
            self.keywords(nodes=node.keywords)
            self.exprs(nodes=node.decorator_list, ctx="Load", null_ok=False)
        elif name == "Return":
            self.opt(node=node.value, ctx="Load")
        elif name == "Delete":
            self.nonempty(seq=node.targets, what="targets", owner="Delete")
            self.exprs(nodes=node.targets, ctx="Del", null_ok=False)
        elif name == "Assign":
            self.nonempty(seq=node.targets, what="targets", owner="Assign")
            self.exprs(nodes=node.targets, ctx="Store", null_ok=False)
            self.expr(node=node.value, ctx="Load")
        elif name == "AugAssign":
            self.expr(node=node.target, ctx="Store")
            self.expr(node=node.value, ctx="Load")
        elif name == "AnnAssign":
            if node.simple != 0 and type(node.target).__name__ != "Name":
                msg = "AnnAssign with simple non-Name target"
                raise TypeError(msg)
            self.expr(node=node.target, ctx="Store")
            self.opt(node=node.value, ctx="Load")
            self.expr(node=node.annotation, ctx="Load")
        elif name == "TypeAlias":
            if type(node.name).__name__ != "Name":
                msg = "TypeAlias with non-Name name"
                raise TypeError(msg)
            self.expr(node=node.name, ctx="Store")
            self.type_params(nodes=node.type_params)
            self.expr(node=node.value, ctx="Load")
        elif name in ("For", "AsyncFor"):
            self.expr(node=node.target, ctx="Store")
            self.expr(node=node.iter, ctx="Load")
            self.body(nodes=node.body, owner=name)
            self.stmts(nodes=node.orelse)
        elif name in ("While", "If"):
            self.expr(node=node.test, ctx="Load")
            self.body(nodes=node.body, owner=name)
            self.stmts(nodes=node.orelse)
        elif name in ("With", "AsyncWith"):
            self.nonempty(seq=node.items, what="items", owner=name)
            for item in node.items:
                self.expr(node=item.context_expr, ctx="Load")
                self.opt(node=item.optional_vars, ctx="Store")
            self.body(nodes=node.body, owner=name)
        elif name == "Match":
            self.expr(node=node.subject, ctx="Load")
            self.nonempty(seq=node.cases, what="cases", owner="Match")
            for case in node.cases:
                self.pattern(node=case.pattern, star_ok=False)
                self.opt(node=case.guard, ctx="Load")
                self.body(nodes=case.body, owner="match_case")
        elif name == "Raise":
            if node.exc is not None:
                self.expr(node=node.exc, ctx="Load")
                self.opt(node=node.cause, ctx="Load")
            elif node.cause is not None:
                msg = "Raise with cause but no exception"
                raise ValueError(msg)
        elif name in ("Try", "TryStar"):
            self.try_stmt(node=node, name=name)
        elif name == "Assert":
            self.expr(node=node.test, ctx="Load")
            self.opt(node=node.msg, ctx="Load")
        elif name in ("Import", "Global", "Nonlocal"):
            self.nonempty(seq=node.names, what="names", owner=name)
            if name == "Import":
                self.aliases(nodes=node.names)
        elif name == "ImportFrom":
            if node.level is not None and node.level < 0:
                msg = "Negative ImportFrom level"
                raise ValueError(msg)
            self.nonempty(seq=node.names, what="names", owner=name)
            self.aliases(nodes=node.names)
        elif name == "Expr":
            self.expr(node=node.value, ctx="Load")
        return

    def try_stmt(self, node: object, name: str) -> None:
        """
            :param node: A Try or TryStar.
            :param name: Its kind.
            :raises: ValueError
        """
        self.body(nodes=node.body, owner=name)
        if len(node.handlers) == 0 and len(node.finalbody) == 0:
            msg = "%s has neither except handlers nor finalbody" % (name,)
            raise ValueError(msg)
        if len(node.handlers) == 0 and len(node.orelse) > 0:
            msg = "%s has orelse but no except handlers" % (name,)
            raise ValueError(msg)
        for handler in node.handlers:
            self.positions(node=handler)
            self.opt(node=handler.type, ctx="Load")
            if handler.name is not None:
                self.name(name=handler.name)
            self.body(nodes=handler.body, owner="ExceptHandler")
        self.stmts(nodes=node.finalbody)
        self.stmts(nodes=node.orelse)
        return

    def keywords(self, nodes: list) -> None:
        """
            :param nodes: Keyword arguments.
        """
        for keyword in nodes:
            self.expr(node=keyword.value, ctx="Load")
        return

    def args(self, nodes: list) -> None:
        """
            :param nodes: Parameters (arg nodes).
        """
        for node in nodes:
            self.positions(node=node)
            self.opt(node=node.annotation, ctx="Load")
        return

    def arguments(self, node: object) -> None:
        """
            :param node: An arguments node.
            :raises: ValueError
        """
        self.args(nodes=node.posonlyargs)
        self.args(nodes=node.args)
        if node.vararg is not None:
            self.opt(node=node.vararg.annotation, ctx="Load")
        self.args(nodes=node.kwonlyargs)
        if node.kwarg is not None:
            self.opt(node=node.kwarg.annotation, ctx="Load")
        if len(node.defaults) > len(node.posonlyargs) + len(node.args):
            msg = "more positional defaults than args on arguments"
            raise ValueError(msg)
        if len(node.kw_defaults) != len(node.kwonlyargs):
            msg = "length of kwonlyargs is not the same as kw_defaults on arguments"
            raise ValueError(msg)
        self.exprs(nodes=node.defaults, ctx="Load", null_ok=False)
        self.exprs(nodes=node.kw_defaults, ctx="Load", null_ok=True)
        return

    def type_params(self, nodes: list) -> None:
        """
            :param nodes: Type parameters.
        """
        for node in nodes:
            self.positions(node=node)
            self.name(name=node.name)
            if type(node).__name__ == "TypeVar":
                self.opt(node=node.bound, ctx="Load")
            self.opt(node=node.default_value, ctx="Load")
        return

    def aliases(self, nodes: list) -> None:
        """
            The names an import binds cannot be None, True or False.

            :param nodes: The import's alias nodes.
            :raises: ValueError
        """
        for alias in nodes:
            self.name(name=alias.name)
            if alias.asname is not None:
                self.name(name=alias.asname)
        return

    def name(self, name: object) -> None:
        """
            validate_name: an identifier cannot be None, True or False.

            :param name: The identifier.
            :raises: ValueError
        """
        if name in ("None", "True", "False"):
            msg = "identifier field can't represent '%s' constant" % (name,)
            raise ValueError(msg)
        return

    def expr(self, node: object, ctx: str) -> None:
        """
            :param node: An expression.
            :param ctx: The context it must have.
            :raises: ValueError, TypeError
        """
        self.positions(node=node)
        name = type(node).__name__
        if name in ("Attribute", "Subscript", "Starred", "Name", "List", "Tuple"):
            if name == "Name":
                self.name(name=node.id)
            actual = type(node.ctx).__name__
            if actual != ctx:
                msg = "expression must have %s context but has %s instead" % (ctx, actual)
                raise ValueError(msg)
        elif ctx != "Load":
            msg = "expression which can't be assigned to in %s context" % (ctx,)
            raise ValueError(msg)
        if name == "BoolOp":
            if len(node.values) < 2:
                msg = "BoolOp with less than 2 values"
                raise ValueError(msg)
            self.exprs(nodes=node.values, ctx="Load", null_ok=False)
        elif name == "BinOp":
            self.expr(node=node.left, ctx="Load")
            self.expr(node=node.right, ctx="Load")
        elif name == "UnaryOp":
            self.expr(node=node.operand, ctx="Load")
        elif name == "Lambda":
            self.arguments(node=node.args)
            self.expr(node=node.body, ctx="Load")
        elif name == "IfExp":
            self.expr(node=node.test, ctx="Load")
            self.expr(node=node.body, ctx="Load")
            self.expr(node=node.orelse, ctx="Load")
        elif name == "Dict":
            if len(node.keys) != len(node.values):
                msg = "Dict doesn't have the same number of keys as values"
                raise ValueError(msg)
            self.exprs(nodes=node.keys, ctx="Load", null_ok=True)
            self.exprs(nodes=node.values, ctx="Load", null_ok=False)
        elif name in ("Set", "JoinedStr", "TemplateStr"):
            items = node.elts if name == "Set" else node.values
            self.exprs(nodes=items, ctx="Load", null_ok=False)
        elif name in ("ListComp", "SetComp", "GeneratorExp"):
            self.comprehension(nodes=node.generators)
            self.expr(node=node.elt, ctx="Load")
        elif name == "DictComp":
            self.comprehension(nodes=node.generators)
            self.expr(node=node.key, ctx="Load")
            self.opt(node=node.value, ctx="Load")
        elif name in ("Yield", "YieldFrom", "Await"):
            self.opt(node=node.value, ctx="Load")
        elif name == "Compare":
            if len(node.comparators) == 0:
                msg = "Compare with no comparators"
                raise ValueError(msg)
            if len(node.comparators) != len(node.ops):
                msg = "Compare has a different number of comparators and operands"
                raise ValueError(msg)
            self.exprs(nodes=node.comparators, ctx="Load", null_ok=False)
            self.expr(node=node.left, ctx="Load")
        elif name == "Call":
            self.expr(node=node.func, ctx="Load")
            self.exprs(nodes=node.args, ctx="Load", null_ok=False)
            self.keywords(nodes=node.keywords)
        elif name == "Constant":
            bad = _invalid_constant(value=node.value)
            if bad is not None:
                msg = "got an invalid type in Constant: %s" % (type(bad).__name__,)
                raise TypeError(msg)
        elif name in ("FormattedValue", "Interpolation"):
            self.expr(node=node.value, ctx="Load")
            self.opt(node=node.format_spec, ctx="Load")
        elif name == "Attribute":
            self.expr(node=node.value, ctx="Load")
        elif name == "Subscript":
            self.expr(node=node.slice, ctx="Load")
            self.expr(node=node.value, ctx="Load")
        elif name == "Starred":
            self.expr(node=node.value, ctx=ctx)
        elif name == "Slice":
            self.opt(node=node.lower, ctx="Load")
            self.opt(node=node.upper, ctx="Load")
            self.opt(node=node.step, ctx="Load")
        elif name in ("List", "Tuple"):
            self.exprs(nodes=node.elts, ctx=ctx, null_ok=False)
        elif name == "NamedExpr":
            if type(node.target).__name__ != "Name":
                msg = "NamedExpr target must be a Name"
                raise TypeError(msg)
            self.expr(node=node.value, ctx="Load")
        return

    def comprehension(self, nodes: list) -> None:
        """
            :param nodes: The generators of a comprehension.
            :raises: ValueError
        """
        if len(nodes) == 0:
            msg = "comprehension with no generators"
            raise ValueError(msg)
        for comp in nodes:
            self.expr(node=comp.target, ctx="Store")
            self.expr(node=comp.iter, ctx="Load")
            self.exprs(nodes=comp.ifs, ctx="Load", null_ok=False)
        return

    def capture(self, name: str) -> None:
        """
            :param name: A name a pattern binds.
            :raises: ValueError
        """
        if name == "_":
            msg = "can't capture name '_' in patterns"
            raise ValueError(msg)
        self.name(name=name)
        return

    def match_value(self, node: object) -> None:
        """
            The value of a value pattern or a mapping key.

            :param node: The expression.
            :raises: ValueError
        """
        self.expr(node=node, ctx="Load")
        name = type(node).__name__
        if name == "Constant":
            if type(node.value) in (int, float, bytes, complex, str):
                return
            msg = "unexpected constant inside of a literal pattern"
            raise ValueError(msg)
        if name in ("Attribute", "JoinedStr"):
            return
        if name == "UnaryOp" and _signed_number(node=node, real=True, imaginary=True) is True:
            return
        if name == "BinOp" and _complex_literal(node=node) is True:
            return
        msg = "patterns may only match literals and attribute lookups"
        raise ValueError(msg)

    def patterns(self, nodes: list, star_ok: bool) -> None:
        """
            :param nodes: Patterns.
            :param star_ok: Whether a MatchStar may be among them.
        """
        for node in nodes:
            self.pattern(node=node, star_ok=star_ok)
        return

    def pattern(self, node: object, star_ok: bool) -> None:
        """
            :param node: A pattern.
            :param star_ok: Whether it may be a MatchStar.
            :raises: ValueError
        """
        self.positions(node=node)
        name = type(node).__name__
        if name == "MatchValue":
            self.match_value(node=node.value)
        elif name == "MatchSingleton":
            if node.value is not None and not isinstance(node.value, bool):
                msg = "MatchSingleton can only contain True, False and None"
                raise ValueError(msg)
        elif name == "MatchSequence":
            self.patterns(nodes=node.patterns, star_ok=True)
        elif name == "MatchMapping":
            if len(node.keys) != len(node.patterns):
                msg = "MatchMapping doesn't have the same number of keys as patterns"
                raise ValueError(msg)
            if node.rest is not None:
                self.capture(name=node.rest)
            for key in node.keys:
                if type(key).__name__ == "Constant" and (key.value is None or isinstance(key.value, bool)):
                    continue
                self.match_value(node=key)
            self.patterns(nodes=node.patterns, star_ok=False)
        elif name == "MatchClass":
            self.match_class(node=node)
        elif name == "MatchStar":
            if star_ok is False:
                msg = "can't use MatchStar here"
                raise ValueError(msg)
            if node.name is not None:
                self.capture(name=node.name)
        elif name == "MatchAs":
            if node.name is not None:
                self.capture(name=node.name)
            if node.pattern is not None:
                if node.name is None:
                    msg = "MatchAs must specify a target name if a pattern is given"
                    raise ValueError(msg)
                self.pattern(node=node.pattern, star_ok=False)
        elif name == "MatchOr":
            if len(node.patterns) < 2:
                msg = "MatchOr requires at least 2 patterns"
                raise ValueError(msg)
            self.patterns(nodes=node.patterns, star_ok=False)
        return

    def match_class(self, node: object) -> None:
        """
            :param node: A MatchClass.
            :raises: ValueError
        """
        if len(node.kwd_attrs) != len(node.kwd_patterns):
            msg = "MatchClass doesn't have the same number of keyword attributes as patterns"
            raise ValueError(msg)
        self.expr(node=node.cls, ctx="Load")
        cls = node.cls
        while type(cls).__name__ == "Attribute":
            cls = cls.value
        if type(cls).__name__ != "Name":
            msg = "MatchClass cls field can only contain Name or Attribute nodes."
            raise ValueError(msg)
        for attr in node.kwd_attrs:
            self.name(name=attr)
        self.patterns(nodes=node.patterns, star_ok=False)
        self.patterns(nodes=node.kwd_patterns, star_ok=False)
        return


def _invalid_constant(value: object) -> object:
    """
        The part of a Constant's value that a constant cannot hold (CPython's
        validate_constant), or None.

        :param value: The value.

        :returns: The offending object, or None.
    """
    if value is None or value is Ellipsis:
        return None
    if type(value) in (int, float, complex, bool, str, bytes):
        return None
    if type(value) in (tuple, frozenset):
        for item in value:
            bad = _invalid_constant(value=item)
            if bad is not None:
                return bad
        return None
    return value


def _unparse(node: object) -> str:
    """
        An expression's source, for a replacement field of an f-string or
        t-string.

        :param node: The expression.

        :returns: Its text.
    """
    import ast
    text = ast.unparse(node)
    return text


class _Writer:
    """
        Writes a checked tree out as loup-python's tokens.
    """

    def __init__(self) -> None:
        """
            Starts an empty token stream at line 1.
        """
        self.kinds = []
        self.texts = []
        self.lines = []
        self.line = 1
        return

    def tok(self, kind: int, text: str) -> None:
        """
            :param kind: The token kind (TK_*).
            :param text: Its text.
        """
        self.kinds.append(kind)
        self.texts.append(text)
        self.lines.append(self.line)
        return

    def op(self, text: str) -> None:
        """
            :param text: An operator or delimiter.
        """
        self.tok(kind=_OP, text=text)
        return

    def name(self, text: str) -> None:
        """
            :param text: A name or keyword.
        """
        self.tok(kind=_NAME, text=text)
        return

    def at(self, node: object) -> int:
        """
            Moves to a node's line.

            :param node: The node.

            :returns: The line before, to restore.
        """
        saved = self.line
        lineno = getattr(node, "lineno", None)
        if isinstance(lineno, int) and lineno > 0:
            self.line = lineno
        return saved

    def module(self, tree: object) -> None:
        """
            :param tree: The checked Module, Interactive or Expression.
        """
        if type(tree).__name__ == "Expression":
            self.expr(node=tree.body, wrap=False)
            self.tok(kind=_NEWLINE, text="")
        else:
            for node in tree.body:
                self.stmt(node=node)
        self.tok(kind=_EOF, text="")
        return

    def block(self, body: list) -> None:
        """
            ':' and an indented block.

            :param body: Its statements.
        """
        self.op(text=":")
        self.tok(kind=_NEWLINE, text="")
        self.tok(kind=_INDENT, text="")
        for node in body:
            self.stmt(node=node)
        self.tok(kind=_DEDENT, text="")
        return

    def else_block(self, keyword: str, body: list) -> None:
        """
            An else or finally clause, when it has statements.

            :param keyword: else or finally.
            :param body: Its statements.
        """
        if len(body) > 0:
            self.name(text=keyword)
            self.block(body=body)
        return

    def commas(self, nodes: list, wrap: bool) -> None:
        """
            Expressions separated by commas.

            :param nodes: The expressions.
            :param wrap: Whether operands need parentheses.
        """
        first = True
        for node in nodes:
            if first is False:
                self.op(text=",")
            first = False
            self.expr(node=node, wrap=wrap)
        return

    def stmt(self, node: object) -> None:
        """
            :param node: A statement.
        """
        saved = self.at(node=node)
        name = type(node).__name__
        method = getattr(self, "s_" + name, None)
        if method is not None:
            method(node)
        if name not in ("FunctionDef", "AsyncFunctionDef", "ClassDef", "If", "While", "For", "AsyncFor", "With",
                        "AsyncWith", "Try", "TryStar", "Match"):
            self.tok(kind=_NEWLINE, text="")
        self.line = saved
        return

    def decorators(self, nodes: list) -> None:
        """
            :param nodes: A def's or class's decorators.
        """
        for node in nodes:
            saved = self.at(node=node)
            self.op(text="@")
            self.expr(node=node, wrap=False)
            self.tok(kind=_NEWLINE, text="")
            self.line = saved
        return

    def s_FunctionDef(self, node: object) -> None:
        """
            Writes out a FunctionDef statement as tokens.

            :param node: The FunctionDef node.
        """
        self.function(node=node, is_async=False)
        return

    def s_AsyncFunctionDef(self, node: object) -> None:
        """
            Writes out a AsyncFunctionDef statement as tokens.

            :param node: The AsyncFunctionDef node.
        """
        self.function(node=node, is_async=True)
        return

    def function(self, node: object, is_async: bool) -> None:
        """
            :param node: A FunctionDef or AsyncFunctionDef.
            :param is_async: Whether it is async.
        """
        line = self.line
        self.decorators(nodes=node.decorator_list)
        self.line = line
        if is_async:
            self.name(text="async")
        self.name(text="def")
        self.name(text=node.name)
        self.type_params(nodes=node.type_params)
        self.op(text="(")
        self.arguments(node=node.args, annotate=True)
        self.op(text=")")
        if node.returns is not None:
            self.op(text="->")
            self.expr(node=node.returns, wrap=True)
        self.block(body=node.body)
        return

    def s_ClassDef(self, node: object) -> None:
        """
            Writes out a ClassDef statement as tokens.

            :param node: The ClassDef node.
        """
        line = self.line
        self.decorators(nodes=node.decorator_list)
        self.line = line
        self.name(text="class")
        self.name(text=node.name)
        self.type_params(nodes=node.type_params)
        if len(node.bases) > 0 or len(node.keywords) > 0:
            self.op(text="(")
            self.call_args(args=node.bases, keywords=node.keywords)
            self.op(text=")")
        self.block(body=node.body)
        return

    def type_params(self, nodes: list) -> None:
        """
            :param nodes: Type parameters, written in [...] when there are
                any.
        """
        if len(nodes) == 0:
            return
        self.op(text="[")
        first = True
        for node in nodes:
            if first is False:
                self.op(text=",")
            first = False
            saved = self.at(node=node)
            kind = type(node).__name__
            if kind == "ParamSpec":
                self.op(text="**")
            elif kind == "TypeVarTuple":
                self.op(text="*")
            self.name(text=node.name)
            if kind == "TypeVar" and node.bound is not None:
                self.op(text=":")
                self.expr(node=node.bound, wrap=True)
            if node.default_value is not None:
                self.op(text="=")
                self.expr(node=node.default_value, wrap=True)
            self.line = saved
        self.op(text="]")
        return

    def arguments(self, node: object, annotate: bool) -> None:
        """
            A parameter list.

            :param node: The arguments node.
            :param annotate: Whether to write annotations (not in a lambda).
        """
        positional = list(node.posonlyargs) + list(node.args)
        first_default = len(positional) - len(node.defaults)
        items = []
        for index, arg in enumerate(positional):
            default = node.defaults[index - first_default] if index >= first_default else None
            items.append(("", arg, default))
            if index == len(node.posonlyargs) - 1:
                items.append(("/", None, None))
        if node.vararg is not None:
            items.append(("*", node.vararg, None))
        elif len(node.kwonlyargs) > 0:
            items.append(("*", None, None))
        for arg, default in zip(node.kwonlyargs, node.kw_defaults):
            items.append(("", arg, default))
        if node.kwarg is not None:
            items.append(("**", node.kwarg, None))
        first = True
        for prefix, arg, default in items:
            if first is False:
                self.op(text=",")
            first = False
            if prefix != "":
                self.op(text=prefix)
            if arg is None:
                continue
            saved = self.at(node=arg)
            self.name(text=arg.arg)
            if annotate and arg.annotation is not None:
                self.op(text=":")
                self.expr(node=arg.annotation, wrap=(type(arg.annotation).__name__ != "Starred"))
            if default is not None:
                self.op(text="=")
                self.expr(node=default, wrap=True)
            self.line = saved
        return

    def s_Return(self, node: object) -> None:
        """
            Writes out a Return statement as tokens.

            :param node: The Return node.
        """
        self.name(text="return")
        if node.value is not None:
            self.expr(node=node.value, wrap=False)
        return

    def s_Delete(self, node: object) -> None:
        """
            Writes out a Delete statement as tokens.

            :param node: The Delete node.
        """
        self.name(text="del")
        self.commas(nodes=node.targets, wrap=False)
        return

    def s_Assign(self, node: object) -> None:
        """
            Writes out a Assign statement as tokens.

            :param node: The Assign node.
        """
        for target in node.targets:
            self.expr(node=target, wrap=False)
            self.op(text="=")
        self.expr(node=node.value, wrap=False)
        return

    def s_TypeAlias(self, node: object) -> None:
        """
            Writes out a TypeAlias statement as tokens.

            :param node: The TypeAlias node.
        """
        self.name(text="type")
        self.name(text=node.name.id)
        self.type_params(nodes=node.type_params)
        self.op(text="=")
        self.expr(node=node.value, wrap=False)
        return

    def single_target(self, node: object, what: str) -> None:
        """
            The target of an augmented or annotated assignment must be a
            name, attribute or subscript (CPython's compiler raises a
            SystemError, naming the node's kind by number).

            :param node: The target.
            :param what: The statement, for the message.
            :raises: SystemError
        """
        cls = type(node)
        if cls.__name__ in ("Name", "Attribute", "Subscript"):
            return
        number = _SUMS["expr"].index(cls) + 1
        msg = "invalid node type (%d) for %s" % (number, what)
        raise SystemError(msg)

    def s_AugAssign(self, node: object) -> None:
        """
            Writes out a AugAssign statement as tokens.

            :param node: The AugAssign node.
        """
        self.single_target(node=node.target, what="augmented assignment")
        self.expr(node=node.target, wrap=False)
        self.op(text=_BINOPS[type(node.op).__name__] + "=")
        self.expr(node=node.value, wrap=False)
        return

    def s_AnnAssign(self, node: object) -> None:
        """
            Writes out a AnnAssign statement as tokens.

            :param node: The AnnAssign node.
        """
        self.single_target(node=node.target, what="annotated assignment")
        # A parenthesized name is not simple: its annotation is not stored.
        paren = node.simple == 0 and type(node.target).__name__ == "Name"
        if paren:
            self.op(text="(")
        self.expr(node=node.target, wrap=False)
        if paren:
            self.op(text=")")
        self.op(text=":")
        self.expr(node=node.annotation, wrap=False)
        if node.value is not None:
            self.op(text="=")
            self.expr(node=node.value, wrap=False)
        return

    def s_For(self, node: object) -> None:
        """
            Writes out a For statement as tokens.

            :param node: The For node.
        """
        self.loop(node=node, is_async=False)
        return

    def s_AsyncFor(self, node: object) -> None:
        """
            Writes out a AsyncFor statement as tokens.

            :param node: The AsyncFor node.
        """
        self.loop(node=node, is_async=True)
        return

    def loop(self, node: object, is_async: bool) -> None:
        """
            :param node: A For or AsyncFor.
            :param is_async: Whether it is async.
        """
        if is_async:
            self.name(text="async")
        self.name(text="for")
        self.expr(node=node.target, wrap=False)
        self.name(text="in")
        self.expr(node=node.iter, wrap=False)
        self.block(body=node.body)
        self.else_block(keyword="else", body=node.orelse)
        return

    def s_While(self, node: object) -> None:
        """
            Writes out a While statement as tokens.

            :param node: The While node.
        """
        self.name(text="while")
        self.expr(node=node.test, wrap=False)
        self.block(body=node.body)
        self.else_block(keyword="else", body=node.orelse)
        return

    def s_If(self, node: object) -> None:
        """
            Writes out a If statement as tokens.

            :param node: The If node.
        """
        self.name(text="if")
        self.expr(node=node.test, wrap=False)
        self.block(body=node.body)
        self.else_block(keyword="else", body=node.orelse)
        return

    def s_With(self, node: object) -> None:
        """
            Writes out a With statement as tokens.

            :param node: The With node.
        """
        self.with_stmt(node=node, is_async=False)
        return

    def s_AsyncWith(self, node: object) -> None:
        """
            Writes out a AsyncWith statement as tokens.

            :param node: The AsyncWith node.
        """
        self.with_stmt(node=node, is_async=True)
        return

    def with_stmt(self, node: object, is_async: bool) -> None:
        """
            :param node: A With or AsyncWith.
            :param is_async: Whether it is async.
        """
        if is_async:
            self.name(text="async")
        self.name(text="with")
        first = True
        for item in node.items:
            if first is False:
                self.op(text=",")
            first = False
            # `with (a, b):` would be two context managers.
            tuple_ctx = type(item.context_expr).__name__ == "Tuple"
            if tuple_ctx:
                self.op(text="(")
            self.expr(node=item.context_expr, wrap=True)
            if tuple_ctx:
                self.op(text=")")
            if item.optional_vars is not None:
                self.name(text="as")
                self.expr(node=item.optional_vars, wrap=False)
        self.block(body=node.body)
        return

    def s_Match(self, node: object) -> None:
        """
            Writes out a Match statement as tokens.

            :param node: The Match node.
        """
        self.name(text="match")
        self.expr(node=node.subject, wrap=False)
        self.op(text=":")
        self.tok(kind=_NEWLINE, text="")
        self.tok(kind=_INDENT, text="")
        for case in node.cases:
            saved = self.at(node=case.pattern)
            self.name(text="case")
            self.pattern(node=case.pattern)
            if case.guard is not None:
                self.name(text="if")
                self.expr(node=case.guard, wrap=False)
            self.block(body=case.body)
            self.line = saved
        self.tok(kind=_DEDENT, text="")
        return

    def s_Raise(self, node: object) -> None:
        """
            Writes out a Raise statement as tokens.

            :param node: The Raise node.
        """
        self.name(text="raise")
        if node.exc is not None:
            self.expr(node=node.exc, wrap=False)
            if node.cause is not None:
                self.name(text="from")
                self.expr(node=node.cause, wrap=False)
        return

    def s_Try(self, node: object) -> None:
        """
            Writes out a Try statement as tokens.

            :param node: The Try node.
        """
        self.try_stmt(node=node, star=False)
        return

    def s_TryStar(self, node: object) -> None:
        """
            Writes out a TryStar statement as tokens.

            :param node: The TryStar node.
        """
        self.try_stmt(node=node, star=True)
        return

    def try_stmt(self, node: object, star: bool) -> None:
        """
            :param node: A Try or TryStar.
            :param star: Whether its handlers are except*.
        """
        self.name(text="try")
        self.block(body=node.body)
        for handler in node.handlers:
            saved = self.at(node=handler)
            self.name(text="except")
            if star:
                self.op(text="*")
            if handler.type is not None:
                self.expr(node=handler.type, wrap=False)
                if handler.name is not None:
                    self.name(text="as")
                    self.name(text=handler.name)
            self.block(body=handler.body)
            self.line = saved
        self.else_block(keyword="else", body=node.orelse)
        self.else_block(keyword="finally", body=node.finalbody)
        return

    def s_Assert(self, node: object) -> None:
        """
            Writes out a Assert statement as tokens.

            :param node: The Assert node.
        """
        self.name(text="assert")
        self.expr(node=node.test, wrap=False)
        if node.msg is not None:
            self.op(text=",")
            self.expr(node=node.msg, wrap=False)
        return

    def dotted(self, text: str) -> None:
        """
            :param text: A dotted module name.
        """
        first = True
        for part in text.split("."):
            if first is False:
                self.op(text=".")
            first = False
            self.name(text=part)
        return

    def aliases(self, nodes: list, dotted: bool) -> None:
        """
            :param nodes: The names of an import.
            :param dotted: Whether they are dotted module names.
        """
        first = True
        for alias in nodes:
            if first is False:
                self.op(text=",")
            first = False
            if alias.name == "*":
                self.op(text="*")
            elif dotted:
                self.dotted(text=alias.name)
            else:
                self.name(text=alias.name)
            if alias.asname is not None:
                self.name(text="as")
                self.name(text=alias.asname)
        return

    def s_Import(self, node: object) -> None:
        """
            Writes out a Import statement as tokens.

            :param node: The Import node.
        """
        if node.is_lazy is not None and node.is_lazy != 0:
            self.name(text="lazy")
        self.name(text="import")
        self.aliases(nodes=node.names, dotted=True)
        return

    def s_ImportFrom(self, node: object) -> None:
        """
            Writes out a ImportFrom statement as tokens.

            :param node: The ImportFrom node.
        """
        if node.is_lazy is not None and node.is_lazy != 0:
            self.name(text="lazy")
        self.name(text="from")
        level = 0 if node.level is None else node.level
        for _ in range(level):
            self.op(text=".")
        if node.module is not None:
            self.dotted(text=node.module)
        self.name(text="import")
        self.aliases(nodes=node.names, dotted=False)
        return

    def s_Global(self, node: object) -> None:
        """
            Writes out a Global statement as tokens.

            :param node: The Global node.
        """
        self.names(keyword="global", names=node.names)
        return

    def s_Nonlocal(self, node: object) -> None:
        """
            Writes out a Nonlocal statement as tokens.

            :param node: The Nonlocal node.
        """
        self.names(keyword="nonlocal", names=node.names)
        return

    def names(self, keyword: str, names: list) -> None:
        """
            :param keyword: global or nonlocal.
            :param names: The names.
        """
        self.name(text=keyword)
        first = True
        for name in names:
            if first is False:
                self.op(text=",")
            first = False
            self.name(text=name)
        return

    def s_Expr(self, node: object) -> None:
        """
            Writes out a Expr statement as tokens.

            :param node: The Expr node.
        """
        self.expr(node=node.value, wrap=False)
        return

    def s_Pass(self, node: object) -> None:
        """
            Writes out a Pass statement as tokens.

            :param node: The Pass node.
        """
        self.name(text="pass")
        return

    def s_Break(self, node: object) -> None:
        """
            Writes out a Break statement as tokens.

            :param node: The Break node.
        """
        self.name(text="break")
        return

    def s_Continue(self, node: object) -> None:
        """
            Writes out a Continue statement as tokens.

            :param node: The Continue node.
        """
        self.name(text="continue")
        return

    # ------------------------------------------------------------ expressions

    def expr(self, node: object, wrap: bool) -> None:
        """
            Writes an expression.

            :param node: The expression.
            :param wrap: Whether it stands as an operand, so needs
                parentheses unless it is an atom.
        """
        saved = self.at(node=node)
        name = type(node).__name__
        paren = wrap and name not in _ATOMS
        if name == "Constant" and wrap:
            value = node.value
            paren = isinstance(value, (int, float, complex)) and not isinstance(value, bool)
        if paren:
            self.op(text="(")
        method = getattr(self, "e_" + name)
        method(node)
        if paren:
            self.op(text=")")
        self.line = saved
        return

    def e_BoolOp(self, node: object) -> None:
        """
            Writes out a BoolOp expression as tokens.

            :param node: The BoolOp node.
        """
        word = "and" if type(node.op).__name__ == "And" else "or"
        first = True
        for value in node.values:
            if first is False:
                self.name(text=word)
            first = False
            self.expr(node=value, wrap=True)
        return

    def e_NamedExpr(self, node: object) -> None:
        """
            Writes out a NamedExpr expression as tokens.

            :param node: The NamedExpr node.
        """
        self.op(text="(")
        self.name(text=node.target.id)
        self.op(text=":=")
        self.expr(node=node.value, wrap=True)
        self.op(text=")")
        return

    def e_BinOp(self, node: object) -> None:
        """
            Writes out a BinOp expression as tokens.

            :param node: The BinOp node.
        """
        self.expr(node=node.left, wrap=True)
        self.op(text=_BINOPS[type(node.op).__name__])
        self.expr(node=node.right, wrap=True)
        return

    def e_UnaryOp(self, node: object) -> None:
        """
            Writes out a UnaryOp expression as tokens.

            :param node: The UnaryOp node.
        """
        kind = type(node.op).__name__
        if kind == "Not":
            self.name(text="not")
        else:
            self.op(text=_UNARYOPS[kind])
        self.expr(node=node.operand, wrap=True)
        return

    def e_Lambda(self, node: object) -> None:
        """
            Writes out a Lambda expression as tokens.

            :param node: The Lambda node.
        """
        self.name(text="lambda")
        self.arguments(node=node.args, annotate=False)
        self.op(text=":")
        self.expr(node=node.body, wrap=True)
        return

    def e_IfExp(self, node: object) -> None:
        """
            Writes out a IfExp expression as tokens.

            :param node: The IfExp node.
        """
        self.expr(node=node.body, wrap=True)
        self.name(text="if")
        self.expr(node=node.test, wrap=True)
        self.name(text="else")
        self.expr(node=node.orelse, wrap=True)
        return

    def e_Dict(self, node: object) -> None:
        """
            Writes out a Dict expression as tokens.

            :param node: The Dict node.
        """
        self.op(text="{")
        first = True
        for key, value in zip(node.keys, node.values):
            if first is False:
                self.op(text=",")
            first = False
            if key is None:
                self.op(text="**")
                self.expr(node=value, wrap=True)
                continue
            self.expr(node=key, wrap=True)
            self.op(text=":")
            self.expr(node=value, wrap=True)
        self.op(text="}")
        return

    def e_Set(self, node: object) -> None:
        """
            Writes out a Set expression as tokens.

            :param node: The Set node.
        """
        self.op(text="{")
        if len(node.elts) == 0:
            # {*()}: the empty set, which has no display.
            self.op(text="*")
            self.op(text="(")
            self.op(text=")")
        self.commas(nodes=node.elts, wrap=False)
        self.op(text="}")
        return

    def generators(self, nodes: list) -> None:
        """
            :param nodes: The for and if clauses of a comprehension.
        """
        for comp in nodes:
            if comp.is_async != 0:
                self.name(text="async")
            self.name(text="for")
            self.expr(node=comp.target, wrap=False)
            self.name(text="in")
            self.expr(node=comp.iter, wrap=True)
            for cond in comp.ifs:
                self.name(text="if")
                self.expr(node=cond, wrap=True)
        return

    def element(self, node: object) -> None:
        """
            The element of a comprehension (a starred one unpacks, PEP 798).

            :param node: The expression.
        """
        self.expr(node=node, wrap=(type(node).__name__ != "Starred"))
        return

    def e_ListComp(self, node: object) -> None:
        """
            Writes out a ListComp expression as tokens.

            :param node: The ListComp node.
        """
        self.op(text="[")
        self.element(node=node.elt)
        self.generators(nodes=node.generators)
        self.op(text="]")
        return

    def e_SetComp(self, node: object) -> None:
        """
            Writes out a SetComp expression as tokens.

            :param node: The SetComp node.
        """
        self.op(text="{")
        self.element(node=node.elt)
        self.generators(nodes=node.generators)
        self.op(text="}")
        return

    def e_GeneratorExp(self, node: object) -> None:
        """
            Writes out a GeneratorExp expression as tokens.

            :param node: The GeneratorExp node.
        """
        self.op(text="(")
        self.element(node=node.elt)
        self.generators(nodes=node.generators)
        self.op(text=")")
        return

    def e_DictComp(self, node: object) -> None:
        """
            Writes out a DictComp expression as tokens.

            :param node: The DictComp node.
        """
        self.op(text="{")
        if node.value is None:
            self.op(text="**")
            self.expr(node=node.key, wrap=True)
        else:
            self.expr(node=node.key, wrap=True)
            self.op(text=":")
            self.expr(node=node.value, wrap=True)
        self.generators(nodes=node.generators)
        self.op(text="}")
        return

    def e_Await(self, node: object) -> None:
        """
            Writes out a Await expression as tokens.

            :param node: The Await node.
        """
        self.name(text="await")
        self.expr(node=node.value, wrap=True)
        return

    def e_Yield(self, node: object) -> None:
        """
            Writes out a Yield expression as tokens.

            :param node: The Yield node.
        """
        self.op(text="(")
        self.name(text="yield")
        if node.value is not None:
            self.expr(node=node.value, wrap=False)
        self.op(text=")")
        return

    def e_YieldFrom(self, node: object) -> None:
        """
            Writes out a YieldFrom expression as tokens.

            :param node: The YieldFrom node.
        """
        self.op(text="(")
        self.name(text="yield")
        self.name(text="from")
        self.expr(node=node.value, wrap=True)
        self.op(text=")")
        return

    def e_Compare(self, node: object) -> None:
        """
            Writes out a Compare expression as tokens.

            :param node: The Compare node.
        """
        self.expr(node=node.left, wrap=True)
        for op, right in zip(node.ops, node.comparators):
            for word in _CMPOPS[type(op).__name__]:
                if word.isalpha():
                    self.name(text=word)
                else:
                    self.op(text=word)
            self.expr(node=right, wrap=True)
        return

    def call_args(self, args: list, keywords: list) -> None:
        """
            The arguments of a call or the bases of a class.

            :param args: The positional arguments.
            :param keywords: The keyword arguments.
        """
        first = True
        for arg in args:
            if first is False:
                self.op(text=",")
            first = False
            self.expr(node=arg, wrap=False)
        for keyword in keywords:
            if first is False:
                self.op(text=",")
            first = False
            saved = self.at(node=keyword)
            if keyword.arg is None:
                self.op(text="**")
            else:
                self.name(text=keyword.arg)
                self.op(text="=")
            self.expr(node=keyword.value, wrap=True)
            self.line = saved
        return

    def e_Call(self, node: object) -> None:
        """
            Writes out a Call expression as tokens.

            :param node: The Call node.
        """
        self.expr(node=node.func, wrap=True)
        self.op(text="(")
        self.call_args(args=node.args, keywords=node.keywords)
        self.op(text=")")
        return

    def e_Constant(self, node: object) -> None:
        """
            Writes out a Constant expression as tokens.

            :param node: The Constant node.
        """
        self.constant(value=node.value)
        return

    def number(self, kind: int, value: float) -> None:
        """
            A float or imaginary literal, with a minus sign when negative;
            infinity is written as 1e309 and NaN as 1e309 - 1e309.

            :param kind: _FLOAT or _IMAG.
            :param value: The value.
        """
        if value != value:
            self.op(text="(")
            self.tok(kind=kind, text="1e309")
            self.op(text="-")
            self.tok(kind=kind, text="1e309")
            self.op(text=")")
            return
        negative = value < 0 or (value == 0 and str(value).startswith("-"))
        if negative:
            self.op(text="-")
            value = -value
        text = "1e309" if value == float("inf") else repr(value)
        self.tok(kind=kind, text=text)
        return

    def constant(self, value: object) -> None:
        """
            :param value: A constant's value.
        """
        if value is None or value is True or value is False:
            self.name(text=repr(value))
        elif value is Ellipsis:
            self.op(text="...")
        elif isinstance(value, int):
            if value < 0:
                self.op(text="-")
            self.tok(kind=_INT, text=str(abs(value)))
        elif isinstance(value, float):
            self.number(kind=_FLOAT, value=value)
        elif isinstance(value, complex):
            self.op(text="(")
            self.number(kind=_FLOAT, value=value.real)
            self.op(text="+")
            self.number(kind=_IMAG, value=value.imag)
            self.op(text=")")
        elif isinstance(value, str):
            self.tok(kind=_STRING, text=value)
        elif isinstance(value, bytes):
            self.tok(kind=_BYTES, text=value.decode("latin-1"))
        elif isinstance(value, tuple):
            self.op(text="(")
            for item in value:
                self.constant(value=item)
                self.op(text=",")
            self.op(text=")")
        elif isinstance(value, frozenset):
            self.name(text="frozenset")
            self.op(text="(")
            self.constant(value=tuple(value))
            self.op(text=")")
        return

    def field(self, node: object) -> str:
        """
            A replacement field of an f-string or t-string.

            :param node: The FormattedValue or Interpolation.

            :returns: Its text, braces included.
            :raises: SystemError
        """
        conversion = node.conversion
        if conversion not in _CONVERSIONS:
            msg = "Unrecognized conversion character %d" % (conversion,)
            raise SystemError(msg)
        text = "{ " + _unparse(node=node.value) + " " + _CONVERSIONS[conversion]
        spec = node.format_spec
        if spec is not None:
            # A JoinedStr from the parser; the optimizer makes a Constant.
            values = spec.values if type(spec).__name__ == "JoinedStr" else [spec]
            text = text + ":" + self.body(values=values)
        text = text + "}"
        return text

    def body(self, values: list) -> str:
        """
            The body of an f-string, t-string or format spec, written raw.

            :param values: Its constants and replacement fields.

            :returns: The text.
        """
        parts = []
        for value in values:
            if type(value).__name__ == "Constant" and isinstance(value.value, str):
                parts.append(value.value.replace("{", "{{").replace("}", "}}"))
            elif type(value).__name__ in ("FormattedValue", "Interpolation"):
                parts.append(self.field(node=value))
            else:
                # Another expression (a format spec can be any): its value.
                parts.append("{ " + _unparse(node=value) + " }")
        text = "".join(parts)
        return text

    def e_JoinedStr(self, node: object) -> None:
        """
            Writes out a JoinedStr expression as tokens.

            :param node: The JoinedStr node.
        """
        self.tok(kind=_RFSTRING, text=self.body(values=node.values))
        return

    def e_TemplateStr(self, node: object) -> None:
        """
            Writes out a TemplateStr expression as tokens.

            :param node: The TemplateStr node.
        """
        self.tok(kind=_RTSTRING, text=self.body(values=node.values))
        return

    def e_FormattedValue(self, node: object) -> None:
        """
            Writes out a FormattedValue expression as tokens.

            :param node: The FormattedValue node.
        """
        self.tok(kind=_RFSTRING, text=self.field(node=node))
        return

    def e_Interpolation(self, node: object) -> None:
        """
            Writes out a Interpolation expression as tokens.

            :param node: The Interpolation node.
        """
        self.tok(kind=_RTSTRING, text=self.field(node=node))
        return

    def e_Attribute(self, node: object) -> None:
        """
            Writes out a Attribute expression as tokens.

            :param node: The Attribute node.
        """
        self.expr(node=node.value, wrap=True)
        self.op(text=".")
        self.name(text=node.attr)
        return

    def e_Subscript(self, node: object) -> None:
        """
            Writes out a Subscript expression as tokens.

            :param node: The Subscript node.
        """
        self.expr(node=node.value, wrap=True)
        self.op(text="[")
        index = node.slice
        if type(index).__name__ == "Tuple" and len(index.elts) > 0:
            # x[a:b, c]: a tuple of slices has no parenthesized form.
            for elt in index.elts:
                self.expr(node=elt, wrap=False)
                self.op(text=",")
        else:
            self.expr(node=index, wrap=False)
        self.op(text="]")
        return

    def e_Starred(self, node: object) -> None:
        """
            Writes out a Starred expression as tokens.

            :param node: The Starred node.
        """
        self.op(text="*")
        self.expr(node=node.value, wrap=True)
        return

    def e_Name(self, node: object) -> None:
        """
            Writes out a Name expression as tokens.

            :param node: The Name node.
        """
        self.name(text=node.id)
        return

    def e_List(self, node: object) -> None:
        """
            Writes out a List expression as tokens.

            :param node: The List node.
        """
        self.op(text="[")
        self.commas(nodes=node.elts, wrap=False)
        self.op(text="]")
        return

    def e_Tuple(self, node: object) -> None:
        """
            Writes out a Tuple expression as tokens.

            :param node: The Tuple node.
        """
        self.op(text="(")
        for elt in node.elts:
            self.expr(node=elt, wrap=False)
            self.op(text=",")
        self.op(text=")")
        return

    def e_Slice(self, node: object) -> None:
        """
            Writes out a Slice expression as tokens.

            :param node: The Slice node.
        """
        if node.lower is not None:
            self.expr(node=node.lower, wrap=True)
        self.op(text=":")
        if node.upper is not None:
            self.expr(node=node.upper, wrap=True)
        if node.step is not None:
            self.op(text=":")
            self.expr(node=node.step, wrap=True)
        return

    # --------------------------------------------------------------- patterns

    def pattern_value(self, node: object) -> None:
        """
            The value of a value pattern or a mapping key: a literal, a
            negative or complex number, or a dotted name.

            :param node: The expression.
        """
        name = type(node).__name__
        if name == "Constant":
            value = node.value
            if isinstance(value, complex):
                if value.real != 0 or str(value.real).startswith("-"):
                    self.number(kind=_FLOAT, value=value.real)
                    self.op(text="+")
                self.number(kind=_IMAG, value=value.imag)
                return
            self.constant(value=value)
        elif name == "UnaryOp":
            sign = "+" if type(node.op).__name__ == "UAdd" else "-"
            self.op(text=sign)
            self.pattern_value(node=node.operand)
        elif name == "BinOp":
            self.pattern_value(node=node.left)
            self.op(text=_BINOPS[type(node.op).__name__])
            self.pattern_value(node=node.right)
        else:
            self.expr(node=node, wrap=False)
        return

    def pattern(self, node: object) -> None:
        """
            :param node: A pattern.
        """
        saved = self.at(node=node)
        name = type(node).__name__
        if name == "MatchValue":
            self.pattern_value(node=node.value)
        elif name == "MatchSingleton":
            self.name(text=repr(node.value))
        elif name == "MatchSequence":
            self.op(text="[")
            self.pattern_list(nodes=node.patterns)
            self.op(text="]")
        elif name == "MatchMapping":
            self.op(text="{")
            first = True
            for key, pattern in zip(node.keys, node.patterns):
                if first is False:
                    self.op(text=",")
                first = False
                self.pattern_value(node=key)
                self.op(text=":")
                self.pattern(node=pattern)
            if node.rest is not None:
                if first is False:
                    self.op(text=",")
                self.op(text="**")
                self.name(text=node.rest)
            self.op(text="}")
        elif name == "MatchClass":
            self.expr(node=node.cls, wrap=False)
            self.op(text="(")
            self.pattern_list(nodes=node.patterns)
            for index, attr in enumerate(node.kwd_attrs):
                if index > 0 or len(node.patterns) > 0:
                    self.op(text=",")
                self.name(text=attr)
                self.op(text="=")
                self.pattern(node=node.kwd_patterns[index])
            self.op(text=")")
        elif name == "MatchStar":
            self.op(text="*")
            self.name(text="_" if node.name is None else node.name)
        elif name == "MatchAs":
            if node.pattern is None:
                self.name(text="_" if node.name is None else node.name)
            else:
                self.op(text="(")
                self.pattern(node=node.pattern)
                self.name(text="as")
                self.name(text=node.name)
                self.op(text=")")
        elif name == "MatchOr":
            self.op(text="(")
            first = True
            for pattern in node.patterns:
                if first is False:
                    self.op(text="|")
                first = False
                self.pattern(node=pattern)
            self.op(text=")")
        self.line = saved
        return

    def pattern_list(self, nodes: list) -> None:
        """
            :param nodes: Patterns separated by commas.
        """
        first = True
        for node in nodes:
            if first is False:
                self.op(text=",")
            first = False
            self.pattern(node=node)
        return


def compile_tree(source: object, filename: object, mode: str, flags: int = 0, dont_inherit: bool = False,
                 optimize: int = -1, *, _feature_version: int = -1, module: object = None) -> object:
    """
        compile() of an ast tree.

        :param source: The tree.
        :param filename: The file name (checked by the interpreter).
        :param mode: exec, eval, single or func_type.
        :param flags: compile()'s flags (PyCF_ONLY_AST, PyCF_OPTIMIZED_AST).
        :param dont_inherit: Ignored: no future flags are inherited.
        :param optimize: The optimization level (-1: the interpreter's).
        :param _feature_version: Ignored.
        :param module: Ignored.

        :returns: The checked copy of the tree (PyCF_ONLY_AST), else
            (kinds, texts, lines): the tokens the interpreter parses.
        :raises: TypeError, ValueError
    """
    if not isinstance(optimize, int) or optimize < -1 or optimize > 2:
        msg = "compile(): invalid optimize value"
        raise ValueError(msg)
    only_ast = (flags & PyCF_ONLY_AST) != 0
    if mode == "func_type" and only_ast is False:
        msg = "compile() mode 'func_type' requires flag PyCF_ONLY_AST"
        raise ValueError(msg)
    if mode not in _MODES:
        if only_ast:
            msg = "compile() mode must be 'exec', 'eval', 'single' or 'func_type'"
        else:
            msg = "compile() mode must be 'exec', 'eval' or 'single'"
        raise ValueError(msg)
    expected = _CLASSES[_MODES[mode]]
    if not isinstance(source, expected):
        msg = "expected %s node, got %.400s" % (expected.__name__, type(source).__name__)
        raise TypeError(msg)
    level = -1
    if (flags & PyCF_OPTIMIZED_AST) == PyCF_OPTIMIZED_AST:
        level = 0 if optimize < 0 else optimize
    converter = _Converter(optimize=level)
    converted = converter.fields(obj=source, cls=expected)
    # The module's own folding (its docstring); its nodes folded as made.
    tree = converter.fold(node=converted)
    validator = _Validator()
    validator.mod(node=tree)
    if only_ast:
        return tree
    writer = _Writer()
    writer.module(tree=tree)
    result = (writer.kinds, writer.texts, writer.lines)
    return result
