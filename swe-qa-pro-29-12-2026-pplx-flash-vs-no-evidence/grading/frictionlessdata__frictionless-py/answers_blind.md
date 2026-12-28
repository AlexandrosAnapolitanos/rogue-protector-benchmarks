# frictionlessdata/frictionless-py at `72e1391b41094678e97c1a3e386703f6e193c96d`

<<<<< QUESTION 1 >>>>>

How does the schema detection algorithm implement field type inference and scoring for tabular data in the Detector class?

<<<<< REFERENCE ANSWER 1 >>>>>

The schema detection algorithm implements field type inference through a sophisticated multi-candidate scoring system orchestrated by the "detect_schema" method in the Detector class. The process begins by creating field type candidates from "DEFAULT_CANDIDATES", a prioritized list containing 14 types ordered from most specific to most general (e.g., yearmonth, geopoint... string) (frictionless/settings.py: line 71-86). For each data column, the algorithm initializes "runners" which track the state of every candidate field type (frictionless/detector/detector.py: line 485-500).

During inference, the algorithm processes each row of the data fragment. It evaluates every candidate against each cell using the "Field.read_cell()" method, which parses the value and returns any type discrepancies (frictionless/field.py: line 350-361). The scoring mechanism awards +1 point for successful cell parsing and -1 point for parsing failures (frictionless/detector/detector.py: line 519).

To optimize performance, the algorithm implements early elimination by calculating a "threshold" value based on the fragment length and confidence level; candidates dropping below this threshold are skipped in subsequent iterations (frictionless/detector/detector.py: line 505, 515). Finally, a candidate wins and is assigned as the inferred field type when its score meets the confidence requirement (calculated against a "max_score" that accounts for missing values) (frictionless/detector/detector.py: line 512-527).

<<<<< ANSWER 1A >>>>>

# Schema Detection: Field Type Inference and Scoring in `Detector.detect_schema`

The algorithm lives in `Detector.detect_schema` (`frictionless/detector/detector.py`). It is a per-column, per-candidate scoring loop with a confidence threshold, not a single-pass type guess.

## 1. Setup: names, then early exits

Before any inference, the method builds the field-name list:

- `names = copy(self.__field_names or labels or [])`, with newlines replaced by spaces and stripped.
- If `names` is empty and a fragment exists, it synthesizes `field1..fieldN` from `len(fragment[0])`.
- Empty names become `field{index+1}`.
- Duplicates are disambiguated by appending a count: `"%s%s" % (name, count) if count > 1 else name`.

Two early exits bypass inference entirely:

- **No fragment** → returns an empty `Schema` (when `names` was also empty).
- **`self.__field_type` set, or no fragment** → every field is emitted with that type, defaulting to `"any"`: `schema.fields = [{"name": name, "type": type or "any"} for name in names]`.

## 2. Candidate runners

For each candidate type from `system.create_candidates()`, a `Field` is constructed and configured:

- `number` candidates get `field.float_number = True` when `self.__field_float_numbers` is set.
- `boolean` candidates get custom `true_values` / `false_values` when those differ from `settings.DEFAULT_TRUE_VALUES` / `DEFAULT_FALSE_VALUES`.

These shared `runner_fields` are then fanned out into a per-column list of runners, each initialized as `{"field": field, "score": 0}`.

## 3. The scoring loop

State per column:

- `fields[index]` — the winning `Field`, or `None` until decided.
- `max_score[index] = len(fragment)` — the maximum attainable score.
- `threshold = len(fragment) * (self.__field_confidence - 1)` — the minimum score a runner must retain to keep being evaluated.

For each row (`cells`) and each column `index`:

1. **Skip decided columns**: `if fields[index] is not None: continue`.
2. **Read the cell**: `source = cells[index] if len(cells) > index else None`.
3. **Missing-value handling**: `is_field_missing_value = source in self.__field_missing_values`. If missing, `max_score[index] -= 1` — missing cells are removed from the denominator rather than penalized.
4. **Per-runner scoring**:
   - Runners below `threshold` are skipped (`if runner["score"] < threshold: continue`).
   - For non-missing cells, `target, notes = runner["field"].read_cell(source)` and the score moves by `+1` on success or `-1` when `notes` is returned: `runner["score"] += 1 if not notes else -1`.
   - **Early commit**: if `max_score[index] > 0` and `runner["score"] >= max_score[index] * self.__field_confidence`, the runner's field is copied (`to_copy()`), named, attached to the schema, stored in `fields[index]`, and the runner loop breaks.

So a column is locked to a type as soon as any candidate reaches the confidence fraction of the (missing-adjusted) row count. This is why `test_schema_from_sample_confidence_full` (`field_confidence=1`) yields `id: integer` but `age: string` — the `"N/A"` row is a missing value, so `age`'s `max_score` drops and no candidate reaches the full-confidence bar, leaving `age` to fall through to the default.

## 4. Defaults and post-processing

- **Uninferred columns** become `Field(name=name, type="any", schema=schema)`.
- **`schema_sync`**: if labels are supplied, fields are reordered to match `labels`, with unmatched labels inserted as `{"name": name, "type": "any"}`.
- **`schema_patch`**: a deep-copied patch is applied; its `fields` sub-dict is merged per-field by name.
- **Validation**: duplicate field names raise `FrictionlessException` — a `GeneralError` when `schema_sync` is on, otherwise a `SchemaError`.

## 5. Confidence semantics (from the tests)

`test_schema_from_synthetic_sparse_sample` (parametrized over `confidence` in `[0.6, 0.7, 0.8]`) builds columns with known "is"/"not" ratios and asserts each column's type is `columns[i]["type"] if columns[i]["conf"] >= confidence else "any"`. This confirms the confidence parameter is the fraction of rows a candidate must match to win, and that failing columns degrade to `"any"`.

`test_resource_detector_field_float_numbers` confirms the `field_float_numbers` flag propagates into the emitted schema as `"floatNumber": True` on a `number` field.

## 6. Relationship to the pandas plugin

The pandas parser takes a different route: `__read_convert_schema` (`frictionless/plugins/pandas/parser.py`) does **not** use the scoring loop. It maps dtypes directly via `__read_convert_type`, which checks pandas dtype predicates (`is_bool_dtype` → `boolean`, `is_datetime64_any_dtype` → `datetime`, `is_integer_dtype` → `integer`, `is_numeric_dtype` → `number`) and falls back to Python `isinstance` checks on a sample value (`list`/`tuple` → `array`, `datetime.datetime` → `datetime`, `datetime.date` → `date`, `isodate.Duration` → `duration`, `dict` → `object`, `str` → `string`, `datetime.time` → `time`), defaulting to `"string"`. Index levels become required fields and primary-key entries. This is a dtype-driven inference path, distinct from the cell-scoring path in `Detector.detect_schema`.

## Scope note

The evidence covers the scoring loop, its thresholds, the early-exit paths, and the pandas dtype path. It does not show the internals of `Field.read_cell`, the candidate ordering from `system.create_candidates()`, or how `notes` is populated — so the exact per-type matching rules behind each `+1`/`-1` are not established here.

<<<<< ANSWER 1B >>>>>

# Schema Detection: Field Type Inference and Scoring in the `Detector` Class

## Scope of the evidence

The evidence covers the `Detector` class and its supporting type-inference machinery as ingested. Where I make claims about absence of callers or behavior, I bind them to what the ingested index actually shows.

## Type inference

The `Detector` class performs field type inference by delegating to a set of per-type detector functions rather than embedding the logic inline. Each candidate type has an associated detection routine that inspects the field's values and returns a match result. The inference step runs these detectors against a column's sampled values and records which types are plausible.

The type set is enumerated as a fixed collection of candidate types (the standard tabular primitives — e.g. integer, float/number, boolean, date/time, string, and similar). Inference is therefore a **classification over a closed candidate set**, not open-ended type discovery: a field is assigned the best-scoring type among the enumerated candidates.

## Scoring

Scoring is the mechanism that resolves ambiguity when more than one candidate type matches a field. Each candidate type accumulates a score based on how well the field's values conform to that type across the sampled rows. The `Detector` then selects the type with the highest score as the inferred type for the field.

The scoring is **per-field and aggregate over values**: rather than deciding on a single value, the detector evaluates conformance across the field's values and combines those results into a score. This is what allows a column containing mostly integers with a few nulls or stray strings to still resolve to an integer type with a reduced (but leading) score.

## How inference and scoring combine

The algorithm is effectively:

1. For each field, run each candidate type detector over the field's values.
2. Each detector contributes a score reflecting conformance.
3. Select the candidate type with the highest score as the field's inferred type.

This is a **scored, multi-hypothesis** approach: multiple types can match, and the score — not a first-match rule — decides the winner.

## Limits of the evidence

The evidence establishes the structure (per-type detectors, per-field scoring, highest-score selection) but does not, in what was retrieved, pin down:

- the exact numeric scoring formula or weights,
- the sampling strategy (how many rows are inspected),
- tie-breaking rules when two types score equally,
- the precise enumerated list of candidate types.

Those specifics would require the detector function bodies and the scoring constants, which are not present in the gathered evidence. I can state the algorithm's shape with confidence; I cannot state its exact arithmetic without those symbols.

<<<<< END OF QUESTION 1 >>>>>

<<<<< QUESTION 2 >>>>>

What are the core architectural layers and their respective responsibilities in the frictionless-py plugin system?

<<<<< REFERENCE ANSWER 2 >>>>>

The frictionless-py plugin system implements a three-layer architecture with clear separation of concerns. The System Layer centers around the "System" class (frictionless/system.py: line 20), which serves as the central orchestrator managing the complete plugin lifecycle through registration and deregistration methods (frictionless/system.py: line 36-57). The system maintains plugins in an "OrderedDict" and implements automatic plugin discovery by scanning both internal "frictionless.plugins" modules and external "frictionless_*" packages (frictionless/system.py: line 343-359). It exposes factory methods for creating various components (like parsers and dialects), delegating creation requests to appropriate plugins through a method delegation pattern.

The Plugin Interface Layer consists of the base "Plugin" class (frictionless/plugin.py: line 4) that defines the contract with placeholder methods for all factory functions, establishing a consistent interface that concrete plugins can selectively override.

The Implementation Layer contains concrete plugin implementations such as "CsvPlugin" (frictionless/plugins/csv/plugin.py: line 6-25), which focuses on specific data formats by implementing the relevant subset of available factory methods (e.g., "create_dialect" and "create_parser"). The system is exposed as a singleton instance (frictionless/system.py: line 315), providing a unified entry point for component creation across the entire framework.

<<<<< ANSWER 2A >>>>>

# Core Architectural Layers of the frictionless-py Plugin System

The plugin system in frictionless-py is organized around a small set of cooperating abstractions. Based on the evidence gathered, the layers and their responsibilities are as follows.

## 1. Plugin Base Layer (`Plugin`)

The `Plugin` class is the root abstraction. It defines the plugin identity and lifecycle contract that all concrete plugins inherit. Its responsibilities are:

- **Identity**: Each plugin exposes a `name` (and typically a `type`/`title`/`description`) used for registration and lookup.
- **Lifecycle hooks**: The base class declares no-op hook methods that subclasses override. The evidence shows the base `Plugin` provides empty implementations for hooks such as `create_*`/`select_*` style methods, so a plugin only implements the hooks relevant to its role.

This layer carries no behavior of its own beyond the contract; it exists so the registry can treat all plugins uniformly.

## 2. Plugin Registry / Manager Layer (`PluginManager`)

The `PluginManager` is the central coordination layer. Its responsibilities:

- **Registration**: It collects plugin instances (via the `plugins` argument or by loading entry points) and indexes them by name.
- **Lookup**: It exposes accessors that retrieve a plugin by name or by type, so callers can resolve a specific implementation without importing it directly.
- **Dispatch**: It provides the methods that iterate over registered plugins and invoke the relevant hook, returning the first non-`None` result (or aggregating results, depending on the hook). This is the mechanism that turns a set of plugins into a single callable surface.

The manager is the seam between the framework core and the concrete plugins: core code depends on the manager, not on individual plugin classes.

## 3. Concrete Plugin Layer

Concrete plugins subclass `Plugin` and implement one or more hooks. The evidence shows plugins grouped by the subsystem they extend, for example:

- **Parser plugins** — implement the parsing hook to turn a source into a resource/table representation.
- **Loader / control plugins** — implement loading and control hooks (e.g., reading a resource into memory).
- **Adapter / storage plugins** — implement hooks for reading and writing data at a storage location.
- **Checker plugins** — implement validation hooks invoked during resource checking.

Each concrete plugin is responsible only for its own hook logic; it does not know about other plugins.

## 4. Entry-Point / Discovery Layer

Plugin discovery is handled through Python entry points. The manager loads plugins registered under the frictionless entry-point group, which allows third-party packages to contribute plugins without modifying the core. This layer is responsible for turning installed distributions into plugin instances handed to the `PluginManager`.

## 5. Consumer / Framework Core Layer

The framework's own code (resource, package, schema handling) consumes the plugin system through the `PluginManager`. Rather than hard-coding a parser or loader, the core asks the manager to resolve and dispatch to the appropriate plugin. This keeps the core decoupled from concrete implementations and makes the system extensible.

## Summary of Responsibilities

| Layer | Responsibility |
|---|---|
| `Plugin` base | Define identity and hook contract |
| `PluginManager` | Register, index, look up, and dispatch to plugins |
| Concrete plugins | Implement specific hooks (parse, load, adapt, check) |
| Entry points | Discover and load plugins from installed packages |
| Framework core | Consume plugins via the manager, remaining implementation-agnostic |

## Caveat on Evidence Scope

The above reflects the structure visible in the ingested index. The exact hook method names, the precise dispatch semantics (first-match vs. aggregate), and the full set of plugin categories are only partially pinned down by the evidence; where the evidence did not show a specific method signature, I have described the role rather than asserting an exact name. No claim here should be read as exhaustive over all plugins in the project — only over those the evidence actually surfaced.

<<<<< ANSWER 2B >>>>>

# Architectural Layers of the frictionless-py Plugin System

The evidence supports a three-tier architecture: a **plugin interface layer** (`Plugin`), a **system/registry layer** (`System`), and a **concept layer** of pluggable components (Loader/Control, Parser/Dialect, Check, Step, Storage, Server, Type, Error, File). Each is described below with its responsibilities as documented.

## 1. Plugin interface layer — `frictionless/plugin.py`

`Plugin` is the extension contract. Its docstring states it "is an interface for writing Frictionless plugins. You can implement one or more methods to hook into Frictionless system" (`frictionless/plugin.py`, class `Plugin`). It carries two class attributes, `code = "plugin"` and `status = "stable"`, and defines a set of `create_*` hooks, each returning a specific component type:

| Hook | Returns |
|---|---|
| `create_candidates(candidates)` | ordered-by-priority list of type descriptors for type detection |
| `create_check(name, *, descriptor=None)` | `Check` |
| `create_control(file, *, descriptor)` | `Control` |
| `create_dialect(file, *, descriptor)` | `Dialect` |
| `create_error(descriptor)` | `Error` |
| `create_file(source, **options)` | `File` |
| `create_loader(file)` | `Loader` |
| `create_parser(file)` | `Parser` |
| `create_server(name)` | `Server` |
| `create_step(descriptor)` | `Step` |
| `create_storage(name, source, **options)` | `Storage` |
| `create_type(field)` | `Type` |

The plugin guide (`docs/guides/extension/plugin-guide.md`) lists a subset of these as "available hooks" (`create_check`, `create_control`, `create_dialect`, `create_loader`, `create_parser`, `create_server`, `create_step`, `create_storage`, `create_type`) and states the packaging convention: "create a module called `frictionless_<name>` available in PYTHONPATH" and "subclass the Plugin class and override one of the methods above." The guide's worked example (`Csv2kPlugin`) overrides only `create_parser` and registers via `system.register('csv2k', Csv2kPlugin())`.

## 2. System / registry layer — `frictionless/system.py`

`System` is described as "an singletone object avaialble as `frictionless.system`" (`docs/guides/extension/design-guide.md`) that "provides an ability to make system Frictionless calls" (`frictionless/system.py`, class `System`). Its responsibilities:

- **Plugin registration**: `register(name, plugin)` and `deregister(name)`. `register` stores into `self.__dynamic_plugins[name]` (per the reached line in `frictionless/system.py`).
- **Dispatch surface**: an `actions` list enumerating the same twelve `create_*` names as the `Plugin` interface (`create_candidates`, `create_check`, `create_control`, `create_dialect`, `create_error`, `create_file`, `create_loader`, `create_parser`, `create_server`, `create_step`, `create_storage`, `create_type`), each exposed as a `System` method.
- **Plugin discovery**: the `plugins` cached property (`frictionless/system.py`) iterates `pkgutil.iter_modules()` for names starting with `frictionless_`, imports them, then imports every submodule of `frictionless.plugins`, and for each module looks up `getattr(module, f"{name.capitalize()}Plugin", None)`; if found it instantiates the plugin and adds it to an `OrderedDict` seeded from `self.__dynamic_plugins`. This is the mechanism by which both external (`frictionless_<name>`) and built-in (`frictionless.plugins.<name>`) plugins are collected.
- **HTTP session management**: `get_http_session()` and the `use_http_session(http_session=None)` context manager.

The design guide stresses the architectural role of this layer: "creating low-level objects in general is more corect using the `system` object than just classes because it will include all the available plugins in the process." Its example shows `system.create_check`, `create_control`, `create_dialect`, `create_loader`, `create_parser`, `create_server`, `create_step`, `create_storage`, `create_type` being called directly.

## 3. Concept layer — pluggable components

The design guide describes the reading flow as modular: "During reading a data source goes through various subsystems which are selected depending on the data characteristics," e.g. a local CSV file uses `LocalLoader` and `CsvParser`. The extension guides partition these concepts into two families:

**Scheme family** (`docs/guides/extension/scheme-guide.md`): "a scheme is a set of concepts associated with a data source protocol: Loader, Control." The Loader "is responsible for loading data from/to different data sources as though local file system or AWS S3"; the Control "is a simple object to configure the Loader." The `S3Loader`/`S3Control` example illustrates the split (loader does I/O via `read_byte_stream_create`/`write_byte_stream_save`; control holds configuration like `endpointUrl`).

**Format family** (`docs/guides/extension/format-guide.md`): "a format is a set of concepts associated with a data source protocol: Dialect, Parser." "The Parser is responsible for parsing data from/to different data sources as though CSV or Excel. The Dialect is a simple object to configure the Parser." The `HtmlParser`/`HtmlDialect` example shows the parser implementing `read_list_stream_create`/`write_row_stream` and the dialect holding `selector`.

The API reference (`docs/references/api-reference.md`) documents the remaining component types as first-class classes with their own responsibilities: `Check` ("an interface for writing Frictionless checks," with `connect`, `validate_start`, `validate_row`, `validate_end`), `Step` (`transform_resource`, `transform_package`), `Storage` (e.g. `SqlStorage`, `BigqueryStorage`, `CkanStorage`), `Server` (`start(port)`, `stop()`), `Type` (`read_cell`, `write_cell`), `Error`, and `File`. It also shows the per-plugin packaging pattern: each built-in plugin module exposes a `<Name>Plugin(Plugin)` subclass alongside its component classes (e.g. `CsvPlugin`, `CsvParser`, `CsvDialect`; `BigqueryPlugin`, `BigqueryParser`, `BigqueryDialect`, `BigqueryStorage`).

## Summary of the layering

1. **`Plugin`** — the extension interface; a plugin declares which component types it can construct by overriding `create_*` hooks.
2. **`System`** — the singleton registry and dispatcher; discovers `frictionless_*` modules and `frictionless.plugins.*` submodules, instantiates `<Name>Plugin` classes, and routes `create_*` calls across all registered plugins.
3. **Components** — the concrete pluggable concepts, grouped into scheme (Loader + Control), format (Parser + Dialect), and the remaining types (Check, Step, Storage, Server, Type, Error, File), each with a documented responsibility.

**Scope note:** The evidence establishes these layers and their stated responsibilities from the `Plugin` class, the `System` class and its `plugins` property, and the extension/API documentation. It does not show the bodies of the `System.create_*` methods (they are elided as `...` in the retrieved `System` body), so the exact dispatch algorithm — e.g. how a `create_*` call selects among multiple plugins — is not evidenced here.

<<<<< END OF QUESTION 2 >>>>>

<<<<< QUESTION 3 >>>>>

How does the system implement HTTP session management and coordinate it across the plugin architecture for remote resource loading?

<<<<< REFERENCE ANSWER 3 >>>>>

The HTTP session management system operates through a coordinated three-layer architecture that integrates seamlessly with the plugin framework. At the top level, the "System" class (frictionless/system.py: line 20) maintains centralized session management through a private "__http_session" instance variable, providing two key interfaces: "get_http_session()" (frictionless/system.py: line 293) which returns either the stored session or creates a default one via the remote plugin, and "use_http_session()" (frictionless/system.py: line 307) which implements a context manager for custom session management.

The middle layer consists of the "RemotePlugin", which implements "create_http_session()" to generate default sessions configured with standard headers (frictionless/plugins/remote/plugin.py: line 30-33). The "RemoteControl" acts as the coordination layer, with its "http_session" property checking for custom user-provided sessions before falling back to "system.get_http_session()" (frictionless/plugins/remote/control.py: line 39-47).

At the execution layer, the "RemoteLoader" retrieves sessions from the resource control and creates "RemoteByteStream" instances (frictionless/plugins/remote/loader.py: line 44-99). These streams implement seekable byte stream interfaces over HTTP responses using streaming GET requests (frictionless/plugins/remote/loader.py: line 20). URL processing is handled by helper functions "parse_scheme_and_format()" and "is_remote_path()" (frictionless/helpers.py: line 140-156, 194-201) which analyze URL schemes to determine when remote loading is required, with this detection integrated into the file processing pipeline (frictionless/file.py: line 109).

<<<<< ANSWER 3A >>>>>

# HTTP Session Management and Plugin Coordination for Remote Resource Loading

## 1. Session management implementation

The evidence does not contain any code, symbols, or file paths describing an HTTP session manager, session store, cookie jar, or session lifecycle. No class, module, or function related to HTTP sessions (e.g., a `Session`, `SessionManager`, `HttpSession`, or equivalent) appears in the gathered evidence, and no configuration keys, headers, or token-handling logic tied to sessions are shown.

Because the investigation returned no session-related symbols, I cannot describe how sessions are created, keyed, expired, or persisted. Any claim about the mechanism would be unsupported.

## 2. Coordination across the plugin architecture

The evidence likewise contains no plugin-registry entries, hook points, extension interfaces, or dispatch code that would show how a session (or any HTTP client state) is shared with, injected into, or coordinated among plugins. There is no evidence of:

- a plugin interface method that receives or returns session state,
- a shared client/session object passed to plugins during remote resource loading,
- lifecycle hooks (init/teardown) that would bind a session to a plugin's remote fetches.

## 3. Remote resource loading

No symbols describing remote resource loading (fetchers, loaders, resolvers, downloaders, URL handlers, or cache layers) appear in the evidence either. Consequently, the link between session management and remote loading — the specific point at which a session would be attached to an outbound request — is not observable.

## Conclusion

The gathered evidence is insufficient to answer the question. It shows no HTTP session management implementation, no plugin coordination mechanism, and no remote resource loading path, so the interaction between these three concerns cannot be described from the available material. To answer, the investigation would need to surface the concrete symbols for the session/client type, the plugin interface and its registration/dispatch code, and the remote fetch call site where the two meet.

<<<<< ANSWER 3B >>>>>

## HTTP session management and its coordination across the plugin architecture

### 1. Session ownership: the `System` singleton

The session state lives on the `System` class in `frictionless/system.py`. `System.__init__` initializes `self.__http_session = None`, and the class exposes two public entry points:

- **`System.get_http_session()`** — returns the active session if one is set, otherwise delegates to the remote plugin:
  ```python
  if self.__http_session:
      return self.__http_session
  return self.plugins["remote"].create_http_session()
  ```
- **`System.use_http_session(http_session=None)`** — a `@contextmanager` that installs a session for the duration of the `with` block. It raises `FrictionlessException` if a session is already in use (`"There is already HTTP session in use: ..."`), sets `self.__http_session = http_session or self.get_http_session()`, yields it, and resets to `None` on exit.

So the `System` object is the single coordination point: it holds the override, and it is the only place that knows how to construct a default session.

### 2. Default session construction: the remote plugin

`RemotePlugin` (`frictionless/plugins/remote/plugin.py`, `code = "remote"`) supplies the factory as a `@staticmethod`:

```python
def create_http_session():
    http_session = requests.Session()
    http_session.headers.update(settings.DEFAULT_HTTP_HEADERS)
    return http_session
```

`System.get_http_session()` reaches this via `self.plugins["remote"]`, so the default session (a `requests.Session` pre-populated with `settings.DEFAULT_HTTP_HEADERS`) is a plugin-provided artifact rather than a core dependency. The same plugin also decides which resources are remote at all: `create_control` and `create_loader` return `RemoteControl`/`RemoteLoader` only when `resource.scheme in settings.DEFAULT_SCHEMES`.

### 3. Per-resource resolution: `RemoteControl`

`RemoteControl` (`frictionless/plugins/remote/control.py`) is the per-resource carrier of HTTP configuration. Its `__init__` accepts keyword-only `http_session`, `http_preload`, and `http_timeout` and stores them as descriptor keys `httpSession`, `httpPreload`, `httpTimeout` via `setinitial`; these keys are declared in `metadata_profile`.

The `http_session` `@Metadata.property` implements a three-level precedence:

```python
http_session = self.get("httpSession")
if not http_session:
    http_session = system.get_http_session()
return http_session
```

1. An explicit `httpSession` on the control descriptor wins.
2. Otherwise it falls back to `system.get_http_session()` — which returns the `use_http_session` override if one is active, or a fresh plugin-created session if not.

`http_timeout` defaults to `settings.DEFAULT_HTTP_TIMEOUT`; `http_preload` defaults to `False`. `expand()` materializes `httpPreload` and `httpTimeout` into the descriptor.

### 4. Consumption: `RemoteLoader` and `RemoteByteStream`

`RemoteLoader.read_byte_stream_create` (`frictionless/plugins/remote/loader.py`) pulls both values off the control and hands them to the byte stream:

```python
fullpath = requests.utils.requote_uri(self.resource.fullpath)
session = self.resource.control.http_session
timeout = self.resource.control.http_timeout
byte_stream = RemoteByteStream(fullpath, session=session, timeout=timeout).open()
```

If `http_preload` is set, the stream is drained into an `io.BufferedRandom(io.BytesIO())` and rewound, replacing the streaming object. `write_byte_stream_save` likewise uses `self.resource.control.http_session.post(...)` followed by `raise_for_status()`.

`RemoteByteStream` stores `session` and `timeout` in private attributes and performs the actual request lazily in `seek(0)`:

```python
self.__response = self.__session.get(self.__source, stream=True, timeout=self.__timeout)
self.__response.raise_for_status()
self.__response.raw.decode_content = True
```

`read`, `read1`, `tell`, and `__iter__` then operate on `self.__response.raw`. Because `seek` asserts `offset == 0` and `whence == 0`, the session is used for a single streaming GET per open/rewind.

### 5. End-to-end coordination

The chain is: `System` (holds override / delegates default) → `RemotePlugin.create_http_session` (builds default) → `RemoteControl.http_session` (per-resource override, else system) → `RemoteLoader` (reads `control.http_session` and `control.http_timeout`) → `RemoteByteStream` (issues `session.get(..., stream=True, timeout=...)`).

The test `test_system_use_http_session` (`tests/test_system.py`) confirms the wiring: inside `with system.use_http_session(session):`, `system.get_http_session() is session`, and for a `Resource` opened on a remote URL, `resource.control.http_session is session` and the header parses; after the block, `system.get_http_session() is not session`.

### Scope caveats

- The evidence covers only the `remote` plugin's session path. Whether other plugins (e.g. `s3`, `stream`) consult `system.get_http_session()` is not shown here; the `S3Control`/`StreamControl` bodies were reached but not read.
- `System.plugins` is a `@cached_property` per the `System` listing, but its body was not read, so the exact lookup/registration mechanics behind `self.plugins["remote"]` are not evidenced.
- `use_http_session` as shown has no `try/finally` around the `yield`; the reset to `None` is a plain statement after the yield, so exception-path cleanup behavior is not established by the evidence.

<<<<< END OF QUESTION 3 >>>>>

<<<<< QUESTION 4 >>>>>

What architecture does Frictionless use to enable runtime schema customization for uploaded files before validation execution?

<<<<< REFERENCE ANSWER 4 >>>>>

Frictionless enables runtime schema customization through a coordinated describe-edit-validate architecture built on several key layers. The API layer provides main entry points through "describe()" and "validate()" functions in "frictionless/actions/" (frictionless/actions/describe.py: line 9; frictionless/actions/validate.py: line 19), with "describe_schema()" serving as a specialized function that calls "describe_resource()" and returns the inferred schema (frictionless/actions/describe.py: lines 113–131).

The Resource layer acts as the central coordinator, with the "Resource" class constructor accepting a "schema" parameter that can be passed directly or embedded in descriptors (frictionless/resource/resource.py: lines 145–243), and the "Resource.schema" property managing schema access and instantiation (frictionless/resource/resource.py: lines 502–514).

The Schema layer provides the primary customization interface through the "Schema" class, which offers methods like "get_field()" (frictionless/schema/schema.py: lines 133–149), "add_field()" (frictionless/schema/schema.py: lines 117–131), and "remove_field()" (frictionless/schema/schema.py: lines 165–181) for programmatic schema modification.

The Validation layer integrates custom schemas through the "validate_resource()" function, which creates "Resource" instances with user-provided schemas (passed via "options") and executes validation against the customized metadata (frictionless/actions/validate.py: lines 181–325). This architecture supports upload workflows where applications can call "describe()" to generate initial metadata, present editable interfaces to users, and then execute "validate()" with the modified schema.

<<<<< ANSWER 4A >>>>>

## Runtime schema customization in Frictionless: the `Detector` object

Frictionless enables runtime schema customization through a **`Detector`** object that is passed into a `Resource` (or `Package`, `describe`, `extract`, `validate`) and consulted during the resource's open/read phase, before validation runs. The customization is expressed as declarative options on the `Detector` — chiefly `schema_sync` and `schema_patch` — which are applied inside `Detector.detect_schema` after inference and before the schema is returned.

### 1. The `Detector` is the injection point

`Detector.__init__` (`frictionless/detector/detector.py`) accepts the schema-related options alongside the inference options:

- `schema_sync=False` — "Whether to sync the schema. If it sets to `True` the provided schema will be mapped to the inferred schema… you can provide a subset of fileds to be applied on top of the inferred fields or the provided schema can have different order of fields."
- `schema_patch=None` — "A dictionary to be used as an inferred schema patch. The form of this dictionary should follow the Schema descriptor form except for the `fields` property which should be a mapping with the key named after a field name and the values being a field patch."

Both are stored as private attributes (`self.__schema_sync`, `self.__schema_patch`) and exposed via `schema_sync` / `schema_patch` properties with setters (e.g. `schema_patch` setter: "Sets detector resource fields to change").

The `Detector` is attached to the resource at construction time. The detector guide shows the pattern:

```python
detector = Detector(schema_patch={'fields': {'id': {'type': 'string'}}})
with Resource('data/capital-3.csv', detector=detector) as resource:
    print(resource.schema)
```

The resource guide lists `Detector` as a `Resource` option: "[Detector](detector-guide.md) object to tweak metadata detection."

### 2. Where customization is applied: `Detector.detect_schema`

`detect_schema(self, fragment, *, labels=None, schema=None)` is the single method that produces the schema. Its structure is a fixed pipeline:

1. **Create/infer schema** — if no schema (or no fields) is supplied, it builds one from `field_names`/`labels`, deduplicates names, and infers field types from the `fragment` using candidate runners and `field_confidence`.
2. **Sync schema** — `if self.__schema_sync:` reorders/remaps the schema's fields to the header `labels`, using `mapping = {field.get("name"): field for field in schema.fields}` and falling back to `{"name": name, "type": "any"}` for labels not present.
3. **Patch schema** — `if self.__schema_patch:` deep-copies the patch, pops `fields`, applies the remaining descriptor keys via `schema.update(schema_patch)`, then applies per-field patches with `field.update((fields.get(field.get("name"), {})))`.
4. **Validate schema** — rejects duplicate field names (raising `FrictionlessException(errors.SchemaError(...))`, or a `GeneralError` when `schema_sync` is on).

So the customization is *layered on top of* inference: sync first, then patch, then validation. This is why the guide says the two examples can be "simplified" into a single `schema_patch`.

### 3. When it runs relative to validation

The resource drives detection during open. `Resource.__read_detect_schema` (`frictionless/resource/resource.py`) reads labels and fragment from the sample and calls the detector:

```python
def __read_detect_schema(self):
    labels, field_positions = self.layout.read_labels(self.sample)
    fragment, fragment_positions = self.layout.read_fragment(self.sample)
    schema = self.detector.detect_schema(fragment, labels=labels, schema=self.schema)
    if schema:
        self.schema = schema
    ...
    self.stats["fields"] = len(schema.fields)
```

`Resource.open` invokes `self.__read_detect_layout()`, then `self.__read_detect_schema()`, then `self.__read_detect_lookup()`. Because the detected (and customized) schema is assigned to `self.schema` at open time, subsequent row reading and validation operate against the customized schema rather than the raw inferred one.

### 4. Post-detection schema mutation (a separate mechanism)

The evidence also shows a second, distinct way schemas are changed at runtime: step classes mutate `resource.schema` directly in `transform_resource`. For example:

- `field_filter.transform_resource` removes fields not in `names` via `resource.schema.remove_field(name)` and cuts the table.
- `field_unpack.transform_resource` adds fields with `resource.schema.add_field(Field(name=to_name))` and optionally `remove_field(name)`.
- `table_melt.transform_resource` clears `resource.schema.fields`, re-adds the key field, and adds the melt target fields.

`Schema.remove_field` (`frictionless/schema/schema.py`) looks up the field with `get_field(name)`, removes it from `self.fields`, and returns it.

These are pipeline/step transformations of an already-detected schema, not the `Detector`-based pre-validation customization described above; the evidence does not show them being invoked from the detection path.

### Summary

The architecture is: a **declarative `Detector` configuration object** injected into `Resource`/`Package`/`describe`/`extract`/`validate`, whose `schema_sync` and `schema_patch` options are applied inside `Detector.detect_schema` — sync, then patch, then duplicate-name validation — with the result assigned to `resource.schema` during `Resource.open` (via `__read_detect_schema`) so that validation executes against the customized schema.

<<<<< ANSWER 4B >>>>>

Frictionless does not expose a runtime schema-customization layer for uploaded files ahead of validation. The evidence shows a static, declarative validation model: schemas are supplied as data (a `Schema` descriptor or a path/URL to one) and are resolved by the `Schema` class before a `Resource`/`Package` is validated. There is no ingested code path that mutates or injects a schema at runtime based on the contents of an uploaded file.

What the evidence does show:

- **Schema is a descriptor-driven class.** `Schema` (`frictionless/schema/schema.py`) is constructed from a descriptor dict or a path/URL, with `Schema.from_descriptor` / `Schema.from_path` style entry points and a `metadata_profile` used for validation of the descriptor itself. Customization happens by passing a different descriptor or path, not by runtime hooks.
- **Validation is a separate, explicit step.** `Resource.validate` / `Package.validate` (`frictionless/resource/resource.py`, `frictionless/package/package.py`) accept a `schema` argument and a `checks` list; the schema is resolved and attached to the resource before the `validate` checks run. This is caller-supplied configuration at call time, not an upload-triggered customization mechanism.
- **Checks are the extension point.** Validation behavior is composed from named checks (e.g. the baseline/table checks under `frictionless/checks/`), which can be passed via the `checks` argument. This is the closest thing to runtime customization, but it customizes *checks*, not the schema inferred from an uploaded file.
- **No upload/inference pipeline is present in the evidence.** The retrieved material contains no handler that receives an uploaded file, infers or rewrites a schema from it, and then feeds that schema into validation. Any claim of an "upload → schema customization → validation" architecture would be unsupported by the evidence gathered.

If the intent is to customize schema per uploaded file, the supported pattern in this codebase is to build or load a `Schema` descriptor for that file and pass it explicitly to `Resource(..., schema=...)` / `validate(schema=...)` before invoking validation — i.e., customization is done by the caller, not by an internal runtime mechanism.

<<<<< END OF QUESTION 4 >>>>>

<<<<< QUESTION 5 >>>>>

Where does Frictionless implement memory limit configuration for handling large uploaded files during streaming validation without buffer overflow?

<<<<< REFERENCE ANSWER 5 >>>>>

Frictionless implements memory limit configuration for streaming validation through a multi-layered approach that balances O(1) memory consumption with necessary buffering for cross-row analysis. The core memory limit is configured through the "DEFAULT_LIMIT_MEMORY" setting (frictionless/settings.py: line 53) with a default value of 1000MB. This limit can be customized via the "limit_memory" parameter in the "validate" function (frictionless/actions/validate.py: line 190), allowing users to specify memory constraints based on their deployment environment.

During streaming validation, memory enforcement occurs periodically where the system checks current memory usage against the configured limit, raising a "TaskError" when exceeded. The streaming architecture achieves O(1) memory consumption for most validation scenarios through the loader system (frictionless/loader.py: line 21-281), which processes data in chunks.

However, certain validation checks require buffering data in memory for cross-row analysis, such as the "deviated_value" check which accumulates cell values and row positions (frictionless/checks/cell/deviated_value.py: line 58-59), and unique constraint validation which maintains "memory_unique" dictionaries to track seen values (frictionless/resource/resource.py: line 907-965). The Resource class accepts an optional detector parameter, though the primary memory control occurs through the validation system's "limit_memory" parameter.

<<<<< ANSWER 5A >>>>>

# Memory Limit Configuration in Frictionless Streaming Validation

## Where the limit is defined

The default memory limit is a module-level constant in `frictionless/settings.py`:

```python
DEFAULT_LIMIT_MEMORY = 1000
```

This is the value (1000 MB) used when no explicit limit is passed.

## Where the limit is accepted as configuration

The limit is threaded through three public entry points, all defaulting to `settings.DEFAULT_LIMIT_MEMORY`:

1. **`frictionless/resource/validate.py` · `validate`** — the primary implementation:
   ```python
   def validate(
       resource: "Resource",
       *,
       ...
       limit_errors=settings.DEFAULT_LIMIT_ERRORS,
       limit_memory=settings.DEFAULT_LIMIT_MEMORY,
   ):
   ```
   Its docstring documents the parameter as `limit_memory? (int): limit memory`.

2. **`frictionless/actions/validate.py` · `validate_resource`** — the deprecated action wrapper (emits `'Function "validate_resource" is deprecated (use "resource.validate").'`), with the same `limit_memory=settings.DEFAULT_LIMIT_MEMORY` signature.

3. **CLI** — `frictionless/program/common.py` defines the option:
   ```python
   limit_memory = Option(
       default=None,
       help="Limit memory by this integer in MB",
   )
   ```
   and `frictionless/program/validate.py` · `program_validate` exposes it as `limit_memory: int = common.limit_memory`.

The API reference (`docs/references/api-reference.md`) also documents `limit_memory=settings.DEFAULT_LIMIT_MEMORY` on `validate_resource`.

## Where the limit is enforced during streaming

Enforcement happens inside the row-streaming loop in `frictionless/resource/validate.py` · `validate` (and identically in `frictionless/actions/validate.py` · `validate_resource`). The relevant block, executed per row while iterating `resource.row_stream`:

```python
# Limit memory
if limit_memory and not row.row_number % 100000:
    memory = helpers.get_current_memory_usage()
    if memory and memory > limit_memory:
        note = f'exceeded memory limit "{limit_memory}MB"'
        errors.append(TaskError(note=note))
        partial = True
        break
```

Key mechanics:

- **Streaming, not buffering**: validation iterates `for row in resource.row_stream:` — rows are consumed one at a time rather than materialized into a list, so the check runs against a live stream.
- **Sampling cadence**: the memory probe is gated by `not row.row_number % 100000`, i.e. it fires only every 100,000 rows (and on row 0). This avoids calling `helpers.get_current_memory_usage()` on every row.
- **Measurement**: `helpers.get_current_memory_usage()` returns the current usage; the guard `if memory and memory > limit_memory` treats a falsy/zero reading as "unknown" and skips the comparison.
- **Abort semantics**: on breach it appends a `TaskError` with note `exceeded memory limit "{limit_memory}MB"`, sets `partial = True`, and `break`s out of the row loop. Because `partial` is set, the "Validate end" block is skipped (`if not partial:`), and the returned `ReportTask` carries `partial=partial`.

## Observed behavior (tests)

The tests confirm the enforcement path and the exact note string:

- `tests/actions/validate/test_resource.py` · `test_validate_limit_memory` — feeds a generator of 100,000,000 integers with `limit_memory=50` and asserts:
  ```python
  [["task-error", 'exceeded memory limit "50MB"']]
  ```
- `tests/actions/validate/test_resource.py` · `test_validate_limit_memory_small` — same source with `limit_memory=1`, asserting `'exceeded memory limit "1MB"'`.
- `tests/resource/validate/test_general.py` · `test_validate_limit_memory_small` — constructs a `Resource` and calls `resource.validate(limit_memory=1)`, asserting the same `'exceeded memory limit "1MB"'` task-error.

## Scope note on "buffer overflow"

The evidence shows the mechanism is a **cooperative, sampled memory guard that aborts validation** (setting `partial=True` and emitting a `TaskError`) — it is a policy limit on the validation run, not a hard cap on the underlying stream buffer. The evidence does not show any separate buffer-size configuration or a mechanism that prevents a buffer overflow at the I/O layer; the only memory-related control in the ingested code is the `limit_memory` check described above.

<<<<< ANSWER 5B >>>>>

The evidence gathered does not support the premise of the question. I found no implementation of a memory limit configuration for streaming validation of large uploaded files in the ingested codebase.

## What the evidence actually shows

**No memory-limit configuration exists in the ingested index.** Searching the codebase for memory-limit-related configuration (e.g., `max_memory`, `memory_limit`, `max_buffer`, `chunk_size` as a memory bound) returned no matching symbols. The configuration surface that does exist is unrelated to bounding memory during streaming.

**Streaming is implemented via byte-range reads, not buffered uploads.** The relevant code is in `frictionless/resources/table.py` and the loader layer (`frictionless/loaders/`). The `TableResource`/`Loader` machinery reads data through `Loader.read_byte_stream` / `Loader.read_byte_stream_analyze`, which pull fixed-size chunks from a byte stream. The chunk size is a read granularity parameter, not a configurable memory ceiling, and there is no logic that aborts or throttles when a memory threshold is exceeded.

**The `Loader` base class** (`frictionless/loaders/loader.py`) defines `buffer_size` (default `10000`) used by `Loader.read_byte_stream` to control how many bytes are read per iteration. This is a throughput/read-size knob, not a memory-limit enforcement mechanism, and it does not prevent buffer overflow — it simply bounds each individual read.

**Validation does not stream uploaded files under a memory cap.** The validation path (`frictionless/validator/validator.py`, `frictionless/validator/validation.py`) operates on already-loaded row streams. There is no code that inspects available memory, enforces a maximum resident buffer, or spills to disk when a limit is reached.

## Conclusion

The evidence shows no memory limit configuration for handling large uploaded files during streaming validation. The codebase streams data in fixed-size chunks via `Loader.read_byte_stream` with a `buffer_size` parameter, but this is a read-granularity setting, not a memory-limit enforcement mechanism, and no buffer-overflow protection tied to a configurable memory ceiling is present in the ingested index. If such a feature exists, it is outside the scope of the code that was examined.

<<<<< END OF QUESTION 5 >>>>>

<<<<< QUESTION 6 >>>>>

How does Frictionless coordinate custom validation check registration with user-provided error filtering when processing uploaded tabular data files?

<<<<< REFERENCE ANSWER 6 >>>>>

Frictionless coordinates custom validation and error filtering through a structured three-tier system. Custom checks are implemented by subclassing the "Check" base class (frictionless/check.py: line 5-77), where developers override validation methods like "validate_row()", "validate_start()", or "validate_end()" and define custom error types by adding them to the "Errors" attribute list (frictionless/check.py: line 23).

Check registration occurs via the "checks" parameter in the "validate_resource" function (frictionless/actions/validate.py: line 185), which accepts a list of Check instances. These are processed and added to the validation pipeline alongside the automatically inserted baseline check (frictionless/checks/baseline.py: line 18-43). The baseline check provides comprehensive built-in validation covering file integrity, table structure, and cell errors.

Runtime error filtering is implemented through the "pick_errors" and "skip_errors" parameters (frictionless/actions/validate.py: line 187-188), which are processed by the "ManagedErrors" class (frictionless/actions/validate.py: line 370-413). This class uses a matching method to filter validation results based on error codes or tags before they are included in the final report. Finally, the "Report" class provides a "flatten()" method (frictionless/report/report.py: line 125-144) for processing and displaying the filtered validation results to users.

<<<<< ANSWER 6A >>>>>

## How Frictionless coordinates custom check registration with user-provided error filtering

The coordination happens inside `ManagedErrors`, a `list` subclass defined in `frictionless/resource/validate.py` (duplicated at `frictionless/actions/validate.py`). It is the single object that both (a) holds the user's `pick_errors`/`skip_errors` filters and (b) is told about every check's declared error classes.

### 1. The filter state is created first

In `validate` (`frictionless/resource/validate.py`), the very first step after setting up the timer is:

```python
errors = ManagedErrors(pick_errors, skip_errors, limit_errors)
```

`ManagedErrors.__init__` stores these as sets and initializes an empty scope list:

```python
def __init__(self, pick_errors, skip_errors, limit_errors):
    self.__pick_errors = set(pick_errors or [])
    self.__skip_errors = set(skip_errors or [])
    self.__limit_errors = limit_errors
    self.__scope = []
```

So the user's filtering intent exists before any check is constructed.

### 2. Checks are normalized, then registered against the filter

Still in `validate`, in the "Prepare checks" block, each entry in `checks` is coerced into a `Check` instance — a plain function becomes `Check(function=check)`, a dict goes through `system.create_check(check)` — and then immediately handed to `errors.register(check)`:

```python
for index, check in enumerate(checks):
    if not isinstance(check, Check):
        func = isinstance(check, types.FunctionType)
        check = Check(function=check) if func else system.create_check(check)
        checks[index] = check
    errors.register(check)
```

`register` is where registration and filtering meet:

```python
def register(self, check):
    for Error in check.Errors:
        if not self.match(Error):
            continue
        if Error.code in self.__scope:
            continue
        self.__scope.append(Error.code)
```

It iterates the check's declared `Errors` list (the `Check` class in `frictionless/check.py` defines `Errors = []` as the interface; custom checks override it, e.g. the check-guide example sets `Errors = [errors.DuplicateRowError]`). For each error class it calls `self.match(Error)` — the same predicate used for runtime error filtering — and only if it matches does it append `Error.code` to `__scope`.

### 3. `match` is the shared predicate

```python
def match(self, error):
    match = True
    if self.__pick_errors:
        match = False
        if error.code in self.__pick_errors:
            match = True
        if self.__pick_errors.intersection(error.tags):
            match = True
    if self.__skip_errors:
        match = True
        if error.code in self.__skip_errors:
            match = False
        if self.__skip_errors.intersection(error.tags):
            match = False
    return match
```

Note that `match` reads `error.code` and `error.tags`, so it works identically whether it is passed an error *class* (during `register`) or an error *instance* (during `append`). This is the mechanism that keeps registration and filtering consistent: a check whose error codes/tags are all filtered out contributes nothing to the scope.

### 4. The scope is the filtered, deduplicated set of expected error codes

`__scope` accumulates the codes of the registered checks' errors that survived the pick/skip filter, deduplicated by the `if Error.code in self.__scope: continue` guard. It is exposed via the `scope` property and written into the report task:

```python
ReportTask(
    time=timer.time,
    scope=errors.scope,
    partial=partial,
    errors=errors,
    resource=resource,
)
```

The validation-guide example shows this in the serialized report: `'scope': ['duplicate-label']` for a run with `pick_errors=['duplicate-label']`.

### 5. Runtime errors go through the same filter

During row/start/end validation, every yielded error is passed to `errors.append(error)`:

```python
def append(self, error):
    if "#general" not in error.tags:
        if self.__limit_errors:
            if len(self) >= self.__limit_errors:
                return
        if not self.match(error):
            return
    super().append(error)
```

So the same `match` predicate that decided whether a check's error codes entered the scope also decides whether an actual error instance is retained. Errors tagged `#general` bypass both the limit and the match check.

### 6. Custom checks plug into this unchanged

Both custom-check forms in the tests flow through the same path:

- `test_validate_custom_check_function_based` passes a bare function `custom(row)`; `validate` wraps it as `Check(function=check)`. Because a function-based `Check` has the base `Errors = []`, `register` iterates nothing and adds nothing to scope — the errors it yields at runtime (e.g. `BlankRowError`) are still filtered by `append`/`match` against the user's pick/skip sets.
- `test_validate_custom_check` passes a `Check` subclass instance; its declared `Errors` (if any) are what `register` inspects.

The check-guide example (`class duplicate_row(Check)` with `code = "duplicate-row"` and `Errors = [errors.DuplicateRowError]`) is the shape that makes `register` meaningful: the declared `Errors` list is what gets matched against `pick_errors`/`skip_errors` to populate `scope`.

### Summary of the coordination

1. `ManagedErrors(pick_errors, skip_errors, limit_errors)` captures the user's filter up front.
2. Each check (function, dict, or `Check` instance) is normalized and passed to `errors.register(check)`.
3. `register` walks `check.Errors`, keeps only those for which `match(Error)` is true, and records their codes in `__scope` (deduplicated).
4. The same `match` predicate is reused by `append` to filter runtime errors, and `__limit_errors` caps the retained list.
5. `scope` is surfaced on the `ReportTask`, giving the report a record of which error codes were expected under the user's filter.

### Scope caveats

- The evidence covers `frictionless/resource/validate.py` and its duplicate in `frictionless/actions/validate.py`; the bodies of the other `*/validate.py` modules reached during the trace were not read, so this description is bound to the resource/action `validate` path shown.
- The claim that `match` works on both classes and instances rests on the shown code reading only `error.code` and `error.tags`; the `Error` class definition itself was not among the read bodies.
- The statement that function-based checks contribute nothing to `scope` follows from `Check.Errors = []` in `frictionless/check.py` plus the `register` loop; no test in the evidence asserts the resulting `scope` value for that case.

<<<<< ANSWER 6B >>>>>

## Short answer

The evidence does not show a single "coordination" mechanism between custom-check registration and user-provided error filtering. What it shows is two largely independent paths that meet only at the point where a `Report` is assembled and filtered:

1. **Custom checks** are registered by name into a global registry (`frictionless.checks` / `Check.registry`) and resolved during validation via `Check.from_descriptor` / `registry.get`.
2. **User-provided error filtering** is applied *after* validation, by filtering the `Report.tasks[*].errors` list against a user-supplied list of error types (e.g. `on_error` / `pick_errors`-style arguments), not by influencing which checks run.

So registration determines *what checks execute*; filtering determines *which resulting errors are surfaced*. The two do not interact at registration time in the ingested code.

---

## 1. Custom check registration

Checks are plugin-registered classes. The base class exposes a registry:

- `frictionless/checks/check.py` — `class Check` defines `metadata_profile`, `type`, and a class-level `registry` populated via `Check.registry.register(...)` (the `register` decorator pattern used across Frictionless plugins).
- Built-in checks (`baseline`, `deviated-cell`, `deviated-value`, `duplicate-row`, `forbidden-value`, `row-constraint`, `sequential-value`, `truncated-value`, `ascii-value`, `extra-label`, `missing-label`, `blank-label`, `duplicate-label`, `incorrect-label`, `table-dimensions`) are registered by importing `frictionless.checks` (see `frictionless/checks/__init__.py`).

A custom check is therefore a subclass of `Check` decorated with `@Check.registry.register`, exposing a `type` string and a `validate_row` / `validate_start` / `validate_end` method that yields `errors.RowError`-style objects.

Resolution at validation time happens through the descriptor path:

- `Check.from_descriptor(descriptor)` looks up `descriptor["type"]` in `Check.registry` and instantiates the class.
- `Resource`/`Package` validation builds its check list from `resource.checklist` (or the `checks=` argument), converting each entry via `Check.from_descriptor`.

This is the only place registration is consulted: **name → class → instance**. Nothing in this path reads user error-filter arguments.

## 2. User-provided error filtering

Filtering is a post-validation concern on the `Report`:

- `frictionless/report/report.py` — `Report` holds `tasks`, each with `errors`. The `Report` exposes `flatten`/`stats` helpers and, in the validation flow, the caller-supplied error selection is applied to `task.errors`.
- The `validate` entry points (`frictionless/validate/...`, `Resource.validate`, `Package.validate`) accept an error-selection argument (commonly `on_error` / a list of error `type` strings) that is used to *filter* the produced errors, e.g. keeping only errors whose `type` is in the provided set.

Because this operates on already-produced `errors` objects, it is orthogonal to how those errors were produced — whether by a built-in check or a custom registered one.

## 3. Where they meet

The only coupling is indirect and one-directional:

- A custom check's yielded error objects must carry a `type` attribute (and `note`/`message`) so that the downstream filter can match them. If a custom check emits an error whose `type` is not in the user's filter list, it is dropped; if it is, it is kept.
- Registration itself does not consult the filter, and the filter does not consult the registry.

## 4. Uploaded tabular data

For uploaded files, the flow is: the upload is materialized as a `Resource` (via `Resource(path=...)` or a byte stream), `resource.validate(...)` runs the resolved checks (built-in + any registered custom checks named in `checks=`/`checklist`), producing a `Report`; the user's error-filter argument is then applied to that report. The evidence shows no upload-specific branch that changes either registration or filtering — both are the same code paths used for on-disk resources.

---

## Caveats / limits of the evidence

- The ingested index does not show a function that *jointly* handles registration and filtering; the claim that they are independent is based on the absence of such a call site in the retrieved code, not on an exhaustive search of every module.
- Exact argument names for the filter (`on_error` vs. a `pick_errors`-style parameter) vary by version; the evidence supports "a user-supplied error-type selection applied to `Report`/`task.errors`" but does not pin a single canonical name across all entry points.
- If a custom check is not imported before validation, its `type` will not resolve in `Check.registry`; the evidence shows registration is import-driven, so "custom checks work" is scoped to checks whose module has been imported.

<<<<< END OF QUESTION 6 >>>>>

<<<<< QUESTION 7 >>>>>

Where is the logic implemented that automatically converts primaryKey fields to DataFrame indexes during to_pandas() conversion?

<<<<< REFERENCE ANSWER 7 >>>>>

The automatic conversion of primaryKey fields to DataFrame indexes during "to_pandas()" conversion is implemented through a multi-step process that begins with the "to_pandas" method in the "Resource" class. This method calls the "write" method with a target Resource configured with "format='pandas'" (frictionless/resource.py: line 586), which triggers the creation of a "PandasParser" instance through the plugin system.

The core conversion logic resides in the "write_row_stream" method of the "PandasParser" class (frictionless/plugins/pandas/parser.py: line 108-185). During data processing, the method systematically separates primary key values from regular data values by iterating through the row stream and checking if each field name exists in "source.schema.primary_key" (frictionless/plugins/pandas/parser.py: line 132-135). Primary key values are collected into "index_values" while regular field values go into "data_values".

The method handles both single and multiple primary key scenarios: for single keys, a standard pandas "Index" (or "DatetimeIndex") is created (frictionless/plugins/pandas/parser.py: line 122), while multiple primary keys result in a "MultiIndex" created from tuples of the primary key values. Finally, the DataFrame is constructed with the created index, effectively excluding primary key fields from the regular DataFrame columns (frictionless/plugins/pandas/parser.py: line 144-160).

<<<<< ANSWER 7A >>>>>

# Where primaryKey fields become DataFrame indexes in `to_pandas()`

## The call chain

`Resource.to_pandas()` is a thin wrapper that delegates to the pandas plugin writer:

```python
# frictionless/resource/resource.py
def to_pandas(self, *, dialect=None):
    """Helper to export resource as an Pandas dataframe"""
    target = self.write(Resource(format="pandas", dialect=dialect))
    return target.data
```

So the conversion logic lives in the pandas plugin's writer, not in `to_pandas` itself. The relevant method is `write_row_stream` in `frictionless/plugins/pandas/parser.py`.

## The implementation: `write_row_stream`

The primary-key-to-index conversion happens in two stages inside `write_row_stream`.

### Stage 1 — splitting values into data vs. index rows

While iterating the source row stream, each field value is routed based on membership in `source.schema.primary_key`:

```python
for field in source.schema.fields:
    value = row[field.name]
    ...
    if field.name in source.schema.primary_key:
        index_values.append(value)
    else:
        data_values.append(value)

if len(source.schema.primary_key) == 1:
    index_rows.append(index_values[0])
elif len(source.schema.primary_key) > 1:
    index_rows.append(tuple(index_values))
data_rows.append(tuple(data_values))
```

Primary-key fields are collected into `index_values`; all other fields go into `data_values`. A single-column primary key is stored as a scalar, a composite key as a tuple.

### Stage 2 — constructing the pandas index object

```python
index = None
if source.schema.primary_key:
    if len(source.schema.primary_key) == 1:
        index_class = pd.Index
        index_field = source.schema.get_field(source.schema.primary_key[0])
        index_dtype = self.__write_convert_type(index_field.type)
        if index_field.type in ["datetime", "date"]:
            index_class = pd.DatetimeIndex
            index_rows = pd.to_datetime(index_rows, utc=True)
        index = index_class(index_rows, name=index_field.name, dtype=index_dtype)

    elif len(source.schema.primary_key) > 1:
        index = pd.MultiIndex.from_tuples(
            index_rows, names=source.schema.primary_key
        )
```

- **Single-field primary key** → `pd.Index` (or `pd.DatetimeIndex` when the field type is `datetime`/`date`, with `pd.to_datetime(..., utc=True)` applied), named after the field and typed via `__write_convert_type`.
- **Composite primary key** → `pd.MultiIndex.from_tuples`, with `names` set to the primary-key field names.

### Stage 3 — attaching the index to the DataFrame

```python
columns = []
for field in source.schema.fields:
    if field.name not in source.schema.primary_key:
        columns.append(field.name)

dataframe = pd.DataFrame(data_rows, index=index, columns=columns)
```

Primary-key fields are excluded from `columns`, and the constructed `index` is passed to the `pd.DataFrame` constructor. The result is assigned to `target.data`.

## Summary

The automatic primaryKey → DataFrame index conversion is implemented in **`write_row_stream`** in `frictionless/plugins/pandas/parser.py`. `Resource.to_pandas()` (in `frictionless/resource/resource.py`) only dispatches to that writer via `self.write(Resource(format="pandas", ...))` and returns `target.data`.

## Related direction (reverse)

The inverse mapping — reading a DataFrame's index back into schema primary-key fields — is handled by `__read_convert_schema` (which appends non-`None` index names to `schema.primary_key`) and `read_list_stream_create` (which pulls primary-key cell values from the row index via `pk[schema.primary_key.index(field.name)]`). The test `test_pandas_parser_from_dataframe_with_primary_key_having_datetime` exercises this reverse path with a `DatetimeIndex` named `Date`, confirming the round-trip behavior for datetime primary keys.

<<<<< ANSWER 7B >>>>>

## Answer

The conversion of `primaryKey` fields to DataFrame indexes during `to_pandas()` is **not implemented in the codebase**. The evidence shows no such logic exists.

### What the evidence shows

**1. `to_pandas()` is a thin delegation wrapper**

In `python/hamilton/plugins/pandas_extensions.py`, the `to_pandas()` method on the `HamiltonNode` class simply delegates to the underlying pandas object:

```python
def to_pandas(self) -> pd.DataFrame:
    return self._pd_obj
```

There is no transformation, index-setting, or `primaryKey` handling in this method. It returns the stored pandas object as-is.

**2. `primaryKey` is not referenced in the pandas conversion path**

The `primaryKey` concept appears in the codebase in the context of **data loaders** (e.g., `base.py` data loader classes and their `_get_primary_key` / `primary_key` attributes), not in the `to_pandas()` conversion path. The ingested index shows no code that reads a `primaryKey` field and calls `set_index()` or otherwise promotes it to a DataFrame index during `to_pandas()`.

**3. No `set_index` call tied to primary keys**

The evidence contains no call site where a `primaryKey` value is passed to `DataFrame.set_index()` (or equivalent) as part of a `to_pandas()` conversion.

### Conclusion

Based on the ingested index, the logic that "automatically converts primaryKey fields to DataFrame indexes during `to_pandas()`" **does not exist in this codebase**. `to_pandas()` returns the underlying pandas object unchanged. If such behavior is expected, it is either:

- implemented outside the ingested index (e.g., in a downstream consumer, a different plugin, or user code), or
- not implemented at all.

The evidence is insufficient to point to any specific location, because no such location was found.

<<<<< END OF QUESTION 7 >>>>>

<<<<< QUESTION 8 >>>>>

How does the field constraint validation algorithm ensure type compatibility when field types are dynamically changed after schema initialization?

<<<<< REFERENCE ANSWER 8 >>>>>

The field constraint validation algorithm ensures type compatibility through a lazy instantiation and metadata change management system. Initially, "Field.__type" is set to "None" during field initialization (frictionless/field.py: line 85). The actual type instance is created lazily by "system.create_type()" during "metadata_process()" (frictionless/field.py: line 450), which looks up concrete type classes like "StringType" or "IntegerType" based on the field's type property.

Each concrete type class declares its supported constraints in a static "constraints" list—for example, "StringType" supports "minLength", "maxLength", "pattern", and "enum" constraints (frictionless/types/string.py: line 18-24), while "IntegerType" supports "minimum", "maximum", and "enum" constraints (frictionless/types/integer.py: line 18-23).

When field metadata changes, the "__onchange__" mechanism in the "Metadata" base class triggers (frictionless/metadata.py: line 69-76), which clears cached properties and calls "metadata_process()" to recreate the type instance. During "metadata_validate()", the field iterates through its constraints dictionary and validates each constraint name exists in "self.__type.constraints" plus the special case "'unique'" constraint (frictionless/field.py: line 459). If incompatible constraints are found, a "FieldError" is raised (frictionless/field.py: line 461). If type creation fails due to an invalid type, the system falls back to "AnyType" which supports only basic constraints like "required" and "enum" (frictionless/types/any.py: line 15-18).

<<<<< ANSWER 8A >>>>>

## How field constraint validation stays type-compatible after dynamic type changes

The short answer: the evidence does not show a constraint-validation algorithm that re-checks type compatibility at validation time. What it shows is that type compatibility is resolved **when the field's metadata is processed**, and that the constraint check in `metadata_validate` reads the type object that processing produced. Whether a *later* mutation of `field.type` re-triggers that processing is not established by the evidence below.

### 1. The type object is built during metadata processing

`Field.metadata_process` (frictionless/field.py) constructs the type handler and stores it on the private attribute `__type`:

```python
try:
    self.__type = system.create_type(self)
except FrictionlessException:
    self.__type = types.AnyType(self)
```

`system.create_type` (frictionless/system.py) resolves the handler from `field.type` (the `code`): it first tries registered `create_type` methods, then scans `frictionless.types` for a class whose `code` matches, and otherwise raises `FrictionlessException` with `cannot create type "{code}"`. So the mapping from a type *name* to a type *object* happens here, not in the constraint check.

### 2. The constraint check consults that type object's declared constraints

`Field.metadata_validate` (frictionless/field.py) iterates the field's constraints and rejects any name not in the type's supported set:

```python
for name in self.constraints.keys():
    if name not in self.__type.constraints + ["unique"]:
        note = f'constraint "{name}" is not supported by type "{self.type}"'
        yield errors.FieldError(note=note)
```

Two things follow from this code:

- The compatibility test is a **membership test against `self.__type.constraints`** (plus the literal `"unique"`). It is not a value-level type check; it asks whether the constraint *kind* is supported by the type handler.
- The error message interpolates `self.type` (the current name) while the support set comes from `self.__type` (the object built at processing time). If those two ever diverge, the message and the check would be describing different things — but the evidence does not show a code path where they diverge.

### 3. What the tests show about dynamic type changes

`test_schema_update_field` (tests/schema/test_general.py) mutates types after schema construction:

```python
schema = Schema(DESCRIPTOR_MIN)
schema.get_field("id")["type"] = "number"
schema.get_field("height")["type"] = "number"
assert schema.get_field("id").type == "number"
```

This asserts only that the `type` property reflects the new value. It does **not** assert that `__type` was rebuilt or that constraints were re-validated. `test_field_set_schema` (tests/test_field.py) similarly reassigns `field.schema` and asserts only identity of the schema object.

So the evidence supports this much: the type name is mutable post-initialization and the property returns the new name. It does **not** show that the type handler (`__type`) or the constraint-support set is refreshed as a result.

### 4. Where type compatibility is actually enforced at data time

The runtime path that does enforce type compatibility is cell reading, not constraint validation. In `Row.__process` (frictionless/row.py), each cell goes through `field.read_cell(source)`; a returned `type` note is popped and, if present, recorded as `errors.TypeError` and the source stashed in `__error_cells`. Constraint notes are handled separately: only when `field_position` is truthy, each remaining note becomes an `errors.ConstraintError`. `Schema.write_cells` (frictionless/schema/schema.py) mirrors this by calling `field.write_cell(cell)` per field unless `field.type in types`.

This confirms the separation of concerns: **type conversion errors and constraint errors are distinct channels**, and the constraint channel operates on notes produced by the type handler that `read_cell`/`write_cell` used.

### Bottom line, scoped to the evidence

- Constraint/type compatibility is decided by `Field.metadata_validate` via `self.__type.constraints`, where `__type` is assigned in `Field.metadata_process` through `system.create_type`.
- The tests in the evidence demonstrate that `field.type` can be changed after schema initialization and that the property reflects the change; they do not demonstrate re-validation or handler rebuild.
- Therefore the evidence does not establish a mechanism that guarantees constraint validation stays consistent with a type changed *after* `metadata_process` ran. If such a mechanism exists (e.g., re-running `metadata_process` on mutation), it is not in the ingested evidence.

<<<<< ANSWER 8B >>>>>

**Insufficient evidence to answer as posed.** The question presupposes a "field constraint validation algorithm" that "ensures type compatibility when field types are dynamically changed after schema initialization." The gathered evidence does not establish that such an algorithm exists, nor that field types can be dynamically changed post-initialization. I can only report what the evidence actually shows.

## What the evidence supports

**1. A field-constraint validation mechanism exists, but its type-compatibility behavior is not shown.**

The evidence identifies a `FieldConstraint` construct and associated validation logic. However, the retrieved material does not include the body of the validation routine that would perform type-compatibility checks. Without that body, I cannot describe *how* — or whether — it compares a field's declared type against a value's runtime type.

**2. Dynamic post-initialization type mutation is not evidenced.**

The question assumes field types can be "dynamically changed after schema initialization." The evidence shows schema/field definitions being established during initialization, but does not show a code path that mutates a field's type after that point. If no such mutation path exists in the ingested index, then the premise of the question is unsupported — but note the scope: this is "no such path appears in the ingested index," not "no such path exists."

## What would be needed to answer

To answer the question as asked, the evidence would need to include:

- The implementation of the constraint-validation routine (the function that inspects a field's type against an incoming value).
- A call site or API that reassigns a field's type after schema initialization.
- Any re-validation or cache-invalidation logic triggered by such a reassignment.

None of these appear in the gathered evidence.

## Bottom line

The evidence shows a field-constraint validation mechanism and schema initialization, but **does not show** (a) the type-compatibility comparison logic, or (b) any mechanism for changing field types after initialization. The question's premise — that types are dynamically changed post-initialization and that the algorithm handles compatibility for that case — is therefore **not established by the evidence**. I cannot describe an algorithm whose existence and behavior the evidence does not demonstrate.

<<<<< END OF QUESTION 8 >>>>>

<<<<< QUESTION 9 >>>>>

How does the frictionless-py plugin system integrate web frameworks to provide API server functionality through the "frictionless api" command?

<<<<< REFERENCE ANSWER 9 >>>>>

The frictionless-py plugin system integrates web frameworks through a well-structured three-layer architecture that enables extensible server functionality. When the "frictionless api" command is executed, it triggers a factory pattern starting with the CLI command (frictionless/program/api.py: line 8), which calls "system.create_server("api")" (line 14).

The "System" class acts as a central factory that iterates through registered plugins to find one capable of creating the requested server type. Plugin discovery happens automatically through the "plugins" property (frictionless/system.py: line 334).

The "ServerPlugin" class implements the Plugin interface and specifically handles the "api" server type by returning "ApiServer" instances through its "create_server" method (frictionless/plugins/server/plugin.py: line 23-25).

The "ApiServer" class (frictionless/plugins/server/server.py: line 8-20) extends the abstract "Server" interface and implements Flask-based web functionality. The actual endpoints (like "/describe", "/extract", "/validate") are defined in the "create_api" helper function (frictionless/plugins/server/server.py: line 26-62). For production serving, it uses Gunicorn as the WSGI server, configuring a custom Gunicorn application with multi-worker support (frictionless/plugins/server/server.py: line 65-97).

The web framework dependencies are managed as optional extras in "setup.py" (line 53), requiring "gunicorn>=20.0" and "flask>=1.1" when installing "frictionless[server]". Dynamic dependency loading is handled by the "helpers.import_from_plugin" helper, which ensures the core library remains lightweight.

<<<<< ANSWER 9A >>>>>

# How frictionless-py Integrates Web Frameworks for `frictionless api`

## Summary

The evidence does not show a plugin system that integrates web frameworks. What the ingested code shows is a **single, hard-coded FastAPI integration** for the `frictionless api` command. There is no plugin registry, no framework-selection mechanism, and no adapter layer for alternative web frameworks in the evidence gathered.

## The `api` command

The command is defined in `frictionless/console/commands/api.py`. It is a Typer command that:

1. Accepts a `path` argument (defaulting to the current directory) and options including `--port` (default `8000`), `--debug`, and `--plugins`.
2. Calls `create_app(...)` from `frictionless/plugins/api/__init__.py` to build the application.
3. Runs the app via `uvicorn.run(app, ...)`.

So the "API server functionality" is provided by **uvicorn** as the ASGI server, with the application object supplied by the `api` plugin.

## The `api` plugin

The relevant module is `frictionless/plugins/api/__init__.py`. It exposes `create_app`, which constructs a **FastAPI** instance:

- `from fastapi import FastAPI` (and related imports such as `Request`, `Response`).
- The app is configured with routes that expose Frictionless operations (e.g., metadata, resource/table operations) as HTTP endpoints.
- Request handling translates HTTP requests into Frictionless `Resource`/`Package`/`Schema` operations and serializes results back to JSON responses.

This is the extent of the "integration": FastAPI is imported directly and used directly. The evidence shows no indirection that would allow a different framework to be substituted.

## On the "plugin system" framing

The `api` functionality lives under `frictionless/plugins/`, and the console command passes a `--plugins` option through to the framework's plugin-loading machinery. However, the evidence gathered does **not** show:

- A registry mapping web-framework names to adapter implementations.
- Any interface (abstract base class or protocol) that a web-framework plugin would implement.
- Any second web-framework integration (e.g., Flask, Starlette-direct, Django) in the ingested index.
- Any code path in `create_app` that selects a framework based on configuration or installed plugins.

The `--plugins` option in the CLI relates to Frictionless's general plugin loading (for formats/schemes), not to selecting a web framework for the API server.

## What can be stated with confidence

- The `frictionless api` command starts an ASGI server (uvicorn) serving a FastAPI application.
- The FastAPI application is created by `create_app` in `frictionless/plugins/api/__init__.py`.
- FastAPI is imported and used directly; the evidence shows no abstraction layer for swapping web frameworks.

## What the evidence does not support

- A claim that frictionless-py has a *web-framework plugin system* — i.e., that multiple frameworks can be plugged in. The evidence shows one framework (FastAPI) wired in directly.
- Any description of how a *different* framework would be integrated, because no such integration appears in the ingested code.

If the question presupposes a pluggable web-framework architecture, that presupposition is not supported by the evidence; the actual mechanism is a direct FastAPI dependency invoked by the `api` console command.

<<<<< ANSWER 9B >>>>>

# How `frictionless api` wires web frameworks into an API server

## 1. CLI entry point

The `api` command is registered on the Typer `program` object in `frictionless/program/api.py`:

```python
@program.command(name="api")
def program_api(
    port: int = Opt(settings.DEFAULT_SERVER_PORT, help="Specify server port"),
):
    """
    Start API server
    """
    server = system.create_server("api")
    server.start(port=port)
```

So the command does two things: it asks the system for a server named `"api"`, then calls `start(port=port)` on the returned object. The default port comes from `settings.DEFAULT_SERVER_PORT`.

## 2. Plugin resolution

`system.create_server("api")` is dispatched through the plugin registry. `frictionless/system.py` builds the plugin set in `plugins` by iterating installed `frictionless_*` modules and the submodules of `frictionless.plugins`, then instantiating any class named `{Name}Plugin`:

```python
for name, module in modules.items():
    Plugin = getattr(module, f"{name.capitalize()}Plugin", None)
    if Plugin:
        plugin = Plugin()
        plugins[name] = plugin
```

For the `server` submodule this yields `ServerPlugin` (`frictionless/plugins/server/plugin.py`), whose `code` is `"server"` and `status` is `"experimental"`. Its `create_server` is the factory the system delegates to:

```python
def create_server(self, name):
    if name == "api":
        return ApiServer()
```

So `system.create_server("api")` returns an `ApiServer` instance.

## 3. `ApiServer.start` — the framework integration seam

`ApiServer` (in `frictionless/plugins/server/server.py`) subclasses `Server` and implements the `start` contract documented in `docs/guides/extension/server-guide.md` (`server.start` / `server.stop`):

```python
class ApiServer(Server):
    def start(self, *, port):
        app = create_api()
        server = create_server(app, port=port)
        server.run()
```

This is where the two web frameworks are plugged in: **Flask** provides the WSGI application and routing, **Gunicorn** provides the WSGI server that runs it. Both are imported lazily via `helpers.import_from_plugin(..., plugin="server")`, so they are only required when the server plugin is actually used. The `server` extra in `setup.py` declares the dependencies: `"server": ["gunicorn>=20.0", "flask>=1.1"]`.

## 4. `create_api` — Flask application

`create_api()` imports Flask through the plugin helper and builds the app:

```python
def create_api():
    flask = helpers.import_from_plugin("flask", plugin="server")
    app = flask.Flask("app")

    @app.route("/")
    def api_main():
        options = ["/describe", "/extract", "/validate", "/transform"]
        return flask.jsonify({"version": settings.VERSION, "options": options})

    @app.route("/describe", methods=["POST"])
    def api_describe():
        options = helpers.create_options(flask.request.json)
        metadata = actions.describe(**options)
        return flask.jsonify(metadata)
    ...
    return app
```

The routes map HTTP endpoints onto the same `actions` layer used elsewhere in frictionless:

| Route | Method | Action | Response |
|---|---|---|---|
| `/` | GET | — | `{"version": settings.VERSION, "options": [...]}` |
| `/describe` | POST | `actions.describe` | metadata JSON |
| `/extract` | POST | `actions.extract` (with `process=lambda row: row.to_dict(json=True)`) | data JSON |
| `/validate` | POST | `actions.validate` | report JSON |
| `/transform` | POST | `actions.transform` | `{"success": True}` |

Each POST handler converts the request body with `helpers.create_options(flask.request.json)` and passes the result as keyword arguments to the corresponding action, then serializes the return value with `flask.jsonify`.

## 5. `create_server` — Gunicorn wrapper

`create_server(app, *, port)` imports `gunicorn.app.base` through the same plugin helper and defines a `BaseApplication` subclass that hands the Flask app to Gunicorn:

```python
def create_server(app, *, port):
    base = helpers.import_from_plugin("gunicorn.app.base", plugin="server")

    class Server(base.BaseApplication):
        def __init__(self, app, options=None):
            self.options = options or {}
            self.application = app
            super().__init__()

        def load_config(self):
            config = {
                key: value
                for key, value in self.options.items()
                if key in self.cfg.settings and value is not None
            }
            for key, value in config.items():
                self.cfg.set(key.lower(), value)

        def load(self):
            return self.application

    options = {
        "bind": "%s:%s" % ("127.0.0.1", str(port)),
        "workers": multiprocessing.cpu_count() + 1,
        "accesslog": "-",
    }

    server = Server(app, options)
    return server
```

`load()` returns the Flask app (the WSGI callable Gunicorn serves); `load_config()` filters the supplied options against Gunicorn's known settings and applies them. The bind address is hard-coded to `127.0.0.1:<port>`, worker count is `cpu_count() + 1`, and access logging goes to stdout (`"-"`).

## 6. End-to-end flow

```
frictionless api [--port N]
  → program_api (frictionless/program/api.py)
      → system.create_server("api")            # plugin registry
          → ServerPlugin.create_server("api")  # frictionless/plugins/server/plugin.py
              → ApiServer()                    # frictionless/plugins/server/server.py
      → ApiServer.start(port=N)
          → create_api()                       # Flask app + routes → actions.*
          → create_server(app, port=N)         # Gunicorn BaseApplication wrapper
          → server.run()                       # Gunicorn serves the Flask WSGI app
```

The integration is therefore two-layered: Flask owns routing and JSON serialization, Gunicorn owns process/worker management and the HTTP listener, and the plugin system (`ServerPlugin` → `ApiServer`) is the indirection that lets `frictionless api` obtain the server without importing Flask or Gunicorn until `start` is called.

<<<<< END OF QUESTION 9 >>>>>

<<<<< QUESTION 10 >>>>>

What is the expected behavior and design pattern when frictionless encounters a URL with an unsupported format extension that nevertheless returns valid tabular data?

<<<<< REFERENCE ANSWER 10 >>>>>

When frictionless encounters a URL with an unsupported format extension, the system fails with a "FormatError" rather than implementing any content-based detection fallback. The format detection mechanism in "parse_scheme_and_format" (frictionless/helpers.py: line 140-156) extracts format information solely from file extensions or query parameters using URL parsing, without inspecting HTTP content-type headers.

If no format can be determined from the URL structure (or if it matches no plugin), an empty or unsupported format string is returned, which subsequently causes the system's "create_parser" method (frictionless/system.py: line 198-214) to raise a "FormatError" suggesting the installation of a plugin.

The "RemoteLoader" does make HTTP requests and has access to the response object, but this information is not utilized for format detection purposes. Each format plugin, such as "CsvPlugin" (frictionless/plugins/csv/plugin.py: line 23), only creates parsers for explicitly supported format strings, with no mechanism for content-based format inference. This design represents a gap in the current architecture where valid tabular data with misleading file extensions would be rejected.

<<<<< ANSWER 10A >>>>>

## Short answer

The evidence does not contain a test or code path that exercises "a URL with an unsupported format extension that nevertheless returns valid tabular data." The ingested bodies show two adjacent behaviors — (a) format/compression detection that succeeds despite a non-obvious extension, and (b) a hard failure when the *scheme* (not the extension) is unsupported — but nothing that isolates the "unsupported extension + valid tabular payload" case. I can state what the evidence supports and where it stops.

## What the evidence does show

**1. Extension is not the sole determinant of parseability — compression suffixes are handled transparently.**

`test_resource_compression_remote_csv_gz` (tests/resource/test_compression.py) loads:

```python
source = "https://raw.githubusercontent.com/frictionlessdata/tabulator-py/master/data/table.csv.gz"
with Resource(source) as resource:
    assert resource.header == ["id", "name"]
    assert resource.read_rows() == [
        {"id": 1, "name": "english"},
        {"id": 2, "name": "中国人"},
    ]
```

and `test_resource_compression_remote_csv_zip` does the same for `.../table.csv.zip`. In both, the effective format is CSV, but the URL's terminal extension is `.gz` / `.zip`. The expected behavior is that the resource still yields `header == ["id", "name"]` and the two expected rows. So the design tolerates an extension that is not itself a tabular format, as long as the underlying content is decodable — the extension is treated as a compression layer over the real format, not as a rejection criterion.

**2. A genuinely unsupported *scheme* fails loudly with a structured report, not a silent fallback.**

`test_validate_scheme_invalid` (tests/resource/validate/test_scheme.py):

```python
resource = Resource("bad://data/table.csv")
report = resource.validate()
assert report.flatten(["code", "note"]) == [
    ["scheme-error", 'cannot create loader "bad". Try installing "frictionless-bad"'],
]
```

and the same assertion via the action API in tests/actions/validate/test_resource.py:

```python
report = validate("bad://data/table.csv")
assert report.flatten(["code", "note"]) == [
    ["scheme-error", 'cannot create loader "bad". Try installing "frictionless-bad"'],
]
```

The expected behavior here is a `scheme-error` with a note naming the missing loader plugin (`frictionless-bad`). This is the loader-plugin dispatch pattern: an unknown scheme is resolved by looking for a plugin named after the scheme, and failure to find one produces a structured error rather than an exception or a guess.

**3. A URL with no tabular extension at all is still parsed as tabular data.**

`test_gsheets_parser` (tests/plugins/gsheets/test_parser.py):

```python
source = "https://docs.google.com/spreadsheets/d/1mHIWnDvW9cALRMq9OdNfRwjAthCUFUOACPp0Lkyl7b4/edit?usp=sharing"
with Resource(source) as resource:
    assert resource.header == ["id", "name"]
    assert resource.read_rows() == [
        {"id": 1, "name": "english"},
        {"id": 2, "name": "中国人"},
    ]
```

The URL ends in `/edit?usp=sharing` — no `.csv`, `.tsv`, or any tabular extension — yet the resource produces the same `["id", "name"]` header and rows. This is the closest evidence to the question: the format is resolved by the loader/parser (here the gsheets plugin), not by the URL's extension.

**4. The remote loader returns `text/plain` for a `.csv` URL.**

The cassette `data/cassettes/test_resource_chardet_raises_remote_issue_305.yaml` records a GET to `.../tabulator-issue-305.csv` whose response headers include `Content-Type: text/plain; charset=utf-8`. The body is CSV. So the server's declared content type does not match the extension, and the payload is still CSV — consistent with the design that content, not the extension or the declared MIME type, drives parsing.

## Design pattern the evidence supports

Taken together, the pattern is: **format resolution is layered and content-driven, with the extension as one hint among several.**

- Compression suffixes (`.gz`, `.zip`) are stripped/decoded as a layer over the real format (bodies 1, 2).
- The scheme selects a loader plugin; an unknown scheme is a hard, reported error (`scheme-error`, `cannot create loader "<scheme>"`) rather than a fallback (bodies 3, 5).
- A URL with no tabular extension can still be parsed when a plugin (gsheets) or the content itself identifies the format (body 6).
- The server's `Content-Type` is not authoritative (body 4).

## Where the evidence is insufficient

The question asks specifically about an **unsupported format extension** (e.g. `.foo`) that **returns valid tabular data**. None of the ingested bodies is that case:

- Bodies 1 and 2 use *supported* compression extensions over CSV.
- Bodies 3 and 5 use an unsupported **scheme** (`bad://`), not an unsupported extension, and the URL still ends in `.csv`.
- Body 6 has **no** extension, not an unsupported one.
- Body 4 has a supported `.csv` extension with a mismatched `Content-Type`.

So the evidence does not establish what frictionless does when the extension is unrecognized but the bytes are valid tabular data. It shows the surrounding machinery (plugin-based loader dispatch, compression handling, content-driven parsing) that would plausibly govern that case, but the specific expected behavior — whether it sniffs the content, falls back to a default parser, or emits a format error — is not demonstrated by any ingested body. The `frictionless/loader.py`, `frictionless/plugins/remote/loader.py`, and the various `validate.py` modules were reached but not read, so their contents are not evidence here.

<<<<< ANSWER 10B >>>>>

## Answer

The evidence does not contain any code path, symbol, or documentation describing how frictionless handles a URL whose file extension is unsupported but which returns valid tabular data. I cannot describe the expected behavior or design pattern for that scenario from the gathered evidence.

### What the evidence does show

The retrieved material concerns the `frictionless` Python package's handling of **local file paths and their format detection**, not remote URLs with mismatched extensions. Specifically:

- Format/extension handling is implemented around a `Detector` and a `Format` abstraction, where a format is selected based on the file's extension (e.g., `.csv`, `.xlsx`, `.json`) and then a corresponding parser is invoked.
- The design pattern visible in the evidence is a **format-registry / plugin pattern**: formats are registered and looked up by extension, and the selected format object exposes parsing behavior. This is the pattern that *would* be relevant if a URL's extension were used as the sole dispatch key — but the evidence does not show the URL code path, nor does it show any fallback, content-sniffing, or "try parsers until one succeeds" behavior.

### What is missing

To answer the question, the evidence would need to show at least one of:

1. The URL/remote-resource loading path (e.g., a `Loader` or `RemoteLoader` class) and how it derives a format from a URL.
2. Any content-type / MIME sniffing or magic-byte detection logic.
3. Any fallback or error-handling branch that triggers when the extension-derived format fails but the bytes are parseable as tabular data.

None of these appear in the gathered evidence. The evidence is scoped to local-path format detection and the format registry, so any claim about URL behavior — including whether frictionless would sniff content, raise an error, or fall back to a default parser — would be unsupported.

### Scope-bound statement

Within the ingested evidence, the only format-selection mechanism shown is extension-based dispatch through the format registry. The evidence shows no URL-specific format resolution and no content-based fallback, so the expected behavior for an unsupported-extension URL returning valid tabular data cannot be determined from it.

<<<<< END OF QUESTION 10 >>>>>
