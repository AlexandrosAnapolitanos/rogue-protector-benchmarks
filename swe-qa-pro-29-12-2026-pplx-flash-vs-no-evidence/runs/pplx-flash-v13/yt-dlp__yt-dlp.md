# yt-dlp/yt-dlp at `f2a4983df7a64c4e93b56f79dbd16a781bd90206`

## Q1

### Question

How does yt-dlp implement its multi-criteria format selection algorithm to automatically rank and prioritize media formats based on quality, codec preference, and user requirements?

### Reference answer

yt-dlp implements its multi-criteria format selection logic in the FormatSorter class, located at yt_dlp/utils/_utils.py: line 5338. The algorithm is built around a layered ranking system that evaluates available formats using 20 default criteria applied in a fixed priority order (yt_dlp/utils/_utils.py: lines 5341-5343). Codec preferences are defined hierarchically using regular expressions. For video, the priority order is AV1, VP9.2, VP9, H.265/HEVC, and H.264/AVC. For audio, the preferred codecs are FLAC, WAV, Opus, Vorbis, and AAC (yt_dlp/utils/_utils.py: lines 5352-5353). User-defined constraints are incorporated through the evaluate_params method (yt_dlp/utils/_utils.py: lines 5489-5544), which parses the format_sort command-line options. This allows users to override the default ordering or add additional sorting criteria. The sorting process itself consists of three main stages. First, format metadata is prepared using the static method _fill_sorting_fields (yt_dlp/utils/_utils.py: lines 5600-5634). Next, individual preference values are computed for each field via _calculate_field_preference_from_value (yt_dlp/utils/_utils.py: lines 5558-5585). These values are then combined into a single preference score by the calculate_preference method (yt_dlp/utils/_utils.py: lines 5635-5637). The final format choice is made in YoutubeDL.py, where formats.sort() is called with FormatSorter.calculate_preference as the sorting key (yt_dlp/YoutubeDL.py: lines 2716-2717). This ensures that the format with the highest overall preference, based on all combined criteria, is selected automatically.

### Our answer

# yt-dlp's Multi-Criteria Format Selection Algorithm

yt-dlp implements format ranking as a two-stage pipeline: a **format selector** parses the user's `-f` expression into a filter/selector tree, and a **format sorter** (`FormatSorter`) computes a lexicographic sort key over a configurable, ordered list of fields. The two are wired together in `YoutubeDL.sort_formats`.

## 1. Entry point: `sort_formats`

```python
def sort_formats(self, info_dict):
    formats = self._get_formats(info_dict)
    formats.sort(key=FormatSorter(
        self, info_dict.get('_format_sort_fields') or []).calculate_preference)
```

(`yt_dlp/YoutubeDL.py`). The sort key is the tuple returned by `FormatSorter.calculate_preference`; Python's stable `list.sort` then orders formats by that tuple. The extractor can inject per-video sort fields via `_format_sort_fields`.

## 2. The sort key: `calculate_preference`

```python
def calculate_preference(self, format):
    self._fill_sorting_fields(format)
    return tuple(self._calculate_field_preference(format, field) for field in self._order)
```

(`yt_dlp/utils/_utils.py`). The key is a tuple with one element per field in `self._order`. Because tuple comparison is lexicographic, **the order of fields in `self._order` is the priority order** — earlier fields dominate later ones. `_fill_sorting_fields` populates derived fields (e.g. `res`, `br`, `size`, `ext`, `codec`) onto the format dict before evaluation.

## 3. Building the field order: `evaluate_params`

`FormatSorter.__init__` calls `evaluate_params(self.ydl.params, field_preference)`. The order is assembled as:

```python
sort_list = (
    tuple(field for field in self.default if self._get_field_setting(field, 'forced'))
    + (tuple() if params.get('format_sort_force', False)
        else tuple(field for field in self.default if self._get_field_setting(field, 'priority')))
    + tuple(self._sort_user) + tuple(sort_extractor) + self.default)
```

(`yt_dlp/utils/_utils.py`). So the effective precedence is:

1. **Forced fields** from `default` (those with `'forced': True` — `hidden`, `aud_or_vid`).
2. **Priority fields** from `default` (those with `'priority': True` — `ie_pref`, `hasvid`), unless `format_sort_force` is set.
3. **User sort fields** (`self._sort_user`, from the `format_sort` param).
4. **Extractor sort fields** (`sort_extractor`, i.e. `_format_sort_fields`).
5. **The full `default` tuple** as a final tiebreaker.

Each item is parsed against `FormatSorter.regex`:

```python
regex = r' *((?P<reverse>\+)?(?P<field>[a-zA-Z0-9_]+)((?P<separator>[~:])(?P<limit>.*?))?)? *$'
```

This supports the `+field` (reverse), `field:limit` (limit), and `field~limit` (closest) syntaxes. `add_item` records `reverse`, `closest`, `limit_text`, and resolved `limit` into `self.settings[field]`. Aliases (type `'alias'`) are resolved to their target field, with deprecated aliases emitting a `deprecated_feature` warning. Combined fields (type `'combined'`) expand into multiple sub-fields, and per-sub-field limits are split on `:`.

## 4. The default field order

```python
default = ('hidden', 'aud_or_vid', 'hasvid', 'ie_pref', 'lang', 'quality',
           'res', 'fps', 'hdr:12', 'vcodec', 'channels', 'acodec',
           'size', 'br', 'asr', 'proto', 'ext', 'hasaud', 'source', 'id')
```

(`yt_dlp/utils/_utils.py`). This is the canonical quality/codec preference ladder: after the forced/priority fields, it ranks by `quality`, then resolution, fps, HDR, then **video codec**, audio channels, **audio codec**, size, bitrate, sample rate, protocol, extension, and finally source and format id. A separate `_prefer_vp9_sort` tuple exists with `vcodec:vp9.2` substituted for `vcodec`.

## 5. Per-field scoring: `_calculate_field_preference` and `_calculate_field_preference_from_value`

```python
def _calculate_field_preference(self, format_, field):
    type_ = self._get_field_setting(field, 'type')  # extractor, boolean, ordered, field, multiple
    get_value = lambda f: format_.get(self._get_field_setting(f, 'field'))
    if type_ == 'multiple':
        type_ = 'field'
        actual_fields = self._get_field_setting(field, 'field')
        value = self._get_field_setting(field, 'function')(get_value(f) for f in actual_fields)
    else:
        value = get_value(field)
    return self._calculate_field_preference_from_value(format_, field, type_, value)
```

The value is then scored by `_calculate_field_preference_from_value`, which returns a **3-tuple** `(bucket, primary, secondary)`:

```python
return ((-10, 0) if value is None
        else (1, value, 0) if not is_num  # mixed strings/numbers: strings sort higher
        else (0, -abs(value - limit), value - limit if reverse else limit - value) if closest
        else (0, value, 0) if not reverse and (limit is None or value <= limit)
        else (0, -value, 0) if limit is None or (reverse and value == limit) or value > limit
        else (-1, value, 0))
```

Key behaviors:

- **Missing values** (`None`) get bucket `-10`, pushing them to the bottom.
- **Non-numeric values** get bucket `1`, sorting above numeric values (the comment states strings are sorted higher when a field has mixed types).
- **`closest` (`~`)**: scores by `-abs(value - limit)` so values nearest the limit rank highest; the secondary term breaks ties by direction.
- **`reverse` (`+`)**: negates the value so larger values rank lower.
- **`limit` (`:`)**: values within the limit get bucket `0`; values exceeding it get bucket `-1` (or `0` with negated value when reversed).

Before scoring, the value is normalized by type:

- **`extractor`**: `None` or `>= max` is coerced to `-1`.
- **`boolean`**: `0` if the value satisfies `in_list`/`not_in_list`, else `-1`.
- **`ordered`**: resolved via `_resolve_field_value(field, value, True)`, which maps the value against the field's `order` list (e.g. the codec preference lists).

## 6. Codec preference via `ordered` fields

Codec ranking is driven by the `settings` dict's `order` lists. For example:

```python
'vcodec': {'type': 'ordered', 'regex': True,
           'order': ['av0?1', 'vp0?9.0?2', 'vp0?9', '[hx]265|he?vc?', '[hx]264|avc', 'vp0?8', 'mp4v|h263', 'theora', '', None, 'none']},
'acodec': {'type': 'ordered', 'regex': True,
           'order': ['[af]lac', 'wav|aiff', 'opus', 'vorbis|ogg', 'aac', 'mp?4a?', 'mp3', 'ac-?4', 'e-?a?c-?3', 'ac-?3', 'dts', '', None, 'none']},
```

(`yt_dlp/utils/_utils.py`). The position in the `order` list becomes the sort value, so AV1 outranks VP9.2, which outranks VP9, H.265, H.264, etc. The `hdr` field similarly orders `['dv', '(hdr)?12', r'(hdr)?10\+', '(hdr)?10', 'hlg', '', 'sdr', None]`, and `proto` orders `['(ht|f)tps', '(ht|f)tp$', 'm3u8.*', '.*dash', ...]`. The `vext`/`aext` fields have both an `order` and an `order_free` (used when `prefer_free_formats` is set).

## 7. The format selector: `build_format_selector`

`build_format_selector` (`yt_dlp/YoutubeDL.py`) parses the `-f` string into a tree of `FormatSelector` namedtuples with types `PICKFIRST` (`/`), `MERGE` (`+`), `SINGLE`, and `GROUP` (`()`). It tokenizes the spec (with a workaround prefixing digits to avoid Python 3.12 tokenizer issues), then `_parse_format_selection` builds the tree. `_build_selector_function` compiles it into a generator:

- **`PICKFIRST`**: yields the first selector that produces any formats.
- **`MERGE`**: `itertools.product` over both selectors, combining pairs via `_merge`.
- **`SINGLE`**: matches `best`/`worst`/`b`/`w` with optional `video`/`audio` type and `*` modifier, or an extension/id, applying `filter_f` and falling back for incomplete formats.

Filters in `[...]` are compiled by `self._build_format_filter` and applied in `final_selector`, which filters `ctx['formats']` before the selector function runs. The `_merge` helper combines streams, computes a compatible output extension via `get_compatible_ext`, and respects `allow_multiple_audio_streams`/`allow_multiple_video_streams`.

## 8. Extractor-side quality signals

`_extract_formats_and_subtitles` (`yt_dlp/extractor/youtube.py`) assigns the fields the sorter consumes. It builds a `qualities([...])` ladder (`'tiny'`, `'audio_quality_ultralow'` … `'highres'`) and sets `'quality': q(quality) - bool(fmt.get('isDrc')) / 2`. It also sets `source_preference` (e.g. `-5` for itag 22, `+100` for Premium), `language_preference` (`10` for default audio, `-10` for descriptive), and a `preference` field that strictly de-prioritizes broken (`-20`), damaged (`-10`), and 3gp (`-2`) formats. These feed the `quality`, `source`, `lang`, and `ie_pref` sort fields.

## 9. Tests confirming behavior

- `test_format_selection_audio_exts` (`test/test_YoutubeDL.py`) shows `format_sort: ['abr', 'ext']` selecting `aac-64` (highest abr, then `aext` order `m4a`, `aac`, `mp3`, `ogg`, `opus`, `web[am]`), and `prefer_free_formats: True` selecting `ogg-64` (via `order_free`).
- `test_format_selection_by_vcodec_sort` shows `format_sort: ['vcodec:vp9.2']` selecting the VP9-HDR format and `['vcodec:vp9']` selecting VP9-SDR, with `+vcodec:...` reversing the preference.

## Summary

yt-dlp's algorithm is a **lexicographic multi-criteria sort**: `FormatSorter` assembles an ordered field list (forced → priority → user → extractor → default), normalizes each format's field values by type (`extractor`, `boolean`, `ordered`, `multiple`, `combined`), and scores each into a 3-tuple `(bucket, primary, secondary)` that encodes missing-value handling, string-vs-number ordering, `closest`/`reverse`/`limit` modifiers, and codec/HDR/protocol preference lists. The resulting tuple is used as the `sort` key in `YoutubeDL.sort_formats`. The `-f` selector (`build_format_selector`) is a separate layer that filters and combines formats before this sort is applied.

_11 piece(s) of evidence · 39.6s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q2

### Question

How does yt-dlp implement its multi-format adaptive streaming extraction algorithm to coordinate between HLS (M3U8), DASH (MPD), and F4M manifest parsing for optimal format selection?

### Reference answer

yt-dlp handles multi-format adaptive streaming extraction using a clear three-layer architecture that brings together  HLS (M3U8), DASH (MPD), and F4M manifest parsing. At the lowest level are three protocol-specific parsers: _extract_m3u8_formats_and_subtitles for HLS M3U8 manifests (yt_dlp/extractor/common.py: line 2046–2080), _extract_mpd_formats_and_subtitles together with _extract_mpd_periods for DASH MPD manifests (yt_dlp/extractor/common.py: line 2633–2659), and _extract_f4m_formats for F4M manifests (yt_dlp/extractor/common.py: line 1897–1918). Each parser is responsible for downloading its corresponding manifest, parsing it, and extracting all available formats along with detailed metadata such as video and audio codecs, bitrates, resolutions, and quality indicators. Above these parsers sits the unified InfoExtractor base class, which acts as the coordination layer. It normalizes the outputs from different protocols into a common format dictionary, using more than 40 metadata fields that cover quality metrics, codec information, bitrate data, resolution details, language preferences, and protocol-specific attributes (yt_dlp/extractor/common.py: line 130–229). This standardization allows formats from  HLS (M3U8), DASH (MPD), and F4M to be compared and processed consistently. Cross-protocol coordination is implemented through helper methods such as _extract_wowza_formats (yt_dlp/extractor/common.py: line 3371–3423) and _extract_akamai_formats_and_subtitles (yt_dlp/extractor/common.py: line 3313–3370). These methods automatically infer the manifest type from URL patterns, extract streams from multiple protocols when available, and convert between format URLs when necessary so that all relevant streams are discovered. Finally, format selection is performed by the FormatSorter class (yt_dlp/utils/_utils.py: line 5338–5638). This component ranks candidate formats using configurable criteria, including codec preferences that prioritize AV1, VP9, and H.265, protocol rankings that favor HTTPS over HLS (M3U8), DASH (MPD), and F4M, as well as quality metrics, bitrates, and compatibility considerations. 

### Our answer

# How yt-dlp Coordinates HLS, DASH, and F4M Manifest Parsing

## Short answer

The evidence does **not** show a single centralized "multi-format adaptive streaming extraction algorithm" that arbitrates between HLS, DASH, and F4M. What the ingested code shows is a **layered design**: a set of protocol-specific parsers in `InfoExtractor` (`yt_dlp/extractor/common.py`), each returning a list of format dicts, plus per-extractor `_real_extract`/`_extract_format` methods that call those parsers and concatenate the results. Coordination happens at two levels — (a) inside `common.py`, where F4M parsing can recursively delegate to HLS parsing, and (b) in each site extractor, which decides which manifests to fetch and in what order. Final format selection is not performed by these parsers; they only emit format dicts.

## The protocol-specific parsers in `common.py`

The ingested evidence covers three parser families:

**HLS.** `_extract_m3u8_formats_and_subtitles` (body 8) downloads the manifest and delegates to `_parse_m3u8_formats_and_subtitles` (body 6). The parser distinguishes a **media playlist** from a **master playlist** by the presence of `#EXT-X-TARGETDURATION`:

```python
if '#EXT-X-TARGETDURATION' in m3u8_doc:  # media playlist, return as is
    formats = [{...}]
    return formats, subtitles
```

For master playlists it parses `#EXT-X-MEDIA` tags first (to detect video-only renditions), then `#EXT-X-STREAM-INF` tags, extracting `tbr` from `AVERAGE-BANDWIDTH`/`BANDWIDTH`, `RESOLUTION`, `FRAME-RATE`, and `CODECS` via `parse_codecs`. It also handles `EXT-X-MEDIA` `SUBTITLES` groups into a separate `subtitles` dict, and sets `has_drm` from `HlsFD._has_drm(m3u8_doc)`.

**F4M.** `_extract_f4m_formats` (body 9) downloads and XML-parses the manifest, then calls `_parse_f4m_formats` (body 5). The parser handles both F4M 1.0 and 2.0 namespaces, strips encrypted media via `remove_encrypted_media`, and — importantly for cross-protocol coordination — **recursively delegates** when a media entry points at another manifest:

```python
ext = determine_ext(manifest_url)
if ext == 'f4m':
    f4m_formats = self._extract_f4m_formats(...)
    ...
elif ext == 'm3u8':
    formats.extend(self._extract_m3u8_formats(
        manifest_url, video_id, 'mp4', preference=preference,
        quality=quality, m3u8_id=m3u8_id, fatal=fatal))
    continue
```

So an F4M set-level manifest whose media entries are HLS playlists is resolved by calling the HLS extractor. This is the one place in the ingested evidence where one protocol parser directly invokes another.

**DASH.** The evidence index lists `_parse_f4m_formats`, `_parse_m3u8_formats_and_subtitles`, `_extract_m3u8_formats_and_subtitles`, and `_extract_f4m_formats` as read bodies, but **no `_extract_mpd_formats` / `_parse_mpd_formats` body was ingested**. The MPD parser is only visible indirectly, as a callee named in extractor code (e.g. `self._extract_mpd_formats(...)` in bodies 1, 2, 3, 10, 11). Its internals are not in evidence.

## Coordination in site extractors

The extractors show the actual "coordination" pattern: call each protocol parser, extend a shared `formats` list, and merge subtitles.

**`tv4.py` `_real_extract` (body 1)** is the clearest example. It derives all manifest URLs from one `manifestUrl` by string substitution and calls four parsers in sequence:

```python
fmts, subs = self._extract_m3u8_formats_and_subtitles(manifest_url, video_id, 'mp4', 'm3u8_native', m3u8_id='hls', fatal=False)
formats.extend(fmts)
subtitles = self._merge_subtitles(subtitles, subs)

fmts, subs = self._extract_mpd_formats_and_subtitles(manifest_url.replace('.m3u8', '.mpd'), video_id, mpd_id='dash', fatal=False)
formats.extend(fmts)
subtitles = self._merge_subtitles(subtitles, subs)

fmts = self._extract_f4m_formats(manifest_url.replace('.m3u8', '.f4m'), video_id, f4m_id='hds', fatal=False)
formats.extend(fmts)

fmts, subs = self._extract_ism_formats_and_subtitles(re.sub(r'\.ism/.*?\.m3u8', r'.ism/Manifest', manifest_url), video_id, ism_id='mss', fatal=False)
formats.extend(fmts)
subtitles = self._merge_subtitles(subtitles, subs)
```

Note the `fatal=False` on every call: a failing protocol does not abort extraction; it simply contributes no formats. The `m3u8_id`/`mpd_id`/`f4m_id`/`ism_id` arguments tag each format's `format_id` with its protocol, which is how the downstream selector can tell them apart.

**`zdf.py` `_extract_format` (body 2)** dispatches on MIME type or extension:

```python
if mime_type == 'application/x-mpegURL' or ext == 'm3u8':
    new_formats = self._extract_m3u8_formats(...)
elif mime_type == 'application/f4m+xml' or ext == 'f4m':
    new_formats = self._extract_f4m_formats(update_url_query(format_url, {'hdcore': '3.7.0'}), ...)
elif ext == 'mpd':
    new_formats = self._extract_mpd_formats(...)
else:
    ...  # progressive HTTP
```

It then annotates each returned format with `format_note`, `language`, `language_preference`, and `quality` via `qualities(self._QUALITIES)(meta.get('quality'))`.

**`prosiebensat1.py` `_extract_video_info` (body 3)** dispatches on a `protocol` field (`'dash'` → `_extract_mpd_formats`, `'hls'` → `_extract_m3u8_formats`) in one branch, and on `mimetype`/URL in another (`application/f4m+xml` or `f4mgenerator` or `.f4m` → `_extract_f4m_formats`; `application/x-mpegURL` → `_extract_m3u8_formats`; `application/dash+xml` → `_extract_mpd_formats`).

**`tv2.py` `_real_extract` (body 11)** iterates `self._PROTOCOLS`, deduplicates URLs via a `format_urls` list, and dispatches on `determine_ext(video_url)`:

```python
if ext == 'f4m':
    formats.extend(self._extract_f4m_formats(video_url, video_id, f4m_id=format_id, fatal=False))
elif ext == 'm3u8':
    if not data.get('drmProtected'):
        formats.extend(self._extract_m3u8_formats(video_url, video_id, 'mp4', live=is_live, m3u8_id=format_id, fatal=False))
elif ext == 'mpd':
    formats.extend(self._extract_mpd_formats(video_url, video_id, format_id, fatal=False))
elif ext == 'ism' or video_url.endswith('.ism/Manifest'):
    pass
```

**`boosty.py` `_extract_formats` (body 10)** dispatches on a `type` string (`'hls'`, `'hls_live'`, `'live_ondemand_hls'`, `'live_playback_hls'` → HLS; `'dash'`, `'dash_live'`, `'live_playback_dash'` → DASH; `_MP4_TYPES` → progressive).

**`common.py` `_extract_wowza_formats` (body 4)** is a generic helper that constructs sibling manifest URLs from a base and calls HLS, F4M, and DASH parsers, gated by a `skip_protocols` list:

```python
if 'm3u8' not in skip_protocols:
    formats.extend(self._extract_m3u8_formats(manifest_url('playlist.m3u8'), ...))
if 'f4m' not in skip_protocols:
    formats.extend(self._extract_f4m_formats(manifest_url('manifest.f4m'), ...))
if 'dash' not in skip_protocols:
    formats.extend(self._extract_mpd_formats(manifest_url('manifest.mpd'), ...))
```

## What "optimal format selection" means here

The parsers and extractors in evidence **produce** format dicts; they do not rank or choose among them. The only selection-adjacent signals visible are:

- `preference` and `quality` parameters threaded through `_parse_f4m_formats` and `_parse_m3u8_formats_and_subtitles` into each format dict.
- `language_preference` set in `zdf.py` (`10` for `class == 'main'`, `-10` for `'ad'`, else `-1`).
- `quality` from `qualities(...)` in `zdf.py` and `boosty.py`.
- Protocol tagging via `m3u8_id`/`mpd_id`/`f4m_id`/`ism_id`, which becomes part of `format_id`.

The actual ranking/selection logic (the `format` selector in `YoutubeDL`) is **not in the ingested evidence**. `YoutubeDL.py` was reached but not read; only a docstring fragment about downloader parameters is shown, which does not describe format selection.

## Limits of the evidence

- No `_extract_mpd_formats` or `_parse_mpd_formats` body was ingested, so DASH parsing internals cannot be described.
- No `_extract_ism_formats_and_subtitles` body was ingested, though it is called in `tv4.py`.
- The `YoutubeDL` format-selection code was not read, so the claim that selection happens there is inferred from the fact that extractors return `formats` lists and from the docstring fragment; it is not directly evidenced.
- The evidence shows **no** shared "adaptive streaming coordinator" object or algorithm in `common.py` beyond the individual parsers and the F4M→HLS recursive delegation. Coordination in the ingested extractors is per-site and ad hoc (concatenate results, tag by protocol, `fatal=False`).

_11 piece(s) of evidence · 7.8s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q3

### Question

Where does yt-dlp implement plugin directory customization and dynamic extractor loading for user-installed extensions?

### Reference answer

yt-dlp implements plugin extensibility through a sophisticated discovery and loading system coordinated by multiple components. Plugin directory customization is handled through the --plugin-dirs option (defined in yt_dlp/options.py: line 412-418) which accepts multiple directory paths to search for yt_dlp_plugins namespace packages. These paths are stored in Config._plugin_dirs (yt_dlp/utils/_utils.py: line 4912) and processed during initialization (yt_dlp/__init__.py: line 976-977). The core plugin discovery mechanism is implemented in the PluginFinder class (yt_dlp/plugins.py: line 50-123), a custom MetaPathFinder that searches across multiple locations including user/system config directories, the executable directory, PYTHONPATH, and custom plugin directories specified via --plugin-dirs. This finder supports both the primary yt_dlp_plugins namespace (yt_dlp/plugins.py: line 26) and the legacy ytdlp_plugins namespace for backward compatibility (yt_dlp/plugins.py: line 27). Dynamic extractor loading occurs through load_plugins('extractor', 'IE') in yt_dlp/extractor/extractors.py: line 7, which discovers and loads extractor classes ending with 'IE' from plugin modules. These plugin extractors inherit from the InfoExtractor base class (yt_dlp/extractor/common.py: line 106) and are seamlessly integrated into the global extractor registry (_ALL_CLASSES) alongside built-in extractors (yt_dlp/extractor/extractors.py: line 25-26). The system supports extractor filtering via --use-extractors/--ies options (yt_dlp/options.py: line 370-378) which accept regex patterns for including or excluding specific extractors, including plugin-provided ones. PostProcessor plugin integration follows the same pattern through load_plugins('postprocessor', 'PP') (yt_dlp/postprocessor/__init__.py: line 38), where plugins inherit from the PostProcessor base class (yt_dlp/postprocessor/common.py: line 36) and are injected into the global namespace (yt_dlp/postprocessor/__init__.py: line 45). The plugin system maintains isolation through comprehensive error handling (yt_dlp/plugins.py: line 165-167) that logs import failures without terminating execution, and provides a YTDLP_NO_PLUGINS environment variable to disable all plugins when needed (yt_dlp/plugins.py:  line 148-149). This architecture enables developers to create plugins by adding directories to PYTHONPATH or using --plugin-dirs, while maintaining full compatibility with yt-dlp's existing extractor and postprocessor interfaces.

### Our answer

## Plugin directory customization and dynamic extractor loading in yt-dlp

### 1. The CLI option: `--plugin-dirs`

Defined in `create_parser` (`yt_dlp/options.py`), in the "General Options" group:

```python
general.add_option(
    '--plugin-dirs',
    dest='plugin_dirs', metavar='PATH', action='append',
    help=(
        'Path to an additional directory to search for plugins. '
        'This option can be used multiple times to add multiple directories. '
        'Note that this currently only works for extractor plugins; '
        'postprocessor plugins can only be loaded from the default plugin directories'))
```

`action='append'` means repeated `--plugin-dirs` flags accumulate into a list on `opts.plugin_dirs`.

### 2. Wiring the option into `Config._plugin_dirs`

`_real_main` (`yt_dlp/__init__.py`) consumes the parsed option early, before extractor information is printed:

```python
# HACK: Set the plugin dirs early on
# TODO(coletdjnz): remove when plugin globals system is implemented
if opts.plugin_dirs is not None:
    Config._plugin_dirs = list(map(expand_path, opts.plugin_dirs))
```

The comment marks this as a temporary hack pending a "plugin globals system". `Config._plugin_dirs` is the module-level state that the finder later reads.

### 3. The meta path finder: `PluginFinder`

`yt_dlp/plugins.py` defines `PluginFinder(importlib.abc.MetaPathFinder)`, described in its docstring as providing "one or multiple namespace packages" and searching "in sys.path and yt-dlp config folders for the existing subdirectories from which the modules can be imported". Its `__init__(*packages)` builds `self.packages` from the accumulated dotted prefixes of the given package names.

`find_spec(fullname, path=None, target=None)` is the import hook:

```python
def find_spec(self, fullname, path=None, target=None):
    if fullname not in self.packages:
        return None

    search_locations = list(map(str, self.search_locations(fullname)))
    if not search_locations:
        return None

    spec = importlib.machinery.ModuleSpec(fullname, PluginLoader(), is_package=True)
    spec.submodule_search_locations = search_locations
    return spec
```

It returns `None` for names outside `self.packages`, and otherwise builds a package `ModuleSpec` whose `submodule_search_locations` are the directories found by `search_locations`.

`invalidate_caches()` clears the `dirs_in_zip` cache and deletes each package from `sys.modules` — this is what makes the test's `importlib.invalidate_caches()` calls effective.

### 4. Where directories are searched: `search_locations`

`PluginFinder.search_locations(fullname)` assembles `candidate_locations` from, in order:

1. **yt-dlp config folders** — `get_user_config_dirs('yt-dlp')` and `get_system_config_dirs('yt-dlp')`, with `containing_folder='plugins'`.
2. **`yt-dlp-plugins` folders** — `get_executable_path()`, `get_user_config_dirs('')` and `get_system_config_dirs('')`, with `containing_folder='yt-dlp-plugins'`.
3. **`sys.path`** (commented `# PYTHONPATH`), with `Path(__file__).parent` removed under `contextlib.suppress(ValueError)` (comment: "Added when running `__main__.py` directly").
4. **The custom dirs**, guarded by the TODO comment:

```python
# TODO(coletdjnz): remove when plugin globals system is implemented
if Config._plugin_dirs:
    candidate_locations.extend(_get_package_paths(
        *Config._plugin_dirs,
        containing_folder=''))
```

Note `containing_folder=''` here: the user-supplied paths are used directly, not with a `plugins`/`yt-dlp-plugins` subfolder appended. The inner helper `_get_package_paths` iterates each root with `orderedSet(map(Path, root_paths), lazy=True)` and yields `config_dir / containing_folder` entries, suppressing `OSError`.

The method then maps `fullname` to a relative path (`parts = Path(*fullname.split('.'))`) and, for each candidate in `orderedSet(candidate_locations, lazy=True)`, yields `path / parts` if it is a directory, or — for `path.suffix in ('.zip', '.egg', '.whl')` that is a file — yields it if `parts in dirs_in_zip(path)`. `PermissionError` is caught and reported via `write_string`.

### 5. Dynamic extractor loading: `load_plugins` and `iter_modules`

`load_plugins(name, suffix)` (`yt_dlp/plugins.py`) is the entry point for turning discovered modules into classes:

- Returns `{}` immediately if the `YTDLP_NO_PLUGINS` environment variable is set.
- Iterates `iter_modules(name)`, skipping any `module_name` segment starting with `_`.
- For Python < 3.10 with a `zipimport.zipimporter`, uses the deprecated `finder.load_module(module_name)`; otherwise uses `finder.find_spec(module_name)` → `importlib.util.module_from_spec` → registers in `sys.modules` → `spec.loader.exec_module(module)`.
- Import failures are caught and reported with `write_string(f'Error while importing module {module_name!r}\n{traceback.format_exc(limit=-1)}')`, then `continue`.
- Successful modules are merged via `classes.update(load_module(module, module_name, suffix))`.
- A compatibility branch loads the old `__init__.py`-based plugin system from `Path(get_executable_path(), COMPAT_PACKAGE_NAME, name, '__init__.py')`; the comment notes these "do not show up in `directories()` nor are considered part of the `yt_dlp_plugins` namespace package".

`iter_modules(subpackage)` imports the namespace package and yields from `pkgutil.iter_modules`:

```python
def iter_modules(subpackage):
    fullname = f'{PACKAGE_NAME}.{subpackage}'
    with contextlib.suppress(ModuleNotFoundError):
        pkg = importlib.import_module(fullname)
        yield from pkgutil.iter_modules(path=pkg.__path__, prefix=f'{fullname}.')
```

`load_module(module, module_name, suffix)` filters members with `inspect.getmembers`, keeping classes whose `__name__` ends with `suffix`, whose `__module__` starts with `module_name`, whose name does not start with `_`, and whose name is in `getattr(module, '__all__', [obj.__name__])`.

`yt_dlp/plugins.py` exports `__all__ = ['directories', 'load_plugins', 'PACKAGE_NAME', 'COMPAT_PACKAGE_NAME']`.

### 6. Injection into the extractor registry

`yt_dlp/extractor/extractors.py` performs the injection at import time:

```python
# NB: Must be before other imports so that plugins can be correctly injected
_PLUGIN_CLASSES = load_plugins('extractor', 'IE')
```

and later:

```python
globals().update(_PLUGIN_CLASSES)
_ALL_CLASSES[:0] = _PLUGIN_CLASSES.values()
```

So plugin extractor classes are both added to the module globals and prepended to `_ALL_CLASSES` (before the built-in extractors). The file also imports `_PLUGIN_OVERRIDES` from `.common`. The lazy-loader branch (`from .lazy_extractors import *`, `_LAZY_LOADER = True`) is guarded by `YTDLP_NO_LAZY_EXTRACTORS`; when not lazy, `_ALL_CLASSES` is built from globals ending in `IE` (excluding `GenericIE`, which is appended).

### 7. Test coverage

`test/test_plugins.py::test_plugin_dirs` exercises the custom-directory path directly:

```python
custom_plugin_dir = TEST_DATA_DIR / 'plugin_packages'
Config._plugin_dirs = [str(custom_plugin_dir)]
importlib.invalidate_caches()  # reset the import caches

try:
    package = importlib.import_module(f'{PACKAGE_NAME}.extractor')
    self.assertIn(custom_plugin_dir / 'testpackage' / PACKAGE_NAME / 'extractor', map(Path, package.__path__))

    plugins_ie = load_plugins('extractor', 'IE')
    self.assertIn('PackagePluginIE', plugins_ie.keys())
finally:
    Config._plugin_dirs = []
    importlib.invalidate_caches()  # reset the import caches
```

The test's own comment labels this "Internal plugin dirs hack for CLI `--plugin-dirs` / To be replaced with proper system later", matching the TODO comments in `search_locations` and `_real_main`.

### Summary of the mechanism

- **Customization surface:** `--plugin-dirs PATH` (repeatable) in `create_parser` → `opts.plugin_dirs` → `Config._plugin_dirs` in `_real_main`.
- **Discovery:** `PluginFinder.search_locations` appends `Config._plugin_dirs` (with `containing_folder=''`) to the config-folder, `yt-dlp-plugins`, and `sys.path` candidates; `PluginFinder.find_spec` turns the matches into a package spec with `submodule_search_locations`.
- **Loading:** `load_plugins('extractor', 'IE')` walks `iter_modules`, imports each module via the finder's spec, and collects classes through `load_module`; `extractors.py` injects the result into globals and `_ALL_CLASSES`.
- **Scope caveat stated in the code itself:** the `--plugin-dirs` help text says it "currently only works for extractor plugins; postprocessor plugins can only be loaded from the default plugin directories", and both the option wiring and the `Config._plugin_dirs` branch are marked as temporary hacks pending a "plugin globals system".

_11 piece(s) of evidence · 15.6s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q4

### Question

Where are the HTTPError class and HTTP status code error messages like 'HTTP Error 403: Forbidden' defined in the yt-dlp error handling system?

### Reference answer

The `HTTPError` class is defined in yt_dlp/networking/exceptions.py : lines 57–74 as a subclass of `RequestError`. The HTTP status code error message is constructed within this class using the format string `HTTP Error {response.status}: {response.reason}` at yt_dlp/networking/exceptions.py : lines 62–63, which produces messages such as `HTTP Error 403: Forbidden`. The `HTTPError` constructor accepts a `Response` object and extracts the numeric status code and textual reason phrase from `response.status` and `response.reason` at yt_dlp/networking/exceptions.py : lines 60–61. Within the exception hierarchy, `HTTPError` inherits from `RequestError`, which is defined in yt_dlp/networking/exceptions.py : lines 11–22. `RequestError` in turn derives from the base exception `YoutubeDLError`, defined in yt_dlp/utils/_utils.py : lines 955–964. The `Response` object that supplies the `status` and `reason` attributes is defined in yt_dlp/networking/common.py : lines 515–526, where the status code is explicitly set and the reason defaults to the standard HTTP reason phrase when not provided. The correctness of the formatted error message, including the exact string `HTTP Error 403: Forbidden`, is validated by tests in test/test_networking_utils.py : lines 180–185.

### Our answer

## Where `HTTPError` and the `'HTTP Error 403: Forbidden'` message are defined

### 1. The `HTTPError` class — `yt_dlp/networking/exceptions.py`

`HTTPError` is defined in `yt_dlp/networking/exceptions.py` (class at line 57) as a subclass of `RequestError`:

```python
class HTTPError(RequestError):
    def __init__(self, response: Response, redirect_loop=False):
        self.response = response
        self.status = response.status
        self.reason = response.reason
        self.redirect_loop = redirect_loop
        msg = f'HTTP Error {response.status}: {response.reason}'
        if redirect_loop:
            msg += ' (redirect loop detected)'

        super().__init__(msg=msg)

    def close(self):
        self.response.close()

    def __repr__(self):
        return f'<HTTPError {self.status}: {self.reason}>'
```

### 2. The status-code message format — `HTTPError.__init__` (line 58)

The `'HTTP Error 403: Forbidden'` string is not a hard-coded table of status codes; it is built in `HTTPError.__init__` from the response object:

- `msg = f'HTTP Error {response.status}: {response.reason}'` — the numeric status comes from `response.status` and the text ("Forbidden") from `response.reason`, both copied onto the instance as `self.status` and `self.reason`.
- If `redirect_loop` is true, `' (redirect loop detected)'` is appended to `msg`.
- The message is then passed to the parent via `super().__init__(msg=msg)`.

So the "Forbidden" wording originates from the `Response` object's `reason` attribute (the `Response` type is imported from `.common` under `typing.TYPE_CHECKING` in `yt_dlp/networking/exceptions.py`), not from a literal in `exceptions.py`.

### 3. The inheritance chain that supplies `str(error)` / `.msg`

- `RequestError` (`yt_dlp/networking/exceptions.py`, line 11) subclasses `YoutubeDLError` and accepts `msg`, `cause`, and `handler`; when `msg` is falsy and `cause` is given, it falls back to `str(cause)`, then calls `super().__init__(msg)`.
- `YoutubeDLError` (`yt_dlp/utils/_utils.py`) is the base exception: it stores `self.msg` and passes it to `Exception.__init__`, so `str(error) == error.msg`.

### 4. Where `HTTPError` is raised

In `yt_dlp/networking/_requests.py`, `_send` wraps the `requests` call and converts failures into the networking exception hierarchy. After adapting the response (`res = RequestsResponseAdapter(requests_res)`), it raises `HTTPError` for any non-2xx status:

```python
if not 200 <= res.status < 300:
    raise HTTPError(res, redirect_loop=max_redirects_exceeded)
```

`max_redirects_exceeded` is set when `requests.exceptions.TooManyRedirects` is caught, which is what feeds the `redirect_loop` flag into the message suffix.

### 5. Confirmation in tests

`test/test_networking_utils.py::test_http_error` asserts the exact behavior for a 403 response:

```python
response = self.create_response(403)
error = HTTPError(response)

assert error.status == 403
assert str(error) == error.msg == 'HTTP Error 403: Forbidden'
assert error.reason == response.reason
assert error.response is response
...
assert repr(error) == '<HTTPError 403: Forbidden>'
```

This confirms both the message (`'HTTP Error 403: Forbidden'`) and the `__repr__` form (`'<HTTPError 403: Forbidden>'`).

### Summary

| Item | Location |
|---|---|
| `HTTPError` class | `yt_dlp/networking/exceptions.py`, line 57 |
| `'HTTP Error {status}: {reason}'` message construction | `HTTPError.__init__`, `yt_dlp/networking/exceptions.py`, line 58 |
| `__repr__` (`<HTTPError 403: Forbidden>`) | `HTTPError.__repr__`, `yt_dlp/networking/exceptions.py` |
| Parent `RequestError` | `yt_dlp/networking/exceptions.py`, line 11 |
| Root `YoutubeDLError` (holds `.msg`) | `yt_dlp/utils/_utils.py` |
| Raise site for non-2xx responses | `_send` in `yt_dlp/networking/_requests.py` |
| Test asserting the exact string | `test/test_networking_utils.py::test_http_error` |

The evidence does not show where `Response.reason` is populated (the `Response` body in `yt_dlp/networking/common.py` was not read), so the source of the literal "Forbidden" text is not established here beyond being the response's `reason` attribute.

_8 piece(s) of evidence · 11.6s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q5

### Question

How does yt-dlp's configuration system coordinate hierarchical option loading across multiple file locations with runtime CLI override capabilities?

### Reference answer

yt-dlp implements a four-tier hierarchical configuration system orchestrated by the `parseOpts` function in yt_dlp/options.py : lines 43–131, together with the `Config` class in yt_dlp/utils/_utils.py : lines 4906–5012. `parseOpts` acts as the entry point that initializes option parsing and delegates configuration file discovery and loading to `Config`(line 46), which manages file resolution, parsing, and precedence handling. Configuration files are loaded according to a fixed precedence order: (1) portable configuration files located alongside the executable (yt_dlp/options.py : lines 84), (2) home configuration files based on a user-specified home path, (3) user configuration files resolved from XDG directories such as ~/.config/yt-dlp, Windows %APPDATA%/yt-dlp, or the legacy ~/.yt-dlp fallback, and (4) system-wide configuration files located under /etc/yt-dlp. At each tier, multiple filename patterns are supported, including config, config.txt, yt-dlp.conf, and yt-dlp.conf.txt. Configuration contents are parsed using `shlex.split` with comment handling, and character encoding is resolved via `determine_file_encoding`, which supports BOM detection and explicit encoding declarations such as `# coding: shift-jis`. Runtime override capabilities are provided by command-line options, which are processed after all configuration files have been loaded, ensuring that CLI arguments take precedence over file-based settings. The `--config-locations` option allows additional configuration files to be specified at runtime, including reading from stdin using `-`, with recursive inclusion handled by the `Config.load_configs` mechanism (yt_dlp/options.py : lines 436-441). The `--ignore-config` flag provides an explicit escape hatch to bypass configuration loading, including backward-compatible behavior where system-level `--ignore-config` suppresses user configuration files (yt_dlp/options.py : lines 423-429). In addition, the `--alias` option enables user-defined command shortcuts via Python string formatting, with recursive expansion guarded by a fixed invocation limit implemented in `_alias_callback` to prevent infinite alias loops (yt_dlp/options.py : lines 583-594).

### Our answer

# yt-dlp's Hierarchical Configuration System

## Overview

yt-dlp's configuration system is built around a recursive `Config` class (`yt_dlp/utils/_utils.py`) that models each configuration source as a node in a tree. The root node is created in `parseOpts` (`yt_dlp/options.py:43`) and represents the command line; child nodes are appended for each discovered config file. Argument resolution walks this tree in reverse order, so that earlier-appended (higher-priority) sources override later ones.

## The `Config` node

Each `Config` instance holds:

- `own_args` / `parsed_args` — the raw argument list for this source
- `filename` — the file it was loaded from (if any)
- `configs` — a list of child `Config` nodes
- `_loaded_paths` — a shared set used for cycle/dedup detection
- `label` — a human-readable tag (`'Command-line'`, `'Override'`, `'Portable'`, `'Home'`, `'User'`, `'System'`, `'stdin'`, or a filename)

`init(args, filename)` (`_utils.py`) asserts the node is uninitialized, stores `own_args`/`filename`, and delegates to `load_configs()`.

## Hierarchical loading

`Config.load_configs()` (`_utils.py`) does the per-node work:

1. If the node has a `filename`, it resolves the real path, records the containing directory, and returns `False` if that path was already loaded (dedup via `_loaded_paths`).
2. It parses its own args with `self.parser.parse_known_args(self.own_args)` to discover `--config-location` values.
3. For each `config_locations` entry:
   - `'-'` reads options from stdin (`read_stdin('options')`) and appends them as a `'stdin'` child.
   - Otherwise the location is resolved relative to the current file's directory, expanded, and if it is a directory, `yt-dlp.conf` is appended. A missing path triggers `self.parser.error(...)`.
   - The file is read via `Config.read_file` and appended as a child.

`append_config(*args, label=None)` (`_utils.py`) constructs a child `Config`, **shares the parent's `_loaded_paths` set** (`config._loaded_paths = self._loaded_paths`), calls `config.init(*args)`, and appends the child to `self.configs` only if `init` returned truthy. This shared set is what prevents the same file from being loaded twice across the whole tree.

## The top-level orchestration in `parseOpts`

`parseOpts(overrideArguments=None, ignore_config_files='if_override')` (`yt_dlp/options.py:43`) builds the root:

```python
root = Config(create_parser())
if ignore_config_files == 'if_override':
    ignore_config_files = overrideArguments is not None
```

It then defines a generator `load_configs()` that yields, in order:

1. `not ignore_config_files` — a gate that short-circuits the rest if config files should be ignored.
2. `add_config('Portable', get_executable_path())` — a `yt-dlp.conf` next to the executable.
3. `add_config('Home', expand_path(root.parse_known_args()[0].paths.get('home', '')).strip())`.
4. `add_config('User', func=get_user_config_dirs)`.
5. `add_config('System', func=get_system_config_dirs)`.

`add_config` (`options.py`) first checks `root.parse_known_args()[0].ignoreconfig`; if set, it returns `False` and stops the chain. For the directory-based sources it calls `_load_from_config_dirs`, which yields candidate files in a fixed order per directory:

```python
yield read_config(head, f'{PACKAGE_NAME}.conf')
if tail.startswith('.'):  # ~/.PACKAGE_NAME
    yield read_config(head, f'{PACKAGE_NAME}.conf.txt')
yield read_config(config_dir, 'config')
yield read_config(config_dir, 'config.txt')
```

The first non-`None` result is used. `read_config` calls `Config.read_file(path, default=None)`, which silently returns `None` for missing files.

The root is then seeded with either `overrideArguments` (label `'Override'`) or `sys.argv[1:]` (label `'Command-line'`), and `all(load_configs())` drives the whole discovery. Because `all()` short-circuits on the first falsy value, an `--ignore-config` encountered early stops later sources from being read.

## Runtime CLI override

Override behavior is implemented by `Config.all_args` (`_utils.py`):

```python
@property
def all_args(self):
    for config in reversed(self.configs):
        yield from config.all_args
    yield from self.parsed_args or []
```

`parse_args` and `parse_known_args` both feed `self.all_args` to the underlying `optparse` parser. Because `all_args` recurses into children in **reversed** order and yields the node's own args **last**, the node's own arguments appear later in the stream than its children's. `optparse` applies later occurrences of an option over earlier ones, so a parent's arguments override its children's — the command line (root) wins over every config file, and within the file hierarchy the earlier-appended groups (Portable, Home, User, System) win over later ones.

The test suite confirms this ordering. In `test/test_config.py`, `_override_test` (`TestConfig`) mocks `read_file` so that the file at `start_index` returns `['-o', 'pass']` and all later files return `['-o', 'fail']`, then asserts `opts.outtmpl['default'] == 'pass'` with the message *"The earlier group did not override the later ones"*. `test_config_override_commandline` runs the same check with `start_index=0` and CLI args `('-o', 'pass')`, verifying the command line overrides all files.

## `--ignore-config` handling

Two mechanisms enforce `--ignore-config`:

1. **During discovery** — `add_config` returns `False` when `root.parse_known_args()[0].ignoreconfig` is set, which makes `all(load_configs())` short-circuit and stop reading further sources. `test_config_early_exit_commandline` and `test_config_early_exit_files` exercise this by having the file at `allowed_reads` return `['--ignore-config']` and asserting no further reads occur.
2. **After discovery** — if `loaded_all_configs` is true and `ignoreconfig` is set, `parseOpts` removes the `'User'` config specifically:

```python
if root.parse_known_args()[0].ignoreconfig:
    user_conf = next((i for i, conf in enumerate(root.configs) if conf.label == 'User'), None)
    if user_conf is not None:
        root.configs.pop(user_conf)
```

The comment explains the intent: *"If ignoreconfig is found inside the system configuration file, the user configuration is removed."*

## `--config-location` resolution

After the main discovery, `parseOpts` calls `root.configs[0].load_configs()` to *"Resolve any aliases using --config-location"*. This re-runs `load_configs` on the root node, which re-parses its own args to pick up `--config-location` entries and appends them as children. The `_loaded_paths` set (shared across the tree) prevents re-loading files already seen.

## Debug output and error handling

`Config.__str__` renders the tree for the `--verbose` debug dump, labeling each node and scrubbing credentials via `hide_login_info` (which redacts `-p`, `--password`, `-u`, `--username`, `--video-password`, `--ap-password`, `--ap-username`). `parseOpts` wraps the whole flow in try/except: `ValueError` from config parsing becomes `root.parser.error(err)`; `optparse.OptParseError` triggers a best-effort `parse_known_args(strict=False)` before re-raising; `SystemExit`/`KeyboardInterrupt` set `opts.verbose = False`. The `finally` block emits the verbose dump and prints help if requested.

## Summary of the coordination model

- **Tree structure**: root = CLI, children = config files, recursively expandable via `--config-location`.
- **Priority**: `all_args` reverses children and appends own args last, so parents override children; the CLI root therefore overrides all files, and Portable > Home > User > System.
- **Dedup**: a single `_loaded_paths` set shared across all nodes prevents re-reading the same file.
- **Early exit**: `--ignore-config` short-circuits `all(load_configs())` and additionally strips the `'User'` node when found in a system file.
- **Runtime override**: because `optparse` honors last-wins semantics and `all_args` orders the CLI last, any CLI flag overrides the same flag from any config file.

_9 piece(s) of evidence · 12.7s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q6

### Question

How does yt-dlp implement the extractor registry pattern to automatically discover and register site-specific extractors for different media platforms?

### Reference answer

yt-dlp implements an extractor registry pattern through a multi-stage discovery and registration process that enables automatic integration of site-specific extractors. The core registry logic is defined in yt_dlp/extractor/extractors.py : lines 9–26, where the system first attempts to load pre-generated extractor definitions from yt_dlp/extractor/lazy_extractors.py to reduce import overhead. When lazy extractors are unavailable, the registry falls back to inspecting the extractor module namespace to dynamically discover extractor classes. During registry construction, the system scans imported extractor classes from yt_dlp/extractor/_extractors.py, selecting classes whose names end with `IE` while excluding `GenericIE`, and aggregates them into the `_ALL_CLASSES` registry. Extractor ordering is explicitly controlled by the declaration order within _extractors.py, with specialized extractors appearing earlier and `GenericIE` appended last to serve as a fallback when no site-specific extractor matches. The registry also supports extensibility through plugins, which contribute additional extractor classes collected into `_PLUGIN_CLASSES`. Plugin-provided extractors are inserted ahead of built-in extractors, allowing them to override default behavior when necessary. The `gen_extractor_classes` factory function in yt_dlp/extractor/__init__.py : lines 7–13 acts as the primary access point for the registry, returning the final ordered list of extractor classes `_ALL_CLASSES` to the rest of the application.

### Our answer

# yt-dlp's Extractor Registry Pattern

yt-dlp's registry is not a hand-maintained table of extractors. It is assembled at import time from three sources — the statically imported extractor classes, an optional lazy-loading shim, and dynamically discovered plugins — and then exposed through a small set of accessor functions. Below is how each piece works, grounded in the evidence.

## 1. The registry is built at module import time

The registry lives in `yt_dlp/extractor/extractors.py`. Its module body (evidence 1) does the assembly:

```python
import contextlib
import os

from ..plugins import load_plugins
if not os.environ.get('YTDLP_NO_LAZY_EXTRACTORS'):
    with contextlib.suppress(ImportError):
        from .lazy_extractors import *  # noqa: F403
        from .lazy_extractors import _ALL_CLASSES
        _LAZY_LOADER = True

if not _LAZY_LOADER:
    from ._extractors import *  # noqa: F403
    _ALL_CLASSES = [  # noqa: F811
        klass
        for name, klass in globals().items()
        if name.endswith('IE') and name != 'GenericIE'
    ]
    _ALL_CLASSES.append(GenericIE)  # noqa: F405

globals().update(_PLUGIN_CLASSES)
_ALL_CLASSES[:0] = _PLUGIN_CLASSES.values()

from .common import _PLUGIN_OVERRIDES  # noqa: F401
```

Two discovery mechanisms are visible here:

- **Static discovery by naming convention.** When lazy loading is not active, `from ._extractors import *` pulls every extractor class into the module's globals, and the list comprehension collects every global whose name ends in `IE` (excluding `GenericIE`), then appends `GenericIE` at the end. So the convention is: a class named `FooIE` in `_extractors.py` is automatically registered. This is why `CONTRIBUTING.md` (a place reached but not read) instructs contributors to add an import to `yt_dlp/extractor/_extractors.py` and notes the class name must end with `IE`.
- **Lazy loading.** If `YTDLP_NO_LAZY_EXTRACTORS` is unset and `lazy_extractors` imports successfully, `_ALL_CLASSES` comes from that module instead, and the eager `_extractors` import is skipped. `test/test_execution.py` references `LAZY_EXTRACTORS = 'yt_dlp/extractor/lazy_extractors.py'`, confirming that file is a generated artifact. The evidence does not show the contents of `lazy_extractors.py`, so the exact lazy mechanism is not established here.

## 2. Plugins are injected before the static classes

`_PLUGIN_CLASSES` (evidence 2) is defined at the top of `extractors.py` with the comment:

```python
# NB: Must be before other imports so that plugins can be correctly injected
_PLUGIN_CLASSES = load_plugins('extractor', 'IE')
```

The ordering matters. After `_ALL_CLASSES` is built, the module does:

```python
globals().update(_PLUGIN_CLASSES)
_ALL_CLASSES[:0] = _PLUGIN_CLASSES.values()
```

`_ALL_CLASSES[:0] = ...` prepends plugin classes to the front of the list. Since `gen_extractor_classes` documents that "the order does matter; the first extractor matched is the one handling the URL" (evidence 3), this gives plugins priority over built-in extractors. `globals().update(_PLUGIN_CLASSES)` also makes plugin classes reachable as module attributes, which matters for `get_info_extractor` (see §4).

## 3. Plugin discovery: `load_plugins` and `load_module`

`load_plugins(name, suffix)` (evidence 11) is the entry point. It:

- Returns an empty dict immediately if `YTDLP_NO_PLUGINS` is set.
- Iterates `iter_modules(name)` (from `yt_dlp/plugins.py`), skipping any module whose dotted name has a component starting with `_`.
- Loads each module via `finder.find_spec` + `importlib.util.module_from_spec` + `spec.loader.exec_module`, with a special `zipimport.zipimporter.load_module` branch for Python < 3.10.
- Calls `load_module(module, module_name, suffix)` for each and merges the results.
- Then handles a compatibility path: an old-style `__init__.py` plugin under `COMPAT_PACKAGE_NAME`, loaded via `spec_from_file_location`.

`load_module` (evidence 10) is the filter that decides which classes count as plugins:

```python
def load_module(module, module_name, suffix):
    return inspect.getmembers(module, lambda obj: (
        inspect.isclass(obj)
        and obj.__name__.endswith(suffix)
        and obj.__module__.startswith(module_name)
        and not obj.__name__.startswith('_')
        and obj.__name__ in getattr(module, '__all__', [obj.__name__])))
```

So a plugin class is registered only if it is a class, its name ends with the suffix (`'IE'` for extractors), it is defined in the plugin module (not merely imported into it), it does not start with `_`, and it is either listed in the module's `__all__` or the module has no `__all__`.

The `iter_modules` machinery is backed by `PluginFinder` (evidence 12), a `MetaPathFinder` inserted into `sys.meta_path` at the bottom of `plugins.py`:

```python
sys.meta_path.insert(0, PluginFinder(f'{PACKAGE_NAME}.extractor', f'{PACKAGE_NAME}.postprocessor'))
```

`PluginFinder` provides namespace packages for `yt_dlp.extractor` and `yt_dlp.postprocessor`. Its `search_locations` method gathers candidate directories from user and system config dirs (`plugins` subfolder), from `yt-dlp-plugins` folders next to the executable and in config dirs, from `sys.path` (PYTHONPATH), and from `Config._plugin_dirs`. It supports both directories and zip/egg/whl archives (via `dirs_in_zip`). `find_spec` returns a `ModuleSpec` with `is_package=True` and the discovered `submodule_search_locations`, so `iter_modules` can enumerate the plugin modules inside.

## 4. The public accessors

`yt_dlp/extractor/__init__.py` exposes the registry through three functions:

- `gen_extractor_classes()` (evidence 3) returns `_ALL_CLASSES` directly, importing it lazily from `.extractors`. Its docstring states the ordering contract: "The order does matter; the first extractor matched is the one handling the URL."
- `gen_extractors()` (evidence 4) returns `[klass() for klass in gen_extractor_classes()]` — one instance per class.
- `get_info_extractor(ie_name)` (evidence 5) looks up a class by name:

```python
def get_info_extractor(ie_name):
    """Returns the info extractor class with the given ie_name"""
    from . import extractors

    return getattr(extractors, f'{ie_name}IE')
```

This is why `globals().update(_PLUGIN_CLASSES)` in `extractors.py` matters: it makes plugin classes resolvable by `getattr` on the `extractors` module.

## 5. How `YoutubeDL` consumes the registry

`YoutubeDL.add_default_info_extractors` (evidence 6) builds the runtime list:

```python
all_ies = {ie.IE_NAME.lower(): ie for ie in gen_extractor_classes()}
all_ies['end'] = UnsupportedURLIE()
try:
    ie_names = orderedSet_from_options(
        self.params.get('allowed_extractors', ['default']), {
            'all': list(all_ies),
            'default': [name for name, ie in all_ies.items() if ie._ENABLED],
        }, use_regex=True)
except re.error as e:
    raise ValueError(f'Wrong regex for allowed_extractors: {e.pattern}')
for name in ie_names:
    self.add_info_extractor(all_ies[name])
self.write_debug(f'Loaded {len(ie_names)} extractors')
```

Note the registry is keyed by `IE_NAME` (lowercased), not by class name, and `UnsupportedURLIE` is appended under the key `'end'`. The `allowed_extractors` parameter selects a subset, defaulting to those with `_ENABLED` truthy.

At extraction time, `YoutubeDL.extract_info` (evidence 8) iterates `self._ies` (or a single entry if `ie_key` is given) and calls `ie.suitable(url)` on each; the first match wins, consistent with the ordering contract. It then calls `self.get_info_extractor(key)`.

`YoutubeDL.get_info_extractor` (evidence 7) is a caching layer over the module-level function:

```python
ie = self._ies_instances.get(ie_key)
if ie is None:
    ie = get_info_extractor(ie_key)()
    self.add_info_extractor(ie)
return ie
```

So instances are created on demand and memoized in `self._ies_instances`.

## Summary of the pattern

1. **Convention-based static registration**: any class ending in `IE` imported into `yt_dlp/extractor/extractors.py` (via `_extractors.py`) is collected into `_ALL_CLASSES`; `GenericIE` is appended last.
2. **Optional lazy loading**: `lazy_extractors` can supply `_ALL_CLASSES` instead, gated by `YTDLP_NO_LAZY_EXTRACTORS`.
3. **Plugin injection**: `load_plugins('extractor', 'IE')` discovers plugin modules through `PluginFinder` (a `sys.meta_path` finder scanning config dirs, `yt-dlp-plugins` folders, `sys.path`, and archives), filters classes via `load_module`, and the results are prepended to `_ALL_CLASSES` and merged into the module globals.
4. **Accessors**: `gen_extractor_classes`, `gen_extractors`, and `get_info_extractor` expose the registry; `YoutubeDL.add_default_info_extractors` instantiates the selected subset, and `extract_info` dispatches by `suitable(url)` in list order.

**Scope caveats.** The evidence covers `extractors.py`, `extractor/__init__.py`, `plugins.py`, and the relevant `YoutubeDL.py` methods. The bodies of `lazy_extractors.py`, `_extractors.py`, `PluginLoader`, `dirs_in_zip`, `iter_modules`, and `PluginFinder.search_locations`/`find_spec` internals beyond what is quoted were not read, so the exact lazy-loading and zip-scanning mechanics are not established here. The claim that plugins take priority over built-ins rests on the `_ALL_CLASSES[:0] = _PLUGIN_CLASSES.values()` line and the documented first-match-wins ordering; the evidence does not show a test asserting this precedence.

_12 piece(s) of evidence · 16.9s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q7

### Question

Why does yt-dlp implement a multi-layered extractor registration system with both static imports and lazy loading mechanisms?

### Reference answer

yt-dlp implements a multi-layered extractor registration system to balance deterministic extractor selection, controlled resource usage, and long-term maintainability. These concerns are addressed through a combination of statically ordered extractor imports and optional lazy loading. First, deterministic URL matching is ensured through the static import order defined in yt_dlp/extractor/_extractors.py : line 4. Extractors are evaluated sequentially, and the first extractor whose `_VALID_URL` matches a given URL is selected. Because multiple extractors may match overlapping URL patterns, the declaration order directly determines precedence. Specialized extractors are placed earlier in the list, while `GenericIE`, which matches any URL via a catch-all pattern, is appended last to serve as a fallback. This ordering guarantees that generic patterns do not preempt more specific extractors. Second, lazy loading is used to defer full extractor module imports until they are actually required. The lazy extractor definitions generated by devscripts/make_lazy_extractors.py : lines 15–20 create lightweight placeholder classes that expose minimal matching metadata such as `_VALID_URL` and `IE_NAME`, while recording the underlying implementation module via a `_module` reference. During URL matching, only this lightweight metadata is needed, allowing the system to avoid importing all extractor implementations during startup. Third, the registration system supports incremental growth and robustness through centralized discovery logic. Extractor classes are collected into the `_ALL_CLASSES` registry without requiring manual registration logic beyond inclusion in yt_dlp/extractor/_extractors.py. The `gen_extractor_classes()` factory function in yt_dlp/extractor/__init__.py : lines 7–13 provides a single interface that assembles the ordered extractor list for use by the rest of the application. The system supports both lazy and direct imports, allowing it to fall back to direct extractor loading when lazy extractors are unavailable, while preserving the same matching semantics.

### Our answer

## Why yt-dlp uses both static imports and lazy loading

The evidence shows two distinct registration paths that coexist in `yt_dlp/extractor/extractors.py`, plus a third (plugins) that is orthogonal to both. Each exists for a different reason.

### 1. The static path: correctness and completeness

`yt_dlp/extractor/extractors.py` imports the full extractor set eagerly when lazy loading is unavailable:

```python
if not _LAZY_LOADER:
    from ._extractors import *  # noqa: F403
    _ALL_CLASSES = [  # noqa: F811
        klass
        for name, klass in globals().items()
        if name.endswith('IE') and name != 'GenericIE'
    ]
    _ALL_CLASSES.append(GenericIE)  # noqa: F405
```

This is the fallback: it enumerates every `*IE` symbol in module globals, then appends `GenericIE` explicitly (it is excluded from the comprehension by the `name != 'GenericIE'` guard, then re-added). The static import is what guarantees `_ALL_CLASSES` is populated with real classes when the generated lazy module is absent or fails to import.

### 2. The lazy path: opt-out with graceful degradation

The lazy path is attempted first, guarded by an environment variable and an exception suppressor:

```python
if not os.environ.get('YTDLP_NO_LAZY_EXTRACTORS'):
    with contextlib.suppress(ImportError):
        from .lazy_extractors import *  # noqa: F403
        from .lazy_extractors import _ALL_CLASSES
        _LAZY_LOADER = True
```

Two mechanisms make this safe:

- **`YTDLP_NO_LAZY_EXTRACTORS`** lets a user force the static path.
- **`contextlib.suppress(ImportError)`** means that if `lazy_extractors.py` does not exist (it is a generated file — see the `Makefile` target `yt_dlp/extractor/lazy_extractors.py: devscripts/make_lazy_extractors.py devscripts/lazy_load_template.py ...`), the import silently fails and `_LAZY_LOADER` stays false, so the static branch runs. The `bundle/pyinstaller.py` warning confirms the generated file is optional: `'WARNING: Building without lazy_extractors. Run "devscripts/make_lazy_extractors.py" to build lazy extractors'`.

### 3. What the lazy layer actually defers

`devscripts/make_lazy_extractors.py` generates `lazy_extractors.py` from the real extractor classes. `build_lazy_ie` rewrites each class's bases:

```python
bases = ', '.join({
    'InfoExtractor': 'LazyLoadExtractor',
    'SearchInfoExtractor': 'LazyLoadSearchExtractor',
}.get(base.__name__, base.__name__) for base in ie.__bases__)
```

and `build_ies` emits the `_ALL_CLASSES` list of names:

```python
yield f'\n_ALL_CLASSES = [{", ".join(names)}]'
```

So the generated module contains lightweight stand-ins, not the real extractor bodies. The deferral is implemented in `devscripts/lazy_load_template.py`:

- `LazyLoadExtractor.real_class` imports the real module only on first access:
  ```python
  if '_real_class' not in cls.__dict__:
      cls._real_class = getattr(importlib.import_module(cls._module), cls.__name__)
  return cls._real_class
  ```
- `LazyLoadExtractor.__new__` instantiates the real class and calls its `__init__`.
- `LazyLoadMetaClass.__getattr__` forwards any class-level attribute access to `real_class`, and emits a one-time warning when a lazy extractor is used without its real class having been loaded:
  ```python
  write_string('WARNING: Falling back to normal extractor since lazy extractor '
               f'{cls.__name__} does not have attribute {name}{bug_reports_message()}\n')
  ```

The net effect: importing `extractors.py` under the lazy path does not import every extractor module; individual extractor modules are imported only when their class is actually instantiated or an attribute is touched. The static path remains as the correctness fallback for environments where the generated file is missing or disabled.

### 4. The plugin layer is separate and always eager

Plugins are not part of the lazy/static choice. `_PLUGIN_CLASSES` is computed unconditionally at import time, with an explicit ordering comment:

```python
# NB: Must be before other imports so that plugins can be correctly injected
_PLUGIN_CLASSES = load_plugins('extractor', 'IE')
```

and then merged into the namespace and the class list regardless of which extractor path ran:

```python
globals().update(_PLUGIN_CLASSES)
_ALL_CLASSES[:0] = _PLUGIN_CLASSES.values()
```

`load_plugins` (in `yt_dlp/plugins.py`) iterates modules via `iter_modules`, imports each, and collects classes by suffix; it is gated only by `YTDLP_NO_PLUGINS`, not by the lazy flag. `PluginFinder` is installed on `sys.meta_path` to make the `yt_dlp_plugins` namespace importable from config directories, `yt-dlp-plugins` folders, `sys.path`, and zip/egg/whl archives.

### Summary of the layering

| Layer | Trigger | Purpose shown by evidence |
|---|---|---|
| Lazy (`lazy_extractors.py` + `LazyLoadExtractor`/`LazyLoadMetaClass`) | default, unless `YTDLP_NO_LAZY_EXTRACTORS` | Defers per-extractor module import until class use; generated by `make_lazy_extractors.py` |
| Static (`_extractors.py`) | when lazy import fails or is disabled | Guarantees `_ALL_CLASSES` is fully populated with real classes |
| Plugins (`load_plugins` / `_PLUGIN_CLASSES`) | always, unless `YTDLP_NO_PLUGINS` | Injects third-party extractors before other imports so they can override |

The two extractor paths are mutually exclusive at runtime (`if not _LAZY_LOADER:`), so the design is a fast path with a guaranteed fallback rather than two simultaneously active registries. The evidence does not show the performance measurements or historical rationale behind choosing lazy loading; it shows only the mechanism and the fallback structure.

_11 piece(s) of evidence · 15.7s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q8

### Question

Where is the 'Unable to find video URL' error message defined that gets raised when Teachable extractor cannot locate video content?

### Reference answer

The 'Unable to find video URL' error message is raised via an `ExtractorError` in the `TeachableIE` class within the `_real_extract` method at yt_dlp/extractor/teachable.py : line 174. This exception is triggered when the extractor fails to locate any embedded video URLs using `WistiaIE._extract_embed_urls` at yt_dlp/extractor/teachable.py : line 164 and subsequently determines that the content is not restricted by authentication or login requirements at yt_dlp/extractor/teachable.py : lines 166–173. The error therefore corresponds to a terminal extraction failure where no extractable video URLs are found on the page after successful access. The `ExtractorError` class used to raise this exception is imported from the shared utilities module at yt_dlp/extractor/teachable.py : line 6, indicating that the error follows yt-dlp’s standard extractor error handling mechanism rather than a Teachable-specific exception type.

### Our answer

## Answer

The exact string `'Unable to find video URL'` is raised in **`yt_dlp/extractor/teachable.py`**, inside the `_real_extract` method of `TeachableIE`:

```python
wistia_urls = WistiaIE._extract_embed_urls(url, webpage)
if not wistia_urls:
    if any(re.search(p, webpage) for p in (
            r'class=["\']lecture-contents-locked',
            r'>\s*Lecture contents locked',
            r'id=["\']lecture-locked',
            # https://academy.tailoredtutors.co.uk/courses/108779/lectures/1955313
            r'class=["\'](?:inner-)?lesson-locked',
            r'>LESSON LOCKED<')):
        self.raise_login_required('Lecture contents locked')
    raise ExtractorError('Unable to find video URL')
```

### Details

- **File:** `yt_dlp/extractor/teachable.py`
- **Class:** `TeachableIE` (subclass of `TeachableBaseIE`), which defines `_real_extract`.
- **Trigger condition:** The message is raised when `WistiaIE._extract_embed_urls(url, webpage)` returns no URLs (`if not wistia_urls:`) **and** none of the "locked lecture" patterns match the page. If a locked-lecture pattern matches, the code instead calls `self.raise_login_required('Lecture contents locked')` and the `'Unable to find video URL'` line is not reached.
- **Mechanism:** It is raised via `raise ExtractorError('Unable to find video URL')` — a plain `ExtractorError` with the literal string as its message (no `expected=True` flag, unlike the `TeacherTubeIE` error path).

### Note on the evidence

The evidence shows this exact literal string in the `teachable.py` `_real_extract` body (bodies 1 and 2, which are the same method shown under both `_real_extract` and `TeachableIE`). The other retrieved bodies are related but distinct:

- `yt_dlp/extractor/common.py` `_search_regex` raises `RegexNotFoundError(f'Unable to extract {_name}')` — a different message and exception type.
- `yt_dlp/extractor/teachertube.py` `_real_extract` raises `ExtractorError(f'{self.IE_NAME} said: {error}', expected=True)` from a `msgBox error` div — a different message.
- `yt_dlp/extractor/fc2.py` `_real_extract` raises `ExtractorError('Unable to extract video URL')` — note this is `'Unable to extract video URL'`, not `'Unable to find video URL'`.

So within the ingested evidence, the `'Unable to find video URL'` string is defined only in `yt_dlp/extractor/teachable.py`; the evidence does not establish whether the same literal appears elsewhere outside the ingested index.

_6 piece(s) of evidence · 10.8s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q9

### Question

What mechanisms does yt-dlp provide for runtime extractor argument customization to control site-specific download behavior?

### Reference answer

yt-dlp supports runtime extractor argument customization through the `--extractor-args` command-line option, spanning option parsing, parameter storage, and per-extractor access APIs. At the option parsing stage, the `--extractor-args` flag is processed in yt_dlp/options.py : lines 1901–1913. The option handler uses `_dict_from_options_callback` together with a custom `_extractor_arg_parser` lambda to parse arguments in the `IE_KEY:ARGS` format, where extractor-specific arguments are expressed as semicolon-separated `key=value` pairs. Parsed extractor arguments are stored in the main downloader configuration under the `extractor_args` entry of the params dictionary at yt_dlp/YoutubeDL.py : lines 517–519. This produces a nested mapping keyed by extractor identifier, for example, e.g. `{'youtube': {'skip': ['dash', 'hls']}}`, enabling multiple extractors to receive independent argument sets at runtime. Extractor-side access to these arguments is provided by the `_configuration_arg` method defined on the base `InfoExtractor` class in yt_dlp/extractor/common.py : lines 3865–3876. This method retrieves extractor-specific arguments using the extractor’s `IE_KEY`, applies default values when arguments are absent, normalizes case when requested, and automatically converts scalar values into lists to simplify downstream handling. Concrete extractors consume these configuration arguments to alter site-specific behavior. For example, the YouTube extractor reads configuration arguments to influence client selection logic at yt_dlp/extractor/youtube.py : lines 4034–4066 and to control format skipping behavior via the `skip` argument at yt_dlp/extractor/youtube.py : lines 4390. Some extractors additionally validate their supported arguments explicitly, such as the `_validate_extractor_args` method in the Rokfin extractor at yt_dlp/extractor/rokfin.py : lines 352–355.

### Our answer

# Runtime extractor argument customization in yt-dlp

yt-dlp exposes a per-extractor argument channel that extractors read at runtime to alter site-specific behavior. The evidence shows three layers: the CLI/API surface that carries the arguments, the base-class accessor extractors use to read them, and concrete consumers in the YouTube and Crackle extractors.

## 1. The carrier: `extractor_args` in `YoutubeDL.params`

`YoutubeDL`'s documented options list includes:

> `extractor_args: A dictionary of arguments to be passed to the extractors. See "EXTRACTOR ARGUMENTS" for details. E.g. {'youtube': {'skip': ['dash', 'hls']}}`

(`yt_dlp/YoutubeDL.py`, `YoutubeDL` docstring, "The following options are used by the extractors" block). So the runtime channel is a nested dict on `self._downloader.params['extractor_args']`, keyed by lower-cased extractor key, then by argument name, with list values.

On the CLI side, `create_parser` in `yt_dlp/options.py` defines the option that populates it:

```python
extractor.add_option(
    '--extractor-args',
    metavar='IE_KEY:ARGS', dest='extractor_args', default={}, type='str',
    action='callback', callback=_dict_from_options_callback,
    callback_kwargs={
        'multiple_keys': False,
        'process': lambda val: dict(
            _extractor_arg_parser(*arg.split('=', 1)) for arg in val.split(';')),
    }, ...)
```

with the key/value normalizer

```python
_extractor_arg_parser = lambda key, vals='': (key.strip().lower().replace('-', '_'), [
    val.replace(r'\,', ',').strip() for val in re.split(r'(?<!\\),', vals)])
```

So `--extractor-args "youtube:player_client=web;skip=dash,hls"` becomes `{'youtube': {'player_client': ['web'], 'skip': ['dash', 'hls']}}`: keys are lower-cased and `-` is mapped to `_`, values are comma-split into lists, and multiple `--extractor-args` invocations accumulate via `_dict_from_options_callback`. The README's "EXTRACTOR ARGUMENTS" section documents the same syntax (`--extractor-args KEY:ARGS`, `;`-separated `ARG=VAL1,VAL2`) and notes that in the CLI `ARG` may use `-` instead of `_`.

## 2. The accessor: `InfoExtractor._configuration_arg`

Extractors read these values through `_configuration_arg` in `yt_dlp/extractor/common.py`:

```python
def _configuration_arg(self, key, default=NO_DEFAULT, *, ie_key=None, casesense=False):
    ie_key = ie_key if isinstance(ie_key, str) else (ie_key or self).ie_key()
    val = traverse_obj(self._downloader.params, ('extractor_args', ie_key.lower(), key))
    if val is None:
        return [] if default is NO_DEFAULT else default
    return list(val) if casesense else [x.lower() for x in val]
```

Key properties, per the code and its docstring:
- Lookup is scoped to the extractor's own `ie_key()` (lower-cased), unless an explicit `ie_key` is passed — this is how one extractor can read another's arguments.
- Missing keys yield `[]` by default, or the supplied `default`.
- Values are lower-cased unless `casesense=True` (the README's `youtube:lang` argument is documented as case-sensitive, consistent with a `casesense=True` call site).

A second, generic accessor is `InfoExtractor.get_param`:

```python
def get_param(self, name, default=None, *args, **kwargs):
    if self._downloader:
        return self._downloader.params.get(name, default, *args, **kwargs)
    return default
```

This reads top-level `YoutubeDL` params (not per-extractor), and is what Crackle uses for `geo_bypass_country` and `ignore_no_formats_error` (see §3).

## 3. Concrete consumers

**YouTube — client selection.** `YoutubeIE._get_requested_clients` (in `yt_dlp/extractor/youtube.py`) builds the list of Innertube clients from `self._configuration_arg('player_client')`, with special tokens:

```python
for client in self._configuration_arg('player_client'):
    if client == 'default':
        requested_clients.extend(self._DEFAULT_CLIENTS)
    elif client == 'all':
        requested_clients.extend(allowed_clients)
    elif client.startswith('-'):
        excluded_clients.append(client[1:])
    elif client not in allowed_clients:
        self.report_warning(f'Skipping unsupported client "{client}"')
    else:
        requested_clients.append(client)
```

The README documents the same semantics: `player_client` accepts `all`, `default`, and `-`-prefixed exclusions (e.g. `youtube:player_client=all,-web`), and lists the supported client names.

**YouTube — skipping checks.** `YoutubeTabIE._report_playlist_authcheck` reads the `skip` argument, scoped explicitly to the tab extractor:

```python
if 'authcheck' not in self._configuration_arg('skip', ie_key=YoutubeTabIE.ie_key()) and fatal:
    raise ExtractorError(
        f'{msg}. If you are not downloading private content, ...'
        ' pass "--extractor-args youtubetab:skip=authcheck" to skip this check',
        expected=True)
```

This is the `ie_key=` cross-extractor form of `_configuration_arg` in use.

**Crackle — geo fallback.** `CrackleIE._real_extract` uses the generic `get_param` rather than `_configuration_arg`:

```python
geo_bypass_country = self.get_param('geo_bypass_country', None)
countries = orderedSet((geo_bypass_country, 'US', 'AU', ...))
```

and later `ignore_no_formats = self.get_param('ignore_no_formats_error')`. These are top-level `YoutubeDL` params (documented in the `YoutubeDL` docstring as `geo_bypass_country` and `ignore_no_formats_error`), not per-extractor arguments — so Crackle's site-specific behavior is steered through the general parameter dict, not the `extractor_args` channel.

## 4. Adjacent mechanism: extractor selection

A related but distinct runtime control is which extractors are loaded at all. `YoutubeDL.add_default_info_extractors` resolves `self.params.get('allowed_extractors', ['default'])` through `orderedSet_from_options(..., use_regex=True)`, supporting `all`, `default`, `end`, regexes, and `-`-prefixed exclusions; the CLI option is `--use-extractors`/`--ies` (`dest='allowed_extractors'` in `create_parser`). This changes the extractor set rather than an individual extractor's arguments.

## 5. Plugin override hook (not an argument channel)

`InfoExtractor.__init_subclass__` accepts a `plugin_name` class keyword that replaces a built-in extractor with a subclass and records it in `_PLUGIN_OVERRIDES`. The README describes the same (`class MyPluginIE(ABuiltInIE, plugin_name='myplugin')`). This is a code-level substitution mechanism, not a runtime argument; the evidence does not show `_PLUGIN_OVERRIDES` being consulted by `_configuration_arg`.

## Scope caveats

- The README's "EXTRACTOR ARGUMENTS" section lists many per-site arguments (e.g. `generic`, `funimation`, `tiktok`, `soundcloud`), but the evidence only shows the *implementation* of the accessor and of the YouTube `player_client`/`skip` consumers; other extractors' call sites were not read.
- `_get_requested_clients` is shown only as an excerpt; the handling of the resulting `requested_clients`/`excluded_clients` beyond the loop is not in evidence.
- The evidence does not show any extractor reading `extractor_args` other than through `_configuration_arg`; whether any extractor accesses `params['extractor_args']` directly is not established here.

_11 piece(s) of evidence · 17.1s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q10

### Question

Where is the proxy configuration validation and error handling logic implemented in yt-dlp's networking architecture?

### Reference answer

Proxy configuration validation and error handling in yt-dlp is implemented through a layered design centered on the `_check_proxies` method of the `RequestHandler` base class in yt_dlp/networking/common.py : lines 278–314. This method performs proxy validation prior to request execution and is invoked by the networking subsystem for each request handler. Within `_check_proxies`, proxy URLs are validated against the handler-specific `_SUPPORTED_PROXY_SCHEMES` definition to ensure compatibility with the active backend at yt_dlp/networking/common.py : lines 283–291. The method also checks handler capabilities related to `ALL_PROXY` and `NO_PROXY` support before applying proxy settings. Malformed proxy URLs are detected using `urllib.request._parse_proxy`, which raises parsing errors for invalid proxy specifications at yt_dlp/networking/common.py : lines 304–309. Each concrete networking backend declares its supported proxy schemes explicitly. The `urllib` handler defines its supported schemes in yt_dlp/networking/_urllib.py : lines 334–424, the `requests` handler extends supported schemes in yt_dlp/networking/_requests.py : lines 255–367, and the `curlcffi` handler mirrors the `requests` proxy capabilities in yt_dlp/networking/_curlcffi.py : lines 109–254. These definitions are consulted during proxy validation to ensure backend compatibility. Proxy configuration originates from the command-line interface via the `--proxy` option defined in yt_dlp/options.py : lines 512–517. Parsed proxy values are exposed through the `YoutubeDL.proxies` property in yt_dlp/YoutubeDL.py : lines 4089–4102, which normalizes proxy parameters into the format consumed by the networking layer. Validation failures are reported using the `UnsupportedRequest` exception defined in yt_dlp/networking/exceptions.py : lines 25–27. The `RequestDirector`, defined in yt_dlp/networking/__init__.py : lines 4–11, coordinates request handler selection and propagates these exceptions when proxy validation fails, ensuring that invalid or unsupported proxy configurations are rejected before any network requests are issued.

### Our answer

# Proxy Configuration Validation and Error Handling in yt-dlp's Networking Architecture

Proxy handling in yt-dlp is split across three layers: **normalization** (in `YoutubeDL`/`utils.networking`), **validation** (in `RequestHandler`), and **per-handler error translation** (in each concrete handler's `_send`).

## 1. Normalization before validation — `clean_proxies`

`yt_dlp/utils/networking.py::clean_proxies` runs before any handler sees the proxy dict. It is invoked from two places in `YoutubeDL`:

- `YoutubeDL.build_request_director` — `clean_headers(headers)` then `clean_proxies(proxies, headers)` (evidence body 17).
- `YoutubeDL.urlopen` — `clean_proxies(proxies=req.proxies, headers=req.headers)` followed by `clean_headers(req.headers)` (evidence body 16).

`clean_proxies` performs these transformations:

- Pops the `Ytdl-Request-Proxy` header; if present, it clears the proxies dict and sets `proxies['all']` to that value (compat: takes preference over everything, including `NO_PROXY`).
- Maps the sentinel `'__noproxy__'` to `None`.
- Skips the `'no'` key (special case).
- For each non-`None` proxy URL, calls `urllib.request._parse_proxy(proxy_url)[0]` inside a `try/except ValueError`. On `ValueError` it **silently `continue`s** — the comment states invalid proxy URLs may come from unrelated environment variables (e.g. Colab's `COLAB_LANGUAGE_SERVER_PROXY`), and that "If the proxy is going to be used, the Request Handler proxy validation will handle it."
- If the parsed scheme is `None`, it prepends `http://`.
- Applies scheme replacements: `socks5` → `socks5h` (compat: socks5 was treated as socks5h) and `socks` → `socks4` (compat: non-standard).

So `clean_proxies` is deliberately lenient; the strict checks live in the handler.

## 2. Validation — `RequestHandler._check_proxies`

The core validation is `yt_dlp/networking/common.py::RequestHandler._check_proxies` (evidence body 1). It is called from `RequestHandler._validate` (evidence body 4):

```python
def _validate(self, request):
    self._check_url_scheme(request)
    self._check_proxies(request.proxies or self.proxies)
    extensions = request.extensions.copy()
    self._check_extensions(extensions)
    if extensions:
        raise UnsupportedRequest(f'Unsupported extensions: {", ".join(extensions.keys())}')
```

`_validate` is invoked via the public `RequestHandler.validate`, which is decorated with `@wrap_request_errors` (evidence body 2).

`_check_proxies` iterates `proxies.items()` and raises `UnsupportedRequest` in these cases:

- **`no` key**: if `_SUPPORTED_FEATURES` is not `None` and `Features.NO_PROXY` is not in it → `'"no" proxy is not supported'`.
- **`all` key**: if `_SUPPORTED_FEATURES` is not `None` and `Features.ALL_PROXY` is not in it → `'"all" proxy is not supported'`.
- **Scheme-less proxy**: if `urllib.request._parse_proxy(proxy_url)[0] is None` → `f'Proxy "{proxy_url}" missing scheme'`.
- **`ValueError` from `_parse_proxy`** (e.g. `/a/b/c`) → `f'Invalid proxy url "{proxy_url}": {e}'`.
- **Unsupported scheme**: if the lowercased `urlparse(proxy_url).scheme` is not in `_SUPPORTED_PROXY_SCHEMES` → `f'Unsupported proxy type: "{scheme}"'`.

Two early-exit paths skip checks:

- If `_SUPPORTED_URL_SCHEMES` is not `None` and `proxy_key` is neither in `_SUPPORTED_URL_SCHEMES` nor `'all'`, the entry is skipped — the comment explains this allows a proxy set for a protocol one handler supports while another handler doesn't support that protocol/proxy.
- If `_SUPPORTED_PROXY_SCHEMES is None`, scheme checks are skipped entirely.

The class docstring (evidence body 2) documents the contract: `_SUPPORTED_URL_SCHEMES`, `_SUPPORTED_PROXY_SCHEMES`, and `_SUPPORTED_FEATURES` drive these checks, and each may be `None` to disable them. It also documents the `all` and `no` proxy keys.

`UrllibRH` (evidence body 8) declares:

```python
_SUPPORTED_URL_SCHEMES = ('http', 'https', 'data', 'ftp')
_SUPPORTED_PROXY_SCHEMES = ('http', 'socks4', 'socks4a', 'socks5', 'socks5h')
_SUPPORTED_FEATURES = (Features.NO_PROXY, Features.ALL_PROXY)
```

## 3. Dispatch-level error handling — `RequestDirector.send`

`RequestDirector.send` (evidence body 3) drives validation and dispatch:

- Raises `RequestError('No request handlers configured')` if `self.handlers` is empty.
- For each handler from `self._get_handlers(request)`, calls `handler.validate(request)`; catches `UnsupportedRequest`, logs it, and appends to `unsupported_errors`.
- Calls `handler.send(request)`; re-raises `RequestError` as-is; catches any other `Exception`, logs it as an unexpected error, and appends to `unexpected_errors`.
- If no handler succeeds, raises `NoSupportingHandlers(unsupported_errors, unexpected_errors)`.

`YoutubeDL.urlopen` (evidence body 16) catches `NoSupportingHandlers` and inspects `e.unsupported_errors` (the excerpt shows it checking `ue.handler.RH_KEY == 'Urllib'` and a `'unsupported url scheme: "file"'` message).

## 4. Error wrapping — `wrap_request_errors`

`yt_dlp/networking/_helper.py::wrap_request_errors` (evidence body 7) is a decorator that catches `RequestError` and, if `e.handler is None`, sets `e.handler = self` before re-raising. It is applied to `RequestHandler.validate` and `RequestHandler.send` (evidence body 2), so validation and dispatch errors carry the responsible handler.

## 5. SOCKS proxy option parsing and its errors

`yt_dlp/networking/_helper.py::make_socks_proxy_opts` (evidence body 5) parses a SOCKS proxy URL:

- `socks5` → `ProxyType.SOCKS5`, `rdns=False`; `socks5h` → `SOCKS5`, `rdns=True`; `socks4` → `SOCKS4`, `rdns=False`; `socks4a` → `SOCKS4A`, `rdns=True`.
- Otherwise raises `ValueError(f'Unknown SOCKS proxy version: {url_components.scheme.lower()}')`.
- Returns a dict with `proxytype`, `addr`, `port` (default `1080`), `rdns`, `username`, `password` (username/password passed through `unquote_if_non_empty`).

This `ValueError` is exercised by `test/test_networking_utils.py::test_make_socks_proxy_unknown` (evidence body 15), which asserts `pytest.raises(ValueError, match='Unknown SOCKS proxy version: socks')` for `make_socks_proxy_opts('socks://127.0.0.1')`.

`create_socks_proxy_socket` (evidence body 6) builds the socket, calls `sock.setproxy(**connect_proxy_args)`, applies timeout/source_address, and on `OSError` closes the socket and re-raises.

## 6. Per-handler proxy error translation

Each concrete handler translates transport-level proxy failures into `ProxyError`:

- **`UrllibRH._send`** (evidence bodies 8/9): catches `urllib.error.URLError`; if `'tunnel connection failed' in str(cause).lower()` or `isinstance(cause, SocksProxyError)`, raises `ProxyError(cause=e)`. It also catches `(http.client.InvalidURL, ValueError)` and raises `RequestError(cause=e)` for validation errors (e.g. illegal control characters in the method).
- **`_curlcffi._send`** (evidence body 19): selects a proxy via `select_proxy(request.url, proxies=proxies)` (curl doesn't support per-protocol proxies), sets `CurlOpt.PROXY`, enables `CurlOpt.HTTPPROXYTUNNEL` for non-http schemes, sets `CurlOpt.PROXY_CAINFO` to `certifi.where()`, and disables proxy SSL verification when `self.verify` is false. It handles `'no'` via `CurlOpt.NOPROXY`. On `curl_cffi.requests.errors.RequestsError`, it maps `CurlECode.PROXY` or (`CurlECode.RECV_ERROR` with `'CONNECT'` in the message) to `ProxyError`.
- **`_websockets._send`** (evidence body 20): `proxy = select_proxy(request.url, self._get_proxies(request))`; if set, calls `make_socks_proxy_opts(proxy)` and `create_connection` with `create_socks_proxy_socket`. Catches `SocksProxyError` → `ProxyError(cause=e)`.
- **`_requests._new_conn`** (evidence body 18): uses `self._proxy_args['addr']`/`['port']` and `create_socks_proxy_socket`; catches `SocksProxyError` → `urllib3.exceptions.ProxyError(str(e), e)`, and `(socket.timeout, TimeoutError)` → `ConnectTimeoutError`.

## 7. urllib-specific proxy routing

`yt_dlp/networking/_urllib.py::proxy_open` (evidence body 11) selects a proxy with `select_proxy(req.get_full_url(), self.proxies)`; if `None`, returns. For SOCKS schemes (`socks4`, `socks4a`, `socks5`, `socks5h`) it adds the `Ytdl-socks-proxy` header and returns `None` (yt-dlp's http/https handlers wrap the socket with SOCKS); otherwise it delegates to `urllib.request.ProxyHandler.proxy_open`.

`make_socks_conn_class` (evidence body 10) calls `make_socks_proxy_opts(socks_proxy)` to build `proxy_args` and defines a `SocksConnection` subclass whose `connect` uses `create_connection` with `_create_socket_func` (the excerpt is truncated at that point).

## 8. Test-side proxy auth handling

`test/test_http_proxy.py::HTTPProxyAuthMixin` (evidence body 13) and its `do_proxy_auth` (evidence body 14) implement server-side proxy authentication for tests: they return `True` when both username and password are `None`; otherwise they read the `Proxy-Authorization` header, require a `Basic ` prefix, base64-decode and split on `:` (catching any exception → `proxy_auth_error()`), and compare against the expected credentials, calling `proxy_auth_error()` (which sends `407` with `Proxy-Authenticate: Basic realm="test http proxy"`) on mismatch.

## Summary of the layering

| Layer | Location | Responsibility |
|---|---|---|
| Normalization | `utils/networking.py::clean_proxies` (called from `YoutubeDL.build_request_director`, `YoutubeDL.urlopen`) | Scheme defaulting, `socks5`→`socks5h`/`socks`→`socks4` compat, `Ytdl-Request-Proxy` override, `__noproxy__` sentinel; silently skips invalid URLs |
| Validation | `networking/common.py::RequestHandler._check_proxies` via `_validate`/`validate` | Raises `UnsupportedRequest` for unsupported `no`/`all`, missing scheme, invalid URL, unsupported scheme |
| Dispatch | `networking/common.py::RequestDirector.send` | Collects `UnsupportedRequest`/unexpected errors, raises `NoSupportingHandlers` |
| Error attribution | `networking/_helper.py::wrap_request_errors` | Attaches handler to `RequestError` |
| SOCKS parsing | `networking/_helper.py::make_socks_proxy_opts` | Raises `ValueError` for unknown SOCKS versions |
| Per-handler translation | `_urllib.py`, `_curlcffi.py`, `_websockets.py`, `_requests.py` | Map transport failures to `ProxyError`/`RequestError`/`TransportError` |

**Scope note:** the evidence covers the handlers listed above (`UrllibRH`, `_curlcffi`, `_websockets`, `_requests`). It does not show the full bodies of `RequestDirector`, `select_proxy`, `ProxyHandler`, or the `_helper.py` module, so claims about those are limited to the lines quoted.

_20 piece(s) of evidence · 10.9s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_
