# SWE-QA-Pro: sqlfluff/sqlfluff

Run of 7 December 2026 on the rogue-protector QA.

## What was measured

- Benchmark: SWE-QA-Pro (`TIGER-Lab/SWE-QA-Pro-Bench`), 260 questions on 26 repositories.
- This file: the 10 questions of `sqlfluff/sqlfluff` at commit
  `0243d4a1ba29e6cc3dc96bd9ea178d0f8a576a8f` (3,377 files: 320 Python, 1,472 `.sql`,
  1,407 `.yml`).
- **Third repository with another language (SQL), and the one with the most files so far.** No
  `.sql` file is part of the tool: 1,423 are under `test/`, the rest are examples and plugins. All
  ten references cite Python only.
- Marking sheet: the benchmark's own. Five marks from 1 to 10 against the reference answer
  (correctness, completeness, relevance, clarity, reasoning), summed to a score out of 50.
- Each question was asked once. No code was changed for this repository. The change made after
  cekit Q10 was on; Q10 here had 0 seeds over the line but 5 places over the floor, so the normal
  fill-up served it and the change did not act.

## Two limits on these figures

1. **The judge is not the benchmark's judge.** The benchmark marks with OpenAI `gpt-5-2025-08-07`.
   These answers were marked by Claude, using the same sheet. The benchmark has no list of points an
   answer must contain: it is one free-text reference per question and a judge's five marks.
2. **10 questions of 260, one repository of 26.** The published figure for the whole benchmark
   (40.67, Claude Sonnet 4.5 with the benchmark's agent) is not the same measurement.

## How the SQL and YAML files were handled

From the log:

- **Both are in the index and in the search.** The lean index cut all 3,377 files into 16,009
  pieces in 3.2 s. Semble searched 3,254 files (18,833 chunks); its index took 3.1 s to build, once.
- **A `.sql` file is one whole-file piece. A `.yml` file is cut by key**, so each test case in a
  rule's test file is its own piece.
- **They were offered as seed candidates, and the judge turned every one down.** Of the 2,080
  places scored in the ten questions, 321 were YAML and 14 were SQL. The best score any of them
  got was 0.92; the seed line is 1.9 and the floor is 1.0. None became a seed, none was attached
  by the chain (38 chain verdicts on them: 33 rejected, 5 followed, 0 attached), and none appears
  in any answer's sources.
- **The cost is rounds, not marks.** Where they crowded the search, more rounds were needed to
  find Python seeds:

| Q | Places scored | of which YAML | of which SQL | of which under `test/` |
|---|---|---|---|---|
| 3 | 200 | 145 | 4 | 158 |
| 5 | 160 | 56 | 0 | 142 |
| 10 | 480 | 112 | 1 | 188 |
| other seven | 1,240 | 8 | 9 | 82 |

  In Q5 the two functions asked for by name sat at ranks 42 and 72, behind test files that call
  them. All five seeds were still found.

So SQL needs no extra code for this benchmark. The test files cost time and Jev money on three
questions and no marks.

## How the claims were checked

About 190 concrete claims across the ten answers were checked in the source at the benchmark
commit: quoted code in `segments/base.py`, `segments/raw.py`, `linter/linter.py`,
`linter/runner.py`, `core/config.py`, `templaters/jinja.py`, `templaters/python.py`,
`slicers/tracer.py`, `cli/commands.py`, `cli/outputstream.py`, `cli/formatters.py`,
`utils/testing/rules.py`, and the class declarations in four dialect files. Long answers were not
checked sentence by sentence; the claims that carry the answer were, plus a sample of the rest.

Found: 1 wrong fact.

| Q | Wrong claim | In the source |
|---|---|---|
| 3 | Config files are read again for every file, "repeated per file rather than cached once per directory" | `load_config_at_path` keeps a cache by path (`_config_cache`, `core/config.py` lines 575–603). The answer says itself that it did not read this function. |

## Settings

Semble 0.8.0 with one query (the question as asked); code, docs and config searched (3,254 files,
18,833 chunks; the lean index holds 3,377 files and 16,009 pieces); 40 places per round; seed line
at Jev score 1.9; go on until 5 seeds or 480 places; the fill-up: when the search ends under 5
seeds, the best-scored places under the line are taken as seeds, best first, up to 5, no lower
than 1.0 (`JEV_MIN_SCORE_LOW=1`), and under 1.0 only when there is no seed at all; chains of 2 hops
with triage; writer DeepSeek v4.1 flash through OpenRouter.

## Result

| Q | Correctness | Completeness | Relevance | Clarity | Reasoning | Score | Seeds over the line | Seeds added |
|---|---|---|---|---|---|---|---|---|
| 1 | 9 | 5 | 8 | 8 | 7 | 37 | 5 | 0 |
| 2 | 10 | 10 | 9 | 8 | 10 | 47 | 6 | 0 |
| 3 | 7 | 8 | 9 | 8 | 8 | 40 | 5 | 0 |
| 4 | 10 | 8 | 10 | 9 | 9 | 46 | 2 | 3 |
| 5 | 10 | 8 | 10 | 9 | 9 | 46 | 5 | 0 |
| 6 | 10 | 8 | 9 | 8 | 9 | 44 | 5 | 0 |
| 7 | 10 | 10 | 10 | 8 | 10 | 48 | 7 | 0 |
| 8 | 10 | 10 | 9 | 7 | 10 | 46 | 7 | 0 |
| 9 | 10 | 10 | 10 | 9 | 10 | 49 | 1 | 4 |
| 10 | 8 | 6 | 8 | 7 | 7 | 36 | 0 | 5 |
| **Mean** | 9.4 | 8.3 | 9.2 | 8.1 | 8.9 | **43.9** | | |

Total: 439 of 500. Nine answers are presentable to an end user. Q10 is not: it opens by saying
the premise "is not supported", then shows that the premise is true.

## What the fill-up did here

Bold = a place the reference answer uses that was not taken.

| Q | Seeds over the line | Seeds added (score) | Left just outside |
|---|---|---|---|
| 1 | 5 | – | `ComparisonOperatorSegment` 1.88, `dialect_ansi.py` whole file 1.85, **`BaseSegment` 1.82** (chain keep 0.48, not attached) |
| 2 | 6 | – | – |
| 3 | 5 | – | two places of `diff_quality_plugin.py` 1.89, 1.88 |
| 4 | 2 | `invalidate_caches` 1.83, `__setattr__` 1.74, `base.py` whole file 1.54 | – |
| 5 | 5 | – | **`rules__test_helper` 1.66** (attached by the chain) |
| 6 | 5 | – | `template_builder` 1.88 (attached by the chain); **`infer_type` not attached** |
| 7 | 7 | – | – |
| 8 | 7 | – | – |
| 9 | 1 | `cached_method_for_parse_context` 1.69, `invalidate_caches` 1.68, `__setattr__` 1.59, `BaseSegment` 1.51 | – |
| 10 | 0 | `run` 1.74, `ParallelRunner` 1.69, `POOL_TYPE` 1.48, `POOL_TYPE` 1.43, `MultiProcessRunner` 1.38 | **`_create_pool` 1.34** (its body reached the answer inside `ParallelRunner`) |

## Cost and time

| Q | Seeds | Places scored | Chain verdicts | Bodies to the writer | Writer input (tokens) | Total time | Jev cost |
|---|---|---|---|---|---|---|---|
| 1 | 5 | 80 | 82 | 35 | 21,350 | 24.2 s | $0.0135 |
| 2 | 6 | 80 | 64 | 15 | 15,463 | 16.9 s | $0.0138 |
| 3 | 5 | 200 | 87 | 22 | 16,075 | 18.9 s | $0.0206 |
| 4 | 5 | 480 | 63 | 13 | 6,961 | 16.9 s | $0.0240 |
| 5 | 5 | 160 | 18 | 6 | 2,507 | 7.6 s | $0.0068 |
| 6 | 5 | 40 | 62 | 13 | 20,380 | 11.3 s | $0.0124 |
| 7 | 7 | 40 | 61 | 21 | 12,808 | 14.1 s | $0.0085 |
| 8 | 7 | 40 | 116 | 39 | 25,593 | 14.2 s | $0.0183 |
| 9 | 5 | 480 | 37 | 12 | 6,059 | 14.9 s | $0.0216 |
| 10 | 5 | 480 | 21 | 6 | 2,863 | 14.0 s | $0.0222 |
| **Mean** | | | | | **13,006** | **15.3 s** | **$0.0162** |

Q1's 24.2 s includes building both indexes for 3,377 files (3.1 s and 3.2 s), done once.

## Where the 61 lost marks went

| Blame | Marks | Where |
|---|---|---|
| Writer | 39 | Q1 3, Q2 3, Q3 8, Q4 4, Q5 2, Q6 3, Q7 2, Q8 4, Q9 1, Q10 9 |
| Judge | 18 | Q1 6, Q3 2, Q5 2, Q6 3, Q10 5 |
| Piece label | 4 | Q1 4 |
| Search | 0 | |
| Chain | 0 | |

- **Writer (39).** Q10 (9): it had the whole pool code, saw there is no `maxtasksperchild` and no
  restart of workers, and still opened with "the premise is not supported"; then it declined to
  give any reason. Q3 (8): a claim about a function it had not read (the wrong fact above). Q4
  (4): it lists `is_templated` among the cached properties and does not say it is missing from the
  list that clears them, which is the reference's first point.
- **Judge (18).** Q1 (6): `BaseSegment` scored 1.82 and the chain gave it keep 0.48, under the 0.5
  line, so the answer says "its body is not in the evidence". Sixth time this line kept out a
  needed body. Q10 (5): the class asked about by name, `MultiProcessRunner`, scored 1.38; no place
  reached 1.9.
- **Piece label (4), Q1.** The core classes the reference lists (`CodeSegment`, `KeywordSegment`,
  `SymbolSegment`, `CommentSegment`, `MetaSegment`, `EphemeralSegment` and others) are short
  classes in three files. A whole-file piece that kept each class's header line would show all of
  them. Same finding as hy Q6.

## Where the seeds sat in Semble's ranking

| Q | Places scored | Ranks of the seeds over the line | Ranks of the seeds added | Bodies added by the chain |
|---|---|---|---|---|
| 1 | 80 | 5, 9, 14, 44, 64 | – | 30 |
| 2 | 80 | 3, 22, 27, 33, 45, 56 | – | 9 |
| 3 | 200 | 10, 50, 57, 69, 177 | – | 17 |
| 4 | 480 | 6, 59 | 1, 7, 109 | 8 |
| 5 | 160 | 42, 44, 72, 112, 130 | – | 1 |
| 6 | 40 | 4, 18, 28, 29, 38 | – | 8 |
| 7 | 40 | 2, 5, 6, 9, 10, 20, 27 | – | 14 |
| 8 | 40 | 1, 6, 13, 22, 23, 29, 36 | – | 32 |
| 9 | 480 | 29 | 1, 2, 3, 19 | 7 |
| 10 | 480 | – | 2, 5, 6, 7, 11 | 1 |

## Observations

1. **A language that is searched but is only test data costs rounds, not marks.** The judge's
   scores kept all 335 SQL and YAML places out. This is the opposite case to hy, where the other
   language was not searched and held part of an answer.
2. **3,377 files: index in about 6 s, once.** After that each question's cutting and search took
   under 0.1 s.
3. **The answer found a real defect the reference also names** (Q2, Q4, Q9): two names in the
   list that clears cached values have a space at the end (`"descendant_type_set "`), so they
   clear nothing, and `full_type_set` is not a cached property any more. All three answers
   reported it from the code.
4. **Same method, three questions, three different seed sets.** `_recalculate_caches` scored 2.97
   in Q9, 2.17 in Q4, and was not among the top seven in Q2 (the chain attached it there).
5. **Q10 is the absence case again**: the thing asked about is not in the code, and no place
   scores high. Fifth case (cekit Q10, responses Q4 and Q7, Pillow Q7).

## Twenty-five repositories, all with the fill-up

| | sphinx | numba | pennylane | yt-dlp | checkov | frictionless-py | web3.py | sanic | seaborn | xarray | docker-py | tox | pint | jsonargparse | mkdocs | cekit | dwave-cloud-client | geopandas | pybryt | qibo | fitbenchmarking | responses | Pillow | hy | sqlfluff |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Mean score | 45.3 | 44.8 | 45.5 | 45.8 | 38.9 | 45.6 | 42.8 | 43.8 | 43.2 | 42.9 | 45.0 | 43.6 | 45.1 | 44.8 | 42.3 | 42.7 | 42.7 | 44.8 | 45.2 | 43.8 | 44.7 | 43.3 | 42.0 | 44.5 | 43.9 |
| Questions with no seed over the line | 0 | 0 | 2 | 0 | 4 | 2 | 4 | 1 | 2 | 1 | 0 | 1 | 1 | 0 | 2 | 2 | 0 | 1 | 0 | 1 | 1 | 1 | 0 | 0 | 1 |
| Mean time | 14.5 s | 16.1 s | 14.5 s | 14.8 s | 11.4 s | 13.7 s | 12.6 s | 15.2 s | 13.1 s | 12.4 s | 9.0 s | 12.7 s | 10.5 s | 13.4 s | 18.4 s | 16.3 s | 12.2 s | 14.7 s | 10.6 s | 15.0 s | 15.4 s | 13.9 s | 16.1 s | 15.5 s | 15.3 s |
| Mean Jev cost | $0.069 | $0.043 | $0.030 | $0.037 | $0.0125 | $0.022 | $0.024 | $0.025 | $0.016 | $0.025 | $0.012 | $0.017 | $0.014 | $0.018 | $0.040 | $0.0132 | $0.0138 | $0.0250 | $0.0085 | $0.0170 | $0.0166 | $0.0093 | $0.0224 | $0.0152 | $0.0162 |
| Mean writer input (tokens) | 13,585 | 42,455 | 19,449 | 28,208 | 5,971 | 10,817 | 15,071 | 26,571 | 8,933 | 14,058 | 10,477 | 12,106 | 11,462 | 19,089 | 2,845 | 7,526 | 10,284 | 9,593 | 7,332 | 6,767 | 10,358 | 3,234 | 9,994 | 7,791 | 13,006 |

The yt-dlp time, cost and input figures are from its first run; only its Q8 was rerun with the fill-up.
The cekit figures count the second run of Q10. The fitbenchmarking figures count the second run of Q7.

Two hundred and fifty questions, twenty-five repositories, with the fill-up: 10,970 of 12,500, a mean of **43.9**.

| | Questions | Score | Mean |
|---|---|---|---|
| With at least one seed over the line | 223 | 9,910 of 11,150 | 44.4 |
| With no seed over the line (fill-up only) | 27 | 1,060 of 1,350 | 39.3 |