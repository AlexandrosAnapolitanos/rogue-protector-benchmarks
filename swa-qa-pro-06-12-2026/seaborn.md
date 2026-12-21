# SWE-QA-Pro: mwaskom/seaborn

Run of 6 December 2026 on the rogue-protector QA.

## What was measured

- Benchmark: SWE-QA-Pro (`TIGER-Lab/SWE-QA-Pro-Bench`), 260 questions on 26 repositories.
- This file: the 10 questions of `mwaskom/seaborn` at commit
  `3d3d715989d1a9cecc2b08fb23c695b6bb686754` (325 files, 151 of them Python).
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
commit: quoted code, class and function names, line numbers, defaults, warning texts and versions.
Long answers were not checked sentence by sentence; the claims that carry the answer were, plus a
sample of the rest.

Found: 3 wrong facts, 2 wrong readings of the evidence, 1 denial of a true premise.

| Q | What | Kind |
|---|---|---|
| 1 | "the level count per variable is the number of distinct observed categories"; for a categorical column `categorical_order` returns all categories, observed or not | wrong fact |
| 1 | `regression.__call__`; the method is `PolyFit.__call__` | wrong name |
| 2 | `Rolling` and `OLSFit`: "body not in evidence"; their bodies in the source are a literal `...` (empty stubs), which the writer read as cut text | wrong reading |
| 3 | `Plotter._plot`; the method is `Plot._plot` (line 920; `Plotter` starts at line 960) | wrong class name |
| 6 | "the claim that warnings are coordinated with changelog documentation cannot be grounded"; `doc/whatsnew/` holds the release notes with the same deprecations | denial of a true premise |
| 9 | Reads "dual KDE implementations" as scipy against the bundled fallback; the two are `_statistics.KDE` and `_stats/density.KDE`, and both were in its evidence | wrong reading |

Q10 gives line 32 for the `extensions` list; the list is at line 35. The piece in the index starts
at line 32 because it includes the comment above the list, so this is the piece label, not the writer.

## Settings

Semble 0.8.0 with one query (the question as asked); code, docs and config searched (194 files,
3,240 chunks); 40 places per round; seed line at Jev score 1.9; go on until 5 seeds or 480 places;
the fill-up: when the search ends under 5 seeds, the best-scored places under the line are taken as
seeds, best first, up to 5, no lower than 1.0 (`JEV_MIN_SCORE_LOW=1`); chains of 2 hops with triage;
writer DeepSeek v4.1 flash through OpenRouter.

## Result

**43.2 of 50** (432 of 500).

| Q | Correct | Complete | Relevant | Clear | Reasoning | Score | Seeds over the line | Seeds added |
|---|---|---|---|---|---|---|---|---|
| 1 | 9 | 8 | 9 | 9 | 9 | 44 | 10 | – |
| 2 | 9 | 7 | 9 | 8 | 8 | 41 | 6 | – |
| 3 | 8 | 9 | 10 | 8 | 9 | 44 | 5 | – |
| 4 | 9 | 8 | 9 | 9 | 9 | 44 | 3 | 2 |
| 5 | 10 | 9 | 9 | 9 | 10 | 47 | 9 | – |
| 6 | 8 | 5 | 7 | 8 | 7 | 35 | 0 | 5 |
| 7 | 9 | 9 | 9 | 9 | 10 | 46 | 5 | – |
| 8 | 10 | 10 | 10 | 9 | 9 | 48 | 6 | – |
| 9 | 7 | 6 | 7 | 8 | 7 | 35 | 0 | 5 |
| 10 | 9 | 10 | 10 | 10 | 9 | 48 | 4 | 1 |
| **Mean** | **8.8** | **8.1** | **8.9** | **8.7** | **8.7** | **43.2** | | |

No answer was written without evidence. Eight are presentable. Q6 is not (it denies the
question). Q9 is half presentable: what it says is true, but it answers another question.

## What the fill-up did here

Four questions ended the search under 5 seeds.

| Q | Seeds over the line | Seeds added (score, place, rank) | Left just outside (score) |
|---|---|---|---|
| 4 | `bootstrap`, `Est`, `EstimateAggregator` | 1.87 `_RegressionPlotter.estimate_data` (367); 1.79 `_statistics.py`, whole-file piece (70) | 1.66 `EstimateAggregator.__init__`; 1.59 `barplot`; 1.51 `_RelationalPlotter.plot` |
| 6 | none | 1.88 `kdeplot` (15); 1.83 `_violin_scale_backcompat` (120); 1.80 `_err_kws_backcompat` (135); 1.68 `rugplot` (233); 1.68 `_boxen_scale_backcompat` (433) | 1.66 `_point_kwargs_backcompat`; **1.65 `whatsnew/v0.11.0.rst`**; **1.63 `whatsnew/v0.8.0.rst`**; **1.57 `whatsnew/v0.9.0.rst`**; **1.54 `utils._deprecate_ci`**; **1.46 `whatsnew/v0.12.0.rst`**; **1.30 `typing.deprecated`** |
| 9 | none | 1.81 `KDE.define_support` (52); 1.80 `_statistics.KDE` (99); 1.79 `_statistics.py`, whole-file piece (41); 1.78 `gaussian_kde._compute_covariance` in `external/kde.py` (170); 1.63 `KDE._eval_univariate` (50) | 1.59 `KDE._eval_bivariate`; **1.29 `_stats/density.KDE`**; 1.26 `density.KDE._fit`; **0.97 `density.KDE._get_support`** |
| 10 | both `setup`, both `main` | 1.57 `conf.py` `extensions` (6) | 1.34 `error_bars`; 1.32 `write_thumbnail`; 1.31 `conf.py`, whole-file piece |

In bold: the places the reference answer is built on that were not taken.

- **Q4 and Q10: the added seeds are a needed half of the answer.** `estimate_data` gives the
  `regression.py` path of Q4; `extensions` gives the registration in `conf.py` of Q10. Scores 44 and 48.
- **Q6: the changelog was offered and lost by 0.03.** Four release-note files scored 1.46 to 1.65;
  the last seed taken scored 1.68. All five seeds are warning code, the judge followed no name from
  any of them, and the chain added nothing. The writer got 5 bodies and no changelog.
- **Q9: the second KDE class scored 1.29.** The five seeds are the first class and the bundled
  `external/kde.py`. `_stats/density.KDE` came in later as a helper (hop 2, keep 0.59), but with a
  seed from `external/kde.py` in front of it the writer built the answer on "scipy against the
  fallback".

## Cost and time

| Q | Seeds | Places scored | Bodies to the writer | Writer input (tokens) | Total time | Jev cost |
|---|---|---|---|---|---|---|
| 1 | 10 | 40 | 28 | 16,711 | 18.1 s | $0.0096 |
| 2 | 6 | 40 | 17 | 8,656 | 11.6 s | $0.0073 |
| 3 | 5 | 360 | 7 | 7,637 | 11.3 s | $0.0203 |
| 4 | 5 | 480 | 17 | 11,304 | 13.5 s | $0.0234 |
| 5 | 9 | 40 | 22 | 11,110 | 14.1 s | $0.0081 |
| 6 | 5 | 480 | 5 | 3,579 | 15.1 s | $0.0181 |
| 7 | 5 | 440 | 12 | 8,108 | 13.7 s | $0.0202 |
| 8 | 6 | 40 | 14 | 12,374 | 9.1 s | $0.0107 |
| 9 | 5 | 480 | 9 | 6,280 | 14.0 s | $0.0217 |
| 10 | 5 | 480 | 8 | 3,568 | 10.5 s | $0.0187 |
| **Sum** | 61 | 2,880 | 139 | 89,327 | **131.0 s** | **$0.158** |
| **Mean** | | 288 | | 8,933 | **13.1 s** | **$0.016** |

Q1 includes the first index build and cut of the repository (index 0.76 s, cutting 1.14 s for 325 files).
The writer's own cost is not in these figures; it was not recorded. The writer wrote 17,264 tokens in all.

## Where the 68 lost marks went

| Cause | Marks | What it is |
|---|---|---|
| Writer | 38 | Q9: built the answer on the wrong pair although both classes were in its evidence (9); Q6: denies the premise (4); Q2: reads two real `...` stubs as cut text, and lists what it did not enumerate (5); wrong class name and "(evidence N)" labels (Q3: 4); length, side paths and lists of what was not read (Q1, Q4, Q5, Q7, Q8, Q10: 16) |
| Judge (Jev) | 19 | Q6: the release notes at 1.46 to 1.65 and `_deprecate_ci` at 1.54, under the five taken (11); Q9: `_stats/density.KDE` at 1.29 (6); Q3: `Layer` at 1.33 and the `Mark`/`Move` call signatures at 1.65 and 1.44 (2) |
| Search (Semble) | 6 | Q1: the `observed=False` groupby at `plot.py` line 1622 and `PlotData.frames` not in the 40 places; Q4: `fit_fast`, `fit_poly`, `fit_statsmodels`, `fit_logx` not in the 480 places |
| Chain | 4 | Q2: `Perc` in `_stats/order.py`. All six seeds sent the chain after the name `Stat`; the class line `class Perc(Stat)` did not come through triage |
| Piece label | 1 | Q10: line 32 for a list that starts at line 35 |

## Where the seeds sat in Semble's ranking

| Q | Places scored | Ranks of the seeds over the line | Ranks of the seeds added | Leads added by the chain |
|---|---|---|---|---|
| 1 | 40 | 4, 5, 7, 11, 12, 26, 28, 30, 31, 38 | – | 18 |
| 2 | 40 | 3, 6, 8, 12, 14, 24 | – | 11 |
| 3 | 360 | 3, 16, 32, 40, 329 | – | 2 |
| 4 | 480 | 13, 197, 254 | 70, 367 | 12 |
| 5 | 40 | 2, 3, 4, 25, 26, 27, 28, 29, 34 | – | 13 |
| 6 | 480 | none | 15, 120, 135, 233, 433 | 0 |
| 7 | 440 | 28, 231, 378, 391, 405 | – | 7 |
| 8 | 40 | 2, 8, 9, 10, 11, 16 | – | 8 |
| 9 | 480 | none | 41, 50, 52, 99, 170 | 4 |
| 10 | 480 | 46, 47, 361, 426 | 6 | 3 |

- Of the 48 seeds over the line, 37 sat in the first 40 places.
- Three seeds are whole-file pieces of files that are also present as their own classes and
  functions: `_stats/counting.py` (Q2, 2.51) and `_statistics.py` twice, both added by the fill-up
  (Q4 and Q9, 1.79).

## Observations

1. **Docs lose to code at the judge by a small margin.** In Q6 the answer needed one release-note
   file next to the warning code. The notes scored 1.46 to 1.65; the fifth seed scored 1.68. The
   same thing happened in web3.py Q7.
2. **"Which classes inherit from this" again.** Q2 found 8 of the 9 `Stat` classes. The ninth,
   `Perc`, sits in a file of its own and was not in the first 40 places; the chain followed `Stat`
   from every seed and did not bring it in. Same gap as sphinx Q8, numba Q3 and sanic Q10.
3. **The writer cannot tell a real `...` from cut text.** `OLSFit` and `Rolling` are empty stubs in
   the source. The answer says their bodies were "not retrieved". The reference calls them
   "incomplete stubs", which is what the evidence showed.
4. **A seed from the wrong file bent the answer.** In Q9 the fill-up took `_compute_covariance`
   from the bundled `external/kde.py` at 1.78. Everything the answer says about it is true, and it
   is the reason the answer is about scipy and not about the two seaborn classes.
5. **One answer is more exact than the reference.** Q7: the reference says the build has "no
   effective parallelization"; the CI job runs `make -j` for the notebooks and passes `-j` to
   Sphinx, and only the gallery loop is serial. The answer says this and also shows that
   `make clean` removes exactly the files the two skip checks look for.

## Nine repositories, all with the fill-up

| | sphinx | numba | pennylane | yt-dlp | checkov | frictionless-py | web3.py | sanic | seaborn |
|---|---|---|---|---|---|---|---|---|---|
| Mean score | 45.3 | 44.8 | 45.5 | 45.8 | 38.9 | 45.6 | 42.8 | 43.8 | 43.2 |
| Questions with no seed over the line | 0 | 0 | 2 | 0 | 4 | 2 | 4 | 1 | 2 |
| Mean time | 14.5 s | 16.1 s | 14.5 s | 14.8 s | 11.4 s | 13.7 s | 12.6 s | 15.2 s | 13.1 s |
| Mean Jev cost | $0.069 | $0.043 | $0.030 | $0.037 | $0.0125 | $0.022 | $0.024 | $0.025 | $0.016 |
| Mean writer input | 13,585 tokens | 42,455 tokens | 19,449 tokens | 28,208 tokens | 5,971 tokens | 10,817 tokens | 15,071 tokens | 26,571 tokens | 8,933 tokens |

The yt-dlp time, cost and input figures are from its first run; only its Q8 was rerun with the fill-up.

Ninety questions, nine repositories, with the fill-up: 3,957 of 4,500, a mean of **44.0**.

| | Questions | Score | Mean |
|---|---|---|---|
| With at least one seed over the line | 75 | 3,390 of 3,750 | 45.2 |
| With no seed over the line (fill-up only) | 15 | 567 of 750 | 37.8 |