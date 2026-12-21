# SWE-QA-Pro: hgrecco/pint

Run of 6 December 2026 on the rogue-protector QA.

## What was measured

- Benchmark: SWE-QA-Pro (`TIGER-Lab/SWE-QA-Pro-Bench`), 260 questions on 26 repositories.
- This file: the 10 questions of `hgrecco/pint` at commit
  `5bdf0109576b423823fd67fd5eaabe0ce4d02fc6` (123 files, 59 of them Python).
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

About 190 concrete claims across the ten answers were checked in the source at the benchmark
commit: quoted code, class declarations, line numbers, workflow steps, the `bors.toml` settings,
test assertions, sentences quoted from the docs. Long answers were not checked sentence by
sentence; the claims that carry the answer were, plus a sample of the rest.

Found: no wrong fact. Two inferences in Q2 are presented as such by the answer itself.

## Settings

Semble 0.8.0 with one query (the question as asked); code, docs and config searched (97 files,
1,479 chunks); 40 places per round; seed line at Jev score 1.9; go on until 5 seeds or 480 places;
the fill-up: when the search ends under 5 seeds, the best-scored places under the line are taken as
seeds, best first, up to 5, no lower than 1.0 (`JEV_MIN_SCORE_LOW=1`); chains of 2 hops with triage;
writer DeepSeek v4.1 flash through OpenRouter.

## Result

**45.1 of 50** (451 of 500). The best of the thirteen repositories.

| Q | Correct | Complete | Relevant | Clear | Reasoning | Score | Seeds over the line | Seeds added |
|---|---|---|---|---|---|---|---|---|
| 1 | 10 | 9 | 9 | 8 | 9 | 45 | 10 | – |
| 2 | 9 | 9 | 9 | 9 | 9 | 45 | 5 | – |
| 3 | 10 | 10 | 10 | 9 | 9 | 48 | 5 | – |
| 4 | 10 | 8 | 9 | 8 | 9 | 44 | 12 | – |
| 5 | 10 | 8 | 10 | 9 | 9 | 46 | 4 | 1 |
| 6 | 10 | 8 | 9 | 9 | 9 | 45 | 0 | 5 |
| 7 | 10 | 9 | 10 | 9 | 9 | 47 | 11 | – |
| 8 | 10 | 9 | 10 | 9 | 9 | 47 | 9 | – |
| 9 | 10 | 9 | 9 | 9 | 9 | 46 | 6 | – |
| 10 | 9 | 6 | 8 | 8 | 7 | 38 | 2 | 3 |
| **Mean** | **9.8** | **8.5** | **9.3** | **8.7** | **8.8** | **45.1** | | |

No answer was written without evidence. Nine are presentable. Q10 is half presentable: the loading
half is complete, the caching half is a list of what was not read.

## What the fill-up did here

Three questions ended the search under 5 seeds.

| Q | Seeds over the line | Seeds added (score, place, rank) | Left just outside (score) |
|---|---|---|---|
| 5 | `UnitsContainer`, `__slots__`, `UnitsContainer.__init__`, `__setstate__` | 1.74 `UnitRegistry.__init__` (441) | 1.68 `BaseRegistry.UnitsContainer`; 1.44 `__getstate__`; **1.33 `ParserHelper.operate`**; **1.32 `__copy__`** |
| 6 | none | 1.39 `lint.yml` `jobs.lint` (11); 1.30 `lint.yml` `jobs` (10); 1.18 `bors.toml` (29); 1.13 `ci.yml` `jobs` (5); 1.11 `ci.yml` `jobs.test-linux` (14) | 1.10 `lint-autoupdate.yml` `jobs.autoupdate`; **1.09 `ci.yml` `on`**; 1.05 `ci.yml` `jobs.ci-success`; **0.98 `.pre-commit-config.yaml`** |
| 10 | `load_definitions`, `BaseRegistry` | 1.89 `registry.py`, whole-file piece (4); 1.88 `_parse_context` (259); 1.68 `_register_parser` (34) | 1.67 `SourceIterator`; 1.48 `BaseRegistry.__init__`; **1.15 and 1.03 `_build_cache`**; **0.95 `RegistryCache`**; **0.60 `LazyRegistry`** |

In bold: the places the reference answer is built on that were not taken.

- **Q6 is the best fill-up-only answer so far: 45.** No place reached the line; the highest score
  was 1.39. The five places taken are the lint job, the test job and `bors.toml`, and the answer
  built from them is more exact than the reference (see Observations).
- **Q5**: the added seed gives the path from the registry's `non_int_type` argument, which the
  reference also mentions.
- **Q10: the fill-up took the wrong three.** The question has two halves, loading and caching. All
  three added seeds are on the loading side (one is the whole-file piece of `registry.py`, which
  holds imports and names). The caching side scored 0.60 to 1.15 and stayed out. The chain added nothing.

## Cost and time

| Q | Seeds | Places scored | Bodies to the writer | Writer input (tokens) | Total time | Jev cost |
|---|---|---|---|---|---|---|
| 1 | 10 | 40 | 71 | 45,363 | 14.4 s | $0.0300 |
| 2 | 5 | 280 | 7 | 6,544 | 12.9 s | $0.0163 |
| 3 | 5 | 40 | 17 | 9,224 | 8.6 s | $0.0101 |
| 4 | 12 | 40 | 16 | 6,022 | 8.5 s | $0.0051 |
| 5 | 5 | 480 | 5 | 1,979 | 9.7 s | $0.0166 |
| 6 | 5 | 480 | 5 | 2,623 | 10.6 s | $0.0165 |
| 7 | 11 | 40 | 13 | 6,024 | 8.1 s | $0.0088 |
| 8 | 9 | 40 | 25 | 16,680 | 12.0 s | $0.0113 |
| 9 | 6 | 40 | 14 | 15,433 | 8.9 s | $0.0071 |
| 10 | 5 | 480 | 5 | 4,730 | 11.2 s | $0.0209 |
| **Sum** | 73 | 1,960 | 178 | 114,622 | **104.9 s** | **$0.143** |
| **Mean** | | 196 | | 11,462 | **10.5 s** | **$0.014** |

Q1 alone is 40% of the writer input: the chain added 61 bodies to 10 seeds.
Q1 includes the first index build and cut of the repository (index 0.71 s, cutting 0.32 s for 123 files).
The writer's own cost is not in these figures; it was not recorded. The writer wrote 15,413 tokens in all.

## Where the 49 lost marks went

| Cause | Marks | What it is |
|---|---|---|
| Writer | 24 | Q1: "(evidence N)" up to 70 and a closing list of 22 functions not read (5); Q10: opens with the scope note and spends a third of the answer on what is missing (4); Q2: says the `_convert` bodies were not read and builds on signatures (3); labels, length and not-read lists in Q3 to Q9 (12) |
| Judge (Jev) | 15 | Q10: `_build_cache` at 1.15 and 1.03, `RegistryCache` at 0.95, `LazyRegistry` at 0.60 (8); Q6: `ci.yml` `on` at 1.09 against a fifth seed at 1.11, and `.pre-commit-config.yaml` at 0.98 (3); Q4: `setup.cfg` at 1.51 (2); Q9: `docs/nonmult.rst` at 1.37 (2) |
| Chain | 8 | `__copy__` and the `ParserHelper` uses (Q5: 3); the three `_convert` bodies (Q2: 2); the optional dask import in `compat.py` (Q7: 2); `get_name` (Q8: 1) |
| Search (Semble) | 2 | Q4: `.pre-commit-config.yaml` was not in the 40 places scored |

## Where the seeds sat in Semble's ranking

| Q | Places scored | Ranks of the seeds over the line | Ranks of the seeds added | Leads added by the chain |
|---|---|---|---|---|
| 1 | 40 | 2, 4, 6, 7, 10, 13, 15, 18, 21, 27 | – | 61 |
| 2 | 280 | 15, 45, 248, 254, 276 | – | 2 |
| 3 | 40 | 4, 6, 7, 36, 38 | – | 12 |
| 4 | 40 | 1, 6, 7, 12, 13, 16, 17, 18, 19, 20, 21, 29 | – | 4 |
| 5 | 480 | 1, 2, 3, 127 | 441 | 0 |
| 6 | 480 | none | 5, 10, 11, 14, 29 | 0 |
| 7 | 40 | 3, 4, 5, 6, 7, 23, 24, 33, 38, 39, 40 | – | 2 |
| 8 | 40 | 1, 2, 4, 8, 9, 10, 20, 34, 38 | – | 16 |
| 9 | 40 | 3, 4, 9, 11, 18, 32 | – | 8 |
| 10 | 480 | 2, 12 | 4, 34, 259 | 0 |

- Of the 64 seeds over the line, 59 sat in the first 40 places.
- The whole-file piece of `registry.py` was a seed three times (Q1 at 2.66, Q2 at 2.64, Q10 added
  at 1.89). In Q1 and Q2 it helped: the module docstring lists the five registries and what each
  one does, and both answers quote it. In Q10 it took a seat and gave nothing.

## Observations

1. **Config files are found.** Q4 and Q6 are about CI. The workflow files are cut by key
   (`jobs`, `jobs.lint`, `on`) and `bors.toml` is one small piece. Both answers are built on them.
2. **Low scores do not mean a bad answer when the question is about config.** Q6's best place
   scored 1.39 and the answer is 45. The judge scores short YAML pieces low across the board, so
   the 1.9 line means less here than on code.
3. **One answer corrects the reference.** Q6: the reference says the two workflows are joined by
   "GitHub's implicit status check system". The answer shows they have no link at all and that
   `bors.toml` (`status = ["ci", "docbuild", "lint"]`) is what makes both required. The summary job
   named `ci` in `ci.yml` exists only to give bors that name.
4. **A two-part question, one part filled.** Q10 asks about loading and caching. Every seed is
   about loading. Nothing in the method notices that half of the question has no evidence; the
   writer noticed and said so. Same shape as sanic Q10.
5. **A file's docstring can be the answer.** For Q1 and Q2 the best single piece of evidence was
   the first 30 lines of `registry.py`. This is the first case in thirteen repositories where a
   whole-file piece of a file that is also cut into functions was useful as a seed.

## Thirteen repositories, all with the fill-up

| | sphinx | numba | pennylane | yt-dlp | checkov | frictionless-py | web3.py | sanic | seaborn | xarray | docker-py | tox | pint |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Mean score | 45.3 | 44.8 | 45.5 | 45.8 | 38.9 | 45.6 | 42.8 | 43.8 | 43.2 | 42.9 | 45.0 | 43.6 | 45.1 |
| Questions with no seed over the line | 0 | 0 | 2 | 0 | 4 | 2 | 4 | 1 | 2 | 1 | 0 | 1 | 1 |
| Mean time | 14.5 s | 16.1 s | 14.5 s | 14.8 s | 11.4 s | 13.7 s | 12.6 s | 15.2 s | 13.1 s | 12.4 s | 9.0 s | 12.7 s | 10.5 s |
| Mean Jev cost | $0.069 | $0.043 | $0.030 | $0.037 | $0.0125 | $0.022 | $0.024 | $0.025 | $0.016 | $0.025 | $0.012 | $0.017 | $0.014 |
| Mean writer input (tokens) | 13,585 | 42,455 | 19,449 | 28,208 | 5,971 | 10,817 | 15,071 | 26,571 | 8,933 | 14,058 | 10,477 | 12,106 | 11,462 |

The yt-dlp time, cost and input figures are from its first run; only its Q8 was rerun with the fill-up.

One hundred and thirty questions, thirteen repositories, with the fill-up: 5,723 of 6,500, a mean of **44.0**.

| | Questions | Score | Mean |
|---|---|---|---|
| With at least one seed over the line | 112 | 5,035 of 5,600 | 45.0 |
| With no seed over the line (fill-up only) | 18 | 688 of 900 | 38.2 |