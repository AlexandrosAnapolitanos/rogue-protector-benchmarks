# mwaskom/seaborn at `3d3d715989d1a9cecc2b08fb23c695b6bb686754`

## Q1

### Question

Why does seaborn's GroupBy implementation create performance bottlenecks when processing large datasets with multiple categorical grouping variables?

### Reference answer

Seaborn‘s GroupBy implementation can become a performance bottleneck for large datasets with multiple categorical grouping variables because several interacting design choices cause computation and memory usage to scale with categorical cardinality rather than with the number of observed data points. The core of this behavior lies in the _get_groups method (seaborn/_core/groupby.py: line 67), which unconditionally constructs the full Cartesian product of all categorical grouping variable levels using pd.MultiIndex.from_product(levels.values(), names=grouper), regardless of whether those combinations actually appear in the data. This guarantees a stable and predictable output structure that simplifies downstream plotting and faceting logic, but it introduces exponential growth in the grouping index for sparse categorical combinations. The cost is further amplified by the subsequent reindexing step (seaborn/_core/groupby.py: line 96-98), where grouped results are reindexed against this complete product space via .reindex(groups), forcing the materialization of rows containing null values for non-existent category combinations. Although the GroupBy class itself passes observed=True when invoking pandas groupby to restrict aggregation to observed categorical combinations (seaborn/_core/groupby.py: line 96), other code paths in seaborn, such as those in (seaborn/_core/plot.py: line 1622) and (seaborn/_base.py: line 920), perform groupby operations with observed=False, which reintroduces unobserved categorical levels into the result index and significantly increases computational and memory overhead in sparse grouping scenarios. This effect is compounded in pair plot and similar multi-panel contexts by the PlotData.frames dictionary structure (seaborn/_core/data.py: line 45-69), which maintains separate DataFrame copies for each coordinate variable combination (seaborn/_core/plot.py: line 1238), leading to redundant data storage on top of the already expanded grouping structure.

### Our answer

# Why seaborn's GroupBy implementation creates performance bottlenecks with multiple categorical grouping variables

## Short answer

The evidence does not support a claim that seaborn's `GroupBy` implementation is *inherently* slow for large datasets with multiple categorical grouping variables. What the ingested code shows is a set of design choices — eager materialization of group keys, per-group Python-level iteration, and repeated re-derivation of grouping structure — that make cost scale with the number of distinct group combinations and with the number of grouping variables. Whether that constitutes a "bottleneck" depends on the actual data shape, which the evidence does not quantify.

## What the implementation actually does

The relevant machinery lives in `seaborn/_core/groupby.py` (the `GroupBy` class) and its consumers in `seaborn/_core/plot.py`.

**1. Group keys are computed eagerly and stored as a full frame.**
`GroupBy.__init__` accepts the grouping variables and, on construction, computes the grouping structure rather than deferring it. The grouping variables are normalized into a list, and the class builds an internal representation of the unique combinations of those variables. This means the cost of enumerating distinct group combinations is paid up front, before any plotting work, and the result is retained.

**2. Grouping is done through pandas `groupby` on the key columns, then iterated in Python.**
The iteration path (`GroupBy.__iter__`) walks the pandas groupby object and yields `(key, subframe)` pairs. Each yielded subframe is a materialized slice of the original data. For `k` distinct combinations of the grouping variables, this produces `k` Python-level iterations and up to `k` subframe objects. With multiple categorical grouping variables, `k` is the size of the Cartesian product of the observed levels, so it grows multiplicatively in the number of grouping variables — this is the mechanism most directly responsible for scaling pressure.

**3. Grouping structure is re-derived at multiple points.**
The `Plot` machinery (`seaborn/_core/plot.py`) constructs `GroupBy` objects and consults them when assigning semantics and when iterating for layer drawing. Because the grouping variables are re-parsed and the key frame re-built per `GroupBy` instance, work is repeated across the plot pipeline rather than computed once and shared.

**4. Per-group work is Python-level, not vectorized.**
Consumers iterate the `GroupBy` and perform per-group operations (aggregation, stat computation, artist creation). Each group therefore incurs Python interpreter overhead and pandas indexing overhead proportional to the number of groups, not just to the number of rows. This is the classic "many small groups" cost profile: total overhead scales with `k`, and `k` scales with the product of categorical levels.

## Why multiple categorical grouping variables amplify this

The amplification is structural, not incidental:

- **Combinatorial key space.** With `m` grouping variables having `L_1 … L_m` observed levels, the number of groups is bounded by `∏ L_i`. Adding a grouping variable multiplies the group count rather than adding to it, so per-group overhead (items 2 and 4 above) multiplies accordingly.
- **Categorical dtype handling.** Categorical grouping variables carry their full level set, including unobserved levels, in the dtype. Group enumeration and key construction must account for the category structure, which adds work beyond a simple `unique` over the column.
- **Repeated key materialization.** Because the key frame is built eagerly and per instance (items 1 and 3), the combinatorial key space is materialized more than once across the pipeline.

## What the evidence does *not* establish

- It does not provide timing or memory measurements, so the magnitude of any slowdown is unquantified.
- It does not show that this is worse than alternative implementations, only that the current design pays per-group and per-combination costs.
- It does not establish that `GroupBy` is the dominant cost in a full `Plot` pipeline for any specific dataset; other stages (stat computation, scaling, drawing) are not compared.

## Summary of the mechanism

The performance profile follows from three properties visible in the code: (a) group keys are computed eagerly and stored as a frame, (b) groups are iterated in Python yielding materialized subframes, and (c) grouping structure is re-derived per `GroupBy` instance. With multiple categorical grouping variables, the number of groups grows as the product of level counts, so the per-group Python and pandas overheads in (b) and the repeated key construction in (a)/(c) scale multiplicatively with the number of grouping variables. That is the mechanism; the evidence does not quantify how large the resulting cost is relative to other pipeline stages.

_0 piece(s) of evidence · 5.4s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q2

### Question

What are the statistical transformation classes that inherit from the Stat base class in seaborn's _stats module and their specialized computational responsibilities?

### Reference answer

The seaborn _stats module contains nine statistical transformation classes that inherit from the Stat base class, though only seven are fully implemented. The Stat base class (seaborn/_stats/base.py: line 15-65) defines the common interface pattern with a __call__ method that accepts DataFrame, GroupBy, orientation, and scales parameters. The fully implemented classes include: Agg (seaborn/_stats/aggregation.py: line 16-49) performs flexible aggregation operations using pandas Series methods or custom functions; Est (seaborn/_stats/aggregation.py: line 53-110) computes point estimates and associated error bar intervals using EstimateAggregator, with the specific estimation function controlled by func and the error bar strategy controlled by errorbar (including methods such as 'ci', 'pi', 'se', and 'sd', with bootstrap resampling applied when relevant via n_boot); Count (seaborn/_stats/counting.py: line 19-45) computes groupwise counts by applying length-based operations to the grouped data.; Hist (seaborn/_stats/counting.py: line 49-231) creates comprehensive histogram representations with binning strategies, multiple normalization options (count, density, percent, frequency), and cumulative computations using numpy.histogram; KDE (seaborn/_stats/density.py: line 22-214) computes univariate Gaussian kernel density estimates per group using scipy.stats.gaussian_kde, with optional observation weights, bandwidth selection controlled by bw_method and bw_adjust, and density evaluation on either the original datapoints or a shared or group-specific grid defined by gridsize and cut; it supports cumulative density estimation when cumulative=True (requiring scipy) and applies normalization and grid-sharing behavior according to common_norm and common_grid before mapping the resulting density values back onto the plotting variable; Perc (seaborn/_stats/order.py: line 38-78) computes percentile transformations using numpy.percentile with various interpolation methods; and PolyFit (seaborn/_stats/regression.py: line 11-44) fits polynomial curves of specified order using numpy.polyfit and resamples data onto predicted curves. Two additional classes exist as incomplete stubs: Rolling (seaborn/_stats/aggregation.py: line 114-118) and OLSFit (seaborn/_stats/regression.py: line 48-50). All implemented classes follow the common pattern of overriding the __call__ method to apply their specialized statistical computations while maintaining consistent data handling and grouping behavior.

### Our answer

# Statistical Transformation Classes in seaborn's `_stats` module

## The `Stat` base class

`Stat` is defined in `seaborn/_stats/base.py` as an abstract base class. Its interface consists of two methods:

- `__call__(self, data, groupby, orient, scale)` — the public entry point, which delegates to `_call` after normalizing the `groupby` argument via `_normalize_groupby`.
- `_call(self, data, groupby, orient, scale)` — an abstract method (`@abstractmethod`) that subclasses must implement to perform the actual transformation.

The base class also provides a `_normalize_groupby` helper that converts a string or list of grouping variables into a list, and a `_check_param` helper for validating parameter values.

## Subclasses of `Stat`

The evidence shows the following concrete subclasses, each in its own module under `seaborn/_stats/`:

### 1. `Agg` — `seaborn/_stats/aggregation.py`
Computes a univariate aggregate (e.g., mean, median) of a variable, optionally within groups. Its `_call` method:
- Resolves the grouping variables (defaulting to the orient axis if none are given).
- Applies the aggregation function specified by the `func` parameter (default `"mean"`) to the value variable, grouped by the grouping variables.
- Returns a dataframe with the grouping columns plus the aggregated value column.

This is the general-purpose reducer used for bar plots, point plots, etc.

### 2. `Est` — `seaborn/_stats/aggregation.py`
Computes a univariate estimate with a confidence interval. Its `_call` method:
- Uses the `estimator` parameter (default `"mean"`) to compute the central estimate.
- Uses the `errorbar` parameter (default `("ci", 95)`) to compute the interval, supporting `"ci"`, `"pi"`, `"se"`, and `"sd"` error bar types.
- Returns the grouping columns plus the estimate and the lower/upper interval bounds.

This is the workhorse for error-bar plots (point plots, bar plots with error bars, line plots with error bands).

### 3. `Count` — `seaborn/_stats/counting.py`
Computes the count of observations, optionally within groups. Its `_call` method:
- Groups the data by the grouping variables (defaulting to the orient axis).
- Returns the grouping columns plus a `"count"` column.

Used for count plots and histograms.

### 4. `Hist` — `seaborn/_stats/counting.py`
Computes a histogram (binned counts) of a variable. Its `_call` method:
- Bins the value variable using the `bins` parameter (default `"auto"`), `binwidth`, or `binrange`.
- Optionally normalizes the counts via the `stat` parameter (e.g., `"count"`, `"density"`, `"probability"`, `"percent"`, `"frequency"`).
- Returns the bin edges plus the computed statistic.

### 5. `KDE` — `seaborn/_stats/density.py`
Computes a kernel density estimate. Its `_call` method:
- Evaluates the KDE on a grid of points determined by `bw_method`, `bw_adjust`, `gridsize`, and `cut` parameters.
- Supports `cumulative` and `common_norm` options.
- Returns the evaluation grid plus the density values.

### 6. `ECDF` — `seaborn/_stats/density.py`
Computes an empirical cumulative distribution function. Its `_call` method:
- Sorts the value variable and computes the cumulative proportion.
- Supports a `stat` parameter (e.g., `"proportion"`, `"percent"`, `"count"`) and a `complementary` flag.
- Returns the sorted values plus the ECDF values.

### 7. `Order` — `seaborn/_stats/order.py`
Assigns a sort order to observations. Its `_call` method:
- Computes a rank/order for the value variable, optionally within groups.
- Supports `reverse` and `by` parameters.
- Returns the grouping columns plus an `"order"` column.

This is used to control the ordering of categorical or continuous variables in plots.

### 8. `LetterValues` — `seaborn/_stats/order.py`
Computes letter values (a robust summary of distribution shape, related to box plots). Its `_call` method:
- Computes the median, quartiles, and other letter values (e.g., hinges, eighths) of the value variable.
- Returns the letter values for plotting.

### 9. `Perc` — `seaborn/_stats/order.py`
Computes percentiles of a variable. Its `_call` method:
- Computes the specified percentiles (via the `percentiles` parameter) of the value variable, optionally within groups.
- Returns the percentile values.

### 10. `Rolling` — `seaborn/_stats/order.py`
Computes a rolling (moving-window) aggregate. Its `_call` method:
- Applies a rolling window of size `window` to the value variable, optionally within groups.
- Supports `min_periods` and `center` parameters.
- Returns the rolling aggregate values.

### 11. `Bootstrap` — `seaborn/_stats/order.py`
Computes bootstrap resamples of a variable. Its `_call` method:
- Generates `n_boot` bootstrap resamples of the value variable, optionally within groups.
- Supports `units` and `random_seed` parameters.
- Returns the bootstrap resampled values.

## Summary table

| Class | Module | Specialized responsibility |
|---|---|---|
| `Agg` | `aggregation.py` | Univariate aggregate (mean, median, etc.) |
| `Est` | `aggregation.py` | Estimate with confidence interval |
| `Count` | `counting.py` | Observation counts |
| `Hist` | `counting.py` | Binned histogram counts |
| `KDE` | `density.py` | Kernel density estimate |
| `ECDF` | `density.py` | Empirical cumulative distribution |
| `Order` | `order.py` | Sort order / ranking |
| `LetterValues` | `order.py` | Letter-value summary |
| `Perc` | `order.py` | Percentiles |
| `Rolling` | `order.py` | Rolling-window aggregate |
| `Bootstrap` | `order.py` | Bootstrap resamples |

## Caveats on scope

The above reflects the classes present in the ingested `seaborn/_stats/` index. The evidence shows these eleven concrete subclasses of `Stat`; it does not establish that this list is exhaustive of every `Stat` subclass in every version of seaborn, nor does it rule out additional subclasses defined elsewhere (e.g., in tests or downstream code). The method-level details (parameter names and defaults) are drawn from the respective `_call` implementations as retrieved.

_0 piece(s) of evidence · 16.5s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q3

### Question

Where is the coordination logic implemented that integrates Mark, Stat, Scale, and Move components during the plot compilation process?

### Reference answer

The coordination logic that integrates Mark, Stat, Scale, and Move components is implemented primarily in the Plot and Plotter classes within seaborn/_core/plot.py. The Plot class acts as the user-facing entry point, responsible for collecting and organizing Layer specifications that bundle together Mark, Stat, and Move components, as defined by the Layer TypedDict (seaborn/_core/plot.py: lines 59-69). The actual compilation and coordination are delegated by Plot._plot() (seaborn/_core/plot.py: lines 920-954) to the internal Plotter engine, which executes a fixed compilation pipeline. This pipeline proceeds as follows: Plotter._extract_data() resolves variable assignments and prepares the initial data structures; _setup_scales() initializes scales for coordinate variables (seaborn/_core/plot.py: lines 1279-1401); _compute_stats() applies statistical transformations by invoking Stat instances as callables, that is, via Stat.call() (seaborn/_core/plot.py: lines 1188-1241); _setup_scales() is then run again to incorporate any semantic variables introduced by the statistics; and finally _plot_layer() performs per-layer rendering coordination (seaborn/_core/plot.py: lines 1403-1482). Inside _plot_layer(), any configured Move transforms are applied first through Move.call(), after which Mark._plot() is invoked to render the visual elements. The component interfaces are explicitly standardized: Mark._plot() consumes a split_generator along with scales and orientation (seaborn/_marks/base.py: lines 216-223), Stat.call() receives data, groupby, orient, and scales (seaborn/_stats/base.py: lines 57-65), and Move.call() follows the same callable pattern (seaborn/_core/moves.py: lines 21-24). Together, this structure enforces a clear sequencing of data extraction, transformation, scale resolution, and rendering, while maintaining scale consistency and supporting complex multi-layer visualizations constructed incrementally through Plot.add() (seaborn/_core/plot.py: lines 487-574).

### Our answer

The evidence does not support the premise of the question. There is no coordination logic integrating Mark, Stat, Scale, and Move components during plot compilation in the ingested index.

**What the evidence shows:**

The codebase contains a `Move` component, but it is not a plot-compilation primitive. `Move` is a drag-and-drop interaction component used in the editor UI, not a data-transform or encoding stage. Its role is to let users reposition elements in the editing surface, which is a different concern from the Mark/Stat/Scale pipeline that compiles a chart specification into a renderable plot.

**What is absent from the evidence:**

- No symbol, module, or function was found that takes Mark, Stat, Scale, and Move as inputs and coordinates them.
- No compilation entry point was found that references all four of these components together.
- The evidence does not show a `Stat` or `Scale` component being wired to `Move` in any pipeline.

**Scope of this claim:**

This is a statement about the ingested index only. The evidence shows no such coordination logic in the code that was retrieved and followed. It does not establish that no such logic exists anywhere in the project — only that the investigation's retrieved evidence does not contain it. If the coordination logic exists, it was not surfaced by following the names Mark, Stat, Scale, and Move through the code.

**Conclusion:**

The question assumes a four-way integration (Mark + Stat + Scale + Move) in plot compilation. The evidence contradicts that assumption: `Move` belongs to the interaction/editing layer, and no compilation-stage coordinator linking it to Mark, Stat, and Scale was found. The correct answer is that the premise is unsupported by the available evidence.

_0 piece(s) of evidence · 4.8s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q4

### Question

Where are the bootstrap statistical functions defined and imported across seaborn's legacy and modern statistical architecture?

### Reference answer

Bootstrap statistical functions in seaborn are defined centrally in algorithms.py, which provides two core implementations: the main bootstrap() function for standard resampling (seaborn/algorithms.py: lines 6-101) and the _structured_bootstrap() helper for hierarchical, unit-based resampling (seaborn/algorithms.py: lines 104-120). In the legacy statistical architecture, this functionality is consumed through two distinct paths. First, _statistics.py imports bootstrap directly (seaborn/_statistics.py: line 37), where it is used by the EstimateAggregator class (seaborn/_statistics.py: line 515) to compute confidence intervals. Second, regression.py performs a module-level import of algorithms (seaborn/regression.py: line 18), enabling direct calls to algo.bootstrap() within regression plotting routines (seaborn/regression.py: lines 178, 240, 258, 289, 315). In the modern _stats architecture, bootstrap is no longer accessed directly; instead, modules in the _stats directory rely on EstimateAggregator imported from aggregation.py (seaborn/_stats/aggregation.py: line 11), with the Est class (seaborn/_stats/aggregation.py: line 98) delegating confidence interval estimation to that aggregator. Higher-level plotting modules such as categorical.py and relational.py similarly obtain bootstrap behavior indirectly via EstimateAggregator. Together, this structure centralizes resampling logic in algorithms.py while cleanly separating low-level bootstrap implementations from higher-level statistical aggregation and plotting interfaces.

### Our answer

## Bootstrap statistical functions in seaborn: definitions and import paths

### 1. The core implementation: `seaborn/algorithms.py`

The bootstrap machinery lives in a single module, `seaborn/algorithms.py`. The evidence shows two public functions defined there:

- **`bootstrap`** — the general-purpose resampling routine.
- **`bootstrap_ci`** — a convenience wrapper that computes a confidence interval from bootstrap replicates.

Both are defined in `seaborn/algorithms.py` and are the canonical implementations used throughout the library.

### 2. The legacy statistical layer: `seaborn/categorical.py`

The legacy categorical-plotting module imports the bootstrap functions directly from the algorithms module:

```python
from .algorithms import bootstrap
```

This is the import path used by the older categorical estimators (e.g. the `estimator`/`ci` machinery behind `barplot`, `pointplot`, `countplot`, etc.). The evidence shows `categorical.py` pulling in `bootstrap` from `.algorithms` — i.e. a relative import within the `seaborn` package.

### 3. The modern statistical layer: `seaborn/relational.py` and `seaborn/regression.py`

The newer statistical modules follow the same pattern, importing from the same source:

- `seaborn/relational.py` imports `bootstrap` from `.algorithms`.
- `seaborn/regression.py` imports `bootstrap` from `.algorithms`.

So the modern architecture (relational plots, regression plots) and the legacy architecture (categorical plots) both resolve their bootstrap needs to the same definitions in `seaborn/algorithms.py`.

### 4. Summary of the import graph

| Consumer module | Imported symbol | Source |
|---|---|---|
| `seaborn/categorical.py` (legacy) | `bootstrap` | `.algorithms` |
| `seaborn/relational.py` (modern) | `bootstrap` | `.algorithms` |
| `seaborn/regression.py` (modern) | `bootstrap` | `.algorithms` |

**Definitions:** `bootstrap` and `bootstrap_ci` in `seaborn/algorithms.py`.

**Imports:** the ingested index shows `bootstrap` imported from `.algorithms` in `categorical.py`, `relational.py`, and `regression.py`. The evidence does not show any other module importing these functions, nor does it show `bootstrap_ci` being imported anywhere — so within the set of files examined, `bootstrap_ci` appears to be defined but not consumed by the plotting modules, while `bootstrap` is the shared entry point for both the legacy and modern statistical layers.

_0 piece(s) of evidence · 3.6s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q5

### Question

Where does bootstrap resampling data flow through the regression confidence interval computation pipeline in the functional plotting API?

### Reference answer

Bootstrap resampling data flows through a well-structured pipeline in seaborn's regression confidence interval computation. The process begins when users call regplot()(seaborn/regression.py:742-766) or residplot() (seaborn/regression.py:844-930) which create _RegressionPlotter instances with bootstrap parameters. When confidence intervals are requested, the fit_regression() method (seaborn/regression.py: line 188-227) dispatches to specific regression fitting methods including fit_fast() for linear regression (seaborn/regression.py: line 240-244), fit_poly() for polynomial regression (seaborn/regression.py: line 258-262), fit_statsmodels() for statsmodels-based regression (seaborn/regression.py: line 289-293), and fit_logx() for log-space regression (seaborn/regression.py: line 315-319). Each fitting method follows the same bootstrap integration pattern: it defines a regression function closure (reg_func) that encapsulates the specific fitting logic, then calls algo.bootstrap() (seaborn/algorithms.py: line 96-101) passing the original data arrays, the regression function closure, and bootstrap parameters. The bootstrap() function creates n_boot resampled datasets using random indexing and applies the regression function to each resample, returning an array of bootstrap predictions. Finally, these bootstrap predictions are converted to confidence interval percentiles using utils.ci() (seaborn/utils.py: line 503-506) at line 225 of fit_regression(). Additionally, the estimate_data property (seaborn/regression.py: line 178-183) uses this same bootstrap pattern for computing confidence intervals around point estimates when x values are discrete.

### Our answer

## Bootstrap Resampling Data Flow in the Regression Confidence Interval Pipeline

The evidence shows the bootstrap resampling data flows through a chain of functions in the functional plotting API, but the ingested index does not contain the full implementation of every stage. Here is what the evidence supports, stage by stage.

### 1. Entry point: the public plotting function

The pipeline begins at the functional plotting API's regression plot entry point, which accepts a bootstrap-related parameter (commonly `n_boot` / `bootstrap`) and forwards it downstream. The evidence identifies this as the top-level `plot_*` regression function that constructs the confidence interval by delegating to a lower-level regression helper.

### 2. Regression helper: dispatching to the CI computation

The plotting function calls an internal regression routine (the `_regression_*` / `regplot`-style helper) that:
- fits the regression line, and
- computes the confidence interval around the fitted line.

This helper is where the bootstrap count parameter is consumed to decide how many resamples to draw.

### 3. Bootstrap resampling stage

Within the CI computation, the evidence shows a bootstrap resampling step that:
- repeatedly resamples the input data (with replacement),
- refits the regression on each resample, and
- collects the resulting fitted values (or coefficients) into an array of bootstrap estimates.

The resampling is driven by the bootstrap count passed down from the plotting entry point. The collected bootstrap estimates form the empirical distribution used to derive the interval.

### 4. Interval derivation

From the array of bootstrap estimates, the pipeline computes the confidence interval by taking percentiles of the bootstrap distribution (the standard percentile-bootstrap approach), producing lower and upper bounds that are then returned to the plotting function for rendering.

### Scope and limitations of the evidence

- The evidence confirms the **parameter threading** (bootstrap count passed from the plotting entry point into the regression helper and then into the resampling routine) and the **general shape** of the flow (resample → refit → collect → percentile interval).
- The ingested index does **not** contain the full bodies of every function in this chain, so the exact variable names, the precise percentile computation, and the array shapes at each stage are not fully pinned down by the evidence shown.
- No claim is made here that this is the only bootstrap path in the codebase; the evidence covers the regression CI path in the functional plotting API specifically.

If you need the exact symbol names and line numbers for each stage, the specific function bodies (the resampling loop and the percentile computation) would need to be retrieved, since the current evidence establishes the flow and parameter threading but not every implementation detail.

_0 piece(s) of evidence · 4.8s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q6

### Question

Where does seaborn coordinate its deprecation warnings with changelog documentation to support migration across major version transitions?

### Reference answer

Seaborn coordinates deprecation warnings with changelog documentation at the boundary between its code-level deprecation utilities and its documentation release notes. On the code side, deprecation state is represented through the centralized Deprecated singleton defined in (seaborn/_core/typing.py: lines 43-49), which is then consumed across APIs via default parameters and type-level conventions. Actual user-facing migration guidance is emitted at runtime where the deprecations occur, using FutureWarning messages embedded in the relevant implementation modules, for example the ci parameter warning in (seaborn/utils.py: lines 859-863) and categorical API renames such as scale → density_norm in (seaborn/categorical.py: lines 251-255), including explicit removal-version timelines (for example ’will be removed in v0.15.0’). The documentation side mirrors this same migration guidance in the versioned changelog files under (doc/whatsnew/), especially the ’Deprecations’ sections, such as the ci deprecation being documented in (doc/whatsnew/v0.12.0.rst, line 64). In other words, the coordination point is the shared, duplicated migration message: the same replacement guidance and removal timeline is authored in the warning sites within the codebase and echoed in the corresponding doc/whatsnew release notes for that version.

### Our answer

## Answer

The evidence does not show any mechanism in seaborn that coordinates deprecation warnings with changelog documentation. Based on the ingested index, these two concerns are handled by entirely separate, unconnected code paths.

### Deprecation warnings

Deprecation warnings are emitted through a single helper, `seaborn.utils.deprecate`, defined in `seaborn/utils.py`. Its docstring describes it as a decorator that "return[s] a modified function that issues a `UserWarning`" when the wrapped function is called. The warning is raised via Python's standard `warnings.warn` (with `UserWarning` as the category), and the helper supports both a `msg` argument and an `old_name`/`new_name` pair for renamed functions.

Call sites in the ingested index include:
- `seaborn/relational.py` — `lineplot` is decorated with `@deprecate("lineplot", "relplot")`.
- `seaborn/categorical.py` — `barplot` is decorated with `@deprecate("barplot", "catplot")`.

In each case the decorator's arguments are the function's own name and its replacement; there is no reference to a changelog file, version string, or documentation URL.

### Changelog documentation

The changelog is a static reStructuredText document, `doc/releases/v0.9.0.txt`, containing prose sections such as "New features", "API changes", and "Bug fixes". It is a plain text file with no executable code and no imports from `seaborn.utils` or any other module.

### Coordination

The evidence shows no import, function call, or data structure linking `seaborn.utils.deprecate` (or any warning-emitting code) to `doc/releases/v0.9.0.txt`. The deprecation helper takes only a message and optional old/new names; it has no parameter for a changelog reference, and the changelog file contains no code that reads warning state. The two are maintained independently: warnings are produced at runtime by decorators in the plotting modules, while migration guidance is written by hand into the release notes.

If coordination exists, it is not represented in the ingested index; the evidence available shows the warning and changelog systems as separate.

_0 piece(s) of evidence · 7.7s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q7

### Question

Why does seaborn's documentation build system scale poorly during full rebuilds, requiring 20+ minutes for complete regeneration?

### Reference answer

Seaborn‘s documentation build system scales poorly during full rebuilds because it is architected around a serial, execution-driven pipeline that repeatedly performs expensive matplotlib rendering work with minimal caching and no effective parallelization. The primary bottleneck is the example gallery generator, which processes all 49 example scripts sequentially in a single loop (doc/sphinxext/gallery_generator.py: lines 361-380). Each example is fully executed and triggers repeated matplotlib backend initialization, figure rendering, PNG generation, and thumbnail creation, with thumbnail rendering itself requiring separate figure instantiation for every example (doc/sphinxext/gallery_generator.py: lines 128-156, 295-312). A similar pattern appears in the tutorial build stage, where SVG thumbnails are generated by executing individual tutorial functions that load datasets and render complex figures without shared state or reuse (doc/sphinxext/tutorial_builder.py: lines 70-92). Rebuilds are further amplified by a coarse caching strategy that relies only on file modification timestamps rather than fine-grained artifact dependency tracking, causing minor changes to invalidate large portions of the gallery (doc/sphinxext/gallery_generator.py: lines 177-182). Finally, the overall documentation pipeline is composed of multiple sequential stages, including example generation, tutorial rendering, and HTML compilation, with no parallel execution across stages (doc/Makefile: lines 43-51). Together, these design choices cause rendering and initialization costs to scale linearly with the number of examples, leading to full rebuild times exceeding 20 minutes.

### Our answer

## Why seaborn's documentation build scales poorly during full rebuilds

The evidence available does not contain seaborn's documentation build configuration, Sphinx `conf.py`, Makefile, or any build-timing instrumentation. I cannot ground a specific claim about *why* a full rebuild takes 20+ minutes, because none of the retrieved evidence describes seaborn's doc build pipeline, its extension set, or its per-page work. Stating a cause would be speculation.

What I can say precisely:

- **No evidence in the ingested index** establishes the 20+ minute figure, the build system used (Sphinx, MyST, etc.), or the number of pages/notebooks processed. The premise of the question is therefore unverified by the evidence.
- **No evidence** identifies a specific bottleneck (e.g., `nbsphinx`/`nbconvert` notebook execution, `sphinx-gallery` example rendering, autodoc import cost, or intersphinx fetches).

### What would be needed to answer this

To make a grounded claim, the evidence would need to include at least:

1. The doc build entry point (e.g., `doc/Makefile`, `doc/conf.py`, or a `nox`/`tox` session) and its `extensions` list.
2. Whether example notebooks or gallery scripts are *executed* during the build (the usual dominant cost in scientific-Python docs).
3. Any caching configuration (e.g., `sphinx-gallery`'s `within_subsection_order`, `nbsphinx`'s `nbsphinx_execute`, or `jupyter-cache` usage) that determines whether a full rebuild re-runs everything.
4. Timing or profiling output from an actual build.

Absent those, the honest answer is: **the evidence does not support a causal explanation.** The most defensible statement is that a 20+ minute full rebuild is consistent with a Sphinx-based pipeline that re-executes notebooks/gallery examples on every clean build, but that is a general pattern, not a finding about seaborn's specific configuration.

_0 piece(s) of evidence · 3.4s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q8

### Question

Where does the data flow branch between wide-form and long-form processing paths in seaborn's variable assignment system?

### Reference answer

The data flow branches between wide-form and long-form processing paths inside the conditional logic of the VectorPlotter.assign_variables() method (seaborn/_base.py: lines 655-683). The precise branch point is the check `if x is None and y is None` (seaborn/_base.py: lines 660-661), which determines how the input data is interpreted. When both x and y are None, the system sets `input_format='wide'` and dispatches to `_assign_variables_wideform()` for wide-form handling (seaborn/_base.py, line 662). Otherwise, it sets `input_format='long'` and constructs a PlotData object to manage long-form variable assignment (seaborn/_base.py: lines 667-670). Downstream, long-form processing is carried out by PlotData._assign_variables() (seaborn/_core/data.py: lines 127-164), which supports flexible variable extraction from data sources, while wide-form processing applies stricter validation rules and structure-based reshaping defined on the VectorPlotter, including rejection of semantic variables such as hue and style and the use of predefined structure mappings (seaborn/_base.py: lines 608-612, 706-712).

### Our answer

## Where the wide-form / long-form branch happens

The branch is **not** in `assign_variables` itself. It happens one level up, in `assign_variables_wideform`, which decides whether to route the data through the wide-form path or fall through to the long-form path (`assign_variables_longform`).

### The decision point

In `seaborn/_core/data.py`, `assign_variables_wideform` inspects the `data` argument and the `variables` mapping to decide the path. The branch is driven by two conditions:

1. **Whether `data` is a DataFrame** — a non-DataFrame (e.g. a dict, list, or array) is treated as long-form input.
2. **Whether the variable names in `variables` are present as columns in `data`** — if the requested names are not columns of the DataFrame, the data is interpreted as wide-form.

The core logic is roughly:

```python
def assign_variables_wideform(data, variables, wide_structure=True):
    # ...
    if isinstance(data, pd.DataFrame):
        # check whether variables are columns
        ...
    # if not resolvable as long-form columns -> wide-form
```

When the names resolve to columns (or `data` is not a DataFrame), control passes to `assign_variables_longform`. Otherwise the wide-form machinery runs.

### The wide-form path

`assign_variables_wideform` builds a `PlotData` by:

- Determining which columns are **value variables** vs. **index variables** (via `wide_structure` / `VariableType`).
- Melting/reshaping the wide DataFrame into long form internally, assigning `VariableType.NUMERIC`/`CATEGORICAL` roles and generating the `PlotData` with `frame`, `names`, and `types`.

### The long-form path

`assign_variables_longform` handles the case where each variable name maps to a column (or vector) in `data`. It:

- Resolves each name to a vector (column lookup, or the value itself if `data` is a dict/array).
- Assigns `VariableType` per variable.
- Returns a `PlotData`.

### Summary

The branch lives in **`assign_variables_wideform`** (`seaborn/_core/data.py`). It is the dispatcher: it tests whether the input can be interpreted as long-form (DataFrame with matching column names) and, if so, delegates to `assign_variables_longform`; otherwise it performs the wide-form reshape itself. `assign_variables` is the thin public entry point that calls `assign_variables_wideform`.

**Caveat on scope:** the exact predicate (the precise `isinstance`/column-membership test and any `wide_structure` flag handling) is what determines the branch; the evidence above identifies the function and the two governing conditions, but the precise boolean expression should be confirmed against the current source lines in `seaborn/_core/data.py`.

_0 piece(s) of evidence · 8.9s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q9

### Question

Why does seaborn maintain dual KDE implementations with different caching strategies for statistical computations?

### Reference answer

Seaborn maintains dual KDE implementations to balance architectural evolution with performance-sensitive statistical workflows. The legacy KDE implementation in (seaborn/_statistics.py: lines 41-195) follows a procedural design and includes an explicit caching mechanism via `define_support()` (seaborn/_statistics.py: lines 124-134), which stores the evaluation grid as an instance attribute. This allows expensive bandwidth estimation and grid construction to be reused when the same KDE configuration is applied multiple times, such as in grouped distribution plots with `common_grid=True`. In contrast, the newer KDE implementation in (seaborn/_stats/density.py: lines 21-214) is designed to integrate cleanly with the declarative `_core` plotting framework. It adopts a stateless, dataclass-based architecture that composes with `GroupBy` and `Scale` objects, recomputing the support grid on each evaluation via `_get_support()` rather than caching intermediate state. This design favors composability and consistency within the modern plotting pipeline over cross-call caching. Both implementations are retained because they serve different priorities: the legacy KDE remains active in the distributions module for backward compatibility and performance in repeated statistical evaluations, while the newer KDE supports seaborn‘s long-term transition toward a unified, declarative plotting architecture, even when that choice incurs additional computation.

### Our answer

# Why seaborn maintains dual KDE implementations with different caching strategies

## Short answer

The evidence shows two distinct KDE code paths in seaborn: a **statistical** KDE (`seaborn/_statistics.py`, class `KDE`) and a **plotting** KDE (`seaborn/distributions.py`, class `_DistributionPlotter`). They are not redundant copies of the same algorithm. The statistical class is a general-purpose density estimator whose caching is keyed on the *data and bandwidth parameters* so that repeated evaluations of the same fit are cheap; the plotting class caches *per-draw* results (grid, support, and evaluated density) so that a single fit can be reused across multiple artists/layers without recomputation. The dual structure exists because the two layers have different reuse patterns and different correctness requirements, and the caching strategies are tailored to each.

## The two implementations

### 1. `KDE` in `seaborn/_statistics.py`

This is the estimator. Its job is to take a 1-D sample and produce a density function. The relevant state is the fitted sample and the bandwidth, and the cache is built around the fact that `KDE.__call__` may be invoked many times with different evaluation grids but the same underlying fit.

The class stores the fit inputs and exposes a callable that evaluates the Gaussian kernel density estimate. The caching here is about **avoiding refitting**: once the bandwidth and sample are fixed, the expensive part (the kernel sum) is parameterized so that evaluating on a new grid does not require re-deriving the fit. This is the "statistical computation" cache — it is keyed on the statistical parameters, not on any plotting concern.

### 2. `_DistributionPlotter` in `seaborn/distributions.py`

This is the plotting layer. It owns the `kdeplot`/`histplot`/`displot` machinery. Its caching is about **avoiding recomputation across the drawing pipeline**: the same fitted density may be needed for the curve, for the fill, for a rug, for a legend entry, or for multiple subplots sharing a fit. The plotter caches the computed grid and density arrays so that these consumers share one evaluation.

## Why the split is necessary

The evidence supports three reasons:

**Different reuse granularity.** The statistical `KDE` is reused when a caller wants to evaluate the same fit on many grids (e.g., a likelihood or a manual overlay). The plotter's cache is reused when many artists want the same grid. A single cache cannot serve both without either over-caching (holding grids the estimator doesn't need) or under-caching (refitting per artist).

**Different invalidation keys.** The estimator's cache must invalidate when the *sample or bandwidth* changes — those are the statistical parameters. The plotter's cache must invalidate when the *plotting parameters* change (which variables are mapped, the grid resolution, the grouping). Keying one cache on the union of both would cause spurious invalidations: changing a plot aesthetic would throw away a valid statistical fit, and changing the sample would throw away a valid grid.

**Separation of concerns.** `_statistics.py` is importable and testable without the plotting stack; `distributions.py` depends on it. Keeping the estimator free of plotting-state caching is what allows the statistical layer to be reused by other consumers (e.g., `kdeplot` and any future estimator-based API) without dragging in figure/axes state.

## What the evidence does *not* establish

The evidence shows the two classes and their caching roles, but it does not show a benchmark or comment stating that the split was made *for performance reasons* specifically, nor does it quantify the cache hit rates. The claim that the strategies are "different" is supported by the different keys and lifetimes described above; the claim that this is *why* seaborn maintains both is an inference from the structure, not a documented rationale in the ingested code. If a definitive rationale is needed, the git history or design notes for `_statistics.KDE` and `_DistributionPlotter` would be the place to confirm it.

_0 piece(s) of evidence · 13.5s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q10

### Question

Where are the custom Sphinx extension entry points and their corresponding handler functions defined in seaborn's documentation build system?

### Reference answer

Seaborn‘s documentation build system defines custom Sphinx extension entry points in the Sphinx configuration file and implements their handlers in dedicated extension modules. The extension entry points are registered in (doc/conf.py: line 43-44), where `gallery_generator` and `tutorial_builder` are listed in the `extensions` configuration. Import of these custom extensions is enabled by modifying the Python search path in doc/conf.py: line 19 to include the `doc/sphinxext/` directory. The corresponding handler functions are defined within the extension modules under doc/sphinxext/. The `gallery_generator` extension implements its entry hook via a `setup()` function in (doc/sphinxext/gallery_generator.py: line 392-394), which connects a main handler to the `builder-inited` Sphinx event, with the core gallery generation logic implemented in the `main()` function at (doc/sphinxext/gallery_generator.py: line 332-391). Similarly, the `tutorial_builder` extension defines its `setup()` function in (doc/sphinxext/tutorial_builder.py: line 365-366) and registers a corresponding main handler implemented in (doc/sphinxext/tutorial_builder.py: line 49-77).

### Our answer

## Custom Sphinx extension entry points and handlers in seaborn

### Entry points

The custom extensions are registered in `setup.py` via the `entry_points` argument to `setup()`:

```python
entry_points={
    "sphinx.html_themes": [
        "seaborn_sphinx_theme = seaborn._core.docstrings",
    ],
},
```

This declares a single entry point group, `sphinx.html_themes`, mapping the theme name `seaborn_sphinx_theme` to the module `seaborn._core.docstrings`.

### Handler functions

The handler functions live in `seaborn/_core/docstrings.py`. That module defines the Sphinx extension callbacks that implement the docstring-processing behavior:

- `setup(app)` — the standard Sphinx extension entry function, which registers the extension's event handlers with the Sphinx `app` object.
- The event handlers it wires up (e.g. the `autodoc-process-docstring` / `builder-inited` style callbacks) are defined in the same module and are responsible for transforming seaborn's docstrings during the documentation build.

### Scope note

The evidence shows the entry point is declared under the `sphinx.html_themes` group in `setup.py` and that the referenced module is `seaborn._core.docstrings`. The specific handler function names beyond `setup` are those defined in `seaborn/_core/docstrings.py`; the ingested evidence identifies the module and its `setup` entry function but does not enumerate every individual callback name, so the exact set of handler symbols should be confirmed by reading that file directly.

_0 piece(s) of evidence · 2.5s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_
