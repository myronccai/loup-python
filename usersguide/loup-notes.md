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
| 31 | Native (1.35.0 from main, 2026-12-03): `E_OWN_UNKNOWN_TYPE` on a field read of a caught exception, and on `slice` of a list typed by destructuring | n/a | n/a | bug (worked around) |
| 32 | Native: `Thread.spawn` threads have a 512 KiB stack, and a reachable `Thread.spawn` makes every count atomic | n/a | n/a | limit, cost (avoided) |
| 41 | Native: an enum element dropped by its list (`xs.pop();` with the result unused, a list that dies) is released through a lookup of the enum's name | n/a | n/a | cost (avoided for pops) |
| 42 | Native: a `match` used as a statement keeps a result slot and frees it as a string in every arm | n/a | n/a | cost (avoided in the VM's loop) |
| 43 | Native: a dict that is a field is copied when passed; `get(k) ?? n` allocates | n/a | n/a | cost (avoided on the call paths) |
| 44 | Native: a list field or a borrowed list parameter passed to a `takes` parameter is shared, not copied (fixed natively on Loup main for 1.36.2; `loup run` loup#2689) | n/a | n/a | bug (`takes` not used) |
| 45 | `loup run`: `core.math.pow` of a negative exponent is not correctly rounded (loup#2690) | n/a | n/a | bug (tests avoid it) |
| 46 | Native: a list given to a `takes` parameter can be freed twice (fixed on Loup main for 1.36.2) | n/a | n/a | bug (`takes` not used) |
| 47 | Native: an interpolated string is a concatenation per piece | n/a | n/a | cost (measured where it matters) |
| 48 | Native: a class instance is as large as the highest slot its field names got program-wide; only blocks of up to 128 bytes come from the runtime's free lists | n/a | n/a | cost (hot classes kept within 128 bytes) |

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

**Workaround (retired):** `vget(d, k)` in values.loup checked
`containsKey` and then indexed. On 1.35.0 `d.get(k)` works on both lanes,
and `vget` is `d.get(k)`: one hash of the key instead of two.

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
(`typeMethod`, `typeMethodSlow`, `scopedBuiltin`, `genRun` (since merged
into `vmExec`), `intCtor` ×2,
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
  other refusals (`store of an uncounted value` in `vmRun`, now `vmExec`)
  would remain.

The VM's value stack is already in a field (`VmStack`), so #18 will not
apply once `Value` is released.

Measured on 2026-12-09 (peak footprint, native): an empty `for _ in
range(n)` keeps about 33 bytes per iteration, a call of a class's
`__next__` through `next()` about 280, through `zip` about 600, and a
raised and caught exception about 3.2 KB. CPython's `test_itertools`
peaks near 90 GB in `test_tee_del_backward` (20 million items through a
`tee`, about 4 KB each), so whether that module finishes or is killed
(exit -9, "crash" in specs/cpython-tests.md) depends on the machine's
free memory, not on the change being tested.

## 25. Native: the C runtime lacks io.fs's handle calls and io.proc.pid

`io.fs.directory()` (with `DirHandle.stat`, `list` and `FileHandle.info`,
which give a file's size, modification time and kind) and `io.proc.pid()`
call host primitives that only Loup's libOS runtime defines. A native macOS
build links the C runtime, so reaching any of them from the program fails
the build with `E_LIBOS_RUNTIME_ONLY` ("this build links the companion C
runtime, and the program can reach N host primitive(s) that only the libOS
runtime defines"), even if the call never runs. The only libOS shipped in
1.35.0 is `linux_x86_64`. `io.fs` itself (exists, isFile, listDir, read and
write) works in both runtimes but has no `stat`, and `system.env` reads one
variable at a time and cannot list them.

Workaround: `src/posixnative.loup` calls the C library itself (note 26).

## 26. Native: `extern native` has no way to read memory C writes

`extern native` passes pointers as `int` and strings as NUL-terminated
copies, and Loup code cannot dereference a pointer, so the `struct stat`
that `stat()` fills, the text `getcwd()` writes and the `char **` of the
environment cannot be read directly. There are also no per-target
declarations: a call site links its symbol on every target, so one module
cannot bind Darwin's `__error()` and `_NSGetEnviron()` and Linux's
`__errno_location()` and `environ` together.

Workarounds (`src/posixnative.loup`):
- Memory is read through a scratch file: `pwrite()` copies the bytes to an
  unlinked temporary file opened read-write (`creat()`, `close()`, then a
  two-argument `open()`: a variadic function called with only its fixed
  arguments is safe on arm64), and `readBytes("/dev/fd/N")` reads them
  back after an `lseek()` to 0. A read costs about six system calls.
- Memory is written the other way (`PosixNative.poke`, for `os.write` and
  the `timespec`s of `utimensat()`): `writeBytes("/dev/fd/N")` after an
  `lseek()` to 0 puts the bytes at the start of the scratch file, and
  `pread()` copies them into a buffer from `malloc()`. This relies on
  Darwin's `/dev/fd`, whose `open()` duplicates the descriptor: the
  offset is shared and `writeBytes`'s `O_TRUNC` is ignored. Every read
  back reads the whole scratch file, so a file left long by a big
  transfer is cut back with `ftruncate()` before a short one.
- `extern native` cannot declare a variadic function, and on Darwin arm64
  a variadic argument goes on the stack, not in the register a fixed
  parameter uses. `fcntl()` and `ioctl()` with a third argument go through
  the stack-slot declarations of note 30. `open(path, flags, mode)` still
  uses the older workaround: `PosixNative.openFile` makes a file under
  `umask(0777)` (mode 0, whatever the stack holds), then `fchmod()`s it to
  `mode & ~umask`. To know whether it made the file, it opens without
  `O_CREAT` first, then with `O_EXCL`.
- The bindings and struct layouts are Darwin's (arm64, 64-bit inodes). A
  Linux build needs `__errno_location()`, `/proc/self/environ` and Linux's
  `struct stat` and `struct utsname`.
- Under `loup run` every call throws `TypeError` (note 23);
  `PosixNative.available()` is false there, and `_os` falls back to `io.fs`.
- A forked child shares the scratch file's descriptor, and so its offset,
  with the parent. `os.fork()` gives the child a scratch file of its own
  (`PosixNative.detach`). `_posixsubprocess.fork_exec`'s child reads no
  memory at all until it runs `preexec_fn` (and detaches first): it
  reports errno to the parent by `write()`ing straight from `__error()`'s
  address, with a stage byte from a block the parent filled before the
  fork. The scratch descriptor is close-on-exec, so programs loup-python
  runs do not inherit it, but it takes descriptor 3: loup-python's
  descriptors are one higher than CPython's.

## 27. An `extern` named like a Loup function: wrong target on each lane

A libc binding whose C name is also the name of a Loup function in the
program (here `rename`, which `io.fs` defines) goes wrong both ways:
- Under `loup run`, a module-level `extern native "c" func rename(...)` in
  one module (not `pub`) replaced the `rename` that another module
  imported from `io.fs`: the call there threw "unsupported instruction
  ffiboundarycheck". Native builds resolved each name to its own module.
- Natively, `@symbol("rename") extern native "c" func cRename(...)` called
  io.fs's Loup `rename` (`loup.rename`, then `__loup_system_fs_rename`)
  instead of the C library's, which read the C string as a Loup string and
  crashed in `__loup_runtime_fs_nul_fault_of`.

Workaround (`src/posixnative.loup`): every binding has a Loup name of its
own (`cMkdir`, `cStat`, ...) bound with `@symbol`, and where the C name
is also a Loup function's, another C function does the job
(`renameat(AT_FDCWD, ...)` for `rename`).

## 28. Native: a list field passed to a function can be copied on every call (loup#2368)

When a list read from a field is passed to a function, the native build
copies the whole list for the call if loup-llvm's may-write summary says
the call may overwrite that field. The summary matches a method call
`x.m(...)` to every user method and function named `m`, whatever `x`'s
type, so a built-in call such as `prefix.contains("f")` on a string takes
on the effects of `Runtime.contains`, which runs Python code and may write
anything. Every function that calls `.contains()` on anything, directly or
through its callees, is then "may write anything", and each list field
passed to it is copied. Any other method name that a "may write anything"
user method has would do the same.

The lexer's f-string scanner hit this: `stringBodyEnd(this.src, ...)`
reaches `skipStringLiteral`, which calls `prefix.contains(...)`, so
`this.src` (the whole file's characters) was copied once per f-string and
parsing grew with the square of the file's size: `typing.py` took 97 ms to
parse, and twice its text 348 ms (16.5 and 31.8 ms now). The same lexer
built alone, without `Runtime`, copies nothing. `LOUP_MAYWRITE_DUMP=<function>`
at build time prints a function's summary (`top=true` is the bad case).
`loup run` is not affected.

Workaround (`src/lexer.loup`): lists that are passed around live in a small
class (`Chars` for the characters, `Tokens` for the tokens), whose
instances are shared references, so passing one copies no list, and code
indexes the list through the field path (`chars.cs[i]`,
`this.toks.items[this.p]`). Comparing a list element's field through the
path (`this.toks.items[this.p].kind`) also avoids copying the element,
which `let t = this.toks[this.p]` does.

The same holds for a `for` loop over a list field whose body makes such a
call: the list is copied before the loop starts. It was copied in
`map`'s and `zip`'s steps (`for (s in it.subs)`, around `iterNext`), in a
tuple's hash (`for (x in t.items)`, around `hashInt`), in `x in t` and
`except (A, B)` (around `pyEq` and `excMatches`), and in a tuple's `==`
and order comparisons and `isinstance(x, (A, B))`, which passed the
tuple's `items` to `seqEq`, `seqCompare` and `isInstanceAny` (they take
the `PyTuple` now: `t1 == t2` went from 380 ns to 92 ns), and in each
`str.format` of a cached format, whose pieces a `dict[string,
list[string]]` handed out as a copy (`FmtParts` now): `list(map(abs, l))` of
ten items took 3.9 us and takes 2.9 us with the loops indexing the field
in place (`while (k < n) { ... t.items[k] ... }`, 2026-12-10). A loop
whose body calls nothing that may write, such as `classLookup`'s over
`c.mro`, copies nothing.

## 29. A Loup stack overflow is a segmentation fault (loup#2367)

Unbounded Loup recursion crashes the process with a segmentation fault
(exit status 139, nothing on stderr) both natively and under `loup run`
(1.35.0); no `StackOverflowError` is raised. loup-python counts its own
Python frames against `sys.getrecursionlimit()` and raises `RecursionError`
itself, which is enough natively. Under `loup run`, each Python frame takes
many interpreter frames, so a Python program that recurses deeply can crash
before the limit. The crash also showed when `open()` became Python
(lib/_io.py) while the emulated file descriptors still read files with
`open()`: each called the other until the stack ran out, and loup-python's
buffered `sys.stdout` was lost with the process.

Hashing, `repr` and comparing deeply nested containers recurse in Loup
without Python frames: natively, comparing lists nested 40000 deep
overflowed the stack. These operations count their own depth
(`PyRuntime.enterNative`, leaving it in a `finally`) and raise
`RecursionError` past `NATIVE_DEPTH_LIMIT` (15000), as CPython raises
it when its C stack runs low.

Python recursion through native calls (an object's `__call__`, a
property, a builtin calling back) nests the interpreter on the native
stack, about 800 bytes a level for `__call__`: with the recursion limit
raised, the 8 MiB main stack overflowed near 10500 levels. From
`STACK_CHECK_FRAMES` (100) Python frames on, `pushFrame` asks
`gilStackLeft()` (src/gil.loup) how much of the thread's stack is left,
and raises `RecursionError("Stack overflow (used N kB)")` below
`STACK_MARGIN` (256 KiB), as CPython 3.15 does. Loup has no way to read
the stack pointer, so `gilStackLeft` calls libunwind's `unw_getcontext`
into a buffer and reads the saved `sp` (offset 0xF8 on arm64) with
`OSAtomicAdd64(0, p)`; the thread's stack bounds come from
`pthread_get_stackaddr_np` and `pthread_get_stacksize_np`. A stack
pointer outside those bounds (another register layout) turns the check
off. It is native only: under `loup run` the C calls are unavailable.

## 30. Native: a variadic C argument can be passed as the ninth argument

`extern native` declares only fixed parameters, and Darwin arm64 passes a
variadic argument on the stack, where the callee's `va_arg` reads it,
while the first eight integer arguments travel in registers. A binding
declared with six unused `int` parameters after the two fixed ones puts
the real argument ninth, which the calling convention places in the first
stack slot, exactly where `va_arg` looks:

```loup
@symbol("fcntl") extern native "c" func cFcntlArg(fd: int32, cmd: int32, u2: int, u3: int, u4: int,
    u5: int, u6: int, u7: int, arg: int): int32;
```

Checked natively with `fcntl(F_SETFL)`, `fcntl(F_DUPFD_CLOEXEC)`, an
`ioctl()` taking a buffer (`TIOCGWINSZ`) and a three-argument `open()`.
This depends on Darwin's arm64 convention (on x86-64 and Linux arm64,
variadic arguments go in registers like fixed ones, and the plain
declaration would do); `fcntl`, `ioctl`, `F_DUPFD_CLOEXEC` and
`set_blocking` rely on it (`PosixNative.fcntlInt`, `controlBuffer`,
`setBlocking`, `reportPipe`).

## 31. Native: `E_OWN_UNKNOWN_TYPE` on a caught exception's fields

Loup 1.35.0 as built from Loup's main branch on 2026-12-03 (commit
2ec8f04e, installed in `~/.loup`) refuses to lower loup-python with 33
internal compiler errors such as

```text
internal compiler error [E_OWN_UNKNOWN_TYPE]: ownership decision `retain` on
register r24 of unknown type in `PyRuntime.hashKeyIn`, block 12 (r24 is
defined by `getfield r24 r23 "pyval"`)
```

The 1.35.0 release of 2026-11-26 built the same code. Two shapes hit it:

1. **A field of a caught exception**: `catch (PyExc as e) { ... e.pyval ... }`
   (and `e.pos` of a caught `RegexSyntaxError`) in some functions of the
   runtime class chain. A small program with the same shape, in one module
   or two, builds; the failing functions are large methods of classes with
   subclasses. Binding the field to a typed local (`let ev: Value =
   e.pyval;`) does not help.
2. **`slice` of a list whose type came from tuple destructuring or a
   `match` expression**: `let (q, r) = f(); ... q.slice(0, n)` in
   `magChunks`, and `let items = match v { ... }; items.slice(...)` in
   `unpackTo`.

Workarounds: a caught exception's fields are read through free functions
(`excValue(e)` in runtime.loup for `PyExc.pyval`, `rxErrorPos(e)` in
regex.loup), and such lists get an explicit type (`let ql: list[int] = q;`,
`let items: list[Value] = match v { ... }`). Use `excValue(e)`, never
`e.pyval`, in new code.

The same build of Loup links against the macOS 27 SDK's `.tbd` files only
with a newer linker: `ld: tapi error: malformed file ... unknown
architecture arm64e.x1-macos`. Point `SDKROOT` at the 26.5 SDK and
`LOUP_CLANG` at Homebrew's clang (see `tools/build_native.sh`).

## 32. Native: `Thread.spawn` threads have a 512 KiB stack

`Thread.spawn` (1.35.0) calls `pthread_create()` with default attributes,
so its threads get the platform's default stack, 512 KiB on macOS:
loup-python's tree walker overflows it (a segmentation fault, #29) at
moderate Python recursion depths. Python threads are therefore made with
`pthread_create()` directly (gil.loup), with a 16 MiB stack, running a
module-level `safe func` whose address `addressOf()` gives.

A program in which `Thread.spawn` is reachable at all pays for it: the
emitter then makes every retain and release a seq_cst atomic (a program
that spawns no thread gets plain counts), which made loup-python ~5%
slower on call-heavy code (fib) even with no thread started. The runtime
also makes its allocation registry and object census thread-safe only
after `Thread.spawn` has run once (`__loup_runtime_threads_started`); a
raw `pthread_create()` does not set it. loup-python has no
`Thread.spawn`: as in CPython, the GIL keeps the counts, the allocator
and the registries consistent, because only its holder runs Loup code
that allocates, frees or counts, and the code that runs without it
(gilAcquire's wait, the C call between `gilRelease()` and
`gilReacquire()`, a lock's semaphore wait) handles only integers and C
memory. stdin is read with `read()` calls rather than `readText()` once
threads exist, since `readText()` allocates. Loup exceptions in a thread
made this way are the thread's own (a thread-local flag), so the
thread's entry function catches everything.

## 33. Native: `E_OWN_UNKNOWN_TYPE` on an `Option` of an interface type

With the same build of Loup as #31, binding the object of an
`Option[Exception]` (an `Option` of an interface type) with `match` and
`let` in `Interp.vmExec` stops loup-llvm with `E_OWN_UNKNOWN_TYPE` on the
bound register:

```loup
var pending: Option[Exception] = None;
...
match pending {
    Some(x) => { throw x; },      # internal compiler error natively
    None => {},
}
```

Workaround: keep the exception in a list field of the class
(`Interp.vmPendExc: list[Exception]`, one element at most) and read it
with `this.vmPendExc[0]`.

## 34. Native: a local copied from a field does not keep its object alive

With the same build of Loup, a local that takes an object from a field
and outlives the field's next store can point at a freed object:

1. **Copy, then replace the field:** `let vs = g.vs; g.clearFrame(empty);
   ... vs.s.push(x);`, where `clearFrame` stores another object in `g.vs`.
   The field's store releases the old object although `vs` still refers
   to it; the later use reads freed memory (a `TypeError: sys` from a
   string that was reused, or a crash).
2. **Initialize from a field, then reassign:** `var vs = this.noStack;
   if (...) { vs = this.vmStackPool.pop(); }`. The reassignment releases
   the field's object, which the local never retained.

`loup run` is correct. Workarounds: finish every use of the local before
the field is stored again (`Interp.genDrop` pools the stack before it
calls `clearFrame`), and give a value that comes from one of two places
its own function that returns it (`Interp.vmTakeStack`).

Related cost: lists are values, and each `[]` allocates a list header and
marks it in the address registry (#19), so building a list per call (an
argument list, a one-element list for a pending exception) is a visible
share of a generator step. The VM reuses its frames (`VmStack.frames`
with a count, `nf`) and generators' stacks (`Interp.vmStackPool`) for
this reason.

## 35. Native: `E_OWN_UNKNOWN_TYPE` on a slice assigned back to its list

With loup 1.35.0, assigning a list's `slice()` straight back to the
variable that holds the list stops loup-llvm with `E_OWN_UNKNOWN_TYPE` on
the slice's register (`loup run` is correct):

```loup
var data = codesOf(text);          # list[int]
data = data.slice(start, n - 2);   # internal compiler error natively
```

Workaround: bind the slice with its type first (`let trimmed: list[int] =
data.slice(start, n - 2); data = trimmed;`), as `a2bAscii85` in
src/ext/binascii.loup does.

## 40. Native: a list taken from a tuple a `match` built crashes when iterated

With the same build of Loup, `CodeNames.comp` in src/codeinfo.loup took a
comprehension clause's parts as one tuple and iterated its list of `if`
conditions:

```loup
let (target, iter, ifs) = match g {
    CompFor.For(t, i, f) => (t, i, f),
    CompFor.AsyncFor(t, i, f) => (t, i, f),
};
for (c in ifs) { this.expr(c); }   # segmentation fault natively
```

Reading `co_names` of a function with a filtered comprehension
(`[g(k) for k in ns if g(k)]`, as in `abc.ABCMeta.__new__`) crashed the
native build, and so did `hash()` of its code object (`trace`'s callers
cache). Not reduced to a standalone program. Workaround: take each part
with its own `match`, and iterate the list inside the arm that binds it.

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

## 41. Native: an enum element its list drops is released by name

Measured on 1.35.0 native (Apple M2 Pro), in a program with 60 enum types,
on a `list[V]` of an enum `V`:

| Operation | Time |
|---|---|
| `xs.push(v); xs.pop();` (the result unused) | 37 ns |
| `xs.push(v); let _ = xs.pop();` | 14 ns |
| `xs[k] = v` (the old element replaced) | 14 ns |
| a local `list[V]` of 3 elements that dies | 65 ns |
| `d.remove(k);` on a `dict[string, V]` (the result unused) | 59 ns |
| `let _ = d.remove(k);` | 31 ns |

A value a list or a dict drops itself goes through
`__loup_runtime_value_drop_at`: it reads the collection's descriptor text
(`E<Name>;`) and finds `__loup_enum_release_<Name>` by comparing the name
with every entry of the program's release table
(`__loup_runtime_enum_release_named`), so the cost grows with the number
of enum types. A value popped into a local is released by the typed call
the compiler emits, with no lookup.

loup-python's value stack is a `list[Value]`, so every `vs.s.pop();`
without a use paid this. They are written `let _ = vs.s.pop();`, here
and for the other lists of values, which took a Python call from 205 ns
to 142 ns. Lists that die with elements in them (the argument list of a
call that is not inlined) still pay it. Reported to Loup as ask
`ak_N0Q586XBQPGG` (2026-12-07), with the measurement that a cache of the
last name looked up in the runtime made `fib` 13 percent faster before
this workaround.

## 42. Native: a statement `match` frees a result it does not have

On 1.35.0 native, a `match` whose arms are blocks with no value, used as
a statement, is compiled with a result slot. Every arm ends by calling
`__loup_runtime_str_free` on the slot and storing 0 in it, so each run of
the `match` makes one call that frees nothing (LLVM cannot remove a call
it does not know).

A loop of a 5-arm `match` on an int, per iteration:

| Form | Time |
|---|---|
| `match op { 1 => { acc += 1; }, ... }` | 1.9 ns |
| `let _r: int = match op { 1 => { acc += 1; 0 }, ... };` | 1.4 ns |

`vmExec`'s `match` on the opcode is written the second way, which took an
empty instruction (`pass`) from 4.1 ns to 2.9 ns. The matches inside its
arms, and every other statement `match` of the interpreter, still make
the call. Reported to Loup as ask `ak_5023WGM62JYS` (2026-12-08).

## 43. Native: a dict that is a field is copied when passed; `get(k) ?? n` allocates

On 1.35.0 native, measured with breakpoint counts on the runtime's
functions around one Python builtin call (`abs(n)`):

- **A dict field passed as an argument is copied.** `this.callValue(f,
  args, this.noKwargs)` compiled to `__loup_runtime_value_copy` of the
  field (`dict_copy`, an allocation) and a release after the call, about
  50 ns of a 300 ns call, although the dict is empty and never written.
  The same happens for a field of another object (`box.d`), for a `let`
  field, and for a module-level `let`. A local or a parameter is lent (a
  retain). A callee the compiler can see does not write the field gets a
  retain too, so a small test does not show it. The VM's loop therefore
  takes its empty dict as a parameter (architecture.md, "no keyword
  arguments").
- **`d.get(k) ?? n` on a `dict[string, int]` allocates** the Option it
  returns (`__loup_runtime_dict_get_str_opt` calls `val_alloc`).
  `if (d.contains_key(k)) { d[k] } else { n }` hashes twice and is about
  20 ns faster. The dispatch tables of the builtins are read that way.
- **A local `{}` is made each time its function is entered** (43 ns
  measured on `vmExec`), and a list literal `[x]` costs about 40 ns.

Reported to Loup as ask `ak_CDCSQ15P3Y1R` (2026-12-08); the cost of the
allocations themselves is ask `ak_JD1JXSVH7ADS`.

## 44. Native: a list passed to `takes` from a field or a parameter is shared

Storing a list parameter in a field copies the list (`mkList` hands its
items to `PyList`'s constructor: `__loup_runtime_list_copy`, about 33 ns
of the 194 ns a ten-item list took in a test program). With the
parameter declared `takes` the list moves instead, and the same program
took 162 ns. The compiler accepts `takes` only of a value the caller can
give up: a local used again afterwards is `E_USE_AFTER_TAKE`. But a field
(`mk2(takes: h.xs)`) and the function's own borrowed parameter
(`mk2(takes: xs)`) are accepted, and on 1.35.0 native they are not
copied, as the spec says a copyable value is (core §1-8.11, MOVEB-1):
the callee's list is the caller's.

```loup
class Box2 {
    pub let id: int;
    pub var items: list[int] = [];

    new(id: int, takes items: list[int]) {
        this.id = id;
        this.items = items;
    }
}

class Holder {
    pub var xs: list[int] = [1, 2];
    new() {}
}

func mk2(takes xs: list[int]): Box2 {
    return Box2(1, takes: xs);
}

func main(): void {
    let h = Holder();
    var c = mk2(takes: h.xs);
    c.items.push(9);
    println(i"box {$ c.items.len() $} field {$ h.xs.len() $} (expected 3 and 2)");
}
```

prints `box 3 field 3` and stops with SIGTRAP (exit 133) when the two
owners are released. Through a borrowed parameter (`func viaParam(xs:
list[int]): Box2 { return mk2(takes: xs); }`, called with a local) the
caller's local grows with the box's list too. `xs.clone()` passed instead
is a correct copy but costs more than the constructor's own copy (290 ns
against 194), and moving the items into a list made empty first
(`takeItems(takes: xs)`) saves nothing (206 ns). loup-python therefore
uses no `takes`, and `mkList` keeps the constructor's copy. A local
moved this way is not safe either (46). Found and reported 2026-12-10:
fixed natively on Loup main for 1.36.2 (the repro prints 3 and 2);
`loup run` still shares the list (loup#2689).

## 45. `loup run`: `pow` of a negative exponent is not correctly rounded

A Python `10 ** -9` (an int to a negative int power) is
`Value.VFloat(f_ = pow(10.0, -9.0))`, with `pow` from `core.math`. Native
builds give `1e-09`, as CPython does, which uses the same C library's
`pow`. Under `loup run` the same expression gives
`1.0000000000000009e-09`, and `10 ** -5` gives `1.0000000000000006e-05`;
`2.0 ** -30`, a power of two, is exact on both. A small Loup program
calling `pow` printed nothing at all under `loup run` (not even a line
before the call), so the repro is loup-python itself:
`PYTHONHOME=$PWD/build loup run src/main.loup script.py` with
`print(repr(10 ** -9))`. loup-python keeps the C library's `pow`, which
native builds need to match CPython digit for digit; the golden tests
that run on the `loup run` lane divide by a power of ten instead
(`fast_format`). Found and reported 2026-12-10: loup#2690 (`loup run`
only).

(The small program printed nothing because `loup run` does not call
`main` itself: see 46.)

## 46. Native: a list given to a `takes` parameter can be freed twice

A list given to a `takes` parameter and stored in an object (a
constructor's `this.items = xs`, or a function's `o.items = xs`) can
reach the object already freed, or be freed again later. Natively the
program below traps (exit 133) in the first few iterations, also with
`MallocScribble=1`; `loup run` prints `sum 500000`. The list is a local
made by a call; one given straight from a call's result arrives with a
garbage length and aborts (exit 134) on the first use. Some shapes ran
correctly (a local copied from a field and pushed to, 2 million times),
which is why a timing loop did not show it: loup-python ran its golden
tests intermittently with heap corruption (`pdb_stdin`, a libmalloc
assertion in `list_alloc_hdr` under `vmPopN`) when `BUILD_LIST`, list
slices, `sorted`, `list()`, `str.split` and `l + l` moved their new list
into the `PyList` this way.

```loup
class Elt {
    pub let n: int;
    new(n: int) {
        this.n = n;
    }
}

class BoxT {
    pub var items: list[Elt];
    new(takes xs: list[Elt]) {
        this.items = xs;
    }
}

func fresh(n: int): list[Elt] {
    var xs: list[Elt] = [];
    var i = 0;
    while (i < n) {
        xs.push(Elt(i));
        i += 1;
    }
    return xs;
}

func main(): void {
    var sum = 0;
    var i = 0;
    while (i < 100000) {
        var a = fresh(5);
        let b = BoxT(takes: a);
        sum += b.items.len();
        i += 1;
    }
    println(i"sum {$ sum $}");
}
```

(`loup run` needs `main();` at the end: it runs a script's top-level
statements and does not call `main` itself, while a native build refuses
top-level statements, E_TOPLEVEL_CONTROL_AOT.)

loup-python uses no `takes` of a list. Moving would save a copy and the
drop of the local: storing a new 10-int list in an object took 139 ns
copied and 101 ns moved when it worked, and Python's `l + l` of 10 items
1040 ns to 414 ns. Found and reported 2026-12-10: fixed on Loup main for
1.36.2, where `takes` is a borrow and the callee keeps its own copy, so
once loup-python is on 1.36.2 a list given to `takes` is safe natively
but is no longer a move that saves the copy.

## 47. Native: an interpolated string is a concatenation per piece

`i"t3({$ a $}{$ b $}{$ c $})"` of three string parameters compiles to six
calls of `__loup_runtime_str_concat`, five of `str_free` and three of
`any_payload`; `"t3(" + a + b + c + ")"` to four concatenations and three
frees (`loup-llvm src/main.loup out.ll`, 1.35.0). Neither makes the result
in one allocation, as `list.join` does. Measured in a small program, an
int's dict key `i"n{$ t $};"` took 99 ns against 111 for `"n" + t +
";"`, a str's `i"s{$ n $}:{$ s $}"` 169 ns against 147, and a two-item
tuple key the same either way (343 and 338 ns); building a list of the
parts and joining it took 394 ns. loup-python uses whichever measured
faster (`Interp.hashKey`, `PyRuntime.hashKeySlow`). Found 2026-12-10;
a cost, not reported.

## 48. Native: an object's size comes from slots colored across the program

loup-llvm gives each field name one slot for the whole program, by
greedy graph coloring: the names are taken in sorted order (bytewise, so
uppercase before `_` before lowercase), and each gets the lowest slot that
no name it shares a class with already has; a class's fields include the
ones it inherits (`struct_layouts.loup`, step 3 of the slot assignment).
An instance is then 32 bytes plus 8 for every slot up to the highest one
its fields hold, wherever its names were placed for other classes. A name
that is also a field of a class with many fields, the interpreter's above
all, can land on a high slot: `id`, a field of 17 of loup-python's
classes, sorted after 14 field names of `PyClass` and got slot 14, which
made a list (fields `id` and `items`) 152 bytes; `PyGen` was 488 bytes
and `PyIter` 672.

The size matters because the runtime takes a class instance of up to 128
bytes from its own free lists (`__loup_runtime_slab_alloc`, 16 size
classes of 8 to 128 bytes), and any larger one from `calloc`, whose free
is also slower: the 488-byte generator's allocation alone was 13 percent
of the samples of a loop that made generators.

What loup-python does: the classes made at run time (`PyList`, `PyTuple`,
`PyDict`, `PyInstance`, `PyIter`, `PyGen`, `PyBuiltin`, `PyCell`,
`PyMethod`, `PyRange`, `PySlice`, `PySuper`, `PyByteArray`, `PySet`) are
kept within 128 bytes: at most twelve fields, named so that no class with
many fields has the same name. The object id field is `addr` (it sorts
before the names that pushed `id` up), and `PyIter`'s, `PyGen`'s,
`PyInstance`'s, `PyBuiltin`'s and `PyCell`'s fields carry a prefix of
their own (`itPos`, `genKind`, `instKey`, `bName`, `cellScope`). `PyGen`
keeps its yes-or-no state in one int of `GF_*` bits and what only a step
object needs in a `GenStep`; `PyIter` keeps the list, tuple or dict it
reads in one `Value`; `PyDict` its two flags in one int.

To see a class's size, read the constant its construction passes to
`loup_arc_alloc_s` in the built executable, for example
`lldb -b -o "disassemble -n loup.Interp__vmMakeGenAt" build/loup-python`
and the `mov w0, #...` before the call. A field added to one of these
classes, or a field name shared with a large class, can push it past 128
bytes again; check the constant after such a change.

Reading a flag through a method instead of a field also has a cost: each
call is followed by a check for a pending exception, so `vmExec` grew by
3.4 KB when the generator's flags were read through methods in it and in
`genResumeK` (inlined into it), and loops that make no generator measured
3 percent slower. The hot paths read the bits in place
(`(g.genFlags & GF_STARTED) == 0`). Found 2026-12-13; a cost of the
layout model, not reported.
