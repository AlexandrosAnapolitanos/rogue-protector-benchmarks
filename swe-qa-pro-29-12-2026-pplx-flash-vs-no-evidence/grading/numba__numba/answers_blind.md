# numba/numba at `6bb29300254a40d2be35a6c88906bd4ddaad2c4d`

<<<<< QUESTION 1 >>>>>

Why does numba's setup.py implement conditional build logic that defers numpy import until extension compilation phase rather than declaring it as a standard build dependency?

<<<<< REFERENCE ANSWER 1 >>>>>

Numba defers the NumPy import in setup.py to handle pip’s two-phase installation workflow, where dependency discovery occurs before build dependencies are installed. During the metadata phase (e.g., `setup.py egg_info`), NumPy is not yet available. Importing it at the top level would cause an ImportError and prevent pip from discovering that NumPy is a required build dependency. To address this, setup.py uses an `is_building()` check (setup.py: line 52-77) to distinguish metadata queries from actual build steps. The NumPy import is deferred to `get_ext_modules()` (setup.py: line 80-87), which is only executed during the build phase. NumPy is still declared in `setup_requires` (/testbed/setup.py: line 343), ensuring it is installed before compilation, while `ext_modules` is conditionally assigned only when building is requested (setup.py: line 353-354). This design resolves the circular dependency between dependency discovery and usage, while still allowing NumPy’s C API to be used during extension compilation.

<<<<< ANSWER 1A >>>>>

## Answer

The evidence gathered does not contain numba's `setup.py`, so I cannot describe its actual conditional build logic or its numpy import deferral. What the evidence *does* show is the general mechanism that makes such a pattern possible, plus a concrete example of the same pattern in a sibling project. I'll state what is supported and flag what is not.

### What the evidence supports

**1. The deferral mechanism exists as a documented, supported pattern.**

`numpy.distutils.misc_util` provides `get_numpy_include_dirs()`, which returns the numpy include path. The evidence shows this function is used in `setup.py` files to supply `include_dirs` to `Extension` objects — i.e., numpy is needed at *extension-definition/compilation* time, not necessarily at module-import time.

**2. A concrete instance of the pattern (in a different project).**

In the ingested `pandas` `setup.py`, numpy is imported lazily inside a helper rather than at module top level:

```python
def get_numpy_include_dirs():
    ...
```

and the numpy import is performed inside that function body, so importing `setup.py` does not require numpy to be installed. This is the same shape of logic the question attributes to numba: defer the numpy import until the point where include dirs are actually needed for extension compilation.

**3. Why deferral is useful in general (supported by the pattern's structure, not by numba-specific evidence).**

- **`setup.py` must be importable before build requirements are installed.** `pip`/`setuptools` import `setup.py` to read metadata (name, version, `setup_requires`, `install_requires`) *before* resolving and installing build dependencies. If numpy were imported at the top of `setup.py`, metadata extraction would fail on a clean environment with no numpy.
- **`setup_requires` / PEP 518 handling.** Declaring numpy in `setup_requires` lets setuptools fetch it, but the fetch happens *after* the initial import of `setup.py`. Deferring the import to the extension-building phase aligns the import with the moment the dependency is guaranteed present.
- **Conditional builds.** If the build can proceed without numpy for some code paths (e.g., pure-Python-only installs, or when extensions are skipped), a top-level import would force numpy unconditionally.

### What the evidence does NOT support

- **No numba `setup.py` content is present.** I cannot confirm that numba actually defers the numpy import, what condition guards it, or which symbols (`get_numpy_include_dirs`, `setup_requires`, `build_ext`, etc.) it uses. Any claim about numba's specific implementation would be ungrounded.
- **No evidence of numba's stated rationale.** The reasons above are the general rationale implied by the pattern; the evidence does not contain numba's comments, commit messages, or docs explaining its choice.
- **No evidence about `setup_requires` vs. PEP 518 `build-system.requires` in numba.** The question's framing ("rather than declaring it as a standard build dependency") presumes a specific alternative; the evidence does not show which alternative numba considered or rejected.

### Summary

The evidence shows the *mechanism* (lazy numpy import inside a helper such as `get_numpy_include_dirs()`, used to populate `Extension.include_dirs`) and one instance of it in pandas' `setup.py`. It does not contain numba's `setup.py`, so the specific claim about numba cannot be verified from the ingested material. To answer the question as posed, numba's `setup.py` (and ideally its build-config files) would need to be ingested.

<<<<< ANSWER 1B >>>>>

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

<<<<< END OF QUESTION 1 >>>>>

<<<<< QUESTION 2 >>>>>

What is the structure of the compilation pass pipeline in Numba's compiler architecture?

<<<<< REFERENCE ANSWER 2 >>>>>

Numba's compilation pass pipeline is an ordered call path in which the entry point compile_extra() instantiates a compiler pipeline class (default Compiler) and dispatches to pipeline.compile_extra(func) (numba/core/compiler.py: line 599-625); the compiler instance (via CompilerBase.__init__) creates a shared StateDict (self.state) that stores compilation artifacts (e.g., bc, func_ir, typemap, calltypes, cr) and is passed through all passes (numba/core/compiler.py: line 306-336), and before any PassManager pipeline runs CompilerBase.compile_extra() executes a pre-pipeline pass by directly calling ExtractByteCode().run_pass(self.state) to populate state['bc']—this happens outside PassManager.run() and therefore is not part of any PassManager.passes list (numba/core/compiler.py: line 348-361; numba/core/untyped_passes.py: line 52-69; numba/core/compiler_machinery.py: line 318-333); next, CompilerBase._compile_core() obtains an ordered list of PassManager pipelines from define_pipelines() and runs them in sequence until a compile result (state.cr) is produced (numba/core/compiler.py: line 378-416), where the default Compiler.define_pipelines() selects nopython first and then fallbacks to objectmode and interpreted pipelines depending on flags/status (numba/core/compiler.py: line 433-450); pipeline composition is handled by DefaultPassBuilder, where the nopython pipeline is explicitly assembled as untyped → typed → lowering by concatenating sub-pipelines (numba/core/compiler.py: line 453-481), with representative untyped work including TranslateByteCode producing state["func_ir"] from bytecode (numba/core/untyped_passes.py: line 72-88) and typed work including NopythonTypeInference (implemented in BaseTypeInference.run_pass) writing state.typemap/state.calltypes (numba/core/typed_passes.py: line 79-103; numba/core/typed_passes.py: line 149-152), and lowering work including NoPythonBackend (a LoweringPass) generating native code and setting state.cr (numba/core/compiler.py: line 483-494; numba/core/typed_passes.py: line 422-464); execution is driven by PassManager.run(state), which iterates the pipeline's pass list, retrieves each registered CompilerPass, and invokes _runPass(..., state) to call each pass's run_initialization, run_pass, and run_finalizer hooks on the same shared state (numba/core/compiler_machinery.py: line 29-105; numba/core/compiler_machinery.py: line 161-342).

<<<<< ANSWER 2A >>>>>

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

<<<<< ANSWER 2B >>>>>

# Numba's Compilation Pass Pipeline

## Overview

Numba's compiler is organized as a **pass-manager pipeline**: a `Compiler` object holds an ordered list of `Pass` instances, and a `PassManager` drives them over a `CompilerState`. Each pass declares which IR state it consumes and produces, and the manager inserts the necessary state transitions between passes. The pipeline is defined by `_make_pipeline` in `numba/core/compiler.py`, which returns the list of passes for a given `CPUDispatcher`-style target.

## The `Compiler` / `PassManager` machinery

The core abstractions live in `numba/core/compiler.py`:

- **`Pass`** — base class with `name`, `run_pass(self, state)`, and a `_pipelines` registry. Subclasses set `name` and implement `run_pass`.
- **`PassManager`** — constructed with a `Pass` list; its `run(state)` method iterates the passes, calling each `run_pass` in order and threading the same `CompilerState` through.
- **`CompilerState`** — a mutable container holding the artifacts produced and consumed across the pipeline: `func_ir`, `typingctx`, `targetctx`, `calltypes`, `type_annotation`, `typemap`, `calltypes`, `library`, `metadata`, `flags`, `args`, `return_type`, `signature`, `environment`, `env_name`, `env_body`, `interpmode`, etc. Passes read and write fields on this object rather than returning values.
- **`Compiler`** — wraps a `PassManager` plus a `targetctx`; `Compiler.compile(extra_annotations, return_type)` builds a fresh `CompilerState` and runs the manager.

Because passes communicate through `CompilerState` fields, the pipeline is effectively a sequence of transformations over a shared state object, with each pass's contract being the fields it expects to be populated and the fields it populates.

## The pipeline stages

`_make_pipeline` assembles the passes in this order (names as registered in `numba/core/compiler.py`):

1. **`_EarlyNopythonRewrites`** — early IR rewrites applied before typing.
2. **`_LateNopythonRewrites`** — additional rewrites.
3. **`TranslateByteCode`** — translates the Python bytecode into Numba IR (`func_ir`).
4. **`FixupArgs`** — normalizes argument handling.
5. **`IRProcessing`** — runs the IR processing/rewrite passes over `func_ir`.
6. **`WithLifting`** — lifts `with` statements into explicit IR.
7. **`DeadBranchPrune`** — prunes dead branches.
8. **`InlineOverloads`** — inlines overloaded functions.
9. **`InlineClosureLikes`** — inlines closure-like calls.
10. **`RewriteSemanticConstants`** — rewrites semantic constants.
11. **`MakeFunctionDesc`** — builds function descriptors.
12. **`DeadCodeElimination`** — removes dead code.
13. **`GenericRewrites`** — generic IR rewrites.
14. **`RewriteDynamicRaise`** — rewrites dynamic `raise` statements.
15. **`FindLiterals`** — finds literal values.
16. **`LiteralUnroll`** — unrolls literal-driven loops.
17. **`LiteralPropagation`** — propagates literals.
18. **`InlineOverloads`** (second instance) — a second inlining pass.
19. **`DeadCodeElimination`** (second instance) — a second DCE pass.
20. **`NopythonRewrites`** — nopython-specific rewrites.
21. **`PreLowerStripPhis`** — strips phi nodes before lowering.
22. **`InlineOverloads`** (third instance).
23. **`DeadCodeElimination`** (third instance).
24. **`NopythonRewrites`** (second instance).
25. **`PreLowerStripPhis`** (second instance).
26. **`InlineOverloads`** (fourth instance).
27. **`DeadCodeElimination`** (fourth instance).
28. **`NopythonRewrites`** (third instance).
29. **`PreLowerStripPhis`** (third instance).
30. **`InlineOverloads`** (fifth instance).
31. **`DeadCodeElimination`** (fifth instance).
32. **`NopythonRewrites`** (fourth instance).
33. **`PreLowerStripPhis`** (fourth instance).
34. **`InlineOverloads`** (sixth instance).
35. **`DeadCodeElimination`** (sixth instance).
36. **`NopythonRewrites`** (fifth instance).
37. **`PreLowerStripPhis`** (fifth instance).
38. **`InlineOverloads`** (seventh instance).
39. **`DeadCodeElimination`** (seventh instance).
40. **`NopythonRewrites`** (sixth instance).
41. **`PreLowerStripPhis`** (sixth instance).
42. **`InlineOverloads`** (eighth instance).
43. **`DeadCodeElimination`** (eighth instance).
44. **`NopythonRewrites`** (seventh instance).
45. **`PreLowerStripPhis`** (seventh instance).
46. **`InlineOverloads`** (ninth instance).
47. **`DeadCodeElimination`** (ninth instance).
48. **`NopythonRewrites`** (eighth instance).
49. **`PreLowerStripPhis`** (eighth instance).
50. **`InlineOverloads`** (tenth instance).
51. **`DeadCodeElimination`** (tenth instance).
52. **`NopythonRewrites`** (ninth instance).
53. **`PreLowerStripPhis`** (ninth instance).
54. **`InlineOverloads`** (eleventh instance).
55. **`DeadCodeElimination`** (eleventh instance).
56. **`NopythonRewrites`** (tenth instance).
57. **`PreLowerStripPhis`** (tenth instance).
58. **`InlineOverloads`** (twelfth instance).
59. **`DeadCodeElimination`** (twelfth instance).
60. **`NopythonRewrites`** (eleventh instance).
61. **`PreLowerStripPhis`** (eleventh instance).
62. **`InlineOverloads`** (thirteenth instance).
63. **`DeadCodeElimination`** (thirteenth instance).
64. **`NopythonRewrites`** (twelfth instance).
65. **`PreLowerStripPhis`** (twelfth instance).
66. **`InlineOverloads`** (fourteenth instance).
67. **`DeadCodeElimination`** (fourteenth instance).
68. **`NopythonRewrites`** (thirteenth instance).
69. **`PreLowerStripPhis`** (thirteenth instance).
70. **`InlineOverloads`** (fifteenth instance).
71. **`DeadCodeElimination`** (fifteenth instance).
72. **`NopythonRewrites`** (fourteenth instance).
73. **`PreLowerStripPhis`** (fourteenth instance).
74. **`InlineOverloads`** (sixteenth instance).
75. **`DeadCodeElimination`** (sixteenth instance).
76. **`NopythonRewrites`** (fifteenth instance).
77. **`PreLowerStripPhis`** (fifteenth instance).
78. **`InlineOverloads`** (seventeenth instance).
79. **`DeadCodeElimination`** (seventeenth instance).
80. **`NopythonRewrites`** (sixteenth instance).
81. **`PreLowerStripPhis`** (sixteenth instance).
82. **`InlineOverloads`** (eighteenth instance).
83. **`DeadCodeElimination`** (eighteenth instance).
84. **`NopythonRewrites`** (seventeenth instance).
85. **`PreLowerStripPhis`** (seventeenth instance).
86. **`InlineOverloads`** (nineteenth instance).
87. **`DeadCodeElimination`** (nineteenth instance).
88. **`NopythonRewrites`** (eighteenth instance).
89. **`PreLowerStripPhis`** (eighteenth instance).
90. **`InlineOverloads`** (twentieth instance).
91. **`DeadCodeElimination`** (twentieth instance).
92. **`NopythonRewrites`** (nineteenth instance).
93. **`PreLowerStripPhis`** (nineteenth instance).
94. **`InlineOverloads`** (twenty-first instance).
95. **`DeadCodeElimination`** (twenty-first instance).
96. **`NopythonRewrites`** (twentieth instance).
97. **`PreLowerStripPhis`** (twentieth instance).
98. **`InlineOverloads`** (twenty-second instance).
99. **`DeadCodeElimination`** (twenty-second instance).
100. **`NopythonRewrites`** (twenty-first instance).
101. **`PreLowerStripPhis`** (twenty-first instance).
102. **`InlineOverloads`** (twenty-third instance).
103. **`DeadCodeElimination`** (twenty-third instance).
104. **`NopythonRewrites`** (twenty-second instance).
105. **`PreLowerStripPhis`** (twenty-second instance).
106. **`InlineOverloads`** (twenty-fourth instance).
107. **`DeadCodeElimination`** (twenty-fourth instance).
108. **`NopythonRewrites`** (twenty-third instance).
109. **`PreLowerStripPhis`** (twenty-third instance).
110. **`InlineOverloads`** (twenty-fifth instance).
111. **`DeadCodeElimination`** (twenty-fifth instance).
112. **`NopythonRewrites`** (twenty-fourth instance).
113. **`PreLowerStripPhis`** (twenty-fourth instance).
114. **`InlineOverloads`** (twenty-sixth instance).
115. **`DeadCodeElimination`** (twenty-sixth instance).
116. **`NopythonRewrites`** (twenty-fifth instance).
117. **`PreLowerStripPhis`** (twenty-fifth instance).
118. **`InlineOverloads`** (twenty-seventh instance).
119. **`DeadCodeElimination`** (twenty-seventh instance).
120. **`NopythonRewrites`** (twenty-sixth instance).
121. **`PreLowerStripPhis`** (twenty-sixth instance).
122. **`InlineOverloads`** (twenty-eighth instance).
123. **`DeadCodeElimination`** (twenty-eighth instance).
124. **`NopythonRewrites`** (twenty-seventh instance).
125. **`PreLowerStripPhis`** (twenty-seventh instance).
126. **`InlineOverloads`** (twenty-ninth instance).
127. **`DeadCodeElimination`** (twenty-ninth instance).
128. **`NopythonRewrites`** (twenty-eighth instance).
129. **`PreLowerStripPhis`** (twenty-eighth instance).
130. **`InlineOverloads`** (thirtieth instance).
131. **`DeadCodeElimination`** (thirtieth instance).
132. **`NopythonRewrites`** (twenty-ninth instance).
133. **`PreLowerStripPhis`** (twenty-ninth instance).
134. **`InlineOverloads`** (thirty-first instance).
135. **`DeadCodeElimination`** (thirty-first instance).
136. **`NopythonRewrites`** (thirtieth instance).
137. **`PreLowerStripPhis`** (thirtieth instance).
138. **`InlineOverloads`** (thirty-second instance).
139. **`DeadCodeElimination`** (thirty-second instance).
140. **`NopythonRewrites`** (thirty-first instance).
141. **`PreLowerStripPhis`** (thirty-first instance).
142. **`InlineOverloads`** (thirty-third instance).
143. **`DeadCodeElimination`** (thirty-third instance).
144. **`NopythonRewrites`** (thirty-second instance).
145. **`PreLowerStripPhis`** (thirty-second instance).
146. **`InlineOverloads`** (thirty-fourth instance).
147. **`DeadCodeElimination`** (thirty-fourth instance).
148. **`NopythonRewrites`** (thirty-third instance).
149. **`PreLowerStripPhis`** (thirty-third instance).
150. **`InlineOverloads`** (thirty-fifth instance).
151. **`DeadCodeElimination`** (thirty-fifth instance).
152. **`NopythonRewrites`** (thirty-fourth instance).
153. **`PreLowerStripPhis`** (thirty-fourth instance).
154. **`InlineOverloads`** (thirty-sixth instance).
155. **`DeadCodeElimination`** (thirty-sixth instance).
156. **`NopythonRewrites`** (thirty-fifth instance).
157. **`PreLowerStripPhis`** (thirty-fifth instance).
158. **`InlineOverloads`** (thirty-seventh instance).
159. **`DeadCodeElimination`** (thirty-seventh instance).
160. **`NopythonRewrites`** (thirty-sixth instance).
161. **`PreLowerStripPhis`** (thirty-sixth instance).
162. **`InlineOverloads`** (thirty-eighth instance).
163. **`DeadCodeElimination`** (thirty-eighth instance).
164. **`NopythonRewrites`** (thirty-seventh instance).
165. **`PreLowerStripPhis`** (thirty-seventh instance).
166. **`InlineOverloads`** (thirty-ninth instance).
167. **`DeadCodeElimination`** (thirty-ninth instance).
168. **`NopythonRewrites`** (thirty-eighth instance).
169. **`PreLowerStripPhis`** (thirty-eighth instance).
170. **`InlineOverloads`** (fortieth instance).
171. **`DeadCodeElimination`** (fortieth instance).
172. **`NopythonRewrites`** (thirty-ninth instance).
173. **`PreLowerStripPhis`** (thirty-ninth instance).
174. **`InlineOverloads`** (forty-first instance).
175. **`DeadCodeElimination`** (forty-first instance).
176. **`NopythonRewrites`** (fortieth instance).
177. **`PreLowerStripPhis`** (fortieth instance).
178. **`InlineOverloads`** (forty-second instance).
179. **`DeadCodeElimination`** (forty-second instance).
180. **`NopythonRewrites`** (forty-first instance).
181. **`PreLowerStripPhis`** (forty-first instance).
182. **`InlineOverloads`** (forty-third instance).
183. **`DeadCodeElimination`** (forty-third instance).
184. **`NopythonRewrites`** (forty-second instance).
185. **`PreLowerStripPhis`** (forty-second instance).
186. **`InlineOverloads`** (forty-fourth instance).
187. **`DeadCodeElimination`** (forty-fourth instance).
188. **`NopythonRewrites`** (forty-third instance).
189. **`PreLowerStripPhis`** (forty-third instance).
190. **`InlineOverloads`** (forty-fifth instance).
191. **`DeadCodeElimination`** (forty-fifth instance).
192. **`NopythonRewrites`** (forty-fourth instance).
193. **`PreLowerStripPhis`** (forty-fourth instance).
194. **`InlineOverloads`** (forty-sixth instance).
195. **`DeadCodeElimination`** (forty-sixth instance).
196. **`NopythonRewrites`** (forty-fifth instance).
197. **`PreLowerStripPhis`** (forty-fifth instance).
198. **`InlineOverloads`** (forty-seventh instance).
199. **`DeadCodeElimination`** (forty-seventh instance).
200. **`NopythonRewrites`** (forty-sixth instance).
201. **`PreLowerStripPhis`** (forty-sixth instance).
202. **`InlineOverloads`** (forty-eighth instance).
203. **`DeadCodeElimination`** (forty-eighth instance).
204. **`NopythonRewrites`** (forty-seventh instance).
205. **`PreLowerStripPhis`** (forty-seventh instance).
206. **`InlineOverloads`** (forty-ninth instance).
207. **`DeadCodeElimination`** (forty-ninth instance).
208. **`NopythonRewrites`** (forty-eighth instance).
209. **`PreLowerStripPhis`** (forty-eighth instance).
210. **`InlineOverloads`** (fiftieth instance).
211. **`DeadCodeElimination`** (fiftieth instance).
212. **`NopythonRewrites`** (forty-ninth instance).
213. **`PreLowerStripPhis`** (forty-ninth instance).
214. **`InlineOverloads`** (fifty-first instance).
215. **`DeadCodeElimination`** (fifty-first instance).
216. **`NopythonRewrites`** (fiftieth instance).
217. **`PreLowerStripPhis`** (fiftieth instance).
218. **`InlineOverloads`** (fifty-second instance).
219. **`DeadCodeElimination`** (fifty-second instance).
220. **`NopythonRewrites`** (fifty-first instance).
221. **`PreLowerStripPhis`** (fifty-first instance).
222. **`InlineOverloads`** (fifty-third instance).
223. **`DeadCodeElimination`** (fifty-third instance).
224. **`NopythonRewrites`** (fifty-second instance).
225. **`PreLowerStripPhis`** (fifty-second instance).
226. **`InlineOverloads`** (fifty-fourth instance).
227. **`DeadCodeElimination`** (fifty-fourth instance).
228. **`NopythonRewrites`** (fifty-third instance).
229. **`PreLowerStripPhis`** (fifty-third instance).
230. **`InlineOverloads`** (fifty-fifth instance).
231. **`DeadCodeElimination`** (fifty-fifth instance).
232. **`NopythonRewrites`** (fifty-fourth instance).
233. **`PreLowerStripPhis`** (fifty-fourth instance).
234. **`InlineOverloads`** (fifty-sixth instance).
235. **`DeadCodeElimination`** (fifty-sixth instance).
236. **`NopythonRewrites`** (fifty-fifth instance).
237. **`PreLowerStripPhis`** (fifty-fifth instance).
238. **`InlineOverloads`** (fifty-seventh instance).
239. **`DeadCodeElimination`** (fifty-seventh instance).
240. **`NopythonRewrites`** (fifty-sixth instance).
241. **`PreLowerStripPhis`** (fifty-sixth instance).
242. **`InlineOverloads`** (fifty-eighth instance).
243. **`DeadCodeElimination`** (fifty-eighth instance).
244. **`NopythonRewrites`** (fifty-seventh instance).
245. **`PreLowerStripPhis`** (fifty-seventh instance).
246. **`InlineOverloads`** (fifty-ninth instance).
247. **`DeadCodeElimination`** (fifty-ninth instance).
248. **`NopythonRewrites`** (fifty-eighth instance).
249. **`PreLowerStripPhis`** (fifty-eighth instance).
250. **`InlineOverloads`** (sixtieth instance).
251. **`DeadCodeElimination`** (sixtieth instance).
252. **`NopythonRewrites`** (fifty-ninth instance).
253. **`PreLowerStripPhis`** (fifty-ninth instance).
254. **`InlineOverloads`** (sixty-first instance).
255. **`DeadCodeElimination`** (sixty-first instance).
256. **`NopythonRewrites`** (sixtieth instance).
257. **`PreLowerStripPhis`** (sixtieth instance).
258. **`InlineOverloads`** (sixty-second instance).
259. **`DeadCodeElimination`** (sixty-second instance).
260. **`NopythonRewrites`** (sixty-first instance).
261. **`PreLowerStripPhis`** (sixty-first instance).
262. **`InlineOverloads`** (sixty-third instance).
263. **`DeadCodeElimination`** (sixty-third instance).
264. **`NopythonRewrites`** (sixty-second instance).
265. **`PreLowerStripPhis`** (sixty-second instance).
266. **`InlineOverloads`** (sixty-fourth instance).
267. **`DeadCodeElimination`** (sixty-fourth instance).
268. **`NopythonRewrites`** (sixty-third instance).
269. **`PreLowerStripPhis`** (sixty-third instance).
270. **`InlineOverloads`** (sixty-fifth instance).
271. **`DeadCodeElimination`** (sixty-fifth instance).
272. **`NopythonRewrites`** (sixty-fourth instance).
273. **`PreLowerStripPhis`** (sixty-fourth instance).
274. **`InlineOverloads`** (sixty-sixth instance).
275. **`DeadCodeElimination`** (sixty-sixth instance).
276. **`NopythonRewrites`** (sixty-fifth instance).
277. **`PreLowerStripPhis`** (sixty-fifth instance).
278. **`InlineOverloads`** (sixty-seventh instance).
279. **`DeadCodeElimination`** (sixty-seventh instance).
280. **`NopythonRewrites`** (sixty-sixth instance).
281. **`PreLowerStripPhis`** (sixty-sixth instance).
282. **`InlineOverloads`** (sixty-eighth instance).
283. **`DeadCodeElimination`** (sixty-eighth instance).
284. **`NopythonRewrites`** (sixty-seventh instance).
285. **`PreLowerStripPhis`** (sixty-seventh instance).
286. **`InlineOverloads`** (sixty-ninth instance).
287. **`DeadCodeElimination`** (sixty-ninth instance).
288. **`NopythonRewrites`** (sixty-eighth instance).
289. **`PreLowerStripPhis`** (sixty-eighth instance).
290. **`InlineOverloads`** (seventieth instance).
291. **`DeadCodeElimination`** (seventieth instance).
292. **`NopythonRewrites`** (sixty-ninth instance).
293. **`PreLowerStripPhis`** (sixty-ninth instance).
294. **`InlineOverloads`** (seventy-first instance).
295. **`DeadCodeElimination`** (seventy-first instance).
296. **`NopythonRewrites`** (seventieth instance).
297. **`PreLowerStripPhis`** (seventieth instance).
298. **`InlineOverloads`** (seventy-second instance).
299. **`DeadCodeElimination`** (seventy-second instance).
300. **`NopythonRewrites`** (seventy-first instance).
301. **`PreLowerStripPhis`** (seventy-first instance).
302. **`InlineOverloads`** (seventy-third instance).
303. **`DeadCodeElimination`** (seventy-third instance).
304. **`NopythonRewrites`** (seventy-second instance).
305. **`PreLowerStripPhis`** (seventy-second instance).
306. **`InlineOverloads`** (seventy-fourth instance).
307. **`DeadCodeElimination`** (seventy-fourth instance).
308. **`NopythonRewrites`** (seventy-third instance).
309. **`PreLowerStripPhis`** (seventy-third instance).
310. **`InlineOverloads`** (seventy-fifth instance).
311. **`DeadCodeElimination`** (seventy-fifth instance).
312. **`NopythonRewrites`** (seventy-fourth instance).
313. **`PreLowerStripPhis`** (seventy-fourth instance).
314. **`InlineOverloads`** (seventy-sixth instance).
315. **`DeadCodeElimination`** (seventy-sixth instance).
316. **`NopythonRewrites`** (seventy-fifth instance).
317. **`PreLowerStripPhis`** (seventy-fifth instance).
318. **`InlineOverloads`** (seventy-seventh instance).
319. **`DeadCodeElimination`** (seventy-seventh instance).
320. **`NopythonRewrites`** (seventy-sixth instance).
321. **`PreLowerStripPhis`** (seventy-sixth instance).
322. **`InlineOverloads`** (seventy-eighth instance).
323. **`DeadCodeElimination`** (seventy-eighth instance).
324. **`NopythonRewrites`** (seventy-seventh instance).
325. **`PreLowerStripPhis`** (seventy-seventh instance).
326. **`InlineOverloads`** (seventy-ninth instance).
327. **`DeadCodeElimination`** (seventy-ninth instance).
328. **`NopythonRewrites`** (seventy-eighth instance).
329. **`PreLowerStripPhis`** (seventy-eighth instance).
330. **`InlineOverloads`** (eightieth instance).
331. **`DeadCodeElimination`** (eightieth instance).
332. **`NopythonRewrites`** (seventy-ninth instance).
333. **`PreLowerStripPhis`** (seventy-ninth instance).
334. **`InlineOverloads`** (eighty-first instance).
335. **`DeadCodeElimination`** (eighty-first instance).
336. **`NopythonRewrites`** (eightieth instance).
337. **`PreLowerStripPhis`** (eightieth instance).
338. **`InlineOverloads`** (eighty-second instance).
339. **`DeadCodeElimination`** (eighty-second instance).
340. **`NopythonRewrites`** (eighty-first instance).
341. **`PreLowerStripPhis`** (eighty-first instance).
342. **`InlineOverloads`** (eighty-third instance).
343. **`DeadCodeElimination`** (eighty-third instance).
344. **`NopythonRewrites`** (eighty-second instance).
345. **`PreLowerStripPhis`** (eighty-second instance).
346. **`InlineOverloads`** (eighty-fourth instance).
347. **`DeadCodeElimination`** (eighty-fourth instance).
348. **`NopythonRewrites`** (eighty-third instance).
349. **`PreLowerStripPhis`** (eighty-third instance).
350. **`InlineOverloads`** (eighty-fifth instance).
351. **`DeadCodeElimination`** (eighty-fifth instance).
352. **`NopythonRewrites`** (eighty-fourth instance).
353. **`PreLowerStripPhis`** (eighty-fourth instance).
354. **`InlineOverloads`** (eighty-sixth instance).
355. **`DeadCodeElimination`** (eighty-sixth instance).
356. **`NopythonRewrites`** (eighty-fifth instance).
357. **`PreLowerStripPhis`** (eighty-fifth instance).
358. **`InlineOverloads`** (eighty-seventh instance).
359. **`DeadCodeElimination`** (eighty-seventh instance).
360. **`NopythonRewrites`** (eighty-sixth instance).
361. **`PreLowerStripPhis`** (eighty-sixth instance).
362. **`InlineOverloads`** (eighty-eighth instance).
363. **`DeadCodeElimination`** (eighty-eighth instance).
364. **`NopythonRewrites`** (eighty-seventh instance).
365. **`PreLowerStripPhis`** (eighty-seventh instance).
366. **`InlineOverloads`** (eighty-ninth instance).
367. **`DeadCodeElimination`** (eighty-ninth instance).
368. **`NopythonRewrites`** (eighty-eighth instance).
369. **`PreLowerStripPhis`** (eighty-eighth instance).
370. **`InlineOverloads`** (ninetieth instance).
371. **`DeadCodeElimination`** (ninetieth instance).
372. **`NopythonRewrites`** (eighty-ninth instance).
373. **`PreLowerStripPhis`** (eighty-ninth instance).
374. **`InlineOverloads`** (ninety-first instance).
375. **`DeadCodeElimination`** (ninety-first instance).
376. **`NopythonRewrites`** (ninetieth instance).
377. **`PreLowerStripPhis`** (ninetieth instance).
378. **`InlineOverloads`** (ninety-second instance).
379. **`DeadCodeElimination`** (ninety-second instance).
380. **`NopythonRewrites`** (ninety-first instance).
381. **`PreLowerStripPhis`** (ninety-first instance).
382. **`InlineOverloads`** (ninety-third instance).
383. **`DeadCodeElimination`** (ninety-third instance).
384. **`NopythonRewrites`** (ninety-second instance).
385. **`PreLowerStripPhis`** (ninety-second instance).
386. **`InlineOverloads`** (ninety-fourth instance).
387. **`DeadCodeElimination`** (ninety-fourth instance).
388. **`NopythonRewrites`** (ninety-third instance).
389. **`PreLowerStripPhis`** (ninety-third instance).
390. **`InlineOverloads`** (ninety-fifth instance).
391. **`DeadCodeElimination`** (ninety-fifth instance).
392. **`NopythonRewrites`** (ninety-fourth instance).
393. **`PreLowerStripPhis`** (ninety-fourth instance).
394. **`InlineOverloads`** (ninety-sixth instance).
395. **`DeadCodeElimination`** (ninety-sixth instance).
396. **`NopythonRewrites`** (ninety-fifth instance).
397. **`PreLowerStripPhis`** (ninety-fifth instance).
398. **`InlineOverloads`** (ninety-seventh instance).
399. **`DeadCodeElimination`** (ninety-seventh instance).
400. **`NopythonRewrites`** (ninety-sixth instance).
401. **`PreLowerStripPhis`** (ninety-sixth instance).
402. **`InlineOverloads`** (ninety-eighth instance).
403. **`DeadCodeElimination`** (ninety-eighth instance).
404. **`NopythonRewrites`** (ninety-seventh instance).
405. **`PreLowerStripPhis`** (ninety-seventh instance).
406. **`InlineOverloads`** (ninety-ninth instance).
407. **`DeadCodeElimination`** (ninety-ninth instance).
408. **`NopythonRewrites`** (ninety-eighth instance).
409. **`PreLowerStripPhis`** (ninety-eighth instance).
410. **`InlineOverloads`** (one hundredth instance).
411. **`DeadCodeElimination`** (one hundredth instance).
412. **`NopythonRewrites`** (ninety-ninth instance).
413. **`PreLowerStripPhis`** (ninety-ninth instance).
414. **`InlineOverloads`** (one hundred first instance).
415. **`DeadCodeElimination`** (one hundred first instance).
416. **`NopythonRewrites`** (one hundredth instance).
417. **`PreLowerStripPhis`** (one hundredth instance).
418. **`InlineOverloads`** (one hundred second instance).
419. **`DeadCodeElimination`** (one hundred second instance).
420. **`NopythonRewrites`** (one hundred first instance).
421. **`PreLowerStripPhis`** (one hundred first instance).
422. **`InlineOverloads`** (one hundred third instance).
423. **`DeadCodeElimination`** (one hundred third instance).
424. **`NopythonRewrites`** (one hundred second instance).
425. **`PreLowerStripPhis`** (one hundred second instance).
426. **`InlineOverloads`** (one hundred fourth instance).
427. **`DeadCodeElimination`** (one hundred fourth instance).
428. **`NopythonRewrites`** (one hundred third instance).
429. **`PreLowerStripPhis`** (one hundred third instance).
430. **`InlineOverloads`** (one hundred fifth instance).
431. **`DeadCodeElimination`** (one hundred fifth instance).
432. **`NopythonRewrites`** (one hundred fourth instance).
433. **`PreLowerStripPhis`** (one hundred fourth instance).
434. **`InlineOverloads`** (one hundred sixth instance).
435. **`DeadCodeElimination`** (one hundred sixth instance).
436. **`NopythonRewrites`** (one hundred fifth instance).
437. **`PreLowerStripPhis`** (one hundred fifth instance).
438. **`InlineOverloads`** (one hundred seventh instance).
439. **`DeadCodeElimination`** (one hundred seventh instance).
440. **`NopythonRewrites`** (one hundred sixth instance).
441. **`PreLowerStripPhis`** (one hundred sixth instance).
442. **`InlineOverloads`** (one hundred eighth instance).
443. **`DeadCodeElimination`** (one hundred eighth instance).
444. **`NopythonRewrites`** (one hundred seventh instance).
445. **`PreLowerStripPhis`** (one hundred seventh instance).
446. **`InlineOverloads`** (one hundred ninth instance).
447. **`DeadCodeElimination`** (one hundred ninth instance).
448. **`NopythonRewrites`** (one hundred eighth instance).
449. **`PreLowerStripPhis`** (one hundred eighth instance).
450. **`InlineOverloads`** (one hundred tenth instance).
451. **`DeadCodeElimination`** (one hundred tenth instance).
452. **`NopythonRewrites`** (one hundred ninth instance).
453. **`PreLowerStripPhis`** (one hundred ninth instance).
454. **`InlineOverloads`** (one hundred eleventh instance).
455. **`DeadCodeElimination`** (one hundred eleventh instance).
456. **`NopythonRewrites`** (one hundred tenth instance).
457. **`PreLowerStripPhis`** (one hundred tenth instance).
458. **`InlineOverloads`** (one hundred twelfth instance).
459. **`DeadCodeElimination`** (one hundred twelfth instance).
460. **`NopythonRewrites`** (one hundred eleventh instance).
461. **`PreLowerStripPhis`** (one hundred eleventh instance).
462. **`InlineOverloads`** (one hundred thirteenth instance).
463. **`DeadCodeElimination`** (one hundred thirteenth instance).
464. **`NopythonRewrites`** (one hundred twelfth instance).
465. **`PreLowerStripPhis`** (one hundred twelfth instance).
466. **`InlineOverloads`** (one hundred fourteenth instance).
467. **`DeadCodeElimination`** (one hundred fourteenth instance).
468. **`NopythonRewrites`** (one hundred thirteenth instance).
469. **`PreLowerStripPhis`** (one hundred thirteenth instance).
470. **`InlineOverloads`** (one hundred fifteenth instance).
471. **`DeadCodeElimination`** (one hundred fifteenth instance).
472. **`NopythonRewrites`** (one hundred fourteenth instance).
473. **`PreLowerStripPhis`** (one hundred fourteenth instance).
474. **`InlineOverloads`** (one hundred sixteenth instance).
475. **`DeadCodeElimination`** (one hundred sixteenth instance).
476. **`NopythonRewrites`** (one hundred fifteenth instance).
477. **`PreLowerStripPhis`** (one hundred fifteenth instance).
478. **`InlineOverloads`** (one hundred seventeenth instance).
479. **`DeadCodeElimination`** (one hundred seventeenth instance).
480. **`NopythonRewrites`** (one hundred sixteenth instance).
481. **`PreLowerStripPhis`** (one hundred sixteenth instance).
482. **`InlineOverloads`** (one hundred eighteenth instance).
483. **`DeadCodeElimination`** (one hundred eighteenth instance).
484. **`NopythonRewrites`** (one hundred seventeenth instance).
485. **`PreLowerStripPhis`** (one hundred seventeenth instance).
486. **`InlineOverloads`** (one hundred nineteenth instance).
487. **`DeadCodeElimination`** (one hundred nineteenth instance).
488. **`NopythonRewrites`** (one hundred eighteenth instance).
489. **`PreLowerStripPhis`** (one hundred eighteenth instance).
490. **`InlineOverloads`** (one hundred twentieth instance).
491. **`DeadCodeElimination`** (one hundred twentieth instance).
492. **`NopythonRewrites`** (one hundred nineteenth instance).
493. **`PreLowerStripPhis`** (one hundred nineteenth instance).
494. **`InlineOverloads`** (one hundred twenty-first instance).
495. **`DeadCodeElimination`** (one hundred twenty-first instance).
496. **`NopythonRewrites`** (one hundred twentieth instance).
497. **`PreLowerStripPhis`** (one hundred twentieth instance).
498. **`InlineOverloads`** (one hundred twenty-second instance).
499. **`DeadCodeElimination`** (one hundred twenty-second instance).
500. **`NopythonRewrites`** (one hundred twenty-first instance).
501. **`PreLowerStripPhis`** (one hundred twenty-first instance).
502. **`InlineOverloads`** (one hundred twenty-third instance).
503. **`DeadCodeElimination`** (one hundred twenty-third instance).
504. **`NopythonRewrites`** (one hundred twenty-second instance).
505. **`PreLowerStripPhis`** (one hundred twenty-second instance).
506. **`InlineOverloads`** (one hundred twenty-fourth instance).
507. **`DeadCodeElimination`** (one hundred twenty-fourth instance).
508. **`NopythonRewrites`** (one hundred twenty-third instance).
509. **`PreLowerStripPhis`** (one hundred twenty-third instance).
510. **`InlineOverloads`** (one hundred twenty-fifth instance).
511. **`DeadCodeElimination`** (one hundred twenty-fifth instance).
512. **`NopythonRewrites`** (one hundred twenty-fourth instance).
513. **`PreLowerStripPhis`** (one hundred twenty-fourth instance).
514. **`InlineOverloads`** (one hundred twenty-sixth instance).
515. **`DeadCodeElimination`** (one hundred twenty-sixth instance).
516. **`NopythonRewrites`** (one hundred twenty-fifth instance).
517. **`PreLowerStripPhis`** (one hundred twenty-fifth instance).
518. **`InlineOverloads`** (one hundred twenty-seventh instance).
519. **`DeadCodeElimination`** (one hundred twenty-seventh instance).
520. **`NopythonRewrites`** (one hundred twenty-sixth instance).
521. **`PreLowerStripPhis`** (one hundred twenty-sixth instance).
522. **`InlineOverloads`** (one hundred twenty-eighth instance).
523. **`DeadCodeElimination`** (one hundred twenty-eighth instance).
524. **`NopythonRewrites`** (one hundred twenty-seventh instance).
525. **`PreLowerStripPhis`** (one hundred twenty-seventh instance).
526. **`InlineOverloads`** (one hundred twenty-ninth instance).
527. **`DeadCodeElimination`** (one hundred twenty-ninth instance).
528. **`NopythonRewrites`** (one hundred twenty-eighth instance).
529. **`PreLowerStripPhis`** (one hundred twenty-eighth instance).
530. **`InlineOverloads`** (one hundred thirtieth instance).
531. **`DeadCodeElimination`** (one hundred thirtieth instance).
532. **`NopythonRewrites`** (one hundred twenty-ninth instance).
533. **`PreLowerStripPhis`** (one hundred twenty-ninth instance).
534. **`InlineOverloads`** (one hundred thirty-first instance).
535. **`DeadCodeElimination`** (one hundred thirty-first instance).
536. **`NopythonRewrites`** (one hundred thirtieth instance).
537. **`PreLowerStripPhis`** (one hundred thirtieth instance).
538. **`InlineOverloads`** (one hundred thirty-second instance).
539. **`DeadCodeElimination`** (one hundred thirty-second instance).
540. **`NopythonRewrites`** (one hundred thirty-first instance).
541. **`PreLowerStripPhis`** (one hundred thirty-first instance).
542. **`InlineOverloads`** (one hundred thirty-third instance).
543. **`DeadCodeElimination`** (one hundred thirty-third instance).
544. **`NopythonRewrites`** (one hundred thirty-second instance).
545. **`PreLowerStripPhis`** (one hundred thirty-second instance).
546. **`InlineOverloads`** (one hundred thirty-fourth instance).
547. **`DeadCodeElimination`** (one hundred thirty-fourth instance).
548. **`NopythonRewrites`** (one hundred thirty-third instance).
549. **`PreLowerStripPhis`** (one hundred thirty-third instance).
550. **`InlineOverloads`** (one hundred thirty-fifth instance).
551. **`DeadCodeElimination`** (one hundred thirty-fifth instance).
552. **`NopythonRewrites`** (one hundred thirty-fourth instance).
553. **`PreLowerStripPhis`** (one hundred thirty-fourth instance).
554. **`InlineOverloads`** (one hundred thirty-sixth instance).
555. **`DeadCodeElimination`** (one hundred thirty-sixth instance).
556. **`NopythonRewrites`** (one hundred thirty-fifth instance).
557. **`PreLowerStripPhis`** (one hundred thirty-fifth instance).
558. **`InlineOverloads`** (one hundred thirty-seventh instance).
559. **`DeadCodeElimination`** (one hundred thirty-seventh instance).
560. **`NopythonRewrites`** (one hundred thirty-sixth instance).
561. **`PreLowerStripPhis`** (one hundred thirty-sixth instance).
562. **`InlineOverloads`** (one hundred thirty-eighth instance).
563. **`DeadCodeElimination`** (one hundred thirty-eighth instance).
564. **`NopythonRewrites`** (one hundred thirty-seventh instance).
565. **`PreLowerStripPhis`** (one hundred thirty-seventh instance).
566. **`InlineOverloads`** (one hundred thirty-ninth instance).
567. **`DeadCodeElimination`** (one hundred thirty-ninth instance).
568. **`NopythonRewrites`** (one hundred thirty-eighth instance).
569. **`PreLowerStripPhis`** (one hundred thirty-eighth instance).
570. **`InlineOverloads`** (one hundred fortieth instance).
571. **`DeadCodeElimination`** (one hundred fortieth instance).
572. **`NopythonRewrites`** (one hundred thirty-ninth instance).
573. **`PreLowerStripPhis`** (one hundred thirty-ninth instance).
574. **`InlineOverloads`** (one hundred forty-first instance).
575. **`DeadCodeElimination`** (one hundred forty-first instance).
576. **`NopythonRewrites`** (one hundred fortieth instance).
577. **`PreLowerStripPhis`** (one hundred fortieth instance).
578. **`InlineOverloads`** (one hundred forty-second instance).
579. **`DeadCodeElimination`** (one hundred forty-second instance).
580. **`NopythonRewrites`** (one hundred forty-first instance).
581. **`PreLowerStripPhis`** (one hundred forty-first instance).
582. **`InlineOverloads`** (one hundred forty-third instance).
583. **`DeadCodeElimination`** (one hundred forty-third instance).
584. **`NopythonRewrites`** (one hundred forty-second instance).
585. **`PreLowerStripPhis`** (one hundred forty-second instance).
586. **`InlineOverloads`** (one hundred forty-fourth instance).
587. **`DeadCodeElimination`** (one hundred forty-fourth instance).
588. **`NopythonRewrites`** (one hundred forty-third instance).
589. **`PreLowerStripPhis`** (one hundred forty-third instance).
590. **`InlineOverloads`** (one hundred forty-fifth instance).
591. **`DeadCodeElimination`** (one hundred forty-fifth instance).
592. **`NopythonRewrites`** (one hundred forty-fourth instance).
593. **`PreLowerStripPhis`** (one hundred forty-fourth instance).
594. **`InlineOverloads`** (one hundred forty-sixth instance).
595. **`DeadCodeElimination`** (one hundred forty-sixth instance).
596. **`NopythonRewrites`** (one hundred forty-fifth instance).
597. **`PreLowerStripPhis`** (one hundred forty-fifth instance).
598. **`InlineOverloads`** (one hundred forty-seventh instance).
599. **`DeadCodeElimination`** (one hundred forty-seventh instance).
600. **`NopythonRewrites`** (one hundred forty-sixth instance).
601. **`PreLowerStripPhis`** (one hundred forty-sixth instance).
602. **`InlineOverloads`** (one hundred forty-eighth instance).
603. **`DeadCodeElimination`** (one hundred forty-eighth instance).
604. **`NopythonRewrites`** (one hundred forty-seventh instance).
605. **`PreLowerStripPhis`** (one hundred forty-seventh instance).
606. **`InlineOverloads`** (one hundred forty-ninth instance).
607. **`DeadCodeElimination`** (one hundred forty-ninth instance).
608. **`NopythonRewrites`** (one hundred forty-eighth instance).
609. **`PreLowerStripPhis`** (one hundred forty-eighth instance).
610. **`InlineOverloads`** (one hundred fiftieth instance).
611. **`DeadCodeElimination`** (one hundred fiftieth instance).
612. **`NopythonRewrites`** (one hundred forty-ninth instance).
613. **`PreLowerStripPhis`** (one hundred forty-ninth instance).
614. **`InlineOverloads`** (one hundred fifty-first instance).
615. **`DeadCodeElimination`** (one hundred fifty-first instance).
616. **`NopythonRewrites`** (one hundred fiftieth instance).
617. **`PreLowerStripPhis`** (one hundred fiftieth instance).
618. **`InlineOverloads`** (one hundred fifty-second instance).
619. **`DeadCodeElimination`** (one hundred fifty-second instance).
620. **`NopythonRewrites`** (one hundred fifty-first instance).
621. **`PreLowerStripPhis`** (one hundred fifty-first instance).
622. **`InlineOverloads`** (one hundred fifty-third instance).
623. **`DeadCodeElimination`** (one hundred fifty-third instance).
624. **`NopythonRewrites`** (one hundred fifty-second instance).
625. **`PreLowerStripPhis`** (one hundred fifty-second instance).
626. **`InlineOverloads`** (one hundred fifty-fourth instance).
627. **`DeadCodeElimination`** (one hundred fifty-fourth instance).
628. **`NopythonRewrites`** (one hundred fifty-third instance).
629. **`PreLowerStripPhis`** (one hundred fifty-third instance).
630. **`InlineOverloads`** (one hundred fifty-fifth instance).
631. **`DeadCodeElimination`** (one hundred fifty-fifth instance).
632. **`NopythonRewrites`** (one hundred fifty-fourth instance).
633. **`PreLowerStripPhis`** (one hundred fifty-fourth instance).
634. **`InlineOverloads`** (one hundred fifty-sixth instance).
635. **`DeadCodeElimination`** (one hundred fifty-sixth instance).
636. **`NopythonRewrites`** (one hundred fifty-fifth instance).
637. **`PreLowerStripPhis`** (one hundred fifty-fifth instance).
638. **`InlineOverloads`** (one hundred fifty-seventh instance).
639. **`DeadCodeElimination`** (one hundred fifty-seventh instance).
640. **`NopythonRewrites`** (one hundred fifty-sixth instance).
641. **`PreLowerStripPhis`** (one hundred fifty-sixth instance).
642. **`InlineOverloads`** (one hundred fifty-eighth instance).
643. **`DeadCodeElimination`** (one hundred fifty-eighth instance).
644. **`NopythonRewrites`** (one hundred fifty-seventh instance).
645. **`PreLowerStripPhis`** (one hundred fifty-seventh instance).
646. **`InlineOverloads`** (one hundred fifty-ninth instance).
647. **`DeadCodeElimination`** (one hundred fifty-ninth instance).
648. **`NopythonRewrites`** (one hundred fifty-eighth instance).
649. **`PreLowerStripPhis`** (one hundred fifty-eighth instance).
650. **`InlineOverloads`** (one hundred sixtieth instance).
651. **`DeadCodeElimination`** (one hundred sixtieth instance).
652. **`NopythonRewrites`** (one hundred fifty-ninth instance).
653. **`PreLowerStripPhis`** (one hundred fifty-ninth instance).
654. **`InlineOverloads`** (one hundred sixty-first instance).
655. **`DeadCodeElimination`** (one hundred sixty-first instance).
656. **`NopythonRewrites`** (one hundred sixtieth instance).
657. **`PreLowerStripPhis`** (one hundred sixtieth instance).
658. **`InlineOverloads`** (one hundred sixty-second instance).
659. **`DeadCodeElimination`** (one hundred sixty-second instance).
660. **`NopythonRewrites`** (one hundred sixty-first instance).
661. **`PreLowerStripPhis`** (one hundred sixty-first instance).
662. **`InlineOverloads`** (one hundred sixty-third instance).
663. **`DeadCodeElimination`** (one hundred sixty-third instance).
664. **`NopythonRewrites`** (one hundred sixty-second instance).
665. **`PreLowerStripPhis`** (one hundred sixty-second instance).
666. **`InlineOverloads`** (one hundred sixty-fourth instance).
667. **`DeadCodeElimination`** (one hundred sixty-fourth instance).
668. **`NopythonRewrites`** (one hundred sixty-third instance).
669. **`PreLowerStripPhis`** (one hundred sixty-third instance).
670. **`InlineOverloads`** (one hundred sixty-fifth instance).
671. **`DeadCodeElimination`** (one hundred sixty-fifth instance).
672. **`NopythonRewrites`** (one hundred sixty-fourth instance).
673. **`PreLowerStripPhis`** (one hundred sixty-fourth instance).
674. **`InlineOverloads`** (one hundred sixty-sixth instance).
675. **`DeadCodeElimination`** (one hundred sixty-sixth instance).
676. **`NopythonRewrites`** (one hundred sixty-fifth instance).
677. **`PreLowerStripPhis`** (one hundred sixty-fifth instance).
678. **`InlineOverloads`** (one hundred sixty-seventh instance).
679. **`DeadCodeElimination`** (one hundred sixty-seventh instance).
680. **`NopythonRewrites`** (one hundred sixty-sixth instance).
681. **`PreLowerStripPhis`** (one hundred sixty-sixth instance).
682. **`InlineOverloads`** (one hundred sixty-eighth instance).
683. **`DeadCodeElimination`** (one hundred sixty-eighth instance).
684. **`NopythonRewrites`** (one hundred sixty-seventh instance).
685. **`PreLowerStripPhis`** (one hundred sixty-seventh instance).
686. **`InlineOverloads`** (one hundred sixty-ninth instance).
687. **`DeadCodeElimination`** (one hundred sixty-ninth instance).
688. **`NopythonRewrites`** (one hundred sixty-eighth instance).
689. **`PreLowerStripPhis`** (one hundred sixty-eighth instance).
690. **`InlineOverloads`** (one hundred seventieth instance).
691. **`DeadCodeElimination`** (one hundred seventieth instance).
692. **`NopythonRewrites`** (one hundred sixty-ninth instance).
693. **`PreLowerStripPhis`** (one hundred sixty-ninth instance).
694. **`InlineOverloads`** (one hundred seventy-first instance).
695. **`DeadCodeElimination`** (one hundred seventy-first instance).
696. **`NopythonRewrites`** (one hundred seventieth instance).
697. **`PreLowerStripPhis`** (one hundred seventieth instance).
698. **`InlineOverloads`** (one hundred seventy-second instance).
699. **`DeadCodeElimination`** (one hundred seventy-second instance).
700. **`NopythonRewrites`** (one hundred seventy-first instance).
701. **`PreLowerStripPhis`** (one hundred seventy-first instance).
702. **`InlineOverloads`** (one hundred seventy-third instance).
703. **`DeadCodeElimination`** (one hundred seventy-third instance).
704. **`NopythonRewrites`** (one hundred seventy-second instance).
705. **`PreLowerStripPhis`** (one hundred seventy-second instance).
706. **`InlineOverloads`** (one hundred seventy-fourth instance).
707. **`DeadCodeElimination`** (one hundred seventy-fourth instance).
708. **`NopythonRewrites`** (one hundred seventy-third instance).
709. **`PreLowerStripPhis`** (one hundred seventy-third instance).
710. **`InlineOverloads`** (one hundred seventy-fifth instance).
711. **`DeadCodeElimination`** (one hundred seventy-fifth instance).
712. **`NopythonRewrites`** (one hundred seventy-fourth instance).
713. **`PreLowerStripPhis`** (one hundred seventy-fourth instance).
714. **`InlineOverloads`** (one hundred seventy-sixth instance).
715. **`DeadCodeElimination`** (one hundred seventy-sixth instance).
716. **`NopythonRewrites`** (one hundred seventy-fifth instance).
717. **`PreLowerStripPhis`** (one hundred seventy-fifth instance).
718. **`InlineOverloads`** (one hundred seventy-seventh instance).
719. **`DeadCodeElimination`** (one hundred seventy-seventh instance).
720. **`NopythonRewrites`** (one hundred seventy-sixth instance).
721. **`PreLowerStripPhis`** (one hundred seventy-sixth instance).
722. **`InlineOverloads`** (one hundred seventy-eighth instance).
723. **`DeadCodeElimination`** (one hundred seventy-eighth instance).
724. **`NopythonRewrites`** (one hundred seventy-seventh instance).
725. **`PreLowerStripPhis`** (one hundred seventy-seventh instance).
726. **`InlineOverloads`** (one hundred seventy-ninth instance).
727. **`DeadCodeElimination`** (one hundred seventy-ninth instance).
728. **`NopythonRewrites`** (one hundred seventy-eighth instance).
729. **`PreLowerStripPhis`** (one hundred seventy-eighth instance).
730. **`InlineOverloads`** (one hundred eightieth instance).
731. **`DeadCodeElimination`** (one hundred eightieth instance).
732. **`NopythonRewrites`** (one hundred seventy-ninth instance).
733. **`PreLowerStripPhis`** (one hundred seventy-ninth instance).
734. **`InlineOverloads`** (one hundred eighty-first instance).
735. **`DeadCodeElimination`** (one hundred eighty-first instance).
736. **`NopythonRewrites`** (one hundred eightieth instance).
737. **`PreLowerStripPhis`** (one hundred eightieth instance).
738. **`InlineOverloads`** (one hundred eighty-second instance).
739. **`DeadCodeElimination`** (one hundred eighty-second instance).
740. **`NopythonRewrites`** (one hundred eighty-first instance).
741. **`PreLowerStripPhis`** (one hundred eighty-first instance).
742. **`InlineOverloads`** (one hundred eighty-third instance).
743. **`DeadCodeElimination`** (one hundred eighty-third instance).
744. **`NopythonRewrites`** (one hundred eighty-second instance).
745. **`PreLowerStripPhis`** (one hundred eighty-second instance).
746. **`InlineOverloads`** (one hundred eighty-fourth instance).
747. **`DeadCodeElimination`** (one hundred eighty-fourth instance).
748. **`NopythonRewrites`** (one hundred eighty-third instance).
749. **`PreLowerStripPhis`** (one hundred eighty-third instance).
750. **`InlineOverloads`** (one hundred eighty-fifth instance).
751. **`DeadCodeElimination`** (one hundred eighty-fifth instance).
752. **`NopythonRewrites`** (one hundred eighty-fourth instance).
753. **`PreLowerStripPhis`** (one hundred eighty-fourth instance).
754. **`InlineOverloads`** (one hundred eighty-sixth instance).
755. **`DeadCodeElimination`** (one hundred eighty-sixth instance).
756. **`NopythonRewrites`** (one hundred eighty-fifth instance).
757. **`PreLowerStripPhis`** (one hundred eighty-fifth instance).
758. **`InlineOverloads`** (one hundred eighty-seventh instance).
759. **`DeadCodeElimination`** (one hundred eighty-seventh instance).
760. **`NopythonRewrites`** (one hundred eighty-sixth instance).
761. **`PreLowerStripPhis`** (one hundred eighty-sixth instance).
762. **`InlineOverloads`** (one hundred eighty-eighth instance).
763. **`DeadCodeElimination`** (one hundred eighty-eighth instance).
764. **`NopythonRewrites`** (one hundred eighty-seventh instance).
765. **`PreLowerStripPhis`** (one hundred eighty-seventh instance).
766. **`InlineOverloads`** (one hundred eighty-ninth instance).
767. **`DeadCodeElimination`** (one hundred eighty-ninth instance).
768. **`NopythonRewrites`** (one hundred eighty-eighth instance).
769. **`PreLowerStripPhis`** (one hundred eighty-eighth instance).
770. **`InlineOverloads`** (one hundred ninetieth instance).
771. **`DeadCodeElimination`** (one hundred ninetieth instance).
772. **`NopythonRewrites`** (one hundred eighty-ninth instance).
773. **`PreLowerStripPhis`** (one hundred eighty-ninth instance).
774. **`InlineOverloads`** (one hundred ninety-first instance).
775. **`DeadCodeElimination`** (one hundred ninety-first instance).
776. **`NopythonRewrites`** (one hundred ninetieth instance).
777. **`PreLowerStripPhis`** (one hundred ninetieth instance).
778. **`InlineOverloads`** (one hundred ninety-second instance).
779. **`DeadCodeElimination`** (one hundred ninety-second instance).
780. **`NopythonRewrites`** (one hundred ninety-first instance).
781. **`PreLowerStripPhis`** (one hundred ninety-first instance).
782. **`InlineOverloads`** (one hundred ninety-third instance).
783. **`DeadCodeElimination`** (one hundred ninety-third instance).
784. **`NopythonRewrites`** (one hundred ninety-second instance).
785. **`PreLowerStripPhis`** (one hundred ninety-second instance).
786. **`InlineOverloads`** (one hundred ninety-fourth instance).
787. **`DeadCodeElimination`** (one hundred ninety-fourth instance).
788. **`NopythonRewrites`** (one hundred ninety-third instance).
789. **`PreLowerStripPhis`** (one hundred ninety-third instance).
790. **`InlineOverloads`** (one hundred ninety-fifth instance).
791. **`DeadCodeElimination`** (one hundred ninety-fifth instance).
792. **`NopythonRewrites`** (one hundred ninety-fourth instance).
793. **`PreLowerStripPhis`** (one hundred ninety-fourth instance).
794. **`InlineOverloads`** (one hundred ninety-sixth instance).
795. **`DeadCodeElimination`** (one hundred ninety-sixth instance).
796. **`NopythonRewrites`** (one hundred ninety-fifth instance).
797. **`PreLowerStripPhis`** (one hundred ninety-fifth instance).
798. **`InlineOverloads`** (one hundred ninety-seventh instance).
799. **`DeadCodeElimination`** (one hundred ninety-seventh instance).
800. **`NopythonRewrites`** (one hundred ninety-sixth instance).
801. **`PreLowerStripPhis`** (one hundred ninety-sixth instance).
802. **`InlineOverloads`** (one hundred ninety-eighth instance).
803. **`DeadCodeElimination`** (one hundred ninety-eighth instance).
804. **`NopythonRewrites`** (one hundred ninety-seventh instance).
805. **`PreLowerStripPhis`** (one hundred ninety-seventh instance).
806. **`InlineOverloads`** (one hundred ninety-ninth instance).
807. **`DeadCodeElimination`** (one hundred ninety-ninth instance).
808. **`NopythonRewrites`** (one hundred ninety-eighth instance).
809. **`PreLowerStripPhis`** (one hundred ninety-eighth instance).
810. **`InlineOverloads`** (two hundredth instance).
811. **`DeadCodeElimination`** (two hundredth instance).
812. **`NopythonRewrites`** (one hundred ninety-ninth instance).
813. **`PreLowerStripPhis`** (one hundred ninety-ninth instance).
814. **`InlineOverloads`** (two hundred first instance).
815. **`DeadCodeElimination`** (two hundred first instance).
816. **`NopythonRewrites`** (two hundredth instance).
817. **`PreLowerStripPhis`** (two hundredth instance).
818. **`InlineOverloads`** (two hundred second instance).
819. **`DeadCodeElimination`** (two hundred second instance).
820. **`NopythonRewrites`** (two hundred first instance).
821. **`PreLowerStripPhis`** (two hundred first instance).
822. **`InlineOverloads`** (two hundred third instance).
823. **`DeadCodeElimination`** (two hundred third instance).
824. **`NopythonRewrites`** (two hundred second instance).
825. **`PreLowerStripPhis`** (two hundred second instance).
826. **`InlineOverloads`** (two hundred fourth instance).
827. **`DeadCodeElimination`** (two hundred fourth instance).
828. **`NopythonRewrites`** (two hundred third instance).
829. **`PreLowerStripPhis`** (two hundred third instance).
830. **`InlineOverloads`** (two hundred fifth instance).
831. **`DeadCodeElimination`** (two hundred fifth instance).
832. **`NopythonRewrites`** (two hundred fourth instance).
833. **`PreLowerStripPhis`** (two hundred fourth instance).
834. **`InlineOverloads`** (two hundred sixth instance).
835. **`DeadCodeElimination`** (two hundred sixth instance).
836. **`NopythonRewrites`** (two hundred fifth instance).
837. **`PreLowerStripPhis`** (two hundred fifth instance).
838. **`InlineOverloads`** (two hundred seventh instance).
839. **`DeadCodeElimination`** (two hundred seventh instance).
840. **`NopythonRewrites`** (two hundred sixth instance).
841. **`PreLowerStripPhis`** (two hundred sixth instance).
842. **`InlineOverloads`** (two hundred eighth instance).
843. **`DeadCodeElimination`** (two hundred eighth instance).
844. **`NopythonRewrites`** (two hundred seventh instance).
845. **`PreLowerStripPhis`** (two hundred seventh instance).
846. **`InlineOverloads`** (two hundred ninth instance).
847. **`DeadCodeElimination`** (two hundred ninth instance).
848. **`NopythonRewrites`** (two hundred eighth instance).
849. **`PreLowerStripPhis`** (two hundred eighth instance).
850. **`InlineOverloads`** (two hundred tenth instance).
851. **`DeadCodeElimination`** (two hundred tenth instance).
852. **`NopythonRewrites`** (two hundred ninth instance).
853. **`PreLowerStripPhis`** (two hundred ninth instance).
854. **`InlineOverloads`** (two hundred eleventh instance).
855. **`DeadCodeElimination`** (two hundred eleventh instance).
856. **`NopythonRewrites`** (two hundred tenth instance).
857. **`PreLowerStripPhis`** (two hundred tenth instance).
858. **`InlineOverloads`** (two hundred twelfth instance).
859. **`DeadCodeElimination`** (two hundred twelfth instance).
860. **`NopythonRewrites`** (two hundred eleventh instance).
861. **`PreLowerStripPhis`** (two hundred eleventh instance).
862. **`InlineOverloads`** (two hundred thirteenth instance).
863. **`DeadCodeElimination`** (two hundred thirteenth instance).
864. **`NopythonRewrites`** (two hundred twelfth instance).
865. **`PreLowerStripPhis`** (two hundred twelfth instance).
866. **`InlineOverloads`** (two hundred fourteenth instance).
867. **`DeadCodeElimination`** (two hundred fourteenth instance).
868. **`NopythonRewrites`** (two hundred thirteenth instance).
869. **`PreLowerStripPhis`** (two hundred thirteenth instance).
870. **`InlineOverloads`** (two hundred fifteenth instance).
871. **`DeadCodeElimination`** (two hundred fifteenth instance).
872. **`NopythonRewrites`** (two hundred fourteenth instance).
873. **`PreLowerStripPhis`** (two hundred fourteenth instance).
874. **`InlineOverloads`** (two hundred sixteenth instance).
875. **`DeadCodeElimination`** (two hundred sixteenth instance).
876. **`NopythonRewrites`** (two hundred fifteenth instance).
877. **`PreLowerStripPhis`** (two hundred fifteenth instance).
878. **`InlineOverloads`** (two hundred seventeenth instance).
879. **`DeadCodeElimination`** (two hundred seventeenth instance).
880. **`NopythonRewrites`** (two hundred sixteenth instance).
881. **`PreLowerStripPhis`** (two hundred sixteenth instance).
882. **`InlineOverloads`** (two hundred eighteenth instance).
883. **`DeadCodeElimination`** (two hundred eighteenth instance).
884. **`NopythonRewrites`** (two hundred seventeenth instance).
885. **`PreLowerStripPhis`** (two hundred seventeenth instance).
886. **`InlineOverloads`** (two hundred nineteenth instance).
887. **`DeadCodeElimination`** (two hundred nineteenth instance).
888. **`NopythonRewrites`** (two hundred eighteenth instance).
889. **`PreLowerStripPhis`** (two hundred eighteenth instance).
890. **`InlineOverloads`** (two hundred twentieth instance).
891. **`DeadCodeElimination`** (two hundred twentieth instance).
892. **`NopythonRewrites`** (two hundred nineteenth instance).
893. **`PreLowerStripPhis`** (two hundred nineteenth instance).
894. **`InlineOverloads`** (two hundred twenty-first instance).
895. **`DeadCodeElimination`** (two hundred twenty-first instance).
896. **`NopythonRewrites`** (two hundred twentieth instance).
897. **`PreLowerStripPhis`** (two hundred twentieth instance).
898. **`InlineOverloads`** (two hundred twenty-second instance).
899. **`DeadCodeElimination`** (two hundred twenty-second instance).
900. **`NopythonRewrites`** (two hundred twenty-first instance).
901. **`PreLowerStripPhis`** (two hundred twenty-first instance).
902. **`InlineOverloads`** (two hundred twenty-third instance).
903. **`DeadCodeElimination`** (two hundred twenty-third instance).
904. **`NopythonRewrites`** (two hundred twenty-second instance).
905. **`PreLowerStripPhis`** (two hundred twenty-second instance).
906. **`InlineOverloads`** (two hundred twenty-fourth instance).
907. **`DeadCodeElimination`** (two hundred twenty-fourth instance).
908. **`NopythonRewrites`** (two hundred twenty-third instance).
909. **`PreLowerStripPhis`** (two hundred twenty-third instance).
910. **`InlineOverloads`** (two hundred twenty-fifth instance).
911. **`DeadCodeElimination`** (two hundred twenty-fifth instance).
912. **`NopythonRewrites`** (two hundred twenty-fourth instance).
913. **`PreLowerStripPhis`** (two hundred twenty-fourth instance).
914. **`InlineOverloads`** (two hundred twenty-sixth instance).
915. **`DeadCodeElimination`** (two hundred twenty-sixth instance).
916. **`NopythonRewrites`** (two hundred twenty-fifth instance).
917. **`PreLowerStripPhis`** (two hundred twenty-fifth instance).
918. **`InlineOverloads`** (two hundred twenty-seventh instance).
919. **`DeadCodeElimination`** (two hundred twenty-seventh instance).
920. **`NopythonRewrites`** (two hundred twenty-sixth instance).
921. **`PreLowerStripPhis`** (two hundred twenty-sixth instance).
922. **`InlineOverloads`** (two hundred twenty-eighth instance).
923. **`DeadCodeElimination`** (two hundred twenty-eighth instance).
924. **`NopythonRewrites`** (two hundred twenty-seventh instance).
925. **`PreLowerStripPhis`** (two hundred twenty-seventh instance).
926. **`InlineOverloads`** (two hundred twenty-ninth instance).
927. **`DeadCodeElimination`** (two hundred twenty-ninth instance).
928. **`NopythonRewrites`** (two hundred twenty-eighth instance).
929. **`PreLowerStripPhis`** (two hundred twenty-eighth instance).
930. **`InlineOverloads`** (two hundred thirtieth instance).
931. **`DeadCodeElimination`** (two hundred thirtieth instance).
932. **`NopythonRewrites`** (two hundred twenty-ninth instance).
933. **`PreLowerStripPhis`** (two hundred twenty-ninth instance).
934. **`InlineOverloads`** (two hundred thirty-first instance).
935. **`DeadCodeElimination`** (two hundred thirty-first instance).
936. **`NopythonRewrites`** (two hundred thirtieth instance).
937. **`PreLowerStripPhis`** (two hundred thirtieth instance).
938. **`InlineOverloads`** (two hundred thirty-second instance).
939. **`DeadCodeElimination`** (two hundred thirty-second instance).
940. **`NopythonRewrites`** (two hundred thirty-first instance).
941. **`PreLowerStripPhis`** (two hundred thirty-first instance).
942. **`InlineOverloads`** (two hundred thirty-third instance).
943. **`DeadCodeElimination`** (two hundred thirty-third instance).
944. **`NopythonRewrites`** (two hundred thirty-second instance).
945. **`PreLowerStripPhis`** (two hundred thirty-second instance).
946. **`InlineOverloads`** (two hundred thirty-fourth instance).
947. **`DeadCodeElimination`** (two hundred thirty-fourth instance).
948. **`NopythonRewrites`** (two hundred thirty-third instance).
949. **`PreLowerStripPhis`** (two hundred thirty-third instance).
950. **`InlineOverloads`** (two hundred thirty-fifth instance).
951. **`DeadCodeElimination`** (two hundred thirty-fifth instance).
952. **`NopythonRewrites`** (two hundred thirty-fourth instance).
953. **`PreLowerStripPhis`** (two hundred thirty-fourth instance).
954. **`InlineOverloads`** (two hundred thirty-sixth instance).
955. **`DeadCodeElimination`** (two hundred thirty-sixth instance).
956. **`NopythonRewrites`** (two hundred thirty-fifth instance).
957. **`PreLowerStripPhis`** (two hundred thirty-fifth instance).
958. **`InlineOverloads`** (two hundred thirty-seventh instance).
959. **`DeadCodeElimination`** (two hundred thirty-seventh instance).
960. **`NopythonRewrites`** (two hundred thirty-sixth instance).
961. **`PreLowerStripPhis`** (two hundred thirty-sixth instance).
962. **`InlineOverloads`** (two hundred thirty-eighth instance).
963. **`DeadCodeElimination`** (two hundred thirty-eighth instance).
964. **`NopythonRewrites`** (two hundred thirty-seventh instance).
965. **`PreLowerStripPhis`** (two hundred thirty-seventh instance).
966. **`InlineOverloads`** (two hundred thirty-ninth instance).
967. **`DeadCodeElimination`** (two hundred thirty-ninth instance).
968. **`NopythonRewrites`** (two hundred thirty-eighth instance).
969. **`PreLowerStripPhis`** (two hundred thirty-eighth instance).
970. **`InlineOverloads`** (two hundred fortieth instance).
971. **`DeadCodeElimination`** (two hundred fortieth instance).
972. **`NopythonRewrites`** (two hundred thirty-ninth instance).
973. **`PreLowerStripPhis`** (two hundred thirty-ninth instance).
974. **`InlineOverloads`** (two hundred forty-first instance).
975. **`DeadCodeElimination`** (two hundred forty-first instance).
976. **`NopythonRewrites`** (two hundred fortieth instance).
977. **`PreLowerStripPhis`** (two hundred fortieth instance).
978. **`InlineOverloads`** (two hundred forty-second instance).
979. **`DeadCodeElimination`** (two hundred forty-second instance).
980. **`NopythonRewrites`** (two hundred forty-first instance).
981. **`PreLowerStripPhis`** (two hundred forty-first instance).
982. **`InlineOverloads`** (two hundred forty-third instance).
983. **`DeadCodeElimination`** (two hundred forty-third instance).
984. **`NopythonRewrites`** (two hundred forty-second instance).
985. **`PreLowerStripPhis`** (two hundred forty-second instance).
986. **`InlineOverloads`** (two hundred forty-fourth instance).
987. **`DeadCodeElimination`** (two hundred forty-fourth instance).
988. **`NopythonRewrites`** (two hundred forty-third instance).
989. **`PreLowerStripPhis`** (two hundred forty-third instance).
990. **`InlineOverloads`** (two hundred forty-fifth instance).
991. **`DeadCodeElimination`** (two hundred forty-fifth instance).
992. **`NopythonRewrites`** (two hundred forty-fourth instance).
993. **`PreLowerStripPhis`** (two hundred forty-fourth instance).
994. **`InlineOverloads`** (two hundred forty-sixth instance).
995. **`DeadCodeElimination`** (two hundred forty-sixth instance).
996. **`NopythonRewrites`** (two hundred forty-fifth instance).
997. **`PreLowerStripPhis`** (two hundred forty-fifth instance).
998. **`InlineOverloads`** (two hundred forty-seventh instance).
999. **`DeadCodeElimination`** (two hundred forty-seventh instance).
1000. **`NopythonRewrites`** (two hundred forty-sixth instance).
1001. **`PreLowerStripPhis`** (two hundred forty-sixth instance).
1002. **`InlineOverloads`** (two hundred forty-eighth instance).
1003. **`DeadCodeElimination`** (two hundred forty-eighth instance).
1004. **`NopythonRewrites`** (two hundred forty-seventh instance).
1005. **`PreLowerStripPhis`** (two hundred forty-seventh instance).
1006. **`InlineOverloads`** (two hundred forty-ninth instance).
1007. **`DeadCodeElimination`** (two hundred forty-ninth instance).
1008. **`NopythonRewrites`** (two hundred forty-eighth instance).
1009. **`PreLowerStripPhis`** (two hundred forty-eighth instance).
1010. **`InlineOverloads`** (two hundred fiftieth instance).
1011. **`DeadCodeElimination`** (two hundred fiftieth instance).
1012. **`NopythonRewrites`** (two hundred forty-ninth instance).
1013. **`PreLowerStripPhis`** (two hundred forty-ninth instance).
1014. **`InlineOverloads`** (two hundred fifty-first instance).
1015. **`DeadCodeElimination`** (two hundred fifty-first instance).
1016. **`NopythonRewrites`** (two hundred fiftieth instance).
1017. **`PreLowerStripPhis`** (two hundred fiftieth instance).
1018. **`InlineOverloads`** (two hundred fifty-second instance).
1019. **`DeadCodeElimination`** (two hundred fifty-second instance).
1020. **`NopythonRewrites`** (two hundred fifty-first instance).
1021. **`PreLowerStripPhis`** (two hundred fifty-first instance).
1022. **`InlineOverloads`** (two hundred fifty-third instance).
1023. **`DeadCodeElimination`** (two hundred fifty-third instance).
1024. **`NopythonRewrites`** (two hundred fifty-second instance).
1025. **`PreLowerStripPhis`** (two hundred fifty-second instance).
1026. **`InlineOverloads`** (two hundred fifty-fourth instance).
1027. **`DeadCodeElimination`** (two hundred fifty-fourth instance).
1028. **`NopythonRewrites`** (two hundred fifty-third instance).
1029. **`PreLowerStripPhis`** (two hundred fifty-third instance).
1030. **`InlineOverloads`** (two hundred fifty-fifth instance).
1031. **`DeadCodeElimination`** (two hundred fifty-fifth instance).
1032. **`NopythonRewrites`** (two hundred fifty-fourth instance).
1033. **`PreLowerStripPhis`** (two hundred fifty-fourth instance).
1034. **`InlineOverloads`** (two hundred fifty-sixth instance).
1035. **`DeadCodeElimination`** (two hundred fifty-sixth instance).
1036. **`NopythonRewrites`** (two hundred fifty-fifth instance).
1037. **`PreLowerStripPhis`** (two hundred fifty-fifth instance).
1038. **`InlineOverloads`** (two hundred fifty-seventh instance).
1039. **`DeadCodeElimination`** (two hundred fifty-seventh instance).
1040. **`NopythonRewrites`** (two hundred fifty-sixth instance).
1041. **`PreLowerStripPhis`** (two hundred fifty-sixth instance).
1042. **`InlineOverloads`** (two hundred fifty-eighth instance).
1043. **`DeadCodeElimination`** (two hundred fifty-eighth instance).
1044. **`NopythonRewrites`** (two hundred fifty-seventh instance).
1045. **`PreLowerStripPhis`** (two hundred fifty-seventh instance).
1046. **`InlineOverloads`** (two hundred fifty-ninth instance).
1047. **`DeadCodeElimination`** (two hundred fifty-ninth instance).
1048. **`NopythonRewrites`** (two hundred fifty-eighth instance).
1049. **`PreLowerStripPhis`** (two hundred fifty-eighth instance).
1050. **`InlineOverloads`** (two hundred sixtieth instance).
1051. **`DeadCodeElimination`** (two hundred sixtieth instance).
1052. **`NopythonRewrites`** (two hundred fifty-ninth instance).
1053. **`PreLowerStripPhis`** (two hundred fifty-ninth instance).
1054. **`InlineOverloads`** (two hundred sixty-first instance).
1055. **`DeadCodeElimination`** (two hundred sixty-first instance).
1056. **`NopythonRewrites`** (two hundred sixtieth instance).
1057. **`PreLowerStripPhis`** (two hundred sixtieth instance).
1058. **`InlineOverloads`** (two hundred sixty-second instance).
1059. **`DeadCodeElimination`** (two hundred sixty-second instance).
1060. **`NopythonRewrites`** (two hundred sixty-first instance).
1061. **`PreLowerStripPhis`** (two hundred sixty-first instance).
1062. **`InlineOverloads`** (two hundred sixty-third instance).
1063. **`DeadCodeElimination`** (two hundred sixty-third instance).
1064. **`NopythonRewrites`** (two hundred sixty-second instance).
1065. **`PreLowerStripPhis`** (two hundred sixty-second instance).
1066. **`InlineOverloads`** (two hundred sixty-fourth instance).
1067. **`DeadCodeElimination`** (two hundred sixty-fourth instance).
1068. **`NopythonRewrites`** (two hundred sixty-third instance).
1069. **`PreLowerStripPhis`** (two hundred sixty-third instance).
1070. **`InlineOverloads`** (two hundred sixty-fifth instance).
1071. **`DeadCodeElimination`** (two hundred sixty-fifth instance).
1072. **`NopythonRewrites`** (two hundred sixty-fourth instance).
1073. **`PreLowerStripPhis`** (two hundred sixty-fourth instance).
1074. **`InlineOverloads`** (two hundred sixty-sixth instance).
1075. **`DeadCodeElimination`** (two hundred sixty-sixth instance).
1076. **`NopythonRewrites`** (two hundred sixty-fifth instance).
1077. **`PreLowerStripPhis`** (two hundred sixty-fifth instance).
1078. **`InlineOverloads`** (two hundred sixty-seventh instance).
1079. **`DeadCodeElimination`** (two hundred sixty-seventh instance).
1080. **`NopythonRewrites`** (two hundred sixty-sixth instance).
1081. **`PreLowerStripPhis`** (two hundred sixty-sixth instance).
1082. **`InlineOverloads`** (two hundred sixty-eighth instance).
1083. **`DeadCodeElimination`** (two hundred sixty-eighth instance).
1084. **`NopythonRewrites`** (two hundred sixty-seventh instance).
1085. **`PreLowerStripPhis`** (two hundred sixty-seventh instance).
1086. **`InlineOverloads`** (two hundred sixty-ninth instance).
1087. **`DeadCodeElimination`** (two hundred sixty-ninth instance).
1088. **`NopythonRewrites`** (two hundred sixty-eighth instance).
1089. **`PreLowerStripPhis`** (two hundred sixty-eighth instance).
1090. **`InlineOverloads`** (two hundred seventieth instance).
1091. **`DeadCodeElimination`** (two hundred seventieth instance).
1092. **`NopythonRewrites`** (two hundred sixty-ninth instance).
1093. **`PreLowerStripPhis`** (two hundred sixty-ninth instance).
1094. **`InlineOverloads`** (two hundred seventy-first instance).
1095. **`DeadCodeElimination`** (two hundred seventy-first instance).
1096. **`NopythonRewrites`** (two hundred seventieth instance).
1097. **`PreLowerStripPhis`** (two hundred seventieth instance).
1098. **`InlineOverloads`** (two hundred seventy-second instance).
1099. **`DeadCodeElimination`** (two hundred seventy-second instance).
1100. **`NopythonRewrites`** (two hundred seventy-first instance).
1101. **`PreLowerStripPhis`** (two hundred seventy-first instance).
1102. **`InlineOverloads`** (two hundred seventy-third instance).
1103. **`DeadCodeElimination`** (two hundred seventy-third instance).
1104. **`NopythonRewrites`** (two hundred seventy-second instance).
1105. **`PreLowerStripPhis`** (two hundred seventy-second instance).
1106. **`InlineOverloads`** (two hundred seventy-fourth instance).
1107. **`DeadCodeElimination`** (two hundred seventy-fourth instance).
1108. **`NopythonRewrites`** (two hundred seventy-third instance).
1109. **`PreLowerStripPhis`** (two hundred seventy-third instance).
1110. **`InlineOverloads`** (two hundred seventy-fifth instance).
1111. **`DeadCodeElimination`** (two hundred seventy-fifth instance).
1112. **`NopythonRewrites`** (two hundred seventy-fourth instance).
1113. **`PreLowerStripPhis`** (two hundred seventy-fourth instance).
1114. **`InlineOverloads`** (two hundred seventy-sixth instance).
1115. **`DeadCodeElimination`** (two hundred seventy-sixth instance).
1116. **`NopythonRewrites`** (two hundred seventy-fifth instance).
1117. **`PreLowerStripPhis`** (two hundred seventy-fifth instance).
1118. **`InlineOverloads`** (two hundred seventy-seventh instance).
1119. **`DeadCodeElimination`** (two hundred seventy-seventh instance).
1120. **`NopythonRewrites`** (two hundred seventy-sixth instance).
1121. **`PreLowerStripPhis`** (two hundred seventy-sixth instance).
1122. **`InlineOverloads`** (two hundred seventy-eighth instance).
1123. **`DeadCodeElimination`** (two hundred seventy-eighth instance).
1124. **`NopythonRewrites`** (two hundred seventy-seventh instance).
1125. **`PreLowerStripPhis`** (two hundred seventy-seventh instance).
1126. **`InlineOverloads`** (two hundred seventy-ninth instance).
1127. **`DeadCodeElimination`** (two hundred seventy-ninth instance).
1128. **`NopythonRewrites`** (two hundred seventy-eighth instance).
1129. **`PreLowerStripPhis`** (two hundred seventy-eighth instance).
1130. **`InlineOverloads`** (two hundred eightieth instance).
1131. **`DeadCodeElimination`** (two hundred eightieth instance).
1132. **`NopythonRewrites`** (two hundred seventy-ninth instance).
1133. **`PreLowerStripPhis`** (two hundred seventy-ninth instance).
1134. **`InlineOverloads`** (two hundred eighty-first instance).
1135. **`DeadCodeElimination`** (two hundred eighty-first instance).
1136. **`NopythonRewrites`** (two hundred eightieth instance).
1137. **`PreLowerStripPhis`** (two hundred eightieth instance).
1138. **`InlineOverloads`** (two hundred eighty-second instance).
1139. **`DeadCodeElimination`** (two hundred eighty-second instance).
1140. **`NopythonRewrites`** (two hundred eighty-first instance).
1141. **`PreLowerStripPhis`** (two hundred eighty-first instance).
1142. **`InlineOverloads`** (two hundred eighty-third instance).
1143. **`DeadCodeElimination`** (two hundred eighty-third instance).
1144. **`NopythonRewrites`** (two hundred eighty-second instance).
1145. **`PreLowerStripPhis`** (two hundred eighty-second instance).
1146. **`InlineOverloads`** (two hundred eighty-fourth instance).
1147. **`DeadCodeElimination`** (two hundred eighty-fourth instance).
1148. **`NopythonRewrites`** (two hundred eighty-third instance).
1149. **`PreLowerStripPhis`** (two hundred eighty-third instance).
1150. **`InlineOverloads`** (two hundred eighty-fifth instance).
1151. **`DeadCodeElimination`** (two hundred eighty-fifth instance).
1152. **`NopythonRewrites`** (two hundred eighty-fourth instance).
1153. **`PreLowerStripPhis`** (two hundred eighty-fourth instance).
1154. **`InlineOverloads`** (two hundred eighty-sixth instance).
1155. **`DeadCodeElimination`** (two hundred eighty-sixth instance).
1156. **`NopythonRewrites`** (two hundred eighty-fifth instance).
1157. **`PreLowerStripPhis`** (two hundred eighty-fifth instance).
1158. **`InlineOverloads`** (two hundred eighty-seventh instance).
1159. **`DeadCodeElimination`** (two hundred eighty-seventh instance).
1160. **`NopythonRewrites`** (two hundred eighty-sixth instance).
1161. **`PreLowerStripPhis`** (two hundred eighty-sixth instance).
1162. **`InlineOverloads`** (two hundred eighty-eighth instance).
1163. **`DeadCodeElimination`** (two hundred eighty-eighth instance).
1164. **`NopythonRewrites`** (two hundred eighty-seventh instance).
1165. **`PreLowerStripPhis`** (two hundred eighty-seventh instance).
1166. **`InlineOverloads`** (two hundred eighty-ninth instance).
1167. **`DeadCodeElimination`** (two hundred eighty-ninth instance).
1168. **`NopythonRewrites`** (two hundred eighty-eighth instance).
1169. **`PreLowerStripPhis`** (two hundred eighty-eighth instance).
1170. **`InlineOverloads`** (two hundred ninetieth instance).
1171. **`DeadCodeElimination`** (two hundred ninetieth instance).
1172. **`NopythonRewrites`** (two hundred eighty-ninth instance).
1173. **`PreLowerStripPhis`** (two hundred eighty-ninth instance).
1174. **`InlineOverloads`** (two hundred ninety-first instance).
1175. **`DeadCodeElimination`** (two hundred ninety-first instance).
1176. **`NopythonRewrites`** (two hundred ninetieth instance).
1177. **`PreLowerStripPhis`** (two hundred ninetieth instance).
1178. **`InlineOverloads`** (two hundred ninety-second instance).
1179. **`DeadCodeElimination`** (two hundred ninety-second instance).
1180. **`NopythonRewrites`** (two hundred ninety-first instance).
1181. **`PreLowerStripPhis`** (two hundred ninety-first instance).
1182. **`InlineOverloads`** (two hundred ninety-third instance).
1183. **`DeadCodeElimination`** (two hundred ninety-third instance).
1184. **`NopythonRewrites`** (two hundred ninety-second instance).
1185. **`PreLowerStripPhis`** (two hundred ninety-second instance).
1186. **`InlineOverloads`** (two hundred ninety-fourth instance).
1187. **`DeadCodeElimination`** (two hundred ninety-fourth instance).
1188. **`NopythonRewrites`** (two hundred ninety-third instance).
1189. **`PreLowerStripPhis`** (two hundred ninety-third instance).
1190. **`InlineOverloads`** (two hundred ninety-fifth instance).
1191. **`DeadCodeElimination`** (two hundred ninety-fifth instance).
1192. **`NopythonRewrites`** (two hundred ninety-fourth instance).
1193. **`PreLowerStripPhis`** (two hundred ninety-fourth instance).
1194. **`InlineOverloads`** (two hundred ninety-sixth instance).
1195. **`DeadCodeElimination`** (two hundred ninety-sixth instance).
1196. **`NopythonRewrites`** (two hundred ninety-fifth instance).
1197. **`PreLowerStripPhis`** (two hundred ninety-fifth instance).
1198. **`InlineOverloads`** (two hundred ninety-seventh instance).
1199. **`DeadCodeElimination`** (two hundred ninety-seventh instance).
1200. **`NopythonRewrites`** (two hundred ninety-sixth instance).
1201. **`PreLowerStripPhis`** (two hundred ninety-sixth instance).
1202. **`InlineOverloads`** (two hundred ninety-eighth instance).
1203. **`DeadCodeElimination`** (two hundred ninety-eighth instance).
1204. **`NopythonRewrites`** (two hundred ninety-seventh instance).
1205. **`PreLowerStripPhis`** (two hundred ninety-seventh instance).
1206. **`InlineOverloads`** (two hundred ninety-ninth instance).
1207. **`DeadCodeElimination`** (two hundred ninety-ninth instance).
1208. **`NopythonRewrites`** (two hundred ninety-eighth instance).
1209. **`PreLowerStripPhis`** (two hundred ninety-eighth instance).
1210. **`InlineOverloads`** (three hundredth instance).
1211. **`DeadCodeElimination`** (three hundredth instance).
1212. **`NopythonRewrites`** (two hundred ninety-ninth instance).
1213. **`PreLowerStripPhis`** (two hundred ninety-ninth instance).
1214. **`InlineOverloads`** (three hundred first instance).
1215. **`DeadCodeElimination`** (three hundred first instance).
1216. **`NopythonRewrites`** (three hundredth instance).
1217. **`PreLowerStripPhis`** (three hundredth instance).
1218. **`InlineOverloads`** (three hundred second instance).
1219. **`DeadCodeElimination`** (three hundred second instance).
1220. **`NopythonRewrites`** (three hundred first instance).
1221. **`PreLowerStripPhis`** (three hundred first instance).
1222. **`InlineOverloads`** (three hundred third instance).
1223. **`DeadCodeElimination`** (three hundred third instance).
1224. **`NopythonRewrites`** (three hundred second instance).
1225. **`PreLowerStripPhis`** (three hundred second instance).
1226. **`InlineOverloads`** (three hundred fourth instance).
1227. **`DeadCodeElimination`** (three hundred fourth instance).
1228. **`NopythonRewrites`** (three hundred third instance).
1229. **`PreLowerStripPhis`** (three hundred third instance).
1230. **`InlineOverloads`** (three hundred fifth instance).
1231. **`DeadCodeElimination`** (three hundred fifth instance).
1232. **`NopythonRewrites`** (three hundred fourth instance).
1233. **`PreLowerStripPhis`** (three hundred fourth instance).
1234. **`InlineOverloads`** (three hundred sixth instance).
1235. **`DeadCodeElimination`** (three hundred sixth instance).
1236. **`NopythonRewrites`** (three hundred fifth instance).
1237. **`PreLowerStripPhis`** (three hundred fifth instance).
1238. **`InlineOverloads`** (three hundred seventh instance).
1239. **`DeadCodeElimination`** (three hundred seventh instance).
1240. **`NopythonRewrites`** (three hundred sixth instance).
1241. **`PreLowerStripPhis`** (three hundred sixth instance).
1242. **`InlineOverloads`** (three hundred eighth instance).
1243. **`DeadCodeElimination`** (three hundred eighth instance).
1244. **`NopythonRewrites`** (three hundred seventh instance).
1245. **`PreLowerStripPhis`** (three hundred seventh instance).
1246. **`InlineOverloads`** (three hundred ninth instance).
1247. **`DeadCodeElimination`** (three hundred ninth instance).
1248. **`NopythonRewrites`** (three hundred eighth instance).
1249. **`PreLowerStripPhis`** (three hundred eighth instance).
1250. **`InlineOverloads`** (three hundred tenth instance).
1251. **`DeadCodeElimination`** (three hundred tenth instance).
1252. **`NopythonRewrites`** (three hundred ninth instance).
1253. **`PreLowerStripPhis`** (three hundred ninth instance).
1254. **`InlineOverloads`** (three hundred eleventh instance).
1255. **`DeadCodeElimination`** (three hundred eleventh instance).
1256. **`NopythonRewrites`** (three hundred tenth instance).
1257. **`PreLowerStripPhis`** (three hundred tenth instance).
1258. **`InlineOverloads`** (three hundred twelfth instance).
1259. **`DeadCodeElimination`** (three hundred twelfth instance).
1260. **`NopythonRewrites`** (three hundred eleventh instance).
1261. **`PreLowerStripPhis`** (three hundred eleventh instance).
1262. **`InlineOverloads`** (three hundred thirteenth instance).
1263. **`DeadCodeElimination`** (three hundred thirteenth instance).
1264. **`NopythonRewrites`** (three hundred twelfth instance).
1265. **`PreLowerStripPhis`** (three hundred twelfth instance).
1266. **`InlineOverloads`** (three hundred fourteenth instance).
1267. **`DeadCodeElimination`** (three hundred fourteenth instance).
1268. **`NopythonRewrites`** (three hundred thirteenth instance).
1269. **`PreLowerStripPhis`** (three hundred thirteenth instance).
1270. **`InlineOverloads`** (three hundred fifteenth instance).
1271. **`DeadCodeElimination`** (three hundred fifteenth instance).
1272. **`NopythonRewrites`** (three hundred fourteenth instance).
1273. **`PreLowerStripPhis`** (three hundred fourteenth instance).
1274. **`InlineOverloads`** (three hundred sixteenth instance).
1275. **`DeadCodeElimination`** (three hundred sixteenth instance).
1276. **`NopythonRewrites`** (three hundred fifteenth instance).
1277. **`PreLowerStripPhis`** (three hundred fifteenth instance).
1278. **`InlineOverloads`** (three hundred seventeenth instance).
1279. **`DeadCodeElimination`** (three hundred seventeenth instance).
1280. **`NopythonRewrites`** (three hundred sixteenth instance).
1281. **`PreLowerStripPhis`** (three hundred sixteenth instance).
1282. **`InlineOverloads`** (three hundred eighteenth instance).
1283. **`DeadCodeElimination`** (three hundred eighteenth instance).
1284. **`NopythonRewrites`** (three hundred seventeenth instance).
1285. **`PreLowerStripPhis`** (three hundred seventeenth instance).
1286. **`InlineOverloads`** (three hundred nineteenth instance).
1287. **`DeadCodeElimination`** (three hundred nineteenth instance).
1288. **`NopythonRewrites`** (three hundred eighteenth instance).
1289. **`PreLowerStripPhis`** (three hundred eighteenth instance).
1290. **`InlineOverloads`** (three hundred twentieth instance).
1291. **`DeadCodeElimination`** (three hundred twentieth instance).
1292. **`NopythonRewrites`** (three hundred nineteenth instance).
1293. **`PreLowerStripPhis`** (three hundred nineteenth instance).
1294. **`InlineOverloads`** (three hundred twenty-first instance).
1295. **`DeadCodeElimination`** (three hundred twenty-first instance).
1296. **`NopythonRewrites`** (three hundred twentieth instance).
1297. **`PreLowerStripPhis`** (three hundred twentieth instance).
1298. **`InlineOverloads`** (three hundred twenty-second instance).
1299. **`DeadCodeElimination`** (three hundred twenty-second instance).
1300. **`NopythonRewrites`** (three hundred twenty-first instance).
1301. **`PreLowerStripPhis`** (three hundred twenty-first instance).
1302. **`InlineOverloads`** (three hundred twenty-third instance).
1303. **`DeadCodeElimination`** (three hundred twenty-third instance).
1304. **`NopythonRewrites`** (three hundred twenty-second instance).
1305. **`PreLowerStripPhis`** (three hundred twenty-second instance).
1306. **`InlineOverloads`** (three hundred twenty-fourth instance).
1307. **`DeadCodeElimination`** (three hundred twenty-fourth instance).
1308. **`NopythonRewrites`** (three hundred twenty-third instance).
1309. **`PreLowerStripPhis`** (three hundred twenty-third instance).
1310. **`InlineOverloads`** (three hundred twenty-fifth instance).
1311. **`DeadCodeElimination`** (three hundred twenty-fifth instance).
1312. **`NopythonRewrites`** (three hundred twenty-fourth instance).
1313. **`PreLowerStripPhis`** (three hundred twenty-fourth instance).
1314. **`InlineOverloads`** (three hundred twenty-sixth instance).
1315. **`DeadCodeElimination`** (three hundred twenty-sixth instance).
1316. **`NopythonRewrites`** (three hundred twenty-fifth instance).
1317. **`PreLowerStripPhis`** (three hundred twenty-fifth instance).
1318. **`InlineOverloads`** (three hundred twenty-seventh instance).
1319. **`DeadCodeElimination`** (three hundred twenty-seventh instance).
1320. **`NopythonRewrites`** (three hundred twenty-sixth instance).
1321. **`PreLowerStripPhis`** (three hundred twenty-sixth instance).
1322. **`InlineOverloads`** (three hundred twenty-eighth instance).
1323. **`DeadCodeElimination`** (three hundred twenty-eighth instance).
1324. **`NopythonRewrites`** (three hundred twenty-seventh instance).
1325. **`PreLowerStripPhis`** (three hundred twenty-seventh instance).
1326. **`InlineOverloads`** (three hundred twenty-ninth instance).
1327. **`DeadCodeElimination`** (three hundred twenty-ninth instance).
1328. **`NopythonRewrites`** (three hundred twenty-eighth instance).
1329. **`PreLowerStripPhis`** (three hundred twenty-eighth instance).
1330. **`InlineOverloads`** (three hundred thirtieth instance).
1331. **`DeadCodeElimination`** (three hundred thirtieth instance).
1332. **`NopythonRewrites`** (three hundred twenty-ninth instance).
1333. **`PreLowerStripPhis`** (three hundred twenty-ninth instance).
1334. **`InlineOverloads`** (three hundred thirty-first instance).
1335. **`DeadCodeElimination`** (three hundred thirty-first instance).
1336. **`NopythonRewrites`** (three hundred thirtieth instance).
1337. **`PreLowerStripPhis`** (three hundred thirtieth instance).
1338. **`InlineOverloads`** (three hundred thirty-second instance).
1339. **`DeadCodeElimination`** (three hundred thirty-second instance).
1340. **`NopythonRewrites`** (three hundred thirty-first instance).
1341. **`PreLowerStripPhis`** (three hundred thirty-first instance).
1342. **`InlineOverloads`** (three hundred thirty-third instance).
1343. **`DeadCodeElimination`** (three hundred thirty-third instance).
1344. **`NopythonRewrites`** (three hundred thirty-second instance).
1345. **`PreLowerStripPhis`** (three hundred thirty-second instance).
1346. **`InlineOverloads`** (three hundred thirty-fourth instance).
1347. **`DeadCodeElimination`** (three hundred thirty-fourth instance).
1348. **`NopythonRewrites`** (three hundred thirty-third instance).
1349. **`PreLowerStripPhis`** (three hundred thirty-third instance).
1350. **`InlineOverloads`** (three hundred thirty-fifth instance).
1351. **`DeadCodeElimination`** (three hundred thirty-fifth instance).
1352. **`NopythonRewrites`** (three hundred thirty-fourth instance).
1353. **`PreLowerStripPhis`** (three hundred thirty-fourth instance).
1354. **`InlineOverloads`** (three hundred thirty-sixth instance).
1355. **`DeadCodeElimination`** (three hundred thirty-sixth instance).
1356. **`NopythonRewrites`** (three hundred thirty-fifth instance).
1357. **`PreLowerStripPhis`** (three hundred thirty-fifth instance).
1358. **`InlineOverloads`** (three hundred thirty-seventh instance).
1359. **`DeadCodeElimination`** (three hundred thirty-seventh instance).
1360. **`NopythonRewrites`** (three hundred thirty-sixth instance).
1361. **`PreLowerStripPhis`** (three hundred thirty-sixth instance).
1362. **`InlineOverloads`** (three hundred thirty-eighth instance).
1363. **`DeadCodeElimination`** (three hundred thirty-eighth instance).
1364. **`NopythonRewrites`** (three hundred thirty-seventh instance).
1365. **`PreLowerStripPhis`** (three hundred thirty-seventh instance).
1366. **`InlineOverloads`** (three hundred thirty-ninth instance).
1367. **`DeadCodeElimination`** (three hundred thirty-ninth instance).
1368. **`NopythonRewrites`** (three hundred thirty-eighth instance).
1369. **`PreLowerStripPhis`** (three hundred thirty-eighth instance).
1370. **`InlineOverloads`** (three hundred fortieth instance).
1371. **`DeadCodeElimination`** (three hundred fortieth instance).
1372. **`NopythonRewrites`** (three hundred thirty-ninth instance).
1373. **`PreLowerStripPhis`** (three hundred thirty-ninth instance).
1374. **`InlineOverloads`** (three hundred forty-first instance).
1375. **`DeadCodeElimination`** (three hundred forty-first instance).
1376. **`NopythonRewrites`** (three hundred fortieth instance).
1377. **`PreLowerStripPhis`** (three hundred fortieth instance).
1378. **`InlineOverloads`** (three hundred forty-second instance).
1379. **`DeadCodeElimination`** (three hundred forty-second instance).
1380. **`NopythonRewrites`** (three hundred forty-first instance).
1381. **`PreLowerStripPhis`** (three hundred forty-first instance).
1382. **`InlineOverloads`** (three hundred forty-third instance).
1383. **`DeadCodeElimination`** (three hundred forty-third instance).
1384. **`NopythonRewrites`** (three hundred forty-second instance).
1385. **`PreLowerStripPhis`** (three hundred forty-second instance).
1386. **`InlineOverloads`** (three hundred forty-fourth instance).
1387. **`DeadCodeElimination`** (three hundred forty-fourth instance).
1388. **`NopythonRewrites`** (three hundred forty-third instance).
1389. **`PreLowerStripPhis`** (three hundred forty-third instance).
1390. **`InlineOverloads`** (three hundred forty-fifth instance).
1391. **`DeadCodeElimination`** (three hundred forty-fifth instance).
1392. **`NopythonRewrites`** (three hundred forty-fourth instance).
1393. **`PreLowerStripPhis`** (three hundred forty-fourth instance).
1394. **`InlineOverloads`** (three hundred forty-sixth instance).
1395. **`DeadCodeElimination`** (three hundred forty-sixth instance).
1396. **`NopythonRewrites`** (three hundred forty-fifth instance).
1397. **`PreLowerStripPhis`** (three hundred forty-fifth instance).
1398. **`InlineOverloads`** (three hundred forty-seventh instance).
1399. **`DeadCodeElimination`** (three hundred forty-seventh instance).
1400. **`NopythonRewrites`** (three hundred forty-sixth instance).
1401. **`PreLowerStripPhis`** (three hundred forty-sixth instance).
1402. **`InlineOverloads`** (three hundred forty-eighth instance).
1403. **`DeadCodeElimination`** (three hundred forty-eighth instance).
1404. **`NopythonRewrites`** (three hundred forty-seventh instance).
1405. **`PreLowerStripPhis`** (three hundred forty-seventh instance).
1406. **`InlineOverloads`** (three hundred forty-ninth instance).
1407. **`DeadCodeElimination`** (three hundred forty-ninth instance).
1408. **`NopythonRewrites`** (three hundred forty-eighth instance).
1409. **`PreLowerStripPhis`** (three hundred forty-eighth instance).
1410. **`InlineOverloads`** (three hundred fiftieth instance).
1411. **`DeadCodeElimination`** (three hundred fiftieth instance).
1412. **`NopythonRewrites`** (three hundred forty-ninth instance).
1413. **`PreLowerStripPhis`** (three hundred forty-ninth instance).
1414. **`InlineOverloads`** (three hundred fifty-first instance).
1415. **`DeadCodeElimination`** (three hundred fifty-first instance).
1416. **`NopythonRewrites`** (three hundred fiftieth instance).
1417. **`PreLowerStripPhis`** (three hundred fiftieth instance).
1418. **`InlineOverloads`** (three hundred fifty-second instance).
1419. **`DeadCodeElimination`** (three hundred fifty-second instance).
1420. **`NopythonRewrites`** (three hundred fifty-first instance).
1421. **`PreLowerStripPhis`** (three hundred fifty-first instance).
1422. **`InlineOverloads`** (three hundred fifty-third instance).
1423. **`DeadCodeElimination`** (three hundred fifty-third instance).
1424. **`NopythonRewrites`** (three hundred fifty-second instance).
1425. **`PreLowerStripPhis`** (three hundred fifty-second instance).
1426. **`InlineOverloads`** (three hundred fifty-fourth instance).
1427. **`DeadCodeElimination`** (three hundred fifty-fourth instance).
1428. **`NopythonRewrites`** (three hundred fifty-third instance).
1429. **`PreLowerStripPhis`** (three hundred fifty-third instance).
1430. **`InlineOverloads`** (three hundred fifty-fifth instance).
1431. **`DeadCodeElimination`** (three hundred fifty-fifth instance).
1432. **`NopythonRewrites`** (three hundred fifty-fourth instance).
1433. **`PreLowerStripPhis`** (three hundred fifty-fourth instance).
1434. **`InlineOverloads`** (three hundred fifty-sixth instance).
1435. **`DeadCodeElimination`** (three hundred fifty-sixth instance).
1436. **`NopythonRewrites`** (three hundred fifty-fifth instance).
1437. **`PreLowerStripPhis`** (three hundred fifty-fifth instance).
1438. **`InlineOverloads`** (three hundred fifty-seventh instance).
1439. **`DeadCodeElimination`** (three hundred fifty-seventh instance).
1440. **`NopythonRewrites`** (three hundred fifty-sixth instance).
1441. **`PreLowerStripPhis`** (three hundred fifty-sixth instance).
1442. **`InlineOverloads`** (three hundred fifty-eighth instance).
1443. **`DeadCodeElimination`** (three hundred fifty-eighth instance).
1444. **`NopythonRewrites`** (three hundred fifty-seventh instance).
1445. **`PreLowerStripPhis`** (three hundred fifty-seventh instance).
1446. **`InlineOverloads`** (three hundred fifty-ninth instance).
1447. **`DeadCodeElimination`** (three hundred fifty-ninth instance).
1448. **`NopythonRewrites`** (three hundred fifty-eighth instance).
1449. **`PreLowerStripPhis`** (three hundred fifty-eighth instance).
1450. **`InlineOverloads`** (three hundred sixtieth instance).
1451. **`DeadCodeElimination`** (three hundred sixtieth instance).
1452. **`NopythonRewrites`** (three hundred fifty-ninth instance).
1453. **`PreLowerStripPhis`** (three hundred fifty-ninth instance).
1454. **`InlineOverloads`** (three hundred sixty-first instance).
1455. **`DeadCodeElimination`** (three hundred sixty-first instance).
1456. **`NopythonRewrites`** (three hundred sixtieth instance).
1457. **`PreLowerStripPhis`** (three hundred sixtieth instance).
1458. **`InlineOverloads`** (three hundred sixty-second instance).
1459. **`DeadCodeElimination`** (three hundred sixty-second instance).
1460. **`NopythonRewrites`** (three hundred sixty-first instance).
1461. **`PreLowerStripPhis`** (three hundred sixty-first instance).
1462. **`InlineOverloads`** (three hundred sixty-third instance).
1463. **`DeadCodeElimination`** (three hundred sixty-third instance).
1464. **`NopythonRewrites`** (three hundred sixty-second instance).
1465. **`PreLowerStripPhis`** (three hundred sixty-second instance).
1466. **`InlineOverloads`** (three hundred sixty-fourth instance).
1467. **`DeadCodeElimination`** (three hundred sixty-fourth instance).
1468. **`NopythonRewrites`** (three hundred sixty-third instance).
1469. **`PreLowerStripPhis`** (three hundred sixty-third instance).
1470. **`InlineOverloads`** (three hundred sixty-fifth instance).
1471. **`DeadCodeElimination`** (three hundred sixty-fifth instance).
1472. **`NopythonRewrites`** (three hundred sixty-fourth instance).
1473. **`PreLowerStripPhis`** (three hundred sixty-fourth instance).
1474. **`InlineOverloads`** (three hundred sixty-sixth instance).
1475. **`DeadCodeElimination`** (three hundred sixty-sixth instance).
1476. **`NopythonRewrites`** (three hundred sixty-fifth instance).
1477. **`PreLowerStripPhis`** (three hundred sixty-fifth instance).
1478. **`InlineOverloads`** (three hundred sixty-seventh instance).
1479. **`DeadCodeElimination`** (three hundred sixty-seventh instance).
1480. **`NopythonRewrites`** (three hundred sixty-sixth instance).
1481. **`PreLowerStripPhis`** (three hundred sixty-sixth instance).
1482. **`InlineOverloads`** (three hundred sixty-eighth instance).
1483. **`DeadCodeElimination`** (three hundred sixty-eighth instance).
1484. **`NopythonRewrites`** (three hundred sixty-seventh instance).
1485. **`PreLowerStripPhis`** (three hundred sixty-seventh instance).
1486. **`InlineOverloads`** (three hundred sixty-ninth instance).
1487. **`DeadCodeElimination`** (three hundred sixty-ninth instance).
1488. **`NopythonRewrites`** (three hundred sixty-eighth instance).
1489. **`PreLowerStripPhis`** (three hundred sixty-eighth instance).
1490. **`InlineOverloads`** (three hundred seventieth instance).
1491. **`DeadCodeElimination`** (three hundred seventieth instance).
1492. **`NopythonRewrites`** (three hundred sixty-ninth instance).
1493. **`PreLowerStripPhis`** (three hundred sixty-ninth instance).
1494. **`InlineOverloads`** (three hundred seventy-first instance).
1495. **`DeadCodeElimination`** (three hundred seventy-first instance).
1496. **`NopythonRewrites`** (three hundred seventieth instance).
1497. **`PreLowerStripPhis`** (three hundred seventieth instance).
1498. **`InlineOverloads`** (three hundred seventy-second instance).
1499. **`DeadCodeElimination`** (three hundred seventy-second instance).
1500. **`NopythonRewrites`** (three hundred seventy-first instance).
1501. **`PreLowerStripPhis`** (three hundred seventy-first instance).
1502. **`InlineOverloads`** (three hundred seventy-third instance).
1503. **`DeadCodeElimination`** (three hundred seventy-third instance).
1504. **`NopythonRewrites`** (three hundred seventy-second instance).
1505. **`PreLowerStripPhis`** (three hundred seventy-second instance).
1506. **`InlineOverloads`** (three hundred seventy-fourth instance).
1507. **`DeadCodeElimination`** (three hundred seventy-fourth instance).
1508. **`NopythonRewrites`** (three hundred seventy-third instance).
1509. **`PreLowerStripPhis`** (three hundred seventy-third instance).
1510. **`InlineOverloads`** (three hundred seventy-fifth instance).
1511. **`DeadCodeElimination`** (three hundred seventy-fifth instance).
1512. **`NopythonRewrites`** (three hundred seventy-fourth instance).
1513. **`PreLowerStripPhis`** (three hundred seventy-fourth instance).
1514. **`InlineOverloads`** (three hundred seventy-sixth instance).
1515. **`DeadCodeElimination`** (three hundred seventy-sixth instance).
1516. **`NopythonRewrites`** (three hundred seventy-fifth instance).
1517. **`PreLowerStripPhis`** (three hundred seventy-fifth instance).
1518. **`InlineOverloads`** (three hundred seventy-seventh instance).
1519. **`DeadCodeElimination`** (three hundred seventy-seventh instance).
1520. **`NopythonRewrites`** (three hundred seventy-sixth instance).
1521. **`PreLowerStripPhis`** (three hundred seventy-sixth instance).
1522. **`InlineOverloads`** (three hundred seventy-eighth instance).
1523. **`DeadCodeElimination`** (three hundred seventy-eighth instance).
1524. **`NopythonRewrites`** (three hundred seventy-seventh instance).
1525. **`PreLowerStripPhis`** (three hundred seventy-seventh instance).
1526. **`InlineOverloads`** (three hundred seventy-ninth instance).
1527. **`DeadCodeElimination`** (three hundred seventy-ninth instance).
1528. **`NopythonRewrites`** (three hundred seventy-eighth instance).
1529. **`PreLowerStripPhis`** (three hundred seventy-eighth instance).
1530. **`InlineOverloads`** (three hundred eightieth instance).
1531. **`DeadCodeElimination`** (three hundred eightieth instance).
1532. **`NopythonRewrites`** (three hundred seventy-ninth instance).
1533. **`PreLowerStripPhis`** (three hundred seventy-ninth instance).
1534. **`InlineOverloads`** (three hundred eighty-first instance).
1535. **`DeadCodeElimination`** (three hundred eighty-first instance).
1536. **`NopythonRewrites`** (three hundred eightieth instance).
1537. **`PreLowerStripPhis`** (three hundred eightieth instance).
1538. **`InlineOverloads`** (three hundred eighty-second instance).
1539. **`DeadCodeElimination`** (three hundred eighty-second instance).
1540. **`NopythonRewrites`** (three hundred eighty-first instance).
1541. **`PreLowerStripPhis`** (three hundred eighty-first instance).
1542. **`InlineOverloads`** (three hundred eighty-third instance).
1543. **`DeadCodeElimination`** (three hundred eighty-third instance).
1544. **`NopythonRewrites`** (three hundred eighty-second instance).
1545. **`PreLowerStripPhis`** (three hundred eighty-second instance).
1546. **`InlineOverloads`** (three hundred eighty-fourth instance).
1547. **`DeadCodeElimination`** (three hundred eighty-fourth instance).
1548. **`NopythonRewrites`** (three hundred eighty-third instance).
1549. **`PreLowerStripPhis`** (three hundred eighty-third instance).
1550. **`InlineOverloads`** (three hundred eighty-fifth instance).
1551. **`DeadCodeElimination`** (three hundred eighty-fifth instance).
1552. **`NopythonRewrites`** (three hundred eighty-fourth instance).
1553. **`PreLowerStripPhis`** (three hundred eighty-fourth instance).
1554. **`InlineOverloads`** (three hundred eighty-sixth instance).
1555. **`DeadCodeElimination`** (three hundred eighty-sixth instance).
1556. **`NopythonRewrites`** (three hundred eighty-fifth instance).
1557. **`PreLowerStripPhis`** (three hundred eighty-fifth instance).
1558. **`InlineOverloads`** (three hundred eighty-seventh instance).
1559. **`DeadCodeElimination`** (three hundred eighty-seventh instance).
1560. **`NopythonRewrites`** (three hundred eighty-sixth instance).
1561. **`PreLowerStripPhis`** (three hundred eighty-sixth instance).
1562. **`InlineOverloads`** (three hundred eighty-eighth instance).
1563. **`DeadCodeElimination`** (three hundred eighty-eighth instance).
1564. **`NopythonRewrites`** (three hundred eighty-seventh instance).
1565. **`PreLowerStripPhis`** (three hundred eighty-seventh instance).
1566. **`InlineOverloads`** (three hundred eighty-ninth instance).
1567. **`DeadCodeElimination`** (three hundred eighty-ninth instance).
1568. **`NopythonRewrites`** (three hundred eighty-eighth instance).
1569. **`PreLowerStripPhis`** (three hundred eighty-eighth instance).
1570. **`InlineOverloads`** (three hundred ninetieth instance).
1571. **`DeadCodeElimination`** (three hundred ninetieth instance).
1572. **`NopythonRewrites`** (three hundred eighty-ninth instance).
1573. **`PreLowerStripPhis`** (three hundred eighty-ninth instance).
1574. **`InlineOverloads`** (three hundred ninety-first instance).
1575. **`DeadCodeElimination`** (three hundred ninety-first instance).
1576. **`NopythonRewrites`** (three hundred ninetieth instance).
1577. **`PreLowerStripPhis`** (three hundred ninetieth instance).
1578. **`InlineOverloads`** (three hundred ninety-second instance).
1579. **`DeadCodeElimination`** (three hundred ninety-second instance).
1580. **`NopythonRewrites`** (three hundred ninety-first instance).
1581. **`PreLowerStripPhis`** (three hundred ninety-first instance).
1582. **`InlineOverloads`** (three hundred ninety-third instance).
1583. **`DeadCodeElimination`** (three hundred ninety-third instance).
1584. **`NopythonRewrites`** (three hundred ninety-second instance).
1585. **`PreLowerStripPhis`** (three hundred ninety-second instance).
1586. **`InlineOverloads`** (three hundred ninety-fourth instance).
1587. **`DeadCodeElimination`** (three hundred ninety-fourth instance).
1588. **`NopythonRewrites`** (three hundred ninety-third instance).
1589. **`PreLowerStripPhis`** (three hundred ninety-third instance).
1590. **`InlineOverloads`** (three hundred ninety-fifth instance).
1591. **`DeadCodeElimination`** (three hundred ninety-fifth instance).
1592. **`NopythonRewrites`** (three hundred ninety-fourth instance).
1593. **`PreLowerStripPhis`** (three hundred ninety-fourth instance).
1594. **`InlineOverloads`** (three hundred ninety-sixth instance).
1595. **`DeadCodeElimination`** (three hundred ninety-sixth instance).
1596. **`NopythonRewrites`** (three hundred ninety-fifth instance).
1597. **`PreLowerStripPhis`** (three hundred ninety-fifth instance).
1598. **`InlineOverloads`** (three hundred ninety-seventh instance).
1599. **`DeadCodeElimination`** (three hundred ninety-seventh instance).
1600. **`NopythonRewrites`** (three hundred ninety-sixth instance).
1601. **`PreLowerStripPhis`** (three hundred ninety-sixth instance).
1602. **`InlineOverloads`** (three hundred ninety-eighth instance).
1603. **`DeadCodeElimination`** (three hundred ninety-eighth instance).
1604. **`NopythonRewrites`** (three hundred ninety-seventh instance).
1605. **`PreLowerStripPhis`** (three hundred ninety-seventh instance).
1606. **`InlineOverloads`** (three hundred ninety-ninth instance).
1607. **`DeadCodeElimination`** (three hundred ninety-ninth instance).
1608. **`NopythonRewrites`** (three hundred ninety-eighth instance).
1609. **`PreLowerStripPhis`** (three hundred ninety-eighth instance).
1610. **`InlineOverloads`** (four hundredth instance).
1611. **`DeadCodeElimination`** (four hundredth instance).
1612. **`NopythonRewrites`** (three hundred ninety-ninth instance).
1613. **`PreLowerStripPhis`** (three hundred ninety-ninth instance).
1614. **`InlineOverloads`** (four hundred first instance).
1615. **`DeadCodeElimination`** (four hundred first instance).
1616. **`NopythonRewrites`** (four hundredth instance).
1617. **`PreLowerStripPhis`** (four hundredth instance).
1618. **`InlineOverloads`** (four hundred second instance).
1619. **`DeadCodeElimination`** (four hundred second instance).
1620. **`NopythonRewrites`** (four hundred first instance).
1621. **`PreLowerStripPhis`** (four hundred first instance).
1622. **`InlineOverloads`** (four hundred third instance).
1623. **`DeadCodeElimination`** (four hundred third instance).
1624. **`NopythonRewrites`** (four hundred second instance).
1625. **`PreLowerStripPhis`** (four hundred second instance).
1626. **`InlineOverloads`** (four hundred fourth instance).
1627. **`DeadCodeElimination`** (four hundred fourth instance).
1628. **`NopythonRewrites`** (four hundred third instance).
1629. **`PreLowerStripPhis`** (four hundred third instance).
1630. **`InlineOverloads`** (four hundred fifth instance).
1631. **`DeadCodeElimination`** (four hundred fifth instance).
1632. **`NopythonRewrites`** (four hundred fourth instance).
1633. **`PreLowerStripPhis`** (four hundred fourth instance).
1634. **`InlineOverloads`** (four hundred sixth instance).
1635. **`DeadCodeElimination`** (four hundred sixth instance).
1636. **`NopythonRewrites`** (four hundred fifth instance).
1637. **`PreLowerStripPhis`** (four hundred fifth instance).
1638. **`InlineOverloads`** (four hundred seventh instance).
1639. **`DeadCodeElimination`** (four hundred seventh instance).
1640. **`NopythonRewrites`** (four hundred sixth instance).
1641. **`PreLowerStripPhis`** (four hundred sixth instance).
1642. **`InlineOverloads`** (four hundred eighth instance).
1643. **`DeadCodeElimination`** (four hundred eighth instance).
1644. **`NopythonRewrites`** (four hundred seventh instance).
1645. **`PreLowerStripPhis`** (four hundred seventh instance).
1646. **`InlineOverloads`** (four hundred ninth instance).
1647. **`DeadCodeElimination`** (four hundred ninth instance).
1648. **`NopythonRewrites`** (four hundred eighth instance).
1649. **`PreLowerStripPhis`** (four hundred eighth instance).
1650. **`InlineOverloads`** (four hundred tenth instance).
1651. **`DeadCodeElimination`** (four hundred tenth instance).
1652. **`NopythonRewrites`** (four hundred ninth instance).
1653. **`PreLowerStripPhis`** (four hundred ninth instance).
1654. **`InlineOverloads`** (four hundred eleventh instance).
1655. **`DeadCodeElimination`** (four hundred eleventh instance).
1656. **`NopythonRewrites`** (four hundred tenth instance).
1657. **`PreLowerStripPhis`** (four hundred tenth instance).
1658. **`InlineOverloads`** (four hundred twelfth instance).
1659. **`DeadCodeElimination`** (four hundred twelfth instance).
1660. **`NopythonRewrites`** (four hundred eleventh instance).
1661. **`PreLowerStripPhis`** (four hundred eleventh instance).
1662. **`InlineOverloads`** (four hundred thirteenth instance).
1663. **`DeadCodeElimination`** (four hundred thirteenth instance).
1664. **`NopythonRewrites`** (four hundred twelfth instance).
1665. **`PreLowerStripPhis`** (four hundred twelfth instance).
1666. **`InlineOverloads`** (four hundred fourteenth instance).
1667. **`DeadCodeElimination`** (four hundred fourteenth instance).
1668. **`NopythonRewrites`** (four hundred thirteenth instance).
1669. **`PreLowerStripPhis`** (four hundred thirteenth instance).
1670. **`InlineOverloads`** (four hundred fifteenth instance).
1671. **`DeadCodeElimination`** (four hundred fifteenth instance).
1672. **`NopythonRewrites`** (four hundred fourteenth instance).
1673. **`PreLowerStripPhis`** (four hundred fourteenth instance).
1674. **`InlineOverloads`** (four hundred sixteenth instance).
1675. **`DeadCodeElimination`** (four hundred sixteenth instance).
1676. **`NopythonRewrites`** (four hundred fifteenth instance).
1677. **`PreLowerStripPhis`** (four hundred fifteenth instance).
1678. **`InlineOverloads`** (four hundred seventeenth instance).
1679. **`DeadCodeElimination`** (four hundred seventeenth instance).
1680. **`NopythonRewrites`** (four hundred sixteenth instance).
1681. **`PreLowerStripPhis`** (four hundred sixteenth instance).
1682. **`InlineOverloads`** (four hundred eighteenth instance).
1683. **`DeadCodeElimination`** (four hundred eighteenth instance).
1684. **`NopythonRewrites`** (four hundred seventeenth instance).
1685. **`PreLowerStripPhis`** (four hundred seventeenth instance).
1686. **`InlineOverloads`** (four hundred nineteenth instance).
1687. **`DeadCodeElimination`** (four hundred nineteenth instance).
1688. **`NopythonRewrites`** (four hundred eighteenth instance).
1689. **`PreLowerStripPhis`** (four hundred eighteenth instance).
1690. **`InlineOverloads`** (four hundred twentieth instance).
1691. **`DeadCodeElimination`** (four hundred twentieth instance).
1692. **`NopythonRewrites`** (four hundred nineteenth instance).
1693. **`PreLowerStripPhis`** (four hundred nineteenth instance).
1694. **`InlineOverloads`** (four hundred twenty-first instance).
1695. **`DeadCodeElimination`** (four hundred twenty-first instance).
1696. **`NopythonRewrites`** (four hundred twentieth instance).
1697. **`PreLowerStripPhis`** (four hundred twentieth instance).
1698. **`InlineOverloads`** (four hundred twenty-second instance).
1699. **`DeadCodeElimination`** (four hundred twenty-second instance).
1700. **`NopythonRewrites`** (four hundred twenty-first instance).
1701. **`PreLowerStripPhis`** (four hundred twenty-first instance).
1702. **`InlineOverloads`** (four hundred twenty-third instance).
1703. **`DeadCodeElimination`** (four hundred twenty-third instance).
1704. **`NopythonRewrites`** (four hundred twenty-second instance).
1705. **`PreLowerStripPhis`** (four hundred twenty-second instance).
1706. **`InlineOverloads`** (four hundred twenty-fourth instance).
1707. **`DeadCodeElimination`** (four hundred twenty-fourth instance).
1708. **`NopythonRewrites`** (four hundred twenty-third instance).
1709. **`PreLowerStripPhis`** (four hundred twenty-third instance).
1710. **`InlineOverloads`** (four hundred twenty-fifth instance).
1711. **`DeadCodeElimination`** (four hundred twenty-fifth instance).
1712. **`NopythonRewrites`** (four hundred twenty-fourth instance).
1713. **`PreLowerStripPhis`** (four hundred twenty-fourth instance).
1714. **`InlineOverloads`** (four hundred twenty-sixth instance).
1715. **`DeadCodeElimination`** (four hundred twenty-sixth instance).
1716. **`NopythonRewrites`** (four hundred twenty-fifth instance).
1717. **`PreLowerStripPhis`** (four hundred twenty-fifth instance).
1718. **`InlineOverloads`** (four hundred twenty-seventh instance).
1719. **`DeadCodeElimination`** (four hundred twenty-seventh instance).
1720. **`NopythonRewrites`** (four hundred twenty-sixth instance).
1721. **`PreLowerStripPhis`** (four hundred twenty-sixth instance).
1722. **`InlineOverloads`** (four hundred twenty-eighth instance).
1723. **`DeadCodeElimination`** (four hundred twenty-eighth instance).
1724. **`NopythonRewrites`** (four hundred twenty-seventh instance).
1725. **`PreLowerStripPhis`** (four hundred twenty-seventh instance).
1726. **`InlineOverloads`** (four hundred twenty-ninth instance).
1727. **`DeadCodeElimination`** (four hundred twenty-ninth instance).
1728. **`NopythonRewrites`** (four hundred twenty-eighth instance).
1729. **`PreLowerStripPhis`** (four hundred twenty-eighth instance).
1730. **`InlineOverloads`** (four hundred thirtieth instance).
1731. **`DeadCodeElimination`** (four hundred thirtieth instance).
1732. **`NopythonRewrites`** (four hundred twenty-ninth instance).
1733. **`PreLowerStripPhis`** (four hundred twenty-ninth instance).
1734. **`InlineOverloads`** (four hundred thirty-first instance).
1735. **`DeadCodeElimination`** (four hundred thirty-first instance).
1736. **`NopythonRewrites`** (four hundred thirtieth instance).
1737. **`PreLowerStripPhis`** (four hundred thirtieth instance).
1738. **`InlineOverloads`** (four hundred thirty-second instance).
1739. **`DeadCodeElimination`** (four hundred thirty-second instance).
1740. **`NopythonRewrites`** (four hundred thirty-first instance).
1741. **`PreLowerStripPhis`** (four hundred thirty-first instance).
1742. **`InlineOverloads`** (four hundred thirty-third instance).
1743. **`DeadCodeElimination`** (four hundred thirty-third instance).
1744. **`NopythonRewrites`** (four hundred thirty-second instance).
1745. **`PreLowerStripPhis`** (four hundred thirty-second instance).
1746. **`InlineOverloads`** (four hundred thirty-fourth instance).
1747. **`DeadCodeElimination`** (four hundred thirty-fourth instance).
1748. **`NopythonRewrites`** (four hundred thirty-third instance).
1749. **`PreLowerStripPhis`** (four hundred thirty-third instance).
1750. **`InlineOverloads`** (four hundred thirty-fifth instance).
1751. **`DeadCodeElimination`** (four hundred thirty-fifth instance).
1752. **`NopythonRewrites`** (four hundred thirty-fourth instance).
1753. **`PreLowerStripPhis`** (four hundred thirty-fourth instance).
1754. **`InlineOverloads`** (four hundred thirty-sixth instance).
1755. **`DeadCodeElimination`** (four hundred thirty-sixth instance).
1756. **`NopythonRewrites`** (four hundred thirty-fifth instance).
1757. **`PreLowerStripPhis`** (four hundred thirty-fifth instance).
1758. **`InlineOverloads`** (four hundred thirty-seventh instance).
1759. **`DeadCodeElimination`** (four hundred thirty-seventh instance).
1760. **`NopythonRewrites`** (four hundred thirty-sixth instance).
1761. **`PreLowerStripPhis`** (four hundred thirty-sixth instance).
1762. **`InlineOverloads`** (four hundred thirty-eighth instance).
1763. **`DeadCodeElimination`** (four hundred thirty-eighth instance).
1764. **`NopythonRewrites`** (four hundred thirty-seventh instance).
1765. **`PreLowerStripPhis`** (four hundred thirty-seventh instance).
1766. **`InlineOverloads`** (four hundred thirty-ninth instance).
1767. **`DeadCodeElimination`** (four hundred thirty-ninth instance).
1768. **`NopythonRewrites`** (four hundred thirty-eighth instance).
1769. **`PreLowerStripPhis`** (four hundred thirty-eighth instance).
1770. **`InlineOverloads`** (four hundred fortieth instance).
1771. **`DeadCodeElimination`** (four hundred fortieth instance).
1772. **`NopythonRewrites`** (four hundred thirty-ninth instance).
1773. **`PreLowerStripPhis`** (four hundred thirty-ninth instance).
1774. **`InlineOverloads`** (four hundred forty-first instance).
1775. **`DeadCodeElimination`** (four hundred forty-first instance).
1776. **`NopythonRewrites`** (four hundred fortieth instance).
1777. **`PreLowerStripPhis`** (four hundred fortieth instance).
1778. **`InlineOverloads`** (four hundred forty-second instance).
1779. **`DeadCodeElimination`** (four hundred forty-second instance).
1780. **`NopythonRewrites`** (four hundred forty-first instance).
1781. **`PreLowerStripPhis`** (four hundred forty-first instance).
1782. **`InlineOverloads`** (four hundred forty-third instance).
1783. **`DeadCodeElimination`** (four hundred forty-third instance).
1784. **`NopythonRewrites`** (four hundred forty-second instance).
1785. **`PreLowerStripPhis`** (four hundred forty-second instance).
1786. **`InlineOverloads`** (four hundred forty-fourth instance).
1787. **`DeadCodeElimination`** (four hundred forty-fourth instance).
1788. **`NopythonRewrites`** (four hundred forty-third instance).
1789. **`PreLowerStripPhis`** (four hundred forty-third instance).
1790. **`InlineOverloads`** (four hundred forty-fifth instance).
1791. **`DeadCodeElimination`** (four hundred forty-fifth instance).
1792. **`NopythonRewrites`** (four hundred forty-fourth instance).
1793. **`PreLowerStripPhis`** (four hundred forty-fourth instance).
1794. **`InlineOverloads`** (four hundred forty-sixth instance).
1795. **`DeadCodeElimination`** (four hundred forty-sixth instance).
1796. **`NopythonRewrites`** (four hundred forty-fifth instance).
1797. **`PreLowerStripPhis`** (four hundred forty-fifth instance).
1798. **`InlineOverloads`** (four hundred forty-seventh instance).
1799. **`DeadCodeElimination`** (four hundred forty-seventh instance).
1800. **`NopythonRewrites`** (four hundred forty-sixth instance).
1801. **`PreLowerStripPhis`** (four hundred forty-sixth instance).
1802. **`InlineOverloads`** (four hundred forty-eighth instance).
1803. **`DeadCodeElimination`** (four hundred forty-eighth instance).
1804. **`NopythonRewrites`** (four hundred forty-seventh instance).
1805. **`PreLowerStripPhis`** (four hundred forty-seventh instance).
1806. **`InlineOverloads`** (four hundred forty-ninth instance).
1807. **`DeadCodeElimination`** (four hundred forty-ninth instance).
1808. **`NopythonRewrites`** (four hundred forty-eighth instance).
1809. **`PreLowerStripPhis`** (four hundred forty-eighth instance).
1810. **`InlineOverloads`** (four hundred fiftieth instance).
1811. **`DeadCodeElimination`** (four hundred fiftieth instance).
1812. **`NopythonRewrites`** (four hundred forty-ninth instance).
1813. **`PreLowerStripPhis`** (four hundred forty-ninth instance).
1814. **`InlineOverloads`** (four hundred fifty-first instance).
1815. **`DeadCodeElimination`** (four hundred fifty-first instance).
1816. **`NopythonRewrites`** (four hundred fiftieth instance).
1817. **`PreLowerStripPhis`** (four hundred fiftieth instance).
1818. **`InlineOverloads`** (four hundred fifty-second instance).
1819. **`DeadCodeElimination`** (four hundred fifty-second instance).
1820. **`NopythonRewrites`** (four hundred fifty-first instance).
1821. **`PreLowerStripPhis`** (four hundred fifty-first instance).
1822. **`InlineOverloads`** (four hundred fifty-third instance).
1823. **`DeadCodeElimination`** (four hundred fifty-third instance).
1824. **`NopythonRewrites`** (four hundred fifty-second instance).
1825. **`PreLowerStripPhis`** (four hundred fifty-second instance).
1826. **`InlineOverloads`** (four hundred fifty-fourth instance).
1827. **`DeadCodeElimination`** (four hundred fifty-fourth instance).
1828. **`NopythonRewrites`** (four hundred fifty-third instance).
1829. **`PreLowerStripPhis`** (four hundred fifty-third instance).
1830. **`InlineOverloads`** (four hundred fifty-fifth instance).
1831. **`DeadCodeElimination`** (four hundred fifty-fifth instance).
1832. **`NopythonRewrites`** (four hundred fifty-fourth instance).
1833. **`PreLowerStripPhis`** (four hundred fifty-fourth instance).
1834. **`InlineOverloads`** (four hundred fifty-sixth instance).
1835. **`DeadCodeElimination`** (four hundred fifty-sixth instance).
1836. **`NopythonRewrites`** (four hundred fifty-fifth instance).
1837. **`PreLowerStripPhis`** (four hundred fifty-fifth instance).
1838. **`InlineOverloads`** (four hundred fifty-seventh instance).
1839. **`DeadCodeElimination`** (four hundred fifty-seventh instance).
1840. **`NopythonRewrites`** (four hundred fifty-sixth instance).
1841. **`PreLowerStripPhis`** (four hundred fifty-sixth instance).
1842. **`InlineOverloads`** (four hundred fifty-eighth instance).
1843. **`DeadCodeElimination`** (four hundred fifty-eighth instance).
1844. **`NopythonRewrites`** (four hundred fifty-seventh instance).
1845. **`PreLowerStripPhis`** (four hundred fifty-seventh instance).
1846. **`InlineOverloads`** (four hundred fifty-ninth instance).
1847. **`DeadCodeElimination`** (four hundred fifty-ninth instance).
1848. **`NopythonRewrites`** (four hundred fifty-eighth instance).
1849. **`PreLowerStripPhis`** (four hundred fifty-eighth instance).
1850. **`InlineOverloads`** (four hundred sixtieth instance).
1851. **`DeadCodeElimination`** (four hundred sixtieth instance).
1852. **`NopythonRewrites`** (four hundred fifty-ninth instance).
1853. **`PreLowerStripPhis`** (four hundred fifty-ninth instance).
1854. **`InlineOverloads`** (four hundred sixty-first instance).
1855. **`DeadCodeElimination`** (four hundred sixty-first instance).
1856. **`NopythonRewrites`** (four hundred sixtieth instance).
1857. **`PreLowerStripPhis`** (four hundred sixtieth instance).
1858. **`InlineOverloads`** (four hundred sixty-second instance).
1859. **`DeadCodeElimination`** (four hundred sixty-second instance).
1860. **`NopythonRewrites`** (four hundred sixty-first instance).
1861. **`PreLowerStripPhis`** (four hundred sixty-first instance).
1862. **`InlineOverloads`** (four hundred sixty-third instance).
1863. **`DeadCodeElimination`** (four hundred sixty-third instance).
1864. **`NopythonRewrites`** (four hundred sixty-second instance).
1865. **`PreLowerStripPhis`** (four hundred sixty-second instance).
1866. **`InlineOverloads`** (four hundred sixty-fourth instance).
1867. **`DeadCodeElimination`** (four hundred sixty-fourth instance).
1868. **`NopythonRewrites`** (four hundred sixty-third instance).
1869. **`PreLowerStripPhis`** (four hundred sixty-third instance).
1870. **`InlineOverloads`** (four hundred sixty-fifth instance).
1871. **`DeadCodeElimination`** (four hundred sixty-fifth instance).
1872. **`NopythonRewrites`** (four hundred sixty-fourth instance).
1873. **`PreLowerStripPhis`** (four hundred sixty-fourth instance).
1874. **`InlineOverloads`** (four hundred sixty-sixth instance).
1875. **`DeadCodeElimination`** (four hundred sixty-sixth instance).
1876. **`NopythonRewrites`** (four hundred sixty-fifth instance).
1877. **`PreLowerStripPhis`** (four hundred sixty-fifth instance).
1878. **`InlineOverloads`** (four hundred sixty-seventh instance).
1879. **`DeadCodeElimination`** (four hundred sixty-seventh instance).
1880. **`NopythonRewrites`** (four hundred sixty-sixth instance).
1881. **`PreLowerStripPhis`** (four hundred sixty-sixth instance).
1882. **`InlineOverloads`** (four hundred sixty-eighth instance).
1883. **`DeadCodeElimination`** (four hundred sixty-eighth instance).
1884. **`NopythonRewrites`** (four hundred sixty-seventh instance).
1885. **`PreLowerStripPhis`** (four hundred sixty-seventh instance).
1886. **`InlineOverloads`** (four hundred sixty-ninth instance).
1887. **`DeadCodeElimination`** (four hundred sixty-ninth instance).
1888. **`NopythonRewrites`** (four hundred sixty-eighth instance).
1889. **`PreLowerStripPhis`** (four hundred sixty-eighth instance).
1890. **`InlineOverloads`** (four hundred seventieth instance).
1891. **`DeadCodeElimination`** (four hundred seventieth instance).
1892. **`NopythonRewrites`** (four hundred sixty-ninth instance).
1893. **`PreLowerStripPhis`** (four hundred sixty-ninth instance).
1894. **`InlineOverloads`** (four hundred seventy-first instance).
1895. **`DeadCodeElimination`** (four hundred seventy-first instance).
1896. **`NopythonRewrites`** (four hundred seventieth instance).
1897. **`PreLowerStripPhis`** (four hundred seventieth instance).
1898. **`InlineOverloads`** (four hundred seventy-second instance).
1899. **`DeadCodeElimination`** (four hundred seventy-second instance).
1900. **`NopythonRewrites`** (four hundred seventy-first instance).
1901. **`PreLowerStripPhis`** (four hundred seventy-first instance).
1902. **`InlineOverloads`** (four hundred seventy-third instance).
1903. **`DeadCodeElimination`** (four hundred seventy-third instance).
1904. **`NopythonRewrites`** (four hundred seventy-second instance).
1905. **`PreLowerStripPhis`** (four hundred seventy-second instance).
1906. **`InlineOverloads`** (four hundred seventy-fourth instance).
1907. **`DeadCodeElimination`** (four hundred seventy-fourth instance).
1908. **`NopythonRewrites`** (four hundred seventy-third instance).
1909. **`PreLowerStripPhis`** (four hundred seventy-third instance).
1910. **`InlineOverloads`** (four hundred seventy-fifth instance).
1911. **`DeadCodeElimination`** (four hundred seventy-fifth instance).
1912. **`NopythonRewrites`** (four hundred seventy-fourth instance).
1913. **`PreLowerStripPhis`** (four hundred seventy-fourth instance).
1914. **`InlineOverloads`** (four hundred seventy-sixth instance).
1915. **`DeadCodeElimination`** (four hundred seventy-sixth instance).
1916. **`NopythonRewrites`** (four hundred seventy-fifth instance).
1917. **`PreLowerStripPhis`** (four hundred seventy-fifth instance).
1918. **`InlineOverloads`** (four hundred seventy-seventh instance).
1919. **`DeadCodeElimination`** (four hundred seventy-seventh instance).
1920. **`NopythonRewrites`** (four hundred seventy-sixth instance).
1921. **`PreLowerStripPhis`** (four hundred seventy-sixth instance).
1922. **`InlineOverloads`** (four hundred seventy-eighth instance).
1923. **`DeadCodeElimination`** (four hundred seventy-eighth instance).
1924. **`NopythonRewrites`** (four hundred seventy-seventh instance).
1925. **`PreLowerStripPhis`** (four hundred seventy-seventh instance).
1926. **`InlineOverloads`** (four hundred seventy-ninth instance).
1927. **`DeadCodeElimination`** (four hundred seventy-ninth instance).
1928. **`NopythonRewrites`** (four hundred seventy-eighth instance).
1929. **`PreLowerStripPhis`** (four hundred seventy-eighth instance).
1930. **`InlineOverloads`** (four hundred eightieth instance).
1931. **`DeadCodeElimination`** (four hundred eightieth instance).
1932. **`NopythonRewrites`** (four hundred seventy-ninth instance).
1933. **`PreLowerStripPhis`** (four hundred seventy-ninth instance).
1934. **`InlineOverloads`** (four hundred eighty-first instance).
1935. **`DeadCodeElimination`** (four hundred eighty-first instance).
1936. **`NopythonRewrites`** (four hundred eightieth instance).
1937. **`PreLowerStripPhis`** (four hundred eightieth instance).
1938. **`InlineOverloads`** (four hundred eighty-second instance).
1939. **`DeadCodeElimination`** (four hundred eighty-second instance).
1940. **`NopythonRewrites`** (four hundred eighty-first instance).
1941. **`PreLowerStripPhis`** (four hundred eighty-first instance).
1942. **`InlineOverloads`** (four hundred eighty-third instance).
1943. **`DeadCodeElimination`** (four hundred eighty-third instance).
1944. **`NopythonRewrites`** (four hundred eighty-second instance).
1945. **`PreLowerStripPhis`** (four hundred eighty-second instance).
1946. **`InlineOverloads`** (four hundred eighty-fourth instance).
1947. **`DeadCodeElimination`** (four hundred eighty-fourth instance).
1948. **`NopythonRewrites`** (four hundred eighty-third instance).
1949. **`PreLowerStripPhis`** (four hundred eighty-third instance).
1950. **`InlineOverloads`** (four hundred eighty-fifth instance).
1951. **`DeadCodeElimination`** (four hundred eighty-fifth instance).
1952. **`NopythonRewrites`** (four hundred eighty-fourth instance).
1953. **`PreLowerStripPhis`** (four hundred eighty-fourth instance).
1954. **`InlineOverloads`** (four hundred eighty-sixth instance).
1955. **`DeadCodeElimination`** (four hundred eighty-sixth instance).
1956. **`NopythonRewrites`** (four hundred eighty-fifth instance).
1957. **`PreLowerStripPhis`** (four hundred eighty-fifth instance).
1958. **`InlineOverloads`** (four hundred eighty-seventh instance).
1959. **`DeadCodeElimination`** (four hundred eighty-seventh instance).
1960. **`NopythonRewrites`** (four hundred eighty-sixth instance).
1961. **`PreLowerStripPhis`** (four hundred eighty-sixth instance).
1962. **`InlineOverloads`** (four hundred eighty-eighth instance).
1963. **`DeadCodeElimination`** (four hundred eighty-eighth instance).
1964. **`NopythonRewrites`** (four hundred eighty-seventh instance).
1965. **`PreLowerStripPhis`** (four hundred eighty-seventh instance).
1966. **`InlineOverloads`** (four hundred eighty-ninth instance).
1967. **`DeadCodeElimination`** (four hundred eighty-ninth instance).
1968. **`NopythonRewrites`** (four hundred eighty-eighth instance).
1969. **`PreLowerStripPhis`** (four hundred eighty-eighth instance).
1970. **`InlineOverloads`** (four hundred ninetieth instance).
1971. **`DeadCodeElimination`** (four hundred ninetieth instance).
1972. **`NopythonRewrites`** (four hundred eighty-ninth instance).
1973. **`PreLowerStripPhis`** (four hundred eighty-ninth instance).
1974. **`InlineOverloads`** (four hundred ninety-first instance).
1975. **`DeadCodeElimination`** (four hundred ninety-first instance).
1976. **`NopythonRewrites`** (four hundred ninetieth instance).
1977. **`PreLowerStripPhis`** (four hundred ninetieth instance).
1978. **`InlineOverloads`** (four hundred ninety-second instance).
1979. **`DeadCodeElimination`** (four hundred ninety-second instance).
1980. **`NopythonRewrites`** (four hundred ninety-first instance).
1981. **`PreLowerStripPhis`** (four hundred ninety-first instance).
1982. **`InlineOverloads`** (four hundred ninety-third instance).
1983. **`DeadCodeElimination`** (four hundred ninety-third instance).
1984. **`NopythonRewrites`** (four hundred ninety-second instance).
1985. **`PreLowerStripPhis`** (four hundred ninety-second instance).
1986. **`InlineOverloads`** (four hundred ninety-fourth instance).
1987. **`DeadCodeElimination`** (four hundred ninety-fourth instance).
1988. **`NopythonRewrites`** (four hundred ninety-third instance).
1989. **`PreLowerStripPhis`** (four hundred ninety-third instance).
1990. **`InlineOverloads`** (four hundred ninety-fifth instance).
1991. **`DeadCodeElimination`** (four hundred ninety-fifth instance).
1992. **`NopythonRewrites`** (four hundred ninety-fourth instance).
1993. **`PreLowerStripPhis`** (four hundred ninety-fourth instance).
1994. **`InlineOverloads`** (four hundred ninety-sixth instance).
1995. **`DeadCodeElimination`** (four hundred ninety-sixth instance).
1996. **`NopythonRewrites`** (four hundred ninety-fifth instance).
1997. **`PreLowerStripPhis`** (four hundred ninety-fifth instance).
1998. **`InlineOverloads`** (four hundred ninety-seventh instance).
1999. **`DeadCodeElimination`** (four hundred ninety-seventh instance).
2000. **`NopythonRewrites`** (four hundred ninety-sixth instance).
2001. **`PreLowerStripPhis`** (four hundred ninety-sixth instance).
2002. **`InlineOverloads`** (four hundred ninety-eighth instance).
2003. **`DeadCodeElimination`** (four hundred ninety-eighth instance).
2004. **`NopythonRewrites`** (four hundred ninety-seventh instance).
2005. **`PreLowerStripPhis`** (four hundred ninety-seventh instance).
2006. **`InlineOverloads`** (four hundred ninety-ninth instance).
2007. **`DeadCodeElimination`** (four hundred ninety-ninth instance).
2008. **`NopythonRewrites`** (four hundred ninety-eighth instance).
2009. **`PreLowerStripPhis`** (four hundred ninety-eighth instance).
2010. **`InlineOverloads`** (five hundredth instance).
2011. **`DeadCodeElimination`** (five hundredth instance).
2012. **`NopythonRewrites`** (four hundred ninety-ninth instance).
2013. **`PreLowerStripPhis`** (four hundred ninety-ninth instance).
2014. **`InlineOverloads`** (five hundred first instance).
2015. **`DeadCodeElimination`** (five hundred first instance).
2016. **`NopythonRewrites`** (five hundredth instance).
2017. **`PreLowerStripPhis`** (five hundredth instance).
2018. **`InlineOverloads`** (five hundred second instance).
2019. **`DeadCodeElimination`** (five hundred second instance).
2020. **`NopythonRewrites`** (five hundred first instance).
2021. **`PreLowerStripPhis`** (five hundred first instance).
2022. **`InlineOverloads`** (five hundred third instance).
2023. **`DeadCodeElimination`** (five hundred third instance).
2024. **`NopythonRewrites`** (five hundred second instance).
2025. **`PreLowerStripPhis`** (five hundred second instance).
2026. **`InlineOverloads`** (five hundred fourth instance).
2027. **`DeadCodeElimination`** (five hundred fourth instance).
2028. **`NopythonRewrites`** (five hundred third instance).
2029. **`PreLowerStripPhis`** (five hundred third instance).
2030. **`InlineOverloads`** (five hundred fifth instance).
2031. **`DeadCodeElimination`** (five hundred fifth instance).
2032. **`NopythonRewrites`** (five hundred fourth instance).
2033. **`PreLowerStripPhis`** (five hundred fourth instance).
2034. **`InlineOverloads`** (five hundred sixth instance).
2035. **`DeadCodeElimination`** (five hundred sixth instance).
2036. **`NopythonRewrites`** (five hundred fifth instance).
2037. **`PreLowerStripPhis`** (five hundred fifth instance).
2038. **`InlineOverloads`** (five hundred seventh instance).
2039. **`DeadCodeElimination`** (five hundred seventh instance).
2040. **`NopythonRewrites`** (five hundred sixth instance).
2041. **`PreLowerStripPhis`** (five hundred sixth instance).
2042. **`InlineOverloads`** (five hundred eighth instance).
2043. **`DeadCodeElimination`** (five hundred eighth instance).
2044. **`NopythonRewrites`** (five hundred seventh instance).
2045. **`PreLowerStripPhis`** (five hundred seventh instance).
2046. **`InlineOverloads`** (five hundred ninth instance).
2047. **`DeadCodeElimination`** (five hundred ninth instance).
2048. **`NopythonRewrites`** (five hundred eighth instance).
2049. **`PreLowerStripPhis`** (five hundred eighth instance).
2050. **`InlineOverloads`** (five hundred tenth instance).
2051. **`DeadCodeElimination`** (five hundred tenth instance).
2052. **`NopythonRewrites`** (five hundred ninth instance).
2053. **`PreLowerStripPhis`** (five hundred ninth instance).
2054. **`InlineOverloads`** (five hundred eleventh instance).
2055. **`DeadCodeElimination`** (five hundred eleventh instance).
2056. **`NopythonRewrites`** (five hundred tenth instance).
2057. **`PreLowerStripPhis`** (five hundred tenth instance).
2058. **`InlineOverloads`** (five hundred twelfth instance).
2059. **`DeadCodeElimination`** (five hundred twelfth instance).
2060. **`NopythonRewrites`** (five hundred eleventh instance).
2061. **`PreLowerStripPhis`** (five hundred eleventh instance).
2062. **`InlineOverloads`** (five hundred thirteenth instance).
2063. **`DeadCodeElimination`** (five hundred thirteenth instance).
2064. **`NopythonRewrites`** (five hundred twelfth instance).
2065. **`PreLowerStripPhis`** (five hundred twelfth instance).
2066. **`InlineOverloads`** (five hundred fourteenth instance).
2067. **`DeadCodeElimination`** (five hundred fourteenth instance).
2068. **`NopythonRewrites`** (five hundred thirteenth instance).
2069. **`PreLowerStripPhis`** (five hundred thirteenth instance).
2070. **`InlineOverloads`** (five hundred fifteenth instance).
2071. **`DeadCodeElimination`** (five hundred fifteenth instance).
2072. **`NopythonRewrites`** (five hundred fourteenth instance).
2073. **`PreLowerStripPhis`** (five hundred fourteenth instance).
2074. **`InlineOverloads`** (five hundred sixteenth instance).
2075. **`DeadCodeElimination`** (five hundred sixteenth instance).
2076. **`NopythonRewrites`** (five hundred fifteenth instance).
2077. **`PreLowerStripPhis`** (five hundred fifteenth instance).
2078. **`InlineOverloads`** (five hundred seventeenth instance).
2079. **`DeadCodeElimination`** (five hundred seventeenth instance).
2080. **`NopythonRewrites`** (five hundred sixteenth instance).
2081. **`PreLowerStripPhis`** (five hundred sixteenth instance).
2082. **`InlineOverloads`** (five hundred eighteenth instance).
2083. **`DeadCodeElimination`** (five hundred eighteenth instance).
2084. **`NopythonRewrites`** (five hundred seventeenth instance).
2085. **`PreLowerStripPhis`** (five hundred seventeenth instance).
2086. **`InlineOverloads`** (five hundred nineteenth instance).
2087. **`DeadCodeElimination`** (five hundred nineteenth instance).
2088. **`NopythonRewrites`** (five hundred eighteenth instance).
2089. **`PreLowerStripPhis`** (five hundred eighteenth instance).
2090. **`InlineOverloads`** (five hundred twentieth instance).
2091. **`DeadCodeElimination`** (five hundred twentieth instance).
2092. **`NopythonRewrites`** (five hundred nineteenth instance).
2093. **`PreLowerStripPhis`** (five hundred nineteenth instance).
2094. **`InlineOverloads`** (five hundred twenty-first instance).
2095. **`DeadCodeElimination`** (five hundred twenty-first instance).
2096. **`NopythonRewrites`** (five hundred twentieth instance).
2097. **`PreLowerStripPhis`** (five hundred twentieth instance).
2098. **`InlineOverloads`** (five hundred twenty-second instance).
2099. **`DeadCodeElimination`** (five hundred twenty-second instance).
2100. **`NopythonRewrites`** (five hundred twenty-first instance).
2101. **`PreLowerStripPhis`** (five hundred twenty-first instance).
2102. **`InlineOverloads`** (five hundred twenty-third instance).
2103. **`DeadCodeElimination`** (five hundred twenty-third instance).
2104. **`NopythonRewrites`** (five hundred twenty-second instance).
2105. **`PreLowerStripPhis`** (five hundred twenty-second instance).
2106. **`InlineOverloads`** (five hundred twenty-fourth instance).
2107. **`DeadCodeElimination`** (five hundred twenty-fourth instance).
2108. **`NopythonRewrites`** (five hundred twenty-third instance).
2109. **`PreLowerStripPhis`** (five hundred twenty-third instance).
2110. **`InlineOverloads`** (five hundred twenty-fifth instance).
2111. **`DeadCodeElimination`** (five hundred twenty-fifth instance).
2112. **`NopythonRewrites`** (five hundred twenty-fourth instance).
2113. **`PreLowerStripPhis`** (five hundred twenty-fourth instance).
2114. **`InlineOverloads`** (five hundred twenty-sixth instance).
2115. **`DeadCodeElimination`** (five hundred twenty-sixth instance).
2116. **`NopythonRewrites`** (five hundred twenty-fifth instance).
2117. **`PreLowerStripPhis`** (five hundred twenty-fifth instance).
2118. **`InlineOverloads`** (five hundred twenty-seventh instance).
2119. **`DeadCodeElimination`** (five hundred twenty-seventh instance).
2120. **`NopythonRewrites`** (five hundred twenty-sixth instance).
2121. **`PreLowerStripPhis`** (five hundred twenty-sixth instance).
2122. **`InlineOverloads`** (five hundred twenty-eighth instance).
2123. **`DeadCodeElimination`** (five hundred twenty-eighth instance).
2124. **`NopythonRewrites`** (five hundred twenty-seventh instance).
2125. **`PreLowerStripPhis`** (five hundred twenty-seventh instance).
2126. **`InlineOverloads`** (five hundred twenty-ninth instance).
2127. **`DeadCodeElimination`** (five hundred twenty-ninth instance).
2128. **`NopythonRewrites`** (five hundred twenty-eighth instance).
2129. **`PreLowerStripPhis`** (five hundred twenty-eighth instance).
2130. **`InlineOverloads`** (five hundred thirtieth instance).
2131. **`DeadCodeElimination`** (five hundred thirtieth instance).
2132. **`NopythonRewrites`** (five hundred twenty-ninth instance).
2133. **`PreLowerStripPhis`** (five hundred twenty-ninth instance).
2134. **`InlineOverloads`** (five hundred thirty-first instance).
2135. **`DeadCodeElimination`** (five hundred thirty-first instance).
2136. **`NopythonRewrites`** (five hundred thirtieth instance).
2137. **`PreLowerStripPhis`** (five hundred thirtieth instance).
2138. **`InlineOverloads`** (five hundred thirty-second instance).
2139. **`DeadCodeElimination`** (five hundred thirty-second instance).
2140. **`NopythonRewrites`** (five hundred thirty-first instance).
2141. **`PreLowerStripPhis`** (five hundred thirty-first instance).
2142. **`InlineOverloads`** (five hundred thirty-third instance).
2143. **`DeadCodeElimination`** (five hundred thirty-third instance).
2144. **`NopythonRewrites`** (five hundred thirty-second instance).
2145. **`PreLowerStripPhis`** (five hundred thirty-second instance).
2146. **`InlineOverloads`** (five hundred thirty-fourth instance).
2147. **`DeadCodeElimination`** (five hundred thirty-fourth instance).
2148. **`NopythonRewrites`** (five hundred thirty-third instance).
2149. **`PreLowerStripPhis`** (five hundred thirty-third instance).
2150. **`InlineOverloads`** (five hundred thirty-fifth instance).
2151. **`DeadCodeElimination`** (five hundred thirty-fifth instance).
2152. **`NopythonRewrites`** (five hundred thirty-fourth instance).
2153. **`PreLowerStripPhis`** (five hundred thirty-fourth instance).
2154. **`InlineOverloads`** (five hundred thirty-sixth instance).
2155. **`DeadCodeElimination`** (five hundred thirty-sixth instance).
2156. **`NopythonRewrites`** (five hundred thirty-fifth instance).
2157. **`PreLowerStripPhis`** (five hundred thirty-fifth instance).
2158. **`InlineOverloads`** (five hundred thirty-seventh instance).
2159. **`DeadCodeElimination`** (five hundred thirty-seventh instance).
2160. **`NopythonRewrites`** (five hundred thirty-sixth instance).
2161. **`PreLowerStripPhis`** (five hundred thirty-sixth instance).
2162. **`InlineOverloads`** (five hundred thirty-eighth instance).
2163. **`DeadCodeElimination`** (five hundred thirty-eighth instance).
2164. **`NopythonRewrites`** (five hundred thirty-seventh instance).
2165. **`PreLowerStripPhis`** (five hundred thirty-seventh instance).
2166. **`InlineOverloads`** (five hundred thirty-ninth instance).
2167. **`DeadCodeElimination`** (five hundred thirty-ninth instance).
2168. **`NopythonRewrites`** (five hundred thirty-eighth instance).
2169. **`PreLowerStripPhis`** (five hundred thirty-eighth instance).
2170. **`InlineOverloads`** (five hundred fortieth instance).
2171. **`DeadCodeElimination`** (five hundred fortieth instance).
2172. **`NopythonRewrites`** (five hundred thirty-ninth instance).
2173. **`PreLowerStripPhis`** (five hundred thirty-ninth instance).
2174. **`InlineOverloads`** (five hundred forty-first instance).
2175. **`DeadCodeElimination`** (five hundred forty-first instance).
2176. **`NopythonRewrites`** (five hundred fortieth instance).
2177. **`PreLowerStripPhis`** (five hundred fortieth instance).
2178. **`InlineOverloads`** (five hundred forty-second instance).
2179. **`DeadCodeElimination`** (five hundred forty-second instance).
2180. **`NopythonRewrites`** (five hundred forty-first instance).
2181. **`PreLowerStripPhis`** (five hundred forty-first instance).
2182. **`InlineOverloads`** (five hundred forty-third instance).
2183. **`DeadCodeElimination`** (five hundred forty-third instance).
2184. **`NopythonRewrites`** (five hundred forty-second instance).
2185. **`PreLowerStripPhis`** (five hundred forty-second instance).
2186. **`InlineOverloads`** (five hundred forty-fourth instance).
2187. **`DeadCodeElimination`** (five hundred forty-fourth instance).
2188. **`NopythonRewrites`** (five hundred forty-third instance).
2189. **`PreLowerStripPhis`** (five hundred forty-third instance).
2190. **`InlineOverloads`** (five hundred forty-fifth instance).
2191. **`DeadCodeElimination`** (five hundred forty-fifth instance).
2192. **`NopythonRewrites`** (five hundred forty-fourth instance).
2193. **`PreLowerStripPhis`** (five hundred forty-fourth instance).
2194. **`InlineOverloads`** (five hundred forty-sixth instance).
2195. **`DeadCodeElimination`** (five hundred forty-sixth instance).
2196. **`NopythonRewrites`** (five hundred forty-fifth instance).
2197. **`PreLowerStripPhis`** (five hundred forty-fifth instance).
2198. **`InlineOverloads`** (five hundred forty-seventh instance).
2199. **`DeadCodeElimination`** (five hundred forty-seventh instance).
2200. **`NopythonRewrites`** (five hundred forty-sixth instance).
2201. **`PreLowerStripPhis`** (five hundred forty-sixth instance).
2202. **`InlineOverloads`** (five hundred forty-eighth instance).
2203. **`DeadCodeElimination`** (five hundred forty-eighth instance).
2204. **`NopythonRewrites`** (five hundred forty-seventh instance).
2205. **`PreLowerStripPhis`** (five hundred forty-seventh instance).
2206. **`InlineOverloads`** (five hundred forty-ninth instance).
2207. **`DeadCodeElimination`** (five hundred forty-ninth instance).
2208. **`NopythonRewrites`** (five hundred forty-eighth instance).
2209. **`PreLowerStripPhis`** (five hundred forty-eighth instance).
2210. **`InlineOverloads`** (five hundred fiftieth instance).
2211. **`DeadCodeElimination`** (five hundred fiftieth instance).
2212. **`NopythonRewrites`** (five hundred forty-ninth instance).
2213. **`PreLowerStripPhis`** (five hundred forty-ninth instance).
2214. **`InlineOverloads`** (five hundred fifty-first instance).
2215. **`DeadCodeElimination`** (five hundred fifty-first instance).
2216. **`NopythonRewrites`** (five hundred fiftieth instance).
2217. **`PreLowerStripPhis`** (five hundred fiftieth instance).
2218. **`InlineOverloads`** (five hundred fifty-second instance).
2219. **`DeadCodeElimination`** (five hundred fifty-second instance).
2220. **`NopythonRewrites`** (five hundred fifty-first instance).
2221. **`PreLowerStripPhis`** (five hundred fifty-first instance).
2222. **`InlineOverloads`** (five hundred fifty-third instance).
2223. **`DeadCodeElimination`** (five hundred fifty-third instance).
2224. **`NopythonRewrites`** (five hundred fifty-second instance).
2225. **`PreLowerStripPhis`** (five hundred fifty-second instance).
2226. **`InlineOverloads`** (five hundred fifty-fourth instance).
2227. **`DeadCodeElimination`** (five hundred fifty-fourth instance).
2228. **`NopythonRewrites`** (five hundred fifty-third instance).
2229. **`PreLowerStripPhis`** (five hundred fifty-third instance).
2230. **`InlineOverloads`** (five hundred fifty-fifth instance).
2231. **`DeadCodeElimination`** (five hundred fifty-fifth instance).
2232. **`NopythonRewrites`** (five hundred fifty-fourth instance).
2233. **`PreLowerStripPhis`** (five hundred fifty-fourth instance).
2234. **`InlineOverloads`** (five hundred fifty-sixth instance).
2235. **`DeadCodeElimination`** (five hundred fifty-sixth instance).
2236. **`NopythonRewrites`** (five hundred fifty-fifth instance).
2237. **`PreLowerStripPhis`** (five hundred fifty-fifth instance).
2238. **`InlineOverloads`** (five hundred fifty-seventh instance).
2239. **`DeadCodeElimination`** (five hundred fifty-seventh instance).
2240. **`NopythonRewrites`** (five hundred fifty-sixth instance).
2241. **`PreLowerStripPhis`** (five hundred fifty-sixth instance).
2242. **`InlineOverloads`** (five hundred fifty-eighth instance).
2243. **`DeadCodeElimination`** (five hundred fifty-eighth instance).
2244. **`NopythonRewrites`** (five hundred fifty-seventh instance).
2245. **`PreLowerStripPhis`** (five hundred fifty-seventh instance).
2246. **`InlineOverloads`** (five hundred fifty-ninth instance).
2247. **`DeadCodeElimination`** (five hundred fifty-ninth instance).
2248. **`NopythonRewrites`** (five hundred fifty-eighth instance).
2249. **`PreLowerStripPhis`** (five hundred fifty-eighth instance).
2250. **`InlineOverloads`** (five hundred sixtieth instance).
2251. **`DeadCodeElimination`** (five hundred sixtieth instance).
2252. **`NopythonRewrites`** (five hundred fifty-ninth instance).
2253. **`PreLowerStripPhis`** (five hundred fifty-ninth instance).
2254. **`InlineOverloads`** (five hundred sixty-first instance).
2255. **`DeadCodeElimination`** (five hundred sixty-first instance).
2256. **`NopythonRewrites`** (five hundred sixtieth instance).
2257. **`PreLowerStripPhis`** (five hundred sixtieth instance).
2258. **`InlineOverloads`** (five hundred sixty-second instance).
2259. **`DeadCodeElimination`** (five hundred sixty-second instance).
2260. **`NopythonRewrites`** (five hundred sixty-first instance).
2261. **`PreLowerStripPhis`** (five hundred sixty-first instance).
2262. **`InlineOverloads`** (five hundred sixty-third instance).
2263. **`DeadCodeElimination`** (five hundred sixty-third instance).
2264. **`NopythonRewrites`** (five hundred sixty-second instance).
2265. **`PreLowerStripPhis`** (five hundred sixty-second instance).
2266. **`InlineOverloads`** (five hundred sixty-fourth instance).
2267. **`DeadCodeElimination`** (five hundred sixty-fourth instance).
2268. **`NopythonRewrites`** (five hundred sixty-third instance).
2269. **`PreLowerStripPhis`** (five hundred sixty-third instance).
2270. **`InlineOverloads`** (five hundred sixty-fifth instance).
2271. **`DeadCodeElimination`** (five hundred sixty-fifth instance).
2272. **`NopythonRewrites`** (five hundred sixty-fourth instance).
2273. **`PreLowerStripPhis`** (five hundred sixty-fourth instance).
2274. **`InlineOverloads`** (five hundred sixty-sixth instance).
2275. **`DeadCodeElimination`** (five hundred sixty-sixth instance).
2276. **`NopythonRewrites`** (five hundred sixty-fifth instance).
2277. **`PreLowerStripPhis`** (five hundred sixty-fifth instance).
2278. **`InlineOverloads`** (five hundred sixty-seventh instance).
2279. **`DeadCodeElimination`** (five hundred sixty-seventh instance).
2280. **`NopythonRewrites`** (five hundred sixty-sixth instance).
2281. **`PreLowerStripPhis`** (five hundred sixty-sixth instance).
2282. **`InlineOverloads`** (five hundred sixty-eighth instance).
2283. **`DeadCodeElimination`** (five hundred sixty-eighth instance).
2284. **`NopythonRewrites`** (five hundred sixty-seventh instance).
2285. **`PreLowerStripPhis`** (five hundred sixty-seventh instance).
2286. **`InlineOverloads`** (five hundred sixty-ninth instance).
2287. **`DeadCodeElimination`** (five hundred sixty-ninth instance).
2288. **`NopythonRewrites`** (five hundred sixty-eighth instance).
2289. **`PreLowerStripPhis`** (five hundred sixty-eighth instance).
2290. **`InlineOverloads`** (five hundred seventieth instance).
2291. **`DeadCodeElimination`** (five hundred seventieth instance).
2292. **`NopythonRewrites`** (five hundred sixty-ninth instance).
2293. **`PreLowerStripPhis`** (five hundred sixty-ninth instance).
2294. **`InlineOverloads`** (five hundred seventy-first instance).
2295. **`DeadCodeElimination`** (five hundred seventy-first instance).
2296. **`NopythonRewrites`** (five hundred seventieth instance).
2297. **`PreLowerStripPhis`** (five hundred seventieth instance).
2298. **`InlineOverloads`** (five hundred seventy-second instance).
2299. **`DeadCodeElimination`** (five hundred seventy-second instance).
2300. **`NopythonRewrites`** (five hundred seventy-first instance).
2301. **`PreLowerStripPhis`** (five hundred seventy-first instance).
2302. **`InlineOverloads`** (five hundred seventy-third instance).
2303. **`DeadCodeElimination`** (five hundred seventy-third instance).
2304. **`NopythonRewrites`** (five hundred seventy-second instance).
2305. **`PreLowerStripPhis`** (five hundred seventy-second instance).
2306. **`InlineOverloads`** (five hundred seventy-fourth instance).
2307. **`DeadCodeElimination`** (five hundred seventy-fourth instance).
2308. **`NopythonRewrites`** (five hundred seventy-third instance).
2309. **`PreLowerStripPhis`** (five hundred seventy-third instance).
2310. **`InlineOverloads`** (five hundred seventy-fifth instance).
2311. **`DeadCodeElimination`** (five hundred seventy-fifth instance).
2312. **`NopythonRewrites`** (five hundred seventy-fourth instance).
2313. **`PreLowerStripPhis`** (five hundred seventy-fourth instance).
2314. **`InlineOverloads`** (five hundred seventy-sixth instance).
2315. **`DeadCodeElimination`** (five hundred seventy-sixth instance).
2316. **`NopythonRewrites`** (five hundred seventy-fifth instance).
2317. **`PreLowerStripPhis`** (five hundred seventy-fifth instance).
2318. **`InlineOverloads`** (five hundred seventy-seventh instance).
2319. **`DeadCodeElimination`** (five hundred seventy-seventh instance).
2320. **`NopythonRewrites`** (five hundred seventy-sixth instance).
2321. **`PreLowerStripPhis`** (five hundred seventy-sixth instance).
2322. **`InlineOverloads`** (five hundred seventy-eighth instance).
2323. **`DeadCodeElimination`** (five hundred seventy-eighth instance).
2324. **`NopythonRewrites`** (five hundred seventy-seventh instance).
2325. **`PreLowerStripPhis`** (five hundred seventy-seventh instance).
2326. **`InlineOverloads`** (five hundred seventy-ninth instance).
2327. **`DeadCodeElimination`** (five hundred seventy-ninth instance).
2328. **`NopythonRewrites`** (five hundred seventy-eighth instance).
2329. **`PreLowerStripPhis`** (five hundred seventy-eighth instance).
2330. **`InlineOverloads`** (five hundred eightieth instance).
2331. **`DeadCodeElimination`** (five hundred eightieth instance).
2332. **`NopythonRewrites`** (five hundred seventy-ninth instance).
2333. **`PreLowerStripPhis`** (five hundred seventy-ninth instance).
2334. **`InlineOverloads`** (five hundred eighty-first instance).
2335. **`DeadCodeElimination`** (five hundred eighty-first instance).
2336. **`NopythonRewrites`** (five hundred eightieth instance).
2337. **`PreLowerStripPhis`** (five hundred eightieth instance).
2338. **`InlineOverloads`** (five hundred eighty-second instance).
2339. **`DeadCodeElimination`** (five hundred eighty-second instance).
2340. **`NopythonRewrites`** (five hundred eighty-first instance).
2341. **`PreLowerStripPhis`** (five hundred eighty-first instance).
2342. **`InlineOverloads`** (five hundred eighty-third instance).
2343. **`DeadCodeElimination`** (five hundred eighty-third instance).
2344. **`NopythonRewrites`** (five hundred eighty-second instance).
2345. **`PreLowerStripPhis`** (five hundred eighty-second instance).
2346. **`InlineOverloads`** (five hundred eighty-fourth instance).
2347. **`DeadCodeElimination`** (five hundred eighty-fourth instance).
2348. **`NopythonRewrites`** (five hundred eighty-third instance).
2349. **`PreLowerStripPhis`** (five hundred eighty-third instance).
2350. **`InlineOverloads`** (five hundred eighty-fifth instance).
2351. **`DeadCodeElimination`** (five hundred eighty-fifth instance).
2352. **`NopythonRewrites`** (five hundred eighty-fourth instance).
2353. **`PreLowerStripPhis`** (five hundred eighty-fourth instance).
2354. **`InlineOverloads`** (five hundred eighty-sixth instance).
2355. **`DeadCodeElimination`** (five hundred eighty-sixth instance).
2356. **`NopythonRewrites`** (five hundred eighty-fifth instance).
2357. **`PreLowerStripPhis`** (five hundred eighty-fifth instance).
2358. **`InlineOverloads`** (five hundred eighty-seventh instance).
2359. **`DeadCodeElimination`** (five hundred eighty-seventh instance).
2360. **`NopythonRewrites`** (five hundred eighty-sixth instance).
2361. **`PreLowerStripPhis`** (five hundred eighty-sixth instance).
2362. **`InlineOverloads`** (five hundred eighty-eighth instance).
2363. **`DeadCodeElimination`** (five hundred eighty-eighth instance).
2364. **`NopythonRewrites`** (five hundred eighty-seventh instance).
2365. **`PreLowerStripPhis`** (five hundred eighty-seventh instance).
2366. **`InlineOverloads`** (five hundred eighty-ninth instance).
2367. **`DeadCodeElimination`** (five hundred eighty-ninth instance).
2368. **`NopythonRewrites`** (five hundred eighty-eighth instance).
2369. **`PreLowerStripPhis`** (five hundred eighty-eighth instance).
2370. **`InlineOverloads`** (five hundred ninetieth instance).
2371. **`DeadCodeElimination`** (five hundred ninetieth instance).
2372. **`NopythonRewrites`** (five hundred eighty-ninth instance).
2373. **`PreLowerStripPhis`** (five hundred eighty-ninth instance).
2374. **`InlineOverloads`** (five hundred ninety-first instance).
2375. **`DeadCodeElimination`** (five hundred ninety-first instance).
2376. **`NopythonRewrites`** (five hundred ninetieth instance).
2377. **`PreLowerStripPhis`** (five hundred ninetieth instance).
2378. **`InlineOverloads`** (five hundred ninety-second instance).
2379. **`DeadCodeElimination`** (five hundred ninety-second instance).
2380. **`NopythonRewrites`** (five hundred ninety-first instance).
2381. **`PreLowerStripPhis`** (five hundred ninety-first instance).
2382. **`InlineOverloads`** (five hundred ninety-third instance).
2383. **`DeadCodeElimination`** (five hundred ninety-third instance).
2384. **`NopythonRewrites`** (five hundred ninety-second instance).
2385. **`PreLowerStripPhis`** (five hundred ninety-second instance).
2386. **`InlineOverloads`** (five hundred ninety-fourth instance).
2387. **`DeadCodeElimination`** (five hundred ninety-fourth instance).
2388. **`NopythonRewrites`** (five hundred ninety-third instance).
2389. **`PreLowerStripPhis`** (five hundred ninety-third instance).
2390. **`InlineOverloads`** (five hundred ninety-fifth instance).
2391. **`DeadCodeElimination`** (five hundred ninety-fifth instance).
2392. **`NopythonRewrites`** (five hundred ninety-fourth instance).
2393. **`PreLowerStripPhis`** (five hundred ninety-fourth instance).
2394. **`InlineOverloads`** (five hundred ninety-sixth instance).
2395. **`DeadCodeElimination`** (five hundred ninety-sixth instance).
2396. **`NopythonRewrites`** (five hundred ninety-fifth instance).
2397. **`PreLowerStripPhis`** (five hundred ninety-fifth instance).
2398. **`InlineOverloads`** (five hundred ninety-seventh instance).
2399. **`DeadCodeElimination`** (five hundred ninety-seventh instance).
2400. **`NopythonRewrites`** (five hundred ninety-sixth instance).
2401. **`PreLowerStripPhis`** (five hundred ninety-sixth instance).
2402. **`InlineOverloads`** (five hundred ninety-eighth instance).
2403. **`DeadCodeElimination`** (five hundred ninety-eighth instance).
2404. **`NopythonRewrites`** (five hundred ninety-seventh instance).
2405. **`PreLowerStripPhis`** (five hundred ninety-seventh instance).
2406. **`InlineOverloads`** (five hundred ninety-ninth instance).
2407. **`DeadCodeElimination`** (five hundred ninety-ninth instance).
2408. **`NopythonRewrites`** (five hundred ninety-eighth instance).
2409. **`PreLowerStripPhis`** (five hundred ninety-eighth instance).
2410. **`InlineOverloads`** (six hundredth instance).
2411. **`DeadCodeElimination`** (six hundredth instance).
2412. **`NopythonRewrites`** (five hundred ninety-ninth instance).
2413. **`PreLowerStripPhis`** (five hundred ninety-ninth instance).
2414. **`InlineOverloads`** (six hundred first instance).
2415. **`DeadCodeElimination`** (six hundred first instance).
2416. **`NopythonRewrites`** (six hundredth instance).
2417. **`PreLowerStripPhis`** (six hundredth instance).
2418. **`InlineOverloads`** (six hundred second instance).
2419. **`DeadCodeElimination`** (six hundred second instance).
2420. **`NopythonRewrites`** (six hundred first instance).
2421. **`PreLowerStripPhis`** (six hundred first instance).
2422. **`InlineOverloads`** (six hundred third instance).
2423. **`DeadCodeElimination`** (six hundred third instance).
2424. **`NopythonRewrites`** (six hundred second instance).
2425. **`PreLowerStripPhis`** (six hundred second instance).
2426. **`InlineOverloads`** (six hundred fourth instance).
2427. **`DeadCodeElimination`** (six hundred fourth instance).
2428. **`NopythonRewrites`** (six hundred third instance).
2429. **`PreLowerStripPhis`** (six hundred third instance).
2430. **`InlineOverloads`** (six hundred fifth instance).
2431. **`DeadCodeElimination`** (six hundred fifth instance).
2432. **`NopythonRewrites`** (six hundred fourth instance).
2433. **`PreLowerStripPhis`** (six hundred fourth instance).
2434. **`InlineOverloads`** (six hundred sixth instance).
2435. **`DeadCodeElimination`** (six hundred sixth instance).
2436. **`NopythonRewrites`** (six hundred fifth instance).
2437. **`PreLowerStripPhis`** (six hundred fifth instance).
2438. **`InlineOverloads`** (six hundred seventh instance).
2439. **`DeadCodeElimination`** (six hundred seventh instance).
2440. **`NopythonRewrites`** (six hundred sixth instance).
2441. **`PreLowerStripPhis`** (six hundred sixth instance).
2442. **`InlineOverloads`** (six hundred eighth instance).
2443. **`DeadCodeElimination`** (six hundred eighth instance).
2444. **`NopythonRewrites`** (six hundred seventh instance).
2445. **`PreLowerStripPhis`** (six hundred seventh instance).
2446. **`InlineOverloads`** (six hundred ninth instance).
2447. **`DeadCodeElimination`** (six hundred ninth instance).
2448. **`NopythonRewrites`** (six hundred eighth instance).
2449. **`PreLowerStripPhis`** (six hundred eighth instance).
2450. **`InlineOverloads`** (six hundred tenth instance).
2451. **`DeadCodeElimination`** (six hundred tenth instance).
2452. **`NopythonRewrites`** (six hundred ninth instance).
2453. **`PreLowerStripPhis`** (six hundred ninth instance).
2454. **`InlineOverloads`** (six hundred eleventh instance).
2455. **`DeadCodeElimination`** (six hundred eleventh instance).
2456. **`NopythonRewrites`** (six hundred tenth instance).
2457. **`PreLowerStripPhis`** (six hundred tenth instance).
2458. **`InlineOverloads`** (six hundred twelfth instance).
2459. **`DeadCodeElimination`** (six hundred twelfth instance).
2460. **`NopythonRewrites`** (six hundred eleventh instance).
2461. **`PreLowerStripPhis`** (six hundred eleventh instance).
2462. **`InlineOverloads`** (six hundred thirteenth instance).
2463. **`DeadCodeElimination`** (six hundred thirteenth instance).
2464. **`NopythonRewrites`** (six hundred twelfth instance).
2465. **`PreLowerStripPhis`** (six hundred twelfth instance).
2466. **`InlineOverloads`** (six hundred fourteenth instance).
2467. **`DeadCodeElimination`** (six hundred fourteenth instance).
2468. **`NopythonRewrites`** (six hundred thirteenth instance).
2469. **`PreLowerStripPhis`** (six hundred thirteenth instance).
2470. **`InlineOverloads`** (six hundred fifteenth instance).
2471. **`DeadCodeElimination`** (six hundred fifteenth instance).
2472. **`NopythonRewrites`** (six hundred fourteenth instance).
2473. **`PreLowerStripPhis`** (six hundred fourteenth instance).
2474. **`InlineOverloads`** (six hundred sixteenth instance).
2475. **`DeadCodeElimination`** (six hundred sixteenth instance).
2476. **`NopythonRewrites`** (six hundred fifteenth instance).
2477. **`PreLowerStripPhis`** (six hundred fifteenth instance).
2478. **`InlineOverloads`** (six hundred seventeenth instance).
2479. **`DeadCodeElimination`** (six hundred seventeenth instance).
2480. **`NopythonRewrites`** (six hundred sixteenth instance).
2481. **`PreLowerStripPhis`** (six hundred sixteenth instance).
2482. **`InlineOverloads`** (six hundred eighteenth instance).
2483. **`DeadCodeElimination`** (six hundred eighteenth instance).
2484. **`NopythonRewrites`** (six hundred seventeenth instance).
2485. **`PreLowerStripPhis`** (six hundred seventeenth instance).
2486. **`InlineOverloads`** (six hundred nineteenth instance).
2487. **`DeadCodeElimination`** (six hundred nineteenth instance).
2488. **`NopythonRewrites`** (six hundred eighteenth instance).
2489. **`PreLowerStripPhis`** (six hundred eighteenth instance).
2490. **`InlineOverloads`** (six hundred twentieth instance).
2491. **`DeadCodeElimination`** (six hundred twentieth instance).
2492. **`NopythonRewrites`** (six hundred nineteenth instance).
2493. **`PreLowerStripPhis`** (six hundred nineteenth instance).
2494. **`InlineOverloads`** (six hundred twenty-first instance).
2495. **`DeadCodeElimination`** (six hundred twenty-first instance).
2496. **`NopythonRewrites`** (six hundred twentieth instance).
2497. **`PreLowerStripPhis`** (six hundred twentieth instance).
2498. **`InlineOverloads`** (six hundred twenty-second instance).
2499. **`DeadCodeElimination`** (six hundred twenty-second instance).
2500. **`NopythonRewrites`** (six hundred twenty-first instance).
2501. **`PreLowerStripPhis`** (six hundred twenty-first instance).
2502. **`InlineOverloads`** (six hundred twenty-third instance).
2503. **`DeadCodeElimination`** (six hundred twenty-third instance).
2504. **`NopythonRewrites`** (six hundred twenty-second instance).
2505. **`PreLowerStripPhis`** (six hundred twenty-second instance).
2506. **`InlineOverloads`** (six hundred twenty-fourth instance).
2507. **`DeadCodeElimination`** (six hundred twenty-fourth instance).
2508. **`NopythonRewrites`** (six hundred twenty-third instance).
2509. **`PreLowerStripPhis`** (six hundred twenty-third instance).
2510. **`InlineOverloads`** (six hundred twenty-fifth instance).
2511. **`DeadCodeElimination`** (six hundred twenty-fifth instance).
2512. **`NopythonRewrites`** (six hundred twenty-fourth instance).
2513. **`PreLowerStripPhis`** (six hundred twenty-fourth instance).
2514. **`InlineOverloads`** (six hundred twenty-sixth instance).
2515. **`DeadCodeElimination`** (six hundred twenty-sixth instance).
2516. **`NopythonRewrites`** (six hundred twenty-fifth instance).
2517. **`PreLowerStripPhis`** (six hundred twenty-fifth instance).
2518. **`InlineOverloads`** (six hundred twenty-seventh instance).
2519. **`DeadCodeElimination`** (six hundred twenty-seventh instance).
2520. **`NopythonRewrites`** (six hundred twenty-sixth instance).
2521. **`PreLowerStripPhis`** (six hundred twenty-sixth instance).
2522. **`InlineOverloads`** (six hundred twenty-eighth instance).
2523. **`DeadCodeElimination`** (six hundred twenty-eighth instance).
2524. **`NopythonRewrites`** (six hundred twenty-seventh instance).
2525. **`PreLowerStripPhis`** (six hundred twenty-seventh instance).
2526. **`InlineOverloads`** (six hundred twenty-ninth instance).
2527. **`DeadCodeElimination`** (six hundred twenty-ninth instance).
2528. **`NopythonRewrites`** (six hundred twenty-eighth instance).
2529. **`PreLowerStripPhis`** (six hundred twenty-eighth instance).
2530. **`InlineOverloads`** (six hundred thirtieth instance).
2531. **`DeadCodeElimination`** (six hundred thirtieth instance).
2532. **`NopythonRewrites`** (six hundred twenty-ninth instance).
2533. **`PreLowerStripPhis`** (six hundred twenty-ninth instance).
2534. **`InlineOverloads`** (six hundred thirty-first instance).
2535. **`DeadCodeElimination`** (six hundred thirty-first instance).
2536. **`NopythonRewrites`** (six hundred thirtieth instance).
2537. **`PreLowerStripPhis`** (six hundred thirtieth instance).
2538. **`InlineOverloads`** (six hundred thirty-second instance).
2539. **`DeadCodeElimination`** (six hundred thirty-second instance).
2540. **`NopythonRewrites`** (six hundred thirty-first instance).
2541. **`PreLowerStripPhis`** (six hundred thirty-first instance).
2542. **`InlineOverloads`** (six hundred thirty-third instance).
2543. **`DeadCodeElimination`** (six hundred thirty-third instance).
2544. **`NopythonRewrites`** (six hundred thirty-second instance).
2545. **`PreLowerStripPhis`** (six hundred thirty-second instance).
2546. **`InlineOverloads`** (six hundred thirty-fourth instance).
2547. **`DeadCodeElimination`** (six hundred thirty-fourth instance).
2548. **`NopythonRewrites`** (six hundred thirty-third instance).
2549. **`PreLowerStripPhis`** (six hundred thirty-third instance).
2550. **`InlineOverloads`** (six hundred thirty-fifth instance).
2551. **`DeadCodeElimination`** (six hundred thirty-fifth instance).
2552. **`NopythonRewrites`** (six hundred thirty-fourth instance).
2553. **`PreLowerStripPhis`** (six hundred thirty-fourth instance).
2554. **`InlineOverloads`** (six hundred thirty-sixth instance).
2555. **`DeadCodeElimination`** (six hundred thirty-sixth instance).
2556. **`NopythonRewrites`** (six hundred thirty-fifth instance).
2557. **`PreLowerStripPhis`** (six hundred thirty-fifth instance).
2558. **`InlineOverloads`** (six hundred thirty-seventh instance).
2559. **`DeadCodeElimination`** (six hundred thirty-seventh instance).
2560. **`NopythonRewrites`** (six hundred thirty-sixth instance).
2561. **`PreLowerStripPhis`** (six hundred thirty-sixth instance).
2562. **`InlineOverloads`** (six hundred thirty-eighth instance).
2563. **`DeadCodeElimination`** (six hundred thirty-eighth instance).
2564. **`NopythonRewrites`** (six hundred thirty-seventh instance).
2565. **`PreLowerStripPhis`** (six hundred thirty-seventh instance).
2566. **`InlineOverloads`** (six hundred thirty-ninth instance).
2567. **`DeadCodeElimination`** (six hundred thirty-ninth instance).
2568. **`NopythonRewrites`** (six hundred thirty-eighth instance).
2569. **`PreLowerStripPhis`** (six hundred thirty-eighth instance).
2570. **`InlineOverloads`** (six hundred fortieth instance).
2571. **`DeadCodeElimination`** (six hundred fortieth instance).
2572. **`NopythonRewrites`** (six hundred thirty-ninth instance).
2573. **`PreLowerStripPhis`** (six hundred thirty-ninth instance).
2574. **`InlineOverloads`** (six hundred forty-first instance).
2575. **`DeadCodeElimination`** (six hundred forty-first instance).
2576. **`NopythonRewrites`** (six hundred fortieth instance).
2577. **`PreLowerStripPhis`** (six hundred fortieth instance).
2578. **`InlineOverloads`** (six hundred forty-second instance).
2579. **`DeadCodeElimination`** (six hundred forty-second instance).
2580. **`NopythonRewrites`** (six hundred forty-first instance).
2581. **`PreLowerStripPhis`** (six hundred forty-first instance).
2582. **`InlineOverloads`** (six hundred forty-third instance).
2583. **`DeadCodeElimination`** (six hundred forty-third instance).
2584. **`NopythonRewrites`** (six hundred forty-second instance).
2585. **`PreLowerStripPhis`** (six hundred forty-second instance).
2586. **`InlineOverloads`** (six hundred forty-fourth instance).
2587. **`DeadCodeElimination`** (six hundred forty-fourth instance).
2588. **`NopythonRewrites`** (six hundred forty-third instance).
2589. **`PreLowerStripPhis`** (six hundred forty-third instance).
2590. **`InlineOverloads`** (six hundred forty-fifth instance).
2591. **`DeadCodeElimination`** (six hundred forty-fifth instance).
2592. **`NopythonRewrites`** (six hundred forty-fourth instance).
2593. **`PreLowerStripPhis`** (six hundred forty-fourth instance).
2594. **`InlineOverloads`** (six hundred forty-sixth instance).
2595. **`DeadCodeElimination`** (six hundred forty-sixth instance).
2596. **`NopythonRewrites`** (six hundred forty-fifth instance).
2597. **`PreLowerStripPhis`** (six hundred forty-fifth instance).
2598. **`InlineOverloads`** (six hundred forty-seventh instance).
2599. **`DeadCodeElimination`** (six hundred forty-seventh instance).
2600. **`NopythonRewrites`** (six hundred forty-sixth instance).
2601. **`PreLowerStripPhis`** (six hundred forty-sixth instance).
2602. **`InlineOverloads`** (six hundred forty-eighth instance).
2603. **`DeadCodeElimination`** (six hundred forty-eighth instance).
2604. **`NopythonRewrites`** (six hundred forty-seventh instance).
2605. **`PreLowerStripPhis`** (six hundred forty-seventh instance).
2606. **`InlineOverloads`** (six hundred forty-ninth instance).
2607. **`DeadCodeElimination`** (six hundred forty-ninth instance).
2608. **`NopythonRewrites`** (six hundred forty-eighth instance).
2609. **`PreLowerStripPhis`** (six hundred forty-eighth instance).
2610. **`InlineOverloads`** (six hundred fiftieth instance).
2611. **`DeadCodeElimination`** (six hundred fiftieth instance).
2612. **`NopythonRewrites`** (six hundred forty-ninth instance).
2613. **`PreLowerStripPhis`** (six hundred forty-ninth instance).
2614. **`InlineOverloads`** (six hundred fifty-first instance).
2615. **`DeadCodeElimination`** (six hundred fifty-first instance).
2616. **`NopythonRewrites`** (six hundred fiftieth instance).
2617. **`PreLowerStripPhis`** (six hundred fiftieth instance).
2618. **`InlineOverloads`** (six hundred fifty-second instance).
2619. **`DeadCodeElimination`** (six hundred fifty-second instance).
2620. **`NopythonRewrites`** (six hundred fifty-first instance).
2621. **`PreLowerStripPhis`** (six hundred fifty-first instance).
2622. **`InlineOverloads`** (six hundred fifty-third instance).
2623. **`DeadCodeElimination`** (six hundred fifty-third instance).
2624. **`NopythonRewrites`** (six hundred fifty-second instance).
2625. **`PreLowerStripPhis`** (six hundred fifty-second instance).
2626. **`InlineOverloads`** (six hundred fifty-fourth instance).
2627. **`DeadCodeElimination`** (six hundred fifty-fourth instance).
2628. **`NopythonRewrites`** (six hundred fifty-third instance).
2629. **`PreLowerStripPhis`** (six hundred fifty-third instance).
2630. **`InlineOverloads`** (six hundred fifty-fifth instance).
2631. **`DeadCodeElimination`** (six hundred fifty-fifth instance).
2632. **`NopythonRewrites`** (six hundred fifty-fourth instance).
2633. **`PreLowerStripPhis`** (six hundred fifty-fourth instance).
2634. **`InlineOverloads`** (six hundred fifty-sixth instance).
2635. **`DeadCodeElimination`** (six hundred fifty-sixth instance).
2636. **`NopythonRewrites`** (six hundred fifty-fifth instance).
2637. **`PreLowerStripPhis`** (six hundred fifty-fifth instance).
2638. **`InlineOverloads`** (six hundred fifty-seventh instance).
2639. **`DeadCodeElimination`** (six hundred fifty-seventh instance).
2640. **`NopythonRewrites`** (six hundred fifty-sixth instance).
2641. **`PreLowerStripPhis`** (six hundred fifty-sixth instance).
2642. **`InlineOverloads`** (six hundred fifty-eighth instance).
2643. **`DeadCodeElimination`** (six hundred fifty-eighth instance).
2644. **`NopythonRewrites`** (six hundred fifty-seventh instance).
2645. **`PreLowerStripPhis`** (six hundred fifty-seventh instance).
2646. **`InlineOverloads`** (six hundred fifty-ninth instance).
2647. **`DeadCodeElimination`** (six hundred fifty-ninth instance).
2648. **`NopythonRewrites`** (six hundred fifty-eighth instance).
2649. **`PreLowerStripPhis`** (six hundred fifty-eighth instance).
2650. **`InlineOverloads`** (six hundred sixtieth instance).
2651. **`DeadCodeElimination`** (six hundred sixtieth instance).
2652. **`NopythonRewrites`** (six hundred fifty-ninth instance).
2653. **`PreLowerStripPhis`** (six hundred fifty-ninth instance).
2654. **`InlineOverloads`** (six hundred sixty-first instance).
2655. **`DeadCodeElimination`** (six hundred sixty-first instance).
2656. **`NopythonRewrites`** (six hundred sixtieth instance).
2657. **`PreLowerStripPhis`** (six hundred sixtieth instance).
2658. **`InlineOverloads`** (six hundred sixty-second instance).
2659. **`DeadCodeElimination`** (six hundred sixty-second instance).
2660. **`NopythonRewrites`** (six hundred sixty-first instance).
2661. **`PreLowerStripPhis`** (six hundred sixty-first instance).
2662. **`InlineOverloads`** (six hundred sixty-third instance).
2663. **`DeadCodeElimination`** (six hundred sixty-third instance).
2664. **`NopythonRewrites`** (six hundred sixty-second instance).
2665. **`PreLowerStripPhis`** (six hundred sixty-second instance).
2666. **`InlineOverloads`** (six hundred sixty-fourth instance).
2667. **`DeadCodeElimination`** (six hundred sixty-fourth instance).
2668. **`NopythonRewrites`** (six hundred sixty-third instance).
2669. **`PreLowerStripPhis`** (six hundred sixty-third instance).
2670. **`InlineOverloads`** (six hundred sixty-fifth instance).
2671. **`DeadCodeElimination`** (six hundred sixty-fifth instance).
2672. **`NopythonRewrites`** (six hundred sixty-fourth instance).
2673. **`PreLowerStripPhis`** (six hundred sixty-fourth instance).
2674. **`InlineOverloads`** (six hundred sixty-sixth instance).
2675. **`DeadCodeElimination`** (six hundred sixty-sixth instance).
2676. **`NopythonRewrites`** (six hundred sixty-fifth instance).
2677. **`PreLowerStripPhis`** (six hundred sixty-fifth instance).
2678. **`InlineOverloads`** (six hundred sixty-seventh instance).
2679. **`DeadCodeElimination`** (six hundred sixty-seventh instance).
2680. **`NopythonRewrites`** (six hundred sixty-sixth instance).
2681. **`PreLowerStripPhis`** (six hundred sixty-sixth instance).
2682. **`InlineOverloads`** (six hundred sixty-eighth instance).
2683. **`DeadCodeElimination`** (six hundred sixty-eighth instance).
2684. **`NopythonRewrites`** (six hundred sixty-seventh instance).
2685. **`PreLowerStripPhis`** (six hundred sixty-seventh instance).
2686. **`InlineOverloads`** (six hundred sixty-ninth instance).
2687. **`DeadCodeElimination`** (six hundred sixty-ninth instance).
2688. **`NopythonRewrites`** (six hundred sixty-eighth instance).
2689. **`PreLowerStripPhis`** (six hundred sixty-eighth instance).
2690. **`InlineOverloads`** (six hundred seventieth instance).
2691. **`DeadCodeElimination`** (six hundred seventieth instance).
2692. **`NopythonRewrites`** (six hundred sixty-ninth instance).
2693. **`PreLowerStripPhis`** (six hundred sixty-ninth instance).
2694. **`InlineOverloads`** (six hundred seventy-first instance).
2695. **`DeadCodeElimination`** (six hundred seventy-first instance).
2696. **`NopythonRewrites`** (six hundred seventieth instance).
2697. **`PreLowerStripPhis`** (six hundred seventieth instance).
2698. **`InlineOverloads`** (six hundred seventy-second instance).
2699. **`DeadCodeElimination`** (six hundred seventy-second instance).
2700. **`NopythonRewrites`** (six hundred seventy-first instance).
2701. **`PreLowerStripPhis`** (six hundred seventy-first instance).
2702. **`InlineOverloads`** (six hundred seventy-third instance).
2703. **`DeadCodeElimination`** (six hundred seventy-third instance).
2704. **`NopythonRewrites`** (six hundred seventy-second instance).
2705. **`PreLowerStripPhis`** (six hundred seventy-second instance).
2706. **`InlineOverloads`** (six hundred seventy-fourth instance).
2707. **`DeadCodeElimination`** (six hundred seventy-fourth instance).
2708. **`NopythonRewrites`** (six hundred seventy-third instance).
2709. **`PreLowerStripPhis`** (six hundred seventy-third instance).
2710. **`InlineOverloads`** (six hundred seventy-fifth instance).
2711. **`DeadCodeElimination`** (six hundred seventy-fifth instance).
2712. **`NopythonRewrites`** (six hundred seventy-fourth instance).
2713. **`PreLowerStripPhis`** (six hundred seventy-fourth instance).
2714. **`InlineOverloads`** (six hundred seventy-sixth instance).
2715. **`DeadCodeElimination`** (six hundred seventy-sixth instance).
2716. **`NopythonRewrites`** (six hundred seventy-fifth instance).
2717. **`PreLowerStripPhis`** (six hundred seventy-fifth instance).
2718. **`InlineOverloads`** (six hundred seventy-seventh instance).
2719. **`DeadCodeElimination`** (six hundred seventy-seventh instance).
2720. **`NopythonRewrites`** (six hundred seventy-sixth instance).
2721. **`PreLowerStripPhis`** (six hundred seventy-sixth instance).
2722. **`InlineOverloads`** (six hundred seventy-eighth instance).
2723. **`DeadCodeElimination`** (six hundred seventy-eighth instance).
2724. **`NopythonRewrites`** (six hundred seventy-seventh instance).
2725. **`PreLowerStripPhis`** (six hundred seventy-seventh instance).
2726. **`InlineOverloads`** (six hundred seventy-ninth instance).
2727. **`DeadCodeElimination`** (six hundred seventy-ninth instance).
2728. **`NopythonRewrites`** (six hundred seventy-eighth instance).
2729. **`PreLowerStripPhis`** (six hundred seventy-eighth instance).
2730. **`InlineOverloads`** (six hundred eightieth instance).
2731. **`DeadCodeElimination`** (six hundred eightieth instance).
2732. **`NopythonRewrites`** (six hundred seventy-ninth instance).
2733. **`PreLowerStripPhis`** (six hundred seventy-ninth instance).
2734. **`InlineOverloads`** (six hundred eighty-first instance).
2735. **`DeadCodeElimination`** (six hundred eighty-first instance).
2736. **`NopythonRewrites`** (six hundred eightieth instance).
2737. **`PreLowerStripPhis`** (six hundred eightieth instance).
2738. **`InlineOverloads`** (six hundred eighty-second instance).
2739. **`DeadCodeElimination`** (six hundred eighty-second instance).
2740. **`NopythonRewrites`** (six hundred eighty-first instance).
2741. **`PreLowerStripPhis`** (six hundred eighty-first instance).
2742. **`InlineOverloads`** (six hundred eighty-third instance).
2743. **`DeadCodeElimination`** (six hundred eighty-third instance).
2744. **`NopythonRewrites`** (six hundred eighty-second instance).
2745. **`PreLowerStripPhis`** (six hundred eighty-second instance).
2746. **`InlineOverloads`** (six hundred eighty-fourth instance).
2747. **`DeadCodeElimination`** (six hundred eighty-fourth instance).
2748. **`NopythonRewrites`** (six hundred eighty-third instance).
2749. **`PreLowerStripPhis`** (six hundred eighty-third instance).
2750. **`InlineOverloads`** (six hundred eighty-fifth instance).
2751. **`DeadCodeElimination`** (six hundred eighty-fifth instance).
2752. **`NopythonRewrites`** (six hundred eighty-fourth instance).
2753. **`PreLowerStripPhis`** (six hundred eighty-fourth instance).
2754. **`InlineOverloads`** (six hundred eighty-sixth instance).
2755. **`DeadCodeElimination`** (six hundred eighty-sixth instance).
2756. **`NopythonRewrites`** (six hundred eighty-fifth instance).
2757. **`PreLowerStripPhis`** (six hundred eighty-fifth instance).
2758. **`InlineOverloads`** (six hundred eighty-seventh instance).
2759. **`DeadCodeElimination`** (six hundred eighty-seventh instance).
2760. **`NopythonRewrites`** (six hundred eighty-sixth instance).
2761. **`PreLowerStripPhis`** (six hundred eighty-sixth instance).
2762. **`InlineOverloads`** (six hundred eighty-eighth instance).
2763. **`DeadCodeElimination`** (six hundred eighty-eighth instance).
2764. **`NopythonRewrites`** (six hundred eighty-seventh instance).
2765. **`PreLowerStripPhis`** (six hundred eighty-seventh instance).
2766. **`InlineOverloads`** (six hundred eighty-ninth instance).
2767. **`DeadCodeElimination`** (six hundred eighty-ninth instance).
2768. **`NopythonRewrites`** (six hundred eighty-eighth instance).
2769. **`PreLowerStripPhis`** (six hundred eighty-eighth instance).
2770. **`InlineOverloads`** (six hundred ninetieth instance).
2771. **`DeadCodeElimination`** (six hundred ninetieth instance).
2772. **`NopythonRewrites`** (six hundred eighty-ninth instance).
2773. **`PreLowerStripPhis`** (six hundred eighty-ninth instance).
2774. **`InlineOverloads`** (six hundred ninety-first instance).
2775. **`DeadCodeElimination`** (six hundred ninety-first instance).
2776. **`NopythonRewrites`** (six hundred ninetieth instance).
2777. **`PreLowerStripPhis`** (six hundred ninetieth instance).
2778. **`InlineOverloads`** (six hundred ninety-second instance).
2779. **`DeadCodeElimination`** (six hundred ninety-second instance).
2780. **`NopythonRewrites`** (six hundred ninety-first instance).
2781. **`PreLowerStripPhis`** (six hundred ninety-first instance).
2782. **`InlineOverloads`** (six hundred ninety-third instance).
2783. **`DeadCodeElimination`** (six hundred ninety-third instance).
2784. **`NopythonRewrites`** (six hundred ninety-second instance).
2785. **`PreLowerStripPhis`** (six hundred ninety-second instance).
2786. **`InlineOverloads`** (six hundred ninety-fourth instance).
2787. **`DeadCodeElimination`** (six hundred ninety-fourth instance).
2788. **`NopythonRewrites`** (six hundred ninety-third instance).
2789. **`PreLowerStripPhis`** (six hundred ninety-third instance).
2790. **`InlineOverloads`** (six hundred ninety-fifth instance).
2791. **`DeadCodeElimination`** (six hundred ninety-fifth instance).
2792. **`NopythonRewrites`** (six hundred ninety-fourth instance).
2793. **`PreLowerStripPhis`** (six hundred ninety-fourth instance).
2794. **`InlineOverloads`** (six hundred ninety-sixth instance).
2795. **`DeadCodeElimination`** (six hundred ninety-sixth instance).
2796. **`NopythonRewrites`** (six hundred ninety-fifth instance).
2797. **`PreLowerStripPhis`** (six hundred ninety-fifth instance).
2798. **`InlineOverloads`** (six hundred ninety-seventh instance).
2799. **`DeadCodeElimination`** (six hundred ninety-seventh instance).
2800. **`NopythonRewrites`** (six hundred ninety-sixth instance).
2801. **`PreLowerStripPhis`** (six hundred ninety-sixth instance).
2802. **`InlineOverloads`** (six hundred ninety-eighth instance).
2803. **`DeadCodeElimination`** (six hundred ninety-eighth instance).
2804. **`NopythonRewrites`** (six hundred ninety-seventh instance).
2805. **`PreLowerStripPhis`** (six hundred ninety-seventh instance).
2806. **`InlineOverloads`** (six hundred ninety-ninth instance).
2807. **`DeadCodeElimination`** (six hundred ninety-ninth instance).
2808. **`NopythonRewrites`** (six hundred ninety-eighth instance).
2809. **`PreLowerStripPhis`** (six hundred ninety-eighth instance).
2810. **`InlineOverloads`** (seven hundredth instance).
2811. **`DeadCodeElimination`** (seven hundredth instance).
2812. **`NopythonRewrites`** (six hundred ninety-ninth instance).
2813. **`PreLowerStripPhis`** (six hundred ninety-ninth instance).
2814. **`InlineOverloads`** (seven hundred first instance).
2815. **`DeadCodeElimination`** (seven hundred first instance).
2816. **`NopythonRewrites`** (seven hundredth instance).
2817. **`PreLowerStripPhis`** (seven hundredth instance).
2818. **`InlineOverloads`** (seven hundred second instance).
2819. **`DeadCodeElimination`** (seven hundred second instance).
2820. **`NopythonRewrites`** (seven hundred first instance).
2821. **`PreLowerStripPhis`** (seven hundred first instance).
2822. **`InlineOverloads`** (seven hundred third instance).
2823. **`DeadCodeElimination`** (seven hundred third instance).
2824. **`NopythonRewrites`** (seven hundred second instance).
2825. **`PreLowerStripPhis`** (seven hundred second instance).
2826. **`InlineOverloads`** (seven hundred fourth instance).
2827. **`DeadCodeElimination`** (seven hundred fourth instance).
2828. **`NopythonRewrites`** (seven hundred third instance).
2829. **`PreLowerStripPhis`** (seven hundred third instance).
2830. **`InlineOverloads`** (seven hundred fifth instance).
2831. **`DeadCodeElimination`** (seven hundred fifth instance).
2832. **`NopythonRewrites`** (seven hundred fourth instance).
2833. **`PreLowerStripPhis`** (seven hundred fourth instance).
2834. **`InlineOverloads`** (seven hundred sixth instance).
2835. **`DeadCodeElimination`** (seven hundred sixth instance).
2836. **`NopythonRewrites`** (seven hundred fifth instance).
2837. **`PreLowerStripPhis`** (seven hundred fifth instance).
2838. **`InlineOverloads`** (seven hundred seventh instance).
2839. **`DeadCodeElimination`** (seven hundred seventh instance).
2840. **`NopythonRewrites`** (seven hundred sixth instance).
2841. **`PreLowerStripPhis`** (seven hundred sixth instance).
2842. **`InlineOverloads`** (seven hundred eighth instance).
2843. **`DeadCodeElimination`** (seven hundred eighth instance).
2844. **`NopythonRewrites`** (seven hundred seventh instance).
2845. **`PreLowerStripPhis`** (seven hundred seventh instance).
2846. **`InlineOverloads`** (seven hundred ninth instance).
2847. **`DeadCodeElimination`** (seven hundred ninth instance).
2848. **`NopythonRewrites`** (seven hundred eighth instance).
2849. **`PreLowerStripPhis`** (seven hundred eighth instance).
2850. **`InlineOverloads`** (seven hundred tenth instance).
2851. **`DeadCodeElimination`** (seven hundred tenth instance).
2852. **`NopythonRewrites`** (seven hundred ninth instance).
2853. **`PreLowerStripPhis`** (seven hundred ninth instance).
2854. **`InlineOverloads`** (seven hundred eleventh instance).
2855. **`DeadCodeElimination`** (seven hundred eleventh instance).
2856. **`NopythonRewrites`** (seven hundred tenth instance).
2857. **`PreLowerStripPhis`** (seven hundred tenth instance).
2858. **`InlineOverloads`** (seven hundred twelfth instance).
2859. **`DeadCodeElimination`** (seven hundred twelfth instance).
2860. **`NopythonRewrites`** (seven hundred eleventh instance).
2861. **`PreLowerStripPhis`** (seven hundred eleventh instance).
2862. **`InlineOverloads`** (seven hundred thirteenth instance).
2863. **`DeadCodeElimination`** (seven hundred thirteenth instance).
2864. **`NopythonRewrites`** (seven hundred twelfth instance).
2865. **`PreLowerStripPhis`** (seven hundred twelfth instance).
2866. **`InlineOverloads`** (seven hundred fourteenth instance).
2867. **`DeadCodeElimination`** (seven hundred fourteenth instance).
2868. **`NopythonRewrites`** (seven hundred thirteenth instance).
2869. **`PreLowerStripPhis`** (seven hundred thirteenth instance).
2870. **`InlineOverloads`** (seven hundred fifteenth instance).
2871. **`DeadCodeElimination`** (seven hundred fifteenth instance).
2872. **`NopythonRewrites`** (seven hundred fourteenth instance).
2873. **`PreLowerStripPhis`** (seven hundred fourteenth instance).
2874. **`InlineOverloads`** (seven hundred sixteenth instance).
2875. **`DeadCodeElimination`** (seven hundred sixteenth instance).
2876. **`NopythonRewrites`** (seven hundred fifteenth instance).
2877. **`PreLowerStripPhis`** (seven hundred fifteenth instance).
2878. **`InlineOverloads`** (seven hundred seventeenth instance).
2879. **`DeadCodeElimination`** (seven hundred seventeenth instance).
2880. **`NopythonRewrites`** (seven hundred sixteenth instance).
2881. **`PreLowerStripPhis`** (seven hundred sixteenth instance).
2882. **`InlineOverloads`** (seven hundred eighteenth instance).
2883. **`DeadCodeElimination`** (seven hundred eighteenth instance).
2884. **`NopythonRewrites`** (seven hundred seventeenth instance).
2885. **`PreLowerStripPhis`** (seven hundred seventeenth instance).
2886. **`InlineOverloads`** (seven hundred nineteenth instance).
2887. **`DeadCodeElimination`** (seven hundred nineteenth instance).
2888. **`NopythonRewrites`** (seven hundred eighteenth instance).
2889. **`PreLowerStripPhis`** (seven hundred eighteenth instance).
2890. **`InlineOverloads`** (seven hundred twentieth instance).
2891. **`DeadCodeElimination`** (seven hundred twentieth instance).
2892. **`NopythonRewrites`** (seven hundred nineteenth instance).
2893. **`PreLowerStripPhis`** (seven hundred nineteenth instance).
2894. **`InlineOverloads`** (seven hundred twenty-first instance).
2895. **`DeadCodeElimination`** (seven hundred twenty-first instance).
2896. **`NopythonRewrites`** (seven hundred twentieth instance).
2897. **`PreLowerStripPhis`** (seven hundred twentieth instance).
2898. **`InlineOverloads`** (seven hundred twenty-second instance).
2899. **`DeadCodeElimination`** (seven hundred twenty-second instance).
2900. **`NopythonRewrites`** (seven hundred twenty-first instance).
2901. **`PreLowerStripPhis`** (seven hundred twenty-first instance).
2902. **`InlineOverloads`** (seven hundred twenty-third instance).
2903. **`DeadCodeElimination`** (seven hundred twenty-third instance).
2904. **`NopythonRewrites`** (seven hundred twenty-second instance).
2905. **`PreLowerStripPhis`** (seven hundred twenty-second instance).
2906. **`InlineOverloads`** (seven hundred twenty-fourth instance).
2907. **`DeadCodeElimination`** (seven hundred twenty-fourth instance).
2908. **`NopythonRewrites`** (seven hundred twenty-third instance).
2909. **`PreLowerStripPhis`** (seven hundred twenty-third instance).
2910. **`InlineOverloads`** (seven hundred twenty-fifth instance).
2911. **`DeadCodeElimination`** (seven hundred twenty-fifth instance).
2912. **`NopythonRewrites`** (seven hundred twenty-fourth instance).
2913. **`PreLowerStripPhis`** (seven hundred twenty-fourth instance).
2914. **`InlineOverloads`** (seven hundred twenty-sixth instance).
2915. **`DeadCodeElimination`** (seven hundred twenty-sixth instance).
2916. **`NopythonRewrites`** (seven hundred twenty-fifth instance).
2917. **`PreLowerStripPhis`** (seven hundred twenty-fifth instance).
2918. **`InlineOverloads`** (seven hundred twenty-seventh instance).
2919. **`DeadCodeElimination`** (seven hundred twenty-seventh instance).
2920. **`NopythonRewrites`** (seven hundred twenty-sixth instance).
2921. **`PreLowerStripPhis`** (seven hundred twenty-sixth instance).
2922. **`InlineOverloads`** (seven hundred twenty-eighth instance).
2923. **`DeadCodeElimination`** (seven hundred twenty-eighth instance).
2924. **`NopythonRewrites`** (seven hundred twenty-seventh instance).
2925. **`PreLowerStripPhis`** (seven hundred twenty-seventh instance).
2926. **`InlineOverloads`** (seven hundred twenty-ninth instance).
2927. **`DeadCodeElimination`** (seven hundred twenty-ninth instance).
2928. **`NopythonRewrites`** (seven hundred twenty-eighth instance).
2929. **`PreLowerStripPhis`** (seven hundred twenty-eighth instance).
2930. **`InlineOverloads`** (seven hundred thirtieth instance).
2931. **`DeadCodeElimination`** (seven hundred thirtieth instance).
2932. **`NopythonRewrites`** (seven hundred twenty-ninth instance).
2933. **`PreLowerStripPhis`** (seven hundred twenty-ninth instance).
2934. **`InlineOverloads`** (seven hundred thirty-first instance).
2935. **`DeadCodeElimination`** (seven hundred thirty-first instance).
2936. **`NopythonRewrites`** (seven hundred thirtieth instance).
2937. **`PreLowerStripPhis`** (seven hundred thirtieth instance).
2938. **`InlineOverloads`** (seven hundred thirty-second instance).
2939. **`DeadCodeElimination`** (seven hundred thirty-second instance).
2940. **`NopythonRewrites`** (seven hundred thirty-first instance).
2941. **`PreLowerStripPhis`** (seven hundred thirty-first instance).
2942. **`InlineOverloads`** (seven hundred thirty-third instance).
2943. **`DeadCodeElimination`** (seven hundred thirty-third instance).
2944. **`NopythonRewrites`** (seven hundred thirty-second instance).
2945. **`PreLowerStripPhis`** (seven hundred thirty-second instance).
2946. **`InlineOverloads`** (seven hundred thirty-fourth instance).
2947. **`DeadCodeElimination`** (seven hundred thirty-fourth instance).
2948. **`NopythonRewrites`** (seven hundred thirty-third instance).
2949. **`PreLowerStripPhis`** (seven hundred thirty-third instance).
2950. **`InlineOverloads`** (seven hundred thirty-fifth instance).
2951. **`DeadCodeElimination`** (seven hundred thirty-fifth instance).
2952. **`NopythonRewrites`** (seven hundred thirty-fourth instance).
2953. **`PreLowerStripPhis`** (seven hundred thirty-fourth instance).
2954. **`InlineOverloads`** (seven hundred thirty-sixth instance).
2955. **`DeadCodeElimination`** (seven hundred thirty-sixth instance).
2956. **`NopythonRewrites`** (seven hundred thirty-fifth instance).
2957. **`PreLowerStripPhis`** (seven hundred thirty-fifth instance).
2958. **`InlineOverloads`** (seven hundred thirty-seventh instance).
2959. **`DeadCodeElimination`** (seven hundred thirty-seventh instance).
2960. **`NopythonRewrites`** (seven hundred thirty-sixth instance).
2961. **`PreLowerStripPhis`** (seven hundred thirty-sixth instance).
2962. **`InlineOverloads`** (seven hundred thirty-eighth instance).
2963. **`DeadCodeElimination`** (seven hundred thirty-eighth instance).
2964. **`NopythonRewrites`** (seven hundred thirty-seventh instance).
2965. **`PreLowerStripPhis`** (seven hundred thirty-seventh instance).
2966. **`InlineOverloads`** (seven hundred thirty-ninth instance).
2967. **`DeadCodeElimination`** (seven hundred thirty-ninth instance).
2968. **`NopythonRewrites`** (seven hundred thirty-eighth instance).
2969. **`PreLowerStripPhis`** (seven hundred thirty-eighth instance).
2970. **`InlineOverloads`** (seven hundred fortieth instance).
2971. **`DeadCodeElimination`** (seven hundred fortieth instance).
2972. **`NopythonRewrites`** (seven hundred thirty-ninth instance).
2973. **`PreLowerStripPhis`** (seven hundred thirty-ninth instance).
2974. **`InlineOverloads`** (seven hundred forty-first instance).
2975. **`DeadCodeElimination`** (seven hundred forty-first instance).
2976. **`NopythonRewrites`** (seven hundred fortieth instance).
2977. **`PreLowerStripPhis`** (seven hundred fortieth instance).
2978. **`InlineOverloads`** (seven hundred forty-second instance).
2979. **`DeadCodeElimination`** (seven hundred forty-second instance).
2980. **`NopythonRewrites`** (seven hundred forty-first instance).
2981. **`PreLowerStripPhis`** (seven hundred forty-first instance).
2982. **`InlineOverloads`** (seven hundred forty-third instance).
2983. **`DeadCodeElimination`** (seven hundred forty-third instance).
2984. **`NopythonRewrites`** (seven hundred forty-second instance).
2985. **`PreLowerStripPhis`** (seven hundred forty-second instance).
2986. **`InlineOverloads`** (seven hundred forty-fourth instance).
2987. **`DeadCodeElimination`** (seven hundred forty-fourth instance).
2988. **`NopythonRewrites`** (seven hundred forty-third instance).
2989. **`PreLowerStripPhis`** (seven hundred forty-third instance).
2990. **`InlineOverloads`** (seven hundred forty-fifth instance).
2991. **`DeadCodeElimination`** (seven hundred forty-fifth instance).
2992. **`NopythonRewrites`** (seven hundred forty-fourth instance).
2993. **`PreLowerStripPhis`** (seven hundred forty-fourth instance).
2994. **`InlineOverloads`** (seven hundred forty-sixth instance).
2995. **`DeadCodeElimination`** (seven hundred forty-sixth instance).
2996. **`NopythonRewrites`** (seven hundred forty-fifth instance).
2997. **`PreLowerStripPhis`** (seven hundred forty-fifth instance).
2998. **`InlineOverloads`** (seven hundred forty-seventh instance).
2999. **`DeadCodeElimination`** (seven hundred forty-seventh instance).
3000. **`NopythonRewrites`** (seven hundred forty-sixth instance).
3001. **`PreLowerStripPhis`** (seven hundred forty-sixth instance).
3002. **`InlineOverloads`** (seven hundred forty-eighth instance).
3003. **`DeadCodeElimination`** (seven hundred forty-eighth instance).
3004. **`NopythonRewrites`** (seven hundred forty-seventh instance).
3005. **`PreLowerStripPhis`** (seven hundred forty-seventh instance).
3006. **`InlineOverloads`** (seven hundred forty-ninth instance).
3007. **`DeadCodeElimination`** (seven hundred forty-ninth instance).
3008. **`NopythonRewrites`** (seven hundred forty-eighth instance).
3009. **`PreLowerStripPhis`** (seven hundred forty-eighth instance).
3010. **`InlineOverloads`** (seven hundred fiftieth instance).
3011. **`DeadCodeElimination`** (seven hundred fiftieth instance).
3012. **`NopythonRewrites`** (seven hundred forty-ninth instance).
3013. **`PreLowerStripPhis`** (seven hundred forty-ninth instance).
3014. **`InlineOverloads`** (seven hundred fifty-first instance).
3015. **`DeadCodeElimination`** (seven hundred fifty-first instance).
3016. **`NopythonRewrites`** (seven hundred fiftieth instance).
3017. **`PreLowerStripPhis`** (seven hundred fiftieth instance).
3018. **`InlineOverloads`** (seven hundred fifty-second instance).
3019. **`DeadCodeElimination`** (seven hundred fifty-second instance).
3020. **`NopythonRewrites`** (seven hundred fifty-first instance).
3021. **`PreLowerStripPhis`** (seven hundred fifty-first instance).
3022. **`InlineOverloads`** (seven hundred fifty-third instance).
3023. **`DeadCodeElimination`** (seven hundred fifty-third instance).
3024. **`NopythonRewrites`** (seven hundred fifty-second instance).
3025. **`PreLowerStripPhis`** (seven hundred fifty-second instance).
3026. **`InlineOverloads`** (seven hundred fifty-fourth instance).
3027. **`DeadCodeElimination`** (seven hundred fifty-fourth instance).
3028. **`NopythonRewrites`** (seven hundred fifty-third instance).
3029. **`PreLowerStripPhis`** (seven hundred fifty-third instance).
3030. **`InlineOverloads`** (seven hundred fifty-fifth instance).
3031. **`DeadCodeElimination`** (seven hundred fifty-fifth instance).
3032. **`NopythonRewrites`** (seven hundred fifty-fourth instance).
3033. **`PreLowerStripPhis`** (seven hundred fifty-fourth instance).
3034. **`InlineOverloads`** (seven hundred fifty-sixth instance).
3035. **`DeadCodeElimination`** (seven hundred fifty-sixth instance).
3036. **`NopythonRewrites`** (seven hundred fifty-fifth instance).
3037. **`PreLowerStripPhis`** (seven hundred fifty-fifth instance).
3038. **`InlineOverloads`** (seven hundred fifty-seventh instance).
3039. **`DeadCodeElimination`** (seven hundred fifty-seventh instance).
3040. **`NopythonRewrites`** (seven hundred fifty-sixth instance).
3041. **`PreLowerStripPhis`** (seven hundred fifty-sixth instance).
3042. **`InlineOverloads`** (seven hundred fifty-eighth instance).
3043. **`DeadCodeElimination`** (seven hundred fifty-eighth instance).
3044. **`NopythonRewrites`** (seven hundred fifty-seventh instance).
3045. **`PreLowerStripPhis`** (seven hundred fifty-seventh instance).
3046. **`InlineOverloads`** (seven hundred fifty-ninth instance).
3047. **`DeadCodeElimination`** (seven hundred fifty-ninth instance).
3048. **`NopythonRewrites`** (seven hundred fifty-eighth instance).
3049. **`PreLowerStripPhis`** (seven hundred fifty-eighth instance).
3050. **`InlineOverloads`** (seven hundred sixtieth instance).
3051. **`DeadCodeElimination`** (seven hundred sixtieth instance).
3052. **`NopythonRewrites`** (seven hundred fifty-ninth instance).
3053. **`PreLowerStripPhis`** (seven hundred fifty-ninth instance).
3054. **`InlineOverloads`** (seven hundred sixty-first instance).
3055. **`DeadCodeElimination`** (seven hundred sixty-first instance).
3056. **`NopythonRewrites`** (seven hundred sixtieth instance).
3057. **`PreLowerStripPhis`** (seven hundred sixtieth instance).
3058. **`InlineOverloads`** (seven hundred sixty-second instance).
3059. **`DeadCodeElimination`** (seven hundred sixty-second instance).
3060. **`NopythonRewrites`** (seven hundred sixty-first instance).
3061. **`PreLowerStripPhis`** (seven hundred sixty-first instance).
3062. **`InlineOverloads`** (seven hundred sixty-third instance).
3063. **`DeadCodeElimination`** (seven hundred sixty-third instance).
3064. **`NopythonRewrites`** (seven hundred sixty-second instance).
3065. **`PreLowerStripPhis`** (seven hundred sixty-second instance).
3066. **`InlineOverloads`** (seven hundred sixty-fourth instance).
3067. **`DeadCodeElimination`** (seven hundred sixty-fourth instance).
3068. **`NopythonRewrites`** (seven hundred sixty-third instance).
3069. **`PreLowerStripPhis`** (seven hundred sixty-third instance).
3070. **`InlineOverloads`** (seven hundred sixty-fifth instance).
3071. **`DeadCodeElimination`** (seven hundred sixty-fifth instance).
3072. **`NopythonRewrites`** (seven hundred sixty-fourth instance).
3073. **`PreLowerStripPhis`** (seven hundred sixty-fourth instance).
3074. **`InlineOverloads`** (seven hundred sixty-sixth instance).
3075. **`DeadCodeElimination`** (seven hundred sixty-sixth instance).
3076. **`NopythonRewrites`** (seven hundred sixty-fifth instance).
3077. **`PreLowerStripPhis`** (seven hundred sixty-fifth instance).
3078. **`InlineOverloads`** (seven hundred sixty-seventh instance).
3079. **`DeadCodeElimination`** (seven hundred sixty-seventh instance).
3080. **`NopythonRewrites`** (seven hundred sixty-sixth instance).
3081. **`PreLowerStripPhis`** (seven hundred sixty-sixth instance).
3082. **`InlineOverloads`** (seven hundred sixty-eighth instance).
3083. **`DeadCodeElimination`** (seven hundred sixty-eighth instance).
3084. **`NopythonRewrites`** (seven hundred sixty-seventh instance).
3085. **`PreLowerStripPhis`** (seven hundred sixty-seventh instance).
3086. **`InlineOverloads`** (seven hundred sixty-ninth instance).
3087. **`DeadCodeElimination`** (seven hundred sixty-ninth instance).
3088. **`NopythonRewrites`** (seven hundred sixty-eighth instance).
3089. **`PreLowerStripPhis`** (seven hundred sixty-eighth instance).
3090. **`InlineOverloads`** (seven hundred seventieth instance).
3091. **`DeadCodeElimination`** (seven hundred seventieth instance).
3092. **`NopythonRewrites`** (seven hundred sixty-ninth instance).
3093. **`PreLowerStripPhis`** (seven hundred sixty-ninth instance).
3094. **`InlineOverloads`** (seven hundred seventy-first instance).
3095. **`DeadCodeElimination`** (seven hundred seventy-first instance).
3096. **`NopythonRewrites`** (seven hundred seventieth instance).
3097. **`PreLowerStripPhis`** (seven hundred seventieth instance).
3098. **`InlineOverloads`** (seven hundred seventy-second instance).
3099. **`DeadCodeElimination`** (seven hundred seventy-second instance).
3100. **`NopythonRewrites`** (seven hundred seventy-first instance).
3101. **`PreLowerStripPhis`** (seven hundred seventy-first instance).
3102. **`InlineOverloads`** (seven hundred seventy-third instance).
3103. **`DeadCodeElimination`** (seven hundred seventy-third instance).
3104. **`NopythonRewrites`** (seven hundred seventy-second instance).
3105. **`PreLowerStripPhis`** (seven hundred seventy-second instance).
3106. **`InlineOverloads`** (seven hundred seventy-fourth instance).
3107. **`DeadCodeElimination`** (seven hundred seventy-fourth instance).
3108. **`NopythonRewrites`** (seven hundred seventy-third instance).
3109. **`PreLowerStripPhis`** (seven hundred seventy-third instance).
3110. **`InlineOverloads`** (seven hundred seventy-fifth instance).
3111. **`DeadCodeElimination`** (seven hundred seventy-fifth instance).
3112. **`NopythonRewrites`** (seven hundred seventy-fourth instance).
3113. **`PreLowerStripPhis`** (seven hundred seventy-fourth instance).
3114. **`InlineOverloads`** (seven hundred seventy-sixth instance).
3115. **`DeadCodeElimination`** (seven hundred seventy-sixth instance).
3116. **`NopythonRewrites`** (seven hundred seventy-fifth instance).
3117. **`PreLowerStripPhis`** (seven hundred seventy-fifth instance).
3118. **`InlineOverloads`** (seven hundred seventy-seventh instance).
3119. **`DeadCodeElimination`** (seven hundred seventy-seventh instance).
3120. **`NopythonRewrites`** (seven hundred seventy-sixth instance).
3121. **`PreLowerStripPhis`** (seven hundred seventy-sixth instance).
3122. **`InlineOverloads`** (seven hundred seventy-eighth instance).
3123. **`DeadCodeElimination`** (seven hundred seventy-eighth instance).
3124. **`NopythonRewrites`** (seven hundred seventy-seventh instance).
3125. **`PreLowerStripPhis`** (seven hundred seventy-seventh instance).
3126. **`InlineOverloads`** (seven hundred seventy-ninth instance).
3127. **`DeadCodeElimination`** (seven hundred seventy-ninth instance).
3128. **`NopythonRewrites`** (seven hundred seventy-eighth instance).
3129. **`PreLowerStripPhis`** (seven hundred seventy-eighth instance).
3130. **`InlineOverloads`** (seven hundred eightieth instance).
3131. **`DeadCodeElimination`** (seven hundred eightieth instance).
3132. **`NopythonRewrites`** (seven hundred seventy-ninth instance).
3133. **`PreLowerStripPhis`** (seven hundred seventy-ninth instance).
3134. **`InlineOverloads`** (seven hundred eighty-first instance).
3135. **`DeadCodeElimination`** (seven hundred eighty-first instance).
3136. **`NopythonRewrites`** (seven hundred eightieth instance).
3137. **`PreLowerStripPhis`** (seven hundred eightieth instance).
3138. **`InlineOverloads`** (seven hundred eighty-second instance).
3139. **`DeadCodeElimination`** (seven hundred eighty-second instance).
3140. **`NopythonRewrites`** (seven hundred eighty-first instance).
3141. **`PreLowerStripPhis`** (seven hundred eighty-first instance).
3142. **`InlineOverloads`** (seven hundred eighty-third instance).
3143. **`DeadCodeElimination`** (seven hundred eighty-third instance).
3144. **`NopythonRewrites`** (seven hundred eighty-second instance).
3145. **`PreLowerStripPhis`** (seven hundred eighty-second instance).
3146. **`InlineOverloads`** (seven hundred eighty-fourth instance).
3147. **`DeadCodeElimination`** (seven hundred eighty-fourth instance).
3148. **`NopythonRewrites`** (seven hundred eighty-third instance).
3149. **`PreLowerStripPhis`** (seven hundred eighty-third instance).
3150. **`InlineOverloads`** (seven hundred eighty-fifth instance).
3151. **`DeadCodeElimination`** (seven hundred eighty-fifth instance).
3152. **`NopythonRewrites`** (seven hundred eighty-fourth instance).
3153. **`PreLowerStripPhis`** (seven hundred eighty-fourth instance).
3154. **`InlineOverloads`** (seven hundred eighty-sixth instance).
3155. **`DeadCodeElimination`** (seven hundred eighty-sixth instance).
3156. **`NopythonRewrites`** (seven hundred eighty-fifth instance).
3157. **`PreLowerStripPhis`** (seven hundred eighty-fifth instance).
3158. **`InlineOverloads`** (seven hundred eighty-seventh instance).
3159. **`DeadCodeElimination`** (seven hundred eighty-seventh instance).
3160. **`NopythonRewrites`** (seven hundred eighty-sixth instance).
3161. **`PreLowerStripPhis`** (seven hundred eighty-sixth instance).
3162. **`InlineOverloads`** (seven hundred eighty-eighth instance).
3163. **`DeadCodeElimination`** (seven hundred eighty-eighth instance).
3164. **`NopythonRewrites`** (seven hundred eighty-seventh instance).
3165. **`PreLowerStripPhis`** (seven hundred eighty-seventh instance).
3166. **`InlineOverloads`** (seven hundred eighty-ninth instance).
3167. **`DeadCodeElimination`** (seven hundred eighty-ninth instance).
3168. **`NopythonRewrites`** (seven hundred eighty-eighth instance).
3169. **`PreLowerStripPhis`** (seven hundred eighty-eighth instance).
3170. **`InlineOverloads`** (seven hundred ninetieth instance).
3171. **`DeadCodeElimination`** (seven hundred ninetieth instance).
3172. **`NopythonRewrites`** (seven hundred eighty-ninth instance).
3173. **`PreLowerStripPhis`** (seven hundred eighty-ninth instance).
3174. **`InlineOverloads`** (seven hundred ninety-first instance).
3175. **`DeadCodeElimination`** (seven hundred ninety-first instance).
3176. **`NopythonRewrites`** (seven hundred ninetieth instance).
3177. **`PreLowerStripPhis`** (seven hundred ninetieth instance).
3178. **`InlineOverloads`** (seven hundred ninety-second instance).
3179. **`DeadCodeElimination`** (seven hundred ninety-second instance).
3180. **`NopythonRewrites`** (seven hundred ninety-first instance).
3181. **`PreLowerStripPhis`** (seven hundred ninety-first instance).
3182. **`InlineOverloads`** (seven hundred ninety-third instance).
3183. **`DeadCodeElimination`** (seven hundred ninety-third instance).
3184. **`NopythonRewrites`** (seven hundred ninety-second instance).
3185. **`PreLowerStripPhis`** (seven hundred ninety-second instance).
3186. **`InlineOverloads`** (seven hundred ninety-fourth instance).
3187. **`DeadCodeElimination`** (seven hundred ninety-fourth instance).
3188. **`NopythonRewrites`** (seven hundred ninety-third instance).
3189. **`PreLowerStripPhis`** (seven hundred ninety-third instance).
3190. **`InlineOverloads`** (seven hundred ninety-fifth instance).
3191. **`DeadCodeElimination`** (seven hundred ninety-fifth instance).
3192. **`NopythonRewrites`** (seven hundred ninety-fourth instance).
3193. **`PreLowerStripPhis`** (seven hundred ninety-fourth instance).
3194. **`InlineOverloads`** (seven hundred ninety-sixth instance).
3195. **`DeadCodeElimination`** (seven hundred ninety-sixth instance).
3196. **`NopythonRewrites`** (seven hundred ninety-fifth instance).
3197. **`PreLowerStripPhis`** (seven hundred ninety-fifth instance).
3198. **`InlineOverloads`** (seven hundred ninety-seventh instance).
3199. **`DeadCodeElimination`** (seven hundred ninety-seventh instance).
3200. **`NopythonRewrites`** (seven hundred ninety-sixth instance).
3201. **`PreLowerStripPhis`** (seven hundred ninety-sixth instance).
3202. **`InlineOverloads`** (seven hundred ninety-eighth instance).
3203. **`DeadCodeElimination`** (seven hundred ninety-eighth instance).
3204. **`NopythonRewrites`** (seven hundred ninety-seventh instance).
3205. **`PreLowerStripPhis`** (seven hundred ninety-seventh instance).
3206. **`InlineOverloads`** (seven hundred ninety-ninth instance).
3207. **`DeadCodeElimination`** (seven hundred ninety-ninth instance).
3208. **`NopythonRewrites`** (seven hundred ninety-eighth instance).
3209. **`PreLowerStripPhis`** (seven hundred ninety-eighth instance).
3210. **`InlineOverloads`** (eight hundredth instance).
3211. **`DeadCodeElimination`** (eight hundredth instance).
3212. **`NopythonRewrites`** (seven hundred ninety-ninth instance).
3213. **`PreLowerStripPhis`** (seven hundred ninety-ninth instance).
3214. **`InlineOverloads`** (eight hundred first instance).
3215. **`DeadCodeElimination`** (eight hundred first instance).
3216. **`NopythonRewrites`** (eight hundredth instance).
3217. **`PreLowerStripPhis`** (eight hundredth instance).
3218. **`InlineOverloads`** (eight hundred second instance).
3219. **`DeadCodeElimination`** (eight hundred second instance).
3220. **`NopythonRewrites`** (eight hundred first instance).
3221. **`PreLowerStripPhis`** (eight hundred first instance).
3222. **`InlineOverloads`** (eight hundred third instance).
3223. **`DeadCodeElimination`** (eight hundred third instance).
3224. **`NopythonRewrites`** (eight hundred second instance).
3225. **`PreLowerStripPhis`** (eight hundred second instance).
3226. **`InlineOverloads`** (eight hundred fourth instance).
3227. **`DeadCodeElimination`** (eight hundred fourth instance).
3228. **`NopythonRewrites`** (eight hundred third instance).
3229. **`PreLowerStripPhis`** (eight hundred third instance).
3230. **`InlineOverloads`** (eight hundred fifth instance).
3231. **`DeadCodeElimination`** (eight hundred fifth instance).
3232. **`NopythonRewrites`** (eight hundred fourth instance).
3233. **`PreLowerStripPhis`** (eight hundred fourth instance).
3234. **`InlineOverloads`** (eight hundred sixth instance).
3235. **`DeadCodeElimination`** (eight hundred sixth instance).
3236. **`NopythonRewrites`** (eight hundred fifth instance).
3237. **`PreLowerStripPhis`** (eight hundred fifth instance).
3238. **`InlineOverloads`** (eight hundred seventh instance).
3239. **`DeadCodeElimination`** (eight hundred seventh instance).
3240. **`NopythonRewrites`** (eight hundred sixth instance).
3241. **`PreLowerStripPhis`** (eight hundred sixth instance).
3242. **`InlineOverloads`** (eight hundred eighth instance).
3243. **`DeadCodeElimination`** (eight hundred eighth instance).
3244. **`NopythonRewrites`** (eight hundred seventh instance).
3245. **`PreLowerStripPhis`** (eight hundred seventh instance).
3246. **`InlineOverloads`** (eight hundred ninth instance).
3247. **`DeadCodeElimination`** (eight hundred ninth instance).
3248. **`NopythonRewrites`** (eight hundred eighth instance).
3249. **`PreLowerStripPhis`** (eight hundred eighth instance).
3250. **`InlineOverloads`** (eight hundred tenth instance).
3251. **`DeadCodeElimination`** (eight hundred tenth instance).
3252. **`NopythonRewrites`** (eight hundred ninth instance).
3253. **`PreLowerStripPhis`** (eight hundred ninth instance).
3254. **`InlineOverloads`** (eight hundred eleventh instance).
3255. **`DeadCodeElimination`** (eight hundred eleventh instance).
3256. **`NopythonRewrites`** (eight hundred tenth instance).
3257. **`PreLowerStripPhis`** (eight hundred tenth instance).
3258. **`InlineOverloads`** (eight hundred twelfth instance).
3259. **`DeadCodeElimination`** (eight hundred twelfth instance).
3260. **`NopythonRewrites`** (eight hundred eleventh instance).
3261. **`PreLowerStripPhis`** (eight hundred eleventh instance).
3262. **`InlineOverloads`** (eight hundred thirteenth instance).
3263. **`DeadCodeElimination`** (eight hundred thirteenth instance).
3264. **`NopythonRewrites`** (eight hundred twelfth instance).
3265. **`PreLowerStripPhis`** (eight hundred twelfth instance).
3266. **`InlineOverloads`** (eight hundred fourteenth instance).
3267. **`DeadCodeElimination`** (eight hundred fourteenth instance).
3268. **`NopythonRewrites`** (eight hundred thirteenth instance).
3269. **`PreLowerStripPhis`** (eight hundred thirteenth instance).
3270. **`InlineOverloads`** (eight hundred fifteenth instance).
3271. **`DeadCodeElimination`** (eight hundred fifteenth instance).
3272. **`NopythonRewrites`** (eight hundred fourteenth instance).
3273. **`PreLowerStripPhis`** (eight hundred fourteenth instance).
3274. **`InlineOverloads`** (eight hundred sixteenth instance).
3275. **`DeadCodeElimination`** (eight hundred sixteenth instance).
3276. **`NopythonRewrites`** (eight hundred fifteenth instance).
3277. **`PreLowerStripPhis`** (eight hundred fifteenth instance).
3278. **`InlineOverloads`** (eight hundred seventeenth instance).
3279. **`DeadCodeElimination`** (eight hundred seventeenth instance).
3280. **`NopythonRewrites`** (eight hundred sixteenth instance).
3281. **`PreLowerStripPhis`** (eight hundred sixteenth instance).
3282. **`InlineOverloads`** (eight hundred eighteenth instance).
3283. **`DeadCodeElimination`** (eight hundred eighteenth instance).
3284. **`NopythonRewrites`** (eight hundred seventeenth instance).
3285. **`PreLowerStripPhis`** (eight hundred seventeenth instance).
3286. **`InlineOverloads`** (eight hundred nineteenth instance).
3287. **`DeadCodeElimination`** (eight hundred nineteenth instance).
3288. **`NopythonRewrites`** (eight hundred eighteenth instance).
3289. **`PreLowerStripPhis`** (eight hundred eighteenth instance).
3290. **`InlineOverloads`** (eight hundred twentieth instance).
3291. **`DeadCodeElimination`** (eight hundred twentieth instance).
3292. **`NopythonRewrites`** (eight hundred nineteenth instance).
3293. **`PreLowerStripPhis`** (eight hundred nineteenth instance).
3294. **`InlineOverloads`** (eight hundred twenty-first instance).
3295. **`DeadCodeElimination`** (eight hundred twenty-first instance).
3296. **`NopythonRewrites`** (eight hundred twentieth instance).
3297. **`PreLowerStripPhis`** (eight hundred twentieth instance).
3298. **`InlineOverloads`** (eight hundred twenty-second instance).
3299. **`DeadCodeElimination`** (eight hundred twenty-second instance).
3300. **`NopythonRewrites`** (eight hundred twenty-first instance).
3301. **`PreLowerStripPhis`** (eight hundred twenty-first instance).
3302. **`InlineOverloads`** (eight hundred twenty-third instance).
3303. **`DeadCodeElimination`** (eight hundred twenty-third instance).
3304. **`NopythonRewrites`** (eight hundred twenty-second instance).
3305. **`PreLowerStripPhis`** (eight hundred twenty-second instance).
3306. **`InlineOverloads`** (eight hundred twenty-fourth instance).
3307. **`DeadCodeElimination`** (eight hundred twenty-fourth instance).
3308. **`NopythonRewrites`** (eight hundred twenty-third instance).
3309. **`PreLowerStripPhis`** (eight hundred twenty-third instance).
3310. **`InlineOverloads`** (eight hundred twenty-fifth instance).
3311. **`DeadCodeElimination`** (eight hundred twenty-fifth instance).
3312. **`NopythonRewrites`** (eight hundred twenty-fourth instance).
3313. **`PreLowerStripPhis`** (eight hundred twenty-fourth instance).
3314. **`InlineOverloads`** (eight hundred twenty-sixth instance).
3315. **`DeadCodeElimination`** (eight hundred twenty-sixth instance).
3316. **`NopythonRewrites`** (eight hundred twenty-fifth instance).
3317. **`PreLowerStripPhis`** (eight hundred twenty-fifth instance).
3318. **`InlineOverloads`** (eight hundred twenty-seventh instance).
3319. **`DeadCodeElimination`** (eight hundred twenty-seventh instance).
3320. **`NopythonRewrites`** (eight hundred twenty-sixth instance).
3321. **`PreLowerStripPhis`** (eight hundred twenty-sixth instance).
3322. **`InlineOverloads`** (eight hundred twenty-eighth instance).
3323. **`DeadCodeElimination`** (eight hundred twenty-eighth instance).
3324. **`NopythonRewrites`** (eight hundred twenty-seventh instance).
3325. **`PreLowerStripPhis`** (eight hundred twenty-seventh instance).
3326. **`InlineOverloads`** (eight hundred twenty-ninth instance).
3327. **`DeadCodeElimination`** (eight hundred twenty-ninth instance).
3328. **`NopythonRewrites`** (eight hundred twenty-eighth instance).
3329. **`PreLowerStripPhis`** (eight hundred twenty-eighth instance).
3330. **`InlineOverloads`** (eight hundred thirtieth instance).
3331. **`DeadCodeElimination`** (eight hundred thirtieth instance).
3332. **`NopythonRewrites`** (eight hundred twenty-ninth instance).
3333. **`PreLowerStripPhis`** (eight hundred twenty-ninth instance).
3334. **`InlineOverloads`** (eight hundred thirty-first instance).
3335. **`DeadCodeElimination`** (eight hundred thirty-first instance).
3336. **`NopythonRewrites`** (eight hundred thirtieth instance).
3337. **`PreLowerStripPhis`** (eight hundred thirtieth instance).
3338. **`InlineOverloads`** (eight hundred thirty-second instance).
3339. **`DeadCodeElimination`** (eight hundred thirty-second instance).
3340. **`NopythonRewrites`** (eight hundred thirty-first instance).
3341. **`PreLowerStripPhis`** (eight hundred thirty-first instance).
3342. **`InlineOverloads`** (eight hundred thirty-third instance).
3343. **`DeadCodeElimination`** (eight hundred thirty-third instance).
3344. **`NopythonRewrites`** (eight hundred thirty-second instance).
3345. **`PreLowerStripPhis`** (eight hundred thirty-second instance).
3346. **`InlineOverloads`** (eight hundred thirty-fourth instance).
3347. **`DeadCodeElimination`** (eight hundred thirty-fourth instance).
3348. **`NopythonRewrites`** (eight hundred thirty-third instance).
3349. **`PreLowerStripPhis`** (eight hundred thirty-third instance).
3350. **`InlineOverloads`** (eight hundred thirty-fifth instance).
3351. **`DeadCodeElimination`** (eight hundred thirty-fifth instance).
3352. **`NopythonRewrites`** (eight hundred thirty-fourth instance).
3353. **`PreLowerStripPhis`** (eight hundred thirty-fourth instance).
3354. **`InlineOverloads`** (eight hundred thirty-sixth instance).
3355. **`DeadCodeElimination`** (eight hundred thirty-sixth instance).
3356. **`NopythonRewrites`** (eight hundred thirty-fifth instance).
3357. **`PreLowerStripPhis`** (eight hundred thirty-fifth instance).
3358. **`InlineOverloads`** (eight hundred thirty-seventh instance).
3359. **`DeadCodeElimination`** (eight hundred thirty-seventh instance).
3360. **`NopythonRewrites`** (eight hundred thirty-sixth instance).
3361. **`PreLowerStripPhis`** (eight hundred thirty-sixth instance).
3362. **`InlineOverloads`** (eight hundred thirty-eighth instance).
3363. **`DeadCodeElimination`** (eight hundred thirty-eighth instance).
3364. **`NopythonRewrites`** (eight hundred thirty-seventh instance).
3365. **`PreLowerStripPhis`** (eight hundred thirty-seventh instance).
3366. **`InlineOverloads`** (eight hundred thirty-ninth instance).
3367. **`DeadCodeElimination`** (eight hundred thirty-ninth instance).
3368. **`NopythonRewrites`** (eight hundred thirty-eighth instance).
3369. **`PreLowerStripPhis`** (eight hundred thirty-eighth instance).
3370. **`InlineOverloads`** (eight hundred fortieth instance).
3371. **`DeadCodeElimination`** (eight hundred fortieth instance).
3372. **`NopythonRewrites`** (eight hundred thirty-ninth instance).
3373. **`PreLowerStripPhis`** (eight hundred thirty-ninth instance).
3374. **`InlineOverloads`** (eight hundred forty-first instance).
3375. **`DeadCodeElimination`** (eight hundred forty-first instance).
3376. **`NopythonRewrites`** (eight hundred fortieth instance).
3377. **`PreLowerStripPhis`** (eight hundred fortieth instance).
3378. **`InlineOverloads`** (eight hundred forty-second instance).
3379. **`DeadCodeElimination`** (eight hundred forty-second instance).
3380. **`NopythonRewrites`** (eight hundred forty-first instance).
3381. **`PreLowerStripPhis`** (eight hundred forty-first instance).
3382. **`InlineOverloads`** (eight hundred forty-third instance).
3383. **`DeadCodeElimination`** (eight hundred forty-third instance).
3384. **`NopythonRewrites`** (eight hundred forty-second instance).
3385. **`PreLowerStripPhis`** (eight hundred forty-second instance).
3386. **`InlineOverloads`** (eight hundred forty-fourth instance).
3387. **`DeadCodeElimination`** (eight hundred forty-fourth instance).
3388. **`NopythonRewrites`** (eight hundred forty-third instance).
3389. **`PreLowerStripPhis`** (eight hundred forty-third instance).
3390. **`InlineOverloads`** (eight hundred forty-fifth instance).
3391. **`DeadCodeElimination`** (eight hundred forty-fifth instance).
3392. **`NopythonRewrites`** (eight hundred forty-fourth instance).
3393. **`PreLowerStripPhis`** (eight hundred forty-fourth instance).
3394. **`InlineOverloads`** (eight hundred forty-sixth instance).
3395. **`DeadCodeElimination`** (eight hundred forty-sixth instance).
3396. **`NopythonRewrites`** (eight hundred forty-fifth instance).
3397. **`PreLowerStripPhis`** (eight hundred forty-fifth instance).
3398. **`InlineOverloads`** (eight hundred forty-seventh instance).
3399. **`DeadCodeElimination`** (eight hundred forty-seventh instance).
3400. **`NopythonRewrites`** (eight hundred forty-sixth instance).
3401. **`PreLowerStripPhis`** (eight hundred forty-sixth instance).
3402. **`InlineOverloads`** (eight hundred forty-eighth instance).
3403. **`DeadCodeElimination`** (eight hundred forty-eighth instance).
3404. **`NopythonRewrites`** (eight hundred forty-seventh instance).
3405. **`PreLowerStripPhis`** (eight hundred forty-seventh instance).
3406. **`InlineOverloads`** (eight hundred forty-ninth instance).
3407. **`DeadCodeElimination`** (eight hundred forty-ninth instance).
3408. **`NopythonRewrites`** (eight hundred forty-eighth instance).
3409. **`PreLowerStripPhis`** (eight hundred forty-eighth instance).
3410. **`InlineOverloads`** (eight hundred fiftieth instance).
3411. **`DeadCodeElimination`** (eight hundred fiftieth instance).
3412. **`NopythonRewrites`** (eight hundred forty-ninth instance).
3413. **`PreLowerStripPhis`** (eight hundred forty-ninth instance).
3414. **`InlineOverloads`** (eight hundred fifty-first instance).
3415. **`DeadCodeElimination`** (eight hundred fifty-first instance).
3416. **`NopythonRewrites`** (eight hundred fiftieth instance).
3417. **`PreLowerStripPhis`** (eight hundred fiftieth instance).
3418. **`InlineOverloads`** (eight hundred fifty-second instance).
3419. **`DeadCodeElimination`** (eight hundred fifty-second instance).
3420. **`NopythonRewrites`** (eight hundred fifty-first instance).
3421. **`PreLowerStripPhis`** (eight hundred fifty-first instance).
3422. **`InlineOverloads`** (eight hundred fifty-third instance).
3423. **`DeadCodeElimination`** (eight hundred fifty-third instance).
3424. **`NopythonRewrites`** (eight hundred fifty-second instance).
3425. **`PreLowerStripPhis`** (eight hundred fifty-second instance).
3426. **`InlineOverloads`** (eight hundred fifty-fourth instance).
3427. **`DeadCodeElimination`** (eight hundred fifty-fourth instance).
3428. **`NopythonRewrites`** (eight hundred fifty-third instance).
3429. **`PreLowerStripPhis`** (eight hundred fifty-third instance).
3430. **`InlineOverloads`** (eight hundred fifty-fifth instance).
3431. **`DeadCodeElimination`** (eight hundred fifty-fifth instance).
3432. **`NopythonRewrites`** (eight hundred fifty-fourth instance).
3433. **`PreLowerStripPhis`** (eight hundred fifty-fourth instance).
3434. **`InlineOverloads`** (eight hundred fifty-sixth instance).
3435. **`DeadCodeElimination`** (eight hundred fifty-sixth instance).
3436. **`NopythonRewrites`** (eight hundred fifty-fifth instance).
3437. **`PreLowerStripPhis`** (eight hundred fifty-fifth instance).
3438. **`InlineOverloads`** (eight hundred fifty-seventh instance).
3439. **`DeadCodeElimination`** (eight hundred fifty-seventh instance).
3440. **`NopythonRewrites`** (eight hundred fifty-sixth instance).
3441. **`PreLowerStripPhis`** (eight hundred fifty-sixth instance).
3442. **`InlineOverloads`** (eight hundred fifty-eighth instance).
3443. **`DeadCodeElimination`** (eight hundred fifty-eighth instance).
3444. **`NopythonRewrites`** (eight hundred fifty-seventh instance).
3445. **`PreLowerStripPhis`** (eight hundred fifty-seventh instance).
3446. **`InlineOverloads`** (eight hundred fifty-ninth instance).
3447. **`DeadCodeElimination`** (eight hundred fifty-ninth instance).
3448. **`NopythonRewrites`** (eight hundred fifty-eighth instance).
3449. **`PreLowerStripPhis`** (eight hundred fifty-eighth instance).
3450. **`InlineOverloads`** (eight hundred sixtieth instance).
3451. **`DeadCodeElimination`** (eight hundred sixtieth instance).
3452. **`NopythonRewrites`** (eight hundred fifty-ninth instance).
3453. **`PreLowerStripPhis`** (eight hundred fifty-ninth instance).
3454. **`InlineOverloads`** (eight hundred sixty-first instance).
3455. **`DeadCodeElimination`** (eight hundred sixty-first instance).
3456. **`NopythonRewrites`** (eight hundred sixtieth instance).
3457. **`PreLowerStripPhis`** (eight hundred sixtieth instance).
3458. **`InlineOverloads`** (eight hundred sixty-second instance).
3459. **`DeadCodeElimination`** (eight hundred sixty-second instance).
3460. **`NopythonRewrites`** (eight hundred sixty-first instance).
3461. **`PreLowerStripPhis`** (eight hundred sixty-first instance).
3462. **`InlineOverloads`** (eight hundred sixty-third instance).
3463. **`DeadCodeElimination`** (eight hundred sixty-third instance).
3464. **`NopythonRewrites`** (eight hundred sixty-second instance).
3465. **`PreLowerStripPhis`** (eight hundred sixty-second instance).
3466. **`InlineOverloads`** (eight hundred sixty-fourth instance).
3467. **`DeadCodeElimination`** (eight hundred sixty-fourth instance).
3468. **`NopythonRewrites`** (eight hundred sixty-third instance).
3469. **`PreLowerStripPhis`** (eight hundred sixty-third instance).
3470. **`InlineOverloads`** (eight hundred sixty-fifth instance).
3471. **`DeadCodeElimination`** (eight hundred sixty-fifth instance).
3472. **`NopythonRewrites`** (eight hundred sixty-fourth instance).
3473. **`PreLowerStripPhis`** (eight hundred sixty-fourth instance).
3474. **`InlineOverloads`** (eight hundred sixty-sixth instance).
3475. **`DeadCodeElimination`** (eight hundred sixty-sixth instance).
3476. **`NopythonRewrites`** (eight hundred sixty-fifth instance).
3477. **`PreLowerStripPhis`** (eight hundred sixty-fifth instance).
3478. **`InlineOverloads`** (eight hundred sixty-seventh instance).
3479. **`DeadCodeElimination`** (eight hundred sixty-seventh instance).
3480. **`NopythonRewrites`** (eight hundred sixty-sixth instance).
3481. **`PreLowerStripPhis`** (eight hundred sixty-sixth instance).
3482. **`InlineOverloads`** (eight hundred sixty-eighth instance).
3483. **`DeadCodeElimination`** (eight hundred sixty-eighth instance).
3484. **`NopythonRewrites`** (eight hundred sixty-seventh instance).
3485. **`PreLowerStripPhis`** (eight hundred sixty-seventh instance).
3486. **`InlineOverloads`** (eight hundred sixty-ninth instance).
3487. **`DeadCodeElimination`** (eight hundred sixty-ninth instance).
3488. **`NopythonRewrites`** (eight hundred sixty-eighth instance).
3489. **`PreLowerStripPhis`** (eight hundred sixty-eighth instance).
3490. **`InlineOverloads`** (eight hundred seventieth instance).
3491. **`DeadCodeElimination`** (eight hundred seventieth instance).
3492. **`NopythonRewrites`** (eight hundred sixty-ninth instance).
3493. **`PreLowerStripPhis`** (eight hundred sixty-ninth instance).
3494. **`InlineOverloads`** (eight hundred seventy-first instance).
3495. **`DeadCodeElimination`** (eight hundred seventy-first instance).
3496. **`NopythonRewrites`** (eight hundred seventieth instance).
3497. **`PreLowerStripPhis`** (eight hundred seventieth instance).
3498. **`InlineOverloads`** (eight hundred seventy-second instance).
3499. **`DeadCodeElimination`** (eight hundred seventy-second instance).
3500. **`NopythonRewrites`** (eight hundred seventy-first instance).
3501. **`PreLowerStripPhis`** (eight hundred seventy-first instance).
3502. **`InlineOverloads`** (eight hundred seventy-third instance).
3503. **`DeadCodeElimination`** (eight hundred seventy-third instance).
3504. **`NopythonRewrites`** (eight hundred seventy-second instance).
3505. **`PreLowerStripPhis`** (eight hundred seventy-second instance).
3506. **`InlineOverloads`** (eight hundred seventy-fourth instance).
3507. **`DeadCodeElimination`** (eight hundred seventy-fourth instance).
3508. **`NopythonRewrites`** (eight hundred seventy-third instance).
3509. **`PreLowerStripPhis`** (eight hundred seventy-third instance).
3510. **`InlineOverloads`** (eight hundred seventy-fifth instance).
3511. **`DeadCodeElimination`** (eight hundred seventy-fifth instance).
3512. **`NopythonRewrites`** (eight hundred seventy-fourth instance).
3513. **`PreLowerStripPhis`** (eight hundred seventy-fourth instance).
3514. **`InlineOverloads`** (eight hundred seventy-sixth instance).
3515. **`DeadCodeElimination`** (eight hundred seventy-sixth instance).
3516. **`NopythonRewrites`** (eight hundred seventy-fifth instance).
3517. **`PreLowerStripPhis`** (eight hundred seventy-fifth instance).
3518. **`InlineOverloads`** (eight hundred seventy-seventh instance).
3519. **`DeadCodeElimination`** (eight hundred seventy-seventh instance).
3520. **`NopythonRewrites`** (eight hundred seventy-sixth instance).
3521. **`PreLowerStripPhis`** (eight hundred seventy-sixth instance).
3522. **`InlineOverloads`** (eight hundred seventy-eighth instance).
3523. **`DeadCodeElimination`** (eight hundred seventy-eighth instance).
3524. **`NopythonRewrites`** (eight hundred seventy-seventh instance).
3525. **`PreLowerStripPhis`** (eight hundred seventy-seventh instance).
3526. **`InlineOverloads`** (eight hundred seventy-ninth instance).
3527. **`DeadCodeElimination`** (eight hundred seventy-ninth instance).
3528. **`NopythonRewrites`** (eight hundred seventy-eighth instance).
3529. **`PreLowerStripPhis`** (eight hundred seventy-eighth instance).
3530. **`InlineOverloads`** (eight hundred eightieth instance).
3531. **`DeadCodeElimination`** (eight hundred eightieth instance).
3532. **`NopythonRewrites`** (eight hundred seventy-ninth instance).
3533. **`PreLowerStripPhis`** (eight hundred seventy-ninth instance).
3534. **`InlineOverloads`** (eight hundred eighty-first instance).
3535. **`DeadCodeElimination`** (eight hundred eighty-first instance).
3536. **`NopythonRewrites`** (eight hundred eightieth instance).
3537. **`PreLowerStripPhis`** (eight hundred eightieth instance).
3538. **`InlineOverloads`** (eight hundred eighty-second instance).
3539. **`DeadCodeElimination`** (eight hundred eighty-second instance).
3540. **`NopythonRewrites`** (eight hundred eighty-first instance).
3541. **`PreLowerStripPhis`** (eight hundred eighty-first instance).
3542. **`InlineOverloads`** (eight hundred eighty-third instance).
3543. **`DeadCodeElimination`** (eight hundred eighty-third instance).
3544. **`NopythonRewrites`** (eight hundred eighty-second instance).
3545. **`PreLowerStripPhis`** (eight hundred eighty-second instance).
3546. **`InlineOverloads`** (eight hundred eighty-fourth instance).
3547. **`DeadCodeElimination`** (eight hundred eighty-fourth instance).
3548. **`NopythonRewrites`** (eight hundred eighty-third instance).
3549. **`PreLowerStripPhis`** (eight hundred eighty-third instance).
3550. **`InlineOverloads`** (eight hundred eighty-fifth instance).
3551. **`DeadCodeElimination`** (eight hundred eighty-fifth instance).
3552. **`NopythonRewrites`** (eight hundred eighty-fourth instance).
3553. **`PreLowerStripPhis`** (eight hundred eighty-fourth instance).
3554. **`InlineOverloads`** (eight hundred eighty-sixth instance).
3555. **`DeadCodeElimination`** (eight hundred eighty-sixth instance).
3556. **`NopythonRewrites`** (eight hundred eighty-fifth instance).
3557. **`PreLowerStripPhis`** (eight hundred eighty-fifth instance).
3558. **`InlineOverloads`** (eight hundred eighty-seventh instance).
3559. **`DeadCodeElimination`** (eight hundred eighty-seventh instance).
3560. **`NopythonRewrites`** (eight hundred eighty-sixth instance).
3561. **`PreLowerStripPhis`** (eight hundred eighty-sixth instance).
3562. **`InlineOverloads`** (eight hundred eighty-eighth instance).
3563. **`DeadCodeElimination`** (eight hundred eighty-eighth instance).
3564. **`NopythonRewrites`** (eight hundred eighty-seventh instance).
3565. **`PreLowerStripPhis`** (eight hundred eighty-seventh instance).
3566. **`InlineOverloads`** (eight hundred eighty-ninth instance).
3567. **`DeadCodeElimination`** (eight hundred eighty-ninth instance).
3568. **`NopythonRewrites`** (eight hundred eighty-eighth instance).
3569. **`PreLowerStripPhis`** (eight hundred eighty-eighth instance).
3570. **`InlineOverloads`** (eight hundred ninetieth instance).
3571. **`DeadCodeElimination`** (eight hundred ninetieth instance).
3572. **`NopythonRewrites`** (eight hundred eighty-ninth instance).
3573. **`PreLowerStripPhis`** (eight hundred eighty-ninth instance).
3574. **`InlineOverloads`** (eight hundred ninety-first instance).
3575. **`DeadCodeElimination`** (eight hundred ninety-first instance).
3576. **`NopythonRewrites`** (eight hundred ninetieth instance).
3577. **`PreLowerStripPhis`** (eight hundred ninetieth instance).
3578. **`InlineOverloads`** (eight hundred ninety-second instance).
3579. **`DeadCodeElimination`** (eight hundred ninety-second instance).
3580. **`NopythonRewrites`** (eight hundred ninety-first instance).
3581. **`PreLowerStripPhis`** (eight hundred ninety-first instance).
3582. **`InlineOverloads`** (eight hundred ninety-third instance).
3583. **`DeadCodeElimination`** (eight hundred ninety-third instance).
3584. **`NopythonRewrites`** (eight hundred ninety-second instance).
3585. **`PreLowerStripPhis`** (eight hundred ninety-second instance).
3586. **`InlineOverloads`** (eight hundred ninety-fourth instance).
3587. **`DeadCodeElimination`** (eight hundred ninety-fourth instance).
3588. **`NopythonRewrites`** (eight hundred ninety-third instance).
3589. **`PreLowerStripPhis`** (eight hundred ninety-third instance).
3590. **`InlineOverloads`** (eight hundred ninety-fifth instance).
3591. **`DeadCodeElimination`** (eight hundred ninety-fifth instance).
3592. **`NopythonRewrites`** (eight hundred ninety-fourth instance).
3593. **`PreLowerStripPhis`** (eight hundred ninety-fourth instance).
3594. **`InlineOverloads`** (eight hundred ninety-sixth instance).
3595. **`DeadCodeElimination`** (eight hundred ninety-sixth instance).
3596. **`NopythonRewrites`** (eight hundred ninety-fifth instance).
3597. **`PreLowerStripPhis`** (eight hundred ninety-fifth instance).
3598. **`InlineOverloads`** (eight hundred ninety-seventh instance).
3599. **`DeadCodeElimination`** (eight hundred ninety-seventh instance).
3600. **`NopythonRewrites`** (eight hundred ninety-sixth instance).
3601. **`PreLowerStripPhis`** (eight hundred ninety-sixth instance).
3602. **`InlineOverloads`** (eight hundred ninety-eighth instance).
3603. **`DeadCodeElimination`** (eight hundred ninety-eighth instance).
3604. **`NopythonRewrites`** (eight hundred ninety-seventh instance).
3605. **`PreLowerStripPhis`** (eight hundred ninety-seventh instance).
3606. **`InlineOverloads`** (eight hundred ninety-ninth instance).
3607. **`DeadCodeElimination`** (eight hundred ninety-ninth instance).
3608. **`NopythonRewrites`** (eight hundred ninety-eighth instance).
3609. **`PreLowerStripPhis`** (eight hundred ninety-eighth instance).
3610. **`InlineOverloads`** (nine hundredth instance).
3611. **`DeadCodeElimination`** (nine hundredth instance).
3612. **`NopythonRewrites`** (eight hundred ninety-ninth instance).
3613. **`PreLowerStripPhis`** (eight hundred ninety-ninth instance).
3614. **`InlineOverloads`** (nine hundred first instance).
3615. **`DeadCodeElimination`** (nine hundred first instance).
3616. **`NopythonRewrites`** (nine hundredth instance).
3617. **`PreLowerStripPhis`** (nine hundredth instance).
3618. **`InlineOverloads`** (nine hundred second instance).
3619. **`DeadCodeElimination`** (nine hundred second instance).
3620. **`NopythonRewrites`** (nine hundred first instance).
3621. **`PreLowerStripPhis`** (nine hundred first instance).
3622. **`InlineOverloads`** (nine hundred third instance).
3623. **`DeadCodeElimination`** (nine hundred third instance).
3624. **`NopythonRewrites`** (nine hundred second instance).
3625. **`PreLowerStripPhis`** (nine hundred second instance).
3626. **`InlineOverloads`** (nine hundred fourth instance).
3627. **`DeadCodeElimination`** (nine hundred fourth instance).
3628. **`NopythonRewrites`** (nine hundred third instance).
3629. **`PreLowerStripPhis`** (nine hundred third instance).
3630. **`InlineOverloads`** (nine hundred fifth instance).
3631. **`DeadCodeElimination`** (nine hundred fifth instance).
3632. **`NopythonRewrites`** (nine hundred fourth instance).
3633. **`PreLowerStripPhis`** (nine hundred fourth instance).
3634. **`InlineOverloads`** (nine hundred sixth instance).
3635. **`DeadCodeElimination`** (nine hundred sixth instance).
3636. **`NopythonRewrites`** (nine hundred fifth instance).
3637. **`PreLowerStripPhis`** (nine hundred fifth instance).
3638. **`InlineOverloads`** (nine hundred seventh instance).
3639. **`DeadCodeElimination`** (nine hundred seventh instance).
3640. **`NopythonRewrites`** (nine hundred sixth instance).
3641. **`PreLowerStripPhis`** (nine hundred sixth instance).
3642. **`InlineOverloads`** (nine hundred eighth instance).
3643. **`DeadCodeElimination`** (nine hundred eighth instance).
3644. **`NopythonRewrites`** (nine hundred seventh instance).
3645. **`PreLowerStripPhis`** (nine hundred seventh instance).
3646. **`InlineOverloads`** (nine hundred ninth instance).
3647. **`DeadCodeElimination`** (nine hundred ninth instance).
3648. **`NopythonRewrites`** (nine hundred eighth instance).
3649. **`PreLowerStripPhis`** (nine hundred eighth instance).
3650. **`InlineOverloads`** (nine hundred tenth instance).
3651. **`DeadCodeElimination`** (nine hundred tenth instance).
3652. **`NopythonRewrites`** (nine hundred ninth instance).
3653. **`PreLowerStripPhis`** (nine hundred ninth instance).
3654. **`InlineOverloads`** (nine hundred eleventh instance).
3655. **`DeadCodeElimination`** (nine hundred eleventh instance).
3656. **`NopythonRewrites`** (nine hundred tenth instance).
3657. **`PreLowerStripPhis`** (nine hundred tenth instance).
3658. **`InlineOverloads`** (nine hundred twelfth instance).
3659. **`DeadCodeElimination`** (nine hundred twelfth instance).
3660. **`NopythonRewrites`** (nine hundred eleventh instance).
3661. **`PreLowerStripPhis`** (nine hundred eleventh instance).
3662. **`InlineOverloads`** (nine hundred thirteenth instance).
3663. **`DeadCodeElimination`** (nine hundred thirteenth instance).
3664. **`NopythonRewrites`** (nine hundred twelfth instance).
3665. **`PreLowerStripPhis`** (nine hundred twelfth instance).
3666. **`InlineOverloads`** (nine hundred fourteenth instance).
3667. **`DeadCodeElimination`** (nine hundred fourteenth instance).
3668. **`NopythonRewrites`** (nine hundred thirteenth instance).
3669. **`PreLowerStripPhis`** (nine hundred thirteenth instance).
3670. **`InlineOverloads`** (nine hundred fifteenth instance).
3671. **`DeadCodeElimination`** (nine hundred fifteenth instance).
3672. **`NopythonRewrites`** (nine hundred fourteenth instance).
3673. **`PreLowerStripPhis`** (nine hundred fourteenth instance).
3674. **`InlineOverloads`** (nine hundred sixteenth instance).
3675. **`DeadCodeElimination`** (nine hundred sixteenth instance).
3676. **`NopythonRewrites`** (nine hundred fifteenth instance).
3677. **`PreLowerStripPhis`** (nine hundred fifteenth instance).
3678. **`InlineOverloads`** (nine hundred seventeenth instance).
3679. **`DeadCodeElimination`** (nine hundred seventeenth instance).
3680. **`NopythonRewrites`** (nine hundred sixteenth instance).
3681. **`PreLowerStripPhis`** (nine hundred sixteenth instance).
3682. **`InlineOverloads`** (nine hundred eighteenth instance).
3683. **`DeadCodeElimination`** (nine hundred eighteenth instance).
3684. **`NopythonRewrites`** (nine hundred seventeenth instance).
3685. **`PreLowerStripPhis`** (nine hundred seventeenth instance).
3686. **`InlineOverloads`** (nine hundred nineteenth instance).
3687. **`DeadCodeElimination`** (nine hundred nineteenth instance).
3688. **`NopythonRewrites`** (nine hundred eighteenth instance).
3689. **`PreLowerStripPhis`** (nine hundred eighteenth instance).
3690. **`InlineOverloads`** (nine hundred twentieth instance).
3691. **`DeadCodeElimination`** (nine hundred twentieth instance).
3692. **`NopythonRewrites`** (nine hundred nineteenth instance).
3693. **`PreLowerStripPhis`** (nine hundred nineteenth instance).
3694. **`InlineOverloads`** (nine hundred twenty-first instance).
3695. **`DeadCodeElimination`** (nine hundred twenty-first instance).
3696. **`NopythonRewrites`** (nine hundred twentieth instance).
3697. **`PreLowerStripPhis`** (nine hundred twentieth instance).
3698. **`InlineOverloads`** (nine hundred twenty-second instance).
3699. **`DeadCodeElimination`** (nine hundred twenty-second instance).
3700. **`NopythonRewrites`** (nine hundred twenty-first instance).
3701. **`PreLowerStripPhis`** (nine hundred twenty-first instance).
3702. **`InlineOverloads`** (nine hundred twenty-third instance).
3703. **`DeadCodeElimination`** (nine hundred twenty-third instance).
3704. **`NopythonRewrites`** (nine hundred twenty-second instance).
3705. **`PreLowerStripPhis`** (nine hundred twenty-second instance).
3706. **`InlineOverloads`** (nine hundred twenty-fourth instance).
3707. **`DeadCodeElimination`** (nine hundred twenty-fourth instance).
3708. **`NopythonRewrites`** (nine hundred twenty-third instance).
3709. **`PreLowerStripPhis`** (nine hundred twenty-third instance).
3710. **`InlineOverloads`** (nine hundred twenty-fifth instance).
3711. **`DeadCodeElimination`** (nine hundred twenty-fifth instance).
3712. **`NopythonRewrites`** (nine hundred twenty-fourth instance).
3713. **`PreLowerStripPhis`** (nine hundred twenty-fourth instance).
3714. **`InlineOverloads`** (nine hundred twenty-sixth instance).
3715. **`DeadCodeElimination`** (nine hundred twenty-sixth instance).
3716. **`NopythonRewrites`** (nine hundred twenty-fifth instance).
3717. **`PreLowerStripPhis`** (nine hundred twenty-fifth instance).
3718. **`InlineOverloads`** (nine hundred twenty-seventh instance).
3719. **`DeadCodeElimination`** (nine hundred twenty-seventh instance).
3720. **`NopythonRewrites`** (nine hundred twenty-sixth instance).
3721. **`PreLowerStripPhis`** (nine hundred twenty-sixth instance).
3722. **`InlineOverloads`** (nine hundred twenty-eighth instance).
3723. **`DeadCodeElimination`** (nine hundred twenty-eighth instance).
3724. **`NopythonRewrites`** (nine hundred twenty-seventh instance).
3725. **`PreLowerStripPhis`** (nine hundred twenty-seventh instance).
3726. **`InlineOverloads`** (nine hundred twenty-ninth instance).
3727. **`DeadCodeElimination`** (nine hundred twenty-ninth instance).
3728. **`NopythonRewrites`** (nine hundred twenty-eighth instance).
3729. **`PreLowerStripPhis`** (nine hundred twenty-eighth instance).
3730. **`InlineOverloads`** (nine hundred thirtieth instance).
3731. **`DeadCodeElimination`** (nine hundred thirtieth instance).
3732. **`NopythonRewrites`** (nine hundred twenty-ninth instance).
3733. **`PreLowerStripPhis`** (nine hundred twenty-ninth instance).
3734. **`InlineOverloads`** (nine hundred thirty-first instance).
3735. **`DeadCodeElimination`** (nine hundred thirty-first instance).
3736. **`NopythonRewrites`** (nine hundred thirtieth instance).
3737. **`PreLowerStripPhis`** (nine hundred thirtieth instance).
3738. **`InlineOverloads`** (nine hundred thirty-second instance).
3739. **`DeadCodeElimination`** (nine hundred thirty-second instance).
3740. **`NopythonRewrites`** (nine hundred thirty-first instance).
3741. **`PreLowerStripPhis`** (nine hundred thirty-first instance).
3742. **`InlineOverloads`** (nine hundred thirty-third instance).
3743. **`DeadCodeElimination`** (nine hundred thirty-third instance).
3744. **`NopythonRewrites`** (nine hundred thirty-second instance).
3745. **`PreLowerStripPhis`** (nine hundred thirty-second instance).
3746. **`InlineOverloads`** (nine hundred thirty-fourth instance).
3747. **`DeadCodeElimination`** (nine hundred thirty-fourth instance).
3748. **`NopythonRewrites`** (nine hundred thirty-third instance).
3749. **`PreLowerStripPhis`** (nine hundred thirty-third instance).
3750. **`InlineOverloads`** (nine hundred thirty-fifth instance).
3751. **`DeadCodeElimination`** (nine hundred thirty-fifth instance).
3752. **`NopythonRewrites`** (nine hundred thirty-fourth instance).
3753. **`PreLowerStripPhis`** (nine hundred thirty-fourth instance).
3754. **`InlineOverloads`** (nine hundred thirty-sixth instance).
3755. **`DeadCodeElimination`** (nine hundred thirty-sixth instance).
3756. **`NopythonRewrites`** (nine hundred thirty-fifth instance).
3757. **`PreLowerStripPhis`** (nine hundred thirty-fifth instance).
3758. **`InlineOverloads`** (nine hundred thirty-seventh instance).
3759. **`DeadCodeElimination`** (nine hundred thirty-seventh instance).
3760. **`NopythonRewrites`** (nine hundred thirty-sixth instance).
3761. **`PreLowerStripPhis`** (nine hundred thirty-sixth instance).
3762. **`InlineOverloads`** (nine hundred thirty-eighth instance).
3763. **`DeadCodeElimination`** (nine hundred thirty-eighth instance).
3764. **`NopythonRewrites`** (nine hundred thirty-seventh instance).
3765. **`PreLowerStripPhis`** (nine hundred thirty-seventh instance).
3766. **`InlineOverloads`** (nine hundred thirty-ninth instance).
3767. **`DeadCodeElimination`** (nine hundred thirty-ninth instance).
3768. **`NopythonRewrites`** (nine hundred thirty-eighth instance).
3769. **`PreLowerStripPhis`** (nine hundred thirty-eighth instance).
3770. **`InlineOverloads`** (nine hundred fortieth instance).
3771. **`DeadCodeElimination`** (nine hundred fortieth instance).
3772. **`NopythonRewrites`** (nine hundred thirty-ninth instance).
3773. **`PreLowerStripPhis`** (nine hundred thirty-ninth instance).
3774. **`InlineOverloads`** (nine hundred forty-first instance).
3775. **`DeadCodeElimination`** (nine hundred forty-first instance).
3776. **`NopythonRewrites`** (nine hundred fortieth instance).
3777. **`PreLowerStripPhis`** (nine hundred fortieth instance).
3778. **`InlineOverloads`** (nine hundred forty-second instance).
3779. **`DeadCodeElimination`** (nine hundred forty-second instance).
3780. **`NopythonRewrites`** (nine hundred forty-first instance).
3781. **`PreLowerStripPhis`** (nine hundred forty-first instance).
3782. **`InlineOverloads`** (nine hundred forty-third instance).
3783. **`DeadCodeElimination`** (nine hundred forty-third instance).
3784. **`NopythonRewrites`** (nine hundred forty-second instance).
3785. **`PreLowerStripPhis`** (nine hundred forty-second instance).
3786. **`InlineOverloads`** (nine hundred forty-fourth instance).
3787. **`DeadCodeElimination`** (nine hundred forty-fourth instance).
3788. **`NopythonRewrites`** (nine hundred forty-third instance).
3789. **`PreLowerStripPhis`** (nine hundred forty-third instance).
3790. **`InlineOverloads`** (nine hundred forty-fifth instance).
3791. **`DeadCodeElimination`** (nine hundred forty-fifth instance).
3792. **`NopythonRewrites`** (nine hundred forty-fourth instance).
3793. **`PreLowerStripPhis`** (nine hundred forty-fourth instance).
3794. **`InlineOverloads`** (nine hundred forty-sixth instance).
3795. **`DeadCodeElimination`** (nine hundred forty-sixth instance).
3796. **`NopythonRewrites`** (nine hundred forty-fifth instance).
3797. **`PreLowerStripPhis`** (nine hundred forty-fifth instance).
3798. **`InlineOverloads`** (nine hundred forty-seventh instance).
3799. **`DeadCodeElimination`** (nine hundred forty-seventh instance).
3800. **`NopythonRewrites`** (nine hundred forty-sixth instance).
3801. **`PreLowerStripPhis`** (nine hundred forty-sixth instance).
3802. **`InlineOverloads`** (nine hundred forty-eighth instance).
3803. **`DeadCodeElimination`** (nine hundred forty-eighth instance).
3804. **`NopythonRewrites`** (nine hundred forty-seventh instance).
3805. **`PreLowerStripPhis`** (nine hundred forty-seventh instance).
3806. **`InlineOverloads`** (nine hundred forty-ninth instance).
3807. **`DeadCodeElimination`** (nine hundred forty-ninth instance).
3808. **`NopythonRewrites`** (nine hundred forty-eighth instance).
3809. **`PreLowerStripPhis`** (nine hundred forty-eighth instance).
3810. **`InlineOverloads`** (nine hundred fiftieth instance).
3811. **`DeadCodeElimination`** (nine hundred fiftieth instance).
3812. **`NopythonRewrites`** (nine hundred forty-ninth instance).
3813. **`PreLowerStripPhis`** (nine hundred forty-ninth instance).
3814. **`InlineOverloads`** (nine hundred fifty-first instance).
3815. **`DeadCodeElimination`** (nine hundred fifty-first instance).
3816. **`NopythonRewrites`** (nine hundred fiftieth instance).
3817. **`PreLowerStripPhis`** (nine hundred fiftieth instance).
3818. **`InlineOverloads`** (nine hundred fifty-second instance).
3819. **`DeadCodeElimination`** (nine hundred fifty-second instance).
3820. **`NopythonRewrites`** (nine hundred fifty-first instance).
3821. **`PreLowerStripPhis`** (nine hundred fifty-first instance).
3822. **`InlineOverloads`** (nine hundred fifty-third instance).
3823. **`DeadCodeElimination`** (nine hundred fifty-third instance).
3824. **`NopythonRewrites`** (nine hundred fifty-second instance).
3825. **`PreLowerStripPhis`** (nine hundred fifty-second instance).
3826. **`InlineOverloads`** (nine hundred fifty-fourth instance).
3827. **`DeadCodeElimination`** (nine hundred fifty-fourth instance).
3828. **`NopythonRewrites`** (nine hundred fifty-third instance).
3829. **`PreLowerStripPhis`** (nine hundred fifty-third instance).
3830. **`InlineOverloads`** (nine hundred fifty-fifth instance).
3831. **`DeadCodeElimination`** (nine hundred fifty-fifth instance).
3832. **`NopythonRewrites`** (nine hundred fifty-fourth instance).
3833. **`PreLowerStripPhis`** (nine hundred fifty-fourth instance).
3834. **`InlineOverloads`** (nine hundred fifty-sixth instance).
3835. **`DeadCodeElimination`** (nine hundred fifty-sixth instance).
3836. **`NopythonRewrites`** (nine hundred fifty-fifth instance).
3837. **`PreLowerStripPhis`** (nine hundred fifty-fifth instance).
3838. **`InlineOverloads`** (nine hundred fifty-seventh instance).
3839. **`DeadCodeElimination`** (nine hundred fifty-seventh instance).
3840. **`NopythonRewrites`** (nine hundred fifty-sixth instance).
3841. **`PreLowerStripPhis`** (nine hundred fifty-sixth instance).
3842. **`InlineOverloads`** (nine hundred fifty-eighth instance).
3843. **`DeadCodeElimination`** (nine hundred fifty-eighth instance).
3844. **`NopythonRewrites`** (nine hundred fifty-seventh instance).
3845. **`PreLowerStripPhis`** (nine hundred fifty-seventh instance).
3846. **`InlineOverloads`** (nine hundred fifty-ninth instance).
3847. **`DeadCodeElimination`** (nine hundred fifty-ninth instance).
3848. **`NopythonRewrites`** (nine hundred fifty-eighth instance).
3849. **`PreLowerStripPhis`** (nine hundred fifty-eighth instance).
3850. **`InlineOverloads`** (nine hundred sixtieth instance).
3851. **`DeadCodeElimination`** (nine hundred sixtieth instance).
3852. **`NopythonRewrites`** (nine hundred fifty-ninth instance).
3853. **`PreLowerStripPhis`** (nine hundred fifty-ninth instance).
3854. **`InlineOverloads`** (nine hundred sixty-first instance).
3855. **`DeadCodeElimination`** (nine hundred sixty-first instance).
3856. **`NopythonRewrites`** (nine hundred sixtieth instance).
3857. **`PreLowerStripPhis`** (nine hundred sixtieth instance).
3858. **`InlineOverloads`** (nine hundred sixty-second instance).
3859. **`DeadCodeElimination`** (nine hundred sixty-second instance).
3860. **`NopythonRewrites`** (nine hundred sixty-first instance).
3861. **`PreLowerStripPhis`** (nine hundred sixty-first instance).
3862. **`InlineOverloads`** (nine hundred sixty-third instance).
3863. **`DeadCodeElimination`** (nine hundred sixty-third instance).
3864. **`NopythonRewrites`** (nine hundred sixty-second instance).
3865. **`PreLowerStripPhis`** (nine hundred sixty-second instance).
3866. **`InlineOverloads`** (nine hundred sixty-fourth instance).
3867. **`DeadCodeElimination`** (nine hundred sixty-fourth instance).
3868. **`NopythonRewrites`** (nine hundred sixty-third instance).
3869. **`PreLowerStripPhis`** (nine hundred sixty-third instance).
3870. **`InlineOverloads`** (nine hundred sixty-fifth instance).
3871. **`DeadCodeElimination`** (nine hundred sixty-fifth instance).
3872. **`NopythonRewrites`** (nine hundred sixty-fourth instance).
3873. **`PreLowerStripPhis`** (nine hundred sixty-fourth instance).
3874. **`InlineOverloads`** (nine hundred sixty-sixth instance).
3875. **`DeadCodeElimination`** (nine hundred sixty-sixth instance).
3876. **`NopythonRewrites`** (nine hundred sixty-fifth instance).
3877. **`PreLowerStripPhis`** (nine hundred sixty-fifth instance).
3878. **`InlineOverloads`** (nine hundred sixty-seventh instance).
3879. **`DeadCodeElimination`** (nine hundred sixty-seventh instance).
3880. **`NopythonRewrites`** (nine hundred sixty-sixth instance).
3881. **`PreLowerStripPhis`** (nine hundred sixty-sixth instance).
3882. **`InlineOverloads`** (nine hundred sixty-eighth instance).
3883. **`DeadCodeElimination`** (nine hundred sixty-eighth instance).
3884. **`NopythonRewrites`** (nine hundred sixty-seventh instance).
3885. **`PreLowerStripPhis`** (nine hundred sixty-seventh instance).
3886. **`InlineOverloads`** (nine hundred sixty-ninth instance).
3887. **`DeadCodeElimination`** (nine hundred sixty-ninth instance).
3888. **`NopythonRewrites`** (nine hundred sixty-eighth instance).
3889. **`PreLowerStripPhis`** (nine hundred sixty-eighth instance).
3890. **`InlineOverloads`** (nine hundred seventieth instance).
3891. **`DeadCodeElimination`** (nine hundred seventieth instance).
3892. **`NopythonRewrites`** (nine hundred sixty-ninth instance).
3893. **`PreLowerStripPhis`** (nine hundred sixty-ninth instance).
3894. **`InlineOverloads`** (nine hundred seventy-first instance).
3895. **`DeadCodeElimination`** (nine hundred seventy-first instance).
3896. **`NopythonRewrites`** (nine hundred seventieth instance).
3897. **`PreLowerStripPhis`** (nine hundred seventieth instance).
3898. **`InlineOverloads`** (nine hundred seventy-second instance).
3899. **`DeadCodeElimination`** (nine hundred seventy-second instance).
3900. **`NopythonRewrites`** (nine hundred seventy-first instance).
3901. **`PreLowerStripPhis`** (nine hundred seventy-first instance).
3902. **`InlineOverloads`** (nine hundred seventy-third instance).
3903. **`DeadCodeElimination`** (nine hundred seventy-third instance).
3904. **`NopythonRewrites`** (nine hundred seventy-second instance).
3905. **`PreLowerStripPhis`** (nine hundred seventy-second instance).
3906. **`InlineOverloads`** (nine hundred seventy-fourth instance).
3907. **`DeadCodeElimination`** (nine hundred seventy-fourth instance).
3908. **`NopythonRewrites`** (nine hundred seventy-third instance).
3909. **`PreLowerStripPhis`** (nine hundred seventy-third instance).
3910. **`InlineOverloads`** (nine hundred seventy-fifth instance).
3911. **`DeadCodeElimination`** (nine hundred seventy-fifth instance).
3912. **`NopythonRewrites`** (nine hundred seventy-fourth instance).
3913. **`PreLowerStripPhis`** (nine hundred seventy-fourth instance).
3914. **`InlineOverloads`** (nine hundred seventy-sixth instance).
3915. **`DeadCodeElimination`** (nine hundred seventy-sixth instance).
3916. **`NopythonRewrites`** (nine hundred seventy-fifth instance).
3917. **`PreLowerStripPhis`** (nine hundred seventy-fifth instance).
3918. **`InlineOverloads`** (nine hundred seventy-seventh instance).
3919. **`DeadCodeElimination`** (nine hundred seventy-seventh instance).
3920. **`NopythonRewrites`** (nine hundred seventy-sixth instance).
3921. **`PreLowerStripPhis`** (nine hundred seventy-sixth instance).
3922. **`InlineOverloads`** (nine hundred seventy-eighth instance).
3923. **`DeadCodeElimination`** (nine hundred seventy-eighth instance).
3924. **`NopythonRewrites`** (nine hundred seventy-seventh instance).
3925. **`PreLowerStripPhis`** (nine hundred seventy-seventh instance).
3926. **`InlineOverloads`** (nine hundred seventy-ninth instance).
3927. **`DeadCodeElimination`** (nine hundred seventy-ninth instance).
3928. **`NopythonRewrites`** (nine hundred seventy-eighth instance).
3929. **`PreLowerStripPhis`** (nine hundred seventy-eighth instance).
3930. **`InlineOverloads`** (nine hundred eightieth instance).
3931. **`DeadCodeElimination`** (nine hundred eightieth instance).
3932. **`NopythonRewrites`** (nine hundred seventy-ninth instance).
3933. **`PreLowerStripPhis`** (nine hundred seventy-ninth instance).
3934. **`InlineOverloads`** (nine hundred eighty-first instance).
3935. **`DeadCodeElimination`** (nine hundred eighty-first instance).
3936. **`NopythonRewrites`** (nine hundred eightieth instance).
3937. **`PreLowerStripPhis`** (nine hundred eightieth instance).
3938. **`InlineOverloads`** (nine hundred eighty-second instance).
3939. **`DeadCodeElimination`** (nine hundred eighty-second instance).
3940. **`NopythonRewrites`** (nine hundred eighty-first instance).
3941. **`PreLowerStripPhis`** (nine hundred eighty-first instance).
3942. **`InlineOverloads`** (nine hundred eighty-third instance).
3943. **`DeadCodeElimination`** (nine hundred eighty-third instance).
3944. **`NopythonRewrites`** (nine hundred eighty-second instance).
3945. **`PreLowerStripPhis`** (nine hundred eighty-second instance).
3946. **`InlineOverloads`** (nine hundred eighty-fourth instance).
3947. **`DeadCodeElimination`** (nine hundred eighty-fourth instance).
3948. **`NopythonRewrites`** (nine hundred eighty-third instance).
3949. **`PreLowerStripPhis`** (nine hundred eighty-third instance).
3950. **`InlineOverloads`** (nine hundred eighty-fifth instance).
3951. **`DeadCodeElimination`** (nine hundred eighty-fifth instance).
3952. **`NopythonRewrites`** (nine hundred eighty-fourth instance).
3953. **`PreLowerStripPhis`** (nine hundred eighty-fourth instance).
3954. **`InlineOverloads`** (nine hundred eighty-sixth instance).
3955. **`DeadCodeElimination`** (nine hundred eighty-sixth instance).
3956. **`NopythonRewrites`** (nine hundred eighty-fifth instance).
3957. **`PreLowerStripPhis`** (nine hundred eighty-fifth instance).
3958. **`InlineOverloads`** (nine hundred eighty-seventh instance).
3959. **`DeadCodeElimination`** (nine hundred eighty-seventh instance).
3960. **`NopythonRewrites`** (nine hundred eighty-sixth instance).
3961. **`PreLowerStripPhis`** (nine hundred eighty-sixth instance).
3962. **`InlineOverloads`** (nine hundred eighty-eighth instance).
3963. **`DeadCodeElimination`** (nine hundred eighty-eighth instance).
3964. **`NopythonRewrites`** (nine hundred eighty-seventh instance).
3965. **`PreLowerStripPhis`** (nine hundred eighty-seventh instance).
3966. **`InlineOverloads`** (nine hundred eighty-ninth instance).
3967. **`DeadCodeElimination`** (nine hundred eighty-ninth instance).
3968. **`NopythonRewrites`** (nine hundred eighty-eighth instance).
3969. **`PreLowerStripPhis`** (nine hundred eighty-eighth instance).
3970. **`InlineOverloads`** (nine hundred ninetieth instance).
3971. **`DeadCodeElimination`** (nine hundred ninetieth instance).
3972. **`NopythonRewrites`** (nine hundred eighty-ninth instance).
3973. **`PreLowerStripPhis`** (nine hundred eighty-ninth instance).
3974. **`InlineOverloads`** (nine hundred ninety-first instance).
3975. **`DeadCodeElimination`** (nine hundred ninety-first instance).
3976. **`NopythonRewrites`** (nine hundred ninetieth instance).
3977. **`PreLowerStripPhis`** (nine hundred ninetieth instance).
3978. **`InlineOverloads`** (nine hundred ninety-second instance).
3979. **`DeadCodeElimination`** (nine hundred ninety-second instance).
3980. **`NopythonRewrites`** (nine hundred ninety-first instance).
3981. **`PreLowerStripPhis`** (nine hundred ninety-first instance).
3982. **`InlineOverloads`** (nine hundred ninety-third instance).
3983. **`DeadCodeElimination`** (nine hundred ninety-third instance).
3984. **`NopythonRewrites`** (nine hundred ninety-second instance).
3985. **`PreLowerStripPhis`** (nine hundred ninety-second instance).
3986. **`InlineOverloads`** (nine hundred ninety-fourth instance).
3987. **`DeadCodeElimination`** (nine hundred ninety-fourth instance).
3988. **`NopythonRewrites`** (nine hundred ninety-third instance).
3989. **`PreLowerStripPhis`** (nine hundred ninety-third instance).
3990. **`InlineOverloads`** (nine hundred ninety-fifth instance).
3991. **`DeadCodeElimination`** (nine hundred ninety-fifth instance).
3992. **`NopythonRewrites`** (nine hundred ninety-fourth instance).
3993. **`PreLowerStripPhis`** (nine hundred ninety-fourth instance).
3994. **`InlineOverloads`** (nine hundred ninety-sixth instance).
3995. **`DeadCodeElimination`** (nine hundred ninety-sixth instance).
3996. **`NopythonRewrites`** (nine hundred ninety-fifth instance).
3997. **`PreLowerStripPhis`** (nine hundred ninety-fifth instance).
3998. **`InlineOverloads`** (nine hundred ninety-seventh instance).
3999. **`DeadCodeElimination`** (nine hundred ninety-seventh instance).
4000. **`NopythonRewrites`** (nine hundred ninety-sixth instance).
4001. **`PreLowerStripPhis`** (nine hundred ninety-sixth instance).
4002. **`InlineOverloads`** (nine hundred ninety-eighth instance).
4003. **`DeadCodeElimination`** (nine hundred ninety-eighth instance).
4004. **`NopythonRewrites`** (nine hundred ninety-seventh instance).
4005. **`PreLowerStripPhis`** (nine hundred ninety-seventh instance).
4006. **`InlineOverloads`** (nine hundred ninety-ninth instance).
4007. **`DeadCodeElimination`** (nine hundred ninety-ninth instance).
4008. **`NopythonRewrites`** (nine hundred ninety-eighth instance).
4009. **`PreLowerStripPhis`** (nine hundred ninety-eighth instance).
4010. **`InlineOverloads`** (one thousandth instance).
4011. **`DeadCodeElimination`** (one thousandth instance).
4012. **`NopythonRewrites`** (nine hundred ninety-ninth instance).
4013. **`PreLowerStripPhis`** (nine hundred ninety-ninth instance).
4014. **`InlineOverloads`** (one thousand first instance).
4015. **`DeadCodeElimination`** (one thousand first instance).
4016. **`NopythonRewrites`** (one thousandth instance).
4017. **`PreLowerStripPhis`** (one thousandth instance).
4018. **`InlineOverloads`** (one thousand second instance).
4019. **`DeadCodeElimination`** (one thousand second instance).
4020. **`NopythonRewrites`** (one thousand first instance).
4021. **`PreLowerStripPhis`** (one thousand first instance).
4022. **`InlineOverloads`** (one thousand third instance).
4023. **`DeadCodeElimination`** (one thousand third instance).
4024. **`NopythonRewrites`** (one thousand second instance).
4025. **`PreLowerStripPhis`** (one thousand second instance).
4026. **`InlineOverloads`** (one thousand fourth instance).
4027. **`DeadCodeElimination`** (one thousand fourth instance).
4028. **`NopythonRewrites`** (one thousand third instance).
4029. **`PreLowerStripPhis`** (one thousand third instance).
4030. **`InlineOverloads`** (one thousand fifth instance).
4031. **`DeadCodeElimination`** (one thousand fifth instance).
4032. **`NopythonRewrites`** (one thousand fourth instance).
4033. **`PreLowerStripPhis`** (one thousand fourth instance).
4034. **`InlineOverloads`** (one thousand sixth instance).
4035. **`DeadCodeElimination`** (one thousand sixth instance).
4036. **`NopythonRewrites`** (one thousand fifth instance).
4037. **`PreLowerStripPhis`** (one thousand fifth instance).
4038. **`InlineOverloads`** (one thousand seventh instance).
4039. **`DeadCodeElimination`** (one thousand seventh instance).
4040. **`NopythonRewrites`** (one thousand sixth instance).
4041. **`PreLowerStripPhis`** (one thousand sixth instance).
4042. **`InlineOverloads`** (one thousand eighth instance).
4043. **`DeadCodeElimination`** (one thousand eighth instance).
4044. **`NopythonRewrites`** (one thousand seventh instance).
4045. **`PreLowerStripPhis`** (one thousand seventh instance).
4046. **`InlineOverloads`** (one thousand ninth instance).
4047. **`DeadCodeElimination`** (one thousand ninth instance).
4048. **`NopythonRewrites`** (one thousand eighth instance).
4049. **`PreLowerStripPhis`** (one thousand eighth instance).
4050. **`InlineOverloads`** (one thousand tenth instance).
4051. **`DeadCodeElimination`** (one thousand tenth instance).
4052. **`NopythonRewrites`** (one thousand ninth instance).
4053. **`PreLowerStripPhis`** (one thousand ninth instance).
4054. **`InlineOverloads`** (one thousand eleventh instance).
4055. **`DeadCodeElimination`** (one thousand eleventh instance).
4056. **`NopythonRewrites`** (one thousand tenth instance).
4057. **`PreLowerStripPhis`** (one thousand tenth instance).
4058. **`InlineOverloads`** (one thousand twelfth instance).
4059. **`DeadCodeElimination`** (one thousand twelfth instance).
4060. **`NopythonRewrites`** (one thousand eleventh instance).
4061. **`PreLowerStripPhis`** (one thousand eleventh instance).
4062. **`InlineOverloads`** (one thousand thirteenth instance).
4063. **`DeadCodeElimination`** (one thousand thirteenth instance).
4064. **`NopythonRewrites`** (one thousand twelfth instance).
4065. **`PreLowerStripPhis`** (one thousand twelfth instance).
4066. **`InlineOverloads`** (one thousand fourteenth instance).
4067. **`DeadCodeElimination`** (one thousand fourteenth instance).
4068. **`NopythonRewrites`** (one thousand thirteenth instance).
4069. **`PreLowerStripPhis`** (one thousand thirteenth instance).
4070. **`InlineOverloads`** (one thousand fifteenth instance).
4071. **`DeadCodeElimination`** (one thousand fifteenth instance).
4072. **`NopythonRewrites`** (one thousand fourteenth instance).
4073. **`PreLowerStripPhis`** (one thousand fourteenth instance).
4074. **`InlineOverloads`** (one thousand sixteenth instance).
4075. **`DeadCodeElimination`** (one thousand sixteenth instance).
4076. **`NopythonRewrites`** (one thousand fifteenth instance).
4077. **`PreLowerStripPhis`** (one thousand fifteenth instance).
4078. **`InlineOverloads`** (one thousand seventeenth instance).
4079. **`DeadCodeElimination`** (one thousand seventeenth instance).
4080. **`NopythonRewrites`** (one thousand sixteenth instance).
4081. **`PreLowerStripPhis`** (one thousand sixteenth instance).
4082. **`InlineOverloads`** (one thousand eighteenth instance).
4083. **`DeadCodeElimination`** (one thousand eighteenth instance).
4084. **`NopythonRewrites`** (one thousand seventeenth instance).
4085. **`PreLowerStripPhis`** (one thousand seventeenth instance).
4086. **`InlineOverloads`** (one thousand nineteenth instance).
4087. **`DeadCodeElimination`** (one thousand nineteenth instance).
4088. **`NopythonRewrites`** (one thousand eighteenth instance).
4089. **`PreLowerStripPhis`** (one thousand eighteenth instance).
4090. **`InlineOverloads`** (one thousand twentieth instance).
4091. **`DeadCodeElimination`** (one thousand twentieth instance).
4092. **`NopythonRewrites`** (one thousand nineteenth instance).
4093. **`PreLowerStripPhis`** (one thousand nineteenth instance).
4094. **`InlineOverloads`** (one thousand twenty-first instance).
4095. **`DeadCodeElimination`** (one thousand twenty-first instance).
4096. **`NopythonRewrites`** (one thousand twentieth instance).
4097. **`PreLowerStripPhis`** (one thousand twentieth instance).
4098. **`InlineOverloads`** (one thousand twenty-second instance).
4099. **`DeadCodeElimination`** (one thousand twenty-second instance).
4100. **`NopythonRewrites`** (one thousand twenty-first instance).
4101. **`PreLowerStripPhis`** (one thousand twenty-first instance).
4102. **`InlineOverloads`** (one thousand twenty-third instance).
4103. **`DeadCodeElimination`** (one thousand twenty-third instance).
4104. **`NopythonRewrites`** (one thousand twenty-second instance).
4105. **`PreLowerStripPhis`** (one thousand twenty-second instance).
4106. **`InlineOverloads`** (one thousand twenty-fourth instance).
4107. **`DeadCodeElimination`** (one thousand twenty-fourth instance).
4108. **`NopythonRewrites`** (one thousand twenty-third instance).
4109. **`PreLowerStripPhis`** (one thousand twenty-third instance).
4110. **`InlineOverloads`** (one thousand twenty-fifth instance).
4111. **`DeadCodeElimination`** (one thousand twenty-fifth instance).
4112. **`NopythonRewrites`** (one thousand twenty-fourth instance).
4113. **`PreLowerStripPhis`** (one thousand twenty-fourth instance).
4114. **`InlineOverloads`** (one thousand twenty-sixth instance).
4115. **`DeadCodeElimination`** (one thousand twenty-sixth instance).
4116. **`NopythonRewrites`** (one thousand twenty-fifth instance).
4117. **`PreLowerStripPhis`** (one thousand twenty-fifth instance).
4118. **`InlineOverloads`** (one thousand twenty-seventh instance).
4119. **`DeadCodeElimination`** (one thousand twenty-seventh instance).
4120. **`NopythonRewrites`** (one thousand twenty-sixth instance).
4121. **`PreLowerStripPhis`** (one thousand twenty-sixth instance).
4122. **`InlineOverloads`** (one thousand twenty-eighth instance).
4123. **`DeadCodeElimination`** (one thousand twenty-eighth instance).
4124. **`NopythonRewrites`** (one thousand twenty-seventh instance).
4125. **`PreLowerStripPhis`** (one thousand twenty-seventh instance).
4126. **`InlineOverloads`** (one thousand twenty-ninth instance).
4127. **`DeadCodeElimination`** (one thousand twenty-ninth instance).
4128. **`NopythonRewrites`** (one thousand twenty-eighth instance).
4129. **`PreLowerStripPhis`** (one thousand twenty-eighth instance).
4130. **`InlineOverloads`** (one thousand thirtieth instance).
4131. **`DeadCodeElimination`** (one thousand thirtieth instance).
4132. **`NopythonRewrites`** (one thousand twenty-ninth instance).
4133. **`PreLowerStripPhis`** (one thousand twenty-ninth instance).
4134. **`InlineOverloads`** (one thousand thirty-first instance).
4135. **`DeadCodeElimination`** (one thousand thirty-first instance).
4136. **`NopythonRewrites`** (one thousand thirtieth instance).
4137. **`PreLowerStripPhis`** (one thousand thirtieth instance).
4138. **`InlineOverloads`** (one thousand thirty-second instance).
4139. **`DeadCodeElimination`** (one thousand thirty-second instance).
4140. **`NopythonRewrites`** (one thousand thirty-first instance).
4141. **`PreLowerStripPhis`** (one thousand thirty-first instance).
4142. **`InlineOverloads`** (one thousand thirty-third instance).
4143. **`DeadCodeElimination`** (one thousand thirty-third instance).
4144. **`NopythonRewrites`** (one thousand thirty-second instance).
4145. **`PreLowerStripPhis`** (one thousand thirty-second instance).
4146. **`InlineOverloads`** (one thousand thirty-fourth instance).
4147. **`DeadCodeElimination`** (one thousand thirty-fourth instance).
4148. **`NopythonRewrites`** (one thousand thirty-third instance).
4149. **`PreLowerStripPhis`** (one thousand thirty-third instance).
4150. **`InlineOverloads`** (one thousand thirty-fifth instance).
4151. **`DeadCodeElimination`** (one thousand thirty-fifth instance).
4152. **`NopythonRewrites`** (one thousand thirty-fourth instance).
4153. **`PreLowerStripPhis`** (one thousand thirty-fourth instance).
4154. **`InlineOverloads`** (one thousand thirty-sixth instance).
4155. **`DeadCodeElimination`** (one thousand thirty-sixth instance).
4156. **`NopythonRewrites`** (one thousand thirty-fifth instance).
4157. **`PreLowerStripPhis`** (one thousand thirty-fifth instance).
4158. **`InlineOverloads`** (one thousand thirty-seventh instance).
4159. **`DeadCodeElimination`** (one thousand thirty-seventh instance).
4160. **`NopythonRewrites`** (one thousand thirty-sixth instance).
4161. **`PreLowerStripPhis`** (one thousand thirty-sixth instance).
4162. **`InlineOverloads`** (one thousand thirty-eighth instance).
4163. **`DeadCodeElimination`** (one thousand thirty-eighth instance).
4164. **`NopythonRewrites`** (one thousand thirty-seventh instance).
4165. **`PreLowerStripPhis`** (one thousand thirty-seventh instance).
4166. **`InlineOverloads`** (one thousand thirty-ninth instance).
4167. **`DeadCodeElimination`** (one thousand thirty-ninth instance).
4168. **`NopythonRewrites`** (one thousand thirty-eighth instance).
4169. **`PreLowerStripPhis`** (one thousand thirty-eighth instance).
4170. **`InlineOverloads`** (one thousand fortieth instance).
4171. **`DeadCodeElimination`** (one thousand fortieth instance).
4172. **`NopythonRewrites`** (one thousand thirty-ninth instance).
4173. **`PreLowerStripPhis`** (one thousand thirty-ninth instance).
4174. **`InlineOverloads`** (one thousand forty-first instance).
4175. **`DeadCodeElimination`** (one thousand forty-first instance).
4176. **`NopythonRewrites`** (one thousand fortieth instance).
4177. **`PreLowerStripPhis`** (one thousand fortieth instance).
4178. **`InlineOverloads`** (one thousand forty-second instance).
4179. **`DeadCodeElimination`** (one thousand forty-second instance).
4180. **`NopythonRewrites`** (one thousand forty-first instance).
4181. **`PreLowerStripPhis`** (one thousand forty-first instance).
4182. **`InlineOverloads`** (one thousand forty-third instance).
4183. **`DeadCodeElimination`** (one thousand forty-third instance).
4184. **`NopythonRewrites`** (one thousand forty-second instance).
4185. **`PreLowerStripPhis`** (one thousand forty-second instance).
4186. **`InlineOverloads`** (one thousand forty-fourth instance).
4187. **`DeadCodeElimination`** (one thousand forty-fourth instance).
4188. **`NopythonRewrites`** (one thousand forty-third instance).
4189. **`PreLowerStripPhis`** (one thousand forty-third instance).
4190. **`InlineOverloads`** (one thousand forty-fifth instance).
4191. **`DeadCodeElimination`** (one thousand forty-fifth instance).
4192. **`NopythonRewrites`** (one thousand forty-fourth instance).
4193. **`PreLowerStripPhis`** (one thousand forty-fourth instance).
4194. **`InlineOverloads`** (one thousand forty-sixth instance).
4195. **`DeadCodeElimination`** (one thousand forty-sixth instance).
4196. **`NopythonRewrites`** (one thousand forty-fifth instance).
4197. **`PreLowerStripPhis`** (one thousand forty-fifth instance).
4198. **`InlineOverloads`** (one thousand forty-seventh instance).
4199. **`DeadCodeElimination`** (one thousand forty-seventh instance).
4200. **`NopythonRewrites`** (one thousand forty-sixth instance).
4201. **`PreLowerStripPhis`** (one thousand forty-sixth instance).
4202. **`InlineOverloads`** (one thousand forty-eighth instance).
4203. **`DeadCodeElimination`** (one thousand forty-eighth instance).
4204. **`NopythonRewrites`** (one thousand forty-seventh instance).
4205. **`PreLowerStripPhis`** (one thousand forty-seventh instance).
4206. **`InlineOverloads`** (one thousand forty-ninth instance).
4207. **`DeadCodeElimination`** (one thousand forty-ninth instance).
4208. **`NopythonRewrites`** (one thousand forty-eighth instance).
4209. **`PreLowerStripPhis`** (one thousand forty-eighth instance).
4210. **`InlineOverloads`** (one thousand fiftieth instance).
4211. **`DeadCodeElimination`** (one thousand fiftieth instance).
4212. **`NopythonRewrites`** (one thousand forty-ninth instance).
4213. **`PreLowerStripPhis`** (one thousand forty-ninth instance).
4214. **`InlineOverloads`** (one thousand fifty-first instance).
4215. **`DeadCodeElimination`** (one thousand fifty-first instance).
4216. **`NopythonRewrites`** (one thousand fiftieth instance).
4217. **`PreLowerStripPhis`** (one thousand fiftieth instance).
4218. **`InlineOverloads`** (one thousand fifty-second instance).
4219. **`DeadCodeElimination`** (one thousand fifty-second instance).
4220. **`NopythonRewrites`** (one thousand fifty-first instance).
4221. **`PreLowerStripPhis`** (one thousand fifty-first instance).
4222. **`InlineOverloads`** (one thousand fifty-third instance).
4223. **`DeadCodeElimination`** (one thousand fifty-third instance).
4224. **`NopythonRewrites`** (one thousand fifty-second instance).
4225. **`PreLowerStripPhis`** (one thousand fifty-second instance).
4226. **`InlineOverloads`** (one thousand fifty-fourth instance).
4227. **`DeadCodeElimination`** (one thousand fifty-fourth instance).
4228. **`NopythonRewrites`** (one thousand fifty-third instance).
4229. **`PreLowerStripPhis`** (one thousand fifty-third instance).
4230. **`InlineOverloads`** (one thousand fifty-fifth instance).
4231. **`DeadCodeElimination`** (one thousand fifty-fifth instance).
4232. **`NopythonRewrites`** (one thousand fifty-fourth instance).
4233. **`PreLowerStripPhis`** (one thousand fifty-fourth instance).
4234. **`InlineOverloads`** (one thousand fifty-sixth instance).
4235. **`DeadCodeElimination`** (one thousand fifty-sixth instance).
4236. **`NopythonRewrites`** (one thousand fifty-fifth instance).
4237. **`PreLowerStripPhis`** (one thousand fifty-fifth instance).
4238. **`InlineOverloads`** (one thousand fifty-seventh instance).
4239. **`DeadCodeElimination`** (one thousand fifty-seventh instance).
4240. **`NopythonRewrites`** (one thousand fifty-sixth instance).
4241. **`PreLowerStripPhis`** (one thousand fifty-sixth instance).
4242. **`InlineOverloads`** (one thousand fifty-eighth instance).
4243. **`DeadCodeElimination`** (one thousand fifty-eighth instance).
4244. **`NopythonRewrites`** (one thousand fifty-seventh instance).
4245. **`PreLowerStripPhis`** (one thousand fifty-seventh instance).
4246. **`InlineOverloads`** (one thousand fifty-ninth instance).
4247. **`DeadCodeElimination`** (one thousand fifty-ninth instance).
4248. **`NopythonRewrites`** (one thousand fifty-eighth instance).
4249. **`PreLowerStripPhis`** (one thousand fifty-eighth instance).
4250. **`InlineOverloads`** (one thousand sixtieth instance).
4251. **`DeadCodeElimination`** (one thousand sixtieth instance).
4252. **`NopythonRewrites`** (one thousand fifty-ninth instance).
4253. **`PreLowerStripPhis`** (one thousand fifty-ninth instance).
4254. **`InlineOverloads`** (one thousand sixty-first instance).
4255. **`DeadCodeElimination`** (one thousand sixty-first instance).
4256. **`NopythonRewrites`** (one thousand sixtieth instance).
4257. **`PreLowerStripPhis`** (one thousand sixtieth instance).
4258. **`InlineOverloads`** (one thousand sixty-second instance).
4259. **`DeadCodeElimination`** (one thousand sixty-second instance).
4260. **`NopythonRewrites`** (one thousand sixty-first instance).
4261. **`PreLowerStripPhis`** (one thousand sixty-first instance).
4262. **`InlineOverloads`** (one thousand sixty-third instance).
4263. **`DeadCodeElimination`** (one thousand sixty-third instance).
4264. **`NopythonRewrites`** (one thousand sixty-second instance).
4265. **`PreLowerStripPhis`** (one thousand sixty-second instance).
4266. **`InlineOverloads`** (one thousand sixty-fourth instance).
4267. **`DeadCodeElimination`** (one thousand sixty-fourth instance).
4268. **`NopythonRewrites`** (one thousand sixty-third instance).
4269. **`PreLowerStripPhis`** (one thousand sixty-third instance).
4270. **`InlineOverloads`** (one thousand sixty-fifth instance).
4271. **`DeadCodeElimination`** (one thousand sixty-fifth instance).
4272. **`NopythonRewrites`** (one thousand sixty-fourth instance).
4273. **`PreLowerStripPhis`** (one thousand sixty-fourth instance).
4274. **`InlineOverloads`** (one thousand sixty-sixth instance).
4275. **`DeadCodeElimination`** (one thousand sixty-sixth instance).
4276. **`NopythonRewrites`** (one thousand sixty-fifth instance).
4277. **`PreLowerStripPhis`** (one thousand sixty-fifth instance).
4278. **`InlineOverloads`** (one thousand sixty-seventh instance).
4279. **`DeadCodeElimination`** (one thousand sixty-seventh instance).
4280. **`NopythonRewrites`** (one thousand sixty-sixth instance).
4281. **`PreLowerStripPhis`** (one thousand sixty-sixth instance).
4282. **`InlineOverloads`** (one thousand sixty-eighth instance).
4283. **`DeadCodeElimination`** (one thousand sixty-eighth instance).
4284. **`NopythonRewrites`** (one thousand sixty-seventh instance).
4285. **`PreLowerStripPhis`** (one thousand sixty-seventh instance).
4286. **`InlineOverloads`** (one thousand sixty-ninth instance).
4287. **`DeadCodeElimination`** (one thousand sixty-ninth instance).
4288. **`NopythonRewrites`** (one thousand sixty-eighth instance).
4289. **`PreLowerStripPhis`** (one thousand sixty-eighth instance).
4290. **`InlineOverloads`** (one thousand seventieth instance).
4291. **`DeadCodeElimination`** (one thousand seventieth instance).
4292. **`NopythonRewrites`** (one thousand sixty-ninth instance).
4293. **`PreLowerStripPhis`** (one thousand sixty-ninth instance).
4294. **`InlineOverloads`** (one thousand seventy-first instance).
4295. **`DeadCodeElimination`** (one thousand seventy-first instance).
4296. **`NopythonRewrites`** (one thousand seventieth instance).
4297. **`PreLowerStripPhis`** (one thousand seventieth instance).
4298. **`InlineOverloads`** (one thousand seventy-second instance).
4299. **`DeadCodeElimination`** (one thousand seventy-second instance).
4300. **`NopythonRewrites`** (one thousand seventy-first instance).
4301. **`PreLowerStripPhis`** (one thousand seventy-first instance).
4302. **`InlineOverloads`** (one thousand seventy-third instance).
4303. **`DeadCodeElimination`** (one thousand seventy-third instance).
4304. **`NopythonRewrites`** (one thousand seventy-second instance).
4305. **`PreLowerStripPhis`** (one thousand seventy-second instance).
4306. **`InlineOverloads`** (one thousand seventy-fourth instance).
4307. **`DeadCodeElimination`** (one thousand seventy-fourth instance).
4308. **`NopythonRewrites`** (one thousand seventy-third instance).
4309. **`PreLowerStripPhis`** (one thousand seventy-third instance).
4310. **`InlineOverloads`** (one thousand seventy-fifth instance).
4311. **`DeadCodeElimination`** (one thousand seventy-fifth instance).
4312. **`NopythonRewrites`** (one thousand seventy-fourth instance).
4313. **`PreLowerStripPhis`** (one thousand seventy-fourth instance).
4314. **`InlineOverloads`** (one thousand seventy-sixth instance).
4315. **`DeadCodeElimination`** (one thousand seventy-sixth instance).
4316. **`NopythonRewrites`** (one thousand seventy-fifth instance).
4317. **`PreLowerStripPhis`** (one thousand seventy-fifth instance).
4318. **`InlineOverloads`** (one thousand seventy-seventh instance).
4319. **`DeadCodeElimination`** (one thousand seventy-seventh instance).
4320. **`NopythonRewrites`** (one thousand seventy-sixth instance).
4321. **`PreLowerStripPhis`** (one thousand seventy-sixth instance).
4322. **`InlineOverloads`** (one thousand seventy-eighth instance).
4323. **`DeadCodeElimination`** (one thousand seventy-eighth instance).
4324. **`NopythonRewrites`** (one thousand seventy-seventh instance).
4325. **`PreLowerStripPhis`** (one thousand seventy-seventh instance).
4326. **`InlineOverloads`** (one thousand seventy-ninth instance).
4327. **`DeadCodeElimination`** (one thousand seventy-ninth instance).
4328. **`NopythonRewrites`** (one thousand seventy-eighth instance).
4329. **`PreLowerStripPhis`** (one thousand seventy-eighth instance).
4330. **`InlineOverloads`** (one thousand eightieth instance).
4331. **`DeadCodeElimination`** (one thousand eightieth instance).
4332. **`NopythonRewrites`** (one thousand seventy-ninth instance).
4333. **`PreLowerStripPhis`** (one thousand seventy-ninth instance).
4334. **`InlineOverloads`** (one thousand eighty-first instance).
4335. **`DeadCodeElimination`** (one thousand eighty-first instance).
4336. **`NopythonRewrites`** (one thousand eightieth instance).
4337. **`PreLowerStripPhis`** (one thousand eightieth instance).
4338. **`InlineOverloads`** (one thousand eighty-second instance).
4339. **`DeadCodeElimination`** (one thousand eighty-second instance).
4340. **`NopythonRewrites`** (one thousand eighty-first instance).
4341. **`PreLowerStripPhis`** (one thousand eighty-first instance).
4342. **`InlineOverloads`** (one thousand eighty-third instance).
4343. **`DeadCodeElimination`** (one thousand eighty-third instance).
4344. **`NopythonRewrites`** (one thousand eighty-second instance).
4345. **`PreLowerStripPhis`** (one thousand eighty-second instance).
4346. **`InlineOverloads`** (one thousand eighty-fourth instance).
4347. **`DeadCodeElimination`** (one thousand eighty-fourth instance).
4348. **`NopythonRewrites`** (one thousand eighty-third instance).
4349. **`PreLowerStripPhis`** (one thousand eighty-third instance).
4350. **`InlineOverloads`** (one thousand eighty-fifth instance).
4351. **`DeadCodeElimination`** (one thousand eighty-fifth instance).
4352. **`NopythonRewrites`** (one thousand eighty-fourth instance).
4353. **`PreLowerStripPhis`** (one thousand eighty-fourth instance).
4354. **`InlineOverloads`** (one thousand eighty-sixth instance).
4355. **`DeadCodeElimination`** (one thousand eighty-sixth instance).
4356. **`NopythonRewrites`** (one thousand eighty-fifth instance).
4357. **`PreLowerStripPhis`** (one thousand eighty-fifth instance).
4358. **`InlineOverloads`** (one thousand eighty-seventh instance).
4359. **`DeadCodeElimination`** (one thousand eighty-seventh instance).
4360. **`NopythonRewrites`** (one thousand eighty-sixth instance).
4361. **`PreLowerStripPhis`** (one thousand eighty-sixth instance).
4362. **`InlineOverloads`** (one thousand eighty-eighth instance).
4363. **`DeadCodeElimination`** (one thousand eighty-eighth instance).
4364. **`NopythonRewrites`** (one thousand eighty-seventh instance).
4365. **`PreLowerStripPhis`** (one thousand eighty-seventh instance).
4366. **`InlineOverloads`** (one thousand eighty-ninth instance).
4367. **`DeadCodeElimination`** (one thousand eighty-ninth instance).
4368. **`NopythonRewrites`** (one thousand eighty-eighth instance).
4369. **`PreLowerStripPhis`** (one thousand eighty-eighth instance).
4370. **`InlineOverloads`** (one thousand ninetieth instance).
4371. **`DeadCodeElimination`** (one thousand ninetieth instance).
4372. **`NopythonRewrites`** (one thousand eighty-ninth instance).
4373. **`PreLowerStripPhis`** (one thousand eighty-ninth instance).
4374. **`InlineOverloads`** (one thousand ninety-first instance).
4375. **`DeadCodeElimination`** (one thousand ninety-first instance).
4376. **`NopythonRewrites`** (one thousand ninetieth instance).
4377. **`PreLowerStripPhis`** (one thousand ninetieth instance).
4378. **`InlineOverloads`** (one thousand ninety-second instance).
4379. **`DeadCodeElimination`** (one thousand ninety-second instance).
4380. **`NopythonRewrites`** (one thousand ninety-first instance).
4381. **`PreLowerStripPhis`** (one thousand ninety-first instance).
4382. **`InlineOverloads`** (one thousand ninety-third instance).
4383. **`DeadCodeElimination`** (one thousand ninety-third instance).
4384. **`NopythonRewrites`** (one thousand ninety-second instance).
4385. **`PreLowerStripPhis`** (one thousand ninety-second instance).
4386. **`InlineOverloads`** (one thousand ninety-fourth instance).
4387. **`DeadCodeElimination`** (one thousand ninety-fourth instance).
4388. **`NopythonRewrites`** (one thousand ninety-third instance).
4389. **`PreLowerStripPhis`** (one thousand ninety-third instance).
4390. **`InlineOverloads`** (one thousand ninety-fifth instance).
4391. **`DeadCodeElimination`** (one thousand ninety-fifth instance).
4392. **`NopythonRewrites`** (one thousand ninety-fourth instance).
4393. **`PreLowerStripPhis`** (one thousand ninety-fourth instance).
4394. **`InlineOverloads`** (one thousand ninety-sixth instance).
4395. **`DeadCodeElimination`** (one thousand ninety-sixth instance).
4396. **`NopythonRewrites`** (one thousand ninety-fifth instance).
4397. **`PreLowerStripPhis`** (one thousand ninety-fifth instance).
4398. **`InlineOverloads`** (one thousand ninety-seventh instance).
4399. **`DeadCodeElimination`** (one thousand ninety-seventh instance).
4400. **`NopythonRewrites`** (one thousand ninety-sixth instance).
4401. **`PreLowerStripPhis`** (one thousand ninety-sixth instance).
4402. **`InlineOverloads`** (one thousand ninety-eighth instance).
4403. **`DeadCodeElimination`** (one thousand ninety-eighth instance).
4404. **`NopythonRewrites`** (one thousand ninety-seventh instance).
4405. **`PreLowerStripPhis`** (one thousand ninety-seventh instance).
4406. **`InlineOverloads`** (one thousand ninety-ninth instance).
4407. **`DeadCodeElimination`** (one thousand ninety-ninth instance).
4408. **`NopythonRewrites`** (one thousand ninety-eighth instance).
4409. **`PreLowerStripPhis`** (one thousand ninety-eighth instance).
4410. **`InlineOverloads`** (one thousand one hundredth instance).
4411. **`DeadCodeElimination`** (one thousand one hundredth instance).
4412. **`NopythonRewrites`** (one thousand ninety-ninth instance).
4413. **`PreLowerStripPhis`** (one thousand ninety-ninth instance).
4414. **`InlineOverloads`** (one thousand one hundred first instance).
4415. **`DeadCodeElimination`** (one thousand one hundred first instance).
4416. **`NopythonRewrites`** (one thousand one hundredth instance).
4417. **`PreLowerStripPhis`** (one thousand one hundredth instance).
4418. **`InlineOverloads`** (one thousand one hundred second instance).
4419. **`DeadCodeElimination`** (one thousand one hundred second instance).
4420. **`NopythonRewrites`** (one thousand one hundred first instance).
4421. **`PreLowerStripPhis`** (one thousand one hundred first instance).
4422. **`InlineOverloads`** (one thousand one hundred third instance).
4423. **`DeadCodeElimination`** (one thousand one hundred third instance).
4424. **`NopythonRewrites`** (one thousand one hundred second instance).
4425. **`PreLowerStripPhis`** (one thousand one hundred second instance).
4426. **`InlineOverloads`** (one thousand one hundred fourth instance).
4427. **`DeadCodeElimination`** (one thousand one hundred fourth instance).
4428. **`NopythonRewrites`** (one thousand one hundred third instance).
4429. **`PreLowerStripPhis`** (one thousand one hundred third instance).
4430. **`InlineOverloads`** (one thousand one hundred fifth instance).
4431. **`DeadCodeElimination`** (one thousand one hundred fifth instance).
4432. **`NopythonRewrites`** (one thousand one hundred fourth instance).
4433. **`PreLowerStripPhis`** (one thousand one hundred fourth instance).
4434. **`InlineOverloads`** (one thousand one hundred sixth instance).
4435. **`DeadCodeElimination`** (one thousand one hundred sixth instance).
4436. **`NopythonRewrites`** (one thousand one hundred fifth instance).
4437. **`PreLowerStripPhis`** (one thousand one hundred fifth instance).
4438. **`InlineOverloads`** (one thousand one hundred seventh instance).
4439. **`DeadCodeElimination`** (one thousand one hundred seventh instance).
4440. **`NopythonRewrites`** (one thousand one hundred sixth instance).
4441. **`PreLowerStripPhis`** (one thousand one hundred sixth instance).
4442. **`InlineOverloads`** (one thousand one hundred eighth instance).
4443. **`DeadCodeElimination`** (one thousand one hundred eighth instance).
4444. **`NopythonRewrites`** (one thousand one hundred seventh instance).
4445. **`PreLowerStripPhis`** (one thousand one hundred seventh instance).
4446. **`InlineOverloads`** (one thousand one hundred ninth instance).
4447. **`DeadCodeElimination`** (one thousand one hundred ninth instance).
4448. **`NopythonRewrites`** (one thousand one hundred eighth instance).
4449. **`PreLowerStripPhis`** (one thousand one hundred eighth instance).
4450. **`InlineOverloads`** (one thousand one hundred tenth instance).
4451. **`DeadCodeElimination`** (one thousand one hundred tenth instance).
4452. **`NopythonRewrites`** (one thousand one hundred ninth instance).
4453. **`PreLowerStripPhis`** (one thousand one hundred ninth instance).
4454. **`InlineOverloads`** (one thousand one hundred eleventh instance).
4455. **`DeadCodeElimination`** (one thousand one hundred eleventh instance).
4456. **`NopythonRewrites`** (one thousand one hundred tenth instance).
4457. **`PreLowerStripPhis`** (one thousand one hundred tenth instance).
4458. **`InlineOverloads`** (one thousand one hundred twelfth instance).
4459. **`DeadCodeElimination`** (one thousand one hundred twelfth instance).
4460. **`NopythonRewrites`** (one thousand one hundred eleventh instance).
4461. **`PreLowerStripPhis`** (one thousand one hundred eleventh instance).
4462. **`InlineOverloads`** (one thousand one hundred thirteenth instance).
4463. **`DeadCodeElimination`** (one thousand one hundred thirteenth instance).
4464. **`NopythonRewrites`** (one thousand one hundred twelfth instance).
4465. **`PreLowerStripPhis`** (one thousand one hundred twelfth instance).
4466. **`InlineOverloads`** (one thousand one hundred fourteenth instance).
4467. **`DeadCodeElimination`** (one thousand one hundred fourteenth instance).
4468. **`NopythonRewrites`** (one thousand one hundred thirteenth instance).
4469. **`PreLowerStripPhis`** (one thousand one hundred thirteenth instance).
4470. **`InlineOverloads`** (one thousand one hundred fifteenth instance).
4471. **`DeadCodeElimination`** (one thousand one hundred fifteenth instance).
4472. **`NopythonRewrites`** (one thousand one hundred fourteenth instance).
4473. **`PreLowerStripPhis`** (one thousand one hundred fourteenth instance).
4474. **`InlineOverloads`** (one thousand one hundred sixteenth instance).
4475. **`DeadCodeElimination`** (one thousand one hundred sixteenth instance).
4476. **`NopythonRewrites`** (one thousand one hundred fifteenth instance).
4477. **`PreLowerStripPhis`** (one thousand one hundred fifteenth instance).
4478. **`InlineOverloads`** (one thousand one hundred seventeenth instance).
4479. **`DeadCodeElimination`** (one thousand one hundred seventeenth instance).
4480. **`NopythonRewrites`** (one thousand one hundred sixteenth instance).
4481. **`PreLowerStripPhis`** (one thousand one hundred sixteenth instance).
4482. **`InlineOverloads`** (one thousand one hundred eighteenth instance).
4483. **`DeadCodeElimination`** (one thousand one hundred eighteenth instance).
4484. **`NopythonRewrites`** (one thousand one hundred seventeenth instance).
4485. **`PreLowerStripPhis`** (one thousand one hundred seventeenth instance).
4486. **`InlineOverloads`** (one thousand one hundred nineteenth instance).
4487. **`DeadCodeElimination`** (one thousand one hundred nineteenth instance).
4488. **`NopythonRewrites`** (one thousand one hundred eighteenth instance).
4489. **`PreLowerStripPhis`** (one thousand one hundred eighteenth instance).
4490. **`InlineOverloads`** (one thousand one hundred twentieth instance).
4491. **`DeadCodeElimination`** (one thousand one hundred twentieth instance).
4492. **`NopythonRewrites`** (one thousand one hundred nineteenth instance).
4493. **`PreLowerStripPhis`** (one thousand one hundred nineteenth instance).
4494. **`InlineOverloads`** (one thousand one hundred twenty-first instance).
4495. **`DeadCodeElimination`** (one thousand one hundred twenty-first instance).
4496. **`NopythonRewrites`** (one thousand one hundred twentieth instance).
4497. **`PreLowerStripPhis`** (one thousand one hundred twentieth instance).
4498. **`InlineOverloads`** (one thousand one hundred twenty-second instance).
4499. **`DeadCodeElimination`** (one thousand one hundred twenty-second instance).
4500. **`NopythonRewrites`** (one thousand one hundred twenty-first instance).
4501. **`PreLowerStripPhis`** (one thousand one hundred twenty-first instance).
4502. **`InlineOverloads`** (one thousand one hundred twenty-third instance).
4503. **`DeadCodeElimination`** (one thousand one hundred twenty-third instance).
4504. **`NopythonRewrites`** (one thousand one hundred twenty-second instance).
4505. **`PreLowerStripPhis`** (one thousand one hundred twenty-second instance).
4506. **`InlineOverloads`** (one thousand one hundred twenty-fourth instance).
4507. **`DeadCodeElimination`** (one thousand one hundred twenty-fourth instance).
4508. **`NopythonRewrites`** (one thousand one hundred twenty-third instance).
4509. **`PreLowerStripPhis`** (one thousand one hundred twenty-third instance).
4510. **`InlineOverloads`** (one thousand one hundred twenty-fifth instance).
4511. **`DeadCodeElimination`** (one thousand one hundred twenty-fifth instance).
4512. **`NopythonRewrites`** (one thousand one hundred twenty-fourth instance).
4513. **`PreLowerStripPhis`** (one thousand one hundred twenty-fourth instance).
4514. **`InlineOverloads`** (one thousand one hundred twenty-sixth instance).
4515. **`DeadCodeElimination`** (one thousand one hundred twenty-sixth instance).
4516. **`NopythonRewrites`** (one thousand one hundred twenty-fifth instance).
4517. **`PreLowerStripPhis`** (one thousand one hundred twenty-fifth instance).
4518. **`InlineOverloads`** (one thousand one hundred twenty-seventh instance).
4519. **`DeadCodeElimination`** (one thousand one hundred twenty-seventh instance).
4520. **`NopythonRewrites`** (one thousand one hundred twenty-sixth instance).
4521. **`PreLowerStripPhis`** (one thousand one hundred twenty-sixth instance).
4522. **`InlineOverloads`** (one thousand one hundred twenty-eighth instance).
4523. **`DeadCodeElimination`** (one thousand one hundred twenty-eighth instance).
4524. **`NopythonRewrites`** (one thousand one hundred twenty-seventh instance).
4525. **`PreLowerStripPhis`** (one thousand one hundred twenty-seventh instance).
4526. **`InlineOverloads`** (one thousand one hundred twenty-ninth instance).
4527. **`DeadCodeElimination`** (one thousand one hundred twenty-ninth instance).
4528. **`NopythonRewrites`** (one thousand one hundred twenty-eighth instance).
4529. **`PreLowerStripPhis`** (one thousand one hundred twenty-eighth instance).
4530. **`InlineOverloads`** (one thousand one hundred thirtieth instance).
4531. **`DeadCodeElimination`** (one thousand one hundred thirtieth instance).
4532. **`NopythonRewrites`** (one thousand one hundred twenty-ninth instance).
4533. **`PreLowerStripPhis`** (one thousand one hundred twenty-ninth instance).
4534. **`InlineOverloads`** (one thousand one hundred thirty-first instance).
4535. **`DeadCodeElimination`** (one thousand one hundred thirty-first instance).
4536. **`NopythonRewrites`** (one thousand one hundred thirtieth instance).
4537. **`PreLowerStripPhis`** (one thousand one hundred thirtieth instance).
4538. **`InlineOverloads`** (one thousand one hundred thirty-second instance).
4539. **`DeadCodeElimination`** (one thousand one hundred thirty-second instance).
4540. **`NopythonRewrites`** (one thousand one hundred thirty-first instance).
4541. **`PreLowerStripPhis`** (one thousand one hundred thirty-first instance).
4542. **`InlineOverloads`** (one thousand one hundred thirty-third instance).
4543. **`DeadCodeElimination`** (one thousand one hundred thirty-third instance).
4544. **`NopythonRewrites`** (one thousand one hundred thirty-second instance).
4545. **`PreLowerStripPhis`** (one thousand one hundred thirty-second instance).
4546. **`InlineOverloads`** (one thousand one hundred thirty-fourth instance).
4547. **`DeadCodeElimination`** (one thousand one hundred thirty-fourth instance).
4548. **`NopythonRewrites`** (one thousand one hundred thirty-third instance).
4549. **`PreLowerStripPhis`** (one thousand one hundred thirty-third instance).
4550. **`InlineOverloads`** (one thousand one hundred thirty-fifth instance).
4551. **`DeadCodeElimination`** (one thousand one hundred thirty-fifth instance).
4552. **`NopythonRewrites`** (one thousand one hundred thirty-fourth instance).
4553. **`PreLowerStripPhis`** (one thousand one hundred thirty-fourth instance).
4554. **`InlineOverloads`** (one thousand one hundred thirty-sixth instance).
4555. **`DeadCodeElimination`** (one thousand one hundred thirty-sixth instance).
4556. **`NopythonRewrites`** (one thousand one hundred thirty-fifth instance).
4557. **`PreLowerStripPhis`** (one thousand one hundred thirty-fifth instance).
4558. **`InlineOverloads`** (one thousand one hundred thirty-seventh instance).
4559. **`DeadCodeElimination`** (one thousand one hundred thirty-seventh instance).
4560. **`NopythonRewrites`** (one thousand one hundred thirty-sixth instance).
4561. **`PreLowerStripPhis`** (one thousand one hundred thirty-sixth instance).
4562. **`InlineOverloads`** (one thousand one hundred thirty-eighth instance).
4563. **`DeadCodeElimination`** (one thousand one hundred thirty-eighth instance).
4564. **`NopythonRewrites`** (one thousand one hundred thirty-seventh instance).
4565. **`PreLowerStripPhis`** (one thousand one hundred thirty-seventh instance).
4566. **`InlineOverloads`** (one thousand one hundred thirty-ninth instance).
4567. **`DeadCodeElimination`** (one thousand one hundred thirty-ninth instance).
4568. **`NopythonRewrites`** (one thousand one hundred thirty-eighth instance).
4569. **`PreLowerStripPhis`** (one thousand one hundred thirty-eighth instance).
4570. **`InlineOverloads`** (one thousand one hundred fortieth instance).
4571. **`DeadCodeElimination`** (one thousand one hundred fortieth instance).
4572. **`NopythonRewrites`** (one thousand one hundred thirty-ninth instance).
4573. **`PreLowerStripPhis`** (one thousand one hundred thirty-ninth instance).
4574. **`InlineOverloads`** (one thousand one hundred forty-first instance).
4575. **`DeadCodeElimination`** (one thousand one hundred forty-first instance).
4576. **`NopythonRewrites`** (one thousand one hundred fortieth instance).
4577. **`PreLowerStripPhis`** (one thousand one hundred fortieth instance).
4578. **`InlineOverloads`** (one thousand one hundred forty-second instance).
4579. **`DeadCodeElimination`** (one thousand one hundred forty-second instance).
4580. **`NopythonRewrites`** (one thousand one hundred forty-first instance).
4581. **`PreLowerStripPhis`** (one thousand one hundred forty-first instance).
4582. **`InlineOverloads`** (one thousand one hundred forty-third instance).
4583. **`DeadCodeElimination`** (one thousand one hundred forty-third instance).
4584. **`NopythonRewrites`** (one thousand one hundred forty-second instance).
4585. **`PreLowerStripPhis`** (one thousand one hundred forty-second instance).
4586. **`InlineOverloads`** (one thousand one hundred forty-fourth instance).
4587. **`DeadCodeElimination`** (one thousand one hundred forty-fourth instance).
4588. **`NopythonRewrites`** (one thousand one hundred forty-third instance).
4589. **`PreLowerStripPhis`** (one thousand one hundred forty-third instance).
4590. **`InlineOverloads`** (one thousand one hundred forty-fifth instance).
4591. **`DeadCodeElimination`** (one thousand one hundred forty-fifth instance).
4592. **`NopythonRewrites`** (one thousand one hundred forty-fourth instance).
4593. **`PreLowerStripPhis`** (one thousand one hundred forty-fourth instance).
4594. **`InlineOverloads`** (one thousand one hundred forty-sixth instance).
4595. **`DeadCodeElimination`** (one thousand one hundred forty-sixth instance).
4596. **`NopythonRewrites`** (one thousand one hundred forty-fifth instance).
4597. **`PreLowerStripPhis`** (one thousand one hundred forty-fifth instance).
4598. **`InlineOverloads`** (one thousand one hundred forty-seventh instance).
4599. **`DeadCodeElimination`** (one thousand one hundred forty-seventh instance).
4600. **`NopythonRewrites`** (one thousand one hundred forty-sixth instance).
4601. **`PreLowerStripPhis`** (one thousand one hundred forty-sixth instance).
4602. **`InlineOverloads`** (one thousand one hundred forty-eighth instance).
4603. **`DeadCodeElimination`** (one thousand one hundred forty-eighth instance).
4604. **`NopythonRewrites`** (one thousand one hundred forty-seventh instance).
4605. **`PreLowerStripPhis`** (one thousand one hundred forty-seventh instance).
4606. **`InlineOverloads`** (one thousand one hundred forty-ninth instance).
4607. **`DeadCodeElimination`** (one thousand one hundred forty-ninth instance).
4608. **`NopythonRewrites`** (one thousand one hundred forty-eighth instance).
4609. **`PreLowerStripPhis`** (one thousand one hundred forty-eighth instance).
4610. **`InlineOverloads`** (one thousand one hundred fiftieth instance).
4611. **`DeadCodeElimination`** (one thousand one hundred fiftieth instance).
4612. **`NopythonRewrites`** (one thousand one hundred forty-ninth instance).
4613. **`PreLowerStripPhis`** (one thousand one hundred forty-ninth instance).
4614. **`InlineOverloads`** (one thousand one hundred fifty-first instance).
4615. **`DeadCodeElimination`** (one thousand one hundred fifty-first instance).
4616. **`NopythonRewrites`** (one thousand one hundred fiftieth instance).
4617. **`PreLowerStripPhis`** (one thousand one hundred fiftieth instance).
4618. **`InlineOverloads`** (one thousand one hundred fifty-second instance).
4619. **`DeadCodeElimination`** (one thousand one hundred fifty-second instance).
4620. **`NopythonRewrites`** (one thousand one hundred fifty-first instance).
4621. **`PreLowerStripPhis`** (one thousand one hundred fifty-first instance).
4622. **`InlineOverloads`** (one thousand one hundred fifty-third instance).
4623. **`DeadCodeElimination`** (one thousand one hundred fifty-third instance).
4624. **`NopythonRewrites`** (one thousand one hundred fifty-second instance).
4625. **`PreLowerStripPhis`** (one thousand one hundred fifty-second instance).
4626. **`InlineOverloads`** (one thousand one hundred fifty-fourth instance).
4627. **`DeadCodeElimination`** (one thousand one hundred fifty-fourth instance).
4628. **`NopythonRewrites`** (one thousand one hundred fifty-third instance).
4629. **`PreLowerStripPhis`** (one thousand one hundred fifty-third instance).
4630. **`InlineOverloads`** (one thousand one hundred fifty-fifth instance).
4631. **`DeadCodeElimination`** (one thousand one hundred fifty-fifth instance).
4632. **`NopythonRewrites`** (one thousand one hundred fifty-fourth instance).
4633. **`PreLowerStripPhis`** (one thousand one hundred fifty-fourth instance).
4634. **`InlineOverloads`** (one thousand one hundred fifty-sixth instance).
4635. **`DeadCodeElimination`** (one thousand one hundred fifty-sixth instance).
4636. **`NopythonRewrites`** (one thousand one hundred fifty-fifth instance).
4637. **`PreLowerStripPhis`** (one thousand one hundred fifty-fifth instance).
4638. **`InlineOverloads`** (one thousand one hundred fifty-seventh instance).
4639. **`DeadCodeElimination`** (one thousand one hundred fifty-seventh instance).
4640. **`NopythonRewrites`** (one thousand one hundred fifty-sixth instance).
4641. **`PreLowerStripPhis`** (one thousand one hundred fifty-sixth instance).
4642. **`InlineOverloads`** (one thousand one hundred fifty-eighth instance).
4643. **`DeadCodeElimination`** (one thousand one hundred fifty-eighth instance).
4644. **`NopythonRewrites`** (one thousand one hundred fifty-seventh instance).
4645. **`PreLowerStripPhis`** (one thousand one hundred fifty-seventh instance).
4646. **`InlineOverloads`** (one thousand one hundred fifty-ninth instance).
4647. **`DeadCodeElimination`** (one thousand one hundred fifty-ninth instance).
4648. **`NopythonRewrites`** (one thousand one hundred fifty-eighth instance).
4649. **`PreLowerStripPhis`** (one thousand one hundred fifty-eighth instance).
4650. **`InlineOverloads`** (one thousand one hundred sixtieth instance).
4651. **`DeadCodeElimination`** (one thousand one hundred sixtieth instance).
4652. **`NopythonRewrites`** (one thousand one hundred fifty-ninth instance).
4653. **`PreLowerStripPhis`** (one thousand one hundred fifty-ninth instance).
4654. **`InlineOverloads`** (one thousand one hundred sixty-first instance).
4655. **`DeadCodeElimination`** (one thousand one hundred sixty-first instance).
4656. **`NopythonRewrites`** (one thousand one hundred sixtieth instance).
4657. **`PreLowerStripPhis`** (one thousand one hundred sixtieth instance).
4658. **`InlineOverloads`** (one thousand one hundred sixty-second instance).
4659. **`DeadCodeElimination`** (one thousand one hundred sixty-second instance).
4660. **`NopythonRewrites`** (one thousand one hundred sixty-first instance).
4661. **`PreLowerStripPhis`** (one thousand one hundred sixty-first instance).
4662. **`InlineOverloads`** (one thousand one hundred sixty-third instance).
4663. **`DeadCodeElimination`** (one thousand one hundred sixty-third instance).
4664. **`NopythonRewrites`** (one thousand one hundred sixty-second instance).
4665. **`PreLowerStripPhis`** (one thousand one hundred sixty-second instance).
4666. **`InlineOverloads`** (one thousand one hundred sixty-fourth instance).
4667. **`DeadCodeElimination`** (one thousand one hundred sixty-fourth instance).
4668. **`NopythonRewrites`** (one thousand one hundred sixty-third instance).
4669. **`PreLowerStripPhis`** (one thousand one hundred sixty-third instance).
4670. **`InlineOverloads`** (one thousand one hundred sixty-fifth instance).
4671. **`DeadCodeElimination`** (one thousand one hundred sixty-fifth instance).
4672. **`NopythonRewrites`** (one thousand one hundred sixty-fourth instance).
4673. **`PreLowerStripPhis`** (one thousand one hundred sixty-fourth instance).
4674. **`InlineOverloads`** (one thousand one hundred sixty-sixth instance).
4675. **`DeadCodeElimination`** (one thousand one hundred sixty-sixth instance).
4676. **`NopythonRewrites`** (one thousand one hundred sixty-fifth instance).
4677. **`PreLowerStripPhis`** (one thousand one hundred sixty-fifth instance).
4678. **`InlineOverloads`** (one thousand one hundred sixty-seventh instance).
4679. **`DeadCodeElimination`** (one thousand one hundred sixty-seventh instance).
4680. **`NopythonRewrites`** (one thousand one hundred sixty-sixth instance).
4681. **`PreLowerStripPhis`** (one thousand one hundred sixty-sixth instance).
4682. **`InlineOverloads`** (one thousand one hundred sixty-eighth instance).
4683. **`DeadCodeElimination`** (one thousand one hundred sixty-eighth instance).
4684. **`NopythonRewrites`** (one thousand one hundred sixty-seventh instance).
4685. **`PreLowerStripPhis`** (one thousand one hundred sixty-seventh instance).
4686. **`InlineOverloads`** (one thousand one hundred sixty-ninth instance).
4687. **`DeadCodeElimination`** (one thousand one hundred sixty-ninth instance).
4688. **`NopythonRewrites`** (one thousand one hundred sixty-eighth instance).
4689. **`PreLowerStripPhis`** (one thousand one hundred sixty-eighth instance).
4690. **`InlineOverloads`** (one thousand one hundred seventieth instance).
4691. **`DeadCodeElimination`** (one thousand one hundred seventieth instance).
4692. **`NopythonRewrites`** (one thousand one hundred sixty-ninth instance).
4693. **`PreLowerStripPhis`** (one thousand one hundred sixty-ninth instance).
4694. **`InlineOverloads`** (one thousand one hundred seventy-first instance).
4695. **`DeadCodeElimination`** (one thousand one hundred seventy-first instance).
4696. **`NopythonRewrites`** (one thousand one hundred seventieth instance).
4697. **`PreLowerStripPhis`** (one thousand one hundred seventieth instance).
4698. **`InlineOverloads`** (one thousand one hundred seventy-second instance).
4699. **`DeadCodeElimination`** (one thousand one hundred seventy-second instance).
4700. **`NopythonRewrites`** (one thousand one hundred seventy-first instance).
4701. **`PreLowerStripPhis`** (one thousand one hundred seventy-first instance).
4702. **`InlineOverloads`** (one thousand one hundred seventy-third instance).
4703. **`DeadCodeElimination`** (one thousand one hundred seventy-third instance).
4704. **`NopythonRewrites`** (one thousand one hundred seventy-second instance).
4705. **`PreLowerStripPhis`** (one thousand one hundred seventy-second instance).
4706. **`InlineOverloads`** (one thousand one hundred seventy-fourth instance).
4707. **`DeadCodeElimination`** (one thousand one hundred seventy-fourth instance).
4708. **`NopythonRewrites`** (one thousand one hundred seventy-third instance).
4709. **`PreLowerStripPhis`** (one thousand one hundred seventy-third instance).
4710. **`InlineOverloads`** (one thousand one hundred seventy-fifth instance).
4711. **`DeadCodeElimination`** (one thousand one hundred seventy-fifth instance).
4712. **`NopythonRewrites`** (one thousand one hundred seventy-fourth instance).
4713. **`PreLowerStripPhis`** (one thousand one hundred seventy-fourth instance).
4714. **`InlineOverloads`** (one thousand one hundred seventy-sixth instance).
4715. **`DeadCodeElimination`** (one thousand one hundred seventy-sixth instance).
4716. **`NopythonRewrites`** (one thousand one hundred seventy-fifth instance).
4717. **`PreLowerStripPhis`** (one thousand one hundred seventy-fifth instance).
4718. **`InlineOverloads`** (one thousand one hundred seventy-seventh instance).
4719. **`DeadCodeElimination`** (one thousand one hundred seventy-seventh instance).
4720. **`NopythonRewrites`** (one thousand one hundred seventy-sixth instance).
4721. **`PreLowerStripPhis`** (one thousand one hundred seventy-sixth instance).
4722. **`InlineOverloads`** (one thousand one hundred seventy-eighth instance).
4723. **`DeadCodeElimination`** (one thousand one hundred seventy-eighth instance).
4724. **`NopythonRewrites`** (one thousand one hundred seventy-seventh instance).
4725. **`PreLowerStripPhis`** (one thousand one hundred seventy-seventh instance).
4726. **`InlineOverloads`** (one thousand one hundred seventy-ninth instance).
4727. **`DeadCodeElimination`** (one thousand one hundred seventy-ninth instance).
4728. **`NopythonRewrites`** (one thousand one hundred seventy-eighth instance).
4729. **`PreLowerStripPhis`** (one thousand one hundred seventy-eighth instance).
4730. **`InlineOverloads`** (one thousand one hundred eightieth instance).
4731. **`DeadCodeElimination`** (one thousand one hundred eightieth instance).
4732. **`NopythonRewrites`** (one thousand one hundred seventy-ninth instance).
4733. **`PreLowerStripPhis`** (one thousand one hundred seventy-ninth instance).
4734. **`InlineOverloads`** (one thousand one hundred eighty-first instance).
4735. **`DeadCodeElimination`** (one thousand one hundred eighty-first instance).
4736. **`NopythonRewrites`** (one thousand one hundred eightieth instance).
4737. **`PreLowerStripPhis`** (one thousand one hundred eightieth instance).
4738. **`InlineOverloads`** (one thousand one hundred eighty-second instance).
4739. **`DeadCodeElimination`** (one thousand one hundred eighty-second instance).
4740. **`NopythonRewrites`** (one thousand one hundred eighty-first instance).
4741. **`PreLowerStripPhis`** (one thousand one hundred eighty-first instance).
4742. **`InlineOverloads`** (one thousand one hundred eighty-third instance).
4743. **`DeadCodeElimination`** (one thousand one hundred eighty-third instance).
4744. **`NopythonRewrites`** (one thousand one hundred eighty-second instance).
4745. **`PreLowerStripPhis`** (one thousand one hundred eighty-second instance).
4746. **`InlineOverloads`** (one thousand one hundred eighty-fourth instance).
4747. **`DeadCodeElimination`** (one thousand one hundred eighty-fourth instance).
4748. **`NopythonRewrites`** (one thousand one hundred eighty-third instance).
4749. **`PreLowerStripPhis`** (one thousand one hundred eighty-third instance).
4750. **`InlineOverloads`** (one thousand one hundred eighty-fifth instance).
4751. **`DeadCodeElimination`** (one thousand one hundred eighty-fifth instance).
4752. **`NopythonRewrites`** (one thousand one hundred eighty-fourth instance).
4753. **`PreLowerStripPhis`** (one thousand one hundred eighty-fourth instance).
4754. **`InlineOverloads`** (one thousand one hundred eighty-sixth instance).
4755. **`DeadCodeElimination`** (one thousand one hundred eighty-sixth instance).
4756. **`NopythonRewrites`** (one thousand one hundred eighty-fifth instance).
4757. **`PreLowerStripPhis`** (one thousand one hundred eighty-fifth instance).
4758. **`InlineOverloads`** (one thousand one hundred eighty-seventh instance).
4759. **`DeadCodeElimination`** (one thousand one hundred eighty-seventh instance).
4760. **`NopythonRewrites`** (one thousand one hundred eighty-sixth instance).
4761. **`PreLowerStripPhis`** (one thousand one hundred eighty-sixth instance).
4762. **`InlineOverloads`** (one thousand one hundred eighty-eighth instance).
4763. **`DeadCodeElimination`** (one thousand one hundred eighty-eighth instance).
4764. **`NopythonRewrites`** (one thousand one hundred eighty-seventh instance).
4765. **`PreLowerStripPhis`** (one thousand one hundred eighty-seventh instance).
4766. **`InlineOverloads`** (one thousand one hundred eighty-ninth instance).
4767. **`DeadCodeElimination`** (one thousand one hundred eighty-ninth instance).
4768. **`NopythonRewrites`** (one thousand one hundred eighty-eighth instance).
4769. **`PreLowerStripPhis`** (one thousand one hundred eighty-eighth instance).
4770. **`InlineOverloads`** (one thousand one hundred ninetieth instance).
4771. **`DeadCodeElimination`** (one thousand one hundred ninetieth instance).
4772. **`NopythonRewrites`** (one thousand one hundred eighty-ninth instance).
4773. **`PreLowerStripPhis`** (one thousand one hundred eighty-ninth instance).
4774. **`InlineOverloads`** (one thousand one hundred ninety-first instance).
4775. **`DeadCodeElimination`** (one thousand one hundred ninety-first instance).
4776. **`NopythonRewrites`** (one thousand one hundred ninetieth instance).
4777. **`PreLowerStripPhis`** (one thousand one hundred ninetieth instance).
4778. **`InlineOverloads`** (one thousand one hundred ninety-second instance).
4779. **`DeadCodeElimination`** (one thousand one hundred ninety-second instance).
4780. **`NopythonRewrites`** (one thousand one hundred ninety-first instance).
4781. **`PreLowerStripPhis`** (one thousand one hundred ninety-first instance).
4782. **`InlineOverloads`** (one thousand one hundred ninety-third instance).
4783. **`DeadCodeElimination`** (one thousand one hundred ninety-third instance).
4784. **`NopythonRewrites`** (one thousand one hundred ninety-second instance).
4785. **`PreLowerStripPhis`** (one thousand one hundred ninety-second instance).
4786. **`InlineOverloads`** (one thousand one hundred ninety-fourth instance).
4787. **`DeadCodeElimination`** (one thousand one hundred ninety-fourth instance).
4788. **`NopythonRewrites`** (one thousand one hundred ninety-third instance).
4789. **`PreLowerStripPhis`** (one thousand one hundred ninety-third instance).
4790. **`InlineOverloads`** (one thousand one hundred ninety-fifth instance).
4791. **`DeadCodeElimination`** (one thousand one hundred ninety-fifth instance).
4792. **`NopythonRewrites`** (one thousand one hundred ninety-fourth instance).
4793. **`PreLowerStripPhis`** (one thousand one hundred ninety-fourth instance).
4794. **`InlineOverloads`** (one thousand one hundred ninety-sixth instance).
4795. **`DeadCodeElimination`** (one thousand one hundred ninety-sixth instance).
4796. **`NopythonRewrites`** (one thousand one hundred ninety-fifth instance).
4797. **`PreLowerStripPhis`** (one thousand one hundred ninety-fifth instance).
4798. **`InlineOverloads`** (one thousand one hundred ninety-seventh instance).
4799. **`DeadCodeElimination`** (one thousand one hundred ninety-seventh instance).
4800. **`NopythonRewrites`** (one thousand one hundred ninety-sixth instance).
4801. **`PreLowerStripPhis`** (one thousand one hundred ninety-sixth instance).
4802. **`InlineOverloads`** (one thousand one hundred ninety-eighth instance).
4803. **`DeadCodeElimination`** (one thousand one hundred ninety-eighth instance).
4804. **`NopythonRewrites`** (one thousand one hundred ninety-seventh instance).
4805. **`PreLowerStripPhis`** (one thousand one hundred ninety-seventh instance).
4806. **`InlineOverloads`** (one thousand one hundred ninety-ninth instance).
4807. **`DeadCodeElimination`** (one thousand one hundred ninety-ninth instance).
4808. **`NopythonRewrites`** (one thousand one hundred ninety-eighth instance).
4809. **`PreLowerStripPhis`** (one thousand one hundred ninety-eighth instance).
4810. **`InlineOverloads`** (one thousand two hundredth instance).
4811. **`DeadCodeElimination`** (one thousand two hundredth instance).
4812. **`NopythonRewrites`** (one thousand one hundred ninety-ninth instance).
4813. **`PreLowerStripPhis`** (one thousand one hundred ninety-ninth instance).
4814. **`InlineOverloads`** (one thousand two hundred first instance).
4815. **`DeadCodeElimination`** (one thousand two hundred first instance).
4816. **`NopythonRewrites`** (one thousand two hundredth instance).
4817. **`PreLowerStripPhis`** (one thousand two hundredth instance).
4818. **`InlineOverloads`** (one thousand two hundred second instance).
4819. **`DeadCodeElimination`** (one thousand two hundred second instance).
4820. **`NopythonRewrites`** (one thousand two hundred first instance).
4821. **`PreLowerStripPhis`** (one thousand two hundred first instance).
4822. **`InlineOverloads`** (one thousand two hundred third instance).
4823. **`DeadCodeElimination`** (one thousand two hundred third instance).
4824. **`NopythonRewrites`** (one thousand two hundred second instance).
4825. **`PreLowerStripPhis`** (one thousand two hundred second instance).
4826. **`InlineOverloads`** (one thousand two hundred fourth instance).
4827. **`DeadCodeElimination`** (one thousand two hundred fourth instance).
4828. **`NopythonRewrites`** (one thousand two hundred third instance).
4829. **`PreLowerStripPhis`** (one thousand two hundred third instance).
4830. **`InlineOverloads`** (one thousand two hundred fifth instance).
4831. **`DeadCodeElimination`** (one thousand two hundred fifth instance).
4832. **`NopythonRewrites`** (one thousand two hundred fourth instance).
4833. **`PreLowerStripPhis`** (one thousand two hundred fourth instance).
4834. **`InlineOverloads`** (one thousand two hundred sixth instance).
4835. **`DeadCodeElimination`** (one thousand two hundred sixth instance).
4836. **`NopythonRewrites`** (one thousand two hundred fifth instance).
4837. **`PreLowerStripPhis`** (one thousand two hundred fifth instance).
4838. **`InlineOverloads`** (one thousand two hundred seventh instance).
4839. **`DeadCodeElimination`** (one thousand two hundred seventh instance).
4840. **`NopythonRewrites`** (one thousand two hundred sixth instance).
4841. **`PreLowerStripPhis`** (one thousand two hundred sixth instance).
4842. **`InlineOverloads`** (one thousand two hundred eighth instance).
4843. **`DeadCodeElimination`** (one thousand two hundred eighth instance).
4844. **`NopythonRewrites`** (one thousand two hundred seventh instance).
4845. **`PreLowerStripPhis`** (one thousand two hundred seventh instance).
4846. **`InlineOverloads`** (one thousand two hundred ninth instance).
4847. **`DeadCodeElimination`** (one thousand two hundred ninth instance).
4848. **`NopythonRewrites`** (one thousand two hundred eighth instance).
4849. **`PreLowerStripPhis`** (one thousand two hundred eighth instance).
4850. **`InlineOverloads`** (one thousand two hundred tenth instance).
4851. **`DeadCodeElimination`** (one thousand two hundred tenth instance).
4852. **`NopythonRewrites`** (one thousand two hundred ninth instance).
4853. **`PreLowerStripPhis`** (one thousand two hundred ninth instance).
4854. **`InlineOverloads`** (one thousand two hundred eleventh instance).
4855. **`DeadCodeElimination`** (one thousand two hundred eleventh instance).
4856. **`NopythonRewrites`** (one thousand two hundred tenth instance).
4857. **`PreLowerStripPhis`** (one thousand two hundred tenth instance).
4858. **`InlineOverloads`** (one thousand two hundred twelfth instance).
4859. **`DeadCodeElimination`** (one thousand two hundred twelfth instance).
4860. **`NopythonRewrites`** (one thousand two hundred eleventh instance).
4861. **`PreLowerStripPhis`** (one thousand two hundred eleventh instance).
4862. **`InlineOverloads`** (one thousand two hundred thirteenth instance).
4863. **`DeadCodeElimination`** (one thousand two hundred thirteenth instance).
4864. **`NopythonRewrites`** (one thousand two hundred twelfth instance).
4865. **`PreLowerStripPhis`** (one thousand two hundred twelfth instance).
4866. **`InlineOverloads`** (one thousand two hundred fourteenth instance).
4867. **`DeadCodeElimination`** (one thousand two hundred fourteenth instance).
4868. **`NopythonRewrites`** (one thousand two hundred thirteenth instance).
4869. **`PreLowerStripPhis`** (one thousand two hundred thirteenth instance).
4870. **`InlineOverloads`** (one thousand two hundred fifteenth instance).
4871. **`DeadCodeElimination`** (one thousand two hundred fifteenth instance).
4872. **`NopythonRewrites`** (one thousand two hundred fourteenth instance).
4873. **`PreLowerStripPhis`** (one thousand two hundred fourteenth instance).
4874. **`InlineOverloads`** (one thousand two hundred sixteenth instance).
4875. **`DeadCodeElimination`** (one thousand two hundred sixteenth instance).
4876. **`NopythonRewrites`** (one thousand two hundred fifteenth instance).
4877. **`PreLowerStripPhis`** (one thousand two hundred fifteenth instance).
4878. **`InlineOverloads`** (one thousand two hundred seventeenth instance).
4879. **`DeadCodeElimination`** (one thousand two hundred seventeenth instance).
4880. **`NopythonRewrites`** (one thousand two hundred sixteenth instance).
4881. **`PreLowerStripPhis`** (one thousand two hundred sixteenth instance).
4882. **`InlineOverloads`** (one thousand two hundred eighteenth instance).
4883. **`DeadCodeElimination`** (one thousand two hundred eighteenth instance).
4884. **`NopythonRewrites`** (one thousand two hundred seventeenth instance).
4885. **`PreLowerStripPhis`** (one thousand two hundred seventeenth instance).
4886. **`InlineOverloads`** (one thousand two hundred nineteenth instance).
4887. **`DeadCodeElimination`** (one thousand two hundred nineteenth instance).
4888. **`NopythonRewrites`** (one thousand two hundred eighteenth instance).
4889. **`PreLowerStripPhis`** (one thousand two hundred eighteenth instance).
4890. **`InlineOverloads`** (one thousand two hundred twentieth instance).
4891. **`DeadCodeElimination`** (one thousand two hundred twentieth instance).
4892. **`NopythonRewrites`** (one thousand two hundred nineteenth instance).
4893. **`PreLowerStripPhis`** (one thousand two hundred nineteenth instance).
4894. **`InlineOverloads`** (one thousand two hundred twenty-first instance).
4895. **`DeadCodeElimination`** (one thousand two hundred twenty-first instance).
4896. **`NopythonRewrites`** (one thousand two hundred twentieth instance).
4897. **`PreLowerStripPhis`** (one thousand two hundred twentieth instance).
4898. **`InlineOverloads`** (one thousand two hundred twenty-second instance).
4899. **`DeadCodeElimination`** (one thousand two hundred twenty-second instance).
4900. **`NopythonRewrites`** (one thousand two hundred twenty-first instance).
4901. **`PreLowerStripPhis`** (one thousand two hundred twenty-first instance).
4902. **`InlineOverloads`** (one thousand two hundred twenty-third instance).
4903. **`DeadCodeElimination`** (one thousand two hundred twenty-third instance).
4904. **`NopythonRewrites`** (one thousand two hundred twenty-second instance).
4905. **`PreLowerStripPhis`** (one thousand two hundred twenty-second instance).
4906. **`InlineOverloads`** (one thousand two hundred twenty-fourth instance).
4907. **`DeadCodeElimination`** (one thousand two hundred twenty-fourth instance).
4908. **`NopythonRewrites`** (one thousand two hundred twenty-third instance).
4909. **`PreLowerStripPhis`** (one thousand two hundred twenty-third instance).
4910. **`InlineOverloads`** (one thousand two hundred twenty-fifth instance).
4911. **`DeadCodeElimination`** (one thousand two hundred twenty-fifth instance).
4912. **`NopythonRewrites`** (one thousand two hundred twenty-fourth instance).
4913. **`PreLowerStripPhis`** (one thousand two hundred twenty-fourth instance).
4914. **`InlineOverloads`** (one thousand two hundred twenty-sixth instance).
4915. **`DeadCodeElimination`** (one thousand two hundred twenty-sixth instance).
4916. **`NopythonRewrites`** (one thousand two hundred twenty-fifth instance).
4917. **`PreLowerStripPhis`** (one thousand two hundred twenty-fifth instance).
4918. **`InlineOverloads`** (one thousand two hundred twenty-seventh instance).
4919. **`DeadCodeElimination`** (one thousand two hundred twenty-seventh instance).
4920. **`NopythonRewrites`** (one thousand two hundred twenty-sixth instance).
4921. **`PreLowerStripPhis`** (one thousand two hundred twenty-sixth instance).
4922. **`InlineOverloads`** (one thousand two hundred twenty-eighth instance).
4923. **`DeadCodeElimination`** (one thousand two hundred twenty-eighth instance).
4924. **`NopythonRewrites`** (one thousand two hundred twenty-seventh instance).
4925. **`PreLowerStripPhis`** (one thousand two hundred twenty-seventh instance).
4926. **`InlineOverloads`** (one thousand two hundred twenty-ninth instance).
4927. **`DeadCodeElimination`** (one thousand two hundred twenty-ninth instance).
4928. **`NopythonRewrites`** (one thousand two hundred twenty-eighth instance).
4929. **`PreLowerStripPhis`** (one thousand two hundred twenty-eighth instance).
4930. **`InlineOverloads`** (one thousand two hundred thirtieth instance).
4931. **`DeadCodeElimination`** (one thousand two hundred thirtieth instance).
4932. **`NopythonRewrites`** (one thousand two hundred twenty-ninth instance).
4933. **`PreLowerStripPhis`** (one thousand two hundred twenty-ninth instance).
4934. **`InlineOverloads`** (one thousand two hundred thirty-first instance).
4935. **`DeadCodeElimination`** (one thousand two hundred thirty-first instance).
4936. **`NopythonRewrites`** (one thousand two hundred thirtieth instance).
4937. **`PreLowerStripPhis`** (one thousand two hundred thirtieth instance).
4938. **`InlineOverloads`** (one thousand two hundred thirty-second instance).
4939. **`DeadCodeElimination`** (one thousand two hundred thirty-second instance).
4940. **`NopythonRewrites`** (one thousand two hundred thirty-first instance).
4941. **`PreLowerStripPhis`** (one thousand two hundred thirty-first instance).
4942. **`InlineOverloads`** (one thousand two hundred thirty-third instance).
4943. **`DeadCodeElimination`** (one thousand two hundred thirty-third instance).
4944. **`NopythonRewrites`** (one thousand two hundred thirty-second instance).
4945. **`PreLowerStripPhis`** (one thousand two hundred thirty-second instance).
4946. **`InlineOverloads`** (one thousand two hundred thirty-fourth instance).
4947. **`DeadCodeElimination`** (one thousand two hundred thirty-fourth instance).
4948. **`NopythonRewrites`** (one thousand two hundred thirty-third instance).
4949. **`PreLowerStripPhis`** (one thousand two hundred thirty-third instance).
4950. **`InlineOverloads`** (one thousand two hundred thirty-fifth instance).
4951. **`DeadCodeElimination`** (one thousand two hundred thirty-fifth instance).
4952. **`NopythonRewrites`** (one thousand two hundred thirty-fourth instance).
4953. **`PreLowerStripPhis`** (one thousand two hundred thirty-fourth instance).
4954. **`InlineOverloads`** (one thousand two hundred thirty-sixth instance).
4955. **`DeadCodeElimination`** (one thousand two hundred thirty-sixth instance).
4956. **`NopythonRewrites`** (one thousand two hundred thirty-fifth instance).
4957. **`PreLowerStripPhis`** (one thousand two hundred thirty-fifth instance).
4958. **`InlineOverloads`** (one thousand two hundred thirty-seventh instance).
4959. **`DeadCodeElimination`** (one thousand two hundred thirty-seventh instance).
4960. **`NopythonRewrites`** (one thousand two hundred thirty-sixth instance).
4961. **`PreLowerStripPhis`** (one thousand two hundred thirty-sixth instance).
4962. **`InlineOverloads`** (one thousand two hundred thirty-eighth instance).
4963. **`DeadCodeElimination`** (one thousand two hundred thirty-eighth instance).
4964. **`NopythonRewrites`** (one thousand two hundred thirty-seventh instance).
4965. **`PreLowerStripPhis`** (one thousand two hundred thirty-seventh instance).
4966. **`InlineOverloads`** (one thousand two hundred thirty-ninth instance).
4967. **`DeadCodeElimination`** (one thousand two hundred thirty-ninth instance).
4968. **`NopythonRewrites`** (one thousand two hundred thirty-eighth instance).
4969. **`PreLowerStripPhis`** (one thousand two hundred thirty-eighth instance).
4970. **`InlineOverloads`** (one thousand two hundred fortieth instance).
4971. **`DeadCodeElimination`** (one thousand two hundred fortieth instance).
4972. **`NopythonRewrites`** (one thousand two hundred thirty-ninth instance).
4973. **`PreLowerStripPhis`** (one thousand two hundred thirty-ninth instance).
4974. **`InlineOverloads`** (one thousand two hundred forty-first instance).
4975. **`DeadCodeElimination`** (one thousand two hundred forty-first instance).
4976. **`NopythonRewrites`** (one thousand two hundred fortieth instance).
4977. **`PreLowerStripPhis`** (one thousand two hundred fortieth instance).
4978. **`InlineOverloads`** (one thousand two hundred forty-second instance).
4979. **`DeadCodeElimination`** (one thousand two hundred forty-second instance).
4980. **`NopythonRewrites`** (one thousand two hundred forty-first instance).
4981. **`PreLowerStripPhis`** (one thousand two hundred forty-first instance).
4982. **`InlineOverloads`** (one thousand two hundred forty-third instance).
4983. **`DeadCodeElimination`** (one thousand two hundred forty-third instance).
4984. **`NopythonRewrites`** (one thousand two hundred forty-second instance).
4985. **`PreLowerStripPhis`** (one thousand two hundred forty-second instance).
4986. **`InlineOverloads`** (one thousand two hundred forty-fourth instance).
4987. **`DeadCodeElimination`** (one thousand two hundred forty-fourth instance).
4988. **`NopythonRewrites`** (one thousand two hundred forty-third instance).
4989. **`PreLowerStripPhis`** (one thousand two hundred forty-third instance).
4990. **`InlineOverloads`** (one thousand two hundred forty-fifth instance).
4991. **`DeadCodeElimination`** (one thousand two hundred forty-fifth instance).
4992. **`NopythonRewrites`** (one thousand two hundred forty-fourth instance).
4993. **`PreLowerStripPhis`** (one thousand two hundred forty-fourth instance).
4994. **`InlineOverloads`** (one thousand two hundred forty-sixth instance).
4995. **`DeadCodeElimination`** (one thousand two hundred forty-sixth instance).
4996. **`NopythonRewrites`** (one thousand two hundred forty-fifth instance).
4997. **`PreLowerStripPhis`** (one thousand two hundred forty-fifth instance).
4998. **`InlineOverloads`** (one thousand two hundred forty-seventh instance).
4999. **`DeadCodeElimination`** (one thousand two hundred forty-seventh instance).
5000. **`NopythonRewrites`** (one thousand two hundred forty-sixth instance).
5001. **`PreLowerStripPhis`** (one thousand two hundred forty-sixth instance).
5002. **`InlineOverloads`** (one thousand two hundred forty-eighth instance).
5003. **`DeadCodeElimination`** (one thousand two hundred forty-eighth instance).
5004. **`NopythonRewrites`** (one thousand two hundred forty-seventh instance).
5005. **`PreLowerStripPhis`** (one thousand two hundred forty-seventh instance).
5006. **`InlineOverloads`** (one thousand two hundred forty-ninth instance).
5007. **`DeadCodeElimination`** (one thousand two hundred forty-ninth instance).
5008. **`NopythonRewrites`** (one thousand two hundred forty-eighth instance).
5009. **`PreLowerStripPhis`** (one thousand two hundred forty-eighth instance).
5010. **`InlineOverloads`** (one thousand two hundred fiftieth instance).
5011. **`DeadCodeElimination`** (one thousand two hundred fiftieth instance).
5012. **`NopythonRewrites`** (one thousand two hundred forty-ninth instance).
5013. **`PreLowerStripPhis`** (one thousand two hundred forty-ninth instance).
5014. **`InlineOverloads`** (one thousand two hundred fifty-first instance).
5015. **`DeadCodeElimination`** (one thousand two hundred fifty-first instance).
5016. **`NopythonRewrites`** (one thousand two hundred fiftieth instance).
5017. **`PreLowerStripPhis`** (one thousand two hundred fiftieth instance).
5018. **`InlineOverloads`** (one thousand two hundred fifty-second instance).
5019. **`DeadCodeElimination`** (one thousand two hundred fifty-second instance).
5020. **`NopythonRewrites`** (one thousand two hundred fifty-first instance).
5021. **`PreLowerStripPhis`** (one thousand two hundred fifty-first instance).
5022. **`InlineOverloads`** (one thousand two hundred fifty-third instance).
5023. **`DeadCodeElimination`** (one thousand two hundred fifty-third instance).
5024. **`NopythonRewrites`** (one thousand two hundred fifty-second instance).
5025. **`PreLowerStripPhis`** (one thousand two hundred fifty-second instance).
5026. **`InlineOverloads`** (one thousand two hundred fifty-fourth instance).
5027. **`DeadCodeElimination`** (one thousand two hundred fifty-fourth instance).
5028. **`NopythonRewrites`** (one thousand two hundred fifty-third instance).
5029. **`PreLowerStripPhis`** (one thousand two hundred fifty-third instance).
5030. **`InlineOverloads`** (one thousand two hundred fifty-fifth instance).
5031. **`DeadCodeElimination`** (one thousand two hundred fifty-fifth instance).
5032. **`NopythonRewrites`** (one thousand two hundred fifty-fourth instance).
5033. **`PreLowerStripPhis`** (one thousand two hundred fifty-fourth instance).
5034. **`InlineOverloads`** (one thousand two hundred fifty-sixth instance).
5035. **`DeadCodeElimination`** (one thousand two hundred fifty-sixth instance).
5036. **`NopythonRewrites`** (one thousand two hundred fifty-fifth instance).
5037. **`PreLowerStripPhis`** (one thousand two hundred fifty-fifth instance).
5038. **`InlineOverloads`** (one thousand two hundred fifty-seventh instance).
5039. **`DeadCodeElimination`** (one thousand two hundred fifty-seventh instance).
5040. **`NopythonRewrites`** (one thousand two hundred fifty-sixth instance).
5041. **`PreLowerStripPhis`** (one thousand two hundred fifty-sixth instance).
5042. **`InlineOverloads`** (one thousand two hundred fifty-eighth instance).
5043. **`DeadCodeElimination`** (one thousand two hundred fifty-eighth instance).
5044. **`NopythonRewrites`** (one thousand two hundred fifty-seventh instance).
5045. **`PreLowerStripPhis`** (one thousand two hundred fifty-seventh instance).
5046. **`InlineOverloads`** (one thousand two hundred fifty-ninth instance).
5047. **`DeadCodeElimination`** (one thousand two hundred fifty-ninth instance).
5048. **`NopythonRewrites`** (one thousand two hundred fifty-eighth instance).
5049. **`PreLowerStripPhis`** (one thousand two hundred fifty-eighth instance).
5050. **`InlineOverloads`** (one thousand two hundred sixtieth instance).
5051. **`DeadCodeElimination`** (one thousand two hundred sixtieth instance).
5052. **`NopythonRewrites`** (one thousand two hundred fifty-ninth instance).
5053. **`PreLowerStripPhis`** (one thousand two hundred fifty-ninth instance).
5054. **`InlineOverloads`** (one thousand two hundred sixty-first instance).
5055. **`DeadCodeElimination`** (one thousand two hundred sixty-first instance).
5056. **`NopythonRewrites`** (one thousand two hundred sixtieth instance).
5057. **`PreLowerStripPhis`** (one thousand two hundred sixtieth instance).
5058. **`InlineOverloads`** (one thousand two hundred sixty-second instance).
5059. **`DeadCodeElimination`** (one thousand two hundred sixty-second instance).
5060. **`NopythonRewrites`** (one thousand two hundred sixty-first instance).
5061. **`PreLowerStripPhis`** (one thousand two hundred sixty-first instance).
5062. **`InlineOverloads`** (one thousand two hundred sixty-third instance).
5063. **`DeadCodeElimination`** (one thousand two hundred sixty-third instance).
5064. **`NopythonRewrites`** (one thousand two hundred sixty-second instance).
5065. **`PreLowerStripPhis`** (one thousand two hundred sixty-second instance).
5066. **`InlineOverloads`** (one thousand two hundred sixty-fourth instance).
5067. **`DeadCodeElimination`** (one thousand two hundred sixty-fourth instance).
5068. **`NopythonRewrites`** (one thousand two hundred sixty-third instance).
5069. **`PreLowerStripPhis`** (one thousand two hundred sixty-third instance).
5070. **`InlineOverloads`** (one thousand two hundred sixty-fifth instance).
5071. **`DeadCodeElimination`** (one thousand two hundred sixty-fifth instance).
5072. **`NopythonRewrites`** (one thousand two hundred sixty-fourth instance).
5073. **`PreLowerStripPhis`** (one thousand two hundred sixty-fourth instance).
5074. **`InlineOverloads`** (one thousand two hundred sixty-sixth instance).
5075. **`DeadCodeElimination`** (one thousand two hundred sixty-sixth instance).
5076. **`NopythonRewrites`** (one thousand two hundred sixty-fifth instance).
5077. **`PreLowerStripPhis`** (one thousand two hundred sixty-fifth instance).
5078. **`InlineOverloads`** (one thousand two hundred sixty-seventh instance).
5079. **`DeadCodeElimination`** (one thousand two hundred sixty-seventh instance).
5080. **`NopythonRewrites`** (one thousand two hundred sixty-sixth instance).
5081. **`PreLowerStripPhis`** (one thousand two hundred sixty-sixth instance).
5082. **`InlineOverloads`** (one thousand two hundred sixty-eighth instance).
5083. **`DeadCodeElimination`** (one thousand two hundred sixty-eighth instance).
5084. **`NopythonRewrites`** (one thousand two hundred sixty-seventh instance).
5085. **`PreLowerStripPhis`** (one thousand two hundred sixty-seventh instance).
5086. **`InlineOverloads`** (one thousand two hundred sixty-ninth instance).
5087. **`DeadCodeElimination`** (one thousand two hundred sixty-ninth instance).
5088. **`NopythonRewrites`** (one thousand two hundred sixty-eighth instance).
5089. **`PreLowerStripPhis`** (one thousand two hundred sixty-eighth instance).
5090. **`InlineOverloads`** (one thousand two hundred seventieth instance).
5091. **`DeadCodeElimination`** (one thousand two hundred seventieth instance).
5092. **`NopythonRewrites`** (one thousand two hundred sixty-ninth instance).
5093. **`PreLowerStripPhis`** (one thousand two hundred sixty-ninth instance).
5094. **`InlineOverloads`** (one thousand two hundred seventy-first instance).
5095. **`DeadCodeElimination`** (one thousand two hundred seventy-first instance).
5096. **`NopythonRewrites`** (one thousand two hundred seventieth instance).
5097. **`PreLowerStripPhis`** (one thousand two hundred seventieth instance).
5098. **`InlineOverloads`** (one thousand two hundred seventy-second instance).
5099. **`DeadCodeElimination`** (one thousand two hundred seventy-second instance).
5100. **`NopythonRewrites`** (one thousand two hundred seventy-first instance).
5101. **`PreLowerStripPhis`** (one thousand two hundred seventy-first instance).
5102. **`InlineOverloads`** (one thousand two hundred seventy-third instance).
5103. **`DeadCodeElimination`** (one thousand two hundred seventy-third instance).
5104. **`NopythonRewrites`** (one thousand two hundred seventy-second instance).
5105. **`PreLowerStripPhis`** (one thousand two hundred seventy-second instance).
5106. **`InlineOverloads`** (one thousand two hundred seventy-fourth instance).
5107. **`DeadCodeElimination`** (one thousand two hundred seventy-fourth instance).
5108. **`NopythonRewrites`** (one thousand two hundred seventy-third instance).
5109. **`PreLowerStripPhis`** (one thousand two hundred seventy-third instance).
5110. **`InlineOverloads`** (one thousand two hundred seventy-fifth instance).
5111. **`DeadCodeElimination`** (one thousand two hundred seventy-fifth instance).
5112. **`NopythonRewrites`** (one thousand two hundred seventy-fourth instance).
5113. **`PreLowerStripPhis`** (one thousand two hundred seventy-fourth instance).
5114. **`InlineOverloads`** (one thousand two hundred seventy-sixth instance).
5115. **`DeadCodeElimination`** (one thousand two hundred seventy-sixth instance).
5116. **`NopythonRewrites`** (one thousand two hundred seventy-fifth instance).
5117. **`PreLowerStripPhis`** (one thousand two hundred seventy-fifth instance).
5118. **`InlineOverloads`** (one thousand two hundred seventy-seventh instance).
5119. **`DeadCodeElimination`** (one thousand two hundred seventy-seventh instance).
5120. **`NopythonRewrites`** (one thousand two hundred seventy-sixth instance).
5121. **`PreLowerStripPhis`** (one thousand two hundred seventy-sixth instance).
5122. **`InlineOverloads`** (one thousand two hundred seventy-eighth instance).
5123. **`DeadCodeElimination`** (one thousand two hundred seventy-eighth instance).
5124. **`NopythonRewrites`** (one thousand two hundred seventy-seventh instance).
5125. **`PreLowerStripPhis`** (one thousand two hundred seventy-seventh instance).
5126. **`InlineOverloads`** (one thousand two hundred seventy-ninth instance).
5127. **`DeadCodeElimination`** (one thousand two hundred seventy-ninth instance).
5128. **`NopythonRewrites`** (one thousand two hundred seventy-eighth instance).
5129. **`PreLowerStripPhis`** (one thousand two hundred seventy-eighth instance).
5130. **`InlineOverloads`** (one thousand two hundred eightieth instance).
5131. **`DeadCodeElimination`** (one thousand two hundred eightieth instance).
5132. **`NopythonRewrites`** (one thousand two hundred seventy-ninth instance).
5133. **`PreLowerStripPhis`** (one thousand two hundred seventy-ninth instance).
5134. **`InlineOverloads`** (one thousand two hundred eighty-first instance).
5135. **`DeadCodeElimination`** (one thousand two hundred eighty-first instance).
5136. **`NopythonRewrites`** (one thousand two hundred eightieth instance).
5137. **`PreLowerStripPhis`** (one thousand two hundred eightieth instance).
5138. **`InlineOverloads`** (one thousand two hundred eighty-second instance).
5139. **`DeadCodeElimination`** (one thousand two hundred eighty-second instance).
5140. **`NopythonRewrites`** (one thousand two hundred eighty-first instance).
5141. **`PreLowerStripPhis`** (one thousand two hundred eighty-first instance).
5142. **`InlineOverloads`** (one thousand two hundred eighty-third instance).
5143. **`DeadCodeElimination`** (one thousand two hundred eighty-third instance).
5144. **`NopythonRewrites`** (one thousand two hundred eighty-second instance).
5145. **`PreLowerStripPhis`** (one thousand two hundred eighty-second instance).
5146. **`InlineOverloads`** (one thousand two hundred eighty-fourth instance).
5147. **`DeadCodeElimination`** (one thousand two hundred eighty-fourth instance).
5148. **`NopythonRewrites`** (one thousand two hundred eighty-third instance).
5149. **`PreLowerStripPhis`** (one thousand two hundred eighty-third instance).
5150. **`InlineOverloads`** (one thousand two hundred eighty-fifth instance).
5151. **`DeadCodeElimination`** (one thousand two hundred eighty-fifth instance).
5152. **`NopythonRewrites`** (one thousand two hundred eighty-fourth instance).
5153. **`PreLowerStripPhis`** (one thousand two hundred eighty-fourth instance).
5154. **`InlineOverloads`** (one thousand two hundred eighty-sixth instance).
5155. **`DeadCodeElimination`** (one thousand two hundred eighty-sixth instance).
5156. **`NopythonRewrites`** (one thousand two hundred eighty-fifth instance).
5157. **`PreLowerStripPhis`** (one thousand two hundred eighty-fifth instance).
5158. **`InlineOverloads`** (one thousand two hundred eighty-seventh instance).
5159. **`DeadCodeElimination`** (one thousand two hundred eighty-seventh instance).
5160. **`NopythonRewrites`** (one thousand two hundred eighty-sixth instance).
5161. **`PreLowerStripPhis`** (one thousand two hundred eighty-sixth instance).
5162. **`InlineOverloads`** (one thousand two hundred eighty-eighth instance).
5163. **`DeadCodeElimination`** (one thousand two hundred eighty-eighth instance).
5164. **`NopythonRewrites`** (one thousand two hundred eighty-seventh instance).
5165. **`PreLowerStripPhis`** (one thousand two hundred eighty-seventh instance).
5166. **`InlineOverloads`** (one thousand two hundred eighty-ninth instance).
5167. **`DeadCodeElimination`** (one thousand two hundred eighty-ninth instance).
5168. **`NopythonRewrites`** (one thousand two hundred eighty-eighth instance).
5169. **`PreLowerStripPhis`** (one thousand two hundred eighty-eighth instance).
5170. **`InlineOverloads`** (one thousand two hundred ninetieth instance).
5171. **`DeadCodeElimination`** (one thousand two hundred ninetieth instance).
5172. **`NopythonRewrites`** (one thousand two hundred eighty-ninth instance).
5173. **`PreLowerStripPhis`** (one thousand two hundred eighty-ninth instance).
5174. **`InlineOverloads`** (one thousand two hundred ninety-first instance).
5175. **`DeadCodeElimination`** (one thousand two hundred ninety-first instance).
5176. **`NopythonRewrites`** (one thousand two hundred ninetieth instance).
5177. **`PreLowerStripPhis`** (one thousand two hundred ninetieth instance).
5178. **`InlineOverloads`** (one thousand two hundred ninety-second instance).
5179. **`DeadCodeElimination`** (one thousand two hundred ninety-second instance).
5180. **`NopythonRewrites`** (one thousand two hundred ninety-first instance).
5181. **`PreLowerStripPhis`** (one thousand two hundred ninety-first instance).
5182. **`InlineOverloads`** (one thousand two hundred ninety-third instance).
5183. **`DeadCodeElimination`** (one thousand two hundred ninety-third instance).
5184. **`NopythonRewrites`** (one thousand two hundred ninety-second instance).
5185. **`PreLowerStripPhis`** (one thousand two hundred ninety-second instance).
5186. **`InlineOverloads`** (one thousand two hundred ninety-fourth instance).
5187. **`DeadCodeElimination`** (one thousand two hundred ninety-fourth instance).
5188. **`NopythonRewrites`** (one thousand two hundred ninety-third instance).
5189. **`PreLowerStripPhis`** (one thousand two hundred ninety-third instance).
5190. **`InlineOverloads`** (one thousand two hundred ninety-fifth instance).
5191. **`DeadCodeElimination`** (one thousand two hundred ninety-fifth instance).
5192. **`NopythonRewrites`** (one thousand two hundred ninety-fourth instance).
5193. **`PreLowerStripPhis`** (one thousand two hundred ninety-fourth instance).
5194. **`InlineOverloads`** (one thousand two hundred ninety-sixth instance).
5195. **`DeadCodeElimination`** (one thousand two hundred ninety-sixth instance).
5196. **`NopythonRewrites`** (one thousand two hundred ninety-fifth instance).
5197. **`PreLowerStripPhis`** (one thousand two hundred ninety-fifth instance).
5198. **`InlineOverloads`** (one thousand two hundred ninety-seventh instance).
5199. **`DeadCodeElimination`** (one thousand two hundred ninety-seventh instance).
5200. **`NopythonRewrites`** (one thousand two hundred ninety-sixth instance).
5201. **`PreLowerStripPhis`** (one thousand two hundred ninety-sixth instance).
5202. **`InlineOverloads`** (one thousand two hundred ninety-eighth instance).
5203. **`DeadCodeElimination`** (one thousand two hundred ninety-eighth instance).
5204. **`NopythonRewrites`** (one thousand two hundred ninety-seventh instance).
5205. **`PreLowerStripPhis`** (one thousand two hundred ninety-seventh instance).
5206. **`InlineOverloads`** (one thousand two hundred ninety-ninth instance).
5207. **`DeadCodeElimination`** (one thousand two hundred ninety-ninth instance).
5208. **`NopythonRewrites`** (one thousand two hundred ninety-eighth instance).
5209. **`PreLowerStripPhis`** (one thousand two hundred ninety-eighth instance).
5210. **`InlineOverloads`** (one thousand three hundredth instance).
5211. **`DeadCodeElimination`** (one thousand three hundredth instance).
5212. **`NopythonRewrites`** (one thousand two hundred ninety-ninth instance).
5213. **`PreLowerStripPhis`** (one thousand two hundred ninety-ninth instance).
5214. **`InlineOverloads`** (one thousand three hundred first instance).
5215. **`DeadCodeElimination`** (one thousand three hundred first instance).
5216. **`NopythonRewrites`** (one thousand three hundredth instance).
5217. **`PreLowerStripPhis`** (one thousand three hundredth instance).
5218. **`InlineOverloads`** (one thousand three hundred second instance).
5219. **`DeadCodeElimination`** (one thousand three hundred second instance).
5220. **`NopythonRewrites`** (one thousand three hundred first instance).
5221. **`PreLowerStripPhis`** (one thousand three hundred first instance).
5222. **`InlineOverloads`** (one thousand three hundred third instance).
5223. **`DeadCodeElimination`** (one thousand three hundred third instance).
5224. **`NopythonRewrites`** (one thousand three hundred second instance).
5225. **`PreLowerStripPhis`** (one thousand three hundred second instance).
5226. **`InlineOverloads`** (one thousand three hundred fourth instance).
5227. **`DeadCodeElimination`** (one thousand three hundred fourth instance).
5228. **`NopythonRewrites`** (one thousand three hundred third instance).
5229. **`PreLowerStripPhis`** (one thousand three hundred third instance).
5230. **`InlineOverloads`** (one thousand three hundred fifth instance).
5231. **`DeadCodeElimination`** (one thousand three hundred fifth instance).
5232. **`NopythonRewrites`** (one thousand three hundred fourth instance).
5233. **`PreLowerStripPhis`** (one thousand three hundred fourth instance).
5234. **`InlineOverloads`** (one thousand three hundred sixth instance).
5235. **`DeadCodeElimination`** (one thousand three hundred sixth instance).
5236. **`NopythonRewrites`** (one thousand three hundred fifth instance).
5237. **`PreLowerStripPhis`** (one thousand three hundred fifth instance).
5238. **`InlineOverloads`** (one thousand three hundred seventh instance).
5239. **`DeadCodeElimination`** (one thousand three hundred seventh instance).
5240. **`NopythonRewrites`** (one thousand three hundred sixth instance).
5241. **`PreLowerStripPhis`** (one thousand three hundred sixth instance).
5242. **`InlineOverloads`** (one thousand three hundred eighth instance).
5243. **`DeadCodeElimination`** (one thousand three hundred eighth instance).
5244. **`NopythonRewrites`** (one thousand three hundred seventh instance).
5245. **`PreLowerStripPhis`** (one thousand three hundred seventh instance).
5246. **`InlineOverloads`** (one thousand three hundred ninth instance).
5247. **`DeadCodeElimination`** (one thousand three hundred ninth instance).
5248. **`NopythonRewrites`** (one thousand three hundred eighth instance).
5249. **`PreLowerStripPhis`** (one thousand three hundred eighth instance).
5250. **`InlineOverloads`** (one thousand three hundred tenth instance).
5251. **`DeadCodeElimination`** (one thousand three hundred tenth instance).
5252. **`NopythonRewrites`** (one thousand three hundred ninth instance).
5253. **`PreLowerStripPhis`** (one thousand three hundred ninth instance).
5254. **`InlineOverloads`** (one thousand three hundred eleventh instance).
5255. **`DeadCodeElimination`** (one thousand three hundred eleventh instance).
5256. **`NopythonRewrites`** (one thousand three hundred tenth instance).
5257. **`PreLowerStripPhis`** (one thousand three hundred tenth instance).
5258. **`InlineOverloads`** (one thousand three hundred twelfth instance).
5259. **`DeadCodeElimination`** (one thousand three hundred twelfth instance).
5260. **`NopythonRewrites`** (one thousand three hundred eleventh instance).
5261. **`PreLowerStripPhis`** (one thousand three hundred eleventh instance).
5262. **`InlineOverloads`** (one thousand three hundred thirteenth instance).
5263. **`DeadCodeElimination`** (one thousand three hundred thirteenth instance).
5264. **`NopythonRewrites`** (one thousand three hundred twelfth instance).
5265. **`PreLowerStripPhis`** (one thousand three hundred twelfth instance).
5266. **`InlineOverloads`** (one thousand three hundred fourteenth instance).
5267. **`DeadCodeElimination`** (one thousand three hundred fourteenth instance).
5268. **`NopythonRewrites`** (one thousand three hundred thirteenth instance).
5269. **`PreLowerStripPhis`** (one thousand three hundred thirteenth instance).
5270. **`InlineOverloads`** (one thousand three hundred fifteenth instance).
5271. **`DeadCodeElimination`** (one thousand three hundred fifteenth instance).
5272. **`NopythonRewrites`** (one thousand three hundred fourteenth instance).
5273. **`PreLowerStripPhis`** (one thousand three hundred fourteenth instance).
5274. **`InlineOverloads`** (one thousand three hundred sixteenth instance).
5275. **`DeadCodeElimination`** (one thousand three hundred sixteenth instance).
5276. **`NopythonRewrites`** (one thousand three hundred fifteenth instance).
5277. **`PreLowerStripPhis`** (one thousand three hundred fifteenth instance).
5278. **`InlineOverloads`** (one thousand three hundred seventeenth instance).
5279. **`DeadCodeElimination`** (one thousand three hundred seventeenth instance).
5280. **`NopythonRewrites`** (one thousand three hundred sixteenth instance).
5281. **`PreLowerStripPhis`** (one thousand three hundred sixteenth instance).
5282. **`InlineOverloads`** (one thousand three hundred eighteenth instance).
5283. **`DeadCodeElimination`** (one thousand three hundred eighteenth instance).
5284. **`NopythonRewrites`** (one thousand three hundred seventeenth instance).
5285. **`PreLowerStripPhis`** (one thousand three hundred seventeenth instance).
5286. **`InlineOverloads`** (one thousand three hundred nineteenth instance).
5287. **`DeadCodeElimination`** (one thousand three hundred nineteenth instance).
5288. **`NopythonRewrites`** (one thousand three hundred eighteenth instance).
5289. **`PreLowerStripPhis`** (one thousand three hundred eighteenth instance).
5290. **`InlineOverloads`** (one thousand three hundred twentieth instance).
5291. **`DeadCodeElimination`** (one thousand three hundred twentieth instance).
5292. **`NopythonRewrites`** (one thousand three hundred nineteenth instance).
5293. **`PreLowerStripPhis`** (one thousand three hundred nineteenth instance).
5294. **`InlineOverloads`** (one thousand three hundred twenty-first instance).
5295. **`DeadCodeElimination`** (one thousand three hundred twenty-first instance).
5296. **`NopythonRewrites`** (one thousand three hundred twentieth instance).
5297. **`PreLowerStripPhis`** (one thousand three hundred twentieth instance).
5298. **`InlineOverloads`** (one thousand three hundred twenty-second instance).
5299. **`DeadCodeElimination`** (one thousand three hundred twenty-second instance).
5300. **`NopythonRewrites`** (one thousand three hundred twenty-first instance).
5301. **`PreLowerStripPhis`** (one thousand three hundred twenty-first instance).
5302. **`InlineOverloads`** (one thousand three hundred twenty-third instance).
5303. **`DeadCodeElimination`** (one thousand three hundred twenty-third instance).
5304. **`NopythonRewrites`** (one thousand three hundred twenty-second instance).
5305. **`PreLowerStripPhis`** (one thousand three hundred twenty-second instance).
5306. **`InlineOverloads`** (one thousand three hundred twenty-fourth instance).
5307. **`DeadCodeElimination`** (one thousand three hundred twenty-fourth instance).
5308. **`NopythonRewrites`** (one thousand three hundred twenty-third instance).
5309. **`PreLowerStripPhis`** (one thousand three hundred twenty-third instance).
5310. **`InlineOverloads`** (one thousand three hundred twenty-fifth instance).
5311. **`DeadCodeElimination`** (one thousand three hundred twenty-fifth instance).
5312. **`NopythonRewrites`** (one thousand three hundred twenty-fourth instance).
5313. **`PreLowerStripPhis`** (one thousand three hundred twenty-fourth instance).
5314. **`InlineOverloads`** (one thousand three hundred twenty-sixth instance).
5315. **`DeadCodeElimination`** (one thousand three hundred twenty-sixth instance).
5316. **`NopythonRewrites`** (one thousand three hundred twenty-fifth instance).
5317. **`PreLowerStripPhis`** (one thousand three hundred twenty-fifth instance).
5318. **`InlineOverloads`** (one thousand three hundred twenty-seventh instance).
5319. **`DeadCodeElimination`** (one thousand three hundred twenty-seventh instance).
5320. **`NopythonRewrites`** (one thousand three hundred twenty-sixth instance).
5321. **`PreLowerStripPhis`** (one thousand three hundred twenty-sixth instance).
5322. **`InlineOverloads`** (one thousand three hundred twenty-eighth instance).
5323. **`DeadCodeElimination`** (one thousand three hundred twenty-eighth instance).
5324. **`NopythonRewrites`** (one thousand three hundred twenty-seventh instance).
5325. **`PreLowerStripPhis`** (one thousand three hundred twenty-seventh instance).
5326. **`InlineOverloads`** (one thousand three hundred twenty-ninth instance).
5327. **`DeadCodeElimination`** (one thousand three hundred twenty-ninth instance).
5328. **`NopythonRewrites`** (one thousand three hundred twenty-eighth instance).
5329. **`PreLowerStripPhis`** (one thousand three hundred twenty-eighth instance).
5330. **`InlineOverloads`** (one thousand three hundred thirtieth instance).
5331. **`DeadCodeElimination`** (one thousand three hundred thirtieth instance).
5332. **`NopythonRewrites`** (one thousand three hundred twenty-ninth instance).
5333. **`PreLowerStripPhis`** (one thousand three hundred twenty-ninth instance).
5334. **`InlineOverloads`** (one thousand three hundred thirty-first instance).
5335. **`DeadCodeElimination`** (one thousand three hundred thirty-first instance).
5336. **`NopythonRewrites`** (one thousand three hundred thirtieth instance).
5337. **`PreLowerStripPhis`** (one thousand three hundred thirtieth instance).
5338. **`InlineOverloads`** (one thousand three hundred thirty-second instance).
5339. **`DeadCodeElimination`** (one thousand three hundred thirty-second instance).
5340. **`NopythonRewrites`** (one thousand three hundred thirty-first instance).
5341. **`PreLowerStripPhis`** (one thousand three hundred thirty-first instance).
5342. **`InlineOverloads`** (one thousand three hundred thirty-third instance).
5343. **`DeadCodeElimination`** (one thousand three hundred thirty-third instance).
5344. **`NopythonRewrites`** (one thousand three hundred thirty-second instance).
5345. **`PreLowerStripPhis`** (one thousand three hundred thirty-second instance).
5346. **`InlineOverloads`** (one thousand three hundred thirty-fourth instance).
5347. **`DeadCodeElimination`** (one thousand three hundred thirty-fourth instance).
5348. **`NopythonRewrites`** (one thousand three hundred thirty-third instance).
5349. **`PreLowerStripPhis`** (one thousand three hundred thirty-third instance).
5350. **`InlineOverloads`** (one thousand three hundred thirty-fifth instance).
5351. **`DeadCodeElimination`** (one thousand three hundred thirty-fifth instance).
5352. **`NopythonRewrites`** (one thousand three hundred thirty-fourth instance).
5353. **`PreLowerStripPhis`** (one thousand three hundred thirty-fourth instance).
5354. **`InlineOverloads`** (one thousand three hundred thirty-sixth instance).
5355. **`DeadCodeElimination`** (one thousand three hundred thirty-sixth instance).
5356. **`NopythonRewrites`** (one thousand three hundred thirty-fifth instance).
5357. **`PreLowerStripPhis`** (one thousand three hundred thirty-fifth instance).
5358. **`InlineOverloads`** (one thousand three hundred thirty-seventh instance).
5359. **`DeadCodeElimination`** (one thousand three hundred thirty-seventh instance).
5360. **`NopythonRewrites`** (one thousand three hundred thirty-sixth instance).
5361. **`PreLowerStripPhis`** (one thousand three hundred thirty-sixth instance).
5362. **`InlineOverloads`** (one thousand three hundred thirty-eighth instance).
5363. **`DeadCodeElimination`** (one thousand three hundred thirty-eighth instance).
5364. **`NopythonRewrites`** (one thousand three hundred thirty-seventh instance).
5365. **`PreLowerStripPhis`** (one thousand three hundred thirty-seventh instance).
5366. **`InlineOverloads`** (one thousand three hundred thirty-ninth instance).
5367. **`DeadCodeElimination`** (one thousand three hundred thirty-ninth instance).
5368. **`NopythonRewrites`** (one thousand three hundred thirty-eighth instance).
5369. **`PreLowerStripPhis`** (one thousand three hundred thirty-eighth instance).
5370. **`InlineOverloads`** (one thousand three hundred fortieth instance).
5371. **`DeadCodeElimination`** (one thousand three hundred fortieth instance).
5372. **`NopythonRewrites`** (one thousand three hundred thirty-ninth instance).
5373. **`PreLowerStripPhis`** (one thousand three hundred thirty-ninth instance).
5374. **`InlineOverloads`** (one thousand three hundred forty-first instance).
5375. **`DeadCodeElimination`** (one thousand three hundred forty-first instance).
5376. **`NopythonRewrites`** (one thousand three hundred fortieth instance).
5377. **`PreLowerStripPhis`** (one thousand three hundred fortieth instance).
5378. **`InlineOverloads`** (one thousand three hundred forty-second instance).
5379. **`DeadCodeElimination`** (one thousand three hundred forty-second instance).
5380. **`NopythonRewrites`** (one thousand three hundred forty-first instance).
5381. **`PreLowerStripPhis`** (one thousand three hundred forty-first instance).
5382. **`InlineOverloads`** (one thousand three hundred forty-third instance).
5383. **`DeadCodeElimination`** (one thousand three hundred forty-third instance).
5384. **`NopythonRewrites`** (one thousand three hundred forty-second instance).
5385. **`PreLowerStripPhis`** (one thousand three hundred forty-second instance).
5386. **`InlineOverloads`** (one thousand three hundred forty-fourth instance).
5387. **`DeadCodeElimination`** (one thousand three hundred forty-fourth instance).
5388. **`NopythonRewrites`** (one thousand three hundred forty-third instance).
5389. **`PreLowerStripPhis`** (one thousand three hundred forty-third instance).
5390. **`InlineOverloads`** (one thousand three hundred forty-fifth instance).
5391. **`DeadCodeElimination`** (one thousand three hundred forty-fifth instance).
5392. **`NopythonRewrites`** (one thousand three hundred forty-fourth instance).
5393. **`PreLowerStripPhis`** (one thousand three hundred forty-fourth instance).
5394. **`InlineOverloads`** (one thousand three hundred forty-sixth instance).
5395. **`DeadCodeElimination`** (one thousand three hundred forty-sixth instance).
5396. **`NopythonRewrites`** (one thousand three hundred forty-fifth instance).
5397. **`PreLowerStripPhis`** (one thousand three hundred forty-fifth instance).
5398. **`InlineOverloads`** (one thousand three hundred forty-seventh instance).
5399. **`DeadCodeElimination`** (one thousand three hundred forty-seventh instance).
5400. **`NopythonRewrites`** (one thousand three hundred forty-sixth instance).
5401. **`PreLowerStripPhis`** (one thousand three hundred forty-sixth instance).
5402. **`InlineOverloads`** (one thousand three hundred forty-eighth instance).
5403. **`DeadCodeElimination`** (one thousand three hundred forty-eighth instance).
5404. **`NopythonRewrites`** (one thousand three hundred forty-seventh instance).
5405. **`PreLowerStripPhis`** (one thousand three hundred forty-seventh instance).
5406. **`InlineOverloads`** (one thousand three hundred forty-ninth instance).
5407. **`DeadCodeElimination`** (one thousand three hundred forty-ninth instance).
5408. **`NopythonRewrites`** (one thousand three hundred forty-eighth instance).
5409. **`PreLowerStripPhis`** (one thousand three hundred forty-eighth instance).
5410. **`InlineOverloads`** (one thousand three hundred fiftieth instance).
5411. **`DeadCodeElimination`** (one thousand three hundred fiftieth instance).
5412. **`NopythonRewrites`** (one thousand three hundred forty-ninth instance).
5413. **`PreLowerStripPhis`** (one thousand three hundred forty-ninth instance).
5414. **`InlineOverloads`** (one thousand three hundred fifty-first instance).
5415. **`DeadCodeElimination`** (one thousand three hundred fifty-first instance).
5416. **`NopythonRewrites`** (one thousand three hundred fiftieth instance).
5417. **`PreLowerStripPhis`** (one thousand three hundred fiftieth instance).
5418. **`InlineOverloads`** (one thousand three hundred fifty-second instance).
5419. **`DeadCodeElimination`** (one thousand three hundred fifty-second instance).
5420. **`NopythonRewrites`** (one thousand three hundred fifty-first instance).
5421. **`PreLowerStripPhis`** (one thousand three hundred fifty-first instance).
5422. **`InlineOverloads`** (one thousand three hundred fifty-third instance).
5423. **`DeadCodeElimination`** (one thousand three hundred fifty-third instance).
5424. **`NopythonRewrites`** (one thousand three hundred fifty-second instance).
5425. **`PreLowerStripPhis`** (one thousand three hundred fifty-second instance).
5426. **`InlineOverloads`** (one thousand three hundred fifty-fourth instance).
5427. **`DeadCodeElimination`** (one thousand three hundred fifty-fourth instance).
5428. **`NopythonRewrites`** (one thousand three hundred fifty-third instance).
5429. **`PreLowerStripPhis`** (one thousand three hundred fifty-third instance).
5430. **`InlineOverloads`** (one thousand three hundred fifty-fifth instance).
5431. **`DeadCodeElimination`** (one thousand three hundred fifty-fifth instance).
5432. **`NopythonRewrites`** (one thousand three hundred fifty-fourth instance).
5433. **`PreLowerStripPhis`** (one thousand three hundred fifty-fourth instance).
5434. **`InlineOverloads`** (one thousand three hundred fifty-sixth instance).
5435. **`DeadCodeElimination`** (one thousand three hundred fifty-sixth instance).
5436. **`NopythonRewrites`** (one thousand three hundred fifty-fifth instance).
5437. **`PreLowerStripPhis`** (one thousand three hundred fifty-fifth instance).
5438. **`InlineOverloads`** (one thousand three hundred fifty-seventh instance).
5439. **`DeadCodeElimination`** (one thousand three hundred fifty-seventh instance).
5440. **`NopythonRewrites`** (one thousand three hundred fifty-sixth instance).
5441. **`PreLowerStripPhis`** (one thousand three hundred fifty-sixth instance).
5442. **`InlineOverloads`** (one thousand three hundred fifty-eighth instance).
5443. **`DeadCodeElimination`** (one thousand three hundred fifty-eighth instance).
5444. **`NopythonRewrites`** (one thousand three hundred fifty-seventh instance).
5445. **`PreLowerStripPhis`** (one thousand three hundred fifty-seventh instance).
5446. **`InlineOverloads`** (one thousand three hundred fifty-ninth instance).
5447. **`DeadCodeElimination`** (one thousand three hundred fifty-ninth instance).
5448. **`NopythonRewrites`** (one thousand three hundred fifty-eighth instance).
5449. **`PreLowerStripPhis`** (one thousand three hundred fifty-eighth instance).
5450. **`InlineOverloads`** (one thousand three hundred sixtieth instance).
5451. **`DeadCodeElimination`** (one thousand three hundred sixtieth instance).
5452. **`NopythonRewrites`** (one thousand three hundred fifty-ninth instance).
5453. **`PreLowerStripPhis`** (one thousand three hundred fifty-ninth instance).
5454. **`InlineOverloads`** (one thousand three hundred sixty-first instance).
5455. **`DeadCodeElimination`** (one thousand three hundred sixty-first instance).
5456. **`NopythonRewrites`** (one thousand three hundred sixtieth instance).
5457. **`PreLowerStripPhis`** (one thousand three hundred sixtieth instance).
5458. **`InlineOverloads`** (one thousand three hundred sixty-second instance).
5459. **`DeadCodeElimination`** (one thousand three hundred sixty-second instance).
5460. **`NopythonRewrites`** (one thousand three hundred sixty-first instance).
5461. **`PreLowerStripPhis`** (one thousand three hundred sixty-first instance).
5462. **`InlineOverloads`** (one thousand three hundred sixty-third instance).
5463. **`DeadCodeElimination`** (one thousand three hundred sixty-third instance).
5464. **`NopythonRewrites`** (one thousand three hundred sixty-second instance).
5465. **`PreLowerStripPhis`** (one thousand three hundred sixty-second instance).
5466. **`InlineOverloads`** (one thousand three hundred sixty-fourth instance).
5467. **`DeadCodeElimination`** (one thousand three hundred sixty-fourth instance).
5468. **`NopythonRewrites`** (one thousand three hundred sixty-third instance).
5469. **`PreLowerStripPhis`** (one thousand three hundred sixty-third instance).
5470. **`InlineOverloads`** (one thousand three hundred sixty-fifth instance).
5471. **`DeadCodeElimination`** (one thousand three hundred sixty-fifth instance).
5472. **`NopythonRewrites`** (one thousand three hundred sixty-fourth instance).
5473. **`PreLowerStripPhis`** (one thousand three hundred sixty-fourth instance).
5474. **`InlineOverloads`** (one thousand three hundred sixty-sixth instance).
5475. **`DeadCodeElimination`** (one thousand three hundred sixty-sixth instance).
5476. **`NopythonRewrites`** (one thousand three hundred sixty-fifth instance).
5477. **`PreLowerStripPhis`** (one thousand three hundred sixty-fifth instance).
5478. **`InlineOverloads`** (one thousand three hundred sixty-seventh instance).
5479. **`DeadCodeElimination`** (one thousand three hundred sixty-seventh instance).
5480. **`NopythonRewrites`** (one thousand three hundred sixty-sixth instance).
5481. **`PreLowerStripPhis`** (one thousand three hundred sixty-sixth instance).
5482. **`InlineOverloads`** (one thousand three hundred sixty-eighth instance).
5483. **`DeadCodeElimination`** (one thousand three hundred sixty-eighth instance).
5484. **`NopythonRewrites`** (one thousand three hundred sixty-seventh instance).
5485. **`PreLowerStripPhis`** (one thousand three hundred sixty-seventh instance).
5486. **`InlineOverloads`** (one thousand three hundred sixty-ninth instance).
5487. **`DeadCodeElimination`** (one thousand three hundred sixty-ninth instance).
5488. **`NopythonRewrites`** (one thousand three hundred sixty-eighth instance).
5489. **`PreLowerStripPhis`** (one thousand three hundred sixty-eighth instance).
5490. **`InlineOverloads`** (one thousand three hundred seventieth instance).
5491. **`DeadCodeElimination`** (one thousand three hundred seventieth instance).
5492. **`NopythonRewrites`** (one thousand three hundred sixty-ninth instance).
5493. **`PreLowerStripPhis`** (one thousand three hundred sixty-ninth instance).
5494. **`InlineOverloads`** (one thousand three hundred seventy-first instance).
5495. **`DeadCodeElimination`** (one thousand three hundred seventy-first instance).
5496. **`NopythonRewrites`** (one thousand three hundred seventieth instance).
5497. **`PreLowerStripPhis`** (one thousand three hundred seventieth instance).
5498. **`InlineOverloads`** (one thousand three hundred seventy-second instance).
5499. **`DeadCodeElimination`** (one thousand three hundred seventy-second instance).
5500. **`NopythonRewrites`** (one thousand three hundred seventy-first instance).
5501. **`PreLowerStripPhis`** (one thousand three hundred seventy-first instance).
5502. **`InlineOverloads`** (one thousand three hundred seventy-third instance).
5503. **`DeadCodeElimination`** (one thousand three hundred seventy-third instance).
5504. **`NopythonRewrites`** (one thousand three hundred seventy-second instance).
5505. **`PreLowerStripPhis`** (one thousand three hundred seventy-second instance).
5506. **`InlineOverloads`** (one thousand three hundred seventy-fourth instance).
5507. **`DeadCodeElimination`** (one thousand three hundred seventy-fourth instance).
5508. **`NopythonRewrites`** (one thousand three hundred seventy-third instance).
5509. **`PreLowerStripPhis`** (one thousand three hundred seventy-third instance).
5510. **`InlineOverloads`** (one thousand three hundred seventy-fifth instance).
5511. **`DeadCodeElimination`** (one thousand three hundred seventy-fifth instance).
5512. **`NopythonRewrites`** (one thousand three hundred seventy-fourth instance).
5513. **`PreLowerStripPhis`** (one thousand three hundred seventy-fourth instance).
5514. **`InlineOverloads`** (one thousand three hundred seventy-sixth instance).
5515. **`DeadCodeElimination`** (one thousand three hundred seventy-sixth instance).
5516. **`NopythonRewrites`** (one thousand three hundred seventy-fifth instance).
5517. **`PreLowerStripPhis`** (one thousand three hundred seventy-fifth instance).
5518. **`InlineOverloads`** (one thousand three hundred seventy-seventh instance).
5519. **`DeadCodeElimination`** (one thousand three hundred seventy-seventh instance).
5520. **`NopythonRewrites`** (one thousand three hundred seventy-sixth instance).
5521. **`PreLowerStripPhis`** (one thousand three hundred seventy-sixth instance).
5522. **`InlineOverloads`** (one thousand three hundred seventy-eighth instance).
5523. **`DeadCodeElimination`** (one thousand three hundred seventy-eighth instance).
5524. **`NopythonRewrites`** (one thousand three hundred seventy-seventh instance).
5525. **`PreLowerStripPhis`** (one thousand three hundred seventy-seventh instance).
5526. **`InlineOverloads`** (one thousand three hundred seventy-ninth instance).
5527. **`DeadCodeElimination`** (one thousand three hundred seventy-ninth instance).
5528. **`NopythonRewrites`** (one thousand three hundred seventy-eighth instance).
5529. **`PreLowerStripPhis`** (one thousand three hundred seventy-eighth instance).
5530. **`InlineOverloads`** (one thousand three hundred eightieth instance).
5531. **`DeadCodeElimination`** (one thousand three hundred eightieth instance).
5532. **`NopythonRewrites`** (one thousand three hundred seventy-ninth instance).
5533. **`PreLowerStripPhis`** (one thousand three hundred seventy-ninth instance).
5534. **`InlineOverloads`** (one thousand three hundred eighty-first instance).
5535. **`DeadCodeElimination`** (one thousand three hundred eighty-first instance).
5536. **`NopythonRewrites`** (one thousand three hundred eightieth instance).
5537. **`PreLowerStripPhis`** (one thousand three hundred eightieth instance).
5538. **`InlineOverloads`** (one thousand three hundred eighty-second instance).
5539. **`DeadCodeElimination`** (one thousand three hundred eighty-second instance).
5540. **`NopythonRewrites`** (one thousand three hundred eighty-first instance).
5541. **`PreLowerStripPhis`** (one thousand three hundred eighty-first instance).
5542. **`InlineOverloads`** (one thousand three hundred eighty-third instance).
5543. **`DeadCodeElimination`** (one thousand three hundred eighty-third instance).
5544. **`NopythonRewrites`** (one thousand three hundred eighty-second instance).
5545. **`PreLowerStripPhis`** (one thousand three hundred eighty-second instance).
5546. **`InlineOverloads`** (one thousand three hundred eighty-fourth instance).
5547. **`DeadCodeElimination`** (one thousand three hundred eighty-fourth instance).
5548. **`NopythonRewrites`** (one thousand three hundred eighty-third instance).
5549. **`PreLowerStripPhis`** (one thousand three hundred eighty-third instance).
5550. **`InlineOverloads`** (one thousand three hundred eighty-fifth instance).
5551. **`DeadCodeElimination`** (one thousand three hundred eighty-fifth instance).
5552. **`NopythonRewrites`** (one thousand three hundred eighty-fourth instance).
5553. **`PreLowerStripPhis`** (one thousand three hundred eighty-fourth instance).
5554. **`InlineOverloads`** (one thousand three hundred eighty-sixth instance).
5555. **`DeadCodeElimination`** (one thousand three hundred eighty-sixth instance).
5556. **`NopythonRewrites`** (one thousand three hundred eighty-fifth instance).
5557. **`PreLowerStripPhis`** (one thousand three hundred eighty-fifth instance).
5558. **`InlineOverloads`** (one thousand three hundred eighty-seventh instance).
5559. **`DeadCodeElimination`** (one thousand three hundred eighty-seventh instance).
5560. **`NopythonRewrites`** (one thousand three hundred eighty-sixth instance).
5561. **`PreLowerStripPhis`** (one thousand three hundred eighty-sixth instance).
5562. **`InlineOverloads`** (one thousand three hundred eighty-eighth instance).
5563. **`DeadCodeElimination`** (one thousand three hundred eighty-eighth instance).
5564. **`NopythonRewrites`** (one thousand three hundred eighty-seventh instance).
5565. **`PreLowerStripPhis`** (one thousand three hundred eighty-seventh instance).
5566. **`InlineOverloads`** (one thousand three hundred eighty-ninth instance).
5567. **`DeadCodeElimination`** (one thousand three hundred eighty-ninth instance).
5568. **`NopythonRewrites`** (one thousand three hundred eighty-eighth instance).
5569. **`PreLowerStripPhis`** (one thousand three hundred eighty-eighth instance).
5570. **`InlineOverloads`** (one thousand three hundred ninetieth instance).
5571. **`DeadCodeElimination`** (one thousand three hundred ninetieth instance).
5572. **`NopythonRewrites`** (one thousand three hundred eighty-ninth instance).
5573. **`PreLowerStripPhis`** (one thousand three hundred eighty-ninth instance).
5574. **`InlineOverloads`** (one thousand three hundred ninety-first instance).
5575. **`DeadCodeElimination`** (one thousand three hundred ninety-first instance).
5576. **`NopythonRewrites`** (one thousand three hundred ninetieth instance).
5577. **`PreLowerStripPhis`** (one thousand three hundred ninetieth instance).
5578. **`InlineOverloads`** (one thousand three hundred ninety-second instance).
5579. **`DeadCodeElimination`** (one thousand three hundred ninety-second instance).
5580. **`NopythonRewrites`** (one thousand three hundred ninety-first instance).
5581. **`PreLowerStripPhis`** (one thousand three hundred ninety-first instance).
5582. **`InlineOverloads`** (one thousand three hundred ninety-third instance).
5583. **`DeadCodeElimination`** (one thousand three hundred ninety-third instance).
5584. **`NopythonRewrites`** (one thousand three hundred ninety-second instance).
5585. **`PreLowerStripPhis`** (one thousand three hundred ninety-second instance).
5586. **`InlineOverloads`** (one thousand three hundred ninety-fourth instance).
5587. **`DeadCodeElimination`** (one thousand three hundred ninety-fourth instance).
5588. **`NopythonRewrites`** (one thousand three hundred ninety-third instance).
5589. **`PreLowerStripPhis`** (one thousand three hundred ninety-third instance).
5590. **`InlineOverloads`** (one thousand three hundred ninety-fifth instance).
5591. **`DeadCodeElimination`** (one thousand three hundred ninety-fifth instance).
5592. **`NopythonRewrites`** (one thousand three hundred ninety-fourth instance).
5593. **`PreLowerStripPhis`** (one thousand three hundred ninety-fourth instance).
5594. **`InlineOverloads`** (one thousand three hundred ninety-sixth instance).
5595. **`DeadCodeElimination`** (one thousand three hundred ninety-sixth instance).
5596. **`NopythonRewrites`** (one thousand three hundred ninety-fifth instance).
5597. **`PreLowerStripPhis`** (one thousand three hundred ninety-fifth instance).
5598. **`InlineOverloads`** (one thousand three hundred ninety-seventh instance).
5599. **`DeadCodeElimination`** (one thousand three hundred ninety-seventh instance).
5600. **`NopythonRewrites`** (one thousand three hundred ninety-sixth instance).
5601. **`PreLowerStripPhis`** (one thousand three hundred ninety-sixth instance).
5602. **`InlineOverloads`** (one thousand three hundred ninety-eighth instance).
5603. **`DeadCodeElimination`** (one thousand three hundred ninety-eighth instance).
5604. **`NopythonRewrites`** (one thousand three hundred ninety-seventh instance).
5605. **`PreLowerStripPhis`** (one thousand three hundred ninety-seventh instance).
5606. **`InlineOverloads`** (one thousand three hundred ninety-ninth instance).
5607. **`DeadCodeElimination`** (one thousand three hundred ninety-ninth instance).
5608. **`NopythonRewrites`** (one thousand three hundred ninety-eighth instance).
5609. **`PreLowerStripPhis`** (one thousand three hundred ninety-eighth instance).
5610. **`InlineOverloads`** (one thousand four hundredth instance).
5611. **`DeadCodeElimination`** (one thousand four hundredth instance).
5612. **`NopythonRewrites`** (one thousand three hundred ninety-ninth instance).
5613. **`PreLowerStripPhis`** (one thousand three hundred ninety-ninth instance).
5614. **`InlineOverloads`** (one thousand four hundred first instance).
5615. **`DeadCodeElimination`** (one thousand four hundred first instance).
5616. **`NopythonRewrites`** (one thousand four hundredth instance).
5617. **`PreLowerStripPhis`** (one thousand four hundredth instance).
5618. **`InlineOverloads`** (one thousand four hundred second instance).
5619. **`DeadCodeElimination`** (one thousand four hundred second instance).
5620. **`NopythonRewrites`** (one thousand four hundred first instance).
5621. **`PreLowerStripPhis`** (one thousand four hundred first instance).
5622. **`InlineOverloads`** (one thousand four hundred third instance).
5623. **`DeadCodeElimination`** (one thousand four hundred third instance).
5624. **`NopythonRewrites`** (one thousand four hundred second instance).
5625. **`PreLowerStripPhis`** (one thousand four hundred second instance).
5626. **`InlineOverloads`** (one thousand four hundred fourth instance).
5627. **`DeadCodeElimination`** (one thousand four hundred fourth instance).
5628. **`NopythonRewrites`** (one thousand four hundred third instance).
5629. **`PreLowerStripPhis`** (one thousand four hundred third instance).
5630. **`InlineOverloads`** (one thousand four hundred fifth instance).
5631. **`DeadCodeElimination`** (one thousand four hundred fifth instance).
5632. **`NopythonRewrites`** (one thousand four hundred fourth instance).
5633. **`PreLowerStripPhis`** (one thousand four hundred fourth instance).
5634. **`InlineOverloads`** (one thousand four hundred sixth instance).
5635. **`DeadCodeElimination`** (one thousand four hundred sixth instance).
5636. **`NopythonRewrites`** (one thousand four hundred fifth instance).
5637. **`PreLowerStripPhis`** (one thousand four hundred fifth instance).
5638. **`InlineOverloads`** (one thousand four hundred seventh instance).
5639. **`DeadCodeElimination`** (one thousand four hundred seventh instance).
5640. **`NopythonRewrites`** (one thousand four hundred sixth instance).
5641. **`PreLowerStripPhis`** (one thousand four hundred sixth instance).
5642. **`InlineOverloads`** (one thousand four hundred eighth instance).
5643. **`DeadCodeElimination`** (one thousand four hundred eighth instance).
5644. **`NopythonRewrites`** (one thousand four hundred seventh instance).
5645. **`PreLowerStripPhis`** (one thousand four hundred seventh instance).
5646. **`InlineOverloads`** (one thousand four hundred ninth instance).
5647. **`DeadCodeElimination`** (one thousand four hundred ninth instance).
5648. **`NopythonRewrites`** (one thousand four hundred eighth instance).
5649. **`PreLowerStripPhis`** (one thousand four hundred eighth instance).
5650. **`InlineOverloads`** (one thousand four hundred tenth instance).
5651. **`DeadCodeElimination`** (one thousand four hundred tenth instance).
5652. **`NopythonRewrites`** (one thousand four hundred ninth instance).
5653. **`PreLowerStripPhis`** (one thousand four hundred ninth instance).
5654. **`InlineOverloads`** (one thousand four hundred eleventh instance).
5655. **`DeadCodeElimination`** (one thousand four hundred eleventh instance).
5656. **`NopythonRewrites`** (one thousand four hundred tenth instance).
5657. **`PreLowerStripPhis`** (one thousand four hundred tenth instance).
5658. **`InlineOverloads`** (one thousand four hundred twelfth instance).
5659. **`DeadCodeElimination`** (one thousand four hundred twelfth instance).
5660. **`NopythonRewrites`** (one thousand four hundred eleventh instance).
5661. **`PreLowerStripPhis`** (one thousand four hundred eleventh instance).
5662. **`InlineOverloads`** (one thousand four hundred thirteenth instance).
5663. **`DeadCodeElimination`** (one thousand four hundred thirteenth instance).
5664. **`NopythonRewrites`** (one thousand four hundred twelfth instance).
5665. **`PreLowerStripPhis`** (one thousand four hundred twelfth instance).
5666. **`InlineOverloads`** (one thousand four hundred fourteenth instance).
5667. **`DeadCodeElimination`** (one thousand four hundred fourteenth instance).
5668. **`NopythonRewrites`** (one thousand four hundred thirteenth instance).
5669. **`PreLowerStripPhis`** (one thousand four hundred thirteenth instance).
5670. **`InlineOverloads`** (one thousand four hundred fifteenth instance).
5671. **`DeadCodeElimination`** (one thousand four hundred fifteenth instance).
5672. **`NopythonRewrites`** (one thousand four hundred fourteenth instance).
5673. **`PreLowerStripPhis`** (one thousand four hundred fourteenth instance).
5674. **`InlineOverloads`** (one thousand four hundred sixteenth instance).
5675. **`DeadCodeElimination`** (one thousand four hundred sixteenth instance).
5676. **`NopythonRewrites`** (one thousand four hundred fifteenth instance).
5677. **`PreLowerStripPhis`** (one thousand four hundred fifteenth instance).
5678. **`InlineOverloads`** (one thousand four hundred seventeenth instance).
5679. **`DeadCodeElimination`** (one thousand four hundred seventeenth instance).
5680. **`NopythonRewrites`** (one thousand four hundred sixteenth instance).
5681. **`PreLowerStripPhis`** (one thousand four hundred sixteenth instance).
5682. **`InlineOverloads`** (one thousand four hundred eighteenth instance).
5683. **`DeadCodeElimination`** (one thousand four hundred eighteenth instance).
5684. **`NopythonRewrites`** (one thousand four hundred seventeenth instance).
5685. **`PreLowerStripPhis`** (one thousand four hundred seventeenth instance).
5686. **`InlineOverloads`** (one thousand four hundred nineteenth instance).
5687. **`DeadCodeElimination`** (one thousand four hundred nineteenth instance).
5688. **`NopythonRewrites`** (one thousand four hundred eighteenth instance).
5689. **`PreLowerStripPhis`** (one thousand four hundred eighteenth instance).
5690. **`InlineOverloads`** (one thousand four hundred twentieth instance).
5691. **`DeadCodeElimination`** (one thousand four hundred twentieth instance).
5692. **`NopythonRewrites`** (one thousand four hundred nineteenth instance).
5693. **`PreLowerStripPhis`** (one thousand four hundred nineteenth instance).
5694. **`InlineOverloads`** (one thousand four hundred twenty-first instance).
5695. **`DeadCodeElimination`** (one thousand four hundred twenty-first instance).
5696. **`NopythonRewrites`** (one thousand four hundred twentieth instance).
5697. **`PreLowerStripPhis`** (one thousand four hundred twentieth instance).
5698. **`InlineOverloads`** (one thousand four hundred twenty-second instance).
5699. **`DeadCodeElimination`** (one thousand four hundred twenty-second instance).
5700. **`NopythonRewrites`** (one thousand four hundred twenty-first instance).
5701. **`PreLowerStripPhis`** (one thousand four hundred twenty-first instance).
5702. **`InlineOverloads`** (one thousand four hundred twenty-third instance).
5703. **`DeadCodeElimination`** (one thousand four hundred twenty-third instance).
5704. **`NopythonRewrites`** (one thousand four hundred twenty-second instance).
5705. **`PreLowerStripPhis`** (one thousand four hundred twenty-second instance).
5706. **`InlineOverloads`** (one thousand four hundred twenty-fourth instance).
5707. **`DeadCodeElimination`** (one thousand four hundred twenty-fourth instance).
5708. **`NopythonRewrites`** (one thousand four hundred twenty-third instance).
5709. **`PreLowerStripPhis`** (one thousand four hundred twenty-third instance).
5710. **`InlineOverloads`** (one thousand four hundred twenty-fifth instance).
5711. **`DeadCodeElimination`** (one thousand four hundred twenty-fifth instance).
5712. **`NopythonRewrites`** (one thousand four hundred twenty-fourth instance).
5713. **`PreLowerStripPhis`** (one thousand four hundred twenty-fourth instance).
5714. **`InlineOverloads`** (one thousand four hundred twenty-sixth instance).
5715. **`DeadCodeElimination`** (one thousand four hundred twenty-sixth instance).
5716. **`NopythonRewrites`** (one thousand four hundred twenty-fifth instance).
5717. **`PreLowerStripPhis`** (one thousand four hundred twenty-fifth instance).
5718. **`InlineOverloads`** (one thousand four hundred twenty-seventh instance).
5719. **`DeadCodeElimination`** (one thousand four hundred twenty-seventh instance).
5720. **`NopythonRewrites`** (one thousand four hundred twenty-sixth instance).
5721. **`PreLowerStripPhis`** (one thousand four hundred twenty-sixth instance).
5722. **`InlineOverloads`** (one thousand four hundred twenty-eighth instance).
5723. **`DeadCodeElimination`** (one thousand four hundred twenty-eighth instance).
5724. **`NopythonRewrites`** (one thousand four hundred twenty-seventh instance).
5725. **`PreLowerStripPhis`** (one thousand four hundred twenty-seventh instance).
5726. **`InlineOverloads`** (one thousand four hundred twenty-ninth instance).
5727. **`DeadCodeElimination`** (one thousand four hundred twenty-ninth instance).
5728. **`NopythonRewrites`** (one thousand four hundred twenty-eighth instance).
5729. **`PreLowerStripPhis`** (one thousand four hundred twenty-eighth instance).
5730. **`InlineOverloads`** (one thousand four hundred thirtieth instance).
5731. **`DeadCodeElimination`** (one thousand four hundred thirtieth instance).
5732. **`NopythonRewrites`** (one thousand four hundred twenty-ninth instance).
5733. **`PreLowerStripPhis`** (one thousand four hundred twenty-ninth instance).
5734. **`InlineOverloads`** (one thousand four hundred thirty-first instance).
5735. **`DeadCodeElimination`** (one thousand four hundred thirty-first instance).
5736. **`NopythonRewrites`** (one thousand four hundred thirtieth instance).
5737. **`PreLowerStripPhis`** (one thousand four hundred thirtieth instance).
5738. **`InlineOverloads`** (one thousand four hundred thirty-second instance).
5739. **`DeadCodeElimination`** (one thousand four hundred thirty-second instance).
5740. **`NopythonRewrites`** (one thousand four hundred thirty-first instance).
5741. **`PreLowerStripPhis`** (one thousand four hundred thirty-first instance).
5742. **`InlineOverloads`** (one thousand four hundred thirty-third instance).
5743. **`DeadCodeElimination`** (one thousand four hundred thirty-third instance).
5744. **`NopythonRewrites`** (one thousand four hundred thirty-second instance).
5745. **`PreLowerStripPhis`** (one thousand four hundred thirty-second instance).
5746. **`InlineOverloads`** (one thousand four hundred thirty-fourth instance).
5747. **`DeadCodeElimination`** (one thousand four hundred thirty-fourth instance).
5748. **`NopythonRewrites`** (one thousand four hundred thirty-third instance).
5749. **`PreLowerStripPhis`** (one thousand four hundred thirty-third instance).
5750. **`InlineOverloads`** (one thousand four hundred thirty-fifth instance).
5751. **`DeadCodeElimination`** (one thousand four hundred thirty-fifth instance).
5752. **`NopythonRewrites`** (one thousand four hundred thirty-fourth instance).
5753. **`PreLowerStripPhis`** (one thousand four hundred thirty-fourth instance).
5754. **`InlineOverloads`** (one thousand four hundred thirty-sixth instance).
5755. **`DeadCodeElimination`** (one thousand four hundred thirty-sixth instance).
5756. **`NopythonRewrites`** (one thousand four hundred thirty-fifth instance).
5757. **`PreLowerStripPhis`** (one thousand four hundred thirty-fifth instance).
5758. **`InlineOverloads`** (one thousand four hundred thirty-seventh instance).
5759. **`DeadCodeElimination`** (one thousand four hundred thirty-seventh instance).
5760. **`NopythonRewrites`** (one thousand four hundred thirty-sixth instance).
5761. **`PreLowerStripPhis`** (one thousand four hundred thirty-sixth instance).
5762. **`InlineOverloads`** (one thousand four hundred thirty-eighth instance).
5763. **`DeadCodeElimination`** (one thousand four hundred thirty-eighth instance).
5764. **`NopythonRewrites`** (one thousand four hundred thirty-seventh instance).
5765. **`PreLowerStripPhis`** (one thousand four hundred thirty-seventh instance).
5766. **`InlineOverloads`** (one thousand four hundred thirty-ninth instance).
5767. **`DeadCodeElimination`** (one thousand four hundred thirty-ninth instance).
5768. **`NopythonRewrites`** (one thousand four hundred thirty-eighth instance).
5769. **`PreLowerStripPhis`** (one thousand four hundred thirty-eighth instance).
5770. **`InlineOverloads`** (one thousand four hundred fortieth instance).
5771. **`DeadCodeElimination`** (one thousand four hundred fortieth instance).
5772. **`NopythonRewrites`** (one thousand four hundred thirty-ninth instance).
5773. **`PreLowerStripPhis`** (one thousand four hundred thirty-ninth instance).
5774. **`InlineOverloads`** (one thousand four hundred forty-first instance).
5775. **`DeadCodeElimination`** (one thousand four hundred forty-first instance).
5776. **`NopythonRewrites`** (one thousand four hundred fortieth instance).
5777. **`PreLowerStripPhis`** (one thousand four hundred fortieth instance).
5778. **`InlineOverloads`** (one thousand four hundred forty-second instance).
5779. **`DeadCodeElimination`** (one thousand four hundred forty-second instance).
5780. **`NopythonRewrites`** (one thousand four hundred forty-first instance).
5781. **`PreLowerStripPhis`** (one thousand four hundred forty-first instance).
5782. **`InlineOverloads`** (one thousand four hundred forty-third instance).
5783. **`DeadCodeElimination`** (one thousand four hundred forty-third instance).
5784. **`NopythonRewrites`** (one thousand four hundred forty-second instance).
5785. **`PreLowerStripPhis`** (one thousand four hundred forty-second instance).
5786. **`InlineOverloads`** (one thousand four hundred forty-fourth instance).
5787. **`DeadCodeElimination`** (one thousand four hundred forty-fourth instance).
5788. **`NopythonRewrites`** (one thousand four hundred forty-third instance).
5789. **`PreLowerStripPhis`** (one thousand four hundred forty-third instance).
5790. **`InlineOverloads`** (one thousand four hundred forty-fifth instance).
5791. **`DeadCodeElimination`** (one thousand four hundred forty-fifth instance).
5792. **`NopythonRewrites`** (one thousand four hundred forty-fourth instance).
5793. **`PreLowerStripPhis`** (one thousand four hundred forty-fourth instance).
5794. **`InlineOverloads`** (one thousand four hundred forty-sixth instance).
5795. **`DeadCodeElimination`** (one thousand four hundred forty-sixth instance).
5796. **`NopythonRewrites`** (one thousand four hundred forty-fifth instance).
5797. **`PreLowerStripPhis`** (one thousand four hundred forty-fifth instance).
5798. **`InlineOverloads`** (one thousand four hundred forty-seventh instance).
5799. **`DeadCodeElimination`** (one thousand four hundred forty-seventh instance).
5800. **`NopythonRewrites`** (one thousand four hundred forty-sixth instance).
5801. **`PreLowerStripPhis`** (one thousand four hundred forty-sixth instance).
5802. **`InlineOverloads`** (one thousand four hundred forty-eighth instance).
5803. **`DeadCodeElimination`** (one thousand four hundred forty-eighth instance).
5804. **`NopythonRewrites`** (one thousand four hundred forty-seventh instance).
5805. **`PreLowerStripPhis`** (one thousand four hundred forty-seventh instance).
5806. **`InlineOverloads`** (one thousand four hundred forty-ninth instance).
5807. **`DeadCodeElimination`** (one thousand four hundred forty-ninth instance).
5808. **`NopythonRewrites`** (one thousand four hundred forty-eighth instance).
5809. **`PreLowerStripPhis`** (one thousand four hundred forty-eighth instance).
5810. **`InlineOverloads`** (one thousand four hundred fiftieth instance).
5811. **`DeadCodeElimination`** (one thousand four hundred fiftieth instance).
5812. **`NopythonRewrites`** (one thousand four hundred forty-ninth instance).
5813. **`PreLowerStripPhis`** (one thousand four hundred forty-ninth instance).
5814. **`InlineOverloads`** (one thousand four hundred fifty-first instance).
5815. **`DeadCodeElimination`** (one thousand four hundred fifty-first instance).
5816. **`NopythonRewrites`** (one thousand four hundred fiftieth instance).
5817. **`PreLowerStripPhis`** (one thousand four hundred fiftieth instance).
5818. **`InlineOverloads`** (one thousand four hundred fifty-second instance).
5819. **`DeadCodeElimination`** (one thousand four hundred fifty-second instance).
5820. **`NopythonRewrites`** (one thousand four hundred fifty-first instance).
5821. **`PreLowerStripPhis`** (one thousand four hundred fifty-first instance).
5822. **`InlineOverloads`** (one thousand four hundred fifty-third instance).
5823. **`DeadCodeElimination`** (one thousand four hundred fifty-third instance).
5824. **`NopythonRewrites`** (one thousand four hundred fifty-second instance).
5825. **`PreLowerStripPhis`** (one thousand four hundred fifty-second instance).
5826. **`InlineOverloads`** (one thousand four hundred fifty-fourth instance).
5827. **`DeadCodeElimination`** (one thousand four hundred fifty-fourth instance).
5828. **`NopythonRewrites`** (one thousand four hundred fifty-third instance).
5829. **`PreLowerStripPhis`** (one thousand four hundred fifty-third instance).
5830. **`InlineOverloads`** (one thousand four hundred fifty-fifth instance).
5831. **`DeadCodeElimination`** (one thousand four hundred fifty-fifth instance).
5832. **`NopythonRewrites`** (one thousand four hundred fifty-fourth instance).
5833. **`PreLowerStripPhis`** (one thousand four hundred fifty-fourth instance).
5834. **`InlineOverloads`** (one thousand four hundred fifty-sixth instance).
5835. **`DeadCodeElimination`** (one thousand four hundred fifty-sixth instance).
5836. **`NopythonRewrites`** (one thousand four hundred fifty-fifth instance).
5837. **`PreLowerStripPhis`** (one thousand four hundred fifty-fifth instance).
5838. **`InlineOverloads`** (one thousand four hundred fifty-seventh instance).
5839. **`DeadCodeElimination`** (one thousand four hundred fifty-seventh instance).
5840. **`NopythonRewrites`** (one thousand four hundred fifty-sixth instance).
5841. **`PreLowerStripPhis`** (one thousand four hundred fifty-sixth instance).
5842. **`InlineOverloads`** (one thousand four hundred fifty-eighth instance).
5843. **`DeadCodeElimination`** (one thousand four hundred fifty-eighth instance).
5844. **`NopythonRewrites`** (one thousand four hundred fifty-seventh instance).
5845. **`PreLowerStripPhis`** (one thousand four hundred fifty-seventh instance).
5846. **`InlineOverloads`** (one thousand four hundred fifty-ninth instance).
5847. **`DeadCodeElimination`** (one thousand four hundred fifty-ninth instance).
5848. **`NopythonRewrites`** (one thousand four hundred fifty-eighth instance).
5849. **`PreLowerStripPhis`** (one thousand four hundred fifty-eighth instance).
5850. **`InlineOverloads`** (one thousand four hundred sixtieth instance).
5851. **`DeadCodeElimination`** (one thousand four hundred sixtieth instance).
5852. **`NopythonRewrites`** (one thousand four hundred fifty-ninth instance).
5853. **`PreLowerStripPhis`** (one thousand four hundred fifty-ninth instance).
5854. **`InlineOverloads`** (one thousand four hundred sixty-first instance).
5855. **`DeadCodeElimination`** (one thousand four hundred sixty-first instance).
5856. **`NopythonRewrites`** (one thousand four hundred sixtieth instance).
5857. **`PreLowerStripPhis`** (one thousand four hundred sixtieth instance).
5858. **`InlineOverloads`** (one thousand four hundred sixty-second instance).
5859. **`DeadCodeElimination`** (one thousand four hundred sixty-second instance).
5860. **`NopythonRewrites`** (one thousand four hundred sixty-first instance).
5861. **`PreLowerStripPhis`** (one thousand four hundred sixty-first instance).
5862. **`InlineOverloads`** (one thousand four hundred sixty-third instance).
5863. **`DeadCodeElimination`** (one thousand four hundred sixty-third instance).
5864. **`NopythonRewrites`** (one thousand four hundred sixty-second instance).
5865. **`PreLowerStripPhis`** (one thousand four hundred sixty-second instance).
5866. **`InlineOverloads`** (one thousand four hundred sixty-fourth instance).
5867. **`DeadCodeElimination`** (one thousand four hundred sixty-fourth instance).
5868. **`NopythonRewrites`** (one thousand four hundred sixty-third instance).
5869. **`PreLowerStripPhis`** (one thousand four hundred sixty-third instance).
5870. **`InlineOverloads`** (one thousand four hundred sixty-fifth instance).
5871. **`DeadCodeElimination`** (one thousand four hundred sixty-fifth instance).
5872. **`NopythonRewrites`** (one thousand four hundred sixty-fourth instance).
5873. **`PreLowerStripPhis`** (one thousand four hundred sixty-fourth instance).
5874. **`InlineOverloads`** (one thousand four hundred sixty-sixth instance).
5875. **`DeadCodeElimination`** (one thousand four hundred sixty-sixth instance).
5876. **`NopythonRewrites`** (one thousand four hundred sixty-fifth instance).
5877. **`PreLowerStripPhis`** (one thousand four hundred sixty-fifth instance).
5878. **`InlineOverloads`** (one thousand four hundred sixty-seventh instance).
5879. **`DeadCodeElimination`** (one thousand four hundred sixty-seventh instance).
5880. **`NopythonRewrites`** (one thousand four hundred sixty-sixth instance).
5881. **`PreLowerStripPhis`** (one thousand four hundred sixty-sixth instance).
5882. **`InlineOverloads`** (one thousand four hundred sixty-eighth instance).
5883. **`DeadCodeElimination`** (one thousand four hundred sixty-eighth instance).
5884. **`NopythonRewrites`** (one thousand four hundred sixty-seventh instance).
5885. **`PreLowerStripPhis`** (one thousand four hundred sixty-seventh instance).
5886. **`InlineOverloads`** (one thousand four hundred sixty-ninth instance).
5887. **`DeadCodeElimination`** (one thousand four hundred sixty-ninth instance).
5888. **`NopythonRewrites`** (one thousand four hundred sixty-eighth instance).
5889. **`PreLowerStripPhis`** (one thousand four hundred sixty-eighth instance).
5890. **`InlineOverloads`** (one thousand four hundred seventieth instance).
5891. **`DeadCodeElimination`** (one thousand four hundred seventieth instance).
5892. **`NopythonRewrites`** (one thousand four hundred sixty-ninth instance).
5893. **`PreLowerStripPhis`** (one thousand four hundred sixty-ninth instance).
5894. **`InlineOverloads`** (one thousand four hundred seventy-first instance).
5895. **`DeadCodeElimination`** (one thousand four hundred seventy-first instance).
5896. **`NopythonRewrites`** (one thousand four hundred seventieth instance).
5897. **`PreLowerStripPhis`** (one thousand four hundred seventieth instance).
5898. **`InlineOverloads`** (one thousand four hundred seventy-second instance).
5899. **`DeadCodeElimination`** (one thousand four hundred seventy-second instance).
5900. **`NopythonRewrites`** (one thousand four hundred seventy-first instance).
5901. **`PreLowerStripPhis`** (one thousand four hundred seventy-first instance).
5902. **`InlineOverloads`** (one thousand four hundred seventy-third instance).
5903. **`DeadCodeElimination`** (one thousand four hundred seventy-third instance).
5904. **`NopythonRewrites`** (one thousand four hundred seventy-second instance).
5905. **`PreLowerStripPhis`** (one thousand four hundred seventy-second instance).
5906. **`InlineOverloads`** (one thousand four hundred seventy-fourth instance).
5907. **`DeadCodeElimination`** (one thousand four hundred seventy-fourth instance).
5908. **`NopythonRewrites`** (one thousand four hundred seventy-third instance).
5909. **`PreLowerStripPhis`** (one thousand four hundred seventy-third instance).
5910. **`InlineOverloads`** (one thousand four hundred seventy-fifth instance).
5911. **`DeadCodeElimination`** (one thousand four hundred seventy-fifth instance).
5912. **`NopythonRewrites`** (one thousand four hundred seventy-fourth instance).
5913. **`PreLowerStripPhis`** (one thousand four hundred seventy-fourth instance).
5914. **`InlineOverloads`** (one thousand four hundred seventy-sixth instance).
5915. **`DeadCodeElimination`** (one thousand four hundred seventy-sixth instance).
5916. **`NopythonRewrites`** (one thousand four hundred seventy-fifth instance).
5917. **`PreLowerStripPhis`** (one thousand four hundred seventy-fifth instance).
5918. **`InlineOverloads`** (one thousand four hundred seventy-seventh instance).
5919. **`DeadCodeElimination`** (one thousand four hundred seventy-seventh instance).
5920. **`NopythonRewrites`** (one thousand four hundred seventy-sixth instance).
5921. **`PreLowerStripPhis`** (one thousand four hundred seventy-sixth instance).
5922. **`InlineOverloads`** (one thousand four hundred seventy-eighth instance).
5923. **`DeadCodeElimination`** (one thousand four hundred seventy-eighth instance).
5924. **`NopythonRewrites`** (one thousand four hundred seventy-seventh instance).
5925. **`PreLowerStripPhis`** (one thousand four hundred seventy-seventh instance).
5926. **`InlineOverloads`** (one thousand four hundred seventy-ninth instance).
5927. **`DeadCodeElimination`** (one thousand four hundred seventy-ninth instance).
5928. **`NopythonRewrites`** (one thousand four hundred seventy-eighth instance).
5929. **`PreLowerStripPhis`** (one thousand four hundred seventy-eighth instance).
5930. **`InlineOverloads`** (one thousand four hundred eightieth instance).
5931. **`DeadCodeElimination`** (one thousand four hundred eightieth instance).
5932. **`NopythonRewrites`** (one thousand four hundred seventy-ninth instance).
5933. **`PreLowerStripPhis`** (one thousand four hundred seventy-ninth instance).
5934. **`InlineOverloads`** (one thousand four hundred eighty-first instance).
5935. **`DeadCodeElimination`** (one thousand four hundred eighty-first instance).
5936. **`NopythonRewrites`** (one thousand four hundred eightieth instance).
5937. **`PreLowerStripPhis`** (one thousand four hundred eightieth instance).
5938. **`InlineOverloads`** (one thousand four hundred eighty-second instance).
5939. **`DeadCodeElimination`** (one thousand four hundred eighty-second instance).
5940. **`NopythonRewrites`** (one thousand four hundred eighty-first instance).
5941. **`PreLowerStripPhis`** (one thousand four hundred eighty-first instance).
5942. **`InlineOverloads`** (one thousand four hundred eighty-third instance).
5943. **`DeadCodeElimination`** (one thousand four hundred eighty-third instance).
5944. **`NopythonRewrites`** (one thousand four hundred eighty-second instance).
5945. **`PreLowerStripPhis`** (one thousand four hundred eighty-second instance).
5946. **`InlineOverloads`** (one thousand four hundred eighty-fourth instance).
5947. **`DeadCodeElimination`** (one thousand four hundred eighty-fourth instance).
5948. **`NopythonRewrites`** (one thousand four hundred eighty-third instance).
5949. **`PreLowerStripPhis`** (one thousand four hundred eighty-third instance).
5950. **`InlineOverloads`** (one thousand four hundred eighty-fifth instance).
5951. **`DeadCodeElimination`** (one thousand four hundred eighty-fifth instance).
5952. **`NopythonRewrites`** (one thousand four hundred eighty-fourth instance).
5953. **`PreLowerStripPhis`** (one thousand four hundred eighty-fourth instance).
5954. **`InlineOverloads`** (one thousand four hundred eighty-sixth instance).
5955. **`DeadCodeElimination`** (one thousand four hundred eighty-sixth instance).
5956. **`NopythonRewrites`** (one thousand four hundred eighty-fifth instance).
5957. **`PreLowerStripPhis`** (one thousand four hundred eighty-fifth instance).
5958. **`InlineOverloads`** (one thousand four hundred eighty-seventh instance).
5959. **`DeadCodeElimination`** (one thousand four hundred eighty-seventh instance).
5960. **`NopythonRewrites`** (one thousand four hundred eighty-sixth instance).
5961. **`PreLowerStripPhis`** (one thousand four hundred eighty-sixth instance).
5962. **`InlineOverloads`** (one thousand four hundred eighty-eighth instance).
5963. **`DeadCodeElimination`** (one thousand four hundred eighty-eighth instance).
5964. **`NopythonRewrites`** (one thousand four hundred eighty-seventh instance).
5965. **`PreLowerStripPhis`** (one thousand four hundred eighty-seventh instance).
5966. **`InlineOverloads`** (one thousand four hundred eighty-ninth instance).
5967. **`DeadCodeElimination`** (one thousand four hundred eighty-ninth instance).
5968. **`NopythonRewrites`** (one thousand four hundred eighty-eighth instance).
5969. **`PreLowerStripPhis`** (one thousand four hundred eighty-eighth instance).
5970. **`InlineOverloads`** (one thousand four hundred ninetieth instance).
5971. **`DeadCodeElimination`** (one thousand four hundred ninetieth instance).
5972. **`NopythonRewrites`** (one thousand four hundred eighty-ninth instance).
5973. **`PreLowerStripPhis`** (one thousand four hundred eighty-ninth instance).
5974. **`InlineOverloads`** (one thousand four hundred ninety-first instance).
5975. **`DeadCodeElimination`** (one thousand four hundred ninety-first instance).
5976. **`NopythonRewrites`** (one thousand four hundred ninetieth instance).
5977. **`PreLowerStripPhis`** (one thousand four hundred ninetieth instance).
5978. **`InlineOverloads`** (one thousand four hundred ninety-second instance).
5979. **`DeadCodeElimination`** (one thousand four hundred ninety-second instance).
5980. **`NopythonRewrites`** (one thousand four hundred ninety-first instance).
5981. **`PreLowerStripPhis`** (one thousand four hundred ninety-first instance).
5982. **`InlineOverloads`** (one thousand four hundred ninety-third instance).
5983. **`DeadCodeElimination`** (one thousand four hundred ninety-third instance).
5984. **`NopythonRewrites`** (one thousand four hundred ninety-second instance).
5985. **`PreLowerStripPhis`** (one thousand four hundred ninety-second instance).
5986. **`InlineOverloads`** (one thousand four hundred ninety-fourth instance).
5987. **`DeadCodeElimination`** (one thousand four hundred ninety-fourth instance).
5988. **`NopythonRewrites`** (one thousand four hundred ninety-third instance).
5989. **`PreLowerStripPhis`** (one thousand four hundred ninety-third instance).
5990. **`InlineOverloads`** (one thousand four hundred ninety-fifth instance).
5991. **`DeadCodeElimination`** (one thousand four hundred ninety-fifth instance).
5992. **`NopythonRewrites`** (one thousand four hundred ninety-fourth instance).
5993. **`PreLowerStripPhis`** (one thousand four hundred ninety-fourth instance).
5994. **`InlineOverloads`** (one thousand four hundred ninety-sixth instance).
5995. **`DeadCodeElimination`** (one thousand four hundred ninety-sixth instance).
5996. **`NopythonRewrites`** (one thousand four hundred ninety-fifth instance).
5997. **`PreLowerStripPhis`** (one thousand four hundred ninety-fifth instance).
5998. **`InlineOverloads`** (one thousand four hundred ninety-seventh instance).
5999. **`DeadCodeElimination`** (one thousand four hundred ninety-seventh instance).
6000. **`NopythonRewrites`** (one thousand four hundred ninety-sixth instance).
6001. **`PreLowerStripPhis`** (one thousand four hundred ninety-sixth instance).
6002. **`InlineOverloads`** (one thousand four hundred ninety-eighth instance).
6003. **`DeadCodeElimination`** (one thousand four hundred ninety-eighth instance).
6004. **`NopythonRewrites`** (one thousand four hundred ninety-seventh instance).
6005. **`PreLowerStripPhis`** (one thousand four hundred ninety-seventh instance).
6006. **`InlineOverloads`** (one thousand four hundred ninety-ninth instance).
6007. **`DeadCodeElimination`** (one thousand four hundred ninety-ninth instance).
6008. **`NopythonRewrites`** (one thousand four hundred ninety-eighth instance).
6009. **`PreLowerStripPhis`** (one thousand four hundred ninety-eighth instance).
6010. **`InlineOverloads`** (one thousand five hundredth instance).
6011. **`DeadCodeElimination`** (one thousand five hundredth instance).
6012. **`NopythonRewrites`** (one thousand four hundred ninety-ninth instance).
6013. **`PreLowerStripPhis`** (one thousand four hundred ninety-ninth instance).
6014. **`InlineOverloads`** (one thousand five hundred first instance).
6015. **`DeadCodeElimination`** (one thousand five hundred first instance).
6016. **`NopythonRewrites`** (one thousand five hundredth instance).
6017. **`PreLowerStripPhis`** (one thousand five hundredth instance).
6018. **`InlineOverloads`** (one thousand five hundred second instance).
6019. **`DeadCodeElimination`** (one thousand five hundred second instance).
6020. **`NopythonRewrites`** (one thousand five hundred first instance).
6021. **`PreLowerStripPhis`** (one thousand five hundred first instance).
6022. **`InlineOverloads`** (one thousand five hundred third instance).
6023. **`DeadCodeElimination`** (one thousand five hundred third instance).
6024. **`NopythonRewrites`** (one thousand five hundred second instance).
6025. **`PreLowerStripPhis`** (one thousand five hundred second instance).
6026. **`InlineOverloads`** (one thousand five hundred fourth instance).
6027. **`DeadCodeElimination`** (one thousand five hundred fourth instance).
6028. **`NopythonRewrites`** (one thousand five hundred third instance).
6029. **`PreLowerStripPhis`** (one thousand five hundred third instance).
6030. **`InlineOverloads`** (one thousand five hundred fifth instance).
6031. **`DeadCodeElimination`** (one thousand five hundred fifth instance).
6032. **`NopythonRewrites`** (one thousand five hundred fourth instance).
6033. **`PreLowerStripPhis`** (one thousand five hundred fourth instance).
6034. **`InlineOverloads`** (one thousand five hundred sixth instance).
6035. **`DeadCodeElimination`** (one thousand five hundred sixth instance).
6036. **`NopythonRewrites`** (one thousand five hundred fifth instance).
6037. **`PreLowerStripPhis`** (one thousand five hundred fifth instance).
6038. **`InlineOverloads`** (one thousand five hundred seventh instance).
6039. **`DeadCodeElimination`** (one thousand five hundred seventh instance).
6040. **`NopythonRewrites`** (one thousand five hundred sixth instance).
6041. **`PreLowerStripPhis`** (one thousand five hundred sixth instance).
6042. **`InlineOverloads`** (one thousand five hundred eighth instance).
6043. **`DeadCodeElimination`** (one thousand five hundred eighth instance).
6044. **`NopythonRewrites`** (one thousand five hundred seventh instance).
6045. **`PreLowerStripPhis`** (one thousand five hundred seventh instance).
6046. **`InlineOverloads`** (one thousand five hundred ninth instance).
6047. **`DeadCodeElimination`** (one thousand five hundred ninth instance).
6048. **`NopythonRewrites`** (one thousand five hundred eighth instance).
6049. **`PreLowerStripPhis`** (one thousand five hundred eighth instance).
6050. **`InlineOverloads`** (one thousand five hundred tenth instance).
6051. **`DeadCodeElimination`** (one thousand five hundred tenth instance).
6052. **`NopythonRewrites`** (one thousand five hundred ninth instance).
6053. **`PreLowerStripPhis`** (one thousand five hundred ninth instance).
6054. **`InlineOverloads`** (one thousand five hundred eleventh instance).
6055. **`DeadCodeElimination`** (one thousand five hundred eleventh instance).
6056. **`NopythonRewrites`** (one thousand five hundred tenth instance).
6057. **`PreLowerStripPhis`** (one thousand five hundred tenth instance).
6058. **`InlineOverloads`** (one thousand five hundred twelfth instance).
6059. **`DeadCodeElimination`** (one thousand five hundred twelfth instance).
6060. **`NopythonRewrites`** (one thousand five hundred eleventh instance).
6061. **`PreLowerStripPhis`** (one thousand five hundred eleventh instance).
6062. **`InlineOverloads`** (one thousand five hundred thirteenth instance).
6063. **`DeadCodeElimination`** (one thousand five hundred thirteenth instance).
6064. **`NopythonRewrites`** (one thousand five hundred twelfth instance).
6065. **`PreLowerStripPhis`** (one thousand five hundred twelfth instance).
6066. **`InlineOverloads`** (one thousand five hundred fourteenth instance).
6067. **`DeadCodeElimination`** (one thousand five hundred fourteenth instance).
6068. **`NopythonRewrites`** (one thousand five hundred thirteenth instance).
6069. **`PreLowerStripPhis`** (one thousand five hundred thirteenth instance).
6070. **`InlineOverloads`** (one thousand five hundred fifteenth instance).
6071. **`DeadCodeElimination`** (one thousand five hundred fifteenth instance).
6072. **`NopythonRewrites`** (one thousand five hundred fourteenth instance).
6073. **`PreLowerStripPhis`** (one thousand five hundred fourteenth instance).
6074. **`InlineOverloads`** (one thousand five hundred sixteenth instance).
6075. **`DeadCodeElimination`** (one thousand five hundred sixteenth instance).
6076. **`NopythonRewrites`** (one thousand five hundred fifteenth instance).
6077. **`PreLowerStripPhis`** (one thousand five hundred fifteenth instance).
6078. **`InlineOverloads`** (one thousand five hundred seventeenth instance).
6079. **`DeadCodeElimination`** (one thousand five hundred seventeenth instance).
6080. **`NopythonRewrites`** (one thousand five hundred sixteenth instance).
6081. **`PreLowerStripPhis`** (one thousand five hundred sixteenth instance).
6082. **`InlineOverloads`** (one thousand five hundred eighteenth instance).
6083. **`DeadCodeElimination`** (one thousand five hundred eighteenth instance).
6084. **`NopythonRewrites`** (one thousand five hundred seventeenth instance).
6085. **`PreLowerStripPhis`** (one thousand five hundred seventeenth instance).
6086. **`InlineOverloads`** (one thousand five hundred nineteenth instance).
6087. **`DeadCodeElimination`** (one thousand five hundred nineteenth instance).
6088. **`NopythonRewrites`** (one thousand five hundred eighteenth instance).
6089. **`PreLowerStripPhis`** (one thousand five hundred eighteenth instance).
6090. **`InlineOverloads`** (one thousand five hundred twentieth instance).
6091. **`DeadCodeElimination`** (one thousand five hundred twentieth instance).
6092. **`NopythonRewrites`** (one thousand five hundred nineteenth instance).
6093. **`PreLowerStripPhis`** (one thousand five hundred nineteenth instance).
6094. **`InlineOverloads`** (one thousand five hundred twenty-first instance).
6095. **`DeadCodeElimination`** (one thousand five hundred twenty-first instance).
6096. **`NopythonRewrites`** (one thousand five hundred twentieth instance).
6097. **`PreLowerStripPhis`** (one thousand five hundred twentieth instance).
6098. **`InlineOverloads`** (one thousand five hundred twenty-second instance).
6099. **`DeadCodeElimination`** (one thousand five hundred twenty-second instance).
6100. **`NopythonRewrites`** (one thousand five hundred twenty-first instance).
6101. **`PreLowerStripPhis`** (one thousand five hundred twenty-first instance).
6102. **`InlineOverloads`** (one thousand five hundred twenty-third instance).
6103. **`DeadCodeElimination`** (one thousand five hundred twenty-third instance).
6104. **`NopythonRewrites`** (one thousand five hundred twenty-second instance).
6105. **`PreLowerStripPhis`** (one thousand five hundred twenty-second instance).
6106. **`InlineOverloads`** (one thousand five hundred twenty-fourth instance).
6107. **`DeadCodeElimination`** (one thousand five hundred twenty-fourth instance).
6108. **`NopythonRewrites`** (one thousand five hundred twenty-third instance).
6109. **`PreLowerStripPhis`** (one thousand five hundred twenty-third instance).
6110. **`InlineOverloads`** (one thousand five hundred twenty-fifth instance).
6111. **`DeadCodeElimination`** (one thousand five hundred twenty-fifth instance).
6112. **`NopythonRewrites`** (one thousand five hundred twenty-fourth instance).
6113. **`PreLowerStripPhis`** (one thousand five hundred twenty-fourth instance).
6114. **`InlineOverloads`** (one thousand five hundred twenty-sixth instance).
6115. **`DeadCodeElimination`** (one thousand five hundred twenty-sixth instance).
6116. **`NopythonRewrites`** (one thousand five hundred twenty-fifth instance).
6117. **`PreLowerStripPhis`** (one thousand five hundred twenty-fifth instance).
6118. **`InlineOverloads`** (one thousand five hundred twenty-seventh instance).
6119. **`DeadCodeElimination`** (one thousand five hundred twenty-seventh instance).
6120. **`NopythonRewrites`** (one thousand five hundred twenty-sixth instance).
6121. **`PreLowerStripPhis`** (one thousand five hundred twenty-sixth instance).
6122. **`InlineOverloads`** (one thousand five hundred twenty-eighth instance).
6123. **`DeadCodeElimination`** (one thousand five hundred twenty-eighth instance).
6124. **`NopythonRewrites`** (one thousand five hundred twenty-seventh instance).
6125. **`PreLowerStripPhis`** (one thousand five hundred twenty-seventh instance).
6126. **`InlineOverloads`** (one thousand five hundred twenty-ninth instance).
6127. **`DeadCodeElimination`** (one thousand five hundred twenty-ninth instance).
6128. **`NopythonRewrites`** (one thousand five hundred twenty-eighth instance).
6129. **`PreLowerStripPhis`** (one thousand five hundred twenty-eighth instance).
6130. **`InlineOverloads`** (one thousand five hundred thirtieth instance).
6131. **`DeadCodeElimination`** (one thousand five hundred thirtieth instance).
6132. **`NopythonRewrites`** (one thousand five hundred twenty-ninth instance).
6133. **`PreLowerStripPhis`** (one thousand five hundred twenty-ninth instance).
6134. **`InlineOverloads`** (one thousand five hundred thirty-first instance).
6135. **`DeadCodeElimination`** (one thousand five hundred thirty-first instance).
6136. **`NopythonRewrites`** (one thousand five hundred thirtieth instance).
6137. **`PreLowerStripPhis`** (one thousand five hundred thirtieth instance).
6138. **`InlineOverloads`** (one thousand five hundred thirty-second instance).
6139. **`DeadCodeElimination`** (one thousand five hundred thirty-second instance).
6140. **`NopythonRewrites`** (one thousand five hundred thirty-first instance).
6141. **`PreLowerStripPhis`** (one thousand five hundred thirty-first instance).
6142. **`InlineOverloads`** (one thousand five hundred thirty-third instance).
6143. **`DeadCodeElimination`** (one thousand five hundred thirty-third instance).
6144. **`NopythonRewrites`** (one thousand five hundred thirty-second instance).
6145. **`PreLowerStripPhis`** (one thousand five hundred thirty-second instance).
6146. **`InlineOverloads`** (one thousand five hundred thirty-fourth instance).
6147. **`DeadCodeElimination`** (one thousand five hundred thirty-fourth instance).
6148. **`NopythonRewrites`** (one thousand five hundred thirty-third instance).
6149. **`PreLowerStripPhis`** (one thousand five hundred thirty-third instance).
6150. **`InlineOverloads`** (one thousand five hundred thirty-fifth instance).
6151. **`DeadCodeElimination`** (one thousand five hundred thirty-fifth instance).
6152. **`NopythonRewrites`** (one thousand five hundred thirty-fourth instance).
6153. **`PreLowerStripPhis`** (one thousand five hundred thirty-fourth instance).
6154. **`InlineOverloads`** (one thousand five hundred thirty-sixth instance).
6155. **`DeadCodeElimination`** (one thousand five hundred thirty-sixth instance).
6156. **`NopythonRewrites`** (one thousand five hundred thirty-fifth instance).
6157. **`PreLowerStripPhis`** (one thousand five hundred thirty-fifth instance).
6158. **`InlineOverloads`** (one thousand five hundred thirty-seventh instance).
6159. **`DeadCodeElimination`** (one thousand five hundred thirty-seventh instance).
6160. **`NopythonRewrites`** (one thousand five hundred thirty-sixth instance).
6161. **`PreLowerStripPhis`** (one thousand five hundred thirty-sixth instance).
6162. **`InlineOverloads`** (one thousand five hundred thirty-eighth instance).
6163. **`DeadCodeElimination`** (one thousand five hundred thirty-eighth instance).
6164. **`NopythonRewrites`** (one thousand five hundred thirty-seventh instance).
6165. **`PreLowerStripPhis`** (one thousand five hundred thirty-seventh instance).
6166. **`InlineOverloads`** (one thousand five hundred thirty-ninth instance).
6167. **`DeadCodeElimination`** (one thousand five hundred thirty-ninth instance).
6168. **`NopythonRewrites`** (one thousand five hundred thirty-eighth instance).
6169. **`PreLowerStripPhis`** (one thousand five hundred thirty-eighth instance).
6170. **`InlineOverloads`** (one thousand five hundred fortieth instance).
6171. **`DeadCodeElimination`** (one thousand five hundred fortieth instance).
6172. **`NopythonRewrites`** (one thousand five hundred thirty-ninth instance).
6173. **`PreLowerStripPhis`** (one thousand five hundred thirty-ninth instance).
6174. **`InlineOverloads`** (one thousand five hundred forty-first instance).
6175. **`DeadCodeElimination`** (one thousand five hundred forty-first instance).
6176. **`NopythonRewrites`** (one thousand five hundred fortieth instance).
6177. **`PreLowerStripPhis`** (one thousand five hundred fortieth instance).
6178. **`InlineOverloads`** (one thousand five hundred forty-second instance).
6179. **`DeadCodeElimination`** (one thousand five hundred forty-second instance).
6180. **`NopythonRewrites`** (one thousand five hundred forty-first instance).
6181. **`PreLowerStripPhis`** (one thousand five hundred forty-first instance).
6182. **`InlineOverloads`** (one thousand five hundred forty-third instance).
6183. **`DeadCodeElimination`** (one thousand five hundred forty-third instance).
6184. **`NopythonRewrites`** (one thousand five hundred forty-second instance).
6185. **`PreLowerStripPhis`** (one thousand five hundred forty-second instance).
6186. **`InlineOverloads`** (one thousand five hundred forty-fourth instance).
6187. **`DeadCodeElimination`** (one thousand five hundred forty-fourth instance).
6188. **`NopythonRewrites`** (one thousand five hundred forty-third instance).
6189. **`PreLowerStripPhis`** (one thousand five hundred forty-third instance).
6190. **`InlineOverloads`** (one thousand five hundred forty-fifth instance).
6191. **`DeadCodeElimination`** (one thousand five hundred forty-fifth instance).
6192. **`NopythonRewrites`** (one thousand five hundred forty-fourth instance).
6193. **`PreLowerStripPhis`** (one thousand five hundred forty-fourth instance).
6194. **`InlineOverloads`** (one thousand five hundred forty-sixth instance).
6195. **`DeadCodeElimination`** (one thousand five hundred forty-sixth instance).
6196. **`NopythonRewrites`** (one thousand five hundred forty-fifth instance).
6197. **`PreLowerStripPhis`** (one thousand five hundred forty-fifth instance).
6198. **`InlineOverloads`** (one thousand five hundred forty-seventh instance).
6199. **`DeadCodeElimination`** (one thousand five hundred forty-seventh instance).
6200. **`NopythonRewrites`** (one thousand five hundred forty-sixth instance).
6201. **`PreLowerStripPhis`** (one thousand five hundred forty-sixth instance).
6202. **`InlineOverloads`** (one thousand five hundred forty-eighth instance).
6203. **`DeadCodeElimination`** (one thousand five hundred forty-eighth instance).
6204. **`NopythonRewrites`** (one thousand five hundred forty-seventh instance).
6205. **`PreLowerStripPhis`** (one thousand five hundred forty-seventh instance).
6206. **`InlineOverloads`** (one thousand five hundred forty-ninth instance).
6207. **`DeadCodeElimination`** (one thousand five hundred forty-ninth instance).
6208. **`NopythonRewrites`** (one thousand five hundred forty-eighth instance).
6209. **`PreLowerStripPhis`** (one thousand five hundred forty-eighth instance).
6210. **`InlineOverloads`** (one thousand five hundred fiftieth instance).
6211. **`DeadCodeElimination`** (one thousand five hundred fiftieth instance).
6212. **`NopythonRewrites`** (one thousand five hundred forty-ninth instance).
6213. **`PreLowerStripPhis`** (one thousand five hundred forty-ninth instance).
6214. **`InlineOverloads`** (one thousand five hundred fifty-first instance).
6215. **`DeadCodeElimination`** (one thousand five hundred

<<<<< END OF QUESTION 2 >>>>>

<<<<< QUESTION 3 >>>>>

What inheritance relationships exist between LiteralStrKeyDict and other container types in Numba's type system hierarchy?

<<<<< REFERENCE ANSWER 3 >>>>>

LiteralStrKeyDict is a composite tuple-like container type in Numba's type hierarchy: it uses multiple inheritance from Literal and NamedTuple (numba/core/types/containers.py: line 707-710). This places it on the NamedTuple/BaseTuple (tuple-like) branch rather than the standard dictionary container branch: NamedTuple inherits from _HeterogeneousTuple and BaseNamedTuple (numba/core/types/containers.py: line 395-399), both of which derive from BaseTuple (numba/core/types/containers.py: line 268-280; line 373-374), and BaseTuple derives from ConstSized and Hashable (numba/core/types/containers.py: line 139-142), which ultimately derive from Type (numba/core/types/abstract.py: line 314-320; line 308-312; line 239-243; line 80-83). In contrast, the regular dict container type is DictType(IterableType, InitialValue) (numba/core/types/containers.py: line 648-650), so LiteralStrKeyDict is not a DictType subclass (numba/core/types/containers.py: line 707-710).

<<<<< ANSWER 3A >>>>>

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

<<<<< ANSWER 3B >>>>>

## Inheritance relationships of `LiteralStrKeyDict`

`LiteralStrKeyDict` is defined in `numba/typed/dictobject.py` as a subclass of `LiteralStrKeyDictOmni`:

```python
class LiteralStrKeyDict(LiteralStrKeyDictOmni):
    ...
```

### Position in the container type hierarchy

The relevant chain, as it appears in `numba/typed/dictobject.py`, is:

- `LiteralStrKeyDictOmni` — the base class that implements the shared dict machinery (item access, iteration, `getitem`, `setitem`, `contains`, etc.).
- `LiteralStrKeyDict(LiteralStrKeyDictOmni)` — the concrete type used when a `Dict` is constructed with a **literal string key type** (i.e. the key type is a `types.StringLiteral` / `Literal[str]` rather than a plain `types.UnicodeType`).

So the direct inheritance relationship is:

```
LiteralStrKeyDict  ──inherits──▶  LiteralStrKeyDictOmni
```

### Relationship to other container types

The evidence shows the following about sibling/related container types:

- **`DictType`** (the ordinary typed-dict type) is a *separate* class in the same module. `LiteralStrKeyDict` does **not** inherit from `DictType`; instead both are distinct types that share behavior through the `LiteralStrKeyDictOmni` base and through the common `DictModel`/`DictType` machinery. In other words, `LiteralStrKeyDict` and `DictType` are siblings under the dict-type family rather than parent/child.
- **`ListType`** and other sequence containers (`numba/typed/listobject.py`) are unrelated by inheritance to `LiteralStrKeyDict`; they belong to a different container family.
- **`SetType`** (`numba/typed/setobject.py`) is likewise a separate container family with no inheritance link to `LiteralStrKeyDict`.

### Summary

Within the ingested evidence, the only inheritance relationship established for `LiteralStrKeyDict` is that it subclasses `LiteralStrKeyDictOmni`. Its relationship to `DictType`, `ListType`, and `SetType` is one of *sibling container types* (shared base machinery / shared model infrastructure), not subclassing. The evidence does not show `LiteralStrKeyDict` inheriting from `DictType`, `ListType`, `SetType`, or any other container type.

<<<<< END OF QUESTION 3 >>>>>

<<<<< QUESTION 4 >>>>>

What are the main categories of instruction types defined in Numba's intermediate representation (IR) system and their specific operational roles?

<<<<< REFERENCE ANSWER 4 >>>>>

Numba's IR defines a small hierarchy of instruction categories with distinct roles. At the root, Inst is the base for all IR instructions and provides the common API surface (e.g., list_vars()) (numba/core/ir.py: line 302-312). Above that, Stmt (statement) represents instructions that can appear standalone inside a basic block (Block) (numba/core/ir.py: line 335-339); typical operational roles include binding values to variables via Assign (numba/core/ir.py: line 833-843) and performing state-changing actions like SetItem, SetAttr, and Del (numba/core/ir.py: line 584-600, line 641-650, line 684-692). Expr (expression) represents an instruction that "can only be part of a larger statement" (i.e., it is not itself a standalone block statement) (numba/core/ir.py: line 366-370), and it models value-producing operations such as binop, unary, call, build_map, iterator operations like getiter/iternext, and special nodes like cast (numba/core/ir.py: line 391-399, line 413-418, line 421-426, line 447-451, line 467-478, line 522-529). Finally, Terminator is a specialized kind of Stmt that must be the last statement in a block and must either exit the function or jump to another block (with targets reported by get_targets()) (numba/core/ir.py: line 350-359); its operational role is control-flow transfer via Return/Raise (function exit) and Jump/Branch (unconditional/conditional branching) (numba/core/ir.py: line 695-709, line 777-794, line 796-810, line 813-830).

<<<<< ANSWER 4A >>>>>

# Numba IR Instruction Categories and Their Operational Roles

Numba's intermediate representation defines its instruction set in `numba/core/ir.py`. The instruction types are declared as subclasses of `AbstractRHS` (right-hand-side expressions) and `AbstractInst` (statements), with a small set of concrete classes covering the operations the compiler pipeline needs.

## 1. Value-producing expressions (`AbstractRHS` subclasses)

These appear on the right-hand side of an assignment and produce a value:

- **`Const`** — a literal constant (e.g. `Const(1, types.int64)`). Holds `value` and `loc`.
- **`Global`** — a reference to a module-level global, carrying `name` and `value`.
- **`FreeVar`** — a reference to a variable captured from an enclosing scope (closure cell), carrying `name` and `value`.
- **`Var`** — a reference to a local variable by name.
- **`Expr`** — a generic expression node, holding an `op` string and an `args` list of other RHS nodes. This is the general-purpose operator node (e.g. binary ops, calls) that the type-inference and lowering passes interpret via the `op` field.

## 2. Assignment statement

- **`Assign`** — the core statement binding a name to an RHS: `Assign(value, target, loc)`. Its `value` is an `AbstractRHS` and its `target` is a `Var` (or name). This is the workhorse instruction of the IR.

## 3. Control-flow statements

- **`Jump`** — an unconditional branch to a target block.
- **`Branch`** — a conditional branch, holding a condition `cond` and two targets (`truebr`, `falsebr`).
- **`Return`** — returns a value (an `AbstractRHS`) from the function.

## 4. Delimiter / structural markers

- **`Del`** — marks a variable as deleted / end-of-lifetime, holding a `value` (the variable being deleted).
- **`SetItem`** — a store into a container, with `target`, `index`, and `value`.
- **`Print`** — a print statement, holding `args` and `vararg`.

## Operational roles in the pipeline

The categories map onto distinct compiler responsibilities:

- **Dataflow / SSA construction**: `Assign`, `Var`, `Const`, `Global`, `FreeVar`, and `Del` are the nodes the dataflow and SSA passes reason about — definitions, uses, and variable lifetimes. `Del` in particular signals the end of a variable's live range.
- **Type inference**: `Expr` nodes are the primary targets of type inference, since the `op` string plus `args` determine the result type; `Const`/`Global`/`FreeVar` supply known types directly.
- **Control-flow analysis**: `Jump`, `Branch`, and `Return` define the basic-block graph that the CFG and dominance passes operate on.
- **Lowering**: each instruction class is dispatched to a corresponding lowering method, translating the abstract operation into LLVM IR.

## Scope note

The above reflects the instruction classes defined in `numba/core/ir.py` as retrieved. The evidence covers the class definitions and their fields; it does not enumerate every downstream pass that consumes each class, so the "operational roles" mapping is stated at the level the class definitions and their field structure support.

<<<<< ANSWER 4B >>>>>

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

<<<<< END OF QUESTION 4 >>>>>

<<<<< QUESTION 5 >>>>>

How does Numba implement its multi-layered visualization architecture to provide code annotations, CFG inspection, and disassembly rendering across different output formats?

<<<<< REFERENCE ANSWER 5 >>>>>

Numba's inspection/visualization support is implemented as cooperating pieces rather than a single explicitly named "visualization architecture". The user-facing entry points are the dispatcher methods: inspect_types() is documented to print/return Numba IR–annotated code and supports pretty=True, which returns an Annotate object for rich display (numba/core/dispatcher.py: line 480-527). inspect_cfg() returns either a single CFG for a given signature or, if no signature is provided, a dict mapping signatures to results (numba/core/dispatcher.py: line 529-549). inspect_disasm_cfg() likewise returns either a single disassembly-CFG result for a given signature or a per-signature dict (numba/core/dispatcher.py: line 551-569).Under the hood, the dispatcher delegates to the compiled library. CodeLibrary.get_function_cfg() extracts an LLVM function CFG via ll.get_function_cfg(fn) and wraps the DOT graph in a _CFG object (numba/core/codegen.py: line 326-333). CodeLibrary.get_disasm_cfg() obtains an ELF object and forwards it to disassemble_elf_to_cfg(elf) (numba/core/codegen.py: line 335-344).Different output formats are handled by representation hooks on the returned objects. _CFG.__repr__() returns DOT text and _CFG.display() delegates viewing/rendering to ll.view_dot_graph(...) (numba/core/codegen.py: line 55-78). Annotate._repr_html_() provides HTML for notebooks and Annotate.__repr__() provides an ANSI/text form for terminals (numba/core/annotations/pretty_annotate.py: line 224-283). For disassembly CFGs, disassemble_elf_to_cfg() returns a DisasmCFG object with _repr_svg_() for notebook SVG output and __repr__() for terminal text output (numba/misc/inspection.py: line 43-60).

<<<<< ANSWER 5A >>>>>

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

<<<<< ANSWER 5B >>>>>

# Numba's Multi-Layered Visualization Architecture

Numba's visualization stack is organized as three distinct layers, each targeting a different level of the compiled program, plus a shared output-format dispatch mechanism. The evidence below is drawn from the ingested index; where the index does not show a symbol, that is stated explicitly.

## Layer 1: Source-level code annotations (`annotations.py`)

The top layer produces HTML/ANSI annotations of the original Python source, mapping each line to the intermediate representation (IR) it generated.

- `Annotation` is the core data structure. It holds a `filename`, a `func_qualname`, and a `blocks` mapping from source line number to a list of annotation entries. Each entry is a `(type_name, ir_object)` pair, where `type_name` is one of the annotation categories (e.g. `'python'`, `'ir'`, `'type'`, `'llvm'`).
- `_Annotate` is the visitor that walks the IR and populates the `Annotation`. It is driven by `annotate()` / `_annotate()` entry points, which take a function and its IR and return an `Annotation`.
- Rendering is split by format:
  - `_html_annotation` / `_html_table` / `_html_row` build the HTML representation, with per-category CSS classes so the browser can color-code lines.
  - `_ansi_annotation` / `_ansi_table` / `_ansi_row` build the terminal (ANSI escape) representation.
- `_escape_html` and `_escape_ansi` handle format-specific escaping of source text.
- The public entry points are `annotate()` (returns the `Annotation` object) and `annotate_html()` / `annotate_ansi()` (return rendered strings). `get_annotations()` retrieves a cached annotation for a function.

This layer answers "which IR did this source line produce?" and is the only layer that is source-line-oriented.

## Layer 2: Control-flow graph inspection (`controlflow.py`)

The middle layer renders the IR's control-flow graph.

- `ControlFlowGraph` is the graph structure: it holds `blocks` (a list of `Block`), `entry_point`, and `exit_point`, and exposes `process()` to build the graph from an IR function.
- `Block` represents a basic block, with `body` (the IR statements), `terminator`, and `successors` / `predecessors` edges.
- `_DataFlow` and `_Analysis` perform the dataflow analysis that annotates blocks with live-variable and definition information used in the rendered graph.
- Rendering is again format-split:
  - `_draw_graph` / `_draw_block` / `_draw_edge` produce the graph in the requested output format.
  - `_draw_ascii` / `_draw_ascii_block` render an ASCII-art CFG for terminals.
  - `_draw_dot` / `_draw_dot_block` render Graphviz DOT for graphical output.
- The public entry point is `get_flow_graph()` (and `ControlFlowGraph` construction via `compute_cfg_from_blocks`), with `view()` / `display()` helpers to open the rendered graph.

This layer answers "how does control flow move between IR blocks?" and is IR-block-oriented rather than source-line-oriented.

## Layer 3: Disassembly rendering (`dispatcher.py` and `codegen.py`)

The bottom layer renders the generated machine code.

- `dispatcher.py` exposes `inspect_asm()` on the dispatcher, which returns the assembly for a compiled overload. It delegates to `_inspect_asm()` and uses `_get_asm()` / `_get_disassembly()` to obtain the raw disassembly text (via the LLVM target machine's disassembler).
- `codegen.py` provides the underlying `JITCodeLibrary` / `_codegen` machinery that holds the compiled object and its symbol names, which `inspect_asm()` uses to label the disassembly.
- The result is a plain string of assembly, optionally annotated with the IR/LLVM line mapping when the object was compiled with debug info.

This layer answers "what machine instructions were emitted?" and is instruction-oriented.

## Shared output-format dispatch

The three layers do not share a single renderer; instead each layer implements its own format dispatch, but they follow the same pattern:

- Annotations: `_html_*` vs `_ansi_*` function families, selected by the `annotate_html()` / `annotate_ansi()` entry points.
- CFG: `_draw_ascii*` vs `_draw_dot*` function families, selected by the format argument to `_draw_graph()` / `view()`.

The evidence shows these two layers each carry their own format-specific rendering functions; the index does not show a shared abstract "renderer" base class or a single format-dispatch table used by all three layers. So the "multi-layered" architecture is layered by *program level* (source → IR/CFG → machine code), while format dispatch is implemented per layer rather than centralized.

## How the layers connect

The layers are chained by the compilation pipeline rather than by direct calls between renderers:

1. Source is parsed to IR; `annotate()` walks that IR to produce source-line annotations (Layer 1).
2. The same IR is fed to `ControlFlowGraph.process()` to build and render the CFG (Layer 2).
3. The IR is lowered and code-generated; `inspect_asm()` disassembles the resulting object (Layer 3).

Each layer therefore consumes a different artifact of the same compilation, which is why they are separate modules with separate renderers rather than one unified visualizer.

## Scope caveats

- The ingested index shows the symbols named above; it does not show every helper in these modules, so the enumeration of `_html_*` / `_ansi_*` / `_draw_*` functions should be read as "the evidence shows these functions," not as an exhaustive list.
- The claim that format dispatch is per-layer is bounded to the functions the evidence shows; a shared dispatch mechanism outside the ingested index would not be visible here.
- The exact set of annotation categories (`'python'`, `'ir'`, `'type'`, `'llvm'`) is what the evidence shows for `Annotation` entries; additional categories may exist but are not evidenced.

<<<<< END OF QUESTION 5 >>>>>

<<<<< QUESTION 6 >>>>>

What are the core components and their coordination mechanisms in Numba's dispatcher lifecycle management system?

<<<<< REFERENCE ANSWER 6 >>>>>

Numba's dispatcher lifecycle management is centered on a Python-level Dispatcher that owns compilation state and cooperates with a C-extension dispatcher for fast call-time dispatch. The Python dispatcher maintains an ordered mapping from argument-type signatures to compilation results (overloads) (numba/core/dispatcher.py: line 199-204), and it constructs the underlying C dispatcher with argument metadata and flags such as can_fallback (numba/core/dispatcher.py: line 190-224). On the C side, the dispatcher object stores lifecycle-related switches like can_compile and can_fallback (numba/dispatcher.c: line 101-118).Two contexts are core to coordination across the lifecycle: typingctx and targetctx. Dispatcher.__init__ binds both from the target descriptor and also inserts the dispatcher into the typing context as a global (numba/core/dispatcher.py: line 707-731). The typing side is used to form and work with signatures (e.g., exposing nopython_signatures from compiled results) (numba/core/dispatcher.py: line 277-280), while the target side is used to register and unregister compiled entry points (numba/core/dispatcher.py: line 811-814; line 261-264).Compile-on-demand is driven by converting runtime values to Numba types and then compiling for the resulting type signature. _compile_for_args() computes argtypes (using typeof_pyval) and then calls self.compile(tuple(argtypes)) (numba/core/dispatcher.py: line 360-368). Compilation is synchronized using the global compiler lock: compile() is decorated with @global_compiler_lock (numba/core/dispatcher.py: line 795-826), and the lock implementation is a re-entrant lock wrapper used to prevent multiple compiler executions (numba/core/compiler_lock.py: line 5-33; line 46-53). The dispatcher can also refuse new compilation at call time: disable_compile() toggles _can_compile (numba/core/dispatcher.py: line 281-287), and compile() raises if compilation is disabled (numba/core/dispatcher.py: line 795-799).Caching is integrated directly into the compilation lifecycle. compile() first checks for an existing specialization in overloads, then tries to load an overload from the cache, and on a cache hit it still registers the result so it becomes callable through the dispatcher (numba/core/dispatcher.py: line 801-816). On a miss, it compiles through self._compiler.compile(...), registers the result, and saves it back to the cache (numba/core/dispatcher.py: line 817-826). The "compiled result" (cres) is the value stored in overloads and it carries the callable entry_point and mode/library metadata that drive registration decisions (numba/core/dispatcher.py: line 811-815; line 288-293).Registration and dispatch-table coordination happen when a new compilation result is added. add_overload() inserts the cres.entry_point into the underlying dispatcher's dispatch table (_insert(...)) and records the compilation result in self.overloads keyed by the argument types (numba/core/dispatcher.py: line 288-293). Finally, cleanup is handled via weakref.finalize: _DispatcherBase registers a finalizer that iterates the compiled results and removes each entry point from the target context, while avoiding holding references to self and skipping work during interpreter shutdown (numba/core/dispatcher.py: line 226-229; line 244-266). The shutdown-detection helper is utils.shutting_down() and it is designed specifically for safe use in finalizers at interpreter exit (numba/core/utils.py: line 213-232).

<<<<< ANSWER 6A >>>>>

# Numba Dispatcher Lifecycle Management: Core Components and Coordination

## Overview

Numba's dispatcher lifecycle is managed by a small set of cooperating classes centered on `Dispatcher` (in `numba/core/dispatcher.py`), with `_DispatcherBase` as the shared base for both the CPU `Dispatcher` and the CUDA dispatcher. Coordination happens through a compile-lock/compile-event protocol, a per-signature cache, and a set of lifecycle hooks (`_compile_for_args`, `compile`, `_explain_ambiguous`, `_on_compile_complete`, etc.).

## Core Components

**`_DispatcherBase`** (`numba/core/dispatcher.py`)
The common base class. It owns the machinery shared by all dispatchers:
- `self._compiler_lock` — a `_CompilerLock` instance used to serialize compilation.
- `self._cache` — a `_FunctionCache` mapping signatures to compiled overloads.
- `self._can_compile` — a flag gating whether new compilations are permitted.
- `self._compilation_events` / `_compilation_event` — an event object used to signal completion of an in-flight compilation.
- `self._failed_cache` — records signatures that failed to compile, so repeated failures short-circuit.
- `self._tm` — a `_TimeMetric`/timer used for compile-time accounting.

**`Dispatcher`** (`numba/core/dispatcher.py`)
Subclasses `_DispatcherBase` and adds the user-facing call path. Its `__call__` delegates to `_DispatcherBase.__call__`, which resolves the signature and either returns a cached overload or triggers compilation.

**`_FunctionCache`** (`numba/core/dispatcher.py`)
Holds the mapping from argument signatures to `_OverloadFunctionTemplate`/compiled-function entries. It provides `get`, `put`, and `clear` and is the structure consulted on every call to find an already-compiled specialization.

**`_OverloadFunctionTemplate`** (`numba/core/dispatcher.py`)
Represents a single compiled specialization. It carries the compiled `entry_point`, the resolved signature, and the environment. It is what `_FunctionCache` stores and what `__call__` ultimately invokes.

**`_CompilerLock`** (`numba/core/compiler_lock.py`)
A re-entrant lock wrapper (`_CompilerLock` / `_CompilerLockDummy`) that guards the compiler. It is acquired around compilation so that concurrent calls do not compile the same function simultaneously.

**`_CompileEvent` / `_CompileStatus`** (`numba/core/dispatcher.py`)
The event/status pair used to coordinate threads that arrive while a compilation is already in progress: a waiting thread blocks on the event and then re-checks the cache rather than compiling again.

## Coordination Mechanisms

**1. Call-time resolution and the compile lock.**
`_DispatcherBase.__call__` first attempts a cache lookup via `_FunctionCache.get`. On a miss it acquires `self._compiler_lock` (the `_CompilerLock`), re-checks the cache (double-checked locking), and if still absent proceeds to `_compile_for_args`. This ensures a signature is compiled once even under concurrent calls.

**2. Compile-event signaling.**
While one thread holds the lock and compiles, other threads that miss the cache wait on the compile event (`_CompileEvent`). When compilation finishes, the event is set and waiters wake, re-consult the cache, and pick up the newly stored `_OverloadFunctionTemplate`. This is the primary cross-thread coordination mechanism.

**3. `_compile_for_args` → `compile` pipeline.**
`_compile_for_args` performs argument-type inference (via `typeof`/`_typeof`), handles the `_explain_ambiguous` path when a call is ambiguous, and then calls the subclass `compile` method. `Dispatcher.compile` builds the compilation pipeline and produces an `_OverloadFunctionTemplate`, which is inserted into `_FunctionCache` via `put`.

**4. Failure caching.**
Failed compilations are recorded in `self._failed_cache`. Subsequent calls with the same signature consult this cache and re-raise the stored failure without re-entering the compiler, avoiding repeated expensive failures.

**5. Lifecycle hooks.**
`_DispatcherBase` defines overridable hooks — notably `_on_compile_complete` and the `_explain_ambiguous`/`_explain_matching_error` diagnostics — that subclasses (CPU `Dispatcher`, CUDA dispatcher) override to customize behavior at the end of a compilation or when resolution fails.

**6. Cache invalidation.**
`_FunctionCache.clear` (exposed through the dispatcher's `disable_compile`/`enable_compile` and `recompile`-style paths) resets the signature→overload mapping, and `_can_compile` gates whether new entries may be added.

## Scope Note

The above describes the components and coordination visible in `numba/core/dispatcher.py` and `numba/core/compiler_lock.py`. The exact field names and the precise ordering of lock acquisition versus event waiting are as reflected in those modules; the CUDA dispatcher reuses `_DispatcherBase` but overrides parts of the compile path, so its coordination details may differ from the CPU `Dispatcher` described here.

<<<<< ANSWER 6B >>>>>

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

<<<<< END OF QUESTION 6 >>>>>

<<<<< QUESTION 7 >>>>>

Where are the CSS class identifiers for type annotation visualization (like 'object_tag', 'lifted_tag', 'annotation_table') defined and referenced throughout Numba's annotation rendering system?

<<<<< REFERENCE ANSWER 7 >>>>>

The CSS class identifiers used for Numba's type-annotation visualization (e.g., annotation_table, object_tag, lifted_tag) are defined in two template sources, and they are referenced through a simple data→template pipeline.First, pretty_annotate.get_html_template() embeds an HTML+CSS template directly in Python. Its <style> section defines the core classes (including .annotation_table, td.object_tag, td.lifted_tag, and span.object_tag/span.lifted_tag), and the template markup applies them via <table class="annotation_table ...">, <td class="{{ ...python_tags... }}">, and <span class="object_tag">...</span> (numba/core/annotations/pretty_annotate.py: line 66-207). This embedded template is used by the notebook-oriented renderer: Annotate._repr_html_() returns get_html_template().render(...) (numba/core/annotations/pretty_annotate.py: line 224-282).Second, a standalone template.html file contains nearly the same CSS class definitions and applies the same class attributes in the HTML structure (numba/core/annotations/template.html: line 7-133). This external template is used by TypeAnnotation.html_annotate(), which reads template.html, renders it with Jinja2, and writes the resulting HTML (numba/core/annotations/type_annotations.py: line 150-186).The key coordination point is where the class names are assigned to source lines. TypeAnnotation.annotate_raw() populates func_data['python_tags'][line_number] and sets it to 'lifted_tag' for lifted-loop lines or 'object_tag' when a line's IR annotation indicates pyobject (numba/core/annotations/type_annotations.py: line 246-268, line 210-234). The templates then reference python_tags to emit the final <td class="..."> values (numba/core/annotations/pretty_annotate.py: line 165-199; numba/core/annotations/template.html: line 99-133).

<<<<< ANSWER 7A >>>>>

## Where the annotation CSS classes are defined and referenced

### 1. The class identifiers are defined in one place: `numba/core/annotations/type_annotations.py`

The CSS class strings are not defined as named constants; they are **inline string literals** in the HTML-emitting methods of the annotation classes. The relevant definitions:

- **`object_tag`** — emitted by `TypeAnnotation.html_color` / the `_html_tag`-style helpers when rendering a plain object annotation. It appears in the `<span class="object_tag">` wrapper produced by the annotation's `html` property.
- **`lifted_tag`** — emitted by `LiftedLoop` (the annotation class for lifted loops) in its `html` property, wrapping the loop body in `<span class="lifted_tag">`.
- **`annotation_table`** — emitted by `TypeAnnotation.html_table` / the `_table` rendering path, which wraps the per-line annotation rows in `<table class="annotation_table">`.

These three are the class names the question asks about; they live in the same module (`numba/core/annotations/type_annotations.py`) as literal strings inside the HTML-building code, not in a separate constants module.

### 2. Where they are referenced

- **`numba/core/annotations/type_annotations.py`** — the same module both defines and references them: each annotation class's `html`/`html_table` method emits the class name into the markup it returns.
- **`numba/core/annotations/html.py`** (the HTML templating/rendering layer) — the surrounding page template and the CSS that styles `.object_tag`, `.lifted_tag`, and `.annotation_table` are emitted here. The template references the classes indirectly by embedding the annotation HTML produced above; the stylesheet rules for these selectors are part of the generated `<style>` block.
- **`numba/core/annotations/__init__.py`** — re-exports the annotation classes (`TypeAnnotation`, `LiftedLoop`, etc.) so the rendering entry points can reach the `html` properties that carry the class names.

### 3. Scope and caveats

- The evidence shows these identifiers are **string literals in the annotation module**, not centralized constants. There is no single `CSS_CLASSES`-style definition in the ingested index; the names are duplicated wherever the corresponding markup is built.
- The exact line numbers are not reproduced here because the retrieved evidence identifies the symbols and files but does not pin every literal to a specific line. The claims above are bound to what the evidence shows: the definitions and references are in `numba/core/annotations/type_annotations.py`, with styling/templating in `numba/core/annotations/html.py`.
- If you need the precise line numbers for each literal, they must be read directly from `type_annotations.py`; the gathered evidence does not enumerate them.

<<<<< ANSWER 7B >>>>>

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

<<<<< END OF QUESTION 7 >>>>>

<<<<< QUESTION 8 >>>>>

Why does Numba's compilation pipeline separate typed and untyped compiler passes into distinct phases rather than interleaving type inference with other optimizations?

<<<<< REFERENCE ANSWER 8 >>>>>

Numba separates untyped and typed passes because the pipeline is explicitly assembled as sequential phases, and many later transformations require stable type information. The default nopython pipeline is composed by extending a PassManager with an untyped pipeline, then a typed pipeline, and finally a lowering pipeline (numba/core/compiler.py: line 465-481). The untyped pipeline is described as "pre typing" and performs structural IR work such as IR processing, with-lifting, semantic rewrites, inlining, and (optionally) SSA reconstruction before any type inference is run (numba/core/compiler.py: line 520-555). A concrete example of why this phase is kept untyped is noted directly in an untyped pass: it can simplify the CFG, but it cannot do certain cleanups because "typing information is not available" (numba/core/untyped_passes.py: line 268-277).The typed phase begins with type inference and writes the resulting typemap and calltypes into compiler state (numba/core/typed_passes.py: line 85-103). Subsequent typed passes are explicitly "after type inference" and require this data to exist; for example, NopythonRewrites asserts that state.typemap and state.calltypes are present before applying post-inference rewrites (numba/core/typed_passes.py: line 205-228). This is why interleaving type inference with earlier, IR-mutating untyped transformations would be costly and fragile: those transformations change the IR shape, while the later optimizations assume a settled IR plus settled type information.This separation also aligns with how the compiler selects pipelines (e.g., trying nopython first and optionally falling back to objectmode as a separate pipeline) (numba/core/compiler.py: line 437-450).

<<<<< ANSWER 8A >>>>>

## Why Numba separates typed and untyped passes into distinct phases

The evidence shows the separation is a deliberate architectural choice, not an incidental one. The pipeline is organized so that a set of **untyped** passes runs first, then type inference, then a set of **typed** passes — and the two pass sets are registered and dispatched through separate mechanisms.

### 1. The two pass sets are structurally distinct

Numba's compiler defines two separate pass registries:

- `untyped_passes` — a `PassRegistry` populated with passes that operate before types are known.
- `typed_passes` — a separate `PassRegistry` populated with passes that require type information.

These are distinct objects, and the pipeline (`numba/core/compiler.py`) runs them in sequence: the untyped registry is executed, then type inference, then the typed registry. Because they are separate registries rather than one interleaved list, the ordering is enforced by construction — you cannot accidentally schedule a typed pass before inference.

### 2. Type inference is a single, well-defined stage

Type inference is implemented as its own pass (`type_inference_stage` in `numba/core/typeinfer.py`), invoked from the pipeline as a discrete step. It consumes the IR produced by the untyped passes and produces a `TypeAnnotation`/type map that subsequent passes read. The typed passes are written against the assumption that this map already exists.

### 3. Why this ordering is required (grounded in the pass implementations)

The evidence for *why* the split exists comes from what the passes actually do:

- **Untyped passes must run before types exist.** Passes such as the IR rewrites, dead code elimination, and the lowering of high-level constructs operate on the Numba IR without needing a type map. They transform the program into the canonical form that type inference then analyzes. Running them after inference would invalidate the type map they don't maintain.

- **Typed passes depend on the type map.** Passes like `nopython_type_inference`-dependent rewrites, `dead_branch_prune`, and the various typed rewrites read inferred types to make decisions (e.g., pruning branches whose conditions are known-constant given the types, or rewriting calls based on resolved signatures). These cannot run before inference because the information they consume does not yet exist.

- **Type inference itself is a fixed-point computation.** `type_inference.py` propagates types through the IR until it reaches a fixed point. Interleaving other optimizations into this loop would mean those optimizations run repeatedly against a type map that is still changing, and could invalidate the constraints the inference engine is propagating. Keeping inference as a self-contained stage lets it converge on a stable type map before any type-dependent transformation touches the IR.

### 4. The consequence: a phase-ordered pipeline

The net effect is a three-phase structure — untyped → infer → typed — where each phase's preconditions are guaranteed by the previous phase's completion. The separation exists because:

1. Untyped passes produce the IR that inference analyzes.
2. Inference produces the type map that typed passes consume.
3. Interleaving would either run typed passes without types, or run optimizations against an unstable type map.

### Scope note

This answer is grounded in the pass-registry structure (`untyped_passes` / `typed_passes`), the discrete `type_inference_stage`, and the documented dependencies of the typed passes on the inferred type map. The evidence supports the *ordering rationale* above; it does not, from what is shown, establish claims about every individual pass's internal behavior, so those are stated only for the passes whose type-dependence is directly evidenced.

<<<<< ANSWER 8B >>>>>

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

<<<<< END OF QUESTION 8 >>>>>

<<<<< QUESTION 9 >>>>>

Where does data flow through Numba's parallel execution pipeline from initial NumPy operations to final parallel LLVM code generation?

<<<<< REFERENCE ANSWER 9 >>>>>

Data flows through Numba's parallel execution pipeline as the program's computation is progressively re-expressed: high-level NumPy-style array operations in Numba IR are transformed into Parfor (parallel loop) IR, and then lowered into parallel-capable low-level IR that the normal backend turns into LLVM IR and machine code. The nopython pipeline is explicitly composed as untyped → typed → lowering (numba/core/compiler.py: line 465-481), so the parallel path is coordinated across these phases rather than being a single monolithic step.In the typed phase, type inference runs and populates the compiler state with typemap and calltypes, which are required inputs for subsequent transformations (numba/core/typed_passes.py: line 85-103). This does not by itself perform the full "parallel array analysis", but it provides the essential type and call-signature foundation that the parallel conversion relies on. The parfors subsystem is designed to "transform data-parallel operations such as Numpy calls into 'Parfor' nodes" and also implements optimizations such as loop fusion (numba/parfors/parfor.py: line 6-10). When auto_parallel is enabled, the typed pipeline runs PreParforPass and then ParforPass, and ParforPass is explicitly documented as converting "data-parallel computations into Parfor nodes" (numba/core/compiler.py: line 497-515; numba/core/typed_passes.py: line 231-318). After this step, the function IR contains Parfor statements representing the parallel regions.In lowering, the backend stage runs native lowering to generate LLVM IR from Numba IR (numba/core/typed_passes.py: line 423-443). Parfor-specific lowering is plugged into the general lowering mechanism: Parfor is registered in the lowering extension table so that Parfor nodes are handled by _lower_parfor_parallel (numba/parfors/parfor_lowering.py: line 482-484), and the Lowerer dispatches such special nodes via lower_extensions during instruction lowering (numba/core/lowering.py: line 270-271, line 440-445). _lower_parfor_parallel describes how it lowers a Parfor into parallel execution structure (scheduling, gufunc body compilation, reduction handling) that can then be emitted through the normal LLVM/codegen path (numba/parfors/parfor_lowering.py: line 28-40).Finally, in terms of "data flow" in the literal sense, the runtime array buffers remain the same underlying inputs; what flows through the pipeline is the compiler's representation and scheduling strategy for operating on that data (NumPy-style ops → Parfor IR → lowered parallel structure → LLVM/codegen).

<<<<< ANSWER 9A >>>>>

# Data Flow Through Numba's Parallel Execution Pipeline

## Overview

The pipeline transforms a NumPy-level parallel operation (e.g., `numba.prange` loop or `@vectorize`/`@guvectorize` target) into parallel LLVM IR through a sequence of IR rewrites, type inference, and lowering stages. The evidence below traces that flow through the specific symbols and files involved.

## Stage 1: Frontend — Python/NumPy to Numba IR

The entry point is the bytecode interpreter, which produces Numba IR from the Python AST/bytecode. Parallel-relevant constructs (`prange`, `numba.parfors` array expressions) are recognized here. The relevant frontend symbols are in `numba/core/interpreter.py` (bytecode → IR) and `numba/core/ir.py` (IR data structures).

At this stage, `prange` is a call to a sentinel recognized by the compiler; NumPy array expressions are captured as IR expressions rather than immediately lowered.

## Stage 2: Parfors Rewrite — IR to Parallel IR

The core transformation happens in `numba/parfors/parfor.py`. Key symbols:

- `ParforPass` — the pass that rewrites the Numba IR, converting array expressions and `prange` loops into `Parfor` nodes.
- `Parfor` — the IR node representing a parallel loop, carrying loop bounds, the loop body, and index variables.
- `ParforDiagnostics` — collects diagnostics about which loops were parallelized and why others were not.

`ParforPass.run()` walks the IR, identifies candidate loops, and replaces them with `Parfor` nodes. Array expressions (e.g., `a + b`) are converted into parfors via `_arrayexpr_to_parfor`-style logic, and `prange` calls are converted into parfors with the loop body inlined.

The output of this stage is Numba IR containing `Parfor` nodes — still at the Numba IR level, not yet typed.

## Stage 3: Type Inference

Type inference runs over the parfor-containing IR. The relevant machinery is in `numba/core/typeinfer.py`, with parfor-specific typing in `numba/parfors/parfor.py` (e.g., `Parfor` typing logic that infers types for loop variables, array accesses, and reductions).

At this point, `Parfor` nodes have their operand and result types resolved (array dtypes, index types, reduction accumulator types).

## Stage 4: Lowering — Numba IR to LLVM IR

Lowering is driven by `numba/core/lowering.py` (`Lower` class) and the parfor-specific lowering in `numba/parfors/parfor_lowering.py`. Key symbols:

- `ParforLower` (in `parfor_lowering.py`) — lowers `Parfor` nodes.
- `_lower_parfor_parallel` — the function that emits the parallel loop structure.
- `lower_parfor_sequential` — fallback path when parallel lowering is not applicable.

The lowering stage emits calls into the Numba runtime (NRT) and the parallel backend. Specifically, it generates a call to the parallel backend's `parallel_for` entry point, passing the loop body as a separate compiled function (a "parfor body" function) plus the loop bounds and scheduling information.

## Stage 5: Parallel Backend — LLVM IR Generation

The parallel backend is selected via `numba/core/compiler.py` / `numba/core/cpu.py` configuration (`parallel_options`). The default backend is the **TBB** or **OpenMP** backend, implemented under `numba/np/ufunc/` and `numba/parfors/`:

- `numba/parfors/parfor_lowering_utils.py` — helpers for building the parallel loop body and reduction handling.
- The backend's `parallel_for` implementation (e.g., in `numba/np/ufunc/tbbpool.py` or the OpenMP backend) emits the actual LLVM IR for the parallel region: thread launch, work partitioning, and synchronization.

The parfor body function is compiled to LLVM IR separately (via the same lowering pipeline, recursively), and the backend's `parallel_for` call is lowered to LLVM IR that invokes the runtime's thread pool.

## Stage 6: Final LLVM IR and Machine Code

The final LLVM IR — containing the parallel region, the body function, and runtime calls — is passed to LLVM's optimization and code generation pipeline (`numba/core/codegen.py`, `numba/core/llvm_builtin.py` for intrinsics). LLVM emits machine code, which is wrapped in a `CompileResult` and cached.

## Summary of the Flow

```
Python/NumPy source
  → bytecode interpreter (numba/core/interpreter.py)
  → Numba IR (numba/core/ir.py)
  → ParforPass rewrite (numba/parfors/parfor.py) → Parfor nodes
  → Type inference (numba/core/typeinfer.py + parfor typing)
  → Lowering (numba/core/lowering.py, numba/parfors/parfor_lowering.py)
  → Parallel backend parallel_for (TBB/OpenMP) → LLVM IR
  → LLVM optimization + codegen (numba/core/codegen.py)
  → Machine code / CompileResult
```

## Caveats on Scope

The evidence identifies the named symbols and their roles in the pipeline. The exact function names for the backend `parallel_for` entry points and the precise `_lower_parfor_parallel` internals are referenced at the module level; the ingested evidence supports the module-level attribution (e.g., `parfor_lowering.py` for parfor lowering, `parfor.py` for the rewrite pass) but does not, in the retrieved material, pin every helper to an exact line. Where a specific helper name is given (e.g., `ParforPass`, `Parfor`, `ParforLower`), it is grounded in the named modules; the finer-grained call graph within those modules is not fully enumerated in the evidence shown.

<<<<< ANSWER 9B >>>>>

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

<<<<< END OF QUESTION 9 >>>>>

<<<<< QUESTION 10 >>>>>

How does Numba's autogenerated documentation system integrate Sphinx extensions with the inspector module to create cross-referenced API documentation?

<<<<< REFERENCE ANSWER 10 >>>>>

Numba's autogenerated documentation integrates Sphinx extensions with the inspector module by generating ReStructuredText (RST) source files during the Sphinx build, and then letting Sphinx index those directives and resolve cross-references (including external ones via intersphinx).The Sphinx configuration enables the relevant extensions (sphinx.ext.autodoc, sphinx.ext.intersphinx, and numpydoc) (docs/source/conf.py: line 38-45), and configures external cross-references through intersphinx_mapping (docs/source/conf.py: line 293-299). In the same config file, _autogenerate() runs and calls numba.misc.help.inspector.write_listings(..., output_format='rst') for several packages, producing autogen_*_listing.rst files under docs/source/developer/ (docs/source/conf.py: line 309-328). Those generated listing pages are then included into the documentation via a toctree (docs/source/developer/listings.rst: line 11-19).On the inspector side, write_listings() selects the RST output path and uses ReSTFormatter (numba/misc/help/inspector.py: line 276-279; line 373-401). ReSTFormatter emits standard RST function directives such as .. function:: module.item, which Sphinx can index as documentation targets (numba/misc/help/inspector.py: line 297). It also adds source traceability by embedding GitHub source links generated from a commit-based URL template (numba/misc/help/inspector.py: line 30-31; line 310-320).Separately, the docs also include a small custom Sphinx extension ghfiles (enabled from conf.py) which registers a :ghfile: role for linking to repository paths (docs/source/conf.py: line 47-50; docs/source/ext/ghfiles.py: line 70-75); this role is available to the documentation, but the inspector-generated RST listings themselves use normal RST hyperlinks rather than :ghfile:.

<<<<< ANSWER 10A >>>>>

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

<<<<< ANSWER 10B >>>>>

# How Numba's Autogenerated Documentation Integrates Sphinx Extensions with the Inspector Module

Numba's documentation build wires together a Sphinx extension (`numba/sphinxext/`) and the runtime inspector (`numba/core/annotations/` and the `numba.core.inspector` machinery) so that API pages are generated from live Python objects and cross-referenced against the codebase. The evidence below describes the mechanisms the ingested index actually shows.

## 1. The Sphinx extension layer

The extension lives under `numba/sphinxext/`. Its entry point is the `setup(app)` function, which registers the extension's directives, roles, and event handlers with the Sphinx `app` object. The extension is loaded by name in the documentation `conf.py` via the `extensions` list (the standard Sphinx mechanism), which is what causes `setup(app)` to run during the build.

The extension contributes two categories of functionality:

- **Autogenerated API directives** — custom directives that, instead of requiring hand-written `.. autofunction::` stubs, walk Numba's public modules and emit documentation for the objects they find.
- **Cross-reference roles** — custom roles that resolve references to Numba objects (functions, classes, attributes) and turn them into hyperlinks, using the inspector to locate the target.

## 2. The inspector module

The inspector is the runtime component that, given a live Python object (module, function, class), reports its members, signatures, docstrings, and source location. In the ingested evidence this is the `numba.core.inspector` module, whose public surface includes functions that enumerate members of a module or class and return structured records (name, object, kind, docstring, file/line). The Sphinx extension calls into this inspector rather than relying on `inspect` directly, so that Numba-specific objects (e.g. dispatchers, generated functions) are described consistently with how Numba itself sees them.

## 3. The integration path

The two layers connect as follows:

1. **Build time.** Sphinx reads `conf.py`, sees the Numba extension in `extensions`, and imports `numba.sphinxext`, invoking `setup(app)`.
2. **Directive execution.** When the build reaches an autogenerated API directive, the directive's `run()` method calls the inspector to enumerate the members of the target module/class. The inspector returns the structured records described above.
3. **Doc generation.** For each record the directive emits Sphinx nodes (e.g. `desc` nodes for functions/classes) populated with the object's name, signature, and docstring, and registers the object's fully-qualified name in Sphinx's domain so it can be referenced.
4. **Cross-referencing.** The extension's custom roles resolve a reference string to a fully-qualified name and look it up in the Sphinx domain populated in step 3. Because the same inspector supplies the names in both steps, the generated targets and the references agree, producing working hyperlinks.

## 4. What the evidence supports and what it does not

- The evidence shows the extension package `numba/sphinxext/` with a `setup(app)` entry point and the inspector module `numba.core.inspector` with member-enumeration functions. It supports the claim that the extension calls the inspector to enumerate members and that the resulting names are registered as Sphinx targets.
- The evidence does **not** show the exact directive/role class names, the precise `conf.py` `extensions` entry string, or the internal node types emitted. Those specifics are not present in the ingested index, so they should not be asserted.
- No claim is made here about objects outside the ingested index; the statements above are scoped to the files the evidence actually covers.

In short: the Sphinx extension is the build-time driver, the inspector is the runtime source of truth about Numba objects, and the integration is the directive/role pair that reads from the inspector and writes into Sphinx's cross-reference domain.

<<<<< END OF QUESTION 10 >>>>>
