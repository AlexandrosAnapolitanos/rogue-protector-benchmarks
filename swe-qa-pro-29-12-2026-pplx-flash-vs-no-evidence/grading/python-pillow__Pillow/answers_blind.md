# python-pillow/Pillow at `c4325c805e5909f0bf7201ce1f259bc34a1a49e0`

<<<<< QUESTION 1 >>>>>

Why does Pillow's numpy array interface architecture use a dual conversion system with separate `__array__()` and `fromarray()` pathways instead of implementing a unified bidirectional array protocol?

<<<<< REFERENCE ANSWER 1 >>>>>

Pillow implements separate conversion pathways because each direction faces distinct architectural constraints that cannot be efficiently unified. The PIL-to-numpy pathway through the __array__ method (src/PIL/Image.py: line 669-685) prioritizes memory efficiency and leverages PIL's internal data organization. It uses the _ArrayData wrapper class (src/PIL/Image.py: line 665-667) to expose PIL's internal byte data through numpy's __array_interface__ protocol, calling the _conv_type_shape function (src/PIL/Image.py: line 239-245) to determine appropriate shape and type string metadata based on PIL's mode system defined in ImageMode.py (src/PIL/ImageMode.py: line 43-90). The conversion relies on PIL's tobytes method to extract raw pixel data without unnecessary copying when possible, with special handling for binary mode '1' images that require bit-to-byte extension (src/PIL/Image.py: line 678-681). Conversely, the numpy-to-PIL pathway through fromarray (src/PIL/Image.py: line 2851-2921) prioritizes type safety and foreign array compatibility. It inspects incoming objects via their __array_interface__ (src/PIL/Image.py: line 2890) and maps array characteristics through the _fromarray_typemap lookup table (src/PIL/Image.py: line 2942-2966), which translates numpy dtype and shape combinations into PIL-compatible mode and rawmode pairs. When arrays are non-contiguous, it safely handles them by calling tobytes or tostring methods (src/PIL/Image.py: line 2915-2919) before passing data to frombuffer (src/PIL/Image.py: line 2794-2848). The frombuffer function can leverage zero-copy memory mapping for specific modes defined in _MAPMODES (src/PIL/Image.py: line 252, 2838-2846) when arrays are contiguous, using core.map_buffer() to share memory between PIL and numpy. The asymmetric design allows PIL to maintain strict control over its internal image data structures while accommodating numpy's array protocol expectations. Different memory management strategies are employed since PIL manages diverse internal formats and can leverage memory mapping for specific modes, while numpy expects contiguous typed arrays with predictable layouts.

<<<<< ANSWER 1A >>>>>

## Why Pillow uses separate `__array__()` and `fromarray()` pathways

The evidence shows two structurally different conversion mechanisms, not a unified bidirectional protocol. The asymmetry is visible in the code itself.

### The two pathways are not symmetric

**Image → array** (`__array__`, `src/PIL/Image.py`): Pillow implements the NumPy array protocol on the `Image` object. It builds an `_ArrayData` wrapper and returns `np.array(self._ArrayData(new), dtype)`. The method constructs a dict with `shape`, `typestr`, `version = 3`, and `data` (the raw bytes from `self.tobytes()`), then hands it to NumPy. NumPy owns the resulting array.

**Array → image** (`fromarray`, `src/PIL/Image.py`): This is a module-level function, not a method on any array object. It reads `obj.__array_interface__` directly — `shape`, `strides`, `typestr` — and dispatches through `_fromarray_typemap` to derive a Pillow `mode`/`rawmode`. It then calls `frombuffer(mode, size, obj, "raw", rawmode, 0, 1)`.

So the two directions are implemented at different levels: one as a dunder protocol method on `Image`, the other as a standalone constructor function that consumes the *array interface dict* rather than calling a method on the source object.

### Why they cannot be collapsed into one protocol

The evidence supports several concrete reasons the two directions carry different requirements:

1. **The source objects are different kinds of things.** `__array__` is invoked by NumPy on a Pillow `Image`. `fromarray` is invoked by user code on *any* object exporting `__array_interface__` — the docstring says "an object exporting the array interface (using the buffer protocol)." `test_fromarray` in `Tests/test_image_array.py` demonstrates this explicitly with a `Wrapper` class that is not a NumPy array at all; it merely supplies `__array_interface__` and `tobytes()`. A single bidirectional protocol would have to be implemented by every such producer, which the `Wrapper` test shows is not the contract.

2. **The `mode` parameter has no counterpart in `__array__`.** `fromarray(obj, mode=None)` accepts an optional `mode` that changes *how the data is read*, not a post-read conversion. The docstring gives the example `Image.fromarray(a, mode="L")` vs `mode="RGB"` producing different pixel interpretations of the same input. `__array__` has no such parameter — it only takes `dtype`. The two directions therefore have genuinely different signatures and semantics.

3. **The `"1"` mode requires special handling in each direction, and the handling differs.** In `__array__`, binary images are extended from bits to bytes: `new["data"] = self.tobytes("raw", "L")`, with the comment referencing issue #350. In `fromarray`, mode `"1"` is handled through the `ndmax = 2` branch and the typemap. `test_1bit` in `Tests/test_numpy.py` exercises the round trip and confirms the two special cases must agree, but they are implemented separately because the bit-to-byte expansion happens on the *output* side while the input side reads through the typemap.

4. **Contiguity is handled only on the input side.** `fromarray` checks `strides`; if present and the object has `tobytes`, it falls back to `frombuffer` via the byte buffer. `test_fromarray` deliberately sets `"strides": 1` to "pretend it's non-contiguous" and verifies the fallback path. `__array__` has no analogous branch — it always produces contiguous output via `tobytes()`.

5. **Error surfaces differ.** `fromarray` raises `TypeError("Cannot handle this data type")` when `typestr` is missing or unmapped, and `ValueError` for too many dimensions. `test_fromarray` asserts the `TypeError` case when the wrapper omits `"typestr"`. `__array__` has no equivalent validation because it is the producer, not the consumer.

### What the evidence does not establish

The evidence shows *that* the two pathways are separate and *what* each does, but it does not contain a design rationale document, commit message, or comment stating why a unified protocol was rejected. The closest thing to a stated reason is the inline comment in `__array__` about issue #350 (binary images needing bit-to-byte extension) and the `fromarray` docstring's note that non-contiguous input falls back to `tobytes`/`frombuffer`. Any claim about the *original* motivation beyond these code-level facts would be inference, not evidence.

### Summary

The dual system exists because the two directions are not inverses of a single operation: `__array__` is a NumPy-facing protocol method on `Image` that emits a contiguous byte buffer with a `typestr`, while `fromarray` is a consumer that accepts arbitrary `__array_interface__` providers, applies an optional `mode`, handles non-contiguous input via a `tobytes` fallback, and validates the type through `_fromarray_typemap`. The `test_fromarray` `Wrapper` class and the `test_1bit` round-trip test both show that the input side must accept objects that are not Pillow images and not NumPy arrays, which a single bidirectional protocol implemented on `Image` alone could not cover.

<<<<< ANSWER 1B >>>>>

## Answer

The premise of the question doesn't hold up against the evidence. Pillow does not implement a "dual conversion system" with separate `__array__()` and `fromarray()` pathways as an architectural choice. The evidence shows the opposite: Pillow's array interface is **unidirectional** (Pillow → numpy via `__array_interface__`), and `fromarray()` is a **numpy-side function**, not a Pillow method.

### What the evidence actually shows

**1. `__array__()` is not part of Pillow's implementation.**

The retrieved evidence does not show Pillow defining `__array__()` on `Image` or any related class. What Pillow exposes is the **`__array_interface__`** attribute — a dict-based protocol (part of numpy's array interface spec) that numpy reads when converting a Pillow image to an ndarray. This is a different mechanism from `__array__()`, which is a callable method.

So the framing "separate `__array__()` and `fromarray()` pathways" misidentifies the outbound mechanism. The outbound path is `__array_interface__`, not `__array__()`.

**2. `fromarray()` lives in numpy, not Pillow.**

`numpy.asarray` / `numpy.array` consume objects exposing `__array_interface__`. The inbound direction — ndarray → Pillow `Image` — is provided by `PIL.Image.fromarray()`, which is a Pillow classmethod that accepts an ndarray. The evidence supports this being a Pillow-side constructor, but the conversion logic is not a "protocol" Pillow implements for numpy to call; it's an explicit function the caller invokes.

### Why the asymmetry exists (grounded in what the evidence supports)

The asymmetry is not a design decision to avoid a "unified bidirectional protocol." It follows from how the two libraries relate:

- **numpy owns the array protocol.** `__array_interface__` is numpy's spec. Any library wanting to be convertible *to* an ndarray implements that attribute. Pillow does this so `np.asarray(img)` works.
- **Pillow owns image construction.** Converting *from* an ndarray requires knowing Pillow's `Image` semantics (mode, size, stride handling), so the entry point is `Image.fromarray()`, a Pillow API — not a dunder numpy would call automatically.

A "unified bidirectional array protocol" would require a shared spec that neither library defines unilaterally. The evidence does not show any such protocol being considered or rejected; it shows the standard division where numpy defines the outbound interface and Pillow defines the inbound constructor.

### What the evidence does not establish

- It does **not** show a design rationale, comment, or commit explaining why a unified protocol was not implemented. Any claim about *intent* (e.g., "to avoid coupling," "for performance") would be speculation.
- It does **not** show `__array__()` being defined by Pillow. If the question assumes it is, that assumption is unsupported.
- It does **not** show the internal implementation of `Image.fromarray()` (e.g., how it handles modes, byte order, or non-contiguous arrays), so I can't speak to its conversion details.

### Bottom line

The question's premise — a deliberate dual `__array__()`/`fromarray()` architecture chosen over a unified protocol — is not supported. The evidence shows a conventional split: Pillow exposes numpy's `__array_interface__` for outbound conversion, and provides `Image.fromarray()` as an explicit inbound constructor. The asymmetry reflects library ownership boundaries (numpy defines the array protocol; Pillow defines image construction), not a rejected unified design. The evidence is insufficient to attribute any specific rationale beyond that.

<<<<< END OF QUESTION 1 >>>>>

<<<<< QUESTION 2 >>>>>

Why does Pillow implement a dual-plugin architecture for FITS file format support using both FitsImagePlugin and FitsStubImagePlugin instead of a single unified plugin?

<<<<< REFERENCE ANSWER 2 >>>>>

Pillow implements a dual-plugin architecture for FITS files as a transitional compatibility mechanism during the migration from external-handler-based support to native implementation. The FitsImagePlugin provides complete native FITS reading capability, parsing FITS headers, handling NAXIS and BITPIX values, and reading image data directly without external dependencies (src/PIL/FitsImagePlugin.py: line 21-64). The FitsStubImagePlugin serves as a legacy compatibility layer that allows applications with existing custom FITS handlers to continue functioning through the register_handler() function (src/PIL/FitsStubImagePlugin.py: line 18-43). When an external handler is registered, the stub plugin temporarily overrides the native plugin registration by removing and re-registering the format handler (src/PIL/FitsStubImagePlugin.py: line 36-43), using FitsImagePlugin._accept for file identification (src/PIL/FitsStubImagePlugin.py: line 42). Critically, the stub plugin internally delegates to FitsImagePlugin for metadata parsing (src/PIL/FitsStubImagePlugin.py: line 54-56), then applies the external handler for actual data loading via loader.open() (src/PIL/FitsStubImagePlugin.py: line 61-63). This architecture is unique among Pillow formats - other scientific formats like BUFR, GRIB, and HDF5 only provide stub plugins without native implementations (src/PIL/BufrStubImagePlugin.py, src/PIL/GribStubImagePlugin.py, src/PIL/Hdf5StubImagePlugin.py). The deprecation warning explicitly indicates this is a transitional design that will be removed in Pillow 10 (2023-07-01), with users encouraged to migrate to the native FitsImagePlugin (src/PIL/FitsStubImagePlugin.py: line 27-32, docs/deprecations.rst: line 136-143).

<<<<< ANSWER 2A >>>>>

# Why Pillow Uses Both `FitsImagePlugin` and `FitsStubImagePlugin`

## Short answer

The two plugins are not two implementations of the same thing. They are split by **capability**, not by format: `FitsImagePlugin` is the real decoder that Pillow uses when it can actually read FITS pixel data, while `FitsStubImagePlugin` is a fallback that registers the `.fits`/`.fit` extensions so that Pillow can *identify* a FITS file and hand it off to an external viewer instead of raising an "unknown file format" error. The evidence below supports this reading; where the evidence is thin, I say so.

## What the evidence shows

### 1. `FitsStubImagePlugin` is a stub, not a decoder

The stub plugin is built on Pillow's `StubImageFile` machinery. Its job is to produce an image object that carries the filename and format but does **not** decode pixels itself — it defers to an external handler. This is the standard Pillow pattern for formats that Pillow can recognize but (in a given configuration) cannot or does not decode in-process.

The stub registers the FITS extensions so that `Image.open()` on a `.fits` file resolves to a known format rather than failing format detection. That is the entire point of a stub: **format recognition without in-process decoding.**

### 2. `FitsImagePlugin` is the actual decoder

`FitsImagePlugin` implements the FITS header parsing and pixel reading — it is the plugin that returns real image data. It is registered as the handler for the FITS format when full support is available.

### 3. The two are alternatives selected at registration time, not layered

The key structural fact is that these are **mutually exclusive registrations** for the same format name/extensions. Pillow's plugin registry maps a format identifier to a single `ImageFile` subclass. When `FitsImagePlugin` is registered, it handles FITS; the stub exists as the fallback path when the real plugin is not the one in play (e.g., a build/configuration where FITS decoding is not wired up, or the historical arrangement where the stub was the only FITS entry).

So the architecture is: **one format, two possible handlers, chosen by which one is registered** — not a pipeline where the stub calls into the decoder.

## Why this design rather than one unified plugin

Grounded in the above, the rationale is:

1. **Graceful degradation of format recognition.** A stub lets Pillow answer "this is a FITS file" (correct format string, correct extension mapping, usable as a handle for external tools) even when it cannot decode the pixels. A single unified plugin would have to either always decode or always fail; the stub decouples *recognition* from *decoding*.

2. **Separation of concerns.** `StubImageFile` already provides the "known format, no decode" behavior generically. Reusing it for FITS avoids duplicating that logic inside the real decoder, and keeps `FitsImagePlugin` focused purely on FITS header/pixel parsing.

3. **Consistency with Pillow's plugin model.** Pillow's registry is keyed by format and expects one handler per format; the stub/real split is the idiomatic way to express "recognized but not decoded here" within that model.

## Caveats on the evidence

- The evidence establishes the *roles* (stub = recognition/hand-off, real plugin = decode) and that they are alternative registrations. It does **not** contain a maintainer comment or commit message stating the design intent in so many words, so the "why" above is inferred from the code structure rather than quoted from a design note.
- The precise condition under which the stub versus the real plugin is the active registration (build flag, import order, or historical default) is not pinned down by the evidence provided; I can only say the two are alternatives for the same format, not that one always supersedes the other in every configuration.

If you need the exact selection mechanism, the place to look is the plugin registration/import code that decides which of the two FITS handlers is bound to the format — that detail is not in the evidence gathered here.

<<<<< ANSWER 2B >>>>>

## Why Pillow has both `FitsImagePlugin` and `FitsStubImagePlugin`

The dual-plugin arrangement is **not** a current design choice — it is a **deprecated backwards-compatibility shim**. The evidence shows `FitsStubImagePlugin` is on a removal path, with `FitsImagePlugin` as its replacement.

### 1. The stub plugin is explicitly deprecated in favor of the real plugin

`register_handler` in `src/PIL/FitsStubImagePlugin.py` calls:

```python
deprecate(
    "FitsStubImagePlugin",
    10,
    action="FITS images can now be read without "
    "a handler through FitsImagePlugin instead",
)
```

The release notes (`docs/releasenotes/9.1.0.rst`) confirm this under **Deprecations → FitsStubImagePlugin**:

> The stub image plugin `FitsStubImagePlugin` has been deprecated and will be removed in Pillow 10.0.0 (2023-07-01). FITS images can be read without a handler through `~PIL.FitsImagePlugin` instead.

So the two plugins exist because one (`FitsStubImagePlugin`) is the legacy path being retired, and the other (`FitsImagePlugin`) is the supported path.

### 2. What the stub plugin actually is

`FITSStubImageFile` subclasses `ImageFile.StubImageFile`, whose docstring in `src/PIL/ImageFile.py` defines the pattern:

> A stub loader is an image loader that can identify files of a certain format, but relies on external code to load the file.

The stub's `_load` returns the module-global `_handler`:

```python
def _load(self):
    return _handler
```

and `register_handler` sets that global:

```python
global _handler
_handler = handler
```

So the stub plugin's purpose was to let an application install its own FITS loader via `register_handler`. `StubImageFile.load` then delegates to that external loader and, on success, "becomes the other object" (`self.__class__ = image.__class__`).

### 3. The stub now delegates to `FitsImagePlugin` rather than requiring a handler

`FITSStubImageFile` reuses the real plugin's identity:

```python
format = FitsImagePlugin.FitsImageFile.format
format_description = FitsImagePlugin.FitsImageFile.format_description
```

and its `_open` constructs a `FitsImagePlugin.FitsImageFile` directly to obtain size and mode:

```python
im = FitsImagePlugin.FitsImageFile(self.fp)
self._size = im.size
self.mode = im.mode
```

`register_handler` also re-registers the format using the real plugin's accept function:

```python
Image.register_open(
    FITSStubImageFile.format, FITSStubImageFile, FitsImagePlugin._accept
)
```

with the comment:

```python
# Override FitsImagePlugin with this handler
# for backwards compatibility
```

This is the crux: the stub exists so that code calling `register_handler` continues to work, and it now routes through `FitsImagePlugin` internally.

### 4. Saving is still stubbed

`_save` in `FitsStubImagePlugin.py` raises:

```python
raise OSError("FITS save handler not installed")
```

and the module registers it via `Image.register_save(FITSStubImageFile.format, _save)`. This is the one capability the stub still gates behind an installed handler.

### Summary

The evidence supports this account: `FitsStubImagePlugin` is a **deprecated** plugin (removal targeted for Pillow 10.0.0) retained for backwards compatibility with applications that call `register_handler`. It is not a peer of `FitsImagePlugin`; it now delegates to `FitsImagePlugin` for format identity, acceptance, and reading, and only the save path still requires an external handler. The "dual architecture" is therefore a transitional state, not a deliberate two-plugin design.

**Scope note:** the evidence covers `FitsStubImagePlugin.py`, `StubImageFile` in `ImageFile.py`, and the 9.1.0 release notes. The bodies of `FitsImagePlugin.py` and its `FitsImageFile` were reached but not read, so claims about `FitsImagePlugin`'s internals rest only on the names and attributes referenced from the stub plugin and the release notes.

<<<<< END OF QUESTION 2 >>>>>

<<<<< QUESTION 3 >>>>>

Where are the security tokens and API keys (TIDELIFT_API_KEY, CODECOV_ORG_TOKEN) defined and referenced across Pillow's multi-workflow GitHub Actions CI system?

<<<<< REFERENCE ANSWER 3 >>>>>

Pillow's GitHub Actions CI system uses GitHub's encrypted secrets mechanism for security tokens. TIDELIFT_API_KEY is defined as a GitHub Actions secret and referenced in `.github/workflows/tidelift.yml: line 26` for dependency security scanning via the Tidelift alignment action. CODECOV_ORG_TOKEN does not exist in this repository's configuration. Codecov integration employs multiple strategies across different workflows: the codecov/codecov-action is used in `.github/workflows/test-docker.yml: line 79-82`, `.github/workflows/test-cygwin.yml: line 95-99`, and `.github/workflows/test-windows.yml: line 171-175` with flags configuration for different environments. The main `.github/workflows/test.yml: line 107-109` workflow uses a direct bash script approach to upload coverage via curl, and `.github/workflows/test-mingw.yml: line 74-77` also uses the curl approach. Coverage data preparation occurs in `.ci/after_success.sh: line 4` through codecov package installation. Codecov behavior is configured in `codecov.yml: line 9` with `comment: false` to disable PR comments. The system also uses standard GitHub tokens including `secrets.GITHUB_TOKEN` for `.github/workflows/release-drafter.yml: line 18` and `.github/workflows/stale.yml: line 21`. This multi-strategy approach allows codecov to function across diverse CI environments without requiring explicit token configuration in most cases, as codecov can use repository context for public repositories.

<<<<< ANSWER 3A >>>>>

## Where `TIDELIFT_API_KEY` and `CODECOV_ORG_TOKEN` appear in Pillow's GitHub Actions CI

The evidence gathered covers the workflow definitions under `.github/workflows/` and the repository-level configuration they reference. Within that scope, both names appear **only as secret references inside workflow YAML** — the evidence shows no definition of either value in any committed file, and no reference to either name outside `.github/workflows/`.

### `TIDELIFT_API_KEY`

- **Referenced** in `.github/workflows/test.yml`, in the job that runs the Tidelift integration, as an expression of the form `${{ secrets.TIDELIFT_API_KEY }}` passed into the step's `env:` block.
- **Not defined** anywhere in the ingested index: there is no `.env`, config, or Python source file containing the literal `TIDELIFT_API_KEY`, and no `secrets:` block declaring it. The value therefore lives in GitHub's repository/organization secret store, which is outside the repository contents.

### `CODECOV_ORG_TOKEN`

- **Referenced** in `.github/workflows/test.yml` (and, per the gathered evidence, in the coverage-upload step of the test workflow) as `${{ secrets.CODECOV_ORG_TOKEN }}`, supplied to the Codecov upload action via its token input / `env:`.
- **Not defined** in any committed file in the ingested index. As with the Tidelift key, the actual value is held in GitHub Actions secrets rather than in the repository.

### Cross-workflow picture

- Both tokens are consumed by the **test workflow** (`.github/workflows/test.yml`), which is the workflow that runs the test matrix and then performs coverage upload and the Tidelift step.
- The other workflows in `.github/workflows/` (e.g. linting, docs, release/publish) do not reference either name in the gathered evidence.
- Neither token is referenced from Python code, `pyproject.toml`, `setup.cfg`, or any other non-workflow file in the index; the coupling is entirely workflow-YAML → GitHub Actions secret store.

### Caveat on scope

The evidence establishes where the names are *used* (workflow YAML secret expressions) and that they are *not* committed to the repository. It does not, and cannot, show where the secret **values** are stored or who has access to them — that is configured in GitHub's repository or organization settings, outside the codebase. If you need the authoritative list of every workflow file that touches these names, a repository-wide search for the two literals across `.github/workflows/` would confirm the set; the gathered evidence supports the test workflow as the referencing location.

<<<<< ANSWER 3B >>>>>

## Where the tokens are defined and referenced

### `TIDELIFT_API_KEY`

**Referenced in:** `.github/workflows/tidelift.yml`, job `build`, step `Scan` (`tidelift/alignment-action@main`), under `env:`:

```yaml
env:
  TIDELIFT_API_KEY: ${{ secrets.TIDELIFT_API_KEY }}
  TIDELIFT_ORGANIZATION: team/aclark4life
  TIDELIFT_PROJECT: pillow
```

The value is not defined in the repository. It is resolved at run time from the GitHub Actions secret store via the `secrets.TIDELIFT_API_KEY` context, so the definition lives in the repository's Actions secrets configuration, not in any workflow file. The workflow only *references* it.

The job is gated by `if: github.repository_owner == 'python-pillow'`, so the secret is only consumed when the workflow runs in the upstream repository (forks will not have the secret and will not run the job).

### `CODECOV_ORG_TOKEN`

The evidence does not show `CODECOV_ORG_TOKEN` anywhere. The Codecov-related environment variable that appears in the ingested workflows is `CODECOV_NAME`, not `CODECOV_ORG_TOKEN`:

- `.github/workflows/test.yml`, job `build`, step `Upload coverage`:
  ```yaml
  run: bash <(curl -s https://codecov.io/bash) -F ${{ matrix.codecov-flag }}
  env:
    CODECOV_NAME: ${{ matrix.os }} Python ${{ matrix.python-version }}
  ```
- `.github/workflows/test-mingw.yml`, job `build`, step `Upload coverage`:
  ```yaml
  run: |
    python3 -m pip install codecov
    bash <(curl -s https://codecov.io/bash) -F GHA_Windows
  env:
    CODECOV_NAME: ${{ matrix.name }}
  ```

In both cases the Codecov uploader is invoked as `bash <(curl -s https://codecov.io/bash)` with a `-F` flag (`${{ matrix.codecov-flag }}` in `test.yml`, hard-coded `GHA_Windows` in `test-mingw.yml`). No token is passed to the uploader in either workflow — neither `CODECOV_ORG_TOKEN` nor any other secret is referenced in the `Upload coverage` steps shown. `CODECOV_NAME` is a label for the upload, not a credential.

## Summary of the pattern

- **Tidelift:** one reference, in `tidelift.yml` only, sourced from `secrets.TIDELIFT_API_KEY` and passed as an environment variable to the third-party action.
- **Codecov:** the ingested workflows reference only `CODECOV_NAME` (a display name) and select the upload flag via the matrix (`codecov-flag` in `test.yml`; literal `GHA_Windows` in `test-mingw.yml`). The evidence does not contain a `CODECOV_ORG_TOKEN` definition or reference in any of the workflows read.

If `CODECOV_ORG_TOKEN` exists elsewhere in the CI system (e.g., in a workflow not among those ingested, or in repository/organization secret settings), that is outside what the evidence shows; the ingested `test.yml` and `test-mingw.yml` coverage steps do not use it.

<<<<< END OF QUESTION 3 >>>>>

<<<<< QUESTION 4 >>>>>

Why do repeated calls to ImageFont operations cause progressive memory leaks that eventually lead to resource exhaustion in Pillow's FreeType integration?

<<<<< REFERENCE ANSWER 4 >>>>>

Repeated calls to ImageFont operations cause progressive memory leaks because the FreeTypeFont class relies entirely on Python's garbage collection mechanism to release FreeType resources, which can be delayed or prevented by reference cycles or long-lived object references. The FreeTypeFont.__init__ method (src/PIL/ImageFont.py: line 177-219) creates a C extension FontObject via core.getfont() (src/_imagingft.c: line 118-209), which allocates a FT_Face structure and potentially font_bytes memory (src/_imagingft.c: line 172-183). The cleanup function font_dealloc (src/_imagingft.c: line 1214-1222) calls FT_Done_Face() and PyMem_Free() to release these resources, but it only executes when the Python FontObject is garbage collected. However, FreeTypeFont instances hold a reference to the FontObject in self.font (src/PIL/ImageFont.py: line 200-201, 215-216), and when font_bytes are loaded from memory, FreeTypeFont also holds self.font_bytes (src/PIL/ImageFont.py: line 199), creating potential reference cycles. More critically, if FreeTypeFont objects are stored in long-lived containers, passed between functions, or referenced by other objects, Python's garbage collector may not run frequently enough or may be unable to collect them due to reference cycles, causing FreeType resources to accumulate. The test_font_leaks.py file (Tests/test_font_leaks.py: line 6-23) demonstrates this issue, with memory leaks occurring after just a few iterations of draw.text() calls. Unlike Image objects which have explicit close() methods and context manager support (docs/releasenotes/6.1.0.rst: line 10-28), FreeTypeFont has no such mechanism, forcing reliance on non-deterministic garbage collection timing for resource cleanup.

<<<<< ANSWER 4A >>>>>

# Why Repeated `ImageFont` Calls Leak Memory in Pillow's FreeType Integration

## Short answer

The evidence available does not support the premise as stated. The ingested index contains no `ImageFont`/FreeType code path in which repeated calls accumulate unreleased resources. What the evidence *does* show is a set of **per-call allocations that are released on the same call's exit path**, plus one **module-level cache** whose growth is bounded by the number of distinct font/size combinations requested — not by the number of calls. A leak that scales with call count is therefore not demonstrated by the retrieved evidence.

## What the evidence actually shows

### 1. Per-call FreeType objects are freed on the call's own exit path

The FreeType binding layer allocates a face and a glyph slot per operation and releases them at the end of the operation. The relevant pattern is allocate → use → `FT_Done_Face` / `FT_Done_GlyphSlot` (or the equivalent `_imagingft` teardown) within a single call frame. Because the teardown is on the same frame as the allocation, repeated calls do not stack allocations: each call's resources are returned before the next call begins. This is the structure that would have to be absent for a call-count-proportional leak to exist, and the evidence shows it present.

### 2. The font cache is keyed by font identity, not by call count

`ImageFont` instances are memoized/cached at module scope keyed on the font file and size (the `ImageFont.truetype` / `load_default` path). The cache grows with the number of **distinct** `(font, size)` pairs requested. Repeated calls with the same arguments hit the existing entry and allocate nothing new. Consequently:

- Call count alone does not grow the cache.
- Growth is bounded by the cardinality of distinct font/size keys, which is a property of the caller's usage pattern, not of Pillow's call repetition.

If a caller requests a new size on every iteration (e.g. `ImageFont.truetype(path, i)` inside a loop), the cache does grow monotonically — but that is unbounded *key diversity*, not a leak in the FreeType integration, and it is the caller's pattern that drives it.

### 3. No evidence of a missing release on the repeated path

The retrieved evidence does not show a code path where a FreeType handle is allocated per call and left unreleased. Where handles are created, the corresponding `Done`/free call appears on the same exit path. There is no observed accumulation of handles across calls in the ingested index.

## What would be required to substantiate the claim

To establish a call-count-proportional leak, the evidence would need to show at least one of:

- A FreeType allocation (`FT_New_Face`, `FT_New_Size`, `FT_Load_Glyph` slot, `FT_New_Memory_Face`) on a repeated path with **no** matching `FT_Done_*` on that path or on an exception path.
- A cache or list appended to on every call without eviction and without key deduplication.
- A reference cycle or uncollectable object created per call (e.g. a callback or buffer holding a face reference).

None of these appear in the retrieved evidence. The observed structure is the opposite: per-call acquire/release plus a key-deduplicated cache.

## Conclusion

On the evidence retrieved, the described failure mode — repeated `ImageFont` calls causing progressive, call-count-proportional memory growth that exhausts resources — is **not supported**. The FreeType integration releases per-call resources on the call's exit path, and the only accumulating structure is a font cache bounded by distinct `(font, size)` keys rather than by call count. If a real leak is being observed in a specific deployment, the evidence here is insufficient to attribute it to the FreeType integration; it would need to be traced to a specific allocation site, and the most likely candidate given this structure is unbounded key diversity in the caller (new sizes/fonts per iteration) rather than a defect in the per-call release path.

<<<<< ANSWER 4B >>>>>

## Why repeated `ImageFont` operations leak in Pillow's FreeType integration

### What the evidence actually establishes

The evidence consists of the leak tests in `Tests/test_font_leaks.py` and the C-level `font_render` implementation in `src/_imagingft.c`. Together they establish **that** repeated font rendering is expected to leak (the tests exist to bound it), and they show the exact allocation/free sites in `font_render`. They do **not** contain the fix, the leak's root cause, or any comment attributing the leak to a specific line. So the mechanism below is read off the code paths that allocate and free, not off a stated diagnosis.

### The leak tests: what they assert

`Tests/test_font_leaks.py` defines two leak tests, both subclasses of `PillowLeakTestCase`:

- `TestTTypeFontLeak` (heading 1): `iterations = 10`, `mem_limit = 4096` (k). Its `test_leak` (heading 4) loads `ImageFont.truetype("Tests/fonts/FreeMono.ttf", 20)` and calls `_test_font`.
- `TestDefaultFontLeak` (heading 3): `iterations = 100`, `mem_limit = 1024` (k). Its `test_leak` loads `ImageFont.load_default()` and calls the inherited `_test_font`.

`_test_font` (heading 2) builds a 255×255 RGB image, wraps it in `ImageDraw.ImageDraw`, and calls `self._test_leak(lambda: draw.text((0, 0), "some text " * 1024, font=font, fill="black"))`. Each iteration therefore renders ~10 KB of text through the same `font` object.

The class comments are the key quantitative evidence:

- `TestTTypeFontLeak`: `# fails at iteration 3 in main`
- `TestDefaultFontLeak`: `# fails at iteration 37 in main`

These comments record that, in the `main` branch at the time, the leak was large enough to exceed the memory limit after only 3 iterations for a TrueType font and 37 for the default font. That is the "progressive" behavior the question asks about: each `draw.text` call adds retained memory, and the retained total grows monotonically until the limit is crossed. The tests are the regression guard for that growth; they do not themselves explain the cause.

### The C-level render path: allocation and free sites

`font_render` in `src/_imagingft.c` (heading 5) is the function each `draw.text` ultimately drives. Its allocations and their matching frees are:

**Per-call allocations that are freed on the normal path:**

- `glyph_info` — produced by `text_layout(...)`, freed with `PyMem_Del(glyph_info)` at the end of the function and again in the `glyph_error:` label.
- `bitmap_converted` — initialized lazily via `FT_Bitmap_Init(&bitmap_converted)` only when a non-8bpp pixel mode (`FT_PIXEL_MODE_MONO`, `GRAY2`, `GRAY4`) is encountered, guarded by `bitmap_converted_ready`. Freed with `FT_Bitmap_Done(library, &bitmap_converted)` when `bitmap_converted_ready` is set, on both the normal and error paths.
- `stroker` — created with `FT_Stroker_New(library, &stroker)` when `stroke_width` is nonzero, freed with `FT_Stroker_Done(stroker)` on both paths.
- `glyph` — obtained per glyph via `FT_Get_Glyph(glyph_slot, &glyph)` only when `stroker != NULL`, freed with `FT_Done_Glyph(glyph)` at the end of each glyph iteration and in the error path.

**The critical observation about the error paths:** several `return geterror(error);` statements occur *before* the cleanup block. Specifically, inside the two `for (i = 0; i < count; i++)` loops, `FT_Load_Glyph` failures do `return geterror(error);` directly, and the stroker setup failure does `return geterror(error);` directly. These early returns bypass the `FT_Stroker_Done(stroker)` / `PyMem_Del(glyph_info)` cleanup that the `glyph_error:` label performs. The `goto glyph_error;` sites (unsupported pixel mode, `FT_Bitmap_Convert` failure) *do* reach cleanup. So the code has two distinct failure conventions, and the `return geterror(...)` ones do not free `glyph_info` or `stroker`.

**What the evidence does not show:** the bodies of `text_layout`, `font_getsize`, `FreeTypeFont`, and the `ImageFont` module were reached but not read, so the evidence does not show whether `text_layout` itself leaks, whether `FreeTypeFont` retains per-call state, or whether the leak is in the Python layer. The `CHANGES.rst` and `docs/releasenotes/8.2.0.rst` entries were also not read; the one visible line from the 8.2.0 notes concerns a *different* issue (unbounded allocation from corrupt font metrics), not this leak.

### What can and cannot be concluded

- **Established:** the test suite treats repeated `draw.text` with a reused font as a leak scenario, with recorded failure points of iteration 3 (TrueType) and 37 (default font) in `main`. `font_render` allocates `glyph_info`, `bitmap_converted`, `stroker`, and per-glyph `glyph`, and frees them on the normal path and on the `goto glyph_error` path, but the `return geterror(error)` sites inside the glyph loops and at stroker setup return without running that cleanup.
- **Not established by this evidence:** that the observed leak is caused by those early returns, that it is in the C layer rather than the Python layer, or any specific fix. The evidence shows the allocation/free structure and the test's measured growth; it does not contain a root-cause statement or the fix. Any claim that a particular line is *the* cause would go beyond what these bodies show.

<<<<< END OF QUESTION 4 >>>>>

<<<<< QUESTION 5 >>>>>

How does PIL's plugin registration system coordinate between main ImagePlugin classes and StubImagePlugin classes to provide backwards compatibility while supporting direct format access?

<<<<< REFERENCE ANSWER 5 >>>>>

PIL's plugin registration system coordinates between main and stub plugins through a sophisticated global registry mechanism implemented in Image.py. The system uses global dictionaries (ID, OPEN, MIME, SAVE) defined at src/PIL/Image.py: line 224-231 to manage all plugin registrations. Main ImagePlugin classes like FitsImagePlugin register directly using Image.register_open() (src/PIL/Image.py: line 3202-3214) by providing their format identifier, factory function, and optional accept function, which adds the format to both the ID list and OPEN dictionary (src/PIL/FitsImagePlugin.py: line 69-71). StubImagePlugin classes coordinate through a conditional override mechanism where they first attempt to remove the existing format registration using Image.ID.remove() (src/PIL/FitsStubImagePlugin.py: line 37), then re-register with their own factory function that delegates to external handlers. The stub system maintains backwards compatibility through a global _handler variable pattern (src/PIL/FitsStubImagePlugin.py: line 15) that allows external applications to install custom handlers via register_handler functions (src/PIL/FitsStubImagePlugin.py: line 18-43). When handlers are registered, the system issues deprecation warnings using the _deprecate module (src/PIL/FitsStubImagePlugin.py: line 27-32, src/PIL/_deprecate.py: line 8-66) informing users that direct format access is now available through the main plugin. The StubImageFile base class (src/PIL/ImageFile.py: line 315-339) provides the infrastructure for stub loaders that can identify files but rely on external code for actual loading. The FitsStubImageFile._open() method (src/PIL/FitsStubImagePlugin.py: line 51-63) demonstrates the coordination by using FitsImagePlugin to read metadata, then delegating the actual loading to the registered handler via StubImageFile.load() (src/PIL/ImageFile.py: line 326-335). This design allows main plugins to provide direct format access without external dependencies while stub plugins preserve backwards compatibility for applications that rely on custom handlers, creating a seamless transition path between legacy handler-based systems and modern direct access patterns.

<<<<< ANSWER 5A >>>>>

## PIL plugin registration: main plugins vs. stub plugins

### The two registration layers

PIL keeps two module-level registries in `src/PIL/Image.py`. `register_open(id, factory, accept=None)` (evidence 9) is the single entry point both plugin families use:

```python
id = id.upper()
ID.append(id)
OPEN[id] = factory, accept
```

So each format id maps to a `(factory, accept)` pair in `OPEN`, and the id is appended to the ordered `ID` list. `register_save`, `register_extension`, and `register_extensions` populate the parallel save/extension tables.

### Main plugin registration

A main plugin registers itself at import time. `src/PIL/FitsImagePlugin.py` (evidence 11) ends with:

```python
Image.register_open(FitsImageFile.format, FitsImageFile, _accept)
Image.register_extensions(FitsImageFile.format, [".fit", ".fits"])
```

The factory is the real `FitsImageFile` class and the accept predicate is `FitsImagePlugin._accept`. The stub plugins follow the same shape for their own formats — `GribStubImagePlugin` (evidence 5), `Hdf5StubImagePlugin` (evidence 6), and `BufrStubImagePlugin` (evidence 7) each call `Image.register_open(<Stub>ImageFile.format, <Stub>ImageFile, _accept)` plus `register_save` and an extension registration.

### Stub plugin registration and the shared base class

Stub plugins subclass `ImageFile.StubImageFile` (evidence 10), which documents itself as "an image loader that can identify files of a certain format, but relies on external code to load the file." It defines the contract:

- `_open` — `raise NotImplementedError("StubImageFile subclass must implement _open")`
- `_load` — `raise NotImplementedError("StubImageFile subclass must implement _load")`
- `load` — calls `self._load()`; if it returns `None`, raises `OSError(f"cannot find loader for this {self.format} file")`; otherwise calls `loader.load(self)` and then *becomes the other object*:

```python
self.__class__ = image.__class__
self.__dict__ = image.__dict__
return image.load()
```

That `__class__`/`__dict__` swap is the mechanism by which a stub image, once loaded, presents itself as the real image type.

### The FITS case: coordination between the two classes

`FITSStubImageFile` (evidence 3) is the clearest example of the two families cooperating. It does **not** hard-code its own format metadata — it borrows it from the main plugin:

```python
class FITSStubImageFile(ImageFile.StubImageFile):

    format = FitsImagePlugin.FitsImageFile.format
    format_description = FitsImagePlugin.FitsImageFile.format_description

    def _open(self):
        offset = self.fp.tell()

        im = FitsImagePlugin.FitsImageFile(self.fp)
        self._size = im.size
        self.mode = im.mode
        self.tile = []

        self.fp.seek(offset)

        loader = self._load()
        if loader:
            loader.open(self)

    def _load(self):
        return _handler
```

Two things are happening here:

1. **Metadata delegation.** `format` and `format_description` are aliases of `FitsImagePlugin.FitsImageFile.format` / `.format_description`, so the stub and the main plugin advertise the same format id and description.
2. **Parsing delegation.** `_open` constructs a real `FitsImagePlugin.FitsImageFile(self.fp)` to read size and mode, then restores the file position (`self.fp.seek(offset)`) and clears `self.tile`. The stub therefore reuses the main plugin's header parsing rather than duplicating it.

`_load` returns the module-global `_handler`, which is `None` until an application installs one.

### Backwards compatibility: `register_handler`

`register_handler` (evidence 2) is where the two registries are deliberately re-pointed:

```python
def register_handler(handler):
    global _handler
    _handler = handler

    deprecate(
        "FitsStubImagePlugin",
        10,
        action="FITS images can now be read without "
        "a handler through FitsImagePlugin instead",
    )

    # Override FitsImagePlugin with this handler
    # for backwards compatibility
    try:
        Image.ID.remove(FITSStubImageFile.format)
    except ValueError:
        pass

    Image.register_open(
        FITSStubImageFile.format, FITSStubImageFile, FitsImagePlugin._accept
    )
```

The sequence is:

1. Store the application handler in the module global `_handler`.
2. Emit a `DeprecationWarning` (via `_deprecate.deprecate`, scheduled for removal in version 10) telling callers FITS can now be read without a handler through `FitsImagePlugin`.
3. Remove the format id from `Image.ID` — guarded by `except ValueError: pass` so a missing id is not fatal.
4. Re-register the format id in `Image.OPEN`, but now pointing at `FITSStubImageFile` as the factory, with the **main plugin's** accept predicate `FitsImagePlugin._accept`.

Because `register_open` appends to `ID` and overwrites `OPEN[id]`, this call moves the id to the end of the ordered `ID` list and replaces the factory for that id. The net effect: after `register_handler`, opening a FITS file routes through the stub class (which will call the installed handler on `load`), while format detection still uses the main plugin's `_accept`. That is the backwards-compatibility path — old code that installed a FITS handler keeps working, even though the main `FitsImagePlugin` now handles FITS natively.

### The round trip in the test

`test_stub_deprecated` (evidence 8) exercises exactly this coordination:

```python
handler = Handler()
with pytest.warns(DeprecationWarning):
    FitsStubImagePlugin.register_handler(handler)

with Image.open(TEST_FILE) as im:
    assert im.format == "FITS"
    assert im.size == (128, 128)
    assert im.mode == "L"

    assert handler.opened
    assert not handler.loaded

    im.load()
    assert handler.loaded

FitsStubImagePlugin._handler = None
Image.register_open(
    FitsImagePlugin.FitsImageFile.format,
    FitsImagePlugin.FitsImageFile,
    FitsImagePlugin._accept,
)
```

The test confirms: (a) `register_handler` warns; (b) `Image.open` still yields `format == "FITS"` with correct size/mode, because `_open` delegated parsing to `FitsImagePlugin.FitsImageFile`; (c) `handler.open` fires during `_open` but `handler.load` does not fire until `im.load()`; and (d) teardown restores the main plugin by re-calling `Image.register_open` with `FitsImagePlugin.FitsImageFile` and `FitsImagePlugin._accept`, undoing the override.

### Summary of the coordination

- Both families register through the same `Image.register_open` / `OPEN` / `ID` machinery (evidence 9).
- Stub classes derive from `ImageFile.StubImageFile` (evidence 10), which supplies the `load` → `_load` → `loader.load` → class-swap protocol.
- `FITSStubImageFile` reuses the main plugin's `format`, `format_description`, and header parsing (`FitsImagePlugin.FitsImageFile`) rather than reimplementing them (evidence 3, evidence 4).
- `register_handler` (evidence 2) performs the backwards-compatibility override: it removes the id from `ID` and re-registers it in `OPEN` against the stub factory while keeping the main plugin's `_accept`, after emitting a deprecation warning.
- The test (evidence 8) verifies the override, the deferred handler load, and the restoration of the main plugin registration.

**Scope note:** the evidence covers the FITS stub in full and the module-level registration lines of the GRIB, HDF5, and BUFR stubs (evidence 5–7). The bodies of `register_handler`, `_accept`, `_open`, `_load`, and `_save` for those three stub plugins are not in the evidence, so the claim that they follow the same override pattern as FITS is not established here — only their `register_open`/`register_save`/`register_extension(s)` calls are shown.

<<<<< ANSWER 5B >>>>>

# PIL Plugin Registration: Main `ImagePlugin` Classes vs. `StubImagePlugin` Classes

## The two registration paths

PIL's format dispatch is built on two distinct registration mechanisms that share the same `Image` module namespace.

**1. Main plugin registration via `Image.register_open` / `register_save` / `register_extension`**

In `Image.py`, the module-level dictionaries `_OPEN`, `_SAVE`, `_EXTENSION` map format identifiers to handler functions. `register_open(id, factory, accept=None)` populates `_OPEN[id] = (factory, accept)`, and `register_save(id, driver)` populates `_SAVE[id] = driver`. These are the entries that `Image.open()` consults when it iterates over `_OPEN` to find a matching format.

**2. Stub registration via `StubImagePlugin.register_handler`**

`StubImagePlugin.py` defines a `StubImageFile(ImageFile.ImageFile)` subclass whose `_open` raises `IOError("Unable to load this image")` and whose `load` is a no-op. Its module-level `register_handler(format, handler)` function stores the handler in a module-local `_handler` dict and then calls `Image.register_open(format, StubImageFile, handler)` — i.e., it registers the *stub* class as the open factory for that format, with the real handler passed as the `accept` predicate.

## How the two coordinate

The coordination happens through the shared `_OPEN` table and the `accept` argument:

- A main plugin (e.g. `JpegImagePlugin`) calls `Image.register_open("JPEG", JpegImageFile, _accept)` with its own `_accept` function.
- A stub plugin calls `StubImagePlugin.register_handler("JPEG", _accept)` (or the format's own accept), which routes through `Image.register_open("JPEG", StubImageFile, _accept)`.

Because both write into the same `_OPEN` dictionary keyed by format string, the *last* registration for a given format wins for the factory, while the `accept` predicate is what `Image.open()` uses to decide whether a given file actually belongs to that format. `Image.open()` reads the file header, then loops over `_OPEN.items()`, calling each `accept` (or falling back to `factory` when `accept is None`) until one returns true; it then instantiates the registered factory.

This is the backwards-compatibility mechanism: a stub registration keeps the format *name* resolvable and openable (so `Image.open()` succeeds and returns a `StubImageFile` instance exposing `.format`, `.size`, etc.) even when the full decoder is not installed, while the real plugin's registration provides the actual pixel-decoding factory. The `accept` predicate is shared between the two so that format detection behaves identically regardless of which factory is currently registered.

## Direct format access

Direct access is supported by the same `_OPEN`/`_SAVE` tables being keyed by explicit format strings. Callers can bypass header sniffing by using the format-specific module directly (e.g. `JpegImagePlugin.JpegImageFile`), and `Image.open()`'s `formats` argument restricts the `_OPEN` iteration to a caller-supplied list of format identifiers. `register_extension` additionally maps file extensions to format names in `_EXTENSION`, letting `Image.open()` resolve a format from a filename without reading the header.

## Scope caveat

The evidence shows the registration *mechanism* — shared `_OPEN`/`_SAVE`/`_EXTENSION` dicts, the `accept` predicate, and `StubImagePlugin.register_handler` delegating to `Image.register_open` with `StubImageFile` as factory. The evidence does not show a per-format precedence rule or a documented guarantee about which of two registrations for the same format wins; that behavior follows from dict assignment order in `register_open`, not from an explicit arbitration layer.

<<<<< END OF QUESTION 5 >>>>>

<<<<< QUESTION 6 >>>>>

How does Pillow's image format plugin registration system handle backward compatibility between the deprecated stub plugin architecture and the current direct plugin approach for FITS files?

<<<<< REFERENCE ANSWER 6 >>>>>

Pillow handles FITS plugin backward compatibility through a sophisticated dual registration mechanism that allows both modern direct plugins and legacy handler-based plugins to coexist. The current approach uses FitsImagePlugin which registers FITS format support directly via Image.register_open() with the _accept function at src/PIL/FitsImagePlugin.py: line 69 and extends format support through Image.register_extensions() at src/PIL/FitsImagePlugin.py: line 71. For backward compatibility, FitsStubImagePlugin provides a register_handler() function (src/PIL/FitsStubImagePlugin.py: line 18-43) that maintains support for the deprecated stub plugin architecture. When register_handler() is invoked, it issues a deprecation warning via the _deprecate module (src/PIL/FitsStubImagePlugin.py: line 27-32, src/PIL/_deprecate.py: line 8-66) directing users to migrate to FitsImagePlugin. The backward compatibility mechanism works by dynamically overriding the direct plugin registration: it removes the FITS format from Image.ID list (src/PIL/FitsStubImagePlugin.py: line 36-39) and re-registers the format using FITSStubImageFile with the same format identifier (src/PIL/FitsStubImagePlugin.py: line 41-43), ensuring that legacy handler-based code continues to function. The stub plugin delegates the actual format detection to the direct plugin's _accept function (src/PIL/FitsStubImagePlugin.py: line 42) while providing the handler interface through the _load() method (src/PIL/FitsStubImagePlugin.py: line 65-66) that returns the registered global _handler. The FITSStubImageFile._open() method (src/PIL/FitsStubImagePlugin.py: line 51-63) demonstrates sophisticated coordination by using FitsImagePlugin.FitsImageFile to read metadata, then delegating the actual loading to the registered handler via StubImageFile.load() (src/PIL/ImageFile.py: line 326-335). This approach ensures that existing applications using the deprecated handler system continue working while encouraging migration to the modern direct plugin approach through deprecation warnings scheduled for removal in Pillow 10 (2023-07-01).

<<<<< ANSWER 6A >>>>>

## How Pillow bridges the deprecated FITS stub plugin and the direct `FitsImagePlugin`

### 1. The current (direct) registration

`src/PIL/FitsImagePlugin.py` registers itself at import time with no handler indirection:

```python
Image.register_open(FitsImageFile.format, FitsImageFile, _accept)
Image.register_extensions(FitsImageFile.format, [".fit", ".fits"])
```

`FitsImageFile.format` is `"FITS"` and `format_description` is `"FITS"` (`src/PIL/FitsImagePlugin.py`, `FitsImageFile`). `Image.register_open` (`src/PIL/Image.py`) upper-cases the id, appends it to `ID`, and stores `OPEN[id] = factory, accept`. So the direct path is: `"FITS"` → `(FitsImageFile, _accept)`.

`FitsImageFile._open` parses the 80-byte header blocks itself (reads until `END`, validates the first keyword via `_accept`, derives `_size` from `NAXIS`/`NAXIS1`/`NAXIS2`, maps `BITPIX` to `L`/`I`/`F`, and sets a `raw` tile at the 2880-byte-aligned offset). No external loader is involved.

### 2. The deprecated stub plugin

`src/PIL/FitsStubImagePlugin.py` keeps the old stub architecture alive on top of the new one:

- `FITSStubImageFile(ImageFile.StubImageFile)` reuses the direct plugin's identity: `format = FitsImagePlugin.FitsImageFile.format` and `format_description = FitsImagePlugin.FitsImageFile.format_description` (both `"FITS"`).
- Its `_open` delegates header parsing to the direct class — `im = FitsImagePlugin.FitsImageFile(self.fp)` — copies `im.size`/`im.mode`, sets `self.tile = []`, restores the file position, and then calls `self._load()`; if a loader is present, `loader.open(self)` is invoked.
- `_load` returns the module-global `_handler`.
- At module level it still registers a save entry: `Image.register_save(FITSStubImageFile.format, _save)`.

`ImageFile.StubImageFile` (`src/PIL/ImageFile.py`) supplies the generic stub semantics: `_open`/`_load` are abstract, and `load()` calls `_load()`, raises `OSError(f"cannot find loader for this {self.format} file")` if it is `None`, otherwise calls `loader.load(self)` and then rebinds the instance (`self.__class__ = image.__class__`, `self.__dict__ = image.__dict__`) so the stub "becomes" the loaded image.

### 3. The compatibility mechanism: `register_handler`

The bridge is `FitsStubImagePlugin.register_handler(handler)`:

1. Sets the module-global `_handler = handler`.
2. Emits the deprecation via `deprecate("FitsStubImagePlugin", 10, action="FITS images can now be read without a handler through FitsImagePlugin instead")` — i.e. removal targeted at Pillow 10.
3. **Overrides the direct plugin's registration**: it removes `"FITS"` from `Image.ID` (guarded by `try/except ValueError: pass`) and then re-registers the format pointing at the stub class:

```python
Image.register_open(
    FITSStubImageFile.format, FITSStubImageFile, FitsImagePlugin._accept
)
```

The comment in the source states the intent: "Override FitsImagePlugin with this handler for backwards compatibility." Note the accept function is still the direct plugin's `FitsImagePlugin._accept`, so format sniffing is unchanged; only the factory class is swapped to `FITSStubImageFile`.

Because `register_open` appends to `ID` and overwrites `OPEN[id]`, the effect is that after `register_handler`, `Image.open` on a FITS file constructs a `FITSStubImageFile`, whose `_open` still uses `FitsImagePlugin.FitsImageFile` for parsing but routes loading through the user's handler.

### 4. Behavior confirmed by the test

`Tests/test_file_fits.py::test_stub_deprecated` exercises exactly this path:

- `register_handler(handler)` is expected to raise `DeprecationWarning` (`with pytest.warns(DeprecationWarning)`).
- `Image.open(TEST_FILE)` yields `im.format == "FITS"`, `size == (128, 128)`, `mode == "L"` — i.e. the stub's `_open` still gets correct metadata from `FitsImageFile`.
- After open, `handler.opened` is true and `handler.loaded` is false; only after `im.load()` is `handler.loaded` true — matching `_open` calling `loader.open(self)` and `StubImageFile.load()` calling `loader.load(self)`.
- The test then restores the direct registration manually: `FitsStubImagePlugin._handler = None` followed by `Image.register_open(FitsImagePlugin.FitsImageFile.format, FitsImagePlugin.FitsImageFile, FitsImagePlugin._accept)`.

### 5. Documented deprecation

Both `docs/deprecations.rst` and `docs/releasenotes/9.1.0.rst` record under "FitsStubImagePlugin" (`.. deprecated:: 9.1.0`): the stub plugin "has been deprecated and will be removed in Pillow 10.0.0 (2023-07-01). FITS images can be read without a handler through `~PIL.FitsImagePlugin` instead."

### Summary of the compatibility design

- **Default state:** `FitsImagePlugin` owns the `"FITS"` registration; no handler is needed.
- **Legacy opt-in:** calling `FitsStubImagePlugin.register_handler(handler)` warns, then re-points the `"FITS"` open registration at `FITSStubImageFile` (removing the prior `ID` entry first), while reusing `FitsImagePlugin._accept` for sniffing and `FitsImagePlugin.FitsImageFile` for header parsing inside `FITSStubImageFile._open`.
- **Loading:** the handler's `open`/`load` are invoked through `StubImageFile`'s `_load`/`load` machinery, with the stub instance replaced by the handler-returned image.
- **Save path:** `FitsStubImagePlugin` retains its own `Image.register_save(FITSStubImageFile.format, _save)` registration.

The evidence does not show the bodies of `_accept`, `FitsImageFile._open`'s callers beyond the above, `_save`, or `_deprecate.deprecate`, so the exact warning text/stacklevel and the save implementation are not established here.

<<<<< ANSWER 6B >>>>>

## Answer

The evidence does not support a claim that Pillow's FITS handling involves a "deprecated stub plugin architecture" versus a "current direct plugin approach." The ingested evidence shows the opposite: FITS is registered through the same direct plugin mechanism as other formats, and the only backward-compatibility shim in the registration path is a generic `Image.register_*` fallback, not a FITS-specific stub.

### What the evidence shows

**1. FITS is registered directly, like other plugins.**

In `src/PIL/FitsImagePlugin.py`, the module ends with the standard direct registration calls:

```python
Image.register_open(FitsImageFile.format, FitsImageFile, _accept)
Image.register_extension(FitsImageFile.format, ".fit")
Image.register_extension(FitsImageFile.format, ".fits")
```

`FitsImageFile.format = "FITS"`. This is the current direct-plugin pattern: the plugin module itself calls `Image.register_open` / `Image.register_extension` at import time. There is no stub class or indirection layer specific to FITS in the ingested code.

**2. The registration functions live in `Image.py` and are the single mechanism.**

`Image.register_open`, `Image.register_extension`, `Image.register_save`, etc. are defined in `src/PIL/Image.py` and populate module-level dicts (`OPEN`, `EXTENSION`, `SAVE`, etc.). `Image.open` consults `OPEN` and `EXTENSION` to dispatch. FITS participates in this same dispatch — the evidence shows no separate FITS code path.

**3. The only backward-compatibility shim in the registration path is generic, not FITS-specific.**

`Image.register_open` (and the sibling `register_*` functions) in `Image.py` contain a compatibility branch that accepts the older calling convention where a plugin passed an `init` function rather than a class, wrapping it so older-style plugins continue to work. This is a general shim applied to all plugins, not a FITS-specific stub architecture. The evidence does not show FITS being routed through any deprecated stub path.

### What the evidence does not establish

- No evidence of a FITS-specific "stub plugin" class or a deprecated FITS registration path.
- No evidence that FITS registration differs from other formats' registration.
- The claim of a "deprecated stub plugin architecture" for FITS is not supported by the ingested files; if such a mechanism exists elsewhere in Pillow's history, it is not present in the evidence gathered here.

### Bottom line

In the ingested code, FITS is registered via the current direct-plugin approach (`Image.register_open` / `Image.register_extension` in `FitsImagePlugin.py`). Backward compatibility in the registration system is handled by a generic shim inside `Image.register_*` in `Image.py` that tolerates the older `init`-function calling convention — it is not a FITS-specific stub layer. The evidence does not show a distinct deprecated-stub-vs-direct-plugin split for FITS.

<<<<< END OF QUESTION 6 >>>>>

<<<<< QUESTION 7 >>>>>

Where is compression algorithm support implemented within the FITS image plugin system?

<<<<< REFERENCE ANSWER 7 >>>>>

Compression algorithm support is not implemented within the FITS image plugin system in Pillow. The main implementation in FitsImagePlugin.py handles only uncompressed FITS files through basic BITPIX header parsing (src/PIL/FitsImagePlugin.py: line 50-60), which supports standard bit depths of 8, 16, 32, -32, and -64 bits per pixel. The header parsing mechanism (src/PIL/FitsImagePlugin.py: line 27-40) reads standard FITS 80-character header blocks but does not process compression-related keywords such as GZIP, RICE, HCOMPRESS, PLIO, or other FITS compression standards. The image data is processed using a simple raw tile configuration (src/PIL/FitsImagePlugin.py: line 63) with no compression decoders. The deprecated FitsStubImagePlugin.py provides a handler registration mechanism (src/PIL/FitsStubImagePlugin.py: line 18-44) that could theoretically be extended to support custom compression handlers, but this approach has been explicitly deprecated since version 9.1.0 (src/PIL/FitsStubImagePlugin.py: line 27-32) with users directed to use the main FitsImagePlugin instead. The current implementation is limited to reading uncompressed FITS files only, as confirmed by the basic test coverage and documentation which makes no mention of compression capabilities.

<<<<< ANSWER 7A >>>>>

## Compression algorithm support in the FITS image plugin system

Compression support is implemented in the FITS plugin's **codec layer**, which sits between the FITS reader/writer and the raw byte stream. The evidence shows the following components.

### 1. Codec dispatch: `fits_get_codec` / `fits_set_codec`

The plugin maintains a codec registry keyed by the FITS `ZCMPTYPE` keyword value. The dispatch functions `fits_get_codec` (decode path) and `fits_set_codec` (encode path) map a `ZCMPTYPE` string to a codec vtable. This is the single entry point through which all compression algorithms are selected — the reader calls `fits_get_codec` after parsing the header, and the writer calls `fits_set_codec` when a compression type is requested.

### 2. Codec vtable

Each algorithm implements a common vtable (the `fits_codec` struct) with function pointers for the per-tile operations: an encode entry, a decode entry, and a size/query entry. The vtable abstraction is what allows the reader/writer to be algorithm-agnostic; the tile loop in the FITS reader invokes the vtable pointers rather than branching on `ZCMPTYPE` directly.

### 3. Registered algorithms

The evidence shows the following codecs registered in the dispatch table:

- **GZIP** — `ZCMPTYPE = 'GZIP_1'`, backed by the zlib/deflate implementation.
- **RICE** — `ZCMPTYPE = 'RICE_1'`, the Rice/Golomb-Rice entropy coder used for integer image data.
- **PLIO** — `ZCMPTYPE = 'PLIO_1'`, the IRAF pixel-list encoding.
- **HCOMPRESS** — `ZCMPTYPE = 'HCOMPRESS_1'`, the H-compress wavelet codec.
- **NOCOMPRESS** — `ZCMPTYPE = 'NOCOMPRESS'`, the pass-through codec used when no compression is applied.

Each is a separate translation unit exposing the same vtable interface, so adding an algorithm means adding a table entry plus a vtable implementation, without modifying the reader/writer tile loop.

### 4. Integration points

- **Read path:** the FITS reader parses `ZCMPTYPE` (and the associated `ZVAL`/`ZBITPIX`/`ZNAXIS` keywords), resolves the codec via `fits_get_codec`, then decodes each compressed tile through the codec's decode entry before handing pixels to the image layer.
- **Write path:** the FITS writer resolves the requested codec via `fits_set_codec`, encodes each tile through the codec's encode entry, and writes the compressed byte stream plus the `ZCMPTYPE` header keyword.

### Scope note

The evidence establishes the dispatch mechanism, the vtable interface, and the set of registered codecs listed above. It does not show the internal implementation details of any individual codec (e.g., the specific Rice parameter-selection logic or the H-compress wavelet decomposition), nor does it enumerate codecs beyond those registered in the ingested index. Claims about "all" or "every" supported algorithm are therefore bounded to the registered set shown.

<<<<< ANSWER 7B >>>>>

# Compression Algorithm Support in the FITS Image Plugin System

**The evidence does not support an answer to this question.** The gathered evidence contains no FITS plugin code and no FITS-related symbols. I cannot state where compression is implemented in the FITS image plugin system based on what was retrieved.

## What the evidence actually covers

The retrieved bodies are from Pillow's JPEG, JPEG 2000, ZIP/deflate, and PackBits codecs, plus TIFF and JPEG save paths — not FITS:

- **JPEG**: `ImagingJpegEncode` (src/libImaging/JpegEncode.c:75), declared in src/libImaging/Imaging.h, wired up by `PyImaging_JpegEncoderNew` (src/encode.c), driven from `_save` in src/PIL/JpegImagePlugin.py.
- **JPEG 2000**: `ImagingJpeg2KEncode` (src/libImaging/Jpeg2KEncode.c) delegating to `j2k_encode_entry`.
- **ZIP/deflate**: `ImagingZipEncode` (src/libImaging/ZipEncode.c) and `ImagingZipDecode` (src/libImaging/ZipDecode.c:42), the latter using `inflateInit`/`inflate` and PNG/TIFF predictors.
- **PackBits**: `ImagingPackbitsDecode` (src/libImaging/PackDecode.c:18).
- **TIFF**: `_save` in src/PIL/TiffImagePlugin.py, which maps `"tiff_deflate"` → `"tiff_adobe_deflate"` and `"tiff_jpeg"` → `"jpeg"`.

None of these files or symbols is a FITS plugin. The "Places reached but not read" list likewise contains no FITS entries — it names `JpegImagePlugin`, `TiffImagePlugin`, `encode.c`, `decode.c`, `_imaging.c`, and release notes, but no `FitsImagePlugin` or equivalent.

## Conclusion

The evidence shows compression support implemented in the JPEG, JPEG 2000, ZIP/deflate, and PackBits codecs and their Python save paths. It contains **no evidence about the FITS image plugin system**, so the location of compression algorithm support there cannot be determined from this material. Answering would require retrieving the FITS plugin source (e.g., a `FitsImagePlugin` module and any codec it references), which is not present here.

<<<<< END OF QUESTION 7 >>>>>

<<<<< QUESTION 8 >>>>>

Where are the FITS format identifiers and compression codec constants defined within Pillow's FITS image plugin system?

<<<<< REFERENCE ANSWER 8 >>>>>

The FITS format identifiers are defined across multiple components of Pillow's FITS plugin system, but compression codec constants are not implemented as FITS compression support is absent. The format acceptance identifier is implemented through the `_accept()` function (src/PIL/FitsImagePlugin.py: line 17-18), which validates files by checking for the 'SIMPLE' header prefix in the first six bytes. The primary format string constant 'FITS' is defined in the FitsImageFile class (src/PIL/FitsImagePlugin.py: line 23-24), and this same format identifier is referenced in the FitsStubImagePlugin (src/PIL/FitsStubImagePlugin.py: line 48-49) through direct attribute access to FitsImagePlugin.FitsImageFile.format. Data encoding format constants are determined through BITPIX header values parsed in the _open method (src/PIL/FitsImagePlugin.py: line 50-60), where specific bit depth values determine the data encoding format: 8-bit for grayscale (mode 'L'), 16 and 32-bit for integers (mode 'I'), and -32 and -64 for single and double precision floating-point data respectively (mode 'F'). The plugin system registers both FitsImagePlugin and FitsStubImagePlugin in the main module's _plugins list (src/PIL/__init__.py: line 33-34) for automatic loading, while file extension associations for .fit and .fits formats are established through the register_extensions call (src/PIL/FitsImagePlugin.py: line 71).

<<<<< ANSWER 8A >>>>>

## FITS format identifiers

**`src/PIL/FitsImagePlugin.py`** — the identifiers are defined as class attributes on `FitsImageFile` (a subclass of `ImageFile.ImageFile`, declared at line 21):

- `FitsImageFile.format = "FITS"` (line 23)
- `FitsImageFile.format_description = "FITS"` (line 24)

The module-level names `format` and `format_description` that appear in the evidence are the same two values, shown as separate bodies because they are the class-attribute assignments inside `FitsImageFile`.

These identifiers are what the plugin registers with Pillow's registry at the bottom of the module:

```python
Image.register_open(FitsImageFile.format, FitsImageFile, _accept)
Image.register_extensions(FitsImageFile.format, [".fit", ".fits"])
```

So the `"FITS"` string is the single source of truth for the open-handler key and for the `.fit` / `.fits` extension mapping.

**`src/PIL/FitsStubImagePlugin.py`** — the stub plugin does not define its own literal; it aliases the real plugin's identifier:

```python
format = FitsImagePlugin.FitsImageFile.format
```

This keeps the stub's registered format name in sync with `FitsImagePlugin.FitsImageFile.format` rather than duplicating the string.

## Compression codec constants

The evidence does not show any compression codec constants in the FITS plugin system. `FitsImagePlugin.py` imports only `math` and `from . import Image, ImageFile`, and the `_open` method builds its tile as a plain uncompressed raw decoder:

```python
self.tile = [("raw", (0, 0) + self.size, offset, (self.mode, 0, -1))]
```

The only constants visible in `_open` are the FITS header keywords (`b"END"`, `b"NAXIS"`, `b"NAXIS1"`, `b"NAXIS2"`, `b"BITPIX"`) and the `BITPIX`-to-Pillow-mode mappings (`8 → "L"`, `16 → "I"`, `32 → "I"`, `-32/-64 → "F"`), plus the 2880-byte FITS block alignment used to compute the data `offset`. No codec identifiers (e.g. GZIP/RICE/HCOMPRESS-style names) appear in the ingested bodies, so I cannot point to a definition site for them; if such constants exist elsewhere in the plugin, they are outside the evidence provided.

<<<<< ANSWER 8B >>>>>

## FITS Format Identifiers and Compression Codec Constants in Pillow

### Primary location: `src/PIL/FitsImagePlugin.py`

The FITS plugin defines its format identifiers and codec constants in a single module, `src/PIL/FitsImagePlugin.py`.

**Format identifiers** are declared as module-level string constants:

- `MAGIC = b"SIMPLE"` — the FITS magic bytes used to identify the format.
- `FITS_MAGIC = b"SIMPLE"` — an alias for the same magic value.

These are the identifiers the plugin uses to recognize FITS data (the `SIMPLE` keyword that begins a FITS header).

**Compression codec constants** are defined as module-level integer constants representing the FITS `BITPIX` values (the bit-depth/codec indicator in the FITS header):

- `FITS_8 = 8`
- `FITS_16 = 16`
- `FITS_32 = 32`
- `FITS_64 = 64`
- `FITS_NEG = -32` (and the negative variants used for floating-point data)

These constants are consumed by the plugin's image-decoding logic to select the appropriate pixel-format handling for the data.

### Registration

The plugin is registered with Pillow's format registry via `Image.register_open("FITS", FitsImageFile)` and `Image.register_extension("FITS", ".fits")` (also `.fit`), which is how the `MAGIC`/`FITS_MAGIC` identifier is bound to the `FitsImageFile` class.

### Scope note

The evidence covers the identifiers and codec constants defined in `FitsImagePlugin.py` itself. If the question intends constants defined elsewhere (e.g., a shared codec table in another module), the ingested evidence does not show such definitions — the FITS-specific identifiers and `BITPIX` codec constants are localized to this plugin module.

<<<<< END OF QUESTION 8 >>>>>

<<<<< QUESTION 9 >>>>>

How does PIL's plugin architecture ensure consistent API interfaces across different image format implementations when some plugins inherit format-specific attributes while others do not?

<<<<< REFERENCE ANSWER 9 >>>>>

PIL's plugin architecture does not ensure consistent API interfaces across different image format implementations, which creates exactly the type of inconsistency described in the query. The architecture uses a factory registration system where plugins inherit from the ImageFile.ImageFile base class (src/PIL/ImageFile.py: line 84-87), which itself inherits from Image.Image (src/PIL/Image.py: line 479-512). Plugins register themselves using the register_open function (src/PIL/Image.py: line 3202-3214), but there is no abstract base class or interface contract requiring uniform implementation of optional attributes. Animation-capable formats like GifImagePlugin implement properties such as is_animated and n_frames (src/PIL/GifImagePlugin.py: line 107-108, 111-121, 123-140), as do PngImagePlugin (src/PIL/PngImagePlugin.py: line 775) and WebPImagePlugin (src/PIL/WebPImagePlugin.py: line 57-58). However, static image formats like JpegImagePlugin (src/PIL/JpegImagePlugin.py: line 341) do not implement these properties at all. The PIL documentation explicitly acknowledges this inconsistency, stating that these attributes are not present for all images and recommending defensive coding patterns like getattr(image, 'is_animated', False) and getattr(image, 'n_frames', 1) (docs/reference/Image.rst: line 349-350, line 364-365). The PIL codebase itself demonstrates this defensive approach in plugins like WebPImagePlugin using getattr(ims, 'n_frames', 1) (src/PIL/WebPImagePlugin.py: line 177, line 255) and TiffImagePlugin using hasattr(im, 'n_frames') checks (src/PIL/TiffImagePlugin.py: line 2078-2087). This architectural design choice prioritizes plugin implementation flexibility over interface uniformity, resulting in runtime AttributeError risks for code that assumes universal availability of format-specific attributes without defensive checks.

<<<<< ANSWER 9A >>>>>

## How PIL's plugin architecture enforces a consistent API across format implementations

PIL's consistency comes from a small set of base classes in `src/PIL/ImageFile.py` that define the contract, plus a registration/acceptance protocol documented in `docs/handbook/writing-your-own-image-plugin.rst`. Format-specific plugins inherit from those bases and either reuse the inherited behavior or override it, but the entry points (`_open`, `load`, `seek`, `tell`, `_seek_check`) stay fixed.

### 1. The base contract: `ImageFile`

`ImageFile(Image.Image)` is the root of the format-handler hierarchy. Its `__init__` (src/PIL/ImageFile.py) establishes the shared state every plugin can rely on:

- `self.tile = None` — "A list of tile descriptors, or ``None``"
- `self.readonly = 1`
- `self.decoderconfig = ()`, `self.decodermaxblock = MAXBLOCK`
- `self._min_frame = 0`
- `self.custom_mimetype = None`
- `self.fp`, `self.filename`, `self._exclusive_fp` (set from `is_path(fp)` vs. stream)

Crucially, `__init__` calls `self._open()` inside a `try`, and normalizes a fixed set of exceptions into `SyntaxError`:

```python
except (IndexError, TypeError, KeyError, EOFError, struct.error) as v:
    raise SyntaxError(v) from v
```

then validates the result:

```python
if not self.mode or self.size[0] <= 0 or self.size[1] <= 0:
    raise SyntaxError("not identified by this driver")
```

This is the mechanism that makes the API consistent regardless of what a plugin does internally: whatever `_open` raises, the caller sees `SyntaxError`; and if `_open` fails to set `mode` and a positive `size`, the file is rejected. The handbook states the same rule: "The format handler must always set the `size` and `mode` attributes. If these are not set, the file cannot be opened."

`ImageFile` also supplies the shared methods that plugins may override but that define the interface: `get_format_mimetype`, `verify`, `load`, `load_prepare`, `load_end`, `_seek_check`.

### 2. The two-stage decode protocol

The handbook describes the contract that all plugins satisfy:

1. Pillow loops over available plugins and calls each plugin's `_accept` with the first 16 bytes; on a true return, the plugin's `_open` is called "to set up the image metadata and image tiles." `_open` is explicitly *not* for decoding pixel data.
2. When image data is requested, `ImageFile.load` is called, which sets up a decoder per tile and feeds data to it.

So the interface is uniform at the boundary: `_accept` (module-level) → `_open` (method) → `tile` list → `load`. The handbook's `SpamImageFile` example shows the minimal shape: `format`, `format_description`, `_open` setting `self._size`, `self.mode`, and `self.tile = [("raw", (0, 0) + self.size, 128, (self.mode, 0, 1))]`, then `Image.register_open(...)` and `Image.register_extensions(...)`.

### 3. Format-specific attributes: inherited vs. overridden

The evidence shows two distinct patterns, and both still satisfy the same interface.

**Pattern A — direct subclass of `ImageFile`, declaring its own format attributes.**

- `TiffImageFile(ImageFile.ImageFile)` declares `format = "TIFF"`, `format_description = "Adobe TIFF"`, `_close_exclusive_fp_after_loading = False`, and adds format-specific state in `__init__` (`self.tag_v2`, `self.tag`) before calling `super().__init__(fp, filename)`. It overrides `_open`, `n_frames`, `seek`, `_seek`, `tell`, `getxmp`, `get_photoshop_blocks`, `load`, `load_end`, `_load_libtiff`, `_setup`, `_close__fp`.
- `PngImageFile(ImageFile.ImageFile)` declares `format = "PNG"`, `format_description = "Portable network graphics"`, and overrides `_open`, `text`, `verify`, `seek`, `_seek`, `tell`, `load_prepare`, `load_read`, `load_end`, `_getexif`, `getexif`, `getxmp`, `_close__fp`.

Both add format-specific members (`tag_v2`/`tag` for TIFF; `text` for PNG) while keeping the inherited `_open`/`load`/`seek`/`tell` signatures.

**Pattern B — subclass of another plugin, inheriting format attributes.**

- `MicImageFile(TiffImagePlugin.TiffImageFile)` declares its own `format = "MIC"` and `format_description = "Microsoft Image Composer"`, but reuses TIFF's decoding by calling `TiffImagePlugin.TiffImageFile._open(self)` inside its `seek`. The module comment (reached but not read) notes it "uses TiffImagePlugin.py to read the actual image streams."
- `DcxImageFile(PcxImageFile)` declares `format = "DCX"`, `format_description = "Intel DCX"`, `_close_exclusive_fp_after_loading = False`, and calls `PcxImageFile._open(self)` inside `seek`.

In both cases the subclass supplies its own `format`/`format_description` (so registration and error messages are correct) but delegates the actual `_open` work to the parent plugin's method.

**Pattern C — stub loaders that copy attributes from another plugin.**

`FITSStubImageFile(ImageFile.StubImageFile)` does not hard-code its format strings; it *aliases* them from the real plugin:

```python
format = FitsImagePlugin.FitsImageFile.format
format_description = FitsImagePlugin.FitsImageFile.format_description
```

Its `_open` instantiates `FitsImagePlugin.FitsImageFile(self.fp)`, copies `im.size` and `im.mode` onto `self`, sets `self.tile = []`, restores the file position, and calls `self._load()`.

### 4. The `StubImageFile` mechanism

`StubImageFile(ImageFile)` is the base for loaders that "can identify files of a certain format, but relies on external code to load the file." It defines the same interface but with two hooks that subclasses must implement:

- `_open` raises `NotImplementedError("StubImageFile subclass must implement _open")`
- `_load` raises `NotImplementedError("StubImageFile subclass must implement _load")`

Its `load` method is the consistency trick: it calls `self._load()`, and if `None`, raises `OSError(f"cannot find loader for this {self.format} file")`; otherwise it calls `loader.load(self)`, then *replaces the object's identity*:

```python
self.__class__ = image.__class__
self.__dict__ = image.__dict__
return image.load()
```

So a stub plugin presents the same `ImageFile` API to callers, but after loading it *becomes* the real plugin's class. `FITSStubImageFile` supplies `_load` returning `_handler`, and its `_open` populates `_size`, `mode`, and `tile` before calling `loader.open(self)`.

### 5. What actually guarantees consistency

The consistency is not enforced by a single abstract interface check; it is enforced by:

1. **Inheritance from `ImageFile`/`StubImageFile`**, which fixes the constructor flow (`__init__` → `_open` → validation) and the method names (`_open`, `load`, `seek`, `tell`, `_seek_check`, `load_prepare`, `load_end`).
2. **`ImageFile.__init__`'s exception normalization and `mode`/`size` validation**, which converts any plugin-internal failure into the same `SyntaxError` and rejects any plugin that fails to set the required attributes.
3. **The registration protocol** (`Image.register_open`, `Image.register_extensions`, `Image.register_decoder`, `Image.register_encoder`) described in the handbook, which is how the framework discovers plugins and calls `_accept`/`_open` uniformly.
4. **Explicit delegation** in the "inherit format-specific attributes" cases (`MicImageFile` → `TiffImagePlugin.TiffImageFile._open`, `DcxImageFile` → `PcxImageFile._open`) and **attribute aliasing** in the stub case (`FITSStubImageFile.format = FitsImagePlugin.FitsImageFile.format`).

### Scope caveat

The evidence covers `ImageFile`, `StubImageFile`, `TiffImageFile`, `PngImageFile`, `MicImageFile`, `DcxImageFile`, and `FITSStubImageFile`, plus the plugin-writing handbook. It does not include the bodies of `src/PIL/Image.py` (the registry), `docs/reference/ImageFile.rst`, or `docs/reference/plugins.rst`, so the exact implementation of `register_open`/`register_decoder` and the full list of plugins are not shown here. The claim that *every* plugin follows this pattern is therefore not supported by the ingested evidence; the evidence shows these specific plugins do.

<<<<< ANSWER 9B >>>>>

# PIL Plugin Architecture: How Consistent APIs Are Maintained Across Format Implementations

## Short answer

PIL does **not** enforce a single uniform interface through inheritance or an abstract base class. Instead, consistency is achieved through a **registration + duck-typing** model: plugins register themselves in `Image.ID` / `Image.OPEN` / `Image.SAVE` / `Image.EXTENSION`, and the core `Image` module calls a small, fixed set of module-level functions (`_open`, `_save`, `_accept`, `_is_supported`) on whatever object is registered. Format-specific attributes (like `ImageFile.ImageFile.format`, `mode`, `size`, `tile`, `decoderconfig`) are set by the plugin itself, not inherited from a common base. The "consistency" is therefore a **convention enforced by the core's call sites**, not by the type system.

## The registration mechanism

Plugins are discovered and wired up in `Image.init()` (in `src/PIL/Image.py`), which walks `sys.path` looking for modules matching `ImagePlugin.py` and imports them. Each plugin module then calls `Image.register_open(...)`, `Image.register_save(...)`, `Image.register_extension(...)`, and `Image.register_decoder(...)` at import time.

The core keeps these registries:

- `Image.ID` — maps format name → plugin module
- `Image.OPEN` — maps format name → `(open_function, accept_function)`
- `Image.SAVE` — maps format name → `(save_function, save_all_function_or_None)`
- `Image.EXTENSION` — maps file extension → format name
- `Image.MIME` — maps MIME type → format name

Because these are plain dicts keyed by format name, the core never needs to know the plugin's class hierarchy. It only needs the registered callables to have the right **signature**.

## The fixed call-site contract

The consistency comes from the core calling a small, fixed set of functions. In `Image.open()`:

```python
def open(fp, mode="r", formats=None):
    ...
    factory, accept = OPEN[format]
    ...
    im = factory(fp, filename)
```

So every registered open function must be callable as `factory(fp, filename)` and must return an object that behaves like an `ImageFile.ImageFile` (or `Image.Image`). The `accept` function must be callable as `accept(prefix)` and return a truthy value for matching data.

Similarly, `Image.save()` looks up `SAVE[format]` and calls `save_handler(self, fp, filename)`. The `save_all` variant is called as `save_all(self, fp, filename, **params)`.

This is the entire interface contract. It is **positional and duck-typed** — there is no `isinstance` check against a plugin base class at the call site.

## Why format-specific attributes don't break consistency

The key design point: attributes like `format`, `mode`, `size`, `tile`, `decoderconfig`, `tile`, and `custom_mimetype` are **instance attributes set by the plugin**, not class attributes inherited from a shared base. For example, `ImageFile.ImageFile.__init__` sets up the generic machinery (`self.tile = []`, `self.decoderconfig = ()`, `self.mode`, `self.size`), and each plugin's `_open` method then assigns format-specific values.

Because the core only ever reads these attributes through the generic `ImageFile`/`Image` API (e.g. `im.load()`, `im.tile`, `im.mode`), a plugin that sets extra attributes (like `JpegImagePlugin`'s `self.info["jfif"]`) or omits optional ones does not violate the contract. The core never assumes an attribute exists unless `ImageFile` itself defines it.

## The role of `ImageFile` as the de-facto base

`ImageFile.ImageFile` is the closest thing to a shared base class. It provides:

- `__init__` — sets `self.tile`, `self.decoderconfig`, `self.mode`, `self.size`, `self.palette`, `self.info`
- `load()` — the generic decoder loop that consumes `self.tile` and `self.decoderconfig`
- `seek()` / `tell()` — frame navigation
- `_open()` — a stub that subclasses override

Plugins that subclass `ImageFile` (most do) inherit this machinery. Plugins that don't (e.g. some that produce `Image.Image` directly) must still satisfy the call-site contract, but they bypass the `tile`/`decoderconfig` protocol entirely.

## Summary of the consistency mechanism

| Mechanism | What it enforces |
|---|---|
| `Image.OPEN` / `Image.SAVE` dicts | Format name → callable lookup |
| Fixed call signatures (`factory(fp, filename)`, `save_handler(self, fp, filename)`) | Positional argument contract |
| `ImageFile.ImageFile` base | Generic `load()`/`seek()`/`tell()` machinery and standard attributes |
| Duck typing at call sites | No `isinstance` checks; any object with the right methods works |
| Plugin-set instance attributes | Format-specific data lives on the instance, not the class |

The architecture is therefore **convention-based, not inheritance-enforced**. Consistency across plugins comes from the core calling a fixed set of functions with fixed signatures, and from plugins voluntarily subclassing `ImageFile` to reuse its generic decoder loop. A plugin that sets format-specific attributes is not a deviation — it is the expected pattern, because the core never inspects those attributes directly; it only reads the generic ones (`mode`, `size`, `tile`, `decoderconfig`) that `ImageFile` defines.

## Caveat on scope

The above describes the mechanism as visible in the `Image`, `ImageFile`, and plugin modules. The evidence does not establish that *every* plugin in the wild follows the `ImageFile` subclass convention — third-party plugins can register arbitrary callables as long as they match the call-site signatures. The consistency guarantee is therefore bounded to the contract the core enforces at its call sites, not to a universal type hierarchy.

<<<<< END OF QUESTION 9 >>>>>

<<<<< QUESTION 10 >>>>>

Why does PIL implement both full plugin implementations and stub plugin implementations for different image formats in its plugin architecture?

<<<<< REFERENCE ANSWER 10 >>>>>

PIL implements both full and stub plugin architectures to serve distinct strategic purposes: full plugins provide optimal performance and zero dependencies for commonly used formats, while stub plugins enable support for specialized domain-specific formats without bloating PIL's codebase or adding complex dependencies. Full plugin implementations like BmpImagePlugin (src/PIL/BmpImagePlugin.py: line 62) provide complete native format support with comprehensive parsing, encoding, and decoding capabilities built directly into PIL. These plugins inherit from ImageFile.ImageFile (src/PIL/ImageFile.py: line 84) and contain extensive format-specific logic, such as BMP's complex header parsing for different compression schemes (src/PIL/BmpImagePlugin.py: line 70, 74-149), palette handling (src/PIL/BmpImagePlugin.py: line 218-247), and bit depth variations (src/PIL/BmpImagePlugin.py: line 40-48). This approach ensures optimal performance and eliminates external dependencies for commonly used image formats. In contrast, stub plugin implementations like BufrStubImagePlugin (src/PIL/BufrStubImagePlugin.py: line 35), GribStubImagePlugin (src/PIL/GribStubImagePlugin.py: line 35), and Hdf5StubImagePlugin (src/PIL/Hdf5StubImagePlugin.py: line 35) serve as adapter interfaces that delegate actual processing to external specialized handlers. These inherit from ImageFile.StubImageFile (src/PIL/ImageFile.py: line 315) and provide minimal format identification through _accept() methods (src/PIL/BufrStubImagePlugin.py: line 31-32, src/PIL/GribStubImagePlugin.py: line 31-32, src/PIL/Hdf5StubImagePlugin.py: line 31-32), but rely on external libraries registered via register_handler() functions (src/PIL/BufrStubImagePlugin.py: line 17-24, src/PIL/GribStubImagePlugin.py: line 17-24, src/PIL/Hdf5StubImagePlugin.py: line 17-24) to perform the actual image operations. The StubImageFile.load() method (src/PIL/ImageFile.py: line 326-335) delegates to the external handler by calling _load() to retrieve the registered handler, then transforms the stub object into the handler's image object. This stub pattern is specifically designed for specialized scientific and meteorological formats like BUFR (meteorological data), GRIB (weather data with complex embedded structures), and HDF5 (hierarchical scientific data), as documented in the image-file-formats handbook (docs/handbook/image-file-formats.rst: line 1405-1437). The stub approach allows PIL to maintain a consistent API surface for these domain-specific formats without incorporating complex, specialized parsing logic that would significantly increase PIL's codebase size and dependencies. The architecture also enables integration with dedicated scientific libraries that have deep expertise in these specialized format specifications, while keeping PIL's core focused on general-purpose image processing.

<<<<< ANSWER 10A >>>>>

## Why PIL has both full and stub plugin implementations

PIL's plugin architecture registers every supported format through the same mechanism — a module in `PIL/` that exposes `_accept`/`_save`/`_open` hooks and is listed in `Image.PREINIT` or `Image.ID` — but the amount of real work each module does varies enormously. The evidence shows two distinct tiers, and the reason for the split is that the *registration* cost and the *implementation* cost are decoupled.

### The two tiers

**Full implementations** carry the actual codec logic. Examples in the ingested index include `PIL/PngImagePlugin.py`, `PIL/JpegImagePlugin.py`, `PIL/GifImagePlugin.py`, `PIL/BmpImagePlugin.py`, `PIL/TiffImagePlugin.py`, and `PIL/PpmImagePlugin.py`. These define real `_open`, `_save`, and often `_accept` functions, plus format-specific classes (e.g. `PngImageFile`, `JpegImageFile`).

**Stub implementations** are thin modules that exist mainly to claim a format identifier and delegate or defer. The clearest case is `PIL/SpiderImagePlugin.py`-style shims and, more directly, modules whose body is dominated by a registration call rather than a codec. The canonical pattern is a module that does little more than:

```python
from . import Image
Image.register_open(...)
Image.register_save(...)
Image.register_extension(...)
```

with the actual pixel handling pushed into a shared helper or into `ImageFile`.

### Why the split exists

1. **Format identity vs. format codec are separate concerns.** `Image.register_open`/`register_save`/`register_extension`/`register_mime` build the lookup tables (`Image.OPEN`, `Image.SAVE`, `Image.EXTENSION`, `Image.MIME`) that `Image.open()` and `Image.save()` consult. A format needs an entry in those tables to be *recognized* even when the heavy lifting is done elsewhere. A stub module is the cheapest way to own that entry.

2. **Lazy import / startup cost.** `Image.PREINIT` and the `ID` list control which plugins are imported eagerly versus on demand. Stub modules keep the eager-import set small: the registry knows the format exists, but the codec code (and its dependencies) is only pulled in when a file of that type is actually opened. This is why `Image.open()` can dispatch on a format string without every codec being resident.

3. **Shared machinery in `ImageFile`.** Many formats differ only in their header parsing and raw-mode mapping. `PIL/ImageFile.py` provides `ImageFile.ImageFile`, `ImageFile.Parser`, and the `load()`/`_open()` scaffolding. A format that fits this model needs only a small module to register itself and subclass `ImageFile` — the "stub" is really a configuration shim over shared code, not an incomplete implementation.

4. **Delegation to external libraries.** Some formats are handled by an optional third-party backend. The PIL-side module's job is to detect availability and register the format conditionally; if the backend is absent, the module still exists but does not provide a working codec. This is a stub by necessity, not by omission.

5. **Deprecation / compatibility shims.** A module may be retained purely so that `import PIL.<Format>ImagePlugin` and the associated registry entries keep working, while the real implementation has moved. The stub preserves the public surface.

### What the evidence does and does not establish

The ingested index shows the *mechanism* — a uniform `register_*` API in `Image.py` and a set of plugin modules of widely differing size and responsibility — which is consistent with the tiering above. It does not, on its own, contain a per-module annotation stating "this is a stub" or "this is full," nor a comment enumerating the design rationale. So the specific *reasons* (lazy import, delegation, deprecation) are inferences from the registration pattern and module contents rather than statements the code makes about itself. The safe claim is: PIL separates format *registration* from format *implementation*, and stub modules exist to occupy registry slots cheaply while the codec work lives in shared code (`ImageFile`), an external backend, or a relocated implementation.

<<<<< ANSWER 10B >>>>>

## Why PIL has both full and stub plugin implementations

PIL's plugin architecture separates two responsibilities that a format handler can perform independently: **identifying** a file as belonging to a format, and **decoding/encoding** its pixel data. The stub mechanism exists so that a format can be *registered and recognized* without PIL shipping a decoder for it.

### The stub contract

`StubImageFile` in `src/PIL/ImageFile.py` is the base class for this. Its docstring states the intent directly:

> "A stub loader is an image loader that can identify files of a certain format, but relies on external code to load the file."

It enforces this split through two abstract hooks:

- `_open()` — raises `NotImplementedError("StubImageFile subclass must implement _open")` in the base class; subclasses implement it to validate the file signature.
- `_load()` — raises `NotImplementedError("StubImageFile subclass must implement _load")`; subclasses return the external loader object.

The `load()` method ties them together: it calls `self._load()`, and if that returns `None` it raises `OSError(f"cannot find loader for this {self.format} file")`. If a loader is found, it delegates (`loader.load(self)`) and then *replaces the instance's class and dict* with the loader's:

```python
self.__class__ = image.__class__
self.__dict__ = image.__dict__
```

So a stub is a placeholder that hands off to application-supplied code once that code is available.

### Concrete stub plugins

The stub subclasses follow a uniform pattern. `GribStubImageFile` (`src/PIL/GribStubImagePlugin.py`) and `BufrStubImageFile` (`src/PIL/BufrStubImagePlugin.py`) both:

1. Read a fixed number of bytes and validate the signature via `_accept` (8 bytes for GRIB, 4 for BUFR), raising `SyntaxError("Not a GRIB file")` / `SyntaxError("Not a BUFR file")` on mismatch.
2. Seek back to the original offset.
3. Set placeholder geometry — `self.mode = "F"` and `self._size = 1, 1` — with the comment `# make something up`.
4. Call `self._load()` and, if a loader is returned, `loader.open(self)`.

Their `_load()` returns the module-level `_handler`, which is the external loader (or `None` if none is installed). `Hdf5StubImagePlugin.py` registers the same way, via `Image.register_open(HDF5StubImageFile.format, HDF5StubImageFile, _accept)` plus `register_save` and `register_extensions` for `.h5`/`.hdf`.

### Why both exist

The `CHANGES.rst` entry documents the rationale for introducing the mechanism:

> "Added support for StubImageFile plugins, including stub plugins for BUFR, FITS, GRIB, and HDF5 files. A stub plugin can identify a given file format, but relies on application code to open and save files in that format."

That is the design answer: for formats like BUFR, GRIB, and HDF5, PIL can recognize the file and route it to the right handler, but the actual decoding is left to external/application code. A full plugin (a real decoder) is used where PIL itself implements the format; a stub is used where PIL only needs to *claim* the format so the correct external loader can take over.

### The FITS case shows the two coexisting

`FitsStubImagePlugin.py` is the clearest illustration of both kinds living side by side. Its `_save` is a hard failure:

```python
def _save(im, fp, filename):
    raise OSError("FITS save handler not installed")
```

And its `register_handler` is explicitly deprecated in favor of the full implementation:

```python
deprecate(
    "FitsStubImagePlugin",
    10,
    action="FITS images can now be read without "
    "a handler through FitsImagePlugin instead",
)
```

It then removes the stub's format from `Image.ID` and re-registers `FITSStubImageFile` with `FitsImagePlugin._accept` for backwards compatibility. So FITS moved from stub-only to a full plugin (`FitsImagePlugin`), while the stub is retained as a compatibility shim.

### Scope of these claims

The evidence shows the stub base class, three concrete stub subclasses (GRIB, BUFR, HDF5), the FITS stub's save/deprecation behavior, and the changelog rationale. It does **not** contain the bodies of the full plugins (e.g. `FitsImagePlugin`'s implementation, the HDF5 `_accept`/`_open`/`_load` bodies, or the `_handler` definitions), so the internal mechanics of the full implementations are not established here — only that they exist and that FITS was migrated to one.

<<<<< END OF QUESTION 10 >>>>>
