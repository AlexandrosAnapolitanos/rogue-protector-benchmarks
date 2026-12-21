# SWE-QA-Pro: tox-dev/tox

Run of 6 December 2026 on the rogue-protector QA.

## What was measured

- Benchmark: SWE-QA-Pro (`TIGER-Lab/SWE-QA-Pro-Bench`), 260 questions on 26 repositories.
- This file: the 10 questions of `tox-dev/tox` at commit
  `984ce025ad8e75e323877fb5f34128abcfba950d` (129 files, 74 of them Python).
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

About 170 concrete claims across the ten answers were checked in the source at the benchmark
commit: quoted code, class and function names, line numbers, error texts, test names and
assertions, sentences quoted from the docs. Long answers were not checked sentence by sentence;
the claims that carry the answer were, plus a sample of the rest.

Found: 1 wrong fact, and 2 answers that refuse the question.

| Q | What | Kind |
|---|---|---|
| 4 | Gives lines 18 and 19 of `session/__init__.py` for the two imports; they are at lines 20 and 21 | wrong line |
| 5 | "The evidence is insufficient to answer the question as posed"; true of its evidence (three lines of `docs/conf.py`) | refusal |
| 9 | "The evidence does not support the premise of the question", followed by a correct description of the validation | refusal of a "why" |

## Settings

Semble 0.8.0 with one query (the question as asked); code, docs and config searched (114 files,
1,137 chunks); 40 places per round; seed line at Jev score 1.9; go on until 5 seeds or 480 places;
the fill-up: when the search ends under 5 seeds, the best-scored places under the line are taken as
seeds, best first, up to 5, no lower than 1.0 (`JEV_MIN_SCORE_LOW=1`); chains of 2 hops with triage;
writer DeepSeek v4.1 flash through OpenRouter.

## Result

**43.6 of 50** (436 of 500).

| Q | Correct | Complete | Relevant | Clear | Reasoning | Score | Seeds over the line | Seeds added |
|---|---|---|---|---|---|---|---|---|
| 1 | 10 | 10 | 10 | 9 | 9 | 48 | 4 | 1 |
| 2 | 10 | 9 | 9 | 8 | 9 | 45 | 9 | – |
| 3 | 10 | 9 | 10 | 9 | 9 | 47 | 2 | 3 |
| 4 | 9 | 10 | 10 | 9 | 9 | 47 | 2 | 3 |
| 5 | 8 | 4 | 6 | 8 | 6 | 32 | 0 | 3 |
| 6 | 10 | 10 | 9 | 8 | 9 | 46 | 11 | – |
| 7 | 10 | 9 | 9 | 9 | 9 | 46 | 6 | – |
| 8 | 9 | 8 | 9 | 9 | 9 | 44 | 5 | – |
| 9 | 8 | 6 | 7 | 8 | 6 | 35 | 5 | – |
| 10 | 10 | 9 | 9 | 9 | 9 | 46 | 6 | – |
| **Mean** | **9.4** | **8.4** | **8.8** | **8.6** | **8.4** | **43.6** | | |

No answer was written without evidence. Eight are presentable. Q5 is not (a refusal). Q9 is half
presentable: the description is right, the "why" is not answered.

## What the fill-up did here

Four questions ended the search under 5 seeds.

| Q | Seeds over the line | Seeds added (score, place, rank) | Left just outside (score) |
|---|---|---|---|
| 1 | `_apply_factors`, `_split_factor_expr`, `_is_negated_factor`, `test_factor_ops` | 1.89 `test_envconfigs_based_on_factors` (267) | 1.88 `test_factors_in_boolean`; 1.82 `_list_section_factors`; 1.72 `_base_factor_name` |
| 3 | `_check_external_allowed_and_warn`, `_venv_lookup_and_check_external_whitelist` | 1.78 `VirtualEnv` (77); 1.54 `getcommandpath` (78); 1.38 `tox_addoption` (9) | 1.25 `parseconfig`; **1.18 `is_allowed_external`**; 1.16 `add_testenv_attribute` |
| 4 | `ENV_VAR_KEY`, `run_parallel` | 1.76 `subcommand_test` (8); 1.69 `session/__init__.py`, whole-file piece (11); 1.65 `OFF_VALUE` (51) | 1.62 `DEFAULT_PARALLEL`; 1.55 `changelog/1139.feature.rst` |
| 5 | none | 1.79 `html_static_path` (8); 1.08 `html_theme` (52); 1.06 `templates_path` (50) | **0.96 `docs/_static/custom.css`**; 0.93 `extensions`; **0.92 `html_theme_options`** (all under the floor) |

In bold: the places the reference answer is built on that were not taken.

- **Q3 and Q4 are the fill-up at its best.** Three of the five seeds in each are added ones, and
  each is a step of the reference's chain: `getcommandpath` and the option registration in Q3; the
  parent-side check `subcommand_test`, the imports and `OFF_VALUE` in Q4. Both score 47.
- **Q5 could not be filled.** Only 3 places of 480 scored 1.0 or more. The style sheet scored 0.96,
  which is 0.04 under the floor. The SVG file is not in the index at all.

## Cost and time

| Q | Seeds | Places scored | Bodies to the writer | Writer input (tokens) | Total time | Jev cost |
|---|---|---|---|---|---|---|
| 1 | 5 | 480 | 9 | 11,662 | 16.4 s | $0.0199 |
| 2 | 9 | 240 | 20 | 9,617 | 12.3 s | $0.0143 |
| 3 | 5 | 480 | 11 | 9,830 | 13.9 s | $0.0238 |
| 4 | 5 | 480 | 8 | 3,330 | 11.4 s | $0.0217 |
| 5 | 3 | 480 | 3 | 1,127 | 11.0 s | $0.0180 |
| 6 | 11 | 40 | 42 | 30,034 | 10.1 s | $0.0134 |
| 7 | 6 | 80 | 19 | 22,533 | 14.7 s | $0.0168 |
| 8 | 5 | 480 | 25 | 13,700 | 16.8 s | $0.0215 |
| 9 | 5 | 40 | 6 | 2,997 | 7.8 s | $0.0048 |
| 10 | 6 | 40 | 13 | 16,228 | 12.4 s | $0.0134 |
| **Sum** | 60 | 2,840 | 156 | 121,058 | **126.8 s** | **$0.168** |
| **Mean** | | 284 | | 12,106 | **12.7 s** | **$0.017** |

Q1 includes the first index build and cut of the repository (index 0.88 s, cutting 0.19 s for 129 files).
The writer's own cost is not in these figures; it was not recorded. The writer wrote 15,865 tokens in all.

## Where the 64 lost marks went

| Cause | Marks | What it is |
|---|---|---|
| Writer | 33 | Q9: opens by rejecting the question and never gives a reason (9); Q2: "line 8 in the evidence" as a place name, and a side path (4); Q6: "(evidence N)" on most lines of a 2,587-token answer (4); Q8: does not use the double `_apply_factors` call that its own Q6 answer quotes (3); Q4: two wrong line numbers (3); Q5: four paragraphs to say "not found" (3); small items in Q1, Q3, Q7, Q10 (7) |
| Search (Semble) | 13 | Q5: `docs/_static/img/tox.svg` is not in the index (7); Q9: `add_testenv_attribute` and `make_envconfig`, where options are registered at run time, were not in the 40 places scored (6) |
| Judge (Jev) | 11 | Q5: `custom.css` at 0.96 and `html_theme_options` at 0.92, both under the floor of 1.0 (8); Q8: `getstring` reached by the chain with keep 0.49, under the 0.5 line (3) |
| Chain | 7 | `is_allowed_external` (Q3: 2); the isolated builder: the whole-file piece of `isolated.py` was attached, not `build` (Q7: 2); the version tuples and the `basepython` conflict check (Q10: 2); `.tox-config1` (Q2: 1) |

## Where the seeds sat in Semble's ranking

| Q | Places scored | Ranks of the seeds over the line | Ranks of the seeds added | Leads added by the chain |
|---|---|---|---|---|
| 1 | 480 | 2, 3, 7, 89 | 267 | 4 |
| 2 | 240 | 12, 15, 20, 167, 220, 221, 222, 239, 240 | – | 11 |
| 3 | 480 | 2, 118 | 9, 77, 78 | 6 |
| 4 | 480 | 4, 50 | 8, 11, 51 | 3 |
| 5 | 480 | none | 8, 50, 52 | 0 |
| 6 | 40 | 12, 13, 15, 16, 18, 21, 25, 26, 27, 29, 39 | – | 31 |
| 7 | 80 | 4, 12, 23, 30, 62, 73 | – | 13 |
| 8 | 480 | 139, 140, 148, 149, 471 | – | 20 |
| 9 | 40 | 14, 17, 18, 19, 23 | – | 1 |
| 10 | 40 | 1, 3, 4, 21, 22, 29 | – | 7 |

- Of the 50 seeds over the line, 34 sat in the first 40 places.
- Q8 is the opposite case: none of its five seeds was in the first 100 places. The best one
  (`_expand_envstr`, 2.22) sat at rank 471 of 480.
- Two seeds are whole-file pieces: `interpreters.py` (Q10, 2.91) and `session/__init__.py` (Q4,
  added at 1.69).

## Observations

1. **The helper line at 0.5 has now cost a needed body three times.** Q8: `getstring` at 0.49.
   docker-py Q2: `run` at 0.48. web3.py Q10: the retry function at 0.49.
2. **Assets are outside the index.** Q5 is about a style sheet and an SVG. The style sheet was
   scored once, as a whole file, at 0.96. The SVG is not indexed. A question about non-code files
   cannot be answered from the code index; the answer said so.
3. **A refusal can be the right answer and still score low.** Q5 lists exactly what it had and
   draws no conclusion from it. It gets 8 for correctness and 4 for completeness.
4. **A "why" about design gets refused when the reason is a structure, not a comment.** Q9's
   reference derives the reason from how options are registered. The writer looked for a stated
   rationale, found none, and rejected the premise. Same habit as xarray Q5 and seaborn Q6.
5. **The same code answers two questions differently.** Q6 quotes `getstring` applying factors
   twice and explains why. Q8, asked about cost in the same file, did not get `getstring` and does
   not mention it.

## Twelve repositories, all with the fill-up

| | sphinx | numba | pennylane | yt-dlp | checkov | frictionless-py | web3.py | sanic | seaborn | xarray | docker-py | tox |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Mean score | 45.3 | 44.8 | 45.5 | 45.8 | 38.9 | 45.6 | 42.8 | 43.8 | 43.2 | 42.9 | 45.0 | 43.6 |
| Questions with no seed over the line | 0 | 0 | 2 | 0 | 4 | 2 | 4 | 1 | 2 | 1 | 0 | 1 |
| Mean time | 14.5 s | 16.1 s | 14.5 s | 14.8 s | 11.4 s | 13.7 s | 12.6 s | 15.2 s | 13.1 s | 12.4 s | 9.0 s | 12.7 s |
| Mean Jev cost | $0.069 | $0.043 | $0.030 | $0.037 | $0.0125 | $0.022 | $0.024 | $0.025 | $0.016 | $0.025 | $0.012 | $0.017 |
| Mean writer input (tokens) | 13,585 | 42,455 | 19,449 | 28,208 | 5,971 | 10,817 | 15,071 | 26,571 | 8,933 | 14,058 | 10,477 | 12,106 |

The yt-dlp time, cost and input figures are from its first run; only its Q8 was rerun with the fill-up.

One hundred and twenty questions, twelve repositories, with the fill-up: 5,272 of 6,000, a mean of **43.9**.

| | Questions | Score | Mean |
|---|---|---|---|
| With at least one seed over the line | 103 | 4,629 of 5,150 | 44.9 |
| With no seed over the line (fill-up only) | 17 | 643 of 850 | 37.8 |