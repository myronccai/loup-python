# Loup toolchain notes

These Loup bugs, limitations and costs shape loup-python's code. Read this
before changing Loup code, so you don't undo a workaround. Each entry gives
the symptom, a minimal repro or explanation, the workaround used here, and
its status.

The baseline is Loup 1.35.0 built as the self-hosted ("all-Loup")
toolchain: the `loup` driver, `loup-build` and `loup-llvm`. loup-python is
built with it as a native executable (`tools/build_native.sh`) and also runs
under its `loup run`. Do not build or run it with Stage0 (`loup-bootstrap`,
which `~/.loup/bin/loup` points to). The 1.25.1 and 1.33.0 columns are the
status from 2026-11-26; neither toolchain is tested any more. The 1.35.0
column was checked on 2026-11-27.

## Summary

| # | Issue | 1.25.1 | 1.33.0 | 1.35.0 |
|---|---|---|---|---|
| 1 | An enum payload name that matches a local overwrites the local | bug | bug | not re-tested |
| 2 | Throwing a stored instance of an imported exception class: `E_THROW_NON_ERROR` | bug | fixed | fixed |
| 3 | An exception inside a resumed gen func escapes the caller's `try` | bug | bug | retired (no gen funcs) |
| 4 | `next()` on an exhausted gen func returns a default silently | bug | bug | retired (no gen funcs) |
| 5 | A `gen func` cannot be a method | limit | limit | retired (no gen funcs) |
| 6 | A bare `str(x)` inside a class calls a method named `str` | bug | fixed | not re-tested |
| 7 | A class named `Runtime` breaks the prelude | bug | bug | not re-tested |
| 8 | `dict.get` on a dict field holding `Value` enums: `MatchError` | bug | fixed | not re-tested |
| 9 | Matching an enum taken from `next()` binds the payload to the whole variant | bug | bug | retired (no gen funcs) |
| 10 | Call cost grows with the callee's whole body (`loup run`) | cost | cost | cost |
| 11 | Method dispatch slows with method count and class depth (`loup run`) | cost | cost | cost |
| 12 | `override` of a grandparent's method: `E_OVERRIDE_NO_TARGET` | bug | bug | not re-tested |
| 13 | Native builds | fail on macOS | not re-tested | work |
| 14 | Native: `str(i)` of a match-bound int payload gives `""` for large ints | n/a | n/a | bug |
| 15 | Native: no lowering for `yield`, `list.reverse()`, `join` on an untyped list | n/a | n/a | limit |
| 16 | `gen func` stepping differs between `loup run`, Stage0 and native | correct | not re-tested | bug |
| 17 | Native: reading a list field of a caught exception segfaults | n/a | n/a | fixed (bug in 1.34.0) |
| 18 | Native: overwriting an element of a list of enum values leaks the old value | n/a | n/a | bug |
| 19 | Native: every enum value is a calloc, every count an atomic | n/a | n/a | cost |
| 20 | Native: an enum payload built straight from `unwrap()` crashes | n/a | n/a | bug |
| 21 | Native: an `Option` of an interface type leaks its object | n/a | n/a | bug |
| 22 | `loup run` prints `W_ANY_IN_AOT_MODE` for every `Any` in a native module | n/a | n/a | limit |
| 23 | `loup run` cannot call `extern native` functions | n/a | n/a | limit |
| 24 | Native: `Value` is never released anywhere in loup-python (the release pass rejects the type; loup#2097, #2098, #2099) | n/a | n/a | bug |

Keep the workarounds for issues that are not re-tested; check one against
1.35.0 before removing it.

## 1. Enum payload names overwrite locals

Building an enum variant with a named payload field overwrites a local
variable that has the same name:

```loup
enum V { A(x: int), B }
let x = 5;
let v = V.A(x = 7);
println(i"{$ x $}");    # prints 7
```

In the parser this made `Expr.FString(parts = parseFString(...))` overwrite
the local `parts`, which produced a cyclic AST and a stack overflow.

**Workaround:** every payload field name ends in `_` (`VInt(i_: int)`,
`Expr.Name(id_, ...)`), and no local ends in `_`.

## 2. `E_THROW_NON_ERROR` for stored exceptions of an imported class

In 1.25.1, an instance of an exception class from another module is
rejected when thrown as a value, as in `throw this.fail(msg)` or
`let e = ...; throw e;`. The error is "cannot throw value of type
'SyntaxErr': thrown values must extend Error". Constructing the exception
inside the `throw` works.

**Workaround:** always write `throw SyntaxErr(msg, line);`. For a Python
exception, call `this.raiseErr(kind, msg)` or `this.raiseValue(v)`, which
throw internally.

## 3-5. Gen func workarounds (retired)

Python generators used to run inside Loup `gen func`s, which needed
workarounds for exceptions escaping a resumed gen func (3), a silent
`next()` after exhaustion (4) and gen funcs not being allowed as methods
(5). Generators are now paused bytecode frames (see "Generators" in
[architecture.md](architecture.md)), and loup-python has no `gen func`
left. Issue 16 explains why: `yield` cannot be compiled natively, and the
1.35.0 toolchains disagree on how a gen func resumes. Don't reintroduce
gen funcs.

## 6. A bare `str(x)` calls a same-named method

In 1.25.1, inside a class that has a method named `str`, a plain `str(42)`
calls the method instead of the builtin.

**Workaround:** no class in this code defines methods named after Loup
builtins (`str`, `repr`, `print`, …). Python's `str()` and `repr()` are
the methods `pyStr` and `pyRepr`.

## 7. A class named `Runtime`

A user class named `Runtime` replaces the prelude's `runtime` type, which
breaks `runtime.args()` with "type 'Runtime' has no method 'args'".

**Workaround:** the base interpreter class is `PyRuntime`.

## 8. `dict.get` on a dict of `Value`

In 1.25.1, `match sc.vars.get(name) { Some(v) => ..., None => ... }` raises
`MatchError: No matching arm`, and `??` misbehaves the same way. Here
`sc.vars` is a `dict[string, Value]` class field and `Value` is the large
enum of values.loup. Small enums and local dicts work.

**Workaround:** `vget(d, k)` in values.loup checks `containsKey` and then
indexes. Use it for every lookup in a dict of `Value`.

## 9. Matching an enum value returned by `next()` (retired)

On 1.25.1 and 1.33.0, `match it.next() { V.A(n) => ... }` bound the whole
variant to `n`. Only the retired gen func stepping (`PyGen.stepNext`) took
values from Loup iterators this way.

## 10. Call cost grows with the callee's body

These costs (10 and 11) apply to `loup run`. Native builds don't have them.

Under `loup run`, a call costs time in proportion to the callee's whole
body, including branches that never execute. On 1.25.1 this measured about
10–20 ns per AST node: a function with 300 untaken `if`s cost 27 µs per
call, against 0.8 µs for a small one.

**Workaround:**

- Hot paths are small methods that handle the common cases and delegate to
  `*Slow` methods.
- Long `if (name == ...)` chains are split into numbered chunk methods,
  selected through a `dsp*` dictionary (see "Dispatch chunks" in
  [architecture.md](architecture.md)).

## 11. Method dispatch cost

On 1.25.1, a method call costs about 1.5 ns for each method in the class,
plus about 0.5 µs for each inheritance level searched. The four-level
interpreter chain therefore puts the hottest methods in `Interp` (the top
of the chain), as overrides of stubs in the lower layers.

## 12. `override` of a grandparent's method

With classes `A`, `B : A` and `C : B` in one module, `override func f()` in
`C` fails when `f` is defined in `A`: "method `f` declared `override` but
`B` has no ...". It worked when the classes were in different modules.

**Workaround:** each layer of the interpreter chain is in its own module.
When a stub is needed, declare it in the direct parent.

## 13. Build targets

On 1.25.1, `loup build --target native` failed on macOS with a clang link
error, and Wasm builds of code that uses `i"..."` trapped at run time.

On 1.35.0, the self-hosted toolchain builds loup-python natively:
`loup build --delivery native`, which `tools/build_native.sh` runs.
loup-llvm refuses a build that contains an operation it cannot lower,
instead of emitting a placeholder (see 15). On a Mac where the newest SDK
does not link, set `SDKROOT` to an older SDK
(`/Library/Developer/CommandLineTools/SDKs/MacOSX26.5.sdk`) and
`LOUP_CLANG` to an LLVM clang (`/opt/homebrew/opt/llvm/bin/clang`). Wasm
builds have not been re-tested.

## 14. Native: `str()` of a match-bound int payload

In some functions, loup-llvm 1.35.0 loses the `int` type of a variable
bound by a `match` arm and converts it with
`__loup_runtime_any_to_string`, which treats the bits as an untyped value.
A small int comes out right, but an int that looks like a heap address
comes out as `""`:

```loup
enum Val { VNone, VInt(i_: int) }

func repr(v: Val): string {
    match v {
        VInt(i) => { return str(i); },   # "" for 4400003616 when native
        _ => { return "?"; },
    }
}

func main(): void {
    for (x in [5, 4400003616]) {
        println("[" + repr(Val.VInt(i_ = x)) + "]");   # [5] then []
    }
}
```

`loup run` prints both numbers. An annotated copy (`let n: int = i;`) does
not help.

**Workaround:** convert such ints with `intText(n)` (strutil.loup), whose
typed parameter keeps the int conversion. `pyRepr`, `hashKey` and
`hashKeySlow` use it, which fixes `id()` values printing as empty strings
and every `id()` hashing to the same key. To check for new cases, emit the
IR (`loup-llvm src/main.loup out.ll`) and look for calls to
`__loup_runtime_any_to_string`. There should be none.

## 15. Native: operations loup-llvm cannot lower

loup-llvm stops the build ("could not lower N construct(s)") on:

- **`yield`**, so no `gen func` can be built natively. Python generators
  are bytecode frames for this reason (see 3-5).
- **`list.reverse()`**. Use `reversedValues` and `reversedStrings` from
  values.loup.
- **`join` on an untyped list expression** (`cs.slice(1).join("")`). Bind
  it with a type first: `let rest: string = cs.slice(1).join("");`.

## 16. Gen func stepping differs between toolchains

The same gen func, stepped one value at a time with
`for (x in it) { return x; }` and with a value changed between steps, gave
three different results:

| Toolchain | Values (expected 1, 7, 3) |
|---|---|
| Stage0 1.25.1 | 1, 7, 3 |
| Stage0 1.35.0 (`loup-bootstrap run`) | 1, -1, -1: leaving the `for` ends the generator |
| self-hosted 1.35.0 (`loup run`) | 1, 0, 3: the body runs to the end on the first step |

loup-python no longer depends on this (see 3-5).

## 17. Native: list field of a caught exception

On 1.34.0, native code that read a list field of a caught exception
(`catch (PyExc as e) { ... e.tb ... }`) crashed. Fixed in 1.35.0.

## 18. Native: overwriting an element of a list of enums leaks

`xs[i] = v` on a local `list[Value]` (any list of a user enum) stores the
new value but never releases the one it replaces; `xs.set(i, v)` leaks the
same way. Loup's spec says a store releases the old element (Volume 1,
collection ownership rule 4). The same store on a list of a class, a
string or an int, on a list held in a field (`obj.xs[i] = v`,
`this.vals[slot] = v`), a dict value store and a field store all release
the old value. In the IR, the class-list store calls
`__loup_runtime_list_drop_at` before writing and the enum-list store does
not.

```loup
pub enum V { VNone, VInt(i_: int) }
var st: list[V] = [V.VNone, V.VNone];
var i = 0;
while (i < 2000000) {
    st[1] = V.VInt(i_ = i);   # 32 bytes leaked per store: 66 MB peak
    i += 1;
}
```

The VM stores into its local `list[Value]` stack for every `STORE_FAST`
and every `for` step, so a long loop grows by about 130 bytes per
iteration (a 5-million iteration loop peaks at 650 MB; CPython stays at
13 MB). The tree walker leaks too. `PyDict.vals` and a generator's stack
are fields, so they do not. The workaround, not applied yet, is to keep
the VM stack in a field.

## 19. Native: per-operation costs

Measured on 1.35.0 native (`-O2`, thin LTO, Apple M-series), 10 million
operations each:

| Operation | Loup | Same in C |
|---|---|---|
| Build an enum value and match it (`V.VInt(i_ = i)`) | 21 ns | 1.4 ns from a free list, 14 ns calloc + free |
| Push a `Value` onto a list and pop it | 13 ns | 12 ns with seq_cst counts, under 1 ns with plain counts |
| `st.push(st[k]); st.pop();` (the `LOAD_FAST` shape) | 26 ns | |
| `d.containsKey(k)` then `d[k]` on a `dict[string, V]` | 11 ns | |
| `"s" + word + ";"` | 75 ns | 13 ns |
| A method call on a class | 2 ns | |

Where it goes, from the hosted runtime C:

- **Atomic counts.** Every retain and release is a seq_cst atomic, about
  4 ns each, even in a program that never starts a thread, and every
  value allocation and free also bumps a global live counter atomically.
- **No pool for enum values.** Each enum value with a payload is a
  `calloc` and a `free`. The size-class slab in the runtime serves class
  instances only.
- **Address registry.** A program that uses any classified holder
  (`cvreg_wanted` returns 1, as it does for loup-python) marks every
  string, list, dict and enum allocation in a radix-tree registry and
  unmarks it at the free, through a thread-local cache (a `_tlv_get_addr`
  call on macOS). This was 12 to 18 percent of the samples.

Relinking loup-python by hand against a patched copy of the runtime C
(plain counts, enum values from the slab, registry off; an experiment,
not a fix) made the `fib`, loop, word-count and generator benchmarks 15
to 29 percent faster.

## 20. Native: an enum payload built straight from `unwrap()`

Building an enum variant with a payload taken directly from `unwrap()` of
a `Result` crashes natively. The payload is stored as raw bits, and the
first retain of the "pointer" faults (`EXC_BAD_ACCESS` at
`0x4000000000000000`, the bits of `2.0`). `loup run` is correct.

```loup
let rf = parseFloat(t);
if (rf.is_ok()) {
    return V.VFloat(f_ = rf.unwrap());     # crashes natively
}
```

Workaround: bind the result to a typed local first (`let f: float =
rf.unwrap(); return V.VFloat(f_ = f);`). `extapi.parseDefault` does this.
The bug looks like #14 (a value that loses its static type in the native
lowering).

## 21. Native: an `Option` of an interface type leaks

A class field of type `Option[I]`, where `I` is an interface, never releases
the object it holds. A million `h.p = Some(Point(1.0))` stores into fresh
holders peaked at 42 MB natively, against 1.5 MB for each of these:
- the same with `Option[Point]` (an `Option` of the class);
- a plain field of type `I`;
- a local of type `I`;
- `Option[Any]`.

Workaround: hold the object in a class with a plain interface field, and
keep an `Option` of that class. `PyInstance.ext` is an
`Option[ExtBox]`, and `ExtBox.obj` is an `ExtObject`.

## 22. `Any` warnings under `loup run`

Every declaration that uses `Any` in a `host.native` module makes
`loup run` print a `W_ANY_IN_AOT_MODE` warning to stderr on every run,
which breaks golden tests that compare stderr. Loup's spec describes
`@suppress("<CODE>")` and manifest severities, but neither is implemented
in 1.35.0. loup-python therefore avoids `Any`: the Loup object behind an
extension type's instance is typed by the marker interface `ExtObject`
(values.loup).

## 23. `loup run` cannot call `extern native` functions

A native build calls C libraries through `extern native` directly
(`extern native "m" func erf(x: float): float;`). Under `loup run`, the call
throws a catchable Loup `TypeError`: "unsupported instruction
ffiboundarycheck". `runtime.delivery`, which would tell the two apart, does
not exist in 1.35.0.

Workaround (`src/libm.loup`): call the C function inside
`try { ... } catch (TypeError as e) { ... }`, and fall back to a Loup
implementation in the `catch`. Natively the C result is used; under
`loup run` the fallback runs.

## 24. Native: `Value` is never released in loup-python

This is the main memory leak. Every boxed `Value` the VM or the tree walker
creates and drops stays allocated: one per new int, float, bool or result
per loop iteration, measured with `loup_val_live()`. A 2-million-iteration
loop peaks at 130–400 MB.

**Why.** loup-llvm's release pass (`compiler/loup_llvm/enum_store_release.loup`)
frees a counted enum's values only when it can prove, for the whole
program, how every string payload (`str_deep`) and object payload
(`obj_deep`) of the type is used. One unprovable site anywhere means the
type is never released in any function. `LOUP_LLVM_P2_DEBUG=@str` and
`LOUP_LLVM_P2_DEBUG=@obj` (passed to `loup-llvm`) print the rejections.
Small probes reproduce three causes:

1. **`containsKey` and `contains`.** `d.containsKey(s)` and `d.contains(s)`,
   with `s` a payload string (or a parameter it is passed to), count as an
   escape, while `d.contains_key(s)`, the same runtime call
   (`__loup_runtime_dict_contains_str`), is accepted. loup-python now
   spells it `contains_key` everywhere (`containsKey` is the documented
   alias), which removed four rejection sites.
2. **Methods of a class that has subclasses.** Passing a payload string to
   such a method (`this.strHash(s)`) counts as an escape even when no
   subclass overrides it. The same call in a class with no subclass, or to
   a free function, is accepted. loup-python's runtime is the class chain
   `PyRuntime` > `TypeMethods` > `Builtins` > `Interp`, so nearly every
   string method (`strMethod`, `parseFloatStr`, `strHash`, ...) hits this.
3. **Object payloads:** `Interp.callFunction` ("payload r8: phi").

The remaining rejections, as of 2026-11-27, are eleven string sites
(`typeMethod`, `typeMethodSlow`, `scopedBuiltin`, `genRun`, `intCtor` ×2,
`floatCtor`, `identity`, `hashInt`, `binopSlow`) and the one object site.

**Filed** on 2026-11-27, one Loup issue per cause, each with a minimal
program and `LOUP_ARC_LIVE=1` counts:
- loup#2097: `containsKey`/`contains` (cause 1);
- loup#2098: methods of a class that has subclasses (cause 2);
- loup#2099: the object payload bound by a `match` expression
  (`let pfn = match fv { Value.VFunc(f) => f, _ => { return ...; } };`,
  cause 3).

loup#1287 (fix on a branch, not in 1.35.0) covers the `scopedBuiltin` site
("payload of a windowed element").

**What would fix it.**
- **In Loup:**
  - accept `containsKey`/`contains` like `contains_key`;
  - treat a call to a method no subclass overrides as a direct call;
  - release a payload-free variant (`VInt`, `VFloat`, `VBool`) with a
    shallow drop even when the type as a whole is not proven.
- **In loup-python, without Loup changes:** merge the four runtime classes
  into one, or turn every method that receives a payload string into a
  free function. Both are large refactors, and the object-payload site and
  other refusals (`store of an uncounted value` in `vmRun`) would remain.

The VM's value stack is already in a field (`VmStack`), so #18 will not
apply once `Value` is released.

## Other Loup facts this code depends on

- **Lists, dicts and tuples are values.** `var b = a;` copies the whole list
  (about 4 ns per element). Indexing through a field path
  (`this.subj.codes[i]`) does not copy, but `let codes = this.subj.codes;`
  does. Python lists are therefore `PyList` class instances, which are
  shared references.
- **`get` on a dict of ints boxes.** `d.get(k) ?? -1` on a
  `dict[string, int]` costs 27 ns natively, `d.containsKey(k)` then `d[k]`
  16 ns. A dict of `Value` returns its Option without a box.
- **Checked arithmetic.** Since 1.31, integer overflow traps with
  `NumericOverflowError`. Functions that wrap on purpose (string hashes,
  CPython's hash mixing, `id()` arithmetic, the int fast path that detects
  overflow) carry `@overflowWrapping`.
- **Read-only parameters.** In 1.35.0 a parameter without a verb is a
  read-only borrow: calling a `modifier` method on it is `E_READS_MUTATION`.
  For a class instance (shared), copy the reference into a local and call
  the method on that (`let gp = g; gp.pause(...)`).
- **`host.native`.** Every module is `@mode(host.native)` and the package
  manifest says `mode = "host.native"`.
- **Reserved words** include `gen`, `local`, `fn`, `type`, `match`, `from`,
  `in`, `is`, `with`, `new` and `global`, so Python-flavored names get
  renamed: `pfn`, `kind`, `src`.
- **No `~` operator.** Bitwise not is `bnot(x)`.
- **`modifier`.** A method that assigns a `var` field must be `modifier`.
  Mutating a dict field's contents (`this.d[k] = v`) does not count as
  assigning the field.
- **Strings.** `s.slice(a, b)` is native and indexed by character. For
  character-by-character work, convert once with `s.chars()` (the lexer
  does) or to code points (the regex engine does).
- **Float `%`** is the exact C `fmod`, which Python's float modulo and
  `divmod` are built on.
