# SWE-QA-Pro: getsentry/responses

Run of 7 December 2026 on the rogue-protector QA.

## What was measured

- Benchmark: SWE-QA-Pro (`TIGER-Lab/SWE-QA-Pro-Bench`), 260 questions on 26 repositories.
- This file: the 10 questions of `getsentry/responses` at commit
  `3e029949c8f3c1b3b2b48f9e437fedd7cf27746d` (25 files: 4 Python, 2 type-stub `.pyi`, the rest
  config and text).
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

About 150 concrete claims across the ten answers were checked in the source at the benchmark
commit. The repository is small (`responses/__init__.py` is about 900 lines), so nearly all quoted
code was compared line by line: `get_headers`, `get_wrapped` and its template, `_url_matches` and
its helpers, `_find_match`, `stop`, `__exit__`, `setup.py`, and the stub file.

Found: 1 wrong fact and 1 slip.

| Q | What | Kind |
|---|---|---|
| 4 | Presents the stub classes `_Upsert` and `_Remove` as "how the matcher functions get their mypy-compatible types". They type the `upsert` and `remove` methods of the mock. The matcher functions are typed in a second stub file, `responses/matchers.pyi`, which the answer does not mention | wrong fact |
| 7 | Gives the version at line 61 of `setup.py`; it is on line 62 | slip |

## Settings

Semble 0.8.0 with one query (the question as asked); code, docs and config searched (16 files,
262 chunks; the lean index holds 25 files and 374 pieces, 363 of them distinct places); 40 places
per round; seed line at Jev score 1.9; go on until 5 seeds or 480 places (here the whole index is
363 places); the fill-up: when the search ends under 5 seeds, the best-scored places under the line
are taken as seeds, best first, up to 5, no lower than 1.0 (`JEV_MIN_SCORE_LOW=1`), and under 1.0
only when there is no seed at all; chains of 2 hops with triage; writer DeepSeek v4.1 flash through
OpenRouter.

## Result

| Q | Correctness | Completeness | Relevance | Clarity | Reasoning | Score | Seeds over the line | Seeds added |
|---|---|---|---|---|---|---|---|---|
| 1 | 10 | 9 | 9 | 9 | 9 | 46 | 4 | 1 |
| 2 | 9 | 6 | 8 | 9 | 6 | 38 | 2 | 3 |
| 3 | 9 | 7 | 9 | 9 | 8 | 42 | 2 | 3 |
| 4 | 7 | 5 | 7 | 8 | 6 | 33 | 1 | 4 |
| 5 | 10 | 9 | 9 | 7 | 10 | 45 | 5 | 0 |
| 6 | 10 | 10 | 9 | 8 | 10 | 47 | 6 | 0 |
| 7 | 9 | 6 | 9 | 9 | 7 | 40 | 0 | 1 |
| 8 | 10 | 10 | 9 | 8 | 10 | 47 | 6 | 0 |
| 9 | 10 | 9 | 10 | 9 | 9 | 47 | 2 | 3 |
| 10 | 10 | 10 | 9 | 9 | 10 | 48 | 5 | 0 |
| **Mean** | 9.4 | 8.1 | 8.8 | 8.5 | 8.5 | **43.3** | | |

Total: 433 of 500. All ten answers are presentable to an end user; Q4 answers a nearby question
and misses the point of the one asked.

## What the fill-up did here

Six questions went through the whole index (363 places). Bold = a place the reference answer uses
that was not taken.

| Q | Seeds over the line | Seeds added (score) | Left just outside |
|---|---|---|---|
| 1 | 4 | `Response` 1.80 | stub `BaseResponse` 1.41 |
| 2 | 2 | `tests_require` 1.78, `extras_require` 1.32, `setup_requires` 1.09 | `PyTest` 0.73 (under the floor); **the imports at the top of `__init__.py`** not in the top 7 |
| 3 | 2 | `_default_mock` 1.78, `RequestsMock` 1.70, `mock` 1.65 | `RequestsMock.__init__` 1.60; **`activate = _default_mock.activate` 0.65**, **`test_assert_all_requests_are_fired` 1.25** |
| 4 | 1 | four classes of `__init__.pyi`: `_Upsert` 1.42, `RequestsMock` 1.41, `_Remove` 1.40, `get_wrapped` 1.37 | **`matchers.pyi` `json_params_matcher` 1.33, `request_kwargs_matcher` 1.30, `urlencoded_params_matcher` 1.28**; **`MANIFEST.in` was never scored** |
| 5 | 5 | – | `remove` 1.85, `request_kwargs_matcher` 1.81 |
| 6 | 6 | – | stub `_url_matches` 1.83 |
| 7 | 0 | `setup.py` whole file 1.80 | `.craft.yml` 0.96 (under the floor); **`scripts/bump-version.sh` 0.01** |
| 8 | 6 | – | `start` 1.71 |
| 9 | 2 | `_AddCallback` 1.78, `_F` 1.76, `CallbackResponse` 1.54 | stub `__call__` 1.51 |
| 10 | 5 | – | `test_activate_mock_interaction` 1.71 |

- Q7 had no seed over the line. One place reached the floor, so the answer rests on `setup.py`
  alone. The reference's second half (there is no `__version__`; the version is reached through
  the installed package metadata) needs the absence to be shown, and the answer says it cannot
  tell.
- In Q4 the stub file that types the matcher functions (`matchers.pyi`) scored 0.04 to 0.14 under
  the four places taken, all of which are from the other stub file.

## Cost and time

| Q | Seeds | Places scored | Chain verdicts | Bodies to the writer | Writer input (tokens) | Total time | Jev cost |
|---|---|---|---|---|---|---|---|
| 1 | 5 | 363 | 21 | 6 | 3,030 | 22.0 s | $0.0110 |
| 2 | 5 | 363 | 14 | 5 | 1,567 | 13.9 s | $0.0098 |
| 3 | 5 | 363 | 23 | 5 | 1,781 | 12.0 s | $0.0111 |
| 4 | 5 | 363 | 18 | 5 | 2,267 | 12.4 s | $0.0109 |
| 5 | 5 | 40 | 56 | 19 | 7,576 | 14.2 s | $0.0067 |
| 6 | 6 | 40 | 35 | 11 | 4,137 | 15.1 s | $0.0043 |
| 7 | 1 | 363 | 7 | 2 | 1,696 | 12.0 s | $0.0099 |
| 8 | 6 | 240 | 34 | 11 | 4,478 | 13.6 s | $0.0090 |
| 9 | 5 | 363 | 32 | 8 | 2,883 | 10.6 s | $0.0117 |
| 10 | 5 | 200 | 29 | 9 | 2,920 | 13.3 s | $0.0082 |
| **Mean** | | | | | **3,234** | **13.9 s** | **$0.0093** |

Q1 includes building the index and 13.2 s of seed scoring.

## Where the 67 lost marks went

| Blame | Marks | Where |
|---|---|---|
| Writer | 46 | Q1 4, Q2 10, Q3 4, Q4 8, Q5 5, Q6 3, Q7 5, Q8 3, Q9 2, Q10 2 |
| Judge | 21 | Q2 2, Q3 4, Q4 9, Q7 5, Q9 1 |
| Search | 0 | |
| Chain | 0 | |

- **Writer (46).**
  - Q2 (10): "The evidence does not support the premise." It then names the one link the reference
    builds on (the lower bound on `urllib3` with no upper bound, shared with botocore) and says it
    proves nothing without botocore's own constraints. That is a fair reading of the code, but the
    sheet marks against the reference, which accepts the premise.
  - Q4 (8): the wrong reading of `_Upsert` and `_Remove`, and no mention that `package_data` lists
    only one of the two stub files.
  - Q7 (5): says it "cannot be determined" whether a `__version__` exists, and does not mention
    the package metadata route.
  - Q5 (5): "(evidence N)" labels, 2,119 tokens.
- **Judge (21).**
  - Q4 (9): see the fill-up table. The second stub file was scored just under the first, and
    `MANIFEST.in` (three lines, one of them `include **/*.pyi`) was never scored. The reference's
    whole point is the mismatch between `package_data` and `MANIFEST.in`.
  - Q7 (5): the version-bump script scored 0.01, and nothing but `setup.py` reached the floor.
  - Q3 (4): the line `activate = _default_mock.activate`, which shows that the decorator uses the
    shared non-asserting mock, scored 0.65.

## Where the seeds sat in Semble's ranking

| Q | Places scored | Ranks of the seeds over the line | Ranks of the seeds added | Bodies added by the chain |
|---|---|---|---|---|
| 1 | 363 | 1, 3, 6, 7 | 8 | 1 |
| 2 | 363 | 2, 3 | 1, 38, 39 | 0 |
| 3 | 363 | 16, 84 | 8, 9, 38 | 0 |
| 4 | 363 | 1 | 57, 115, 294, 311 | 0 |
| 5 | 40 | 8, 9, 12, 20, 21 | – | 14 |
| 6 | 40 | 2, 3, 23, 24, 25, 30 | – | 5 |
| 7 | 363 | – | 1 | 1 |
| 8 | 240 | 2, 3, 42, 99, 236, 237 | – | 5 |
| 9 | 363 | 59, 278 | 6, 106, 242 | 3 |
| 10 | 200 | 2, 3, 97, 131, 187 | – | 4 |

## Observations

1. **Type-stub files (`.pyi`) are indexed and cut by class and function**, like Python. They were
   seeds in five questions. In Q9 the answer correctly sets the stub's declared callback type
   against the runtime code, which checks nothing.
2. **A fact about which files exist is not in any one piece** (Q4: two stub files, one listed in
   `package_data`; Q7: no `__version__` anywhere). The index answers "what does this code do" well
   and "what is missing" badly, because a missing thing has no place to score.
3. **Small plain-text config was not scored.** `MANIFEST.in` never appears among the scored
   places of any question, although the index holds 25 files and three questions scored every
   place Semble offered. Semble indexed 16 of the 25 files.
4. **The same pair of questions, asked two ways** (Q8 and Q10 are both about `get_wrapped`):
   47 and 48, from nearly the same seeds.

## Twenty-two repositories, all with the fill-up

| | sphinx | numba | pennylane | yt-dlp | checkov | frictionless-py | web3.py | sanic | seaborn | xarray | docker-py | tox | pint | jsonargparse | mkdocs | cekit | dwave-cloud-client | geopandas | pybryt | qibo | fitbenchmarking | responses |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Mean score | 45.3 | 44.8 | 45.5 | 45.8 | 38.9 | 45.6 | 42.8 | 43.8 | 43.2 | 42.9 | 45.0 | 43.6 | 45.1 | 44.8 | 42.3 | 42.7 | 42.7 | 44.8 | 45.2 | 43.8 | 44.7 | 43.3 |
| Questions with no seed over the line | 0 | 0 | 2 | 0 | 4 | 2 | 4 | 1 | 2 | 1 | 0 | 1 | 1 | 0 | 2 | 2 | 0 | 1 | 0 | 1 | 1 | 1 |
| Mean time | 14.5 s | 16.1 s | 14.5 s | 14.8 s | 11.4 s | 13.7 s | 12.6 s | 15.2 s | 13.1 s | 12.4 s | 9.0 s | 12.7 s | 10.5 s | 13.4 s | 18.4 s | 16.3 s | 12.2 s | 14.7 s | 10.6 s | 15.0 s | 15.4 s | 13.9 s |
| Mean Jev cost | $0.069 | $0.043 | $0.030 | $0.037 | $0.0125 | $0.022 | $0.024 | $0.025 | $0.016 | $0.025 | $0.012 | $0.017 | $0.014 | $0.018 | $0.040 | $0.0132 | $0.0138 | $0.0250 | $0.0085 | $0.0170 | $0.0166 | $0.0093 |
| Mean writer input (tokens) | 13,585 | 42,455 | 19,449 | 28,208 | 5,971 | 10,817 | 15,071 | 26,571 | 8,933 | 14,058 | 10,477 | 12,106 | 11,462 | 19,089 | 2,845 | 7,526 | 10,284 | 9,593 | 7,332 | 6,767 | 10,358 | 3,234 |

The yt-dlp time, cost and input figures are from its first run; only its Q8 was rerun with the fill-up.
The cekit figures count the second run of Q10. The fitbenchmarking figures count the second run of Q7.

Two hundred and twenty questions, twenty-two repositories, with the fill-up: 9,666 of 11,000, a mean of **43.9**.

| | Questions | Score | Mean |
|---|---|---|---|
| With at least one seed over the line | 194 | 8,642 of 9,700 | 44.5 |
| With no seed over the line (fill-up only) | 26 | 1,024 of 1,300 | 39.4 |