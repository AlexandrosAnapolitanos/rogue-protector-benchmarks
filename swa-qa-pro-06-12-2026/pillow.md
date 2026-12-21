# SWE-QA-Pro: python-pillow/Pillow

Run of 7 December 2026 on the rogue-protector QA.

## What was measured

- Benchmark: SWE-QA-Pro (`TIGER-Lab/SWE-QA-Pro-Bench`), 260 questions on 26 repositories.
- This file: the 10 questions of `python-pillow/Pillow` at commit
  `c4325c805e5909f0bf7201ce1f259bc34a1a49e0` (1,502 files: 279 Python, 84 C sources, C headers,
  103 `.rst`; the rest is mostly test images).
- **First repository with a second language (C).** It had been set aside for that reason. Nine of
  the ten references cite only Python and config files; Q4 cites three C files next to five Python
  files.
- Marking sheet: the benchmark's own. Five marks from 1 to 10 against the reference answer
  (correctness, completeness, relevance, clarity, reasoning), summed to a score out of 50.
- Each question was asked once. The change made after cekit Q10 (take places under the fill-up
  floor when there is no seed at all) was on; no question ended with 0 seeds, so it did not act.

## Two limits on these figures

1. **The judge is not the benchmark's judge.** The benchmark marks with OpenAI `gpt-5-2025-08-07`.
   These answers were marked by Claude, using the same sheet. The benchmark has no list of points an
   answer must contain: it is one free-text reference per question and a judge's five marks.
2. **10 questions of 260, one repository of 26.** The published figure for the whole benchmark
   (40.67, Claude Sonnet 4.5 with the benchmark's agent) is not the same measurement.

## How C was handled

No code was changed for this repository. From the log:

- **C files are in the index and are cut by unit**, like Python. Kinds seen among the scored
  places: `.c` function, macro, variable, typedef, whole file; `.h` prototype, macro, typedef,
  struct, constant.
- **C functions scored as seeds.** Q4: `font_render` 2.24 and `getfont` 2.18 in `src/_imagingft.c`.
  Q7: `ImagingZipEncode` 2.24 in `src/libImaging/ZipEncode.c`.
- **The chain followed C names across files.** In Q4 it went from `_imagingft.c` to
  `font_dealloc`, `font_getsize`, `font_getlength`, `text_layout_raqm`, the `FontObject` struct
  and `Font_Type`, and into the bundled library `src/thirdparty/raqm/raqm.c` (11 bodies added).
- **The writer read the C correctly.** Every C claim checked in Q4 holds: `font_dealloc` calls
  `FT_Done_Face` and frees `font_bytes` (line 1216), `FT_Reference_Face` follows the assignment in
  `_raqm_set_freetype_face` (raqm.c line 804), each glyph, stroker and bitmap is released on both
  the normal and the error path of `font_render`.

## How the claims were checked

About 160 concrete claims across the ten answers were checked in the source at the benchmark
commit: quoted Python in `Image.py`, `ImageFile.py`, the FITS, GRIB, HDF5, BUFR and WMF plugins,
quoted C in `_imagingft.c`, `raqm.c` and `ZipEncode.c`, the workflow files, the deprecation notes,
test bodies. Long answers were not checked sentence by sentence; the claims that carry the answer
were, plus a sample of the rest.

Found: 0 wrong facts. Two answers reach a conclusion opposite to the reference:

| Q | The answer | The reference | The code |
|---|---|---|---|
| 4 | The font code does not leak: every allocation shown has its release | Fonts leak because release depends on Python's garbage collection | The C code is as the answer says. The repository also has `Tests/test_font_leaks.py`, which the answer did not read. The reference's cause is an argument, not something a line of code states |
| 9 | The base classes enforce a consistent interface | The architecture does not ensure consistency: `is_animated` and `n_frames` exist only on some plugins, and the docs tell users to call `getattr` | The reference is right. `docs/reference/Image.rst` lines 339 to 365 say so, and that file was among the bodies the writer had |

In Q4 correctness was marked on the source; the other marks are against the reference.

## Settings

Semble 0.8.0 with one query (the question as asked); code, docs and config searched (548 files,
10,162 chunks; the lean index holds 1,502 files and 8,223 pieces); 40 places per round; seed line
at Jev score 1.9; go on until 5 seeds or 480 places; the fill-up: when the search ends under 5
seeds, the best-scored places under the line are taken as seeds, best first, up to 5, no lower
than 1.0 (`JEV_MIN_SCORE_LOW=1`), and under 1.0 only when there is no seed at all; chains of 2 hops
with triage; writer DeepSeek v4.1 flash through OpenRouter.

## Result

| Q | Correctness | Completeness | Relevance | Clarity | Reasoning | Score | Seeds over the line | Seeds added |
|---|---|---|---|---|---|---|---|---|
| 1 | 10 | 7 | 8 | 8 | 7 | 40 | 2 | 3 |
| 2 | 10 | 9 | 10 | 9 | 9 | 47 | 5 | 0 |
| 3 | 10 | 7 | 9 | 9 | 8 | 43 | 2 | 3 |
| 4 | 9 | 6 | 8 | 8 | 7 | 38 | 2 | 3 |
| 5 | 10 | 10 | 9 | 7 | 10 | 46 | 6 | 0 |
| 6 | 10 | 10 | 10 | 8 | 10 | 48 | 5 | 0 |
| 7 | 8 | 5 | 5 | 8 | 6 | 32 | 1 | 2 |
| 8 | 10 | 8 | 9 | 9 | 9 | 45 | 2 | 3 |
| 9 | 7 | 5 | 7 | 8 | 6 | 33 | 5 | 0 |
| 10 | 10 | 9 | 10 | 9 | 10 | 48 | 10 | 0 |
| **Mean** | 9.4 | 7.6 | 8.5 | 8.3 | 8.2 | **42.0** | | |

Total: 420 of 500. Eight answers are presentable to an end user. Q7 reaches the right conclusion
but most of it describes codecs that have nothing to do with the question. Q9 is well written and
wrong on its main point.

## What the fill-up did here

Bold = a place the reference answer uses that was not taken.

| Q | Seeds over the line | Seeds added (score) | Left just outside |
|---|---|---|---|
| 1 | 2 | `test_fromarray` 1.60, `Image.py` whole file 1.56, `test_roundtrip_eye` 1.24 | `test_1bit` 1.18; **`frombuffer`, `_conv_type_shape`** not in the top 7 |
| 2 | 5 | – | `test_stub_deprecated` 1.83 |
| 3 | 2 | `release-drafter.yml` job 1.36, `test-mingw.yml` jobs 1.29, `test.yml` job 1.28 | `test-mingw.yml` job 1.25; **`test-docker.yml`, `test-windows.yml`, `test-cygwin.yml`, `stale.yml`** not in the top 7 |
| 4 | 2 (both C functions) | `ImageFont.py` whole file 1.86, `font_variant` 1.80, `getmask2` 1.78 | **`TestTTypeFontLeak` 1.76**, **`FreeTypeFont` 1.74** |
| 5 | 6 | – | `format_description` 1.89 |
| 6 | 5 | – | `_load` 1.84 |
| 7 | 1 (`ImagingZipEncode`, C) | `ZIPSTATE` 1.26, `ImagingPackbitsDecode` 1.26 | under the floor: **`FitsImageFile` 0.91, `FitsImageFile._open` 0.86** |
| 8 | 2 | `IMAGING_CODEC_CONFIG` (C macro) 1.81, `_accept` 1.72, `FitsImageFile` 1.61 | `FitsImagePlugin.py` whole file 1.56 |
| 9 | 5 | – | `ImImageFile` 1.89, `TiffImageFile` 1.88 |
| 10 | 10 | – | – |

- **Q7 is the clearest judge loss of the run.** The question asks where compression is implemented
  in the FITS plugin. It is not implemented there; the proof is the FITS plugin itself, which
  builds one raw tile. The plugin scored 0.91 and 0.86, under the floor. A zlib encoder in C scored
  2.24, because it is about compression. So the writer got compression code from elsewhere and
  never saw the FITS plugin; it says "no FITS plugin source file" was among what it read.

## Cost and time

| Q | Seeds | Places scored | Chain verdicts | Bodies to the writer | Writer input (tokens) | Total time | Jev cost |
|---|---|---|---|---|---|---|---|
| 1 | 5 | 480 | 30 | 6 | 6,894 | 28.8 s | $0.0334 |
| 2 | 5 | 120 | 38 | 10 | 3,928 | 10.5 s | $0.0157 |
| 3 | 5 | 480 | 34 | 5 | 3,152 | 15.3 s | $0.0252 |
| 4 | 5 | 480 | 94 | 16 | 17,592 | 22.5 s | $0.0358 |
| 5 | 6 | 40 | 77 | 24 | 16,744 | 20.2 s | $0.0171 |
| 6 | 5 | 40 | 42 | 12 | 5,274 | 9.5 s | $0.0103 |
| 7 | 3 | 480 | 40 | 4 | 6,585 | 17.2 s | $0.0282 |
| 8 | 5 | 480 | 14 | 6 | 1,744 | 10.2 s | $0.0203 |
| 9 | 5 | 160 | 58 | 14 | 15,958 | 14.5 s | $0.0186 |
| 10 | 10 | 80 | 84 | 19 | 22,064 | 12.2 s | $0.0198 |
| **Mean** | | | | | **9,994** | **16.1 s** | **$0.0224** |

Q1 includes cutting 1,502 files (4.94 s), building the index (1.55 s) and 12.5 s of seed scoring.

## Where the 80 lost marks went

| Blame | Marks | Where |
|---|---|---|
| Writer | 50 | Q1 8, Q2 2, Q3 3, Q4 7, Q5 4, Q6 2, Q7 6, Q8 3, Q9 13, Q10 2 |
| Judge | 30 | Q1 2, Q2 1, Q3 4, Q4 5, Q7 12, Q8 2, Q9 4 |
| Search | 0 | |
| Chain | 0 | |

- **Writer (50).**
  - Q9 (13): the question says the architecture "ensures consistent API interfaces". The answer
    takes that as given and explains how. It names `n_frames` and `is_animated` on the GIF plugin
    as extras and does not see that they are the inconsistency, although the docs page that says
    "use `getattr`" was among its bodies.
  - Q1 (8): opens with "The evidence does not support the premise" and "no design rationale", then
    gives the reason the reference gives (two different mapping problems in two directions).
  - Q4 (7): denies the leak. Its reading of the C is correct; it did not have the leak test.
  - Q7 (6): two thirds of the answer describe the zlib and PackBits codecs.
- **Judge (30).**
  - Q7 (12): see above.
  - Q4 (5): the leak test class (1.76) and `FreeTypeFont` (1.74) were just under the five taken.
  - Q3 (4): three workflows that use the Codecov action were scored under the ones taken.
  - Q9 (4): the plugins the reference contrasts (JPEG, PNG, WebP) were not among the seeds.

## Where the seeds sat in Semble's ranking

| Q | Places scored | Ranks of the seeds over the line | Ranks of the seeds added | Bodies added by the chain |
|---|---|---|---|---|
| 1 | 480 | 1, 7 | 9, 11, 24 | 1 |
| 2 | 120 | 1, 2, 5, 7, 120 | – | 5 |
| 3 | 480 | 7, 8 | 21, 69, 157 | 0 |
| 4 | 480 | 55, 85 | 44, 71, 110 | 11 |
| 5 | 40 | 1, 10, 14, 15, 17, 24 | – | 18 |
| 6 | 40 | 3, 9, 10, 12, 16 | – | 7 |
| 7 | 480 | 35 | 50, 446 | 1 |
| 8 | 480 | 3, 4 | 1, 2, 75 | 1 |
| 9 | 160 | 56, 85, 130, 133, 142 | – | 9 |
| 10 | 80 | 12, 28, 33, 37, 44, 47, 49, 59, 60, 64 | – | 9 |

## Observations

1. **C needs no extra code to be searched, scored, followed and read.** See "How C was handled".
   The loss on the C question (Q4, 38) is the same kind of loss as on Python questions: a "why"
   whose premise the writer rejects, and one place just under the line.
2. **Absence again** (Q7). Fourth case after cekit Q10, responses Q4 and responses Q7: the thing
   asked about is not there, the place that would prove it scores low because it says nothing
   about the topic, and a place elsewhere that does talk about the topic scores high.
3. **A premise the writer should have rejected, and did not** (Q9). In dwave-cloud-client, geopandas
   and responses the writer rejected premises the references accept. Here it accepted one the
   reference rejects. In both directions it follows what the retrieved code looks like, and the
   seeds here were base classes full of shared defaults.
4. **Six questions on one small area** (the FITS plugins: Q2, Q5, Q6, Q7, Q8, Q10). Four scored 45
   to 48 from nearly the same seeds. The two that ask about something absent (Q7) or partly absent
   (Q8) scored 32 and 45.

## Twenty-three repositories, all with the fill-up

| | sphinx | numba | pennylane | yt-dlp | checkov | frictionless-py | web3.py | sanic | seaborn | xarray | docker-py | tox | pint | jsonargparse | mkdocs | cekit | dwave-cloud-client | geopandas | pybryt | qibo | fitbenchmarking | responses | Pillow |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Mean score | 45.3 | 44.8 | 45.5 | 45.8 | 38.9 | 45.6 | 42.8 | 43.8 | 43.2 | 42.9 | 45.0 | 43.6 | 45.1 | 44.8 | 42.3 | 42.7 | 42.7 | 44.8 | 45.2 | 43.8 | 44.7 | 43.3 | 42.0 |
| Questions with no seed over the line | 0 | 0 | 2 | 0 | 4 | 2 | 4 | 1 | 2 | 1 | 0 | 1 | 1 | 0 | 2 | 2 | 0 | 1 | 0 | 1 | 1 | 1 | 0 |
| Mean time | 14.5 s | 16.1 s | 14.5 s | 14.8 s | 11.4 s | 13.7 s | 12.6 s | 15.2 s | 13.1 s | 12.4 s | 9.0 s | 12.7 s | 10.5 s | 13.4 s | 18.4 s | 16.3 s | 12.2 s | 14.7 s | 10.6 s | 15.0 s | 15.4 s | 13.9 s | 16.1 s |
| Mean Jev cost | $0.069 | $0.043 | $0.030 | $0.037 | $0.0125 | $0.022 | $0.024 | $0.025 | $0.016 | $0.025 | $0.012 | $0.017 | $0.014 | $0.018 | $0.040 | $0.0132 | $0.0138 | $0.0250 | $0.0085 | $0.0170 | $0.0166 | $0.0093 | $0.0224 |
| Mean writer input (tokens) | 13,585 | 42,455 | 19,449 | 28,208 | 5,971 | 10,817 | 15,071 | 26,571 | 8,933 | 14,058 | 10,477 | 12,106 | 11,462 | 19,089 | 2,845 | 7,526 | 10,284 | 9,593 | 7,332 | 6,767 | 10,358 | 3,234 | 9,994 |

The yt-dlp time, cost and input figures are from its first run; only its Q8 was rerun with the fill-up.
The cekit figures count the second run of Q10. The fitbenchmarking figures count the second run of Q7.

Two hundred and thirty questions, twenty-three repositories, with the fill-up: 10,086 of 11,500, a mean of **43.9**.

| | Questions | Score | Mean |
|---|---|---|---|
| With at least one seed over the line | 204 | 9,062 of 10,200 | 44.4 |
| With no seed over the line (fill-up only) | 26 | 1,024 of 1,300 | 39.4 |