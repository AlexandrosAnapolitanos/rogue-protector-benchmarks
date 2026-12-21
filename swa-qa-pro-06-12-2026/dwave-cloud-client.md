# SWE-QA-Pro: dwavesystems/dwave-cloud-client

Run of 7 December 2026 on the rogue-protector QA.

## What was measured

- Benchmark: SWE-QA-Pro (`TIGER-Lab/SWE-QA-Pro-Bench`), 260 questions on 26 repositories.
- This file: the 10 questions of `dwavesystems/dwave-cloud-client` at commit
  `88e14e9b745957569d86ca8d8fcd1461ff7101b9` (67 files, 38 of them Python).
- Marking sheet: the benchmark's own. Five marks from 1 to 10 against the reference answer
  (correctness, completeness, relevance, clarity, reasoning), summed to a score out of 50.
- Each question was asked once.
- First repository run with the change made after cekit Q10: when a question ends with 0 seeds even
  at the fill-up floor, the best-scored places under the floor are taken, best first, up to 5. No
  question here ended with 0 seeds, so the change did not act in this run.

## Two limits on these figures

1. **The judge is not the benchmark's judge.** The benchmark marks with OpenAI `gpt-5-2025-08-07`.
   These answers were marked by Claude, using the same sheet. The benchmark has no list of points an
   answer must contain: it is one free-text reference per question and a judge's five marks.
2. **10 questions of 260, one repository of 26.** The published figure for the whole benchmark
   (40.67, Claude Sonnet 4.5 with the benchmark's agent) is not the same measurement.

## How the claims were checked

About 170 concrete claims across the ten answers were checked in the source at the benchmark
commit: class declarations and imports of the four client modules, quoted code, thread-count and
batch-size constants, the request paths, the CI file, test bodies, docstrings quoted from
`concurrency.py` and `client.py`. Long answers were not checked sentence by sentence; the claims
that carry the answer were, plus a sample of the rest.

Found: 1 wrong fact.

| Q | What | Kind |
|---|---|---|
| 10 | Opens with "the Client's upload pipeline needs to reorder queued work by priority". No call passes a priority: the one `submit` to the priority executor (`client.py` line 1865) has none, so the parts run in the order they are submitted | wrong fact |

## Settings

Semble 0.8.0 with one query (the question as asked); code, docs and config searched (58 files,
807 chunks; the lean index holds 67 files and 794 pieces); 40 places per round; seed line at Jev
score 1.9; go on until 5 seeds or 480 places; the fill-up: when the search ends under 5 seeds, the
best-scored places under the line are taken as seeds, best first, up to 5, no lower than 1.0
(`JEV_MIN_SCORE_LOW=1`), and under 1.0 only when there is no seed at all; chains of 2 hops with
triage; writer DeepSeek v4.1 flash through OpenRouter.

## Result

| Q | Correctness | Completeness | Relevance | Clarity | Reasoning | Score | Seeds over the line | Seeds added |
|---|---|---|---|---|---|---|---|---|
| 1 | 10 | 8 | 9 | 9 | 10 | 46 | 10 | 0 |
| 2 | 9 | 8 | 9 | 8 | 9 | 43 | 3 | 2 |
| 3 | 10 | 10 | 8 | 7 | 10 | 45 | 11 | 0 |
| 4 | 10 | 8 | 9 | 9 | 9 | 45 | 4 | 1 |
| 5 | 10 | 10 | 9 | 9 | 10 | 48 | 7 | 0 |
| 6 | 10 | 6 | 7 | 8 | 6 | 37 | 1 | 4 |
| 7 | 10 | 8 | 9 | 9 | 8 | 44 | 5 | 0 |
| 8 | 10 | 6 | 10 | 9 | 8 | 43 | 1 | 1 |
| 9 | 10 | 7 | 9 | 8 | 8 | 42 | 4 | 1 |
| 10 | 7 | 6 | 7 | 8 | 6 | 34 | 5 | 0 |
| **Mean** | 9.6 | 7.7 | 8.6 | 8.4 | 8.4 | **42.7** | | |

Total: 427 of 500. Nine answers are presentable to an end user. Q10 is presentable only in part:
its first paragraph accepts a premise the code does not support.

## What the fill-up did here

Bold = a place the reference answer uses that was not taken.

| Q | Seeds over the line | Seeds added (score) | Left just outside |
|---|---|---|---|
| 1 | 10 | – | **`UnstructuredSolver` 1.88, `StructuredSolver` 1.88**, `Client` 1.83 |
| 2 | 3 | `BaseUrlSession.request` 1.78, `BaseUrlSession.__init__` 1.72 | `create_url` 1.64; **`_fetch_solvers` 1.19** |
| 3 | 11 | – | `TestQPCoders` 1.89 |
| 4 | 4 | `load_profile_from_files` 1.82 | `load_config_from_files` 1.78; **`create_session` 1.43** |
| 5 | 7 | – | `TimeoutingHTTPAdapter` 1.80 (attached by the chain) |
| 6 | 1 | `Client.__init__` 1.82, `Client` 1.80, `_do_load_results` 1.53, `client.py` whole file 1.39 | `_do_submit_problems` 1.34 (attached by the chain) |
| 7 | 5 | – | `Client` 1.39 |
| 8 | 1 | `.travis.yml` `script` 1.83 | **`.travis.yml` `install` 0.75** (under the floor); **`.coveragerc` and `tests/requirements.txt` were not among the 480 places scored** |
| 9 | 4 | `_PrioritizedWorkItem.__init__` 1.86 | `Client.__init__` 1.83, `_upload_problem_worker` 1.80 (both attached by the chain); **`PriorityThreadPoolExecutor` 1.78** |
| 10 | 5 | – | **`Client.__init__` 1.82**, `_submit` 1.38, `_do_submit_problems` 1.26 |

Every question had at least one seed over the line.

## Cost and time

| Q | Seeds | Places scored | Chain verdicts | Bodies to the writer | Writer input (tokens) | Total time | Jev cost |
|---|---|---|---|---|---|---|---|
| 1 | 10 | 80 | 58 | 16 | 13,781 | 13.0 s | $0.0115 |
| 2 | 5 | 480 | 33 | 12 | 17,735 | 16.0 s | $0.0219 |
| 3 | 11 | 40 | 87 | 36 | 21,661 | 18.9 s | $0.0137 |
| 4 | 5 | 480 | 24 | 6 | 12,275 | 13.4 s | $0.0200 |
| 5 | 7 | 80 | 31 | 13 | 11,165 | 9.5 s | $0.0096 |
| 6 | 5 | 480 | 23 | 8 | 8,571 | 12.8 s | $0.0189 |
| 7 | 5 | 40 | 14 | 6 | 2,332 | 6.5 s | $0.0030 |
| 8 | 2 | 480 | 4 | 2 | 389 | 8.4 s | $0.0146 |
| 9 | 5 | 480 | 27 | 10 | 8,627 | 12.0 s | $0.0192 |
| 10 | 5 | 80 | 26 | 9 | 6,305 | 11.4 s | $0.0051 |
| **Mean** | | | | | **10,284** | **12.2 s** | **$0.0138** |

Q2 and Q4 sent 17,735 and 12,275 tokens for 12 and 6 bodies: `client.py` and `config.py` have long
docstrings, and their whole-file pieces and the `Client` class were among the bodies.

## Where the 73 lost marks went

| Blame | Marks | Where |
|---|---|---|
| Writer | 50 | Q1 2, Q2 4, Q3 5, Q4 3, Q5 2, Q6 11, Q7 4, Q8 1, Q9 6, Q10 12 |
| Judge | 20 | Q1 2, Q2 3, Q4 2, Q6 2, Q7 2, Q8 3, Q9 2, Q10 4 |
| Search | 3 | Q8 3 |
| Chain | 0 | |

- **Writer (50).** Three answers hold the facts and do not draw the conclusion.
  - Q6 (11): it lists that the token is one static attribute, copied into each thread's session,
    with no refresh path, and had `_do_load_results` (which raises `SolverAuthenticationError` on
    401). It then says the evidence "does not demonstrate a specific bottleneck mechanism". The
    reference's answer is those same facts.
  - Q9 (6): it had the loop that submits the parts and saw no `priority=`, and stops at "the design
    intent cannot be asserted". The reference says: no priority is passed, so the executor behaves
    as a standard one, and the real difference is 10 threads against 1.
  - Q10 (12): the question's premise is false (problem submissions do not use the priority
    executor; they use plain queues and worker threads). The answer first agrees with the premise,
    then says further down that the executor is used only for part uploads, and never says how
    submissions are in fact handled.
  - The rest is length (Q3: 3,658 tokens) and the closing lists of what was not read.
- **Judge (20).** One place per question scored under the places taken; see the fill-up table. The
  largest: Q10 (4), `Client.__init__` scored 1.82 and keep 0.47 in the chain; Q8 (3), the `install`
  step scored 0.75; Q2 (3), `_fetch_solvers`, which holds the request path, scored 1.19.
- **Search (3).** Q8: `.coveragerc` and `tests/requirements.txt` are in the index but were not
  among the 480 places Semble offered (794 pieces in all).

## Where the seeds sat in Semble's ranking

| Q | Places scored | Ranks of the seeds over the line | Ranks of the seeds added | Bodies added by the chain |
|---|---|---|---|---|
| 1 | 80 | 7, 9, 16, 44, 48, 49, 53, 55, 61, 79 | – | 6 |
| 2 | 480 | 21, 56, 111 | 113, 114 | 7 |
| 3 | 40 | 1, 5, 7, 8, 9, 10, 12, 16, 23, 32, 39 | – | 25 |
| 4 | 480 | 2, 4, 6, 9 | 11 | 1 |
| 5 | 80 | 1, 3, 4, 49, 51, 58, 64 | – | 6 |
| 6 | 480 | 5 | 1, 14, 15, 104 | 3 |
| 7 | 40 | 1, 3, 4, 5, 7 | – | 1 |
| 8 | 480 | 13 | 12 | 0 |
| 9 | 480 | 16, 99, 100, 76 | 77 | 5 |
| 10 | 80 | 1, 36, 37, 56, 57 | – | 4 |

## Observations

1. **A false premise with seeds is harder than one without.** cekit Q10 had no evidence and, once
   given the nearest code, said so. Here Q10 found five strong places in `concurrency.py` that all
   describe the priority executor, and the answer explained that executor well and followed the
   question's wording. The place that shows the premise is false (`Client.__init__`, where the
   submission queues are plain) scored 1.82.
2. **The writer stops short of the conclusion on "why" questions** when no comment states the
   reason (Q6, Q9). In both, the reference's answer is a reading of the code the writer had.
3. **The whole-file pieces of the three small client modules were useful** in Q1: the import line
   `from dwave.cloud.solver import StructuredSolver as Solver` is module-level code.
4. **Config again scored well**: `.travis.yml` `after_success` 2.78 in Q8. The loss there was the
   two files Semble did not offer.

## Seventeen repositories, all with the fill-up

| | sphinx | numba | pennylane | yt-dlp | checkov | frictionless-py | web3.py | sanic | seaborn | xarray | docker-py | tox | pint | jsonargparse | mkdocs | cekit | dwave-cloud-client |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Mean score | 45.3 | 44.8 | 45.5 | 45.8 | 38.9 | 45.6 | 42.8 | 43.8 | 43.2 | 42.9 | 45.0 | 43.6 | 45.1 | 44.8 | 42.3 | 42.7 | 42.7 |
| Questions with no seed over the line | 0 | 0 | 2 | 0 | 4 | 2 | 4 | 1 | 2 | 1 | 0 | 1 | 1 | 0 | 2 | 2 | 0 |
| Mean time | 14.5 s | 16.1 s | 14.5 s | 14.8 s | 11.4 s | 13.7 s | 12.6 s | 15.2 s | 13.1 s | 12.4 s | 9.0 s | 12.7 s | 10.5 s | 13.4 s | 18.4 s | 16.3 s | 12.2 s |
| Mean Jev cost | $0.069 | $0.043 | $0.030 | $0.037 | $0.0125 | $0.022 | $0.024 | $0.025 | $0.016 | $0.025 | $0.012 | $0.017 | $0.014 | $0.018 | $0.040 | $0.0132 | $0.0138 |
| Mean writer input (tokens) | 13,585 | 42,455 | 19,449 | 28,208 | 5,971 | 10,817 | 15,071 | 26,571 | 8,933 | 14,058 | 10,477 | 12,106 | 11,462 | 19,089 | 2,845 | 7,526 | 10,284 |

The yt-dlp time, cost and input figures are from its first run; only its Q8 was rerun with the fill-up.
The cekit figures count the second run of Q10.

One hundred and seventy questions, seventeen repositories, with the fill-up: 7,448 of 8,500, a mean of **43.8**.

| | Questions | Score | Mean |
|---|---|---|---|
| With at least one seed over the line | 148 | 6,593 of 7,400 | 44.6 |
| With no seed over the line (fill-up only) | 22 | 855 of 1,100 | 38.9 |