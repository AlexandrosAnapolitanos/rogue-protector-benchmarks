# SWE-QA-Pro: numba/numba

Runs of 6 December 2026 on the rogue-protector QA.

## What was measured

- Benchmark: SWE-QA-Pro (`TIGER-Lab/SWE-QA-Pro-Bench`), 260 questions on 26 repositories.
- This file: the 10 questions of `numba/numba` at commit `6bb29300254a40d2be35a6c88906bd4ddaad2c4d`
  (888 files, 678 of them Python).
- Marking sheet: the benchmark's own. Five marks from 1 to 10 against the reference answer
  (correctness, completeness, relevance, clarity, reasoning), summed to a score out of 50.

## Two limits on these figures

1. **The judge is not the benchmark's judge.** The benchmark marks with OpenAI `gpt-5-2025-08-07`.
   These answers were marked by Claude, using the same sheet. In addition to the sheet, the concrete
   claims of every answer were checked in the source at the benchmark commit (all of them for the
   short answers, a sample of 25 to 30 for the three longest).
2. **10 questions of 260, one repository of 26.** The published figure for the whole benchmark
   (40.67, Claude Sonnet 4.5 with the benchmark's agent) is over all 260 questions with the
   benchmark's judge. The figures below are not the same measurement.

## Settings

Semble 0.8.0 with one query (the question as asked); code, docs and config searched (852 files,
15,901 chunks); 40 places per round; seed line at Jev score 1.9; go on until 5 seeds or 480 places;
chains of 2 hops with triage; writer DeepSeek v4.1 flash through OpenRouter.

**New in the second run: the fill-up.** When the search ends with fewer than 5 seeds, the
best-scored places under the line are taken as seeds, best first, until there are 5, and no lower
than a score of 1.0 (`JEV_MIN_SCORE_LOW=1`). It uses the scores already made; no new judge calls.

## Two runs

| | First run | With the fill-up |
|---|---|---|
| Score | 441 of 500, **44.1** | 448 of 500, **44.8** |
| Questions with no seed | 0 | 0 |
| False claims about the code | 0 (one loose statement, Q7) | 2 (two line numbers, Q10) |

The first run asked all ten questions. The second asked the five that had ended with fewer than 5
seeds (Q1, Q3, Q4, Q7, Q10). The other five had 5 or more seeds, so the fill-up does not touch them;
they keep their first-run answers and scores.

This repository had no failed question in the first run. It is here as the test for harm: does the
fill-up damage answers that were already good?

## Result with the fill-up

**44.8 of 50** (448 of 500).

| Q | Correct | Complete | Relevant | Clear | Reasoning | Score | First run | False claims |
|---|---|---|---|---|---|---|---|---|
| 1 | 10 | 10 | 9 | 8 | 10 | 47 | 46 | 0 |
| 2 | 10 | 10 | 8 | 8 | 9 | 45 | 45 (not rerun) | 0 |
| 3 | 10 | 5 | 9 | 8 | 7 | 39 | 38 | 0 |
| 4 | 10 | 10 | 9 | 8 | 10 | 47 | 43 | 0 |
| 5 | 10 | 10 | 9 | 9 | 10 | 48 | 48 (not rerun) | 0 |
| 6 | 10 | 9 | 7 | 6 | 9 | 41 | 41 (not rerun) | 0 |
| 7 | 10 | 9 | 10 | 9 | 10 | 48 | 48 | 0 |
| 8 | 10 | 8 | 10 | 9 | 10 | 47 | 47 (not rerun) | 0 |
| 9 | 10 | 10 | 8 | 6 | 10 | 44 | 44 (not rerun) | 0 |
| 10 | 9 | 8 | 9 | 7 | 9 | 42 | 41 | 2 (line numbers) |
| **Mean** | **9.9** | **8.9** | **8.8** | **7.8** | **9.4** | **44.8** | **44.1** | |

The five rerun questions: 216 of 250 before, 223 of 250 after (+7). Four rose, one stayed, none fell.

## What the fill-up added, question by question

| Q | Seeds over the line | Seeds added (score, place, rank in Semble's order) | Effect |
|---|---|---|---|
| 1 | 1: `get_ext_modules` | 1.81 `build_requires` (84); 1.59 `wrap_import_array` in `pycc/modulemixin.c` (468); 1.56 `is_building` (74); 1.51 `pycc/platform.py` `__init__` (30) | The two from `setup.py` complete the answer. The two from `numba/pycc` are beside the question; the answer sets them aside in a closing note |
| 3 | 2: `LiteralStrKeyDict`, its `__init__` | 1.79 `pysupported.rst`, whole file (27); 1.78 `BaseContainerPayload` (109); 1.77 `containers.py`, whole-file piece (323) | None of the three is `NamedTuple`. The answer stops at the same place as in the first run |
| 4 | 3: `typeof_expr`, `constrain_statement`, `_analyze_inst` | 1.79 `Intrinsic` in `core/ir.py` (92); 1.71 `_arrayexpr_tree_to_ir` (129) | The first seed inside `ir.py` itself. The answer now names the roots (`Inst`, `Stmt`, `Expr`, `Terminator`), which the first run did not |
| 7 | 3: `template.html`, `get_html_template`, `annotate_raw` | 1.54 `TestAnnotation` (3); 1.51 `test_html_output_with_lifted_loop` (4) | The tests confirm what the answer already had. Same score |
| 10 | 2: `write_supported_item`, `ReSTFormatter` | 1.85 `_autogenerate` (133); 1.79 `conf.py`, whole-file piece (3); 1.48 `listings.rst` (26) | All three are on the subject. The answer gains the `toctree` that pulls the generated pages in |

Of the 76 seeds of this run, 14 came from under the line. Ten of the 14 are on the subject of their
question; four are beside it (two in Q1, two in Q3).

## Cost and time (with the fill-up)

| Q | Seeds | Places scored | Bodies to the writer | Writer input (tokens) | Total time | Jev cost |
|---|---|---|---|---|---|---|
| 1 | 5 | 480 | 6 | 5,547 | 14.4 s | $0.032 |
| 2 | 17 | 40 | 47 | 39,912 | 14.4 s | $0.039 |
| 3 | 5 | 480 | 7 | 14,075 | 11.9 s | $0.028 |
| 4 | 5 | 480 | 33 | 13,919 | 19.2 s | $0.045 |
| 5 | 7 | 40 | 23 | 17,802 | 13.6 s | $0.023 |
| 6 | 12 | 80 | 196 | 128,264 | 21.7 s | $0.064 |
| 7 | 5 | 480 | 8 | 15,969 | 14.2 s | $0.033 |
| 8 | 8 | 40 | 14 | 24,715 | 12.2 s | $0.035 |
| 9 | 7 | 40 | 141 | 158,727 | 24.8 s | $0.102 |
| 10 | 5 | 480 | 7 | 5,616 | 14.1 s | $0.026 |
| **Sum** | 76 | 2,640 | | 424,546 | **160.5 s** | **$0.427** |
| **Mean** | | 264 | | 42,455 | **16.1 s** | **$0.043** |

First run: 164.8 s, $0.395 and 419,910 tokens of writer input in total. The first-run time of Q1
included the first index build of the repository. The writer's own cost is not in these figures; it
was not recorded.

The five rerun questions alone:

| | First run | With the fill-up |
|---|---|---|
| Jev cost | $0.132 | $0.164 |
| Writer input | 50,490 tokens | 55,126 tokens |

## Where the 52 lost marks went (with the fill-up)

| Cause | Marks | First run | What it is |
|---|---|---|---|
| Writer | 34 | 40 | Length, "(evidence N)" labels, lists of what was not read, sections beside the question, a 60-line class pasted whole (Q10) |
| Chain | 18 | 19 | A named thing one step away was not opened: `NamedTuple`, in the seed's own file (Q3: 9); `intersphinx_mapping`, in the seed's own file (Q10: 4); `html_annotate` (Q7: 1); 4 in the questions not rerun |
| Search | 0 | 0 | |
| Judge (Jev) | 0 | 0 | |

## Observations

1. **The fill-up did not harm a repository that had no failures.** +7 marks over five questions,
   none lower. The gain is small because these answers were already good.
2. **More seeds do not cure "reached but not read".** Q3 had `LiteralStrKeyDict` as its best seed in
   both runs, and `class NamedTuple` is on line 395 of the same file. Three added seeds, and the
   chain still did not open it. The same holds for `intersphinx_mapping` in Q10.
3. **A whole-file piece was taken as a seed twice** (Q3: `containers.py`; Q10: `conf.py`). For a
   file that is cut into classes and functions, that piece holds the imports and the names only.
4. **Two questions flooded the writer in the first run** (not rerun). Q6: 12 seeds, 196 bodies,
   128,264 tokens. Q9: 7 seeds, 141 bodies, 158,727 tokens. Both answers are correct and complete,
   and both are the longest and least clear of the set.
5. **Documentation is cheap to search here.** 480 places cost about $0.02 in Jev, against about
   $0.08 on sphinx, which has 103 translation catalogues and many large `.rst` files.

## Where the seeds over the line sat in Semble's ranking (first run)

| Q | Places scored | Ranks of the seeds that passed | Leads added by the chain |
|---|---|---|---|
| 1 | 480 | 1 | 1 |
| 2 | 40 | 3, 4, 5, 6, 10, 15, 19, 20, 23, 26, 32, 33, 35, 37, 38, 39, 40 | 30 |
| 3 | 480 | 14, 225 | 2 |
| 4 | 480 | 112, 165, 253 | 35 |
| 5 | 40 | 1, 2, 6, 9, 11, 13, 36 | 16 |
| 6 | 80 | 16, 17, 19, 37, 43, 49, 50, 58, 59, 61, 62, 77 | 184 |
| 7 | 480 | 1, 2, 13 | 5 |
| 8 | 40 | 9, 10, 18, 22, 23, 29, 34, 36 | 6 |
| 9 | 40 | 3, 10, 11, 24, 28, 29, 32 | 134 |
| 10 | 480 | 64, 69 | 3 |

- Of the 62 seeds over the line, 48 sat in the first 40 places and 14 after them.
- Two questions had no seed in the first 40 (Q4, Q10). Without the rule that goes on searching, both
  would have had no evidence at all.
- Q6: three of its twelve seeds are whole-file pieces (`dispatcher.py`, `compiler.py`,
  `ufuncbuilder.py`), and the chain added 184 leads from them.
- Q9 reached 7 seeds in the first 40 with no extra round, and the chain still added 134 leads. So
  the flood of evidence comes from the chain on a broad subject, not only from the seed target.

In the second run the chain added 1, 2, 28, 3 and 2 leads on Q1, Q3, Q4, Q7 and Q10.

## Five repositories

| | sphinx | numba (first run) | numba (fill-up) | pennylane (fill-up) | yt-dlp | checkov (fill-up) |
|---|---|---|---|---|---|---|
| Mean score | 43.9 | 44.1 | 44.8 | 45.5 | 45.7 | 38.9 |
| Marks lost to the writer | 35 | 40 | 34 | 28 | 26 | 30 |
| Marks lost to the chain | 26 | 19 | 18 | 13 | 11 | 40 |
| Marks lost to the search (Semble) | 0 | 0 | 0 | 0 | 6 | 15 |
| Marks lost to the judge (Jev) | 0 | 0 | 0 | 2 | 0 | 26 |
| Mean time | 14.9 s | 16.5 s | 16.1 s | 14.5 s | 14.8 s | 11.4 s |
| Mean Jev cost | $0.069 | $0.040 | $0.043 | $0.030 | $0.037 | $0.0125 |
| Mean writer input | 13,011 tokens | 41,991 tokens | 42,455 tokens | 19,449 tokens | 28,208 tokens | 5,971 tokens |

The sphinx and yt-dlp columns are from runs without the fill-up. (One yt-dlp question, Q8, was
rerun with it and went from 48 to 49; that is not in the yt-dlp column.)

Fifty questions, all without the fill-up: 2,078 of 2,500, a mean of 41.6.
With the fill-up runs of numba, pennylane and checkov and the one yt-dlp question in place of their
first runs: 2,189 of 2,500, a mean of 43.8. Sphinx is still to be rerun.