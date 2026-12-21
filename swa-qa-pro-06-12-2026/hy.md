# SWE-QA-Pro: hylang/hy

Run of 7 December 2026 on the rogue-protector QA.

## What was measured

- Benchmark: SWE-QA-Pro (`TIGER-Lab/SWE-QA-Pro-Bench`), 260 questions on 26 repositories.
- This file: the 10 questions of `hylang/hy` at commit
  `902233d854d765058927402d60f1ee8bef02daf8` (168 files: 42 Python, 74 `.hy`, 16 `.rst`).
- **Second repository with another language (Hy, a Lisp that compiles to Python).** Of the 74
  `.hy` files, 5 are part of the language (`hy/` and `hy/core/`) and 69 are tests. Eight of the ten
  references cite only Python and config files; Q4 and Q7 cite one `.hy` file each, next to Python.
- Marking sheet: the benchmark's own. Five marks from 1 to 10 against the reference answer
  (correctness, completeness, relevance, clarity, reasoning), summed to a score out of 50.
- Each question was asked once. No code was changed for this repository. The change made after
  cekit Q10 was on; no question ended with 0 seeds, so it did not act.

## Two limits on these figures

1. **The judge is not the benchmark's judge.** The benchmark marks with OpenAI `gpt-5-2025-08-07`.
   These answers were marked by Claude, using the same sheet. The benchmark has no list of points an
   answer must contain: it is one free-text reference per question and a judge's five marks.
2. **10 questions of 260, one repository of 26.** The published figure for the whole benchmark
   (40.67, Claude Sonnet 4.5 with the benchmark's agent) is not the same measurement.

## How the Hy files were handled

From the log:

- **The lean index holds them.** It cut all 168 files; a `.hy` file is one whole-file piece (there
  is no cutter for Hy, so nothing inside the file has its own piece).
- **The search never offered them.** Semble searched 61 of the 168 files. In ten questions, with
  five of them scoring 400 or 480 places, **no `.hy` place was scored as a seed candidate, not
  once**. The kinds scored were Python (functions, classes, variables, constants, whole files),
  `.rst`, `.md`, YAML and `.cfg`.
- **The chain did reach them, by name.** 18 chain verdicts were on `.hy` files (the chain looks
  names up in the lean index, not in Semble). One was accepted and attached: `hy/core/macros.hy`
  in Q5. The rest were rejected or followed without being attached.
- **The cost showed in one question, Q7.** The reference's cause is in `hy/core/macros.hy`: the
  `cond` macro expands into nested `if` forms, not the `if*` form that the compiler's nested-`if`
  optimisation looks for. I checked: `if*` appears once in the repository, at the line that tests
  for it (`result_macros.py` line 652); nothing produces it. The answer never saw `macros.hy`,
  describes the optimisation as if it ran, and concludes that the premise is "only partly
  supported".

So for this benchmark the gap is small (one question, 8 marks), because the questions are about
the Python implementation. For a repository whose logic is in the other language, the same gap
would hide that logic from every first search.

## How the claims were checked

About 170 concrete claims across the ten answers were checked in the source at the benchmark
commit: quoted code in `hy/models.py`, `hy/macros.py`, `hy/compiler.py`, `hy/errors.py`,
`hy/importer.py`, `hy/core/result_macros.py`, `setup.py`, `get_version.py`, `conftest.py`,
`setup.cfg`, class declarations, the `_wrappers` table, the hidden-module list. Long answers were
not checked sentence by sentence; the claims that carry the answer were, plus a sample of the rest.

Found: 0 wrong facts.

One reference claim does not match the code. Q10's reference says the importer "always recompiles
.hy files from source at import time, completely ignoring any existing .pyc files". In
`hy/importer.py` the function it names (`_hy_source_to_code`) replaces `source_to_code`, which
Python calls only when there is no valid cached bytecode. The answer describes this correctly, and
adds a point the reference does not have: bytecode written in `CHECKED_HASH` mode is valid only if
the source file is read and hashed again at each import.

## Settings

Semble 0.8.0 with one query (the question as asked); code, docs and config searched (61 files,
902 chunks; the lean index holds 168 files and 902 pieces); 40 places per round; seed line at Jev
score 1.9; go on until 5 seeds or 480 places; the fill-up: when the search ends under 5 seeds, the
best-scored places under the line are taken as seeds, best first, up to 5, no lower than 1.0
(`JEV_MIN_SCORE_LOW=1`), and under 1.0 only when there is no seed at all; chains of 2 hops with
triage; writer DeepSeek v4.1 flash through OpenRouter.

## Result

| Q | Correctness | Completeness | Relevance | Clarity | Reasoning | Score | Seeds over the line | Seeds added |
|---|---|---|---|---|---|---|---|---|
| 1 | 10 | 10 | 9 | 7 | 10 | 46 | 5 | 0 |
| 2 | 10 | 10 | 9 | 8 | 9 | 46 | 5 | 0 |
| 3 | 10 | 10 | 10 | 9 | 10 | 49 | 5 | 0 |
| 4 | 10 | 9 | 9 | 9 | 9 | 46 | 1 | 4 |
| 5 | 10 | 9 | 9 | 8 | 10 | 46 | 8 | 0 |
| 6 | 10 | 5 | 9 | 8 | 7 | 39 | 6 | 0 |
| 7 | 8 | 5 | 8 | 8 | 7 | 36 | 2 | 3 |
| 8 | 10 | 10 | 9 | 7 | 10 | 46 | 6 | 0 |
| 9 | 10 | 10 | 10 | 9 | 10 | 49 | 4 | 1 |
| 10 | 10 | 7 | 9 | 8 | 8 | 42 | 4 | 1 |
| **Mean** | 9.8 | 8.5 | 9.1 | 8.1 | 9.0 | **44.5** | | |

Total: 445 of 500. All ten answers are presentable to an end user; Q6 is honest but gives less
than half of the hierarchy it was asked for.

## What the fill-up did here

Bold = a place the reference answer uses that was not taken.

| Q | Seeds over the line | Seeds added (score) | Left just outside |
|---|---|---|---|
| 1 | 5 | – | `builds_model` 1.78, `hy_compile` 1.75 (attached by the chain) |
| 2 | 5 | – | `fastentrypoints.main` 1.59 (attached by the chain) |
| 3 | 5 | – | `_error_wrap` 1.89, `hy_exc_filter` 1.89 (attached by the chain) |
| 4 | 1 | `setup.cfg` 1.43, `_module_filter_name` 1.39, `runhy._get_code_from_file` 1.26, `_could_be_hy_src` 1.16 | `_same_modules` 1.08 |
| 5 | 8 | – | – |
| 6 | 6 | – | **`Symbol` 1.89**; the other nine model classes lower |
| 7 | 2 | `result_macros.py` whole file 1.65, `HyASTCompiler` 1.63, `compile_while_expression` 1.62 | `_compile_branch` 1.61, `get_anon_var` 1.40; **`hy/core/macros.hy` was never scored** |
| 8 | 6 | – | `compile_placeholder` 1.85 |
| 9 | 4 | `_sentinel` 1.74 | `test_recursive_model_detection` 1.49 |
| 10 | 4 | `SourceFileLoader.source_to_code` (the patch line) 1.87 | **`importer.py` whole file 1.85**, `hy/__init__.py` `__getattr__` 1.65 |

Every question had at least one seed over the line.

## Cost and time

| Q | Seeds | Places scored | Chain verdicts | Bodies to the writer | Writer input (tokens) | Total time | Jev cost |
|---|---|---|---|---|---|---|---|
| 1 | 5 | 80 | 53 | 23 | 8,396 | 13.6 s | $0.0091 |
| 2 | 5 | 120 | 23 | 9 | 3,420 | 13.2 s | $0.0101 |
| 3 | 5 | 400 | 48 | 8 | 4,168 | 21.3 s | $0.0172 |
| 4 | 5 | 480 | 15 | 6 | 1,308 | 12.0 s | $0.0157 |
| 5 | 8 | 40 | 98 | 35 | 24,098 | 11.0 s | $0.0150 |
| 6 | 6 | 80 | 24 | 9 | 4,512 | 9.3 s | $0.0064 |
| 7 | 5 | 480 | 42 | 5 | 8,979 | 15.2 s | $0.0233 |
| 8 | 6 | 40 | 85 | 20 | 15,315 | 12.8 s | $0.0187 |
| 9 | 5 | 480 | 16 | 6 | 2,898 | 27.2 s | $0.0162 |
| 10 | 5 | 480 | 43 | 8 | 4,819 | 19.3 s | $0.0207 |
| **Mean** | | | | | **7,791** | **15.5 s** | **$0.0152** |

Q9: the seed scoring took 19.4 s for 480 places, four times its usual time; Q10 took 11.1 s.

## Where the 55 lost marks went

| Blame | Marks | Where |
|---|---|---|
| Writer | 32 | Q1 4, Q2 3, Q3 1, Q4 3, Q5 3, Q6 2, Q7 6, Q8 4, Q9 1, Q10 5 |
| Judge | 10 | Q2 1, Q4 1, Q5 1, Q6 4, Q10 3 |
| Search | 8 | Q7 8 |
| Piece label | 5 | Q6 5 |
| Chain | 0 | |

- **Writer (32).** Q7 (6): says the nested-`if` optimisation exists and works, without evidence
  that anything produces the form it tests for. Q10 (5): gives the mechanism, then says the
  slowdown "cannot be concluded". Q1, Q8: "(evidence N)" labels, about 2,000 tokens each.
- **Search (8).** Q7: `hy/core/macros.hy`, see "How the Hy files were handled".
- **Piece label (5) and judge (4), both Q6.** The question asks for the whole class hierarchy
  under `Object`: 16 classes, all in `hy/models.py`. Six class pieces were seeds. For the other
  ten, the answer had only the whole-file piece of `models.py`, which lists each class by name and
  line but not its base classes, so the answer says their bases "are not in the evidence".
  `Symbol` scored 1.89, one hundredth under the line; with 6 seeds there was no fill-up.

## Where the seeds sat in Semble's ranking

| Q | Places scored | Ranks of the seeds over the line | Ranks of the seeds added | Bodies added by the chain |
|---|---|---|---|---|
| 1 | 80 | 5, 58, 61, 63, 79 | – | 18 |
| 2 | 120 | 1, 3, 7, 8, 119 | – | 4 |
| 3 | 400 | 2, 5, 12, 205, 368 | – | 3 |
| 4 | 480 | 10 | 27, 137, 175, 304 | 1 |
| 5 | 40 | 2, 3, 4, 5, 21, 27, 30, 34 | – | 27 |
| 6 | 80 | 2, 14, 22, 25, 47, 56 | – | 3 |
| 7 | 480 | 10, 11 | 2, 49, 60 | 0 |
| 8 | 40 | 2, 9, 10, 20, 21, 23 | – | 14 |
| 9 | 480 | 2, 25, 33, 93 | 204 | 1 |
| 10 | 480 | 3, 5, 62, 63 | 6 | 3 |

## Observations

1. **A language with no cutter is in the index but not in the search.** The chain can still reach
   such a file when a seed names it. This is the first measured case; SQL and Fortran will show
   whether it is the same for them.
2. **"Who inherits from this" again** (Q6, 39). All 16 classes are in one file, and the header
   line of each class (`class Symbol(Object, str):`) would answer the question. The whole-file
   piece keeps the class names and drops the bases. If that piece kept the full header line of
   each class and function it lists, this question would be answered from one body.
3. **The best repository of the last eight.** Eight of ten answers scored 42 or more with no wrong
   fact. The two that did not are the two with a structural cause (Q6, Q7).
4. **A reference that is wrong where the answer is right** (Q10). Third case after geopandas Q10
   and Q5.

## Twenty-four repositories, all with the fill-up

| | sphinx | numba | pennylane | yt-dlp | checkov | frictionless-py | web3.py | sanic | seaborn | xarray | docker-py | tox | pint | jsonargparse | mkdocs | cekit | dwave-cloud-client | geopandas | pybryt | qibo | fitbenchmarking | responses | Pillow | hy |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Mean score | 45.3 | 44.8 | 45.5 | 45.8 | 38.9 | 45.6 | 42.8 | 43.8 | 43.2 | 42.9 | 45.0 | 43.6 | 45.1 | 44.8 | 42.3 | 42.7 | 42.7 | 44.8 | 45.2 | 43.8 | 44.7 | 43.3 | 42.0 | 44.5 |
| Questions with no seed over the line | 0 | 0 | 2 | 0 | 4 | 2 | 4 | 1 | 2 | 1 | 0 | 1 | 1 | 0 | 2 | 2 | 0 | 1 | 0 | 1 | 1 | 1 | 0 | 0 |
| Mean time | 14.5 s | 16.1 s | 14.5 s | 14.8 s | 11.4 s | 13.7 s | 12.6 s | 15.2 s | 13.1 s | 12.4 s | 9.0 s | 12.7 s | 10.5 s | 13.4 s | 18.4 s | 16.3 s | 12.2 s | 14.7 s | 10.6 s | 15.0 s | 15.4 s | 13.9 s | 16.1 s | 15.5 s |
| Mean Jev cost | $0.069 | $0.043 | $0.030 | $0.037 | $0.0125 | $0.022 | $0.024 | $0.025 | $0.016 | $0.025 | $0.012 | $0.017 | $0.014 | $0.018 | $0.040 | $0.0132 | $0.0138 | $0.0250 | $0.0085 | $0.0170 | $0.0166 | $0.0093 | $0.0224 | $0.0152 |
| Mean writer input (tokens) | 13,585 | 42,455 | 19,449 | 28,208 | 5,971 | 10,817 | 15,071 | 26,571 | 8,933 | 14,058 | 10,477 | 12,106 | 11,462 | 19,089 | 2,845 | 7,526 | 10,284 | 9,593 | 7,332 | 6,767 | 10,358 | 3,234 | 9,994 | 7,791 |

The yt-dlp time, cost and input figures are from its first run; only its Q8 was rerun with the fill-up.
The cekit figures count the second run of Q10. The fitbenchmarking figures count the second run of Q7.

Two hundred and forty questions, twenty-four repositories, with the fill-up: 10,531 of 12,000, a mean of **43.9**.

| | Questions | Score | Mean |
|---|---|---|---|
| With at least one seed over the line | 214 | 9,507 of 10,700 | 44.4 |
| With no seed over the line (fill-up only) | 26 | 1,024 of 1,300 | 39.4 |