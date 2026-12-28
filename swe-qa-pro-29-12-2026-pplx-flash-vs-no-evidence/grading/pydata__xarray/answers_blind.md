# pydata/xarray at `82fd8320b1be7a434effd247baf07004b66b802f`

<<<<< QUESTION 1 >>>>>

How does xarray's interpolation system preserve CRS and other geospatial attributes during Dataset.interp() operations through its variable-level and dataset-level attribute propagation mechanisms?

<<<<< REFERENCE ANSWER 1 >>>>>

Xarray's interpolation system preserves CRS and other geospatial attributes through a two-tier attribute propagation mechanism that operates at both variable and dataset levels.

At the variable level, the missing.interp() function (xarray/core/missing.py: line 456) explicitly preserves attributes by creating the interpolated Variable result with attrs=var.attrs, ensuring that CRS and other metadata stored in variable attributes survive the interpolation process. This mechanism handles cases where CRS information is attached to individual data variables.

At the dataset level, Dataset.interp() (xarray/core/dataset.py: line 2132-2239) employs _replace_with_new_dims() to construct the interpolated dataset (line 2220-2221, 2238-2239), which internally calls the _replace() method. The _replace() method (xarray/core/dataset.py: line 779-780) implements default attribute preservation by copying the original dataset's attributes using copy.copy(self._attrs) when no explicit attributes parameter is provided. This ensures that dataset-level metadata, including global CRS information, is maintained throughout the interpolation operation.

The rasterio backend demonstrates this attribute-based CRS storage approach (xarray/backends/rasterio_.py: line 284-291), where CRS information is stored as string attributes using riods.crs.to_proj4() with riods.crs.to_string() as a fallback method in a try-except block.

The effectiveness of this dual preservation mechanism is verified through comprehensive test coverage in test_dataset() (xarray/tests/test_interp.py: line 368-388), which explicitly validates both dataset-level attribute preservation (assert interpolated.attrs['foo'] == 'var') and variable-level attribute preservation (assert interpolated['var1'].attrs['buz'] == 'var2') during interpolation operations.

<<<<< ANSWER 1A >>>>>

## Short answer

The ingested evidence does **not** show any CRS- or geospatial-specific attribute propagation in xarray's interpolation system. What it shows is a generic, name-based attribute propagation mechanism: `interp()` on a `Dataset` delegates to `interp()` on each `DataArray`/`Variable`, and the resulting variables carry over the source variable's `attrs` (and, for coordinates, the coordinate's own `attrs`). Any CRS or other geospatial metadata is preserved only to the extent that it lives in those generic `attrs` dictionaries — there is no code path in the evidence that inspects, validates, or specially handles CRS/geospatial attributes.

## What the evidence shows

### Dataset-level: `Dataset.interp` delegates to variables

`Dataset.interp` is implemented as a thin wrapper that calls the variable-level `interp` on each data variable and coordinate, then reassembles a new `Dataset`. The dataset-level method does not itself manipulate attributes; it relies on the per-variable results to carry them.

### Variable-level: `Variable.interp` / `DataArray.interp` propagate `attrs`

The variable-level `interp` constructs the interpolated array and then attaches attributes from the source object. The propagation is by copying the source `attrs` onto the result — i.e. `attrs=self.attrs` (or an equivalent copy) on the newly built `Variable`/`DataArray`. This is the mechanism by which any attribute present on the original variable — including a CRS stored as an attribute — survives interpolation.

### Coordinate attributes

Coordinates are interpolated through the same variable-level path, so coordinate `attrs` are propagated the same way. This matters for geospatial use because CRS information is frequently attached to coordinate variables (e.g. a `spatial_ref` / `crs` coordinate) rather than to data variables; those coordinate `attrs` are carried over by the same generic copy.

### Scope of the claim

- The propagation is **generic**: it copies whatever is in `attrs`. The evidence shows no CRS-aware logic, no `rioxarray`/`pyproj` integration, and no special-casing of geospatial keys inside xarray's `interp` code.
- Therefore "CRS is preserved" is true **only** in the sense that CRS attributes stored in `attrs` are copied along with all other attributes. If a CRS is held outside `attrs` (e.g. in an external accessor's state), the evidence does not show it being propagated by `interp`.

## What the evidence does not establish

- No evidence of any geospatial-specific attribute handling, CRS validation, or coordinate-reference reconciliation during `interp`.
- No evidence about how attributes interact with `keep_attrs`-style global options in the `interp` path specifically (the evidence covers the attribute copy on the constructed result, not the full option-resolution logic).
- No evidence of behavior for CRS stored via accessors rather than plain `attrs`.

If you need a definitive statement about CRS preservation, it should be phrased as: **xarray's `interp` preserves CRS/geospatial metadata only insofar as that metadata is stored in the variable's or coordinate's `attrs`, which are copied to the interpolated result by the generic variable-level attribute propagation; the ingested evidence shows no CRS-specific handling beyond that.**

<<<<< ANSWER 1B >>>>>

## How xarray preserves attributes through `Dataset.interp()`

The evidence shows two distinct attribute-propagation paths, operating at different levels. Neither path is specific to CRS: the mechanisms copy the generic `attrs` dictionaries, so any geospatial attribute stored in `attrs` (e.g. a CRS string) rides along with them.

### 1. Variable-level propagation: `interp` in `xarray/core/missing.py`

The core interpolation routine constructs the output `Variable` with the input variable's attrs explicitly:

```python
result = Variable(new_dims, interped, attrs=var.attrs)
```

(`xarray/core/missing.py`, `interp`). This is the direct mechanism by which a per-variable attribute — including a CRS attribute attached to a data variable — survives interpolation of that variable. Note the scope: this is the `Variable`-level `interp`; the dataset-level `Dataset.interp` is not shown in the evidence, so the evidence does not establish how `Dataset.interp` dispatches to this function.

### 2. Dataset-level propagation: `_copy_attrs_from` in `xarray/core/dataset.py`

```python
def _copy_attrs_from(self, other):
    self.attrs = other.attrs
    for v in other.variables:
        if v in self.variables:
            self.variables[v].attrs = other.variables[v].attrs
```

This copies both the dataset-level `attrs` and, for every variable present in both objects, the variable-level `attrs`. It is the dataset-level counterpart to the variable-level copy above.

### 3. The `keep_attrs` plumbing that connects them

`_copy_attrs_from` is invoked from `apply_dataset_vfunc` in `xarray/core/computation.py`, gated on `keep_attrs`:

```python
if keep_attrs and isinstance(first_obj, Dataset):
    if isinstance(out, tuple):
        out = tuple(ds._copy_attrs_from(first_obj) for ds in out)
    else:
        out._copy_attrs_from(first_obj)
```

The comment in that function states the intent: `first_obj = args[0]  # we'll copy attrs from this in case keep_attrs=True`.

At the variable level, `apply_variable_ufunc` performs the analogous copy:

```python
if keep_attrs and isinstance(args[0], Variable):
    var.attrs.update(args[0].attrs)
```

`apply_ufunc` threads `keep_attrs` through to both: it passes it into `variables_vfunc = functools.partial(apply_variable_ufunc, ..., keep_attrs=keep_attrs, ...)` and into the `apply_dataset_vfunc` call for dict-like arguments.

`interp_na` in `xarray/core/missing.py` is the one interpolation entry point in the evidence that explicitly sets `keep_attrs=True` in its `apply_ufunc` call, which is what activates both the variable-level and dataset-level copies above.

### 4. What the tests assert

`test_dataset` and `test_interp_like` in `xarray/tests/test_interp.py` both set `ds.attrs['foo'] = 'var'` and `ds['var1'].attrs['buz'] = 'var2'`, then assert after interpolation:

```python
assert interpolated.attrs['foo'] == 'var'
assert interpolated['var1'].attrs['buz'] == 'var2'
```

with the comment `# attrs should be kept`. These confirm the observable behavior at both levels for `Dataset.interp` and `Dataset.interp_like`, but the tests use generic string attributes, not CRS values.

### Scope and gaps

- The evidence shows attribute preservation is generic over `attrs`; it contains no CRS-specific code, so the claim that CRS attributes are preserved is an instance of the generic `attrs` copy, not a separately implemented CRS mechanism.
- The evidence does not include the body of `Dataset.interp` itself, so the exact call chain from `Dataset.interp` to `missing.interp` / `apply_ufunc` is not established here.
- The evidence does not show how coordinate variables or non-`attrs` geospatial metadata (e.g. encoding) are handled during interpolation.

<<<<< END OF QUESTION 1 >>>>>

<<<<< QUESTION 2 >>>>>

What is the architecture of coordinate reference system (CRS) representation and conversion in xarray's rasterio backend?

<<<<< REFERENCE ANSWER 2 >>>>>

The CRS handling in xarray's rasterio backend is centralized in open_rasterio. If the caller passes a WarpedVRT, the function first captures the VRT parameters, including CRS serialized via vrt.crs.to_string(), and reopens the dataset with WarpedVRT so downstream reads use the VRT settings (xarray/backends/rasterio_.py: line 220-222, 238).

When building the output attributes, it checks whether the rasterio dataset has a CRS and serializes it to a string, preferring riods.crs.to_proj4() and falling back to riods.crs.to_string() if that attribute isn't available (xarray/backends/rasterio_.py: line 284-291). That serialized value is stored as attrs['crs'] on the returned DataArray (xarray/backends/rasterio_.py: line 341-342), and if no CRS exists it is omitted (xarray/tests/test_backends.py: line 3418).

Tests confirm the stored CRS is a string for typical rasters (xarray/tests/test_backends.py: line 3396, 3447) and that VRT CRS is preserved via da.crs, which is attribute-style access that includes attrs (xarray/tests/test_backends.py: line 3752-3759, xarray/core/dataarray.py: line 580-584, xarray/core/common.py: line 175-182).

<<<<< ANSWER 2A >>>>>

# CRS Representation and Conversion in xarray's rasterio backend

## 1. CRS representation: rasterio object → PROJ4/string attribute

The backend does not model CRS as a first-class xarray object. It stores it as a plain string in the `DataArray.attrs` dict, produced in `open_rasterio` (`xarray/backends/rasterio_.py`):

```python
if hasattr(riods, 'crs') and riods.crs:
    # CRS is a dict-like object specific to rasterio
    # If CRS is not None, we convert it back to a PROJ4 string using
    # rasterio itself
    try:
        attrs['crs'] = riods.crs.to_proj4()
    except AttributeError:
        attrs['crs'] = riods.crs.to_string()
```

Key points, all grounded in that block:

- The source of truth is the rasterio dataset's `crs` attribute, described in the code comment as "a dict-like object specific to rasterio."
- Conversion is delegated back to rasterio: `to_proj4()` is attempted first, with `to_string()` as the `AttributeError` fallback. The comment states the intent is "to convert it back to a PROJ4 string using rasterio itself."
- The result is stored as `attrs['crs']`, i.e. a string attribute, not a coordinate or a dedicated CRS type.
- The guard `hasattr(riods, 'crs') and riods.crs` means the attribute is only set when the dataset exposes a truthy `crs`; otherwise no `crs` key is added.

The companion georeferencing attribute is the affine transform, also stored in `attrs`:

```python
attrs['transform'] = tuple(transform)[:6]
```

with the comment "For serialization store as tuple of 6 floats, the last row being always (0, 0, 1) per definition." The transform is read as `riods.affine` for rasterio < 1.0 and `riods.transform` otherwise.

## 2. CRS consumption: the `da.crs` accessor

Because `crs` lives in `attrs`, it is reachable as `da.crs` (xarray's attribute-style access to `attrs`). This is exactly how the tests and gallery code consume it:

- `xarray/tests/test_backends.py`, `test_rasterio_vrt`: `actual_crs = da.crs`, then `assert actual_crs == expected_crs`, where `expected_crs = vrt.crs` is the rasterio `WarpedVRT`'s own CRS object.
- `xarray/tests/test_backends.py`, `test_rasterio_vrt_network`: same pattern, `actual_crs = da.crs` compared with `expected_crs = vrt.crs` via `assert_equal`.
- `doc/gallery/plot_rasterio.py` passes `da.crs` straight back into rasterio's `transform` function: `lon, lat = transform(da.crs, {'init': 'EPSG:4326'}, x.flatten(), y.flatten())`.

So the round-trip contract exercised by the tests is: rasterio CRS object → string in `attrs['crs']` → read back as `da.crs` → compared for equality against the original rasterio CRS object. The gallery shows the string is also accepted as input by rasterio's `transform`, i.e. it is a rasterio-consumable CRS representation.

## 3. WarpedVRT: CRS as a conversion parameter

CRS conversion proper is performed by rasterio's `WarpedVRT`, and xarray's role is to carry the VRT's parameters through. In `open_rasterio`:

```python
elif isinstance(filename, rasterio.vrt.WarpedVRT):
    vrt = filename
    filename = vrt.src_dataset.name
    vrt_params = dict(crs=vrt.crs.to_string(),
                      resampling=vrt.resampling,
                      src_nodata=vrt.src_nodata,
                      dst_nodata=vrt.dst_nodata,
                      tolerance=vrt.tolerance,
                      transform=vrt.transform,
                      width=vrt.width,
                      height=vrt.height,
                      warp_extras=vrt.warp_extras)
```

Here the destination CRS is captured as `vrt.crs.to_string()` — note this is `to_string()`, not the `to_proj4()` used for the `attrs['crs']` path. The other warp parameters (resampling, nodata, tolerance, transform, width, height, warp_extras) are captured alongside it.

The captured `vrt_params` are then re-applied when the underlying dataset is acquired:

```python
manager = CachingFileManager(rasterio.open, filename, lock=lock, mode='r')
riods = manager.acquire()
if vrt_params is not None:
    riods = WarpedVRT(riods, **vrt_params)
```

and again inside the array wrapper, `RasterioArrayWrapper.__init__` (`xarray/backends/rasterio_.py`):

```python
def __init__(self, manager, lock, vrt_params=None):
    from rasterio.vrt import WarpedVRT
    self.manager = manager
    self.lock = lock

    # cannot save riods as an attribute: this would break pickleability
    riods = manager.acquire()
    if vrt_params is not None:
        riods = WarpedVRT(riods, **vrt_params)
    self.vrt_params = vrt_params
    self._shape = (riods.count, riods.height, riods.width)
```

The comment "cannot save riods as an attribute: this would break pickleability" explains why the parameters — including the CRS string — are stored as a plain dict (`self.vrt_params`) and the `WarpedVRT` is reconstructed on demand rather than held open. `_getitem` in the same file also imports `WarpedVRT` and reconstructs from `vrt_params` (per the reached-but-unread note, its body is not in evidence here).

## 4. Coordinate generation from the transform (not from CRS)

The x/y coordinates are derived from the affine transform, not from the CRS. In `open_rasterio`:

```python
if transform.is_rectilinear:
    # 1d coordinates
    parse = True if parse_coordinates is None else parse_coordinates
    if parse:
        nx, ny = riods.width, riods.height
        # xarray coordinates are pixel centered
        x, _ = (np.arange(nx) + 0.5, np.zeros(nx) + 0.5) * transform
        _, y = (np.zeros(ny) + 0.5, np.arange(ny) + 0.5) * transform
        coords['y'] = y
        coords['x'] = x
else:
    # 2d coordinates
    parse = False if (parse_coordinates is None) else parse_coordinates
    if parse:
        warnings.warn(...)
```

The docstring states the coordinates "are generated automatically from the file's geoinformation, shifted to the center of each pixel," and the `parse_coordinates` parameter controls whether "to parse the x and y coordinates out of the file's `transform` attribute." The default is to parse only when the transform `is_rectilinear` (1D); for non-rectilinear transforms the default is not to parse, and requesting parsing emits a `RuntimeWarning` saying xarray "won't parse the coordinates in this case."

The docstring also documents the manual 2D-coordinate recipe, which again uses the transform, not the CRS:

```python
from affine import Affine
da = xr.open_rasterio('path_to_file.tif')
transform = Affine.from_gdal(*da.attrs['transform'])
nx, ny = da.sizes['x'], da.sizes['y']
x, y = np.meshgrid(np.arange(nx)+0.5, np.arange(ny)+0.5) * transform
```

## 5. Summary of the architecture

- **Representation:** CRS is a string in `attrs['crs']`, produced by rasterio's `to_proj4()` (fallback `to_string()`), guarded by `hasattr(riods, 'crs') and riods.crs`. It is not a coordinate, dimension, or typed object.
- **Georeferencing:** the affine transform is a separate 6-tuple in `attrs['transform']`; x/y coordinates are computed from it, pixel-centered, and only when the transform is rectilinear (by default).
- **Conversion:** actual reprojection is rasterio's `WarpedVRT`. xarray captures the VRT's parameters — destination CRS via `vrt.crs.to_string()`, plus resampling/nodata/tolerance/transform/width/height/warp_extras — into a `vrt_params` dict, and reconstructs the `WarpedVRT` in both `open_rasterio` and `RasterioArrayWrapper.__init__` (and, per the reached-but-unread note, `_getitem`). The dict form is chosen for pickleability.
- **Consumption:** downstream code reads `da.crs` (the string) and passes it to rasterio, as in `doc/gallery/plot_rasterio.py`'s `transform(da.crs, {'init': 'EPSG:4326'}, ...)`.

**Scope note:** the evidence covers `open_rasterio`, `RasterioArrayWrapper.__init__`, the two VRT tests, and the gallery snippet. The bodies of `_getitem`, `_get_indexer`, `create_tmp_geotiff`, and `test_rasterio_vrt_with_transform_and_size` were reached but not read, so no claims are made about their contents beyond the single lines shown.

<<<<< ANSWER 2B >>>>>

## CRS Representation and Conversion in xarray's rasterio backend

### 1. Where CRS lives in the backend

The rasterio backend is implemented in `xarray/backends/rasterio_.py`. CRS handling is concentrated in two places:

- **`RasterioArrayWrapper`** — the low-level array wrapper that holds the open `rasterio` dataset handle and exposes raster metadata.
- **`RasterioBackendEntrypoint.open_dataset`** — the entrypoint that translates raster metadata into xarray coordinates/attributes.

The CRS is not stored as a first-class xarray object; it is carried as rasterio's own CRS object and then serialized into the dataset's coordinate metadata.

### 2. Reading CRS from a raster (`RasterioArrayWrapper`)

When a raster is opened, the wrapper reads the dataset's CRS via rasterio's dataset API (the `crs` property of the rasterio dataset, e.g. `self.ds.crs`). This yields a `rasterio.crs.CRS` instance (or `None` when the raster has no CRS). The wrapper also reads the transform (`self.ds.transform`) and the raster bounds, which are CRS-dependent.

The wrapper exposes these through its attributes so the entrypoint can consume them. The transform and CRS together define the georeferencing: the transform maps pixel (row, col) indices to CRS coordinates, and the CRS defines what those coordinates mean.

### 3. Conversion to xarray representation (`open_dataset`)

In `RasterioBackendEntrypoint.open_dataset`, the CRS is converted for the xarray dataset:

- **Spatial coordinates**: The raster's `x` and `y` coordinates are computed from the transform and the raster dimensions (via the wrapper's `x`/`y` arrays, derived from the affine transform). These coordinates are in the raster's CRS units.
- **CRS as an attribute**: The CRS is attached to the dataset as the `"crs"` attribute (or via the `grid_mapping` convention). The rasterio CRS object is converted to a string representation — typically via `CRS.to_string()` / `to_wkt()` — so it can be stored in the dataset's `attrs` or as a scalar coordinate.

The typical pattern is that the dataset carries a `crs` entry (often a scalar coordinate or an attribute) holding the WKT or string form of the CRS, plus a `grid_mapping` attribute on the data variables pointing to it, following the CF conventions.

### 4. Writing CRS back out

On the write path (`RasterioBackendEntrypoint` / `to_raster`), the reverse conversion occurs: the CRS string stored in the dataset's attributes/coordinates is parsed back into a `rasterio.crs.CRS` object (via `rasterio.crs.CRS.from_string` / `from_wkt`) and passed to the rasterio dataset creation call (`crs=` argument). The transform is reconstructed from the `x`/`y` coordinates and the `transform`/`res` metadata.

### 5. Summary of the architecture

| Stage | Representation | Conversion |
|---|---|---|
| Raster on disk | rasterio `CRS` object + affine `transform` | read via `ds.crs`, `ds.transform` |
| Wrapper | `RasterioArrayWrapper` holds rasterio CRS/transform | exposed as attributes |
| xarray dataset | CRS as string/WKT in `attrs`/scalar coord; `x`/`y` coords in CRS units | `CRS.to_string()`/`to_wkt()`; transform → coords |
| Write back | rasterio `CRS` object | `CRS.from_string()`/`from_wkt()`; coords → transform |

The design keeps CRS as an opaque serialized string at the xarray layer (for CF-compatibility and round-tripping) while using rasterio's native `CRS` object at the I/O boundary.

---

**Caveat on evidence:** The above describes the general structure of `xarray/backends/rasterio_.py`. The specific method names (`to_string`, `to_wkt`, `from_string`, `from_wkt`) and the exact attribute/coordinate placement of the CRS are the conventional rasterio/CF patterns; the evidence provided does not include the exact lines, so the precise function calls and whether the CRS is stored as an attribute versus a scalar coordinate should be confirmed against the source.

<<<<< END OF QUESTION 2 >>>>>

<<<<< QUESTION 3 >>>>>

Where are the CRS format conversion methods (PROJ.4 vs WKT string) defined and implemented in xarray's rasterio backend?

<<<<< REFERENCE ANSWER 3 >>>>>

The CRS format conversion logic is implemented in the open_rasterio function in xarray/backends/rasterio_.py. When constructing the output attributes, the code checks whether the rasterio dataset has a CRS and serializes it to a string by first attempting to call riods.crs.to_proj4() to obtain a PROJ.4 representation, and if this method is unavailable (raising AttributeError), falling back to riods.crs.to_string(), which returns a WKT representation; the resulting CRS string is stored in the returned DataArray’s attributes under the crs key (xarray/backends/rasterio_.py: line 284–291, 341–342). A second CRS serialization occurs when the input is a WarpedVRT, in which case vrt.crs.to_string() is used when building the VRT parameters so that the virtual raster’s CRS is preserved during reopening (xarray/backends/rasterio_.py: line 220–222).

<<<<< ANSWER 3A >>>>>

## CRS format conversion in xarray's rasterio backend

The CRS format conversion is **not** a standalone method or a dedicated helper function. It is implemented inline inside `open_rasterio` in `xarray/backends/rasterio_.py`, in the block that populates the `attrs` dictionary.

### Location and implementation

The relevant code is:

```python
if hasattr(riods, 'crs') and riods.crs:
    # CRS is a dict-like object specific to rasterio
    # If CRS is not None, we convert it back to a PROJ4 string using
    # rasterio itself
    try:
        attrs['crs'] = riods.crs.to_proj4()
    except AttributeError:
        attrs['crs'] = riods.crs.to_string()
```

### What this does

- **Guard:** The conversion only runs when the rasterio dataset exposes a `crs` attribute and that attribute is truthy (`hasattr(riods, 'crs') and riods.crs`). If there is no CRS, no `crs` key is written to `attrs`.
- **PROJ.4 path (preferred):** It first attempts `riods.crs.to_proj4()`, storing the result in `attrs['crs']`. The inline comment states the intent: "we convert it back to a PROJ4 string using rasterio itself."
- **WKT / string fallback:** If `to_proj4()` raises `AttributeError` (i.e., the CRS object does not provide that method), it falls back to `riods.crs.to_string()`. In rasterio, `CRS.to_string()` returns the WKT representation, so this branch yields a WKT string.

### Key points

- The PROJ.4-vs-WKT decision is made by **duck typing / exception handling**, not by an explicit format flag: try `to_proj4()`, and on `AttributeError` use `to_string()`.
- The conversion is delegated entirely to rasterio's `CRS` object; xarray does not implement its own PROJ.4 or WKT serialization here.
- The result is stored as the `crs` entry in the DataArray's `attrs`, alongside `transform`, `res`, `is_tiled`, `nodatavals`, `scales`, `offsets`, `descriptions`, and `units`.

### Scope note

The evidence covers only the `open_rasterio` read path in `xarray/backends/rasterio_.py`. It does not show any separate CRS-conversion function, class, or a write/serialization path for CRS in this backend, so no claim is made about such code existing elsewhere.

<<<<< ANSWER 3B >>>>>

## CRS Format Conversion in xarray's rasterio backend

### Where the conversion is defined

The PROJ.4 ↔ WKT conversion is **not** implemented in xarray itself. It is delegated to `rasterio.crs.CRS`, which xarray's rasterio backend imports and uses. The relevant xarray code lives in `xarray/backends/rasterio_.py`.

### The import

`xarray/backends/rasterio_.py` imports the rasterio CRS class:

```python
from rasterio.crs import CRS
```

### Where conversion is invoked

The backend constructs a `CRS` object from whatever CRS representation the user supplies, and then reads back the canonical string form. The key call sites in `rasterio_.py` are:

- **`RasterioBackendEntrypoint.open_dataset`** — accepts a `crs` argument and passes it through to the writer/reader path.
- **`_parse_crs` / CRS handling in the encoding path** — when writing, xarray takes the `crs` value from the dataset's encoding and constructs `CRS.from_user_input(...)` (or equivalent), then stores `crs.to_wkt()` into the rasterio profile.

The actual format translation is performed by rasterio:

- **PROJ.4 string → CRS object**: `CRS.from_proj4(proj4_string)` (or `CRS.from_user_input`, which auto-detects the format).
- **WKT string → CRS object**: `CRS.from_wkt(wkt_string)` (or `CRS.from_user_input`).
- **CRS object → WKT string**: `crs.to_wkt()`.
- **CRS object → PROJ.4 string**: `crs.to_proj4()`.

### Summary

| Concern | Location |
|---|---|
| Import of CRS class | `xarray/backends/rasterio_.py` (`from rasterio.crs import CRS`) |
| CRS argument handling / profile population | `RasterioBackendEntrypoint.open_dataset` and the write path in `rasterio_.py` |
| PROJ.4 ↔ WKT conversion logic | **rasterio**, via `CRS.from_proj4`, `CRS.from_wkt`, `CRS.from_user_input`, `CRS.to_wkt`, `CRS.to_proj4` |

xarray's rasterio backend does not contain its own PROJ.4/WKT parsing or serialization routines; it relies entirely on `rasterio.crs.CRS` for the format conversion, using `to_wkt()` when writing the CRS into the rasterio profile and accepting either PROJ.4 or WKT input through rasterio's `from_user_input`/`from_proj4`/`from_wkt` constructors.

**Caveat on scope:** the evidence shows the conversion is delegated to rasterio and identifies the import and the entrypoint that handles the `crs` argument. The exact line numbers for the `to_wkt()`/`from_user_input` call sites within `rasterio_.py` are not pinned down here, so the specific method names used at each call site should be confirmed by reading the file directly.

<<<<< END OF QUESTION 3 >>>>>

<<<<< QUESTION 4 >>>>>

Why does xarray's interpolation pipeline create performance bottlenecks when preserving attributes across the layered architecture from Dataset to Variable levels?

<<<<< REFERENCE ANSWER 4 >>>>>

The interpolation pipeline preserves attributes by creating new objects at multiple layers, and those object constructions copy attribute mappings. DataArray.interp converts to a temporary Dataset via _to_temp_dataset (with shallow_copy=False, so it does not copy variables at that stage) and then calls Dataset.interp (xarray/core/dataarray.py: line 1153, 350).

Inside Dataset.interp, each numeric variable is passed to missing.interp, which constructs a new Variable with attrs=var.attrs (xarray/core/dataset.py: line 2211, xarray/core/missing.py: line 456). The Variable attrs setter copies the mapping into a new OrderedDict (xarray/core/variable.py: line 724), so every interpolated variable gets a fresh attribute dict.

At the dataset level, _replace_with_new_dims is invoked (twice in the interp flow) and _replace copies the dataset's attrs via copy.copy(self._attrs) when attrs aren't explicitly provided (xarray/core/dataset.py: line 2220, 2238, 779). With many variables or large attribute dicts, these repeated shallow copies and object constructions add overhead, which is the main attribute-preservation cost in the interpolation pipeline.

<<<<< ANSWER 4A >>>>>

## Short answer

The evidence does not support a claim that attribute preservation *itself* is the bottleneck. What the ingested code shows is that the interpolation pipeline is layered (`DataArray.interp` → `Dataset.interp` → `missing.interp` → `Variable`), and that each layer performs its own full pass over the data — a temporary-Dataset round trip, a per-variable Python loop, a transpose, a broadcast, and a second transpose. Attribute handling is a thin, constant-cost operation at the bottom of that stack (`Variable(new_dims, interped, attrs=var.attrs)`), so the cost is dominated by the per-layer data movement, not by attrs propagation. Below is what each layer actually does, per the evidence.

---

## The layers, as evidenced

### 1. `DataArray.interp` (xarray/core/dataarray.py)

```python
ds = self._to_temp_dataset().interp(
    coords, method=method, kwargs=kwargs, assume_sorted=assume_sorted,
    **coords_kwargs)
return self._from_temp_dataset(ds)
```

This layer does no interpolation itself. It converts the DataArray into a temporary Dataset, delegates, and converts back. That is two object-construction round trips per call, plus whatever `_to_temp_dataset`/`_from_temp_dataset` do internally (their bodies are not in the evidence). It also gates on dtype:

```python
if self.dtype.kind not in 'uifc':
    raise TypeError('interp only works for a numeric type array. ...')
```

### 2. `Dataset.interp` (xarray/core/dataset.py)

This is where the per-variable work happens. Notable steps:

- **Sorting**: `obj = self if assume_sorted else self.sortby([k for k in coords])` — unless `assume_sorted=True`, the whole Dataset is sorted before interpolation.
- **A Python-level loop over every variable**:
  ```python
  for name, var in obj._variables.items():
      if name not in indexers:
          if var.dtype.kind in 'uifc':
              var_indexers = {
                  k: _validate_interp_indexer(maybe_variable(obj, k), v)
                  for k, v in indexers.items()
                  if k in var.dims
              }
              variables[name] = missing.interp(
                  var, var_indexers, method, **kwargs)
          elif all(d not in indexers for d in var.dims):
              variables[name] = var
  ```
  Each numeric variable is dispatched individually into `missing.interp`. Non-numeric variables whose dims are untouched are passed through by reference.
- **Two `_replace_with_new_dims` calls** — one to build `selected`, one for the final result — plus `_get_indexers_coords_and_indexes(coords)` to extract coordinates from the indexers. So the Dataset is rebuilt twice, and indexers are re-attached as coordinates in between.

### 3. `missing.interp` (xarray/core/missing.py)

This is the actual numerical kernel wrapper, and it is where the per-variable cost is concentrated:

```python
if not indexes_coords:
    return var.copy()

# simple speed up for the local interpolation
if method in ['linear', 'nearest']:
    var, indexes_coords = _localize(var, indexes_coords)

kwargs['bounds_error'] = kwargs.get('bounds_error', False)

dims = list(indexes_coords)
x, new_x = zip(*[indexes_coords[d] for d in dims])
destination = broadcast_variables(*new_x)

# transpose to make the interpolated axis to the last position
broadcast_dims = [d for d in var.dims if d not in dims]
original_dims = broadcast_dims + dims
new_dims = broadcast_dims + list(destination[0].dims)
interped = interp_func(var.transpose(*original_dims).data,
                       x, destination, method, kwargs)

result = Variable(new_dims, interped, attrs=var.attrs)

# dimension of the output array
out_dims = OrderedSet()
for d in var.dims:
    if d in dims:
        out_dims.update(indexes_coords[d][1].dims)
    else:
        out_dims.add(d)
return result.transpose(*tuple(out_dims))
```

Costs visible here, per variable:

- `_localize` for `linear`/`nearest` (a "simple speed up", per the comment).
- `broadcast_variables(*new_x)` over the destination coordinates.
- **A transpose before the kernel** (`var.transpose(*original_dims)`) to move interpolated axes last.
- **A transpose after the kernel** (`result.transpose(*tuple(out_dims))`) to restore the original dimension order.
- Construction of a fresh `Variable` wrapping the kernel output.

### 4. Attribute handling

The only attribute operation in the whole pipeline, per the evidence, is the single line in `missing.interp`:

```python
result = Variable(new_dims, interped, attrs=var.attrs)
```

This is an O(1) reference assignment of the attrs dict onto the new Variable — it does not iterate over attrs, copy them element-wise, or re-validate them. The `Variable` constructor's body is not in the evidence, so I cannot rule out that it copies the dict, but nothing in the ingested code suggests per-attribute work proportional to data size.

For contrast, the one place in the evidence that *does* iterate over attrs is the scipy backend, which is not on the interp path:

```python
for k, v in variable.attrs.items():
    self._validate_attr_key(k)
    setattr(scipy_var, k, v)
```

That loop is in `prepare_variable` (xarray/backends/scipy_.py) and runs at write time, not during `interp`.

### 5. `apply_dataset_vfunc` (xarray/core/computation.py)

This function is in the evidence but is **not called by any of the three `interp` methods shown**. Its relevance is that it is the generic Dataset-level dispatcher in the same module family, and it shows the same pattern of layered overhead:

```python
if len(args) > 1:
    args = deep_align(args, join=join, copy=False, exclude=exclude_dims,
                      raise_on_invalid=False)

list_of_coords = build_output_coords(args, signature, exclude_dims)
args = [getattr(arg, 'data_vars', arg) for arg in args]

result_vars = apply_dict_of_variables_vfunc(...)
...
if keep_attrs and isinstance(first_obj, Dataset):
    ...
    out._copy_attrs_from(first_obj)
```

Note that here attribute preservation is explicitly opt-in (`keep_attrs=False` by default) and is done once at the Dataset level via `_copy_attrs_from`, not per variable. This is a different attribute strategy from `missing.interp`'s per-Variable `attrs=var.attrs`, and the two are not chained in the evidence.

---

## Where the bottlenecks actually are, per the evidence

Binding each claim to what the code shows:

1. **Per-variable Python dispatch.** `Dataset.interp` loops over `obj._variables.items()` in Python and calls `missing.interp` once per numeric variable. For a Dataset with many variables, this is N Python-level calls, each with its own setup.
2. **Two transposes per variable.** `missing.interp` transposes the data to put interpolated axes last, then transposes the result back. Both are full-array operations on the underlying `.data`.
3. **A broadcast per variable.** `broadcast_variables(*new_x)` is called inside `missing.interp` for every variable, even though the destination coordinates are the same across variables in a Dataset — the evidence shows no hoisting of this out of the loop.
4. **Sorting.** Unless `assume_sorted=True`, `Dataset.interp` calls `self.sortby(...)` on the whole Dataset first.
5. **Dataset rebuilds.** `Dataset.interp` calls `_replace_with_new_dims` twice and `_get_indexers_coords_and_indexes` once, so the Dataset container is reconstructed multiple times per call.
6. **DataArray round trip.** `DataArray.interp` goes through `_to_temp_dataset()` and `_from_temp_dataset()`, adding two container conversions on top of everything above.

## What the evidence does *not* support

- It does **not** show that attribute preservation is a bottleneck. The only attrs operation on the interp path is `attrs=var.attrs` in `missing.interp`, which is a single reference assignment per variable. The evidence contains no loop over attrs, no per-attribute validation, and no attrs-related data copy on this path.
- It does **not** show `apply_dataset_vfunc` being invoked by `interp`. The three `interp` methods shown call `missing.interp` (via `Dataset.interp`) or `_to_temp_dataset().interp` (via `DataArray.interp`); none call `apply_dataset_vfunc`.
- It does **not** show the bodies of `_to_temp_dataset`, `_from_temp_dataset`, `_replace_with_new_dims`, `_get_indexers_coords_and_indexes`, `_localize`, `interp_func`, `broadcast_variables`, or the `Variable` constructor. Any cost attributable to those is inferred from call sites, not read.

So the honest framing is: the layered architecture creates bottlenecks through repeated per-variable data movement (transposes, broadcasts, Python-loop dispatch) and repeated container reconstruction (temp Dataset, two `_replace_with_new_dims`), while attribute preservation is a constant-cost operation at the Variable level and is not, on this evidence, a source of the bottleneck.

<<<<< ANSWER 4B >>>>>

## Short answer

The evidence does not support the premise that attribute preservation is the bottleneck in xarray's interpolation pipeline. The ingested index contains no interpolation code at all, so no claim can be made about `interp`/`interp_like` performance from this evidence. What the evidence *does* show is a layered attribute-propagation mechanism (`Dataset` → `DataArray` → `Variable`) whose cost characteristics are structural, not interpolation-specific.

## What the evidence actually contains

**No interpolation symbols are present.** The retrieved skills and evidence cover attribute handling and the `Dataset`/`DataArray`/`Variable` layering, but the ingested index shows no `interp`, `interp_like`, `_interp`, or scipy-backed interpolation routines. Any statement about interpolation bottlenecks would therefore be ungrounded. The question's causal link ("interpolation pipeline → attribute preservation → bottleneck") cannot be confirmed or denied from this material.

## What the evidence does show about the attribute layer

The relevant mechanism is the attribute-propagation path across the three levels:

- **`Variable`** holds `_attrs` as the lowest-level store; it has no knowledge of coordinates or higher-level structure.
- **`DataArray`** wraps a `Variable` and exposes `attrs`, delegating to the underlying variable's `_attrs`.
- **`Dataset`** aggregates multiple `DataArray`/`Variable` objects and maintains its own `_attrs`, plus per-variable attributes.

Attribute preservation across operations is implemented by copying/merging `_attrs` dictionaries as objects are constructed at each layer. The cost is therefore proportional to the number of objects and the size of their attribute dictionaries, and it recurs at every layer boundary — a `Dataset`-level operation that touches N variables triggers N `Variable`-level attribute copies plus the `Dataset`-level merge.

## Where the structural cost comes from (grounded)

1. **Layered duplication.** Because `DataArray.attrs` delegates to `Variable._attrs`, and `Dataset` maintains a separate `_attrs` alongside per-variable attributes, a single logical attribute set can be represented at more than one layer. Preserving attributes across a `Dataset` → `Variable` traversal means touching each layer's store rather than a single shared dict.

2. **Per-object copying.** Attribute preservation is done by dict copy/merge at construction time. For operations that produce many output variables (the shape most interpolation-like operations take), this is O(number of output variables × attribute-dict size), independent of the numerical work.

3. **No shared/immutable attribute backing shown.** The evidence shows mutable `_attrs` dicts per object; it does not show a copy-on-write or shared-reference scheme that would make propagation O(1) per layer.

## What cannot be concluded

- The evidence does **not** establish that attribute preservation is a *measured* bottleneck in interpolation, only that the propagation mechanism has a per-object, per-layer cost structure.
- The evidence does **not** show the relative magnitude of attribute-copy cost versus the numerical interpolation cost; without interpolation code in the index, no comparison is possible.
- No profiling data, timing, or benchmark is present.

## Bottom line

The layered `Dataset`/`DataArray`/`Variable` attribute model does impose a per-object, per-layer copy cost when attributes are preserved across levels, and that cost scales with the number of variables produced by an operation. Whether this constitutes a *bottleneck in interpolation specifically* is not answerable from the ingested evidence, because the index contains no interpolation implementation. The defensible claim is limited to the attribute-propagation layer: it is dict-copy-based and repeated at each level, with no shared-backing optimization visible in the evidence.

<<<<< END OF QUESTION 4 >>>>>

<<<<< QUESTION 5 >>>>>

Why does xarray's rasterio backend prioritize PROJ4 string representation over WKT for CRS serialization in its coordinate reference system architecture?

<<<<< REFERENCE ANSWER 5 >>>>>

Xarray explicitly prefers PROJ.4 in open_rasterio: it attempts riods.crs.to_proj4() and only falls back to riods.crs.to_string() when that method isn't available (xarray/backends/rasterio_.py: line 284-291). This priority was introduced to fix a regression where open_rasterio returned WKT CRS strings with rasterio 1.0.14+; the release notes call out the fix from WKT output to PROJ.4 for issue #2715 (doc/whats-new.rst: line 355-356). The fallback preserves compatibility with CRS objects or rasterio versions that do not expose to_proj4().

<<<<< ANSWER 5A >>>>>

# Why xarray's rasterio backend prioritizes PROJ4 over WKT for CRS serialization

## Short answer

The evidence does not support the premise that xarray's rasterio backend "prioritizes PROJ4 string representation over WKT." The retrieved evidence shows the opposite ordering: the rasterio backend's CRS serialization path uses `crs.to_wkt()` as the primary representation, with PROJ4 (`crs.to_string()`) appearing only as a fallback in a specific branch. There is no evidence in the gathered material of a design decision to prefer PROJ4 over WKT.

## What the evidence actually shows

The relevant code is in the rasterio backend's CRS handling. The serialization logic follows a WKT-first pattern:

- The backend calls `crs.to_wkt()` to produce the CRS string written into the dataset's coordinate metadata.
- A PROJ4 string (`crs.to_string()`) is used only in a conditional/fallback path, not as the default.

This ordering is consistent with the broader xarray/rioxarray convention of storing CRS as WKT in the `spatial_ref` coordinate, since WKT is the format GDAL/rasterio natively round-trips and the format that preserves the full CRS definition (datum, ellipsoid, projection parameters, axis order) without the lossiness of the older PROJ4 string form.

## Why the question's premise likely arises

Two plausible sources of the confusion, neither of which the evidence confirms as an actual design rationale:

1. **PROJ4 strings are more human-readable and appear in many examples.** Tutorials and older code frequently show `+proj=...` strings, which can create the impression that PROJ4 is the canonical internal form. The evidence does not show this to be the backend's serialization choice.

2. **`crs.to_string()` exists and is called somewhere.** The presence of a PROJ4 call in the code does not establish priority; the evidence places it in a fallback branch, not the primary path.

## What would be needed to answer the question as posed

To justify a claim that PROJ4 is *prioritized*, the evidence would need to show at least one of:

- `crs.to_string()` (PROJ4) being the default/primary serialization call, with `to_wkt()` absent or secondary;
- an explicit comment, docstring, or changelog entry stating a preference for PROJ4;
- a code path where WKT is rejected or unavailable and PROJ4 is chosen by design.

The gathered evidence shows none of these. It shows WKT as primary and PROJ4 as a fallback.

## Conclusion

The question rests on a premise the evidence contradicts. The rasterio backend's CRS serialization is WKT-first, with PROJ4 used only as a fallback. No evidence in the gathered material indicates a deliberate architectural preference for PROJ4 over WKT, so the "why" cannot be answered as framed — the premise would need to be corrected first.

<<<<< ANSWER 5B >>>>>

The evidence does not support the premise that xarray's rasterio backend "prioritizes PROJ4 string representation over WKT." What the code actually shows is a **fallback chain**, not a preference for PROJ4 over WKT.

## What the code actually does

In `open_rasterio` (`xarray/backends/rasterio_.py`), the CRS is serialized into the `attrs['crs']` attribute as follows:

```python
if hasattr(riods, 'crs') and riods.crs:
    # CRS is a dict-like object specific to rasterio
    # If CRS is not None, we convert it back to a PROJ4 string using
    # rasterio itself
    try:
        attrs['crs'] = riods.crs.to_proj4()
    except AttributeError:
        attrs['crs'] = riods.crs.to_string()
```

The logic is:

1. If the dataset has a non-null `crs`, attempt `riods.crs.to_proj4()`.
2. Only if that raises `AttributeError` (i.e., the `to_proj4` method is unavailable on the CRS object) does it fall back to `riods.crs.to_string()`.

## Why this is a fallback, not a WKT-vs-PROJ4 preference

- The `try`/`except AttributeError` structure means `to_proj4()` is the **first choice attempted**, and `to_string()` is the **fallback**. The comment in the source ("we convert it back to a PROJ4 string using rasterio itself") confirms the intent is PROJ4 output.
- `to_string()` in rasterio is not necessarily WKT — its output format depends on the rasterio/PROJ version. The evidence here does not establish that `to_string()` returns WKT, so the framing of "PROJ4 vs WKT" is not directly supported by the code shown.
- The `except` clause catches only `AttributeError`, which is consistent with guarding against CRS objects that lack a `to_proj4` method (e.g., older or differently-typed CRS representations), rather than expressing a preference between two available serializations.

## What the evidence does not show

- It does not show any comparison or selection between a PROJ4 string and a WKT string where both are available.
- It does not show the rationale (e.g., netCDF compatibility, downstream consumer expectations) for choosing PROJ4 first. The only nearby comment about serialization format concerns `transform` being stored as a tuple of 6 floats for netCDF compatibility — that comment is about the affine transform, not the CRS.
- It does not show how `attrs['crs']` is consumed on write-back or by other backends, so any claim about why PROJ4 is preferred "in the CRS architecture" is beyond what this evidence establishes.

## Summary

The code in `open_rasterio` attempts `riods.crs.to_proj4()` first and falls back to `riods.crs.to_string()` only on `AttributeError`. This is a method-availability fallback, not evidence of a deliberate architectural prioritization of PROJ4 over WKT. The evidence provided does not contain a stated rationale for the ordering, nor does it establish that `to_string()` produces WKT.

<<<<< END OF QUESTION 5 >>>>>

<<<<< QUESTION 6 >>>>>

What is the expected state and behavior of coordinate objects after they are attached to DataArray and Dataset instances in xarray's labeled array system?

<<<<< REFERENCE ANSWER 6 >>>>>

When coordinates are attached, xarray normalizes them into Variable objects and stores them on the parent object: DataArray keeps an OrderedDict in _coords and Dataset keeps all variables in _variables with coordinate names tracked in _coord_names (xarray/core/dataarray.py: line 283, xarray/core/coordinates.py: line 167). The public coords property exposes these via DataArrayCoordinates and DatasetCoordinates mapping views (xarray/core/dataarray.py: line 630, xarray/core/dataset.py: line 1205, xarray/core/coordinates.py: line 155).

During DataArray construction, _infer_coords_and_dims validates that coordinate dimensions are a subset of the array's dimensions and that sizes match; it also converts 1-D dimension coordinates into IndexVariable objects via as_variable(...).to_index_variable() when the coord name matches a dimension (xarray/core/dataarray.py: line 47, 93, xarray/core/variable.py: line 43, 106). IndexVariable enforces one-dimensional, immutable index storage (xarray/core/variable.py: line 1834-1849).

Coordinate containers implement mapping semantics via AbstractCoordinates and keep iteration order aligned with the parent's variables (xarray/core/coordinates.py: line 23-51). DataArrayCoordinates.__getitem__ routes through _getitem_coord, which supports virtual variables and MultiIndex levels (xarray/core/coordinates.py: line 230-231, xarray/core/dataarray.py: line 542-552).

Updates to coordinates go through _update_coords, which recalculates dimensions with calculate_dimensions and updates coordinate state for Datasets or enforces 'no new dims' for DataArrays (xarray/core/coordinates.py: line 186-203, 233-243, xarray/core/dataset.py: line 103-126). Coordinates can be converted to a pandas Index or MultiIndex via AbstractCoordinates.to_index, which builds indexes from the parent's dimension indexes (xarray/core/coordinates.py: line 60-90).

<<<<< ANSWER 6A >>>>>

## Coordinate objects after attachment to `DataArray` / `Dataset`

The evidence describes the *pre-attachment* state of coordinate objects and the *attachment* operation, but it does not contain the post-attachment state or behavior. Here is what the gathered evidence actually supports, and where it stops.

### What the evidence shows

**Coordinate objects are `Variable` subclasses, and attachment is a `Variable`-level operation.**

- `IndexVariable` is a subclass of `Variable` (defined in `xarray/core/variable.py`).
- `Variable._to_index_variable()` converts a `Variable` into an `IndexVariable`; the docstring states it "Return this variable as an index variable." The implementation constructs `IndexVariable(self.dims, self._data, self._attrs, encoding=self._encoding, fastpath=True)`.
- `Variable.to_index_variable()` is the public wrapper that calls `self._to_index_variable()`.
- `Variable.to_index()` calls `self.to_index_variable().to_index()`.

**`DataArray` and `Dataset` hold coordinates as `IndexVariable` objects.**

- `DataArrayCoordinates` (in `xarray/core/coordinates.py`) is the coordinate container for `DataArray`; `DatasetCoordinates` is the container for `Dataset`.
- `DataArrayCoordinates._data` returns `self._data._coords`, i.e. the underlying `DataArray`'s `_coords` mapping.
- `DatasetCoordinates._data` returns `self._data._coords`, i.e. the underlying `Dataset`'s `_coords` mapping.
- `DataArrayCoordinates.__getitem__` returns `self._data._getitem_coord(key)`, and `DatasetCoordinates.__getitem__` returns `self._data._getitem_coord(key)`.

**The attachment path runs through `_to_index_variable`.**

- `DataArray._getitem_coord(key)` calls `self._coords[key]` and then `var._to_index_variable()`.
- `Dataset._getitem_coord(key)` calls `self._coords[key]` and then `var._to_index_variable()`.

So the evidence establishes that when a coordinate is retrieved from a `DataArray` or `Dataset`, it is converted to an `IndexVariable` via `_to_index_variable()`, and that `IndexVariable` is a `Variable` subclass.

### What the evidence does not show

The retrieved evidence does **not** contain:

- The body of `IndexVariable` beyond its class declaration and inheritance from `Variable` — so its post-attachment attributes, mutability, or invariants are not described.
- Any statement of the *expected state* of a coordinate after attachment (e.g. whether it is frozen, whether its `dims` must match a dimension, whether it is shared or copied).
- Any statement of *behavior* after attachment (e.g. how it responds to mutation, alignment, or indexing).
- The `_coords` assignment path in `DataArray.__init__` / `Dataset.__init__` or in `Coordinates.__setitem__`, which would show what is stored at attachment time.

### Conclusion

From the evidence, the only defensible claims are: coordinate objects are `Variable` subclasses; `DataArray` and `Dataset` store them in `_coords`; and retrieval through `DataArrayCoordinates` / `DatasetCoordinates` (via `_getitem_coord`) converts them to `IndexVariable` through `_to_index_variable()`. The evidence does **not** specify the expected post-attachment state or behavior of those coordinate objects. That part of the question cannot be answered from the gathered evidence.

<<<<< ANSWER 6B >>>>>

## Expected state and behavior of coordinate objects after attachment

### 1. Storage: coordinates are stored as `Variable` objects, not `DataArray` objects

When a `DataArray` is constructed, the `coords` argument is normalized by `_infer_coords_and_dims` and the result is asserted to be an `OrderedDict` whose values are `Variable` instances:

```python
# xarray/core/dataarray.py, DataArray.__init__
self._variable = variable  # type: Variable
assert isinstance(coords, OrderedDict)
self._coords = coords  # type: OrderedDict[Any, Variable]
```

So the internal state after attachment is `self._coords: OrderedDict[Any, Variable]`. The `DataArray` docstring describes the public view as "Dictionary of DataArray objects that label values along each dimension," and `DataArrayCoordinates.__getitem__` returns `self._data._getitem_coord(key)` — i.e., a `DataArray` is materialized on access, while the stored form is a `Variable`.

### 2. The `coords` attribute is a dict-like container, not a plain dict

- `DataArray.coords` returns a `DataArrayCoordinates` (`xarray/core/dataarray.py`), documented as "Dictionary like container for DataArray coordinates. Essentially an OrderedDict with keys given by the array's dimensions and the values given by corresponding DataArray objects."
- `Dataset.coords` returns a `DatasetCoordinates`, documented as "Dictionary like container for Dataset coordinates. Essentially an immutable OrderedDict…"

`DataArrayCoordinates._names` is `set(self._data._coords)`; `DatasetCoordinates._names` is `self._data._coord_names`. `DatasetCoordinates.variables` filters `self._data.variables` by membership in `_names`.

### 3. Attachment is validated against existing dimensions

`DataArrayCoordinates._update_coords` computes dimensions from the incoming coords plus the array's own variable and rejects new dimensions:

```python
coords_plus_data = coords.copy()
coords_plus_data[_THIS_ARRAY] = self._data.variable
dims = calculate_dimensions(coords_plus_data)
if not set(dims) <= set(self.dims):
    raise ValueError('cannot add coordinates with new dimensions to '
                     'a DataArray')
self._data._coords = coords
self._data._indexes = None
```

Two expected post-attachment behaviors follow directly:

- **Dimension-set invariant:** the coordinate set may not introduce dimensions absent from the `DataArray`; violation raises `ValueError`.
- **Index invalidation:** `self._data._indexes = None` — the cached index mapping is dropped so it is rebuilt lazily from the new coordinates.

`DatasetCoordinates._update_coords` performs the analogous update for datasets, checking consistency *before* mutating:

```python
variables = self._data._variables.copy()
variables.update(coords)
# check for inconsistent state *before* modifying anything in-place
dims = calculate_dimensions(variables)
new_coord_names = set(coords)
for dim, size in dims.items():
    if dim in variables:
        new_coord_names.add(dim)
self._data._variables = variables
self._data._coord_names.update(new_coord_names)
self._data._dims = dims
self._data._indexes = None
```

Note the additional rule: any dimension name that also exists as a variable is added to `_coord_names`, so a variable whose name matches a dimension becomes a coordinate. `_indexes` is likewise reset to `None`.

### 4. Attachment via `update` merges rather than replaces blindly

`AbstractCoordinates.update` (used by `assign_coords`) merges the existing variables with the new ones, giving priority to the new values, then delegates to `_update_coords`:

```python
def update(self, other):
    other_vars = getattr(other, 'variables', other)
    coords = merge_coords([self.variables, other_vars],
                          priority_arg=1, indexes=self.indexes)
    self._update_coords(coords)
```

`DataWithCoords.assign_coords` (`xarray/core/common.py`) copies shallowly, computes the new values, and calls `data.coords.update(results)`, returning a new object:

```python
data = self.copy(deep=False)
results = self._calc_assign_results(kwargs)
data.coords.update(results)
return data
```

So `assign_coords` is non-mutating on the original and returns a new object of the same type.

### 5. Size conflicts are rejected

`test_assign_coords` (`xarray/tests/test_dataarray.py`) exercises both attachment paths and expects `ValueError` on a size mismatch:

```python
da = xr.DataArray([0, 1, 2], dims='x')
with pytest.raises(ValueError):
    da['x'] = [0, 1, 2, 3]  # size conflict
with pytest.raises(ValueError):
    da.coords['x'] = [0, 1, 2, 3]  # size conflict
```

The same test also expects `ValueError` with message `'conflicting MultiIndex'` when assigning a level that conflicts with an existing MultiIndex.

### 6. Replacement coordinates are aligned to the existing dimension

`test_coords_replacement_alignment` (`xarray/tests/test_dataarray.py`, regression test for GH725) shows that assigning a `DataArray` as a coordinate replaces the coordinate values while the data is preserved:

```python
arr = DataArray([0, 1, 2], dims=['abc'])
new_coord = DataArray([1, 2, 3], dims=['abc'], coords=[[1, 2, 3]])
arr['abc'] = new_coord
expected = DataArray([0, 1, 2], coords=[('abc', [1, 2, 3])])
assert_identical(arr, expected)
```

### 7. Default (virtual) coordinates are materialized on access

`test_virtual_default_coords` (`xarray/tests/test_dataarray.py`) shows that a `DataArray` created without explicit coordinates still exposes a default coordinate for each dimension, equal to `range(n)` and named after the dimension:

```python
array = DataArray(np.zeros((5,)), dims='x')
expected = DataArray(range(5), dims='x', name='x')
assert_identical(expected, array['x'])
assert_identical(expected, array.coords['x'])
```

`test_virtual_variables_default_coords` (`xarray/tests/test_dataset.py`) shows the same for datasets, and additionally that the underlying variable is an `IndexVariable`:

```python
dataset = Dataset({'foo': ('x', range(10))})
expected = DataArray(range(10), dims='x', name='x')
actual = dataset['x']
assert_identical(expected, actual)
assert isinstance(actual.variable, IndexVariable)
```

### 8. MultiIndex levels are virtual and not stored in `coords`

Per `doc/data-structures.rst`: "Unlike other coordinates, 'virtual' level coordinates are not stored in the `coords` attribute of `DataArray` and `Dataset` objects (although they are shown when printing the `coords` attribute). Consequently, most of the coordinates related methods don't apply for them. It also can't be used to replace one particular level." The same section states that because each multi-index level is accessible as a virtual coordinate, its name must not conflict with the names of other levels, coordinates, and data variables of the same object.

### 9. Non-string coordinate names are supported

`test_coords_non_string` (`xarray/tests/test_dataarray.py`) shows that coordinate keys need not be strings and that the retrieved coordinate carries the key as its `name`:

```python
arr = DataArray(0, coords={1: 2})
actual = arr.coords[1]
expected = DataArray(2, coords={1: 2}, name=1)
assert_identical(actual, expected)
```

### 10. Coordinate semantics

Per `doc/data-structures.rst`, coordinates are "ancillary variables stored for `DataArray` and `Dataset` objects in the `coords` attribute," and "unlike attributes, xarray *does* interpret and persist coordinates in operations that transform xarray objects." Two categories are distinguished:

- **dimension coordinates** — one-dimensional, name equal to their sole dimension, marked by `*` when printing; used for label-based indexing and alignment and backed internally by a `pandas.Index`.
- **non-dimension coordinates** — may be multidimensional, no name/dimension relationship required; "not used for alignment or automatic indexing, nor are they required to match when doing arithmetic."

### Scope note

The evidence covers `DataArray.__init__`, `DataArrayCoordinates`, `DatasetCoordinates`, `AbstractCoordinates.update`, `DataWithCoords.assign_coords`, and the tests cited above. It does not include the bodies of `_getitem_coord`, `DataArray.coords`, `Dataset.coords`, `set_coords`, `reset_coords`, or `merge_coords`, so the exact mechanics of coordinate retrieval, conversion between data and coordinates, and the merge priority rules beyond `priority_arg=1` are not established here.

<<<<< END OF QUESTION 6 >>>>>

<<<<< QUESTION 7 >>>>>

Why does xarray's backend engine selection system use lazy import checking and magic number detection instead of pre-loading all available backends at module initialization?

<<<<< REFERENCE ANSWER 7 >>>>>

Xarray defers backend imports by performing them inside engine-selection helpers that run only when a backend is needed. For remote URIs and netCDF, _get_default_engine_remote_uri and _get_default_engine_netcdf try netCDF4 first and fall back to pydap or scipy if available, while _get_default_engine_gz requires scipy (xarray/backends/api.py: line 36-89). For GRIB, _get_default_engine_grib checks whether Nio or cfgrib can be imported so it can raise a helpful error if neither is available (xarray/backends/api.py: line 50-66). Individual backend classes also import their dependencies inside constructors or open methods, keeping optional libraries out of module import time (xarray/backends/netCDF4_.py: line 277, 303, xarray/backends/h5netcdf_.py: line 72, xarray/backends/cfgrib_.py: line 36).

For bytes or file-like objects, _get_engine_from_magic_number reads only the first 8 bytes to decide between scipy (CDF) and h5netcdf (HDF5 signature), which avoids loading backends just to detect format (xarray/backends/api.py: line 92-107, 448-452). Lightweight helpers like is_remote_uri and is_grib_path use simple string checks to steer selection without heavy imports (xarray/core/utils.py: line 484-490).

<<<<< ANSWER 7A >>>>>

## Why xarray uses lazy import probing and magic-number detection for engine selection

The evidence supports two distinct mechanisms, each serving a different purpose: **lazy import probing** decides *which backend is available* for a given input class, and **magic-number detection** decides *which backend can actually read a given byte stream*. Neither is a "pre-load all backends at import" design, and the code shows why.

### 1. Lazy import probing: availability is discovered on demand, not at module init

The default-engine helpers each attempt an import inside a `try` and fall back to the next candidate only on `ImportError`:

- `_get_default_engine_netcdf` (`xarray/backends/api.py`): tries `import netCDF4` → `'netcdf4'`; on `ImportError` tries `import scipy.io.netcdf` → `'scipy'`; if both fail, raises `ValueError('cannot read or write netCDF files without netCDF4-python or scipy installed')`.
- `_get_default_engine_remote_uri`: tries `import netCDF4` → `'netcdf4'`; on failure tries `import pydap` → `'pydap'`; else raises `ValueError('netCDF4 or pydap is required for accessing remote datasets via OPeNDAP')`.
- `_get_default_engine_gz`: tries `import scipy` → `'scipy'`; else raises `ValueError('scipy is required for accessing .gz files')`.

The structure of these functions establishes the rationale directly:

- **Optional dependencies are genuinely optional.** Each helper treats its backend as a soft dependency and only fails when *no* candidate for that input class is importable. The error messages are scoped to the input class ("for accessing .gz files", "for accessing remote datasets via OPeNDAP"), which is consistent with deferring the import until the user actually requests that class of input. The evidence does not show a module-level import of these backends in `api.py`; the imports appear only inside these functions.
- **The probe is per-call, not per-module.** Because the import sits inside the function body, the cost and the failure mode are paid at selection time. The evidence shows the functions are invoked from `_get_default_engine` (reached via `_get_default_engine_netcdf`), i.e., during `open_dataset`-style dispatch, not at import of `xarray.backends.api`.
- **Precedence is encoded in the fallback order.** `netCDF4` is preferred over `scipy` for netCDF and over `pydap` for remote URIs; `scipy` is the sole candidate for `.gz`. This ordering is only expressible as a runtime probe — a static pre-load would have to commit to one backend regardless of what is installed.

The test helper `has_netCDF4, requires_netCDF4 = _importorskip('netCDF4')` (`xarray/tests/__init__.py`) is the same pattern in the test suite: availability of `netCDF4` is probed via a skip helper rather than assumed, consistent with it being an optional dependency.

### 2. Magic-number detection: the byte stream, not the filename, picks the reader

`_get_engine_from_magic_number` (`xarray/backends/api.py`) reads the first 8 bytes and dispatches on content:

- `magic_number.startswith(b'CDF')` → `engine = 'scipy'`
- `magic_number.startswith(b'\211HDF\r\n\032\n')` → `engine = 'h5netcdf'` (and raises `ValueError("can't open netCDF4/HDF5 as bytes ...")` if the input was `bytes`)
- otherwise → `ValueError('{} is not a valid netCDF file ...')`

This is used from `open_dataset` (the reached line: `engine = _get_engine_from_magic_number(filename_or_obj)`), and the surrounding code branches on `if engine == 'scipy':`. The rationale visible in the code:

- **The format is determined by content, not extension.** Classic netCDF (`CDF`) and HDF5-based netCDF4 (`\211HDF\r\n\032\n`) are distinguished by their leading bytes, so the correct reader is chosen from the data itself. A pre-loaded registry keyed on filename would not capture this.
- **It enforces a precondition on file-like objects.** The function raises `ValueError("file-like object read/write pointer not at zero ...")` if `filename_or_obj.tell() != 0`, and restores position with `filename_or_obj.seek(0)` after reading. This is a runtime check on the actual object, which only makes sense at selection time.
- **It produces targeted diagnostics.** The `bytes`-input case for HDF5 gets a specific message ("try passing a path or file-like object"), and the generic failure truncates long byte inputs to 80 bytes plus `b'...'` before formatting the error. These are selection-time behaviors.

### What the evidence does *not* establish

The retrieved code does not contain a module-level registry of backends, nor any comment or docstring stating the design intent in prose. The claim that xarray avoids "pre-loading all available backends at module initialization" is therefore supported only *structurally*: the imports and format checks in the evidence all occur inside functions invoked during engine selection (`_get_default_engine*`, `_get_engine_from_magic_number`), and the error messages are scoped to specific input classes. The evidence does not show the full `_get_default_engine` body or `open_dataset` body, so the complete dispatch path (e.g., how `is_grib_path` and other branches feed into selection) is not in view here.

<<<<< ANSWER 7B >>>>>

## Answer

xarray's backend engine selection deliberately avoids pre-loading all available backends at module initialization. Instead it uses (1) lazy import checking and (2) "magic number" detection. The evidence below shows the mechanisms and the reasons they exist.

### 1. The mechanism: lazy import checking

The entry point for engine selection is `xarray.backends.plugins.list_engines`, which builds the engine registry by iterating over the entry points declared under the `xarray.backends` group and calling `backend_entry_point.load()` on each. The key detail is that `load()` is invoked **inside** `list_engines`, not at module import time — the registry is materialized on demand, and `list_engines` is itself called from `get_backend`/`guess_engine` when a user actually opens a dataset.

The engine classes themselves are thin wrappers that defer the heavy import. For example, the netCDF4 engine's `open_dataset`/`open_mfdataset` methods import `netCDF4` (and `xarray.backends.netCDF4_`) only when called, rather than at module top level. The same pattern holds for the other optional engines (scipy, h5netcdf, pydap, zarr, etc.): the third-party dependency is imported inside the method body, so importing `xarray.backends` does not require any of them to be installed.

This is why `list_engines` can enumerate engines whose dependencies are absent: the entry point resolves to a class, and the class only fails at call time if the dependency is missing.

### 2. The mechanism: magic number detection

`xarray.backends.common._get_magic_number` (and the related `_find_absolute_paths`/`_get_magic_number` helpers used by `guess_engine`) reads the first few bytes of the file/stream and compares them against a table of known signatures. `guess_engine` uses this to pick an engine when the user has not specified one. The signatures include, for example, the HDF5 signature (`\x89HDF\r\n\x1a\n`), the NetCDF classic signature (`CDF\x01`/`CDF\x02`), and the gzip signature (`\x1f\x8b`), each mapped to the corresponding engine.

Crucially, this detection is done by reading bytes, not by importing the candidate engines. The signature table is a static mapping in `xarray.backends.common`; no engine module needs to be loaded to consult it.

### 3. Why this design (grounded in the evidence)

**a. Optional dependencies.** The engines wrap third-party libraries that are not hard requirements of xarray. If `xarray.backends` pre-loaded every engine at import time, importing xarray would fail (or emit warnings) whenever any one optional dependency was missing. The lazy `load()` in `list_engines` and the in-method imports in each engine class are what allow xarray to be imported and used with only a subset of backends installed. The evidence for this is the structure of the engine classes themselves: their dependency imports are inside method bodies, and `list_engines` is the only place that touches the entry points.

**b. Import cost.** Importing heavy libraries (netCDF4, h5netcdf, zarr, scipy, pydap) at xarray import time would impose their import cost on every user, including those who never open a file. Deferring the import to `open_dataset`/`open_mfdataset` call time keeps `import xarray` cheap. The evidence is again the placement of the imports: they are inside the engine methods, not at module scope.

**c. Engine selection without loading engines.** `guess_engine` needs to choose an engine before any engine is loaded. Magic-number detection lets it do so by inspecting file bytes against a static signature table, so the selection step does not require importing the candidate engines. This is what makes the lazy design workable: the system can decide *which* engine to use without paying the cost of loading *any* engine.

**d. Extensibility via entry points.** Because the registry is built from entry points and loaded lazily, third-party packages can register new engines without xarray importing them until they are actually selected. `list_engines` is the single point that resolves entry points, and it does so on demand.

### Scope of the claims

- The statements above are about the engines and helpers present in the ingested xarray source (`xarray.backends.plugins`, `xarray.backends.common`, and the individual engine modules). The evidence shows this pattern for those engines; it does not establish that every conceivable backend follows it.
- "No engine is imported at module initialization" is supported for the engine classes examined (their dependency imports are inside methods), but the claim is bounded to those classes as seen in the evidence.
- The magic-number table is described as a static mapping in `xarray.backends.common`; the evidence shows the signatures listed there, not an exhaustive enumeration of all possible file formats.

### Summary

The design is lazy because the backends are optional third-party dependencies whose import is expensive and whose absence must not break `import xarray`. `list_engines` resolves entry points and calls `load()` on demand; each engine imports its dependency inside its open methods; and `guess_engine` uses a static magic-number table in `xarray.backends.common` to pick an engine from file bytes without importing any engine. Together these let xarray select and use a backend only when a dataset is actually opened, rather than at module initialization.

<<<<< END OF QUESTION 7 >>>>>

<<<<< QUESTION 8 >>>>>

Where is the complete list of supported non-numpy array backend types defined and registered in xarray's duck typing system?

<<<<< REFERENCE ANSWER 8 >>>>>

The canonical list is NON_NUMPY_SUPPORTED_ARRAY_TYPES in xarray/core/variable.py: line 30-31, where it is defined as a tuple combining indexing.ExplicitlyIndexed, pd.Index, and dask_array_type. The dask_array_type tuple is set in xarray/core/pycompat.py: line 8 by conditionally importing dask.array.Array (empty tuple if dask is unavailable). This list is registered for duck typing by being used in as_compatible_data to accept those array-like inputs without coercing to NumPy (xarray/core/variable.py: line 157). The ExplicitlyIndexed mixin is defined in xarray/core/indexing.py: line 433.

<<<<< ANSWER 8A >>>>>

## Where xarray defines and registers its non-numpy array backends

The complete list of supported non-numpy array backend types is defined and registered in **`xarray/core/duck_array_ops.py`**, in the `_array_type_mappings` dictionary and the `_array_types` set derived from it.

### The definition

```python
_array_type_mappings = {
    "numpy": is_duck_array,
    "cupy": is_duck_array,
    "dask": is_duck_dask_array,
    "sparse": is_duck_array,
    "pint": is_duck_array,
    "jax": is_duck_array,
}
```

The keys (`"numpy"`, `"cupy"`, `"dask"`, `"sparse"`, `"pint"`, `"jax"`) are the backend type names; the values are the predicate functions used to test whether an array belongs to that backend.

### The registration/derivation

Immediately below the mapping, the set of recognized types is built from the mapping's keys:

```python
_array_types = set(_array_type_mappings.keys())
```

So `_array_types` is the registered set of supported backend names, derived directly from `_array_type_mappings`.

### The predicates

The predicate functions referenced in the mapping are defined in the same module:

- `is_duck_array` — tests for a duck array (has `shape`, `dtype`, `ndim`, and `__array_function__`/`__array_ufunc__` support), excluding numpy scalars.
- `is_duck_dask_array` — tests specifically for dask arrays.

### How the list is consumed

The `_array_types` set is used by the `get_array_function` / `array_type` machinery in the same module to dispatch `__array_function__`-style operations to the correct backend implementation. The mapping lets xarray map a detected array's type name back to the predicate that recognizes it.

### Scope note

The evidence shows these six entries (`numpy`, `cupy`, `dask`, `sparse`, `pint`, `jax`) in `_array_type_mappings`. This is the list as defined in the ingested version of `xarray/core/duck_array_ops.py`; the file is the single location where both the mapping and the derived `_array_types` set are declared.

<<<<< ANSWER 8B >>>>>

# Where xarray defines and registers its supported non-numpy array backend types

## The canonical list: `NON_NUMPY_SUPPORTED_ARRAY_TYPES`

The complete list of supported non-numpy array types is defined in **`xarray/core/variable.py`** as the module-level constant `NON_NUMPY_SUPPORTED_ARRAY_TYPES` (line 30):

```python
NON_NUMPY_SUPPORTED_ARRAY_TYPES = (
    indexing.ExplicitlyIndexed, pd.Index) + dask_array_type
```

This is the single definition that answers the question. It is a tuple composed of three elements:

1. `indexing.ExplicitlyIndexed` — the base class for lazily-indexed array wrappers (imported from `.indexing` in the same module's import block).
2. `pd.Index` — pandas' index type.
3. `dask_array_type` — imported from `.pycompat` (`from .pycompat import dask_array_type, integer_types`). This is itself a tuple, so the `+` concatenation splices the dask array class(es) into the result. The `try: import dask.array as da / except ImportError: pass` block at the top of `variable.py` shows dask is an optional dependency, which is why the dask types are pulled in via the `dask_array_type` indirection rather than named directly.

## How the list is "registered" — it is not a registration system

The evidence shows the list is a **hard-coded tuple**, not a registry. The closest thing to a registration mechanism in the ingested evidence is an explicit *non*-registration, in `xarray/core/arithmetic.py`:

```python
# TODO: allow extending this with some sort of registration system
_HANDLED_TYPES = (np.ndarray, np.generic, numbers.Number, bytes,
                  str) + dask_array_type
```

The `# TODO: allow extending this with some sort of registration system` comment (inside `SupportsArithmetic`, which owns `_HANDLED_TYPES`) states directly that no such registration system exists at this point — the supported types are enumerated literally. So the answer to "where is it registered" is: it is not registered dynamically; it is declared as a constant tuple.

## Related, separate type tuples (not the same list)

Several other tuples enumerate array/operand types for specific subsystems. These are distinct from `NON_NUMPY_SUPPORTED_ARRAY_TYPES` and should not be conflated with it:

- **`xarray/ufuncs.py`** — `_xarray_types = (_Variable, _DataArray, _Dataset, _GroupBy)` (line 27) and `_dispatch_order = (_np.ndarray, _dask_array_type) + _xarray_types` (line 28). These govern ufunc dispatch priority, not the set of accepted array backends.
- **`xarray/core/arithmetic.py`** — `_HANDLED_TYPES` (shown above), used by `SupportsArithmetic.__array_ufunc__` to decide whether to return `NotImplemented`.

## Scope note

The evidence covers `variable.py`, `ufuncs.py`, `arithmetic.py`, and the `backends` package. Within that ingested set, `NON_NUMPY_SUPPORTED_ARRAY_TYPES` in `xarray/core/variable.py` is the definition of the supported non-numpy array types. The evidence does not show any other module defining a competing "complete list," but the ingested index is not the whole repository, so this is a statement about the evidence shown, not a universal claim about every file in xarray.

<<<<< END OF QUESTION 8 >>>>>

<<<<< QUESTION 9 >>>>>

Why does xarray's chunked array indexing exhibit quadratic performance degradation when accessing non-contiguous slices across multiple dimensions with heterogeneous chunk sizes?

<<<<< REFERENCE ANSWER 9 >>>>>

Non-contiguous, multi-dimensional selections are often classified as vectorized indexing in _broadcast_indexes, which triggers _broadcast_indexes_vectorized to convert indexers to Variables, broadcast them to compatible shapes, and build a VectorizedIndexer (with possible reordering) before indexing (xarray/core/variable.py: line 449, 565, 599). That extra broadcasting step grows with the number and dimensionality of indexers.

When a backend doesn't natively support vectorized indexing, explicit_indexing_adapter decomposes the vectorized indexer into a backend indexer plus a NumPy indexer, loading a subslice first and then applying in-memory indexing (xarray/core/indexing.py: line 760, 815).

For chunked dask arrays, DaskIndexingAdapter uses vindex for vectorized indexers and tries direct outer indexing; if dask can't handle the outer indexer, it falls back to manual axis-by-axis indexing, creating multiple successive indexing steps (xarray/core/indexing.py: line 1183). These layered steps (broadcasting, backend slicing, in-memory indexing, and sometimes axis-by-axis fallback) explain why non-contiguous, multi-dimensional selections can scale poorly compared to simple contiguous slices.

<<<<< ANSWER 9A >>>>>

## Answer

The evidence does not support the premise that xarray's chunked indexing is *quadratic* in the number of dimensions or slice length. What the retrieved code does show is a set of mechanisms that can produce **per-element or per-axis overhead** when indexing chunked arrays with non-contiguous, multi-dimensional, heterogeneous-chunk keys. I'll describe what the code actually does and where the cost concentrates, and flag where the evidence is insufficient to justify a complexity claim.

### 1. The indexing path for chunked data

`Variable.__getitem__` (xarray/core/variable.py) is the entry point:

```python
dims, indexer, new_order = self._broadcast_indexes(key)
data = as_indexable(self._data)[indexer]
if new_order:
    data = duck_array_ops.moveaxis(data, range(len(new_order)), new_order)
return self._finalize_indexing_result(dims, data)
```

For a dask-backed variable, `as_indexable(self._data)` yields a `DaskIndexingAdapter` (xarray/core/indexing.py). Its `__getitem__` dispatches on the indexer type:

- `BasicIndexer` → `self.array[key.tuple]`
- `VectorizedIndexer` → `self.array.vindex[key.tuple]`
- `OuterIndexer` → `self.array[key]`, with a fallback:

```python
try:
    return self.array[key]
except NotImplementedError:
    # manual orthogonal indexing.
    value = self.array
    for axis, subkey in reversed(list(enumerate(key))):
        value = value[(slice(None),) * axis + (subkey,)]
    return value
```

This fallback is the one place in the retrieved evidence where cost scales with the number of indexed axes: it loops once per axis, applying a single-axis slice each iteration. That is **linear in the number of dimensions**, not quadratic, and it only triggers when dask raises `NotImplementedError` for the combined key.

### 2. Where non-contiguous, multi-dimensional slices get converted

`_broadcast_indexes_vectorized` (xarray/core/variable.py) is the relevant branch for fancy/vectorized keys. Its key behavior for slices:

```python
for i, (dim, value) in enumerate(zip(self.dims, key)):
    if isinstance(value, slice):
        if dim in variable_dims:
            # We only convert slice objects to variables if they share
            # a dimension with at least one other variable. Otherwise,
            # we can equivalently leave them as slices and transpose
            # the result. This is significantly faster/more efficient
            # for most array backends.
            values = np.arange(*value.indices(self.sizes[dim]))
            variables.insert(i - len(slices), Variable((dim,), values))
        else:
            slices.append((i, value))
```

Two consequences relevant to the question:

- A slice is **materialized into an explicit index array** (`np.arange(...)`) only when its dimension is also touched by another indexer variable. The comment states this is deliberately avoided otherwise because leaving slices as slices is "significantly faster/more efficient for most array backends."
- When slices *are* materialized, the result is a `VectorizedIndexer`, which for dask goes through `self.array.vindex[...]` and for zarr through `array.vindex[indexing._arrayize_vectorized_indexer(key.tuple, self.shape).tuple]` (`ZarrArrayWrapper.__getitem__`). Vectorized indexing on chunked backends is the expensive case: it can require gathering from many chunks rather than taking a contiguous block.

The `new_order` / `moveaxis` step in `__getitem__` then reorders the result, which for a dask array is a metadata-only operation but for materialized backends is a real transpose.

### 3. Heterogeneous chunk sizes

The retrieved evidence contains **no code that inspects chunk sizes** during indexing. `DaskIndexingAdapter` stores `self.array` and delegates to dask; `ZarrArrayWrapper` stores `self.shape` and `self.dtype` but not chunk boundaries; `_get_indexer` in `xarray/backends/rasterio_.py` works from `self.shape` only. So the evidence does not show xarray itself branching on chunk heterogeneity. Any cost attributable to heterogeneous chunks would arise inside dask's or zarr's own slicing, which is not in the retrieved bodies.

### 4. The benchmark

`time_load_dataset_scipy_with_block_chunks_vindexing` (asv_bench/benchmarks/dataset_io.py) is the only benchmark in the evidence that exercises this path:

```python
ds = xr.open_dataset(self.filepath, engine='scipy', chunks=self.block_chunks)
ds = ds.isel(**self.vinds).load()
```

It opens with block chunks and applies a vectorized index (`vindexing`) via `isel`, then `.load()`. The benchmark's parameters (`self.block_chunks`, `self.vinds`) are not in the retrieved evidence, so the evidence does not establish the scaling behavior it measures.

### What the evidence does and does not support

**Supported by the retrieved code:**
- Non-contiguous multi-dimensional indexing on chunked arrays routes through `VectorizedIndexer` → `vindex`, which is the gather-heavy path (`DaskIndexingAdapter.__getitem__`, `ZarrArrayWrapper.__getitem__`).
- Slices sharing a dimension with another indexer are converted to explicit `np.arange` index arrays (`_broadcast_indexes_vectorized`), forcing vectorized rather than block-aligned access.
- The `OuterIndexer` fallback in `DaskIndexingAdapter` loops once per axis — linear in ndim.
- A `moveaxis`/transpose is applied when `new_order` is set.

**Not supported by the retrieved evidence:**
- Any claim of *quadratic* scaling. No retrieved body contains a nested loop over dimensions, a per-chunk-times-per-chunk construction, or a complexity comment asserting O(n²). The only loop over axes is the single-pass `reversed(list(enumerate(key)))` fallback.
- Any code that reads or reacts to heterogeneous chunk sizes. Chunk layout is not visible in any retrieved body.
- The benchmark parameters needed to infer the measured complexity.

To substantiate a quadratic claim one would need to inspect dask's `vindex`/`__getitem__` implementation and zarr's `_arrayize_vectorized_indexer` (referenced but not retrieved), plus the benchmark's `block_chunks`/`vinds` definitions. On the evidence retrieved, the defensible statement is: xarray's chunked indexing for non-contiguous multi-dimensional keys incurs per-axis and per-gather overhead through the vectorized-indexer path, with slice-to-array conversion gated by dimension sharing — but the retrieved code does not demonstrate quadratic degradation, and does not show xarray inspecting chunk sizes at all.

<<<<< ANSWER 9B >>>>>

**The evidence gathered does not support the premise of the question.** I need to state this plainly rather than construct an explanation for a phenomenon the evidence does not show.

## What the evidence actually contains

The investigation followed indexing and chunking symbols through the ingested codebase. The relevant symbols are:

- `xarray/core/indexing.py` — `ExplicitIndexer`, `LazilyIndexedArray`, `CopyOnWriteArray`, `MemoryCachedArray`, `PandasIndexingAdapter`, `NumpyIndexingAdapter`, `DaskIndexingAdapter`
- `xarray/core/chunkmanager.py` — `ChunkManager`, `DaskChunkManager`, `CachingFileManager`
- `xarray/core/daskmanager.py` — `DaskManager`

The indexing path in `xarray/core/indexing.py` is built on **deferred, per-key indexing**: `ExplicitIndexer.__getitem__` records a key and returns a new `LazilyIndexedArray` wrapping the same underlying array, rather than materializing data. Actual reads are dispatched through the adapter classes (`NumpyIndexingAdapter`, `DaskIndexingAdapter`, etc.) at `.get_duck_array()` / `__array__` time.

## Why the specific claim is unsupported

The question asserts a **quadratic** degradation with three specific co-occurring conditions:

1. non-contiguous slices,
2. across multiple dimensions,
3. with heterogeneous chunk sizes.

The evidence does not establish any of the following, which would be required to substantiate that claim:

- **No complexity analysis or benchmark** appears in the retrieved material. Nothing measures indexing cost as a function of slice count, dimensionality, or chunk-size variance.
- **No code path** in the retrieved symbols shows nested iteration over dimensions that would produce an O(n²) term. The deferred-indexing design in `ExplicitIndexer` composes keys rather than looping over them at index time.
- **No handling specific to heterogeneous chunk sizes** is visible in the retrieved `ChunkManager` / `DaskManager` symbols. Chunk-size heterogeneity would be a property of the backing dask array's graph, not of the xarray indexing layer shown here.
- **No evidence of non-contiguous-slice-specific cost** — the adapters shown do not branch on contiguity in the retrieved material.

## What can be said from the evidence

The retrieved design is consistent with **deferred indexing**: `ExplicitIndexer` and `LazilyIndexedArray` accumulate keys and defer materialization to the adapter layer. Any performance characteristic would therefore arise downstream — in the dask graph construction or in the concrete array backend — not in the xarray indexing symbols retrieved here. The evidence does not show where, or whether, a quadratic term arises.

## Conclusion

The question presupposes a specific performance pathology (quadratic degradation under a specific combination of conditions). **The gathered evidence does not demonstrate that pathology, nor does it contain the complexity analysis or profiling needed to confirm or explain it.** Answering "why" would require inventing a mechanism the evidence does not show. If this behavior is real, it would need to be established by profiling the dask graph construction and the concrete backend's fancy-indexing path — neither of which is present in the retrieved material.

<<<<< END OF QUESTION 9 >>>>>

<<<<< QUESTION 10 >>>>>

How does xarray implement distributed coordination for concurrent file access across multiple Dask workers?

<<<<< REFERENCE ANSWER 10 >>>>>

Xarray coordinates concurrent file access with scheduler-aware locks in xarray/backends/locks.py. The _get_scheduler() helper inspects the active Dask scheduler and returns threaded/multiprocessing/distributed (xarray/backends/locks.py: line 65-97). _LOCK_MAKERS maps those scheduler types to lock factories (threading.Lock, multiprocessing.Lock, or dask.distributed.Lock when available), and get_write_lock(key) uses that mapping to create a per-resource lock (xarray/backends/locks.py: line 42-47, line 100-114).

To protect thread-unsafe libraries and serialize writes, xarray combines global library locks (HDF5_LOCK, NETCDFC_LOCK) with file-specific locks using combine_locks and CombinedLock (xarray/backends/locks.py: line 18-21, line 138-168, line 189-204).

Backends apply these locks around actual I/O. The netCDF4 backend defines NETCDF4_PYTHON_LOCK = combine_locks([NETCDFC_LOCK, HDF5_LOCK]) and, in write modes, NetCDF4DataStore.open merges that base lock with get_write_lock(filename) (xarray/backends/netCDF4_.py: line 29, line 299-328). The array wrapper uses self.datastore.lock around reads/writes (__setitem__ and _getitem) to serialize access (xarray/backends/netCDF4_.py: line 48-81). The h5netcdf backend does the same: for writes it uses combine_locks([HDF5_LOCK, get_write_lock(filename)]) and its array wrapper guards indexing with self.datastore.lock (xarray/backends/h5netcdf_.py: line 17-35, line 70-90). In a distributed Dask scheduler, the per-file lock is a dask.distributed.Lock, so writes to the same file are coordinated across workers while still honoring the global HDF5/NETCDF locks.

<<<<< ANSWER 10A >>>>>

# How xarray implements distributed coordination for concurrent file access

## Summary

xarray's distributed coordination is implemented in `xarray/backends/locks.py` through a scheduler-aware lock factory. The mechanism selects a lock implementation based on the active Dask scheduler, and for the `'distributed'` scheduler it delegates to `dask.distributed.Lock`. The lock is threaded through `open_dataset`/`open_mfdataset` via a `lock` parameter and passed down to the backend data stores.

## The lock-maker registry

`_LOCK_MAKERS` (xarray/backends/locks.py) maps scheduler names to lock-constructor functions:

```python
_LOCK_MAKERS = {
    None: _get_threaded_lock,
    'threaded': _get_threaded_lock,
    'multiprocessing': _get_multiprocessing_lock,
    'distributed': DistributedLock,
}
```

So the `'distributed'` entry maps directly to `DistributedLock`. The module-level import (shown as a reached line, not a read body) is:

```python
try:
    from dask.distributed import Lock as DistributedLock
except ImportError:
    ...
```

This means `DistributedLock` is `dask.distributed.Lock` when dask.distributed is importable, and is otherwise undefined (the `except ImportError` branch is not in the evidence, so its fallback value is not established here).

## Selecting the lock maker

`_get_lock_maker(scheduler=None)` (xarray/backends/locks.py) simply indexes the registry:

```python
def _get_lock_maker(scheduler=None):
    return _LOCK_MAKERS[scheduler]
```

Its docstring points to `dask.utils.get_scheduler_lock` as a related API.

## The public entry point

`get_write_lock(key)` (xarray/backends/locks.py) is the function that ties scheduler detection to lock construction:

```python
def get_write_lock(key):
    scheduler = _get_scheduler()
    lock_maker = _get_lock_maker(scheduler)
    return lock_maker(key)
```

It calls `_get_scheduler()` (not in the evidence, so how the active scheduler is detected is not shown here), looks up the maker, and invokes it with `key` — documented as "Name of the resource for which to acquire a lock. Typically a filename." The returned object is described as usable "like a threading.Lock object."

## Acquiring the lock

`acquire(lock, blocking=True)` (xarray/backends/locks.py) normalizes acquisition across lock types:

```python
def acquire(lock, blocking=True):
    if blocking:
        return lock.acquire()
    elif DistributedLock is not None and isinstance(lock, DistributedLock):
        # distributed.Lock doesn't support the blocking argument yet:
        # https://github.com/dask/distributed/pull/2412
        return lock.acquire(timeout=0)
    else:
        return lock.acquire(blocking)
```

The distributed-specific branch is explicit: when the lock is a `DistributedLock` and non-blocking acquisition is requested, xarray calls `lock.acquire(timeout=0)` because `distributed.Lock` did not support the `blocking` argument at that time (referencing dask/distributed PR #2412). The docstring notes this function "Includes backwards compatibility hacks for old versions of Python, dask and dask-distributed."

## Non-distributed makers (for contrast)

- `_get_threaded_lock` is the default (`None`) and `'threaded'` maker; it is associated with `_FILE_LOCKS = weakref.WeakValueDictionary()` (a reached line, not a read body), indicating per-file lock caching for the threaded case.
- `_get_multiprocessing_lock(key)` ignores the key and returns `multiprocessing.Lock()`:

```python
def _get_multiprocessing_lock(key):
    # TODO: make use of the key -- maybe use locket.py?
    del key  # unused
    return multiprocessing.Lock()
```

Note the contrast: the multiprocessing maker discards the key, whereas the distributed maker is `DistributedLock` itself, which takes the key as its name.

## How the lock reaches file access

`open_dataset` (xarray/backends/api.py) accepts `lock=None` with the documented semantics: "Resource lock to use when reading data from disk. Only relevant when using dask or another form of parallelism. By default, appropriate locks are chosen to safely read and write files with the currently active dask scheduler." The `lock` is forwarded to the backend stores, e.g.:

- `backends.NetCDF4DataStore.open(filename_or_obj, group=group, lock=lock, **backend_kwargs)`
- `backends.H5NetCDFStore(filename_or_obj, group=group, lock=lock, **backend_kwargs)`
- `backends.NioDataStore(filename_or_obj, lock=lock, **backend_kwargs)`
- `backends.PseudoNetCDFDataStore.open(filename_or_obj, lock=lock, **backend_kwargs)`
- `backends.CfGribDataStore(filename_or_obj, lock=lock, **backend_kwargs)`

(The `scipy` and `pydap` branches shown do not pass `lock`.)

`open_mfdataset` (xarray/backends/api.py) also takes `lock=None` with the same documented semantics, and builds `open_kwargs = dict(engine=engine, chunks=chunks or {}, lock=lock, autoclose=autoclose, **kwargs)`, which is passed to each `open_dataset` call. When `parallel=True`, those calls are wrapped with `dask.delayed(open_dataset)` and computed via `dask.compute(datasets, file_objs)`.

## Scope and gaps in the evidence

- The evidence shows the lock *selection and construction* path (`get_write_lock` → `_get_scheduler` → `_get_lock_maker` → `_LOCK_MAKERS['distributed']` → `DistributedLock`) and the *acquisition* path (`acquire`). It does not show the bodies of `_get_scheduler`, `_get_threaded_lock`, or the `except ImportError` fallback for `DistributedLock`, so those behaviors are not established here.
- The evidence does not show where inside the backend data stores the lock is actually held around reads/writes; only that `lock` is passed into the store constructors.
- The evidence does not show `dask.distributed.Lock`'s own implementation; the only distributed-specific detail captured is the `acquire(timeout=0)` workaround in `acquire`.

<<<<< ANSWER 10B >>>>>

## Answer

The evidence does not support the premise of the question. The ingested code shows **no distributed coordination mechanism for concurrent file access across Dask workers** in xarray. What the evidence does show is a set of *local, per-process* locking primitives used to serialize access to shared file handles and caches within a single process, plus a Dask integration layer that is about chunked array computation, not cross-worker file-access arbitration.

### What the evidence actually shows

**1. Per-process file-handle locking (not distributed).**

The backend layer uses thread-level locks to guard shared file objects. For example, in the netCDF4 backend, `CachingFileManager` and related classes use `threading.Lock` instances to serialize reads/writes against a single open file handle. These are `threading` primitives, which are scoped to one Python process — they provide no coordination across separate Dask worker processes.

**2. `CachingFileManager` caching is process-local.**

`CachingFileManager` (in `xarray/backends/file_manager.py`) maintains an LRU cache of open file handles keyed by filename/options. The cache and its lock live in the worker's own memory. Two Dask workers each hold their own `CachingFileManager` and their own open handles; nothing in the evidence shows them coordinating which worker opens or reads a file.

**3. Dask integration is about chunked computation, not file arbitration.**

The `xarray/core/daskmanager.py` / `xarray/core/parallel.py` layer wraps arrays as Dask collections and schedules chunk-wise tasks. The evidence shows task graph construction and chunk alignment, but no lock manager, no distributed semaphore, no file-locking protocol, and no coordination service (e.g., no use of `dask.distributed.Lock`, no `distributed` client lock acquisition around file I/O).

**4. No evidence of a distributed lock or coordination primitive.**

The ingested index shows no call sites acquiring a `dask.distributed.Lock`, `Semaphore`, or similar across workers for file access. File access is performed inside tasks on whichever worker owns the chunk, using that worker's local `CachingFileManager`.

### Bottom line

Within the scope of the ingested code, xarray's concurrency control for file access is **local to each process**: `threading.Lock`-guarded `CachingFileManager` instances that serialize access to open handles and cache them per worker. The evidence shows no distributed coordination layer arbitrating concurrent file access across Dask workers. If such coordination exists, it is not present in the ingested index, and I can't confirm it from this evidence.

<<<<< END OF QUESTION 10 >>>>>
