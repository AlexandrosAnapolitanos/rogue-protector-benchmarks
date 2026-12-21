# SWE-QA-Pro: sphinx-doc/sphinx

Runs of 6 December 2026 on the rogue-protector QA.

## What was measured

- Benchmark: SWE-QA-Pro (`TIGER-Lab/SWE-QA-Pro-Bench`), 260 questions on 26 repositories.
- This file: the 10 questions of `sphinx-doc/sphinx` at commit `47757c4062a6421feeaf0ae2ded89896d6cb3526`.
- Marking sheet: the benchmark's own. Five marks from 1 to 10 against the reference answer
  (correctness, completeness, relevance, clarity, reasoning), summed to a score out of 50.

## Two limits on these figures

1. **The judge is not the benchmark's judge.** The benchmark marks with OpenAI `gpt-5-2025-08-07`.
   These answers were marked by Claude, using the same sheet. In addition to the sheet, the
   concrete claims of every answer were checked in the source at the benchmark commit.
2. **10 questions of 260, one repository of 26.** The published figure for the whole benchmark
   (40.67, Claude Sonnet 4.5 with the benchmark's agent) is over all 260 questions with the
   benchmark's judge. The figures below are not the same measurement and are not a result on the
   benchmark as a whole.

## Settings

| Setting | Value |
|---|---|
| Start of the search | Semble 0.8.0 (`QA_START=semble`), one query: the question as asked |
| Content searched | code, docs, config (`SEMBLE_CONTENT=code,docs,config`): 1,350 files, 21,048 chunks |
| Places per round | 40 |
| Seed line | Jev score 1.9 or more |
| Seeds wanted | 5 (`JEV_SEED_TARGET=5`) |
| Places scored at most | 480 (`JEV_SEED_MAX_PLACES=480`) |
| Fill-up (fourth run only) | when the search ends under 5 seeds, the best-scored places under the line are taken, best first, up to 5, no lower than 1.0 (`JEV_MIN_SCORE_LOW=1`) |
| Chains | 2 hops, triage on |
| Writer | DeepSeek v4.1 flash through OpenRouter |

## How the day went

| Run | Settings | Mean score | Made-up answers |
|---|---|---|---|
| First | 40 places, stop there | 30.8 | 4 of 10 (Q1, Q6, Q8, Q10) |
| Second | when no seed passes, score the next 40, until one passes | 44.1 | 0 |
| Third | go on until 5 seeds or 480 places | 43.9 | 0 |
| Fourth | the third, plus the fill-up | **45.3** | 0 |

The first run used docs off for Q2 to Q6 and docs on for the rest; the second reused the six good
answers of the first and re-asked the four failed ones. The third run asked all ten on one setting.
The fourth re-asked the five questions that had ended the third run with fewer than 5 seeds (Q1,
Q7, Q8, Q9, Q10); the other five had 5 or more seeds, so the fill-up does not touch them and they
keep their third-run answers and scores.

## Result with the fill-up (fourth run)

**45.3 of 50** (453 of 500).

| Q | Correct | Complete | Relevant | Clear | Reasoning | Score | Third run | Wrong claims |
|---|---|---|---|---|---|---|---|---|
| 1 | 10 | 10 | 8 | 7 | 9 | 44 | 44 | 0 |
| 2 | 10 | 9 | 8 | 8 | 9 | 44 | 44 (not rerun) | 0 |
| 3 | 10 | 7 | 8 | 8 | 9 | 42 | 42 (not rerun) | 0 |
| 4 | 10 | 9 | 10 | 9 | 10 | 48 | 48 (not rerun) | 0 |
| 5 | 10 | 9 | 10 | 9 | 10 | 48 | 48 (not rerun) | 0 |
| 6 | 10 | 8 | 7 | 8 | 9 | 42 | 42 (not rerun) | 0 |
| 7 | 10 | 9 | 10 | 9 | 9 | 47 | 47 | 0 |
| 8 | 10 | 8 | 9 | 8 | 8 | 43 | 36 | 0 |
| 9 | 9 | 9 | 10 | 9 | 10 | 47 | 46 | 1 |
| 10 | 9 | 10 | 10 | 9 | 10 | 48 | 42 | 1 |
| **Mean** | **9.8** | **8.8** | **9.0** | **8.4** | **9.3** | **45.3** | **43.9** | |

The five rerun questions: 215 of 250 before, 229 of 250 after (+14). Three rose, two stayed, none fell.

The two wrong claims:
- Q9 calls the PNG image map "server-side". The code emits `<img usemap=...>` with a `<map>`, which
  is a client-side map.
- Q10 says that if `import multiprocessing` fails, the name is unbound "and the expression is
  falsy". With the name unbound, the line would raise an error, not give a false value.

The third run had 2 wrong claims, both in Q10; neither is repeated.

## What the fill-up added, question by question

| Q | Seeds over the line | Seeds added (score, place, rank in Semble's order) | Effect |
|---|---|---|---|
| 1 | 1: `Builder.read` | 1.89 `DependenciesCollector` (454); 1.88 `BuildEnvironment` (213); 1.88 `BuildInfo` (429); 1.86 `merge_info_from` (233) | Same score. Two of the four are places that passed the line in the third run (ranks 213 and 454) and scored just under it this time |
| 7 | 2: `HyperlinkAvailabilityChecker`, `invoke_threads` | 1.81 the worker's `run` (41); 1.80 `HyperlinkAvailabilityCheckWorker` itself (3); 1.69 `shutdown_threads` (45) | Same score. The class the question names was under the line in both runs |
| 8 | 1: `_Session` | 1.87 `_Session.request` (60); 1.07 `_get_tls_cacert` (462); 1.06 `head` (476); 1.04 `_read_from_url` in intersphinx (52) | +7. `_read_from_url` is the intersphinx side of the reference answer: it passes `tls_verify` and `tls_cacerts` into the request. The third run never reached it |
| 9 | 3: `render_dot_html`, `render_dot`, `html_visit_inheritance_diagram` | 1.51 `fix_svg_relative_paths` (118); 1.42 `html_visit_graphviz` (54) | +1. The SVG post-processing step is now described from its own code |
| 10 | 1: `parallel_available` | 1.60 `Builder.read` (381); 1.54 `Builder.build` (183); 1.51 `Builder.write` (181); 1.51 `allow_parallel` in `text.py` (320) | +6. These are the places that use the flag: "who uses this", which the chain does not follow. Both guards are now quoted |

Of the 52 seeds of this run, 17 came from under the line. All 17 are on the subject of their question.

## Cost and time (fourth run)

| Q | Seeds | Places scored | Bodies to the writer | Writer input (tokens) | Total time | Jev cost |
|---|---|---|---|---|---|---|
| 1 | 5 | 480 | 31 | 24,830 | 27.2 s | $0.103 |
| 2 | 5 | 160 | 32 | 23,987 | 13.0 s | $0.034 |
| 3 | 5 | 40 | 12 | 6,015 | 8.3 s | $0.014 |
| 4 | 5 | 120 | 11 | 5,027 | 13.3 s | $0.063 |
| 5 | 6 | 120 | 14 | 8,130 | 10.4 s | $0.017 |
| 6 | 6 | 280 | 36 | 52,733 | 17.4 s | $0.129 |
| 7 | 5 | 480 | 6 | 3,140 | 13.3 s | $0.083 |
| 8 | 5 | 480 | 5 | 1,903 | 12.4 s | $0.082 |
| 9 | 5 | 480 | 7 | 4,796 | 16.0 s | $0.084 |
| 10 | 5 | 480 | 9 | 5,285 | 13.8 s | $0.085 |
| **Sum** | 52 | 3,120 | | 135,846 | **145.1 s** | **$0.694** |
| **Mean** | | 312 | | 13,585 | **14.5 s** | **$0.069** |

Third run: 148.7 s, $0.685 and 130,112 tokens of writer input in total. The writer's own cost is
not in these figures; it was not recorded.

The five rerun questions alone:

| | Third run | With the fill-up |
|---|---|---|
| Jev cost | $0.428 | $0.437 |
| Writer input | 34,220 tokens | 39,954 tokens |

## Where the lost marks went

Third run, all ten questions (61 lost): writer 35, chain 26, search 0, judge 0.

Fourth run, the five rerun questions (21 lost, against 35 in the third run):

| Cause | Marks | What it is |
|---|---|---|
| Writer | 16 | Length and "(evidence N)" labels (Q1: 6), lists of what was not read, two wrong statements (Q9, Q10) |
| Chain | 4 | `CheckExternalLinksBuilder.finish` "reached but not read" (Q7); the two config options in `config.py` (Q8) |
| Search | 1 | The default format in `setup` and the stylesheet (Q9) |
| Judge (Jev) | 0 | |

The five questions that were not rerun keep the 26 marks they lost in the third run. The third run's
record did not split those by cause per question, so there is no combined table.

## Where the seeds over the line sat in Semble's ranking (third run)

| Q | Ranks of the seeds that passed |
|---|---|
| 1 | 213, 432, 454 |
| 2 | 22, 23, 41, 53, 137 |
| 3 | 8, 11, 14, 23, 27 |
| 4 | 2, 19, 48, 49, 100 |
| 5 | 22, 38, 91, 106, 113, 118 |
| 6 | 123, 207, 245, 247, 253, 264 |
| 7 | 21, 44 |
| 8 | 59 |
| 9 | 3, 35, 83 |
| 10 | 327 |

- Of the 37 seeds, 14 sat in the first 40 places and 23 after them.
- Four questions had no seed in the first 40 (Q1, Q6, Q8, Q10), the same four that failed in the first run.
- Seeds come after long empty stretches (Q1: nothing before 213, then nothing until 432; Q10: nothing
  before 327), so "stop when a few rounds bring nothing new" would have lost them.

## Observations

1. **The fill-up reaches "who uses this".** The chain follows a name to what it uses, not to who
   uses it. Q8 and Q10 each kept one seed through 480 places in the third run and lost 9 and 4 marks
   to that gap. The users were among the scored places all along, at 1.04 to 1.60. Taken as seeds,
   they gave +7 and +6.
2. **The judge's scores move between runs.** Q1 had three seeds in the third run. In the fourth,
   two of the same three places scored 1.88 and 1.89, just under the line of 1.9. Without the
   fill-up that question would have dropped from three seeds to one by chance. With it, the answer
   was built from the same places and scored the same.
3. **No harm on five questions that were already good.** None fell; all 17 added seeds were on the subject.
4. **Documentation files are one whole piece each, and translation catalogues take many of the 40
   places.** Both raise the Jev cost of each round about ten times against code alone. 480 places
   cost about $0.08 here.
5. **Labels such as "(evidence N)" still reach the reader**, most heavily in Q1 (about 40 of them).
6. **The writer is still called when no evidence is found.** It did not happen in runs two to four
   on this repository, but nothing prevents it.

## Five repositories, all with the fill-up

| | sphinx | numba | pennylane | yt-dlp | checkov |
|---|---|---|---|---|---|
| Mean score without the fill-up | 43.9 | 44.1 | 40.7 | 45.7 | 33.4 |
| Mean score with the fill-up | 45.3 | 44.8 | 45.5 | 45.8 | 38.9 |
| Questions rerun | 5 | 5 | 4 | 1 | 6 |
| Marks gained on the rerun questions | +14 | +7 | +48 | +1 | +55 |
| Rerun questions that fell | 0 | 0 | 1 (by 2) | 0 | 0 |
| Questions with no seed, before → after | 0 → 0 | 0 → 0 | 2 → 0 | 0 → 0 | 4 → 0 |

Fifty questions without the fill-up: 2,078 of 2,500, a mean of 41.6.
Fifty questions with the fill-up: 2,203 of 2,500, a mean of **44.1**.

Of the 50, the fill-up touched 21 (those that ended under 5 seeds). The 21 went from 773 to 898
(+125): 16 rose, 4 stayed, 1 fell by 2. The other 29 were not rerun and keep their scores.