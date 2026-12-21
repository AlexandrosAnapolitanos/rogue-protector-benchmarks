# SWE-QA-Pro: stfc/PSyclone

Run of 7 December 2026 on the rogue-protector QA. Last of the 26 repositories.

## What was measured

- Benchmark: SWE-QA-Pro (`TIGER-Lab/SWE-QA-Pro-Bench`), 260 questions on 26 repositories.
- This file: the 10 questions of `stfc/PSyclone` at commit
  `0a0cfa6f0577acc4b4d9c2ad21a27794af97449b` (2,116 files: 709 Python, 908 `.f90`, 37 `.x90`).
- **Fourth repository with another language (Fortran).** PSyclone is a Python tool that reads
  and writes Fortran; the Fortran files are test inputs and examples. All ten references cite
  Python, YAML and Makefiles only.
- Marking sheet: the benchmark's own. Five marks from 1 to 10 against the reference answer
  (correctness, completeness, relevance, clarity, reasoning), summed to a score out of 50.
- Each question was asked once. No code was changed for this repository. The change made after
  cekit Q10 was on; Q6 had 0 seeds over the line but 5 places over the floor, so the normal
  fill-up served it and the change did not act.

## Two limits on these figures

1. **The judge is not the benchmark's judge.** The benchmark marks with OpenAI `gpt-5-2025-08-07`.
   These answers were marked by Claude, using the same sheet. The benchmark has no list of points an
   answer must contain: it is one free-text reference per question and a judge's five marks.
2. **10 questions of 260, one repository of 26.** The published figure for the whole benchmark
   (40.67, Claude Sonnet 4.5 with the benchmark's agent) is not the same measurement.

## How the Fortran files were handled

From the log:

- **In the index and in the search.** The lean index cut all 2,116 files into 11,868 pieces in
  4.1 s. Semble searched 1,735 files (28,890 chunks); its index took 3.9 s to build, once.
- **A Fortran file is one whole-file piece** (the same as SQL; nothing inside it has its own
  piece).
- **They were offered rarely and never taken.** Of the 1,720 places scored in the ten questions,
  20 were Fortran (Q4 10, Q6 6, Q7 4). The best score was 1.10; the seed line is 1.9. None became
  a seed. The chain gave one verdict on a Fortran file and did not attach it. No Fortran file is
  in any answer's sources.
- **Makefiles and `.mk` files are searched too**, as whole-file pieces (Q6 took two as seeds).

So Fortran needs no extra code for this benchmark and cost nothing here.

Summary of the four other-language repositories:

| Repository | Language | In the lean index | In Semble's search | Cut | Marks lost because of it |
|---|---|---|---|---|---|
| Pillow | C | yes | yes | by function, macro, struct | 0 |
| hy | Hy (Lisp) | yes | **no** | whole file | 8 (Q7) |
| sqlfluff | SQL | yes | yes | whole file | 0 (extra rounds on three questions) |
| PSyclone | Fortran | yes | yes | whole file | 0 |

## How the claims were checked

About 200 concrete claims across the ten answers were checked in the source at the benchmark
commit: quoted code in `parallel_loop_trans.py`, `dependency_tools.py`, `symbol_table.py`,
`acc_update_trans.py`, `acc_directives.py`, `adjoint_utils.py`, `lfric_adjoint_harness.py`, the
intrinsic transformation classes, the seven workflow files, and three Makefiles. Long answers were
not checked sentence by sentence; the claims that carry the answer were, plus a sample of the rest.

Found: 1 wrong fact.

| Q | Wrong claim | In the source |
|---|---|---|
| 6 | Every object rule depends on the phony `dirs` target, which "serialises" the build and "forces all compilation to wait" | The rule and the phony target are there (Makefile lines 72, 102, 130). But `dirs` is one `mkdir -p`; the compilations wait for that single command and then run in parallel. It is not a scaling limit. |

## Settings

Semble 0.8.0 with one query (the question as asked); code, docs and config searched (1,735 files,
28,890 chunks; the lean index holds 2,116 files and 11,868 pieces); 40 places per round; seed line
at Jev score 1.9; go on until 5 seeds or 480 places; the fill-up: when the search ends under 5
seeds, the best-scored places under the line are taken as seeds, best first, up to 5, no lower
than 1.0 (`JEV_MIN_SCORE_LOW=1`), and under 1.0 only when there is no seed at all; chains of 2 hops
with triage; writer DeepSeek v4.1 flash through OpenRouter.

## Result

| Q | Correctness | Completeness | Relevance | Clarity | Reasoning | Score | Seeds over the line | Seeds added |
|---|---|---|---|---|---|---|---|---|
| 1 | 10 | 9 | 9 | 7 | 9 | 44 | 5 | 0 |
| 2 | 10 | 10 | 10 | 7 | 10 | 47 | 9 | 0 |
| 3 | 10 | 9 | 10 | 8 | 10 | 47 | 13 | 0 |
| 4 | 10 | 9 | 10 | 8 | 10 | 47 | 5 | 0 |
| 5 | 10 | 10 | 10 | 8 | 10 | 48 | 8 | 0 |
| 6 | 6 | 4 | 7 | 7 | 6 | 30 | 0 | 5 |
| 7 | 8 | 6 | 8 | 7 | 8 | 37 | 3 | 2 |
| 8 | 10 | 10 | 10 | 8 | 10 | 48 | 5 | 0 |
| 9 | 9 | 4 | 9 | 9 | 6 | 37 | 5 | 0 |
| 10 | 10 | 10 | 9 | 7 | 10 | 46 | 7 | 0 |
| **Mean** | 9.3 | 8.1 | 9.2 | 7.6 | 8.9 | **43.1** | | |

Total: 431 of 500. Eight answers are presentable to an end user. Q6 is not (it did not find the
build files the question is about). Q9 is honest but lists 3 of the 9 classes.

## What the fill-up did here

Bold = a place the reference answer uses that was not taken.

| Q | Seeds over the line | Seeds added (score) | Left just outside |
|---|---|---|---|
| 1 | 5 | – | `LoopFuseTrans` 1.78; **`DependencyTools`** reached by the chain |
| 2 | 9 | – | – |
| 3 | 13 | – | – |
| 4 | 5 | – | `get_forward_dependence` 1.85, `ParallelLoopTrans.validate` 1.84 |
| 5 | 8 | – | – |
| 6 | 0 | `psyclone.mk` 1.76, `Makefile.inc` 1.41, `_infrastructure_built` 1.35, `gocean_build._build_infrastructure` 1.31, `lfric_build._build_infrastructure` 1.30 | **`examples/top_level.mk` and `examples/Makefile` were never scored**; `examples/common.mk` scored 0.68 |
| 7 | 3 | `find_container_psyir` 1.87, `_add_dependencies_from_index_list` 1.78 | `_compute_accesses` 1.78; **`Node.reference_accesses`, `VariablesAccessInfo`** not seeds |
| 8 | 5 | – | – |
| 9 | 5 | – | **`transformations.py` whole file 1.87** (it holds 6 of the 9 classes), `ParallelLoopTrans` 1.79 |
| 10 | 7 | – | – |

## Cost and time

| Q | Seeds | Places scored | Chain verdicts | Bodies to the writer | Writer input (tokens) | Total time | Jev cost |
|---|---|---|---|---|---|---|---|
| 1 | 5 | 80 | 57 | 12 | 32,308 | 26.2 s | $0.0288 |
| 2 | 9 | 40 | 66 | 27 | 26,518 | 15.6 s | $0.0174 |
| 3 | 13 | 40 | 55 | 23 | 41,950 | 16.6 s | $0.0193 |
| 4 | 5 | 320 | 97 | 25 | 38,349 | 24.1 s | $0.0483 |
| 5 | 8 | 80 | 93 | 27 | 33,210 | 12.2 s | $0.0379 |
| 6 | 5 | 480 | 69 | 12 | 16,888 | 20.6 s | $0.0479 |
| 7 | 5 | 480 | 120 | 38 | 51,382 | 28.9 s | $0.0543 |
| 8 | 5 | 40 | 51 | 17 | 13,967 | 14.4 s | $0.0114 |
| 9 | 5 | 120 | 51 | 8 | 7,222 | 13.8 s | $0.0259 |
| 10 | 7 | 40 | 122 | 36 | 39,518 | 14.1 s | $0.0266 |
| **Mean** | | | | | **30,131** | **18.7 s** | **$0.0318** |

The slowest repository and the second largest writer input of the 26 (numba: 42,455). The bodies
here are long: Q1 sent 12 bodies and 136,546 characters. Q1's time includes building both indexes
(3.9 s and 4.1 s), done once.

## Where the 69 lost marks went

| Blame | Marks | Where |
|---|---|---|
| Writer | 40 | Q1 5, Q2 3, Q3 3, Q4 3, Q5 2, Q6 8, Q7 7, Q8 2, Q9 3, Q10 4 |
| Judge | 16 | Q1 1, Q6 4, Q7 6, Q9 5 |
| Search | 8 | Q6 8 |
| Piece label | 5 | Q9 5 |
| Chain | 0 | |

- **Search (8), Q6.** The reference's files are `examples/top_level.mk` and `examples/Makefile`
  (the `${MAKE} -C` rules). In 480 scored places neither was offered. The test-build helpers and
  tutorial Makefiles were offered and taken instead.
- **Writer (40).** Q6 (8): the wrong fact above, and three sections that end "I cannot quantify".
  Q7 (7): ten mechanisms, all in the code, but only one of the reference's three; 51,382 tokens in.
  The rest is length and "(evidence N)" labels.
- **Judge (16).** Q7 (6): the five seeds sat at ranks 114 to 475 and none scored over 2.01; the
  reference's places (`Node.reference_accesses`, `VariablesAccessInfo`) were not among them. Q9
  (5): the file with six of the nine classes scored 1.87.
- **Piece label (5), Q9.** "Who inherits from this", third time (hy Q6, sqlfluff Q1). Six
  subclasses are in `src/psyclone/transformations.py`. One was a seed; the other five would show
  in a whole-file piece that kept each class's header line.

## Where the seeds sat in Semble's ranking

| Q | Places scored | Ranks of the seeds over the line | Ranks of the seeds added | Bodies added by the chain |
|---|---|---|---|---|
| 1 | 80 | 5, 21, 37, 49, 80 | – | 7 |
| 2 | 40 | 9, 12, 17, 19, 29, 31, 35, 38, 40 | – | 18 |
| 3 | 40 | 1, 4, 5, 6, 7, 8, 9, 17, 18, 26, 27, 31, 32 | – | 10 |
| 4 | 320 | 66, 68, 130, 182, 318 | – | 20 |
| 5 | 80 | 17, 20, 29, 48, 52, 56, 61, 63 | – | 19 |
| 6 | 480 | – | 96, 112, 120, 180, 184 | 7 |
| 7 | 480 | 231, 468, 475 | 114, 332 | 33 |
| 8 | 40 | 19, 24, 25, 30, 31 | – | 12 |
| 9 | 120 | 3, 48, 55, 75, 90 | – | 3 |
| 10 | 40 | 1, 2, 11, 17, 20, 30, 39 | – | 29 |

## Observations

1. **Fortran is searched and costs nothing here.** Only Hy, of the four other languages, was left
   out of the search.
2. **YAML cut by key worked well** (Q3, 47): 12 of the 13 seeds were keys of workflow files
   (`jobs`, `jobs.build-documentation`, `on.push`).
3. **Four "why is it slow" questions** (Q4, Q6, Q7, Q10). Where the code asked about was found
   (Q4 47, Q10 46) the answers read the cost off the loops and said plainly there is no timing
   data. Where it was not found (Q6 30, Q7 37) the answers filled the space with other mechanisms.
4. **Deep ranks.** Q4 found its best seed at rank 318 and Q7 at ranks 231, 468 and 475. Without
   the rule to go on to 480 places these would be no-seed questions.

## Twenty-six repositories, all with the fill-up

| | sphinx | numba | pennylane | yt-dlp | checkov | frictionless-py | web3.py | sanic | seaborn | xarray | docker-py | tox | pint | jsonargparse | mkdocs | cekit | dwave-cloud-client | geopandas | pybryt | qibo | fitbenchmarking | responses | Pillow | hy | sqlfluff | PSyclone |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Mean score | 45.3 | 44.8 | 45.5 | 45.8 | 38.9 | 45.6 | 42.8 | 43.8 | 43.2 | 42.9 | 45.0 | 43.6 | 45.1 | 44.8 | 42.3 | 42.7 | 42.7 | 44.8 | 45.2 | 43.8 | 44.7 | 43.3 | 42.0 | 44.5 | 43.9 | 43.1 |
| Questions with no seed over the line | 0 | 0 | 2 | 0 | 4 | 2 | 4 | 1 | 2 | 1 | 0 | 1 | 1 | 0 | 2 | 2 | 0 | 1 | 0 | 1 | 1 | 1 | 0 | 0 | 1 | 1 |
| Mean time | 14.5 s | 16.1 s | 14.5 s | 14.8 s | 11.4 s | 13.7 s | 12.6 s | 15.2 s | 13.1 s | 12.4 s | 9.0 s | 12.7 s | 10.5 s | 13.4 s | 18.4 s | 16.3 s | 12.2 s | 14.7 s | 10.6 s | 15.0 s | 15.4 s | 13.9 s | 16.1 s | 15.5 s | 15.3 s | 18.7 s |
| Mean Jev cost | $0.069 | $0.043 | $0.030 | $0.037 | $0.0125 | $0.022 | $0.024 | $0.025 | $0.016 | $0.025 | $0.012 | $0.017 | $0.014 | $0.018 | $0.040 | $0.0132 | $0.0138 | $0.0250 | $0.0085 | $0.0170 | $0.0166 | $0.0093 | $0.0224 | $0.0152 | $0.0162 | $0.0318 |
| Mean writer input (tokens) | 13,585 | 42,455 | 19,449 | 28,208 | 5,971 | 10,817 | 15,071 | 26,571 | 8,933 | 14,058 | 10,477 | 12,106 | 11,462 | 19,089 | 2,845 | 7,526 | 10,284 | 9,593 | 7,332 | 6,767 | 10,358 | 3,234 | 9,994 | 7,791 | 13,006 | 30,131 |

The yt-dlp time, cost and input figures are from its first run; only its Q8 was rerun with the fill-up.
The cekit figures count the second run of Q10. The fitbenchmarking figures count the second run of Q7.

**The whole benchmark: 260 questions, 26 repositories, with the fill-up: 11,401 of 13,000, a mean of 43.85.**

| | Questions | Score | Mean |
|---|---|---|---|
| With at least one seed over the line | 232 | 10,311 of 11,600 | 44.4 |
| With no seed over the line (fill-up only) | 28 | 1,090 of 1,400 | 38.9 |

Published figure for comparison: 40.67 (Claude Sonnet 4.5 with the benchmark's agent, judged by
gpt-5). The two limits at the top of this file apply: these marks are Claude's, not gpt-5's.