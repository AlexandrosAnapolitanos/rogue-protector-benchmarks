# SWE-QA-Pro: geopandas/geopandas

Run of 7 December 2026 on the rogue-protector QA.

## What was measured

- Benchmark: SWE-QA-Pro (`TIGER-Lab/SWE-QA-Pro-Bench`), 260 questions on 26 repositories.
- This file: the 10 questions of `geopandas/geopandas` at commit
  `7d460d9efff57720c970fd6a040914286846c589` (384 files, 85 of them Python).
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

## How the claims were checked

About 160 concrete claims across the ten answers were checked in the source at the benchmark
commit: quoted code in `array.py`, `sindex.py`, `explore.py`, `plotting.py`, `io/file.py`,
`io/arrow.py`, `io/util.py` and `tools/geocoding.py`, line numbers, default values, test names.
Long answers were not checked sentence by sentence; the claims that carry the answer were, plus a
sample of the rest.

Found: 1 wrong fact.

| Q | What | Kind |
|---|---|---|
| 7 | Says the `style_function` is called "once per feature on the client side" as a "Python-in-JS callback". folium runs the style function in Python, once per feature, when the map is rendered; the browser gets the resulting styles | wrong fact |

### Two references that do not match the code

| Q | The reference says | The code at the benchmark commit |
|---|---|---|
| 10 | geopandas sends a request with the header `Range: bytes=0-1` and checks for status `206` | `io/file.py` line 288 opens the URL with `urllib.request.urlopen` and checks `response.headers.get("Accept-Ranges") == "bytes"`. There is no `Range` header and no `206` in the file. The answer describes the code as it is |
| 5 | keyword arguments are forwarded into `Table.to_pandas` | `io/arrow.py` line 527 calls `table_attr.to_pandas()` with no arguments; the keyword arguments go to `pyarrow.parquet.read_table`. The answer says this |

In both, correctness was marked on the source. A judge that only compares with the reference
would mark these two answers lower.

## Settings

Semble 0.8.0 with one query (the question as asked); code, docs and config searched (160 files,
2,827 chunks; the lean index holds 384 files and 2,618 pieces); 40 places per round; seed line at
Jev score 1.9; go on until 5 seeds or 480 places; the fill-up: when the search ends under 5 seeds,
the best-scored places under the line are taken as seeds, best first, up to 5, no lower than 1.0
(`JEV_MIN_SCORE_LOW=1`), and under 1.0 only when there is no seed at all; chains of 2 hops with
triage; writer DeepSeek v4.1 flash through OpenRouter.

## Result

| Q | Correctness | Completeness | Relevance | Clarity | Reasoning | Score | Seeds over the line | Seeds added |
|---|---|---|---|---|---|---|---|---|
| 1 | 10 | 9 | 9 | 9 | 10 | 47 | 4 | 1 |
| 2 | 9 | 6 | 7 | 8 | 6 | 36 | 1 | 4 |
| 3 | 10 | 10 | 9 | 9 | 10 | 48 | 1 | 4 |
| 4 | 10 | 9 | 9 | 9 | 9 | 46 | 2 | 3 |
| 5 | 10 | 8 | 9 | 9 | 9 | 45 | 0 | 5 |
| 6 | 10 | 10 | 10 | 9 | 10 | 49 | 3 | 2 |
| 7 | 8 | 9 | 6 | 7 | 8 | 38 | 4 | 1 |
| 8 | 10 | 10 | 9 | 9 | 10 | 48 | 2 | 3 |
| 9 | 10 | 9 | 9 | 9 | 10 | 47 | 3 | 2 |
| 10 | 10 | 8 | 9 | 8 | 9 | 44 | 1 | 2 |
| **Mean** | 9.7 | 8.8 | 8.6 | 8.6 | 9.1 | **44.8** | | |

Total: 448 of 500. All ten answers are presentable to an end user.

## What the fill-up did here

All ten questions went to 480 places: none had 5 seeds over the line. Bold = a place the reference
answer uses that was not taken.

| Q | Seeds over the line | Seeds added (score) | Left just outside |
|---|---|---|---|
| 1 | 4 | `_geom_equals_mask` 1.84 | `geom_equals_exact` 1.82, `geom_equals` 1.79, `__ne__` 1.74 |
| 2 | 1 | `SpatialIndex` 1.85, `GeometryArray.sindex` 1.76, `SpatialIndex.query` 1.74, `SpatialIndex.__init__` 1.74 | `_overlay_intersection` 1.65; **`base.py` `sindex` 1.58** |
| 3 | 1 | `_explore` 1.87, `_explore_geoseries` 1.69, `DPI` in a doc example 1.46, `_tooltip_popup` 1.29 | `GeoSeries.explore` 1.25 |
| 4 | 2 | `plot_series` 1.23, two tests 1.14 and 1.10 | `_plot_polygon_collection` 1.08; **`geodataframe.py` `plot` 1.01** |
| 5 | 0 | `_read_parquet` 1.49, `io/arrow.py` whole file 1.43, `_arrow_to_geopandas` 1.30, `arrow_to_geopandas` 1.22, `GeometryArray.astype` 1.15 | `_from_sequence_of_strings` 1.15 |
| 6 | 3 | `test_forward` 1.20, `test_reverse` 1.17 | `_get_throttle_time` 1.12 |
| 7 | 4 | `plot_dataframe` 1.86 | `plot_series` 1.77; **`geodataframe.py` `to_json` was not in the top 14** |
| 8 | 2 | `plot_dataframe` 1.50, two tests 1.45 and 1.40 | `test_categorical_legend` 1.24 |
| 9 | 3 | `test_colorbar_max_labels` 1.50, `_plot_polygon_collection` 1.29 | `test_colorbar` 1.19 |
| 10 | 1 | `_get_filesystem_path` 1.06, `CURLSCHEMES` 1.04 | `_parse_uri` 0.99, `SCHEMES` 0.97; **`_read_file_fiona` 0.89** (all under the floor) |

- Q5 had no seed over the line and scored 45. The five places taken were the right ones.
- In Q3 the answer needed one place (`_MAP_KWARGS`, 2.96, rank 37) and its user (`_explore`). One
  of the four places added was a constant from a documentation example; the answer names it and
  says it is unrelated.

## Cost and time

| Q | Seeds | Places scored | Chain verdicts | Bodies to the writer | Writer input (tokens) | Total time | Jev cost |
|---|---|---|---|---|---|---|---|
| 1 | 5 | 480 | 25 | 8 | 4,783 | 21.5 s | $0.0215 |
| 2 | 5 | 480 | 37 | 8 | 7,518 | 13.8 s | $0.0255 |
| 3 | 5 | 480 | 14 | 5 | 9,045 | 9.5 s | $0.0232 |
| 4 | 5 | 480 | 37 | 6 | 14,991 | 15.1 s | $0.0269 |
| 5 | 5 | 480 | 31 | 7 | 5,496 | 13.4 s | $0.0226 |
| 6 | 5 | 480 | 14 | 5 | 2,342 | 12.1 s | $0.0212 |
| 7 | 5 | 480 | 46 | 9 | 17,485 | 17.5 s | $0.0332 |
| 8 | 5 | 480 | 29 | 5 | 13,909 | 15.3 s | $0.0266 |
| 9 | 5 | 480 | 30 | 7 | 16,107 | 13.4 s | $0.0270 |
| 10 | 3 | 480 | 27 | 6 | 4,249 | 15.7 s | $0.0226 |
| **Mean** | | | | | **9,593** | **14.7 s** | **$0.0250** |

Q1 includes building the index. `_explore` (about 730 lines) and `plot_dataframe` (about 480
lines) are single pieces; they were a body in five questions, which is why 5 to 9 bodies cost
14,000 to 17,000 tokens there.

## Where the 52 lost marks went

| Blame | Marks | Where |
|---|---|---|
| Writer | 42 | Q1 3, Q2 12, Q3 1, Q4 3, Q5 5, Q6 1, Q7 8, Q8 2, Q9 3, Q10 4 |
| Judge | 10 | Q2 2, Q3 1, Q4 1, Q7 4, Q10 2 |
| Search | 0 | |
| Chain | 0 | |

- **Writer (42).**
  - Q2 (12): "The evidence does not support the premise of the question." It then lists the very
    facts the reference builds its answer from: the index is built lazily and cached on the object,
    built in one shot from the whole array, and the query result is post-processed in Python. It
    will not call them scaling limits. The same thing happened in dwave-cloud-client Q6 and Q9.
  - Q7 (8): the wrong claim that style functions run in the browser, and two sections (5 and 6)
    about the matplotlib plotting helpers, which `explore()` does not call. The answer says so
    itself ("analogous").
  - The rest: closing lists of what was not read, and length.
- **Judge (10).**
  - Q7 (4): three matplotlib helpers (`_plot_polygon_collection` 2.04, `_plot_linestring_collection`
    1.95, `_plot_point_collection` 1.93) scored over the line for a question about `explore()`.
    They fed the two off-topic sections.
  - Q2 (2): the `sindex` property in `base.py`, which the reference cites, scored 1.58.
  - Q10 (2): `_read_file_fiona`, where the choice between a path and downloaded bytes is made,
    scored 0.89.
  - Q3 (1), Q4 (1): see the fill-up table.

## Where the seeds sat in Semble's ranking

| Q | Places scored | Ranks of the seeds over the line | Ranks of the seeds added | Bodies added by the chain |
|---|---|---|---|---|
| 1 | 480 | 20, 31, 44, 68 | 87 | 3 |
| 2 | 480 | 385 | 20, 70, 71, 121 | 3 |
| 3 | 480 | 37 | 1, 2, 25, 70 | 0 |
| 4 | 480 | 3, 5 | 1, 164, 327 | 1 |
| 5 | 480 | – | 14, 65, 77, 355, 413 | 2 |
| 6 | 480 | 2, 3, 5 | 13, 15 | 0 |
| 7 | 480 | 103, 413, 437, 457 | 186 | 4 |
| 8 | 480 | 1, 39 | 5, 8, 15 | 0 |
| 9 | 480 | 3, 4, 15 | 28, 306 | 2 |
| 10 | 480 | 6 | 32, 35 | 3 |

In Q7 the one right seed (`_explore`) sat at rank 103, and in Q2 the only seed over the line sat at
rank 385. Without the rounds after the first 40 places, both questions would have had no seed from
the line.

## Observations

1. **Two answers are right where the reference is wrong** (Q10, Q5). This is the first repository
   where that was found. It matters for the second limit above: a judge that trusts the reference
   will punish a correct answer.
2. **"Fails to scale" questions split in two.** Q9 (47) and Q7 (38) name the cost in the code. Q2
   (36) refuses the premise. The difference: in Q9 the cost is a visible loop (one legend entry per
   category); in Q2 it is a design property (a cache per object, a one-shot build), and the writer
   does not treat a design property as a cause unless a comment says so.
3. **Very large functions as one piece.** `_explore` was the place for four questions and each time
   the writer found the right 10 to 30 lines in it. The cost is tokens, not marks.
4. **No question had 5 seeds in the first 40 places.** Every question paid for 480 places
   (about $0.019 each). This is the highest steady Jev cost after sphinx, numba and mkdocs.

## Eighteen repositories, all with the fill-up

| | sphinx | numba | pennylane | yt-dlp | checkov | frictionless-py | web3.py | sanic | seaborn | xarray | docker-py | tox | pint | jsonargparse | mkdocs | cekit | dwave-cloud-client | geopandas |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Mean score | 45.3 | 44.8 | 45.5 | 45.8 | 38.9 | 45.6 | 42.8 | 43.8 | 43.2 | 42.9 | 45.0 | 43.6 | 45.1 | 44.8 | 42.3 | 42.7 | 42.7 | 44.8 |
| Questions with no seed over the line | 0 | 0 | 2 | 0 | 4 | 2 | 4 | 1 | 2 | 1 | 0 | 1 | 1 | 0 | 2 | 2 | 0 | 1 |
| Mean time | 14.5 s | 16.1 s | 14.5 s | 14.8 s | 11.4 s | 13.7 s | 12.6 s | 15.2 s | 13.1 s | 12.4 s | 9.0 s | 12.7 s | 10.5 s | 13.4 s | 18.4 s | 16.3 s | 12.2 s | 14.7 s |
| Mean Jev cost | $0.069 | $0.043 | $0.030 | $0.037 | $0.0125 | $0.022 | $0.024 | $0.025 | $0.016 | $0.025 | $0.012 | $0.017 | $0.014 | $0.018 | $0.040 | $0.0132 | $0.0138 | $0.0250 |
| Mean writer input (tokens) | 13,585 | 42,455 | 19,449 | 28,208 | 5,971 | 10,817 | 15,071 | 26,571 | 8,933 | 14,058 | 10,477 | 12,106 | 11,462 | 19,089 | 2,845 | 7,526 | 10,284 | 9,593 |

The yt-dlp time, cost and input figures are from its first run; only its Q8 was rerun with the fill-up.
The cekit figures count the second run of Q10.

One hundred and eighty questions, eighteen repositories, with the fill-up: 7,896 of 9,000, a mean of **43.9**.

| | Questions | Score | Mean |
|---|---|---|---|
| With at least one seed over the line | 157 | 6,996 of 7,850 | 44.6 |
| With no seed over the line (fill-up only) | 23 | 900 of 1,150 | 39.1 |