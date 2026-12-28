# fitbenchmarking/fitbenchmarking at `df465dc1b60d580dfb885ee9d03866c25988566f`

## Q1

### Question

Why does the runtime limit enforcement mechanism become inefficient when scaling to benchmarks with many fitting problems and minimizers?

### Reference answer

The runtime limit enforcement mechanism becomes inefficient when scaling due to several architectural factors in the benchmarking system. The system employs a 6-level nested loop structure as documented in fitbenchmarking/core/fitting_benchmarking.py: benchmark problems, starting values, software, minimizers, jacobians, and hessians. Timer operations accumulate overhead at each iteration level within this structure. The TimerWithMaxTime class (fitbenchmarking/utils/timer.py: lines 9-61) tracks cumulative elapsed time by continuously adding intervals to total_elapsed_time in its stop() method (line 39), and each check_elapsed_time() call (lines 50-61) performs time calculations and comparisons. Timer reset operations occur redundantly at multiple abstraction levels, with controller.timer.reset() calls appearing at lines 578 and 611 of fitbenchmarking/core/fitting_benchmarking.py in the perform_fit function, creating repetitive state management overhead. The 18 different controller implementations exhibit inconsistent timer integration patterns: the BumpsController (fitbenchmarking/controllers/bumps_controller.py: lines 126-145) uses abort_test callbacks with the _check_timer_abort_test method for real-time checking during optimization iterations, while most other controllers rely on the base controller's timer start/stop mechanism in the execute method (fitbenchmarking/controllers/base_controller.py: lines 207-214). Additionally, check_elapsed_time() is invoked during model evaluation in the eval_model method (fitbenchmarking/parsing/fitting_problem.py: line 140), meaning every function evaluation during fitting triggers a timer check with its associated time() system call. This heterogeneous timer architecture, combined with the multiplicative effect of deeply nested loops across many problems and minimizers, results in timer overhead that scales poorly with benchmark size.

### Our answer

## Why runtime-limit enforcement becomes inefficient at scale

The evidence supports a specific mechanism: the runtime limit is enforced by **polling inside the minimizer's own iteration loop**, not by an external watchdog. That design has a cost profile that degrades as the number of fitting problems and minimizers grows.

### 1. The timer is a per-fit object with no shared state

`TimerWithMaxTime.__init__` (fitbenchmarking/utils/timer.py) stores three instance fields:

```python
self.max_runtime: float = max_runtime
self.total_elapsed_time: float = 0.0
self.start_time: float = None
```

`reset()` sets `total_elapsed_time = 0.0` and `start_time = None` "so it can be used for timing a different fit combination." The docstring of `max_runtime` in docs/source/users/options/fitting_option.rst confirms the intended granularity: it "sets the maximum runtime a minimizer has to solve **one benchmark problem** `num_runs` number of times." So the budget is scoped per (problem × minimizer × run-set) combination, and the timer is reset between combinations rather than accumulating across the whole benchmark.

### 2. Enforcement is a check that must be called from inside the fit

`TimerWithMaxTime.check_elapsed_time` only raises when invoked:

```python
is_timing = self.start_time is not None
active_elapsed_time = time() - self.start_time if is_timing else 0.0

if self.total_elapsed_time + active_elapsed_time > self.max_runtime:
    self.stop()
    raise MaxRuntimeError
```

Nothing in the timer itself schedules or interrupts anything. The only call site in the evidence is `BumpsController._check_timer_abort_test` (fitbenchmarking/controllers/bumps_controller.py), which wraps the call in a try/except and converts `MaxRuntimeError` into a boolean:

```python
try:
    self.timer.check_elapsed_time()
except MaxRuntimeError:
    return True
return False
```

The name `_check_timer_abort_test` and its `-> bool` return indicate it is a predicate the minimizer loop consults to decide whether to stop — i.e. the abort is cooperative and depends on the minimizer calling back into the controller. The evidence shows this pattern for the bumps controller; it does not show the equivalent for other controllers, so the scope of "polling" enforcement across all minimizers is not established here.

### 3. The timer is started/stopped around the whole fit, not around each iteration

`Controller.execute` (fitbenchmarking/controllers/base_controller.py):

```python
self.timer.start()
self.fit()
self.timer.stop()
```

`start()` records `time()` once; `stop()` adds `time() - self.start_time` to `total_elapsed_time`. Between `start()` and `stop()`, the only way the limit can take effect is via the in-loop `check_elapsed_time` calls described above. If a minimizer does not poll, the limit is only observed after `self.fit()` returns — i.e. the enforcement is bounded by the minimizer's own iteration granularity, not by wall-clock precision.

### 4. Where the inefficiency comes from at scale

Combining the above:

- **Per-combination reset means the budget is re-armed for every (problem, minimizer) pair.** With many fitting problems and many minimizers, the number of timer lifecycles scales as the product of the two, and each lifecycle is a fresh `start`/`stop`/`reset` sequence rather than one global deadline. The `max_runtime` option is documented as a per-problem-per-minimizer cap, so a benchmark with N problems and M minimizers can consume up to N × M × `max_runtime` before the run terminates — the limit does not bound total benchmark time.
- **Enforcement cost is paid inside the hot loop.** Because `check_elapsed_time` is invoked from the minimizer's iteration path (via `_check_timer_abort_test`), each poll performs a `time()` call plus arithmetic and a comparison. The evidence does not show the polling frequency, so the per-iteration overhead cannot be quantified from what is here; but the structure — a Python-level predicate evaluated inside the fit loop — is the kind of check whose aggregate cost grows with total iteration count across all problems and minimizers.
- **The abort is cooperative, so the effective cutoff is quantized by the minimizer's iteration length.** A minimizer that checks rarely, or whose single iteration is long, will overshoot `max_runtime`; the docs acknowledge this indirectly: "depending on platform the time specified with `max_runtime` may not match entirely with the absolute run-times specified in tables." At scale, these overshoots accumulate across many combinations.
- **The timer carries no cross-combination accounting.** `reset()` zeroes `total_elapsed_time`, and `__init__` initializes it to `0.0`; there is no field in the evidence that accumulates time across problems or minimizers. So the mechanism cannot short-circuit a large benchmark once a global budget is exhausted — it can only stop the current combination.

### What the evidence does not establish

- The polling frequency of `_check_timer_abort_test` inside the bumps iteration loop is not shown, so the per-iteration overhead is not quantified.
- Whether controllers other than `BumpsController` implement the same in-loop check is not shown; the evidence contains one such call site.
- The call sites of `TimerWithMaxTime` construction and `reset()` in the benchmarking driver are not in the evidence (the `fitting_benchmarking.py` reference is only an import line mentioning `MaxRuntimeError`), so the exact number of timer lifecycles per benchmark run is inferred from the `max_runtime` documentation rather than observed in code.

Within those bounds, the inefficiency is structural: a per-combination, cooperatively-polled timer whose enforcement granularity is the minimizer's iteration, re-armed for every problem × minimizer pair, rather than a single global deadline enforced independently of the fit loop.

_5 piece(s) of evidence · 16.6s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q2

### Question

How does the algorithm classification system categorize and select minimization algorithms across different fitting software controllers in the benchmarking framework?

### Reference answer

Each controller uses an algorithm_check dictionary that maps algorithm categories to available minimizers. The base Controller class (fitbenchmarking/controllers/base_controller.py: lines 28-63) defines this template with 12 categories: 'all', 'ls', 'deriv_free', 'general', 'simplex', 'trust_region', 'levenberg-marquardt', 'gauss_newton', 'bfgs', 'conjugate_gradient', 'steepest_descent', and 'global_optimization'. Each concrete controller overrides this with its own mappings. For example, ScipyController (fitbenchmarking/controllers/scipy_controller.py: lines 17-31) maps 'Nelder-Mead' to both 'deriv_free' and 'simplex', while GSLController (fitbenchmarking/controllers/gsl_controller.py: lines 21-37) puts 'lmsder' and 'lmder' under 'ls', 'trust_region', and 'levenberg-marquardt'. Controllers also declare jacobian_enabled_solvers (fitbenchmarking/controllers/base_controller.py: lines 65-73) and hessian_enabled_solvers (lines 75-83) to indicate which minimizers can use derivative info.

The ControllerFactory (fitbenchmarking/controllers/controller_factory.py: lines 15-56) creates controllers dynamically. Its create_controller method (lines 24-56) imports the right module based on software name using import_module (line 39), then finds the controller class via getmembers with isclass/issubclass checks (lines 51-55).

The benchmarking loop structure (fitbenchmarking/core/fitting_benchmarking.py: lines 44-49) runs 6 nested levels: problems, starting values, software, minimizers, jacobians, and hessians. The loop_over_minimizers function (fitbenchmarking/core/fitting_benchmarking.py: lines 310-384) handles algorithm selection through three validation steps. First, validate_minimizer (fitbenchmarking/controllers/base_controller.py: lines 280-310) grabs minimizers from algorithm_check for each requested algorithm type (lines 295-296) and checks if the current minimizer appears in any of those lists (line 297). If there's no match, it raises UnknownMinimizerError. Second, the cost function's validate_algorithm_type method (base_cost_func.py: lines 112-130) checks if the minimizer's category conflicts with the cost function. For instance, general cost functions set invalid_algorithm_types = ['ls'] (line 36), so least-squares minimizers get rejected (lines 125-130). Third, if the problem has bounds, check_minimizer_bounds (fitbenchmarking/controllers/base_controller.py: lines 329-343) verifies the minimizer supports bounded optimization by checking support_for_bounds and the no_bounds_minimizers list (lines 339-340). After validation passes, record_alg_type (fitbenchmarking/controllers/base_controller.py: lines 312-327) collects all matching algorithm types for the minimizer by iterating through algorithm_check (lines 323-324) and joining them into a comma-separated string for result reporting.

### Our answer

# Algorithm Classification and Minimizer Selection in FitBenchmarking

## 1. The classification vocabulary

The set of algorithm-type categories is fixed by the base controller's `algorithm_check` dictionary, defined in `fitbenchmarking/controllers/base_controller.py` (evidence 4). Its keys are the twelve categories:

`all`, `ls`, `deriv_free`, `general`, `simplex`, `trust_region`, `levenberg-marquardt`, `gauss_newton`, `bfgs`, `conjugate_gradient`, `steepest_descent`, `global_optimization`.

The same twelve keys appear in `Options.VALID_FITTING['algorithm_type']` in `fitbenchmarking/utils/options.py` (evidence 14), so the option file can only select categories the base class knows about. The user-facing documentation in `docs/source/users/options/fitting_option.rst` (evidence 2) lists the same names with prose definitions, and `docs/source/users/algorithms/minimizer_types.rst` (evidence 22) renders one `.. algorithmcheckdocs::` directive per key.

## 2. Per-controller categorisation

Each controller subclass overrides `algorithm_check`, mapping every category key to the list of minimizers it supports in that category. The base class default is all-empty lists (evidence 4), so a controller that does not override it categorises nothing.

Concrete examples from the evidence:

- **`ScipyController`** (`fitbenchmarking/controllers/scipy_controller.py`, evidence 9): `'all'` = `['Nelder-Mead', 'Powell', 'CG', 'BFGS', 'Newton-CG', 'L-BFGS-B', 'TNC', 'SLSQP']`; `'ls'` = `[None]`; `'deriv_free'` = `['Nelder-Mead', 'Powell']`; `'simplex'` = `['Nelder-Mead']`; `'bfgs'` = `['BFGS', 'L-BFGS-B']`; `'conjugate_gradient'` = `['CG', 'Newton-CG', 'Powell']`; `'trust_region'`, `'levenberg-marquardt'`, `'gauss_newton'`, `'steepest_descent'`, `'global_optimization'` are empty.
- **`ScipyGOController`** (`fitbenchmarking/controllers/scipy_go_controller.py`, evidence 10): `'all'` = `['differential_evolution', 'shgo', 'dual_annealing']`; `'global_optimization'` is the same list; `'deriv_free'` = `['differential_evolution']`; `'simplex'`, `'trust_region'`, `'levenberg-marquardt'`, `'gauss_newton'`, `'bfgs'`, `'conjugate_gradient'`, `'steepest_descent'` are empty.
- **Bumps** (`fitbenchmarking/controllers/bumps_controller.py`, evidence 15): `'ls'` = `['lm-bumps', 'scipy-leastsq']`, `'simplex'` = `['amoeba']`, `'global_optimization'` = `['de']`, etc.
- **Ceres** (`fitbenchmarking/controllers/ceres_controller.py`, evidence 16): `'ls'` contains all eight Ceres solvers; `'trust_region'` = `['Levenberg_Marquardt', 'Dogleg']`; `'bfgs'` = `['BFGS', 'LBFGS']`; `'conjugate_gradient'` = `['Fletcher_Reeves', 'Polak_Ribiere', 'Hestenes_Stiefel']`; `'steepest_descent'` = `['steepest_descent']`; `'deriv_free'`, `'general'`, `'simplex'`, `'levenberg-marquardt'`, `'gauss_newton'`, `'global_optimization'` are empty.
- **DFO** (`fitbenchmarking/controllers/dfo_controller.py`, evidence 18): `'all'` = `['dfogn', 'dfols']`, `'deriv_free'` = `['dfogn', 'dfols']`, `'trust_region'` = `['dfols', 'dfogn']`, `'gauss_newton'` = `['dfogn']`.

Note that the category lists are not required to be disjoint: `'all'` is a superset of the specific categories, and a single minimizer can appear under several keys (e.g. `Nelder-Mead` is in `'all'`, `'deriv_free'`, `'general'` and `'simplex'` for SciPy).

## 3. The valid-minimizer registry

`Options.VALID_MINIMIZERS` in `fitbenchmarking/utils/options.py` (evidence 13) is a separate, software-keyed registry of the minimizer names each software accepts — e.g. `'scipy': ['Nelder-Mead', 'Powell', 'CG', 'BFGS', 'Newton-CG', 'L-BFGS-B', 'TNC', 'SLSQP']`, `'scipy_go': ['differential_evolution', 'shgo', 'dual_annealing']`, `'ralfit': ['gn', 'gn_reg', 'hybrid', 'hybrid_reg']`. `Options.VALID_FITTING['software']` (evidence 14) enumerates the eighteen software names. This registry is the option-file validation layer; the `algorithm_check` dictionaries are the controller-side classification layer. The two are consistent in the cases the evidence shows (SciPy and SciPy GO minimizer names match between `VALID_MINIMIZERS` and the corresponding `algorithm_check['all']`).

## 4. Selection at run time

Selection happens in `loop_over_minimizers` in `fitbenchmarking/core/fitting_benchmarking.py` (evidence 11). For each minimizer in the software's minimizer list it:

1. Sets `controller.minimizer = minimizer`.
2. Calls `controller.validate_minimizer(minimizer, algorithm_type)`, catching `UnknownMinimizerError` and appending the minimizer to `minimizer_failed`.
3. Calls `controller.cost_func.validate_algorithm_type(controller.algorithm_check, minimizer)`, catching `IncompatibleMinimizerError` and likewise appending to `minimizer_failed`.
4. If the problem has `value_ranges`, calls `controller.check_minimizer_bounds(minimizer)`; on `IncompatibleMinimizerError` it sets `controller.flag = 4` and appends a dummy `FittingResult` with `chi_sq=np.inf`, `runtime=np.inf`, and `algorithm_type=controller.record_alg_type(minimizer, options.algorithm_type)`.
5. If `minimizer_check` is still true, runs `loop_over_jacobians`.

The function returns `(results_problem, minimizer_failed)` — the second element being the minimizers dropped by the algorithm-type checks.

## 5. The validation logic

`Controller.validate_minimizer` (`fitbenchmarking/controllers/base_controller.py`, evidence 6) builds `minimzer_selection` by looking up each requested algorithm type in `self.algorithm_check[alg]`, then computes `result = any(minimizer in list for list in minimzer_selection)`. Two failure modes raise `UnknownMinimizerError`:

- `minimzer_selection == [[]]` — the selected software has no minimizers under the requested algorithm type(s).
- `not result` — the minimizer's categorisation does not intersect the requested algorithm type(s); the message names the minimizer and the available lists.

`Controller.record_alg_type` (evidence 7) computes the label recorded on results: `types = [k for k, v in self.algorithm_check.items() if minimizer in v and k in algorithm_type]`, joined with `", "`. So a result's `algorithm_type` string is the intersection of the minimizer's categories with the user's requested categories.

## 6. Documentation generation

`docs/source/_ext/algorithmcheckdocs.py` (evidence 19/20) implements the `AlgorithmCheckDocs` Sphinx directive. Its `run` method walks `fitbenchmarking/controllers/`, skipping `__init__.py`, `base_controller.py`, `controller_factory.py` and `matlab_mixin.py`, derives `software_name` by stripping `_controller` from the filename, instantiates the controller via `factory.ControllerFactory.create_controller(software_name)`, reads `algorithm_check` off the class, and emits `value[software_name] = alg_dict[inp_key]` for the requested `:key:`. This is what populates `minimizer_types.rst` (evidence 22), so the published per-category tables are generated from the same dictionaries the runtime uses.

## 7. Related controller attributes

Two further class attributes gate Jacobian/Hessian use and are documented alongside `algorithm_check` in `docs/source/extending/controllers.rst` (evidence 12): `jacobian_enabled_solvers` and `hessian_enabled_solvers`. Examples: `ScipyController.jacobian_enabled_solvers = ['CG', 'BFGS', 'Newton-CG', 'L-BFGS-B', 'TNC', 'SLSQP']` and `hessian_enabled_solvers = ['Newton-CG']` (evidence 9); `ScipyGOController.jacobian_enabled_solvers = ['shgo', 'dual_annealing']` (evidence 10); `CeresController.jacobian_enabled_solvers` lists all eight Ceres solvers (evidence 17). These are consumed inside each controller's `fit` (e.g. SciPy adds `kwargs["jac"]` only when `self.minimizer in self.jacobian_enabled_solvers`), not by the classification logic itself.

## 8. Bounds handling

`Controller.__init__` (evidence 5) initialises `self.no_bounds_minimizers = []` and `self.support_for_bounds = False`. Subclasses set these: `ScipyController` sets `support_for_bounds = True` and `no_bounds_minimizers = ['Nelder-Mead', 'CG', 'BFGS', 'Newton-CG']` (evidence 9); `ScipyGOController` sets `support_for_bounds = True` and raises `MissingBoundsError` in `setup` if `value_ranges` is `None` or contains infinities (evidence 10). `check_minimizer_bounds` is the method `loop_over_minimizers` calls to enforce this.

## 9. Controller-side minimizer dispatch

Beyond the classification dictionaries, individual controllers dispatch on the minimizer name in `setup`. GSL (`fitbenchmarking/controllers/gsl_controller.py`, evidence 21) partitions minimizers into `_residual_methods = ['lmsder', 'lmder']`, `_function_methods_no_jac = ['nmsimplex', 'nmsimplex2']`, and `_function_methods_with_jac = self.jacobian_enabled_solvers`, raising `UnknownMinimizerError("No {} minimizer for GSL".format(self.minimizer))` otherwise. RALFit (`fitbenchmarking/controllers/ralfit_controller.py`, evidence 25) branches on `gn`, `gn_reg`, `hybrid`, `hybrid_reg` and raises `UnknownMinimizerError("No {} minimizer for RALFit".format(self.minimizer))` otherwise. These are per-controller guards independent of the `algorithm_check`-based selection.

## 10. Test configuration

`setup_options` in `fitbenchmarking/systests/test_regression.py` (evidence 1) shows how the system tests pin one minimizer per software, e.g. `"scipy": "Nelder-Mead"`, `"scipy_ls": "lm-scipy"`, `"bumps": "lm-bumps"`, `"ralfit": "gn"`, `"dfo": "dfols"`, and builds `opts.minimizers = {s: [minimizers[s]] for s in opts.software}`. It also documents which software is excluded from which test type and why (`'gradient_free'` and `'scipy_go'` are left out as they require bounds).

## Scope caveats

- The evidence covers `algorithm_check` bodies for SciPy, SciPy GO, Bumps, Ceres and DFO only; the other controllers' dictionaries are not shown here, so no claim is made about their contents.
- `CostFunc.validate_algorithm_type` is referenced by `loop_over_minimizers` and appears in `fitbenchmarking/cost_func/base_cost_func.py` (evidence 23), but only its signature and docstring fragment are in evidence — its body is not shown, so the exact incompatibility rule it enforces is not stated here.
- `Controller.check_minimizer_bounds`, `check_bounds_respected`, `check_attributes`, `_validate_jacobian` and `_validate_hessian` are listed as methods of `Controller` (evidence 5) but their bodies are not in evidence.

_25 piece(s) of evidence · 13.0s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q3

### Question

Where is the table column toggling functionality implemented for dynamically showing/hiding minimizer columns in the results tables?

### Reference answer

The table column toggling functionality spans JavaScript, Python, and HTML template layers. The core toggle logic lives in the toggle_minimizer() function (fitbenchmarking/templates/js/table.js: lines 47-69), which uses jQuery to dynamically show and hide minimizer columns. When called, it locates the minimizer header element by text matching, toggles its visibility, then adjusts the colspan of parent headers (cost function and software) via the _adjust_colspan() helper (fitbenchmarking/templates/js/table.js: lines 16-31). It also toggles all data cells in that column by computing the column index from a custom 'col' attribute and using an nth-child CSS selector.

The Python backend generates the necessary HTML structure through the Table class (fitbenchmarking/results_processing/base_table.py: lines 22-83). The minimizer_dropdown_html() method (lines 539-559) builds checkbox dropdown controls where each checkbox's onclick handler calls toggle_minimizer() with the software and minimizer name. The to_html() method (lines 300-364) creates table headers with specific CSS classes: cost_function_header, software_header, and minimizer_header (lines 310-323). These classes let the JavaScript precisely target the right DOM elements.

The HTML template (fitbenchmarking/templates/table_template.html) ties everything together. Lines 42-44 render the problem and minimizer dropdown controls, lines 58-60 render the table itself, and line 13 loads the table.js script. The dropdown visibility toggle uses show_dropdown() from dropdown.js (lines 1-9), which adds or removes a 'visible' CSS class. The dropdown_style.css (lines 55-61) defines how this class controls display state, switching the dropdown items from display:none to display:block.

### Our answer

## Where minimizer column toggling is implemented

The functionality is split across two layers: a JavaScript function that performs the show/hide, and a Python method that generates the dropdown whose checkboxes invoke it.

### 1. The toggle logic — `toggle_minimizer` in `fitbenchmarking/templates/js/table.js`

This is the function that actually shows/hides a minimizer's column. It takes `software` and `minimizer` strings and:

- Locates the cost-function header (`a.cost_function_header`), the software header (via `_find_element_from_text("a.software_header", software)`), and the minimizer header (via `_find_element_from_text("a.minimizer_header", minimizer)`).
- Toggles the minimizer header itself: `minimizer_header.toggle();`
- Reads the resulting visibility: `var is_visible = minimizer_header.is(":visible");`
- Adjusts the `colspan` of the cost-function and software headers by calling `_adjust_colspan(cost_function_header, is_visible)` and `_adjust_colspan(software_header, is_visible)`.
- Derives the table id from the software header's ancestors (`software_header.parent().parent().parent().attr("id")`).
- Toggles the corresponding data cells in each row, computing the column index from the header's `col` attribute plus 2:
  ```js
  minimizer_text.each(function() { 
      var column_num = parseInt($(this).attr('col')) + 2;
      $("#" + table_id + " tr > td:nth-child(" + column_num + ")").toggle();
  });
  ```

### 2. The colspan bookkeeping — `_adjust_colspan` in the same file

`_adjust_colspan(header, increment)` increments or decrements the header's `colspan` attribute (treating a missing/NaN colspan as 0 or 1), and hides the parent header when the new colspan reaches 0, otherwise shows it. This keeps the spanning headers consistent as minimizer sub-columns are hidden.

### 3. The UI that triggers it — `minimizer_dropdown_html` in `fitbenchmarking/results_processing/base_table.py`

This method builds the "Select Minimizers" dropdown. It collects `(software, modified_minimizer_name())` pairs from the sorted results, de-duplicates them with `dict.fromkeys`, and emits one checkbox per minimizer, each wired to the JS function:

```python
f'onclick="toggle_minimizer(\'{software}\', '
f'\'{minimizer}\')"/> {minimizer}</label></li>'
```

The list is wrapped by `self._dropdown_html("minimizer_dropdown", "Select Minimizers", items)`.

### 4. Wiring into table generation — `generate_table` in `fitbenchmarking/results_processing/tables.py`

`generate_table` calls `table.minimizer_dropdown_html()` and places the result in the returned HTML dict under the key `'minim_dropdown'`, alongside `'table'` and `'problem_dropdown'`.

### 5. Test coverage

- `test_dropdown_html_correct` in `fitbenchmarking/results_processing/tests/test_tables.py` calls `generate_table` and compares `html["minim_dropdown"]` against the expected file `minimizer_dropdown.html`.
- That expected file (`fitbenchmarking/results_processing/tests/expected_results/minimizer_dropdown.html`) shows the generated markup, e.g. `<input type="checkbox" checked=true onclick="toggle_minimizer('scipy-ls', 'dogbox')"/> dogbox`, confirming the `software`/`minimizer` argument pairing.

### Summary

The column show/hide behavior lives in `toggle_minimizer` (with `_adjust_colspan`) in `fitbenchmarking/templates/js/table.js`; the dropdown that invokes it is generated by `Table.minimizer_dropdown_html` in `fitbenchmarking/results_processing/base_table.py`, and is surfaced through `generate_table` in `fitbenchmarking/results_processing/tables.py` under the `'minim_dropdown'` key.

_6 piece(s) of evidence · 9.5s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q4

### Question

What is the algorithm categorization scheme used by the controller system to classify optimization minimizers?

### Reference answer

The algorithm categorization scheme uses a standardized dictionary called algorithm_check defined in the base Controller class (fitbenchmarking/controllers/base_controller.py: lines 28-63). This template contains 12 predefined category keys: 'all' for complete minimizer lists, 'ls' for least-squares algorithms, 'deriv_free' for derivative-free methods, 'general' for generic min f(x) solvers, 'simplex' for Nelder-Mead style algorithms, 'trust_region' for trust-region approaches, 'levenberg-marquardt' for LM algorithms, 'gauss_newton' for Gauss-Newton methods, 'bfgs' for BFGS variants, 'conjugate_gradient' for CG methods, 'steepest_descent' for gradient descent, and 'global_optimization' for global optimizers. Each category maps to a list of minimizer names supported by that controller.

Concrete controllers override this dictionary with their software-specific mappings. ScipyController (fitbenchmarking/controllers/scipy_controller.py: lines 17-31) maps 'Nelder-Mead' to both 'deriv_free' and 'simplex', while 'BFGS' and 'L-BFGS-B' go under 'bfgs'. GSLController (fitbenchmarking/controllers/gsl_controller.py: lines 21-37) classifies 'lmsder' and 'lmder' under 'ls', 'trust_region', and 'levenberg-marquardt' simultaneously, reflecting how a single minimizer can belong to multiple categories.

The validate_minimizer method (fitbenchmarking/controllers/base_controller.py: lines 280-310) enforces this scheme during benchmarking. It retrieves the minimizer lists for each requested algorithm type from algorithm_check (lines 295-296), then checks whether the current minimizer appears in any of those lists (line 297). If no match is found, it raises UnknownMinimizerError. The record_alg_type method (lines 312-327) uses the same dictionary to record which algorithm types a minimizer matched, iterating through algorithm_check entries and collecting matching category names into a comma-separated string for reporting.

### Our answer

# Algorithm Categorization Scheme in FitBenchmarking's Controller System

## The scheme

The controller system classifies optimization minimizers through a per-controller dictionary attribute named `algorithm_check`. Its **keys** are the algorithm-type categories and its **values** are lists of minimizer names (strings) that belong to each category for that particular fitting software.

The base class `Controller` (`fitbenchmarking/controllers/base_controller.py`) declares the canonical set of keys and initializes every value to an empty list:

```python
algorithm_check = {'all': [],
                   'ls': [],
                   'deriv_free': [],
                   'general': [],
                   'simplex': [],
                   'trust_region': [],
                   'levenberg-marquardt': [],
                   'gauss_newton': [],
                   'bfgs': [],
                   'conjugate_gradient': [],
                   'steepest_descent': [],
                   'global_optimization': []}
```

The docstring on `Controller.algorithm_check` documents the meaning of each key:

| Key | Meaning (per the docstring) |
|---|---|
| `all` | all minimizers |
| `ls` | least-squares fitting algorithms |
| `deriv_free` | derivative-free algorithms (cannot use derivative information — e.g. the `Simplex` method in `Mantid`) |
| `general` | minimizers which solve a generic `min f(x)` |
| `simplex` | derivative-free simplex-based algorithms, e.g. Nelder-Mead |
| `trust_region` | algorithms employing a trust-region approach |
| `levenberg-marquardt` | minimizers using the Levenberg-Marquardt algorithm |
| `gauss_newton` | minimizers using the Gauss-Newton algorithm |
| `bfgs` | minimizers using the BFGS algorithm |
| `conjugate_gradient` | Conjugate Gradient algorithms |
| `steepest_descent` | Steepest Descent algorithms |
| `global_optimization` | Global Optimization algorithms |

The same twelve categories are enumerated in the user documentation at `docs/source/users/options/fitting_option.rst` under the `algorithm_type` fitting option, and the `VALID_FITTING['algorithm_type']` list in `fitbenchmarking/utils/options.py` (lines 59–66) validates exactly this set:

```python
'algorithm_type': ['all', 'ls', 'deriv_free', 'general', 'simplex',
                   'trust_region', 'levenberg-marquardt',
                   'gauss_newton', 'bfgs', 'conjugate_gradient',
                   'steepest_descent', 'global_optimization']
```

## How a controller populates it

Each concrete controller subclass overrides `algorithm_check` with the minimizers it exposes, distributed across the categories. Two examples from the evidence:

- `MinuitController` (`fitbenchmarking/controllers/minuit_controller.py`) lists `'minuit'` under both `all` and `general`, leaving the other ten categories empty.
- `BumpsController` (`fitbenchmarking/controllers/bumps_controller.py`) distributes its five minimizers, e.g. `'amoeba'` under `deriv_free`, `simplex`, and `general`; `'lm-bumps'` and `'scipy-leastsq'` under `ls`, `trust_region`, and `levenberg-marquardt`; `'newton'` under `general` and `bfgs`; `'de'` under `deriv_free`, `general`, and `global_optimization`.
- `CeresController` (`fitbenchmarking/controllers/ceres_controller.py`) maps its eight minimizers across `all`, `ls`, `trust_region`, `bfgs`, `conjugate_gradient`, and `steepest_descent`.

A minimizer may therefore appear under multiple keys, and a category may be empty for a given controller.

## How the categorization is consumed

Two mechanisms use the scheme:

1. **Recording the type of a selected minimizer.** `Controller.record_alg_type(self, minimizer, algorithm_type)` (`base_controller.py`) intersects the categories the user selected in options with the categories the minimizer actually belongs to:

   ```python
   types = [k for k, v in self.algorithm_check.items()
            if minimizer in v and k in algorithm_type]
   type_str = ", ".join(types)
   return type_str
   ```

   The result is stored per minimizer in `Options.minimizer_alg_type` (initialized in `Options.__init__` in `fitbenchmarking/utils/options.py`).

2. **Generating documentation.** The Sphinx directive `AlgorithmCheckDocs` (`docs/source/_ext/algorithmcheckdocs.py`) iterates over every `*_controller.py` file (skipping `__init__.py`, `base_controller.py`, `controller_factory.py`, and `matlab_mixin.py`), instantiates each controller via `ControllerFactory`, reads `getattr(controller_class, 'algorithm_check')`, and emits the list for the requested `:key:`. The page `docs/source/users/algorithms/minimizer_types.rst` invokes this directive once per category (`ls`, `deriv_free`, `general`, `simplex`, `trust_region`, `levenberg-marquardt`, `gauss_newton`, `bfgs`, `conjugate_gradient`, `steepest_descent`, `global_optimization`) to produce the "Algorithm Types of Available Minimizers" listing.

## Scope note

The evidence shows the twelve-key scheme as defined in `base_controller.py`, validated in `VALID_FITTING`, documented in `fitting_option.rst` and `minimizer_types.rst`, and populated in the `MinuitController`, `BumpsController`, and `CeresController` bodies that were read. The evidence does not include the `algorithm_check` bodies of the other controllers (e.g. `gsl`, `mantid`, `scipy`, `ralfit`), so no claim is made here about how those specific controllers distribute their minimizers.

_16 piece(s) of evidence · 7.5s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q5

### Question

Why does the runtime metric aggregation system in fitbenchmarking use simple averaging instead of more robust statistical measures for processing multiple timing measurements?

### Reference answer

The runtime metric aggregation in fitbenchmarking uses simple arithmetic averaging for implementation simplicity and API consistency rather than statistical sophistication. The perform_fit function (fitbenchmarking/core/fitting_benchmarking.py: lines 535-589) collects timing data by calling timeit.Timer.repeat() with num_runs iterations (default 5, configured in fitbenchmarking/utils/options.py: line 148), then computes the runtime as sum(runtime_list) / num_runs at line 560.

The codebase shows awareness of timing variability through an outlier detection mechanism at lines 563-575. This calculates the ratio of maximum to minimum runtime and issues a warning when this ratio exceeds a tolerance of 4, suggesting potential caching effects or system interference. However, the warning doesn't change the aggregation method - the average is still returned regardless of detected outliers.

Several factors explain this design. First, the FittingResult class (fitbenchmarking/utils/fitbm_result.py: line 81) expects a single float for runtime, and changing to median or trimmed mean would require no API changes but would alter result reproducibility. Second, the documentation (docs/source/users/options/fitting_option.rst: line 59) explicitly states num_runs controls averaging, setting user expectations around this behavior. Third, the RuntimeTable class docstring (fitbenchmarking/results_processing/runtime_table.py: lines 12-14) describes results as calculated from an average using timeit, establishing this as intentional documented behavior.

Notably, Python's timeit documentation recommends using minimum time for benchmarks since the lowest measurement is most reproducible. The fitbenchmarking choice to average instead reflects different goals: fitting problems have inherently variable runtimes depending on convergence behavior, making average runtime more representative of typical usage than minimum time. The warning system offers a practical compromise - it alerts users to potentially unreliable measurements while maintaining simple, predictable aggregation behavior.

### Our answer

## Why the runtime aggregation uses simple averaging

The evidence shows the runtime value is produced by a plain arithmetic mean over `num_runs` repetitions, and it documents that choice explicitly. It does **not** contain any rationale comparing averaging against robust statistics (median, trimmed mean, etc.), so the "why" can only be answered at the level of what the code and docs state.

### Where the averaging happens

In `perform_fit` (`fitbenchmarking/core/fitting_benchmarking.py`), the timing is collected via `timeit` and then reduced with a plain mean:

```python
num_runs = options.num_runs
...
runtime_list = timeit.Timer(
    setup=controller.prepare,
    stmt=controller.execute
).repeat(num_runs, 1)

runtime = sum(runtime_list) / num_runs
```

So the aggregation is `sum(runtime_list) / num_runs` — an unweighted arithmetic mean over exactly `num_runs` samples, each sample being a single execution (`repeat(num_runs, 1)`).

### What the documentation says about the method

Two places document the method, and both describe it as an average rather than justifying it against alternatives:

- `fitbenchmarking/templates/table_descriptions.rst` (`runtime` block): "The timing results are calculated from an average using the `timeit` module in python. The number of runs can be set in options."
- `RuntimeTable` (`fitbenchmarking/results_processing/runtime_table.py`) class docstring: "The timing results are calculated from an average (over num_runs) using the `timeit` module in python. num_runs is set in options."

Neither states a reason for preferring the mean over a robust estimator.

### The one robustness mechanism that *is* present

The code does not silently trust the mean. `perform_fit` computes a spread diagnostic and warns when it is exceeded:

```python
min_time = np.min(runtime_list)
ratio = np.max(runtime_list) / min_time
tol = 4
if ratio > tol:
    warnings.warn(
        'The ratio of the max time to the min is {0},'
        ' which is larger than the tolerance of {1}.'
        ' The min time is {2}. This can indicate that'
        ' the fitting engine is caching results. If the'
        ' min time is small this may just indicate that'
        ' other non-FitBenchmarking CPU activities are'
        ' taking place that affects the timing'
        ' results'.format(ratio, tol, min_time))
```

This is the closest thing in the evidence to a stated position on measurement quality: rather than switching to a robust statistic, the design keeps the mean and flags high-variance runs (max/min ratio > 4) for the user to interpret, attributing likely causes to engine caching or unrelated CPU activity. The warning text itself notes the min time is the sensitive quantity, but the reported `runtime` remains the mean.

### What the evidence does not establish

- There is no comment, docstring, or design note in the ingested bodies that argues for the mean over a median or trimmed mean, or that discusses robustness trade-offs. Any claim that the mean was chosen *because* of a specific property (e.g. matching `timeit` semantics, comparability across minimizers) would be inference beyond the evidence.
- The downstream consumers do not add robustness either: `RuntimeTable.get_value` returns `result.norm_runtime` and `result.runtime` directly, and `prepare_profile_data` (`fitbenchmarking/results_processing/performance_profiler.py`) appends `result.norm_runtime` per result — i.e. the already-averaged value is what feeds the tables and performance profiles. The test fixture `PerformanceProfilerTests.generate_mock_results` likewise normalises raw runtime inputs by `np.min(...)`, consistent with relative-runtime handling, not with any re-aggregation.

### Bottom line

The system uses `sum(runtime_list) / num_runs` — a simple mean over `num_runs` `timeit` samples — and both the runtime table description and the `RuntimeTable` docstring describe it as "an average." The only robustness handling the evidence shows is a post-hoc max/min ratio warning (tolerance 4) in `perform_fit`; the evidence contains no stated justification for choosing the mean over robust statistical measures.

_5 piece(s) of evidence · 11.7s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q6

### Question

Where are the plot styling constants defined that control the visual appearance of data, initial guess, best fit, and regular fit lines in the plotting system?

### Reference answer

The plot styling constants are defined as class attributes in the Plot class within fitbenchmarking/results_processing/plots.py (lines 22-52). These dictionaries configure matplotlib styling for different plot elements: data_plot_options (lines 22-27) uses black color with 'x' markers and no line style for displaying data points; ini_guess_plot_options (lines 28-33) uses pink color '#ff6699' with solid lines for initial guess curves; best_fit_plot_options (lines 34-38) uses blue color '#6699ff' with dotted line style for the best fit result; and fit_plot_options (lines 39-43) uses green color '#99ff66' with solid lines for regular fit curves. Each dictionary specifies zorder for layering control, with data at zorder 0, initial guess at 1, regular fits at 2, and best fit at 3 to ensure proper visual stacking. Two additional variants exist for summary comparison plots: summary_best_plot_options (lines 44-47) and summary_plot_options (lines 48-52), where the latter includes an alpha value of 0.5 for transparency. Separately, performance profile plots use a different color scheme defined in fitbenchmarking/results_processing/performance_profiler.py within the create_plot function (line 187). This colors array contains nine matplotlib color codes ['C0' through 'C8'], combined with four line styles to produce 36 unique line/color combinations for distinguishing multiple solvers in performance profile step plots.

### Our answer

The plot styling constants are defined as class attributes on the `Plot` class in `fitbenchmarking/results_processing/plots.py` (class defined at line 17). The module-level comment above them reads `# These define the styles of the 4 types of plot`.

The four constants controlling the visual appearance of the data, initial guess, best fit, and regular fit lines are:

- **`data_plot_options`** (line 21) — `{"label": "Data", "zorder": 0, "color": "black", "marker": "x", "linestyle": '', "linewidth": 1}`
- **`ini_guess_plot_options`** (line 28) — `{"label": "Starting Guess", "zorder": 1, "color": "#ff6699", "marker": "", "linestyle": '-', "linewidth": 3}`
- **`best_fit_plot_options`** (line 34) — `{"zorder": 3, "color": '#6699ff', "marker": "", "linestyle": ':', "linewidth": 3}`
- **`fit_plot_options`** (line 39) — `{"zorder": 2, "color": "#99ff66", "marker": "", "linestyle": '-', "linewidth": 3}`

Two further constants on the same class style the summary plots:

- **`summary_best_plot_options`** (line 44) — `{"zorder": 2, "marker": "", "linestyle": '-', "linewidth": 2}`
- **`summary_plot_options`** (line 48) — `{"zorder": 1, "marker": "", "linestyle": '-', "linewidth": 1, "alpha": 0.5}`

Each is a dict of matplotlib keyword arguments (`label`, `zorder`, `color`, `marker`, `linestyle`, `linewidth`, and `alpha` for the summary case).

**Where they are consumed** (from the reached-but-unread lines, which are single lines of code and usable as such):

- `data_plot_options` is passed to `self.plot_data(use_errors, self.data_plot_options)` in `Plot.__init__`.
- `best_fit_plot_options` is used in `plot_best` via `plot_options_dict['color'] = self.best_fit_plot_options['color']`.
- `fit_plot_options` is copied in `plot_fit` via `plot_options_dict = self.fit_plot_options.copy()`.
- `summary_best_plot_options` / `summary_plot_options` are selected in `plot_summary`: `plot_options = cls.summary_best_plot_options if result.is_best_fit else cls.summary_plot_options`.

Note on scope: the evidence covers `fitbenchmarking/results_processing/plots.py` and shows these six constants as the styling definitions there. The evidence does not establish whether any other module defines additional plot styling constants.

_8 piece(s) of evidence · 2.7s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q7

### Question

How does the benchmarking framework implement cross-platform execution coordination and resource cleanup in its nested benchmark pipeline?

### Reference answer

The benchmarking framework coordinates cross-platform execution through a layered context manager architecture centered on output stream handling and controller abstraction. The OutputGrabber class (fitbenchmarking/utils/output_grabber.py: lines 20-60) provides platform-aware stdout/stderr redirection, checking platform.system() at line 31 to disable functionality on Windows. It wraps two StreamGrabber instances (lines 63-127) that perform the actual stream capture using os.pipe() at line 85 and os.dup2() at lines 92 and 112 for low-level file descriptor manipulation.

Execution flows through six nested loops documented in fitbenchmarking/core/fitting_benchmarking.py (lines 44-49): problems, starting values, cost functions, software, minimizers, jacobians, and hessians. The loop_over_benchmark_problems function (lines 79-149) creates a single grabbed_output instance at line 95 that gets passed down through all loop levels. Each inner function receives this shared context manager, using it via 'with grabbed_output:' blocks to capture third-party output during operations like parsing (line 105), controller creation (line 289), and fitting (line 551).

Software-specific behavior is abstracted through the Controller base class (fitbenchmarking/controllers/base_controller.py: lines 16-423). It defines abstract methods setup() (line 384), fit() (line 400), and cleanup() (line 410) that concrete controllers must implement. The ControllerFactory (fitbenchmarking/controllers/controller_factory.py: lines 15-56) dynamically imports the right controller module using import_module at line 39 and finds Controller subclasses via getmembers inspection at lines 51-55.

Resource cleanup in perform_fit (fitbenchmarking/core/(fitbenchmarking/core/fitting_benchmarking.py: lines 535-589: lines 535-629) uses multiple mechanisms. Timer resets occur at lines 578 and 611 via controller.timer.reset() to ensure clean state between operations. Platform-specific cleanup handles Matlab controllers specially - line 607 checks hasattr(controller, 'clear_matlab') and calls it at line 608 to release Matlab memory. The comprehensive try/except structure (lines 550-604) catches ValidationException and general exceptions, setting appropriate error flags (lines 592, 600) while ensuring cleanup code runs regardless of fitting success or failure.

### Our answer

# Cross-Platform Execution Coordination and Resource Cleanup in the Nested Benchmark Pipeline

## 1. Cross-platform execution coordination (CI layer)

Coordination across platforms is implemented in `.github/workflows/main.yml` under the `jobs` key. The workflow defines six test jobs plus one aggregator:

| Job | Runner | Container image |
|---|---|---|
| `default_system_linux` | `ubuntu-latest` | `fitbenchmarking/fitbenchmarking-deps:latest` |
| `full_system_linux` | `ubuntu-latest` | `fitbenchmarking/fitbenchmarking-extras:latest` |
| `default_unit_linux` | `ubuntu-latest` | `fitbenchmarking/fitbenchmarking-deps:latest` |
| `full_unit_linux` | `ubuntu-latest` | `fitbenchmarking/fitbenchmarking-extras:latest` |
| `linting_linux` | `ubuntu-latest` | (none) |
| `default_unit_windows` | `windows-latest` | (none) |

The Linux jobs run inside pre-built dependency containers, while `default_unit_windows` runs directly on `windows-latest` and invokes the same shell script through `bash ci/unit_tests_default.sh`. This is the mechanism by which the same test entry points are exercised on both platforms: the scripts under `ci/` are the shared interface, and the platform difference is absorbed by the runner/container choice rather than by divergent test code.

The nested pipeline is expressed through the `publish-test-results` job, which declares:

```yaml
needs: [default_system_linux, full_system_linux, default_unit_linux, full_unit_linux]
runs-on: 'ubuntu-latest'
if: always()
```

`needs` establishes the fan-in dependency: the aggregator waits for the four Linux test jobs. `if: always()` overrides the default "skip if any dependency failed" behaviour, so the aggregator runs even when upstream jobs fail. The aggregator downloads all artifacts into `artifacts/` and feeds `artifacts/**/*.xml` to `EnricoMi/publish-unit-test-result-action@v2` with `check_name: 'Unit & System Test Results'`.

## 2. Result collection across the nested pipeline

Each test job uploads its own XML report as an artifact, guarded by `if: always()` so results are captured even on failure:

- `default_system_linux` → `test-results/default_system_pytest.xml`
- `full_system_linux` → `test-results/full_system_pytest.xml`
- `default_unit_linux` → `test-results/default_unit_pytest.xml`
- `full_unit_linux` → `test-results/full_unit_pytest.xml`

The `full_unit_linux` job additionally submits coverage via `coveralls --service=github` using `secrets.GITHUB_TOKEN`. The aggregator's glob `artifacts/**/*.xml` is what stitches the per-job reports into a single published check.

## 3. Resource cleanup in the controller layer

Cleanup is an abstract contract on the base controller. `fitbenchmarking/controllers/base_controller.py` defines `Controller` with `@abstractmethod def cleanup(self)`, alongside `setup` and `fit`. `Controller.__init__` also stores `self.timer = cost_func.problem.timer`, tying each controller instance to the runtime timer used for `max_runtime` enforcement.

### 3.1 MATLAB-family controllers

`HoraceController(MatlabMixin, Controller)` in `fitbenchmarking/controllers/horace_controller.py` implements `cleanup` as:

```python
if int(self._fit_params['converged']) == 0:
    self.flag = 2
else:
    self.flag = 0
self.final_params = self._fit_params['p'][0]
try:
    self.eng.evalc('horace_off')
except matlab.engine.MatlabExecutionError:
    pass
```

Two cleanup responsibilities are combined here: (a) translating the solver's `converged` field into the framework's `flag` (2 = not converged, 0 = success), and (b) releasing the Horace session via `horace_off`. The `try/except matlab.engine.MatlabExecutionError: pass` is explicitly commented "Allow repeat calls to cleanup without falling over" — i.e. cleanup is made idempotent with respect to the MATLAB engine state.

`fitbenchmarking/controllers/matlab_controller.py` and `fitbenchmarking/controllers/matlab_opt_controller.py` implement `cleanup` with the same status-to-flag mapping but no engine teardown:

```python
if self._status == 1:
    self.flag = 0
elif self._status == 0:
    self.flag = 1
else:
    self.flag = 2
self.final_params = self.result[0]
```

Note the mapping differs from Horace's: here `_status == 1` maps to flag 0, `_status == 0` maps to flag 1, and anything else to flag 2.

The shared MATLAB engine teardown lives in `MatlabMixin.clear_matlab` (`fitbenchmarking/controllers/matlab_mixin.py`):

```python
self.eng.clear('variables', nargout=0)
self.eng.evalc('global cf')
self.eng.evalc('global timer')
```

Its docstring states the intent: "Clear the matlab instance, ready for the next setup." This is the resource-reuse mechanism for the nested pipeline — the MATLAB engine is cleared between runs rather than torn down and recreated, and the `global cf` / `global timer` re-declarations re-establish the globals the next `setup` expects.

## 4. Scope and gaps in the evidence

The evidence directly shows:

- The CI job graph, runner/container assignment, artifact paths, and the `needs`/`if: always()` fan-in in `.github/workflows/main.yml`.
- The `cleanup` implementations for `HoraceController`, `matlab_controller`, and `matlab_opt_controller`, and `MatlabMixin.clear_matlab`.
- The abstract `cleanup`/`setup`/`fit` contract and `self.timer` wiring in `Controller`.

The evidence does **not** show:

- The body of `MatlabMixin.__init__`, `_validate_problem_format`, or `setup_timer` (elided in the index), so how the shared engine is created/shared (`shareEngine('FITBENCHMARKING_MATLAB', ...)`) is only visible as a single line, not as a full mechanism.
- Any caller of `clear_matlab` — the ingested index shows the definition and the `HoraceController.cleanup → clear_matlab` name chain, but not the call site that invokes it during a run.
- The contents of `fitbenchmarking/utils/timer.py` beyond the fact that it defines `timer`.
- Any Windows-specific cleanup path; `default_unit_windows` runs `bash ci/unit_tests_default.sh`, whose contents are not in the evidence.

So the cross-platform coordination is evidenced at the CI level (runner/container selection and the shared `ci/*.sh` entry points), and resource cleanup is evidenced at the controller level (per-controller `cleanup` plus `MatlabMixin.clear_matlab`), but the wiring that connects a benchmark run's teardown to `clear_matlab`, and the Windows-side script contents, are outside what the evidence establishes.

_7 piece(s) of evidence · 13.9s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q8

### Question

Where is the automated badge versioning system implemented that ensures README badges point to release-specific URLs rather than master branch during PyPI releases?

### Reference answer

The automated badge versioning system is implemented in ci/prep_and_tag_release.sh. The script first creates a backup of README.md at line 34, then uses sed commands (lines 36-46) to modify shield.io badge URLs and ReadTheDocs links from master/latest references to the specific release tag. The sed replacements target the Build and Publish workflow badge, Tests workflow badge, ReadTheDocs documentation badge, and various documentation links. After modification, the script commits the changes (line 49), creates an annotated git tag (line 50), then immediately restores README.md from backup (line 52) and commits the restoration (lines 54-55). This ensures the tagged release commit shows version-specific badge URLs, while the repository continues pointing to master for ongoing development.

The README.md file contains the actual badges (lines 1-7): Build Status linking to release.yml, Tests Status linking to main.yml, Documentation Status for ReadTheDocs, Coverage Status for Coveralls, plus Windows/Ubuntu support and Chat badges. The script enforces that releases can only be created from release branches matching the pattern release-X.Y.x (lines 28-32).

The .github/workflows/release.yml workflow (29 lines) handles PyPI publishing, triggered when releases are published. It builds the package and publishes to PyPI using the pypa/gh-action-pypi-publish action. The .github/workflows/main.yml workflow defines the Tests workflow that runs on pushes, pull requests, releases, and schedules, providing the test status that the badge displays.

### Our answer

# Automated badge versioning for PyPI releases

The badge-versioning logic is implemented in the shell script **`ci/prep_and_tag_release.sh`**. It is the component that rewrites the README badge/link URLs to release-specific targets, commits that change, tags it, and then reverts the README so the repository continues to point at `master`.

## Where the rewriting happens

The script is invoked as `ci/prep_and_tag_release <tag>` from the repository root. Its header comment states its purpose directly:

> "This script will update the README.md links to point to the versioned links, commit the change, tag the new commit, and revert the change to keep the repo pointing to master."

The actual URL rewriting is a single `sed -i` invocation over `README.md` (`ci/prep_and_tag_release.sh`), with one substitution expression per badge/link:

```bash
sed -i -e "s|\(fitbenchmarking/Build%20and%20Publish\)[^\?]*|\1/${tag}|" \
    -e "s|\(actions/workflows/release.yml\).*)|\1?query=branch%3A${tag})|" \
    -e "s|\(fitbenchmarking/Tests\)[^\?]*|\1/${tag}|" \
    -e "s|\(actions/workflows/main.yml\).*)|\1?query=branch%3A${tag})|" \
    -e "s|\(/readthedocs/fitbenchmarking\)[^\?]*|\1/${tag}|" \
    -e "s|\(readthedocs.io/en\).*)|\1/${tag})|" \
    -e "s|\(readthedocs.io/en\).*\(/users/install_instructions/index.html\)|\1/${tag}\2|" \
    -e "s|\(readthedocs.io/en\).*\(/users/index.html\)|\1/${tag}\2|" \
    -e "s|\(readthedocs.io/en\).*\(/contributors/guidelines.html\)|\1/${tag}\2|" \
    -e "s|\(readthedocs.io/en\).*\(/users/tests.html\)|\1/${tag}\2|" \
    README.md
```

Two distinct substitution patterns are used:

- **GitHub Actions workflow badges** (`release.yml`, `main.yml`): the trailing `)` is replaced with `?query=branch%3A${tag})`, i.e. the badge URL is pinned to the release tag via a `branch` query parameter.
- **Read the Docs and other path-style links** (`Build%20and%20Publish`, `Tests`, `/readthedocs/fitbenchmarking`, `readthedocs.io/en`): the segment after the matched prefix is replaced with `/${tag}`, producing a versioned path.

## Commit / tag / revert sequence

After the `sed` edit, the script performs:

```bash
git add README.md
git commit -m "Prepare release: ${tag}"
git tag -a "${tag}" -m "Tag generated by prep_and_release.sh"

mv README.md.bak README.md

git add README.md
git commit -m "Reset README.md to follow master"
```

The original README is preserved beforehand via `cp README.md README.md.bak`. So the tagged commit carries the release-specific badge URLs, while the subsequent commit restores the README to the `master`-pointing form.

## Guards on tag and branch

The script validates its input before doing anything:

- A tag argument is required; otherwise it prints `Please specify the release tag. E.g: v0.1.0-rc1` and exits 1.
- The tag must match `^v[0-9]+\.[0-9]+\.[0-9]+(-[a-zA-Z]+[0-9]+)*$`; otherwise it prints `"$tag is not a valid tag. Expected tag matching regex: $tag_regex"` and exits 1.
- The current branch must match `^release-[0-9]+\.[0-9]+\.x$`; otherwise it prints `"Releases should only be made from release branches. You are on: $branch"` and exits 1.

## How it is triggered

The release workflow `.github/workflows/release.yml` is configured with:

```yaml
on:
  release:
    types: [published]
```

so it runs when a GitHub release is published. The same `on.release` text also appears at `.github/workflows/main.yml:on.release:12`. The main workflow additionally triggers on pushes to `master` and `release-**` branches (`.github/workflows/main.yml`, `on.push`).

## Documented procedure

`docs/source/contributors/workflow.rst` describes the manual process: check out a `release-x-x` branch (not a development branch or master), then from the repo root run `ci/prep_and_tag_release.sh` with the new version number. It notes the version number is rejected if not of the expected form (`v` + major/minor/patch + optional numbered label such as `-beta` or `-rc`), and that the script "will create a new commit with the docs and testing links updated, tag it, and revert the change in a second commit so that the links point back to the latest versions."

## Scope note

The evidence shows the rewriting is performed by `ci/prep_and_tag_release.sh` and that `.github/workflows/release.yml` fires on `release: [published]`. The evidence does not show a step inside `release.yml` that invokes `prep_and_tag_release.sh`; the script is documented as a manual step run from the repo root. The README badge lines themselves were reached but not read in full, so the exact pre-rewrite badge text is not quoted here beyond the partial line shown.

_5 piece(s) of evidence · 12.0s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q9

### Question

Where are the external software build scripts implemented for different fitting software dependencies in the fitbenchmarking framework?

### Reference answer

The external software build scripts are located in the build/ directory as individual shell scripts, each implementing a distinct installation pattern for different fitting software dependencies.

The mantid.sh script (build/mantid.sh: lines 13-21) uses an apt repository approach. It adds a signing key (line 14), configures the Mantid apt repository and PPA (lines 17-18), then installs the mantid package via apt-get (line 21). Post-installation, it sets up the PYTHONPATH environment variable (line 23) and runs a simpleapi initialization step to prevent segfaults (line 27).

The cutest.sh script (build/cutest.sh: lines 8-54) implements a complex compilation-from-source pattern. It clones three git repositories (ARCHDefs, SIFDecode, CUTEst) at lines 8-10, sets up multiple environment variables including ARCHDEFS, SIFDECODE, CUTEST, MYARCH, and PYCUTEST_CACHE (lines 14-21), then runs interactive installation scripts with predefined input responses for both SIFDecode (lines 24-34) and CUTEst (lines 38-52). Finally, it installs the pycutest Python interface via pip (line 54).

The gsl.sh script (build/gsl.sh: lines 3-5) follows the simplest pattern, directly installing GSL system packages via apt-get (line 3) followed by pip installation of the pygsl Python bindings (line 5).

The ralfit.sh script (build/ralfit.sh: lines 8-16) uses a cmake-based build approach. It clones the RALFit repository (line 8), creates a build directory, runs cmake and make (lines 13-14), then performs Python setup installation (lines 15-16). It also sets up the LD_LIBRARY_PATH for the built libraries (line 20).

These scripts install external dependencies that are then utilized by corresponding controllers (fitbenchmarking/controllers/ralfit_controller.py importing ral_nlls, fitbenchmarking/controllers/gsl_controller.py importing pygsl) and parsers (fitbenchmarking/parsing/cutest_parser.py importing pycutest). The setup.py file (lines 32-42) lists some of these as optional dependencies in extras_require, indicating they extend available fitting software options rather than being mandatory for basic functionality.

### Our answer

## Answer

The external build scripts live in the top-level **`build/`** directory of the repository, one shell script per third-party dependency. The user documentation points there explicitly: `docs/source/users/install_instructions/externals.rst` states that "you can find install scripts for Ubuntu 18.04 in the directory `/build/<software>/`", and `docs/source/contributors/structure.rst` describes the `build` directory as containing "scripts to allow for installing packages such as Mantid through setuptools."

### Scripts present in `build/`

| Dependency | Script | What it does |
|---|---|---|
| RALFit | `build/ralfit.sh` | Installs `cmake gfortran lcov libblas-dev liblapack-dev`, clones `https://github.com/ralna/RALFit`, builds via `cmake ..` / `make` / `python setup.py build_ext` / `python setup.py install`, then exports `LD_LIBRARY_PATH=${SCRIPTPATH}/RALFit/libRALFit/build/src:$LD_LIBRARY_PATH`. |
| GSL / pyGSL | `build/gsl.sh` | `sudo apt-get install gsl-bin libgsl-dev libgsl-dbg -y` followed by `python -m pip install pygsl`. |
| CUTEst / PyCUTEst | `build/cutest.sh` | Clones `ARCHDefs`, `SIFDecode` and `CUTEst` from `github.com/ralna`, sets `ARCHDEFS`, `SIFDECODE`, `MASTSIF`, `CUTEST`, `MYARCH="pc64.lnx.gfo"`, `PYCUTEST_CACHE` and `PYTHONPATH`, drives `./install_sifdecode` and `./install_cutest` with piped answers, then `python -m pip install pycutest`. |
| Mantid | `build/mantid.sh` | Adds the ISIS APT key and `ppa:mantid/mantid` repositories, `apt-get install mantid`, exports `PYTHONPATH=$PYTHONPATH:/opt/Mantid/lib:/opt/Mantid/bin`, and runs `/opt/Mantid/bin/mantidpython -m mantid.simpleapi`. |

### Where the scripts are referenced

- `docs/source/users/install_instructions/externals.rst` is the user-facing index of external dependencies (Ceres Solver, CUTEst, GSL, Horace, Mantid, MATLAB, RALFit) and is the page that directs users to `build/`. It specifically calls out `build/gsl` as "our example build script".
- `docs/source/users/install_instructions/index.rst` links to `externals` from the installation toctree.
- `docs/source/extending/controllers.rst` (step 7) states that for non-pip-installable software you should "document the installation procedure in `:ref:`external-instructions`` and update the `FullInstall` Docker Container".

### The containerised equivalent

The same builds are reproduced in `Docker/FullInstall/Dockerfile`, which is the image pushed as `fitbenchmarking/fitbenchmarking-extras` (per `docs/source/contributors/structure.rst`). It contains sections for pyGSL, RALFit, CUTEst, Mantid, and Ceres, and sets the environment variables the controllers require — notably `ENV PYCERES_LOCATION=/ceres/ceres-bin/lib`, which is consumed by `fitbenchmarking/controllers/ceres_controller.py` (`pyceres_location = os.environ["PYCERES_LOCATION"]`, then `sys.path.insert(0, pyceres_location)`), and `ENV PYTHONPATH="${PYCUTEST_CACHE}:${PYTHONPATH}"` for CUTEst.

### Scope caveat

The evidence shows scripts for RALFit, GSL, CUTEst and Mantid in `build/`, plus Ceres and the others inside `Docker/FullInstall/Dockerfile`. The `externals.rst` text refers to the directory pattern `/build/<software>/` and lists Ceres, Horace and MATLAB as external dependencies, but no `build/` script for those three appears in the evidence gathered here — so whether such scripts exist cannot be confirmed from this material.

_10 piece(s) of evidence · 11.5s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q10

### Question

Where are the core directory creation and path resolution utilities implemented in fitbenchmarking's results management system?

### Reference answer

The directory creation and path resolution utilities for fitbenchmarking's results system are spread across five modules with distinct responsibilities.

The create_dirs.py module (fitbenchmarking/utils/create_dirs.py: lines 9-103) provides the specialized directory creation functions. It defines results() (lines 9-26) which creates the top-level results folder using os.makedirs, group_results() (lines 29-52) which creates and clears group-specific subdirectories, support_pages() (lines 55-69) for support page directories, figures() (lines 72-86) for figure storage, and css() (lines 89-103) for local CSS directories. Each function uses os.path.join for safe path construction and returns the created directory path.

The Options class in options.py (fitbenchmarking/utils/options.py) manages the results directory configuration. The results_dir property (lines 384-389) returns the stored path, while the setter (lines 391-396) converts any relative path to absolute using os.path.abspath(directory). This ensures consistent path handling regardless of the working directory when the benchmarking runs.

The write_files.py module (fitbenchmarking/utils/write_files.py: lines 8-11, 26-36) handles filepath length validation. It defines a 260-character limit (CHARACTER_LIMIT) for Windows compatibility and provides a write_file decorator that catches FileNotFoundError exceptions related to path length, raising FilepathTooLongError with a helpful message.

The CLI main.py (fitbenchmarking/cli/main.py) handles command-line path operations. Lines 83-86 set default problem sets using glob.glob and os.path.join to locate benchmark problems. Line 319 captures the current working directory with os.path.abspath(os.path.curdir), and line 344 constructs full data directory paths by joining the current path with subdirectory names.

The results_output.py module (fitbenchmarking/core/results_output.py: lines 84-100) contains create_directories(), which orchestrates the directory creation process. It calls the create_dirs functions in sequence: first results() for the main directory, then group_results() for group-specific folders, support_pages() for support files, and figures() for plot storage. This establishes the complete directory hierarchy needed for storing benchmarking results.

### Our answer

# Core directory creation and path resolution utilities in fitbenchmarking's results management

## Primary location: `fitbenchmarking/utils/create_dirs.py`

The core directory creation and path resolution utilities are implemented in **`fitbenchmarking/utils/create_dirs.py`**, whose module docstring describes it as *"Utility functions for creating/deleting directories."* The module imports `os` and `shutil` and defines the following functions (per the module body's symbol listing):

| Function | Line | Role |
|---|---|---|
| `results` | 9 | Creates the top-level results folder |
| `group_results` | 29 | Creates a per-group results directory |
| `support_pages` | 55 | Creates the `support_pages` subdirectory |
| `figures` | 72 | Creates the figures directory (body not in evidence) |
| `css` | 89 | Creates a local `css` directory |
| `del_contents_of_dir` | 106 | Deletes directory contents (body not in evidence) |

### `results(results_dir)` — top-level results directory
Validates the argument type, then creates the directory if absent, and returns the path:

```python
if not isinstance(results_dir, str):
    raise TypeError("results_dir must be a string!")

if not os.path.exists(results_dir):
    os.makedirs(results_dir)

return results_dir
```

### `group_results(results_dir, group_name)` — per-group directory
Resolves the group path with `os.path.join(results_dir, group_name)`, raising `TypeError` if `group_name` is not a string. It then **deletes any existing directory** with `shutil.rmtree(group_dir)` before recreating it with `os.makedirs(group_dir)`, and returns the path. The docstring gives the example `fitbenchmarking/results/Neutron/`.

### `support_pages(group_results_dir)` — support pages subdirectory
Joins `"support_pages"` onto the group results directory, creates it if it does not exist, and returns the path.

### `css(...)` — local CSS directory
Joins `"css"` onto the results directory, creates it if absent, and returns the path. (The evidence shows only an excerpt of this body; the docstring's `:param:` names `support_pages_dir` while the code joins onto `results_dir`.)

## Orchestration: `fitbenchmarking/core/results_output.py`

The `create_directories(options, group_name)` function (line 84) is the entry point that chains the `create_dirs` utilities together and returns the three paths:

```python
results_dir = create_dirs.results(options.results_dir)
group_dir = create_dirs.group_results(results_dir, group_name)
support_dir = create_dirs.support_pages(group_dir)
figures_dir = create_dirs.figures(support_dir)
return group_dir, support_dir, figures_dir
```

It is called from `save_results(options, results, group_name, failed_problems, unselected_minimizers)` (line 23), which unpacks the tuple as `group_dir, supp_dir, fig_dir = create_directories(options, group_name)` and uses those paths for profiling, plots, fitting reports, problem summary pages, tables, and the problem-level index. `results_output.py` imports the utilities via `from fitbenchmarking.utils import create_dirs`.

## Path resolution for the results directory: `fitbenchmarking/utils/options.py`

The base path passed into `create_dirs.results` comes from the `Options` class. Its `results_dir` setter resolves the user-supplied directory to an absolute path:

```python
@results_dir.setter
def results_dir(self, directory: str) -> None:
    """
    Sets the directory to store the results.
    """
    self._results_dir = os.path.abspath(directory)
```

`Options.__init__` initialises `self._results_dir: str = ""` and reads the value from the `OUTPUT` section via `self.read_value(output.getstr, 'results_dir', additional_options)`. The default is `'results_dir': 'fitbenchmarking_results'` in `DEFAULT_OUTPUT`.

## Test usage

`fitbenchmarking/core/tests/test_results_output.py` `setUp` constructs an `Options` with `additional_options={'results_dir': self.results_dir}` and creates the directory with `os.mkdir(self.results_dir)`, confirming the `results_dir` option is the input to the directory-creation chain.

## Summary of the call chain

```
Options.results_dir (setter → os.path.abspath)
        │
        ▼
results_output.create_directories(options, group_name)
        │
        ├─ create_dirs.results(options.results_dir)          → top-level results dir
        ├─ create_dirs.group_results(results_dir, group_name) → per-group dir (rmtree + makedirs)
        ├─ create_dirs.support_pages(group_dir)               → <group>/support_pages
        └─ create_dirs.figures(support_dir)                   → figures dir
```

**Scope note:** the evidence covers `results`, `group_results`, `support_pages`, and `css` in full, and `create_directories`/`save_results` in full. The bodies of `figures` and `del_contents_of_dir` in `create_dirs.py` are not present in the evidence, so their exact implementations cannot be stated here.

_11 piece(s) of evidence · 5.9s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_
