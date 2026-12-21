# SWE-QA-Pro: pydata/xarray

Run of 6 December 2026 on the rogue-protector QA.

## What was measured

- Benchmark: SWE-QA-Pro (`TIGER-Lab/SWE-QA-Pro-Bench`), 260 questions on 26 repositories.
- This file: the 10 questions of `pydata/xarray` at commit
  `82fd8320b1be7a434effd247baf07004b66b802f` (225 files, 135 of them Python).
- Marking sheet: the benchmark's own. Five marks from 1 to 10 against the reference answer
  (correctness, completeness, relevance, clarity, reasoning), summed to a score out of 50.
- Each question was asked once, with the fill-up on from the start.

## Two limits on these figures

1. **The judge is not the benchmark's judge.** The benchmark marks with OpenAI `gpt-5-2025-08-07`.
   These answers were marked by Claude, using the same sheet. The benchmark has no list of points an
   answer must contain: it is one free-text reference per question and a judge's five marks.
2. **10 questions of 260, one repository of 26.** The published figure for the whole benchmark
   (40.67, Claude Sonnet 4.5 with the benchmark's agent) is not the same measurement.

## How the claims were checked

About 180 concrete claims across the ten answers were checked in the source at the benchmark
commit: quoted code, class and function names, line numbers, error texts, test names. Long answers
were not checked sentence by sentence; the claims that carry the answer were, plus a sample of the rest.

Found: 2 wrong facts, and 2 answers that end by saying the question cannot be answered.

| Q | What | Kind |
|---|---|---|
| 2 | "older rasterio CRS objects expose `to_proj4()`, newer ones `to_string()`"; it is the other way round, `to_proj4()` is the newer method and `to_string()` the fallback | wrong fact |
| 4 | "no copy of the attrs dict is made" by `Variable(..., attrs=var.attrs)`, and the same for `_copy_attrs_from`; the `attrs` setter does `OrderedDict(value)` (`variable.py` line 726), so each one is a new copy | wrong fact |
| 5 | "the evidence does not establish a documented reason"; the reason is in `doc/whats-new.rst` lines 355–356 | no answer to the "why" |
| 9 | "the question's premise is not addressed by the evidence", after an answer that covers every point of the reference | denial after a full answer |

## Settings

Semble 0.8.0 with one query (the question as asked); code, docs and config searched (189 files,
4,929 chunks); 40 places per round; seed line at Jev score 1.9; go on until 5 seeds or 480 places;
the fill-up: when the search ends under 5 seeds, the best-scored places under the line are taken as
seeds, best first, up to 5, no lower than 1.0 (`JEV_MIN_SCORE_LOW=1`); chains of 2 hops with triage;
writer DeepSeek v4.1 flash through OpenRouter.

## Result

**42.9 of 50** (429 of 500).

| Q | Correct | Complete | Relevant | Clear | Reasoning | Score | Seeds over the line | Seeds added |
|---|---|---|---|---|---|---|---|---|
| 1 | 10 | 8 | 9 | 8 | 9 | 44 | 0 | 5 |
| 2 | 9 | 9 | 9 | 8 | 9 | 44 | 2 | 3 |
| 3 | 10 | 7 | 10 | 9 | 9 | 45 | 1 | 2 |
| 4 | 7 | 7 | 8 | 7 | 7 | 36 | 3 | 2 |
| 5 | 9 | 5 | 7 | 8 | 6 | 35 | 1 | 1 |
| 6 | 10 | 9 | 9 | 8 | 9 | 45 | 9 | – |
| 7 | 9 | 8 | 10 | 9 | 9 | 45 | 7 | – |
| 8 | 10 | 8 | 9 | 9 | 9 | 45 | 5 | – |
| 9 | 9 | 9 | 8 | 7 | 9 | 42 | 4 | 1 |
| 10 | 10 | 9 | 10 | 9 | 10 | 48 | 6 | – |
| **Mean** | **9.3** | **7.9** | **8.9** | **8.2** | **8.6** | **42.9** | | |

No answer was written without evidence. Eight are presentable. Q5 is not (it gives no reason to a
"why" question). Q4 is half presentable: its structure is right, its main claim about copies is wrong.

## What the fill-up did here

Six questions ended the search under 5 seeds, the most of any repository so far.

| Q | Seeds over the line | Seeds added (score, place, rank) | Left just outside (score) |
|---|---|---|---|
| 1 | none | 1.79 `missing.interp` (3); 1.78 `Dataset._copy_attrs_from` (223); 1.71 `apply_dataset_vfunc` (47); 1.65 `Dataset.interp` (29); 1.57 `apply_dataarray_vfunc` (268) | 1.53 `interp_na`; **1.51 `test_interp.py` `test_dataset`**; **0.89 `open_rasterio`** |
| 2 | `open_rasterio`, gallery `lat` | 1.78 gallery `lon` (20); 1.53 `test_platecarree` (26); 1.51 `test_non_rectilinear` (14) | **1.49 `test_rasterio_vrt`**; 1.40 `test_rasterio_vrt_network` |
| 3 | `open_rasterio` | 1.17 gallery `lat` (22); 1.00 `test_rasterio_vrt` (15) | 0.98 `test_platecarree` (under the floor) |
| 4 | `missing.interp`, `apply_dataset_vfunc`, `Dataset.interp` | 1.87 `DataArray.interp` (304); 1.86 `DataArray.interp_like` (139) | 1.84 `quantile`; 1.82 `Dataset._replace`; **1.46 `Variable.__init__`** |
| 5 | `open_rasterio` | 1.08 `test_platecarree` (9) | 0.96 `test_ENVI_tags`; **0.72 `doc/whats-new.rst`** (all under the floor) |
| 9 | `DaskIndexingAdapter`, `_broadcast_indexes_vectorized`, `_decompose_vectorized_indexer`, `_decompose_outer_indexer` | 1.86 `Variable._broadcast_indexes` (46) | **1.84 `explicit_indexing_adapter`**; 1.83 `_arrayize_vectorized_indexer` |

In bold: the places the reference answer is built on that were not taken.

- **Q1 is the fill-up working.** No place reached the line. The two functions the reference is
  built on were taken at 1.79 and 1.65, and the chain brought `_replace` (accepted at 0.83). Score 44.
- **Q1 also shows its cost.** Three of the five added seeds are the `apply_ufunc` path
  (`_copy_attrs_from`, `apply_dataset_vfunc`, `apply_dataarray_vfunc`). `interp` does not use it. The
  answer spends a section on it and then says so.
- **Q4: `DataArray.interp` gives the temporary-Dataset round trip**, which the reference also cites.
- **Q9: `_broadcast_indexes` is the first step of the reference's answer.**
- **Q3 and Q5 could not be filled.** Only 3 and 2 places of 480 scored 1.0 or more.

## Cost and time

| Q | Seeds | Places scored | Bodies to the writer | Writer input (tokens) | Total time | Jev cost |
|---|---|---|---|---|---|---|
| 1 | 5 | 480 | 10 | 11,185 | 17.3 s | $0.0305 |
| 2 | 5 | 480 | 7 | 5,225 | 14.1 s | $0.0361 |
| 3 | 3 | 480 | 3 | 2,866 | 10.4 s | $0.0227 |
| 4 | 5 | 480 | 22 | 23,576 | 16.1 s | $0.0317 |
| 5 | 2 | 480 | 2 | 2,715 | 10.4 s | $0.0230 |
| 6 | 9 | 40 | 64 | 60,404 | 14.2 s | $0.0507 |
| 7 | 7 | 40 | 7 | 4,579 | 8.8 s | $0.0078 |
| 8 | 5 | 40 | 7 | 4,465 | 7.6 s | $0.0085 |
| 9 | 5 | 480 | 19 | 12,332 | 15.2 s | $0.0268 |
| 10 | 6 | 80 | 23 | 13,235 | 9.4 s | $0.0114 |
| **Sum** | 52 | 3,080 | 164 | 140,582 | **123.5 s** | **$0.249** |
| **Mean** | | 308 | | 14,058 | **12.4 s** | **$0.025** |

Q6 alone is 43% of the writer input: the chain added 55 bodies to 9 seeds.
Q1 includes the first index build and cut of the repository (index 0.96 s, cutting 1.12 s for 225 files).
The writer's own cost is not in these figures; it was not recorded. The writer wrote 16,390 tokens in all.

## Where the 71 lost marks went

| Cause | Marks | What it is |
|---|---|---|
| Writer | 47 | Q4: states that attrs are not copied, without having read the setter, and argues against the question (10); Q9: says five times that "quadratic" is not proven and ends by denying the question (8); Q3: misses the second conversion, which is in the piece it had (5); Q2: reversed rasterio versions and a long part on coordinates (5); Q6: 2,633 tokens that read as a list (5); Q5: turns "no reason found" into four paragraphs (4); Q1: a section on a path it then calls unused (4); small items in Q7, Q8, Q10 (6) |
| Judge (Jev) | 14 | Q5: `doc/whats-new.rst` at 0.72 (11); Q1: `test_dataset` at 1.51, under the fifth seed at 1.57 (2); Q2: `test_rasterio_vrt` at 1.49, under the fifth seed at 1.51 (1) |
| Chain | 10 | Q4: the `Variable` class was reached at hop 2 and the judge chose to follow `attrs`, but the hops end there, so the setter was never read (4); Q7: all seven seeds are in `api.py`, nothing added, the backend constructors not reached (3); Q8: followed `dask_array_type` and did not reach `pycompat.py` (3) |

## Where the seeds sat in Semble's ranking

| Q | Places scored | Ranks of the seeds over the line | Ranks of the seeds added | Leads added by the chain |
|---|---|---|---|---|
| 1 | 480 | none | 3, 29, 47, 223, 268 | 5 |
| 2 | 480 | 2, 21 | 14, 20, 26 | 2 |
| 3 | 480 | 1 | 15, 22 | 0 |
| 4 | 480 | 15, 79, 196 | 139, 304 | 17 |
| 5 | 480 | 1 | 9 | 0 |
| 6 | 40 | 14, 16, 19, 20, 21, 25, 33, 35, 37 | – | 55 |
| 7 | 40 | 1, 2, 3, 7, 8, 29, 30 | – | 0 |
| 8 | 40 | 2, 3, 6, 22, 39 | – | 2 |
| 9 | 480 | 23, 62, 350, 383 | 46 | 14 |
| 10 | 80 | 7, 14, 15, 20, 58, 59 | – | 17 |

- Of the 38 seeds over the line, 31 sat in the first 40 places.
- Three seeds are whole-file pieces of files that are also present as their own classes and
  functions: `backends/api.py` (Q7, 2.40), `ufuncs.py` (Q8, 2.44), `core/variable.py` (Q8, 2.17).

## Observations

1. **The release notes are one piece of 151,477 characters.** Q5 asks why PROJ.4 is preferred. The
   answer is two lines of `doc/whats-new.rst` (a fix for rasterio 1.0.14+). The file is 3,632 lines
   and was scored as one place, at 0.72. In Q7 the chain did open it in 4 parts and read one.
   Same shape as web3.py Q7 and seaborn Q6: the "why" is in the release notes and the notes lose.
2. **Five questions are about two functions.** Q1 and Q4 are about `interp`; Q2, Q3 and Q5 are about
   20 lines of `open_rasterio`. When the whole answer is in one function, there is nothing to fill
   up with: Q3 found 3 places over 1.0 and Q5 found 2.
3. **The writer states what it has not read.** Q4 says the attrs dict is passed "by reference, no
   copy". The setter that copies it was not in its evidence. Elsewhere in the same answer it lists
   nine functions as "not in the evidence"; this one it asserted.
4. **A full answer can still end as a denial.** Q9 has every step of the reference (vectorized
   broadcast, decomposition into backend and in-memory indexers, the dask axis-by-axis fallback) and
   adds the span-covering slices and the `gains` heuristic. Its last line says the premise is not
   addressed. Same writer habit as sanic Q8 and seaborn Q6.
5. **55 leads from 9 seeds is too many for one answer** (Q6). All claims checked are true, the
   reference's points are there, and the result still reads as an inventory of 60,404 tokens of evidence.

## Ten repositories, all with the fill-up

| | sphinx | numba | pennylane | yt-dlp | checkov | frictionless-py | web3.py | sanic | seaborn | xarray |
|---|---|---|---|---|---|---|---|---|---|---|
| Mean score | 45.3 | 44.8 | 45.5 | 45.8 | 38.9 | 45.6 | 42.8 | 43.8 | 43.2 | 42.9 |
| Questions with no seed over the line | 0 | 0 | 2 | 0 | 4 | 2 | 4 | 1 | 2 | 1 |
| Mean time | 14.5 s | 16.1 s | 14.5 s | 14.8 s | 11.4 s | 13.7 s | 12.6 s | 15.2 s | 13.1 s | 12.4 s |
| Mean Jev cost | $0.069 | $0.043 | $0.030 | $0.037 | $0.0125 | $0.022 | $0.024 | $0.025 | $0.016 | $0.025 |
| Mean writer input | 13,585 tokens | 42,455 tokens | 19,449 tokens | 28,208 tokens | 5,971 tokens | 10,817 tokens | 15,071 tokens | 26,571 tokens | 8,933 tokens | 14,058 tokens |

The yt-dlp time, cost and input figures are from its first run; only its Q8 was rerun with the fill-up.

One hundred questions, ten repositories, with the fill-up: 4,386 of 5,000, a mean of **43.9**.

| | Questions | Score | Mean |
|---|---|---|---|
| With at least one seed over the line | 84 | 3,775 of 4,200 | 44.9 |
| With no seed over the line (fill-up only) | 16 | 611 of 800 | 38.2 |