# numba/numba at `6bb29300254a40d2be35a6c88906bd4ddaad2c4d`

## Q1

### Question

Why does numba's setup.py implement conditional build logic that defers numpy import until extension compilation phase rather than declaring it as a standard build dependency?

### Reference answer

Numba defers the NumPy import in setup.py to handle pip’s two-phase installation workflow, where dependency discovery occurs before build dependencies are installed. During the metadata phase (e.g., `setup.py egg_info`), NumPy is not yet available. Importing it at the top level would cause an ImportError and prevent pip from discovering that NumPy is a required build dependency. To address this, setup.py uses an `is_building()` check (setup.py: line 52-77) to distinguish metadata queries from actual build steps. The NumPy import is deferred to `get_ext_modules()` (setup.py: line 80-87), which is only executed during the build phase. NumPy is still declared in `setup_requires` (/testbed/setup.py: line 343), ensuring it is installed before compilation, while `ext_modules` is conditionally assigned only when building is requested (setup.py: line 353-354). This design resolves the circular dependency between dependency discovery and usage, while still allowing NumPy’s C API to be used during extension compilation.

### Our answer

## Why `setup.py` defers the numpy import to extension-compilation time

### The mechanism

`setup.py` does not import numpy at module scope. The import happens inside `get_ext_modules()` (setup.py, line 80), which is only invoked when a build is actually requested:

```python
if is_building():
    metadata['ext_modules'] = get_ext_modules()

setup(**metadata)
```

The import itself is at the top of `get_ext_modules`:

```python
def get_ext_modules():
    """
    Return a list of Extension instances for the setup() call.
    """
    # Note we don't import Numpy at the toplevel, since setup.py
    # should be able to run without Numpy for pip to discover the
    # build dependencies
    import numpy.distutils.misc_util as np_misc
```

The comment states the rationale directly: **`setup.py` must be able to run without numpy present, so that pip can discover the build dependencies.**

### Why that matters — the `is_building()` gate

`is_building()` (setup.py, line 52) parses `sys.argv` and returns `False` for purely informational commands:

```python
info_commands = ['--help-commands', '--name', '--version', '-V',
                 '--fullname', '--author', '--author-email',
                 '--maintainer', '--maintainer-email', '--contact',
                 '--contact-email', '--url', '--license', '--description',
                 '--long-description', '--platforms', '--classifiers',
                 '--keywords', '--provides', '--requires', '--obsoletes']
# Add commands that do more than print info, but also don't need
# any build step.
info_commands.extend(['egg_info', 'install_egg_info', 'rotate'])
```

Its docstring explains the contract: *"If False is returned, only an informational command is run. If True is returned, information about C extensions will have to be passed to the setup() function."*

So for `--name`, `--version`, `egg_info`, etc., `get_ext_modules()` is never called, and therefore numpy is never imported. This is exactly the phase pip uses to interrogate a source distribution before it has installed any build requirements.

### The chicken-and-egg problem being solved

`build_requires` is declared as:

```python
build_requires = [f'numpy >={min_numpy_build_version}']
```

and is passed into `setup()` via `metadata` (`setup_requires=build_requires`). If numpy were imported at the top of `setup.py`, then running `setup.py` at all — including the `egg_info`/`--name`/`--version` invocations pip performs to *read* `setup_requires` — would fail with `ImportError` on a clean environment where numpy is not yet installed. pip could never learn that numpy is needed, because the file that declares the requirement would crash before declaring it.

Deferring the import to `get_ext_modules()` breaks the cycle: the metadata (including `setup_requires`/`build_requires`) is readable with a bare Python, and numpy is only demanded once setuptools has actually resolved and installed the declared build requirements and moved on to compiling extensions.

### What numpy is actually needed for

The deferred import is not incidental — `get_ext_modules()` uses numpy's distutils machinery to compute the C-API compile/link flags that several extensions require:

```python
np_compile_args = np_misc.get_info('npymath')
```

`np_compile_args` is then splatted into the extensions that link against the numpy C API and `npymath`: `ext_dispatcher`, `ext_helperlib`, `ext_np_ufunc`, and `ext_nrt_python` (each via `**np_compile_args`). So the import is genuinely required for the build, but only for the build.

### Corroborating evidence from the conda recipe

`buildscripts/condarecipe.local/meta.yaml` lists numpy under `host` (not `build`), alongside `setuptools`, and carries the comment:

```yaml
requirements:
  # build and run dependencies are duplicated to avoid setuptools issues
  # when we also set install_requires in setup.py
```

This is consistent with the same design constraint: numpy is a host/build-time dependency for compiling the extensions, and the recipe deliberately duplicates build/run dependency declarations to work around setuptools' handling of `install_requires` in `setup.py`.

### Scope of the claim

The evidence supports the following, and no more: the comment in `get_ext_modules` states the intent (run without numpy so pip can discover build dependencies), `is_building()` gates the call so informational commands skip it, and `build_requires`/`setup_requires` is where numpy is declared. The evidence does not show the pip version(s) or setuptools behavior this was written against, nor any test asserting the no-numpy-at-import property — those would be needed to confirm the mechanism end-to-end rather than by the code's own stated intent.

_6 piece(s) of evidence · 14.8s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q2

### Question

What is the structure of the compilation pass pipeline in Numba's compiler architecture?

### Reference answer

Numba's compilation pass pipeline is an ordered call path in which the entry point compile_extra() instantiates a compiler pipeline class (default Compiler) and dispatches to pipeline.compile_extra(func) (numba/core/compiler.py: line 599-625); the compiler instance (via CompilerBase.__init__) creates a shared StateDict (self.state) that stores compilation artifacts (e.g., bc, func_ir, typemap, calltypes, cr) and is passed through all passes (numba/core/compiler.py: line 306-336), and before any PassManager pipeline runs CompilerBase.compile_extra() executes a pre-pipeline pass by directly calling ExtractByteCode().run_pass(self.state) to populate state['bc']—this happens outside PassManager.run() and therefore is not part of any PassManager.passes list (numba/core/compiler.py: line 348-361; numba/core/untyped_passes.py: line 52-69; numba/core/compiler_machinery.py: line 318-333); next, CompilerBase._compile_core() obtains an ordered list of PassManager pipelines from define_pipelines() and runs them in sequence until a compile result (state.cr) is produced (numba/core/compiler.py: line 378-416), where the default Compiler.define_pipelines() selects nopython first and then fallbacks to objectmode and interpreted pipelines depending on flags/status (numba/core/compiler.py: line 433-450); pipeline composition is handled by DefaultPassBuilder, where the nopython pipeline is explicitly assembled as untyped → typed → lowering by concatenating sub-pipelines (numba/core/compiler.py: line 453-481), with representative untyped work including TranslateByteCode producing state["func_ir"] from bytecode (numba/core/untyped_passes.py: line 72-88) and typed work including NopythonTypeInference (implemented in BaseTypeInference.run_pass) writing state.typemap/state.calltypes (numba/core/typed_passes.py: line 79-103; numba/core/typed_passes.py: line 149-152), and lowering work including NoPythonBackend (a LoweringPass) generating native code and setting state.cr (numba/core/compiler.py: line 483-494; numba/core/typed_passes.py: line 422-464); execution is driven by PassManager.run(state), which iterates the pipeline's pass list, retrieves each registered CompilerPass, and invokes _runPass(..., state) to call each pass's run_initialization, run_pass, and run_finalizer hooks on the same shared state (numba/core/compiler_machinery.py: line 29-105; numba/core/compiler_machinery.py: line 161-342).

### Our answer

# Structure of Numba's Compilation Pass Pipeline

## Overview

Numba's compiler is organized around a **`PassManager`** that holds an ordered list of **`CompilerPass`** instances. A `CompilerBase` subclass defines one or more `PassManager` instances via `define_pipelines()`; the compiler then runs them in sequence until one produces a result.

## The `PassManager` container

`numba/core/compiler_machinery.py` defines `PassManager` as "a named instance of a particular compilation pipeline" (evidence 3). Its constructor initializes `self.passes = []`, `self.exec_times = OrderedDict()`, `self._finalized = False`, and `self.pipeline_name = pipeline_name`.

Passes are appended with `add_pass(pss, description="")`, which validates the pass, appends a `(pss, description)` tuple, and resets `_finalized = False` (evidence 4):

```python
def add_pass(self, pss, description=""):
    self._validate_pass(pss)
    func_desc_tuple = (pss, description)
    self.passes.append(func_desc_tuple)
    self._finalized = False
```

`PassManager.run(state)` refuses to run unless `self.finalized` is true, then walks `self.passes` in order, looks up each pass's registered instance via `_pass_registry.get(pss).pass_inst`, and calls `self._runPass(idx, pass_inst, state)` for each `CompilerPass` (evidence 6). Errors are wrapped with a message of the form `"Failed in %s mode pipeline (step: %s)"` using the pipeline name and pass description.

`_runPass` (evidence 5) is where each pass actually executes. It:
- calls `pss.run_initialization`, `pss.run_pass`, and `pss.run_finalizer` in sequence, each wrapped in a `SimpleTimer` and checked to return `True`/`False` (a non-boolean return raises `ValueError`);
- enforces that `FunctionPass` instances have not emitted `ir.Dels` (`enforce_no_dels`);
- if `_ENFORCING` is set and the pass is registered as `mutates_CFG`, rebuilds the CFG or runs `PostProcessor`;
- records timings into `self.exec_times["%s_%s" % (index, pss.name())]`.

## Pass classes

`docs/source/developer/custom_pipeline.rst` (evidence 10) states that all passes inherit from `numba.compiler_machinery.CompilerPass`, with commonly used subclasses:
- `FunctionPass` — operates on a function at once and may mutate IR state;
- `AnalysisPass` — analysis only;
- `LoweringPass` — lowering only.

Passes are registered with `@register_pass(mutates_CFG=..., analysis_only=...)`. The example pass `ConstsAddOne` in `docs/source/developer/compiler_pass_example.py` (evidence 8) is a `FunctionPass` with `_name = "consts_add_one"` and a `run_pass(self, state)` method that walks `state.func_ir.blocks` and returns a `mutated` boolean.

## The default pipelines

`numba/core/compiler.py` defines `DefaultPassBuilder` (evidence 16), described as containing "the 'classic' default pipelines as pre-canned PassManager instances": `nopython`, `objectmode`, `interpreted`, `typed`, `untyped`, and `nopython lowering`. Its static methods are `define_nopython_pipeline`, `define_nopython_lowering_pipeline`, `define_typed_pipeline`, `define_untyped_pipeline`, `define_objectmode_pipeline`, and `define_interpreted_pipeline`.

### `define_nopython_pipeline`

This is the composite pipeline (evidence 15). It composes three sub-pipelines by extending one `PassManager`'s `passes` list:

```python
pm = PassManager(name)
untyped_passes = dpb.define_untyped_pipeline(state)
pm.passes.extend(untyped_passes.passes)
typed_passes = dpb.define_typed_pipeline(state)
pm.passes.extend(typed_passes.passes)
lowering_passes = dpb.define_nopython_lowering_pipeline(state)
pm.passes.extend(lowering_passes.passes)
```

### `define_untyped_pipeline` (evidence 13)

Builds a `PassManager` named `'untyped'` with, in order:
1. `TranslateByteCode` ("analyzing bytecode") and `FixupArgs` ("fix up args") — only if `state.func_ir is None`;
2. `IRProcessing` ("processing IR");
3. `WithLifting` ("Handle with contexts");
4. if `not state.flags.no_rewrites`: `RewriteSemanticConstants`, `DeadBranchPrune`, `GenericRewrites`;
5. `InlineClosureLikes` ("inline calls to locally defined closures");
6. `MakeFunctionToJitFunction` ("convert make_function into JIT functions");
7. `InlineInlinables` ("inline inlinable functions");
8. if `not state.flags.no_rewrites`: `DeadBranchPrune` again;
9. `FindLiterallyCalls`, `LiteralUnroll`;
10. if `state.flags.enable_ssa`: `ReconstructSSA` ("ssa");
11. `pm.finalize()`.

### `define_objectmode_pipeline` (evidence 14)

Builds a `PassManager` named `'object'`:
1. if `state.func_ir is None`: `TranslateByteCode`, `FixupArgs`; else `PreLowerStripPhis` ("remove phis nodes") — the comment notes this branch is reached "if it's a fallback from nopython mode";
2. `IRProcessing`;
3. if `utils.PYVERSION >= (3, 7)`: `CanonicalizeLoopEntry`, `CanonicalizeLoopExit` (needed to adjust for looplifting);
4. `ObjectModeFrontEnd` ("object mode frontend");
5. `InlineClosureLikes`, `MakeFunctionToJitFunction`;
6. `AnnotateTypes`, `IRLegalization`, `ObjectModeBackEnd` ("object mode backend");
7. `pm.finalize()`.

### `define_interpreted_pipeline` (evidence 12)

The smallest pipeline: a `PassManager` named `"interpreted"` containing a single pass, `CompileInterpMode` ("compiling with interpreter mode"), then `pm.finalize()`.

## The compiler driver

`CompilerBase` (evidence 17) holds a `StateDict` (`self.state`) with fields for each stage's results (`bc`, `func_id`, `func_ir`, `lifted`, `typemap`, `calltypes`, `type_annotation`, `metadata`, `parfor_diagnostics`, `status`, etc.). It exposes `compile_extra(func)` and `compile_ir(func_ir, ...)`, both of which delegate to `_compile_core()`.

`_compile_core()` calls `self.define_pipelines()` to get a list of `PassManager`s and iterates over them:

```python
pms = self.define_pipelines()
for pm in pms:
    pipeline_name = pm.pipeline_name
    ...
    self.state.metadata['pipeline_times'] = {pipeline_name: pm.exec_times}
    is_final_pipeline = pm == pms[-1]
    try:
        pm.run(self.state)
        if self.state.cr is not None:
            break
    except _EarlyPipelineCompletion as e:
        res = e.result
        break
    except Exception as e:
        self.state.status.fail_reason = e
        if is_final_pipeline:
            raise e
else:
    raise CompilerError("All available pipelines exhausted")
```

So pipelines are tried in order; a pipeline that sets `state.cr` (or raises `_EarlyPipelineCompletion`) ends compilation, and an exception in a non-final pipeline allows fallback to the next one.

`define_pipelines` is abstract on `CompilerBase` (`raise NotImplementedError()`). The default `Compiler` (evidence 18) implements it as:

```python
pms = []
if not self.state.flags.force_pyobject:
    pms.append(DefaultPassBuilder.define_nopython_pipeline(self.state))
if self.state.status.can_fallback or self.state.flags.force_pyobject:
    pms.append(DefaultPassBuilder.define_objectmode_pipeline(self.state))
if self.state.status.can_giveup:
    pms.append(DefaultPassBuilder.define_interpreted_pipeline(self.state))
return pms
```

This is the "objmode fallback behaviour": nopython is attempted first, then object mode, then interpreted mode, each gated by the corresponding status flag.

## Customization

`docs/source/developer/custom_pipeline.rst` (evidence 10) documents that a custom compiler is made by subclassing `CompilerBase` and supplying it via the `pipeline_class` keyword to `@jit`/`@generated_jit`, limiting the custom pipeline's effect to the decorated function. The example `MyCompiler` (evidence 8) does:

```python
pm = DefaultPassBuilder.define_nopython_pipeline(self.state)
pm.add_pass_after(ConstsAddOne, IRProcessing)
pm.finalize()
return [pm]
```

`add_pass_after(pass_cls, location)` inserts a pass relative to an existing pass class. `docs/source/developer/custom_pipeline.rst` also documents `NUMBA_DEBUG_PRINT_AFTER` for observing IR changes after named passes, and that per-pass timings are stored in `compile_result.metadata['pipeline_times'][pipeline_name]` (evidence 8 shows `compile_result.metadata['pipeline_times']['nopython']`).

## Concrete pipeline instances in tests

Two test-defined pipelines illustrate the same structure:

- `numba/tests/test_mixed_tuple_unroller.py::get_pipeline` (evidence 9) builds a `PassManager("custom_pipeline")` from scratch, adding untyped passes (`TranslateByteCode`, `IRProcessing`, `InlineClosureLikes`, optionally `PartialTypeInference` and `IterLoopCanonicalization`, `SimplifyCFG`), then typed passes (`ResetTypeInfo` if partial typing, `NopythonTypeInference`), then `IRLegalization`, `PreserveIR`, and `NoPythonBackend`, then `pm.finalize()`.
- `numba/tests/test_inlining.py::gen_pipeline` (evidence 20) builds a `PassManager('inline_test')` with `TranslateByteCode`, `FixupArgs`, `IRProcessing`, `WithLifting`, conditional rewrites, `InlineClosureLikes`, `NopythonTypeInference`, `AnnotateTypes`, conditional parfor passes, a `test_pass`, `IRLegalization`, `PreserveIR`, `NoPythonBackend`, and `DumpParforDiagnostics`.
- `numba/tests/test_ir_inlining.py::define_pipelines` (evidence 22) takes the default nopython pipeline, sets `pipeline._finalized = False`, calls `pipeline.add_pass_after(PreserveIR, IRLegalization)`, and re-finalizes.

## Conceptual stage sequence

`docs/source/developer/architecture.rst` (evidence 1) describes the conceptual stages that these passes implement: Stage 1 analyze bytecode (CFG/dataflow), Stage 2 generate Numba IR, Stage 3 macro expansion, Stage 4 rewrite untyped IR, Stage 5 infer types, Stage 6a rewrite typed IR, Stage 6b automatic parallelization (only when `parallel=True`), Stage 7a/7b generate nopython/object-mode LLVM IR, and Stage 8 compile LLVM IR to machine code. The doc notes the `@jit` decorator "ultimately calls `numba.compiler.compile_extra()`".

## Scope note

The evidence shows the pipeline structure as defined in `numba/core/compiler.py`, `numba/core/compiler_machinery.py`, `numba/core/untyped_passes.py`, and the cited docs/tests. The bodies of `define_typed_pipeline` and `define_nopython_lowering_pipeline` are referenced by name (evidence 15, 16) but their full pass lists are not present in this evidence, so the exact ordering of typed and lowering passes is not established here. Likewise, the bodies of the individual pass classes in `numba/core/untyped_passes.py` (evidence 21) are listed by name and line number but not shown.

_22 piece(s) of evidence · 12.1s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q3

### Question

What inheritance relationships exist between LiteralStrKeyDict and other container types in Numba's type system hierarchy?

### Reference answer

LiteralStrKeyDict is a composite tuple-like container type in Numba's type hierarchy: it uses multiple inheritance from Literal and NamedTuple (numba/core/types/containers.py: line 707-710). This places it on the NamedTuple/BaseTuple (tuple-like) branch rather than the standard dictionary container branch: NamedTuple inherits from _HeterogeneousTuple and BaseNamedTuple (numba/core/types/containers.py: line 395-399), both of which derive from BaseTuple (numba/core/types/containers.py: line 268-280; line 373-374), and BaseTuple derives from ConstSized and Hashable (numba/core/types/containers.py: line 139-142), which ultimately derive from Type (numba/core/types/abstract.py: line 314-320; line 308-312; line 239-243; line 80-83). In contrast, the regular dict container type is DictType(IterableType, InitialValue) (numba/core/types/containers.py: line 648-650), so LiteralStrKeyDict is not a DictType subclass (numba/core/types/containers.py: line 707-710).

### Our answer

## Inheritance relationships of `LiteralStrKeyDict`

### Direct bases

`LiteralStrKeyDict` is declared in `numba/core/types/containers.py` as:

```python
class LiteralStrKeyDict(Literal, NamedTuple):
```

So it has **two direct base classes**:

1. **`Literal`** — defined in `numba/core/types/abstract.py`. `Literal` is itself a subclass of `Type` (`class Literal(Type):`), and is the base class for all literal types in Numba. `LiteralStrKeyDict` inherits from it the literal machinery: `_literal_init`, the `literal_value` property, and the `literal_type` property. The `__init__` body confirms this by calling `self._literal_init(literal_value)` before doing anything else.

2. **`NamedTuple`** — the named-tuple type from `numba/core/types/containers.py`. The `__init__` body explicitly invokes `NamedTuple.__init__(self, tys, self.tuple_ty)`, passing the value types and a locally constructed `namedtuple` class (`self.tuple_ty = namedtuple("_ntclazz", " ".join(strkeys))`). This is the source of the tuple-like behavior: the `key` property returns `self.tuple_ty._fields, self.types, str(self.literal_value)`, i.e. it keys off the named-tuple fields.

### Relationship to `Container`

`Container` is defined in `numba/core/types/abstract.py` as `class Container(Sized, IterableType)`. The evidence does **not** show `LiteralStrKeyDict` (or `Literal`, or `NamedTuple`) inheriting from `Container`. The only inheritance edges the evidence actually exhibits for `LiteralStrKeyDict` are the two direct bases above, plus `Literal → Type`. Any claim that `LiteralStrKeyDict` is a `Container` would be unsupported by this evidence.

### Relationship to `DictType` / `numba.typed.Dict`

`LiteralStrKeyDict` is **not** a subclass of `DictType`. The two are distinct types that happen to share a family of overloads in `numba/typed/dictobject.py`:

- `DictType` is registered with `@register_model(DictType)` and gets its methods via `@overload_method(types.DictType, ...)`.
- `LiteralStrKeyDict` gets its own separate set of `@overload_method(types.LiteralStrKeyDict, ...)` registrations (`values`, `keys`, `get`, `copy`, `items`, plus banned mutators).

The documentation (`docs/source/reference/pysupported.rst`) describes the two as separate features — "Typed Dict" (`numba.typed.Dict`) versus "Heterogeneous Literal String Key Dictionary" (`LiteralStrKeyDict`) — and states that `LiteralStrKeyDict` "inherits from `Literal`", not from the typed-dict type.

### The tuple/literal ambiguity

A comment in `numba/typed/dictobject.py` (immediately above the `operator.eq` lowering for `LiteralStrKeyDict`) states:

> have to lower_builtin as this inherits from tuple and literal, both of which provide a match, hence ambiguous before proper resolution gets a chance

This is direct confirmation that the dual inheritance (`Literal` + `NamedTuple`, where the latter is tuple-derived) is the reason `LiteralStrKeyDict` needs an explicit `@lower_builtin(operator.eq, types.LiteralStrKeyDict, types.LiteralStrKeyDict)` rather than relying on overload resolution.

### Summary of the edges shown by the evidence

| Subclass | Direct base(s) | Source |
|---|---|---|
| `LiteralStrKeyDict` | `Literal`, `NamedTuple` | `numba/core/types/containers.py` |
| `Literal` | `Type` | `numba/core/types/abstract.py` |
| `Container` | `Sized`, `IterableType` | `numba/core/types/abstract.py` |

The evidence shows no inheritance edge connecting `LiteralStrKeyDict` to `Container` or to `DictType`; the relationship to `DictType` is one of parallel overload registration in `numba/typed/dictobject.py`, not subclassing.

_6 piece(s) of evidence · 11.7s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q4

### Question

What are the main categories of instruction types defined in Numba's intermediate representation (IR) system and their specific operational roles?

### Reference answer

Numba's IR defines a small hierarchy of instruction categories with distinct roles. At the root, Inst is the base for all IR instructions and provides the common API surface (e.g., list_vars()) (numba/core/ir.py: line 302-312). Above that, Stmt (statement) represents instructions that can appear standalone inside a basic block (Block) (numba/core/ir.py: line 335-339); typical operational roles include binding values to variables via Assign (numba/core/ir.py: line 833-843) and performing state-changing actions like SetItem, SetAttr, and Del (numba/core/ir.py: line 584-600, line 641-650, line 684-692). Expr (expression) represents an instruction that "can only be part of a larger statement" (i.e., it is not itself a standalone block statement) (numba/core/ir.py: line 366-370), and it models value-producing operations such as binop, unary, call, build_map, iterator operations like getiter/iternext, and special nodes like cast (numba/core/ir.py: line 391-399, line 413-418, line 421-426, line 447-451, line 467-478, line 522-529). Finally, Terminator is a specialized kind of Stmt that must be the last statement in a block and must either exit the function or jump to another block (with targets reported by get_targets()) (numba/core/ir.py: line 350-359); its operational role is control-flow transfer via Return/Raise (function exit) and Jump/Branch (unconditional/conditional branching) (numba/core/ir.py: line 695-709, line 777-794, line 796-810, line 813-830).

### Our answer

# Numba IR Instruction Categories and Their Operational Roles

The evidence supports a categorization of Numba IR instructions along two axes: **structural node classes** (defined in `numba/core/ir.py`) and **operation kinds** (the `op` string on an `Expr`, dispatched in `numba/core/typeinfer.py::typeof_expr`). The two are complementary — the class hierarchy defines what an instruction *is*, while the `op` tag defines what it *does*.

## 1. Structural node classes (`numba/core/ir.py`)

### `Expr` — expressions
`Expr(Inst)` is documented as "An IR expression (an instruction which can only be part of a larger statement)." It carries an `op` string, a `Loc`, and keyword operands stored in `_kws`, with attribute access proxied via `__getattr__`/`__setattr__`. Its classmethods are the constructors for each expression kind:

- **Arithmetic/logical:** `binop`, `inplace_binop` (takes both `fn` and `immutable_fn`), `unary`
- **Calls:** `call(func, args, kws, loc, vararg=None)`
- **Container construction:** `build_tuple`, `build_list`, `build_set`, `build_map(items, size, literal_value, value_indexes, loc)`
- **Iteration:** `pair_first`, `pair_second`, `getiter`, `iternext`, `exhaust_iter(value, count, loc)`
- **Attribute/subscript access:** `getattr`, `getitem`, `typed_getitem(value, dtype, index, loc)`, `static_getitem(value, index, index_var, loc)`
- **Type/control:** `cast`, `phi`, `make_function(name, code, closure, defaults, loc)`, `null`

`Expr` also exposes `list_vars()` (used by `_get_operands` to enumerate operands of a `unary` expression) and `infer_constant()`.

### `Intrinsic` — low-level callables
`Intrinsic(EqualityCheckMixin)` is "A low-level 'intrinsic' function. Suitable as the callable of a 'call' expression." Its `name` is "backend-defined and will be inserted as-is in the generated low-level IR," and its `type` is "the equivalent Numba signature of calling the intrinsic." It stores `name`, `type`, `args`, `loc`. This is the node that lets an `Expr.call` reference a backend primitive rather than a Python function.

### Other node classes (named in `TestIRNodes`)
The test class `TestIRNodes` enumerates the IR node surface by test name, which is direct evidence of the node taxonomy: terminators (`test_terminator`, `test_jump`, `test_return`, `test_raise`, `test_staticraise`, `test_branch`), statements (`test_setitem`, `test_staticsetitem`, `test_delitem`, `test_del`, `test_setattr`, `test_delattr`, `test_assign`, `test_print`, `test_storemap`, `test_yield`, `test_enterwith`), and value nodes (`test_arg`, `test_const`, `test_global`, `test_var`, `test_intrinsic`, `test_undefinedtype`), plus structural constructs (`test_loop`, `test_with`). The bodies of these tests are not in evidence, so their exact assertions are not available.

## 2. Operation kinds and their roles (`typeof_expr` in `numba/core/typeinfer.py`)

`typeof_expr(self, inst, target, expr)` is the type-inference dispatcher keyed on `expr.op`. It is the clearest evidence of the operational roles of each expression kind:

| `expr.op` | Operational role (per `typeof_expr`) |
|---|---|
| `call` | If `expr.func` is an `ir.Intrinsic`, the signature is taken directly (`sig = expr.func.type`) and the return type is recorded plus `add_calltype(expr, sig)`; otherwise delegates to `typeof_call`. |
| `getiter`, `iternext` | Routed to `typeof_intrinsic_call` with the op name and `expr.value`. |
| `exhaust_iter` | Produces an `ExhaustIterConstraint(target, count=expr.count, iterator=expr.value)`. |
| `pair_first` / `pair_second` | Produce `PairFirstConstraint` / `PairSecondConstraint` over `expr.value`. |
| `binop` / `inplace_binop` | Routed to `typeof_intrinsic_call` with `expr.fn` and `(expr.lhs, expr.rhs)`. |
| `unary` | Routed to `typeof_intrinsic_call` with `expr.fn` and `expr.value`. |
| `static_getitem` | Produces `StaticGetItemConstraint(value, index, index_var)` and records a call. |
| `getitem` | Routed to `typeof_intrinsic_call` with `operator.getitem`, `expr.value`, `expr.index`. |
| `typed_getitem` | Produces `TypedGetItemConstraint(value, dtype, index)` and records a call. |
| `getattr` | Produces `GetAttrConstraint(attr, value, inst)`. |
| `build_tuple` / `build_list` / `build_set` | Produce `BuildTupleConstraint` / `BuildListConstraint` / `BuildSetConstraint` over `expr.items`. |
| `build_map` | Produces `BuildMapConstraint(items, special_value=expr.literal_value, value_indexes=expr.value_indexes)`. |
| `cast` | Emits a `Propagate(dst=target.name, src=expr.value.name)`. |
| `phi` | Emits a `Propagate` for each `incoming_values` entry that is not `ir.UNDEFINED`. |
| `make_function` | Locks the target type to `types.MakeFunctionLiteral(expr)` with `literal_value=expr`. |
| anything else | Raises `UnsupportedError("Unsupported op-code encountered: %s")`. |

So the operational roles split into: **intrinsic-call dispatch** (`call`, `getiter`, `iternext`, `binop`, `inplace_binop`, `unary`, `getitem`), **constraint emission** (`exhaust_iter`, `pair_first`, `pair_second`, `static_getitem`, `typed_getitem`, `getattr`, `build_*`), **dataflow propagation** (`cast`, `phi`), and **literal locking** (`make_function`).

## 3. Operand extraction by op kind (`_get_operands`, `numba/np/ufunc/array_exprs.py`)

`_get_operands` independently confirms the operand shape of three op kinds: `binop` → `(ir_expr.lhs, ir_expr.rhs)`; `unary` → `ir_expr.list_vars()`; `call` → `ir_expr.args`. Any other op raises `NotImplementedError`. This shows that `binop`, `unary`, and `call` are the expression kinds the array-expression rewriter recognizes.

## 4. Control-flow / block-creating instructions

`NEW_BLOCKERS` in `numba/core/controlflow.py` is documented as "List of bytecodes creating a new block in the control flow graph (in addition to explicit jump labels)" and is defined as `frozenset(['SETUP_LOOP', 'FOR_ITER', 'SETUP_WITH'])`. These are the bytecode-level instructions that terminate a block and start a new one. The corresponding handlers appear across the bytecode-processing layers:

- `TraceRunner.op_SETUP_LOOP` / `op_SETUP_WITH` (`numba/core/byteflow.py`)
- `Interpreter.op_SETUP_LOOP` / `op_SETUP_WITH` (`numba/core/interpreter.py`)
- `DataFlowAnalysis.op_SETUP_LOOP` / `op_SETUP_WITH` (`numba/core/dataflow.py`)

The `Interpreter` class is documented as "A bytecode interpreter that builds up the IR," and its opcode handlers (`op_*`) are the translation layer from Python bytecode into IR nodes — e.g. `op_BINARY_ADD` → `_binop`, `op_INPLACE_ADD` → `_inplace_binop`, `op_BUILD_TUPLE`/`op_BUILD_LIST`/`op_BUILD_SET`/`op_BUILD_MAP` → the corresponding `Expr.build_*` constructors, `op_GET_ITER`/`op_FOR_ITER` → `getiter`/`iternext`, `op_MAKE_FUNCTION`/`op_MAKE_CLOSURE` → `make_function`, `op_YIELD_VALUE` → `yield`, `op_RAISE_VARARGS` → `raise`, `op_RETURN_VALUE` → `return`, and the jump family (`op_JUMP_ABSOLUTE`, `op_JUMP_FORWARD`, `op_POP_JUMP_IF_*`, `op_JUMP_IF_*_OR_POP`) → branch/jump terminators.

## Summary of categories

1. **Expression nodes (`Expr`)** — the largest category, subdivided by `op` into arithmetic (`binop`, `inplace_binop`, `unary`), calls (`call`, with `Intrinsic` as a special callable), container construction (`build_tuple/list/set/map`), iteration (`getiter`, `iternext`, `exhaust_iter`, `pair_first`, `pair_second`), access (`getattr`, `getitem`, `typed_getitem`, `static_getitem`), and type/control (`cast`, `phi`, `make_function`, `null`).
2. **Intrinsic nodes (`Intrinsic`)** — backend-defined low-level callables usable as the `func` of a `call`.
3. **Statement/terminator nodes** — named in `TestIRNodes` (jump, return, raise, staticraise, branch, setitem, delitem, setattr, delattr, assign, print, storemap, yield, enterwith, loop, with).
4. **Value nodes** — arg, const, global, var, undefinedtype (named in `TestIRNodes`).
5. **Block-creating bytecode instructions** — `SETUP_LOOP`, `FOR_ITER`, `SETUP_WITH` (`NEW_BLOCKERS`).

**Scope caveat:** the bodies of the `TestIRNodes` test methods and of the `op_*` handlers in `byteflow.py`, `interpreter.py`, and `dataflow.py` are elided in the evidence (shown as `...`), so the exact per-node semantics of the statement/terminator/value classes and of the block-creating handlers are not directly evidenced here — only their names and, for `NEW_BLOCKERS`, the set membership. The `typeof_expr` body is fully present and is the strongest direct evidence for the operational roles of expression ops.

_9 piece(s) of evidence · 16.1s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q5

### Question

How does Numba implement its multi-layered visualization architecture to provide code annotations, CFG inspection, and disassembly rendering across different output formats?

### Reference answer

Numba's inspection/visualization support is implemented as cooperating pieces rather than a single explicitly named "visualization architecture". The user-facing entry points are the dispatcher methods: inspect_types() is documented to print/return Numba IR–annotated code and supports pretty=True, which returns an Annotate object for rich display (numba/core/dispatcher.py: line 480-527). inspect_cfg() returns either a single CFG for a given signature or, if no signature is provided, a dict mapping signatures to results (numba/core/dispatcher.py: line 529-549). inspect_disasm_cfg() likewise returns either a single disassembly-CFG result for a given signature or a per-signature dict (numba/core/dispatcher.py: line 551-569).Under the hood, the dispatcher delegates to the compiled library. CodeLibrary.get_function_cfg() extracts an LLVM function CFG via ll.get_function_cfg(fn) and wraps the DOT graph in a _CFG object (numba/core/codegen.py: line 326-333). CodeLibrary.get_disasm_cfg() obtains an ELF object and forwards it to disassemble_elf_to_cfg(elf) (numba/core/codegen.py: line 335-344).Different output formats are handled by representation hooks on the returned objects. _CFG.__repr__() returns DOT text and _CFG.display() delegates viewing/rendering to ll.view_dot_graph(...) (numba/core/codegen.py: line 55-78). Annotate._repr_html_() provides HTML for notebooks and Annotate.__repr__() provides an ANSI/text form for terminals (numba/core/annotations/pretty_annotate.py: line 224-283). For disassembly CFGs, disassemble_elf_to_cfg() returns a DisasmCFG object with _repr_svg_() for notebook SVG output and __repr__() for terminal text output (numba/misc/inspection.py: line 43-60).

### Our answer

# Numba's Multi-Layered Visualization Architecture

Numba exposes three distinct inspection surfaces on `_DispatcherBase` (numba/core/dispatcher.py), each backed by a different rendering pipeline. The layers are: (1) **type/IR annotation** via `inspect_types` → `Annotate` → Jinja2 templates; (2) **CFG inspection** via `inspect_cfg` → `_CFG` → `ll.view_dot_graph`; and (3) **disassembly CFG** via `inspect_disasm_cfg` → `disassemble_elf_to_cfg` → radare2/graphviz. Each layer is environment-aware, choosing between terminal (ANSI/ASCII) and notebook (HTML/SVG) output.

---

## Layer 1: Type/IR Annotation (`inspect_types`)

### Entry point and dispatch

`_DispatcherBase.inspect_types(self, file=None, signature=None, pretty=False, style='default', **kwargs)` (numba/core/dispatcher.py) branches on `pretty`:

- **`pretty=False`** (default): iterates `self.overloads` and prints `res.type_annotation` to `file` (defaulting to `sys.stdout`), separated by `'-'*80` and `'='*80` rules. This is the plain-text path.
- **`pretty=True`**: raises `ValueError` if `file` is not `None`, then imports and returns `Annotate(self, signature=signature, style=style)` from `numba.core.annotations.pretty_annotate`. The docstring notes `pygments` must be installed for this path.

The documentation (docs/source/reference/jit-compilation.rst) confirms the contract: "If *pretty* is set to True then colored ANSI will be produced in a terminal and HTML in a notebook."

### The `Annotate` wrapper

`Annotate.__init__(self, function, signature=None, **kwargs)` (numba/core/annotations/pretty_annotate.py):

1. Reads `style = kwargs.get('style', 'default')`.
2. Raises `ValueError('function need to be jitted for at least one signature')` if `not function.signatures`.
3. Calls `ann = function.get_annotation_info(signature=signature)` and stores it as `self.ann`.
4. For each `(k, v)` in `ann.items()`, computes two highlighted renderings of the reformatted code:
   - `res = hllines(reform_code(v), style)` — HTML-highlighted lines
   - `rest = htlines(reform_code(v), style)` — ANSI-highlighted lines
   
   and zips them with `v['python_lines']` into `v['pygments_lines'] = [(a,b,c,d) for (a,b),c,d in zip(v['python_lines'], res, rest)]`.

### Data source: `get_annotation_info`

`_DispatcherBase.get_annotation_info(self, signature=None)` (numba/core/dispatcher.py) builds an `OrderedDict` keyed by `(ta.func_id.filename + ':' + str(ta.func_id.firstlineno + 1), ta.signature)`, where `ta = cres.type_annotation`. The value is `ta.annotate_raw()[key]`. If `signature` is `None`, it iterates `self.signatures`; otherwise it uses `[signature]`.

### Raw annotation assembly

`TypeAnnotation.annotate_raw(self)` (numba/core/annotations/type_annotations.py) is the format-agnostic producer. Its docstring states: "This returns 'raw' annotation information i.e. it has no output format specific markup included." It:

- Builds `python_source = SourceLines(self.func_id.func)` and `ir_lines = self.prepare_annotations()`.
- Defines a nested `add_ir_line(func_data, line)` that strips the line, detects a trailing `'pyobject'` (setting `line_type = 'pyobject'` and stripping the marker), appends `(line_str, line_type)` to `func_data['ir_lines'][num]`, and records indentation length in `func_data['ir_indent'][num]`.
- Handles **lifted loops**: if `self.lifted_from is not None and self.lifted_from[1]['num_lifted_loops'] > 0`, it annotates the original Python function using the lifted loop's IR, tags `python_tags[num] = 'object_tag'` when a `pyobject` line is found, and decrements `num_lifted_loops`.
- Otherwise, for a new `func_key`, it initializes `func_data` with `filename`, `funcname`, `python_lines`, `python_indent`, `python_tags`, `ir_lines`, `ir_indent`, and `num_lifted_loops`, then populates per-line entries, tagging lifted lines as `'lifted_tag'` and pyobject lines as `'object_tag'`.

### Dual-format rendering

Two Pygments-based helpers produce the two output encodings:

- `hllines(code, style)` (numba/core/annotations/pretty_annotate.py): uses `PythonLexer` + `HtmlFormatter(noclasses=True, style=style, nowrap=True)`, returns `res.splitlines()`.
- `htlines(code, style)` (numba/core/annotations/pretty_annotate.py): uses `PythonLexer` + `TerminalFormatter(style=style)`, returns `res.splitlines()`. A comment notes "TerminalFormatter does not support themes, Terminal256 should, but seem to not work."

Both raise `ImportError("please install the 'pygments' package")` if Pygments is absent.

### Template selection

`Annotate` implements two dunder renderers:

- `_repr_html_(self)` returns `get_html_template().render(func_data=self.ann)`.
- `__repr__(self)` returns `get_ansi_template().render(func_data=self.ann)`.

`get_html_template()` (numba/core/annotations/pretty_annotate.py) returns a Jinja2 `Template` (raising `ImportError("please install the 'jinja2' package")` otherwise) containing an inline HTML document with CSS classes `.annotation_table`, `.object_tag`, `.lifted_tag`, `.ir_code`, `.metadata`, `.annotations`, `.hidden`, `.buttons`. It iterates `func_data.keys()`, emitting a metadata block (function name, filename, signature) and a table whose rows use `<details>/<summary>` to nest IR lines under Python lines, applying `python_tags` and `ir_indent` for styling.

`get_ansi_template()` (same file) returns a Jinja2 `Template` emitting ANSI escape codes (`\x1b[34m` for blue metadata, `\x1b[41m` for the IR-line-type background, `\x1b[39;49;00m` to reset), iterating the same `func_data` structure.

### Separate HTML writer

`TypeAnnotation.html_annotate(self, outfile)` (numba/core/annotations/type_annotations.py) is a distinct HTML path: it calls `self.annotate_raw()`, deep-copies `func_data`, converts `python_indent` and `ir_indent` values into `'&nbsp;' * amount` strings, then loads `template.html` from the package directory (`os.path.join(os.path.dirname(__file__))`) and renders it with Jinja2, writing to `outfile`. This is the file-based HTML dump path (distinct from the in-notebook `_repr_html_`).

---

## Layer 2: CFG Inspection (`inspect_cfg`)

`_DispatcherBase.inspect_cfg(self, signature=None, show_wrapper=None)` (numba/core/dispatcher.py):

- If `signature is not None`: fetches `cres = self.overloads[signature]`, `lib = cres.library`, and selects a function name:
  - `show_wrapper == 'python'` → `cres.fndesc.llvm_cpython_wrapper_name`
  - `show_wrapper == 'cfunc'` → `cres.fndesc.llvm_cfunc_wrapper_name`
  - otherwise → `cres.fndesc.mangled_name`
  
  Then returns `lib.get_function_cfg(fname)`.
- If `signature is None`: returns `dict((sig, self.inspect_cfg(sig, show_wrapper=show_wrapper)) for sig in self.signatures)`.

The returned object is a `_CFG` (numba/core/codegen.py), which "Wraps the CFG graph for different display method." Its `__init__(self, dot)` stores `self.dot`; `__repr__(self)` returns `self.dot` (the DOT-format string); and `display(self, filename=None, view=False)` returns `ll.view_dot_graph(self.dot, filename=filename, view=view)`.

The documentation (docs/source/reference/jit-compilation.rst) describes the contract: CFG objects "can be stringified (`str` or `repr`) to get the textual representation of the graph in DOT format. Or, use its `.display(filename=None, view=False)` method to plot the graph." The `view=True` option opens the plot in the system default application (PDF), and "In IPython notebook, the returned object can be plot inlined."

---

## Layer 3: Disassembly CFG (`inspect_disasm_cfg`)

`_DispatcherBase.inspect_disasm_cfg(self, signature=None)` (numba/core/dispatcher.py):

- If `signature is not None`: `cres = self.overloads[signature]`, `lib = cres.library`, returns `lib.get_disasm_cfg()`.
- Otherwise: returns `dict((sig, self.inspect_disasm_cfg(sig)) for sig in self.signatures)`.

The docstring records the external dependencies: "Requires python package: r2pipe. Requires radare2 binary on $PATH. Notebook rendering requires python package: graphviz."

The rendering itself lives in `disassemble_elf_to_cfg(elf)` (numba/misc/inspection.py), whose docstring states it "Gets the CFG of the disassembly of an ELF object, elf, and renders it appropriately depending on the execution environment (terminal/notebook)." It:

1. Imports `r2pipe`, raising `RuntimeError("r2pipe package needed for disasm CFG")` on failure.
2. Defines a nested `get_rendering(cmd=None)` that writes the ELF bytes to a `NamedTemporaryFile(delete=False)`, then opens radare2 via `r2pipe.open(f.name, flags=['-e io.cache=true', '-e scr.color=1'])` (the first flag fixes relocations, the second requests 16-bit ANSI colour), runs `r.cmd('af;%s' % cmd)`, and quits. If radare2 is missing from `$PATH`, it raises a `RuntimeError` pointing to the radare2 GitHub URL.
3. Defines a `DisasmCFG` class with two renderers:
   - `_repr_svg_(self)`: imports `graphviz` (raising `RuntimeError("graphviz package needed for disasm CFG")` otherwise), calls `get_rendering(cmd='agfd')`, applies a cosmetic `fontname="Courier",` → `fontname="Courier",fontsize=6,` replacement, wraps in `graphviz.Source(...)`, and returns `src.pipe('svg').decode('UTF-8')`. This is the notebook/SVG path.
   - `__repr__(self)`: returns `get_rendering(cmd='agf')` — the ASCII terminal path.
4. Returns `DisasmCFG()`.

The documentation (docs/source/reference/jit-compilation.rst) confirms: "This function is execution environment aware and will produce SVG output in Jupyter notebooks and ASCII in terminals," and shows a sample ASCII rendering with box-drawing characters and branch arrows.

---

## Cross-cutting: Highlighted dumps

A parallel highlighting mechanism serves the environment-variable-driven dumps (IR, LLVM, assembly), gated by `config.HIGHLIGHT_DUMPS` (read from `NUMBA_HIGHLIGHT_DUMPS` in `process_environ`, numba/core/config.py).

`dump(header, body, lang)` (numba/core/codegen.py) checks `config.HIGHLIGHT_DUMPS`; if set, it imports Pygments and selects a lexer from `lexer_map = {'llvm': llvm_lexer, 'asm': gas_lexer}` (using `GasLexer` and `LlvmLexer`), then prints via `highlight(arg, lexer(), Terminal256Formatter(style=by_colorscheme()))`. Otherwise `printer = print`. It frames output with `'='*80` and a centered header.

`IR.dump(self, file=None)` (numba/core/ir.py) follows the same pattern: it writes blocks to `file` (or a `StringIO`), and when `nofile` and `config.HIGHLIGHT_DUMPS` are both true, it highlights the text using `NumbaIRLexer` and `by_colorscheme()` from `numba.misc.dump_style` with `Terminal256Formatter`.

The `NUMBA_DUMP_HTML` config value (numba/core/config.py) is read via `_readenv("NUMBA_DUMP_HTML", fmt_html_path, None)`, where `fmt_html_path` returns `os.path.abspath(path)` or `None` — this is the environment-variable hook for the file-based HTML annotation path (`html_annotate`).

---

## Summary of the layering

| Layer | Dispatcher method | Backing object | Terminal output | Notebook output |
|---|---|---|---|---|
| Annotation | `inspect_types(pretty=True)` | `Annotate` | `__repr__` → `get_ansi_template` (ANSI via `htlines`) | `_repr_html_` → `get_html_template` (HTML via `hllines`) |
| CFG | `inspect_cfg` | `_CFG` | `__repr__` → DOT string | `display()` → `ll.view_dot_graph` (PDF/inline) |
| Disasm CFG | `inspect_disasm_cfg` | `DisasmCFG` | `__repr__` → radare2 `agf` (ASCII) | `_repr_svg_` → radare2 `agfd` + graphviz (SVG) |

The common design pattern is a **format-agnostic data producer** (`annotate_raw`, the DOT string, the radare2 command output) paired with **environment-detecting renderers** (dunder methods `__repr__`/`_repr_html_`/`_repr_svg_` and explicit `display()`), with optional third-party backends (Pygments, Jinja2, graphviz, r2pipe/radare2) each guarded by an explicit `ImportError`/`RuntimeError` with an installation hint.

_21 piece(s) of evidence · 11.0s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q6

### Question

What are the core components and their coordination mechanisms in Numba's dispatcher lifecycle management system?

### Reference answer

Numba's dispatcher lifecycle management is centered on a Python-level Dispatcher that owns compilation state and cooperates with a C-extension dispatcher for fast call-time dispatch. The Python dispatcher maintains an ordered mapping from argument-type signatures to compilation results (overloads) (numba/core/dispatcher.py: line 199-204), and it constructs the underlying C dispatcher with argument metadata and flags such as can_fallback (numba/core/dispatcher.py: line 190-224). On the C side, the dispatcher object stores lifecycle-related switches like can_compile and can_fallback (numba/dispatcher.c: line 101-118).Two contexts are core to coordination across the lifecycle: typingctx and targetctx. Dispatcher.__init__ binds both from the target descriptor and also inserts the dispatcher into the typing context as a global (numba/core/dispatcher.py: line 707-731). The typing side is used to form and work with signatures (e.g., exposing nopython_signatures from compiled results) (numba/core/dispatcher.py: line 277-280), while the target side is used to register and unregister compiled entry points (numba/core/dispatcher.py: line 811-814; line 261-264).Compile-on-demand is driven by converting runtime values to Numba types and then compiling for the resulting type signature. _compile_for_args() computes argtypes (using typeof_pyval) and then calls self.compile(tuple(argtypes)) (numba/core/dispatcher.py: line 360-368). Compilation is synchronized using the global compiler lock: compile() is decorated with @global_compiler_lock (numba/core/dispatcher.py: line 795-826), and the lock implementation is a re-entrant lock wrapper used to prevent multiple compiler executions (numba/core/compiler_lock.py: line 5-33; line 46-53). The dispatcher can also refuse new compilation at call time: disable_compile() toggles _can_compile (numba/core/dispatcher.py: line 281-287), and compile() raises if compilation is disabled (numba/core/dispatcher.py: line 795-799).Caching is integrated directly into the compilation lifecycle. compile() first checks for an existing specialization in overloads, then tries to load an overload from the cache, and on a cache hit it still registers the result so it becomes callable through the dispatcher (numba/core/dispatcher.py: line 801-816). On a miss, it compiles through self._compiler.compile(...), registers the result, and saves it back to the cache (numba/core/dispatcher.py: line 817-826). The "compiled result" (cres) is the value stored in overloads and it carries the callable entry_point and mode/library metadata that drive registration decisions (numba/core/dispatcher.py: line 811-815; line 288-293).Registration and dispatch-table coordination happen when a new compilation result is added. add_overload() inserts the cres.entry_point into the underlying dispatcher's dispatch table (_insert(...)) and records the compilation result in self.overloads keyed by the argument types (numba/core/dispatcher.py: line 288-293). Finally, cleanup is handled via weakref.finalize: _DispatcherBase registers a finalizer that iterates the compiled results and removes each entry point from the target context, while avoiding holding references to self and skipping work during interpreter shutdown (numba/core/dispatcher.py: line 226-229; line 244-266). The shutdown-detection helper is utils.shutting_down() and it is designed specifically for safe use in finalizers at interpreter exit (numba/core/utils.py: line 213-232).

### Our answer

# Numba's Dispatcher Lifecycle Management: Core Components and Coordination

## Overview

Numba's dispatcher lifecycle spans three layers: a Python-level dispatcher hierarchy (`numba/core/dispatcher.py`), a C extension object (`numba/_dispatcher.c`), and a C++ resolution engine (`numba/_dispatcherimpl.cpp`) backed by a `TypeManager` (`numba/core/typeconv/typeconv.cpp`). The design goal, per `docs/source/developer/dispatching.rst`, is to keep runtime dispatch overhead "under a microsecond" by pushing the performance-critical path into C/C++ and working on integer typecodes rather than Numba type objects.

## Core components

### 1. Python-level dispatcher hierarchy (`numba/core/dispatcher.py`)

- **`_DispatcherBase(_dispatcher.Dispatcher)`** — the common base. Its `__init__` (evidence 31) sets up `self._tm = default_type_manager`, an `overloads` `OrderedDict` mapping signatures to compile results, `self._compiling_counter = _CompilingCounter()`, and a `weakref.finalize(self, self._make_finalizer())`. It then calls `_dispatcher.Dispatcher.__init__(self, self._tm.get_pointer(), arg_count, self._fold_args, argnames, defargs, can_fallback, has_stararg, exact_match_required)` — i.e. it hands the C layer a pointer to the type manager and the argument metadata.
- **`Dispatcher(serialize.ReduceMixin, _MemoMixin, _DispatcherBase)`** — the user-facing `@jit` object. Its `__init__` (evidence 26) computes `arg_count` from the Python signature, derives `can_fallback = not targetoptions.get('nopython', False)`, and delegates to `_DispatcherBase.__init__`. It also builds a `_compiler` from `_impl_kinds` (`'direct'` → `_FunctionCompiler`, `'generated'` → `_GeneratedFunctionCompiler`) and registers itself as a global type via `self.typingctx.insert_global(self, self._type)`.
- **`LiftedCode` / `LiftedLoop`** — hidden dispatchers for lifted loops, with `_fold_args = False` and `can_cache = False` (evidence 29).
- **`ReduceMixin`** (`numba/core/serialize.py`, evidence 37) — provides `__reduce__` via `custom_reduce(self._reduce_class(), self._reduce_states())`, enabling pickling of dispatchers without serializing compiled code.

### 2. C extension object (`numba/_dispatcher.c`)

- **`DispatcherObject`** (evidence 16) — the `PyObject` wrapper. It holds `dispatcher_t *dispatcher` (a borrowed pointer to the C++ object), flags `can_compile`, `can_fallback`, `exact_match_required`, borrowed references `firstdef`, `fallbackdef`, `interpdef`, and argument metadata (`fold_args`, `has_stararg`, `argnames`, `defargs`).
- **`Dispatcher_init`** (evidence 14) — parses the Python arguments, converts the type-manager address via `PyLong_AsVoidPtr`, and calls `dispatcher_new(tmaddr, argct)` to construct the C++ side.
- **`Dispatcher_dealloc`** (evidence 15) — decrefs `argnames`/`defargs` and calls `dispatcher_del(self->dispatcher)` before freeing the object.

### 3. C++ resolution engine (`numba/_dispatcherimpl.cpp`)

- **`Dispatcher`** (evidence 7) — holds `const int argct`, a `TypeManager *tm`, a `Functions functions` array of callables, and a flattened `TypeTable overloads` of argument types with the invariant `sizeof(overloads) == argct * sizeof(functions)`.
- **`addDefinition`** (evidence 10) — appends `argct` types to `overloads` and the callable to `functions`.
- **`resolve`** (evidence 9) — the matching core. It returns `NULL` if `functions.size() == 0`; for `argct == 0` it trivially selects overload 0; otherwise it delegates to `tm->selectOverload(sig, &overloads[0], selected, argct, ovct, allow_unsafe, exact_match_required)`. It returns the callable only when `matches == 1`.
- **`clear`** (evidence 12) — empties both `functions` and `overloads`.
- **C entry points** declared in `numba/_dispatcher.h`: `dispatcher_new` (evidence 20), `dispatcher_add_defn` (evidence 21), `dispatcher_del` (evidence 19), plus `dispatcher_resolve` (evidence 11) and `dispatcher_clear` (evidence 12) in the `.cpp`. `dispatcher_resolve` casts the `int sig[]` to `Type*` and forwards to `Dispatcher::resolve`.

### 4. Type manager (`numba/core/typeconv/typeconv.cpp` / `typeconv.py`)

- **`TypeManager._selectOverload`** (evidence 32) — generates a rating per overload, skipping any overload where an argument yields `TCC_FALSE`, `TCC_CONVERT_UNSAFE` (when `!allow_unsafe`), or a non-exact match (when `exact_match_required`). It accumulates `promote`, `safe_convert`, and `unsafe_convert` counts, then finds the lowest rating and returns the match count (1 = unique best, >1 = ambiguous, 0 = none).
- **`TypeManager` (Python)** (evidence 34) — wraps the C++ pointer, exposes `select_overload`, `check_compatible`, `set_compatible`, `set_promote`, `set_safe_convert`, `set_unsafe_convert`, and `get_pointer`. It keeps `self._types` alive so type codes are not recycled.

## Coordination mechanisms

### Call-time dispatch (`Dispatcher_call`, evidence 17)

The runtime path in `Dispatcher_call` coordinates all layers:

1. **Argument folding** — if `self->fold_args`, `find_named_args` folds named/default arguments.
2. **Type inference** — for each argument, `typeof_typecode` produces an integer typecode into a stack-allocated `prealloc[24]` (heap-allocated if more than 24 args). On failure, if `can_fallback` the exception is cleared, otherwise it aborts.
3. **Match policy** — `self->exact_match_required |= self->can_compile`, and unsafe conversions are permitted only when `!self->can_compile`. It then calls `dispatcher_resolve(self->dispatcher, tys, &matches, !self->can_compile, self->exact_match_required)`.
4. **Outcome handling**:
   - `matches == 1` → `call_cfunc` invokes the resolved callable.
   - `matches == 0` and `can_compile` → `compile_and_invoke` compiles a new specialization.
   - `matches == 0` and `!can_compile` → first `search_new_conversions` (which may register new conversions and retry `dispatcher_resolve`); if still unmatched, use `fallbackdef` or raise via `explain_matching_error`.
   - `matches > 1` and `can_compile` → `compile_and_invoke`; otherwise `explain_ambiguous`.

### Compilation and registration

- **`compile_and_invoke`** (evidence 18) calls the Python `_compile_for_args` attribute, then either invokes the returned `PyCFunction` via `call_cfunc` or re-enters the interpreter with `PyObject_Call`. The comment notes this is done to preserve correct `globals()` behavior (issue #476).
- **`Dispatcher.compile`** (evidence 24) guards with `self._compiling_counter`, normalizes the signature, checks `self.overloads` for an existing entry, tries `self._cache.load_overload`, and otherwise runs `self._compiler.compile(args, return_type)`, then `add_overload(cres)` and `self._cache.save_overload(sig, cres)`.
- **`add_overload`** (evidence 28) extracts `cres.signature.args`, converts each to its `_code`, and calls `self._insert(sig, cres.entry_point, cres.objectmode, cres.interpmode)` — the bridge that pushes the new signature down into the C++ `Dispatcher` via `dispatcher_add_defn` — then records `self.overloads[args] = cres`.

### Type-code interning and the fallback path

`numba/core/types/abstract.py` maintains `_typecache` (evidence 35) and `_typecodes` so each Numba type gets a unique integer code "for fast matching in `_dispatcher.c`." When a typecode is unknown, `_typecode_fallback` (evidence 33) is invoked; its comment documents the exact three-step lifecycle: (1) request a new typecode and populate the cache, (2) matching in `_dispatcherimpl.cpp` fails because the typecode is new, (3) `compile_and_invoke` runs and `Dispatcher_Insert` registers the new signature. It also explains the deliberate reference leak (`retain_reference == 0`) needed to keep the type object alive so the cached typecode remains valid.

### Lifecycle control

- **`disable_compile`** (evidence 30) asserts `(not val) or len(self.signatures) > 0` and sets `self._can_compile = not val` — this is what flips the dispatcher into "no new specializations" mode, which in turn enables unsafe conversions in `Dispatcher_call`.
- **`recompile`** (evidence 27) snapshots `sigs = list(self.overloads)`, saves `old_can_compile`, runs `self._make_finalizer()()` to dispose old overloads, calls `_reset_overloads()` and `self._cache.flush()`, sets `_can_compile = True`, recompiles each signature, and restores the flag in a `finally`.
- **`Dispatcher_dealloc`** (evidence 15) → **`dispatcher_del`** (evidence 8) → `delete disp` closes the C++ object.

### CUDA variant

`numba/cuda/compiler.py`'s `Dispatcher` (evidence 1) mirrors the CPU design but keys `self.definitions` by `(compute_capability, argtypes)`. Its `compile` (evidence 2) checks `self.specialized` first, then the definitions dict, and only compiles if `self._can_compile`. `specialized` (evidence 3) is `len(self.sigs) == 1 and not self._can_compile`; `definition` (evidence 5) returns the single definition only when specialized; `specialize` (evidence 4) constructs a new `Dispatcher` with `[types.void(*argtypes)]`.

## Scope note

The evidence covers the CPU dispatcher chain end-to-end (Python → C → C++ → TypeManager) and the CUDA dispatcher's Python-level lifecycle. The bodies of `dispatcher_new`, `dispatcher_add_defn`, `dispatcher_count`, `Dispatcher.count`, `Dispatcher.Dispatcher`, `call_cfunc`, `Dispatcher_Insert`, and `_CompilingCounter` are not in this evidence, so their internal implementations cannot be described here. The `compiler_lock` module is referenced (evidence 36) and `Dispatcher.compile` is decorated with `@global_compiler_lock` (evidence 23), but the lock's internals are not shown.

_38 piece(s) of evidence · 15.3s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q7

### Question

Where are the CSS class identifiers for type annotation visualization (like 'object_tag', 'lifted_tag', 'annotation_table') defined and referenced throughout Numba's annotation rendering system?

### Reference answer

The CSS class identifiers used for Numba's type-annotation visualization (e.g., annotation_table, object_tag, lifted_tag) are defined in two template sources, and they are referenced through a simple data→template pipeline.First, pretty_annotate.get_html_template() embeds an HTML+CSS template directly in Python. Its <style> section defines the core classes (including .annotation_table, td.object_tag, td.lifted_tag, and span.object_tag/span.lifted_tag), and the template markup applies them via <table class="annotation_table ...">, <td class="{{ ...python_tags... }}">, and <span class="object_tag">...</span> (numba/core/annotations/pretty_annotate.py: line 66-207). This embedded template is used by the notebook-oriented renderer: Annotate._repr_html_() returns get_html_template().render(...) (numba/core/annotations/pretty_annotate.py: line 224-282).Second, a standalone template.html file contains nearly the same CSS class definitions and applies the same class attributes in the HTML structure (numba/core/annotations/template.html: line 7-133). This external template is used by TypeAnnotation.html_annotate(), which reads template.html, renders it with Jinja2, and writes the resulting HTML (numba/core/annotations/type_annotations.py: line 150-186).The key coordination point is where the class names are assigned to source lines. TypeAnnotation.annotate_raw() populates func_data['python_tags'][line_number] and sets it to 'lifted_tag' for lifted-loop lines or 'object_tag' when a line's IR annotation indicates pyobject (numba/core/annotations/type_annotations.py: line 246-268, line 210-234). The templates then reference python_tags to emit the final <td class="..."> values (numba/core/annotations/pretty_annotate.py: line 165-199; numba/core/annotations/template.html: line 99-133).

### Our answer

## CSS class identifiers in Numba's annotation rendering

The class identifiers are defined in two parallel HTML template sources and produced by the annotation data layer. The evidence covers the templates, the tag-producing code, and the tests that assert on the rendered markup.

### 1. Where the classes are defined (CSS rules)

There are two template definitions, and they are not identical.

**`numba/core/annotations/template.html`** (the standalone Jinja template) defines:

- `.annotation_table` — base table styling (`color`, `font-family: monospace`, `margin: 5px`, `width: 100%`).
- `.annotation_table td` — JupyterLab override (`text-align: left`, transparent background, `padding: 1px`).
- `.annotation_table code` — transparent background, `white-space: normal`.
- `tr:hover` — `background-color: rgba(92, 200, 249, 0.25)`.
- `td.object_tag summary, td.lifted_tag summary` — `font-weight: bold; display: list-item`.
- `span.lifted_tag` — `color: #00cc33`.
- `span.object_tag` — `color: #cc3300`.
- `td.lifted_tag` — `background-color: #cdf7d8`.
- `td.object_tag` — `background-color: #ffd3d3`.
- `code.ir_code` — `color: grey; font-style: italic`.
- `.metadata`, `.annotations`, `.hidden`, `.buttons` — layout/utility classes.

**`numba/core/annotations/pretty_annotate.py`, `get_html_template()`** embeds a near-duplicate stylesheet as a Python string. It defines the same selectors with two differences:

- It adds `.annotation_table tbody tr:nth-child(even) { background: white; }`.
- `td.object_tag` uses `background-color: #fef5c8` (a yellow) rather than the `#ffd3d3` (pink) in `template.html`.

So the `object_tag` background color is **not** consistent between the two template sources; `lifted_tag` (`#cdf7d8`) is the same in both.

### 2. Where the classes are referenced in markup

Both templates emit the same class names in the same structural positions:

- The outer table carries `class="annotation_table tex2jax_ignore"`; the nested IR table carries `class="annotation_table"`.
- Each Python source line's `<td>` gets `class="{{func_data[func_key]['python_tags'][num]}}"` — i.e. the class is data-driven, not hard-coded. The value comes from `python_tags`.
- Each IR line row is `<tr class="ir_code func{{loop1.index0}}_ir">` in `template.html`; in `get_html_template()` it is just `<tr class="ir_code">` (the per-function `funcN_ir` class is absent from the embedded template).
- The IR line's type is rendered as `<span class="object_tag">{{ir_line_type}}</span>` in both templates — this `object_tag` span is hard-coded in the markup, independent of `python_tags`.

### 3. Where the tag values are produced

`numba/core/annotations/type_annotations.py`, `annotate_raw()` is the source of the `python_tags` values that become the `<td>` classes:

- `func_data['python_tags'][num] = 'lifted_tag'` is set when `num in lifted_lines`.
- `func_data['python_tags'][num] = 'object_tag'` is set when the IR line ends with `pyobject`.
- In the lifted-loop branch, when a line ends with `pyobject`, it sets `func_data['python_tags'][num] = 'object_tag'` and also forces `func_data['python_tags'][self.lifted_from[0]] = 'object_tag'` — the comment states lifted-loop start lines should only be marked as lifted-loop lines if the lifted loop compiled in nopython mode.
- `python_tags` is initialized to `''` for every line, so lines with neither condition get an empty class attribute.

The `ir_line_type` fed into the `object_tag` span is likewise computed here: `line_type = 'pyobject'` when the stripped IR line ends with `pyobject`, otherwise `''`.

### 4. Where the classes are asserted in tests

`numba/tests/test_annotations.py`:

- `TestAnnotation.test_html_output_with_lifted_loop` compiles a function with a lifted loop and matches the rendered output against a regex requiring `<td class="lifted_tag">` followed by `<details><summary><code>` and the tagged `for i in range(x):` line. It asserts exactly one match for the int64 signature and two matches after also compiling float64.
- `TestAnnotation.test_exercise_code_path` and `test_exercise_code_path_with_lifted_loop` call `ta.html_annotate(buf)` and assert on substrings (`"foo"`, `"bar"`, `"LiftedLoop"`) rather than on class names.

### Scope note

The evidence shows the class identifiers defined in `template.html` and in `get_html_template()`, referenced in their markup, produced as `python_tags` values in `annotate_raw()`, and asserted for `lifted_tag` in `test_html_output_with_lifted_loop`. The bodies of `html_annotate`, `annotate`, and `get_ansi_template` were reached but not read, so this answer does not describe how the template is selected or how the ANSI path handles these classes. The `funcN_ir` class appears only in `template.html` among the bodies shown; whether it is styled or consumed elsewhere is not established by this evidence.

_5 piece(s) of evidence · 11.0s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q8

### Question

Why does Numba's compilation pipeline separate typed and untyped compiler passes into distinct phases rather than interleaving type inference with other optimizations?

### Reference answer

Numba separates untyped and typed passes because the pipeline is explicitly assembled as sequential phases, and many later transformations require stable type information. The default nopython pipeline is composed by extending a PassManager with an untyped pipeline, then a typed pipeline, and finally a lowering pipeline (numba/core/compiler.py: line 465-481). The untyped pipeline is described as "pre typing" and performs structural IR work such as IR processing, with-lifting, semantic rewrites, inlining, and (optionally) SSA reconstruction before any type inference is run (numba/core/compiler.py: line 520-555). A concrete example of why this phase is kept untyped is noted directly in an untyped pass: it can simplify the CFG, but it cannot do certain cleanups because "typing information is not available" (numba/core/untyped_passes.py: line 268-277).The typed phase begins with type inference and writes the resulting typemap and calltypes into compiler state (numba/core/typed_passes.py: line 85-103). Subsequent typed passes are explicitly "after type inference" and require this data to exist; for example, NopythonRewrites asserts that state.typemap and state.calltypes are present before applying post-inference rewrites (numba/core/typed_passes.py: line 205-228). This is why interleaving type inference with earlier, IR-mutating untyped transformations would be costly and fragile: those transformations change the IR shape, while the later optimizations assume a settled IR plus settled type information.This separation also aligns with how the compiler selects pipelines (e.g., trying nopython first and optionally falling back to objectmode as a separate pipeline) (numba/core/compiler.py: line 437-450).

### Our answer

## Why Numba separates typed and untyped passes into distinct phases

Numba's nopython pipeline is explicitly composed of three sequential sub-pipelines, not an interleaved pass list. `define_nopython_pipeline` in `numba/core/compiler.py` builds it by concatenating:

```python
untyped_passes = dpb.define_untyped_pipeline(state)
pm.passes.extend(untyped_passes.passes)

typed_passes = dpb.define_typed_pipeline(state)
pm.passes.extend(typed_passes.passes)

lowering_passes = dpb.define_nopython_lowering_pipeline(state)
pm.passes.extend(lowering_passes.passes)
```

The typed phase is defined separately in `define_typed_pipeline` (`numba/core/compiler.py`), and it opens with type inference itself:

```python
pm.add_pass(NopythonTypeInference, "nopython frontend")
pm.add_pass(AnnotateTypes, "annotate types")
pm.add_pass(PreLowerStripPhis, "remove phis nodes")
pm.add_pass(InlineOverloads, "inline overloaded functions")
...
pm.add_pass(NopythonRewrites, "nopython rewrites")
```

The evidence supports several concrete reasons for this ordering.

### 1. Type inference is a whole-function fixpoint, not a local rewrite

The architecture document (`docs/source/developer/architecture.rst`, Stage 5) describes type inference as assigning "a type to every intermediate variable in the Numba IR," and states that "If type inference fails to find a consistent type assignment for all the intermediate variables, it will label every variable as type `pyobject` and fall back to object mode." This is a global consistency requirement: the pass either types the whole function or degrades the whole function to object mode. Interleaving it with transformations that mutate the IR would mean re-running (or invalidating) that global fixpoint after every rewrite.

### 2. The untyped rewrites are explicitly positioned *before* inference

The architecture doc labels Stage 4 "Rewrite untyped IR" and says: "Before running type inference, it may be desired to run certain transformations on the Numba IR." The example given is detecting `raise` statements with implicitly constant arguments. So the split is deliberate: transformations that do not need types run first, and the typed phase begins only once the IR is in its final pre-typing shape.

### 3. The typed rewrites are explicitly positioned *after* inference, and need types

Stage 6a ("Rewrite typed IR") states its purpose directly: "This pass's purpose is to perform any high-level optimizations that still require, or could at least benefit from, Numba IR type information." The array-expression example (loop fusion and shortcut deforestation) is given as a case where "Recognizing and rewriting these loops once they are lowered into LLVM is hard, if not impossible" — i.e. the optimization must happen at the IR level, but only once types are known. This is the mirror-image justification: some passes cannot run before typing, so they are placed after it.

### 4. Lowering consumes the type information as a precondition

The architecture doc's frontend/backend split states that "The frontend must succeed in typing all variables unambiguously in order for the backend to generate code in nopython mode, because the backend uses type information to match appropriate code generators with the values they operate on." Stage 7a says lowering proceeds "If type inference succeeds in finding a Numba type for every intermediate variable." The typed phase therefore sits between the untyped phase and lowering because lowering's dispatch depends on the completed type assignment.

### 5. The extension API mirrors the same phase boundary

`docs/source/extending/low-level.rst` documents the extension points as belonging to distinct phases: "The typing phase deduces the types of variables in a compiled function by looking at the operations performed" and "The lowering phase converts high-level Python operations into low-level LLVM code. This phase exploits the typing information derived by the typing phase." The `@lower_builtin` decorator is called with `(context, builder, sig, args)` where `sig` is "the concrete signature the callable is being invoked with" — i.e. lowering implementations are written against already-resolved types. The note in that file reinforces the point: "Numba always reasons on Numba types, but the values being passed around during lowering are LLVM values: they don't hold the required type information, which is why Numba types are passed explicitly too."

### What the evidence does not establish

The evidence shows the phase ordering and the stated rationale for individual passes (untyped rewrites before inference; typed rewrites after inference because they need types; lowering after inference because it dispatches on types). It does not contain a design document arguing against interleaving in the abstract, nor does it show a case where a pass was moved between phases. The bodies of `NopythonTypeInference`, `NopythonRewrites`, `InlineOverloads`, and the other pass classes in `numba/core/typed_passes.py` are not in the evidence, so the internal mechanics of how inference reaches its fixpoint, and how the typed rewrites consume type information, are not shown here.

_5 piece(s) of evidence · 12.0s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q9

### Question

Where does data flow through Numba's parallel execution pipeline from initial NumPy operations to final parallel LLVM code generation?

### Reference answer

Data flows through Numba's parallel execution pipeline as the program's computation is progressively re-expressed: high-level NumPy-style array operations in Numba IR are transformed into Parfor (parallel loop) IR, and then lowered into parallel-capable low-level IR that the normal backend turns into LLVM IR and machine code. The nopython pipeline is explicitly composed as untyped → typed → lowering (numba/core/compiler.py: line 465-481), so the parallel path is coordinated across these phases rather than being a single monolithic step.In the typed phase, type inference runs and populates the compiler state with typemap and calltypes, which are required inputs for subsequent transformations (numba/core/typed_passes.py: line 85-103). This does not by itself perform the full "parallel array analysis", but it provides the essential type and call-signature foundation that the parallel conversion relies on. The parfors subsystem is designed to "transform data-parallel operations such as Numpy calls into 'Parfor' nodes" and also implements optimizations such as loop fusion (numba/parfors/parfor.py: line 6-10). When auto_parallel is enabled, the typed pipeline runs PreParforPass and then ParforPass, and ParforPass is explicitly documented as converting "data-parallel computations into Parfor nodes" (numba/core/compiler.py: line 497-515; numba/core/typed_passes.py: line 231-318). After this step, the function IR contains Parfor statements representing the parallel regions.In lowering, the backend stage runs native lowering to generate LLVM IR from Numba IR (numba/core/typed_passes.py: line 423-443). Parfor-specific lowering is plugged into the general lowering mechanism: Parfor is registered in the lowering extension table so that Parfor nodes are handled by _lower_parfor_parallel (numba/parfors/parfor_lowering.py: line 482-484), and the Lowerer dispatches such special nodes via lower_extensions during instruction lowering (numba/core/lowering.py: line 270-271, line 440-445). _lower_parfor_parallel describes how it lowers a Parfor into parallel execution structure (scheduling, gufunc body compilation, reduction handling) that can then be emitted through the normal LLVM/codegen path (numba/parfors/parfor_lowering.py: line 28-40).Finally, in terms of "data flow" in the literal sense, the runtime array buffers remain the same underlying inputs; what flows through the pipeline is the compiler's representation and scheduling strategy for operating on that data (NumPy-style ops → Parfor IR → lowered parallel structure → LLVM/codegen).

### Our answer

# Data flow through Numba's parallel execution pipeline

The pipeline runs from typed Numba IR through a parfor-conversion pass, then through lowering that splits each parfor into a separately compiled GUFunc kernel, and finally through a parallel wrapper that dispatches that kernel across threads.

## 1. Entry point: the `ParforPass` typed pass

`ParforPass` in `numba/core/typed_passes.py` is the pass that "Convert[s] data-parallel computations into Parfor nodes". Its `run_pass` asserts `state.func_ir` exists, then constructs `_parfor_ParforPass(state.func_ir, state.type_annotation.typemap, state.type_annotation.calltypes, state.return_type, state.typingctx, state.flags.auto_parallel, state.flags, state.parfor_diagnostics)` and calls `parfor_pass.run()`. After the run it calls `remove_dels(state.func_ir.blocks)`, scans the blocks for any `Parfor` instance, and if none is found emits a `NumbaPerformanceWarning` (unless `config.DISABLE_PERFORMANCE_WARNINGS` or the IR filename is `'<string>'`). It appends `_reload_parfors` to `state.reload_init` to initialize the parallel backend, and returns `True`.

## 2. IR transformation: `ParforPass.run` in `numba/parfors/parfor.py`

The `run` method is where NumPy operations become parfors. It calls `self._pre_run()`, then runs the conversion sub-passes in order, each gated by an option:

- `StencilPass(...).run()` if `self.options.stencil`
- `ConvertSetItemPass(self).run(self.func_ir.blocks)` if `self.options.setitem`
- `ConvertNumpyPass(self).run(self.func_ir.blocks)` if `self.options.numpy`
- `ConvertReducePass(self).run(self.func_ir.blocks)` if `self.options.reduction`
- `ConvertLoopPass(self).run(self.func_ir.blocks)` if `self.options.prange`
- `ConvertInplaceBinop(self).run(self.func_ir.blocks)` if `self.options.inplace_binop`

This matches the architecture document's Stage 6b sub-pass list: "Numpy to parfor" converts `ones`, `zeros`, `dot`, random functions, arrayexprs, and reductions into parfors; "`prange()` to parfor" converts prange loops; "Setitem to parfor" handles `A[P] = B[Q]`.

After conversion, `run` calls `self.diagnostics.setup(...)`, then `simplify_parfor_body_CFG`, then two rounds of `simplify` (the comment notes two rounds are needed "to enable fusion of long sequences of parfors like test_fuse_argmin"). If `self.options.fusion`, it rebuilds definitions, reruns `self.array_analysis.run(...)`, calls `maximize_fusion(..., up_direction=False)` (push non-parfors down), `self.fuse_parfors(...)`, then `maximize_fusion(...)` (push non-parfors up) and `fuse_parfors` again. Then `simplify` again, then `push_call_vars(self.func_ir.blocks, {}, {}, self.typemap)` — the comment explains this pushes function call variables inside parfors "so gufunc function wouldn't need function variables as argument" — then `simplify` again.

Finally, `run` branches on `sequential_parfor_lowering`:
- If true: `lower_parfor_sequential(self.typingctx, self.func_ir, self.typemap, self.calltypes)`.
- Otherwise: `get_parfor_params(self.func_ir.blocks, self.options.fusion, self.nested_fusion_info)` collects parfor ids and parfors; each parfor's reductions are validated via `get_parfor_reductions(self.func_ir, p, p.params, self.calltypes)` and parameters via `p.validate_params(self.typemap)`. The comment states "add parfor params to parfors here since lowering is destructive changing the IR after this is not allowed".

The sequential path is implemented by `_lower_parfor_sequential_block`, which walks a block's body, finds parfors via `_find_first_parfor`, splits the block, and for each loop nest dimension calls `mk_range_block(typemap, loopnest.start, loopnest.stop, loopnest.step, calltypes, scope, loc)` and `mk_loop_header(...)` to rebuild ordinary range/header blocks — i.e. it converts the parfor back into a serial loop.

## 3. Lowering a parfor: `_lower_parfor_parallel`

`_lower_parfor_parallel(lowerer, parfor)` in `numba/parfors/parfor_lowering.py` is the LLVM-code-generation entry for a parfor. Its docstring states the three-step approach: (1) lower the parfor's init block normally in the current function, (2) transform the parfor body into a gufunc function, (3) insert code into the main function that calls `do_scheduling`, allocates reduction arrays, calls the gufunc, and invokes the reduction function across the reduction arrays.

Concretely:

- It calls `ensure_parallel_support()`, copies `lowerer.fndesc.typemap` (because race variables get their type updated to array), and iterates `parfor.init_block.body` calling `lowerer.lower_inst(instr)` for each instruction.
- For each `racevar` in `parfor.races` not already in `varmap`, it allocates a variable via `lowerer._alloca_var(rv.name, rvtyp)`.
- It calls `find_potential_aliases_parfor(parfor, parfor.params, typemap, lowerer.func_ir, alias_map, arg_aliases)`.
- It computes `parfor_output_arrays = get_parfor_outputs(parfor, parfor.params)` and `parfor_redvars, parfor_reddict = get_parfor_reductions(lowerer.func_ir, parfor, parfor.params, lowerer.fndesc.calltypes)`. The comment notes these must run before gufunc creation "since Jumps are modified so CFG of loop_body dict will become invalid".
- If there are reduction variables (`nredvars > 0`), it allocates per-thread reduction arrays: `thread_count = get_thread_count()` (imported from `numba.np.ufunc.parallel`), and for each reduction variable builds a `np.empty` call sized `[num_threads] + redvar shape` via `ParforLoweringBuilder`, then initializes each thread's slot with `pfbdr.setitem(obj=redarr_var, index=index_var, val=redtoset)`.
- It sets `flags.set('error_model', 'numpy')`, asserts all loop-nest index variables share `index_var_typ`, sets `numba.parfors.parfor.sequential_parfor_lowering = True`, and calls `_create_gufunc_for_parfor_body(lowerer, parfor, typemap, typingctx, targetctx, flags, {}, bool(alias_map), index_var_typ, parfor.races)` inside a `try/finally` that resets the flag. This returns `(func, func_args, func_sig, redargstartdim, func_arg_types, exp_name_to_tuple_var)`.
- It prepends `'sched'` to `func_args`, computes `num_inputs = len(func_args) - len(parfor_output_arrays) - num_reductions`, and builds `gu_signature = _create_shape_signature(parfor.get_shape_classes, num_inputs, num_reductions, func_args, redargstartdim, func_sig, parfor.races, typemap)`.
- It computes `loop_ranges = [(l.start, l.stop, l.step) for l in parfor.loop_nests]` and calls `call_parallel_gufunc(lowerer, func, gu_signature, func_sig, func_args, func_arg_types, loop_ranges, parfor_redvars, parfor_reddict, redarrs, parfor.init_block, index_var_typ, parfor.races, exp_name_to_tuple_var)`.
- If `nredvars > 0`, it performs the final reduction across the per-thread reduction array: for each reduction variable and each thread index it reads `redarr[j]` via `pfbdr.getitem`, assigns it to `name + "#init"`, then lowers the reduction statements from `parfor_reddict[name][1]`, rewriting `isub`→`iadd` and `itruediv`/`ifloordiv`→`imul` and updating the calltype signature so the RHS type matches the reduction type. It stops processing when it reaches an assignment whose unversioned target name matches the reduction variable's unversioned name. Finally it lowers `ir.Del` for each reduction array.
- It restores `lowerer.fndesc.typemap = orig_typemap`.

## 4. Building the GUFunc: `_create_gufunc_for_parfor_body`

This function "Takes a parfor and creates a gufunc function for its body." Its docstring describes two parts: (1) code to iterate across the iteration space as defined by the schedule, and (2) the parfor body for a single point. Part 1 is created as Python text with a sentinel assignment; the text is `exec`'ed, its IR retrieved with `run_frontend`, and the sentinel is replaced with the parfor body's IR.

Key steps:

- `loop_body = copy.copy(parfor.loop_body)`; `remove_dels(loop_body)`.
- It computes `parfor_outputs = get_parfor_outputs(parfor, parfor_params)`, `parfor_redvars, parfor_reddict = get_parfor_reductions(...)`, and `parfor_inputs = sorted(list(set(parfor_params) - set(parfor_outputs) - set(parfor_redvars)))`.
- Tuples in the inputs are expanded into individual parameters (`expanded_tuple_var_N`), with `expanded_name_to_tuple_var` recording `(original_tuple_var, index)` and `tuple_var_to_expanded_names` recording the reverse.
- Races (minus reduction vars) trigger a `NumbaParallelSafetyWarning` and `replace_var_with_array(races, loop_body, typemap, lowerer.fndesc.calltypes)`.
- Reduction variables are renamed to `var + "_arr"` with type `redtyp_to_redarraytype(typemap[var])`.
- Parameters are reordered as `parfor_inputs + parfor_outputs + parfor_redarrs`; names are legalized via `legalize_names_with_typemap`; loop indices are legalized via `ind_dict`.
- It generates the gufunc text: `def __numba_parfor_gufunc_<hash>(sched, <params>):`, reconstructs tuples, initializes reduction variables (`param_dict[var] = param_dict[arr][0]` for scalars, `np.copy` for arrays), then for each parfor dimension emits `for <index> in range(sched[dim], sched[dim + parfor_dim] + np.uint8(1)):`, then the sentinel assignment `sentinel_name = 0`, then copies accumulated reduction values back into the reduction arrays, then `return None`.
- `exec(gufunc_txt, globls, locls)` forces the function into existence; `gufunc_ir = compiler.run_frontend(gufunc_func)` gets its IR.
- Variables are renamed afresh, `gufunc_param_types = [types.npytypes.Array(index_var_typ, 1, "C")] + param_types`, labels are offset, and the loop body is hoisted (`hoist(parfor_params, loop_body, typemap, wrapped_blocks)`), with hoist info stored in `lowerer.metadata['parfor_diagnostics']`.
- It scans `gufunc_ir.blocks` for the sentinel assignment, splits that block, inserts the parfor loop-body blocks, and jumps from the last body block to the post-sentinel block.
- Finally it calls `compiler.compile_ir(typingctx, targetctx, gufunc_ir, gufunc_param_types, types.none, flags, locals)` to compile the merged IR into a kernel, and returns `kernel_func, parfor_args, kernel_sig, redargstartdim, func_arg_types, expanded_name_to_tuple_var`.

## 5. Emitting the call: `call_parallel_gufunc`

`call_parallel_gufunc` "Adds the call to the gufunc function from the main function." It:

- Imports `build_gufunc_wrapper`, `get_thread_count`, `_launch_threads` from `numba.np.ufunc.parallel`.
- Normalizes `outer_sig`, gets `llvm_func = cres.library.get_function(cres.fndesc.llvm_func_name)`, unpacks `sin, sout = gu_signature`, calls `_launch_threads()` (needed "for build_gufunc_wrapper to find external symbols"), then `info = build_gufunc_wrapper(llvm_func, cres, sin, sout, cache=False, is_parfors=True)` and `cres.library._ensure_finalized()`.
- Loads each loop range's start/stop/step as LLVM values (asserting `step == 1`).
- Pops `sched` out of `expr_args` and `sin`, chooses signed/unsigned schedule types based on `index_var_typ.signed`.
- Allocates `dim_starts`/`dim_stops`, stores each dimension's start and `stop - 1` ("do-scheduling takes inclusive ranges"), allocates `sched` of size `get_thread_count() * num_dim * 2`, and calls `do_scheduling_signed` or `do_scheduling_unsigned` with `(num_dim, dim_starts, dim_stops, num_threads, sched, debug_flag)`.
- Calls `get_num_threads` and guards against `num_threads <= 0` with a `RuntimeError`.
- Loads reduction arrays via `lowerer.loadvar(redarrdict[x].name)`.
- Builds the argument pointer array: `sched` first, then inputs/outputs (bitcasting array data pointers, or allocating a slot for scalars), then reduction arrays (whose strides and shapes are unpacked, skipping the first per-thread dimension). Race variables get a dedicated alloca and are recorded in `rv_to_arg_dict`.
- Builds `shapes` (outer loop size = `num_threads`, then each dimension symbol) and `steps` (sched step = `2 * num_dim * sizeof_intp`, reduction steps = `abi_sizeof` of the reduction dtype multiplied by the reduced shape, others 0, then array strides).
- Gets or inserts the wrapper function `fn` by `wrapper_name`, adds `info.library` to `context.active_code_library`, and emits `builder.call(fn, [args, shapes, steps, data])`.
- After the call, for each race variable it stores the alloca's value back into the original variable via `lowerer.getvar(k)`.
- Adds `cres.library` to the active code library.

## 6. The parallel wrapper: `build_gufunc_wrapper` and `build_gufunc_kernel`

`build_ufunc_wrapper` in `numba/np/ufunc/parallel.py` delegates to `ufuncbuilder.build_ufunc_wrapper(...)` and then calls `build_gufunc_kernel(library, ctx, innerfunc, signature, len(signature.args))`.

`build_gufunc_kernel` "Wrap[s] the original CPU ufunc/gufunc with a parallel dispatcher." Its docstring gives the kernel signature `void kernel(char **args, npy_intp *dimensions, npy_intp* steps, void* data)` and explains that "The parallel backend then stages multiple calls to this kernel concurrently across a number of threads... for each item of work, the backend duplicates `dimensions` and adjusts the first entry to reflect the size of the item of work, it also forms up an array of pointers into the args for offsets to read/write from/to". It notes "The execution backend is passed the requested thread count, but it can choose to ignore it (TBB)!"

The implementation creates a new library `parallelgufuncwrapper` and IR module `parallel.gufunc.wrapper`, declares the kernel function, ensures the GIL (`pyapi.gil_ensure()`, `pyapi.save_thread()`), computes `array_count = len(sig.args) + 1`, gets or inserts `numba_parallel_for` with signature `void(byte_ptr_t × 5, intp_t × 3)`, links the inner function's library, calls `get_num_threads`, and emits `builder.call(parallel_for, [fnptr] + innerargs + [inner_ndim, array_count] + [num_threads])`. It then restores the thread state and releases the GIL, and returns `_wrapper_info(library=wrapperlib, name=lfunc.name, env=info.env)`.

## 7. Threading backend

The threading implementation notes state that "the function in the threading library that performs the parallel execution is the `parallel_for` function. The job of this function is to both orchestrate and execute the parallel tasks." The relevant source files are `numba/np/ufunc/tbbpool.cpp`, `numba/np/ufunc/omppool.cpp`, and `numba/np/ufunc/workqueue.c` (TBB, OpenMP, workqueue threadpools), each providing `set_num_threads()`, `get_num_threads()`, and `get_thread_id()`. `numba/np/ufunc/parallel.py` contains the Python/JIT wrappers for those functions and the code that loads the libraries and launches the threadpool; `numba/parfors/parfor_lowering.py` "contains the main logic for generating code for the parallel backend."

The `_launch_threads` symbol in `numba/np/ufunc/parallel.py` registers the backend symbols, including `ll.add_symbol('numba_parallel_for', lib.parallel_for)` and `ll.add_symbol('do_scheduling_signed', lib.do_scheduling_signed)`.

## 8. End-to-end summary

The data flow is:

1. **Typed IR** → `ParforPass.run_pass` (`numba/core/typed_passes.py`) constructs `_parfor_ParforPass` and calls `run()`.
2. **Parfor conversion** → `ParforPass.run` (`numba/parfors/parfor.py`) runs the Convert* sub-passes (setitem, numpy, reduction, prange, inplace_binop, stencil), then simplification, fusion (`maximize_fusion` + `fuse_parfors`), and `push_call_vars`; then either `lower_parfor_sequential` or `get_parfor_params` + validation.
3. **Lowering** → `_lower_parfor_parallel` (`numba/parfors/parfor_lowering.py`) lowers the init block, allocates per-thread reduction arrays, calls `_create_gufunc_for_parfor_body` to compile the body as a GUFunc kernel, then calls `call_parallel_gufunc` to emit the call site, and finally performs the post-GUFunc reduction across the per-thread arrays.
4. **GUFunc construction** → `_create_gufunc_for_parfor_body` generates Python text with a sentinel, `exec`s it, runs `run_frontend`, splices in the parfor body, and compiles via `compiler.compile_ir`.
5. **Call emission** → `call_parallel_gufunc` builds the wrapper via `build_gufunc_wrapper`, calls `do_scheduling_signed`/`do_scheduling_unsigned` to partition the iteration space, packs args/shapes/steps, and calls the wrapper.
6. **Parallel dispatch** → `build_gufunc_kernel` (`numba/np/ufunc/parallel.py`) wraps the kernel with a `numba_parallel_for` call that stages per-thread work; the actual concurrency is provided by the TBB/OpenMP/workqueue threading layer.

The architecture document's Stage 7a describes the same flow at a higher level: "First, instructions in the parfor's init block are lowered into the existing function using the normal lowering code. Second, the loop body of the parfor is turned into a separate GUFunc. Third, code is emitted for the current function to call the parallel GUFunc." It also describes the schedule parameter ("a static schedule mapping portions of the parfor iteration space to Numba threads") and the reduction strategy ("for each reduction variable computed by a parfor, the parallel GUFunc and the code that calls it are modified to make the scalar reduction variable into an array of reduction variables whose length is equal to the number of Numba threads").

## Scope caveats

- The evidence covers the parfor path (`parallel=True`). The `build_ufunc_wrapper` path in `numba/np/ufunc/parallel.py` is shown only as a thin delegator to `ufuncbuilder.build_ufunc_wrapper`; the body of `ufuncbuilder.build_ufunc_wrapper` itself is not in the evidence.
- The bodies of the threading-layer C/C++ files (`tbbpool.cpp`, `omppool.cpp`, `workqueue.c`) are not in the evidence; only the threading-implementation document's description of them is.
- The bodies of `do_scheduling_signed`/`do_scheduling_unsigned` and `numba_parallel_for` are not in the evidence; only their call sites and the document's description of their behavior are.
- The bodies of the Convert* sub-passes (`ConvertSetItemPass`, `ConvertNumpyPass`, `ConvertReducePass`, `ConvertLoopPass`, `ConvertInplaceBinop`) are not in the evidence; only their invocation from `ParforPass.run` is.
- The bodies of `maximize_fusion`, `fuse_parfors`, `get_parfor_params`, `get_parfor_reductions`, `_create_shape_signature`, `hoist`, `wrap_loop_body`, and `replace_var_with_array` are not in the evidence; only their call sites are.

_15 piece(s) of evidence · 13.2s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q10

### Question

How does Numba's autogenerated documentation system integrate Sphinx extensions with the inspector module to create cross-referenced API documentation?

### Reference answer

Numba's autogenerated documentation integrates Sphinx extensions with the inspector module by generating ReStructuredText (RST) source files during the Sphinx build, and then letting Sphinx index those directives and resolve cross-references (including external ones via intersphinx).The Sphinx configuration enables the relevant extensions (sphinx.ext.autodoc, sphinx.ext.intersphinx, and numpydoc) (docs/source/conf.py: line 38-45), and configures external cross-references through intersphinx_mapping (docs/source/conf.py: line 293-299). In the same config file, _autogenerate() runs and calls numba.misc.help.inspector.write_listings(..., output_format='rst') for several packages, producing autogen_*_listing.rst files under docs/source/developer/ (docs/source/conf.py: line 309-328). Those generated listing pages are then included into the documentation via a toctree (docs/source/developer/listings.rst: line 11-19).On the inspector side, write_listings() selects the RST output path and uses ReSTFormatter (numba/misc/help/inspector.py: line 276-279; line 373-401). ReSTFormatter emits standard RST function directives such as .. function:: module.item, which Sphinx can index as documentation targets (numba/misc/help/inspector.py: line 297). It also adds source traceability by embedding GitHub source links generated from a commit-based URL template (numba/misc/help/inspector.py: line 30-31; line 310-320).Separately, the docs also include a small custom Sphinx extension ghfiles (enabled from conf.py) which registers a :ghfile: role for linking to repository paths (docs/source/conf.py: line 47-50; docs/source/ext/ghfiles.py: line 70-75); this role is available to the documentation, but the inspector-generated RST listings themselves use normal RST hyperlinks rather than :ghfile:.

### Our answer

## How the pieces fit together

Numba's autogenerated API documentation is produced by a chain that runs at Sphinx configuration time: `docs/source/conf.py` loads the Sphinx extensions, then calls `_autogenerate()`, which drives `numba.misc.help.inspector.write_listings()` to emit reStructuredText files that Sphinx then parses and cross-references.

### 1. Sphinx extension configuration (`docs/source/conf.py`)

The `extensions` list (evidence 3) registers:

```python
extensions = [
    'sphinx.ext.intersphinx',
    'sphinx.ext.todo',
    #'sphinx.ext.mathjax',
    'sphinx.ext.autodoc',
    #'sphinx.ext.graphviz',
    'numpydoc',
]
```

Two of these matter for cross-referencing:

- `sphinx.ext.intersphinx` — resolves references to external inventories (the `intersphinx_mapping` variable at line 293 of `conf.py` is present but its body is not in the evidence, so the specific target inventories cannot be stated).
- `sphinx.ext.autodoc` — the standard Sphinx machinery for pulling docstrings from Python objects.

`numpydoc` is configured via `numpydoc_show_class_members` (line 304; body not in evidence). `sphinx.ext.todo` is paired with `todo_include_todos` (line 51; body not in evidence).

Immediately after the list, `conf.py` appends a local extension:

```python
sys.path.append(os.path.abspath(os.path.join(".", "_ext")))
extensions.append('ghfiles')
```

So the effective extension set is the five listed modules plus the in-tree `ghfiles` extension from `docs/source/_ext`. The body of `ghfiles` is not in the evidence, so its behavior cannot be described.

### 2. The autogeneration hook (`_autogenerate`, `conf.py` line 309)

Near the end of `conf.py`, `_autogenerate()` is defined and invoked at module scope (evidence 2):

```python
def _autogenerate():
    from numba.scripts.generate_lower_listing import gen_lower_listing
    from numba.misc.help.inspector import write_listings

    basedir = os.path.dirname(__file__)
    gen_lower_listing(os.path.join(basedir,
                                   'developer/autogen_lower_listing.rst'))

    # Run inspector on supported packages
    for package in ['builtins', 'math', 'cmath', 'numpy']:
        write_listings(
            package_name=package,
            filename=os.path.join(
                basedir, 'developer', 'autogen_{}_listing'.format(package),
            ),
            output_format='rst',
        )
```

Two generators run here:

- `gen_lower_listing` from `numba.scripts.generate_lower_listing` writes `developer/autogen_lower_listing.rst` (the "old style" listing).
- `write_listings` from `numba.misc.help.inspector` is called once per package in `['builtins', 'math', 'cmath', 'numpy']`, writing `developer/autogen_<package>_listing` with `output_format='rst'`.

Because this executes during `conf.py` evaluation, the `.rst` files exist on disk before Sphinx reads the source tree, so they are picked up as ordinary documents in the same build.

### 3. The inspector's reST emitter (`ReSTFormatter`)

`numba/misc/help/inspector.py` defines `ReSTFormatter(Formatter)` (evidence 4), documented as a "Formatter that output ReSTructured text format for Sphinx docs." Its methods emit Sphinx-native markup:

- `title(text)` — prints the text underlined with `=` and a blank line.
- `begin_module_section(modname)` / `end_module_section()` — prints the module name underlined with `-`, i.e. a section heading.
- `escape(text)` — returns `text` unchanged (no escaping is applied in the reST path).
- `write_unsupported_item(modname, itemname)` — `pass`, so unsupported items are omitted from the reST output.
- `write_statistic(stat)` — prints `"This module is not supported."` when `stat.supported == 0`, otherwise a `"Not showing {} unsupported functions."` message plus `stat.describe()`.

The cross-reference-relevant method is `write_supported_item` (evidence 5):

```python
def write_supported_item(self, modname, itemname, typename, explained,
                         sources, alias):
    self.print('.. function:: {}.{}'.format(modname, itemname))
    self.print()

    if alias:
        self.print("   Alias to: ``{}``".format(alias))
    self.print()

    for tcls, source in sources.items():
        if source:
            impl = source['name']
            sig = source['sig']
            filename = source['filename']
            lines = source['lines']
            source_link = github_url.format(
                commit=commit,
                path=filename,
                firstline=lines[0],
                lastline=lines[1],
            )
            self.print(
                "   - defined by ``{}{}`` at `{}:{}-{} <{}>`_".format(
                    impl, sig, filename, lines[0], lines[1], source_link,
                ),
            )
        else:
            self.print("   - defined by ``{}``".format(str(tcls)))
    self.print()
```

This is where the Sphinx integration happens:

- `.. function:: <modname>.<itemname>` is a Python-domain directive. Sphinx indexes it as a `py:function` target, which is what makes the generated listing a cross-reference target for `:func:` roles elsewhere in the docs.
- The body lines are indented three spaces, so they become the directive's content.
- `Alias to: ``...``` uses reST literal markup.
- Each source entry emits an anonymous-style external hyperlink, `` `filename:first-last <github_url>`_ ``, built from `github_url.format(commit=..., path=..., firstline=..., lastline=...)`. The `commit` and `github_url` names are module-level in `inspector.py`; their definitions are not in the evidence, so the exact URL template cannot be quoted.

Note that `typename` and `explained` are accepted as parameters but not emitted by the reST formatter — the reST output carries the directive, the alias, and the source links, not the Numba type or the explanation text.

### 4. Driving the formatter (`_format_module_infos`)

`_format_module_infos(formatter, package_name, mod_sequence, target=None)` (evidence 6) is the generic loop that both output formats share:

```python
formatter.title('Listings for {}'.format(package_name))
alias_map = {}  # remember object seen to track alias
for mod in mod_sequence:
    stat = _Stat()
    modname = mod.__name__
    formatter.begin_module_section(formatter.escape(modname))
    for info in inspect_module(mod, target=target, alias=alias_map):
        nbtype = info['numba_type']
        if nbtype is not None:
            stat.supported += 1
            formatter.write_supported_item(
                modname=formatter.escape(info['module'].__name__),
                itemname=formatter.escape(info['name']),
                typename=formatter.escape(str(nbtype)),
                explained=formatter.escape(info['explained']),
                sources=info['source_infos'],
                alias=info.get('alias'),
            )
        else:
            stat.unsupported += 1
            formatter.write_unsupported_item(
                modname=formatter.escape(info['module'].__name__),
                itemname=formatter.escape(info['name']),
            )
    formatter.write_statistic(stat)
    formatter.end_module_section()
```

The structure is therefore: one `title` per package, one `begin_module_section`/`end_module_section` pair per module, and one `write_supported_item` per object for which `inspect_module` reports a non-`None` `numba_type`. `alias_map` is threaded through `inspect_module` so repeated objects are recorded as aliases rather than re-emitted.

### 5. The HTML formatter (contrast)

`inspector.py` contains a second `write_supported_item` (evidence 7) that emits raw HTML (`<li>`, `<b>`, `<pre>`, `<ul>`) instead of reST, and includes the docstring via `self.escape(source['docstring'] or '')`. This is the non-Sphinx output path; the reST path in evidence 5 is the one used by `_autogenerate` because it passes `output_format='rst'`.

### 6. Wiring the generated files into the doc tree

`docs/source/developer/listings.rst` (evidence 8) is the hand-written index page. It states that the listings are "generated from ``numba.help.inspector.write_listings()``" and that users can run `python -m numba.help.inspector --format=rst <package>` to recreate them. It pulls the generated files in through two toctrees:

```rst
.. toctree::
   :maxdepth: 2

   autogen_builtins_listing.rst
   autogen_math_listing.rst
   autogen_cmath_listing.rst
   autogen_numpy_listing.rst
```

and, under "Old style listings":

```rst
.. toctree::
   :maxdepth: 2

   autogen_lower_listing.rst
```

These filenames correspond exactly to the outputs of `_autogenerate()`: the four `autogen_{}_listing` files from `write_listings` and `autogen_lower_listing.rst` from `gen_lower_listing`. `listings.rst` is itself listed in `docs/source/developer/index.rst` (per the reached-but-unread note), which places the generated pages in the developer section of the manual.

### Summary of the integration

1. `conf.py` registers `sphinx.ext.intersphinx`, `sphinx.ext.autodoc`, `numpydoc`, and the local `ghfiles` extension.
2. `conf.py` calls `_autogenerate()` at import time, which invokes `numba.misc.help.inspector.write_listings(..., output_format='rst')` for `builtins`, `math`, `cmath`, and `numpy`, plus `gen_lower_listing` for the lowering listing.
3. `write_listings` selects `ReSTFormatter`, and `_format_module_infos` walks `inspect_module` results, calling `title`, `begin_module_section`, `write_supported_item`, `write_statistic`, and `end_module_section`.
4. `ReSTFormatter.write_supported_item` emits `.. function::` directives (creating Sphinx Python-domain cross-reference targets) and external GitHub hyperlinks to the defining source lines.
5. `docs/source/developer/listings.rst` includes the generated `.rst` files via toctrees, so Sphinx parses them in the same build and their `.. function::` targets become resolvable from the rest of the documentation.

### Limits of the evidence

- The bodies of `github_url`, `commit`, `write_listings`, `inspect_module`, and the `Formatter` base class in `numba/misc/help/inspector.py` are not in the evidence, so the exact URL template, the file-writing logic, and the inspection algorithm cannot be described.
- The `intersphinx_mapping` value (line 293) and `numpydoc_show_class_members` (line 304) are not in the evidence, so the specific external inventories and numpydoc settings are unknown.
- The `ghfiles` extension in `docs/source/_ext` is registered but its implementation is not in the evidence.
- The evidence shows the `.. function::` directive and GitHub hyperlinks as the cross-reference mechanisms; it does not show any `:func:` roles in the generated files themselves, so the direction of cross-referencing demonstrated here is the generated listings acting as targets.

_8 piece(s) of evidence · 19.3s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_
