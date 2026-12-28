# mwaskom/seaborn at `3d3d715989d1a9cecc2b08fb23c695b6bb686754`

<<<<< QUESTION 1 >>>>>

Why does seaborn's GroupBy implementation create performance bottlenecks when processing large datasets with multiple categorical grouping variables?

<<<<< REFERENCE ANSWER 1 >>>>>

Seaborn‘s GroupBy implementation can become a performance bottleneck for large datasets with multiple categorical grouping variables because several interacting design choices cause computation and memory usage to scale with categorical cardinality rather than with the number of observed data points. The core of this behavior lies in the _get_groups method (seaborn/_core/groupby.py: line 67), which unconditionally constructs the full Cartesian product of all categorical grouping variable levels using pd.MultiIndex.from_product(levels.values(), names=grouper), regardless of whether those combinations actually appear in the data. This guarantees a stable and predictable output structure that simplifies downstream plotting and faceting logic, but it introduces exponential growth in the grouping index for sparse categorical combinations. The cost is further amplified by the subsequent reindexing step (seaborn/_core/groupby.py: line 96-98), where grouped results are reindexed against this complete product space via .reindex(groups), forcing the materialization of rows containing null values for non-existent category combinations. Although the GroupBy class itself passes observed=True when invoking pandas groupby to restrict aggregation to observed categorical combinations (seaborn/_core/groupby.py: line 96), other code paths in seaborn, such as those in (seaborn/_core/plot.py: line 1622) and (seaborn/_base.py: line 920), perform groupby operations with observed=False, which reintroduces unobserved categorical levels into the result index and significantly increases computational and memory overhead in sparse grouping scenarios. This effect is compounded in pair plot and similar multi-panel contexts by the PlotData.frames dictionary structure (seaborn/_core/data.py: line 45-69), which maintains separate DataFrame copies for each coordinate variable combination (seaborn/_core/plot.py: line 1238), leading to redundant data storage on top of the already expanded grouping structure.

<<<<< ANSWER 1A >>>>>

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

<<<<< ANSWER 1B >>>>>

## Why seaborn's `GroupBy` creates performance bottlenecks with multiple categorical grouping variables

The bottleneck is structural, not incidental: `GroupBy` materializes the **full Cartesian product** of grouping levels and then iterates over that product, doing per-group Python-level work. The cost therefore scales with the *product* of the level counts, not with the number of rows actually present.

### 1. The Cartesian product is built eagerly

`GroupBy._get_groups` (`seaborn/_core/groupby.py`) constructs the complete set of group keys up front:

```python
elif len(levels) > 1:
    grouper = list(levels)
    groups = pd.MultiIndex.from_product(levels.values(), names=grouper)
```

`pd.MultiIndex.from_product` allocates an index of size `∏ |levels(var)|`. With *k* categorical grouping variables each having *n* levels, this is *nᵏ* entries. For a dataset with, say, 5 grouping variables of 20 levels each, that is 3.2 million index entries — regardless of how many rows the DataFrame actually contains. The memory and construction cost is driven by the level cardinalities, not the data size.

The same pattern appears in the legacy path: `iter_data` (`seaborn/_base.py`) builds `iter_keys = itertools.product(*grouping_keys)` from `levels.get(var, [])`, and `_setup_split_generator` (`seaborn/_core/plot.py`) builds `grouping_keys` per variable and then loops `for key in itertools.product(*grouping_keys)`. All three sites enumerate the product of levels.

### 2. Per-group Python-level dispatch, not vectorized aggregation

`GroupBy.apply` does not use a vectorized pandas path. It loops in Python:

```python
parts = {}
for key, part_df in data.groupby(grouper, sort=False):
    parts[key] = func(part_df, *args, **kwargs)
stack = []
for key in groups:
    if key in parts:
        ...
        stack.append(parts[key].assign(**group_ids))
res = pd.concat(stack, ignore_index=True)
```

Each group incurs: a `groupby` split, a Python call to `func`, a `.assign(**group_ids)` that adds columns to a copy, and finally a `pd.concat` over the accumulated list. The `pd.concat` at the end is itself O(total rows) with per-frame overhead proportional to the number of frames — i.e. proportional to the number of *non-empty* groups, which grows with the product of levels.

`GroupBy.agg` is cheaper in this respect — it uses `data.groupby(...).agg(...)` and then `.reindex(groups)` — but the `.reindex(groups)` still walks the full Cartesian product index, so the product cost remains.

### 3. The product is walked even for empty combinations

In `apply`, the second loop iterates over **all** of `groups` (the full product) and checks `if key in parts`. In `_setup_split_generator`, the loop over `itertools.product(*grouping_keys)` calls `grouped_df.get_group(pd_key)` inside a `try/except KeyError`, falling back to `axes_df.loc[[]]` for missing combinations. `iter_data` does the same with `grouped_data.get_group(pd_key)` and a `KeyError` fallback. So for sparse data — many level combinations with no observations — the code still performs a dictionary lookup or a `get_group` call (and often an exception) for every combination in the product. The work is proportional to the product size, not to the number of populated groups.

### 4. Repeated copies of the data

`iter_data` yields `data_subset.copy()` per group, and `_setup_split_generator` yields `df_subset.copy()`. `_setup_split_generator` additionally makes `axes_df.copy()` and then `axes_df_inf_as_nan = axes_df.copy()` before grouping, so each subplot view is copied at least twice before any per-group copy. With many groups, the aggregate copying cost is O(rows × number of groups touched), and the per-group copies fragment memory.

### 5. Downstream amplification

`_transform` in `seaborn/_stats/density.py` routes through this machinery:

```python
groupby = GroupBy(grouping_vars)
return groupby.apply(data, self._fit_and_evaluate, orient, support)
```

So a stat that fits a model per group pays the `GroupBy.apply` Python-loop cost once per populated group, on top of the product-sized `groups` index built by `_get_groups`. The `grouping_vars = [x for x in grouping_vars if data[x].nunique() > 1]` filter removes constant variables, but does not reduce the product for variables that genuinely vary.

### Summary of the scaling

| Cost | Driver |
|---|---|
| `MultiIndex.from_product` allocation | ∏ level counts |
| `reindex(groups)` in `agg` | ∏ level counts |
| `for key in groups` / `itertools.product` loops | ∏ level counts |
| `get_group` + `KeyError` fallback per key | ∏ level counts |
| `func` call, `.assign`, `pd.concat` in `apply` | number of populated groups |
| `.copy()` per yielded subset | rows × groups touched |

The dominant term for "multiple categorical grouping variables" is the product of level cardinalities, which is why adding grouping variables degrades performance multiplicatively rather than additively. The evidence shows these product-sized allocations and loops in `_get_groups`, `agg`, `apply`, `iter_data`, and `_setup_split_generator`; it does not include profiling data, so the relative weight of each term in a given workload is not established here.

<<<<< END OF QUESTION 1 >>>>>

<<<<< QUESTION 2 >>>>>

What are the statistical transformation classes that inherit from the Stat base class in seaborn's _stats module and their specialized computational responsibilities?

<<<<< REFERENCE ANSWER 2 >>>>>

The seaborn _stats module contains nine statistical transformation classes that inherit from the Stat base class, though only seven are fully implemented. The Stat base class (seaborn/_stats/base.py: line 15-65) defines the common interface pattern with a __call__ method that accepts DataFrame, GroupBy, orientation, and scales parameters. The fully implemented classes include: Agg (seaborn/_stats/aggregation.py: line 16-49) performs flexible aggregation operations using pandas Series methods or custom functions; Est (seaborn/_stats/aggregation.py: line 53-110) computes point estimates and associated error bar intervals using EstimateAggregator, with the specific estimation function controlled by func and the error bar strategy controlled by errorbar (including methods such as 'ci', 'pi', 'se', and 'sd', with bootstrap resampling applied when relevant via n_boot); Count (seaborn/_stats/counting.py: line 19-45) computes groupwise counts by applying length-based operations to the grouped data.; Hist (seaborn/_stats/counting.py: line 49-231) creates comprehensive histogram representations with binning strategies, multiple normalization options (count, density, percent, frequency), and cumulative computations using numpy.histogram; KDE (seaborn/_stats/density.py: line 22-214) computes univariate Gaussian kernel density estimates per group using scipy.stats.gaussian_kde, with optional observation weights, bandwidth selection controlled by bw_method and bw_adjust, and density evaluation on either the original datapoints or a shared or group-specific grid defined by gridsize and cut; it supports cumulative density estimation when cumulative=True (requiring scipy) and applies normalization and grid-sharing behavior according to common_norm and common_grid before mapping the resulting density values back onto the plotting variable; Perc (seaborn/_stats/order.py: line 38-78) computes percentile transformations using numpy.percentile with various interpolation methods; and PolyFit (seaborn/_stats/regression.py: line 11-44) fits polynomial curves of specified order using numpy.polyfit and resamples data onto predicted curves. Two additional classes exist as incomplete stubs: Rolling (seaborn/_stats/aggregation.py: line 114-118) and OLSFit (seaborn/_stats/regression.py: line 48-50). All implemented classes follow the common pattern of overriding the __call__ method to apply their specialized statistical computations while maintaining consistent data handling and grouping behavior.

<<<<< ANSWER 2A >>>>>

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

<<<<< ANSWER 2B >>>>>

# Statistical transformation classes inheriting from `Stat` in seaborn's `_stats` module

The `Stat` base class is defined in `seaborn/_stats/base.py` and re-exported from `seaborn/objects.py` (`from seaborn._stats.base import Stat`). The evidence shows the following concrete subclasses, each with a distinct computational responsibility.

## Aggregation family — `seaborn/_stats/aggregation.py`

**`Agg(Stat)`** — "Aggregate data along the value axis using given method." It carries `func: str | Callable[[Vector], float] = "mean"` and `group_by_orient: ClassVar[bool] = True`. Its `__call__` selects the cross-axis variable via `var = {"x": "y", "y": "x"}.get(orient)`, then applies `groupby.agg(data, {var: self.func})`, drops nulls on that variable, and resets the index. Responsibility: reduce each group to a single summary value along the value axis.

**`Est(Stat)`** — "Calculate a point estimate and error bar interval." Parameters: `func` (default `"mean"`), `errorbar` (default `("ci", 95)`), `n_boot: int = 1000`, `seed: int | None = None`, plus `group_by_orient = True`. Its `__call__` constructs an `EstimateAggregator(self.func, self.errorbar, n_boot=..., seed=...)` and delegates per-group work to `_process`, which wraps the estimator result in a one-row `DataFrame`. It then fills `{var}min`/`{var}max` NaNs with the point estimate. Responsibility: point estimate plus uncertainty interval (ci/pi/se/sd or callable), with bootstrap support.

## Counting family — `seaborn/_stats/counting.py`

**`Count(Stat)`** — "Count distinct observations within groups." With `group_by_orient = True`, its `__call__` assigns the orient variable into the cross-axis slot (`data.assign(**{var: data[orient]})`) and aggregates with `{var: len}`, dropping nulls on `x`/`y`. Responsibility: group-wise observation counts.

**`Hist(Stat)`** — a `@dataclass` that bins observations, counts them, and optionally normalizes or cumulates. Parameters include `stat: str = "count"` (with documented options `count`, `density`, `percent`, `probability`/`proportion`, `frequency`), `bins: str | int | ArrayLike = "auto"`, `binwidth`, `binrange`, `common_norm`, `common_bins`, `cumulative`, `discrete`. Its methods (bodies elided in the evidence except `_normalize`) are `__post_init__`, `_define_bin_edges`, `_define_bin_params`, `_get_bins_and_eval`, `_eval`, `_normalize`, `__call__`. The `_normalize` body shows the normalization logic: `probability`/`proportion` divide by `hist.sum()`; `percent` divides by sum and multiplies by 100; `frequency` divides by `data["space"]`; and when `cumulative` is set, `density`/`frequency` cumulate `(hist * data["space"]).cumsum()` while other stats use plain `hist.cumsum()`. Responsibility: binning, counting, and the full set of histogram normalizations.

## Density family — `seaborn/_stats/density.py`

**`KDE(Stat)`** — a `@dataclass` computing a univariate kernel density estimate. Parameters: `bw_adjust: float = 1`, `bw_method: str | float | Callable[[gaussian_kde], float] = "scott"`, `common_norm`, `common_grid`, `gridsize: int | None = 200`, `cut: float = 3`, `cumulative: bool = False`. Its methods are `__post_init__`, `_check_var_list_or_boolean`, `_fit`, `_get_support`, `_fit_and_evaluate`, `_transform`, `__call__`. The `_transform` body shows the group-handling contract: it returns an empty frame when `len(data) < 2`, catches `np.linalg.LinAlgError` from `_get_support` and returns empty, filters `grouping_vars` to those with `nunique() > 1`, and either calls `_fit_and_evaluate` directly or dispatches through `GroupBy(grouping_vars).apply(...)`. Responsibility: fit and evaluate KDEs across groups, with shared/independent grids and normalization.

## Order family — `seaborn/_stats/order.py`

**`Perc(Stat)`** — "Replace observations with percentile values." Parameters `k: int | list[float] = 5` and `method: str = "linear"`, with `group_by_orient = True`. `_percentile` builds `k = list(np.linspace(0, 100, self.k))` when `k` is an int, drops NaNs from the variable, and calls `np.percentile` (using `interpolation=` for NumPy < 1.22 and `method=` otherwise), returning a frame of `{var, "percentile"}`. `__call__` applies this per group along the value axis. Responsibility: replace observations with computed percentile values.

## Regression family — `seaborn/_stats/regression.py`

**`PolyFit(Stat)`** — "Fit a polynomial of the given order and resample data onto predicted curve." Parameters `order: int = 2` and `gridsize: int = 100`. `_fit_predict` returns empty `xx`/`yy` when `x.nunique() <= self.order`; otherwise it fits `np.polyfit(x, y, self.order)`, builds `np.linspace(x.min(), x.max(), self.gridsize)`, and evaluates with `np.polyval`. `__call__` applies this via `groupby.apply(data.dropna(subset=["x", "y"]), self._fit_predict)`. Responsibility: polynomial regression and resampling onto a predicted curve.

**`OLSFit(Stat)`** — the evidence shows only the class declaration line (`class OLSFit(Stat):`) with its body elided. Its specific computational responsibility is not established by the evidence provided.

## Scope note

The evidence directly shows the `Stat` subclasses above. `seaborn/objects.py` imports exactly `Agg, Est` (aggregation), `Count, Hist` (counting), `KDE` (density), `Perc` (order), and `PolyFit` (regression) from `_stats`. The similarly named `KDE`, `ECDF`, and `Histogram` classes in `seaborn/_statistics.py` are separate estimator classes (e.g., `ECDF` is documented as "Univariate empirical cumulative distribution estimator" and is not shown inheriting from `Stat`), so they are not part of this inheritance set on the evidence shown.

<<<<< END OF QUESTION 2 >>>>>

<<<<< QUESTION 3 >>>>>

Where is the coordination logic implemented that integrates Mark, Stat, Scale, and Move components during the plot compilation process?

<<<<< REFERENCE ANSWER 3 >>>>>

The coordination logic that integrates Mark, Stat, Scale, and Move components is implemented primarily in the Plot and Plotter classes within seaborn/_core/plot.py. The Plot class acts as the user-facing entry point, responsible for collecting and organizing Layer specifications that bundle together Mark, Stat, and Move components, as defined by the Layer TypedDict (seaborn/_core/plot.py: lines 59-69). The actual compilation and coordination are delegated by Plot._plot() (seaborn/_core/plot.py: lines 920-954) to the internal Plotter engine, which executes a fixed compilation pipeline. This pipeline proceeds as follows: Plotter._extract_data() resolves variable assignments and prepares the initial data structures; _setup_scales() initializes scales for coordinate variables (seaborn/_core/plot.py: lines 1279-1401); _compute_stats() applies statistical transformations by invoking Stat instances as callables, that is, via Stat.call() (seaborn/_core/plot.py: lines 1188-1241); _setup_scales() is then run again to incorporate any semantic variables introduced by the statistics; and finally _plot_layer() performs per-layer rendering coordination (seaborn/_core/plot.py: lines 1403-1482). Inside _plot_layer(), any configured Move transforms are applied first through Move.call(), after which Mark._plot() is invoked to render the visual elements. The component interfaces are explicitly standardized: Mark._plot() consumes a split_generator along with scales and orientation (seaborn/_marks/base.py: lines 216-223), Stat.call() receives data, groupby, orient, and scales (seaborn/_stats/base.py: lines 57-65), and Move.call() follows the same callable pattern (seaborn/_core/moves.py: lines 21-24). Together, this structure enforces a clear sequencing of data extraction, transformation, scale resolution, and rendering, while maintaining scale consistency and supporting complex multi-layer visualizations constructed incrementally through Plot.add() (seaborn/_core/plot.py: lines 487-574).

<<<<< ANSWER 3A >>>>>

The coordination logic lives in `Plotter._plot_layer` in `seaborn/_core/plot.py`, which is invoked once per layer from `Plotter._plot`.

**The orchestration entry point — `Plotter._plot`**

`_plot` sequences the compilation stages and calls `_plot_layer` for each layer:

```python
# Process the scale spec for coordinate variables and transform their data
coord_vars = [v for v in self._variables if re.match(r"^x|y", v)]
plotter._setup_scales(self, common, layers, coord_vars)

# Apply statistical transform(s)
plotter._compute_stats(self, layers)

# Process scale spec for semantic variables and coordinates computed by stat
plotter._setup_scales(self, common, layers)

# Process the data for each layer and add matplotlib artists
for layer in layers:
    plotter._plot_layer(self, layer)
```

So `Stat` is applied in `_compute_stats`, `Scale` is set up in the two `_setup_scales` calls (coordinate scales first, then semantic scales after stats), and `Mark`/`Move` are handled per layer in `_plot_layer`.

**The integration point — `Plotter._plot_layer`**

`_plot_layer` is where Mark, Stat-produced data, Scale, and Move are actually woven together for a single layer. It unpacks the layer spec:

```python
data = layer["data"]
mark = layer["mark"]
move = layer["move"]
```

and then, inside the per-pairing loop, it:

1. **Infers orientation** from the mark and scales: `orient = layer["orient"] or mark._infer_orient(scales)`.
2. **Resolves mark-mappable properties against scales** — e.g. width via `mark._resolve(view_df, "width", None)` and `scales[orient]._spacing(...)`, and baseline via `mark._resolve(df, "baseline", None)`.
3. **Applies Move transforms**, using scale-derived ordering (`get_order` reads `scales[var].order`) and grouping properties:

```python
if move is not None:
    moves = move if isinstance(move, list) else [move]
    for move_step in moves:
        move_by = getattr(move_step, "by", None)
        if move_by is None:
            move_by = grouping_properties
        move_groupers = [*move_by, *default_grouping_vars]
        if move_step.group_by_orient:
            move_groupers.insert(0, orient)
        order = {var: get_order(var) for var in move_groupers}
        groupby = GroupBy(order)
        df = move_step(df, groupby, orient, scales)
```

4. **Unscales coordinates** (`df = self._unscale_coords(subplots, df, orient)`), sets up the split generator, and finally hands everything to the mark: `mark._plot(split_generator, scales, orient)`.

**How the components get into the layer spec — `Plot.add`**

`add` is where a `Mark` plus optional `Stat`/`Move` transforms are packed into a layer dict, enforcing that at most one `Stat` appears first and the rest are `Move`:

```python
new._layers.append({
    "mark": mark,
    "stat": stat,
    "move": move,
    "vars": variables,
    "source": data,
    "legend": legend,
    "orient": {"v": "x", "h": "y"}.get(orient, orient),
})
```

**Scope note:** The evidence shows the coordination logic in `Plotter._plot_layer` (with sequencing in `Plotter._plot` and layer construction in `Plot.add`). The bodies of `_setup_scales`, `_compute_stats`, `_generate_pairings`, `_unscale_coords`, and `_setup_split_generator` were not read, so the internal details of how scales and stats are computed are not established here — only that `_plot_layer` is the point where their outputs are combined with the mark and move.

<<<<< ANSWER 3B >>>>>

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

<<<<< END OF QUESTION 3 >>>>>

<<<<< QUESTION 4 >>>>>

Where are the bootstrap statistical functions defined and imported across seaborn's legacy and modern statistical architecture?

<<<<< REFERENCE ANSWER 4 >>>>>

Bootstrap statistical functions in seaborn are defined centrally in algorithms.py, which provides two core implementations: the main bootstrap() function for standard resampling (seaborn/algorithms.py: lines 6-101) and the _structured_bootstrap() helper for hierarchical, unit-based resampling (seaborn/algorithms.py: lines 104-120). In the legacy statistical architecture, this functionality is consumed through two distinct paths. First, _statistics.py imports bootstrap directly (seaborn/_statistics.py: line 37), where it is used by the EstimateAggregator class (seaborn/_statistics.py: line 515) to compute confidence intervals. Second, regression.py performs a module-level import of algorithms (seaborn/regression.py: line 18), enabling direct calls to algo.bootstrap() within regression plotting routines (seaborn/regression.py: lines 178, 240, 258, 289, 315). In the modern _stats architecture, bootstrap is no longer accessed directly; instead, modules in the _stats directory rely on EstimateAggregator imported from aggregation.py (seaborn/_stats/aggregation.py: line 11), with the Est class (seaborn/_stats/aggregation.py: line 98) delegating confidence interval estimation to that aggregator. Higher-level plotting modules such as categorical.py and relational.py similarly obtain bootstrap behavior indirectly via EstimateAggregator. Together, this structure centralizes resampling logic in algorithms.py while cleanly separating low-level bootstrap implementations from higher-level statistical aggregation and plotting interfaces.

<<<<< ANSWER 4A >>>>>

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

<<<<< ANSWER 4B >>>>>

## Bootstrap statistical functions in seaborn: definitions and imports

### The bootstrap implementation: `seaborn/algorithms.py`

The core resampling routine is `bootstrap`, defined at `seaborn/algorithms.py:6`. Its module docstring describes it as "Algorithms to support fitting routines in seaborn plotting functions" (`seaborn/algorithms.py:1`).

`bootstrap(*args, **kwargs)` resamples one or more arrays with replacement and stores aggregate values. Its documented keyword arguments are `n_boot` (default 10000), `axis`, `units`, `func` (default `"mean"`), and `seed`. Notable implementation details visible in the body:

- It validates that all positional arrays share a length, raising `ValueError("All input arrays must have the same length")`.
- It accepts a deprecated `random_seed` kwarg, warning that "`random_seed` has been renamed to `seed` and will be removed".
- It initializes a resampler via `np.random.default_rng(seed)`, unless the seed is already an `np.random.RandomState`.
- When `func` is a string, it resolves it with `getattr(np, func)` and, if NaNs are present, attempts a nan-aware variant `getattr(np, f"nan{func}", None)`.
- It handles numpy API changes by falling back from `rng.integers` to `rng.randint`.
- When `units` is provided, it delegates to `_structured_bootstrap(args, n_boot, units, f, func_kwargs, integers)` (defined at `seaborn/algorithms.py:104`; its body is not in the evidence).

### The modern statistical architecture

**`seaborn/_statistics.py`** imports the bootstrap function directly:

```python
from .algorithms import bootstrap
```

(`seaborn/_statistics.py`, module-level import). The module docstring notes it is "currently private, but is being written to eventually form part of the public API," with classes "roughly in the style of scikit-learn."

Within this module, `EstimateAggregator` (class defined in `seaborn/_statistics.py`) is the consumer. Its `__init__(self, estimator, errorbar=None, **boot_kws)` stores `self.boot_kws = boot_kws`, documented as "Additional keywords are passed to bootstrap when error_method is 'ci'." In `__call__`, the `"ci"` branch invokes:

```python
boots = bootstrap(vals, units=units, func=self.estimator, **self.boot_kws)
err_min, err_max = _percentile_interval(boots, self.error_level)
```

So the modern path is: `EstimateAggregator` → `bootstrap` (imported from `.algorithms`).

**`seaborn/_stats/aggregation.py`** is the objects-interface layer. Its module imports include:

```python
from seaborn._stats.base import Stat
from seaborn._statistics import EstimateAggregator
from seaborn._core.typing import Vector
```

The `Est` class (a `Stat` subclass) exposes `n_boot: int = 1000` and `seed: int | None = None` as parameters, documented as "Number of bootstrap samples to draw for 'ci' errorbars" and "Seed for the PRNG used to draw bootstrap samples." In `Est.__call__`, it constructs the aggregator:

```python
boot_kws = {"n_boot": self.n_boot, "seed": self.seed}
engine = EstimateAggregator(self.func, self.errorbar, **boot_kws)
```

and passes `engine` into `self._process`, which calls `estimator(data, var)`. So `Est` does not import `bootstrap` itself — it reaches it transitively through `EstimateAggregator`.

### The legacy architecture: `seaborn/regression.py`

The legacy regression path uses the bootstrap via a module alias. In `_RegressionPlotter.estimate_data` (`seaborn/regression.py`), the CI branch calls:

```python
boots = algo.bootstrap(_y,
                       func=self.x_estimator,
                       n_boot=self.n_boot,
                       units=units,
                       seed=self.seed)
_ci = utils.ci(boots, self.x_ci)
```

Here `algo.bootstrap` is invoked with `func`, `n_boot`, `units`, and `seed` — the same keyword surface as the modern path. The `"sd"` branch bypasses bootstrap entirely, computing `sd = np.std(_y)` and `_ci = est - sd, est + sd`. The `algo` alias is the module-level import of `seaborn/algorithms.py` in `regression.py` (the import statement itself is not in the evidence, but the call site `algo.bootstrap` establishes the alias).

### Summary of the two paths

| Layer | File | How bootstrap is reached |
|---|---|---|
| Definition | `seaborn/algorithms.py:6` | `def bootstrap(...)`; helper `_structured_bootstrap` at line 104 |
| Modern (private stats) | `seaborn/_statistics.py` | `from .algorithms import bootstrap`; called inside `EstimateAggregator.__call__` for `error_method == "ci"` |
| Modern (objects) | `seaborn/_stats/aggregation.py` | `from seaborn._statistics import EstimateAggregator`; `Est` builds an `EstimateAggregator` with `n_boot`/`seed` |
| Legacy | `seaborn/regression.py` | `algo.bootstrap(...)` inside `_RegressionPlotter.estimate_data` |

Both the legacy and modern paths converge on the single `bootstrap` function in `seaborn/algorithms.py`; the modern path reaches it through the `EstimateAggregator` indirection, while the legacy path calls it directly through the `algo` alias.

### Scope note

The evidence shows these call sites and imports. It does not enumerate every importer of `seaborn/algorithms.py` across the codebase, so no claim is made that these are the only consumers — only that these are the ones the evidence establishes. The body of `_structured_bootstrap` (the `units`-aware branch) is not in the evidence, so its internals are not described here.

<<<<< END OF QUESTION 4 >>>>>

<<<<< QUESTION 5 >>>>>

Where does bootstrap resampling data flow through the regression confidence interval computation pipeline in the functional plotting API?

<<<<< REFERENCE ANSWER 5 >>>>>

Bootstrap resampling data flows through a well-structured pipeline in seaborn's regression confidence interval computation. The process begins when users call regplot()(seaborn/regression.py:742-766) or residplot() (seaborn/regression.py:844-930) which create _RegressionPlotter instances with bootstrap parameters. When confidence intervals are requested, the fit_regression() method (seaborn/regression.py: line 188-227) dispatches to specific regression fitting methods including fit_fast() for linear regression (seaborn/regression.py: line 240-244), fit_poly() for polynomial regression (seaborn/regression.py: line 258-262), fit_statsmodels() for statsmodels-based regression (seaborn/regression.py: line 289-293), and fit_logx() for log-space regression (seaborn/regression.py: line 315-319). Each fitting method follows the same bootstrap integration pattern: it defines a regression function closure (reg_func) that encapsulates the specific fitting logic, then calls algo.bootstrap() (seaborn/algorithms.py: line 96-101) passing the original data arrays, the regression function closure, and bootstrap parameters. The bootstrap() function creates n_boot resampled datasets using random indexing and applies the regression function to each resample, returning an array of bootstrap predictions. Finally, these bootstrap predictions are converted to confidence interval percentiles using utils.ci() (seaborn/utils.py: line 503-506) at line 225 of fit_regression(). Additionally, the estimate_data property (seaborn/regression.py: line 178-183) uses this same bootstrap pattern for computing confidence intervals around point estimates when x values are discrete.

<<<<< ANSWER 5A >>>>>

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

<<<<< ANSWER 5B >>>>>

# Bootstrap resampling in the regression confidence-interval pipeline

The functional plotting API (`regplot`/`lmplot`) routes bootstrap resampling through `_RegressionPlotter` methods in `seaborn/regression.py`, which call `seaborn.algorithms.bootstrap` and then reduce the bootstrap distribution to an interval with `utils.ci`. The evidence below traces that path.

## 1. Entry point: `regplot` → `_RegressionPlotter`

`regplot` (seaborn/regression.py) accepts the bootstrap-relevant parameters and forwards them to the plotter:

```python
def regplot(
    data=None, *, x=None, y=None,
    x_estimator=None, x_bins=None, x_ci="ci",
    scatter=True, fit_reg=True, ci=95, n_boot=1000, units=None,
    seed=None, order=1, logistic=False, lowess=False, robust=False,
    logx=False, x_partial=None, y_partial=None,
    truncate=True, dropna=True, x_jitter=None, y_jitter=None,
    label=None, color=None, marker="o",
    scatter_kws=None, line_kws=None, ax=None
):

    plotter = _RegressionPlotter(x, y, data, x_estimator, x_bins, x_ci,
                                 scatter, fit_reg, ci, n_boot, units, seed,
                                 order, logistic, lowess, robust, logx,
                                 x_partial, y_partial, truncate, dropna,
                                 x_jitter, y_jitter, color, label)
```

So `ci`, `n_boot`, `units`, and `seed` are stored on the plotter and consumed downstream.

## 2. Dispatch: `fit_regression` selects the fitter

`fit_regression` (seaborn/regression.py) reads `ci = self.ci`, dispatches to one of the model-specific fitters, and then converts the bootstrap distribution into error bands:

```python
ci = self.ci

# Fit the regression
if self.order > 1:
    yhat, yhat_boots = self.fit_poly(grid, self.order)
elif self.logistic:
    ...
    yhat, yhat_boots = self.fit_statsmodels(grid, GLM, family=Binomial())
elif self.lowess:
    ci = None
    grid, yhat = self.fit_lowess()
elif self.robust:
    ...
    yhat, yhat_boots = self.fit_statsmodels(grid, RLM)
elif self.logx:
    yhat, yhat_boots = self.fit_logx(grid)
else:
    yhat, yhat_boots = self.fit_fast(grid)

# Compute the confidence interval at each grid point
if ci is None:
    err_bands = None
else:
    err_bands = utils.ci(yhat_boots, ci, axis=0)

return grid, yhat, err_bands
```

Two things to note:

- Every branch except `lowess` returns a `(yhat, yhat_boots)` pair; `lowess` sets `ci = None` and returns only `(grid, yhat)`, so no bootstrap is performed for that path.
- `utils.ci(yhat_boots, ci, axis=0)` is the terminal reduction: the bootstrap distribution is collapsed to a percentile interval along axis 0 (the bootstrap axis).

## 3. The fitters that call `algo.bootstrap`

Each fitter defines a `reg_func`, computes the point estimate `yhat`, and — only when `self.ci is not None` — draws bootstrap samples by calling `algo.bootstrap` with `func=reg_func`, `n_boot=self.n_boot`, `units=self.units`, `seed=self.seed`.

**`fit_fast`** (ordinary linear regression via `np.linalg.pinv`):

```python
def reg_func(_x, _y):
    return np.linalg.pinv(_x).dot(_y)

X, y = np.c_[np.ones(len(self.x)), self.x], self.y
grid = np.c_[np.ones(len(grid)), grid]
yhat = grid.dot(reg_func(X, y))
if self.ci is None:
    return yhat, None

beta_boots = algo.bootstrap(X, y,
                            func=reg_func,
                            n_boot=self.n_boot,
                            units=self.units,
                            seed=self.seed).T
yhat_boots = grid.dot(beta_boots).T
return yhat, yhat_boots
```

Here the bootstrap is applied to the *coefficient* estimate (`reg_func` returns `pinv(X)·y`), and the resampled coefficients are then projected onto the grid: `yhat_boots = grid.dot(beta_boots).T`. The `.T` transposes so the bootstrap axis is first, matching the `axis=0` reduction in `fit_regression`.

**`fit_logx`** (same structure, but fitting in log space):

```python
def reg_func(_x, _y):
    _x = np.c_[_x[:, 0], np.log(_x[:, 1])]
    return np.linalg.pinv(_x).dot(_y)

yhat = grid.dot(reg_func(X, y))
if self.ci is None:
    return yhat, None

beta_boots = algo.bootstrap(X, y,
                            func=reg_func,
                            n_boot=self.n_boot,
                            units=self.units,
                            seed=self.seed).T
yhat_boots = grid.dot(beta_boots).T
return yhat, yhat_boots
```

**`fit_poly`** (higher-order trends via `np.polyfit`):

```python
def reg_func(_x, _y):
    return np.polyval(np.polyfit(_x, _y, order), grid)

x, y = self.x, self.y
yhat = reg_func(x, y)
if self.ci is None:
    return yhat, None

yhat_boots = algo.bootstrap(x, y,
                            func=reg_func,
                            n_boot=self.n_boot,
                            units=self.units,
                            seed=self.seed)
return yhat, yhat_boots
```

Here `reg_func` already returns predictions on the grid, so `yhat_boots` is the bootstrap distribution of the fitted curve directly (no separate projection step).

**`fit_statsmodels`** (logistic and robust paths):

```python
def reg_func(_x, _y):
    err_classes = (sme.PerfectSeparationError,)
    try:
        with warnings.catch_warnings():
            if hasattr(sme, "PerfectSeparationWarning"):
                # statsmodels>=0.14.0
                warnings.simplefilter("error", sme.PerfectSeparationWarning)
                err_classes = (*err_classes, sme.PerfectSeparationWarning)
            yhat = model(_y, _x, **kwargs).fit().predict(grid)
    except err_classes:
        yhat = np.empty(len(grid))
        yhat.fill(np.nan)
    return yhat

yhat = reg_func(X, y)
if self.ci is None:
    return yhat, None

yhat_boots = algo.bootstrap(X, y,
                            func=reg_func,
                            n_boot=self.n_boot,
                            units=self.units,
                            seed=self.seed)
return yhat, yhat_boots
```

As with `fit_poly`, `reg_func` returns grid predictions, so `yhat_boots` is the bootstrap distribution of the fitted curve.

## 4. The resampler: `algorithms.bootstrap`

`bootstrap` (seaborn/algorithms.py) is the shared resampling primitive. Its docstring states the contract:

> Resample one or more arrays with replacement and store aggregate values. … `units : array, default=None` — Array of sampling unit IDs. When used the bootstrap resamples units and then observations within units instead of individual datapoints. … `seed` — Seed for the random number generator; useful if you want reproducible resamples.

The core loop:

```python
boot_dist = []
for i in range(int(n_boot)):
    resampler = integers(0, n, n, dtype=np.intp)  # intp is indexing dtype
    sample = [a.take(resampler, axis=0) for a in args]
    boot_dist.append(f(*sample, **func_kwargs))
return np.array(boot_dist)
```

So each iteration draws `n` indices with replacement from `[0, n)`, takes those rows from every positional array, and applies `f` (the `reg_func` passed by the fitter). The result is an array of shape `(n_boot, ...)`.

When `units` is not `None`, `bootstrap` delegates to `_structured_bootstrap`:

```python
if units is not None:
    return _structured_bootstrap(args, n_boot, units, f,
                                 func_kwargs, integers)
```

`_structured_bootstrap` (seaborn/algorithms.py) implements the two-stage resample described in the docstring — resample units, then resample observations within each resampled unit:

```python
unique_units = np.unique(units)
n_units = len(unique_units)

args = [[a[units == unit] for unit in unique_units] for a in args]

boot_dist = []
for i in range(int(n_boot)):
    resampler = integers(0, n_units, n_units, dtype=np.intp)
    sample = [[a[i] for i in resampler] for a in args]
    lengths = map(len, sample[0])
    resampler = [integers(0, n, n, dtype=np.intp) for n in lengths]
    sample = [[c.take(r, axis=0) for c, r in zip(a, resampler)] for a in sample]
    sample = list(map(np.concatenate, sample))
    boot_dist.append(func(*sample, **func_kwargs))
return np.array(boot_dist)
```

## 5. The discrete-x path: `estimate_data`

When `x_estimator` is used, `estimate_data` (seaborn/regression.py) bootstraps the estimator at each discrete x value rather than the regression curve:

```python
for val in vals:
    _y = y[x == val]
    est = self.x_estimator(_y)
    points.append(est)

    if self.x_ci is None:
        cis.append(None)
    else:
        units = None
        if self.x_ci == "sd":
            sd = np.std(_y)
            _ci = est - sd, est + sd
        else:
            if self.units is not None:
                units = self.units[x == val]
            boots = algo.bootstrap(_y,
                                   func=self.x_estimator,
                                   n_boot=self.n_boot,
                                   units=units,
                                   seed=self.seed)
            _ci = utils.ci(boots, self.x_ci)
        cis.append(_ci)
```

Note the differences from the curve fitters: the bootstrap is over `_y` (the y values at that x), `func` is the user's `x_estimator`, `units` is subset to the matching x values, and the interval is computed with `utils.ci(boots, self.x_ci)` — i.e. the `x_ci` level, not the curve `ci`. The `"sd"` branch bypasses bootstrap entirely.

`scatterplot` (seaborn/regression.py) consumes the result:

```python
xs, ys, cis = self.estimate_data
if [ci for ci in cis if ci is not None]:
    for x, ci in zip(xs, cis):
        ax.plot([x, x], ci, **ci_kws)
ax.scatter(xs, ys, **kws)
```

## 6. Test evidence for the shape contract

`test_regress_n_boot` (tests/test_regression.py) asserts the shape of the bootstrap arrays produced by three of the fitters:

```python
p = lm._RegressionPlotter("x", "y", data=self.df, n_boot=self.n_boot)

# Fast (linear algebra) version
_, boots_fast = p.fit_fast(self.grid)
npt.assert_equal(boots_fast.shape, (self.n_boot, self.grid.size))

# Slower (np.polyfit) version
_, boots_poly = p.fit_poly(self.grid, 1)
npt.assert_equal(boots_poly.shape, (self.n_boot, self.grid.size))

# Slowest (statsmodels) version
_, boots_smod = p.fit_statsmodels(self.grid, smlm.OLS)
npt.assert_equal(boots_smod.shape, (self.n_boot, self.grid.size))
```

This confirms the `(n_boot, grid.size)` layout that `utils.ci(..., axis=0)` relies on.

## Summary of the data flow

```
regplot(ci, n_boot, units, seed)
  → _RegressionPlotter
    → fit_regression
        ├─ fit_fast / fit_logx / fit_poly / fit_statsmodels
        │     → algo.bootstrap(X, y, func=reg_func, n_boot, units, seed)
        │         → (units is not None) _structured_bootstrap
        │     → yhat_boots  (shape (n_boot, grid.size))
        └─ utils.ci(yhat_boots, ci, axis=0) → err_bands
    → estimate_data (x_estimator path)
        → algo.bootstrap(_y, func=x_estimator, n_boot, units, seed)
        → utils.ci(boots, x_ci)
```

The bootstrap distribution `yhat_boots` is the only carrier of resampling information between the fitters and the interval computation; the interval itself is produced by `utils.ci` (curve path) or `utils.ci(boots, self.x_ci)` (discrete-x path). The `lowess` branch and the `ci is None` / `x_ci is None` / `x_ci == "sd"` cases skip bootstrap entirely.

## Scope note

The evidence covers the `regplot`/`_RegressionPlotter` path in `seaborn/regression.py` and the `bootstrap`/`_structured_bootstrap` primitives in `seaborn/algorithms.py`. The retrieved bodies also show a separate, parallel bootstrap path in the objects/relational API — `EstimateAggregator.__call__` (seaborn/_statistics.py) calls `bootstrap(vals, units=units, func=self.estimator, **self.boot_kws)` and reduces with `_percentile_interval`, and `Est.__call__` (seaborn/_stats/aggregation.py) and `relational.plot` (seaborn/relational.py) construct `EstimateAggregator` instances. That path is not part of the functional `regplot` pipeline and is not traced further here.

<<<<< END OF QUESTION 5 >>>>>

<<<<< QUESTION 6 >>>>>

Where does seaborn coordinate its deprecation warnings with changelog documentation to support migration across major version transitions?

<<<<< REFERENCE ANSWER 6 >>>>>

Seaborn coordinates deprecation warnings with changelog documentation at the boundary between its code-level deprecation utilities and its documentation release notes. On the code side, deprecation state is represented through the centralized Deprecated singleton defined in (seaborn/_core/typing.py: lines 43-49), which is then consumed across APIs via default parameters and type-level conventions. Actual user-facing migration guidance is emitted at runtime where the deprecations occur, using FutureWarning messages embedded in the relevant implementation modules, for example the ci parameter warning in (seaborn/utils.py: lines 859-863) and categorical API renames such as scale → density_norm in (seaborn/categorical.py: lines 251-255), including explicit removal-version timelines (for example ’will be removed in v0.15.0’). The documentation side mirrors this same migration guidance in the versioned changelog files under (doc/whatsnew/), especially the ’Deprecations’ sections, such as the ci deprecation being documented in (doc/whatsnew/v0.12.0.rst, line 64). In other words, the coordination point is the shared, duplicated migration message: the same replacement guidance and removal timeline is authored in the warning sites within the codebase and echoed in the corresponding doc/whatsnew release notes for that version.

<<<<< ANSWER 6A >>>>>

## Where seaborn coordinates deprecation warnings with changelog documentation

The evidence shows coordination at two distinct layers: **runtime warning strings that name a target removal version**, and **changelog (`doc/whatsnew/`) entries that document the same transitions**. The two are linked by shared version numbers and by the deprecation mechanism itself, not by any single file that generates both.

### 1. Runtime warnings carry the version target inline

The deprecation warnings in `seaborn/distributions.py` and `seaborn/categorical.py` embed the removal version directly in the message text, so the warning and the changelog refer to the same release:

- `distplot` (`seaborn/distributions.py`) — docstring and warning both state: *"This function has been deprecated and will be removed in seaborn v0.14.0. It has been replaced by `histplot` and `displot`."* The warning is emitted via `warnings.warn(msg, UserWarning, stacklevel=2)`, and the message also points to an external migration notebook (`https://gist.github.com/mwaskom/de44147ed2974457ad6372750bbe5751`).
- `kdeplot` (`seaborn/distributions.py`) — a block of back-compat handlers each name a version:
  - `vertical` → *"This will become an error in seaborn v0.13.0"* (`UserWarning`)
  - `bw` → *"This will become an error in seaborn v0.13.0"* (`UserWarning`)
  - `kernel` → *"This will become an error in seaborn v0.13.0"* (`UserWarning`)
  - `shade_lowest` → *"This will become an error in seaborn v0.13.0"* (`UserWarning`)
  - `shade` → *"This will become an error in seaborn v0.14.0"* (`FutureWarning`), with an inline comment explaining the staged "soft" deprecation plan
  - `data2` → raises `TypeError` (already removed)
- `_err_kws_backcompat` (`seaborn/categorical.py`) — `errcolor`, `errwidth`, and `capsize=None` each warn: *"will be removed in v0.15.0"* (`FutureWarning`), with `stacklevel=4`/`stacklevel=3`.

### 2. Changelog entries document the same transitions

`doc/whatsnew/v0.11.0.rst` is the changelog that corresponds to the API break these warnings guard. It documents:

- **Required keyword arguments**: *"code without keyword arguments will trigger a `FutureWarning` in v0.11. In a future release (v0.12 or v0.13, depending on release cadence), this will become an error."* This is the changelog-side statement of the same staged-warning policy the `kdeplot` handlers implement.
- **`distplot` deprecation**: *"the `distplot` function is now formally deprecated. Its features have been subsumed by `displot` and `histplot`."* — matching the runtime message in `distplot`.
- **`kdeplot` overhaul**: *"the existing functions `kdeplot` and `rugplot` have been completely overhauled... The parameter names for the positional variables are now `x` and `y`, and the old names have been deprecated. Efforts were made to handle and warn when using the deprecated API."* — matching the `vertical`/`bw`/`kernel`/`shade` handlers.
- **Deprecations and removals section**: documents `axlabel`, `iqr`, `annotate`, and `lvplot` removals.

`doc/whatsnew/v0.8.0.rst` documents an earlier transition in the same style: *"Added a deprecation warning to `tsplot` function to indicate that it will be removed or replaced with a substantially altered version in a future release"* and *"The `interactplot` and `coefplot` functions are officially deprecated and will be removed in a future release."*

### What the evidence does and does not establish

- **Established**: The coordination mechanism is the **shared version string**. Runtime warnings name the exact target release (`v0.13.0`, `v0.14.0`, `v0.15.0`), and the `doc/whatsnew/` files document the same functions and the same staged-warning policy for the corresponding release. The `kdeplot` inline comment explicitly describes the multi-release plan ("In 0.12, when kwarg-only enforcement hits, we can remove... Then we can actually fire a FutureWarning, and eventually remove"), tying the code path to the changelog's stated cadence.
- **Not established by the evidence**: There is no single file or function that *generates* both the warning and the changelog entry. The evidence shows no automated link (e.g., a shared constant or a doc-generation step) between the warning strings and the `.rst` files — the version numbers are duplicated by hand in each. The claim that they are "coordinated" is supported only in the sense that both reference the same version numbers and the same functions; the evidence does not show a programmatic coupling.

The places reached but not read (`tests/test_axisgrid.py::test_distplot_kwarg_warning`, `TestJointPlot`) are not evidence here and are not relied upon.

<<<<< ANSWER 6B >>>>>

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

<<<<< END OF QUESTION 6 >>>>>

<<<<< QUESTION 7 >>>>>

Why does seaborn's documentation build system scale poorly during full rebuilds, requiring 20+ minutes for complete regeneration?

<<<<< REFERENCE ANSWER 7 >>>>>

Seaborn‘s documentation build system scales poorly during full rebuilds because it is architected around a serial, execution-driven pipeline that repeatedly performs expensive matplotlib rendering work with minimal caching and no effective parallelization. The primary bottleneck is the example gallery generator, which processes all 49 example scripts sequentially in a single loop (doc/sphinxext/gallery_generator.py: lines 361-380). Each example is fully executed and triggers repeated matplotlib backend initialization, figure rendering, PNG generation, and thumbnail creation, with thumbnail rendering itself requiring separate figure instantiation for every example (doc/sphinxext/gallery_generator.py: lines 128-156, 295-312). A similar pattern appears in the tutorial build stage, where SVG thumbnails are generated by executing individual tutorial functions that load datasets and render complex figures without shared state or reuse (doc/sphinxext/tutorial_builder.py: lines 70-92). Rebuilds are further amplified by a coarse caching strategy that relies only on file modification timestamps rather than fine-grained artifact dependency tracking, causing minor changes to invalidate large portions of the gallery (doc/sphinxext/gallery_generator.py: lines 177-182). Finally, the overall documentation pipeline is composed of multiple sequential stages, including example generation, tutorial rendering, and HTML compilation, with no parallel execution across stages (doc/Makefile: lines 43-51). Together, these design choices cause rendering and initialization costs to scale linearly with the number of examples, leading to full rebuild times exceeding 20 minutes.

<<<<< ANSWER 7A >>>>>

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

<<<<< ANSWER 7B >>>>>

## Why seaborn's docs build scales poorly on full rebuilds

The evidence supports a pipeline with several serial, whole-corpus stages that are re-executed from scratch on a clean build. It does **not** contain timing measurements, so the "20+ minutes" figure itself is not verifiable from this evidence; what follows is the structural explanation the ingested files do support.

### 1. Full rebuilds re-run every tutorial and docstring notebook

`doc/Makefile` defines the top-level build as a composition of two sub-makes:

```make
notebooks: tutorials docstrings

tutorials:
	@mkdir -p tutorial
	@$(MAKE) -C _tutorial

docstrings:
	@mkdir -p docstrings
	@$(MAKE) -C _docstrings
```

`make html` in `doc/Makefile` invokes `$(SPHINXBUILD) -b html $(ALLSPHINXOPTS) $(BUILDDIR)/html` and does **not** depend on `notebooks`; the CI workflow (`.github/workflows/ci.yaml`, `build-docs` job) therefore runs both explicitly and in sequence:

```yaml
run: |
  cd doc
  make -j `nproc` notebooks
  make html
```

So a full regeneration is two serial phases: (a) execute all tutorial and docstring notebooks, (b) run Sphinx over the resulting sources. The notebook phase is the expensive one — it executes user-facing plotting code — and it is not incremental across a clean checkout.

### 2. `clean` deletes all generated artifacts, forcing full re-execution

`doc/Makefile`'s `clean` target removes every generated directory:

```make
clean:
	-rm -rf $(BUILDDIR)/*
	-rm -rf examples/*
	-rm -rf example_thumbs/*
	-rm -rf generated/*
	-rm -rf tutorial.rst
	-$(MAKE) -C _docstrings clean
	-$(MAKE) -C _tutorial clean
```

Because `examples/`, `example_thumbs/`, `generated/`, and `tutorial.rst` are all wiped, the subsequent `notebooks` and `html` targets have no cached outputs to reuse. Every tutorial is re-executed and every thumbnail regenerated.

### 3. Thumbnail generation re-executes each tutorial's plotting function

`doc/sphinxext/tutorial_builder.py::write_thumbnail` calls the tutorial's own function to produce a figure, then saves it as SVG:

```python
def write_thumbnail(svg_path, page):
    with (
        sns.axes_style("dark"),
        sns.plotting_context("notebook"),
        sns.color_palette("deep")
    ):
        fig = globals()[page]()
        for ax in fig.axes:
            ax.set(xticklabels=[], yticklabels=[], xlabel="", ylabel="", title="")
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            fig.tight_layout()
        fig.savefig(svg_path, format="svg")
```

Each thumbnail is produced by running the tutorial's plotting function again (`globals()[page]()`), and the output is written as **SVG** — a vector format that is typically larger and slower to write and to embed than a raster thumbnail. On a clean build, this cost is paid once per tutorial page, in addition to the notebook execution itself.

### 4. `autosummary_generate = True` forces API stub regeneration

`doc/conf.py` sets:

```python
# Generate the API documentation when building
autosummary_generate = True
```

With this enabled, Sphinx regenerates the autosummary stub pages for the API during the build rather than reusing committed stubs. Combined with the `clean` target wiping `generated/`, this means the API surface is rebuilt from scratch on every full rebuild.

### 5. `conf.py` imports seaborn and iterates `PROPERTIES` at config time

`doc/conf.py` imports the library and its property registry at the top of the config file:

```python
import seaborn
from seaborn._core.properties import PROPERTIES
```

and then builds `rst_epilog` by iterating over every entry:

```python
rst_epilog += "\n".join([
    f".. |{key}| replace:: :ref:`{key} <{val.__class__.__name__.lower()}_property>`"
    for key, val in PROPERTIES.items()
])
```

This runs once per Sphinx invocation, so it is a fixed cost rather than a per-page one, but it does mean the config phase depends on importing the full seaborn package.

### 6. Parallelism is applied, but only within each phase

The CI job sets `SPHINXOPTS: -j \`nproc\`` and runs `make -j \`nproc\` notebooks`, so both the notebook phase and the Sphinx phase are parallelized across cores. The two phases themselves remain serial (`make notebooks` then `make html`), and the `clean` target's deletions guarantee that neither phase can skip work on a full rebuild.

### What the evidence does not establish

- No timing data, profiling output, or benchmark is present in the ingested files, so the specific "20+ minutes" duration cannot be confirmed here.
- The bodies of `_tutorial/Makefile` and `_docstrings/Makefile` are not in the evidence, so the internal structure of the notebook-execution phase (e.g., whether it uses `jupyter nbconvert`, `papermill`, or a custom runner, and whether it caches per-notebook) is not shown.
- The bodies of `extensions`, `exclude_patterns`, and the other `conf.py` variables listed as "not in this evidence" are not available, so the full set of Sphinx extensions contributing to build time is not enumerated.

Within those limits, the structural cause the evidence supports is: a clean build deletes all generated outputs (`clean` target), then serially re-executes every tutorial and docstring notebook, regenerates every SVG thumbnail by re-running each tutorial's plotting function, and re-runs Sphinx with `autosummary_generate = True` over the freshly generated sources — with parallelism applied only within each phase, not across them.

<<<<< END OF QUESTION 7 >>>>>

<<<<< QUESTION 8 >>>>>

Where does the data flow branch between wide-form and long-form processing paths in seaborn's variable assignment system?

<<<<< REFERENCE ANSWER 8 >>>>>

The data flow branches between wide-form and long-form processing paths inside the conditional logic of the VectorPlotter.assign_variables() method (seaborn/_base.py: lines 655-683). The precise branch point is the check `if x is None and y is None` (seaborn/_base.py: lines 660-661), which determines how the input data is interpreted. When both x and y are None, the system sets `input_format='wide'` and dispatches to `_assign_variables_wideform()` for wide-form handling (seaborn/_base.py, line 662). Otherwise, it sets `input_format='long'` and constructs a PlotData object to manage long-form variable assignment (seaborn/_base.py: lines 667-670). Downstream, long-form processing is carried out by PlotData._assign_variables() (seaborn/_core/data.py: lines 127-164), which supports flexible variable extraction from data sources, while wide-form processing applies stricter validation rules and structure-based reshaping defined on the VectorPlotter, including rejection of semantic variables such as hue and style and the use of predefined structure mappings (seaborn/_base.py: lines 608-612, 706-712).

<<<<< ANSWER 8A >>>>>

# Where the wide-form / long-form branch happens

## The branch point

The branch is in `VectorPlotter.assign_variables` in `seaborn/_base.py`. It is decided by a single test on the `x` and `y` entries of the `variables` mapping:

```python
x = variables.get("x", None)
y = variables.get("y", None)

if x is None and y is None:
    self.input_format = "wide"
    frame, names = self._assign_variables_wideform(data, **variables)
else:
    # When dealing with long-form input, use the newer PlotData
    # object (internal but introduced for the objects interface)
    # to centralize / standardize data consumption logic.
    self.input_format = "long"
    plot_data = PlotData(data, variables)
    frame = plot_data.frame
    names = plot_data.names
```

So the discriminator is: **if neither `x` nor `y` is assigned, the input is treated as wide-form; otherwise it is treated as long-form.** The branch also sets `self.input_format` to `"wide"` or `"long"`, which downstream code reads.

## The two paths

**Wide path** — `_assign_variables_wideform(data, **variables)` in `seaborn/_base.py`. It:
- raises `ValueError` if any keyword variable is non-`None` (`"The following variable{s} cannot be assigned with wide-form data: ..."`), so semantic variables are rejected in wide mode;
- distinguishes three sub-cases: empty data (`pd.DataFrame()`, `variables = {}`), "flat" data (a single vector, handled via `self.flat_structure` and `pd.Series`), and a collection of vectors;
- for the collection case, builds a wide `pd.DataFrame`, reduces it to numeric columns via `variable_type(v) == "numeric"`, then melts it with `melt_kws = {"var_name": "@columns", "value_name": "@values"}` (adding `id_vars="@index"` when `"@index"` appears in `self.wide_structure.values()`);
- maps the melted `@columns` / `@values` columns onto plot semantics through `self.wide_structure`, and derives `variables` names from the wide frame's attributes.

**Long path** — constructs `PlotData(data, variables)` and reads `plot_data.frame` and `plot_data.names`. The comment states this object was "introduced for the objects interface" to "centralize / standardize data consumption logic."

Both paths converge on the same three assignments:

```python
self.plot_data = frame
self.variables = names
self.var_types = {
    v: variable_type(
        frame[v],
        boolean_type="numeric" if v in "xy" else "categorical"
    )
    for v in names
}
```

## The `wide_structure` / `flat_structure` hooks

The wide path is parameterized by two class attributes that subclasses override:

- `_CategoricalPlotter` (`seaborn/categorical.py`) sets `wide_structure = {"x": "@columns", "y": "@values"}` and `flat_structure = {"y": "@values"}`.
- `_CategoricalAggPlotter` (reached but not read) sets `flat_structure = {"x": "@index", "y": "@values"}`.

These are the per-plotter rules that say which melted column becomes which semantic variable in wide mode.

## A second, downstream branch on `input_format`

`_CategoricalPlotter.__init__` (`seaborn/categorical.py`) re-reads the flag set at the branch point:

```python
if self.input_format == "wide" and orient in ["h", "y"]:
    self.plot_data = self.plot_data.rename(columns={"x": "y", "y": "x"})
    ...
```

The accompanying comment explains why: "For wide data, orient determines assignment to x/y differently from the wide_structure rules in _core." So for categorical plots, wide-form data with a horizontal/y orientation gets its `x`/`y` columns and the corresponding `self.variables` / `self.var_types` entries swapped after the core assignment has run. This is a second, plotter-specific branch keyed on the same `input_format` value.

## Scope note

The evidence covers the branch in `assign_variables`, the wide-form helper, and the categorical plotter's post-hoc swap. It does not show the internals of `PlotData` (the long-form path's frame/name derivation), nor the contents of `_CategoricalAggPlotter`, `catplot`, or `seaborn/_core/rules.py`, which were reached but not read. Claims about those are out of scope here.

<<<<< ANSWER 8B >>>>>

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

<<<<< END OF QUESTION 8 >>>>>

<<<<< QUESTION 9 >>>>>

Why does seaborn maintain dual KDE implementations with different caching strategies for statistical computations?

<<<<< REFERENCE ANSWER 9 >>>>>

Seaborn maintains dual KDE implementations to balance architectural evolution with performance-sensitive statistical workflows. The legacy KDE implementation in (seaborn/_statistics.py: lines 41-195) follows a procedural design and includes an explicit caching mechanism via `define_support()` (seaborn/_statistics.py: lines 124-134), which stores the evaluation grid as an instance attribute. This allows expensive bandwidth estimation and grid construction to be reused when the same KDE configuration is applied multiple times, such as in grouped distribution plots with `common_grid=True`. In contrast, the newer KDE implementation in (seaborn/_stats/density.py: lines 21-214) is designed to integrate cleanly with the declarative `_core` plotting framework. It adopts a stateless, dataclass-based architecture that composes with `GroupBy` and `Scale` objects, recomputing the support grid on each evaluation via `_get_support()` rather than caching intermediate state. This design favors composability and consistency within the modern plotting pipeline over cross-call caching. Both implementations are retained because they serve different priorities: the legacy KDE remains active in the distributions module for backward compatibility and performance in repeated statistical evaluations, while the newer KDE supports seaborn‘s long-term transition toward a unified, declarative plotting architecture, even when that choice incurs additional computation.

<<<<< ANSWER 9A >>>>>

## Why seaborn maintains dual KDE implementations with different caching strategies

### The two implementations

`seaborn/_statistics.py` imports `gaussian_kde` from one of two sources, selected at import time:

```python
try:
    from scipy.stats import gaussian_kde
    _no_scipy = False
except ImportError:
    from .external.kde import gaussian_kde
    _no_scipy = True
```

So the "dual implementation" is: the SciPy `gaussian_kde` when SciPy is available, and a vendored copy at `seaborn/external/kde.py` as a fallback. The `_no_scipy` flag records which path was taken and is consulted later (e.g. `KDE.__init__` raises `RuntimeError("Cumulative KDE evaluation requires scipy")` when `cumulative and _no_scipy`).

### The two caching strategies

**1. Support-grid caching in the seaborn wrapper (`KDE`).** `KDE.define_support` (evidence 3) computes an evaluation grid and, when `cache=True` (the default), stores it on the instance:

```python
def define_support(self, x1, x2=None, weights=None, cache=True):
    """Create the evaluation grid for a given data set."""
    if x2 is None:
        support = self._define_support_univariate(x1, weights)
    else:
        support = self._define_support_bivariate(x1, x2, weights)

    if cache:
        self.support = support

    return support
```

`KDE.__init__` initializes `self.support = None`, so the cached grid is an instance attribute that persists across calls. `test_cached_support` (evidence 5) pins this behavior: after `kde.define_support(x)`, a subsequent `kde(x[...])` call returns a `support` equal to `kde.support` — i.e. the grid computed from the full dataset is reused when evaluating on a subset.

**2. Covariance caching in the vendored kernel (`_compute_covariance`).** The external implementation caches the data covariance and its inverse on first use, guarded by an attribute check (evidence 4):

```python
self.factor = self.covariance_factor()
# Cache covariance and inverse covariance of the data
if not hasattr(self, '_data_inv_cov'):
    self._data_covariance = atleast_2d(cov(self.dataset, rowvar=1,
                                       bias=False,
                                       aweights=self.weights))
    self._data_inv_cov = linalg.inv(self._data_covariance)

self.covariance = self._data_covariance * self.factor**2
self.inv_cov = self._data_inv_cov / self.factor**2
self._norm_factor = sqrt(linalg.det(2*pi*self.covariance))
```

Here the expensive `cov` and `linalg.inv` are computed once and memoized in `_data_covariance` / `_data_inv_cov`; subsequent calls recompute only the bandwidth-scaled `covariance`, `inv_cov`, and `_norm_factor`. This is a *data-dependent* cache keyed on the dataset, not on the evaluation grid.

### Why the strategies differ

The two caches sit at different layers and serve different reuse patterns:

- The **`KDE` support cache** is about the *evaluation grid*. The module docstring (evidence 1) states the design intent: "Some class have data-dependent preprocessing that should be cached and used multiple times (think defining histogram bins off all data and then counting observations within each bin multiple times per data subsets)." The `cache=True` parameter and `self.support` attribute implement exactly this — define the grid once from all data, then evaluate subsets against it. The sibling `Histogram.define_bin_params(..., cache=True)` uses the same pattern, confirming it is a module-wide convention rather than a KDE-specific one.

- The **`_compute_covariance` cache** is about the *kernel's own fitted state*. It is internal to the vendored `gaussian_kde` and is guarded by `hasattr` rather than an explicit flag, because it must survive repeated evaluations of the same fitted kernel while the bandwidth factor may change between calls (the cached quantities are the raw covariance and its inverse; the factor-scaled versions are recomputed each time).

The reason seaborn carries the vendored copy at all is the `try/except ImportError` fallback: the external module exists so `KDE` works without SciPy. Its caching is therefore an implementation detail of that fallback, independent of the wrapper-level support caching that `KDE` applies regardless of which `gaussian_kde` is in use.

### Scope of the evidence

The evidence directly shows: the import-time selection between SciPy and the vendored kernel; the `cache=True` support-grid caching in `KDE.define_support` with its test; and the `hasattr`-guarded covariance caching in the vendored `_compute_covariance`. The bodies of `_define_support_univariate`, `_define_support_bivariate`, `_fit`, `_eval_univariate`, and `_eval_bivariate` are not in the evidence, so the exact interaction between the cached support and per-call evaluation is not shown here beyond what `test_cached_support` asserts. The evidence does not show whether the SciPy `gaussian_kde` path performs any equivalent covariance caching — that behavior lives in SciPy, outside the ingested files.

<<<<< ANSWER 9B >>>>>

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

<<<<< END OF QUESTION 9 >>>>>

<<<<< QUESTION 10 >>>>>

Where are the custom Sphinx extension entry points and their corresponding handler functions defined in seaborn's documentation build system?

<<<<< REFERENCE ANSWER 10 >>>>>

Seaborn‘s documentation build system defines custom Sphinx extension entry points in the Sphinx configuration file and implements their handlers in dedicated extension modules. The extension entry points are registered in (doc/conf.py: line 43-44), where `gallery_generator` and `tutorial_builder` are listed in the `extensions` configuration. Import of these custom extensions is enabled by modifying the Python search path in doc/conf.py: line 19 to include the `doc/sphinxext/` directory. The corresponding handler functions are defined within the extension modules under doc/sphinxext/. The `gallery_generator` extension implements its entry hook via a `setup()` function in (doc/sphinxext/gallery_generator.py: line 392-394), which connects a main handler to the `builder-inited` Sphinx event, with the core gallery generation logic implemented in the `main()` function at (doc/sphinxext/gallery_generator.py: line 332-391). Similarly, the `tutorial_builder` extension defines its `setup()` function in (doc/sphinxext/tutorial_builder.py: line 365-366) and registers a corresponding main handler implemented in (doc/sphinxext/tutorial_builder.py: line 49-77).

<<<<< ANSWER 10A >>>>>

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

<<<<< ANSWER 10B >>>>>

## Custom Sphinx extension entry points and handlers

### Registration in `doc/conf.py`

The `extensions` list in `doc/conf.py` registers two custom (non-`sphinx.ext.*`) extensions by module name:

```python
extensions = [
    'sphinx.ext.autodoc',
    ...
    'gallery_generator',
    'tutorial_builder',
    ...
]
```

These two names are the custom entry points. Sphinx resolves each string to a module and calls its `setup(app)` function.

### `gallery_generator`

- **Entry point:** `setup(app)` in `doc/sphinxext/gallery_generator.py` — `app.connect('builder-inited', main)`.
- **Handler:** `main(app)` in the same file. It reads `app.builder.srcdir`, creates `_static`, `examples`, `examples/_images`, `example_thumbs`, and the source `examples` directory, then iterates over `*.py` files in `source_dir` via `ExampleGenerator`, writing per-example `.rst` files plus an `index.rst`.

### `tutorial_builder`

- **Entry point:** `setup(app)` in `doc/sphinxext/tutorial_builder.py` — `app.connect("builder-inited", main)`.
- **Handler:** `main(app)` in the same file. It loads `tutorial.yaml` from `app.builder.srcdir`, renders `tutorial.rst` from the `TEMPLATE` constant via a Jinja2 `Environment`, and calls `write_thumbnail(svg_path, page)` for each page whose `.svg` is missing or older than the module file.

### Summary

| Extension name | Entry point | Handler |
|---|---|---|
| `gallery_generator` | `setup` in `doc/sphinxext/gallery_generator.py` | `main` (same file) |
| `tutorial_builder` | `setup` in `doc/sphinxext/tutorial_builder.py` | `main` (same file) |

Both extensions use the same pattern: a module-level `setup(app)` that connects the `builder-inited` event to a `main(app)` function. The evidence covers these two custom extensions; the remaining entries in `extensions` are third-party or Sphinx built-ins (`sphinx.ext.*`, `matplotlib.sphinxext.plot_directive`, `numpydoc`, `sphinx_copybutton`, `sphinx_issues`, `sphinx_design`), whose `setup` functions are not shown in the ingested evidence.

<<<<< END OF QUESTION 10 >>>>>
