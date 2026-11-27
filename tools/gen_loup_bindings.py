"""
    Generates the Python bindings (glue) for a Loup module of plain public
    functions and classes, so Python code can import it
    (specs/loup-extensions.md, section 3.1).

    The module's public API comes from `loup doc <module> --format json`.
    Parameter defaults, constructors and whether a field is `var` or `let`
    come from the source, because loup-doc leaves them out. The glue is a
    Loup module whose `register(m: ExtModule)` registers every public
    function and class through the low-level interface (src/extapi.loup).

    Supported types: int, float, string, bool, Value, Option[T] and list[T]
    of the first four, the module's own public classes, and void results.
    Anything else is an error naming the declaration: a module is never
    bound in part.

    Usage: python3 tools/gen_loup_bindings.py SOURCE.loup LOUP_MODULE PYTHON_NAME OUTPUT.loup
"""

import json
import os
import re
import subprocess
import sys


SCALARS = {
    "int": ("intArg", "intsArg", "VInt(i_ = {})", "intList"),
    "float": ("floatArg", "floatsArg", "VFloat(f_ = {})", "floatList"),
    "string": ("strArg", "strsArg", "VStr(s_ = {})", "strList"),
    "bool": ("boolArg", "boolsArg", "VBool(b_ = {})", "boolList"),
}


class BindingError(Exception):
    """
        A declaration the generator cannot bind.
    """


def find_loup() -> str:
    """
        Finds the loup driver: $LOUP, else `loup` on PATH.

        :returns: The path of the loup driver.
        :raises: BindingError
    """
    loup = os.environ.get("LOUP", "")
    if loup != "":
        return loup
    for directory in os.environ.get("PATH", "").split(os.pathsep):
        candidate = os.path.join(directory, "loup")
        if os.path.isfile(candidate) is True:
            return candidate
    err_msg = "gen_loup_bindings: no loup: set $LOUP to the self-hosted loup driver or put it on PATH"
    raise BindingError(err_msg)


def loup_api(source: str) -> dict:
    """
        Reads a module's public API with loup-doc.

        :param source: The Loup source file.

        :returns: loup-doc's JSON document.
        :raises: BindingError
    """
    loup = find_loup()
    proc = subprocess.run([loup, "doc", source, "--format", "json"], capture_output=True, text=True)
    if proc.returncode != 0:
        err_lines = ["gen_loup_bindings: loup doc failed on " + source]
        err_lines.append(proc.stderr.strip())
        err_msg = os.linesep.join(err_lines)
        raise BindingError(err_msg)
    api = json.loads(proc.stdout)
    return api


def split_top(text: str) -> list:
    """
        Splits text at commas that are not inside brackets or parentheses.

        :param text: A parameter list or type argument list.

        :returns: The stripped pieces (none when text is blank).
    """
    pieces = []
    depth = 0
    start = 0
    for i, ch in enumerate(text):
        if ch in "([":
            depth = depth + 1
        elif ch in ")]":
            depth = depth - 1
        elif ch == "," and depth == 0:
            pieces.append(text[start:i].strip())
            start = i + 1
    last = text[start:].strip()
    if last != "":
        pieces.append(last)
    return pieces


def parse_params(text: str, where: str) -> list:
    """
        Parses a Loup parameter list.

        :param text: The text between the parentheses.
        :param where: The declaration, for error messages.

        :returns: A list of (name, type, default or None) tuples.
        :raises: BindingError
    """
    params = []
    for piece in split_top(text=text):
        m = re.fullmatch(r"(?:(\w+)\s+)?(\w+)\s*:\s*(.+?)(?:\s*=\s*(.+))?", piece)
        if m is None:
            err_msg = "gen_loup_bindings: cannot read parameter '" + piece + "' of " + where
            raise BindingError(err_msg)
        verb, name, typ, default = m.group(1), m.group(2), m.group(3).strip(), m.group(4)
        if verb is not None:
            err_msg = "gen_loup_bindings: parameter '" + name + "' of " + where + " has the verb '" + verb + "'; only borrowed parameters can be bound"
            raise BindingError(err_msg)
        params.append((name, typ, default))
    return params


def python_default(default: str, where: str) -> str:
    """
        Turns a Loup default value into the Python literal of a parameter spec.

        :param default: The Loup default expression.
        :param where: The declaration, for error messages.

        :returns: The Python literal.
        :raises: BindingError
    """
    text = default.strip()
    if text == "true":
        return "True"
    if text == "false":
        return "False"
    if text == "None":
        return "None"
    if re.fullmatch(r"-?\d+", text) is not None:
        return text
    if re.fullmatch(r"-?\d+\.\d*(e-?\d+)?|-?\d+e-?\d+", text) is not None:
        return text
    if re.fullmatch(r'"[^"\\]*"', text) is not None:
        return text
    err_msg = "gen_loup_bindings: the default '" + text + "' of " + where + " is not a literal the bindings can pass"
    raise BindingError(err_msg)


def block_end(source: str, open_at: int) -> int:
    """
        Finds the brace that closes the block opened at open_at.

        :param source: The source text.
        :param open_at: The index of the opening brace.

        :returns: The index of the closing brace.
    """
    depth = 0
    i = open_at
    while i < len(source):
        ch = source[i]
        if ch == "{":
            depth = depth + 1
        elif ch == "}":
            depth = depth - 1
            if depth == 0:
                return i
        elif ch == '"':
            i = i + 1
            while i < len(source) and source[i] != '"':
                if source[i] == "\\":
                    i = i + 1
                i = i + 1
        elif ch == "#":
            while i < len(source) and source[i] != "\n":
                i = i + 1
        i = i + 1
    return len(source)


def class_bodies(source: str) -> dict:
    """
        Finds the body text of each public class.

        :param source: The source text.

        :returns: A dict from class name to (start, end) of its body.
    """
    bodies = {}
    for m in re.finditer(r"^pub class (\w+)[^{]*\{", source, re.M):
        open_at = m.end() - 1
        bodies[m.group(1)] = (open_at, block_end(source=source, open_at=open_at))
    return bodies


def find_signature(text: str, name: str, where: str) -> str:
    """
        Finds the parameter text of `func name(...)` (or `new(...)` when name is "new").

        :param text: The text to search: the module outside classes, or a class body.
        :param name: The function name, or "new".
        :param where: The declaration, for error messages.

        :returns: The text between the parentheses.
        :raises: BindingError
    """
    if name == "new":
        pattern = r"^\s*new\s*\("
    else:
        pattern = r"\bfunc\s+" + re.escape(name) + r"\s*\("
    m = re.search(pattern, text, re.M)
    if m is None:
        err_msg = "gen_loup_bindings: cannot find the source of " + where
        raise BindingError(err_msg)
    start = m.end()
    depth = 1
    i = start
    while i < len(text) and depth > 0:
        if text[i] == "(":
            depth = depth + 1
        elif text[i] == ")":
            depth = depth - 1
        i = i + 1
    params_text = text[start:i - 1]
    return params_text


def signature_result(signature: str) -> str:
    """
        Reads the result type of a loup-doc signature such as "area(w: float): float".

        :param signature: The loup-doc signature.

        :returns: The result type, "void" when there is none.
    """
    depth = 0
    close_at = -1
    for i, ch in enumerate(signature):
        if ch == "(":
            depth = depth + 1
        elif ch == ")":
            depth = depth - 1
            if depth == 0:
                close_at = i
                break
    rest = signature[close_at + 1:].strip()
    result = "void"
    if rest.startswith(":"):
        result = rest[1:].strip()
    return result


class Glue:
    """
        Builds the glue module's text for one Loup module.
    """

    def __init__(self, python_name: str, classes: list):
        self.python_name = python_name
        self.classes = classes
        self.lines = []

    def qual(self, cls: str) -> str:
        """
            The Python qualified name of one of the module's classes.

            :param cls: The Loup class name.

            :returns: "python_name.Class".
        """
        result = self.python_name + "." + cls
        return result

    def arg_expr(self, typ: str, k: int, where: str) -> tuple:
        """
            The Loup expression that converts argument k to typ.

            :param typ: The Loup parameter type.
            :param k: The argument index.
            :param where: The declaration, for error messages.

            :returns: (local type, expression).
            :raises: BindingError
        """
        if typ in SCALARS:
            result = (typ, "c." + SCALARS[typ][0] + "(" + str(k) + ")")
            return result
        if typ == "Value":
            result = ("Value", "c.arg(" + str(k) + ")")
            return result
        m = re.fullmatch(r"list\[(\w+)\]", typ)
        if m is not None and m.group(1) in SCALARS:
            result = (typ, "c." + SCALARS[m.group(1)][1] + "(" + str(k) + ")")
            return result
        m = re.fullmatch(r"Option\[(\w+)\]", typ)
        if m is not None and m.group(1) in SCALARS:
            inner = "c." + SCALARS[m.group(1)][0] + "(" + str(k) + ")"
            result = (typ, "if (c.isNone(" + str(k) + ")) { None } else { Some(" + inner + ") }")
            return result
        if typ in self.classes:
            result = (typ, "(c.objArg(" + str(k) + ', "' + self.qual(cls=typ) + '") as ' + holder_name(cls=typ) + ").o")
            return result
        err_msg = "gen_loup_bindings: " + where + " takes a '" + typ + "', which the bindings cannot convert"
        raise BindingError(err_msg)

    def result_lines(self, typ: str, expr: str, where: str, indent: str) -> list:
        """
            Lines that evaluate expr and return it as a Python value.

            :param typ: The Loup result type.
            :param expr: The call expression.
            :param where: The declaration, for error messages.
            :param indent: The indentation of the lines.

            :returns: The lines.
            :raises: BindingError
        """
        if typ == "void":
            result = [indent + expr + ";", indent + "return Value.VNone;"]
            return result
        if typ in SCALARS:
            result = [indent + "let r: " + typ + " = " + expr + ";",
                      indent + "return Value." + SCALARS[typ][2].format("r") + ";"]
            return result
        if typ == "Value":
            result = [indent + "return " + expr + ";"]
            return result
        m = re.fullmatch(r"list\[(\w+)\]", typ)
        if m is not None and m.group(1) in SCALARS:
            result = [indent + "let r: " + typ + " = " + expr + ";",
                      indent + "return c." + SCALARS[m.group(1)][3] + "(r);"]
            return result
        m = re.fullmatch(r"Option\[(\w+)\]", typ)
        if m is not None and m.group(1) in SCALARS:
            result = [indent + "let r: " + typ + " = " + expr + ";",
                      indent + "match r {",
                      indent + "    Some(x) => { return Value." + SCALARS[m.group(1)][2].format("x") + "; },",
                      indent + "    None => { return Value.VNone; },",
                      indent + "}"]
            return result
        if typ in self.classes:
            result = [indent + "let r: " + typ + " = " + expr + ";",
                      indent + 'return c.wrap("' + self.qual(cls=typ) + '", ' + holder_name(cls=typ) + "(r));"]
            return result
        err_msg = "gen_loup_bindings: " + where + " returns a '" + typ + "', which the bindings cannot convert"
        raise BindingError(err_msg)

    def call_body(self, params: list, call_prefix: str, result: str, where: str, self_line: str) -> list:
        """
            The body of one registered closure: convert, call, convert back.

            :param params: The (name, type, default) parameters.
            :param call_prefix: The callee, such as "area" or "o.norm".
            :param result: The Loup result type.
            :param where: The declaration, for error messages.
            :param self_line: The line that fetches the Loup object ("" for a function).

            :returns: The lines.
        """
        indent = "        "
        lines = []
        if self_line != "":
            lines.append(indent + self_line)
        names = []
        for k, (name, typ, default) in enumerate(params):
            local_type, expr = self.arg_expr(typ=typ, k=k, where=where)
            lines.append(indent + "let a" + str(k) + ": " + local_type + " = " + expr + ";")
            names.append("a" + str(k))
        call = call_prefix + "(" + ", ".join(names) + ")"
        lines.extend(self.result_lines(typ=result, expr=call, where=where, indent=indent))
        return lines


def holder_name(cls: str) -> str:
    """
        The generated holder class that carries an instance of cls as an
        ExtObject (values.loup), so the bound class needs no marker.

        :param cls: The Loup class name.

        :returns: The holder class name.
    """
    name = "ExtHolder" + cls
    return name


def holder_lines(cls: str) -> list:
    """
        The declaration of the holder class for cls.

        :param cls: The Loup class name.

        :returns: The lines.
    """
    holder = holder_name(cls=cls)
    lines = [
        "## Carries a " + cls + " behind a Python instance.",
        "pub class " + holder + " : ExtObject {",
        "    pub let o: " + cls + ";",
        "",
        "    new(o: " + cls + ") {",
        "        this.o = o;",
        "    }",
        "}",
        "",
    ]
    return lines


def spec_list(params: list, where: str) -> str:
    """
        The ExtParams spec for a parameter list, as Loup list text.

        :param params: The (name, type, default) parameters.
        :param where: The declaration, for error messages.

        :returns: Text such as ["w", "h=1.0"].
    """
    items = []
    for name, typ, default in params:
        if default is None:
            items.append('"' + name + '"')
        else:
            literal = python_default(default=default, where=where)
            items.append('"' + name + "=" + literal.replace('"', "'") + '"')
    text = "[" + ", ".join(items) + "]"
    return text


def loup_string(text: str) -> str:
    """
        Encodes text as a Loup string literal.

        :param text: The text.

        :returns: The literal.
    """
    escaped = text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
    literal = '"' + escaped + '"'
    return literal


def doc_above(text: str, pattern: str) -> str:
    """
        The doc comment of a declaration: the `##` lines directly above it.
        (loup-doc's JSON attaches the module's doc comment to the first
        function, so the generator reads docs from the source.)

        :param text: The text that holds the declaration.
        :param pattern: A regular expression matching the declaration line.

        :returns: The doc text ("" when there is none).
    """
    m = re.search(pattern, text, re.M)
    if m is None:
        return ""
    before = text[:m.start()].splitlines()
    lines = []
    for line in reversed(before):
        stripped = line.strip()
        if stripped.startswith("##"):
            lines.insert(0, stripped[2:].strip())
            continue
        break
    if len(lines) > 0 and len(before) > len(lines):
        above = before[len(before) - len(lines) - 1].strip()
        if above.startswith("@mode"):
            return ""
    doc = " ".join(lines)
    return doc


def module_doc(source: str) -> str:
    """
        The module's doc comment: the `##` lines before its first declaration.

        :param source: The source text.

        :returns: The doc text ("" when there is none).
    """
    lines = []
    for line in source.splitlines():
        stripped = line.strip()
        if stripped.startswith("@mode") or stripped == "":
            if len(lines) > 0 and stripped == "":
                break
            continue
        if stripped.startswith("##"):
            lines.append(stripped[2:].strip())
            continue
        break
    doc = " ".join(lines)
    return doc


def generate(source_path: str, loup_module: str, python_name: str) -> str:
    """
        Generates the glue module for one Loup module.

        :param source_path: The Loup source file.
        :param loup_module: The dotted module name the glue imports it by.
        :param python_name: The Python module name.

        :returns: The glue module's text.
        :raises: BindingError
    """
    api = loup_api(source=source_path)
    shown_path = os.path.relpath(source_path, os.getcwd())
    if shown_path.startswith(".."):
        shown_path = os.path.basename(source_path)
    with open(source_path, encoding="utf-8") as fh:
        source = fh.read()
    bodies = class_bodies(source=source)
    outside = source
    for start, end in sorted(bodies.values(), reverse=True):
        outside = outside[:start] + "{}" + outside[end + 1:]
    classes = [t["name"] for t in api.get("types", []) if t.get("kind") == "class"]
    glue = Glue(python_name=python_name, classes=classes)
    imports = []
    out = []
    out.append("pub safe func register(m: ExtModule): void {")
    out.append("    let mm = m;")
    doc = module_doc(source=source)
    if doc != "":
        out.append("    mm.setDoc(" + loup_string(text=doc) + ");")
    for fn in api.get("functions", []):
        name = fn["name"]
        where = "function " + name
        params = parse_params(text=find_signature(text=outside, name=name, where=where), where=where)
        result = signature_result(signature=fn["signature"])
        imports.append(name)
        fdoc = doc_above(text=outside, pattern=r"^pub\s+(?:safe\s+)?func\s+" + re.escape(name) + r"\s*\(")
        opener = "    mm.function("
        if fdoc != "":
            opener = "    let f_" + name + " = mm.function("
        out.append(opener + loup_string(text=name) + ", " + spec_list(params=params, where=where) + ", func(c: ExtCall): Value {")
        out.extend(glue.call_body(params=params, call_prefix=name, result=result, where=where, self_line=""))
        out.append("    });")
        if fdoc != "":
            out.append("    f_" + name + ".setDoc(" + loup_string(text=fdoc) + ");")
    for t in api.get("types", []):
        if t.get("kind") != "class":
            err_msg = "gen_loup_bindings: " + t.get("kind", "?") + " " + t.get("name", "?") + " cannot be bound; only classes and functions"
            raise BindingError(err_msg)
        cls = t["name"]
        imports.append(cls)
        start, end = bodies[cls]
        body = source[start:end]
        where = "class " + cls
        ctor_params = []
        if re.search(r"^\s*new\s*\(", body, re.M) is not None:
            ctor_params = parse_params(text=find_signature(text=body, name="new", where=where + " constructor"), where=where + " constructor")
        tvar = "t_" + cls
        out.append("    let " + tvar + " = mm.newType(" + loup_string(text=cls) + ", " + spec_list(params=ctor_params, where=where) + ", func(c: ExtCall): ExtObject {")
        names = []
        for k, (pname, ptyp, pdefault) in enumerate(ctor_params):
            local_type, expr = glue.arg_expr(typ=ptyp, k=k, where=where + " constructor")
            out.append("        let a" + str(k) + ": " + local_type + " = " + expr + ";")
            names.append("a" + str(k))
        out.append("        return " + holder_name(cls=cls) + "(" + cls + "(" + ", ".join(names) + "));")
        out.append("    });")
        out.append("    let tt_" + cls + " = " + tvar + ";")
        tref = "tt_" + cls
        tdoc = doc_above(text=source, pattern=r"^pub\s+class\s+" + re.escape(cls) + r"\b")
        if tdoc != "":
            out.append("    " + tref + ".setDoc(" + loup_string(text=tdoc) + ");")
        for member in t.get("members", []):
            kind = member.get("kind")
            code = member.get("code", "")
            if kind == "field":
                fm = re.fullmatch(r"(\w+)\s*:\s*(.+)", code)
                fname, ftyp = fm.group(1), fm.group(2).strip()
                fwhere = "field " + cls + "." + fname
                decl = re.search(r"\bpub\s+(var|let)\s+" + re.escape(fname) + r"\b", body)
                writable = decl is not None and decl.group(1) == "var"
                getter = glue.result_lines(typ=ftyp, expr="o." + fname, where=fwhere, indent="        ")
                out.append("    " + tref + (".attribute(" if writable is True else ".readonly(") + loup_string(text=fname) + ", func(c: ExtCall): Value {")
                out.append("        let o = (c.obj() as " + holder_name(cls=cls) + ").o;")
                out.extend(getter)
                if writable is True:
                    local_type, expr = glue.arg_expr(typ=ftyp, k=0, where=fwhere)
                    out.append("    }, func(c: ExtCall): Value {")
                    out.append("        let o = (c.obj() as " + holder_name(cls=cls) + ").o;")
                    out.append("        let v: " + local_type + " = " + expr + ";")
                    out.append("        o." + fname + " = v;")
                    out.append("        return Value.VNone;")
                out.append("    });")
            elif kind == "method":
                mm = re.match(r"(\w+)\s*\(", code)
                mname = mm.group(1)
                mwhere = "method " + cls + "." + mname
                params = parse_params(text=find_signature(text=body, name=mname, where=mwhere), where=mwhere)
                result = signature_result(signature=code)
                out.append("    " + tref + ".method(" + loup_string(text=mname) + ", " + spec_list(params=params, where=mwhere) + ", func(c: ExtCall): Value {")
                out.extend(glue.call_body(params=params, call_prefix="o." + mname, result=result, where=mwhere, self_line="let o = (c.obj() as " + holder_name(cls=cls) + ").o;"))
                out.append("    });")
    out.append("}")
    header = [
        "@mode(host.native)",
        "",
        "## Python bindings for " + loup_module + " as the module " + python_name + ".",
        "## Generated by tools/gen_loup_bindings.py from " + shown_path + "; do not edit.",
        "",
        "from extapi import (ExtModule, ExtCall);",
        "from values import (Value, ExtObject);",
        "from " + loup_module + " import (" + ", ".join(imports) + ");",
        "",
    ]
    holders = []
    for cls in classes:
        holders.extend(holder_lines(cls=cls))
    text = os.linesep.join(header + holders + out) + os.linesep
    return text


def main() -> int:
    """
        Command-line entry point.

        :returns: The process exit status.
    """
    if len(sys.argv) != 5:
        print(__doc__.strip().splitlines()[-1].strip(), file=sys.stderr)
        return 2
    source_path, loup_module, python_name, output = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
    try:
        text = generate(source_path=source_path, loup_module=loup_module, python_name=python_name)
    except BindingError as e:
        print(str(e), file=sys.stderr)
        return 1
    with open(output, "w", encoding="utf-8") as fh:
        fh.write(text)
    print("wrote " + output)
    return 0


if __name__ == "__main__":
    status = main()
    sys.exit(status)
