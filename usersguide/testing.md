# Testing

loup-python is tested by comparing its output with CPython 3.15's. There are
three tools: golden tests, ad-hoc differential probes, and a regex fuzzer.

## Golden tests

`tests/cases/*.py` are Python scripts. `tests/expected/<name>.out` holds what
CPython 3.15 printed for each one, in this format:

```text
<everything the script wrote to stdout>
--- exit <status>
<the last line of stderr, if any>
```

Recording the exit status and the last stderr line means uncaught
exceptions and `sys.exit` are checked too: the last stderr line of a
traceback is the exception message. Each script runs from `tests/cases/`
with the arguments `arg1 arg2` and an empty stdin.

```sh
tests/run.sh --bin build/loup-python          # run every case on the native build
tests/run.sh --bin build/loup-python lib_re numeric   # run some cases
tests/run.sh --loup /path/to/loup             # under `loup run` (default: $LOUP, then loup on PATH)
LOUP_PYTHON_VM=0 tests/run.sh --bin build/loup-python # with the bytecode VM off
DIFFLINES=60 tests/run.sh lib_re              # show more of a failing diff
tests/run.sh --regen lib_abc                  # record expected output with python3
```

- A case gets 120 seconds.
- The runner exits 1 if any case fails.
- Before you finish a change, rebuild (`tools/build_native.sh`) and run
  the suite three ways on the self-hosted Loup 1.35.0 toolchain:
  - natively (`--bin build/loup-python`);
  - natively with `LOUP_PYTHON_VM=0`;
  - under `loup run` (`--loup`).

  The native run of all cases takes under a second. Under `loup run` it
  takes several minutes.

### Adding a case

1. Write `tests/cases/<topic>.py`. Print results rather than asserting, so a
   failure shows exactly what differs. Exercise edge cases and error
   messages: `except E as e: print(type(e).__name__, e)`.
2. Avoid output that legitimately differs between implementations:
   - object addresses in reprs (`<... at 0x...>`);
   - `str` hashes and set ordering (see the spec's deviations);
   - timings;
   - absolute paths. Replace them, for example
     `str(e).replace(sys.path[0], "<dir>")`.
3. Run `tests/run.sh --regen <topic>`. It records with CPython 3.15:
   `$PYTHON`, else `uv python find 3.15`, else `python3.15` on PATH.
4. Run `tests/run.sh <topic>` and fix the interpreter until the case passes.

Helper modules for import tests live in `tests/cases/support/` (a package).

The two extension cases import modules written in Loup. Each has a
pure-Python twin in `tests/cases/support/` (`_loupext_demo.py`,
`_loupext_api.py`). CPython imports the twin; loup-python finds the Loup
extension first, because extension modules are searched before the
script's directory. So `--regen` still records CPython's output, and a
difference in any message is a failure. Keep each twin in step with its
extension.

### Current cases

| Case | Covers |
|---|---|
| `builtins_misc` | Builtin functions, `print`, `sorted`, `format`, `iter`/`next`, … |
| `classes` | Inheritance, MRO, `super`, properties, descriptors, slots, dunders |
| `closures_scope` | Closures, `global`/`nonlocal`, LEGB |
| `collections_ops` | `list`, `tuple`, `dict`, `set` operations and errors |
| `exceptions` | Raising, chaining, `finally`, tracebacks, exception attributes |
| `generator_frames` | Generators as paused frames: `try`/`finally`/`with` around `yield`, `break`/`continue`/`return` through cleanup, `close`/`throw` (also through `yield from`), `match`, PEP 479, `yield` inside expressions |
| `generators` | `send`/`throw`/`close`, `yield from`, generator expressions |
| `imports_local` | Local modules, packages, relative imports, `sys.modules` |
| `lib_abc` | `abc`, `collections.abc` structural checks and mixins, `UserDict`/`UserList`/`UserString`, `compile` |
| `lib_collections` | `deque`, `Counter`, `OrderedDict`, `defaultdict`, `namedtuple`, `ChainMap` |
| `lib_dataclasses` | `dataclasses` |
| `lib_enum` | `enum` |
| `lib_re` | The `re` module and its error messages |
| `lib_text_os` | `string`, `textwrap`, `json`, `os`, `os.path`, `io` |
| `loup_extensions` | The Loup extension interface (`_loupext_demo`, src/ext/loupext_demo.loup): argument binding and its errors, conversions, callbacks, exceptions both ways, an extension type |
| `loup_ext_bindings` | Generated bindings of plain Loup (`_loupext_api`, src/ext/loupext_api.loup): functions, defaults, `Option` and `list` types, a bound class |
| `match_stmt` | Structural pattern matching |
| `math_random` | `math`, `random` |
| `numeric` | Big ints, float formatting and hashing, exact int/float comparison |
| `strings` | `str` methods, formatting, f-strings |
| `sys_exit` | `sys.exit` and `SystemExit` |
| `uncaught` | An uncaught exception's traceback and exit status |

## Differential probes

To check one behavior quickly, write a small script and diff the two
interpreters:

```sh
python3 probe.py > want.txt 2>&1
bin/loup-python probe.py > got.txt 2>&1
diff got.txt want.txt
```

Use this before claiming in the spec that something works, and while fixing
a bug. Put probe scripts in a scratch directory, not in the repository. Once
a probe passes, turn the interesting part into a golden case.

## Regex fuzzing

`tools/fuzz_regex.py` generates random patterns from a grammar of the
supported syntax. The grammar covers:

- classes, anchors and word boundaries;
- greedy, lazy and possessive quantifiers;
- capturing, non-capturing and atomic groups;
- lookahead and lookbehind;
- backreferences, conditionals and inline flags.

It runs every pattern against random subjects under CPython and
loup-python, comparing `finditer` spans, groups, `lastindex`, `fullmatch`,
`sub` and `split`, and reports every differing line.

```sh
python3 tools/fuzz_regex.py --seed 1 --count 150             # one batch
python3 tools/fuzz_regex.py --seed 7 --depth 3 --keep /tmp/fz  # keep the script and outputs
python3 tools/fuzz_regex.py --loup /path/to/loup-bootstrap     # another toolchain
```

It exits 0 when the outputs agree. Run several seeds after any change to
`src/regex.loup` or `lib/re/`. When a seed fails, reduce the pattern by hand
to a minimal case and add it to `tests/cases/lib_re.py`.

## Performance checks

There is no benchmark suite. When you change a hot path, time a loop that
runs the operation 100,000 times, with `time.time()` inside the script or
`/usr/bin/time -p` around the run, before and after the change. Startup
alone takes about 1.7 seconds, so subtract a `print(1)` run or time inside
the script. Library imports are part of startup: measure
`import <module>` when you change a module in `lib/` that other modules
import.
