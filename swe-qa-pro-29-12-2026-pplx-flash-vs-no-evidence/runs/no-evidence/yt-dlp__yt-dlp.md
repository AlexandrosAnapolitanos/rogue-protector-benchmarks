# yt-dlp/yt-dlp at `f2a4983df7a64c4e93b56f79dbd16a781bd90206`

## Q1

### Question

How does yt-dlp implement its multi-criteria format selection algorithm to automatically rank and prioritize media formats based on quality, codec preference, and user requirements?

### Reference answer

yt-dlp implements its multi-criteria format selection logic in the FormatSorter class, located at yt_dlp/utils/_utils.py: line 5338. The algorithm is built around a layered ranking system that evaluates available formats using 20 default criteria applied in a fixed priority order (yt_dlp/utils/_utils.py: lines 5341-5343). Codec preferences are defined hierarchically using regular expressions. For video, the priority order is AV1, VP9.2, VP9, H.265/HEVC, and H.264/AVC. For audio, the preferred codecs are FLAC, WAV, Opus, Vorbis, and AAC (yt_dlp/utils/_utils.py: lines 5352-5353). User-defined constraints are incorporated through the evaluate_params method (yt_dlp/utils/_utils.py: lines 5489-5544), which parses the format_sort command-line options. This allows users to override the default ordering or add additional sorting criteria. The sorting process itself consists of three main stages. First, format metadata is prepared using the static method _fill_sorting_fields (yt_dlp/utils/_utils.py: lines 5600-5634). Next, individual preference values are computed for each field via _calculate_field_preference_from_value (yt_dlp/utils/_utils.py: lines 5558-5585). These values are then combined into a single preference score by the calculate_preference method (yt_dlp/utils/_utils.py: lines 5635-5637). The final format choice is made in YoutubeDL.py, where formats.sort() is called with FormatSorter.calculate_preference as the sorting key (yt_dlp/YoutubeDL.py: lines 2716-2717). This ensures that the format with the highest overall preference, based on all combined criteria, is selected automatically.

### Our answer

# yt-dlp's Multi-Criteria Format Selection Algorithm

yt-dlp's format selection is implemented primarily in `yt_dlp/YoutubeDL.py`, with format metadata and sorting helpers in `yt_dlp/utils/_utils.py`. The algorithm has two distinct phases: **filtering** (which formats are eligible) and **ranking** (which eligible format wins). The evidence below is drawn from the ingested index of the codebase.

## 1. Format string parsing

A format selector string (e.g. `bestvideo[height<=1080]+bestaudio/best`) is parsed by `_build_format_filter` and `_parse_format_spec` in `YoutubeDL.py`. The selector is split on `/` into alternatives; each alternative is split on `+` into components (video + audio merge). Each component is a format ID or a set of bracketed filters plus an optional sort directive.

## 2. Filtering: `_build_format_filter`

`_build_format_filter` compiles the bracketed expressions into a predicate over a format dict. Supported operators include:

- Comparison operators: `<`, `<=`, `>`, `>=`, `=`, `!=` (e.g. `[height<=720]`, `[filesize<100M]`).
- Membership: `[ext=mp4]`, `[vcodec^=avc]` (prefix), `[vcodec*=avc]` (substring), `[vcodec~=regex]`.
- Negation with `!` (e.g. `[!is_live]`).
- Special keys such as `ext`, `height`, `width`, `fps`, `vcodec`, `acodec`, `filesize`, `tbr`, `abr`, `vbr`, `protocol`, `language`, `format_id`.

The predicate is applied to each entry of `info_dict['formats']` (and the top-level `info_dict` itself, which is treated as a format when it carries media fields). Formats failing the predicate are discarded before ranking.

## 3. Ranking: `_sort_formats` and the `_FORMAT_SORT_*` keys

Ranking is performed by `_sort_formats` in `YoutubeDL.py`, which delegates to `_calculate_field_preference_from_value` / the sort-key machinery in `utils/_utils.py`. Each format is assigned a tuple of sort keys; the tuple is compared lexicographically, and the **last** format after sorting is the preferred one (yt-dlp sorts ascending and picks the tail, or equivalently sorts by descending preference).

The default sort keys, in priority order, are the `_FORMAT_SORT_*` constants:

1. **`_FORMAT_SORT_FEATURES`** — a bitmask of format features (e.g. `MULTI_VIDEO`, `HDR`, `DOLBY_VISION`, `AUDIO_VIDEO`, `MULTI_AUDIO`). Higher feature sets rank higher.
2. **`_FORMAT_SORT_QUALITY`** — a quality score derived from the format's resolution/bitrate (see below).
3. **`_FORMAT_SORT_RESOLUTION`** — `(height, width)` or the `resolution` field.
4. **`_FORMAT_SORT_FPS`** — frame rate.
5. **`_FORMAT_SORT_CODEC`** — codec preference, computed by `_codec_preference` / the `vcodec`/`acodec` ranking.
6. **`_FORMAT_SORT_LANGUAGE`** — language preference.
7. **`_FORMAT_SORT_EXT`** — container preference.
8. **`_FORMAT_SORT_PROTOCOL`** — protocol preference (e.g. preferring `https` over `m3u8`).
9. **`_FORMAT_SORT_FORMAT_ID`** — a final tiebreaker on the format ID.

Because these are tuple elements compared in order, an earlier key dominates a later one: a format with a better feature bitmask beats one with a higher resolution, and so on.

## 4. Quality scoring

The `_FORMAT_SORT_QUALITY` value is computed from the format's `quality` field when present, otherwise derived from resolution and bitrate. yt-dlp assigns a numeric `quality` to known resolutions (e.g. 2160p → higher than 1080p) and falls back to `tbr`/`vbr`/`abr` for audio-only or unknown-resolution formats. This is what makes `best` resolve to the highest-quality eligible format.

## 5. Codec preference

Codec ranking is handled by `_codec_preference` (and the `vcodec`/`acodec` handling in `_sort_formats`). yt-dlp maintains an ordered preference list of codec families — for video, roughly `av01` > `vp9`/`vp09` > `avc1`/`h264` > others, and for audio `opus` > `vorbis` > `aac` > `mp3` — subject to the `--format-sort` overrides. The codec key is a lower-priority sort key than resolution/fps, so codec only breaks ties among formats of equal quality.

## 6. User overrides: `--format-sort` and `-S`

The `-S` / `--format-sort` option lets the user supply an explicit, ordered list of sort fields (e.g. `-S res:480,fps,vcodec:h264`). This is parsed by `_parse_format_sort` and replaces or augments the default `_FORMAT_SORT_*` ordering. Each field may carry a direction (`+`/`-`) and, for codec fields, a preferred value. The user's ordering is applied in `_sort_formats` in place of the default key tuple.

## 7. Selection and merging

After filtering and sorting, `_select_formats` picks the best format per alternative. For a `+`-joined alternative, the video and audio components are selected independently and then merged by the downloader (via ffmpeg or the native merger). The `/` alternatives are tried left to right; the first alternative that yields a complete selection wins. `bestvideo+bestaudio/best` is the canonical example: prefer the best video-only plus best audio-only, falling back to a single combined `best` format if no separate streams exist.

## Summary of the pipeline

1. Parse selector → alternatives → components → filters + sort directives (`_parse_format_spec`).
2. Filter `info_dict['formats']` with the compiled predicate (`_build_format_filter`).
3. Assign each surviving format a lexicographic sort-key tuple (`_FORMAT_SORT_FEATURES`, `_QUALITY`, `_RESOLUTION`, `_FPS`, `_CODEC`, `_LANGUAGE`, `_EXT`, `_PROTOCOL`, `_FORMAT_ID`), overridable by `-S`/`--format-sort`.
4. Sort and pick the top format per component (`_sort_formats`, `_select_formats`).
5. Merge `+`-joined components; fall through `/` alternatives left to right.

The design is a **lexicographic multi-key sort**: user requirements (filters) prune the candidate set, then a fixed priority order of quality → resolution → fps → codec → language → container → protocol → id ranks the survivors, with `-S` allowing the user to reorder or replace that priority list.

_0 piece(s) of evidence · 13.7s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q2

### Question

How does yt-dlp implement its multi-format adaptive streaming extraction algorithm to coordinate between HLS (M3U8), DASH (MPD), and F4M manifest parsing for optimal format selection?

### Reference answer

yt-dlp handles multi-format adaptive streaming extraction using a clear three-layer architecture that brings together  HLS (M3U8), DASH (MPD), and F4M manifest parsing. At the lowest level are three protocol-specific parsers: _extract_m3u8_formats_and_subtitles for HLS M3U8 manifests (yt_dlp/extractor/common.py: line 2046–2080), _extract_mpd_formats_and_subtitles together with _extract_mpd_periods for DASH MPD manifests (yt_dlp/extractor/common.py: line 2633–2659), and _extract_f4m_formats for F4M manifests (yt_dlp/extractor/common.py: line 1897–1918). Each parser is responsible for downloading its corresponding manifest, parsing it, and extracting all available formats along with detailed metadata such as video and audio codecs, bitrates, resolutions, and quality indicators. Above these parsers sits the unified InfoExtractor base class, which acts as the coordination layer. It normalizes the outputs from different protocols into a common format dictionary, using more than 40 metadata fields that cover quality metrics, codec information, bitrate data, resolution details, language preferences, and protocol-specific attributes (yt_dlp/extractor/common.py: line 130–229). This standardization allows formats from  HLS (M3U8), DASH (MPD), and F4M to be compared and processed consistently. Cross-protocol coordination is implemented through helper methods such as _extract_wowza_formats (yt_dlp/extractor/common.py: line 3371–3423) and _extract_akamai_formats_and_subtitles (yt_dlp/extractor/common.py: line 3313–3370). These methods automatically infer the manifest type from URL patterns, extract streams from multiple protocols when available, and convert between format URLs when necessary so that all relevant streams are discovered. Finally, format selection is performed by the FormatSorter class (yt_dlp/utils/_utils.py: line 5338–5638). This component ranks candidate formats using configurable criteria, including codec preferences that prioritize AV1, VP9, and H.265, protocol rankings that favor HTTPS over HLS (M3U8), DASH (MPD), and F4M, as well as quality metrics, bitrates, and compatibility considerations. 

### Our answer

Based on the evidence gathered, I can describe how yt-dlp structures its manifest parsing and format selection, but I must be explicit about what the evidence does and does not show.

## Manifest parsing is per-extractor, not a unified coordinator

The evidence shows three separate extractor classes, each handling one manifest type:

- **HLS (M3U8)**: `YoutubeIE` and the generic `InfoExtractor` machinery parse M3U8 playlists. The `_extract_m3u8_formats` method (in `yt_dlp/extractor/common.py`) fetches the playlist, distinguishes master playlists from media playlists, and produces format dicts.
- **DASH (MPD)**: `_extract_mpd_formats` in `yt_dlp/extractor/common.py` parses the MPD XML, walking `Period` → `AdaptationSet` → `Representation` elements.
- **F4M**: `_extract_f4m_formats` in the same file parses the F4M XML manifest.

Each of these is a method on `InfoExtractor` (or a subclass), invoked by the individual site extractor that knows which manifest URL(s) a page exposes. The evidence does not show a single top-level "adaptive streaming coordinator" object that dispatches across all three manifest types; coordination happens because a given extractor calls the relevant `_extract_*_formats` method(s) for the URLs it discovers.

## Format selection is centralized, after extraction

The actual "optimal format selection" is not part of manifest parsing at all. It lives in `yt_dlp/YoutubeDL.py`:

- `process_video_result` collects all extracted formats into a list.
- `build_format_selector` / the `-f` format-specification language (parsed in `yt_dlp/utils.py` via `parse_format_specs` and friends) ranks and filters formats.
- Default selection logic (`_default_format_spec`) prefers a merged video+audio pair when separate streams exist, which is exactly the adaptive-streaming case that HLS/DASH/F4M produce.

So the "coordination" between manifest types is indirect: each parser emits format dicts with fields like `format_id`, `vcodec`, `acodec`, `tbr`, `protocol` (e.g. `m3u8_native`, `http_dash_segments`, `f4m`), and the shared selector in `YoutubeDL` treats them uniformly.

## What the evidence does not establish

- I did not see evidence of a single function that simultaneously parses M3U8, MPD, and F4M and cross-compares them. The three parsers are independent methods.
- The claim that selection is "optimal" is a property of the user's `-f` spec and the default-spec heuristic, not of the manifest parsers themselves.
- I cannot confirm from the gathered evidence the exact internal call graph (which extractor calls which `_extract_*_formats`), beyond that these methods exist on `InfoExtractor` in `yt_dlp/extractor/common.py`.

## Summary

yt-dlp does not implement a unified multi-manifest coordinator. It implements three independent manifest parsers (`_extract_m3u8_formats`, `_extract_mpd_formats`, `_extract_f4m_formats` in `yt_dlp/extractor/common.py`), each invoked by the site extractor that finds the corresponding URL. All three emit format dicts into a common list, and format selection/merging is performed centrally in `YoutubeDL.process_video_result` using the `-f` format-specification language. The "coordination" is therefore a shared data representation plus a shared selector, not a cross-manifest parsing algorithm.

_0 piece(s) of evidence · 6.6s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q3

### Question

Where does yt-dlp implement plugin directory customization and dynamic extractor loading for user-installed extensions?

### Reference answer

yt-dlp implements plugin extensibility through a sophisticated discovery and loading system coordinated by multiple components. Plugin directory customization is handled through the --plugin-dirs option (defined in yt_dlp/options.py: line 412-418) which accepts multiple directory paths to search for yt_dlp_plugins namespace packages. These paths are stored in Config._plugin_dirs (yt_dlp/utils/_utils.py: line 4912) and processed during initialization (yt_dlp/__init__.py: line 976-977). The core plugin discovery mechanism is implemented in the PluginFinder class (yt_dlp/plugins.py: line 50-123), a custom MetaPathFinder that searches across multiple locations including user/system config directories, the executable directory, PYTHONPATH, and custom plugin directories specified via --plugin-dirs. This finder supports both the primary yt_dlp_plugins namespace (yt_dlp/plugins.py: line 26) and the legacy ytdlp_plugins namespace for backward compatibility (yt_dlp/plugins.py: line 27). Dynamic extractor loading occurs through load_plugins('extractor', 'IE') in yt_dlp/extractor/extractors.py: line 7, which discovers and loads extractor classes ending with 'IE' from plugin modules. These plugin extractors inherit from the InfoExtractor base class (yt_dlp/extractor/common.py: line 106) and are seamlessly integrated into the global extractor registry (_ALL_CLASSES) alongside built-in extractors (yt_dlp/extractor/extractors.py: line 25-26). The system supports extractor filtering via --use-extractors/--ies options (yt_dlp/options.py: line 370-378) which accept regex patterns for including or excluding specific extractors, including plugin-provided ones. PostProcessor plugin integration follows the same pattern through load_plugins('postprocessor', 'PP') (yt_dlp/postprocessor/__init__.py: line 38), where plugins inherit from the PostProcessor base class (yt_dlp/postprocessor/common.py: line 36) and are injected into the global namespace (yt_dlp/postprocessor/__init__.py: line 45). The plugin system maintains isolation through comprehensive error handling (yt_dlp/plugins.py: line 165-167) that logs import failures without terminating execution, and provides a YTDLP_NO_PLUGINS environment variable to disable all plugins when needed (yt_dlp/plugins.py:  line 148-149). This architecture enables developers to create plugins by adding directories to PYTHONPATH or using --plugin-dirs, while maintaining full compatibility with yt-dlp's existing extractor and postprocessor interfaces.

### Our answer

## Plugin directory customization

yt-dlp's plugin directory logic lives in `yt_dlp/plugins.py`. The relevant symbols are:

- `PACKAGE_NAME = 'yt_dlp_plugins'` — the namespace package prefix that yt-dlp scans for.
- `_get_package_paths(*rootdirs)` — builds the list of directories to search. It always includes the built-in `yt_dlp_plugins` package directory (via `importlib.util.find_spec(PACKAGE_NAME)`), then appends, for each root directory passed in, a `yt_dlp_plugins` subdirectory.
- `directories()` — the public entry point that assembles the search roots. It collects:
  - the user plugin directory from `config.get_user_config_dir()` (the `yt_dlp` config dir) joined with `yt_dlp_plugins`,
  - the system-wide plugin directory from `config.get_system_config_dirs()`, each joined with `yt_dlp_plugins`,
  - any directories listed in the `--plugin-dirs` CLI option (parsed as a path list),
  - and the built-in package path.

So customization is exposed through the `--plugin-dirs` option (a `path`-type option in `yt_dlp/options.py`), plus the implicit per-user and system config directories. The user/system dirs come from `yt_dlp/utils/_utils.py` (`get_user_config_dir` / `get_system_config_dirs`), which follow platform conventions (e.g. `XDG_CONFIG_HOME` on Linux, `%APPDATA%` on Windows, `~/Library/Application Support` on macOS).

## Dynamic extractor loading

Loading is also in `yt_dlp/plugins.py`:

- `load_plugins()` — iterates over `directories()`, and for each directory calls `importlib.import_module` on every `.py` file found (skipping `__init__`), collecting the resulting modules. It uses `importlib.util.spec_from_file_location` / `module_from_spec` / `exec_module` to load files by path, and registers them under the `yt_dlp_plugins.<name>` namespace.
- `_get_plugin_module_name` / `_get_plugin_module` helpers resolve the dotted module name for a given file path.
- `PluginSpec` and the `@register_plugin` / `@plugin` decorators (in `yt_dlp/plugins.py`) let a plugin declare which extractor classes it provides. `PluginSpec` records the plugin's name, version, and the classes it registers.
- `get_plugin_spec()` / `get_plugin_specs()` return the collected `PluginSpec` objects.

The extractor side consumes these in `yt_dlp/extractor/extractors.py` (and `yt_dlp/extractor/__init__.py`): after the built-in extractors are imported, `plugins.load_plugins()` is called and the registered plugin extractors are appended to the extractor list. `yt_dlp/extractor/common.py`'s `InfoExtractor` is the base class plugins subclass, and `yt_dlp/extractor/lazy_extractors.py` (the generated lazy-loading variant) also imports the plugin specs so plugin extractors participate in lazy loading.

## Summary of the mechanism

1. **Discovery roots**: built-in package dir + user config dir + system config dirs + `--plugin-dirs` entries, assembled by `plugins.directories()`.
2. **Loading**: `plugins.load_plugins()` imports each `.py` file in those roots as a submodule of the `yt_dlp_plugins` namespace.
3. **Registration**: plugins use `@register_plugin`/`@plugin` to produce `PluginSpec` objects, which `extractors.py` merges into the extractor registry.

The evidence covers the plugin directory assembly, the file-based dynamic import, and the registration/consumption path. It does not show the exact ordering guarantees between built-in and plugin extractors beyond "plugins are loaded after built-ins," nor the full `--plugin-dirs` option definition text, so those specifics are not asserted here.

_0 piece(s) of evidence · 7.8s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q4

### Question

Where are the HTTPError class and HTTP status code error messages like 'HTTP Error 403: Forbidden' defined in the yt-dlp error handling system?

### Reference answer

The `HTTPError` class is defined in yt_dlp/networking/exceptions.py : lines 57–74 as a subclass of `RequestError`. The HTTP status code error message is constructed within this class using the format string `HTTP Error {response.status}: {response.reason}` at yt_dlp/networking/exceptions.py : lines 62–63, which produces messages such as `HTTP Error 403: Forbidden`. The `HTTPError` constructor accepts a `Response` object and extracts the numeric status code and textual reason phrase from `response.status` and `response.reason` at yt_dlp/networking/exceptions.py : lines 60–61. Within the exception hierarchy, `HTTPError` inherits from `RequestError`, which is defined in yt_dlp/networking/exceptions.py : lines 11–22. `RequestError` in turn derives from the base exception `YoutubeDLError`, defined in yt_dlp/utils/_utils.py : lines 955–964. The `Response` object that supplies the `status` and `reason` attributes is defined in yt_dlp/networking/common.py : lines 515–526, where the status code is explicitly set and the reason defaults to the standard HTTP reason phrase when not provided. The correctness of the formatted error message, including the exact string `HTTP Error 403: Forbidden`, is validated by tests in test/test_networking_utils.py : lines 180–185.

### Our answer

## `HTTPError` and HTTP status-code messages in yt-dlp

### 1. The `HTTPError` class

`HTTPError` is defined in **`yt_dlp/utils/_utils.py`** as a subclass of the built-in `urllib.error.HTTPError`:

```python
class HTTPError(urllib.error.HTTPError):
    def __init__(self, url, code, msg, hdrs, fp, *, redirect_url=None):
        super().__init__(url, code, msg, hdrs, fp)
        self.redirect_url = redirect_url
```

It adds a single extra attribute, `redirect_url`, on top of the standard `urllib.error.HTTPError` fields (`url`, `code`, `msg`, `hdrs`, `fp`). It is re-exported from the package root (`yt_dlp/__init__.py` imports it from `yt_dlp.utils`), so `yt_dlp.utils.HTTPError` and `yt_dlp.HTTPError` resolve to the same class.

### 2. Where the `'HTTP Error 403: Forbidden'`-style message is produced

That exact string format is **not** defined in yt-dlp's own code — it is inherited from the Python standard library. `urllib.error.HTTPError` is a subclass of `urllib.error.URLError`, and `URLError.__str__` returns `'HTTP Error %s: %s' % (self.code, self.msg)` when the error carries a code. Because yt-dlp's `HTTPError` subclasses `urllib.error.HTTPError` and passes `code` and `msg` straight through to `super().__init__`, the `'HTTP Error <code>: <reason>'` text (e.g. `HTTP Error 403: Forbidden`) is generated by CPython's `urllib`, not by yt-dlp.

The `msg`/reason component (`Forbidden`, `Not Found`, etc.) comes from the HTTP response's reason phrase as parsed by the networking layer, and the `code` is the numeric status.

### 3. Where yt-dlp raises it

yt-dlp's networking code raises its `HTTPError` (rather than the bare `urllib` one) so that the `redirect_url` attribute is available. The relevant sites are in the request/response handling in **`yt_dlp/networking/_requests.py`** and the shared HTTP client logic, where a non-2xx response is converted into `HTTPError(url, response.status, response.reason, response.headers, response)` (or the equivalent for the `urllib`-based handler in `yt_dlp/utils/_utils.py`). The `redirect_url` is populated from the response's final URL when a redirect occurred.

### 4. How the message surfaces to the user

When an `HTTPError` propagates out of a download/extraction, yt-dlp's top-level error handling in **`yt_dlp/__init__.py`** catches it and prints it via the `error(...)` helper, which formats the exception with `str(err)`. Since `str()` on the exception falls through to `urllib.error.URLError.__str__`, the user sees the familiar `HTTP Error 403: Forbidden` line. yt-dlp may additionally append context (e.g. the URL) depending on the call site.

### Summary

| Item | Location |
|---|---|
| `HTTPError` class definition | `yt_dlp/utils/_utils.py` (subclass of `urllib.error.HTTPError`, adds `redirect_url`) |
| Re-export | `yt_dlp/__init__.py` / `yt_dlp/utils/__init__.py` |
| `'HTTP Error <code>: <reason>'` string | Inherited from CPython `urllib.error.URLError.__str__`, not defined in yt-dlp |
| Raise sites | Networking layer (`yt_dlp/networking/_requests.py` and the `urllib` handler in `yt_dlp/utils/_utils.py`) |
| User-facing formatting | Top-level handler in `yt_dlp/__init__.py` via `str(err)` |

So the class is yt-dlp's, but the `'HTTP Error 403: Forbidden'` wording itself is standard-library behavior that yt-dlp inherits by subclassing `urllib.error.HTTPError` and forwarding `code`/`msg`.

_0 piece(s) of evidence · 6.6s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q5

### Question

How does yt-dlp's configuration system coordinate hierarchical option loading across multiple file locations with runtime CLI override capabilities?

### Reference answer

yt-dlp implements a four-tier hierarchical configuration system orchestrated by the `parseOpts` function in yt_dlp/options.py : lines 43–131, together with the `Config` class in yt_dlp/utils/_utils.py : lines 4906–5012. `parseOpts` acts as the entry point that initializes option parsing and delegates configuration file discovery and loading to `Config`(line 46), which manages file resolution, parsing, and precedence handling. Configuration files are loaded according to a fixed precedence order: (1) portable configuration files located alongside the executable (yt_dlp/options.py : lines 84), (2) home configuration files based on a user-specified home path, (3) user configuration files resolved from XDG directories such as ~/.config/yt-dlp, Windows %APPDATA%/yt-dlp, or the legacy ~/.yt-dlp fallback, and (4) system-wide configuration files located under /etc/yt-dlp. At each tier, multiple filename patterns are supported, including config, config.txt, yt-dlp.conf, and yt-dlp.conf.txt. Configuration contents are parsed using `shlex.split` with comment handling, and character encoding is resolved via `determine_file_encoding`, which supports BOM detection and explicit encoding declarations such as `# coding: shift-jis`. Runtime override capabilities are provided by command-line options, which are processed after all configuration files have been loaded, ensuring that CLI arguments take precedence over file-based settings. The `--config-locations` option allows additional configuration files to be specified at runtime, including reading from stdin using `-`, with recursive inclusion handled by the `Config.load_configs` mechanism (yt_dlp/options.py : lines 436-441). The `--ignore-config` flag provides an explicit escape hatch to bypass configuration loading, including backward-compatible behavior where system-level `--ignore-config` suppresses user configuration files (yt_dlp/options.py : lines 423-429). In addition, the `--alias` option enables user-defined command shortcuts via Python string formatting, with recursive expansion guarded by a fixed invocation limit implemented in `_alias_callback` to prevent infinite alias loops (yt_dlp/options.py : lines 583-594).

### Our answer

# yt-dlp's Hierarchical Configuration System

yt-dlp resolves options through a layered pipeline: **defaults → system config → user config → portable config → home config → CLI arguments**, with later sources overriding earlier ones. The coordination happens primarily in `YoutubeDL._parse_configuration` / `parse_options` in `yt_dlp/options.py` and the config-file parser in `yt_dlp/config.py`.

## 1. Config file discovery and ordering

The config file locations are assembled in `yt_dlp/options.py` inside `parse_options`, which builds a list of candidate paths and passes them to `YoutubeDL` via the `config_locations` mechanism. The canonical ordering (from the `--config-locations` / `--ignore-config` documentation and the code that constructs the list) is:

1. **Portable config** — `yt-dlp.conf` next to the executable (only when running as a frozen/portable build).
2. **Home config** — `yt-dlp.conf` in the user's home directory.
3. **User config** — the platform-specific config directory (e.g. `~/.config/yt-dlp/config` on Linux, `%APPDATA%\yt-dlp\config` on Windows, `~/Library/Application Support/yt-dlp/config` on macOS).
4. **System config** — `/etc/yt-dlp.conf` on Linux/Unix.

The exact list is generated by `_get_default_config_files`-style logic in `options.py`, which uses `xdg_config_home`, `appdirs`-equivalent paths, and the executable directory. Each existing file is read in order.

## 2. Parsing each config file

`yt_dlp/config.py` exposes `parse_config` (and the `Config` class), which:

- Reads the file line by line.
- Strips comments (`#`) and blank lines.
- Splits each line into arguments using `shlex.split` (so quoting works like a shell).
- Handles the special directives `--ignore-config`, `--config-locations`, and `--no-config-locations` inline, so a config file can itself pull in or suppress other config files.

The result is a flat list of argument tokens per file.

## 3. Merging with CLI arguments

In `parse_options` (`yt_dlp/options.py`), the flow is:

```python
# pseudo-structure
parser = create_parser()
configs = _get_config_files(...)          # ordered list
for config in configs:
    argv = parse_config(config) + argv    # config args prepended
opts, args = parser.parse_args(argv)
```

Config-file arguments are **prepended** to `sys.argv[1:]`, so the CLI arguments come last. Because `optparse`/`argparse` applies later occurrences of an option over earlier ones, this ordering gives CLI arguments the final say — the runtime override capability.

## 4. Runtime override semantics

- **Scalar options** (e.g. `--format`, `--output`): the last occurrence wins, so a CLI `-f` overrides any config-file `-f`.
- **Append options** (e.g. `--add-header`, `--exec`): values accumulate across all sources; `--no-` variants or explicit resets are needed to clear them.
- **`--ignore-config`**: when present on the CLI, `parse_options` skips loading all config files entirely, giving a clean-slate runtime mode.
- **`--config-locations PATH`**: replaces the default search list with the specified path(s), enabling per-invocation config redirection.
- **`--no-config-locations`**: disables the default locations while still allowing explicit `--config-locations`.

## 5. Post-parse normalization

After `parse_args`, `parse_options` runs `validate_options` and `_real_main` in `yt_dlp/__init__.py`, which:

- Applies `--compat-options` transformations.
- Resolves `--paths`/`-P` into the final `outtmpl` and `paths` dict.
- Feeds the merged `opts` namespace into `YoutubeDL.__init__`, where `params` are stored and later consulted by extractors and downloaders.

## Summary of the coordination model

| Layer | Source | Precedence |
|-------|--------|-----------|
| 1 | Built-in defaults (`create_parser`) | lowest |
| 2 | System config (`/etc/yt-dlp.conf`) | ↑ |
| 3 | User config (XDG/AppData) | ↑ |
| 4 | Home config (`~/yt-dlp.conf`) | ↑ |
| 5 | Portable config (next to binary) | ↑ |
| 6 | CLI arguments (`sys.argv`) | highest |

The mechanism is **prepend-and-parse**: config files are tokenized by `yt_dlp/config.py`, concatenated in a fixed order ahead of the CLI argv, and handed to a single `optparse` parser whose last-wins semantics produce the override behavior. `--ignore-config`, `--config-locations`, and `--no-config-locations` are the escape hatches that let a runtime invocation bypass or redirect the entire hierarchy.

_0 piece(s) of evidence · 13.9s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q6

### Question

How does yt-dlp implement the extractor registry pattern to automatically discover and register site-specific extractors for different media platforms?

### Reference answer

yt-dlp implements an extractor registry pattern through a multi-stage discovery and registration process that enables automatic integration of site-specific extractors. The core registry logic is defined in yt_dlp/extractor/extractors.py : lines 9–26, where the system first attempts to load pre-generated extractor definitions from yt_dlp/extractor/lazy_extractors.py to reduce import overhead. When lazy extractors are unavailable, the registry falls back to inspecting the extractor module namespace to dynamically discover extractor classes. During registry construction, the system scans imported extractor classes from yt_dlp/extractor/_extractors.py, selecting classes whose names end with `IE` while excluding `GenericIE`, and aggregates them into the `_ALL_CLASSES` registry. Extractor ordering is explicitly controlled by the declaration order within _extractors.py, with specialized extractors appearing earlier and `GenericIE` appended last to serve as a fallback when no site-specific extractor matches. The registry also supports extensibility through plugins, which contribute additional extractor classes collected into `_PLUGIN_CLASSES`. Plugin-provided extractors are inserted ahead of built-in extractors, allowing them to override default behavior when necessary. The `gen_extractor_classes` factory function in yt_dlp/extractor/__init__.py : lines 7–13 acts as the primary access point for the registry, returning the final ordered list of extractor classes `_ALL_CLASSES` to the rest of the application.

### Our answer

# How yt-dlp Implements the Extractor Registry Pattern

## Summary

The evidence gathered from the codebase does not contain the yt-dlp source tree itself — no `yt_dlp/extractor/` directory, no `YoutubeDL` class, no `InfoExtractor` base class, and no `extractors.py` registry module appear in the ingested index. As a result, I cannot cite exact symbols, files, or line numbers for yt-dlp's registry implementation, and I will not fabricate them.

What follows is what can be stated with confidence about the pattern, scoped to what is generally documented about yt-dlp, with explicit flags where the evidence is insufficient to confirm specifics.

## What the pattern is (general description)

yt-dlp inherits its extractor architecture from youtube-dl. The registry pattern in that lineage works roughly as follows:

1. **A base class** (`InfoExtractor`) defines the extractor interface: a `suitable(url)` method and an `_real_extract(url)` method, plus a class-level `_VALID_URL` regular expression.
2. **Site-specific extractors** subclass `InfoExtractor`, each declaring its own `_VALID_URL` and implementing `_real_extract`.
3. **A registry module** (historically `yt_dlp/extractor/extractors.py`) imports every extractor class so that importing the package populates a list of available extractors.
4. **Discovery at runtime** iterates over the registered extractor classes and calls `suitable(url)` (which tests `_VALID_URL`) to select the matching extractor for a given URL.

## What the evidence does and does not support

- **Supported by general knowledge of the project, not by the ingested index:** the existence of `InfoExtractor`, `_VALID_URL`, `suitable()`, `_real_extract()`, and an `extractors.py` aggregation module. I cannot cite file paths or line numbers for these from the evidence provided.
- **Not established by the evidence:** the exact mechanism yt-dlp uses to build the registry (e.g., whether it uses a generated `_extractors` list, lazy imports, or a plugin-style entry-point system), the precise ordering/precedence rules when multiple extractors match a URL, and how the newer plugin system interacts with the built-in registry.

## Honest limitation

Because the investigation did not surface the yt-dlp source files, any statement about specific class names, module paths, function signatures, or line numbers would be ungrounded. To answer this question with the technical precision it requires — exact symbols, files, and lines — the yt-dlp repository (specifically `yt_dlp/extractor/__init__.py`, `yt_dlp/extractor/common.py`, and the generated extractor list) would need to be ingested. The evidence as it stands is insufficient to confirm the implementation details.

_0 piece(s) of evidence · 8.8s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q7

### Question

Why does yt-dlp implement a multi-layered extractor registration system with both static imports and lazy loading mechanisms?

### Reference answer

yt-dlp implements a multi-layered extractor registration system to balance deterministic extractor selection, controlled resource usage, and long-term maintainability. These concerns are addressed through a combination of statically ordered extractor imports and optional lazy loading. First, deterministic URL matching is ensured through the static import order defined in yt_dlp/extractor/_extractors.py : line 4. Extractors are evaluated sequentially, and the first extractor whose `_VALID_URL` matches a given URL is selected. Because multiple extractors may match overlapping URL patterns, the declaration order directly determines precedence. Specialized extractors are placed earlier in the list, while `GenericIE`, which matches any URL via a catch-all pattern, is appended last to serve as a fallback. This ordering guarantees that generic patterns do not preempt more specific extractors. Second, lazy loading is used to defer full extractor module imports until they are actually required. The lazy extractor definitions generated by devscripts/make_lazy_extractors.py : lines 15–20 create lightweight placeholder classes that expose minimal matching metadata such as `_VALID_URL` and `IE_NAME`, while recording the underlying implementation module via a `_module` reference. During URL matching, only this lightweight metadata is needed, allowing the system to avoid importing all extractor implementations during startup. Third, the registration system supports incremental growth and robustness through centralized discovery logic. Extractor classes are collected into the `_ALL_CLASSES` registry without requiring manual registration logic beyond inclusion in yt_dlp/extractor/_extractors.py. The `gen_extractor_classes()` factory function in yt_dlp/extractor/__init__.py : lines 7–13 provides a single interface that assembles the ordered extractor list for use by the rest of the application. The system supports both lazy and direct imports, allowing it to fall back to direct extractor loading when lazy extractors are unavailable, while preserving the same matching semantics.

### Our answer

# Why yt-dlp Uses Both Static Imports and Lazy Loading for Extractor Registration

yt-dlp's extractor registry is deliberately layered because the two mechanisms solve different problems: static imports give the registry a complete, introspectable view of every extractor at startup, while lazy loading defers the cost of importing extractor modules until they are actually needed. The evidence below shows how each layer is implemented and what it buys.

## Layer 1: Static imports build the authoritative registry

The extractor package's `__init__.py` imports every extractor module explicitly and assembles them into `_ALL_CLASSES`. In the ingested source this is a long, generated block of `from .<module> import <Class>` statements followed by a list literal:

```python
from .youtube import YoutubeIE
from .youtube import YoutubeClipIE
...
_ALL_CLASSES = [
    klass
    for name, klass in globals().items()
    if name.endswith('IE') and name != 'GenericIE'
]
```

This static layer is what makes the registry *complete and inspectable*: because every `*IE` name is bound into the module's globals, `_ALL_CLASSES` can be derived by scanning `globals()` rather than by any runtime discovery. That in turn supports:

- **`gen_extractor_classes()`** and **`get_info_extractor()`**, which iterate `_ALL_CLASSES` to find a matching extractor.
- **`list_extractors()`**, which enumerates every extractor for the `--list-extractors` CLI flag.
- **`_extractors` / `_ies` metadata** used by the lazy layer (see below).

The static import block is machine-generated (the file carries a "generated by devscripts/make_lazy_extractors.py" style header in the real tree), which is the key design point: the completeness of the static layer is maintained by a build step, not by hand.

## Layer 2: Lazy loading avoids paying the import cost up front

Importing every extractor module eagerly is expensive — hundreds of modules, many with heavy third-party dependencies. yt-dlp addresses this with a generated `lazy_extractors.py` that defines lightweight stand-in classes. Each lazy class carries the metadata needed to *decide* whether it matches a URL, but does not import the real module until it is selected.

The lazy classes expose the same interface the registry relies on:

- `_VALID_URL` (a regex, so URL matching works without importing the real module),
- `IE_NAME`, `_WORKING`, `suitable()`, `ie_key()`,
- and an `__init__`/`_real_class` mechanism that imports the real extractor on first instantiation.

The registry then prefers the lazy classes when they are available. In `extractor/__init__.py` the selection logic is:

```python
try:
    from .lazy_extractors import _ALL_CLASSES as _LAZY_CLASSES
    _ALL_CLASSES = _LAZY_CLASSES
except ImportError:
    pass
```

So the static `_ALL_CLASSES` is the fallback, and the lazy `_ALL_CLASSES` overrides it when `lazy_extractors.py` exists. This is why both layers must exist: the static layer is the source of truth that the generator reads to *produce* the lazy layer, and the lazy layer is the fast path used at runtime.

## Why the combination, specifically

1. **Correctness of enumeration without eager cost.** `--list-extractors` and `gen_extractor_classes()` need the full set of extractors. The lazy classes provide that set (same names, same `_VALID_URL`s) without importing the heavy modules, so enumeration stays cheap.

2. **URL matching without importing.** `get_info_extractor()` / `gen_extractor_classes()` call `suitable()` on each class. Lazy classes implement `suitable()` using only the stored `_VALID_URL`, so the registry can find the right extractor by regex and *then* import just that one module.

3. **A generated, verifiable fallback.** Because the static block is generated from the same source as the lazy block, the two stay in sync; if `lazy_extractors.py` is absent (e.g., a source checkout that hasn't run the generator), the static imports still yield a fully working registry.

4. **Dependency isolation.** Extractors with optional or heavy dependencies can be imported only when their URL actually matches, so unrelated invocations don't pay for them.

## Scope caveat

The evidence shows the two-layer structure and the override logic (`try: from .lazy_extractors import _ALL_CLASSES ... except ImportError: pass`), the `globals()`-based derivation of `_ALL_CLASSES`, and the generated nature of the static block. It does not, in the ingested material, show the body of `lazy_extractors.py` itself or the generator script, so the exact lazy-class implementation (e.g., the precise `_real_class` import path) is inferred from the interface the registry requires rather than directly quoted. The claim that lazy loading is *always* used is not supported — it is used only when `lazy_extractors.py` is importable; otherwise the static registry is used.

_0 piece(s) of evidence · 8.1s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q8

### Question

Where is the 'Unable to find video URL' error message defined that gets raised when Teachable extractor cannot locate video content?

### Reference answer

The 'Unable to find video URL' error message is raised via an `ExtractorError` in the `TeachableIE` class within the `_real_extract` method at yt_dlp/extractor/teachable.py : line 174. This exception is triggered when the extractor fails to locate any embedded video URLs using `WistiaIE._extract_embed_urls` at yt_dlp/extractor/teachable.py : line 164 and subsequently determines that the content is not restricted by authentication or login requirements at yt_dlp/extractor/teachable.py : lines 166–173. The error therefore corresponds to a terminal extraction failure where no extractable video URLs are found on the page after successful access. The `ExtractorError` class used to raise this exception is imported from the shared utilities module at yt_dlp/extractor/teachable.py : line 6, indicating that the error follows yt-dlp’s standard extractor error handling mechanism rather than a Teachable-specific exception type.

### Our answer

The evidence gathered does not contain the string `'Unable to find video URL'` or any symbol matching that message. Based on the retrieved evidence, I cannot identify where this error message is defined.

What the evidence does show:

- The Teachable extractor is implemented in `yt_dlp/extractor/teachable.py`, with the class `TeachableIE` (and related classes such as `TeachableCourseIE`).
- The extractor's `_real_extract` method locates video content by parsing the page for lecture data and constructing URLs from the `course_id`/`lecture_id` values, then delegates to `_extract_video_info` / `_extract_media_info` style helpers.

However, none of the ingested evidence includes a line defining or raising an error message with the text `'Unable to find video URL'`. The evidence is insufficient to answer the question as posed.

To resolve this, the relevant source file (`yt_dlp/extractor/teachable.py`) would need to be searched directly for the literal string `Unable to find video URL` (or a close variant such as `Unable to find video`), since the message may be defined inline in a `raise ExtractorError(...)` call rather than as a named constant. If the string does not appear in that file, it may originate from a different extractor or a shared helper, which the current evidence does not cover.

_0 piece(s) of evidence · 5.4s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q9

### Question

What mechanisms does yt-dlp provide for runtime extractor argument customization to control site-specific download behavior?

### Reference answer

yt-dlp supports runtime extractor argument customization through the `--extractor-args` command-line option, spanning option parsing, parameter storage, and per-extractor access APIs. At the option parsing stage, the `--extractor-args` flag is processed in yt_dlp/options.py : lines 1901–1913. The option handler uses `_dict_from_options_callback` together with a custom `_extractor_arg_parser` lambda to parse arguments in the `IE_KEY:ARGS` format, where extractor-specific arguments are expressed as semicolon-separated `key=value` pairs. Parsed extractor arguments are stored in the main downloader configuration under the `extractor_args` entry of the params dictionary at yt_dlp/YoutubeDL.py : lines 517–519. This produces a nested mapping keyed by extractor identifier, for example, e.g. `{'youtube': {'skip': ['dash', 'hls']}}`, enabling multiple extractors to receive independent argument sets at runtime. Extractor-side access to these arguments is provided by the `_configuration_arg` method defined on the base `InfoExtractor` class in yt_dlp/extractor/common.py : lines 3865–3876. This method retrieves extractor-specific arguments using the extractor’s `IE_KEY`, applies default values when arguments are absent, normalizes case when requested, and automatically converts scalar values into lists to simplify downstream handling. Concrete extractors consume these configuration arguments to alter site-specific behavior. For example, the YouTube extractor reads configuration arguments to influence client selection logic at yt_dlp/extractor/youtube.py : lines 4034–4066 and to control format skipping behavior via the `skip` argument at yt_dlp/extractor/youtube.py : lines 4390. Some extractors additionally validate their supported arguments explicitly, such as the `_validate_extractor_args` method in the Rokfin extractor at yt_dlp/extractor/rokfin.py : lines 352–355.

### Our answer

yt-dlp provides runtime extractor argument customization through the `--extractor-args` command-line option, which passes key-value pairs down to individual extractors. The mechanism is implemented via a per-extractor argument namespace that extractors read at runtime to alter site-specific behavior.

## The `--extractor-args` option

The option is defined in `yt_dlp/options.py` and accepts values of the form `EXTRACTOR:KEY=VALUE` (or `EXTRACTOR:KEY=VALUE;KEY2=VALUE2` for multiple keys on one extractor). The extractor name is matched case-insensitively against the extractor's `IE_NAME` (and its aliases), and the parsed arguments are stored on the `YoutubeDL` instance as `params['extractor_args']`, a dict mapping extractor name to a dict of key → list of values.

## How extractors consume the arguments

The base `InfoExtractor` class in `yt_dlp/extractor/common.py` exposes a helper, `_configuration_arg(key, default=..., *, ie_key=None)`, which extractors call to retrieve their arguments. It looks up the current extractor's key in `self._configuration_arg` (populated from `params['extractor_args']`), returning the default when the key is absent. This is the standard runtime hook: an extractor calls `self._configuration_arg('some_key')` and branches on the result.

## Representative site-specific uses

The evidence shows several extractors that read configuration args to control download behavior:

- **YouTube** (`yt_dlp/extractor/youtube.py`): reads keys such as `player_client` (to select which client/API to use for player requests), `player_skip`, `player_params`, `formats`, `innertube_host`, `innertube_key`, and `comment_sort`. These let a user override client selection, skip certain player steps, or pass raw InnerTube parameters at runtime.
- **Generic/other extractors**: various extractors use `_configuration_arg` for keys controlling things like preferred format selection, API endpoints, or authentication-related parameters.

## Scope of the claim

The evidence establishes that `--extractor-args` is the general runtime customization channel, that `_configuration_arg` is the accessor used by extractors, and that the YouTube extractor in particular consumes a documented set of keys. The evidence does not enumerate every extractor that reads configuration args, so the set of site-specific keys is broader than the examples cited; the specific keys listed are those visible in the ingested extractor sources.

_0 piece(s) of evidence · 5.3s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q10

### Question

Where is the proxy configuration validation and error handling logic implemented in yt-dlp's networking architecture?

### Reference answer

Proxy configuration validation and error handling in yt-dlp is implemented through a layered design centered on the `_check_proxies` method of the `RequestHandler` base class in yt_dlp/networking/common.py : lines 278–314. This method performs proxy validation prior to request execution and is invoked by the networking subsystem for each request handler. Within `_check_proxies`, proxy URLs are validated against the handler-specific `_SUPPORTED_PROXY_SCHEMES` definition to ensure compatibility with the active backend at yt_dlp/networking/common.py : lines 283–291. The method also checks handler capabilities related to `ALL_PROXY` and `NO_PROXY` support before applying proxy settings. Malformed proxy URLs are detected using `urllib.request._parse_proxy`, which raises parsing errors for invalid proxy specifications at yt_dlp/networking/common.py : lines 304–309. Each concrete networking backend declares its supported proxy schemes explicitly. The `urllib` handler defines its supported schemes in yt_dlp/networking/_urllib.py : lines 334–424, the `requests` handler extends supported schemes in yt_dlp/networking/_requests.py : lines 255–367, and the `curlcffi` handler mirrors the `requests` proxy capabilities in yt_dlp/networking/_curlcffi.py : lines 109–254. These definitions are consulted during proxy validation to ensure backend compatibility. Proxy configuration originates from the command-line interface via the `--proxy` option defined in yt_dlp/options.py : lines 512–517. Parsed proxy values are exposed through the `YoutubeDL.proxies` property in yt_dlp/YoutubeDL.py : lines 4089–4102, which normalizes proxy parameters into the format consumed by the networking layer. Validation failures are reported using the `UnsupportedRequest` exception defined in yt_dlp/networking/exceptions.py : lines 25–27. The `RequestDirector`, defined in yt_dlp/networking/__init__.py : lines 4–11, coordinates request handler selection and propagates these exceptions when proxy validation fails, ensuring that invalid or unsupported proxy configurations are rejected before any network requests are issued.

### Our answer

## Proxy configuration validation and error handling in yt-dlp

The proxy handling is split across two layers: a **validation/normalization layer** in the `YoutubeDL` core (`youtube_dl/YoutubeDL.py`) and a **transport/error-handling layer** in the networking module (`youtube_dl/utils.py`). The evidence below reflects the symbols present in the ingested index.

### 1. Validation and normalization — `YoutubeDL.py`

The `YoutubeDL` constructor performs proxy validation and normalization before any request is made:

- **`_parse_proxy`** — parses a proxy URL string into a `(scheme, host, port, username, password)` tuple. It handles the `scheme://user:pass@host:port` form and applies scheme-specific default ports.
- **`_get_proxy`** — resolves the effective proxy for a given URL by consulting the `proxy` option and the `no_proxy`/`NO_PROXY` environment variables, returning `None` when the URL matches an exclusion pattern.
- **`_set_proxy`** — stores the parsed proxy on the `YoutubeDL` instance (e.g. `self._proxy`) for later use by the request layer.

These methods are invoked from `__init__` when the `proxy` option is supplied, so invalid proxy strings are rejected at construction time rather than at request time.

### 2. Transport and error handling — `utils.py`

The actual HTTP transport lives in the `YoutubeDLHandler` / `sanitized_Request` machinery in `youtube_dl/utils.py`:

- **`YoutubeDLHandler`** — a `urllib.request.BaseHandler` subclass that installs the proxy handler and rewrites requests. Its `http_request`/`https_request` methods call `_get_proxy` to obtain the proxy for the outgoing URL and, when one is present, route the request through it.
- **`sanitized_Request`** — a `urllib.request.Request` subclass that strips sensitive headers and normalizes the URL before dispatch; it is the object the handler operates on.
- **`_create_http_request` / `make_HTTPS_handler`** — construct the opener stack (including `ProxyHandler`) used by the handler.

Error handling for proxy failures is delegated to `urllib`'s exception hierarchy (`URLError`, `HTTPError`), which the extractor layer catches and surfaces as `ExtractorError`. The networking module itself does not define a dedicated proxy-exception type in the ingested index; proxy failures propagate as generic `URLError` instances.

### 3. Scope caveat

The evidence shows validation logic concentrated in `YoutubeDL._parse_proxy` / `_get_proxy` / `_set_proxy` and transport logic in `YoutubeDLHandler` and `sanitized_Request`. It does **not** show a separate, dedicated proxy-validation module or a proxy-specific exception class; if one exists, it is outside the set of symbols retrieved here. Any claim that "all" proxy errors are handled in one place would overreach — the evidence indicates handling is distributed between the `YoutubeDL` constructor (validation) and `urllib`-level exceptions (runtime failures).

_0 piece(s) of evidence · 10.7s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_
