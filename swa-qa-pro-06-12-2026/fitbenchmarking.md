# SWE-QA-Pro: fitbenchmarking/fitbenchmarking

Run of 7 December 2026 on the rogue-protector QA.

## What was measured

- Benchmark: SWE-QA-Pro (`TIGER-Lab/SWE-QA-Pro-Bench`), 260 questions on 26 repositories.
- This file: the 10 questions of `fitbenchmarking/fitbenchmarking` at commit
  `df465dc1b60d580dfb885ee9d03866c25988566f` (860 files, 154 of them Python; the rest is mostly
  benchmark data files and docs).
- Marking sheet: the benchmark's own. Five marks from 1 to 10 against the reference answer
  (correctness, completeness, relevance, clarity, reasoning), summed to a score out of 50.
- Each question was asked once, except Q7: its first run ended with an error from the writer's
  provider and no answer, so it was asked again. See "Q7 was asked twice".
- The change made after cekit Q10 (take places under the fill-up floor when there is no seed at
  all) was on; no question ended with 0 seeds, so it did not act.

## Q7 was asked twice

The first run of Q7 did the search, the scoring and the chains (5 seeds, 14 bodies, 19.2 s,
$0.0242), then the writer call failed: "Final synthesis failed ... Upstream error ... Please
retry." The log shows 0 writer input tokens. No answer was written, so there is nothing to mark.
The second run is the one in the score. Its seeds were the same five places, but the judge's
scores for them moved between the two runs: `perform_fit` 1.82 then 1.90, `StreamGrabber.stop` 1.87
then 1.96. In the first run one place was over the line; in the second, three.

## Two limits on these figures

1. **The judge is not the benchmark's judge.** The benchmark marks with OpenAI `gpt-5-2025-08-07`.
   These answers were marked by Claude, using the same sheet. The benchmark has no list of points an
   answer must contain: it is one free-text reference per question and a judge's five marks.
2. **10 questions of 260, one repository of 26.** The published figure for the whole benchmark
   (40.67, Claude Sonnet 4.5 with the benchmark's agent) is not the same measurement.

## How the claims were checked

About 170 concrete claims across the ten answers were checked in the source at the benchmark
commit: quoted code in `core/fitting_benchmarking.py`, `utils/timer.py`, `utils/output_grabber.py`,
`utils/create_dirs.py`, `controllers/`, `results_processing/plots.py`, `templates/js/table.js`, the
release script and the four build scripts, line numbers, `algorithm_check` tables of seven
controllers. Long answers were not checked sentence by sentence; the claims that carry the answer
were, plus a sample of the rest.

Found: 0 wrong facts, 2 claims that go further than the code, 1 slip.

| Q | What | Kind |
|---|---|---|
| 1 | Says the abort is costly because the exception unwinds the minimizer's stack and "every fit pays for the exception-handling scaffolding", and that `timeit` bookkeeping is a scaling cost. Nothing in the code or the reference supports these as causes | goes further than the code |
| 6 | Gives `data_plot_options` at line 21; the assignment is on line 22 (line 21 is the comment above it). One heading reads "`plot_data` (line ~)" | slip |

## Settings

Semble 0.8.0 with one query (the question as asked); code, docs and config searched (230 files,
3,205 chunks; the lean index holds 860 files and 2,253 pieces); 40 places per round; seed line at
Jev score 1.9; go on until 5 seeds or 480 places; the fill-up: when the search ends under 5 seeds,
the best-scored places under the line are taken as seeds, best first, up to 5, no lower than 1.0
(`JEV_MIN_SCORE_LOW=1`), and under 1.0 only when there is no seed at all; chains of 2 hops with
triage; writer DeepSeek v4.1 flash through OpenRouter.

## Result

| Q | Correctness | Completeness | Relevance | Clarity | Reasoning | Score | Seeds over the line | Seeds added |
|---|---|---|---|---|---|---|---|---|
| 1 | 8 | 8 | 9 | 8 | 8 | 41 | 2 | 3 |
| 2 | 10 | 9 | 8 | 7 | 9 | 43 | 10 | 0 |
| 3 | 10 | 8 | 10 | 9 | 9 | 46 | 2 | 3 |
| 4 | 10 | 10 | 9 | 8 | 9 | 46 | 9 | 0 |
| 5 | 10 | 7 | 9 | 9 | 7 | 42 | 1 | 4 |
| 6 | 10 | 9 | 10 | 9 | 9 | 47 | 6 | 0 |
| 7 | 10 | 8 | 9 | 7 | 9 | 43 | 3 | 2 |
| 8 | 10 | 9 | 10 | 9 | 10 | 48 | 1 | 1 |
| 9 | 10 | 10 | 9 | 9 | 10 | 48 | 0 | 2 |
| 10 | 10 | 7 | 9 | 8 | 9 | 43 | 6 | 0 |
| **Mean** | 9.8 | 8.5 | 9.2 | 8.3 | 8.9 | **44.7** | | |

Total: 447 of 500. All ten answers are presentable to an end user.

## What the fill-up did here

Bold = a place the reference answer uses that was not taken.

| Q | Seeds over the line | Seeds added (score) | Left just outside |
|---|---|---|---|
| 1 | 2 | `_check_timer_abort_test` 1.87, `FittingProblem` 1.70, `TimerWithMaxTime.__init__` 1.62 | `FittingProblem.__init__` 1.60, `fitting_benchmarking.py` whole file 1.57 |
| 2 | 10 | – | – |
| 3 | 2 | `minimizer_dropdown_html` 1.85, `table_template.html` 1.52, `test_dropdown_html_correct` 1.42 | `create_results_tables` 1.40; **`to_html` and `dropdown.js`** not in the top 8 |
| 4 | 9 | – | – |
| 5 | 1 | `RuntimeTable` 1.60, `_remove_nans` 1.19, `table_descriptions.rst` 1.12, `fitting_benchmarking.py` whole file 1.11 | `prepare_profile_data` 1.10; **`FittingResult` 0.99** |
| 6 | 6 | – | `plot_summary` 1.87 |
| 7 | 3 | `matlab_controller.cleanup` 1.83, `OutputGrabber.__init__` 1.80 | `OutputGrabber` 1.78, `MatlabMixin` 1.74 (both attached by the chain) |
| 8 | 1 | `release.yml` `on` 1.00 | `on.release` 0.85, `workflow.rst` 0.69 (attached by the chain) |
| 9 | 0 | `externals.rst` 1.63, `structure.rst` 1.23 | everything else under the floor (best 0.98) |
| 10 | 6 | – | `_create_index_page` 1.63; **`write_files.py` was not among the 80 places scored**; **`cli/main.py` whole file 0.88** |

- **Q9 had no seed over the line and scored 48.** The two places taken are documentation pages
  that say where the build scripts are. The chain followed them and attached the four shell
  scripts and the Dockerfile (accept 0.92 to 0.97 and 0.79). The scripts themselves were not
  scored over 1.0 as seeds.
- In Q8 the fill-up took a place at exactly 1.00, the floor.

## Cost and time

| Q | Seeds | Places scored | Chain verdicts | Bodies to the writer | Writer input (tokens) | Total time | Jev cost |
|---|---|---|---|---|---|---|---|
| 1 | 5 | 480 | 35 | 9 | 4,633 | 32.1 s | $0.0208 |
| 2 | 10 | 40 | 97 | 40 | 33,223 | 16.8 s | $0.0162 |
| 3 | 5 | 480 | 33 | 7 | 5,948 | 15.0 s | $0.0204 |
| 4 | 9 | 40 | 60 | 29 | 24,050 | 13.5 s | $0.0116 |
| 5 | 5 | 480 | 38 | 7 | 6,118 | 17.1 s | $0.0233 |
| 6 | 6 | 40 | 22 | 12 | 4,471 | 5.0 s | $0.0034 |
| 7 | 5 | 480 | 57 | 14 | 9,033 | 17.0 s | $0.0235 |
| 8 | 2 | 480 | 7 | 3 | 1,511 | 13.1 s | $0.0186 |
| 9 | 2 | 480 | 17 | 7 | 7,143 | 14.3 s | $0.0216 |
| 10 | 6 | 80 | 33 | 11 | 7,449 | 10.5 s | $0.0066 |
| **Mean** | | | | | **10,358** | **15.4 s** | **$0.0166** |

Q1 includes building the index (cutting 2.75 s, index 1.27 s) and 16.8 s of seed scoring, three
times the usual. The failed first run of Q7 (19.2 s, $0.0242) is not in the means.

Q2 and Q4 sent 33,223 and 24,050 tokens: 40 and 29 bodies, most of them the `algorithm_check`
tables of the controllers and the docs pages that list them.

## Where the 53 lost marks went

| Blame | Marks | Where |
|---|---|---|
| Writer | 38 | Q1 7, Q2 6, Q3 2, Q4 4, Q5 6, Q6 2, Q7 5, Q8 1, Q9 2, Q10 3 |
| Judge | 13 | Q1 2, Q2 1, Q3 2, Q5 2, Q6 1, Q7 2, Q8 1, Q10 2 |
| Search | 2 | Q10 2 |
| Chain | 0 | |

- **Writer (38).**
  - Q1 (7): it concluded, and the first three causes match the reference (the check on every model
    evaluation, the timer re-armed for every fit). The last two causes are its own and are not
    supported by the code.
  - Q5 (6): it gives the mechanism and the max/min warning, then says the evidence "does not
    contain a design rationale". The reference gives one (simplicity, one number per result, the
    documented meaning of `num_runs`).
  - Q2 (6), Q7 (5): "(evidence N)" labels throughout, 2,383 and 2,524 tokens.
  - The rest is length and the closing lists of what was not read.
- **Judge (13).** One place per question that completes the answer was scored under the places
  taken; see the fill-up table.
- **Search (2).** Q10: `utils/write_files.py`, which holds the path-length check, was not among the
  80 places scored; with 6 seeds there were no more rounds.

## Where the seeds sat in Semble's ranking

| Q | Places scored | Ranks of the seeds over the line | Ranks of the seeds added | Bodies added by the chain |
|---|---|---|---|---|
| 1 | 480 | 217, 298 | 101, 160, 218 | 4 |
| 2 | 40 | 3, 6, 7, 11, 12, 14, 18, 19, 21, 22 | – | 30 |
| 3 | 480 | 4, 59 | 9, 13, 14 | 2 |
| 4 | 40 | 1, 2, 3, 4, 5, 9, 26, 34, 35 | – | 20 |
| 5 | 480 | 5 | 3, 39, 230, 472 | 2 |
| 6 | 40 | 10, 11, 12, 24, 25, 26 | – | 6 |
| 7 | 480 | 29, 45, 359 | 65, 226 | 9 |
| 8 | 480 | 1 | 4 | 1 |
| 9 | 480 | – | 1, 9 | 5 |
| 10 | 80 | 15, 17, 45, 55, 71, 72 | – | 5 |

In Q1 both seeds over the line sat past rank 200, and in Q7 one sat at rank 359.

## Observations

1. **JavaScript, shell scripts, the Dockerfile and YAML are all indexed and were used.** Q3 is
   answered from `templates/js/table.js` (cut by function: `toggle_minimizer` 2.99,
   `_adjust_colspan` 2.09). Q8 is answered from `ci/prep_and_tag_release.sh` (one whole-file piece,
   2.69). Q9 from four shell scripts and the Dockerfile. These three questions scored 46, 48, 48.
2. **Docs as pointers worked in Q9.** No build script scored over the floor as a seed, but two
   docs pages that name the `build` directory did, and the chain went from them to the scripts.
3. **The judge's scores move between runs of the same question** (Q7, asked twice): 0.08 and 0.09
   on two places, enough to move both across the line. cekit Q10 showed 0.03 on one place.
4. **A provider error on the writer** cost one run. The retrieval work of that run (19.2 s,
   $0.0242) was lost with it, because the question had to be asked again from the start.

## Twenty-one repositories, all with the fill-up

| | sphinx | numba | pennylane | yt-dlp | checkov | frictionless-py | web3.py | sanic | seaborn | xarray | docker-py | tox | pint | jsonargparse | mkdocs | cekit | dwave-cloud-client | geopandas | pybryt | qibo | fitbenchmarking |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Mean score | 45.3 | 44.8 | 45.5 | 45.8 | 38.9 | 45.6 | 42.8 | 43.8 | 43.2 | 42.9 | 45.0 | 43.6 | 45.1 | 44.8 | 42.3 | 42.7 | 42.7 | 44.8 | 45.2 | 43.8 | 44.7 |
| Questions with no seed over the line | 0 | 0 | 2 | 0 | 4 | 2 | 4 | 1 | 2 | 1 | 0 | 1 | 1 | 0 | 2 | 2 | 0 | 1 | 0 | 1 | 1 |
| Mean time | 14.5 s | 16.1 s | 14.5 s | 14.8 s | 11.4 s | 13.7 s | 12.6 s | 15.2 s | 13.1 s | 12.4 s | 9.0 s | 12.7 s | 10.5 s | 13.4 s | 18.4 s | 16.3 s | 12.2 s | 14.7 s | 10.6 s | 15.0 s | 15.4 s |
| Mean Jev cost | $0.069 | $0.043 | $0.030 | $0.037 | $0.0125 | $0.022 | $0.024 | $0.025 | $0.016 | $0.025 | $0.012 | $0.017 | $0.014 | $0.018 | $0.040 | $0.0132 | $0.0138 | $0.0250 | $0.0085 | $0.0170 | $0.0166 |
| Mean writer input (tokens) | 13,585 | 42,455 | 19,449 | 28,208 | 5,971 | 10,817 | 15,071 | 26,571 | 8,933 | 14,058 | 10,477 | 12,106 | 11,462 | 19,089 | 2,845 | 7,526 | 10,284 | 9,593 | 7,332 | 6,767 | 10,358 |

The yt-dlp time, cost and input figures are from its first run; only its Q8 was rerun with the fill-up.
The cekit figures count the second run of Q10. The fitbenchmarking figures count the second run of Q7.

Two hundred and ten questions, twenty-one repositories, with the fill-up: 9,233 of 10,500, a mean of **44.0**.

| | Questions | Score | Mean |
|---|---|---|---|
| With at least one seed over the line | 185 | 8,249 of 9,250 | 44.6 |
| With no seed over the line (fill-up only) | 25 | 984 of 1,250 | 39.4 |