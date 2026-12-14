# AGENTS.md

loup-python is a Python 3 interpreter written in Loup, built as a native
executable. It compiles to bytecode after CPython's design and runs it on a
VM, falls back to a tree-walking evaluator for what the compiler does not
cover yet, and runs generators as paused bytecode frames. It covers a large
subset of the language, the builtin types and part of the standard library.
Its output is checked line for line against CPython.

## Read first

| Document | What it covers |
|---|---|
| [README.md](README.md) | What works, what doesn't, quick start, performance |
| [specs/python-subset.md](specs/python-subset.md) | The supported language and library, and every known deviation from CPython. This is the contract: keep it true |
| [specs/stdlib-plan.md](specs/stdlib-plan.md) | The plan for the full CPython 3.15 standard library: approach, milestones, C-module work list, Loup prerequisites |
| [specs/stdlib-modules.md](specs/stdlib-modules.md) | Status of each of the 192 public stdlib modules and the milestone that unlocks it |
| [specs/cpython-tests.md](specs/cpython-tests.md) | CPython's own test suite on loup-python, module by module, against CPython 3.15 |
| [specs/loup-extensions.md](specs/loup-extensions.md) | Loup extension modules: how Python code calls Loup code |
| [usersguide/architecture.md](usersguide/architecture.md) | How the interpreter is organized and how to add a builtin, a method or a module |
| [usersguide/loup-notes.md](usersguide/loup-notes.md) | Loup toolchain bugs and costs that shape this code. Read it before changing Loup code |
| [usersguide/testing.md](usersguide/testing.md) | Golden tests, differential probes and regex fuzzing |
| [usersguide/coding-standards.md](usersguide/coding-standards.md) | Standards for the Loup and Python code here |

## Toolchain

- The self-hosted Loup 1.35.0 toolchain (the `loup` driver with
  `loup-build` and `loup-llvm`) is the baseline; `~/.loup/bin/loup` is
  that driver (installed from Loup's main branch on 2026-12-03). Never build
  or run loup-python with Stage0 (`loup-bootstrap`). Every change must build
  natively (`tools/build_native.sh`) and pass the golden tests both natively
  and under `loup run`.
- On macOS, build with `SDKROOT` set to the 26.5 SDK and `LOUP_CLANG` to
  Homebrew's clang (the macOS 27 SDK's stubs need a newer linker; see
  usersguide/loup-notes.md #31, which also lists the workarounds for the
  current loup-llvm's `E_OWN_UNKNOWN_TYPE` errors).
- Integer arithmetic traps on overflow, so mark deliberate wrapping with
  `@overflowWrapping`.
- The language target is the latest stable CPython, 3.15
  (`uv python find 3.15`); check new behavior against it. The golden
  expected outputs are recorded from CPython 3.15 (`tests/run.sh --regen`
  finds it with uv, or set `$PYTHON`).

## Everyday commands

```sh
tools/build_native.sh                   # build build/loup-python ($LOUP picks the loup driver)
bin/loup-python script.py args          # run a script (native build when fresh, else loup run)
loup run src/main.loup script.py args   # interpret the sources
python3 tools/embed_pylib.py            # REQUIRED after any edit under lib/
python3 tools/gen_extensions.py         # REQUIRED after editing src/ext/extensions.txt or a bindings module's API
python3 tools/gen_ast.py                # regenerate lib/_ast.py from CPython 3.15's _ast (then embed_pylib.py)
python3 tools/install_stdlib.py         # copy CPython 3.15's library to build/lib/loup-python3.15 (imports search it after lib/)
python3 tools/gen_astcodec.py           # REQUIRED after editing src/ast.loup: regenerates src/astcodec.loup (the module cache's codec)
python3 tools/gen_opcode.py             # regenerate lib/_opcode.py from CPython 3.15's _opcode (then embed_pylib.py)
python3.15 tools/gen_unicodedata.py     # regenerate src/unidata.loup (unicodedata's tables) from CPython 3.15's unicodedata
python3 tools/install_stdlib.py --tests-from <Python-3.15.x>/Lib   # add CPython's test suite to build/lib
python3 tools/run_cpython_tests.py --baseline   # run CPython's tests on loup-python; writes specs/cpython-tests.md
python3 tools/stdlib_survey.py          # regenerate specs/stdlib-modules.md (needs CPython 3.15 and a native build)
tests/run.sh --bin build/loup-python    # golden tests on the native build (all must pass)
tests/run.sh --loup /path/to/loup       # the same under `loup run`
LOUP_PYTHON_VM=0 tests/run.sh --bin build/loup-python   # with the VM off
tests/run.sh --regen case_name          # record expected output for a new case
python3 tools/fuzz_regex.py --seed 1    # after changes to src/regex.loup or lib/re
python3.15 tools/xml_fuzz.py            # after changes to src/data/xmlparser.loup, src/ext/loupxml.loup or lib/pyexpat.py
python3.15 tools/csv_fuzz.py --seed 1   # after changes to lib/_csv.py
python3 tools/bench_compare.py --rustpython PATH   # time loup-python against CPython 3.15 (and RustPython); prints a markdown table
loup check                              # type-check the project (run in the repo root)
```

`src/pylib.loup` is generated from `lib/` by `tools/embed_pylib.py`. Never
edit it by hand, and regenerate it whenever `lib/` changes: the interpreter
only sees the embedded copy. `lib/_ast.py` is generated too, by
`tools/gen_ast.py`, `lib/_opcode.py` by `tools/gen_opcode.py`, `src/astcodec.loup` by
`tools/gen_astcodec.py`, and `src/unidata.loup` by `tools/gen_unicodedata.py`. `specs/cpython-tests.md` is written by `tools/run_cpython_tests.py`. Likewise `src/ext/registry.loup` and
`src/ext/glue_*.loup` are generated by `tools/gen_extensions.py`
(specs/loup-extensions.md).

## Layout

```text
src/        the interpreter (Loup); main.loup is the entry point, compiler.loup the bytecode compiler
src/ext/    Loup extension modules (Python-importable Loup), extensions.txt, the generated registry and glue
lib/        library modules written in Python, embedded into src/pylib.loup
tools/      build_native.sh; embed_pylib.py, gen_extensions.py, gen_loup_bindings.py, gen_ast.py, gen_astcodec.py, gen_opcode.py, gen_unicodedata.py, install_stdlib.py, run_cpython_tests.py, stdlib_survey.py, fuzz_regex.py, xml_fuzz.py, csv_fuzz.py (Python, run with python3)
tests/      golden tests: cases/*.py, expected/*.out, run.sh; cases/support/ holds imported helpers and pure-Python twins of the test extensions
bin/        loup-python launcher
build/      the native executable and CPython's library for it, build/lib/loup-python3.15 (not checked in)
specs/      the supported subset and its deviations, the stdlib plan and status, the Loup extension design
usersguide/ architecture, Loup notes, testing, coding standards
```

## Working rules

- **Match CPython.** When behavior differs, fix it, or record the difference
  in section 6 (Deviations) of `specs/python-subset.md`. Check claims with a
  differential probe: run the same script under CPython 3.15 and
  loup-python and diff the output (see testing.md).
- **Add a golden test** for each new feature or fixed bug, and record its
  expected output with `tests/run.sh --regen <case>` (CPython 3.15).
- **Update the README** module table and the spec when you add a module or a
  feature.
- **Mind the cost model.** Under `loup run`, a Loup call costs time in
  proportion to the callee's whole body, and method dispatch slows with
  class depth. Keep hot functions small and split long `if` chains into
  dispatch chunks (see loup-notes.md and architecture.md). Native builds
  are 100 to 300 times faster, so measure there too.
- **No `gen func`.** loup-llvm cannot lower `yield`. Python generators are
  bytecode frames (architecture.md, "Generators").
- **Mind startup.** A library module is parsed from source on its first
  import (about 4 µs per line natively) and read from its cache file in
  `__pycache__` after that, but running its body costs every time. Don't
  add imports to commonly used modules without measuring; load rarely used
  parts lazily (see how `zlib` computes `__version__` in a module
  `__getattr__`).

## Coding standards

The Python files (`lib/`, `tools/`) follow the Python standards in
`~/ccai/repos/components/CLAUDE.md`, summarized in
[usersguide/coding-standards.md](usersguide/coding-standards.md):

- type hints, Sphinx docstrings and an explicit `return` everywhere;
- return values assigned to a variable first;
- no truthy shortcuts and no semicolons;
- named arguments passed by name;
- multiline error messages built with `os.linesep.join`.

**Stdlib exception.** Library modules must keep the names, signatures,
module layout and decorators of the CPython standard library, because Python
programs depend on them. That covers lowercase class names such as `deque`
and `defaultdict`, `@property` and `@classmethod`, positional parameters,
dunder methods, and one module holding many classes. Where a stdlib
signature conflicts with the standards, follow the standard library.

## License

loup-python is a derivative of Python 3.15 under the PSF License Version 2:
[LICENSE](LICENSE) is CPython's license file, unchanged, and [NOTICE](NOTICE)
holds the summary of changes to Python that the license requires. When you
port more code from CPython (a library module, an algorithm from its C
source), add it to NOTICE's summary. Never edit LICENSE except to replace it
with a newer CPython release's file.

## Commits

- Commit or push only when the user asks.
- Subjects are short and imperative ("Add collections.abc mixins").
