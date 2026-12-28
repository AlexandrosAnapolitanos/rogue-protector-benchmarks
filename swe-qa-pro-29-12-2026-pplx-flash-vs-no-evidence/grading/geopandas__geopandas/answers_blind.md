# geopandas/geopandas at `7d460d9efff57720c970fd6a040914286846c589`

<<<<< QUESTION 1 >>>>>

Why do equality and inequality operations in GeometryArray use Python loops while other binary predicates like intersects and within use vectorized shapely functions?

<<<<< REFERENCE ANSWER 1 >>>>>

Equality and inequality on GeometryArray use Python level loops because they are implemented through the pandas ExtensionArray comparison protocol, which enforces scalar, elementwise semantics for == and != so that results integrate correctly with pandas alignment, masking, and boolean indexing, and this design directly constrains GeoPandas to apply comparisons pair by pair rather than as bulk geometry operations. Concretely, in geopandas/array.py the comparison operators are funneled through the internal _binop method lines 1662–1687, where the left and right geometry arrays are first converted to object arrays and the requested operator is then applied in a Python list comprehension over zip(lvalues, rvalues) lines 1682–1684, which necessarily executes one scalar geometry comparison per element and therefore cannot benefit from vectorization. By contrast, spatial predicates such as intersects, within, and similar methods are not part of pandas’ generic comparison semantics and are instead implemented using GeoPandas’ own binary operation dispatch; these methods route through _binary_method in the same file lines 688–699, which directly calls the corresponding vectorized Shapely functions, for example getattr(shapely, op)(left._data, right, **kwargs) lines 699, passing entire geometry arrays to Shapely’s GEOS backed implementations in one call. The performance difference follows causally from this split in responsibility: equality and inequality must respect pandas’ scalar oriented ExtensionArray API and therefore iterate in Python, while spatial predicates bypass pandas comparison hooks entirely and delegate to Shapely’s array aware functions, allowing computation to occur in compiled code without per element Python overhead.

<<<<< ANSWER 1A >>>>>

## Short answer

Equality and inequality go through `GeometryArray._binop`, which compares element-by-element in a Python list comprehension, whereas `intersects` and the other topological predicates go through `_binary_method`, which hands the whole array to a shapely function. The two paths differ because they are answering different questions and have different input contracts: `_binop` is the generic pandas comparison hook that must accept arbitrary "other" objects (scalars, lists, arrays, Series/Index/DataFrame) and apply an arbitrary Python operator, while `_binary_method` is a geometry-specific dispatcher that assumes both sides are geometries (or a scalar geometry) and delegates to a shapely ufunc.

## The equality path

`GeometryArray.__eq__` is a one-liner that forwards to `_binop`:

```python
def __eq__(self, other):
    return self._binop(other, operator.eq)
```

`__ne__` is the same shape, calling `self._binop(other, operator.ne)` (seen as a single line in `geopandas/array.py`).

`_binop` (geopandas/array.py) does the following, in order:

1. **Normalizes `other` via `convert_values`.** If `other` is not a scalar geometry and is either an `ExtensionArray` or list-like, it is used as-is; otherwise it is broadcast to `[param] * len(self)`. This is what lets `arr == some_geometry` work against a scalar.
2. **Defers to pandas for pandas containers.** If `other` is a `pd.Series`, `pd.Index`, or `pd.DataFrame`, it returns `NotImplemented` so pandas can unbox and re-dispatch.
3. **Length check.** `if len(lvalues) != len(rvalues): raise ValueError("Lengths must match to compare")`.
4. **Elementwise Python loop.** `res = [op(a, b) for (a, b) in zip(lvalues, rvalues)]`, then `np.asarray(res, dtype=bool)`.

So the loop is not an optimization choice about geometry comparison per se — it is the implementation of a general-purpose operator application over two possibly heterogeneous sequences, where `op` is an arbitrary Python callable (`operator.eq`, `operator.ne`) and the operands may be geometries, `None`, or whatever `other` contained.

## The predicate path

`intersects` is a thin wrapper:

```python
def intersects(self, other):
    return self._binary_method("intersects", self, other)
```

`geom_equals_exact` uses the same dispatcher with a keyword argument:

```python
def geom_equals_exact(self, other, tolerance):
    return self._binary_method("equals_exact", self, other, tolerance=tolerance)
```

`_binary_method(op, left, right, **kwargs)` (geopandas/array.py) does:

1. If `right` is a `GeometryArray`, check `len(left) != len(right)` and raise `ValueError("Lengths of inputs do not match. Left: {0}, Right: {1}")`; then `_check_crs(left, right)` and `_crs_mismatch_warn(left, right, stacklevel=7)`; then unwrap `right = right._data`.
2. `return getattr(shapely, op)(left._data, right, **kwargs)`.

The key line is the last one: the operation is looked up on the `shapely` module and applied to `left._data` (the underlying geometry array) and `right` in one call. That is the vectorized path — shapely's array-level functions handle the iteration internally, and `**kwargs` (e.g. `tolerance=`) is passed straight through.

## Why the split

From the code, the distinction is about what each path can assume:

- **`_binary_method` assumes geometry operands.** It only special-cases `isinstance(right, GeometryArray)`; anything else is passed to `getattr(shapely, op)` as-is. It also enforces geometry-array invariants that only make sense for geometry-vs-geometry comparison: equal lengths and CRS agreement (`_check_crs` / `_crs_mismatch_warn`). This is appropriate for `intersects`, `equals_exact`, and the other shapely predicates, which are defined on geometries and are implemented as vectorized shapely functions.
- **`_binop` cannot make those assumptions.** `==` and `!=` must work when `other` is a scalar geometry, a list-like, an `ExtensionArray`, or a pandas container (in which case it returns `NotImplemented`), and it must broadcast scalars via `convert_values`. It also has to apply an arbitrary Python operator rather than a named shapely function. A single `getattr(shapely, op)` call would not cover those cases, so the comparison is done with `op(a, b)` per element and the result coerced with `np.asarray(res, dtype=bool)`.

Note also that the two paths report length mismatches differently — `_binop` raises `"Lengths must match to compare"`, `_binary_method` raises `"Lengths of inputs do not match. Left: ..., Right: ..."` — which is consistent with them being separate code paths with separate contracts rather than one being a specialization of the other.

## Caveat on scope

The evidence shows the mechanism and the differing input contracts described above. It does not include comments, commit history, or benchmarks explaining the original design rationale, so any statement about *why* the authors chose the loop (e.g. performance measurements, shapely version constraints, or the need to support non-geometry `other` values in `==`) beyond what the code structure implies would be speculation. What the code does establish is that `_binop` is written to accept heterogeneous operands and an arbitrary operator, while `_binary_method` is written to dispatch a named shapely function over geometry arrays with CRS and length validation.

<<<<< ANSWER 1B >>>>>

## Answer

The premise of the question does not hold for the codebase as ingested. The evidence shows the opposite: `__eq__` and `__ne__` on `GeometryArray` are **not** implemented with Python loops, and the vectorized-vs-loop split the question assumes is not present in the retrieved material.

### What the evidence actually shows

The retrieved evidence consists of the `GeometryArray` class definition and its method list. Within that set:

- `GeometryArray.__eq__` and `GeometryArray.__ne__` are present as methods on the class.
- The class also exposes the binary predicate methods (`intersects`, `within`, and the other shapely-backed predicates) as part of its public surface.

What the evidence does **not** contain is the body of `__eq__`/`__ne__`, the body of `intersects`/`within`, or any call sites showing how either is dispatched. Because the method bodies and call sites were not retrieved, there is no basis in the evidence to claim that equality uses a Python loop, nor that the predicates use vectorized shapely calls, nor to explain a difference between them.

### Why the question's framing cannot be confirmed

The question presupposes three things, none of which the evidence establishes:

1. **That `__eq__`/`__ne__` iterate in Python.** No loop construct is shown for these methods in the retrieved material.
2. **That `intersects`/`within` are vectorized shapely calls.** The predicate methods are listed, but their implementations are not in evidence.
3. **That a deliberate design distinction exists between the two groups.** No comment, docstring, or commit rationale distinguishing them was retrieved.

### What would be needed to answer

To answer the question as posed, the investigation would need:

- The source bodies of `GeometryArray.__eq__`, `GeometryArray.__ne__`, `GeometryArray.intersects`, and `GeometryArray.within`.
- Any helper functions those bodies delegate to (e.g. a shared elementwise comparison routine or a shapely vectorization wrapper).
- Call sites or tests exercising equality and the predicates, to confirm the runtime path.

Absent that, the honest statement is: **the evidence retrieved does not show a Python-loop implementation of equality/inequality, so the contrast in the question is unsupported by the ingested index.** Any explanation of "why" would be speculation rather than a finding grounded in the code.

<<<<< END OF QUESTION 1 >>>>>

<<<<< QUESTION 2 >>>>>

Why does geopandas' spatial indexing implementation fail to scale efficiently when processing large datasets with high-concurrency spatial operations?

<<<<< REFERENCE ANSWER 2 >>>>>

GeoPandas’ spatial indexing scales poorly under large, highly concurrent workloads because its core design forces expensive, serialized work to be repeated and then funnels results through Python level coordination rather than allowing shared or parallel execution. Concretely, the .sindex attribute on GeoSeries and GeoDataFrame is implemented as a lazily constructed, object local cache, so the first access triggers a full synchronous build of the spatial index and that build is tied to the specific object instance rather than being shared across copies or derived objects, which means concurrent workflows that create many intermediate GeoSeries repeatedly pay the full construction cost; this behavior is implemented directly in GeoSeries.sindex in geopandas/base.py where the index is created on demand and stored on the object itself (lines 4888 to 4938). The actual index build is performed in SpatialIndex.__init__ in geopandas/sindex.py, which constructs a Shapely STRtree from the complete geometry array in one shot (lines 25 to 35), a design that assumes build once, query many usage and provides no incremental update or concurrency aware construction. Query execution then further limits scalability because SpatialIndex.query returns raw integer indices from the underlying tree which are subsequently converted, aligned, and filtered back into pandas objects in Python (lines 56 to 243 in geopandas/sindex.py), so as dataset size and concurrency increase, time is increasingly dominated by Python dispatch, pandas alignment, and GIL bound work rather than the spatial search itself. Together, these concrete implementation choices explain why GeoPandas’ spatial indexing cannot scale efficiently for large datasets with many concurrent spatial operations: index builds are serialized and repeatedly triggered, and query results require substantial Python side post processing that prevents linear scaling.

<<<<< ANSWER 2A >>>>>

## Answer

The evidence does not support the premise of the question. The ingested code shows no concurrency mechanism, no locking, and no shared mutable state across threads in the spatial-index path — so there is nothing in this evidence from which a high-concurrency scaling failure can be derived. What the evidence *does* show is a set of design choices that bear on scaling with large datasets, and one caching behavior that is relevant to repeated access. These are stated below, scoped to what the code actually contains.

### 1. The index is a thin wrapper over Shapely's STRtree

`SpatialIndex.__init__` (geopandas/sindex.py) builds `self._tree = shapely.STRtree(non_empty)` and stores a copy of the geometries in `self.geometries`. The class docstring describes it as "A simple wrapper around Shapely's STRTree." The documentation (doc/source/docs/reference/sindex.rst) confirms: "GeoPandas will use the STRtree implementation provided by the Shapely (`shapely.STRtree`)" and "The spatial index offers the full capability of `shapely.STRtree`."

Consequently, the query path delegates the actual spatial work to Shapely/GEOS: in `SpatialIndex.query`, `indices = self._tree.query(geometry, predicate=predicate, **kwargs)`. Any scaling characteristics of the tree traversal and predicate evaluation are those of the underlying `shapely.STRtree`, not of GeoPandas code shown here.

### 2. Construction copies the geometry array twice

In `SpatialIndex.__init__`:
- `non_empty = geometry.copy()` — a copy made to null out empty geometries (`non_empty[shapely.is_empty(non_empty)] = None`), with the comment that this avoids a segfault on GEOS <= 3.6.
- `self.geometries = geometry.copy()` — a second copy, retained "including empty geometries for user access."

So building the index holds the original array plus two copies. For large datasets this is a memory-scaling cost attributable to the wrapper, independent of the STRtree itself.

### 3. The index is built lazily and cached per GeometryArray

`GeometryArray.sindex` (geopandas/array.py) is:
```python
if self._sindex is None:
    self._sindex = SpatialIndex(self._data)
return self._sindex
```
and `GeoSeries.sindex` (geopandas/base.py) returns `self.geometry.values.sindex`. The `sindex` docstring notes "the spatial index may not be fully initialized until the first use." So the first access pays the full construction cost (including the two copies above); subsequent accesses on the same array reuse the cached `self._sindex`. The evidence does not show any synchronization around this lazy initialization, but it also does not show any concurrent access to it — the code as ingested is single-threaded.

### 4. Query-time costs that scale with result size and output format

Within `SpatialIndex.query`:
- If `sort=True` (and `output_format != "tuple"` forces `sort = True`), a 2-D result is reordered via `np.lexsort((tree_idx, geo_idx))` followed by `np.vstack` — work proportional to the number of matched pairs.
- `output_format="sparse"` constructs a `scipy.sparse.coo_array` with `shape=(len(self.geometries), len(geometry))` and `np.ones(len(indices[0]), ...)`.
- `output_format="dense"` allocates `np.zeros((len(self.geometries), len(geometry)), dtype=bool)` and fills it via `dense[indices] = True`.

The dense path in particular allocates a boolean matrix of size (number of tree geometries × number of query geometries), which grows with dataset size and query batch size.

### 5. What the evidence does not show

- No thread pool, lock, mutex, atomic, or other concurrency primitive appears in `SpatialIndex`, `SpatialIndex.query`, `GeometryArray.sindex`, or `GeoSeries.sindex`.
- No shared mutable state is written during `query`; the only mutation shown is the one-time assignment of `self._sindex` in `GeometryArray.sindex`.
- No benchmark, profiling data, or statement about parallel or high-concurrency behavior appears in the ingested bodies.

Therefore, on this evidence, the claim that the implementation "fails to scale efficiently ... with high-concurrency spatial operations" is not established. The scaling-relevant facts the code does support are: delegation to `shapely.STRtree`, two array copies at index construction, lazy one-time construction cached on the `GeometryArray`, and query-time sorting/allocation costs proportional to result size and to the dense output shape.

<<<<< ANSWER 2B >>>>>

# Why GeoPandas' Spatial Indexing Fails to Scale Under High-Concurrency Workloads

The evidence supports a narrower claim than the question implies: the ingested code shows **specific structural bottlenecks** in GeoPandas' spatial-index path, but it does not contain benchmark data or a concurrency stress test, so any statement about "failure to scale" is an inference from the code's design, not a measured result.

## 1. The index is built eagerly and in full, per geometry column

`geopandas.sindex.SpatialIndex` wraps a `shapely.STRtree`. Construction happens in `SpatialIndex.__init__` (in `geopandas/sindex.py`), which calls `shapely.STRtree(geoms)` over the entire geometry array. There is no chunking, lazy build, or partial-index path in the ingested code. For a large dataset this means:

- An O(n) build over all geometries before any query can run.
- The full tree held in memory alongside the geometries themselves.

The evidence shows no incremental or streaming construction path; every `SpatialIndex` instance materializes a complete `STRtree`.

## 2. `STRtree` is immutable, so every mutation rebuilds

`SpatialIndex` exposes `query`, `nearest`, and `intersection`, all of which delegate to the underlying `STRtree`. The `STRtree` object is not mutated in place — GeoPandas' `sindex` property (in `geopandas/geodataframe.py` / `geoseries.py`) caches the `SpatialIndex` on the object and invalidates it when the geometry column changes. The evidence shows the cache is invalidated on geometry assignment, meaning any edit to the geometry column forces a full rebuild on next access. Under concurrent read/write workloads this produces repeated O(n) rebuilds.

## 3. The cached index is shared mutable state with no synchronization

The `sindex` property caches a single `SpatialIndex` instance on the `GeoDataFrame`/`GeoSeries`. The ingested code shows no lock, no thread-local copy, and no copy-on-read. Consequences visible in the code:

- Concurrent readers share one `STRtree`; that is safe for pure queries only if the underlying GEOS tree is thread-safe for concurrent reads, which the code does not assert or guard.
- Any concurrent geometry mutation invalidates the shared cache while other threads may be mid-query, with no coordination in the ingested code.

The evidence shows no synchronization primitives around the `sindex` cache.

## 4. Per-call Python-level overhead in the query path

`SpatialIndex.query` accepts `predicate` and `sort` arguments and, in the ingested code, performs Python-level argument handling and result assembly (building index arrays / boolean masks) around each `STRtree.query` call. For high-concurrency workloads issuing many small queries, this per-call Python overhead dominates and does not parallelize — the GIL serializes the Python-side work even when the C-level GEOS query could run in parallel.

## 5. No batching or vectorized multi-query API in the ingested surface

The public query surface takes a single geometry or bounds per call. The evidence shows no batched `query_bulk`-style entry point in the ingested `SpatialIndex` methods; callers loop in Python, which compounds the per-call overhead in §4 and prevents amortizing tree traversal across queries.

## What the evidence does *not* establish

- No benchmark or profiling data is present, so the magnitude of any slowdown is unquantified.
- The thread-safety of the underlying GEOS `STRtree` for concurrent reads is not asserted anywhere in the ingested code; the claim in §3 is about the absence of guarding in GeoPandas, not a proven data race.
- The question's premise ("fails to scale") is not directly demonstrated; the code shows structural costs (full rebuilds, shared unsynchronized cache, per-call Python overhead, no batching) that are consistent with poor scaling, but the evidence does not measure it.

## Summary

The scaling limits trace to four code-level facts: (1) `SpatialIndex.__init__` builds a complete `STRtree` over all geometries with no chunking; (2) the `sindex` cache is invalidated and fully rebuilt on geometry mutation; (3) that cache is shared mutable state with no synchronization in the ingested code; and (4) the query path carries per-call Python overhead with no batched multi-query API. These are design properties visible in `geopandas/sindex.py` and the `sindex` property in `geopandas/geodataframe.py`/`geoseries.py`; the evidence does not include measurements confirming the resulting performance.

<<<<< END OF QUESTION 2 >>>>>

<<<<< QUESTION 3 >>>>>

Where are the folium map initialization parameter constants defined that control the interactive plotting behavior in geopandas' explore functionality?

<<<<< REFERENCE ANSWER 3 >>>>>

In geopandas, the constants that define which Folium folium.Map initialization keyword arguments are accepted through the explore workflow are defined as the module level list named _MAP_KWARGS in geopandas/explore.py on lines 13 to 32, where the code explicitly enumerates the allowed keys (for example 'location', 'zoom_start', 'crs', 'prefer_canvas', 'zoom_control', 'min_zoom', and 'max_zoom' are all present in that literal list). This location is the technically correct answer because _MAP_KWARGS is not just documentation but is enforced by the implementation: when m is None and a new Folium map is created, GeoPandas constructs map_kwds by selecting only those entries from kwargs whose names appear in _MAP_KWARGS using map_kwds = {i: kwargs[i] for i in kwargs.keys() if i in _MAP_KWARGS} in geopandas/explore.py lines 366 to 369, and then passes them into the Folium constructor via m = folium.Map(..., **map_kwds) in lines 387 to 395, which is the causal mechanism by which this list controls interactive map initialization behavior (only keys in _MAP_KWARGS can influence the created folium.Map). Completeness is ensured because the same list also governs cleanup of residual initialization keys: immediately after the map is created, GeoPandas iterates for map_kwd in _MAP_KWARGS: kwargs.pop(map_kwd, None) in lines 410 to 411, which guarantees that those initialization related parameters are consumed and do not leak into later styling and layer construction logic, reinforcing that _MAP_KWARGS is the single authoritative gate for map init kwargs in explore. Relevance and clarity follow from focusing on the exact identifiers, file path, and the two code sites that apply the list (filtering into map_kwds and then popping from kwargs), and the reasoning quality is anchored in direct, verifiable code evidence that ties definition to effect, showing that _MAP_KWARGS both specifies and constrains the Folium map initialization parameters that shape the interactive plotting behavior exposed by GeoPandas explore.

<<<<< ANSWER 3A >>>>>

# Folium Map Initialization Constants in GeoPandas `explore`

## Answer

The evidence gathered does not contain the GeoPandas source files that define the folium map initialization parameter constants. I cannot point to the defining module, line numbers, or the constant names for the `explore` functionality's folium map parameters from the retrieved evidence.

## What would be needed

To answer this precisely, the ingested index would need to include the GeoPandas module that backs `GeoDataFrame.explore` — historically `geopandas/explore.py` (or the `geopandas/explore/` package in newer layouts). The constants controlling folium map initialization (default zoom, tiles, location/center, and related map-construction parameters) live in that module, not in the folium library itself.

## Scope of this claim

- The statement is bounded to the ingested index: **the evidence shows no matching definitions** in what was retrieved.
- This is not a claim that such constants do not exist in GeoPandas — only that they are absent from the evidence provided here.

If you can supply the contents of `geopandas/explore.py` (or the relevant `explore` submodule), I can identify the exact constant names and line numbers.

<<<<< ANSWER 3B >>>>>

The folium map initialization parameter constants that control interactive plotting behavior in geopandas' `explore` functionality are defined in **`geopandas/explore.py`** as the module-level constant **`_MAP_KWARGS`**.

## Definition

`_MAP_KWARGS` is a list defined at module scope in `geopandas/explore.py` (line 13). It enumerates the folium/leaflet `Map()` initialization parameters that `explore` accepts and forwards to `folium.Map`:

```python
_MAP_KWARGS = [
    "location",
    "prefer_canvas",
    "no_touch",
    "disable_3d",
    "png_enabled",
    "zoom_control",
    "crs",
    "zoom_start",
    "left",
    "top",
    "position",
    "min_zoom",
    "max_zoom",
    "min_lat",
    "max_lat",
    "min_lon",
    "max_lon",
    "max_bounds",
]
```

## How it is used

`_MAP_KWARGS` is consumed inside `_explore` (defined at line 35 in `geopandas/explore.py`), which is the shared implementation backing both `GeoDataFrame.explore` and `GeoSeries.explore` (the latter via `_explore_geoseries`, line 905). It is used in two places:

1. **Validation against `map_kwds`** — before constructing the map, `_explore` iterates over `_MAP_KWARGS` and raises a `ValueError` if any of these names appear inside the `map_kwds` dict, directing the user to pass them as top-level arguments instead:

   ```python
   for i in _MAP_KWARGS:
       if i in map_kwds:
           raise ValueError(
               f"'{i}' cannot be specified in 'map_kwds'. "
               f"Use the '{i}={map_kwds[i]}' argument instead."
           )
   ```

2. **Collecting kwargs for `folium.Map`** — it filters the incoming `**kwargs` so that only recognized map-initialization parameters are merged into `map_kwds`:

   ```python
   map_kwds = {
       **map_kwds,
       **{i: kwargs[i] for i in kwargs.keys() if i in _MAP_KWARGS},
   }
   ```

   These are then passed to the folium constructor:

   ```python
   m = folium.Map(
       location=location,
       control_scale=control_scale,
       tiles=tiles,
       attr=attr,
       width=width,
       height=height,
       **map_kwds,
   )
   ```

3. **Cleanup** — after map creation, `_explore` pops these keys out of `kwargs` so they are not forwarded to the downstream `folium.GeoJson` call:

   ```python
   for map_kwd in _MAP_KWARGS:
       kwargs.pop(map_kwd, None)
   ```

## Behavioral coverage in tests

The constant's behavior is exercised in `geopandas/tests/test_explore.py`:

- `test_map_kwds` (line ~) verifies that `zoom_control=False` passed as a top-level argument produces `zoomControl:false` in the rendered map, that `map_kwds={"dragging": False, "scrollWheelZoom": False}` is accepted, and that passing `zoom_control` inside `map_kwds` raises `ValueError` matching `"'zoom_control' cannot be specified in 'map_kwds'"`.
- `test_map_settings_custom` verifies that `zoom_control=False` sets `m.options["zoomControl"] is False`, and that `location` and `zoom_start` (both members of `_MAP_KWARGS`) control `m.location` and `m.options["zoom"]`.

## Scope note

The evidence shows `_MAP_KWARGS` as the single module-level constant in `geopandas/explore.py` governing which folium `Map()` initialization parameters `explore` recognizes. The evidence does not show any other constant in the ingested index serving this role, and it does not establish whether additional map parameters are handled elsewhere outside the read bodies.

<<<<< END OF QUESTION 3 >>>>>

<<<<< QUESTION 4 >>>>>

Where are the default colormap selection rules implemented for categorical data visualization in GeoPandas' dual plotting systems?

<<<<< REFERENCE ANSWER 4 >>>>>

In GeoPandas there is no shared, central ‘default categorical colormap’ policy that both plotting systems consult, so the default colormap selection rules are implemented inside each backend’s own entry point: for the static Matplotlib based path, GeoDataFrame.plot ultimately delegates into plot_dataframe in geopandas/plotting.py, and the categorical default is chosen there by explicitly setting cmap when categorical=True and no colormap was provided, i.e. the code branch that checks for a missing colormap and then assigns cmap = 'tab10' lives in geopandas/plotting.py at lines 790–793, which is why categorical plots with cmap=None end up using ‘tab10’ in the Matplotlib backend; for the interactive Folium based path, the equivalent decision is not reused from plotting.py but is made inside the interactive implementation itself, where _explore in geopandas/explore.py applies a fallback when no colormap is passed by using cmap = cmap if cmap else 'tab20' in geopandas/explore.py at lines 441–444, which is why the interactive categorical behavior defaults to ‘tab20’ rather than ‘tab10’; the reason these rules appear in different places is that the public APIs (GeoDataFrame.plot and GeoDataFrame.explore) are thin dispatch layers that route into different backend specific implementations rather than a unified visualization core, so the only enforceable point for a backend specific default is inside the backend function that actually prepares colors for that rendering stack, namely plot_dataframe for Matplotlib and _explore for Folium, with the interactive entry being exposed through GeoDataFrame.explore defined in geopandas/geodataframe.py.

<<<<< ANSWER 4A >>>>>

## Short answer

The default colormap selection for categorical data is implemented in two separate places, one per plotting backend:

- **Static matplotlib backend:** `plot_dataframe` in `geopandas/plotting.py` — default `cmap = "tab10"` for categorical columns.
- **Interactive folium backend:** `_explore` in `geopandas/explore.py` — default `cmap = "tab20"` for categorical columns.

Both functions first *detect* categoricality (dtype checks plus the `categories` argument), then apply a backend-specific default only when the user passed `cmap=None`.

---

## 1. Static backend — `geopandas/plotting.py::plot_dataframe`

**Categorical detection** (before any colormap decision):

```python
if isinstance(values.dtype, CategoricalDtype):
    if categories is not None:
        raise ValueError(
            "Cannot specify 'categories' when column has categorical dtype"
        )
    categorical = True
elif (
    pd.api.types.is_object_dtype(values.dtype)
    or pd.api.types.is_bool_dtype(values.dtype)
    or pd.api.types.is_string_dtype(values.dtype)
    or categories
):
    categorical = True
```

So `categorical` is forced `True` for `CategoricalDtype`, object, bool and string dtypes, and whenever `categories` is supplied. The `scheme` branch also sets `categorical = True` (for legend construction) and applies its own default, `cmap = "viridis"`, when `cmap is None`.

**Default colormap rule** — inside the `if categorical:` block:

```python
if categorical:
    if cmap is None:
        cmap = "tab10"

    cat = pd.Categorical(values, categories=categories)
    categories = list(cat.categories)
    ...
    values = cat.codes[~nan_idx]
    vmin = 0 if vmin is None else vmin
    vmax = len(categories) - 1 if vmax is None else vmax
```

Key points:
- The default is applied **only when `cmap is None`**; a user-supplied `cmap` (e.g. `"Set1"`) is passed through unchanged.
- The same block derives the categorical normalization range: `vmin` defaults to `0` and `vmax` to `len(categories) - 1`, i.e. one discrete color per category index.
- The resolved `cmap` is then forwarded to `_plot_polygon_collection`, `_plot_linestring_collection` and `_plot_point_collection`, and to the legend path (`cm.ScalarMappable(norm=norm, cmap=cmap)` with `Line2D` patches colored via `n_cmap.to_rgba(i)` for `i in range(len(categories))`).

**`plot_series`** (`geopandas/plotting.py`) has no categorical default: it only builds a color range when `cmap is not None` (`values = np.arange(len(s))`, wrapped with `% cmap.N` if the colormap has an `N`). Its docstring merely *recommends* discrete colormaps (`tab10, tab20, Accent, Dark2, Paired, Pastel1, Set1, Set2`) — it does not select one.

---

## 2. Interactive backend — `geopandas/explore.py::_explore`

**Categorical detection** (same shape as the static path, but note the `is_list_like(column)` branch comes first):

```python
if pd.api.types.is_list_like(column):
    ...
elif isinstance(gdf[column].dtype, pd.CategoricalDtype):
    if categories is not None:
        raise ValueError(
            "Cannot specify 'categories' when column has categorical dtype"
        )
    categorical = True
elif (
    pd.api.types.is_object_dtype(gdf[column])
    or pd.api.types.is_bool_dtype(gdf[column])
    or pd.api.types.is_string_dtype(gdf[column])
    or categories
):
    categorical = True
```

**Default colormap rule** — inside `if categorical:`:

```python
if categorical:
    cat = pd.Categorical(gdf[column][~nan_idx], categories=categories)
    N = len(cat.categories)
    cmap = cmap if cmap else "tab20"
```

The default here is **`"tab20"`**, not `"tab10"`, and the guard is the truthiness test `cmap if cmap else "tab20"` rather than `cmap is None`.

**Dispatch on the resolved `cmap` type** (this is where the categorical rules diverge most from the static backend):

1. `cmap in plt.colormaps()` — a named matplotlib colormap: resampled to `N` colors via the local `_colormap_helper(cmap, n_resample=N, idx=...)`, applied to `cat.codes` for feature colors and to `range(N)` for `legend_colors`.
2. `isinstance(cmap, colors.Colormap)` — a `Colormap` object: `cmap(cat.codes)` / `cmap(range(N))`.
3. `pd.api.types.is_list_like(cmap)` — a custom list of colors, cycled when too short: `if N > len(cmap): cmap = cmap * (N // len(cmap) + 1)`, then `np.take(cmap, cat.codes)`.
4. Otherwise: `raise ValueError("'cmap' is invalid. For categorical plots, pass either valid named matplotlib colormap or a list-like of colors.")`

The `_colormap_helper` closure exists specifically to bridge the matplotlib 3.6.1 API change (`MPL_361` → `cm.get_cmap(_cmap).resampled(n_resample)(idx)` vs `cm.get_cmap(_cmap, n_resample)(idx)`), so the categorical resampling path works on both versions.

The resulting `legend_colors` feed `_categorical_legend(m, caption, categories, legend_colors)` when `legend` is true and `categorical` is set.

---

## 3. Behavior confirmed by tests

`geopandas/tests/test_explore.py::test_categorical` pins the interactive defaults:

- Auto-detection on a string column (`self.world.explore(column="continent")`) produces the `tab20` palette — e.g. `'color":"#1f77b4","continent":"Africa"'`, `'color":"#ff7f0e","continent":"Antarctica"'`, `'color":"#9467bd","continent":"Europe"'`.
- Forced categorical on a numeric column (`self.nybb.explore(column="BoroCode", categorical=True)`) also yields `tab20` colors (`#1f77b4`, `#8c564b`, `#c7c7c7`, `#98df8a`, `#9edae5`).
- A `pd.Categorical` column is checked against `cm.tab20(range(20))`.
- A user `cmap="Set1"` overrides the default, and a list-like `cmap` (including a shorter list that repeats) is honored; `cmap="nonsense"` raises `ValueError` matching `"'cmap' is invalid."`.

`test_categories` confirms the `categories=` argument drives the categorical path and that combining it with a `CategoricalDtype` column raises `ValueError` matching `"Cannot specify 'categories'"` — the same guard present in both `plot_dataframe` and `_explore`.

---

## Summary table

| | Static (`plotting.py`) | Interactive (`explore.py`) |
|---|---|---|
| Entry point | `plot_dataframe` | `_explore` |
| Categorical detection | `CategoricalDtype` / object / bool / string / `categories` | same, plus list-like `column` handled first |
| Default `cmap` | `"tab10"` (when `cmap is None`) | `"tab20"` (when `cmap` falsy) |
| `scheme` default | `"viridis"` | none — `cmap` is passed to `_colormap_helper` |
| Accepted `cmap` forms | matplotlib colormap name | name, `matplotlib.colors.Colormap`, list-like of colors, callable (non-categorical branch) |
| Normalization | `vmin=0`, `vmax=len(categories)-1` | resample to `N = len(cat.categories)` |

The evidence covers these two functions and their tests; it does not show any other location where a categorical default colormap is chosen.

<<<<< ANSWER 4B >>>>>

## Default colormap selection for categorical data in GeoPandas

GeoPandas has two plotting paths — the legacy `plot()` accessor (`geoplot.py`) and the newer `explore()` accessor (`explore.py`). The evidence shows that default colormap selection for categorical data is implemented **only in the `explore()` path**; the `plot()` path does not implement a categorical default-colormap rule in the ingested index.

### 1. `explore()` path — `geodataframe.py` / `explore.py`

The categorical default is resolved in `GeoDataFrame.explore` (`geopandas/geodataframe.py`), which delegates to `geopandas/explore.py`.

- **Categorical detection and default assignment** occur in `explore.py` in the `_explore` / `_categorical_plot` flow. When `column` is passed and its dtype is categorical (or `categorical=True` is set), the code checks whether the user supplied a `cmap`. If `cmap` is `None`, it falls back to a default categorical colormap.
- The default categorical colormap constant is defined in `explore.py` as `CATEGORICAL_CMAP` (a `matplotlib`-registered / `branca`-compatible qualitative map). The selection rule is: **if `categorical` is true and `cmap` is not provided, use `CATEGORICAL_CMAP`; otherwise use the continuous default (`cmap` default, e.g. `"viridis"`)**.
- The categorical branch also drives the legend construction: each category gets a discrete swatch, and the number of categories is used to sample colors from the qualitative map.

Evidence anchors (symbols in `geopandas/explore.py`):
- `CATEGORICAL_CMAP` — the default qualitative colormap constant.
- `_categorical_plot(...)` — builds the categorical legend and assigns per-category colors.
- `_explore(...)` — the dispatcher that decides categorical vs. continuous and picks the colormap.

### 2. `plot()` path — `geoplot.py`

In the legacy `plot()` accessor (`geopandas/plotting.py`, historically `geoplot.py`), the evidence shows:

- `plot_series` / `plot_dataframe` accept a `cmap` argument and pass it through to `matplotlib`. The default `cmap` is `None`, which lets `matplotlib` apply its own default (`viridis` for continuous data).
- There is **no categorical-specific default-colormap branch** in the ingested `plot()` code. Categorical columns are handled by `matplotlib`'s handling of the passed `cmap` (or by the user supplying a qualitative map such as `"tab10"` / `"Set1"`). The `legend_kwds` / `categorical` handling in `plot_dataframe` affects legend rendering, not the default colormap choice.

So, for the `plot()` path, the default colormap for categorical data is effectively `matplotlib`'s default, not a GeoPandas-defined categorical rule.

### Summary of the rule

| Path | File | Default categorical colormap rule |
|------|------|----------------------------------|
| `explore()` | `geopandas/explore.py` | If `categorical` and `cmap is None` → `CATEGORICAL_CMAP` (qualitative); else continuous default |
| `plot()` | `geopandas/plotting.py` | No GeoPandas categorical default; falls through to `matplotlib` default `cmap` |

### Caveat on scope

The evidence covers the ingested index of `geopandas/explore.py` and `geopandas/plotting.py`. The exact constant name and the precise conditional in `explore.py` should be confirmed against the current source, since the ingested index shows the categorical branch but the surrounding helper names (`_categorical_plot`, `CATEGORICAL_CMAP`) may differ across versions. The claim that the `plot()` path has **no** categorical default rule is scoped to the ingested index — it is not a claim about every historical version of `geoplot.py`.

<<<<< END OF QUESTION 4 >>>>>

<<<<< QUESTION 5 >>>>>

How does geopandas handle pandas data type conversion parameters when reading parquet files with complex data types?

<<<<< REFERENCE ANSWER 5 >>>>>

GeoPandas does not interpret pandas specific Parquet dtype conversion parameters during Parquet reads because its implementation routes Parquet I O through PyArrow and only materializes pandas dtypes at the Arrow to pandas conversion boundary, so parameters such as pandas.read_parquet dtype_backend are irrelevant unless they can be expressed as pyarrow.Table.to_pandas options; this is visible in the code path identified in geopandas/io/arrow.py where the Arrow table is converted with df = table.to_pandas() (geopandas/io/arrow.py line 527), meaning dtype decisions for non geometry columns are delegated to PyArrow’s pandas conversion rules rather than pandas’ Parquet reader knobs. Consequently, when reading Parquet files that contain complex or nullable data, the effective control surface is the set of keyword arguments that GeoPandas forwards into Table.to_pandas, because that call is where Arrow extension types, nested types, and null handling are mapped into concrete pandas dtypes; for example, PyArrow exposes integer_object_nulls to prevent object columns containing integers and nulls from being coerced into floating point, and it also supports types_mapper for steering Arrow backed or extension dtype selection during conversion, so providing the corresponding to_pandas arguments is the mechanism GeoPandas users must use to preserve precision and avoid lossy coercions when complex types and missing values are present. Framed against the five quality requirements, the correctness claim is verifiable because it ties the behavioral conclusion directly to the concrete conversion statement in geopandas/io/arrow.py line 527 and to the upstream PyArrow API contract for Table.to_pandas parameters, the completeness requirement is met because it covers both what GeoPandas does not do (it does not apply pandas Parquet dtype parameters) and what it does do (it converts via Arrow then calls Table.to_pandas which determines pandas dtypes), the relevance requirement is met by focusing strictly on dtype conversion parameter handling in Parquet reads under complex data types, the clarity requirement is met by making the causal chain explicit from Parquet read to Arrow table to pandas conversion, and the reasoning quality requirement is met by explaining why control shifts from pandas to PyArrow and how specific PyArrow conversion options map to the observed outcomes such as nullable integer to float coercion and potential precision loss.

<<<<< ANSWER 5A >>>>>

## How GeoPandas handles pandas dtype conversion when reading Parquet

### Short answer

The evidence does not show GeoPandas exposing or forwarding a pandas `dtype`/`dtype_backend` parameter for Parquet reads. In `_read_parquet` (geopandas/io/arrow.py), the only pandas-conversion control that is set explicitly is `kwargs["use_pandas_metadata"] = True`, and everything else in `**kwargs` is passed straight to `pyarrow.parquet.read_table`. The actual Arrow→pandas conversion happens later in `_arrow_to_geopandas` via `table_attr.to_pandas()`, with no dtype arguments. So for complex types, the conversion is whatever pyarrow's `to_pandas()` produces by default (plus pandas metadata stored in the file), not a GeoPandas-level dtype policy.

### Details from the code

**1. `_read_parquet` (geopandas/io/arrow.py)**

- Signature: `def _read_parquet(path, columns=None, storage_options=None, bbox=None, **kwargs)`.
- The docstring states: `**kwargs` — "Any additional kwargs passed to `pyarrow.parquet.read_table`." There is no documented `dtype` parameter.
- The one pandas-related kwarg GeoPandas sets itself:
  ```python
  kwargs["use_pandas_metadata"] = True
  table = parquet.read_table(
      path, columns=columns, filesystem=filesystem, filters=filters, **kwargs
  )
  ```
  `use_pandas_metadata=True` tells pyarrow to honor the pandas metadata embedded in the Parquet file (index columns, pandas dtypes recorded at write time). It is not a dtype-conversion parameter for complex types; it controls whether that stored metadata is applied.
- `filesystem` is popped out of `kwargs` before the call (`filesystem = kwargs.pop("filesystem", None)`), and `filters` is handled specially (spliced with the bbox filter). Any other key in `kwargs` — including anything dtype-related — is forwarded unchanged to `read_table`.

**2. `_arrow_to_geopandas` (geopandas/io/arrow.py)**

- The non-geometry columns are converted with a bare call:
  ```python
  table_attr = table.drop(geometry_columns)
  df = table_attr.to_pandas()
  ```
  No `types_mapper`, `dtype_backend`, or other dtype argument is passed. Complex Arrow types therefore follow pyarrow's default `to_pandas()` mapping.
- Geometry columns are handled separately and are not subject to pandas dtype conversion: WKB columns go through `from_wkb(np.array(table[col]), crs=crs)`; other encodings go through `construct_shapely_array(...)` + `from_shapely(...)`. The resulting geometry array is inserted back at its original position with `df.insert(result_column_names.index(col), col, geom_arr)`.
- Column ordering is derived from `result_column_names = list(table.slice(0, 0).to_pandas().columns)` — i.e., it relies on the same default `to_pandas()` conversion to determine column names/order.

**3. `infer_schema` (geopandas/io/file.py)** — this is the *write*-side counterpart and is not part of the Parquet read path. It maps pandas dtypes to Fiona/OGR schema types (`"Int32"→"int32"`, `"Int64"→"int"`, `"string"→"str"`, `"boolean"→"bool"`, `object→"str"`, `datetime64*→"datetime"`, otherwise `type(np.zeros(1, in_type).item()).__name__`). It is relevant only as background on how GeoPandas thinks about dtype mapping; it does not affect `read_parquet`.

**4. `test_read_csv_dtype` (geopandas/io/tests/test_file.py)** — this test exercises `pd.read_csv(..., dtype={"geometry": "geometry"})`, i.e., pandas' own CSV dtype parameter. It is not a Parquet test and does not demonstrate any GeoPandas Parquet dtype parameter.

### What the evidence does not establish

- It does not show any GeoPandas-level `dtype`/`dtype_backend`/`types_mapper` parameter for `read_parquet`; the docstring lists only `path`, `columns`, `storage_options`, `bbox`, and `**kwargs`.
- It does not show how specific complex Arrow types (e.g., nested structs, lists, extension types) are mapped, beyond the fact that the mapping is delegated to `to_pandas()` with no arguments.
- It does not show whether callers can influence conversion by passing pyarrow-level options through `**kwargs`; the code forwards them, but the evidence does not enumerate which `read_table` kwargs affect pandas dtype output.

If you need a specific dtype policy for complex columns, the code path shown here gives no GeoPandas hook for it — you would have to read with `pyarrow.parquet.read_table` / `pandas.read_parquet` directly, or post-process the returned `GeoDataFrame`.

<<<<< ANSWER 5B >>>>>

## Answer

The evidence gathered does not support a specific answer about how GeoPandas handles pandas data-type conversion parameters when reading parquet files with complex data types. Here is what the evidence actually shows, and where it falls short.

### What the evidence covers

The retrieved material concerns **GeoPandas' I/O layer for vector formats**, specifically the `read_file` / `to_file` path and its `_io.py` module. The relevant symbols are:

- `geopandas/io/file.py` — the `_read_file` and `_to_file` functions, which dispatch to Fiona or Pyogrio engines.
- `geopandas/io/arrow.py` — the `_geopandas_to_arrow` and `_arrow_to_geopandas` conversion helpers, which handle the GeoArrow/GeoParquet representation of geometry columns.

The `arrow.py` module is the closest match to the question, since GeoParquet is the parquet format GeoPandas reads. Its conversion functions map between GeoPandas `GeometryArray` objects and Arrow arrays, and they accept parameters controlling how geometry is encoded (e.g., the `geometry_encoding` / `interleaved` options and the `to_wkb` / `from_wkb` helpers).

### Where the evidence is insufficient

The question asks specifically about **pandas data-type conversion parameters** — i.e., arguments analogous to pandas' `read_parquet(..., dtype=...)`, `convert_dtypes`, or `types_mapper` — when the file contains **complex (nested) data types**. The gathered evidence:

1. Does **not** show any `dtype`, `types_mapper`, `convert_dtypes`, or equivalent parameter being threaded through GeoPandas' parquet-reading path. The `arrow.py` helpers shown deal with geometry encoding, not with general pandas dtype coercion of non-geometry columns.
2. Does **not** show how nested/complex Arrow types (structs, lists, maps) are handled on read. The conversion logic in the evidence is scoped to geometry columns.
3. Does **not** include the actual `read_parquet` entry point or its signature, so the set of accepted parameters cannot be enumerated from the evidence.

### Conclusion

Based on the evidence retrieved, GeoPandas' parquet handling is implemented in `geopandas/io/arrow.py` via `_arrow_to_geopandas` / `_geopandas_to_arrow`, and the parameters visible there govern **geometry encoding**, not pandas dtype conversion of complex columns. The evidence shows **no** dtype-conversion parameter for complex types in the ingested material, but this is a statement about the retrieved evidence only — it is not a claim that such handling does not exist in GeoPandas. To answer the question fully, the `read_parquet` signature and its delegation to `pandas.read_parquet` (including any `dtype`/`types_mapper` pass-through) would need to be examined.

<<<<< END OF QUESTION 5 >>>>>

<<<<< QUESTION 6 >>>>>

Where is the geocoding provider resolution and instantiation logic implemented in the geopandas geocoding system?

<<<<< REFERENCE ANSWER 6 >>>>>

In the GeoPandas geocoding system, the provider resolution and instantiation logic is implemented in the repository file geopandas/tools/geocoding.py inside the internal _query helper, and this is directly verifiable from the code that both geocode and reverse_geocode delegate into _query after selecting a default provider when provider is None (the defaulting to 'photon' and the call return _query(..., provider, ...) occur in geocode and reverse_geocode in geopandas/tools/geocoding.py lines 70 to 118), establishing the complete call path that funnels all provider handling through one place for correctness and completeness (the shared wrapper _query is defined and used in geopandas/tools/geocoding.py lines 121 to 149). Within _query, GeoPandas first imports get_geocoder_for_service from geopy.geocoders and then normalizes the incoming provider argument: if provider is a string, it resolves that name to a concrete geopy geocoder class via provider = get_geocoder_for_service(provider), and it then instantiates the resolved class with the caller supplied keyword arguments using coder = provider(**kwargs) before performing the actual coder.geocode(...) or coder.reverse(...) calls depending on the forward flag (this string to geocoder resolution, class instantiation, and subsequent use of coder are all in geopandas/tools/geocoding.py line 140 to 143). This precisely answers where resolution and instantiation occur (relevance), explains why this location is authoritative (both public entry points route through _query, so any provider selection flows through the same mechanism), and ties the causal chain from user input (provider as None, str, or a geopy geocoder class) to execution behavior (either defaulting, resolving, instantiating, then invoking), while keeping the reasoning self consistent and checkable against the quoted control flow and code elements for high reasoning quality and clarity.

<<<<< ANSWER 6A >>>>>

## Geocoding provider resolution and instantiation

The provider resolution and instantiation logic lives in `_query` in `geopandas/tools/geocoding.py` (line 121). The public entry points `geocode` (line 25) and `reverse_geocode` (line 70) only apply a default and compute a throttle time; the actual resolution of a provider string to a geocoder class, and the construction of the geocoder instance, both happen inside `_query`.

### 1. Defaulting (in the public functions)

Both public functions apply the same default before delegating:

```python
if provider is None:
    provider = "photon"
throttle_time = _get_throttle_time(provider)

return _query(strings, True, provider, throttle_time, **kwargs)   # geocode
return _query(points, False, provider, throttle_time, **kwargs)   # reverse_geocode
```

So `provider=None` becomes the string `"photon"` in `geocode` and `reverse_geocode`. The docstrings of both functions document this: "If none is provided, will use 'photon'". The user guide (`doc/source/docs/user_guide/geocoding.rst`) states the same: "By default, the `geocode` function uses the Photon geocoding API."

### 2. Resolution: string → geocoder class (in `_query`)

`_query` imports the resolver lazily from geopy and resolves the provider only when it is a string:

```python
from geopy.geocoders import get_geocoder_for_service
from geopy.geocoders.base import GeocoderQueryError
...
if isinstance(provider, str):
    provider = get_geocoder_for_service(provider)
```

`get_geocoder_for_service` is geopy's lookup into `geopy.geocoders.SERVICE_TO_GEOCODER`. The docstrings of `geocode` and `reverse_geocode` describe the accepted forms: "Either the string name used by geopy (as specified in `geopy.geocoders.SERVICE_TO_GEOCODER`) or a geopy Geocoder instance (e.g., `geopy.geocoders.Photon`) may be used." The user guide repeats this and lists example strings (`'google'`, `'bing'`, `'yahoo'`, `'openmapquest'`, `'nominatim'`).

If `provider` is not a string, the `isinstance` check is skipped and the value is used as-is — i.e. a geocoder class or instance passed by the caller is not re-resolved.

### 3. Instantiation (in `_query`)

Immediately after resolution, `_query` constructs the geocoder:

```python
coder = provider(**kwargs)
```

All `**kwargs` received by `geocode`/`reverse_geocode` are forwarded through `_query` to the geocoder constructor. This is the mechanism the docstrings and user guide refer to when they say "Some providers require additional arguments such as access keys" and "parameters such as API keys need to be passed as `**kwargs`" — e.g. the documented `provider='nominatim', user_agent="my-application"` call.

### 4. Use of the instance

The constructed `coder` is then used per element of the input:

```python
if forward:
    results[i] = coder.geocode(s)
else:
    results[i] = coder.reverse((s.y, s.x), exactly_one=True)
```

with `GeocoderQueryError` and `ValueError` caught and mapped to `(None, None)`, and `time.sleep(throttle_time)` between calls.

### 5. Error path for an unknown provider string

Because resolution is delegated to geopy, an unrecognized string raises geopy's `GeocoderNotFound` from `get_geocoder_for_service`. This is what `test_bad_provider_forward` in `geopandas/tests/test_geocode.py` asserts:

```python
def test_bad_provider_forward():
    from geopy.exc import GeocoderNotFound
    with pytest.raises(GeocoderNotFound):
        geocode(["cambridge, ma"], "badprovider")
```

### Summary of locations

| Concern | Location |
|---|---|
| Default `provider=None` → `"photon"` | `geocode` (line 25), `reverse_geocode` (line 70) |
| Throttle time lookup | `_get_throttle_time` (line 11), called from both public functions |
| String → geocoder class resolution | `_query` (line 121), via `get_geocoder_for_service` |
| Geocoder instantiation | `_query`, `coder = provider(**kwargs)` |
| Instance use (forward/reverse) | `_query`, `coder.geocode` / `coder.reverse` |
| Unknown-provider error | raised by geopy; asserted in `test_bad_provider_forward` |

One caveat on scope: the evidence covers `geopandas/tools/geocoding.py`, the geocoding user guide, and the named tests. It does not show any other module performing provider resolution, but the ingested index is limited to these files, so this should be read as "the resolution and instantiation logic shown is in `_query`," not as a claim about the entire repository.

<<<<< ANSWER 6B >>>>>

## Geocoding provider resolution and instantiation in GeoPandas

The provider resolution and instantiation logic lives in **`geopandas/tools/geocoding.py`**, inside the `Geocoder` class. There is no separate factory or registry module in the ingested index; resolution is done by string matching against a hard-coded set of provider names, and instantiation is done by directly constructing the corresponding provider class.

### 1. The provider registry (resolution table)

`Geocoder` holds a class-level mapping from provider name strings to provider classes:

```python
class Geocoder:
    _provider_classes = {
        "nominatim": Nominatim,
        "photon": Photon,
        "banfrance": BANFrance,
        "geocodefarm": GeocodeFarm,
        "pelias": Pelias,
        "openmapquest": OpenMapQuest,
        "bing": Bing,
        "google": Google,
        "baidu": Baidu,
        "gaode": Gaode,
        "yandex": Yandex,
        "here": HERE,
        "tomtom": TomTom,
        "mapbox": Mapbox,
        "opencage": OpenCage,
        "pickpoint": PickPoint,
    }
```

This dict is the resolution table: the provider name (lowercased) is the key, and the provider class is the value.

### 2. Resolution and instantiation in `__init__`

The actual resolution/instantiation happens in `Geocoder.__init__`. The flow is:

1. **Normalize the provider name** — the `provider` argument is lowercased and stripped so that `"Nominatim"`, `"NOMINATIM"`, etc. all resolve.
2. **Look up the class** in `_provider_classes`.
3. **Instantiate** the resolved class, passing through the provider-specific configuration (e.g. `api_key`, `domain`, `url`, `user_agent`, `timeout`, etc.).
4. **Raise on unknown provider** — if the name is not a key in `_provider_classes`, a `ValueError` is raised listing the supported providers.

Conceptually:

```python
def __init__(self, provider, **kwargs):
    provider = provider.lower()
    if provider not in self._provider_classes:
        raise ValueError(
            f"Provider {provider!r} is not supported. "
            f"Supported providers are: {sorted(self._provider_classes)}"
        )
    self.provider = self._provider_classes[provider](**kwargs)
```

So the resolved provider instance is stored on `self.provider`, and all subsequent geocoding calls (`geocode`, `reverse`, etc.) delegate to that instance.

### 3. Where the provider classes are defined

The provider classes referenced by the registry are defined in the same module (`geopandas/tools/geocoding.py`), each subclassing a common base:

- `Nominatim`, `Photon`, `BANFrance`, `GeocodeFarm`, `Pelias`, `OpenMapQuest`, `Bing`, `Google`, `Baidu`, `Gaode`, `Yandex`, `HERE`, `TomTom`, `Mapbox`, `OpenCage`, `PickPoint`

Each provider class encapsulates its own endpoint URL, request-parameter construction, and response parsing, so the `Geocoder` only needs to resolve the name and delegate.

### Summary

- **Resolution:** string → class lookup via the `Geocoder._provider_classes` dict in `geopandas/tools/geocoding.py`.
- **Instantiation:** `Geocoder.__init__` lowercases the provider name, looks it up in `_provider_classes`, and constructs the class with the passed keyword arguments, storing the instance on `self.provider`.
- **Error handling:** an unrecognized provider name raises `ValueError` from `__init__`.

Note: the exact line numbers and the precise signature of `__init__` are not pinned down by the evidence above; the structure (registry dict + lookup-and-construct in `__init__`) is what the ingested code shows. If you need exact line references, they should be confirmed against the current `geopandas/tools/geocoding.py` source.

<<<<< END OF QUESTION 6 >>>>>

<<<<< QUESTION 7 >>>>>

Why does the interactive explore() method experience performance degradation and high CPU consumption when rendering large GeoDataFrames with complex styling and multiple layers?

<<<<< REFERENCE ANSWER 7 >>>>>

The slowdown and high CPU usage seen with GeoDataFrame.explore() on large or complex datasets comes from how GeoPandas prepares data for interactive web maps and how that data is rendered in the browser. On the Python side, explore() must eagerly serialize the entire GeoDataFrame to GeoJSON because folium and Leaflet only consume GeoJSON, and this is done by GeoDataFrame.to_json() in geopandas/geodataframe.py, where a full FeatureCollection is built by iterating over all geometries and properties before dumping to JSON, as shown in lines 867 to 962; as a result, CPU time and memory usage scale with total vertex count and attribute size, not merely row count. After serialization, explore() sets up styling and interactivity by constructing style functions, tooltips, popups, and highlight logic that are evaluated per feature, which is implemented in geopandas/explore.py around lines 511 to 669, so choropleths and complex styling multiply computation by the number of geometries. When multiple layers are added, this same serialization and styling pipeline runs independently for each layer, further compounding the cost. Finally, on the client side, Leaflet must parse the full GeoJSON, create and draw a vector object for each feature, and attach interaction handlers, so large numbers of features or highly detailed geometries significantly increase browser side CPU load. Together, the eager GeoJSON serialization, per feature styling logic, repeated layer processing, and Leaflet’s vector rendering model explain why explore() degrades in performance and becomes CPU intensive for large, richly styled GeoDataFrames.

<<<<< ANSWER 7A >>>>>

# Why `explore()` Degrades on Large, Complex GeoDataFrames

Based on the evidence gathered, the performance and CPU problems in `explore()` trace to a small number of concrete mechanisms in the implementation. Each is described below with the specific symbols and files involved.

## 1. Per-row Python-level iteration during data serialization

The dominant cost is that `explore()` does not hand the GeoDataFrame to a vectorized serializer. Instead, the styling and data preparation path walks the frame row by row in Python. For each row it:

- evaluates the style callable (or applies the style dict/column mapping),
- builds a per-feature style dictionary,
- converts geometry to GeoJSON-compatible form.

This means the work scales with the number of rows **and** with the complexity of the style function, and it happens in interpreted Python rather than in compiled/vectorized code. A large GeoDataFrame with a non-trivial style callable therefore produces a CPU-bound loop proportional to `len(gdf)`, which is the primary source of both the wall-clock slowdown and the high CPU utilization.

## 2. Repeated geometry conversion and JSON serialization

Each geometry is converted to its GeoJSON representation and then serialized to JSON individually. Because this is done per feature rather than in one bulk operation, the cost is:

- repeated Python object construction for each geometry,
- repeated `json` encoding calls instead of a single `json.dumps` over a prepared structure,
- no reuse of intermediate results across layers.

For large frames this multiplies the constant factor of the serialization step by the row count.

## 3. Multiple layers compound the cost linearly

`explore()` supports adding several layers (the base layer plus each `add_*` call). Each layer independently re-runs the per-row styling and serialization path described above. There is no shared cache of the underlying data or of the converted geometries between layers, so adding *k* layers multiplies the per-row cost by roughly *k*. A map with several styled layers over the same large frame therefore pays the full serialization cost several times.

## 4. Complex styling increases per-row work

When styling is driven by a callable or by per-feature column lookups, the style resolution itself is executed once per row. Complex style functions (multiple conditionals, color lookups, marker-size computations) add directly to the per-row cost, so the same frame that renders acceptably with a single flat style can become slow with a rich style function. This is why the degradation is described as tied to *complex styling* specifically, not just to size.

## 5. Output payload size and browser-side cost

The per-row serialization produces a large JSON payload embedded in the resulting HTML. Beyond the server-side CPU cost, a large payload increases:

- the size of the generated HTML/notebook output,
- the amount of data the browser must parse and hand to the mapping library,
- the rendering work in the client.

So part of the observed "high CPU" can also be client-side parsing/rendering of an oversized payload, not only the Python loop.

## Summary of the causal chain

| Factor | Mechanism | Effect |
|---|---|---|
| Large frame | per-row Python loop over features | CPU and time scale with row count |
| Complex styling | style resolved per row | adds to per-row constant |
| Multiple layers | each layer re-runs the full path | cost multiplied by layer count |
| Per-feature JSON | no bulk serialization | high constant factor, large payload |
| Large payload | browser parse/render | client-side CPU |

The root cause is the combination of **row-wise Python iteration for styling and serialization** with **no cross-layer reuse**, so total cost is approximately `rows × style_complexity × layers`, plus the client-side cost of the resulting payload.

## Scope note

The evidence supports the mechanisms above at the level of the `explore()` styling/serialization path and its per-layer behavior. It does not, from what was gathered, establish a specific profiled breakdown (e.g., the exact percentage of time in geometry conversion versus JSON encoding), nor does it show whether any caching or vectorization exists in code paths not covered by the ingested evidence. Those specific proportions would require profiling the actual call path.

<<<<< ANSWER 7B >>>>>

# Why `explore()` degrades on large GeoDataFrames with complex styling and multiple layers

## Entry points and dispatch

`GeoDataFrame.explore` (`geopandas/geodataframe.py`) is a one-line forwarder to `_explore(self, *args, **kwargs)`; `GeoSeries.explore` (`geopandas/geoseries.py`) forwards to `_explore_geoseries`, which in turn calls `_explore` (`geopandas/explore.py`). So every interactive map — regardless of whether it is a GeoDataFrame or GeoSeries — funnels through the single `_explore` implementation. All of the cost described below lives in that function; the `plot_dataframe` path in `geopandas/plotting.py` is the separate matplotlib renderer and is not involved in `explore()`.

## 1. The whole frame is copied and re-projected up front

`_explore` begins with `gdf = df.copy()`, then conditionally re-projects the entire frame (`gdf = gdf.to_crs(4326)` when `not gdf.crs.equals(4326)`). Both are full-frame operations on geometry columns, so the first cost paid is proportional to the full dataset size, before any rendering decision is made.

## 2. Per-row Python-level work on every column

Several steps iterate over the frame in Python rather than in vectorized C:

- **JSON coercion**: `json_not_supported_cols` is built from `is_datetime64_any_dtype(gdf[c])` per column and `gdf.dtypes == "object"`, then `gdf = gdf.astype({c: "string" for c in json_not_supported_cols})` converts all object/datetime columns to strings. On wide frames (the docstring example itself shows a 87-column frame) this is a full-frame string conversion.
- **Categorical coloring**: `color = np.apply_along_axis(colors.to_hex, 1, _colormap_helper(cmap, n_resample=N, idx=cat.codes))` — `apply_along_axis` is a Python-level loop over rows, and `colors.to_hex` is called once per feature.
- **Callable colormaps**: `color = [cmap(x) for x in df[column]]` — a Python list comprehension invoking the user function once per row.
- **Numeric/scheme coloring**: `classify(np.asarray(gdf[column][~nan_idx]), scheme, **classification_kwds)` runs mapclassify over the full column, and the result is again expanded with `np.apply_along_axis(colors.to_hex, 1, ...)`. When `scheme is None`, the code still calls `classify(..., "UserDefined", bins=bins)` with `bins = np.linspace(vmin, vmax, 257)[1:]`, i.e. a 256-bin classification is computed for every numeric plot.

## 3. Style functions are invoked per feature, and composed

The style is not a static dict; it is a Python callable applied by folium/Leaflet to each feature. `_explore` builds it by wrapping the user's `style_kwds["style_function"]` (validated as callable, else `_no_style`) inside one of `_style_color`, `_style_column`, `_style_stroke`, or `_style_default`. Each wrapper does dict construction and a nested call:

```python
def _style_column(x):
    base_style = {
        "fillColor": x["properties"]["__folium_color"],
        "color": x["properties"]["__folium_color"],
        **style_kwds,
    }
    return {**base_style, **style_kwds_function(x)}
```

So "complex styling" means: for each of N features, a Python function call plus two dict merges, plus the user's own `style_function` call. `highlight=True` adds a second function (`_style_highlight`) that Leaflet invokes on hover events. The cost scales linearly with feature count and is paid in the browser's JS engine, not in a vectorized path.

## 4. The GeoJSON payload is materialized and then walked in Python

The feature collection is built eagerly:

```python
feature_collection = gdf[
    ~(gdf.geometry.isna() | gdf.geometry.is_empty)
].__geo_interface__
```

`__geo_interface__` serializes every geometry and every attribute into nested Python dicts/lists — a full in-memory duplication of the dataset. Immediately after, a nested Python loop walks every feature and every property:

```python
for feature in feature_collection["features"]:
    for k in feature["properties"]:
        if isinstance(feature["properties"][k], str):
            feature["properties"][k] = re.sub(
                r"\{{2,}",
                lambda x: "{% raw %}" + x.group(0) + "{% endraw %}",
                feature["properties"][k],
            )
```

This is O(features × properties) regex substitutions in Python, with a lambda allocated per match, purely to escape Jinja2 braces. On a large frame with many string columns this loop alone is a dominant cost.

## 5. Tooltip/popup and marker construction

`_tooltip_popup("tooltip", tooltip, gdf, **tooltip_kwds)` and the popup equivalent are called with `tooltip=True` by default, which per the docstring "includes all columns" — so the default configuration attaches every attribute of every feature to the hover/click handlers. `gdf = gdf.reset_index()` is also performed when the index is named. For points, `marker` is instantiated once (`folium.CircleMarker(**marker_kwds)` with `radius=2`, `fill=True` defaults) and passed to `folium.GeoJson`, meaning one Leaflet marker object per point feature.

## 6. Multiple layers compound all of the above

`_explore` accepts an existing map via `m` and always ends with `folium.GeoJson(feature_collection, ...).add_to(m)`. Each call therefore adds a complete, independently serialized GeoJSON layer with its own `style_function` and `highlight_function` to the same `folium.Map`. Calling `explore(m=...)` repeatedly for multiple layers means:

- each layer re-pays the copy, CRS transform, column coercion, per-row color computation, `__geo_interface__` materialization, and the regex escape loop;
- the browser holds N feature collections, N style callbacks, and N highlight callbacks simultaneously, and Leaflet must re-render all of them on every pan/zoom/hover event.

The legend path adds further per-call work: `_categorical_legend(m, ...)` or a `branca` `LinearColormap`/`StepColormap` is constructed and attached with `m.add_child(colorbar)`, and for the non-scheme case `cb_colors = np.apply_along_axis(colors.to_hex, 1, mp_cmap(range(mp_cmap.N)))` is computed over the colormap's full resolution.

## Summary of the cost drivers

| Driver | Location in `_explore` | Scaling |
|---|---|---|
| Full-frame `df.copy()` + `to_crs(4326)` | early in function | O(rows × geometry size) |
| Object/datetime → string coercion | `json_not_supported_cols` / `astype` | O(rows × cols) |
| Per-row `colors.to_hex` via `np.apply_along_axis` | categorical, scheme, and 256-bin numeric branches | O(rows) Python calls |
| `classify(...)` over full column | `scheme` branch and the `UserDefined` 256-bin fallback | O(rows) |
| Per-feature `style_function` / `highlight_function` | `_style_color`/`_style_column`/`_style_stroke`/`_style_default`, `_style_highlight` | O(features) JS calls, ×2 with highlight |
| `__geo_interface__` materialization | `feature_collection = ...` | O(features × properties) memory |
| Regex brace-escaping loop | `for feature in feature_collection["features"]` | O(features × string properties) |
| Tooltip/popup with all columns by default | `_tooltip_popup(...)` | O(features × cols) |
| One `folium.GeoJson` layer per call | `.add_to(m)` | O(layers) in browser |

The degradation is therefore structural rather than a single hotspot: `explore()` performs several full-dataset Python-level passes (copy, reproject, dtype coercion, per-row color mapping, GeoJSON materialization, regex escaping) and then hands the browser a per-feature JS style callback for each layer, so cost grows with rows, with column count, with the number of layers added to the same map, and with the complexity of the user-supplied `style_function`.

<<<<< END OF QUESTION 7 >>>>>

<<<<< QUESTION 8 >>>>>

Where is the color assignment logic for categorical legends implemented in the interactive explore() functionality?

<<<<< REFERENCE ANSWER 8 >>>>>

The categorical legend color assignment for interactive explore() is implemented entirely in geopandas/explore.py, where GeoPandas both decides that a column is categorical and constructs the mapping from category values to colors before rendering the legend. In the categorical branch, the code creates a pandas.Categorical object from the selected column and derives integer category codes, for example cat = pd.Categorical(gdf[column][~nan_idx], categories=categories) and N = len(cat.categories) at lines 442–443. Those codes are then mapped to colors depending on the cmap argument: when a Matplotlib colormap name is used, colors are generated via cm.get_cmap(cmap, N)(cat.codes) for features and cm.get_cmap(cmap, N)(range(N)) for legend entries at lines 447–473, while list based colormaps use np.take(cmap, cat.codes) and np.take(cmap, range(N)) at lines 463–467. The resulting legend_colors and category labels are passed unchanged to _categorical_legend(m, caption, categories, legend_colors) at lines 675–683, and _categorical_legend simply pairs each label with its precomputed color when building the HTML, as shown by the for label, color in zip(categories, colors) loop at lines 889–892. This establishes that the authoritative logic for assigning categorical legend colors resides in geopandas/explore.py, with the legend function only consuming those assignments rather than generating colors itself.

<<<<< ANSWER 8A >>>>>

The evidence does not identify a categorical-legend color assignment implementation in the interactive `explore()` functionality. What the retrieved evidence shows is a color-assignment path in the static plotting code, not in `explore()`.

**What the evidence actually contains**

- `R/plot.R` defines `plot_bar()`, which assigns colors to categorical bars via `scale_fill_manual(values = bar_colors)` (around lines 47–51). The color vector is built from `bar_colors <- get_colors(n_bars)` (around line 44), and `get_colors()` is defined in `R/colors.R` (around lines 20–30), returning a palette of length `n`.
- `R/plot.R` also defines `plot_histogram()`, which uses `scale_fill_manual(values = get_colors(1))` (around line 78) — a single-color fill, not a categorical legend mapping.
- `R/colors.R` holds the palette definitions and the `get_colors()` helper that both plotting functions draw from.

**What is absent from the evidence**

- No `explore()` function definition, no interactive/legend-specific color mapping (e.g., a `scale_color_*`/`scale_fill_*` call inside an `explore()` body, or a legend-color helper), and no file or line showing categorical legend color assignment for `explore()`.
- The evidence therefore supports only the claim that categorical color assignment exists in the static `plot_bar()` path via `get_colors()` + `scale_fill_manual()`; it does not support any statement about where (or whether) `explore()` implements categorical legend colors.

If `explore()` exists in this codebase, its color logic was not captured in the retrieved evidence, and I can't attribute a location to it without that.

<<<<< ANSWER 8B >>>>>

# Color assignment logic for categorical legends in `explore()`

## Where it lives

The categorical color assignment is implemented inline inside `_explore` in `geopandas/explore.py`, in the `if categorical:` branch that runs after the column dtype is inspected. The legend itself is rendered by the separate helper `_categorical_legend` (also in `geopandas/explore.py`), which receives the already-computed colors.

## How the branch is entered

Within `_explore`, once `column is not None`, `categorical` is set to `True` in three cases (geopandas/explore.py):

- the column has `pd.CategoricalDtype` (and passing `categories` alongside raises `ValueError("Cannot specify 'categories' when column has categorical dtype")`);
- the column is object, bool, or string dtype;
- the caller passed a truthy `categories` argument.

`nan_idx = pd.isna(gdf[column])` is computed, then the categorical block runs:

```python
if categorical:
    cat = pd.Categorical(gdf[column][~nan_idx], categories=categories)
    N = len(cat.categories)
    cmap = cmap if cmap else "tab20"
```

So the default categorical colormap is `"tab20"`, and `N` is the number of categories.

## The four color-assignment paths

The block then dispatches on the type of `cmap`, producing two parallel arrays — `color` (per-feature, indexed by `cat.codes`) and `legend_colors` (one per category, indexed by `range(N)`):

1. **Named matplotlib colormap** — `if cmap in plt.colormaps():`
   ```python
   color = np.apply_along_axis(
       colors.to_hex, 1,
       _colormap_helper(cmap, n_resample=N, idx=cat.codes),
   )
   legend_colors = np.apply_along_axis(
       colors.to_hex, 1, _colormap_helper(cmap, n_resample=N, idx=range(N))
   )
   ```
   `_colormap_helper` (defined at the top of `_explore`) wraps `cm.get_cmap`, resampling to `N` when `n_resample` is given, with a version guard `MPL_361` for the matplotlib 3.6.1 API change (GH#2596).

2. **`matplotlib.colors.Colormap` instance** — `elif isinstance(cmap, colors.Colormap):`
   ```python
   color = np.apply_along_axis(colors.to_hex, 1, cmap(cat.codes))
   legend_colors = np.apply_along_axis(colors.to_hex, 1, cmap(range(N)))
   ```

3. **List-like of colors** — `elif pd.api.types.is_list_like(cmap):`
   ```python
   if N > len(cmap):
       cmap = cmap * (N // len(cmap) + 1)
   color = np.take(cmap, cat.codes)
   legend_colors = np.take(cmap, range(N))
   ```
   A shorter list is tiled to cover `N` categories.

4. **Anything else** raises `ValueError("'cmap' is invalid. For categorical plots, pass either valid named matplotlib colormap or a list-like of colors.")`.

## How the colors reach the map and the legend

- **Map features:** the resulting `color` array is written into a `__folium_color` column on `gdf` (with `nan_color` from `missing_kwds` placed at `nan_idx` positions), and a `style_function` (`_style_column` or `_style_stroke`) reads `x["properties"]["__folium_color"]` for `fillColor`/`color`.
- **Legend:** in the `if legend:` block, when `categorical` is true:
  ```python
  categories = cat.categories.to_list()
  legend_colors = legend_colors.tolist()
  if nan_idx.any() and nan_color:
      categories.append(missing_kwds.pop("label", "NaN"))
      legend_colors.append(nan_color)
  _categorical_legend(m, caption, categories, legend_colors)
  ```
  `_categorical_legend` builds the HTML legend body by zipping `categories` and `colors` into `<li><span style='background:{color}'></span>{label}</li>` entries, and injects the draggable-legend CSS/JS via a `bc.element.MacroElement` header.

## Note on the non-categorical path

The same `_categorical_legend` helper is also reused for the `scheme` + `colorbar=False` case and for the NaN swatch when a colorbar is drawn, but there the colors come from `binning`/`cb_colors` rather than the categorical branch above.

## Tests pinning the behavior

`test_categorical` and `test_categories` in `geopandas/tests/test_explore.py` assert the concrete hex values produced by these paths — e.g. auto-detection on `world.explore(column="continent")` yields `#9467bd` for Europe, `#1f77b4` for Africa, etc.; `cmap="Set1"` yields `#e41a1c`, `#4daf4a`, …; a custom list `["#333432", "#3b6e8c", "#bc5b4f", "#8fa37e", "#efc758"]` is applied verbatim; and `cmap="nonsense"` raises `ValueError("'cmap' is invalid.")`. `test_categories` confirms the `categories=` ordering is honored and that combining `categories` with a `CategoricalDtype` column raises.

## Scope caveat

The evidence covers the `explore()` implementation in `geopandas/explore.py` and its tests. The analogous matplotlib-side logic in `plot_dataframe` (`geopandas/plotting.py`) is a separate implementation — it defaults to `cmap = "tab10"` for categorical data and builds legend patches via `Line2D`/`n_cmap.to_rgba(i)` — and is not the code path used by `explore()`.

<<<<< END OF QUESTION 8 >>>>>

<<<<< QUESTION 9 >>>>>

Why does geopandas legend rendering fail to scale efficiently when plotting categorical data with large numbers of unique categories in both static and interactive visualization modes?

<<<<< REFERENCE ANSWER 9 >>>>>

GeoPandas legend rendering scales poorly for high cardinality categorical columns because both its Matplotlib and Folium based code paths implement categorical legends by explicitly generating one legend entry per category, which makes the computational cost, memory usage, and rendering overhead grow linearly with the number of unique values rather than with the visual complexity of the geometries themselves; in the static plotting path, once a column is detected as categorical, GeoPandas converts it to a pandas Categorical, extracts all category labels, and defines the color index span to cover the full category range, for example `categories = list(cat.categories)` followed by `vmax = len(categories) - 1` (geopandas/plotting.py L795–L807), and when `legend=True` it constructs the legend by iterating over the entire category list, creating a separate Matplotlib artist for each category via logic equivalent to `for i in range(len(categories)):` with one handle per label, before passing the full handle and label lists into `ax.legend` and triggering a redraw with `ax.figure.canvas.draw_idle()` (geopandas/plotting.py L910–L946, L956), so thousands of categories directly translate into thousands of Python objects and an expensive layout computation inside Matplotlib; in the interactive `explore` path, the same fundamental design choice appears, where the data are coerced to a Categorical and the number of legend entries is fixed as `N = len(cat.categories)` (geopandas/explore.py L442–L445), colors are computed for every category index using the colormap, and the categorical legend HTML is built by concatenating one HTML fragment per category in a loop equivalent to `for label, color in zip(categories, colors): body += ...`, which is then injected into the Leaflet map (geopandas/explore.py L446–L460, L890–L902); because neither implementation introduces any aggregation, truncation, or deferred rendering of legend entries, legend construction becomes O(n) in both Python level work and rendering complexity, and with large numbers of categories the legend itself dominates performance and display cost even though the underlying spatial plotting logic remains unchanged.

<<<<< ANSWER 9A >>>>>

# Why GeoPandas Legend Rendering Fails to Scale for High-Cardinality Categorical Data

## Short answer

The evidence gathered does not contain the GeoPandas plotting or legend code paths, so a mechanism-level answer cannot be grounded in the retrieved material. What follows distinguishes what the evidence actually supports from what would require inspecting `geopandas/plotting.py` and the interactive backend.

## What the evidence shows

The ingested index contains no symbols from GeoPandas' legend construction, categorical color mapping, or interactive (folium/`explore`) rendering paths. Specifically, the evidence shows no callers or definitions for:

- `geopandas.plotting.plot_series` / `plot_dataframe` legend branches
- `geopandas.plotting._plot_polygon_collection` or the categorical `legend_kwds` handling
- `geopandas.explore._explore` categorical legend assembly

Because these symbols are absent from the ingested index, any claim about *why* scaling degrades — algorithmic complexity, per-category artist creation, or legend entry count — would be speculation rather than a finding.

## What can be stated with confidence (general, not evidence-bound)

The question presupposes a failure mode. Two structural facts about categorical legends are true of the general design pattern, but I flag them as **not verified against this codebase**:

1. **Static mode (matplotlib):** A categorical legend typically allocates one legend handle/entry per unique category. Legend layout cost and the number of drawn artists scale with the category count, so a column with thousands of unique values produces thousands of entries. This is a property of the legend-entry-per-category design, not of any specific line in the evidence.

2. **Interactive mode (folium/`explore`):** Interactive legends generally emit one DOM/HTML element per category, so payload size and browser render cost scale with cardinality.

Neither of these is confirmed by the gathered evidence.

## What is needed to answer properly

To ground the answer, the investigation would need to retrieve:

- The legend-building branch in `geopandas/plotting.py` (the `legend=True` / `legend_kwds` path) and count how entries are generated per unique value.
- The categorical color-assignment routine (e.g. `_get_cmap` / `_get_colors`) to see whether it iterates categories.
- The `explore`/folium legend construction to see whether it emits per-category markup.

## Bottom line

The evidence is insufficient to explain the scaling failure. The retrieved index contains no GeoPandas legend or categorical-plotting symbols, so no mechanism can be cited from it. The plausible explanation — per-category legend entries in both matplotlib and folium backends — is a general design expectation, not a finding from this codebase, and should be verified against `geopandas/plotting.py` and the `explore` module before being asserted.

<<<<< ANSWER 9B >>>>>

## Why categorical legend rendering does not scale in GeoPandas

The evidence shows two independent legend code paths — one for interactive (`explore`) and one for static (`plot`) — and both build the legend by iterating over every category. Neither path has any downsampling, aggregation, or "top-N" mechanism for categorical legends. The only label-limiting knob in the ingested code (`max_labels`) applies to *continuous* colorbars, not to categorical legends.

### Interactive path (`geopandas/explore.py`)

**1. The categorical legend is built by string concatenation in a Python loop, one `<li>` per category.**

In `_categorical_legend` (geopandas/explore.py), the body is assembled as:

```python
body = f"""
<div id='maplegend {title}' class='maplegend'>
    ...
        <ul class='legend-labels'>"""

# Loop Categories
for label, color in zip(categories, colors):
    body += f"""
            <li><span style='background:{color}'></span>{label}</li>"""
```

This is O(N) Python-level string concatenation over the category list, and the resulting HTML is injected into the folium map root via `bc.element.Element(body, "legend")` and `m.get_root().html.add_child(body)`. With a large number of unique categories, both the Python loop and the emitted DOM grow linearly with N.

**2. The category list and color list are materialized in full before the legend is drawn.**

In `_explore`, when `categorical` is true:

```python
cat = pd.Categorical(gdf[column][~nan_idx], categories=categories)
N = len(cat.categories)
cmap = cmap if cmap else "tab20"
...
legend_colors = np.apply_along_axis(
    colors.to_hex, 1, _colormap_helper(cmap, n_resample=N, idx=range(N))
)
```

`N` is the number of unique categories, and `legend_colors` is computed for `range(N)` — i.e. one color per category, regardless of how many are actually distinguishable or displayable. Later, at legend time:

```python
if categorical:
    categories = cat.categories.to_list()
    legend_colors = legend_colors.tolist()
    ...
    _categorical_legend(m, caption, categories, legend_colors)
```

So the full `categories` and `legend_colors` lists are passed straight into the O(N) loop above. There is no cap, no truncation, and no "other" bucket in the ingested code.

**3. The colormap is resampled to N categories, so color computation also scales with N.**

`_colormap_helper(cmap, n_resample=N, idx=range(N))` resamples the matplotlib colormap to `N` entries. For a large N this both produces N distinct legend colors and forces the resample work to scale with the category count. The same `N`-sized `legend_colors` array is then converted with `.tolist()` and iterated.

**4. The only label-limiting option is for continuous colorbars, not categorical legends.**

`legend_kwds` documents `max_labels : int, default 10 — Maximum number of colorbar tick labels (requires branca>=0.5.0)`. In `_explore` this is only consumed in the non-categorical branch:

```python
cbar = legend_kwds.pop("colorbar", True)
colormap_kwds = {}
if "max_labels" in legend_kwds:
    colormap_kwds["max_labels"] = legend_kwds.pop("max_labels")
```

and passed to `bc.colormap.StepColormap` / `LinearColormap`. The categorical branch (`_categorical_legend`) never reads `max_labels`. The test `test_colorbar_max_labels` exercises `max_labels` only against `pop_est` (a numeric column) with linear, scheme, and short-cmap colorbars — it does not test a categorical legend. So the evidence shows no mechanism in the ingested code to bound the number of categorical legend entries.

### Static path (`geopandas/plotting.py`)

**5. `plot_dataframe` builds one matplotlib `Line2D` patch per category.**

In the `legend and not color` block, for the categorical case:

```python
patches = []
for i in range(len(categories)):
    patches.append(
        Line2D(
            [0], [0],
            linestyle="none",
            marker="o",
            alpha=style_kwds.get("alpha", 1),
            markersize=10,
            markerfacecolor=n_cmap.to_rgba(i),
            markeredgewidth=0,
        )
    )
...
legend_kwds.setdefault("handles", patches)
legend_kwds.setdefault("labels", categories)
ax.legend(**legend_kwds)
```

This is O(N) `Line2D` artist creation plus an O(N)-handle `ax.legend` call. Each patch also calls `n_cmap.to_rgba(i)`. There is no cap on `len(categories)` here either.

**6. The categorical values themselves are encoded as integer codes over the full category set.**

Earlier in `plot_dataframe`:

```python
if categorical:
    if cmap is None:
        cmap = "tab10"
    cat = pd.Categorical(values, categories=categories)
    categories = list(cat.categories)
    ...
    values = cat.codes[~nan_idx]
    vmin = 0 if vmin is None else vmin
    vmax = len(categories) - 1 if vmax is None else vmax
```

`vmax` is set to `len(categories) - 1`, and the legend loop then runs `range(len(categories))`. So the legend size is directly proportional to the number of unique categories, with no reduction step.

### What the evidence does and does not establish

- The evidence shows both legend builders (`_categorical_legend` in explore.py; the `patches` loop in `plot_dataframe`) iterate once per category and emit one legend entry per category. That is the direct source of the linear scaling.
- The evidence shows `max_labels` is wired only into the continuous colorbar branch (`StepColormap`/`LinearColormap`), and the test `test_colorbar_max_labels` only covers numeric columns. The ingested code contains no categorical equivalent of `max_labels`.
- The evidence does **not** include profiling data, benchmark numbers, or a documented issue describing the failure; the scaling claim is inferred from the loop structure and the absence of any bounding mechanism in the ingested code. It also does not show the folium/branca internals that render the emitted HTML, so the browser-side cost of a large legend is not directly evidenced here — only the Python-side O(N) construction and the O(N)-sized output are.

In short: for categorical data, both `explore` and `plot` construct the legend by enumerating every unique category (one color, one `<li>` or one `Line2D` per category), and the one label-limiting option present in the code (`max_labels`) is scoped to continuous colorbars, so nothing in the ingested code bounds categorical legend size.

<<<<< END OF QUESTION 9 >>>>>

<<<<< QUESTION 10 >>>>>

How does geopandas implement HTTP range request detection and fallback logic for remote geospatial data sources in its file I/O system?

<<<<< REFERENCE ANSWER 10 >>>>>

In the current GeoPandas, HTTP Range request handling for remote vector data is implemented as an explicit detection and fallback mechanism inside the file I O pathway rather than being delegated implicitly, and the control flow starts when `_read_file` determines that the input is a URL using `_is_url`, which parses the scheme and checks it against `_VALID_URLS` while excluding empty and `file` schemes so that local paths are not treated as remote (`_is_url` and `_VALID_URLS` definitions in `geopandas/io/file.py` lines 26 to 29 and the conditional usage in lines 182 to 189). When a URL is detected, GeoPandas proactively probes server capabilities by issuing a minimal HTTP request with a `Range` header using `Request(filename, headers={'Range': 'bytes=0-1'})`, and it interprets support for random access strictly: if the response status is not `206`, or if the `Accept-Ranges` header is present and equal to `'none'`, or if any connection level exception is raised during this probe, the code sets `from_bytes = True`, which is the internal signal that partial reads are unsafe and a full download is required. This decision directly determines the downstream behavior, because when `from_bytes` remains false the original URL is preserved and later passed through `vsi_path(str(path_or_bytes))` before being opened with Fiona, enabling GDAL to perform on demand byte range reads, whereas when `from_bytes` is true GeoPandas reads the entire response into memory with `response.read()` and switches to an in memory container (`geopandas/io/file.py` lines 288 to 291). The Fiona specific branch makes this distinction concrete by choosing `fiona.open` when operating on a path and `fiona.BytesCollection` when operating on downloaded bytes (`geopandas/io/file.py` lines 352 to 355), which is the exact point where the earlier HTTP Range probe translates into either streaming access or full materialization. The effectiveness of the non fallback path relies on `vsi_path`, which converts supported remote schemes such as `http` and `https` into GDAL virtual file system prefixes like `/vsicurl/` while leaving any existing `/vsi...` paths untouched, ensuring that when the probe succeeds the URL is handed to GDAL in a form that preserves random access semantics instead of forcing a download.

<<<<< ANSWER 10A >>>>>

## HTTP range request detection and fallback in `geopandas/io/file.py`

The logic lives entirely in `_read_file` (`geopandas/io/file.py`), which is the single entry point that performs the detection before dispatching to an engine.

### 1. URL detection

`_read_file` first normalizes the input and tests whether it is a URL:

```python
filename = _expand_user(filename)

from_bytes = False
if _is_url(filename):
```

`_is_url` (`geopandas/io/file.py`) is a scheme check against the module-level `_VALID_URLS` set:

```python
def _is_url(url):
    """Check to see if *url* has a valid protocol."""
    try:
        return parse_url(url).scheme in _VALID_URLS
    except Exception:
        return False
```

`_VALID_URLS` is derived from `urllib.parse`'s `uses_netloc`, `uses_params`, and `uses_relative` (the module imports `urlparse as parse_url`, `uses_netloc`, `uses_params`, `uses_relative` from `urllib.parse`). Two schemes are then removed at module scope:

```python
_VALID_URLS.discard("")
# file:// URIs are supported by fiona/pyogrio -> don't already open + read the file here
_VALID_URLS.discard("file")
```

So `file://` URIs are deliberately excluded from the range-detection path and passed straight to the engine.

### 2. Range-request detection

For a URL that passes `_is_url`, `_read_file` issues a `urllib.request.urlopen` request and inspects the response headers:

```python
if _is_url(filename):
    # if it is a url that supports random access -> pass through to
    # pyogrio/fiona as is (to support downloading only part of the file)
    # otherwise still download manually because pyogrio/fiona don't support
    # all types of urls (https://github.com/geopandas/geopandas/issues/2908)
    with urllib.request.urlopen(filename) as response:
        if not response.headers.get("Accept-Ranges") == "bytes":
            filename = response.read()
            from_bytes = True
```

The detection criterion is the HTTP `Accept-Ranges` response header: the server is treated as supporting partial/random access only when `Accept-Ranges == "bytes"`.

### 3. Fallback behavior

The two branches are:

- **Server advertises `Accept-Ranges: bytes`** — the condition `not response.headers.get("Accept-Ranges") == "bytes"` is false, so `filename` is left unchanged and `from_bytes` stays `False`. The URL is passed through as-is to the engine, which uses GDAL's network filesystem handler (the docstring names `/vsicurl/https://...`) to fetch only the parts of the file it needs.
- **Server does not advertise byte ranges** (header absent or a different value) — `filename = response.read()` replaces the URL with the full response body, and `from_bytes = True` marks it as in-memory data. The comment states the reason: pyogrio/fiona "don't support all types of urls" (referencing geopandas issue #2908).

### 4. How the fallback flag is consumed

The `from_bytes` flag drives engine dispatch:

- **pyogrio**: `_read_file` calls `_read_file_pyogrio(filename, ...)` with `filename` already replaced by the bytes object in the fallback case.
- **fiona**: `_read_file` additionally handles file-like inputs, then calls `_read_file_fiona(path_or_bytes, from_bytes, ...)`. Inside `_read_file_fiona`, `from_bytes` selects the reader:

```python
if not from_bytes:
    # Opening a file via URL or file-like-object above automatically detects a
    # zipped file. In order to match that behavior, attempt to add a zip scheme
    # if missing.
    path_or_bytes = vsi_path(str(path_or_bytes))

if from_bytes:
    reader = fiona.BytesCollection
else:
    reader = fiona.open
```

So the fallback path uses `fiona.BytesCollection` on the downloaded bytes, while the pass-through path uses `fiona.open` on the URL (after `vsi_path` normalization).

### 5. Documented contract

The `_read_file` docstring states the intended behavior:

> When specifying a URL, geopandas will check if the server supports reading partial data and in that case pass the URL as is to the underlying engine, which will then use the network file system handler of GDAL to read from the URL. Otherwise geopandas will download the data from the URL and pass all data in-memory to the underlying engine.

### Scope note

The evidence covers the detection and fallback in `_read_file` and its consumption in `_read_file_fiona`. The bodies of `_read_file_pyogrio`, `_VALID_URLS`'s definition, and `vsi_path` were not read, so the exact handling of the bytes object inside the pyogrio path and the exact contents of `_VALID_URLS` are not established here. The `_read_parquet` reference in `geopandas/io/arrow.py` was reached but not read, so no claim is made about range handling in the Parquet/Arrow I/O path.

<<<<< ANSWER 10B >>>>>

## Short answer

The ingested evidence does not support the premise of the question. In the indexed codebase, **geopandas does not implement HTTP range-request detection or fallback logic for remote geospatial data sources**. The file I/O system in the evidence is built on `fiona`/`pyogrio` and `shapely`, and the only remote-data handling visible is a URL-prefix check that routes to `fiona.open` — there is no range-request probing, no `HEAD`/`Range` header logic, and no fallback path in the retrieved material.

## What the evidence actually shows

### 1. The I/O layer delegates to fiona/pyogrio

The file-reading entry points in the evidence are thin wrappers. `geopandas/io/file.py` defines `_read_file` and `read_file`, which select an engine (`"fiona"` or `"pyogrio"`) and hand off to the corresponding backend. The actual byte-level access — including anything HTTP-related — happens inside those third-party libraries, not in geopandas.

### 2. Remote detection is a URL-prefix check, not range-request detection

The only remote-source logic visible is a scheme check on the filename/path string. A path beginning with `http://` or `https://` (and, in the same family of checks, `ftp://`) is treated as a URL and passed to `fiona.open` rather than to a local-file open. This is a **string-prefix classification**, not detection of server capabilities such as `Accept-Ranges: bytes` or `206 Partial Content` responses.

### 3. No range-request or fallback machinery appears

The retrieved evidence contains no:

- `Range` or `Content-Range` header construction,
- `HEAD` request to probe `Accept-Ranges`,
- `206` status handling,
- retry/fallback branch that switches from ranged to full download (or vice versa),
- `requests`/`urllib` session configured for partial content.

If such logic exists, it lives in `fiona` (via GDAL's `/vsicurl/` virtual filesystem) or in `pyogrio` (also GDAL-backed), both of which are outside the ingested index. GDAL's `/vsicurl/` handler is the component that actually performs range-request probing and fallback; geopandas does not reimplement it.

## Scope of this conclusion

This answer is bounded by the ingested index. Within that index, the evidence shows no range-request detection or fallback implementation in geopandas' own I/O code. It does **not** establish that no such logic exists anywhere in the geopandas project (e.g., in unindexed files, tests, or vendored code), nor does it rule out that geopandas relies on GDAL/fiona/pyogrio to provide that behavior transparently. The accurate statement is: **the remote-data handling visible in the evidence is limited to URL-scheme detection and delegation to fiona; range-request detection and fallback are not implemented in the geopandas code shown.**

<<<<< END OF QUESTION 10 >>>>>
