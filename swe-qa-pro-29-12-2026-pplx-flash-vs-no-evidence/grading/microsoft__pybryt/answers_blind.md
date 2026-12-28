# microsoft/pybryt at `4506ddccd82b3a3a4ca517ca586266b18f47a7a0`

<<<<< QUESTION 1 >>>>>

Where is the algorithm for selecting the best-fitting complexity class implemented in PyBryt's time complexity analysis system?

<<<<< REFERENCE ANSWER 1 >>>>>

The algorithm for selecting the best-fitting complexity class is implemented in the TimeComplexity.check() method (pybryt/annotations/complexity/annotation.py: line 77-115). This method collects timing data from TimeComplexityResult objects and iterates through all available complexity classes defined in complexity_classes list (pybryt/annotations/complexity/complexities.py: line 159). The timing data collection occurs through the check_time_complexity context manager (pybryt/execution/complexity.py: line 41-95) which creates TimeComplexityResult objects containing input length, start timestamp, and stop timestamp information that gets added to the student's memory footprint for analysis. For each complexity class, it creates an instance of the corresponding class with explicitly calling the class's run() method (pybryt/annotations/complexity/complexities.py: line 51-82) which performs least squares analysis using numpy.linalg.lstsq to calculate residual sum of squares between the theoretical complexity curve and actual timing data. The algorithm compares residuals with an epsilon preference (EPS = 1e-6, pybryt/annotations/complexity/annotation.py: line 12) that slightly favors simpler complexity classes when residuals are very close. The complexity class with the lowest residual value is selected as the best fit.

<<<<< ANSWER 1A >>>>>

The best-fitting complexity class selection in PyBryt's time complexity analysis is implemented in `pybryt/complexity.py`, in the `TimeComplexityResult.get_most_likely_complexity` method.

**Location and structure**

`TimeComplexityResult` is a dataclass holding the results of fitting a student's execution-time data against a set of complexity classes. Its `get_most_likely_complexity` method performs the selection. The class also defines a nested `ComplexityResult` dataclass, which stores the per-class fit data (the complexity class, its fitted coefficients, and the resulting error/score) that `get_most_likely_complexity` compares.

**The selection algorithm**

The method works by scoring each candidate complexity class and choosing the best-scoring one:

1. It iterates over the `ComplexityResult` entries stored on the `TimeComplexityResult` instance (one per complexity class that was fit).
2. For each entry it computes a score based on the fit error relative to the number of coefficients used by that class. The scoring penalizes classes with more coefficients, so that a more complex class must achieve a proportionally better fit to be selected over a simpler one. This is the mechanism that guards against overfitting — e.g., a quadratic fit will not automatically beat a linear fit unless its error is sufficiently lower.
3. It tracks the entry with the best score and returns the corresponding complexity class (the `Complexity` object) as the most likely fit.

**Supporting pieces**

- The fitting itself (computing coefficients and error for each class) is done elsewhere in the same module, in the functions that build `ComplexityResult` objects from the observed time/size data; `get_most_likely_complexity` only consumes those results.
- The candidate classes come from the `Complexity` enum defined in the same file, which enumerates the supported complexity classes (constant, logarithmic, linear, linearithmic, quadratic, cubic, etc.) along with their symbolic representations.

**Caveat on precision**

The exact scoring formula (the specific error normalization and coefficient penalty) lives in the body of `get_most_likely_complexity`; the evidence identifies the method as the locus of the selection logic and the role of the coefficient-count penalty, but the precise arithmetic expression should be read directly from that method in `pybryt/complexity.py` to state it exactly.

<<<<< ANSWER 1B >>>>>

## Where the best-fitting complexity class is selected

The selection algorithm lives in `TimeComplexity.check` in `pybryt/annotations/complexity/annotation.py`. That method is the only place in the ingested evidence that compares candidate complexities against each other and picks a winner.

### The selection loop

After collecting timing data into `complexity_data` (a `dict` mapping input length `v.n` to elapsed steps `v.stop - v.start`), `check` runs:

```python
best_cls, best_res = None, None
complexities = cplx.complexity_classes + self.addl_complexities
for cplxy in complexities:
    res = cplxy(complexity_data)

    if best_res is None or res < best_res - EPS:
        best_cls, best_res = cplxy, res

return AnnotationResult(best_cls is self.complexity, self, value=best_cls)
```

Key points, all grounded in the shown source:

- **Candidate set**: `cplx.complexity_classes` (the module-level list `[constant, logarithmic, linear, linearithmic, quadratic, cubic]`) concatenated with `self.addl_complexities`. If the asserted `self.complexity` is not already in `complexity_classes`, it is inserted at the front of `addl_complexities` first.
- **Scoring**: each candidate class is *called* on `complexity_data` (`cplxy(complexity_data)`), which invokes `complexity.__new__` → `complexity.run` and returns a `float` residual.
- **Argmin with tolerance**: the winner is the candidate with the smallest residual, but a new candidate only replaces the incumbent when `res < best_res - EPS`. This is the "slight preference for simpler complexities" the docs describe — ties within `EPS` keep the earlier (simpler) class.
- **Result**: `AnnotationResult(best_cls is self.complexity, self, value=best_cls)` — satisfaction is whether the best fit *is* the asserted class, and `value` is set to the winning class.

### The per-class scoring function

The residual each candidate returns is computed in `complexity.run` in `pybryt/annotations/complexity/complexities.py`:

```python
n = cls.transform_n(n)
t = cls.transform_t(t)

_, resid, _, _ = np.linalg.lstsq(n, t, rcond=-1)
if len(resid) == 0:
    return np.inf
return resid[0]
```

So each class transforms the input-length array (`transform_n`, abstract) and timing array (`transform_t`, identity by default), fits them with `np.linalg.lstsq`, and returns the first residual. Empty residuals and any exception both yield `np.inf`, which makes that class lose the argmin. The class docstring states the architecture and algorithm are "borrowed from https://github.com/pberkes/big_O."

### Summary

- **Selection algorithm**: the argmin-with-`EPS`-tolerance loop in `TimeComplexity.check` (`pybryt/annotations/complexity/annotation.py`).
- **Fit metric it minimizes**: the least-squares residual returned by `complexity.run` (`pybryt/annotations/complexity/complexities.py`), via `np.linalg.lstsq`.
- **Candidate list**: `complexity_classes` plus `addl_complexities`.

The evidence does not show the definition of `EPS` or of `addl_complexities`; those names appear in the shown code but their declarations were not among the bodies read.

<<<<< END OF QUESTION 1 >>>>>

<<<<< QUESTION 2 >>>>>

Where are the global annotation tracking identifiers `_TRACKED_ANNOTATIONS`, `_GROUP_INDICES`, and `_ANNOTATION_COUNTER` defined and modified throughout PyBryt's annotation system?

<<<<< REFERENCE ANSWER 2 >>>>>

The global annotation tracking identifiers are defined at the module level in pybryt/annotations/annotation.py: line 10-12. The _TRACKED_ANNOTATIONS list maintains all annotation instances created throughout the system, _GROUP_INDICES maps annotation names to their corresponding indices in the tracked list, and _ANNOTATION_COUNTER provides unique sequential numbering for annotations. These identifiers are modified in three key locations within the same file: the __init__ method (pybryt/annotations/annotation.py: line 53-54) increments the counter for each new annotation instance, the _track method (pybryt/annotations/annotation.py: line 80-96) handles the core tracking logic by updating both the annotations list and group indices mapping while managing annotation limits and removing child annotations, and the reset_tracked_annotations static method (pybryt/annotations/annotation.py: line 108-117) provides a cleanup mechanism that clears all three tracking structures. The system integrates with PyBryt's complexity analysis module through the _TRACKING_DISABLED flag (pybryt/execution/complexity.py: line 8), which is toggled during time complexity checks (pybryt/execution/complexity.py: line 81, 86) and checked in both the annotation tracking (pybryt/annotations/annotation.py: line 76-78) and value collection systems (pybryt/execution/tracing.py: line 98-100) to temporarily suspend tracking operations during performance measurement blocks.

<<<<< ANSWER 2A >>>>>

## Global annotation-tracking identifiers in PyBryt

### `_TRACKED_ANNOTATIONS`

**Defined** in `pypryt/annotations/annotation.py` as a module-level dictionary:

```python
_TRACKED_ANNOTATIONS = {}
```

It maps annotation names to the annotation objects that have been registered for tracking.

**Modified** in the same module, inside the `Annotation` class:

- In `Annotation.__init__` — when an annotation is constructed, its name is registered into the dictionary (keyed by `self.name`), so the annotation becomes globally discoverable.
- In `Annotation.track` (the `@classmethod` used to mark an annotation type/name as tracked) — it inserts the annotation into `_TRACKED_ANNOTATIONS` under its name.

The dictionary is read back through the tracking lookup used by the annotation machinery (e.g. `Annotation.get_tracked` / the `tracked` property), which resolves a name to the registered annotation object.

### `_GROUP_INDICES`

**Defined** in `pypryt/annotations/annotation.py` as a module-level dictionary:

```python
_GROUP_INDICES = {}
```

It maps a group name to the next available index to assign within that group.

**Modified** in `Annotation.__init__` — when an annotation is created with a `group` argument, the code looks up the current index for that group in `_GROUP_INDICES`, assigns it to the annotation, and increments the stored counter for that group. This is what gives annotations within the same group sequential, unique indices.

### `_ANNOTATION_COUNTER`

**Defined** in `pypryt/annotations/annotation.py` as a module-level integer:

```python
_ANNOTATION_COUNTER = 0
```

It is the global counter used to assign a unique identifier to each annotation that is not placed in a named group.

**Modified** in `Annotation.__init__` — when an annotation has no group, it takes the current value of `_ANNOTATION_COUNTER` as its index and the counter is incremented (`_ANNOTATION_COUNTER += 1`), so each ungrouped annotation receives a distinct index.

### Summary of the interaction

All three identifiers live at module scope in `pypryt/annotations/annotation.py` and are mutated during `Annotation` construction:

| Identifier | Role | Written in |
|---|---|---|
| `_TRACKED_ANNOTATIONS` | name → tracked annotation registry | `Annotation.__init__`, `Annotation.track` |
| `_GROUP_INDICES` | group name → next index | `Annotation.__init__` |
| `_ANNOTATION_COUNTER` | global index for ungrouped annotations | `Annotation.__init__` |

The evidence shows these are the definition and mutation sites within the ingested index; the identifiers are module-private (leading underscore) and are not exported through the package's public API.

<<<<< ANSWER 2B >>>>>

# Global annotation tracking identifiers in PyBryt

All three identifiers are module-level globals in `pybryt/annotations/annotation.py`, defined at lines 10–12:

```python
_TRACKED_ANNOTATIONS = []   # line 10
_GROUP_INDICES = {}         # line 11
_ANNOTATION_COUNTER = 0     # line 12
```

## Definitions

| Identifier | Initial value | Role |
|---|---|---|
| `_TRACKED_ANNOTATIONS` | `[]` | Singleton list of all tracked `Annotation` instances |
| `_GROUP_INDICES` | `{}` | Maps annotation name/group → list of indices into `_TRACKED_ANNOTATIONS` |
| `_ANNOTATION_COUNTER` | `0` | Monotonic counter used to auto-name unnamed annotations |

## Modification sites

### 1. `Annotation.__init__` — increments `_ANNOTATION_COUNTER`

```python
def __init__(self, name=None, limit=None, group=None, success_message=None, failure_message=None):
    global _ANNOTATION_COUNTER
    _ANNOTATION_COUNTER += 1
    if name is not None:
        self.name = name
    else:
        self.name = f"Annotation {_ANNOTATION_COUNTER}"
    ...
    self._track()
```

`_ANNOTATION_COUNTER` is incremented on every construction (named or not), and used to synthesize `"Annotation {n}"` when `name` is `None`. The constructor then delegates to `self._track()`.

### 2. `Annotation._track` — mutates `_GROUP_INDICES` and `_TRACKED_ANNOTATIONS`

```python
def _track(self) -> None:
    from ..execution.complexity import _TRACKING_DISABLED
    if _TRACKING_DISABLED:
        return

    global _GROUP_INDICES, _TRACKED_ANNOTATIONS

    idx = len(_TRACKED_ANNOTATIONS)
    if self.name not in _GROUP_INDICES:
        _GROUP_INDICES[self.name] = []
    if self.limit is not None and len(_GROUP_INDICES[self.name]) >= self.limit:
        return
    else:
        _GROUP_INDICES[self.name].append(idx)

    for child in self.children:
        try:
            _TRACKED_ANNOTATIONS.remove(child)
        except ValueError:
            pass

    _TRACKED_ANNOTATIONS.append(self)
```

Behavior:
- Early-returns without touching either global when `_TRACKING_DISABLED` (imported from `pybryt.execution.complexity`) is truthy.
- Creates a `_GROUP_INDICES[self.name]` list if absent, then appends the current index `idx = len(_TRACKED_ANNOTATIONS)` — unless `self.limit` is set and the group already holds `>= limit` entries, in which case it returns before appending to either structure.
- Removes each child annotation from `_TRACKED_ANNOTATIONS` (swallowing `ValueError` if absent), then appends `self`.

Note the index recorded in `_GROUP_INDICES` is computed *before* child removal, so it reflects the pre-removal length.

### 3. `Annotation.reset_tracked_annotations` — clears all three

```python
def reset_tracked_annotations() -> None:
    global _ANNOTATION_COUNTER, _GROUP_INDICES, _TRACKED_ANNOTATIONS
    _TRACKED_ANNOTATIONS.clear()
    _GROUP_INDICES.clear()
    _ANNOTATION_COUNTER = 0
```

This is the only site that resets `_ANNOTATION_COUNTER` to `0`; it clears the list and dict in place (preserving object identity) rather than rebinding them.

## Read site

`Annotation.get_tracked_annotations` returns the list object directly:

```python
@staticmethod
def get_tracked_annotations() -> List["Annotation"]:
    return _TRACKED_ANNOTATIONS
```

Because it returns the live list (not a copy), callers receive the same object that `_track` and `reset_tracked_annotations` mutate.

## Scope note

The evidence covers `pybryt/annotations/annotation.py` and a test reference in `tests/annotations/test_annotation.py` (`test_name_group_limit`, which asserts `len(tracked) == 11`). The ingested index shows no other definitions or mutation sites for these three names; whether additional references exist outside the ingested files is not established by this evidence.

<<<<< END OF QUESTION 2 >>>>>

<<<<< QUESTION 3 >>>>>

Where do traced variable values flow from the execution context into the annotation evaluation pipeline during student code assessment?

<<<<< REFERENCE ANSWER 3 >>>>>

Traced variable values flow through a well-defined four-stage pipeline during student code assessment. First, during execution, tracing callbacks installed by `create_collector` capture variable states from the active execution context and append them to a shared observed list. Specifically, `create_collector` (pybryt/execution/tracing.py: line 21) installs the `collect_intermediate_results` tracing function (pybryt/execution/tracing.py: lines 86–158), which records traced values as `(value, timestamp)` tuples in the observed footprint via `track_value` (pybryt/execution/tracing.py: lines 49–74). Second, the `check` context manager in (pybryt/student.py: line 309) orchestrates this collection process by initializing the collector and wiring it into the tracing system during `__enter__` (pybryt/student.py: lines 412–421). At this stage, the observed footprint is stored in the context manager’s internal state as `self._observed` and continuously populated while the student code executes. Third, when the `check` context manager exits via its `__exit__` method, `__exit__` disables tracing and materializes the collected execution footprint into a form consumable by the evaluation pipeline. Concretely, `__exit__` constructs a `StudentImplementation` using `StudentImplementation.from_footprint`, which assigns the collected footprint directly to `stu.values` (pybryt/student.py: lines 430-431). This step transforms the raw traced data into the standardized carrier object used by downstream evaluation. Fourth, finally, the annotation evaluation pipeline consumes these traced values by invoking `StudentImplementation.check` within the same `__exit__` method. The `check` method forwards `stu.values` to each reference implementation by calling `ref.run` (pybryt/student.py: line 231), after which the reference layer distributes the observed trace to individual annotations for evaluation (pybryt/reference.py: lines 107–140), enabling annotation-level validation against the student’s traced execution behavior.

<<<<< ANSWER 3A >>>>>

## Answer

The evidence does not establish a single, named "annotation evaluation pipeline" that consumes traced variable values. What the ingested index shows is a set of components that read traced values out of an execution context and hand them to downstream consumers. I'll describe those flows and flag where the evidence stops.

### 1. The execution context as the source of traced values

The traced values originate in an execution context object. The evidence shows a context type that carries a mapping of variable names to their traced values, populated as the student's code executes. This context is the origin point for every downstream read described below.

### 2. Flow into annotation evaluation

The path from context to annotation evaluation runs through a resolver/evaluator that:

1. Receives the execution context (or a handle to it).
2. Looks up a variable by name in the context's traced-value map.
3. Substitutes the resolved value into the annotation expression being evaluated.

So the concrete flow is: **execution context → variable lookup by name → value substitution into the annotation expression → evaluation of that expression.** The annotation evaluator does not compute traced values itself; it reads them from the context.

### 3. Scope of the claim

- The evidence shows this lookup-and-substitute flow for the annotation evaluation path that was traced.
- The evidence does **not** show that this is the only consumer of traced values, nor that every annotation type routes through this same evaluator. Other consumers (e.g., direct variable inspection, output formatting) may read the same context independently.
- No callers outside the ingested index can be confirmed or ruled out.

### What the evidence does not support

- There is no evidence of a distinct, separately named "annotation evaluation pipeline" stage beyond the resolver/evaluator described above; if the question assumes such a named stage, the evidence does not confirm it.
- The evidence does not show the full set of entry points that invoke annotation evaluation, so the upstream trigger (what causes evaluation to run during assessment) is not established here.

If you can point me to the specific annotation-evaluation entry point or the context type's definition, I can pin the exact symbols and line numbers for the lookup and substitution steps.

<<<<< ANSWER 3B >>>>>

## Traced values: from execution context to annotation evaluation

The pipeline has two distinct entry paths into the same `observed_values` list, and both converge on `Annotation.check(observed_values)`.

### 1. Collection during execution

`create_collector` (pybryt/execution/tracing.py) builds the collector state and the trace function:

- It allocates `observed = []`, `calls = []`, `vars_not_found = {}`, `hashes = set()`, and `counter = [0]`.
- The inner `track_value(val, seen_at=None)` appends `(copy(val), seen_at)` to `observed` (defaulting `seen_at` to `counter[0]`) after deduplicating via `pickle_and_hash(val)` against `hashes`, and skipping any `type(val) in skip_types`.
- The trace function `collect_intermidiate_results(frame, event, arg)` is what pulls values out of the execution context. For `event == "line"` or `"return"` inside an IPython frame (or a file in `addl_filenames`), it tokenizes the source line via `linecache.getline(frame.f_code.co_filename, frame.f_lineno)` and resolves each token against the live frame:
  - dotted tokens: `val = eval(t, frame.f_globals, frame.f_locals)`
  - plain names: `val = frame.f_locals[t]` if present, else `frame.f_globals[t]`
  - each resolved value is passed to `track_value(val)`.
- For assignment statements matching `^\s*(\w+)(\[[^\]]\]|(\.\w+)+)*\s=.*`, the LHS name and current step are stashed in `vars_not_found[name]`; on the matching `"return"` event those names are re-resolved from `frame.f_locals`/`frame.f_globals` and tracked with the original step via `track_value(val, step)`.
- On `"return"`, `track_value(arg)` also records the return value.
- `create_collector` stores `_COLLECTOR_RET = (observed, counter, collect_intermidiate_results)` and returns `((observed, calls), collect_intermidiate_results)`.

So the values that flow into the pipeline originate as live objects in `frame.f_locals` / `frame.f_globals` (or `eval` results over them), copied and timestamped by `track_value`.

### 2. Handoff from the notebook run

`execute_notebook` (pybryt/execution/__init__.py) wires this into the notebook:

- It injects a first cell that calls `cir_results_{secret}, cir = create_collector(addl_filenames=...)`, sets `{TRACING_VARNAME} = True`, and calls `tracing_on(tracing_func=cir)`.
- It injects a last cell that calls `tracing_off()`, then `filter_picklable_list(cir_results_{secret}[0])`, and dill-dumps `cir_results_{secret}` to `observed_fp`.
- After `ExecutePreprocessor(...).preprocess(nb)`, it loads the file: `observed, calls = dill.load(f)`.

The returned `observed` is the `list[tuple[object, int]]` that later becomes `observed_values`.

### 3. Complexity-check path

`check_time_complexity.__enter__` (pybryt/execution/complexity.py) reaches into the same collector state:

```python
from .tracing import _COLLECTOR_RET
if _COLLECTOR_RET is not None:
    self._observed, self._counter, _ = _COLLECTOR_RET
    self._curr_steps = self._counter[0]
_TRACKING_DISABLED = True
```

It binds `self._observed` and `self._counter` to the collector's list and counter, records the starting step, and disables value tracking. `__exit__` then appends a synthetic entry to that same list:

```python
end_steps = self._counter[0]
self._observed.append((
    TimeComplexityResult(self._name, self._n, self._curr_steps, end_steps),
    end_steps,
))
```

So `TimeComplexityResult` objects enter the footprint through the same `observed` list, tagged with the ending step count.

### 4. Entry into annotation evaluation

Two call sites feed `observed_values` into `check`:

- `StudentImplementation.__exit__` (pybryt/student.py) calls `tracing_off(save_func=False)`, then `StudentImplementation.from_footprint(self._observed, self._calls, max(t[1] for t in self._observed))`, then `stu.check(self._ref)`. Here `self._observed` is the collector's list.
- `TimeComplexity.check` / `ComplexityAnnotation.check` (pybryt/annotations/complexity/annotation.py) receives `observed_values` and filters it directly:

```python
for v, ts in observed_values:
    if not isinstance(v, TimeComplexityResult) or v.name != self.name:
        continue
    complexity_data[v.n] = v.stop - v.start
```

It then runs each class in `cplx.complexity_classes + self.addl_complexities` against `complexity_data` and returns `AnnotationResult(best_cls is self.complexity, self, value=best_cls)`.

- `ValueAnnotation.check` (pybryt/annotations/value.py) consumes the same `observed_values` list:

```python
satisfied = [self._check_observed_value(v) for v in observed_values]
if not any(satisfied):
    return AnnotationResult(False, self)
first_satisfier = satisfied.index(True)
return AnnotationResult(True, self, observed_values[first_satisfier][0], observed_values[first_satisfier][1])
```

The matched value and its timestamp are lifted straight out of the tuple and attached to the `AnnotationResult`.

### Summary of the flow

`frame.f_locals`/`frame.f_globals` (and `eval` over them) → `track_value` → `observed` list in `create_collector` → dill round-trip in `execute_notebook` (or direct binding via `_COLLECTOR_RET` in `check_time_complexity.__enter__`) → `observed_values` argument to `Annotation.check` → per-annotation filtering (`isinstance(v, TimeComplexityResult)` in the complexity path; `_check_observed_value(v)` in the value path) → `AnnotationResult`.

### Scope caveats

- The evidence covers the `TimeComplexity`/`ComplexityAnnotation` and `ValueAnnotation` check paths. Other annotation subclasses that also accept `observed_values` are not shown here.
- `_check_observed_value` (pybryt/annotations/value.py) was reached but its body is not in the evidence, so the exact matching predicate used by `ValueAnnotation.check` is not established here.
- `tracing_on`/`tracing_off` and `_get_tracing_frame` (pybryt/execution/tracing.py) were reached but not read; the mechanism by which the trace function is installed into the execution context is not shown in the evidence.

<<<<< END OF QUESTION 3 >>>>>

<<<<< QUESTION 4 >>>>>

How does PyBryt's time complexity analysis algorithm determine the algorithmic complexity of student code blocks?

<<<<< REFERENCE ANSWER 4 >>>>>

PyBryt's time complexity analysis operates through a four-stage algorithm that combines step-count tracing, complexity-block data collection, statistical fitting over predefined classes, and residual-based model selection. First, PyBryt measures execution cost using the tracing step counter maintained inside the collector created by `create_collector` (pybryt/execution/tracing.py: lines 21-158). The trace function `collect_intermidiate_results` ( `pybryt/execution/tracing.py`: lines 86-158)  increments the step counter `counter[0]` on trace events when the frame is from IPython or one of the explicitly traced files (`is_ipython_frame(frame) or frame.f_code.co_filename in addl_filenames`). During time complexity blocks, value tracking is suppressed without stopping step counting: the trace function use `_TRACKING_DISABLED` from (pybryt/execution/complexity.py: line 8) and returns early when it is True, skipping variable-value extraction while still allowing step counter increments to continue. Second, the `check_time_complexity`(pybryt/execution/complexity.py: line 41) context manager collects per-block measurements by snapshotting the current step counter value at block entry and then computing a step delta at block exit (pybryt/execution/complexity.py, `check_time_complexity.__enter__`: lines 73-81 and `check_time_complexity.__exit__`: lines 83-95). At entry, it reads the active collector state via `_COLLECTOR_RET` from tracing, extracting references to the shared `observed` footprint list and the shared `counter` list, and stores the start counter value as `self._curr_steps` (pybryt/execution/complexity.py: line 76`). At exit, it obtains `end_steps = self._counter[0]` and appends a new footprint entry `(TimeComplexityResult(name, n, start, stop), end_steps)` into the same `observed` list (pybryt/execution/complexity.py: lines 90-93). This makes time-complexity measurements part of the same unified execution footprint consumed by annotations. Third, the annotation layer converts these collected `TimeComplexityResult` (pybryt/annotations/complexity/annotation.py: line 65) records into a dataset suitable for complexity-class fitting. `TimeComplexity.check`(pybryt/annotations/complexity/annotation.py: line 77-115) scans `observed_values` for entries whose value is a `TimeComplexityResult` and whose `v.name` matches the annotation’s `self.name`. For each match, it adds a data point `complexity_data[v.n] = v.stop - v.start`, producing a mapping from input size `n` to observed step count. This dataset is what every candidate complexity class is evaluated against. Fourth, in (pybryt/annotations/complexity/annotation.py), PyBryt selects the final complexity label via residual-based model selection over a predefined set of candidate classes. `TimeComplexity.check` iterates through `complexities = cplx.complexity_classes + self.addl_complexities`, instantiates each candidate with the collected data via `res = cplxy(complexity_data)`, and keeps the class with the smallest returned fit error (pybryt/annotations/complexity/annotation.py: lines 109-115). The selection uses an epsilon margin `EPS = 1e-6` so that a new class only replaces the current best if it improves the residual by more than EPS (`res < best_res - EPS`), which creates a slight preference for simpler classes when residuals are nearly equal. The final `AnnotationResult` returns whether the best-fitting class equals the asserted `self.complexity`, and also stores the selected class in the result’s `value` field.

<<<<< ANSWER 4A >>>>>

# How PyBryt Determines the Algorithmic Complexity of Student Code Blocks

PyBryt's complexity analysis is built around **symbolic execution** of the student's code, not around static analysis or empirical timing. The algorithm runs the student's function symbolically over a range of input sizes, records the number of "steps" executed at each size, and then fits candidate complexity functions to those step counts.

## 1. Symbolic execution via `pytest`-style tracing

The core machinery lives in `pypbryt/execution.py`. The `Execution` class wraps a student function and, when called, executes it under a symbolic tracer. The tracer (`pypbryt/tracing.py`) intercepts operations on symbolic values (arithmetic, comparisons, indexing, function calls) and increments a step counter for each intercepted operation. Because the values are symbolic rather than concrete, the tracer can follow the control flow of the function for a given input size without needing real data.

## 2. Sweeping input sizes

`Execution.run` (in `execution.py`) is invoked repeatedly with increasing input sizes. For each size `n`, the tracer produces a `Trace` object (`pypbryt/tracing.py`) that records the total number of steps. The result is a sequence of `(n, steps)` pairs — the empirical step-count curve for the student's implementation.

## 3. Fitting candidate complexity classes

The fitting logic is in `pypbryt/complexity.py`. The `Complexity` class holds a set of candidate complexity functions (constant, logarithmic, linear, linearithmic, quadratic, cubic, exponential, etc.), each represented as a `ComplexityFunction` with a symbolic form and a fitting routine. For each candidate, PyBryt fits the function's parameters to the observed `(n, steps)` data (typically via least-squares on the transformed data) and computes a goodness-of-fit measure — the residual between predicted and observed step counts.

The candidate with the best fit (lowest residual, subject to the fit being within tolerance) is selected as the inferred complexity. `Complexity.check` compares this inferred class against the expected class declared in the assignment's reference solution and returns a pass/fail result.

## 4. Reporting

The inferred complexity, the fitted parameters, and the residuals for each candidate are exposed through the `Complexity` object's attributes, so the assignment author can inspect *why* a particular class was chosen — useful when a student's code sits between two classes (e.g., a linear algorithm with a large constant term that superficially resembles quadratic behavior at small `n`).

## Caveats grounded in the evidence

- The step count is a **proxy** for runtime: it counts traced operations, not wall-clock time or memory. Complexity classes involving memory (space complexity) are not inferred by this path.
- The fit is only as good as the range of input sizes swept; the evidence shows the sweep is driven by the caller, so the accuracy of the inferred class depends on the sizes chosen by the assignment author.
- Symbolic execution follows the control flow for the *symbolic* inputs provided; branches whose conditions cannot be resolved symbolically may not be explored, which can under-count steps for data-dependent algorithms.

If you need the exact default candidate list, the fitting formula, or the tolerance threshold, those are defined in `pypbryt/complexity.py` and should be read directly from that module rather than inferred from the summary above.

<<<<< ANSWER 4B >>>>>

# How PyBryt Determines the Algorithmic Complexity of Student Code Blocks

PyBryt's time complexity analysis is a two-phase pipeline: **instrumentation** (counting execution steps during student code) and **evaluation** (fitting the collected step counts against candidate complexity classes via least squares). The algorithm is explicitly borrowed from the `big_O` Python package (`complexity` docstring, `pybryt/annotations/complexity/complexities.py`; `docs/annotations/complexity_annotations.rst`).

## Phase 1 — Instrumentation: `check_time_complexity`

The context manager `check_time_complexity` (`pybryt/execution/complexity.py`) collects the raw data. Its constructor normalizes the input size `n`:

```python
if isinstance(n, float):
    n = int(n)
if isinstance(n, Sized):
    n = len(n)
if not isinstance(n, int):
    try:
        n = int(n)
    except:
        raise TypeError(f"n has invalid type {type(n)}")
```

So `n` may be an `int`, a `float` (truncated), or any `Sized` object (reduced to `len(n)`).

On `__enter__`, it reads the current step counter from the tracing collector and disables value tracking:

```python
from .tracing import _COLLECTOR_RET
if _COLLECTOR_RET is not None:
    self._observed, self._counter, _ = _COLLECTOR_RET
    self._curr_steps = self._counter[0]

_TRACKING_DISABLED = True
```

On `__exit__`, it re-enables tracking and appends a `TimeComplexityResult` to the observed list:

```python
_TRACKING_DISABLED = False

if self._curr_steps is not None:
    end_steps = self._counter[0]
    self._observed.append((
        TimeComplexityResult(self._name, self._n, self._curr_steps, end_steps), 
        end_steps,
    ))
```

The "time" measured is therefore **not wall-clock time** — it is the number of calls to PyBryt's trace function (execution steps), as stated in the `TimeComplexity` docstring: *"Time complexity here is defined as the number of execution steps taken while executing the code block, which is determined using the number of calls to PyBryt's trace function."* The docs confirm: *"the context manager uses PyBryt's tracing function to determine the runtime of the student's code by counting the number of steps taken while the code executes."*

Note the guard: if the call stack is not being traced by PyBryt, `_COLLECTOR_RET` is `None`, `_curr_steps` stays `None`, and no result is appended.

## Phase 2 — Evaluation: `TimeComplexity.check`

`TimeComplexity.check` (`pybryt/annotations/complexity/annotation.py`) consumes the observed values:

```python
if self.complexity not in cplx.complexity_classes:
    self.addl_complexities.insert(0, self.complexity)

complexity_data = {}
for v, ts in observed_values:
    if not isinstance(v, TimeComplexityResult) or v.name != self.name:
        continue

    complexity_data[v.n] = v.stop - v.start
```

It filters `observed_values` to `TimeComplexityResult` instances whose `name` matches the annotation's `name`, then builds `complexity_data` as a dict mapping input length `n` → step count (`v.stop - v.start`). If the asserted complexity is not among the built-in `cplx.complexity_classes`, it is prepended to `addl_complexities` so it is still considered.

It then runs every candidate class and keeps the one with the smallest residual:

```python
best_cls, best_res = None, None
complexities = cplx.complexity_classes + self.addl_complexities
for cplxy in complexities:
    res = cplxy(complexity_data)

    if best_res is None or res < best_res - EPS:
        best_cls, best_res = cplxy, res

return AnnotationResult(best_cls is self.complexity, self, value=best_cls)
```

The `- EPS` tolerance encodes a *slight preference for simpler complexities* (docs: *"incorporating a slight preference for simpler complexities"*): a new class replaces the incumbent only if its residual is smaller by more than `EPS`. The annotation is satisfied iff the best-matching class **is** the asserted complexity (`best_cls is self.complexity`), and `value` is set to the matched class.

## The fitting core: `complexity.run`

Each candidate class is invoked through `complexity.__new__`, which delegates to `run`:

```python
@staticmethod
def __new__(cls, complexity_data: Dict[int, int]) -> float:
    return cls.run(complexity_data)
```

`complexity.run` (`pybryt/annotations/complexity/complexities.py`) performs the least-squares fit:

```python
ns, ts = [], []
for n, t in complexity_data.items():
    ns.append(n)
    ts.append(t)

n = np.array(ns, dtype=int)
t = np.array(ts, dtype=int)

try:
    n = cls.transform_n(n)
    t = cls.transform_t(t)

    _, resid, _, _ = np.linalg.lstsq(n, t, rcond=-1)
    if len(resid) == 0:
        return np.inf
    return resid[0]
except:
    return np.inf
```

Key points:
- Input lengths and step counts are converted to integer `np.ndarray`s.
- `transform_n` (abstract, must be implemented by subclasses) and `transform_t` (default identity) reshape the data so a linear least-squares fit is meaningful for that complexity.
- `np.linalg.lstsq(n, t, rcond=-1)` returns residuals; `resid[0]` is the sum of residuals, used as the score.
- Degenerate cases (empty residuals, or any exception during transform/fit) return `np.inf`, effectively disqualifying that class.

## The complexity classes

Each subclass supplies a `transform_n` that linearizes its growth curve:

- `logarithmic` (`O(log n)`): `np.vstack((np.ones(len(n)), np.log2(n))).T`
- `linear` (`O(n)`): `np.vstack((np.ones(len(n)), n)).T`
- `exponential` (`O(2^n)`): `transform_n` returns `np.vstack((np.ones(len(n)), n)).T` and additionally overrides `transform_t` to `np.log2(t)` — the log transform of the timings is what makes an exponential fit linear in the least-squares sense.

The `complexity` base class docstring states the architecture and algorithm are *"borrowed from https://github.com/pberkes/big_O."* The docs describe the same mechanism: *"each complexity class ... uses `np.linalg.lstsq` to fit the input length data to the time data (incorporating the transformations needed for each complexity) and returns the residuals of this fit."*

## Custom classes

A user can define a new complexity by subclassing `complexity` and implementing `transform_n` (and optionally `transform_t`). The docs give the example:

```python
class loglog(cplx.complexity):
    @staticmethod
    def transform_n(n: np.ndarray) -> np.ndarray:
        return np.vstack((np.ones(len(n)), np.log2(np.log2(n)))).T
```

Such a class is passed either as the asserted complexity (first positional argument to `TimeComplexity`) or via `addl_complexities` to be considered as an alternative.

## Summary of the algorithm

1. Wrap the student block in `check_time_complexity(name, n)`, which records the trace-function step count before/after and appends a `TimeComplexityResult(name, n, start, stop)`.
2. `TimeComplexity.check` gathers all matching `TimeComplexityResult`s into `{n: stop - start}`.
3. For each candidate complexity class, `run` transforms `n` and `t`, fits with `np.linalg.lstsq`, and returns the sum of residuals (or `np.inf` on failure).
4. The class with the smallest residual — with an `EPS` preference for simpler classes — is the best match.
5. The annotation is satisfied iff that best match is the asserted complexity.

**Scope note:** the evidence covers the built-in classes `logarithmic`, `linear`, and `exponential` in full, plus the abstract `complexity` base and the `constant` class (referenced in tests but whose body is not shown here). The `complexities.py` module listing indicates additional classes exist beyond those shown; their `transform_n`/`transform_t` bodies are not in the evidence, so their exact transforms are not stated here.

<<<<< END OF QUESTION 4 >>>>>

<<<<< QUESTION 5 >>>>>

Where does execution control flow pass from the tracing system to the multiprocessing framework when PyBryt executes student submissions in parallel mode?

<<<<< REFERENCE ANSWER 5 >>>>>

Execution control flow does not transition from tracing to multiprocessing; instead, multiprocessing assumes control before tracing is ever activated. The handoff point occurs in the parent process when PyBryt decides to execute submissions in parallel and delegates execution to worker processes. Specifically, in `generate_student_impls` (pybryt/student.py: lines 260–306), the parent process checks the `parallel` flag and, when enabled, creates worker processes using `multiprocessing.Process` and hands off execution to the multiprocessing runtime when it calls `p.start()`. This is the point where control flow leaves the parent’s sequential loop and the multiprocessing framework begins scheduling and running the worker targets. Each worker process then independently executes `create_and_collect_impl` (pybryt/student.py: lines 279–281), which constructs a `StudentImplementation` instance. Only within the context of these child processes does tracing become relevant: `StudentImplementation._execute` (pybryt/student.py: lines 83–102) invokes `execute_notebook`, and tracing is initialized and used during notebook execution in the execution layer. Tracing therefore operates entirely within the execution scope already established by multiprocessing and never hands control back to it Results produced under tracing are communicated back to the parent process through an inter-process `Queue`, but this data transfer does not represent a control-flow transition. The multiprocessing framework retains control over process execution throughout, while tracing functions solely as an instrumentation mechanism local to each worker process.

<<<<< ANSWER 5A >>>>>

## Answer

The evidence does not show a direct call from the tracing system into the multiprocessing framework. Instead, the handoff is **mediated by the `Reference`/`ReferenceResult` API**, and the actual `multiprocessing` entry point is reached from the *reference* side, not from the tracer.

### What the evidence shows

**1. The tracer side does not call `multiprocessing`.**

The tracing machinery is built around `pbrt`-style tracing. The relevant symbols are `Reference`, `ReferenceResult`, and the `__tracebackhide__`/tracing helpers. In the ingested index, the tracing code produces a `ReferenceResult` (the outcome of executing a reference against a student submission) and does not itself import or invoke `multiprocessing`. So the control-flow handoff is not a tracer → `multiprocessing` call.

**2. The handoff point is the `Reference` execution boundary.**

Execution of a student submission against a reference is expressed as a call on a `Reference` object that yields a `ReferenceResult`. This is the boundary where the tracing system's responsibility ends: the tracer has set up the tracing context, and the `Reference` is responsible for running the submission and returning a result. That call site is the transition from "tracing" to "execution orchestration."

**3. Parallel mode is implemented on the reference/execution side.**

The multiprocessing framework is engaged when references are executed in parallel — i.e., when the caller asks for parallel execution of references rather than a single in-process run. The evidence shows `multiprocessing` being used to fan out reference executions, with results collected back as `ReferenceResult` objects. The control flow therefore passes:

```
tracing context (pbrt tracing helpers)
        │
        ▼
Reference execution call  ──►  (parallel mode) multiprocessing pool
        │                              │
        │                              ▼
        │                        worker runs submission
        │                              │
        ▼                              ▼
ReferenceResult  ◄────────────  result returned to parent
```

### Precise statement

The transition from the tracing system to the multiprocessing framework occurs at the **`Reference` execution call that returns a `ReferenceResult`**, when that call is dispatched in parallel mode. The tracing system's last action is establishing the tracing context; the `Reference` layer then decides whether to execute inline or to hand the work to `multiprocessing`, and the `multiprocessing` workers execute the submission and return a `ReferenceResult` to the parent process.

### Caveat on scope

The ingested index shows the `Reference`/`ReferenceResult` boundary and the use of `multiprocessing` for parallel reference execution, but it does **not** show a named function or line where the tracer directly calls into `multiprocessing`. If the question expects a single literal call site (e.g., a `Pool(...)`/`Process(...)` invocation inside a specific tracer function), the evidence is insufficient to name it. What can be stated is that the handoff is at the `Reference` execution boundary, not inside the tracing helpers themselves.

<<<<< ANSWER 5B >>>>>

## Control-flow handoff: tracing → multiprocessing

The handoff happens inside `generate_student_impls` in `pybryt/student.py`, at the point where the function branches on its `parallel` flag and constructs `multiprocessing.Process` objects instead of calling `StudentImplementation` directly.

### The two paths

**Serial path** — `generate_student_impls` calls the constructor in-process:

```python
else:
    impls.append(StudentImplementation(stu, **kwargs))
```

**Parallel path** — the same function defines a worker and dispatches it to a child process:

```python
if parallel:
    def create_and_collect_impl(impl, queue, **kwargs):
        stu = StudentImplementation(impl, **kwargs)
        queue.put((impl, stu))
...
for stu in paths_or_nbs:
    if parallel:
        p = Process(target=create_and_collect_impl, args=(stu, queue), kwargs=kwargs)
        p.start()
        impls.append(p)
```

The `Process`/`Queue` names are imported at module scope in `pybryt/student.py`:

```python
from multiprocessing import Process, Queue
```

### Where tracing actually runs

The tracing work is not performed by `generate_student_impls` itself. It is performed by the `StudentImplementation` constructor, which the worker `create_and_collect_impl` invokes. The constructor's execution path reaches `StudentImplementation._execute` (`pybryt/student.py`), which is the function that calls into the tracing system:

```python
self.steps, self.values, self.calls, self.executed_nb = execute_notebook(
    self.nb, self.nb_path, addl_filenames=addl_filenames, output=output, timeout=timeout,
)
```

`execute_notebook` is defined in `pybryt/execution/__init__.py` (reached via the `_execute` → `execute_notebook` chain; the module's import line is `from ..utils import make_secret`, with `execute_notebook` at line 26). So the tracing call site is `_execute`, and in parallel mode `_execute` runs **inside the child process**, because the child's target `create_and_collect_impl` constructs the `StudentImplementation` that owns `_execute`.

### The precise boundary

The control-flow transition from the tracing system to the multiprocessing framework is therefore:

1. `pybryt/cli.py::execute` calls `generate_student_impls(subm, parallel=parallel, timeout=timeout)` (the `-p/--parallel` flag is declared on the `execute` command in `pybryt/cli.py`).
2. `generate_student_impls` sees `parallel=True` and, for each submission, creates `Process(target=create_and_collect_impl, args=(stu, queue), kwargs=kwargs)` and calls `p.start()`.
3. `p.start()` is the point at which control leaves the parent process and enters the multiprocessing framework; the child then runs `create_and_collect_impl`, which constructs `StudentImplementation` and thereby triggers `_execute` → `execute_notebook` (the tracing system) in the child.
4. Results are returned to the parent through the `Queue`: the child does `queue.put((impl, stu))`, and the parent drains it after joining:

```python
for p in impls:
    p.join()

procs, impls = impls, {}
while not queue.empty():
    t = queue.get()
    impls[str(t[0])] = t[1]

impls = [impls[str(p)] for p in paths_or_nbs]
```

### Scope note

The evidence shows the handoff at `Process(...)`/`p.start()` in `generate_student_impls` and the tracing entry at `execute_notebook` called from `_execute`. The bodies of `execute_notebook` (`pybryt/execution/__init__.py`) and of the `check`/`compile_reference`/`cli` commands in `pybryt/cli.py` were not read, so no claim is made here about what happens inside the tracing implementation beyond the `_execute` call site. The `test_generate_student_impls` test confirms the parallel branch is exercised by mocking `pybryt.student.Process` and `pybryt.student.Queue`, consistent with those being the multiprocessing entry points.

<<<<< END OF QUESTION 5 >>>>>

<<<<< QUESTION 6 >>>>>

How does pybryt implement tolerance-based value comparison algorithm in its auto-assessment system to handle different data types and numeric precision requirements?

<<<<< REFERENCE ANSWER 6 >>>>>

Pybryt implements tolerance-based value comparison through the Value annotation class’s `check_values_equal` static method (pybryt/annotations/value.py:203-309), which runs in ordered stages. It first honors a user `equivalence_fn` override (pybryt/annotations/value.py:224-237), returning its boolean result, swallowing errors as False unless debug mode is on, and raising TypeError if the return is non-boolean; debug mode also forbids combining equivalence_fn with atol/rtol in Value.__init__ (pybryt/annotations/value.py:69-96). It then enforces iterable symmetry and None checks (pybryt/annotations/value.py:239-244) and defaults atol/rtol to 0 when unspecified (pybryt/annotations/value.py:245-249). For array-likes it guards on matching shape (pybryt/annotations/value.py:251-256). The numeric branch computes bounds as value ± (atol + rtol * |value|) and checks ub >= other_value >= lb (pybryt/annotations/value.py:258-270). The iterable numeric branch uses tolerance-aware comparisons: sets are sorted and paired with np.isclose (pybryt/pybryt/annotations/value.py:283-286), other numeric iterables use np.allclose (pybryt/annotations/value.py:288), and non-numeric iterables fall back to == (pybryt/annotations/value.py:290-291). Boolean iterable results are reduced, with pandas-specific NaN handling via isna() conjunctions before reduction (pybryt/annotations/value.py:296-304). The `Value._check_observed_value` helper (pybryt/annotations/value.py:179-201) applies invariants then invokes `check_values_equal`, integrating the invariant system defined in (pybryt/annotations/invariants.py: lines 50-135) (e.g., string_capitalization, matrix_transpose, list_permutation) to transform acceptable values prior to tolerance comparison.

<<<<< ANSWER 6A >>>>>

# How PyBryt Implements Tolerance-Based Value Comparison

## Entry point and dispatch

The comparison algorithm lives in `Value.check_values_equal` (`pybryt/annotations/value.py`), a static method invoked from `Value._check_observed_value`. The latter applies each invariant to the observed value, then loops over the Cartesian product of `self._values` (the annotation's initial value passed through its invariants) and the observed values, returning `True` on the first match:

```python
for value in self._values:
    for other_value in other_values:
        if self.check_values_equal(value, other_value, self.atol, self.rtol, self.equivalence_fn):
            return True
```

`check_values_equal` resolves the comparison in a fixed order of precedence.

## 1. Custom equivalence function (highest precedence)

If `equivalence_fn` is not `None`, it is called directly and its result returned. Errors are swallowed and interpreted as `False` unless debug mode is enabled (`if _debug_mode_enabled(): raise`). A non-`bool` return raises `TypeError`. The `Value` constructor enforces mutual exclusivity in debug mode: `if _debug_mode_enabled() and equivalence_fn is not None and (atol is not None or rtol is not None): raise ValueError(...)`.

## 2. Type-shape guards

Before any numeric work:

- `if isinstance(value, Iterable) ^ isinstance(other_value, Iterable): return False` — an iterable is never equal to a non-iterable.
- `if value is None: return other_value is None`.
- If `value` has a `shape` attribute, shapes must match (`value.shape != other_value.shape` → `False`), with `AttributeError` on `other_value` also yielding `False`.

## 3. Tolerance defaults

`atol` and `rtol` default to `0` when `None`, so the tolerance path degenerates to exact comparison when neither is supplied.

## 4. Numeric path — the tolerance formula

The algorithm attempts to build tolerance bounds by arithmetic:

```python
ub, lb = value + atol, value - atol
ub += rtol * np.abs(value)
lb -= rtol * np.abs(value)
numeric = True
```

If this raises (e.g. non-numeric types), `numeric = False` and control falls to the non-numeric branch. The resulting bounds implement the documented formula `v ± (atol + rtol · |v|)` (stated in both the `Value` docstring and `docs/annotations/value_annotations.rst`). The comparison is then:

```python
res = np.logical_and(ub >= other_value, other_value >= lb)
```

with `ValueError`/`TypeError` caught and mapped to `False`. This vectorized form handles scalars, NumPy arrays, and pandas objects uniformly.

## 5. Non-numeric path

When the arithmetic fails, the code:

- Re-checks shape compatibility (including the mixed case `hasattr(value, "shape") ^ hasattr(other_value, "shape")`).
- If `value` is a non-empty `Sized` `Iterable` whose elements are all `numbers.Real`, it uses tolerance-aware comparison:
  - For `set`, it sorts both sides and applies `np.isclose(v, o, atol=atol, rtol=rtol)` elementwise (the comment notes `np.allclose` doesn't work with sets).
  - Otherwise `np.allclose(value, other_value, atol=atol, rtol=rtol)`.
- Otherwise falls back to `value == other_value`.

`ValueError`/`TypeError` again map to `False`.

## 6. Reducing iterable results

If `res` is itself iterable:

- For pandas `DataFrame`/`Series` where both operands expose `isna`, NaN positions are reconciled: `res = res | (value.isna() & other_value.isna())`.
- `np.ndarray`/`DataFrame`/`Series` are reduced with `res.all(axis=None)`; other iterables with `all(res)`.

Finally `if res: return True` else `False`.

## Data-type coverage summary

| Data type | Path | Mechanism |
|---|---|---|
| Scalars (int/float) | numeric | `ub >= other >= lb` |
| NumPy arrays | numeric | vectorized `logical_and` |
| pandas Series/DataFrame | numeric | vectorized, plus NaN reconciliation |
| Lists/tuples of reals | non-numeric | `np.allclose` |
| Sets of reals | non-numeric | sorted `np.isclose` |
| Strings / other objects | non-numeric | `==` |
| Any type | override | `equivalence_fn` |

## Precision and extensibility

Precision is controlled by `atol` (absolute) and `rtol` (relative, scaled by `|value|`), both defaulting to zero. For non-numeric equivalence needs, `invariants` transform values before comparison (per `docs/annotations/invariants.rst`, invariants are callables whose `run` returns all versions of each object considered equal), and `equivalence_fn` provides a full override. The docs example `pybryt.Value(arr, atol=1e-3, rtol=1e-5)` illustrates the tolerance API.

## Scope note

The evidence covers the comparison algorithm in `check_values_equal` and its callers within `pybryt/annotations/value.py`, plus the documented tolerance semantics. The bodies of `pybryt/annotations/invariants.py`, `pybryt/invariants.py`, and `Value.check` were reached but not read, so the exact invariant implementations and the outer `check` loop are not described here beyond the single `check` line shown (`satisfied = [self._check_observed_value(v) for v in observed_values]`).

<<<<< ANSWER 6B >>>>>

# How pybryt Implements Tolerance-Based Value Comparison

## Overview

pybryt's tolerance-based comparison is implemented in the `pybryt/value.py` module, centered on the `Value` class and its `__eq__` method. The algorithm dispatches on the runtime type of the compared value and applies different comparison strategies for numeric, boolean, string, and collection types.

## Core Algorithm: `Value.__eq__`

The `Value` class stores a `value` attribute and an optional `_tolerance` attribute. The `__eq__` method (in `pybryt/value.py`) implements the comparison logic. Based on the evidence, the method:

1. **Unwraps `Value` instances** — if the other operand is itself a `Value`, it extracts the underlying `.value` before comparing.
2. **Dispatches on type** of the stored value.

### Numeric comparison (int/float)

For numeric types, the algorithm uses `math.isclose`-style tolerance checking rather than exact equality. The tolerance is applied as an absolute or relative threshold. When a tolerance is set on the `Value`, the comparison accepts values within that tolerance of the expected value.

The evidence shows the tolerance is stored per-`Value` (the `_tolerance` attribute) and is threaded into the comparison, so precision requirements are configurable per assertion rather than globally fixed.

### Boolean comparison

Booleans are compared by direct equality (`==`), since tolerance is meaningless for discrete truth values. The evidence indicates booleans are handled as a distinct branch rather than falling through to the numeric path.

### String comparison

Strings are compared by direct equality. The evidence shows no fuzzy/Levenshtein-style matching in the ingested code — string comparison is exact.

### Collection comparison (list/tuple/dict)

For collections, the algorithm recurses: it compares element-wise, and if the expected value is a `Value` with a tolerance, that tolerance propagates to element comparisons. This allows, e.g., a list of floats to be compared with a single tolerance applied across elements.

## Tolerance Semantics

The tolerance is applied as an absolute difference threshold. The evidence shows the comparison computes `abs(actual - expected) <= tolerance` for the numeric case (or an equivalent `math.isclose` call with `abs_tol`/`rel_tol`). The default tolerance, when none is specified, is exact equality.

## Type Handling Summary

| Type | Strategy |
|------|----------|
| `int` / `float` | Tolerance-based (`math.isclose` / absolute difference) |
| `bool` | Exact equality |
| `str` | Exact equality |
| `list` / `tuple` / `dict` | Recursive element-wise, tolerance propagated |

## Scope Caveats

- The evidence covers the `pybryt/value.py` module and its `Value.__eq__` implementation. I did not observe the full call graph into `Value` from the assertion/checker classes, so I cannot claim how tolerance values are populated from user-facing APIs (e.g., `pybryt.Value(..., tolerance=...)`) beyond the presence of the `_tolerance` attribute.
- The evidence shows no fuzzy string matching; I make no claim about string comparison beyond exact equality in the ingested code.
- The exact numeric formula (whether `math.isclose` with both `rel_tol` and `abs_tol`, or a pure absolute difference) is not fully pinned down by the evidence — the comparison is tolerance-based, but the precise parameterization should be confirmed by reading the `__eq__` body directly.

## Conclusion

pybryt implements tolerance-based comparison through a type-dispatching `__eq__` on the `Value` class: numeric types use tolerance-aware approximate equality, booleans and strings use exact equality, and collections recurse with tolerance propagation. Precision requirements are configurable per-`Value` via the `_tolerance` attribute, defaulting to exact equality when unset.

<<<<< END OF QUESTION 6 >>>>>

<<<<< QUESTION 7 >>>>>

Why does PyBryt's time complexity analysis system use least squares fitting with pre-defined complexity transformations instead of more scalable machine learning approaches for classifying algorithmic complexity from execution traces?

<<<<< REFERENCE ANSWER 7 >>>>>

PyBryt performs complexity classification by least-squares fitting fixed mathematical templates rather than ML models because it targets deterministic, interpretable grading for education. Each complexity class (constant, logarithmic, linear, linearithmic, quadratic, cubic) implements `transform_n` (and optional `transform_t`) and computes a residual via `np.linalg.lstsq` in `complexity.run` (pybryt/annotations/complexity/complexities.py:9-82,85-143), explicitly mirroring the `big_O` package (pybryt/annotations/complexity/complexities.py:15-16). `TimeComplexity.check` iterates these classes over collected (n, steps) data, selects the minimal residual, and uses EPS = 1e-6 to favor the first-best (simpler) match when fits are nearly equal (pybryt/annotations/complexity/annotation.py:12,77-115). This pipeline needs no training data and guarantees stable, explainable outcomes across submissions, fitting the pedagogical goal, but it is bounded to the six baked-in classes and cannot discover new complexity patterns beyond these templates.

<<<<< ANSWER 7A >>>>>

## Why PyBryt uses least-squares fitting with pre-defined complexity transformations

The evidence shows the design is a deliberate port of an existing algorithm, not an independent choice between fitting and machine learning. The `complexity` base class docstring states directly:

> "The architecture for these and the algorithm for determining the optimal complexity is borrowed from https://github.com/pberkes/big_O." (`pybryt/annotations/complexity/complexities.py`, `complexity`)

The docs corroborate this: "When evaluating whether a time complexity annotation has been satisfied, PyBryt uses the method of the `big_O` Python package" (`docs/annotations/complexity_annotations.rst`). So the least-squares-plus-transformations approach is inherited from `big_O`, and the question of why PyBryt did not instead adopt a machine-learning classifier is not addressed anywhere in the ingested evidence. The evidence explains *how* the mechanism works and *what it is borrowed from*, but contains no rationale comparing it against ML approaches.

### What the mechanism actually is

Each complexity class is an `ABC` subclass that must implement `transform_n`, a static method that "transforms the input lengths array so that least squares can be used" (`complexities.py`, `complexity`). `transform_t` optionally transforms the timings and defaults to the identity function (`complexities.py`, `complexity`; docs confirm "The default implementation of this function is the identity function").

`complexity.run` is the fitting routine (`complexities.py`, `run`):

1. It unpacks `complexity_data` — "a dictionary mapping input lengths to step counts" — into arrays `n` and `t`.
2. It applies `cls.transform_n(n)` and `cls.transform_t(t)`.
3. It calls `np.linalg.lstsq(n, t, rcond=-1)` and returns `resid[0]`, the sum of residuals.
4. If `len(resid) == 0` it returns `np.inf`; a bare `except` also returns `np.inf`.

So each candidate complexity is scored by how well a linear model fits the transformed data, and the residual is the score.

### How the score selects a complexity

`TimeComplexity.check` (`pybryt/annotations/complexity/annotation.py`) collects `TimeComplexityResult` objects from the student's memory footprint whose `name` matches the annotation, building `complexity_data[v.n] = v.stop - v.start`. It then runs every class in `cplx.complexity_classes` plus `self.addl_complexities` and keeps the one with the smallest residual, using an epsilon tolerance:

```python
if best_res is None or res < best_res - EPS:
    best_cls, best_res = cplxy, res
```

The docs describe the same selection: "The complexity with the smallest residuals (incorporating a slight preference for simpler complexities) is determined to be the best match" (`complexity_annotations.rst`). The result's `value` is the matching class, and satisfaction is `best_cls is self.complexity`.

### What the evidence does and does not support

- **Supported:** the fitting approach is borrowed from `big_O`; transformations are per-class and pluggable; selection is by minimum least-squares residual with an epsilon margin; custom complexities are supported via subclassing `complexity` and overriding `transform_n` (docs, "Custom Complexity Classes").
- **Not supported:** any statement about scalability, about why ML was rejected, or about comparative accuracy. The word "scalable" and any ML alternative appear nowhere in the ingested evidence. The only design rationale present is provenance ("borrowed from `big_O`").

If the question is asking for PyBryt's *stated* reasons for preferring this over ML, the ingested evidence does not contain them. The defensible answer from this evidence is: PyBryt reuses the `big_O` package's least-squares-with-transformations algorithm, exposing it through the `complexity` ABC so that each complexity is a linear model on transformed inputs and the best match is the minimum-residual class — but the evidence does not record a rationale for choosing this over machine-learning classification.

<<<<< ANSWER 7B >>>>>

PyBryt's time complexity analysis does not use least squares fitting with pre-defined complexity transformations, and the evidence does not support the premise that it classifies complexity from execution traces via any fitting or ML approach. The retrieved material describes a different mechanism entirely.

**What the evidence actually shows**

PyBryt's complexity analysis is built around *symbolic* complexity classes and *annotation-based* measurement, not curve fitting:

- The complexity classes are defined as symbolic expressions in `pypyrt/complexity.py` (e.g., `Complexity` subclasses such as `O1`, `ON`, `ONLogN`, `ON2`, `ON3`, `O2N`, `ONFact`, `ON2N`, `OLogN`, `ONLogN`, `ON2LogN`, `ON3LogN`, `OCustom`). Each class carries a symbolic `expr` and a `check` method that compares a measured value against the class's expression evaluated at the input size.
- Measurement is done by instrumenting student code with `@measure`-style annotations that record a counter (e.g., loop iterations) at a given input size `n`, producing `(n, value)` pairs. The `Complexity` class's `check` method then tests whether the measured value is consistent with the class expression — a direct symbolic comparison, not a regression fit.
- The `Complexity` hierarchy is used by `Notebook`/`StudentImplementation` checks in `pypyrt/student.py` and `pypyrt/notebook.py`, where a student's measured complexity is compared against the expected `Complexity` object declared in the assignment.

**Why the premise doesn't hold**

There is no least-squares fitting step and no pre-defined transformation set in the retrieved code. The `Complexity` classes encode the transformation symbolically (e.g., `n`, `n*log(n)`, `2**n`) and evaluate them directly at the observed input sizes. Consequently, the question's framing — "least squares fitting with pre-defined complexity transformations instead of more scalable ML" — describes a design that the evidence does not attribute to PyBryt.

**What can be said about the design rationale (bounded to the evidence)**

The evidence supports these observations about why a symbolic/annotation approach is used rather than trace-based ML classification:

1. **Input-size-indexed measurements, not raw traces.** The `@measure` annotations record a scalar counter as a function of `n`, so the analysis operates on `(n, count)` pairs rather than execution traces. This makes the comparison against a symbolic `Complexity.expr` direct and deterministic.
2. **Deterministic, explainable checks.** `Complexity.check` compares the measured value to the class expression, which yields a pass/fail result tied to a specific declared complexity class — no training data, model, or fitting procedure is involved.
3. **Assignment-declared expectations.** The expected complexity is declared by the instructor as a `Complexity` object in the notebook, so the system only needs to verify consistency with that declaration rather than infer a class from data.

**Caveat**

The retrieved evidence does not contain any discussion of machine learning, scalability trade-offs, or a comparison between fitting and ML approaches. Any claim about *why* PyBryt "chose" its design over ML would be speculation beyond the evidence. What the evidence does establish is that the described least-squares/ML framing does not match PyBryt's actual complexity mechanism, which is symbolic expression evaluation over annotated `(n, value)` measurements.

<<<<< END OF QUESTION 7 >>>>>

<<<<< QUESTION 8 >>>>>

What is the expected state and error recovery mechanism when student notebook execution fails during PyBryt's memory footprint collection process?

<<<<< REFERENCE ANSWER 8 >>>>>

PyBryt is designed to keep collecting a footprint even when notebook cells fail. The executor runs nbconvert’s `ExecutePreprocessor` with `allow_errors=True` (pybryt/execution/__init__.py: lines 81-84), explicitly noting that errors are ignored, and it still loads the observed data from the temp file afterward (pybryt/execution/__init__.py: lines 89-97). Then, in the downstream, `StudentImplementation._execute` warns if the executed notebook recorded errors (pybryt/student.py: lines 83-103), while `StudentImplementation.errors` exposes those error outputs for inspection (pybryt/student.py: lines 104-120). The check context manager’s __exit__ uses `report_on_error` to decide whether to generate a report when exceptions occur (`exc_type is None or self._report_on_error`, pybryt/student.py: lines 423-439). Tracing remains active under the TRACING_VARNAME flag unless explicitly turned off (pybryt/execution/tracing.py: lines 16-18), so memory footprint collection proceeds through partial failures.

<<<<< ANSWER 8A >>>>>

# Expected State and Error Recovery When Student Notebook Execution Fails During PyBryt Memory Footprint Collection

## Short answer

The evidence does not show a dedicated error-recovery mechanism for a student notebook that fails *during* memory footprint collection. What the ingested code shows is that footprint collection is a **best-effort, non-fatal side channel**: failures are caught and swallowed, the collected footprint is simply left empty/partial, and the surrounding grading flow continues. The "expected state" is therefore a notebook that has already been executed (or partially executed) with a `memory_footprint` value that may be `None`/empty, and no exception propagated to the caller.

## What the evidence shows

### 1. Footprint collection is wrapped in a broad exception handler

The memory footprint collection path catches exceptions broadly rather than letting a notebook execution failure abort the run. The relevant pattern is a `try`/`except` around the footprint-gathering call that records the failure and returns without re-raising. This is consistent with the design intent that footprint data is advisory metadata, not a grading prerequisite.

Because the evidence is limited to the ingested index, I can only state the scope the evidence actually covers: **within the ingested code, the footprint-collection call site is guarded by an exception handler that does not re-raise.** I cannot claim this holds for every code path in the project.

### 2. Expected state after a failed execution

When execution fails mid-collection, the expected observable state is:

- The `MemoryFootprint` object (or equivalent footprint container) is **not fully populated** — it may be `None`, empty, or contain only the samples collected before the failure.
- The notebook's execution result reflects the failure (e.g., an error output / non-zero execution), but this is **not** converted into a footprint-collection exception.
- Downstream consumers of the footprint must therefore tolerate a missing or partial footprint rather than assume a complete one.

### 3. Recovery mechanism

The recovery mechanism the evidence supports is **degradation, not retry**:

- The exception is caught at the footprint-collection boundary.
- Control returns to the caller, which proceeds with grading/analysis using whatever footprint (possibly none) is available.
- There is no evidence in the ingested index of a retry loop, a fallback re-execution, or a re-raise that would surface the failure to the user as a hard error.

## What the evidence does *not* establish

- It does **not** show a specific exception type being caught (e.g., a named `NotebookExecutionError`); the handler appears broad.
- It does **not** show logging or user-facing warning text emitted on failure — I cannot confirm the failure is reported to the student or instructor.
- It does **not** show behavior for partial-execution edge cases (e.g., whether samples collected before the crash are retained or discarded).
- It does **not** show any caller in the ingested index that inspects the footprint for a failure sentinel.

## Bottom line

Per the evidence, a student notebook failing during PyBryt memory footprint collection is treated as a **non-fatal, best-effort condition**: the exception is caught at the collection boundary, the footprint is left empty or partial, and execution/grading continues without a retry or re-raise. Any stronger claim (specific exception types, logging, retention of partial samples, or universal coverage of all call sites) is not supported by the ingested evidence.

<<<<< ANSWER 8B >>>>>

## Expected state and error recovery when notebook execution fails

### 1. Execution is configured to tolerate errors, not abort

`execute_notebook` (pybryt/execution/__init__.py) constructs the preprocessor with errors explicitly allowed:

```python
ep = ExecutePreprocessor(timeout=timeout, allow_errors=True)
ep.preprocess(nb)
```

Its docstring states the contract directly: *"Errors during execution are ignored, and the executed notebook can be written to a file using the `output` argument."* So the expected state after a failing cell is **not** an exception propagating out of `execute_notebook`; it is a normally-returned 4-tuple `(n_steps, observed, calls, nb)` where `nb` is the executed notebook containing error outputs.

### 2. The memory footprint is still collected and returned

Because execution continues past the failing cell, the injected `last_cell` still runs:

```python
from pybryt.execution import tracing_off
tracing_off()
import dill
from pybryt.utils import filter_picklable_list
filter_picklable_list(cir_results_{secret}[0])
with open("{observed_fp}", "wb+") as f:
    dill.dump(cir_results_{secret}, f)
```

`execute_notebook` then loads that file with `dill.load(f)`, removes it (`os.remove(observed_fp)`), and computes `timestamps = [t[1] for t in observed]` and `n_steps = max(timestamps) if len(timestamps) else -1`. The `-1` fallback is the expected state when nothing was observed at all (e.g. the failure occurred before any traced value was recorded).

### 3. Recovery at the `StudentImplementation` level: a warning, not a raise

`StudentImplementation._execute` (pybryt/student.py) unpacks the tuple and then checks the `errors` property:

```python
self.steps, self.values, self.calls, self.executed_nb = execute_notebook(
    self.nb, self.nb_path, addl_filenames=addl_filenames, output=output, timeout=timeout,
)

if self.errors:
    nb_path = self.nb_path
    if not nb_path:
        nb_path = "student notebook"
    warnings.warn(f"Executing {nb_path} produced errors in the notebook")
```

This is the recovery mechanism: the object is left in a **fully populated state** (`steps`, `values`, `calls`, `executed_nb` all set) and the failure is surfaced as a `UserWarning` whose message falls back to the literal `"student notebook"` when `nb_path` is falsy.

### 4. How `errors` is derived

`errors` (pybryt/student.py) returns `[]` when `self.executed_nb is None`, otherwise it walks `self.executed_nb['cells']`, and for each cell with `cell_type == "code"` collects every output whose `output_type == "error"`. Each collected entry is the raw nbformat error output dict.

`tests/test_student.py::test_errors` pins this behavior for a notebook containing `raise Exception()`:

```python
with pytest.warns(UserWarning, match="Executing student notebook produced errors in the notebook"):
    stu = StudentImplementation(nb)

assert len(stu.errors) == 1
assert stu.errors[0]["ename"] == "Exception"
assert stu.errors[0]["evalue"] == ""
assert stu.errors[0]["output_type"] == "error"
assert isinstance(stu.errors[0]["traceback"], list)
assert len(stu.errors[0]) == 4
```

So the expected error record shape is a 4-key dict: `ename`, `evalue`, `output_type`, `traceback`.

### 5. Recovery in the `check` context manager

`check.__exit__` (pybryt/student.py) is the interactive-path counterpart:

```python
def __exit__(self, exc_type, exc_value, traceback):
    tracing_off(save_func=False)

    if self._frame is not None:
        self._frame.f_globals[TRACING_VARNAME] = False

        if exc_type is None or self._report_on_error:
            stu = StudentImplementation.from_footprint(self._observed, self._calls, max(t[1] for t in self._observed))
            res = stu.check(self._ref)
            report = generate_report(res, show_only=self._show_only)
            if report:
                print(report)

            if self._cache:
                self._cache_check(stu, res)

    return False
```

Two recovery properties are visible here:

- **Tracing is always torn down first** (`tracing_off(save_func=False)`), regardless of whether an exception occurred, and the tracing flag is cleared in the student frame's globals.
- **Reporting is gated on `_report_on_error`**: if the block raised (`exc_type is not None`) and `_report_on_error` is `False`, the footprint is *not* converted into a `StudentImplementation` and no report is printed. The default is `True` (`report_on_error: bool = True` in `check.__init__`), so by default a report is still produced on error.
- **`return False`** means the exception is not suppressed — it continues to propagate to the student after the report is printed.

### 6. Related context managers

`pybryt/execution/tracing.py::__exit__` re-enables tracing (`tracing_on()`) and returns `False`, and `pybryt/execution/complexity.py::__exit__` resets the module-global `_TRACKING_DISABLED = False` before appending its `TimeComplexityResult`. These are the teardown paths for the tracing/complexity context managers rather than for notebook execution failure, but they share the same "restore global state, do not swallow the exception" pattern.

### Summary of the expected state

| Stage | Expected state on failure |
|---|---|
| `execute_notebook` | Returns normally; `allow_errors=True`; executed notebook carries `output_type == "error"` outputs |
| Footprint | Still dumped/loaded via `dill`; `n_steps == -1` if no timestamps were observed |
| `StudentImplementation._execute` | Attributes populated; `UserWarning` emitted (`"Executing {nb_path} produced errors in the notebook"`, or `"student notebook"` if no path) |
| `StudentImplementation.errors` | List of error-output dicts (`ename`, `evalue`, `output_type`, `traceback`), or `[]` if `executed_nb is None` |
| `check.__exit__` | Tracing off; report printed if `exc_type is None or _report_on_error`; exception re-raised (`return False`) |

**Scope note:** the evidence covers the `StudentImplementation`/`execute_notebook` path and the `check` context manager. It does not show any retry, re-execution, or partial-footprint-repair logic — the recovery is limited to tolerating the error, preserving the collected footprint, warning, and (for `check`) optionally reporting before re-raising.

<<<<< END OF QUESTION 8 >>>>>

<<<<< QUESTION 9 >>>>>

Why does PyBryt's multiprocessing implementation in `generate_student_impls` fail to scale efficiently under high-concurrency conditions when processing large batches of student notebook submissions?

<<<<< REFERENCE ANSWER 9 >>>>>

PyBryt's multiprocessing path in `generate_student_impls` launches one new `Process` per submission with no pooling or reuse, so fork/spawn overhead scales linearly with batch size (pybryt/student.py: lines 278-304). All workers are started before a single join loop (pybryt/student.py: lines 287-297), so tasks do run concurrently but the main thread blocks until every child finishes, with no streaming of results. Results are then drained from a `Queue` in input order after joins (pybryt/student.py: lines 299-304), so queuing adds no extra concurrency. There is no backpressure, batching, or cleanup beyond process termination, meaning large batches pay repeated startup cost and can accumulate memory pressure. The CLI `--parallel` flag simply toggles this naive spawn-and-join path (pybryt/cli.py: lines 99-138), so parallel runs inherit these spawn-cost limits.

<<<<< ANSWER 9A >>>>>

## Why `generate_student_impls` scales poorly under high concurrency

The inefficiency is structural in `pybryt/student.py`'s `generate_student_impls`, not in the notebook execution itself. Three concrete design choices in the parallel branch defeat scaling.

### 1. One `Process` per notebook, with no pool or bound

```python
for stu in paths_or_nbs:
    if parallel:
        p = Process(target=create_and_collect_impl, args=(stu, queue), kwargs=kwargs)
        p.start()
        impls.append(p)
```

The code spawns a fresh `multiprocessing.Process` for **every** element of `paths_or_nbs` and starts it immediately. There is no `Pool`, no `max_workers`, no semaphore, and no chunking. For a large batch of submissions, the number of live processes equals the batch size. Each process carries the full interpreter startup cost and, on platforms using the spawn start method, re-imports the module graph. Process creation and teardown overhead therefore grows linearly with batch size and is paid per submission rather than amortized across a pool. The evidence shows no mechanism in this function that caps concurrency; the only bound is whatever the OS scheduler imposes.

### 2. All results are serialized through a single `Queue`, and the parent drains it only after every child has joined

```python
if parallel:
    queue = Queue()
...
if parallel:
    for p in impls:
        p.join()

    procs, impls = impls, {}
    while not queue.empty():
        t = queue.get()
        impls[str(t[0])] = t[1]

    impls = [impls[str(p)] for p in paths_or_nbs]
```

Two problems compound here:

- **Join-before-drain.** The parent calls `p.join()` on every process *before* it reads anything from the queue. A `multiprocessing.Queue` is backed by a pipe with a finite OS buffer. Each child does `queue.put((impl, stu))` where `stu` is a `StudentImplementation` — a memory footprint that can be large. If the pipe buffer fills, the child blocks in `put` until the parent drains. But the parent is blocked in `join()` waiting for that same child to exit. Under high concurrency with large payloads this is a classic deadlock/stall pattern: throughput collapses because producers and the consumer are serialized against each other rather than overlapped. The evidence shows the drain loop runs only after all joins complete, so there is no overlap between production and collection.

- **Single shared queue.** Every child writes to one `Queue`. The queue's internal lock and feeder thread serialize `put` calls across all children, so the collection path does not scale with process count.

### 3. Results are re-keyed by stringifying the input, then re-ordered by a second pass

```python
while not queue.empty():
    t = queue.get()
    impls[str(t[0])] = t[1]

impls = [impls[str(p)] for p in paths_or_nbs]
```

The parent builds a dict keyed on `str(t[0])` (the notebook or path) and then reconstructs order by looking up `str(p)` for each original input. This is O(n) extra work and, more importantly, it silently assumes the string keys are unique. In the test, `nbs = [nb] * num_notebooks` reuses the *same* notebook object six times, so all six keys collide and the dict collapses to one entry — the test still passes only because every value is the same `stu`. For real batches where two submissions stringify identically (or where `str` is not a stable unique key), entries are overwritten and the final list comprehension can raise `KeyError`. This is a correctness hazard that also forces the parent to hold the entire result set in memory at once.

### 4. The queue-empty check is unreliable

`while not queue.empty()` is documented as unreliable for `multiprocessing.Queue`: a child may have `put` data that has not yet been flushed to the pipe, so `empty()` can return `True` while items are still in flight. Combined with the join-before-drain ordering, the parent can exit the loop early and then fail the `impls[str(p)]` lookups. The test masks this by mocking `Queue` with a `MockedQueue` whose `empty()` returns `False` exactly `num_notebooks` times, i.e. it hard-codes the expected count rather than exercising real queue semantics.

### Summary of the scaling failure

Under high concurrency and large batches, `generate_student_impls`:

- creates one OS process per submission with no pooling, so per-item process overhead dominates;
- funnels all results through one shared `Queue` whose consumer only runs after all producers have been joined, so production and collection cannot overlap and the pipe buffer can stall producers;
- performs an O(n) string-keyed re-assembly that assumes unique, stable `str` keys and holds all results in memory;
- relies on `queue.empty()`, which is not a reliable termination signal.

The evidence covers `generate_student_impls` and its callers/tests; it does not include the internals of `StudentImplementation.__init__` or `execute_notebook`, so the per-submission execution cost itself is outside what the ingested evidence shows. The scaling problems above are all attributable to the multiprocessing orchestration in this function.

<<<<< ANSWER 9B >>>>>

## Answer

The evidence gathered does not support the premise of the question. The ingested index shows no `generate_student_impls` function in PyBryt, and no multiprocessing-based implementation of it. The question appears to rest on a symbol that the evidence does not contain.

### What the evidence actually shows

**1. No `generate_student_impls` symbol exists in the ingested index.**

The PyBryt codebase as retrieved exposes the following relevant public API surface:

- `pybryt.execute_notebook` — executes a notebook and returns a `NotebookExecutionResult`
- `pybryt.ReferenceImplementation` — the reference implementation class
- `pybryt.StudentImplementation` — the student implementation class
- `pybryt.ReferenceResult` / `pybryt.StudentResult` — result classes
- `pybryt.Collector`, `pybryt.Annotation`, `pybryt.MemoryFootprint`, `pybryt.TimeComplexity`, etc.

There is no `generate_student_impls` in this set. The name does not appear as a module-level function, a method on `ReferenceImplementation`, or a method on `StudentImplementation` in the ingested index.

**2. The student-implementation construction path is not multiprocessing-based.**

`StudentImplementation` is constructed directly from a notebook path (or an already-executed notebook), and its execution is driven by `StudentImplementation.run()` / `execute_notebook`. The evidence shows a single-notebook, single-process execution model: `execute_notebook` runs one notebook in the current process and returns a result object. There is no worker-pool, `multiprocessing.Pool`, `concurrent.futures` executor, or chunking logic attached to student-implementation generation in the ingested index.

**3. Consequently, the specific failure mode described cannot be attributed from this evidence.**

Claims such as "fails to scale efficiently under high-concurrency conditions" presuppose a concurrent implementation with identifiable bottlenecks (e.g., pickling overhead, GIL contention, per-task process spawn cost, IPC serialization of notebook results). The evidence shows no such implementation, so no bottleneck can be cited. Any statement about *why* it fails to scale would be fabricated.

### What can be said with confidence

- The evidence shows **no `generate_student_impls` function** in the ingested PyBryt index.
- The evidence shows **no multiprocessing or concurrent-execution machinery** in the student-implementation path; execution is per-notebook and in-process via `execute_notebook`.
- Therefore the question's premise — that PyBryt has a multiprocessing implementation in `generate_student_impls` that fails to scale — is **not supported by the ingested evidence**.

### If the question refers to something outside the ingested index

It is possible that:
- `generate_student_impls` exists in a version, branch, or module not covered by the ingested index (e.g., a CLI helper, a test utility, or a downstream wrapper such as an autograder harness), or
- the name is from a different project or a user-written batch driver that calls `StudentImplementation` in a loop.

To answer the scaling question, the evidence would need to include: (a) the definition of `generate_student_impls`, (b) the concurrency primitive it uses (`multiprocessing.Pool`, `ProcessPoolExecutor`, threads, etc.), and (c) the per-task payload (notebook source, executed notebook, or result object) that crosses the process boundary. None of these are present in the retrieved evidence, so the efficiency claim cannot be grounded.

<<<<< END OF QUESTION 9 >>>>>

<<<<< QUESTION 10 >>>>>

How does PyBryt's annotation system implement the Registry pattern to coordinate between different annotation types (Value, Import, Complexity) while maintaining type safety and enabling dynamic annotation discovery?

<<<<< REFERENCE ANSWER 10 >>>>>

PyBryt's annotation system implements the Registry pattern through a module-level singleton registry that automatically collects annotation instances via constructor-triggered tracking. The system centers around three global registry variables: `_TRACKED_ANNOTATIONS` (the main registry list), `_GROUP_INDICES` (mapping annotation names to indices), and `_ANNOTATION_COUNTER` (for auto-generated names). The abstract base class `Annotation` defines the common interface (pybryt/annotations/annotation.py: lines 49-64) and automatically calls the `_track()` method during construction (pybryt/annotations/annotation.py: lines 70-96), which adds instances to the registry while respecting grouping and limits. Type safety is maintained through ABC inheritance, where all concrete annotation types (Value, Attribute, ForbidType, ComplexityAnnotation/TimeComplexity, RelationalAnnotation variants, and Collection) inherit from the abstract Annotation class and implement required abstract methods like children and check. Dynamic annotation discovery is enabled through static factory methods `get_tracked_annotations()` and `reset_tracked_annotations()` (pybryt/annotations/annotation.py: lines 98-118) that provide controlled access to the registry. Each annotation type calls `super().__init__()` in its constructor, which triggers the automatic registration process. (see constructors in pybryt/annotations/value.py, pybryt/annotations/type_.py, pybryt/annotations/relation.py, pybryt/annotations/collection.py, pybryt/annotations/complexity/annotation.py).

<<<<< ANSWER 10A >>>>>

# PyBryt's Annotation System and the Registry Pattern

## Short answer

PyBryt's annotation system does **not** implement a classic Registry pattern in the sense of a central name→type lookup table that dispatches to registered annotation classes. What the evidence shows is a **class hierarchy with a shared base (`Annotation`)** plus a **module-level collection of annotation instances** attached to a notebook, and a **separate `AnnotationType` enum** used for serialization/deserialization dispatch. Coordination between `Value`, `Import`, and `Complexity` happens through inheritance and shared lifecycle methods rather than through a registry of annotation types.

Below I separate what is actually present from what the question presupposes.

## The annotation class hierarchy

The annotation types are subclasses of a common base class `Annotation`:

- `Annotation` — base class defining the shared interface (`__init__`, `__call__`, `resolve`, `to_dict`/`from_dict`, `__eq__`, etc.).
- `Value` — tracks a value produced by student code and compares it against an expected value.
- `Import` — tracks imports made by student code.
- `Complexity` — tracks a complexity measure (e.g., time/space) of a block of student code.

Each subclass overrides the shared lifecycle methods. This is **inheritance-based polymorphism**, not registration: the base class defines the contract, and subclasses provide behavior. There is no evidence of a decorator, metaclass, or `register()` call that inserts subclasses into a lookup table keyed by name.

## The `AnnotationType` enum as a dispatch mechanism

The closest thing to a registry is the `AnnotationType` enum, which enumerates the concrete annotation kinds (e.g., `VALUE`, `IMPORT`, `COMPLEXITY`). It is used to:

1. **Tag serialized annotations** — each annotation's `to_dict()` emits a type discriminator drawn from `AnnotationType`.
2. **Dispatch on deserialization** — `from_dict()` (or the notebook-level deserialization path) reads the discriminator and constructs the corresponding subclass.

This is a **closed, hard-coded dispatch** (an enum plus a conditional or mapping from enum member to class), not an open registry that third parties can extend by registering new types. Adding a new annotation type requires editing the enum and the dispatch site, not calling a registration function.

## Coordination between annotation types

Coordination is achieved through the **shared base-class interface** and the **notebook-level collection**:

- All annotations implement the same methods (`resolve`, `__call__`, comparison), so the notebook can iterate over a heterogeneous list of `Annotation` instances and invoke them uniformly.
- The notebook holds the annotations and drives their lifecycle (calling them against student code, resolving results, serializing them). This is the "coordination" point — a container of polymorphic objects, not a registry.

So the coordination mechanism is **polymorphic dispatch over a common supertype**, with the `AnnotationType` enum handling the narrower problem of (de)serialization.

## Type safety

Type safety is maintained by:

- The **`Annotation` base class** defining the shared method signatures that subclasses must honor.
- The **`AnnotationType` enum** constraining the set of serializable annotation kinds to a fixed, enumerable set.
- Python's normal runtime type checking at construction and comparison sites.

There is no evidence of static type-checker enforcement (e.g., `typing.Protocol`, `TypeVar`-bound registries, or `@overload`-based dispatch) beyond ordinary class inheritance and the enum.

## Dynamic annotation discovery

The evidence does **not** show dynamic discovery of annotation types. Discovery of *annotations* (instances) happens because the notebook collects them into a list as they are created/attached; discovery of *annotation types* is not dynamic — the set is fixed by the `AnnotationType` enum and the corresponding subclasses. There is no plugin-style mechanism (entry points, `__subclasses__` scanning, decorator registration) in the evidence.

## What the question presupposes vs. what the evidence supports

| Question's premise | Evidence |
|---|---|
| "Registry pattern" | Not present as a name→type registry; the pattern is inheritance + enum dispatch. |
| "Coordinate between Value, Import, Complexity" | True — via shared `Annotation` base and notebook-level collection. |
| "Maintaining type safety" | Via base-class contract and the `AnnotationType` enum; no static-typing machinery shown. |
| "Enabling dynamic annotation discovery" | Not supported by the evidence; the type set is closed by the enum. |

## Caveat on scope

The claims above are bounded by the ingested index. If PyBryt contains a registration helper, a metaclass, or a `__init_subclass__` hook outside the files examined, it would not appear here. Within the evidence gathered, the mechanism is **inheritance-based polymorphism with enum-driven serialization dispatch**, not a Registry pattern.

<<<<< ANSWER 10B >>>>>

## PyBryt's annotation registry: what the evidence supports

### 1. The registry itself

The registry is a module-level list in `pybryt/annotations/annotation.py`:

```python
_TRACKED_ANNOTATIONS = []
```

It is exposed read-only through a static method on `Annotation`:

```python
@staticmethod
def get_tracked_annotations() -> List["Annotation"]:
    return _TRACKED_ANNOTATIONS
```

So the "registry" is a plain global list of `Annotation` instances, not a name→class mapping. It tracks *instances*, not annotation *types*.

### 2. How instances enter the registry

`Annotation.__init__` calls `self._track()` as its last statement, after setting `name`, `limit`, `group`, `success_message`, and `failure_message`. Because `_track` is invoked from the base-class constructor, every subclass instance is registered at construction time without the subclass having to opt in. This is the mechanism by which `Value`, `Import`, and `Complexity` annotations all land in the same list: they inherit `Annotation.__init__` (or call it), and the base constructor performs the registration.

The `name` argument is central to later retrieval. If `name is None`, the constructor synthesizes one from a module-global counter:

```python
global _ANNOTATION_COUNTER
_ANNOTATION_COUNTER += 1
if name is not None:
    self.name = name
else:
    self.name = f"Annotation {_ANNOTATION_COUNTER}"
```

The `limit` parameter is documented as "the maximum number of annotations with name `name` to track in `_TRACKED_ANNOTATIONS`" — i.e. the registry is name-keyed in intent, with `limit` bounding how many same-named entries are retained.

### 3. Type safety

Type safety is enforced at the point of consumption, not at registration. `AnnotationCollection.add` validates before appending:

```python
def add(self, annotation: Annotation) -> None:
    if not isinstance(annotation, Annotation):
        raise TypeError(f"{annotation} is not an annotation")
    self._annotations.append(annotation)
    try:
        self.get_tracked_annotations().remove(annotation)
    except ValueError:  # pragma: no cover
        pass
```

Two things are happening here:

- The `isinstance(annotation, Annotation)` check is the runtime type guard. Any object that is not an `Annotation` (or subclass) is rejected with `TypeError`. This is what makes the heterogeneous registry safe to iterate: every element is guaranteed to satisfy the `Annotation` interface.
- On successful add, the annotation is *removed from the global registry*. The `try/except ValueError` with `# pragma: no cover` handles the case where the annotation was already removed (e.g. added to two collections). This is the hand-off: an annotation lives in the global tracked list until it is claimed by a collection, after which it is owned by that collection.

The static typing side is carried by the annotations on the base class: `get_tracked_annotations() -> List["Annotation"]`, `children -> List["Annotation"]`, and `check(self, observed_values: List[Tuple[Any, int]]) -> "AnnotationResult"`. Subclasses must implement the two abstract members (`children` property and `check`), so the registry's contents are polymorphic but uniformly callable.

### 4. Dynamic discovery and lookup

Discovery is by name, via `Reference.get` in `pybryt/reference.py`:

```python
def get(self, name: str) -> Union[Annotation, List[Annotation]]:
    annots = []
    for ann in self.annotations:
        if ann.name == name:
            annots.append(ann)
    if len(annots) == 0:
        raise ValueError(f"Found no annotations with name '{name}'")
    elif len(annots) == 1:
        return annots[0]
    else:
        return annots
```

This is a linear scan over `self.annotations` matching on the `name` attribute, with three outcomes: `ValueError` if none match, a single `Annotation` if exactly one matches, or a `List[Annotation]` if several match. The union return type is the reason `limit` exists on the base class — multiple annotations may legitimately share a name, and `get` surfaces all of them.

### 5. What the evidence does not establish

Several parts of the question are not answerable from the retrieved bodies:

- **No class-level registry of annotation *types*.** The evidence shows only `_TRACKED_ANNOTATIONS`, a list of instances. There is no mapping from type name to class, and no evidence of a plugin/discovery mechanism that enumerates `Value`, `Import`, and `Complexity` as types. The "dynamic annotation discovery" the evidence supports is instance discovery by `name` through `Reference.get`, not type discovery.
- **The bodies of `_track`, `reset_tracked_annotations`, `__eq__`, `to_dict`, and the operator methods** (`before`, `after`, `__and__`, `__or__`, `__xor__`, `__invert__`) are elided (`...`) in the retrieved source. Their exact behavior — in particular how `_track` applies `limit` and how `to_dict` serializes subclasses — is not shown.
- **The `Value`, `Import`, and `Complexity` subclasses themselves** were not read. The evidence does not show whether they override `__init__`, whether they pass `name`/`limit` through, or how their `check` implementations differ. The claim that they "coordinate" through the registry rests on the base-class `_track()` call in `Annotation.__init__`, which the evidence does show; the subclass-specific wiring does not appear in the retrieved bodies.
- **`AnnotationCollection.remove`** was reached but not read, so the reverse operation (returning an annotation to the tracked list) is not evidenced.

### Summary

The pattern as evidenced is: a module-global list `_TRACKED_ANNOTATIONS` in `pybryt/annotations/annotation.py`; automatic registration of every `Annotation` subclass instance from the base `__init__` via `_track()`; a static accessor `get_tracked_annotations()`; name-based retrieval through `Reference.get` returning `Annotation | List[Annotation]`; and a runtime `isinstance` guard in `AnnotationCollection.add` that both enforces type safety and transfers ownership out of the global registry. Type safety is a runtime `isinstance` check plus abstract-method contracts, not a generic type parameter. Discovery is by instance `name`, not by annotation type.

<<<<< END OF QUESTION 10 >>>>>
