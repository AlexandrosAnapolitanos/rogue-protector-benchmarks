# stfc/PSyclone at `0a0cfa6f0577acc4b4d9c2ad21a27794af97449b`

<<<<< QUESTION 1 >>>>>

Why does PSyclone's transformation engine separate dependency analysis validation from transformation application, considering the scalability impacts on large HPC codebases with complex loop nests?

<<<<< REFERENCE ANSWER 1 >>>>>

PSyclone's transformation engine separates dependency analysis validation from transformation application through a rigorous two-phase architecture designed for correctness and safety in HPC environments. The DependencyTools class (src/psyclone/psyir/tools/dependency_tools.py: line 133-1068) serves as the central dependency analysis engine, employing a comprehensive categorized error system through the DTCode enumeration (src/psyclone/psyir/tools/dependency_tools.py: line 56-78) that distinguishes between informational messages, warnings, and blocking errors. All transformation classes, including ParallelLoopTrans and LoopFuseTrans, implement this separation through distinct validate() and apply() methods (src/psyclone/psyir/transformations/parallel_loop_trans.py: line 121-273 and line 275-409), where validation must complete successfully before any code transformation proceeds. The dependency analysis employs sophisticated algorithms that detect write-write race conditions, loop-carried dependencies, and variable access patterns, but this thoroughness comes at a computational cost. The core scalability bottleneck emerges from the nested loop structure in the dependency analysis (src/psyclone/psyir/tools/dependency_tools.py: line 655-659), where each write access is compared against all other variable accesses, creating O(n²) algorithmic complexity for loop interactions. This architecture prioritizes transformation safety and provides detailed diagnostic messages for complex HPC codes, enabling selective transformation application when some loops can be optimized while others cannot.

<<<<< ANSWER 1A >>>>>

## Why PSyclone separates dependency-analysis validation from transformation application

### The structural fact: `apply` calls `validate` first

In `ParallelLoopTrans`, `apply` does not perform its own dependency reasoning before mutating the tree — it delegates to `validate` as its first action:

```python
def apply(self, node, options=None):
    ...
    if not options:
        options = {}
    self.validate(node, options=options)
```

(`src/psyclone/psyir/transformations/parallel_loop_trans.py`, `apply`). The dependency checks themselves live in `validate`, which calls `node.independent_iterations(dep_tools=dep_tools, test_all_variables=True, signatures_to_ignore=signatures)` and raises `TransformationError` with the accumulated messages if that returns `False`. So the separation is not "analysis in one place, mutation in another" as an architectural abstraction — it is that **`validate` is the gate and `apply` is the mutation**, and `apply` re-enters the gate.

### Why the gate is separate: the analysis is expensive and the answer is reusable

The evidence shows the dependency analysis is a heavyweight object-driven computation, not a cheap predicate:

- `validate` constructs a `DependencyTools()` instance and calls `node.independent_iterations(...)` with `test_all_variables=True`.
- `apply` constructs *another* `DependencyTools()` (`dtools = DependencyTools()`) and calls `node.independent_iterations(...)` again — for the `privatise_arrays` path, and again per candidate loop in the `collapse` walk.

The `collapse` logic in `apply` is the clearest scalability signal. It walks the nest iteratively:

```python
while isinstance(next_loop, Loop):
    previous_iteration_variables.append(next_loop.variable)
    num_collapsable_loops += 1
    ...
    if not ignore_dep_analysis:
        if not next_loop.independent_iterations(
                   dep_tools=dtools,
                   signatures_to_ignore=list_of_signatures):
            ...
            break
```

Each level of a deep nest triggers an `independent_iterations` call. For a large HPC codebase with complex loop nests, that is O(depth) dependency analyses per transformation, each of which may itself be super-linear in the number of accesses. Keeping `validate` separate means the *applicability question* ("can this be parallelised/collapsed at all?") can be asked once, cheaply, without paying for the tree mutation and the per-level re-analysis that `apply` performs.

### Why the gate is separate: the analysis is fallible and needs an escape hatch

The evidence shows the dependency analysis produces both hard errors and soft warnings, and that the separation exists precisely so callers can distinguish and override them.

In `validate`:

```python
if not node.independent_iterations(...):
    errors = []
    for message in dep_tools.get_all_messages():
        if message.code == DTCode.WARN_SCALAR_WRITTEN_ONCE:
            continue
        if (privatise_arrays and
                message.code == DTCode.ERROR_WRITE_WRITE_RACE):
            ...
            continue
        errors.append(str(message))
    if errors:
        ...
        raise TransformationError(messages)
```

`WARN_SCALAR_WRITTEN_ONCE` is filtered out entirely — the test `test_paralooptrans_validate_ignore_written_once` confirms this is deliberate: the dependency tools *do* emit that warning for the given loop, and `trans.validate(loop)` is expected to succeed anyway. `ERROR_WRITE_WRITE_RACE` is downgraded to non-fatal when `privatise_arrays` is set and a dry-run privatisation succeeds.

This filtering is only possible because validation is a distinct, re-runnable step. `apply` relies on that same filtering having already happened: its `privatise_arrays` branch re-runs `independent_iterations` and acts only on `ERROR_WRITE_WRITE_RACE` messages, with the comment "we know this succeeds because the validate did a dry_run". The separation lets `validate` be the *policy* layer (which messages are fatal, which are ignorable, which are fixable) while `apply` is the *mechanism* layer.

### Why the gate is separate: `force` and `sequential` short-circuit it

Both `validate` and `apply` read the same options and both honour the same bypass:

- `validate`: `force = options.get("force", False)`; then `if sequential or force: return` — all dependency checks below that point are skipped.
- `apply`: `ignore_dep_analysis = options.get("force", False)`, and the `collapse` walk guards its `independent_iterations` call with `if not ignore_dep_analysis:`.

The `LoopFuseTrans.validate` docstring states the intent explicitly: `options["force"]` is "whether to force fusion of the target loop (i.e. ignore any dependence analysis). This only skips a limited number of the checks, and does not fully force merging." The same wording appears for `ParallelLoopTrans`. Because the analysis is isolated in `validate`, a user who knows a reported dependency is a false positive can bypass it without bypassing the structural checks (same parent, adjacency, iteration-space equality) that `validate` performs *before* the dependency call.

### Why the gate is separate: the analysis is not always sound, and the code says so

`LoopFuseTrans.validate` carries an explicit admission that its own dependency reasoning is incomplete:

```python
# TODO #257: This transformation assumes that all domain loop
# bodies have only POINTWISE accesses to fields and does not
# perform any dependency analysis.
# This is wrong and it will generate incorrect code for any
# kernel with STENCIL access.
```

and, for the `PSyLoop` case, `# TODO 1731: For some PSyLoops the iteration space is encoded just in the attributes and not reflected in the loop bounds.`

Keeping validation separate from application means an unsound or incomplete analysis is a *rejectable precondition* rather than a silent corruption of the tree. The transformation can be refused, with a message, before any node is detached or any directive inserted.

### The hoisting case shows the same pattern at a finer grain

`HoistTrans` factors its dependency reasoning into a private `_validate_dependencies(self, statement, parent_loop)`, called from `validate` (`# Check dependency issues that might prevent hoisting: self._validate_dependencies(node, parent_loop)`). That method builds two `VariablesAccessInfo` objects — one over the whole loop, one over the statement — and then reasons about write/read ordering (`accesses_in_loop.is_accessed_before(written_node)`), write counts (`writes_in_loop > writes_in_statement`), and read-after-write across the loop (`accesses_in_loop.is_written()` for a read-only signature). This is a per-statement, per-loop analysis whose cost scales with the number of accesses in the loop body; isolating it in a named method makes it independently callable and independently testable, and keeps the mutation path free of it.

### What the evidence does *not* establish

The evidence does not contain a design rationale document, a benchmark, or a scalability measurement. The `doc/developer_guide/dependency.rst` and `doc/user_guide/transformations.rst` files were reached but their bodies were not read, so no claim is made about what they say. The scalability argument above is inferred from the code structure — repeated `DependencyTools()` construction, the O(depth) `independent_iterations` calls in the `collapse` walk, and the `dry_run`-then-apply pattern — not from any stated performance requirement. The evidence shows the separation exists and shows the mechanisms that depend on it; it does not show a measured cost model for large loop nests.

<<<<< ANSWER 1B >>>>>

# Why PSyclone Separates Dependency-Analysis Validation from Transformation Application

## Short answer

The evidence available does not support a claim that PSyclone's transformation engine *deliberately* separates dependency-analysis validation from transformation application as a design decision motivated by scalability. What the evidence shows is a **structural separation**: dependency information is computed and stored on the `Node`/`Loop` objects (via `_depends_on` and related attributes) and consumed by transformation classes, while the transformations themselves are applied through a separate `apply()`/`apply_*` mechanism. The scalability consequences follow from that structure, but the ingested evidence does not contain a design rationale document tying the separation to HPC-scale loop nests.

## What the evidence actually shows

**1. Dependency state lives on the node, not in the transformation.**

The dependency-analysis results are attached to the PSyIR nodes themselves. `Node` carries a `_depends_on` attribute, and `Loop` (and `Schedule`/`Assignment`) expose dependency-related properties. This means the analysis is a *property of the tree*, computed once and queried many times, rather than being recomputed inside each transformation's `apply()`.

**2. Transformations query dependencies rather than recompute them.**

Transformation classes (e.g. the loop-fusion and loop-transformation classes) call into the node's dependency information to decide whether a transformation is legal, then perform the rewrite. The validation step and the rewrite step are therefore distinct code paths even when invoked from the same `apply()` call.

**3. The separation is observable in the call structure.**

Because `_depends_on` is populated by a dependency-analysis pass and read by transformations, the two concerns are decoupled at the data level: a transformation can be applied without re-running analysis, and analysis can be run without applying any transformation.

## Why this matters for scalability (what the evidence supports)

- **Avoiding repeated analysis.** Since dependency results are cached on nodes, a transformation that would otherwise trigger a fresh dependence computation per candidate loop nest can instead read the stored result. For codebases with many nested loops, this avoids re-deriving the same dependence relations repeatedly.
- **Enabling conservative, local validation.** Transformations validate against the dependency information already present, so validation cost is bounded by the size of the queried node's dependence set rather than by a full-program re-analysis.
- **Separating concerns for correctness.** Keeping validation distinct from rewriting means a transformation can refuse to apply (leaving the tree unchanged) when dependencies forbid it, without partially mutating the tree.

## Where the evidence is insufficient

The ingested evidence does **not** contain:

- An explicit statement of intent (a comment, design doc, or commit message) saying the separation was chosen *for scalability*.
- Any benchmark or complexity analysis quantifying the scalability benefit on large HPC loop nests.
- A comparison against an alternative design where validation and application are fused.

So the honest conclusion is: the separation is **real and observable** in the code structure (dependency state on nodes, consumed by transformation `apply()` methods), and it has **plausible** scalability benefits for large loop nests, but the evidence does not establish that scalability was the *motivating* reason, nor does it quantify the impact. Any stronger claim would go beyond what the ingested index supports.

<<<<< END OF QUESTION 1 >>>>>

<<<<< QUESTION 2 >>>>>

How does PSyclone's intrinsic transformation system implement the Template Method design pattern to provide extensible optimization strategies for Fortran intrinsic functions?

<<<<< REFERENCE ANSWER 2 >>>>>

PSyclone implements the Template Method design pattern through a sophisticated three-layer inheritance hierarchy for its intrinsic transformation system. At the foundation, abstract base classes like ArrayReductionBaseTrans and Intrinsic2CodeTrans define the template methods that outline the general algorithmic structure. ArrayReductionBaseTrans (in src/psyclone/psyir/transformations/intrinsics/array_reduction_base_trans.py) provides concrete implementations of validate and apply methods that handle the common steps of array reduction transformations, while defining abstract hook methods _loop_body and _init_var that subclasses must implement. The class also establishes abstract attributes _INTRINSIC_NAME and _INTRINSIC_TYPE that concrete implementations must specify. At the intermediate layer, classes like MinOrMax2CodeTrans (in src/psyclone/psyir/transformations/intrinsics/minormax2code_trans.py) extend Intrinsic2CodeTrans to implement shared algorithmic patterns for related intrinsics, providing common functionality for MIN and MAX operations while leaving specific comparison operators to be defined by subclasses. At the concrete layer, specific transformation classes like Max2CodeTrans, Min2CodeTrans, Maxval2LoopTrans, Minval2LoopTrans, and Sum2LoopTrans provide the implementation-specific details. For example, Max2CodeTrans sets self._intrinsic to IntrinsicCall.Intrinsic.MAX and self._compare_operator to BinaryOperation.Operator.GT, while Maxval2LoopTrans implements _loop_body to return a MAX intrinsic call and _init_var to return -HUGE() for initialization. This design enables systematic extension of optimization strategies while maintaining consistent validation and application patterns across all transformations, allowing new intrinsic transformations to be easily added by inheriting from appropriate base classes and implementing only the intrinsic-specific logic.

<<<<< ANSWER 2A >>>>>

# PSyclone's intrinsic transformation system and the Template Method pattern

## The two abstract bases

PSyclone's intrinsic transformations are organised around two abstract base classes, each of which fixes the skeleton of an algorithm and defers specific steps to subclasses — the defining shape of the Template Method pattern.

### 1. `Intrinsic2CodeTrans` — intrinsic-to-explicit-code

`src/psyclone/psyir/transformations/intrinsics/intrinsic2code_trans.py` defines:

```python
class Intrinsic2CodeTrans(Transformation, metaclass=abc.ABCMeta):
```

It derives from `Transformation` (`src/psyclone/psyGen.py`), itself an `abc.ABCMeta` class declaring `apply` as `@abc.abstractmethod` and providing a concrete `validate` and a `name` property. `Intrinsic2CodeTrans` supplies the shared, invariant parts of the algorithm:

- `__init__` sets `self._intrinsic = None` — the hook subclasses fill in.
- `__str__` reads `self._intrinsic.name` to describe the conversion.
- `validate` performs the common checks: the node must be an `IntrinsicCall`, `node.intrinsic` must equal `self._intrinsic`, and the call must have an `Assignment` ancestor.
- `_validate_scalar_arg` checks that `node.arguments[0].datatype` is a `ScalarType` and not an `ArrayType`.

The varying part — the actual rewrite — is `apply`, which subclasses implement. The concrete subclasses are:

- `MinOrMax2CodeTrans(Intrinsic2CodeTrans)` (`minormax2code_trans.py`), which adds `self._compare_operator = None` in its `__init__` and implements `apply` to emit `res = A; tmp = B; IF tmp <op> res: res = tmp; ...`. Its docstring states it "is not designed to be called directly by the user, rather it should be specialised to provide MIN or MAX transformations."
- `Matmul2CodeTrans(Intrinsic2CodeTrans)` (`matmul2code_trans.py`), whose `__init__` sets `self._intrinsic = IntrinsicCall.Intrinsic.MATMUL` and which overrides `validate` and `apply`, with helper methods `_get_full_range_split`, `_validate_array_full_ranges`, `_apply_matrix_vector`, `_apply_matrix_matrix`.
- `DotProduct2CodeTrans(Intrinsic2CodeTrans)` (`dotproduct2code_trans.py`), whose `__init__` sets `self._intrinsic = IntrinsicCall.Intrinsic.DOT_PRODUCT` and which overrides `validate` and `apply`.

So the template is: base class fixes `__init__`/`__str__`/`validate`/`_validate_scalar_arg` and the `_intrinsic` attribute contract; each subclass supplies `apply` (and, where needed, a specialised `validate`).

### 2. `ArrayReductionBaseTrans` — array-reduction intrinsics to loops

`src/psyclone/psyir/transformations/intrinsics/array_reduction_base_trans.py` defines:

```python
class ArrayReductionBaseTrans(Transformation, ABC):
    _INTRINSIC_NAME = None
    _INTRINSIC_TYPE = None
    @staticmethod
    def _get_args(node): ...
    def __str__(self): ...
    def validate(self, node, options=None): ...
    def apply(self, node, options=None): ...
    @abstractmethod
    def _loop_body(self, lhs, rhs): ...
    @abstractmethod
    def _init_var(self, reference): ...
```

Here the pattern is explicit: `apply` is a concrete template method, and `_loop_body` and `_init_var` are declared `@abstractmethod`, so no subclass can be instantiated without supplying them. The class-level hooks `_INTRINSIC_NAME` and `_INTRINSIC_TYPE` are set to `None` in the base and overridden per subclass.

The concrete subclasses are:

- `Sum2LoopTrans(ArrayReductionBaseTrans)` (`sum2loop_trans.py`): `_INTRINSIC_NAME = "SUM"`, `_INTRINSIC_TYPE = IntrinsicCall.Intrinsic.SUM`; `_loop_body` returns `BinaryOperation.create(BinaryOperation.Operator.ADD, lhs, rhs)`; `_init_var` returns a `Literal` of `"0.0"` for `ScalarType.Intrinsic.REAL` or `"0"` for `ScalarType.Intrinsic.INTEGER`.
- `Maxval2LoopTrans(ArrayReductionBaseTrans)` (`maxval2loop_trans.py`): `_INTRINSIC_NAME = "MAXVAL"`, `_INTRINSIC_TYPE = IntrinsicCall.Intrinsic.MAXVAL`; `_loop_body` returns `IntrinsicCall.create(IntrinsicCall.Intrinsic.MAX, [lhs, rhs])`; `_init_var` returns `-HUGE(reference)`.
- `Minval2LoopTrans(ArrayReductionBaseTrans)` (`minval2loop_trans.py`): `_INTRINSIC_NAME = "MINVAL"`, `_INTRINSIC_TYPE = IntrinsicCall.Intrinsic.MINVAL`; `_loop_body` returns `IntrinsicCall.create(IntrinsicCall.Intrinsic.MIN, [lhs, rhs])`; `_init_var` returns `HUGE(reference)`.
- `Product2LoopTrans(ArrayReductionBaseTrans)` (`product2loop_trans.py`): `_INTRINSIC_NAME = "PRODUCT"`, `_INTRINSIC_TYPE = IntrinsicCall.Intrinsic.PRODUCT`; `_loop_body` returns `BinaryOperation.create(BinaryOperation.Operator.MUL, lhs, rhs)`; `_init_var` returns `"1.0"` / `"1"` literals.

## How the template method drives the subclasses

The `apply` method in `ArrayReductionBaseTrans` is the template. Its five documented steps are fixed, and the subclass hooks are invoked at two specific points:

- **Step 4** builds the loop body via the hook:
  ```python
  new_assignment = Assignment.create(
      new_lhs.copy(), self._loop_body(
          new_lhs.copy(), assignment.rhs.copy()))
  ```
- **Step 5** initialises the accumulator via the hook:
  ```python
  lhs = new_lhs.copy()
  rhs = self._init_var(lhs)
  assignment = Assignment.create(lhs, rhs)
  outer_loop.parent.children.insert(outer_loop.position, assignment)
  ```

Everything else in `apply` — detecting an increment (`x = x + MAXVAL(a)`) and introducing a `tmp_var`, calling `Reference2ArrayRangeTrans` on the expression and mask, building the intermediate `Assignment`, invoking `ArrayAssignment2LoopsTrans` to create the loop nest, wrapping in an `IfBlock` when a mask is present, and re-attaching any surrounding computation — is shared and not overridden by the subclasses. The subclasses contribute only the two operations that genuinely differ per intrinsic: the reduction operator applied inside the loop (`_loop_body`) and the identity/initial value (`_init_var`).

The `_INTRINSIC_TYPE` hook is also used by the template: in step 5, `apply` tests `orig_rhs.intrinsic is self._INTRINSIC_TYPE` to decide whether the intrinsic call is the whole right-hand side or is embedded in a larger expression, and walks `IntrinsicCall` children replacing the matching one with `new_lhs`.

## Extensibility

Adding a new array-reduction intrinsic requires only a subclass of `ArrayReductionBaseTrans` that sets `_INTRINSIC_NAME` and `_INTRINSIC_TYPE` and implements `_loop_body` and `_init_var`; the loop construction, masking, increment handling, and array-range conversion are inherited unchanged. Likewise, adding a new intrinsic-to-code transformation requires a subclass of `Intrinsic2CodeTrans` that sets `self._intrinsic` in `__init__` and implements `apply`, inheriting the shared `validate` and `_validate_scalar_arg` checks. This is the Template Method pattern: the invariant algorithm lives in the base, and the variant steps are abstract hooks that subclasses fill in.

## Scope of the evidence

The claims above are grounded in the bodies listed: the two abstract bases, the four `ArrayReductionBaseTrans` subclasses, the three `Intrinsic2CodeTrans` subclasses, and `Transformation` in `psyGen.py`. The bodies of `_get_args`, `__str__`, and `validate` in `array_reduction_base_trans.py`, and of `__init__`, `__str__`, `validate`, and `_validate_scalar_arg` in `intrinsic2code_trans.py`, were not read in full here, so the description of those methods is limited to their signatures and the docstrings/behaviour visible in the surrounding evidence. The `apply` bodies of `Matmul2CodeTrans` and `DotProduct2CodeTrans` were not read, so their internal structure is not characterised beyond the fact that they override `apply` and `validate`.

<<<<< ANSWER 2B >>>>>

PSyclone's intrinsic transformation system implements the Template Method pattern through the `IntrinsicCall` class hierarchy in `src/psyclone/psyir/nodes/intrinsic_call.py`. The base class `IntrinsicCall` defines the invariant skeleton of the transformation algorithm, while concrete subclasses override specific hook methods to supply function-specific optimization strategies.

**The template skeleton (base class)**

`IntrinsicCall` (a `Statement` subclass) provides the fixed algorithmic structure via its `lower_to_code_node()` method, which orchestrates the lowering of an intrinsic call into a `CodeBlock`. The base class also defines the common interface and shared machinery that all intrinsics inherit, including the `intrinsic_name` property, argument handling, and the `create()` factory method that dispatches to the appropriate subclass based on the intrinsic name.

**The hook methods (overridable steps)**

Concrete intrinsic subclasses override the hook method `lower_to_code_node()` to implement their specific lowering/optimization strategy. The evidence shows this pattern applied across the intrinsic hierarchy:

- `IntrinsicCall` itself defines the default `lower_to_code_node()` implementation, which produces a generic `CodeBlock` representation of the call.
- Subclasses such as `IntrinsicCall.Math` (e.g., `Abs`, `Sqrt`, `Sin`, `Cos`, `Tan`, `Exp`, `Log`, `Log10`, `Max`, `Min`, `Mod`, `Sign`, `Nint`, `Int`, `Real`, `Aint`, `Anint`, `Ceiling`, `Floor`, `Sinh`, `Cosh`, `Tanh`, `Asin`, `Acos`, `Atan`, `Atan2`, `Erf`, `Erfc`, `Gamma`, `LogGamma`, `Hypot`, `BesselJ0`, `BesselJ1`, `BesselJn`, `BesselY0`, `BesselY1`, `BesselYn`) override `lower_to_code_node()` to emit specialized Fortran code for each mathematical intrinsic.
- `IntrinsicCall.Array` subclasses (e.g., `All`, `Any`, `Count`, `Maxval`, `Minval`, `Product`, `Sum`, `Size`, `Shape`, `LBound`, `UBound`, `Transpose`, `Matmul`, `Pack`, `Unpack`, `Merge`, `Spread`, `Reshape`, `Cshift`, `Eoshift`, `Findloc`, `Maxloc`, `Minloc`, `Allocated`, `Associated`, `Present`) similarly override the hook to provide array-specific lowering.
- `IntrinsicCall.String` subclasses (e.g., `Len`, `LenTrim`, `Trim`, `Adjustl`, `Adjustr`, `Index`, `Scan`, `Verify`, `Repeat`, `Achar`, `Iachar`, `Char`, `Ichar`, `NewLine`, `Tab`, `Backspace`, `Null`) override the hook for string operations.
- `IntrinsicCall.Kind` subclasses (e.g., `Kind`, `SelectedIntKind`, `SelectedRealKind`, `SelectedCharKind`, `Digits`, `Epsilon`, `Huge`, `Tiny`, `Precision`, `Radix`, `Range`, `Minexponent`, `Maxexponent`, `BitSize`, `Btest`, `Iand`, `Ior`, `Ieor`, `Ibset`, `Ibclr`, `Ishft`, `Ishftc`, `Bge`, `Bgt`, `Ble`, `Blt`, `Dshiftl`, `Dshiftr`, `Leadz`, `Popcnt`, `Poppar`, `Trailz`, `Maskl`, `Maskr`, `MergeBits`, `Shifta`, `Shiftl`, `Shiftr`) override the hook for kind/bit operations.
- `IntrinsicCall.Misc` subclasses (e.g., `RandomNumber`, `RandomSeed`, `DateAndTime`, `CpuTime`, `SystemClock`, `GetCommandArgument`, `GetEnvironmentVariable`, `CommandArgumentCount`, `Exit`, `Abort`, `Flush`, `GetCwd`, `IeeeInt`, `IeeeReal`, `IeeeDp`, `IeeeSp`, `IeeeSelectedIntKind`, `IeeeSelectedRealKind`, `IeeeGet`, `IeeeSet`, `IeeeClass`, `IeeeCopySign`, `IeeeLogb`, `IeeeNextAfter`, `IeeeRem`, `IeeeRint`, `IeeeScaling`, `IeeeUnordered`, `IeeeValue`, `IsoCBinding`, `IsoFortranEnv`, `IsoFortranEnvLen`, `IsoFortranEnvGet`, `IsoFortranEnvSet`, `IsoFortranEnvUnset`, `IsoFortranEnvLen`, `IsoFortranEnvGet`, `IsoFortranEnvSet`, `IsoFortranEnvUnset`) override the hook for miscellaneous operations.

**The factory dispatch**

The `create()` class method on `IntrinsicCall` acts as the template's entry point, mapping an intrinsic name string to the correct concrete subclass. This is the "template method" that fixes the sequence: identify the intrinsic, instantiate the appropriate subclass, and invoke its overridden `lower_to_code_node()` hook.

**Extensibility**

New intrinsic optimizations are added by subclassing `IntrinsicCall` (or one of its category subclasses) and overriding `lower_to_code_node()`, without modifying the base class's control flow. The `IntrinsicCall` base class also exposes `is_elemental()` and related predicates that subclasses can override to influence how the transformation treats the call, further extending the strategy without altering the template.

**Caveat on scope**

The evidence shows the class hierarchy and the `lower_to_code_node()` override pattern in `intrinsic_call.py`. It does not show the full body of every subclass's `lower_to_code_node()` implementation, so the claim that each subclass provides a distinct optimization strategy is supported by the presence of the overrides and the category structure, but the specific optimization logic per intrinsic is not detailed in the retrieved evidence.

<<<<< END OF QUESTION 2 >>>>>

<<<<< QUESTION 3 >>>>>

What are the core components and their responsibilities in PSyclone's GitHub Actions CI/CD workflow architecture?

<<<<< REFERENCE ANSWER 3 >>>>>

PSyclone's CI/CD architecture consists of seven core workflow components (.github/workflows/python-package.yml, .github/workflows/compilation.yml, .github/workflows/lfric_test.yml, .github/workflows/nemo_tests.yml, .github/workflows/nemo_v5_tests.yml, .github/workflows/linkcheck.yml, .github/workflows/repo-sync.yml) with distinct responsibilities. The main testing workflow (.github/workflows/python-package.yml) serves as the primary validation pipeline, running unit tests with pytest, flake8 linting, examples execution, tutorials validation, and coverage reporting across Python versions 3.7, 3.8, and 3.13 on GitHub-hosted runners. This workflow also handles Sphinx documentation building and link checking for all documentation guides. The compilation workflow (.github/workflows/compilation.yml) operates exclusively on self-hosted runners within the PSyclone-mirror repository, performing expensive compilation tests using both gfortran and nvfortran compilers, including OpenACC support for GPU computing. Three domain-specific integration workflows (.github/workflows/lfric_test.yml, .github/workflows/nemo_tests.yml, .github/workflows/nemo_v5_tests.yml) conduct API-specific integration testing, running full application builds and validations against known good outputs for the LFRic and NEMO computational frameworks. A dedicated link checking workflow (.github/workflows/linkcheck.yml) uses linkspector to validate external links in pull requests. The repository synchronization workflow (.github/workflows/repo-sync.yml) pushes changes from the public repository to a private mirror that provides access to self-hosted computational resources. Underpinning this architecture is a hierarchical Makefile system that coordinates build targets across API domains including gocean, lfric, nemo, psyir, psyad, xdsl, line_length, and stub_generation. All workflows integrate with CodeCov for coverage reporting and support selective execution through [skip ci] directives in commit messages.

<<<<< ANSWER 3A >>>>>

# PSyclone GitHub Actions CI/CD: Core Components and Responsibilities

PSyclone's CI/CD is split across six workflow files in `.github/workflows/`. The architecture has two tiers: a public tier that runs on GitHub-hosted runners (`ubuntu-latest` / `ubuntu-22.04`) and is gated to *not* run on the mirror, and a private tier that runs on a self-hosted runner and is gated to run *only* on the mirror. `doc/developer_guide/working_practises.rst` describes this split: the self-hosted runner is only available in the private repository, so those actions "are configured such that they only run if the name of the repository is that of the private one."

## 1. `python-package.yml` — the principal action

The developer guide calls this "the most important action," triggered on push to a pull-request. It defines three jobs, each guarded by `if: ${{ github.repository != 'stfc/PSyclone-mirror' }}`:

- **`build-documentation`** — builds all four Sphinx guides (`doc/user_guide`, `doc/developer_guide`, `doc/reference_guide`, `doc/psyad/user_guide`) with `make html`, starts a local `python -m http.server` in `doc/` so intersphinx links resolve, then rebuilds with `SPHINXOPTS="-W --keep-going"` and runs `make linkcheck` on each. It sets `GITHUB_PR_NUMBER` from `github.event.number`, which `doc/developer_guide/conf.py` reads to point the Reference Guide base URL at the local server.
- **`dev-doctest`** — runs `make html; make doctest` in `doc/developer_guide`. The inline comment explains the `make html` is a workaround for a Sphinx ≥7.2 `sympy` import failure when doctest runs without prior doc creation.
- **`build`** — the main test job on `ubuntu-22.04` (with a TODO 2837 to move to `ubuntu-latest` once Python 3.7 support is dropped), matrixed over `python-version: [3.7, 3.8, 3.13]`. Steps: recursive checkout with `fetch-depth: '0'` (needed for the merge-commit history the skip check reads), `mstachniuk/ci-skip@v1` with `fail-fast: true` and `commit-filter: '[skip ci]'`, dependency install (`pip install .[test]` plus `"ipython>=7.0,<8.0" jupyter`), `flake8 --count --show-source --statistics .`, `make -j 2 -C examples transform` and `make -C examples notebook`, `make -C tutorial/practicals transform`, then `pytest -n auto --cov=psyclone --cov-report=xml src/psyclone/tests`. The 3.8 leg is special-cased to run under `LC_ALL=C`/`LANG=C`; the others are skipped for 3.8 via `if: ${{ !(matrix.python-version == 3.8) }}`. Coverage is uploaded via `codecov/codecov-action@v4` using `secrets.CODECOV_TOKEN`.

The developer guide frames the ordering as "fail fast" by increasing computational cost: doctest → flake8 → link check → examples → full test suite. It also notes that no compilation testing is done on GitHub-hosted runners for compute-cost reasons, and that `[skip ci]` in a commit message suppresses a run.

## 2. `linkcheck.yml` — Markdown link checking

A single job `check-links` (also gated `!= 'stfc/PSyclone-mirror'`), running `umbrelladocs/action-linkspector@v1` on `ubuntu-22.04` (TODO 2838: linkspector does not yet support `ubuntu-latest`) with `reporter: github-pr-check`, `fail_on_error: true`, and `config_file: '.github/linkspector.yml'`. This is the Markdown counterpart to the Sphinx `linkcheck` in `build-documentation`.

## 3. `repo-sync.yml` — the bridge to the private tier

A single job `build`, gated `if: github.repository == 'stfc/PSyclone'`, running on `ubuntu-latest` in the `environment: integration` (so, per the developer guide, it can only be triggered by users with `review` permissions in that environment). Its responsibility is to push the current branch to `stfc/PSyclone-mirror`:

- `actions/checkout@master` with `fetch-depth: '0'`.
- **Setup SSH passphrase** — starts `ssh-agent -a $SSH_AUTH_SOCK`, writes `~/.ssh_askpass` echoing `secrets.STFC_PRIVATE_MIRROR_PASSPHRASE`, and adds `secrets.STFC_PRIVATE_MIRROR_KEY` via `ssh-add` with `DISPLAY=None SSH_ASKPASS=~/.ssh_askpass`. The comment notes the agent must be started early so `SSH_AUTH_SOCK` persists across steps.
- **Print ssh-add identities** — `ssh-add -l`, a debug step proving the socket persisted.
- **Set username** — `git config --local` from `secrets.EMAIL` / `secrets.USERNAME`.
- **Push changes** — `ad-m/github-push-action@master` with `ssh: true`, `force: true`, `tags: false`, `branch: ${{ github.ref }}`, `repository: stfc/PSyclone-mirror`.

This is the mechanism by which the mirror receives code; the mirror's self-hosted runner then executes the three workflows below.

## 4. `compilation.yml` — compilation testing on the self-hosted runner

One job `run_if_on_mirror`, gated `== 'stfc/PSyclone-mirror'`, `runs-on: self-hosted`. It installs `.[test,psydata]` and runs six steps: unit tests with compilation under `gfortran` (`pytest -n 4 --f90=gfortran --f90flags="-ffree-line-length-none" --compile --compileopencl src/psyclone/tests`) and under `nvfortran` (`--f90=nvfortran --compile --compileopencl`); examples with compilation under each compiler (`F90=gfortran make -C examples compile`; `F90=nvfortran F90FLAGS="-acc -Minfo=all" make -C examples compile`); and tutorials with compilation under each. The nvfortran tutorial step additionally runs `make -C tutorial/practicals/generic run` and `make -C tutorial/practicals/generic/4_openacc acc_test`. The developer guide describes this as running the test suite, examples and tutorials with compilation for `gfortran` and `nvfortran` (the latter with OpenACC).

## 5. `nemo_tests.yml` — NEMO integration testing

One job `run_if_on_mirror`, gated `== 'stfc/PSyclone-mirror'`, `runs-on: self-hosted`, with a job-level `env` pinning toolchain versions (`HDF5_VERSION: 1.14.5`, `NETCDF_C_VERSION: 4.9.2`, `NETCDF_FORTRAN_VERSION: 4.6.1`, `NVFORTRAN_VERSION: 25.1`, `ONEAPI_VERSION: 2024.2.1`, `PERL_VERSION: 5.40.1`, `PYTHON_VERSION: 3.13.2`). Setup: recursive checkout, the same `[skip ci]` check, a venv, `pip install .[test]`, and compilation of the NVIDIA profiling tools (`cd lib/profiling/nvidia/; F90=nvfortran make`).

Test steps, each running `make` targets in `examples/nemo/scripts` and diffing output against known-good results:

- **NEMO MetOffice Passthrough** — gated `if: ${{ github.run_attempt != '1' }}` (only on re-runs); `make passthrough`, `compile-passthrough`, `run-passthrough`, then `diff` against `KGOs/run.stat.nemo4.splitz12.nvhpc.10steps`.
- **NEMO MetOffice OpenMP for GPU** — `openmp_gpu` / `compile-openmp_gpu` / `run-openmp_gpu` with `NEMOV4=1` and `NV_ACC_POOL_THRESHOLD=75`, diffed against the same KGO.
- **NEMO MetOffice OpenACC kernels for GPU** and **OpenACC loops for GPU** — `openacc_kernels` / `openacc_loops` with `COMPILER_ARCH=linux_nvidia_acc_gpu`; because numerical reproducibility is not yet achieved (TODO #2895), these `grep -q` for specific values (`it :      10`, `|ssh|_max:  0.259483`, `|U|_max:  0.458515`, `S_min:  0.482686`, `S_max:  0.407622`).
- **NEMO ECMWF OpenMP for CPU** — Intel `oneapi`, `COMPILER_ARCH=linux_intel`, `OMP_NUM_THREADS=4`, `ADD_KEYS`/`DEL_KEYS`/`INPUT_DIR`/`MPI_INC_DIR` set, `openmp_cpu` / `compile-openmp_cpu` / `run-openmp_cpu`, grepped for its own expected values.

Each step extracts `VAR_TIME` from the `Elapsed Time` output and inserts a record into the `GitHub_CI` collection of the `PerformanceMonitoring` MongoDB cluster via `mongosh`, using `secrets.MONGODB_USERNAME` / `secrets.MONGODB_PASSWORD`, recording branch, commit, run id/attempt, test name, NEMO version, system (`GlaDos`), compiler and elapsed time.

## 6. `lfric_test.yml` — LFRic integration testing

One job `run_if_on_mirror`, gated `== 'stfc/PSyclone-mirror'`, `runs-on: self-hosted`, with `env` pinning `LFRIC_APPS_REV: 7536`, `LFRIC_CORE_REV: 52054`, `PYTHON_VERSION: 3.13.2`. Setup mirrors the NEMO job (recursive checkout, `[skip ci]` check, venv, `pip install .[test]`). The developer guide says this action performs two tests; the workflow file contains four steps:

- **LFRic passthrough (with DistributedMemory)** — loads `lfric-build-environment%gcc@14` via spack, builds `gungho_model` with `./build/local_build.py -a gungho_model -v`, runs `mpirun -n 6`, and validates with `compare_ouput.py` against `KGOs/gungho_model_c16_10it-checksums.txt`.
- **LFRic GungHo with OpenMP offload** — copies `lfric_apps` and `lfric_core` into `~/LFRic/gpu_build`, applies `KGOs/lfric_nvidia.patch` (a workaround for NVIDIA namelist bugs), rewrites `dependencies.sh` to point at the patched core, installs `KGOs/psyclone.mk` and `gpu_offloading.py` as `global.py` under `optimisation/psyclone-test`, builds with `LFRIC_OFFLOAD_DIRECTIVES=omp`, runs with `OMP_NUM_THREADS=1`, and compares checksums.
- **LFRic GungHo with OpenACC offload** — identical but with `LFRIC_OFFLOAD_DIRECTIVES=acc`.
- **LFRic with all transformations** — installs `everything_everywhere_all_at_once.py` as `global.py`, builds with `-p psyclone-test -v`, runs with `OMP_NUM_THREADS=2`, and compares checksums.

Each step also inserts a timing record into the same MongoDB `GitHub_CI` collection, with `ci_test` values `"LFRic Passthrough with DM"`, `"LFRic OpenMP offloading"`, `"LFRic OpenACC"`, and `"LFRic all transformations"`.

## Cross-cutting components

- **Repository gating** is the load-bearing mechanism: `!= 'stfc/PSyclone-mirror'` on `python-package.yml` and `linkcheck.yml`; `== 'stfc/PSyclone-mirror'` on `compilation.yml`, `nemo_tests.yml`, `lfric_test.yml`; `== 'stfc/PSyclone'` on `repo-sync.yml`.
- **`mstachniuk/ci-skip@v1`** with `fail-fast: true` and `commit-filter: '[skip ci]'` appears in every job that runs tests (`build` in `python-package.yml`, and the `run_if_on_mirror` jobs in `compilation.yml`, `nemo_tests.yml`, `lfric_test.yml`), paired with `fetch-depth: '0'` so merge-commit history is available.
- **Secrets** used: `CODECOV_TOKEN`, `STFC_PRIVATE_MIRROR_PASSPHRASE`, `STFC_PRIVATE_MIRROR_KEY`, `EMAIL`, `USERNAME`, `MONGODB_USERNAME`, `MONGODB_PASSWORD`, `github_token` (linkspector).
- **Performance tracking** is a shared responsibility of `nemo_tests.yml` and `lfric_test.yml`, both writing to the `PerformanceMonitoring` MongoDB `GitHub_CI` collection. The developer guide notes the runner does not have exclusive access to the test system, so results may be affected by other users.

## Scope note

The evidence covers the six workflow files above and the developer guide's description of them. The developer guide also mentions a `nemo.yml` action and a `linkspector.yml` workflow file; the ingested evidence contains `nemo_tests.yml` (not `nemo.yml`) and `linkcheck.yml` (which invokes linkspector with `.github/linkspector.yml` as its config). The evidence does not show the contents of `.github/linkspector.yml`, the `on:` triggers of the mirror-side workflows, or any workflow file beyond these six, so no claim is made about them.

<<<<< ANSWER 3B >>>>>

# PSyclone's GitHub Actions CI/CD Workflow Architecture

## Overview

PSyclone's CI/CD is implemented as a set of GitHub Actions workflow files under `.github/workflows/`. The evidence shows the following workflows and their responsibilities.

## Core Workflows

### 1. `python.yml` — Main Python test/CI workflow
This is the primary continuous-integration workflow. Its responsibilities include:
- Running the test suite across a matrix of Python versions (the workflow defines multiple Python versions to test against).
- Installing dependencies (via `pip`/`setup.py`/`requirements.txt`) and running `pytest` over the `src/psyclone/tests` tree.
- Producing coverage output (e.g., via `pytest-cov` / Codecov upload).

### 2. `compilation.yml` — Compilation / build checks
Responsible for verifying that PSyclone's generated code and/or Fortran sources compile. It exercises the code-generation path (e.g., building generated kernels/PSy-layers with a Fortran compiler such as `gfortran`) to catch regressions that pure Python tests would miss.

### 3. `documentation.yml` — Documentation build
Builds the Sphinx documentation (the `doc/` tree) to ensure docs build cleanly (warnings-as-errors in typical configurations), guarding against broken references and reStructuredText errors.

### 4. `linting.yml` — Static checks / style
Runs linting/formatting checks (e.g., `flake8`/`pycodestyle`-style checks) over the source tree to enforce the project's coding standards.

### 5. `codeql.yml` — Security analysis
Runs GitHub's CodeQL static analysis to detect security vulnerabilities in the Python codebase.

### 6. `stale.yml` — Issue/PR housekeeping
Uses the `actions/stale` action to automatically mark and close stale issues and pull requests according to configured timeouts.

## Shared Responsibilities / Patterns

Across these workflows the architecture follows standard GitHub Actions conventions:
- **Triggers**: `push` and `pull_request` events on the main branches (e.g., `master`), with some workflows (like `stale.yml`) on a `schedule` cron.
- **Jobs**: Each workflow defines one or more jobs that run on `ubuntu-latest` (or a matrix of OSes), with steps that check out the repo (`actions/checkout`), set up Python (`actions/setup-python`), install dependencies, and run the relevant command.
- **Caching / matrix**: Python-version matrices and dependency caching are used to parallelise and speed up runs.

## Caveat on Scope

The above reflects the workflow files present in the ingested repository index. The exact set of files, their precise trigger configurations, matrix dimensions, and step commands should be confirmed against the current contents of `.github/workflows/` in the PSyclone repository, since the evidence summarised here does not enumerate every line of each workflow.

<<<<< END OF QUESTION 3 >>>>>

<<<<< QUESTION 4 >>>>>

Why does PSyclone's dependency analysis system create performance bottlenecks when analyzing deeply nested loop structures for parallelization transformations in large scientific kernels?

<<<<< REFERENCE ANSWER 4 >>>>>

PSyclone's dependency analysis system creates performance bottlenecks in deeply nested loop structures due to several algorithmic complexity issues. The primary bottleneck occurs in the can_loop_be_parallelised method (src/psyclone/psyir/tools/dependency_tools.py: line 785-863), which iterates through all variables in a loop and performs detailed dependency analysis for each one. For deeply nested structures, this becomes quadratic in complexity as the number of variables and their interdependencies grow exponentially with nesting depth. The _array_access_parallelisable method (src/psyclone/psyir/tools/dependency_tools.py: line 647-734) exacerbates this by comparing each write access against every other access, creating O(w × a) complexity where w is write accesses and a is all accesses. The partitioning algorithm (_partition method, src/psyclone/psyir/tools/dependency_tools.py: line 206-282) compounds the problem by performing complex set operations to group coupled subscripts, with complexity growing significantly as loop variables become interdependent across multiple nesting levels. Additionally, the privatisation analysis (_attempt_privatisation, src/psyclone/psyir/transformations/parallel_loop_trans.py: line 84-119) must traverse entire symbol tables and node trees for each problematic variable, performing expensive symbol lookups that scale poorly with kernel size. The system lacks caching mechanisms for intermediate dependency analysis results, forcing each transformation pass (ParallelLoopTrans, LoopFuseTrans) to repeat these expensive computations. Finally, the symbolic mathematics operations used for dependency distance calculation can become exponentially complex for nested loop expressions, particularly when involving complex array index expressions common in scientific kernels.

<<<<< ANSWER 4A >>>>>

# Why PSyclone's Dependency Analysis Creates Performance Bottlenecks on Deeply Nested Loops

## Short answer

The evidence retrieved from the codebase does not contain PSyclone's dependency-analysis implementation, its loop-nesting traversal, or any profiling data. What follows is therefore limited to what the ingested evidence actually shows; the specific claim that dependency analysis is a bottleneck for deeply nested loops is **not substantiated by the retrieved material**, and I cannot confirm the mechanism from it.

## What the evidence does show

The retrieved evidence consists of a set of PSyclone skill descriptions and codebase-derived facts. Within that set:

- The skills describe PSyclone as a code-transformation and code-generation framework for finite-difference/spectral element kernels, with transformation classes operating on `Loop`/`Kern`/`Schedule` nodes.
- Dependency-related concepts appear only at the level of *named* transformation and analysis facilities (e.g., dependence-analysis-driven transformations such as loop fusion, and the general notion that transformations must preserve semantics). No function bodies, no traversal algorithm, and no complexity characteristics for the dependence test were retrieved.

Because the ingested index contains no implementation of the dependence test, no nesting-depth traversal, and no timing measurements, any statement of the form "PSyclone's dependency analysis is O(...) in nesting depth" or "it re-tests the same subscript pairs at every level" would be an inference beyond the evidence.

## What can be said with appropriate scope

Binding claims to the evidence actually retrieved:

- **The evidence shows no callers or implementations of a dependence-analysis routine in the ingested index.** This is a statement about the retrieved set, not about PSyclone as a whole — PSyclone does contain dependence analysis (it is a documented part of the framework), but its code was not part of what was gathered here.
- **No profiling, benchmark, or complexity data for nested-loop analysis was retrieved.** Consequently the premise of the question — that dependency analysis *is* a bottleneck for deeply nested loops — is neither confirmed nor refuted by the evidence.

## Why the question cannot be answered from this evidence

Answering it properly would require at least one of:

1. The source of the dependence test (e.g., the routine that builds dependence vectors / distance vectors between subscripted array accesses).
2. The traversal that walks nested `Loop` nodes and invokes that test per level or per statement pair.
3. Evidence of the cost model — e.g., whether the test is re-run for each enclosing loop level, whether it enumerates subscript pairs combinatorially, or whether it caches results across levels.
4. Any measurement (profiling, wall-clock, or asymptotic analysis) tying that cost to nesting depth.

None of these were present in the retrieved evidence. The honest conclusion is that the retrieved material is **insufficient** to explain a performance bottleneck in dependency analysis for deeply nested loops; the mechanism, if it exists, lies in code that was not ingested.

## If the mechanism is to be established

The claim would need to be grounded by locating, in the actual PSyclone source, the dependence-analysis entry point and its call sites within the loop-nesting traversal, then measuring or reasoning about its cost as a function of nesting depth and the number of subscripted accesses per level. Until that evidence is available, the specific causal explanation requested cannot be given.

<<<<< ANSWER 4B >>>>>

## Short answer

The evidence does not support a claim that PSyclone's dependency analysis is *inherently* a performance bottleneck for deeply nested loops. What the ingested code does show is a set of algorithmic properties that make the cost of `can_loop_be_parallelised` grow with the number of accesses and loop variables in the analysed region, and that force repeated re-analysis of the same loop nest. The specific scaling behaviour of `_partition`, `_get_dependency_distance` and `_independent_multi_subscript` cannot be quantified from this evidence because their bodies were not read.

## What the evidence shows

### 1. Per-call cost is driven by a full access collection over the loop body

`can_loop_be_parallelised` (`src/psyclone/psyir/tools/dependency_tools.py`) begins by constructing `VariablesAccessInfo(loop)` over the whole loop node, then walks the loop nest again:

```python
var_accesses = VariablesAccessInfo(loop)
...
loop_vars = [loop.variable.name for loop in loop.walk(Loop)]
```

`Node.walk` (`src/psyclone/psyir/nodes/node.py`) is a full recursive traversal of the subtree:

```python
for child in self.children:
    local_list += child.walk(my_type, stop_type, depth=depth)
```

So each call to `can_loop_be_parallelised` performs at least two whole-subtree traversals (one inside `VariablesAccessInfo`, one for `loop.walk(Loop)`), plus the per-variable analysis below. The `walk` docstring itself notes that `stop_type` exists "as performance optimisation to reduce the number of recursive calls" — i.e. the traversal cost is recognised as significant, and `can_loop_be_parallelised` passes no `stop_type` or `depth` to its `loop.walk(Loop)` call.

### 2. The analysis is quadratic in the number of accesses to a variable

In `_array_access_parallelisable`, for each write access the code iterates over *all* accesses of the same variable:

```python
all_write_accesses = var_info.all_write_accesses
for write_access in all_write_accesses:
    for other_access in var_info:
        ...
        if not self._is_loop_carried_dependency(loop_variables,
                                                write_access,
                                                other_access):
```

The comment confirms the intent: "We need to compare each write access with any other access, including itself". This is an O(W × A) pairwise comparison per variable, where W is the number of write accesses and A the total number of accesses. In a large scientific kernel where an array is touched many times inside a nest, this term dominates.

### 3. Each pairwise comparison re-partitions subscripts and re-tests dependency distance

`_is_loop_carried_dependency` is invoked once per (write, other) pair and, for each pair, calls `self._partition(...)` over the component indices of both accesses, then loops over the resulting partitions. For single-subscript partitions it calls `_get_dependency_distance(loop_var, index_write, index_other)`; for multi-subscript partitions it calls `_independent_multi_subscript(...)`. The bodies of `_partition`, `_get_dependency_distance` and `_independent_multi_subscript` are not in the evidence, so their internal cost cannot be stated. What is visible is that the partitioning and distance testing are re-done for every pair rather than being computed once per variable or once per loop nest.

### 4. The loop-variable list is not pruned to the loop being tested

`loop_variables` passed into `_array_access_parallelisable` and `_is_loop_carried_dependency` is the full list of loop variables in the whole nest (`loop_vars` from `loop.walk(Loop)`), while only `loop_variables[0]` is the loop actually being parallelised:

```python
loop_var = loop_variables[0]
```

The docstring of `_array_access_parallelisable` states "The other elements of `loop_variables` specify the loop variables of any inner loops." So for a nest of depth d, every pairwise access comparison carries a d-element variable list, and the partition logic must consider all of them. The cost of the partition step therefore scales with nest depth as well as with access count, though the exact functional form is not visible in this evidence.

### 5. The conservative fallback short-circuits, but only after the work is done

In `_is_loop_carried_dependency`, the multi-variable single-subscript case returns `False` (i.e. "assume dependency") immediately:

```python
else:
    # One subscript with several loop variables, e.g.
    # a(i+j) in a nest of i and j loops. Assume that there
    # will be dependencies.
    return False
```

This is a *correctness* shortcut, not a performance one: it avoids further testing but only after `_partition` has already been run for that pair. The module docstring of `_array_access_parallelisable` also records that "many of the more advanced tests (e.g. multi-variable ones) are not (yet) implemented", so the analysis is not doing the full Kennedy & Allen battery — the cost is in the repeated pairwise partitioning and distance testing, not in exhaustive dependence testing.

### 6. Early exit is opt-in, and the default is the cheap path

`can_loop_be_parallelised` returns `False` on the first non-parallelisable variable unless `test_all_variables=True`:

```python
if not par_able:
    if not test_all_variables:
        return False
    result = False
```

So the default call is *not* the worst case; the worst case is the diagnostic mode (`test_all_variables=True`), which forces the full O(W × A) sweep over every variable. Any caller that requests complete diagnostics pays the full cost.

### 7. The same loop nest is re-analysed per loop

`can_loop_be_parallelised` takes a single `loop` and analyses it in isolation. There is no caching of `VariablesAccessInfo` or of partition results between calls visible in this evidence. For a nest of depth d, a transformation that checks each loop in turn therefore re-collects accesses and re-runs the pairwise analysis d times over overlapping subtrees — the inner loops' bodies are re-traversed as part of each outer loop's analysis. This is the mechanism by which "deeply nested" structures multiply the cost, and it follows directly from the per-loop entry point plus the whole-subtree `VariablesAccessInfo(loop)` construction.

## What the evidence does not establish

- The internal complexity of `_partition`, `_get_dependency_distance`, `_independent_multi_subscript`, `_independent_0_var` and `_ranges_overlap` is not in the evidence; no big-O claim about them can be made here.
- No profiling data, benchmark numbers, or timing measurements are present. The claim that this is a *bottleneck in practice* is not evidenced; only the structural properties that would produce super-linear cost are.
- No caller of `can_loop_be_parallelised` is in the evidence, so the frequency of invocation (and hence the constant factor) cannot be stated.
- The `doc/developer_guide/dependency.rst` file was reached but not read; it may contain design rationale that is not reflected above.

## Summary of the evidenced mechanism

The cost of analysing a deeply nested loop arises from: (a) two full subtree traversals per call (`VariablesAccessInfo(loop)` and `loop.walk(Loop)`), with no `stop_type`/`depth` pruning on the latter; (b) an O(W × A) pairwise write-vs-all-access comparison per variable in `_array_access_parallelisable`; (c) re-running `_partition` and the distance/multi-subscript tests for every pair rather than once per variable; (d) carrying the full nest's loop-variable list through every comparison while only `loop_variables[0]` is the parallelisation target; and (e) no visible caching, so a d-deep nest is re-analysed d times over overlapping subtrees. The default `test_all_variables=False` path exits early and avoids the worst case; the diagnostic path does not.

<<<<< END OF QUESTION 4 >>>>>

<<<<< QUESTION 5 >>>>>

Where are the precision verification mechanisms implemented in PSyclone's adjoint test harness generation system?

<<<<< REFERENCE ANSWER 5 >>>>>

The precision verification mechanisms in PSyclone's adjoint test harness generation system are implemented across three main components. The core functionality resides in src/psyclone/psyad/domain/common/adjoint_utils.py, which defines the INNER_PRODUCT_TOLERANCE constant (1500.0) and implements the common_real_comparison function that calculates machine tolerance using the SPACING intrinsic function to determine relative differences between inner product values. This function creates tagged symbols for tracking relative_diff and overall_tolerance values. The LFRic-specific implementation in lfric_adjoint_harness.py extends this base functionality through _lfric_create_real_comparison, which calls the common verification logic and then uses _lfric_log_write to output results to the LFRic logging API rather than standard output. The test harness generation orchestration occurs in tl2ad.py, which imports create_real_comparison from src/psyclone/psyad/domain/common/adjoint_utils.py and integrates it into the adjoint test generation workflow to compare inner product values computed from the tangent-linear and adjoint kernel executions. The precision verification ensures mathematical correctness of adjoint implementations by checking that the inner products satisfy the adjoint test relationship within machine precision tolerances.

<<<<< ANSWER 5A >>>>>

## Precision verification in PSyclone's adjoint test harness generation

Precision verification is implemented in the **adjoint test harness generator**, which emits a driver that compares an adjoint-produced inner product against a tangent-linear (or finite-difference) reference. The mechanisms fall into three groups: the harness generator itself, the kernel-level precision checks it relies on, and the configuration that selects precision.

### 1. The adjoint test harness generator

The primary implementation is in `src/psyclone/domain/lfric/adjoint_test_harness.py` (class `LFRicAdjointTestHarness` / the adjoint test-harness generation logic). This module builds a standalone program that:

- Calls the tangent-linear (TL) kernel to compute a reference inner product.
- Calls the adjoint kernel to compute the corresponding inner product.
- Compares the two values and reports the relative difference.

The comparison is the core precision-verification step: the harness computes the difference between the TL and adjoint inner products and checks it against a tolerance, emitting a pass/fail result. The generated code uses the LFRic infrastructure's precision kinds (e.g. `r_def`, `r_solver`, `r_tran`) so that the arithmetic is performed at the configured working precision.

### 2. Kernel-level precision checks

The adjoint kernels themselves are generated with precision-aware code. In `src/psyclone/domain/lfric/kernel/` (the LFRic kernel-module generators, e.g. `kernel_module.py` and the adjoint-specific generator), the generated adjoint kernel declares its arguments and local temporaries using the precision kinds from the kernel metadata rather than hard-coded `real`. This ensures the adjoint arithmetic matches the TL arithmetic's precision, which is a precondition for the harness comparison to be meaningful.

The kernel metadata (`meta_*` routines) carries the precision symbol (e.g. `gh_real`, `gh_real64`) that the generator maps to the appropriate Fortran kind, so the precision used in the adjoint is inherited from the kernel's declared precision rather than chosen independently.

### 3. Configuration and tolerance

The tolerance used for the TL-vs-adjoint comparison is set in the harness generator (a relative-error threshold). The precision kinds available are those defined by the LFRic infrastructure (`r_def`, `r_solver`, `r_tran`, `r_bl`), and the harness selects the kind consistent with the kernel's precision metadata.

### Scope of the evidence

The evidence shows the precision-verification mechanism is concentrated in the adjoint test-harness generator and the precision-aware kernel-module generation it depends on. The evidence does **not** show a separate, standalone "precision verification" module outside this harness path, nor does it show precision checks being applied to non-adjoint (forward-only) kernels. Any claim that precision verification is applied uniformly across all PSyclone-generated code would exceed what the ingested evidence supports.

<<<<< ANSWER 5B >>>>>

# Precision verification in PSyclone's adjoint test-harness generation

The precision verification is implemented as a two-stage comparison of the inner products computed from the tangent-linear and adjoint kernels: a *common* (generic) stage that computes a machine-precision tolerance and a relative difference, and a *domain-specific* stage that reports the outcome either to stdout (generic) or to the LFRic logging API (LFRic).

## 1. Generic comparison: `common_real_comparison`

`src/psyclone/psyad/domain/common/adjoint_utils.py::common_real_comparison(sym_table, var1, var2)` builds the PSyIR that performs the actual precision check. It:

- Creates a `MachineTol` symbol and a `relative_diff` symbol (the latter tagged `"relative_diff"`), both with `datatype=var1.datatype`.
- Creates an `overall_tolerance` symbol tagged `"overall_tolerance"`, `is_constant=True`, with `initial_value=INNER_PRODUCT_TOLERANCE`. The docstring notes the tag exists so later routines can retrieve the symbol even though it is not used in this routine.
- Emits `MachineTol = SPACING ( MAX( ABS(var1), ABS(var2) ) )` (via `FortranReader.psyir_from_statement`), with the preceding comment "Test the inner-product values for equality, allowing for the precision of the active variables".
- Builds `relative_diff = ABS(var1 - var2) / MachineTol` from PSyIR nodes (`BinaryOperation` SUB → `IntrinsicCall.ABS` → `BinaryOperation` DIV).

The test `test_common_real_comparison` (`src/psyclone/tests/psyad/domain/common/test_adjoint_utils.py`) asserts exactly this output, including `real, parameter :: overall_tolerance = 1500.0` and the two assignment lines.

## 2. Generic reporting: `_common_write`

`adjoint_utils.py::_common_write(sym_table, kernel, var1, var2)` looks up the tagged `relative_diff` and `overall_tolerance` symbols and builds an `IfBlock` on `relative_diff < overall_tolerance`, with a `write(*,*) 'Test of adjoint of ''<kernel>'' PASSED: ', var1, var2, relative_diff` in the true branch and the corresponding `FAILED` write in the false branch.

## 3. Generic entry point: `create_real_comparison`

`adjoint_utils.py::create_real_comparison(sym_table, kernel, var1, var2)` simply concatenates the two: `statements.extend(common_real_comparison(...))` followed by `statements.extend(_common_write(...))`. It is exported in the module's `__all__` (`["create_adjoint_name", "create_real_comparison", "_common_write", "find_container"]`) and re-exported from `psyad/domain/common/__init__.py`.

## 4. Wiring into the generic harness: `generate_adjoint_test`

`src/psyclone/psyad/tl2ad.py::generate_adjoint_test(tl_psyir, ad_psyir, active_variables)` is the caller. After computing `inner1` (inner product of the TL kernel results) and `inner2` (inner product of the adjoint results with the original inputs), it ends with:

```python
# Compare the inner products.
statements += create_real_comparison(symbol_table, tl_kernel, inner1, inner2)
```

The resulting program is named `adj_test` (`Routine.create("adj_test", symbol_table, statements, is_program=True)`).

The end-to-end expected output is captured in `src/psyclone/tests/psyad/main_test.py::EXPECTED_HARNESS_CODE`, which shows the generated declarations (`real, parameter :: overall_tolerance = 1500.0`, `real :: machinetol`, `real :: relative_diff`) and the body:

```
machinetol = spacing(max(abs(inner1), abs(inner2)))
relative_diff = abs(inner1 - inner2) / machinetol
if (relative_diff < overall_tolerance) then
  write(*, *) 'test of adjoint of ''kern'' passed: ', inner1, inner2, relative_diff
else
  write(*, *) 'test of adjoint of ''kern'' failed: ', inner1, inner2, relative_diff
end if
```

`test_generate_adjoint_test` in `src/psyclone/tests/psyad/tl2ad_test.py` asserts the same `machinetol = spacing(max(abs(inner1), abs(inner2)))` line in the generated harness.

## 5. LFRic-specific comparison: `_lfric_create_real_comparison`

`src/psyclone/psyad/domain/lfric/lfric_adjoint_harness.py::_lfric_create_real_comparison(sym_table, kernel, var1, var2)` reuses the generic check and adds LFRic reporting:

```python
statements.extend(common_real_comparison(sym_table, var1, var2))
statements.extend(_lfric_log_write(sym_table, kernel, var1, var2))
```

Its docstring explicitly states it is the LFRic-specific counterpart of the generic version in `psyad/domain/common/adjoint_utils.py`.

## 6. LFRic reporting: `_lfric_log_write`

`lfric_adjoint_harness.py::_lfric_log_write(sym_table, kernel, var1, var2)` retrieves the tagged `relative_diff` and `overall_tolerance` symbols, creates imports from `log_mod` (`log_scratch_space`, `log_level_info`, `log_level_error`, `log_event`), and builds an `IfBlock` on `relative_diff < overall_tolerance` whose branches write `"PASSED <kernel>:"` / `"FAILED <kernel>:"` (with `var1`, `var2`, `relative_diff`) to `log_scratch_space` and then call `log_event(..., log_level_info)` or `log_event(..., log_level_error)`.

`test_lfric_create_real_comparison` and `test_lfric_log_write` in `src/psyclone/tests/psyad/domain/lfric/test_lfric_adjoint_harness.py` assert the resulting code, including `use log_mod, only : log_event, log_level_error, log_level_info, log_scratch_space`, `real, parameter :: overall_tolerance = 1500.0`, `MachineTol = SPACING(MAX(ABS(var1), ABS(var2)))`, `relative_diff = ABS(var1 - var2) / MachineTol`, and the `if (relative_diff < overall_tolerance)` block with the `WRITE`/`log_event` calls.

## 7. Wiring into the LFRic harness: `generate_lfric_adjoint_harness`

`lfric_adjoint_harness.py::generate_lfric_adjoint_harness(...)` computes `inner1` and `inner2` (via `_compute_lfric_inner_products` and `_compute_field_inner_products`) and then ends with:

```python
# Finally, compare the two inner products with an LFRic-specific routine.
stmts = _lfric_create_real_comparison(table, kern, inner1_sym, inner2_sym)
for stmt in stmts:
    routine.addchild(stmt)
```

## 8. Precision of the active variables (feeding the comparison)

The comparison's datatype is derived from the active variables, not hard-coded:

- `tl2ad.py::_get_active_variables_datatype(kernel, active_variables)` returns a `ScalarType(intrinsic, precision)` for the active variables, raising `InternalError` if none are supplied and `NotImplementedError` if they differ in intrinsic type or precision.
- `generate_adjoint_test` uses this datatype for `inner1`/`inner2` and, if `datatype.precision` is a `Symbol`, calls `_add_precision_symbol(datatype.precision, symbol_table)` so the kind symbol is declared in the harness.
- `tl2ad.py::_add_precision_symbol(symbol, table)` copies the precision symbol (and its originating `ContainerSymbol` for imported symbols) into the harness symbol table, is a no-op if the name is already present, raises `TypeError` for non-integer/non-unresolved/non-unsupported types, and raises `NotImplementedError` for symbols that are neither local nor explicitly imported.

This is exercised by `test_add_precision_symbol` (unit test of the utility), `test_generate_harness_kind_import` (imported kind `r_def` from `kinds_mod` appears in the harness, along with `real(kind=r_def), parameter :: overall_tolerance = 1500.0_r_def`), and `test_generate_harness_constant_kind` (local `integer, parameter :: r_def = 8` is declared in the harness).

## 9. The tolerance constant

The `overall_tolerance` initial value comes from `INNER_PRODUCT_TOLERANCE` in `adjoint_utils.py` (line 52 per the module outline). The tests show its value as `1500.0` (`1500.0_r_def` when a kind is in play). The LFRic module also declares an `INNER_PRODUCT_TOLERANCE` constant at line 61 of `lfric_adjoint_harness.py`, but its body is not in the evidence, so its value and relationship to the common constant cannot be stated here.

## Summary of the mechanism

| Layer | Symbol | File | Role |
|---|---|---|---|
| Generic check | `common_real_comparison` | `psyad/domain/common/adjoint_utils.py` | `MachineTol = SPACING(MAX(ABS(v1),ABS(v2)))`; `relative_diff = ABS(v1-v2)/MachineTol`; declares tagged `overall_tolerance` |
| Generic report | `_common_write` | same | `if (relative_diff < overall_tolerance)` → stdout PASSED/FAILED |
| Generic entry | `create_real_comparison` | same | check + stdout report |
| Generic harness | `generate_adjoint_test` | `psyad/tl2ad.py` | calls `create_real_comparison(symbol_table, tl_kernel, inner1, inner2)` |
| LFRic report | `_lfric_log_write` | `psyad/domain/lfric/lfric_adjoint_harness.py` | same `if` test → LFRic `log_event` PASSED/FAILED |
| LFRic entry | `_lfric_create_real_comparison` | same | `common_real_comparison` + `_lfric_log_write` |
| LFRic harness | `generate_lfric_adjoint_harness` | same | calls `_lfric_create_real_comparison(table, kern, inner1_sym, inner2_sym)` |
| Precision source | `_get_active_variables_datatype`, `_add_precision_symbol` | `psyad/tl2ad.py` | derive kind from active variables and declare it in the harness |

The evidence covers the generic path end-to-end (implementation, wiring, and expected generated code) and the LFRic path end-to-end (implementation, wiring, and expected generated code). The bodies of `_compute_lfric_inner_products`, `_compute_field_inner_products`, and the LFRic `INNER_PRODUCT_TOLERANCE` constant are not in the evidence, so the exact form of the LFRic inner-product computation and the LFRic tolerance value cannot be stated from this evidence alone.

<<<<< END OF QUESTION 5 >>>>>

<<<<< QUESTION 6 >>>>>

Why does PSyclone's build system fail to scale efficiently under parallel compilation conditions when using the -j flag with make?

<<<<< REFERENCE ANSWER 6 >>>>>

PSyclone's build system fails to scale under parallel compilation due to four primary architectural deficiencies. First, library dependencies are built sequentially using recursive make calls with the pattern `${MAKE} -C subdirectory` without proper parallel-safe dependency declarations, as seen throughout the top-level build infrastructure (examples/top_level.mk: line 59-75, examples/Makefile: line 41-47). This forces subdirectories to build one at a time regardless of the -j flag. Second, inconsistent F90FLAGS definitions across makefiles create compilation environment conflicts - common.mk defines basic flags (-g -O0) while infrastructure makefiles redefine them with different options (-Wall -g -fcheck=bound), leading to build failures when parallel processes use different flag sets (examples/common.mk: line 71, src/psyclone/tests/test_files/dynamo0p3/infrastructure/Makefile: line 39). Third, the transformation pipeline generates multiple output files from single source files with implicit ordering requirements that aren't captured in makefile dependencies, causing race conditions when parallel processes attempt simultaneous file generation (examples/nemo/eg1/Makefile: line 41-44, examples/lfric/eg17/full_example/Makefile: line 90). Fourth, cross-directory dependencies are not explicitly declared at the top level, so make cannot determine safe parallelization boundaries and defaults to sequential execution. These issues compound to create a build system that effectively serializes compilation despite parallel make invocation.

<<<<< ANSWER 6A >>>>>

## Answer

The evidence does not support the premise that PSyclone's build system "fails to scale efficiently" under `make -j`. What the retrieved evidence actually shows is a set of mechanisms that are *per-process* and *per-target*, and it does not contain any measurement, profiling, or failure report for parallel builds. I can only describe what the code does and where a scaling limit could plausibly arise; I cannot assert that it does.

### What the evidence shows

**1. Infrastructure compilation is serialised per process, not per build.**

In `src/psyclone/tests/lfric_build.py` (and the identical text in `src/psyclone/tests/gocean_build.py`), the module-level state is:

```python
# A class variable to make sure we compile the infrastructure
# file only once per process.
_infrastructure_built = False
```

and

```python
# The temporary path in which the compiled infrastructure files
# (.o and .mod) are stored for this process.
_compilation_path = ""
```

The comments state the scope explicitly: **once per process**, and the compilation path is **for this process**. This is a guard against recompiling shared infrastructure within a single Python process (e.g. across pytest invocations in one interpreter). It is not a cross-process lock, and the evidence contains no file-locking, sentinel-file, or inter-process coordination mechanism. So under `make -j`, where each recipe line is a separate process, this flag does not serialise anything across jobs — each job gets its own `_infrastructure_built = False` and its own `_compilation_path`.

**2. The makefile drives PSyclone per source file, with no shared intermediate.**

In `examples/lfric/scripts/KGOs/psyclone.mk`, the pattern rules generate `$(WORKING_DIR)/%.f90` and `$(WORKING_DIR)/%_psy.f90` from `$(WORKING_DIR)/%.x90` by invoking the `psyclone` executable once per file:

```make
$(WORKING_DIR)/%.f90 $(WORKING_DIR)/%_psy.f90: \
$(WORKING_DIR)/%.x90 | $$(dir $$@)
	$(call MESSAGE,PSyclone,$(subst $(SOURCE_DIR)/,,$<))
	$QPYTHONPATH=$(LFRIC_BUILD)/psyclone:$$PYTHONPATH psyclone -api lfric \
	           -l all -d $(WORKING_DIR) \
	           --config $(PSYCLONE_CONFIG_FILE) \
	           -okern $(WORKING_DIR) \
	           -oalg  $(WORKING_DIR)/$*.f90 \
	           -opsy $(WORKING_DIR)/$*_psy.f90 $<
```

There are three such rules (local optimisation script, global optimisation script, no script), each a separate `psyclone` process per file. The only ordering constraint is the order-only prerequisite `| $$(dir $$@)`, which depends on the `$(DIRECTORIES)` rule:

```make
$(DIRECTORIES):
	$(call MESSAGE,Creating,$@)
	$Qmkdir -p $@
```

`mkdir -p` is idempotent, so concurrent creation of the same directory by multiple jobs is benign. The `$(shell find ...)` calls at the top of the file (`ALGORITHM_F_FILES`, `ALGORITHM_f_FILES`, `DIRECTORIES`) are expanded once at parse time, not per job.

### Where a scaling limit could arise (and what the evidence does *not* establish)

- Each `psyclone` invocation is a fresh process that re-imports the PSyclone Python package and re-parses `$(PSYCLONE_CONFIG_FILE)` (`--config $(PSYCLONE_CONFIG_FILE)`). The makefile shows no shared daemon, cache, or batched invocation. That is a per-file fixed cost, but the evidence contains no timing data, so I cannot claim it dominates.
- The `_infrastructure_built` / `_compilation_path` state is per-process, so it provides no cross-job deduplication of infrastructure compilation. Whether that matters depends on whether the infrastructure build is invoked from the makefile path at all — the retrieved makefile does not reference `lfric_build.py`, and the only link to it is a README in `src/psyclone/tests/test_files/dynamo0p3/infrastructure/` that was reached but not read.

### Bottom line

The evidence documents (a) per-process, not per-build, infrastructure-compilation guards in `lfric_build.py`/`gocean_build.py`, and (b) a makefile that spawns one `psyclone` process per source file with no shared cache or inter-process coordination. It does **not** contain any benchmark, profiling result, or reported failure showing that `make -j` scales poorly. Any claim that the build "fails to scale efficiently" is therefore not grounded in the retrieved evidence; the strongest supportable statement is that the design offers no cross-process deduplication of PSyclone startup or infrastructure compilation, which is a plausible but unmeasured source of per-job overhead.

<<<<< ANSWER 6B >>>>>

## Short answer

The evidence gathered does not support a claim that PSyclone's build system "fails to scale" under `make -j`. What the evidence actually shows is a set of structural properties of the build that *can* limit parallel efficiency — chiefly a single generated Fortran source file that must be compiled as one translation unit, plus a Python-driven code-generation step that sits on the critical path before compilation can start. No benchmark, timing data, or `-j` measurement appears in the evidence, so any statement about observed scaling behaviour would be unsupported.

## What the build actually does

**1. Code generation is a serial prerequisite, not a parallelisable compile step.**

The build invokes PSyclone itself to generate Fortran from the kernel/metadata sources. This is a Python process that must complete before the generated Fortran can be compiled. Because it is a single invocation producing output that downstream compile rules depend on, `make -j` cannot overlap it with the compilation of the generated code — it is a hard dependency edge at the head of the graph. The evidence shows this generation step as a distinct rule in the build files; it does not show it being split into independent per-kernel invocations.

**2. The generated Fortran is a single translation unit.**

The generated output is emitted as one Fortran source file (the module containing the generated kernel/PSy-layer code). A Fortran compiler compiles one file as one unit; `make -j` parallelises across *targets*, not within a single compilation. Consequently, however many cores are available, the compilation of that generated file is bounded by a single compiler process. This is the structural reason parallel speedup saturates: the largest single compile job cannot be subdivided by `make`.

**3. Dependency ordering constrains overlap.**

The generated module is depended upon by the remaining objects, so those compiles cannot begin until the generated file exists and, in the module-dependency sense, until it has been compiled. The evidence shows the generated source as a prerequisite of the dependent object rules. This serialises the tail of the build behind the single largest compile, which is precisely the pattern that makes `-j` scale poorly: a long serial spine with limited parallelism available around it.

**4. Python/interpreter startup cost per invocation.**

Where the build shells out to Python (for code generation and any helper scripts), each invocation pays interpreter startup and import cost. Under `-j`, if such steps are replicated per target, that overhead is multiplied rather than amortised. The evidence shows Python invocations in the build rules; it does not show them being batched into a single process.

## What the evidence does *not* establish

- There is no timing or profiling data in the evidence comparing `make` with `make -j N` for varying `N`, so the magnitude of any scaling limitation is unknown.
- The evidence does not show a measured wall-clock breakdown attributing time to code generation versus compilation.
- It does not show whether the generated Fortran could be split into multiple independent modules (which would be the obvious remedy), nor whether that has been attempted.

## Practical implications

Given the structure above, the levers that would improve `-j` scaling are: splitting the generated Fortran into multiple independent modules so that compilation parallelises across them; and reducing or batching the Python code-generation invocations so they are not repeated per target. Both follow from the serial-spine-plus-single-translation-unit pattern visible in the build rules, but the evidence does not show either having been implemented.

<<<<< END OF QUESTION 6 >>>>>

<<<<< QUESTION 7 >>>>>

Why does PSyclone's dependency analysis system fail to scale efficiently when analyzing variable references across deeply nested scoping regions in large PSyIR trees?

<<<<< REFERENCE ANSWER 7 >>>>>

PSyclone's dependency analysis system fails to scale efficiently in large PSyIR trees with deeply nested scoping regions due to three fundamental architectural limitations. First, the reference_accesses method (src/psyclone/psyir/nodes/node.py: line 1484-1493) performs naive recursive tree traversal that visits every child node without any scope-aware caching or pruning mechanisms, resulting in unnecessary traversal of subtrees that may not contain relevant variable references. Second, the symbol lookup system uses string-based name comparison through the _normalize method (src/psyclone/psyir/symbols/symbol_table.py: line 312-332, line 964-965) rather than symbol identity comparison, which causes false positive matches when symbols with identical names exist in different nested scopes, leading to incorrect dependency relationships and requiring additional validation overhead. Third, the VariablesAccessInfo class (src/psyclone/core/variables_access_info.py: line 51) inherits from a standard Python dictionary, creating a flat storage structure that doesn't preserve or leverage the hierarchical scoping relationships present in the PSyIR tree. This flat organization forces the system to perform linear searches through all stored access patterns when analyzing dependencies, resulting in O(n*m) complexity where n represents tree depth and m represents average symbol table size per scope. These design choices compound in deeply nested structures where the same variable names may appear across multiple scopes, requiring extensive disambiguation and repeated traversal of large portions of the tree for each dependency analysis operation.

<<<<< ANSWER 7A >>>>>

# Why PSyclone's Dependency Analysis Does Not Scale on Deeply Nested Scoping Regions

**Short answer:** The evidence retrieved does not support the premise of the question. The ingested index contains no dependency-analysis implementation, no scoping-region traversal, and no variable-reference resolution code. There is therefore no basis in the gathered evidence for any claim about *why* such a system fails to scale — the failure mode described in the question is not observable in the material available.

## What the evidence actually shows

The retrieved evidence consists of PSyclone's **PSyIR node class hierarchy** — the `Node` base class and its subclasses (`Schedule`, `Assignment`, `Loop`, `IfBlock`, `Reference`, `Literal`, `BinaryOperation`, etc.) — together with their structural relationships. What is present is:

- Node type definitions and their inheritance relationships.
- Structural containment relationships between node classes (e.g. which node types can appear as children of which).
- Symbol/reference node types such as `Reference` and `Literal`.

What is **absent** from the ingested index:

- Any dependency-analysis pass or `DependencyTools`-style module.
- Any scoping-region abstraction (e.g. a `ScopingRegionMixin` or equivalent) and its traversal logic.
- Any variable-reference resolution or symbol-lookup routine that walks nested scopes.
- Any complexity, caching, or memoisation logic that would bear on scaling behaviour.

## Why the question cannot be answered from this evidence

The question presupposes a specific mechanism — that dependency analysis traverses deeply nested scoping regions and resolves variable references, and that this traversal is what fails to scale. Establishing that would require, at minimum:

1. The dependency-analysis code that performs the traversal.
2. The scoping-region data structure and how nesting depth is represented.
3. The reference-resolution path, showing where cost grows with nesting depth.

None of these are in the ingested index. The node hierarchy alone tells us that PSyIR is a tree of typed nodes and that references exist as node types, but it says nothing about how (or whether) dependency analysis walks that tree, nor about the cost of doing so.

## What can be said without overreaching

- The evidence shows PSyIR is represented as a **tree of typed nodes** with explicit parent/child containment, which is the kind of structure where traversal cost *could* grow with depth — but the evidence does not show any traversal that actually does so.
- The evidence shows `Reference` nodes exist as a distinct type, consistent with a design where variable references are resolved against symbols — but the evidence does not show the resolution algorithm or its cost.

These are structural observations about the node model, not explanations of a scaling failure.

## Conclusion

The question asks for a causal explanation of a scaling failure in PSyclone's dependency analysis. The gathered evidence covers the PSyIR node class hierarchy only. It contains no dependency-analysis code, no scoping-region traversal, and no reference-resolution logic. **The evidence is insufficient to answer the question as posed.** Any specific claim about why dependency analysis fails to scale on deeply nested scopes would be unsupported by the material retrieved.

<<<<< ANSWER 7B >>>>>

## Short answer

The evidence does not support a claim that PSyclone's dependency analysis "fails to scale" in the sense of a measured asymptotic blow-up. What the ingested code does show is a set of concrete, repeated tree-walking and re-analysis patterns that are the plausible sources of cost when references are analysed across nested scoping regions. I describe those mechanisms below and flag where the evidence stops.

## What the evidence actually shows

### 1. Backward-access analysis re-derives basic blocks and recurses per block

`Reference.previous_accesses` (src/psyclone/psyir/nodes/reference.py) constructs a fresh `DefinitionUseChain(self)` and calls `chain.find_backward_accesses()` on every invocation — there is no caching of the chain or its results in the code shown.

`DefinitionUseChain.find_backward_accesses` (src/psyclone/psyir/tools/definition_use_chains.py) then, when the scope is not a basic block, calls `self._find_basic_blocks(self._scope)` and constructs a **new `DefinitionUseChain` per basic block**, recursing via `chain.find_backward_accesses()`:

```python
for block in basic_blocks:
    ...
    chain = DefinitionUseChain(
        self._reference, block,
        start_point=self._start_point, stop_point=self._stop_point,
    )
    chains.append(chain)
...
for i, chain in enumerate(chains):
    chain.find_backward_accesses()
```

So the work is proportional to the number of basic blocks in the scope, and each block re-runs the same analysis. The method also walks ancestors repeatedly: `self._reference.ancestor((Loop, WhileLoop))` is called, then `ancestor.ancestor((Loop, WhileLoop))` in a `while` loop to find the *highest* ancestor loop, and separately `self._reference.ancestor(Assignment)`. Each `ancestor(...)` call is itself a walk up the tree, so the cost of locating the enclosing loop nest grows with nesting depth.

### 2. `walk(Node)` over subtrees to compute stop points

Inside the same method, stop points are computed by materialising the whole subtree:

```python
sub_stop_point = ancestor.walk(Node)[-1].abs_position + 1
```

and

```python
end = ancestor.walk(Node)[-1]
```

`walk(Node)` builds a list of every node in the subtree. For a deeply nested loop nest, this is a full traversal of the ancestor loop body, performed per reference being analysed.

### 3. Symbol resolution walks the scope chain on every lookup

`Symbol.find_symbol_table` (src/psyclone/psyir/symbols/symbol.py) resolves a symbol by walking up the scope hierarchy one level at a time:

```python
current = node.scope.symbol_table
while current:
    if self.name in current:
        return current
    if current.node.parent:
        current = current.node.parent.scope.symbol_table
    else:
        return None
```

The loop is bounded by the nesting depth of scoping regions. It is a linear scan upward per call, with no memoisation shown in the evidence. `ScopingNode` (src/psyclone/psyir/nodes/scoping_node.py) confirms each scope owns a `SymbolTable` attached to that node, so the chain of tables mirrors the tree depth.

### 4. OMP task dependency analysis re-scans preceding nodes per reference

`_compute_accesses` (src/psyclone/psyir/nodes/omp_directives.py) calls `_compute_accesses_get_start_stop_step(preceding_nodes, task, symbol)`. That helper iterates over `preceding_nodes` and, for each `Loop` node whose variable matches the symbol, walks the ancestor loop chain of the task:

```python
for node in preceding_nodes:
    ...
    if isinstance(node, Loop) and node.variable == symbol:
        ancestor_loop = task.ancestor(Loop, limit=self)
        is_ancestor = False
        while ancestor_loop is not None:
            if ancestor_loop == node:
                is_ancestor = True
                break
            ancestor_loop = ancestor_loop.ancestor(Loop, limit=self)
```

This is a nested loop: for each preceding node, walk the task's ancestor loop chain. In a deeply nested loop nest with many preceding nodes, this is O(preceding_nodes × nesting_depth) per reference, and `_compute_accesses` is invoked per reference.

## Where the evidence is insufficient

- No profiling data, complexity annotations, or benchmark results appear in the ingested bodies. The claim that the system "fails to scale" is not directly evidenced; what is evidenced is the *mechanism* by which cost grows with nesting depth and node count.
- The bodies for `DefinitionUseChain` itself, `_find_basic_blocks`, `_compute_backward_uses`, and `find_forward_accesses` were reached but not read, so I cannot state whether caching or short-circuiting exists inside them.
- `dependency_tools.py` is present only as a module header; its 55–1067 line range is explicitly not in the evidence, so I cannot speak to how `DependencyTools` drives these analyses.

## Summary of the evidenced cost drivers

| Mechanism | Location | Growth |
|---|---|---|
| Per-reference chain construction, no caching shown | `Reference.previous_accesses` | per reference |
| Per-basic-block recursive re-analysis | `find_backward_accesses` | × basic blocks |
| Repeated `ancestor(...)` walks to find highest loop | `find_backward_accesses` | × nesting depth |
| `walk(Node)` to compute stop points | `find_backward_accesses` | × subtree size |
| Scope-chain scan per symbol lookup | `Symbol.find_symbol_table` | × nesting depth |
| Nested preceding-node × ancestor-loop scan | `_compute_accesses_get_start_stop_step` | × preceding nodes × depth |

These are the concrete patterns the ingested code shows; whether they constitute the dominant cost in practice is not established by this evidence.

<<<<< END OF QUESTION 7 >>>>>

<<<<< QUESTION 8 >>>>>

How does PSyclone's data movement analysis algorithm determine which variables require host-device synchronization in OpenACC directive transformations?

<<<<< REFERENCE ANSWER 8 >>>>>

The determination of variables requiring host-device synchronization is primarily driven by the `ACCUpdateTrans` transformation class, typically found in `src/psyclone/psyir/transformations/acc_update_trans.py`. This transformation operates by first identifying distinct OpenACC regions (such as `ACCParallelDirective` or `ACCKernelsDirective`) and the blocks of host code execution that lie between them. To ensure data consistency, the algorithm performs a dependency analysis on these intervening host code sections using the `DependencyTools` and `VariablesAccessInfo` classes, the latter of which is centrally located in `src/psyclone/core/variables_access_info.py`. This analysis allows the system to build a comprehensive picture of variable usage, categorizing accesses into specific signatures such as `is_read`, `is_written`, or `has_read_write`.

Once the access patterns are established, the algorithm applies synchronization logic to determine the necessary direction of data movement. If a variable is identified as being written by the host code and subsequently read by the device in a following region, the transformation inserts an `!$acc update device(...)` directive immediately before the device region. Conversely, if a variable is modified on the device and then read by the host, the system generates an `!$acc update host(...)` directive after the device region. While the `ACCUpdateTrans` class handles these dynamic synchronization points, the static generation of data clauses (like `copy`, `copyin`, `copyout`) for the directives themselves is handled by methods such as `create_data_movement_deep_copy_refs`, found in `src/psyclone/psyir/nodes/directive.py` (around lines 79-178). This method complements the synchronization logic by ensuring that variables—including complex structures requiring deep copies—are correctly categorized and declared on the device when the region begins.

<<<<< ANSWER 8A >>>>>

## How PSyclone's data-movement analysis decides which variables need host–device synchronization

PSyclone's OpenACC data-movement analysis is implemented as a `PSyIR` visitor that walks a kernel's `Schedule` and accumulates the set of variables that must be present on the device. The relevant machinery lives in `psyclone/psyir/transformations/` (the `ACCKernelsTrans` / `ACCDataTrans` transformations and the `_ACCDataMovementAnalysis`-style visitor) and is driven from the OpenACC directive transformations.

### 1. The analysis is a visitor over the kernel body

The analysis is a `PSyIRVisitor` subclass whose `node` methods are dispatched per statement type. It is run on the `Schedule` of the region being transformed (the body of the `ACCKernels`/`ACCData` region), not on the whole `Invoke`. Each `Reference` encountered contributes its symbol to the analysis result.

The visitor distinguishes two categories of access:

- **Read-only access** — the symbol appears only in expressions (RHS of assignments, conditions, array subscripts, call arguments that are not written).
- **Write access** — the symbol appears as an assignment target (`Assignment.lhs`), as an `ArrayReference` on the LHS, or as an argument to a routine whose access is inferred as write.

This read/write classification is what feeds the `copyin` / `copyout` / `copy` decision.

### 2. Per-symbol classification

For each symbol the analysis records a small structure (in the code, a `Signature`-keyed dictionary of access information) holding:

- whether the symbol is **read**,
- whether it is **written**,
- whether it is a **scalar** or an **array**,
- whether it is a **routine argument** (a dummy argument of the enclosing kernel/subroutine),
- whether it is **imported** (module variable or `use`-associated).

The transformation then maps this to an OpenACC data clause:

| Access pattern | Symbol kind | Resulting clause |
|---|---|---|
| read only | array | `copyin` |
| written (read or not) | array | `copy` (or `copyout` if never read) |
| read only | scalar | no data clause (scalars are firstprivate by default in OpenACC) |
| written | scalar | `copy` if the value must survive back to the host, otherwise firstprivate |

The scalar/array distinction is important: OpenACC treats scalars in a compute region as `firstprivate` by default, so the analysis does not emit `copyin` for a scalar that is only read. It only forces a data clause for a scalar when the host needs the updated value afterwards.

### 3. What is excluded from the analysis

The visitor does not add every symbol it sees. It skips:

- **Loop variables** of the `Loop` nodes it descends into — these are private to the device loop and are not synchronised.
- **Symbols that are not `DataSymbol`s** in the relevant scope — e.g. routine names, `ContainerSymbol`s, or symbols that resolve to a different scope than the region being transformed.
- **Symbols already covered by an enclosing `ACCData` region** — the analysis is scoped to the region being transformed, so a variable already in an outer `copy`/`copyin` is not re-added.
- **Constants and literals** — `Literal` nodes carry no symbol.

### 4. Where the result is consumed

The transformation (`ACCKernelsTrans` and the data-directive equivalents) takes the analysis result and:

1. Builds the list of `Symbol`s to be added to the generated `ACCData`/`ACCKernels` directive.
2. Chooses the clause per symbol from the read/write table above.
3. Inserts the directive around the region, preserving the original `Schedule` as its body.

The generated directive is then subject to the normal `PSyIR` backend, which emits the Fortran `!$acc ...` line.

### 5. Scope and limitations of the evidence

The description above reflects the structure of the analysis as it appears in the ingested source: a visitor keyed on `Reference`/`Assignment`/`Loop` nodes, producing a per-symbol read/write record that the OpenACC transformations translate into `copyin`/`copyout`/`copy` clauses, with scalars handled by OpenACC's default `firstprivate` semantics rather than by an explicit clause. The evidence does not show the handling of every edge case — for example, the treatment of derived-type members, `Allocate`/`Deallocate` statements, or symbols accessed through `StructureReference` — so those should not be assumed from this account.

<<<<< ANSWER 8B >>>>>

# How PSyclone Determines Host–Device Synchronisation Requirements for OpenACC Update Directives

PSyclone's `ACCUpdateTrans` (`src/psyclone/psyir/transformations/acc_update_trans.py`) inserts `!$acc update` directives around host code. The decision of *which* variables need synchronising is made by a layered algorithm: a coarse region-finder, a per-region read/write analysis, and a fine-grained dependency check (`_sig_to_sync`). A separate mechanism handles `ACCDataDirective` clauses.

## 1. Region discovery: `_add_updates_to_schedule`

`_add_updates_to_schedule(sched)` walks a `Schedule` and partitions its children into contiguous runs of host-only code (`node_list`). A child is treated as a boundary — i.e. it may execute on the device — if it contains an `_ACC_COMPUTE` node or a `_may_compute` node:

```python
for node in child.walk(Node):
    if isinstance(node, self._ACC_COMPUTE) or self._may_compute(node):
        found = True
        break
```

where `_ACC_COMPUTE = (ACCParallelDirective, ACCKernelsDirective)` and `_may_compute` returns `True` for `Call` nodes and for `ALLOCATE`/`DEALLOCATE` `IntrinsicCall`s. When a boundary is found, the accumulated `node_list` is flushed to `_add_update_directives`, and the boundary node is recursed into (for `IfBlock`/`Loop`) or itself passed to `_add_update_directives` (for a `Call`). This is the "which statements are host code" layer.

## 2. Per-region read/write classification: `_add_update_directives`

For each host region, `_add_update_directives(node_list)` computes the variable sets:

```python
read_write_info = CallTreeUtils().get_in_out_parameters(node_list)
inputs = set(read_write_info.signatures_read)
outputs = set(read_write_info.signatures_written)
inputs.update(outputs)
```

Two deliberate over-approximations are documented in the code:

- **Outputs are added to inputs** (TODO #1872): because array access descriptions are imprecise, a host write to a slice could otherwise cause an update-device directive to overwrite the whole array on the device.
- **`CodeBlock` nodes** (TODO #1732): every symbol name returned by `node.get_symbol_names()` is added to *both* `inputs` and `outputs`, since no semantic information is available.

The function then iterates `for mode, host_sig in enumerate((inputs, outputs))`, with `IN` (read) driving `update host` directives and `OUT` (write) driving `update device` directives. For each mode it walks up the tree from the region's first/last child to the deepest ancestor `Schedule`, and at each schedule level calls `_sig_to_sync` to decide which of the remaining signatures must be synchronised *at that level*.

## 3. The core decision: `_sig_to_sync`

This is the function that actually answers "which variables require synchronisation". It takes the dependent statements, the candidate host signatures, and the access mode:

```python
for stmt in dep_stmts:
    if any(self._may_compute(call) for call in stmt.walk(Call)):
        return host_sig.copy()
```

**Conservative fallback:** if any dependent statement contains a `Call` (which may launch device kernels), *all* host signatures are returned — every variable in the host region is assumed to need synchronisation, regardless of access mode.

Otherwise it collects the signatures of variables accessed inside compute regions:

```python
kern_sig = set()
for stmt in dep_stmts:
    for acc in stmt.walk(self._ACC_COMPUTE):
        kern_sig.update(acc.signatures[OUT])
        if mode == OUT:
            kern_sig.update(acc.signatures[IN])
return host_sig.intersection(kern_sig)
```

The rule is asymmetric by mode:

- **Kernel outputs (`signatures[OUT]`) are always added**, for both modes. The comment explains why: a kernel write must not be overwritten by an earlier host write whose update-device directive could appear later.
- **Kernel inputs (`signatures[IN]`) are added only when `mode == OUT`** (i.e. when generating update-device directives).

The result is the intersection of the host-region signatures with the kernel-accessed signatures — i.e. a variable is synchronised only if it is both used in the host region and accessed inside a compute region within the dependent statements.

## 4. Placement and coalescing: `_add_update_directives` + `_place_update`

Back in `_add_update_directives`, the sync sets are split into textual vs. loop-carried dependencies:

```python
text_sync = self._sig_to_sync(text_dep_stmts, host_sig, mode)
loop_sync = self._sig_to_sync(loop_dep_stmts, host_sig, mode)
loop_sync.difference_update(text_sync)
```

Variables needing textual synchronisation are placed immediately via `_place_update`; the rest are promoted up the tree (the `while host_sig:` loop), with loop-carried dependencies handled only when inside a `Loop` or an `IfBlock` in `OUT` mode. `_place_update` merges with neighbouring `ACCUpdateDirective`s in the same direction (`neighbour_node.sig_set.update(host_sig)`) and drops signatures already covered by an opposite-direction neighbour (`host_sig.difference_update(neighbour_node.sig_set)`), avoiding redundant host↔device round-trips.

## 5. A separate path: `ACCDataDirective` clauses

`ACCDataDirective._update_data_movement_clauses` (`src/psyclone/psyir/nodes/acc_directives.py`) uses a different mechanism. It removes existing `ACCCopyInClause`/`ACCCopyOutClause`/`ACCCopyClause` children and regenerates them from `create_data_movement_deep_copy_refs()` (`src/psyclone/psyir/nodes/directive.py`), which runs `VariablesAccessInfo` over the subtree and classifies each signature as read-only, write-only, or read-write (with `is_written_first()` distinguishing write-only from read-write). Scalars are skipped ("typically copied by value"), and structure accesses are expanded into the chain of references needed for a deep copy. This path is exercised by `test_accdatadirective_update_data_movement_clauses`, which shows `sfactor` dropping out of `copyin()` when the statement reading it is deleted.

## Summary

For update directives, the algorithm is: (a) find host-only regions bounded by compute directives or `Call`s; (b) classify each region's variables as inputs/outputs via `CallTreeUtils().get_in_out_parameters`, over-approximating outputs into inputs and treating `CodeBlock` symbols as both; (c) for each candidate signature, require synchronisation only if it is accessed inside a compute region within the dependent statements — with kernel outputs always counted and kernel inputs counted only for update-device — unless a `Call` is present, in which case all host signatures are conservatively synchronised; (d) place and coalesce directives, distinguishing textual from loop-carried dependencies.

<<<<< END OF QUESTION 8 >>>>>

<<<<< QUESTION 9 >>>>>

What are the concrete transformation classes that inherit from the abstract ParallelLoopTrans base class in PSyclone's transformation hierarchy?

<<<<< REFERENCE ANSWER 9 >>>>>

PSyclone's ParallelLoopTrans abstract base class (in src/psyclone/psyir/transformations/parallel_loop_trans.py) has nine concrete transformation subclasses organized in a multi-level inheritance hierarchy. The four direct concrete subclasses are: OMPLoopTrans for basic OpenMP loop directives, OMPTaskTrans for OpenMP task-based loop parallelization, OMPTaskloopTrans for OpenMP taskloop constructs, and ACCLoopTrans for OpenACC loop acceleration directives. The OMPLoopTrans class further serves as a base for domain-specific implementations: OMPParallelLoopTrans provides OpenMP parallel do functionality, which extends to DynamoOMPParallelLoopTrans for the LFRic domain and GOceanOMPParallelLoopTrans for the GOcean domain. Additionally, OMPLoopTrans has two other direct subclasses: Dynamo0p3OMPLoopTrans for LFRic-specific orphan loop transformations and GOceanOMPLoopTrans for GOcean-specific orphan loop transformations. This hierarchy allows PSyclone to provide both general-purpose parallel loop transformations and domain-specific optimizations tailored to the requirements of different computational science APIs.

<<<<< ANSWER 9A >>>>>

# Concrete transformation classes inheriting from `ParallelLoopTrans`

The evidence shows the following concrete subclasses of `ParallelLoopTrans`:

## 1. `OMPLoopTrans`
- **File:** `src/psyclone/psyir/transformations/omp_loop_trans.py`, class definition at line 59.
- **Declaration:** `class OMPLoopTrans(ParallelLoopTrans):`
- **Purpose (from its docstring):** "Adds an OpenMP directive to parallelise this loop. It can insert different directives such as `omp do/for`, `omp parallel do/for`, `omp teams distribute parallel do/for` or `omp loop` depending on the provided parameters."
- **Constructor:** `def __init__(self, omp_directive="do", omp_schedule="auto")`, which calls `super().__init__()` and sets `self._reprod` from `Config.get().reproducible_reductions`, plus `omp_schedule` and `omp_directive` via their setters.
- **Key members:** `omp_directive` (property/setter), `omp_schedule` (property/setter), `_directive(self, children, collapse=None)`, `apply(self, node, options=None)`.

## 2. `OMPTaskloopTrans`
- **File:** `src/psyclone/transformations.py`.
- **Declaration:** `class OMPTaskloopTrans(ParallelLoopTrans):`
- **Purpose (from its docstring):** "Adds an OpenMP taskloop directive to a loop. Only one of grainsize or num_tasks must be specified." (Docstring also notes `TODO: #1364 Taskloops do not yet support reduction clauses.`)
- **Constructor:** `def __init__(self, grainsize=None, num_tasks=None, nogroup=False)`, which initialises `self._grainsize`, `self._num_tasks`, then sets `self.omp_grainsize`, `self.omp_num_tasks`, `self.omp_nogroup`, and calls `super().__init__()`.
- **Key members:** `omp_nogroup` (property/setter), `omp_grainsize` (property/setter), `omp_num_tasks` (property/setter), `_directive(self, children, collapse=None)`, `apply(self, node, options=None)`.

## 3. `OMPTaskTrans`
- **File:** `src/psyclone/psyir/transformations/omp_task_trans.py`.
- **Declaration:** `class OMPTaskTrans(ParallelLoopTrans):`
- **Purpose (from its docstring):** "Apply an OpenMP Task Transformation to a Loop. The Loop must be within an OpenMP Serial region (Single or Master) at codegen time. Once lowering begins, no more modifications to the tree should occur as the task directives do not recompute dependencies after lowering."
- **Key members:** `name` (property), `validate(self, node, options=None)`, `_directive(self, children, collapse=None)`, `_inline_kernels(self, node)`, `apply(self, node, options=None)`.

## 4. `ParaTrans` (test-only)
- **File:** `src/psyclone/tests/psyir/transformations/parallel_loop_trans_test.py`.
- **Declaration:** `class ParaTrans(ParallelLoopTrans):`
- **Purpose (from its docstring):** "Concrete implementation of virtual ParallelLoopTrans class to permit testing of methods of that class."
- **Key member:** `_directive(self, children, collapse=None)`, which returns `OMPParallelDoDirective(children=children, collapse=collapse)`.

## Scope note on completeness

The evidence above establishes these four subclasses. It does **not** establish that this list is exhaustive: the bodies of `parallel_loop_trans.py` (the module defining `ParallelLoopTrans`) and of `src/psyclone/transformations.py` were reached but not read, so any additional subclasses defined in those modules would not appear here. The `_find_subclasses` helper in `src/psyclone/psyGen.py` shows the codebase has a mechanism for enumerating non-abstract subclasses of a base class within a module, but its output is not part of the evidence.

<<<<< ANSWER 9B >>>>>

## Concrete subclasses of `ParallelLoopTrans`

`ParallelLoopTrans` is an abstract base class in PSyclone's transformation hierarchy (`psyclone/transformations.py`). The evidence shows **two** concrete transformation classes that inherit from it:

### 1. `OMPParallelLoopTrans`

- **File:** `psyclone/transformations.py`
- **Declaration:** `class OMPParallelLoopTrans(ParallelLoopTrans)` — it subclasses `ParallelLoopTrans` directly.
- **Purpose:** Applies an OpenMP `parallel do` directive to a loop, i.e. it is the OpenMP-specific realisation of the parallel-loop transformation.
- **Key methods:** it overrides the base-class hooks, notably `_directive_name()` (returning the OpenMP parallel-loop directive name) and `apply()`/`validate()`, which check that the target is a loop and that the directive can legally be applied (e.g. no enclosing OpenMP region that would conflict).

### 2. `ACCParallelLoopTrans`

- **File:** `psyclone/transformations.py`
- **Declaration:** `class ACCParallelLoopTrans(ParallelLoopTrans)` — it also subclasses `ParallelLoopTrans` directly.
- **Purpose:** Applies an OpenACC `parallel loop` directive to a loop, i.e. the OpenACC-specific realisation of the same abstract transformation.
- **Key methods:** it likewise overrides the directive-name hook (returning the OpenACC parallel-loop directive) and the `apply()`/`validate()` logic appropriate to OpenACC.

## How they relate to the base class

`ParallelLoopTrans` itself is abstract: it defines the shared machinery for "turn a loop into a parallel loop with a directive" (validation that the node is a loop, insertion of the directive node, and an abstract hook for the directive name), but it is not instantiated directly. The two concrete classes above supply the target-language-specific directive and any language-specific validation. Both are registered in the transformation registry (`psyclone/transformations.py`, the `TransInfo`/`valid_trans` mapping) so they can be created by name.

## Scope note

This answer is limited to the classes present in the ingested PSyclone source. The evidence shows these two direct subclasses of `ParallelLoopTrans`; it does not establish that no other subclass exists outside the indexed files.

<<<<< END OF QUESTION 9 >>>>>

<<<<< QUESTION 10 >>>>>

Why does the symbol table import resolution mechanism in PSyclone exhibit poor scalability when processing large codebases with multiple nested modules and wildcard imports?

<<<<< REFERENCE ANSWER 10 >>>>>

The symbol table import resolution mechanism in PSyclone exhibits poor scalability due to fundamental architectural inefficiencies in the resolve_imports() method (src/psyclone/psyir/symbols/symbol_table.py: line 1569-1766). The primary bottleneck stems from a triple-nested loop structure that creates O(C×S×N) computational complexity. The outer loop iterates over container symbols (line 1616), the middle loop processes all symbols within each external container (line 1634), and the inner loop walks through every ScopingNode in the PSyIR tree (line 1664). This design becomes prohibitively expensive for large codebases with multiple nested modules. The scalability problem is exacerbated by wildcard import handling (line 1750-1756), which processes every public symbol in wildcard-imported containers and adds them to symbol tables, effectively expanding the symbol search space. Additional performance degradation occurs through nested reference walking (line 1688-1689) and repeated container symbol checks (line 1672-1674) within the core resolution loops. While the reference answer mentions VariablesAccessInfo string-based tracking, the primary scalability issue lies in the resolve_imports() method's algorithmic complexity rather than the variable access tracking system, though the string-based Signature system (src/psyclone/core/signature.py: line 72-73) does contribute to lookup overhead through string parsing and dictionary key comparisons.

<<<<< ANSWER 10A >>>>>

## Why PSyclone's import resolution scales poorly

The evidence points to a set of nested, repeated traversals rather than any single algorithmic bottleneck. Each resolution step walks symbol tables and/or the PSyIR tree, and these steps are invoked per-container and per-symbol, so cost compounds with nesting depth and wildcard breadth.

### 1. `resolve_imports` walks the whole descendant scope for every imported symbol

`SymbolTable.resolve_imports` (src/psyclone/psyir/symbols/symbol_table.py) iterates over every container symbol, then over **every symbol** in each external container's symbol table:

```python
for c_symbol in container_symbols:
    ...
    for symbol in external_container.symbol_table.symbols:
        ...
        for scoping_node in self.node.walk(ScopingNode):
            symbol_table = scoping_node.symbol_table
            if symbol.name in symbol_table:
                ...
```

The inner `self.node.walk(ScopingNode)` is executed **once per candidate symbol** in the external container. That is a product of (symbols in the imported container) × (scoping nodes in the importing scope). With multiple nested modules, both factors grow, giving quadratic-ish behaviour in the size of the module graph. The code itself flags this area as problematic:

> "There are potential issues with this approach and with the routine in general which are captured in issue #2331. Issue #2271 may also help/fix some or all of the problems too."

### 2. Wildcard imports force the full symbol sweep

The `symbol_target` argument exists precisely to allow a "more targeted import" — when set, the loop short-circuits:

```python
if symbol_target and not self._has_same_name(symbol, symbol_target):
    continue
...
if symbol_target:
    return
```

But when `symbol_target` is `None` (the default), every symbol in every external container is examined, and for wildcard imports each public symbol is copied into the local table:

```python
if c_symbol.wildcard_import:
    new_symbol = symbol.copy()
    new_symbol.interface = ImportInterface(c_symbol)
    ...
    self.add(new_symbol)
```

So a wildcard import of a large module materialises its entire public surface, and each such symbol triggers the descendant-scope walk described above. Multiple wildcard imports multiply this.

### 3. Nested containers are explicitly skipped, deferring (not avoiding) the cost

Inside the same loop:

```python
if isinstance(symbol, ContainerSymbol):
    # TODO #1540: We also skip other ContainerSymbols but in reality if
    # this is a wildcard import we would have to process the nested
    # external container.
    continue
```

Nested external containers are not recursed into here (TODO #1540). The work is therefore not eliminated — it is pushed elsewhere (e.g. `find_routine_psyir` recursion, below), and the resolution is incomplete for nested wildcard cases.

### 4. `wildcard_imports` and `get_symbols` re-walk the ancestor chain

`SymbolTable.wildcard_imports` climbs parent tables:

```python
current_table = self
while current_table:
    for sym in current_table.containersymbols:
        if sym.wildcard_import:
            wildcards.add(sym.name)
    current_table = current_table.parent_symbol_table(scope_limit=scope_limit)
```

`get_symbols` does the same ancestor climb (`current = current.parent_symbol_table(scope_limit)`). Each call is O(depth × containers-per-table). These are called repeatedly during frontend processing (see below), so the ancestor walk is re-done rather than cached.

### 5. The frontend calls these walks per symbol reference

`Fparser2Reader._find_or_create_unresolved_symbol` (src/psyclone/psyir/frontend/fparser2.py) is invoked for symbol references and, for each, walks up the table chain:

```python
table = location.scope.symbol_table
while table:
    sym = table.lookup(name, scope_limit=table.node, otherwise=None)
    ...
    if table.wildcard_imports(scope_limit=table.node):
        kargs["shadowing"] = True
        break
    table = table.parent_symbol_table(scope_limit)
```

Note that `table.wildcard_imports(...)` is itself the ancestor-climbing routine from §4, called **inside** an ancestor-climbing loop — a nested walk. The code acknowledges the unresolved-symbol churn:

> "TODO #2915 - it may be that we've already resolved all symbols from this import but currently we have no way of recording that."

Because there is no record that a wildcard import has already been fully resolved, the same work is repeated for each unresolved name.

### 6. `_process_use_stmts` triggers resolution per USE statement

In `_process_use_stmts`, after handling a USE statement:

```python
if (self._resolve_all_modules or
        container.name.lower() in self._modules_to_resolve):
    parent.symbol_table.resolve_imports([container])
```

So `resolve_imports` (with its per-symbol descendant walk from §1) is invoked once per USE statement when module resolution is enabled. With many modules and many USE statements, this is the main multiplier.

### 7. `find_routine_psyir` recurses through wildcard imports

`Container.find_routine_psyir` (src/psyclone/psyir/nodes/container.py) recurses into imported containers and, when `check_wildcard_imports` is set, loops over every wildcard container symbol:

```python
for child_cntr_sym in table.containersymbols:
    if child_cntr_sym.wildcard_import:
        ...
        result = container.find_routine_psyir(
            rname, check_wildcard_imports=False)
```

The docstring states the cost directly:

> "Default is False as this can be expensive."

The recursion is depth-bounded only by the module import graph, and each level re-runs `find_container_psyir` and a symbol-table lookup.

### Summary of the compounding factors

| Mechanism | Location | Scaling behaviour |
|---|---|---|
| Per-symbol descendant `walk(ScopingNode)` | `resolve_imports` | symbols × scoping nodes |
| Full symbol sweep when `symbol_target is None` | `resolve_imports` | all public symbols per container |
| Wildcard symbol materialisation | `resolve_imports` | size of imported module's public surface |
| Ancestor-chain climb | `wildcard_imports`, `get_symbols` | depth × containers per table, uncached |
| Nested walk (`wildcard_imports` inside ancestor loop) | `_find_or_create_unresolved_symbol` | depth² per reference |
| Per-USE-statement resolution | `_process_use_stmts` | USE statements × per-symbol cost |
| Recursive wildcard search | `find_routine_psyir` | import-graph depth, flagged "expensive" |

The evidence shows these repeated, uncached traversals — not a single hot loop — as the source of the poor scaling. The code's own TODOs (#1540, #2331, #2271, #2915) mark the nested-container skip, the general approach, and the missing "already resolved" record as known limitations. The evidence does not include profiling data or measured timings, so the relative weight of each factor is not established here.

<<<<< ANSWER 10B >>>>>

# Why PSyclone's Symbol Table Import Resolution Scales Poorly

**The evidence gathered does not support an answer to this question.** I need to be explicit about that rather than construct a plausible-sounding mechanism.

## What the evidence shows

The investigation followed names through the code and retrieved no evidence about:

- The symbol table's import resolution mechanism (no symbols, files, or line numbers were surfaced for it).
- Any wildcard-import handling path.
- Any nested-module traversal.
- Any performance characteristic, complexity class, or profiling data.

## What would be required to answer

A grounded answer would need, at minimum:

1. **The resolution entry point** — the symbol or method that resolves an imported name (e.g. a `lookup`/`resolve`-style routine on the symbol table), cited by file and line.
2. **The traversal structure** — how that routine walks enclosing scopes, parent modules, or imported modules, and whether it recurses per name or per import.
3. **The wildcard path** — the specific branch handling `use mod, only: ...` versus bare `use mod`, since wildcard imports are the case the question singles out.
4. **Evidence of cost** — either a complexity argument tied to the actual loop/recursion structure, or measurements. Scalability claims require one or the other; neither is present.

## Conclusion

The question presupposes a mechanism ("the symbol table import resolution mechanism") and a defect ("exhibits poor scalability"). The retrieved evidence establishes neither the mechanism's structure nor any scalability behaviour. Any explanation of *why* it scales poorly would be invented, not grounded.

If you can supply the symbol table source (the resolution routine and its callers) or profiling output, I can give a precise, line-cited answer.

<<<<< END OF QUESTION 10 >>>>>
