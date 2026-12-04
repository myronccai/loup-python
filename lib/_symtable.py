"""
    loup-python's version of CPython's C module _symtable
    (Modules/symtablemodule.c), ported from Python/symtable.c, with the
    __future__ scan of Python/future.c. The module symtable wraps it.

    symtable(source, filename, startstr) parses the source with
    compile(..., PyCF_ONLY_AST), which gives CPython's AST from
    loup-python's parser, and builds its symbol table in symtable.c's two
    passes: the visit records the flags of each name block by block
    (DEF_LOCAL, USE, DEF_PARAM, ...) and creates the blocks of functions,
    classes, lambdas, comprehensions, annotations (PEP 649, with
    __conditional_annotations__ and `from __future__ import annotations`),
    type parameters, type aliases and TypeVar bounds, constraints and
    defaults; the analysis decides the scope of each name (LOCAL,
    GLOBAL_EXPLICIT, GLOBAL_IMPLICIT, FREE, CELL), with the implicit
    __class__, __classdict__ and __conditional_annotations__ cells, and
    inlines list, set and dict comprehensions (PEP 709). Private names are
    mangled, and symtable.c's SyntaxErrors come with its messages and
    positions. symtable() returns the entry of the top block, a
    `symtable entry` object whose read-only members are CPython's.

    Differences: an entry's id is a unique int made from id() of its AST
    node (CPython uses the node's address); a symtable entry's members are
    not descriptors on its type; a wrong number of arguments to symtable()
    gives a Python function's TypeError message, not Argument Clinic's.
"""

import sys

USE = 16
DEF_GLOBAL = 1
DEF_NONLOCAL = 8
DEF_LOCAL = 2
DEF_PARAM = 4
DEF_TYPE_PARAM = 1024
DEF_FREE_CLASS = 64
DEF_IMPORT = 128
DEF_BOUND = 134
DEF_ANNOT = 256
DEF_COMP_ITER = 512
DEF_COMP_CELL = 2048

TYPE_FUNCTION = 0
TYPE_CLASS = 1
TYPE_MODULE = 2
TYPE_ANNOTATION = 3
TYPE_TYPE_ALIAS = 4
TYPE_TYPE_PARAMETERS = 5
TYPE_TYPE_VARIABLE = 6

LOCAL = 1
GLOBAL_EXPLICIT = 2
GLOBAL_IMPLICIT = 3
FREE = 4
CELL = 5

SCOPE_OFF = 12
SCOPE_MASK = 15

# The names dir() shows, as for CPython's module (the helpers below are
# private).
_PUBLIC_NAMES = ("CELL", "DEF_ANNOT", "DEF_BOUND", "DEF_COMP_CELL", "DEF_COMP_ITER", "DEF_FREE_CLASS", "DEF_GLOBAL",
                 "DEF_IMPORT", "DEF_LOCAL", "DEF_NONLOCAL", "DEF_PARAM", "DEF_TYPE_PARAM", "FREE", "GLOBAL_EXPLICIT",
                 "GLOBAL_IMPLICIT", "LOCAL", "SCOPE_MASK", "SCOPE_OFF", "TYPE_ANNOTATION", "TYPE_CLASS",
                 "TYPE_FUNCTION", "TYPE_MODULE", "TYPE_TYPE_ALIAS", "TYPE_TYPE_PARAMETERS", "TYPE_TYPE_VARIABLE",
                 "USE", "symtable")

# _ast.PyCF_ONLY_AST, without importing _ast before it is needed.
_PYCF_ONLY_AST = 0x400
# CO_FUTURE_ANNOTATIONS and CO_FUTURE_BARRY_AS_BDFL (Include/cpython/code.h).
_CO_FUTURE_ANNOTATIONS = 0x1000000
_CO_FUTURE_BARRY_AS_BDFL = 0x400000
# The flag bits below the scope.
_FLAGS_MASK = (1 << SCOPE_OFF) - 1

# _Py_comprehension_ty.
_NO_COMPREHENSION = 0
_LIST_COMPREHENSION = 1
_DICT_COMPREHENSION = 2
_SET_COMPREHENSION = 3
_GENERATOR_EXPRESSION = 4

# The features of future.c that have no flag of their own.
_FUTURE_NO_FLAG = ("nested_scopes", "generators", "division", "absolute_import", "with_statement",
                   "print_function", "unicode_literals", "generator_stop")

_GLOBAL_PARAM = "name '%s' is parameter and global"
_NONLOCAL_PARAM = "name '%s' is parameter and nonlocal"
_GLOBAL_AFTER_ASSIGN = "name '%s' is assigned to before global declaration"
_NONLOCAL_AFTER_ASSIGN = "name '%s' is assigned to before nonlocal declaration"
_GLOBAL_AFTER_USE = "name '%s' is used prior to global declaration"
_NONLOCAL_AFTER_USE = "name '%s' is used prior to nonlocal declaration"
_GLOBAL_ANNOT = "annotated name '%s' can't be global"
_NONLOCAL_ANNOT = "annotated name '%s' can't be nonlocal"
_IMPORT_STAR_WARNING = "import * only allowed at module level"
_NAMED_EXPR_COMP_IN_CLASS = "assignment expression within a comprehension cannot be used in a class body"
_NAMED_EXPR_COMP_IN_TYPEVAR_BOUND = "assignment expression within a comprehension cannot be used in a TypeVar bound"
_NAMED_EXPR_COMP_IN_TYPEALIAS = "assignment expression within a comprehension cannot be used in a type alias"
_NAMED_EXPR_COMP_IN_TYPEPARAM = ("assignment expression within a comprehension cannot be used within the definition "
                                 "of a generic")
_NAMED_EXPR_COMP_CONFLICT = "assignment expression cannot rebind comprehension iteration variable '%s'"
_NAMED_EXPR_COMP_INNER_LOOP_CONFLICT = "comprehension inner loop cannot rebind assignment expression target '%s'"
_NAMED_EXPR_COMP_ITER_EXPR = "assignment expression cannot be used in a comprehension iterable expression"
_DUPLICATE_PARAMETER = "duplicate parameter '%s' in function definition"
_DUPLICATE_TYPE_PARAM = "duplicate type parameter '%s'"
_ASYNC_WITH_OUTSIDE_ASYNC_FUNC = "'async with' outside async function"
_ASYNC_FOR_OUTSIDE_ASYNC_FUNC = "'async for' outside async function"

# The error of a block of each type that may not hold a named expression
# within a comprehension.
_NAMED_EXPR_COMP_ERRORS = {TYPE_CLASS: _NAMED_EXPR_COMP_IN_CLASS,
                           TYPE_TYPE_PARAMETERS: _NAMED_EXPR_COMP_IN_TYPEPARAM,
                           TYPE_TYPE_ALIAS: _NAMED_EXPR_COMP_IN_TYPEALIAS,
                           TYPE_TYPE_VARIABLE: _NAMED_EXPR_COMP_IN_TYPEVAR_BOUND}

# The error of a yield in each kind of comprehension.
_YIELD_IN_COMPREHENSION = {_LIST_COMPREHENSION: "'yield' inside list comprehension",
                           _SET_COMPREHENSION: "'yield' inside set comprehension",
                           _DICT_COMPREHENSION: "'yield' inside dict comprehension",
                           _GENERATOR_EXPRESSION: "'yield' inside generator expression"}

# The implicit names that a class scope never passes on as free.
_CLASS_IMPLICIT_NAMES = ("__class__", "__classdict__", "__conditional_annotations__")

# The expressions whose first operand may nest deeply (a + b + c ...,
# a.b.c ..., f()() ..., x[1][2] ..., - - x): visit_spine walks them in a
# loop.
_SPINE_KINDS = ("BinOp", "Attribute", "Call", "Subscript", "UnaryOp")


# CPython's PySTEntry_Type: the entry of a block as symtable() returns it,
# with symtable.c's ste_memberlist as read-only attributes. The type has no
# docstring, as in CPython.
class _SymtableEntry:
    __slots__ = ("id", "name", "symbols", "varnames", "children", "nested", "type", "lineno")

    def __new__(cls, *args: object, **kwargs: object) -> None:
        """
            Entries come from symtable() only (it makes them with
            object.__new__).

            :param args: Ignored.
            :param kwargs: Ignored.

            :raises: TypeError
        """
        msg = "cannot create 'symtable entry' instances"
        raise TypeError(msg)

    def __setattr__(self, name: str, value: object) -> None:
        """
            Refuses to set an attribute.

            :param name: The attribute.
            :param value: Its value.

            :raises: AttributeError
        """
        _refuse_attribute(name=name)
        return

    def __delattr__(self, name: str) -> None:
        """
            Refuses to delete an attribute.

            :param name: The attribute.

            :raises: AttributeError
        """
        _refuse_attribute(name=name)
        return

    def __repr__(self) -> str:
        """
            ste_repr.

            :returns: <symtable entry NAME(ID), line LINENO>.
        """
        text = "<symtable entry %s(%r), line %d>" % (self.name, self.id, self.lineno)
        return text


_SymtableEntry.__name__ = "symtable entry"
_SymtableEntry.__qualname__ = "symtable entry"
_SymtableEntry.__module__ = "builtins"


def _refuse_attribute(name: str) -> None:
    """
        Raises the AttributeError of setting or deleting an attribute of a
        symtable entry: its members are read-only and it has no __dict__.

        :param name: The attribute.

        :raises: AttributeError
    """
    if name in _SymtableEntry.__slots__:
        msg = "readonly attribute"
    else:
        msg = "'symtable entry' object has no attribute '%s' and no __dict__ for setting new attributes" % name
    raise AttributeError(msg)


def _new_entry(block: object) -> object:
    """
        Makes the symtable entry of a block, and those of its children.

        :param block: The _Block, analyzed.

        :returns: Its _SymtableEntry.
    """
    entry = object.__new__(_SymtableEntry)
    children = []
    for child in block.children:
        child_entry = _new_entry(block=child)
        children.append(child_entry)
    object.__setattr__(entry, "id", block.id)
    object.__setattr__(entry, "name", block.name)
    object.__setattr__(entry, "symbols", block.symbols)
    object.__setattr__(entry, "varnames", block.varnames)
    object.__setattr__(entry, "children", children)
    object.__setattr__(entry, "nested", block.nested)
    object.__setattr__(entry, "type", block.type)
    object.__setattr__(entry, "lineno", block.loc[0])
    return entry


def _is_function_like(block: object) -> bool:
    """
        _PyST_IsFunctionLike: whether a block has function scoping (a
        function, an annotation, a type alias, type parameters or a type
        variable).

        :param block: The _Block.

        :returns: True for the function-like blocks.
    """
    result = block.type != TYPE_CLASS and block.type != TYPE_MODULE
    return result


def _scope_of(flags: int) -> int:
    """
        SYMBOL_TO_SCOPE: the scope stored in a symbol's flags.

        :param flags: The flags.

        :returns: LOCAL, GLOBAL_EXPLICIT, GLOBAL_IMPLICIT, FREE, CELL or 0.
    """
    scope = (flags >> SCOPE_OFF) & SCOPE_MASK
    return scope


def _loc(node: object) -> tuple:
    """
        LOCATION: the position of a node.

        :param node: An AST node with positions.

        :returns: (lineno, col_offset, end_lineno, end_col_offset).
    """
    loc = (node.lineno, node.col_offset, node.end_lineno, node.end_col_offset)
    return loc


def _mangle(private: object, ident: str) -> str:
    """
        _Py_Mangle: __private becomes _classname__private inside a class.

        :param private: The name of the enclosing class, or None.
        :param ident: The name.

        :returns: The mangled name, or the name itself.
    """
    if private is None or not ident.startswith("__"):
        return ident
    if ident.endswith("__") or "." in ident:
        return ident
    stripped = private.lstrip("_")
    if len(stripped) == 0:
        return ident
    mangled = "_" + stripped + ident
    return mangled


def _get_docstring(body: list) -> object:
    """
        _PyAST_GetDocString: the docstring at the head of a body.

        :param body: The statements.

        :returns: The docstring, or None.
    """
    docstring = None
    if len(body) == 0:
        return docstring
    first = body[0]
    if type(first).__name__ != "Expr":
        return docstring
    value = first.value
    if type(value).__name__ == "Constant" and type(value.value) is str:
        docstring = value.value
    return docstring


def _has_kwonlydefaults(kwonlyargs: list, kw_defaults: list) -> bool:
    """
        Whether a keyword-only parameter has a default.

        :param kwonlyargs: The keyword-only parameters.
        :param kw_defaults: Their defaults, None where there is none.

        :returns: True if one of them has a default.
    """
    found = False
    for index in range(len(kwonlyargs)):
        if kw_defaults[index] is not None:
            found = True
            break
    return found


def _program_text(filename: str, lineno: int) -> object:
    """
        PyErr_ProgramTextObject: line lineno of the file named filename,
        for a SyntaxError's text.

        :param filename: The file name.
        :param lineno: The line number, from 1.

        :returns: The line with its newline, or None if the file or the
            line cannot be read.
    """
    text = None
    if lineno <= 0:
        return text
    line = b""
    try:
        with open(filename, "rb") as stream:
            for _ in range(lineno):
                line = stream.readline()
                if len(line) == 0:
                    return text
    except Exception:
        return text
    if lineno == 1 and line.startswith(b"\xef\xbb\xbf"):
        line = line[3:]
    if line.endswith(b"\r\n"):
        line = line[:-2] + b"\n"
    text = line.decode("utf-8", "replace")
    return text


def _syntax_error(msg: str, filename: str, loc: tuple) -> SyntaxError:
    """
        A SyntaxError as PyErr_RangedSyntaxLocationObject completes it: the
        message is its only argument, and the position, the file name and
        the text of the line are set as attributes.

        :param msg: The message.
        :param filename: The file name.
        :param loc: The position (lineno, col_offset, end_lineno,
            end_col_offset).

        :returns: The exception.
    """
    error = SyntaxError(msg)
    error.lineno = loc[0]
    error.offset = loc[1] + 1
    error.end_lineno = loc[2]
    error.end_offset = loc[3] + 1
    error.filename = filename
    text = _program_text(filename=filename, lineno=loc[0])
    if text is not None:
        error.text = text
    return error


def _type_name(obj: object) -> str:
    """
        The fully qualified name of an object's type, as %T formats it.

        :param obj: The object.

        :returns: module.qualname, or the qualname for builtins and
            __main__.
    """
    cls = type(obj)
    module = cls.__module__
    if module == "builtins" or module == "__main__" or type(module) is not str:
        name = cls.__qualname__
    else:
        name = module + "." + cls.__qualname__
    return name


def _fs_decode(filename: object) -> str:
    """
        PyUnicode_FSDecoder: a file name as a str (a bytes name or the
        __fspath__ of a path-like object, decoded with the file system
        encoding).

        :param filename: The file name.

        :returns: The name.
        :raises: TypeError for another type, ValueError for a null
            character
    """
    path = filename
    if not isinstance(path, (str, bytes)):
        fspath = getattr(type(filename), "__fspath__", None)
        if fspath is None:
            msg = "expected str, bytes or os.PathLike object, not %s" % type(filename).__name__
            raise TypeError(msg)
        path = fspath(filename)
        if not isinstance(path, (str, bytes)):
            msg = "expected %s.__fspath__() to return str or bytes, not %s" % (type(filename).__name__,
                                                                               type(path).__name__)
            raise TypeError(msg)
    if isinstance(path, bytes):
        path = path.decode(sys.getfilesystemencoding(), sys.getfilesystemencodeerrors())
    if "\0" in path:
        msg = "embedded null character"
        raise ValueError(msg)
    return path


def _source_as_string(source: object) -> object:
    """
        _Py_SourceAsString: the source as a str or bytes (a bytearray or
        another buffer is copied to bytes).

        :param source: The source.

        :returns: The str or bytes.
        :raises: TypeError for another type, SyntaxError for a null byte
    """
    if isinstance(source, str):
        # The UTF-8 form must exist: a lone surrogate raises
        # UnicodeEncodeError, as PyUnicode_AsUTF8AndSize does.
        source.encode("utf-8")
        text = source
    elif isinstance(source, bytes):
        text = source
    elif isinstance(source, bytearray):
        text = bytes(source)
    else:
        try:
            view = memoryview(source)
            text = view.tobytes()
        except Exception:
            text = None
        if text is None:
            msg = "symtable() arg 1 must be a string or bytes object"
            raise TypeError(msg)
    if isinstance(text, str):
        has_null = "\0" in text
    else:
        has_null = b"\0" in text
    if has_null:
        msg = "source code string cannot contain null bytes"
        raise SyntaxError(msg)
    return text


def _future_features(mod: object, filename: str) -> tuple:
    """
        _PyFuture_FromAST: the future statements at the head of a module.

        :param mod: The tree.
        :param filename: The file name, for errors.

        :returns: (features, location): the CO_FUTURE_* flags, and the
            position of the last future statement or (-1, -1, -1, -1).
        :raises: SyntaxError for an unknown feature
    """
    features = 0
    location = (-1, -1, -1, -1)
    kind = type(mod).__name__
    if kind != "Module" and kind != "Interactive":
        result = (features, location)
        return result
    body = mod.body
    index = 0
    if _get_docstring(body=body) is not None:
        index = 1
    while index < len(body):
        stmt = body[index]
        if type(stmt).__name__ != "ImportFrom" or stmt.level != 0 or stmt.module != "__future__":
            break
        for alias in stmt.names:
            features |= _future_feature(alias=alias, filename=filename)
        location = _loc(node=stmt)
        index += 1
    result = (features, location)
    return result


def _future_feature(alias: object, filename: str) -> int:
    """
        future_check_features for one imported feature.

        :param alias: The alias node of the feature.
        :param filename: The file name, for errors.

        :returns: Its CO_FUTURE_* flag, or 0.
        :raises: SyntaxError for an unknown feature or braces
    """
    feature = alias.name
    if feature in _FUTURE_NO_FLAG:
        flag = 0
        return flag
    if feature == "barry_as_FLUFL":
        flag = _CO_FUTURE_BARRY_AS_BDFL
        return flag
    if feature == "annotations":
        flag = _CO_FUTURE_ANNOTATIONS
        return flag
    if feature == "braces":
        msg = "not a chance"
    else:
        shown = feature.encode("utf-8")[:100].decode("utf-8", "replace")
        msg = "future feature %s is not defined" % shown
    error = _syntax_error(msg=msg, filename=filename, loc=_loc(node=alias))
    raise error


class _Block:
    """
        A block while its symbol table is built: the fields of symtable.c's
        PySTEntryObject that the visit and the analysis use.
    """

    __slots__ = ("id", "name", "symbols", "varnames", "children", "directives", "mangled_names", "type",
                 "scope_info", "nested", "generator", "coroutine", "comprehension", "comp_inlined",
                 "comp_iter_target", "can_see_class_scope", "has_conditional_annotations", "in_conditional_block",
                 "in_try_block", "in_unevaluated_annotation", "comp_iter_expr", "loc", "annotation_block")

    def __init__(self, parent: object, name: str, block_type: int, key: int, loc: tuple) -> None:
        """
            ste_new.

            :param parent: The current block, or None for the top block.
            :param name: The block's name.
            :param block_type: Its TYPE_*.
            :param key: Its id.
            :param loc: Its position.
        """
        self.id = key
        self.name = name
        self.symbols = {}
        self.varnames = []
        self.children = []
        self.directives = None
        self.mangled_names = None
        self.type = block_type
        self.scope_info = None
        self.nested = 0
        if parent is not None and (parent.nested != 0 or _is_function_like(block=parent)):
            self.nested = 1
        self.generator = False
        self.coroutine = False
        self.comprehension = _NO_COMPREHENSION
        self.comp_inlined = False
        self.comp_iter_target = False
        self.can_see_class_scope = False
        self.has_conditional_annotations = False
        self.in_conditional_block = False
        self.in_try_block = False
        self.in_unevaluated_annotation = False
        self.comp_iter_expr = 0
        self.loc = loc
        self.annotation_block = None
        return


class _SymtableBuilder:
    """
        symtable.c's struct symtable: builds the blocks of a tree and
        analyzes them.
    """

    def __init__(self, filename: str, future_features: int, future_location: tuple) -> None:
        """
            :param filename: The file name, for errors.
            :param future_features: The CO_FUTURE_* flags of the module.
            :param future_location: The position of its last future
                statement.
        """
        self.filename = filename
        self.future_annotations = (future_features & _CO_FUTURE_ANNOTATIONS) != 0
        self.future_location = future_location
        self.cur = None
        self.top = None
        self.stack = []
        self.global_symbols = None
        self.private = None
        self.stmt_handlers = {
            "FunctionDef": self.visit_function_def, "AsyncFunctionDef": self.visit_async_function_def,
            "ClassDef": self.visit_class_def, "TypeAlias": self.visit_type_alias, "Return": self.visit_return,
            "Delete": self.visit_delete, "Assign": self.visit_assign, "AnnAssign": self.visit_ann_assign,
            "AugAssign": self.visit_aug_assign, "For": self.visit_for, "AsyncFor": self.visit_async_for,
            "While": self.visit_while, "If": self.visit_if, "Match": self.visit_match, "Raise": self.visit_raise,
            "Try": self.visit_try, "TryStar": self.visit_try, "Assert": self.visit_assert,
            "Import": self.visit_import, "ImportFrom": self.visit_import_from, "Global": self.visit_global,
            "Nonlocal": self.visit_nonlocal, "Expr": self.visit_expr_stmt, "Pass": self.visit_nothing,
            "Break": self.visit_nothing, "Continue": self.visit_nothing, "With": self.visit_with,
            "AsyncWith": self.visit_async_with,
        }
        self.expr_handlers = {
            "NamedExpr": self.visit_named_expr, "BoolOp": self.visit_bool_op, "BinOp": self.visit_spine,
            "UnaryOp": self.visit_spine, "Lambda": self.visit_lambda, "IfExp": self.visit_if_exp,
            "Dict": self.visit_dict, "Set": self.visit_elts, "GeneratorExp": self.visit_genexp,
            "ListComp": self.visit_listcomp, "SetComp": self.visit_setcomp, "DictComp": self.visit_dictcomp,
            "Yield": self.visit_yield, "YieldFrom": self.visit_yield, "Await": self.visit_await,
            "Compare": self.visit_compare, "Call": self.visit_spine, "FormattedValue": self.visit_formatted,
            "Interpolation": self.visit_formatted, "JoinedStr": self.visit_joined_str,
            "TemplateStr": self.visit_joined_str, "Constant": self.visit_nothing, "Attribute": self.visit_spine,
            "Subscript": self.visit_spine, "Starred": self.visit_starred, "Slice": self.visit_slice,
            "Name": self.visit_name, "List": self.visit_elts, "Tuple": self.visit_elts,
        }
        self.pattern_handlers = {
            "MatchValue": self.visit_match_value, "MatchSingleton": self.visit_nothing,
            "MatchSequence": self.visit_match_sequence, "MatchStar": self.visit_match_star,
            "MatchMapping": self.visit_match_mapping, "MatchClass": self.visit_match_class,
            "MatchAs": self.visit_match_as, "MatchOr": self.visit_match_sequence,
        }
        return

    # ----------------------------------------------------------------
    # Building

    def build(self, mod: object) -> object:
        """
            _PySymtable_Build: visits the tree, then analyzes its blocks.

            :param mod: The tree (Module, Expression or Interactive).

            :returns: The top _Block.
            :raises: SyntaxError
        """
        self.enter_block(name="top", block_type=TYPE_MODULE, key=id(mod), loc=(0, 0, 0, 0))
        self.top = self.cur
        kind = type(mod).__name__
        if kind == "Expression":
            self.visit_expr(node=mod.body)
        elif kind == "FunctionType":
            msg = "this compiler does not handle FunctionTypes"
            raise RuntimeError(msg)
        else:
            self.visit_stmts(stmts=mod.body)
        self.exit_block()
        self.analyze_block(ste=self.top, bound=None, free=set(), global_names=set(), type_params=set(),
                           class_entry=None)
        top = self.top
        return top

    def error(self, msg: str, loc: tuple) -> SyntaxError:
        """
            SET_ERROR_LOCATION: a SyntaxError at a position of the source.

            :param msg: The message.
            :param loc: The position.

            :returns: The exception.
        """
        error = _syntax_error(msg=msg, filename=self.filename, loc=loc)
        return error

    def enter_block(self, name: str, block_type: int, key: int, loc: tuple) -> None:
        """
            symtable_enter_block: creates a block and enters it.

            :param name: The block's name.
            :param block_type: Its TYPE_*.
            :param key: Its id.
            :param loc: Its position.
        """
        ste = _Block(parent=self.cur, name=name, block_type=block_type, key=key, loc=loc)
        self.enter_existing_block(ste=ste, add_to_children=True)
        if block_type == TYPE_ANNOTATION or block_type == TYPE_TYPE_VARIABLE or block_type == TYPE_TYPE_ALIAS:
            # The code reads this "parameter" of the function.
            self.add_def(name=".format", flag=DEF_PARAM, loc=loc)
            self.add_def(name=".format", flag=USE, loc=loc)
        return

    def enter_existing_block(self, ste: object, add_to_children: bool) -> None:
        """
            symtable_enter_existing_block: makes a block the current one.

            :param ste: The _Block.
            :param add_to_children: Whether it is a new child of the
                current block.
        """
        self.stack.append(ste)
        prev = self.cur
        if prev is not None:
            # bpo-37757: assignment expressions are refused in the whole
            # outermost iterator of a comprehension.
            ste.comp_iter_expr = prev.comp_iter_expr
            if prev.mangled_names is not None and ste.type != TYPE_CLASS:
                ste.mangled_names = prev.mangled_names
        self.cur = ste
        # With `from __future__ import annotations` the annotations become
        # strings: their blocks do not count.
        if self.future_annotations and ste.type == TYPE_ANNOTATION:
            return
        if ste.type == TYPE_MODULE:
            self.global_symbols = ste.symbols
        if add_to_children and prev is not None:
            prev.children.append(ste)
        return

    def exit_block(self) -> None:
        """
            symtable_exit_block: returns to the enclosing block.
        """
        self.stack.pop()
        if len(self.stack) > 0:
            self.cur = self.stack[-1]
        else:
            self.cur = None
        return

    def maybe_mangle(self, ste: object, name: str) -> str:
        """
            _Py_MaybeMangle: mangles a name, except in the type parameter
            block of a generic class, where only the type parameters are
            mangled.

            :param ste: The block the name is in.
            :param name: The name.

            :returns: The name to record.
        """
        if ste.mangled_names is not None and name not in ste.mangled_names:
            return name
        mangled = _mangle(private=self.private, ident=name)
        return mangled

    def lookup_entry(self, ste: object, name: str) -> int:
        """
            symtable_lookup_entry: the flags of a name in a block.

            :param ste: The block.
            :param name: The name, before mangling.

            :returns: Its flags, or 0.
        """
        mangled = self.maybe_mangle(ste=ste, name=name)
        flags = ste.symbols.get(mangled, 0)
        return flags

    def lookup(self, name: str) -> int:
        """
            symtable_lookup: the flags of a name in the current block.

            :param name: The name, before mangling.

            :returns: Its flags, or 0.
        """
        flags = self.lookup_entry(ste=self.cur, name=name)
        return flags

    def add_def_helper(self, name: str, flag: int, ste: object, loc: tuple) -> None:
        """
            symtable_add_def_helper: adds a flag to a name in a block.

            :param name: The name, before mangling.
            :param flag: The DEF_* or USE flag.
            :param ste: The block.
            :param loc: The position, for errors.

            :raises: SyntaxError for a duplicate parameter or type
                parameter, or an iteration variable rebinding an
                assignment expression's target
        """
        mangled = self.maybe_mangle(ste=self.cur, name=name)
        symbols = ste.symbols
        val = symbols.get(mangled)
        if val is not None:
            if (flag & DEF_PARAM) != 0 and (val & DEF_PARAM) != 0:
                error = self.error(msg=_DUPLICATE_PARAMETER % name, loc=loc)
                raise error
            if (flag & DEF_TYPE_PARAM) != 0 and (val & DEF_TYPE_PARAM) != 0:
                error = self.error(msg=_DUPLICATE_TYPE_PARAM % name, loc=loc)
                raise error
            val |= flag
        else:
            val = flag
        if ste.comp_iter_target:
            # An iteration variable of a comprehension: it may not rebind
            # an assignment expression's target.
            if (val & (DEF_GLOBAL | DEF_NONLOCAL)) != 0:
                error = self.error(msg=_NAMED_EXPR_COMP_INNER_LOOP_CONFLICT % name, loc=loc)
                raise error
            val |= DEF_COMP_ITER
        symbols[mangled] = val
        if (flag & DEF_PARAM) != 0:
            ste.varnames.append(mangled)
        elif (flag & DEF_GLOBAL) != 0:
            global_val = self.global_symbols.get(mangled, 0)
            self.global_symbols[mangled] = global_val | flag
        return

    def check_name(self, name: str, loc: tuple, ctx: str) -> None:
        """
            check_name: __debug__ may not be assigned or deleted.

            :param name: The name.
            :param loc: Its position.
            :param ctx: "Load", "Store" or "Del".

            :raises: SyntaxError
        """
        if name == "__debug__":
            if ctx == "Store":
                error = self.error(msg="cannot assign to __debug__", loc=loc)
                raise error
            if ctx == "Del":
                error = self.error(msg="cannot delete __debug__", loc=loc)
                raise error
        return

    def check_keywords(self, keywords: list) -> None:
        """
            check_keywords: the keyword arguments of a call or a class.

            :param keywords: The keyword nodes.

            :raises: SyntaxError for __debug__=...
        """
        for key in keywords:
            if key.arg is not None:
                self.check_name(name=key.arg, loc=_loc(node=key), ctx="Store")
        return

    def add_def_ctx(self, name: str, flag: int, loc: tuple, ctx: str) -> None:
        """
            symtable_add_def_ctx: adds a flag to a name in the current block.

            :param name: The name, before mangling.
            :param flag: The DEF_* or USE flag.
            :param loc: The position, for errors.
            :param ctx: "Load", "Store" or "Del".
        """
        if (flag & (DEF_PARAM | DEF_LOCAL | DEF_IMPORT)) != 0:
            self.check_name(name=name, loc=loc, ctx=ctx)
        if (flag & DEF_TYPE_PARAM) != 0 and self.cur.mangled_names is not None:
            self.cur.mangled_names.add(name)
        self.add_def_helper(name=name, flag=flag, ste=self.cur, loc=loc)
        return

    def add_def(self, name: str, flag: int, loc: tuple) -> None:
        """
            symtable_add_def: adds a flag to a name in the current block.

            :param name: The name, before mangling.
            :param flag: The DEF_* or USE flag.
            :param loc: The position, for errors.
        """
        if flag == USE:
            ctx = "Load"
        else:
            ctx = "Store"
        self.add_def_ctx(name=name, flag=flag, loc=loc, ctx=ctx)
        return

    def enter_type_param_block(self, name: str, key: int, has_defaults: bool, has_kwdefaults: bool,
                               is_class: bool, loc: tuple) -> None:
        """
            symtable_enter_type_param_block: enters the type parameter block
            of a generic function, class or type alias.

            :param name: The name of the generic.
            :param key: The block's id.
            :param has_defaults: Whether the function has positional
                defaults.
            :param has_kwdefaults: Whether it has keyword-only defaults.
            :param is_class: Whether the generic is a class.
            :param loc: The position of the definition.
        """
        current_type = self.cur.type
        self.enter_block(name=name, block_type=TYPE_TYPE_PARAMETERS, key=key, loc=loc)
        if current_type == TYPE_CLASS:
            self.cur.can_see_class_scope = True
            self.add_def(name="__classdict__", flag=USE, loc=loc)
        if is_class:
            # Set when the type params tuple is made, used for the bases.
            self.add_def(name=".type_params", flag=DEF_LOCAL, loc=loc)
            self.add_def(name=".type_params", flag=USE, loc=loc)
            # Used to set the generic base.
            self.add_def(name=".generic_base", flag=DEF_LOCAL, loc=loc)
            self.add_def(name=".generic_base", flag=USE, loc=loc)
        if has_defaults:
            self.add_def(name=".defaults", flag=DEF_PARAM, loc=loc)
        if has_kwdefaults:
            self.add_def(name=".kwdefaults", flag=DEF_PARAM, loc=loc)
        return

    def record_directive(self, name: str, loc: tuple) -> None:
        """
            symtable_record_directive: remembers where a global or nonlocal
            declaration is, for errors found by the analysis.

            :param name: The name, before mangling.
            :param loc: The position of the declaration.
        """
        if self.cur.directives is None:
            self.cur.directives = []
        mangled = self.maybe_mangle(ste=self.cur, name=name)
        self.cur.directives.append((mangled, loc))
        return

    # ----------------------------------------------------------------
    # Statements

    def visit_stmts(self, stmts: list) -> None:
        """
            Visits statements in order.

            :param stmts: The statement nodes.
        """
        for stmt in stmts:
            self.visit_stmt(node=stmt)
        return

    def visit_stmt(self, node: object) -> None:
        """
            symtable_visit_stmt.

            :param node: The statement.
        """
        handler = self.stmt_handlers[type(node).__name__]
        handler(node=node)
        return

    def visit_nothing(self, node: object) -> None:
        """
            A node with nothing to record (pass, break, continue, a
            constant, a singleton pattern).

            :param node: The node.
        """
        return

    def visit_function_def(self, node: object) -> None:
        """
            A def statement.

            :param node: The FunctionDef.
        """
        self.function_def(node=node, is_async=False)
        return

    def visit_async_function_def(self, node: object) -> None:
        """
            An async def statement.

            :param node: The AsyncFunctionDef.
        """
        self.function_def(node=node, is_async=True)
        return

    def function_def(self, node: object, is_async: bool) -> None:
        """
            A def or async def statement: the defaults and decorators in the
            current block, the type parameters in their block, the
            annotations in theirs, then the function's block.

            :param node: The FunctionDef or AsyncFunctionDef.
            :param is_async: Whether it is async.
        """
        loc = _loc(node=node)
        self.add_def(name=node.name, flag=DEF_LOCAL, loc=loc)
        args = node.args
        if args.defaults is not None:
            self.visit_exprs(exprs=args.defaults)
        if args.kw_defaults is not None:
            self.visit_optional_exprs(exprs=args.kw_defaults)
        if node.decorator_list is not None:
            self.visit_exprs(exprs=node.decorator_list)
        type_params = node.type_params
        is_generic = type_params is not None and len(type_params) > 0
        if is_generic:
            has_kwdefaults = _has_kwonlydefaults(kwonlyargs=args.kwonlyargs, kw_defaults=args.kw_defaults)
            self.enter_type_param_block(name=node.name, key=id(type_params), has_defaults=args.defaults is not None,
                                        has_kwdefaults=has_kwdefaults, is_class=False, loc=loc)
            self.visit_type_params(type_params=type_params)
        new_ste = _Block(parent=self.cur, name=node.name, block_type=TYPE_FUNCTION, key=id(node), loc=loc)
        self.visit_annotations(node=node, args=args, returns=node.returns)
        self.enter_existing_block(ste=new_ste, add_to_children=True)
        if is_async:
            self.cur.coroutine = True
        self.visit_arguments(args=args)
        self.visit_stmts(stmts=node.body)
        self.exit_block()
        if is_generic:
            self.exit_block()
        return

    def visit_class_def(self, node: object) -> None:
        """
            A class statement: the decorators, the type parameters in their
            block, the bases and keywords, then the class's block, where
            private names are mangled.

            :param node: The ClassDef.
        """
        loc = _loc(node=node)
        self.add_def(name=node.name, flag=DEF_LOCAL, loc=loc)
        if node.decorator_list is not None:
            self.visit_exprs(exprs=node.decorator_list)
        saved_private = self.private
        type_params = node.type_params
        is_generic = type_params is not None and len(type_params) > 0
        if is_generic:
            self.enter_type_param_block(name=node.name, key=id(type_params), has_defaults=False,
                                        has_kwdefaults=False, is_class=True, loc=loc)
            self.private = node.name
            self.cur.mangled_names = set()
            self.visit_type_params(type_params=type_params)
        self.visit_exprs(exprs=node.bases)
        self.check_keywords(keywords=node.keywords)
        for keyword in node.keywords:
            self.visit_expr(node=keyword.value)
        self.enter_block(name=node.name, block_type=TYPE_CLASS, key=id(node), loc=loc)
        self.private = node.name
        if is_generic:
            self.add_def(name="__type_params__", flag=DEF_LOCAL, loc=loc)
            self.add_def(name=".type_params", flag=USE, loc=loc)
        self.visit_stmts(stmts=node.body)
        self.exit_block()
        if is_generic:
            self.exit_block()
        self.private = saved_private
        return

    def visit_type_alias(self, node: object) -> None:
        """
            A type statement: the name, the type parameters in their block,
            then the value in the type alias block.

            :param node: The TypeAlias.
        """
        loc = _loc(node=node)
        self.visit_expr(node=node.name)
        name = node.name.id
        is_in_class = self.cur.type == TYPE_CLASS
        type_params = node.type_params
        is_generic = type_params is not None and len(type_params) > 0
        if is_generic:
            self.enter_type_param_block(name=name, key=id(type_params), has_defaults=False, has_kwdefaults=False,
                                        is_class=False, loc=loc)
            self.visit_type_params(type_params=type_params)
        self.enter_block(name=name, block_type=TYPE_TYPE_ALIAS, key=id(node), loc=loc)
        self.cur.can_see_class_scope = is_in_class
        if is_in_class:
            self.add_def(name="__classdict__", flag=USE, loc=_loc(node=node.value))
        self.visit_expr(node=node.value)
        self.exit_block()
        if is_generic:
            self.exit_block()
        return

    def visit_return(self, node: object) -> None:
        """
            A return statement.

            :param node: The Return.
        """
        if node.value is not None:
            self.visit_expr(node=node.value)
        return

    def visit_delete(self, node: object) -> None:
        """
            A del statement.

            :param node: The Delete.
        """
        self.visit_exprs(exprs=node.targets)
        return

    def visit_assign(self, node: object) -> None:
        """
            An assignment: the targets, then the value.

            :param node: The Assign.
        """
        self.visit_exprs(exprs=node.targets)
        self.visit_expr(node=node.value)
        return

    def visit_ann_assign(self, node: object) -> None:
        """
            An annotated assignment: the target, the annotation in the
            block's annotation block, then the value.

            :param node: The AnnAssign.

            :raises: SyntaxError for an annotated global or nonlocal name
        """
        target = node.target
        if type(target).__name__ == "Name":
            name = target.id
            cur = self.lookup(name=name)
            if ((cur & (DEF_GLOBAL | DEF_NONLOCAL)) != 0 and self.cur.symbols is not self.global_symbols
                    and node.simple != 0):
                if (cur & DEF_GLOBAL) != 0:
                    msg = _GLOBAL_ANNOT % name
                else:
                    msg = _NONLOCAL_ANNOT % name
                error = self.error(msg=msg, loc=_loc(node=node))
                raise error
            if node.simple != 0:
                self.add_def(name=name, flag=DEF_ANNOT | DEF_LOCAL, loc=_loc(node=target))
            if node.value is not None:
                self.add_def(name=name, flag=DEF_LOCAL, loc=_loc(node=target))
        else:
            self.visit_expr(node=target)
        self.visit_annotation(annotation=node.annotation, key=self.cur.id + 1)
        if node.value is not None:
            self.visit_expr(node=node.value)
        return

    def visit_aug_assign(self, node: object) -> None:
        """
            An augmented assignment.

            :param node: The AugAssign.
        """
        self.visit_expr(node=node.target)
        self.visit_expr(node=node.value)
        return

    def visit_conditional(self, stmts: list, orelse: object) -> None:
        """
            ENTER_CONDITIONAL_BLOCK: visits statements that may not run.

            :param stmts: The body.
            :param orelse: The else part, or None.
        """
        saved = self.cur.in_conditional_block
        self.cur.in_conditional_block = True
        self.visit_stmts(stmts=stmts)
        if orelse is not None:
            self.visit_stmts(stmts=orelse)
        self.cur.in_conditional_block = saved
        return

    def visit_for(self, node: object) -> None:
        """
            A for statement.

            :param node: The For.
        """
        self.visit_expr(node=node.target)
        self.visit_expr(node=node.iter)
        self.visit_conditional(stmts=node.body, orelse=node.orelse)
        return

    def visit_async_for(self, node: object) -> None:
        """
            An async for statement, which needs a coroutine.

            :param node: The AsyncFor.
        """
        self.raise_if_not_coroutine(msg=_ASYNC_FOR_OUTSIDE_ASYNC_FUNC, loc=_loc(node=node))
        self.visit_expr(node=node.target)
        self.visit_expr(node=node.iter)
        self.visit_conditional(stmts=node.body, orelse=node.orelse)
        return

    def visit_while(self, node: object) -> None:
        """
            A while statement.

            :param node: The While.
        """
        self.visit_expr(node=node.test)
        self.visit_conditional(stmts=node.body, orelse=node.orelse)
        return

    def visit_if(self, node: object) -> None:
        """
            An if statement.

            :param node: The If.
        """
        self.visit_expr(node=node.test)
        self.visit_conditional(stmts=node.body, orelse=node.orelse)
        return

    def visit_match(self, node: object) -> None:
        """
            A match statement: the subject, then the cases.

            :param node: The Match.
        """
        self.visit_expr(node=node.subject)
        saved = self.cur.in_conditional_block
        self.cur.in_conditional_block = True
        for case in node.cases:
            self.visit_pattern(node=case.pattern)
            if case.guard is not None:
                self.visit_expr(node=case.guard)
            self.visit_stmts(stmts=case.body)
        self.cur.in_conditional_block = saved
        return

    def visit_raise(self, node: object) -> None:
        """
            A raise statement.

            :param node: The Raise.
        """
        if node.exc is not None:
            self.visit_expr(node=node.exc)
            if node.cause is not None:
                self.visit_expr(node=node.cause)
        return

    def visit_try(self, node: object) -> None:
        """
            A try statement, with except or except*.

            :param node: The Try or TryStar.
        """
        saved_conditional = self.cur.in_conditional_block
        saved_try = self.cur.in_try_block
        self.cur.in_conditional_block = True
        self.cur.in_try_block = True
        self.visit_stmts(stmts=node.body)
        for handler in node.handlers:
            if handler.type is not None:
                self.visit_expr(node=handler.type)
            if handler.name is not None:
                self.add_def(name=handler.name, flag=DEF_LOCAL, loc=_loc(node=handler))
            self.visit_stmts(stmts=handler.body)
        self.visit_stmts(stmts=node.orelse)
        self.visit_stmts(stmts=node.finalbody)
        self.cur.in_try_block = saved_try
        self.cur.in_conditional_block = saved_conditional
        return

    def visit_assert(self, node: object) -> None:
        """
            An assert statement.

            :param node: The Assert.
        """
        self.visit_expr(node=node.test)
        if node.msg is not None:
            self.visit_expr(node=node.msg)
        return

    def check_lazy_import_context(self, node: object, import_type: str) -> None:
        """
            check_lazy_import_context: a lazy import must be at module
            level, outside try statements.

            :param node: The Import or ImportFrom.
            :param import_type: "import" or "from ... import".

            :raises: SyntaxError
        """
        if self.cur.in_try_block:
            msg = "lazy %s not allowed inside try/except blocks" % import_type
        elif self.cur.type == TYPE_FUNCTION:
            msg = "lazy %s not allowed inside functions" % import_type
        elif self.cur.type == TYPE_CLASS:
            msg = "lazy %s not allowed inside classes" % import_type
        else:
            return
        error = self.error(msg=msg, loc=_loc(node=node))
        raise error

    def visit_import(self, node: object) -> None:
        """
            An import statement.

            :param node: The Import.
        """
        if node.is_lazy is not None and node.is_lazy != 0:
            self.check_lazy_import_context(node=node, import_type="import")
        for alias in node.names:
            self.visit_alias(node=alias)
        return

    def visit_import_from(self, node: object) -> None:
        """
            A from ... import statement.

            :param node: The ImportFrom.

            :raises: SyntaxError for a misplaced future statement or a lazy
                import *
        """
        if node.is_lazy is not None and node.is_lazy != 0:
            self.check_lazy_import_context(node=node, import_type="from ... import")
            for alias in node.names:
                if alias.name == "*":
                    error = self.error(msg="lazy from ... import * is not allowed", loc=_loc(node=node))
                    raise error
        for alias in node.names:
            self.visit_alias(node=alias)
        future = self.future_location
        if (node.module == "__future__" and node.level == 0
                and (node.lineno > future[0] or (node.lineno == future[2] and node.col_offset > future[3]))):
            error = self.error(msg="from __future__ imports must occur at the beginning of the file",
                               loc=_loc(node=node))
            raise error
        return

    def visit_alias(self, node: object) -> None:
        """
            symtable_visit_alias: binds the name an import stores (the first
            part of a dotted name).

            :param node: The alias.

            :raises: SyntaxError for import * outside the module level
        """
        if node.asname is not None:
            name = node.asname
        else:
            name = node.name
        if name == "*":
            if self.cur.type != TYPE_MODULE:
                error = self.error(msg=_IMPORT_STAR_WARNING, loc=_loc(node=node))
                raise error
            return
        dot = name.find(".")
        if dot != -1:
            store_name = name[:dot]
        else:
            store_name = name
        self.add_def(name=store_name, flag=DEF_IMPORT, loc=_loc(node=node))
        return

    def visit_global(self, node: object) -> None:
        """
            A global statement.

            :param node: The Global.

            :raises: SyntaxError for a name already used or bound
        """
        loc = _loc(node=node)
        for name in node.names:
            cur = self.lookup(name=name)
            if (cur & (DEF_PARAM | DEF_LOCAL | USE | DEF_ANNOT)) != 0:
                if (cur & DEF_PARAM) != 0:
                    template = _GLOBAL_PARAM
                elif (cur & USE) != 0:
                    template = _GLOBAL_AFTER_USE
                elif (cur & DEF_ANNOT) != 0:
                    template = _GLOBAL_ANNOT
                else:
                    template = _GLOBAL_AFTER_ASSIGN
                error = self.error(msg=template % name, loc=loc)
                raise error
            self.add_def(name=name, flag=DEF_GLOBAL, loc=loc)
            self.record_directive(name=name, loc=loc)
        return

    def visit_nonlocal(self, node: object) -> None:
        """
            A nonlocal statement.

            :param node: The Nonlocal.

            :raises: SyntaxError for a name already used or bound
        """
        loc = _loc(node=node)
        for name in node.names:
            cur = self.lookup(name=name)
            if (cur & (DEF_PARAM | DEF_LOCAL | USE | DEF_ANNOT)) != 0:
                if (cur & DEF_PARAM) != 0:
                    template = _NONLOCAL_PARAM
                elif (cur & USE) != 0:
                    template = _NONLOCAL_AFTER_USE
                elif (cur & DEF_ANNOT) != 0:
                    template = _NONLOCAL_ANNOT
                else:
                    template = _NONLOCAL_AFTER_ASSIGN
                error = self.error(msg=template % name, loc=loc)
                raise error
            self.add_def(name=name, flag=DEF_NONLOCAL, loc=loc)
            self.record_directive(name=name, loc=loc)
        return

    def visit_expr_stmt(self, node: object) -> None:
        """
            An expression statement.

            :param node: The Expr.
        """
        self.visit_expr(node=node.value)
        return

    def visit_with(self, node: object) -> None:
        """
            A with statement.

            :param node: The With.
        """
        saved = self.cur.in_conditional_block
        self.cur.in_conditional_block = True
        self.visit_withitems(items=node.items)
        self.visit_stmts(stmts=node.body)
        self.cur.in_conditional_block = saved
        return

    def visit_async_with(self, node: object) -> None:
        """
            An async with statement, which needs a coroutine.

            :param node: The AsyncWith.
        """
        self.raise_if_not_coroutine(msg=_ASYNC_WITH_OUTSIDE_ASYNC_FUNC, loc=_loc(node=node))
        self.visit_with(node=node)
        return

    def visit_withitems(self, items: list) -> None:
        """
            The items of a with statement.

            :param items: The withitem nodes.
        """
        for item in items:
            self.visit_expr(node=item.context_expr)
            if item.optional_vars is not None:
                self.visit_expr(node=item.optional_vars)
        return

    def raise_if_not_coroutine(self, msg: str, loc: tuple) -> None:
        """
            symtable_raise_if_not_coroutine (top-level await is never
            allowed here).

            :param msg: The error.
            :param loc: Its position.

            :raises: SyntaxError outside a coroutine
        """
        if not self.cur.coroutine:
            error = self.error(msg=msg, loc=loc)
            raise error
        return

    # ----------------------------------------------------------------
    # Expressions

    def visit_exprs(self, exprs: list) -> None:
        """
            Visits expressions in order.

            :param exprs: The expression nodes.
        """
        for expr in exprs:
            self.visit_expr(node=expr)
        return

    def visit_optional_exprs(self, exprs: list) -> None:
        """
            VISIT_SEQ_WITH_NULL: visits expressions, skipping None.

            :param exprs: The expression nodes and Nones.
        """
        for expr in exprs:
            if expr is not None:
                self.visit_expr(node=expr)
        return

    def visit_expr(self, node: object) -> None:
        """
            symtable_visit_expr.

            :param node: The expression.
        """
        handler = self.expr_handlers[type(node).__name__]
        handler(node=node)
        return

    def visit_named_expr(self, node: object) -> None:
        """
            symtable_handle_namedexpr: an assignment expression. In a
            comprehension its target belongs to the enclosing function or
            module.

            :param node: The NamedExpr.

            :raises: SyntaxError where it is not allowed
        """
        self.raise_if_annotation_block(name="named expression", node=node)
        if self.cur.comp_iter_expr > 0:
            error = self.error(msg=_NAMED_EXPR_COMP_ITER_EXPR, loc=_loc(node=node))
            raise error
        if self.cur.comprehension != _NO_COMPREHENSION:
            self.extend_namedexpr_scope(target=node.target)
        self.visit_expr(node=node.value)
        self.visit_expr(node=node.target)
        return

    def extend_namedexpr_scope(self, target: object) -> None:
        """
            symtable_extend_namedexpr_scope: binds the target of an
            assignment expression in a comprehension in the nearest
            enclosing function or module block.

            :param target: The Name.

            :raises: SyntaxError for a rebound iteration variable or a
                class or type scope
        """
        target_name = target.id
        loc = _loc(node=target)
        index = len(self.stack) - 1
        while index >= 0:
            ste = self.stack[index]
            index -= 1
            if ste.comprehension != _NO_COMPREHENSION:
                target_in_scope = self.lookup_entry(ste=ste, name=target_name)
                if (target_in_scope & DEF_COMP_ITER) != 0 and (target_in_scope & DEF_LOCAL) != 0:
                    error = self.error(msg=_NAMED_EXPR_COMP_CONFLICT % target_name, loc=loc)
                    raise error
                continue
            if ste.type == TYPE_FUNCTION:
                target_in_scope = self.lookup_entry(ste=ste, name=target_name)
                if (target_in_scope & DEF_GLOBAL) != 0:
                    self.add_def(name=target_name, flag=DEF_GLOBAL, loc=loc)
                else:
                    self.add_def(name=target_name, flag=DEF_NONLOCAL, loc=loc)
                self.record_directive(name=target_name, loc=loc)
                self.add_def_helper(name=target_name, flag=DEF_LOCAL, ste=ste, loc=loc)
                return
            if ste.type == TYPE_MODULE:
                self.add_def(name=target_name, flag=DEF_GLOBAL, loc=loc)
                self.record_directive(name=target_name, loc=loc)
                self.add_def_helper(name=target_name, flag=DEF_GLOBAL, ste=ste, loc=loc)
                return
            msg = _NAMED_EXPR_COMP_ERRORS.get(ste.type)
            if msg is not None:
                error = self.error(msg=msg, loc=loc)
                raise error
        return

    def visit_bool_op(self, node: object) -> None:
        """
            An and/or expression.

            :param node: The BoolOp.
        """
        self.visit_exprs(exprs=node.values)
        return

    def visit_spine(self, node: object) -> None:
        """
            A binary or unary operation, an attribute, a call or a
            subscript: follows the first operands in a loop (they may nest
            thousands deep), then visits the rest of each node, innermost
            first, in the order of symtable_visit_expr.

            :param node: The BinOp, UnaryOp, Attribute, Call or Subscript.
        """
        pending = []
        kind = type(node).__name__
        while kind in _SPINE_KINDS:
            pending.append(node)
            if kind == "BinOp":
                node = node.left
            elif kind == "Attribute":
                self.check_name(name=node.attr, loc=_loc(node=node), ctx=type(node.ctx).__name__)
                node = node.value
            elif kind == "Call":
                node = node.func
            elif kind == "Subscript":
                node = node.value
            else:
                node = node.operand
            kind = type(node).__name__
        self.visit_expr(node=node)
        index = len(pending) - 1
        while index >= 0:
            outer = pending[index]
            index -= 1
            kind = type(outer).__name__
            if kind == "BinOp":
                self.visit_expr(node=outer.right)
            elif kind == "Call":
                self.visit_exprs(exprs=outer.args)
                self.check_keywords(keywords=outer.keywords)
                for keyword in outer.keywords:
                    self.visit_expr(node=keyword.value)
            elif kind == "Subscript":
                self.visit_expr(node=outer.slice)
        return

    def visit_lambda(self, node: object) -> None:
        """
            A lambda: its defaults in the current block, the rest in its
            own.

            :param node: The Lambda.
        """
        args = node.args
        if args.defaults is not None:
            self.visit_exprs(exprs=args.defaults)
        if args.kw_defaults is not None:
            self.visit_optional_exprs(exprs=args.kw_defaults)
        self.enter_block(name="<lambda>", block_type=TYPE_FUNCTION, key=id(node), loc=_loc(node=node))
        self.visit_arguments(args=args)
        self.visit_expr(node=node.body)
        self.exit_block()
        return

    def visit_if_exp(self, node: object) -> None:
        """
            A conditional expression.

            :param node: The IfExp.
        """
        self.visit_expr(node=node.test)
        self.visit_expr(node=node.body)
        self.visit_expr(node=node.orelse)
        return

    def visit_dict(self, node: object) -> None:
        """
            A dict display: the keys (None for **), then the values.

            :param node: The Dict.
        """
        self.visit_optional_exprs(exprs=node.keys)
        self.visit_exprs(exprs=node.values)
        return

    def visit_elts(self, node: object) -> None:
        """
            A list, tuple or set display.

            :param node: The List, Tuple or Set.
        """
        self.visit_exprs(exprs=node.elts)
        return

    def visit_genexp(self, node: object) -> None:
        """
            A generator expression.

            :param node: The GeneratorExp.
        """
        self.handle_comprehension(node=node, scope_name="<genexpr>", kind=_GENERATOR_EXPRESSION, elt=node.elt,
                                  value=None)
        return

    def visit_listcomp(self, node: object) -> None:
        """
            A list comprehension.

            :param node: The ListComp.
        """
        self.handle_comprehension(node=node, scope_name="<listcomp>", kind=_LIST_COMPREHENSION, elt=node.elt,
                                  value=None)
        return

    def visit_setcomp(self, node: object) -> None:
        """
            A set comprehension.

            :param node: The SetComp.
        """
        self.handle_comprehension(node=node, scope_name="<setcomp>", kind=_SET_COMPREHENSION, elt=node.elt,
                                  value=None)
        return

    def visit_dictcomp(self, node: object) -> None:
        """
            A dict comprehension.

            :param node: The DictComp.
        """
        self.handle_comprehension(node=node, scope_name="<dictcomp>", kind=_DICT_COMPREHENSION, elt=node.key,
                                  value=node.value)
        return

    def handle_comprehension(self, node: object, scope_name: str, kind: int, elt: object, value: object) -> None:
        """
            symtable_handle_comprehension: the outermost iterable in the
            current block, the rest in the comprehension's block, whose
            parameter .0 is that iterable.

            :param node: The comprehension expression.
            :param scope_name: The block's name.
            :param kind: Its _Py_comprehension_ty.
            :param elt: The element (the key of a dict comprehension).
            :param value: The value of a dict comprehension, or None.

            :raises: SyntaxError for an asynchronous comprehension outside
                an async function
        """
        is_generator = kind == _GENERATOR_EXPRESSION
        generators = node.generators
        outermost = generators[0]
        self.cur.comp_iter_expr += 1
        self.visit_expr(node=outermost.iter)
        self.cur.comp_iter_expr -= 1
        self.enter_block(name=scope_name, block_type=TYPE_FUNCTION, key=id(node), loc=_loc(node=node))
        self.cur.comprehension = kind
        if outermost.is_async != 0:
            self.cur.coroutine = True
        self.add_def(name=".0", flag=DEF_PARAM, loc=self.cur.loc)
        self.cur.comp_iter_target = True
        self.visit_expr(node=outermost.target)
        self.cur.comp_iter_target = False
        self.visit_exprs(exprs=outermost.ifs)
        for index in range(1, len(generators)):
            self.visit_comprehension(node=generators[index])
        if value is not None:
            self.visit_expr(node=value)
        self.visit_expr(node=elt)
        self.cur.generator = is_generator
        is_async = self.cur.coroutine and not is_generator
        self.exit_block()
        if is_async:
            in_async_def = self.cur.type == TYPE_FUNCTION and self.cur.coroutine
            if not in_async_def and self.cur.comprehension == _NO_COMPREHENSION:
                error = self.error(msg="asynchronous comprehension outside of an asynchronous function",
                                   loc=_loc(node=node))
                raise error
            self.cur.coroutine = True
        return

    def visit_comprehension(self, node: object) -> None:
        """
            symtable_visit_comprehension: a for clause after the first.

            :param node: The comprehension.
        """
        self.cur.comp_iter_target = True
        self.visit_expr(node=node.target)
        self.cur.comp_iter_target = False
        self.cur.comp_iter_expr += 1
        self.visit_expr(node=node.iter)
        self.cur.comp_iter_expr -= 1
        self.visit_exprs(exprs=node.ifs)
        if node.is_async != 0:
            self.cur.coroutine = True
        return

    def visit_yield(self, node: object) -> None:
        """
            A yield or yield from expression: the block becomes a
            generator.

            :param node: The Yield or YieldFrom.

            :raises: SyntaxError in an annotation, type scope or
                comprehension
        """
        self.raise_if_annotation_block(name="yield expression", node=node)
        if node.value is not None:
            self.visit_expr(node=node.value)
        self.cur.generator = True
        if self.cur.comprehension != _NO_COMPREHENSION:
            msg = _YIELD_IN_COMPREHENSION[self.cur.comprehension]
            error = self.error(msg=msg, loc=_loc(node=node))
            raise error
        return

    def visit_await(self, node: object) -> None:
        """
            An await expression: the block becomes a coroutine.

            :param node: The Await.

            :raises: SyntaxError outside an async function
        """
        self.raise_if_annotation_block(name="await expression", node=node)
        if not _is_function_like(block=self.cur):
            error = self.error(msg="'await' outside function", loc=_loc(node=node))
            raise error
        in_async_def = self.cur.type == TYPE_FUNCTION and self.cur.coroutine
        if not in_async_def and self.cur.comprehension == _NO_COMPREHENSION:
            error = self.error(msg="'await' outside async function", loc=_loc(node=node))
            raise error
        self.visit_expr(node=node.value)
        self.cur.coroutine = True
        return

    def visit_compare(self, node: object) -> None:
        """
            A comparison.

            :param node: The Compare.
        """
        self.visit_expr(node=node.left)
        self.visit_exprs(exprs=node.comparators)
        return

    def visit_formatted(self, node: object) -> None:
        """
            A replacement field of an f-string or t-string.

            :param node: The FormattedValue or Interpolation.
        """
        self.visit_expr(node=node.value)
        if node.format_spec is not None:
            self.visit_expr(node=node.format_spec)
        return

    def visit_joined_str(self, node: object) -> None:
        """
            An f-string or t-string.

            :param node: The JoinedStr or TemplateStr.
        """
        self.visit_exprs(exprs=node.values)
        return

    def visit_starred(self, node: object) -> None:
        """
            A starred expression.

            :param node: The Starred.
        """
        self.visit_expr(node=node.value)
        return

    def visit_slice(self, node: object) -> None:
        """
            A slice.

            :param node: The Slice.
        """
        if node.lower is not None:
            self.visit_expr(node=node.lower)
        if node.upper is not None:
            self.visit_expr(node=node.upper)
        if node.step is not None:
            self.visit_expr(node=node.step)
        return

    def visit_name(self, node: object) -> None:
        """
            A name: a use or a binding, unless in an annotation that is not
            evaluated. super counts as a use of __class__.

            :param node: The Name.
        """
        if self.cur.in_unevaluated_annotation:
            return
        ctx = type(node.ctx).__name__
        loc = _loc(node=node)
        if ctx == "Load":
            flag = USE
        else:
            flag = DEF_LOCAL
        self.add_def_ctx(name=node.id, flag=flag, loc=loc, ctx=ctx)
        if ctx == "Load" and node.id == "super" and _is_function_like(block=self.cur):
            self.add_def(name="__class__", flag=USE, loc=loc)
        return

    def raise_if_annotation_block(self, name: str, node: object) -> None:
        """
            symtable_raise_if_annotation_block: refuses an expression in an
            annotation, type alias, type parameter or type variable block.

            :param name: What the expression is ("named expression", ...).
            :param node: The expression.

            :raises: SyntaxError in those blocks
        """
        block_type = self.cur.type
        if block_type == TYPE_ANNOTATION:
            msg = "%s cannot be used within an annotation" % name
        elif block_type == TYPE_TYPE_VARIABLE:
            msg = "%s cannot be used within %s" % (name, self.cur.scope_info)
        elif block_type == TYPE_TYPE_ALIAS:
            msg = "%s cannot be used within a type alias" % name
        elif block_type == TYPE_TYPE_PARAMETERS:
            msg = "%s cannot be used within the definition of a generic" % name
        else:
            return
        error = self.error(msg=msg, loc=_loc(node=node))
        raise error

    # ----------------------------------------------------------------
    # Type parameters, patterns, parameters and annotations

    def visit_type_params(self, type_params: list) -> None:
        """
            The type parameters of a generic.

            :param type_params: The TypeVar, TypeVarTuple and ParamSpec
                nodes.
        """
        for type_param in type_params:
            self.visit_type_param(node=type_param)
        return

    def visit_type_param(self, node: object) -> None:
        """
            symtable_visit_type_param: binds a type parameter, with its
            bound or constraints and its default in their own blocks.

            :param node: The TypeVar, TypeVarTuple or ParamSpec.
        """
        kind = type(node).__name__
        name = node.name
        self.add_def(name=name, flag=DEF_TYPE_PARAM | DEF_LOCAL, loc=_loc(node=node))
        if kind == "TypeVar":
            bound = node.bound
            scope_info = None
            if bound is not None:
                if type(bound).__name__ == "Tuple":
                    scope_info = "a TypeVar constraint"
                else:
                    scope_info = "a TypeVar bound"
            # The default's block needs another key than the bound's.
            self.visit_bound_or_default(expr=bound, name=name, type_param=node, key=id(node), scope_info=scope_info)
            self.visit_bound_or_default(expr=node.default_value, name=name, type_param=node, key=id(node) + 1,
                                        scope_info="a TypeVar default")
        elif kind == "TypeVarTuple":
            self.visit_bound_or_default(expr=node.default_value, name=name, type_param=node, key=id(node),
                                        scope_info="a TypeVarTuple default")
        else:
            self.visit_bound_or_default(expr=node.default_value, name=name, type_param=node, key=id(node),
                                        scope_info="a ParamSpec default")
        return

    def visit_bound_or_default(self, expr: object, name: str, type_param: object, key: int,
                               scope_info: object) -> None:
        """
            symtable_visit_type_param_bound_or_default: visits a bound, a
            constraint tuple or a default in a type variable block.

            :param expr: The expression, or None.
            :param name: The type parameter's name.
            :param type_param: The type parameter.
            :param key: The block's id.
            :param scope_info: What the expression is, for errors.

            :raises: SyntaxError for the name __classdict__
        """
        if name == "__classdict__":
            error = self.error(msg="reserved name '%s' cannot be used for type parameter" % name,
                               loc=_loc(node=type_param))
            raise error
        if expr is not None:
            is_in_class = self.cur.can_see_class_scope
            self.enter_block(name=name, block_type=TYPE_TYPE_VARIABLE, key=key, loc=_loc(node=expr))
            self.cur.can_see_class_scope = is_in_class
            if is_in_class:
                self.add_def(name="__classdict__", flag=USE, loc=_loc(node=expr))
            self.cur.scope_info = scope_info
            self.visit_expr(node=expr)
            self.exit_block()
        return

    def visit_pattern(self, node: object) -> None:
        """
            symtable_visit_pattern.

            :param node: The pattern.
        """
        handler = self.pattern_handlers[type(node).__name__]
        handler(node=node)
        return

    def visit_patterns(self, patterns: list) -> None:
        """
            Visits patterns in order.

            :param patterns: The pattern nodes.
        """
        for pattern in patterns:
            self.visit_pattern(node=pattern)
        return

    def visit_match_value(self, node: object) -> None:
        """
            A value pattern.

            :param node: The MatchValue.
        """
        self.visit_expr(node=node.value)
        return

    def visit_match_sequence(self, node: object) -> None:
        """
            A sequence or or-pattern.

            :param node: The MatchSequence or MatchOr.
        """
        self.visit_patterns(patterns=node.patterns)
        return

    def visit_match_star(self, node: object) -> None:
        """
            A star pattern, which binds its name.

            :param node: The MatchStar.
        """
        if node.name is not None:
            self.add_def(name=node.name, flag=DEF_LOCAL, loc=_loc(node=node))
        return

    def visit_match_mapping(self, node: object) -> None:
        """
            A mapping pattern: the keys, the patterns, then the rest name.

            :param node: The MatchMapping.
        """
        self.visit_exprs(exprs=node.keys)
        self.visit_patterns(patterns=node.patterns)
        if node.rest is not None:
            self.add_def(name=node.rest, flag=DEF_LOCAL, loc=_loc(node=node))
        return

    def visit_match_class(self, node: object) -> None:
        """
            A class pattern.

            :param node: The MatchClass.
        """
        self.visit_expr(node=node.cls)
        self.visit_patterns(patterns=node.patterns)
        kwd_patterns = node.kwd_patterns
        for index in range(len(node.kwd_attrs)):
            self.check_name(name=node.kwd_attrs[index], loc=_loc(node=kwd_patterns[index]), ctx="Store")
        self.visit_patterns(patterns=kwd_patterns)
        return

    def visit_match_as(self, node: object) -> None:
        """
            A capture or as-pattern.

            :param node: The MatchAs.
        """
        if node.pattern is not None:
            self.visit_pattern(node=node.pattern)
        if node.name is not None:
            self.add_def(name=node.name, flag=DEF_LOCAL, loc=_loc(node=node))
        return

    def visit_params(self, params: list) -> None:
        """
            symtable_visit_params: binds parameters.

            :param params: The arg nodes.
        """
        for param in params:
            self.add_def(name=param.arg, flag=DEF_PARAM, loc=_loc(node=param))
        return

    def visit_arguments(self, args: object) -> None:
        """
            symtable_visit_arguments: binds the parameters of a function or
            lambda (positional, keyword-only, then *args and **kwargs).

            :param args: The arguments node.
        """
        self.visit_params(params=args.posonlyargs)
        self.visit_params(params=args.args)
        self.visit_params(params=args.kwonlyargs)
        if args.vararg is not None:
            self.add_def(name=args.vararg.arg, flag=DEF_PARAM, loc=_loc(node=args.vararg))
        if args.kwarg is not None:
            self.add_def(name=args.kwarg.arg, flag=DEF_PARAM, loc=_loc(node=args.kwarg))
        return

    def visit_annotation(self, annotation: object, key: int) -> None:
        """
            symtable_visit_annotation: the annotation of an annotated
            assignment, in the current block's annotation block. Module
            annotations, and class annotations in conditional code, use
            __conditional_annotations__.

            :param annotation: The annotation.
            :param key: The id of the annotation block, if it is new.
        """
        parent = self.cur
        # Annotations in function bodies are not evaluated.
        is_unevaluated = parent.type == TYPE_FUNCTION
        # Module annotations are always conditional: the module may run in
        # part only.
        is_conditional = parent.type == TYPE_MODULE or (parent.type == TYPE_CLASS and parent.in_conditional_block)
        if is_conditional and not parent.has_conditional_annotations:
            parent.has_conditional_annotations = True
            self.add_def(name="__conditional_annotations__", flag=USE, loc=_loc(node=annotation))
        if parent.annotation_block is None:
            self.enter_block(name="__annotate__", block_type=TYPE_ANNOTATION, key=key, loc=_loc(node=annotation))
            parent.annotation_block = self.cur
            if parent.type == TYPE_CLASS and not self.future_annotations:
                self.cur.can_see_class_scope = True
                self.add_def(name="__classdict__", flag=USE, loc=_loc(node=annotation))
        else:
            self.enter_existing_block(ste=parent.annotation_block, add_to_children=False)
        if is_unevaluated:
            self.cur.in_unevaluated_annotation = True
        self.visit_expr(node=annotation)
        if is_unevaluated:
            self.cur.in_unevaluated_annotation = False
        self.exit_block()
        return

    def visit_arg_annotations(self, params: list) -> None:
        """
            symtable_visit_argannotations: the annotations of parameters.

            :param params: The arg nodes.
        """
        for param in params:
            if param.annotation is not None:
                self.visit_expr(node=param.annotation)
        return

    def visit_annotations(self, node: object, args: object, returns: object) -> None:
        """
            symtable_visit_annotations: the annotations of a function, in
            the __annotate__ block made for each def.

            :param node: The FunctionDef or AsyncFunctionDef.
            :param args: Its arguments.
            :param returns: Its return annotation, or None.
        """
        is_in_class = self.cur.can_see_class_scope
        current_type = self.cur.type
        loc = _loc(node=node)
        self.enter_block(name="__annotate__", block_type=TYPE_ANNOTATION, key=id(args), loc=loc)
        if is_in_class or current_type == TYPE_CLASS:
            self.cur.can_see_class_scope = True
            self.add_def(name="__classdict__", flag=USE, loc=loc)
        self.visit_arg_annotations(params=args.posonlyargs)
        self.visit_arg_annotations(params=args.args)
        if args.vararg is not None and args.vararg.annotation is not None:
            self.visit_expr(node=args.vararg.annotation)
        if args.kwarg is not None and args.kwarg.annotation is not None:
            self.visit_expr(node=args.kwarg.annotation)
        self.visit_arg_annotations(params=args.kwonlyargs)
        if returns is not None:
            self.visit_expr(node=returns)
        self.exit_block()
        return

    # ----------------------------------------------------------------
    # Analysis

    def error_at_directive(self, ste: object, name: str, msg: str) -> None:
        """
            error_at_directive: raises an error of the analysis at the
            global or nonlocal declaration of a name.

            :param ste: The block.
            :param name: The name, as recorded.
            :param msg: The error.

            :raises: SyntaxError
        """
        if ste.directives is not None:
            for directive in ste.directives:
                if directive[0] == name:
                    error = self.error(msg=msg, loc=directive[1])
                    raise error
        msg = "BUG: internal directive bookkeeping broken"
        raise RuntimeError(msg)

    def analyze_name(self, ste: object, scopes: dict, name: str, flags: int, bound: object, local: set,
                     free: set, global_names: set, type_params: set, class_entry: object) -> None:
        """
            analyze_name: decides the scope of a name from its flags.

            :param ste: The block.
            :param scopes: The scopes decided so far, updated.
            :param name: The name.
            :param flags: Its flags.
            :param bound: The names bound in enclosing function scopes, or
                None at module level.
            :param local: The names bound in this block, updated.
            :param free: The free names, updated.
            :param global_names: The names declared global, updated.
            :param type_params: The type parameters in scope, updated.
            :param class_entry: The enclosing class block a block that can
                see class scope looks at, or None.

            :raises: SyntaxError for a bad global or nonlocal declaration
        """
        if (flags & DEF_GLOBAL) != 0:
            if (flags & DEF_NONLOCAL) != 0:
                self.error_at_directive(ste=ste, name=name, msg="name '%s' is nonlocal and global" % name)
            scopes[name] = GLOBAL_EXPLICIT
            global_names.add(name)
            if bound is not None:
                bound.discard(name)
            return
        if (flags & DEF_NONLOCAL) != 0:
            if bound is None:
                self.error_at_directive(ste=ste, name=name, msg="nonlocal declaration not allowed at module level")
            if name not in bound:
                self.error_at_directive(ste=ste, name=name, msg="no binding for nonlocal '%s' found" % name)
            if name in type_params:
                self.error_at_directive(ste=ste, name=name,
                                        msg="nonlocal binding not allowed for type parameter '%s'" % name)
            scopes[name] = FREE
            free.add(name)
            return
        if (flags & DEF_BOUND) != 0:
            scopes[name] = LOCAL
            local.add(name)
            global_names.discard(name)
            if (flags & DEF_TYPE_PARAM) != 0:
                type_params.add(name)
            else:
                type_params.discard(name)
            return
        # In a block that can see the class scope, a name the class binds
        # resolves in the class namespace and the globals only.
        if class_entry is not None:
            class_flags = class_entry.symbols.get(name, 0)
            if (class_flags & DEF_GLOBAL) != 0:
                scopes[name] = GLOBAL_EXPLICIT
                return
            if (class_flags & DEF_BOUND) != 0 and (class_flags & DEF_NONLOCAL) == 0:
                scopes[name] = GLOBAL_IMPLICIT
                return
        # A binding in an enclosing function makes the name free.
        if bound is not None and name in bound:
            scopes[name] = FREE
            free.add(name)
            return
        scopes[name] = GLOBAL_IMPLICIT
        return

    def inline_comprehension(self, ste: object, comp: object, scopes: dict, comp_free: set,
                             inlined_cells: set) -> None:
        """
            inline_comprehension: moves the names of an inlined
            comprehension into the enclosing block (PEP 709).

            :param ste: The enclosing block.
            :param comp: The comprehension's block, analyzed.
            :param scopes: The scopes of the enclosing block, updated.
            :param comp_free: The comprehension's free names, updated.
            :param inlined_cells: The cells of inlined comprehensions,
                updated.
        """
        removed = []
        for name, comp_flags in comp.symbols.items():
            # Skip the parameter .0.
            if (comp_flags & DEF_PARAM) != 0:
                continue
            scope = _scope_of(flags=comp_flags)
            only_flags = comp_flags & _FLAGS_MASK
            if scope == CELL or (only_flags & DEF_COMP_CELL) != 0:
                inlined_cells.add(name)
            existing = ste.symbols.get(name)
            # __class__, __classdict__ and __conditional_annotations__ are
            # not free through a class scope unless child scopes need them.
            if scope == FREE and ste.type == TYPE_CLASS and name in _CLASS_IMPLICIT_NAMES:
                scope = GLOBAL_IMPLICIT
                if not self.is_free_in_any_child(entry=comp, name=name):
                    comp_free.discard(name)
                removed.append(name)
            if existing is None:
                # A name new to the enclosing block.
                ste.symbols[name] = only_flags
                scopes[name] = scope
            else:
                # Propagate uses of enclosing bindings, but not class
                # locals, which comprehensions do not see.
                if (scope == FREE and ste.type != TYPE_CLASS and (comp_flags & USE) != 0
                        and (existing & USE) == 0):
                    ste.symbols[name] = existing | USE
                # A free name bound in the enclosing function becomes a
                # plain local, unless the comprehension's children need it.
                if (existing & DEF_BOUND) != 0 and ste.type != TYPE_CLASS:
                    if not self.is_free_in_any_child(entry=comp, name=name):
                        comp_free.discard(name)
        for name in removed:
            del comp.symbols[name]
        return

    def is_free_in_any_child(self, entry: object, name: str) -> bool:
        """
            is_free_in_any_child.

            :param entry: The block.
            :param name: The name.

            :returns: True if the name is free in a child of the block.
        """
        found = False
        for child in entry.children:
            flags = child.symbols.get(name, 0)
            if _scope_of(flags=flags) == FREE:
                found = True
                break
        return found

    def analyze_block(self, ste: object, bound: object, free: set, global_names: set, type_params: set,
                      class_entry: object) -> None:
        """
            analyze_block: decides the scopes of a block's names, then of
            its children's, and records them in its symbols.

            :param ste: The block.
            :param bound: The names bound in enclosing function scopes, or
                None for the module.
            :param free: The free names, updated with the block's.
            :param global_names: The names declared global in enclosing
                blocks.
            :param type_params: The type parameters in scope.
            :param class_entry: The class block it can see, or None.
        """
        local = set()
        scopes = {}
        new_global = set()
        new_free = set()
        new_bound = set()
        inlined_cells = set()
        is_class = ste.type == TYPE_CLASS
        # Class bindings are not visible in nested functions: the sets for
        # the children are made before the class's names are analyzed.
        if is_class:
            new_global |= global_names
            if bound is not None:
                new_bound |= bound
        for name, flags in ste.symbols.items():
            self.analyze_name(ste=ste, scopes=scopes, name=name, flags=flags, bound=bound, local=local, free=free,
                              global_names=global_names, type_params=type_params, class_entry=class_entry)
        if not is_class:
            if _is_function_like(block=ste):
                new_bound |= local
            if bound is not None:
                new_bound |= bound
            new_global |= global_names
        else:
            for name in _CLASS_IMPLICIT_NAMES:
                new_bound.add(name)
        children = ste.children
        for child in children:
            new_class_entry = None
            if child.can_see_class_scope:
                if is_class:
                    new_class_entry = ste
                elif class_entry is not None:
                    new_class_entry = class_entry
            # Comprehensions are inlined, except generator expressions and
            # those in annotation scopes nested in classes.
            inline_comp = (child.comprehension != _NO_COMPREHENSION and not child.generator
                           and not ste.can_see_class_scope)
            child_free = set(new_free)
            self.analyze_block(ste=child, bound=set(new_bound), free=child_free, global_names=set(new_global),
                               type_params=set(type_params), class_entry=new_class_entry)
            if inline_comp:
                self.inline_comprehension(ste=ste, comp=child, scopes=scopes, comp_free=child_free,
                                          inlined_cells=inlined_cells)
                child.comp_inlined = True
            new_free |= child_free
        # Splice the children of inlined comprehensions into the children.
        index = len(children) - 1
        while index >= 0:
            child = children[index]
            if child.comp_inlined:
                children[index:index + 1] = child.children
            index -= 1
        if _is_function_like(block=ste):
            self.analyze_cells(scopes=scopes, free=new_free, inlined_cells=inlined_cells)
        elif is_class:
            for name in _CLASS_IMPLICIT_NAMES:
                new_free.discard(name)
        self.update_symbols(symbols=ste.symbols, scopes=scopes, bound=bound, free=new_free,
                            inlined_cells=inlined_cells, class_flag=is_class or ste.can_see_class_scope)
        free |= new_free
        return

    def analyze_cells(self, scopes: dict, free: set, inlined_cells: set) -> None:
        """
            analyze_cells: a local name that a child uses as free, or a cell
            of an inlined comprehension, becomes a cell.

            :param scopes: The block's scopes, updated.
            :param free: The free names of its children, updated.
            :param inlined_cells: The cells of inlined comprehensions.
        """
        for name, scope in list(scopes.items()):
            if scope != LOCAL:
                continue
            if name not in free and name not in inlined_cells:
                continue
            scopes[name] = CELL
            free.discard(name)
        return

    def update_symbols(self, symbols: dict, scopes: dict, bound: object, free: set, inlined_cells: set,
                       class_flag: bool) -> None:
        """
            update_symbols: stores the scopes in the flags, and adds the
            free names of children that pass through the block.

            :param symbols: The block's symbols, updated.
            :param scopes: Their scopes.
            :param bound: The names bound in enclosing function scopes, or
                None.
            :param free: The free names of the children.
            :param inlined_cells: The cells of inlined comprehensions.
            :param class_flag: Whether the block is a class or sees one
                (DEF_FREE_CLASS).
        """
        for name, flags in list(symbols.items()):
            if name in inlined_cells:
                flags |= DEF_COMP_CELL
            symbols[name] = flags | (scopes[name] << SCOPE_OFF)
        free_flags = FREE << SCOPE_OFF
        for name in free:
            flags = symbols.get(name)
            if flags is not None:
                # A free name of a method that the class also binds or
                # uses.
                if class_flag:
                    symbols[name] = flags | DEF_FREE_CLASS
                continue
            if bound is not None and name not in bound:
                # A global.
                continue
            symbols[name] = free_flags
        return


# The signature and docstring are Argument Clinic's for the C function, so
# the parameters have no annotations and the docstring is CPython's one line.
def symtable(source, filename, startstr, /, *, module=None):
    """Return symbol and scope dictionaries used internally by compiler."""
    path = _fs_decode(filename=filename)
    if not isinstance(startstr, str):
        msg = "symtable() argument 3 must be str, not %s" % type(startstr).__name__
        raise TypeError(msg)
    if "\0" in startstr:
        msg = "embedded null character"
        raise ValueError(msg)
    text = _source_as_string(source=source)
    if startstr != "exec" and startstr != "eval" and startstr != "single":
        msg = "symtable() arg 3 must be 'exec' or 'eval' or 'single'"
        raise ValueError(msg)
    if module is not None and not isinstance(module, str):
        msg = "symtable() argument 'module' must be str or None, not %s" % _type_name(obj=module)
        raise TypeError(msg)
    tree = compile(text, path, startstr, _PYCF_ONLY_AST, dont_inherit=True, module=module)
    features, location = _future_features(mod=tree, filename=path)
    builder = _SymtableBuilder(filename=path, future_features=features, future_location=location)
    top = builder.build(mod=tree)
    entry = _new_entry(block=top)
    return entry


def __dir__() -> list:
    """
        dir() of the module: CPython's names (the helpers are private).

        :returns: The sorted names, with the module's dunders.
    """
    names = [name for name in globals() if name.startswith("__") and name.endswith("__")]
    names.extend(_PUBLIC_NAMES)
    names.sort()
    return names
