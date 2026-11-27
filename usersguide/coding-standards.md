# Coding standards

This repository has three kinds of code, with different rules:

- **Loup code**: the interpreter, in `src/`.
- **Python library code**: the modules in `lib/`, run by loup-python.
- **Python tooling**: the scripts in `tools/`, run by CPython.

## Loup code (`src/`)

### Files and names

- Every file is `@mode(host.native)` with a `.loup` extension, and starts
  with a `##` comment saying what the file holds and, for the interpreter
  layers, where it sits in the chain
  `PyRuntime -> TypeMethods -> Builtins -> Interp`.
- Classes are `PascalCase`. Python object classes start with `Py`
  (`PyList`, `PyClass`).
- Functions and methods are `camelCase`.
- Constants are `UPPER_SNAKE` with a prefix that names the group:
  - `BK_` builtin class kinds;
  - `OP_`, `CMP_`, `UOP_` operators;
  - `SC_` scope kinds;
  - `OPC_`, `FB_` bytecode opcodes and compiler block kinds
    (compiler.loup);
  - `RXF_`, `OPC_`, `AS_`, `CAT_`, `LK_` regex flags, opcodes, assertions,
    character categories and lookaround bits.
- Enum payload field names end in `_` (`VInt(i_: int)`), and locals never
  do. This works around a Loup bug ([loup-notes.md](loup-notes.md) #1).
- Don't name a method after a Loup builtin (`str`, `repr`, `print`, …), or
  name a class `Runtime` (loup-notes #6 and #7).

### Documentation

- Give every `pub` function, method and class a `##` comment that says what
  it does, in Python terms where that helps (`## d.get(k) for Value
  dicts`).
- Comment workarounds where they happen, and point to the numbered entry
  in loup-notes.md.

### Python semantics

- Raise Python exceptions with `this.raiseErr("TypeError", msg)` or
  `this.typeError(msg)`, using CPython's exact message. Look the message up
  with `python3 -c` instead of guessing.
- `getAttrOpt` and similar lookups return `Option`. Don't raise for an
  absent attribute until the caller needs the error (`attrError`).
- Look up values in a `dict[string, Value]` with `vget(d, k)`, not
  `d.get(k)` (loup-notes #8).
- Throw Loup exceptions by constructing them in the `throw` statement:
  `throw SyntaxErr(msg, line);` (loup-notes #2).

### Mutation and arithmetic

- Interpreter methods are `pub safe modifier func`.
- Object classes in values.loup expose `modifier` setters
  (`setAttr`, `setMro`, …) rather than public `var` fields that are
  assigned from outside.
- Integer arithmetic must not overflow unless that is intended. Mark
  functions that wrap on purpose with `@overflowWrapping`, and say why in
  their comment.

### Performance

- Keep hot functions small. Handle the common case and delegate the rest to
  a `*Slow` function.
- Split long `if (name == ...)` chains into numbered chunks with a `dsp*`
  table of 10 to 25 names per chunk (see
  [architecture.md](architecture.md)).
- Don't copy lists you only read. Index through the field
  (`this.prog.code[pc]`) instead of `let code = this.prog.code;`.
- Measure hot-path changes on a 100,000-iteration loop, on both toolchains.

**Spell dict membership `contains_key`.** `containsKey` is a documented
alias, but Loup's release analysis treats `containsKey(s)` and
`contains(s)` on a string as an escape and accepts only `contains_key`
(usersguide/loup-notes.md #24).

## Python library code (`lib/`)

Library modules are ports of CPython's standard library (3.15 is the target), and Python
programs depend on their exact API. The rule:

- **The public API follows the standard library.** That covers module,
  class, function and parameter names, signatures (positional parameters,
  `*args`), dunder methods, decorators, return values, exception types and
  messages, and the module layout (one module holding many classes). This
  is the documented exception to the standards below. A lowercase class
  `deque`, `@property`, `@classmethod` and positional calls such as
  `cls(it)` are required, not style lapses.
- **Everything else follows the Python standards below.** That covers
  helper functions, local variables, control flow, docstrings and comments.
  Private helpers (`_check_methods`, `_compute_abstracts`) get type hints,
  Sphinx docstrings, explicit returns and named-argument calls.

Other rules for `lib/`:

- Start each module with a docstring naming the CPython module it follows,
  and stating what is missing or different.
- Keep imports minimal at module level. Every module is parsed on every run
  that imports it (about 0.3 ms per line), so a heavy dependency belongs
  inside the function that needs it or behind a module `__getattr__`
  (`collections` loads `UserDict` that way).
- After any change, run `python3 tools/embed_pylib.py`.
- Record anything that still differs from CPython in
  `specs/python-subset.md`.

## Python tooling (`tools/`)

Tools follow the standards fully. They are summarized here from the
workspace `CLAUDE.md`, which is authoritative:

- Names are `snake_case` for functions and variables, and PascalCase
  without underscores for classes.
- Every parameter has a type hint, and every function has an annotated
  return type.
- Every function except generators ends with an explicit `return`. Assign
  the value to a local first, and use a standalone `return` for void
  functions.
- No compound returns or nested calls: expand intermediate values into
  named variables.
- No semicolons.
- No truthy shortcuts. Write `if items is not None:` and then
  `if len(items) > 0:`.
- Never use a mutable default. Use `None` and create the value inside the
  function.
- Pass named parameters by name: `run_script(command=cmd, timeout=60)`.
- Write Sphinx docstrings: the description starts on the second line and
  is indented four spaces, followed by `:param name:`, `:returns:` and
  `:raises:`.
- Build multiline error messages from a list of lines joined with
  `os.linesep.join`, and assign the result to a variable before raising.
- Use decorators only for metadata or registration.
- Catch exceptions only to recover or to add context. Otherwise let them
  propagate.
