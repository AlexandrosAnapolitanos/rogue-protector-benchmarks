# SWE-QA-Pro: microsoft/pybryt

Run of 7 December 2026 on the rogue-protector QA.

## What was measured

- Benchmark: SWE-QA-Pro (`TIGER-Lab/SWE-QA-Pro-Bench`), 260 questions on 26 repositories.
- This file: the 10 questions of `microsoft/pybryt` at commit
  `4506ddccd82b3a3a4ca517ca586266b18f47a7a0` (134 files: 62 Python, 21 notebooks, 14 `.rst`).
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

About 170 concrete claims across the ten answers were checked in the source at the benchmark
commit: quoted code in `annotations/annotation.py`, `annotations/value.py`,
`annotations/complexity/`, `execution/`, `student.py` and `cli.py`, line numbers, the `transform_n`
bodies of the seven complexity classes, test bodies, sentences quoted from the docs. Long answers
were not checked sentence by sentence; the claims that carry the answer were, plus a sample of the
rest.

Found: 1 wrong fact and 1 slip.

| Q | What | Kind |
|---|---|---|
| 10 | Shows a `check` that returns `AnnotationResult(None, self, children=results)` and calls it `Value.check`, "a composite annotation". That method (`value.py` line 472) belongs to `Attribute`; `Value` is not composite | wrong fact |
| 2 | A heading reads "`Annotation.reset_tracked_annotations` (line ~?)"; the line (109) was in its evidence | slip |

The answer to Q10 says "no Import annotation appears anywhere in the evidence". That is correct for
the whole repository: there is no Import annotation class at this commit, although the question
names one.

## Settings

Semble 0.8.0 with one query (the question as asked); code, docs and config searched (95 files,
735 chunks; the lean index holds 134 files and 471 pieces, 398 of them distinct places); 40 places
per round; seed line at Jev score 1.9; go on until 5 seeds or 480 places; the fill-up: when the
search ends under 5 seeds, the best-scored places under the line are taken as seeds, best first,
up to 5, no lower than 1.0 (`JEV_MIN_SCORE_LOW=1`), and under 1.0 only when there is no seed at
all; chains of 2 hops with triage; writer DeepSeek v4.1 flash through OpenRouter.

## Result

| Q | Correctness | Completeness | Relevance | Clarity | Reasoning | Score | Seeds over the line | Seeds added |
|---|---|---|---|---|---|---|---|---|
| 1 | 10 | 8 | 10 | 9 | 10 | 47 | 5 | 0 |
| 2 | 10 | 9 | 9 | 8 | 9 | 45 | 7 | 0 |
| 3 | 10 | 8 | 8 | 7 | 9 | 42 | 12 | 0 |
| 4 | 10 | 10 | 9 | 8 | 10 | 47 | 10 | 0 |
| 5 | 8 | 9 | 9 | 9 | 7 | 42 | 1 | 4 |
| 6 | 10 | 10 | 9 | 9 | 10 | 48 | 5 | 0 |
| 7 | 10 | 9 | 9 | 9 | 9 | 46 | 14 | 0 |
| 8 | 10 | 10 | 9 | 8 | 10 | 47 | 5 | 0 |
| 9 | 10 | 10 | 9 | 8 | 10 | 47 | 1 | 4 |
| 10 | 8 | 8 | 9 | 8 | 8 | 41 | 3 | 2 |
| **Mean** | 9.6 | 9.1 | 9.0 | 8.3 | 9.2 | **45.2** | | |

Total: 452 of 500. All ten answers are presentable to an end user.

## What the fill-up did here

Seven questions had 5 or more seeds in the first 40 or 80 places. Three went through the whole
index (398 places). Bold = a place the reference answer uses that was not taken.

| Q | Seeds over the line | Seeds added (score) | Left just outside |
|---|---|---|---|
| 1 | 5 | – | `test_time_complexity` 1.45; **`check_time_complexity` was not in the top 9** |
| 2 | 7 | – | `get_tracked_annotations` 1.77, `Collection.add` 1.65 |
| 3 | 12 | – | all 12 seeds are `check` methods of annotations; **`StudentImplementation.check` and `reference.py` were not among them** |
| 4 | 10 | – | – |
| 5 | 1 | `cli.py` `execute` 1.86, `test_generate_student_impls` 1.70, `cli.py` whole file 1.62, `StudentImplementation` 1.23 | `test_execute` 1.15; **`_execute` 1.15, `execute_notebook` 1.12** |
| 6 | 5 | – | `Value.__init__` 1.68, `Attribute` 1.63 |
| 7 | 14 | – | – |
| 8 | 5 | – | `StudentImplementation` 1.89, `errors` 1.75 (attached by the chain) |
| 9 | 1 | `test_generate_student_impls` 1.41, `filter_picklable_list` 1.38, `cli.py` `execute` 1.22, `utils.dumps` 1.19 | `pickle_and_hash` 1.16 |
| 10 | 3 | `_track` 1.81, `Attribute.check` 1.55 | `TimeComplexity` 1.52; **`ComplexityAnnotation.__init__` 1.44** |

Every question had at least one seed over the line.

## Cost and time

| Q | Seeds | Places scored | Chain verdicts | Bodies to the writer | Writer input (tokens) | Total time | Jev cost |
|---|---|---|---|---|---|---|---|
| 1 | 5 | 40 | 26 | 6 | 4,849 | 8.4 s | $0.0044 |
| 2 | 7 | 40 | 26 | 8 | 3,836 | 7.6 s | $0.0038 |
| 3 | 12 | 40 | 68 | 24 | 14,598 | 12.0 s | $0.0091 |
| 4 | 10 | 40 | 51 | 22 | 11,249 | 12.6 s | $0.0064 |
| 5 | 5 | 398 | 23 | 5 | 3,535 | 10.8 s | $0.0136 |
| 6 | 5 | 40 | 37 | 10 | 8,116 | 8.9 s | $0.0059 |
| 7 | 14 | 40 | 38 | 15 | 6,508 | 10.3 s | $0.0041 |
| 8 | 5 | 80 | 51 | 12 | 8,785 | 12.4 s | $0.0080 |
| 9 | 5 | 398 | 27 | 9 | 6,361 | 12.6 s | $0.0145 |
| 10 | 5 | 398 | 33 | 10 | 5,485 | 10.5 s | $0.0149 |
| **Mean** | | | | | **7,332** | **10.6 s** | **$0.0085** |

The lowest Jev cost of the nineteen repositories, and the second fastest.

## Where the 48 lost marks went

| Blame | Marks | Where |
|---|---|---|
| Writer | 37 | Q1 2, Q2 3, Q3 5, Q4 3, Q5 6, Q6 2, Q7 4, Q8 3, Q9 3, Q10 6 |
| Judge | 11 | Q1 1, Q2 2, Q3 3, Q5 2, Q10 3 |
| Search | 0 | |
| Chain | 0 | |

- **Writer (37).**
  - Q5 (6): the question's premise is that control passes from tracing to multiprocessing. The
    reference says it is the other way round: multiprocessing starts first, and tracing only runs
    inside each child. The answer names the same line (`p.start()`) and the same sequence, but
    calls the parent code "the tracing system" and so keeps the question's direction.
  - Q10 (6): the wrong attribution of `Attribute.check` to `Value`, and it leaves open whether the
    subclasses call `super().__init__()`.
  - Q3 (5): "(evidence N)" labels through the whole answer, 1,889 tokens.
  - The rest is length and the closing lists of what was not read.
- **Judge (11).** One or two places per question that complete the answer were scored under the
  places taken. Q3 (3): all 12 seeds over the line were `check` methods of annotation classes,
  nearly the same text 12 times; the two places that carry the values from the student object to
  those methods (`StudentImplementation.check`, `ReferenceImplementation.run`) were not among them.
  Q10 (3): `ComplexityAnnotation.__init__`, which shows the call to the base constructor, scored
  1.44.

## Where the seeds sat in Semble's ranking

| Q | Places scored | Ranks of the seeds over the line | Ranks of the seeds added | Bodies added by the chain |
|---|---|---|---|---|
| 1 | 40 | 1, 2, 3, 5, 32 | – | 1 |
| 2 | 40 | 2, 3, 4, 7, 8, 9, 29 | – | 1 |
| 3 | 40 | 7, 10, 11, 12, 13, 15, 18, 20, 24, 33, 34, 37 | – | 12 |
| 4 | 40 | 1, 2, 3, 4, 10, 23, 25, 27, 33, 37 | – | 12 |
| 5 | 398 | 3 | 2, 41, 61, 212 | 0 |
| 6 | 40 | 1, 4, 6, 10, 29 | – | 5 |
| 7 | 40 | 1, 2, 3, 4, 6, 18, 19, 20, 25, 26, 27, 28, 29, 35 | – | 1 |
| 8 | 80 | 4, 6, 39, 41, 74 | – | 7 |
| 9 | 398 | 1 | 9, 151, 293 and one more | 4 |
| 10 | 398 | 46, 49, 104 | 81, 123 | 5 |

## Observations

1. **The writer concluded on both "why" questions.** Q7 (46) gives the reasons for least squares
   over learned models from the code: a small fixed set of hypotheses, each linear after its
   transform, a handful of data points, no training data, a result that can be explained. Q9 (47)
   names the three bottlenecks. In dwave-cloud-client and geopandas it refused on questions of
   the same kind. The difference here: the code states its own design (a docstring says the method
   is borrowed from `big_O`; the loop that starts one process per notebook is ten lines long).
2. **Many near-identical seeds.** Q3 had 12 seeds and Q7 had 14, most of them the same method in
   sibling classes (`check`, `transform_n`). They cost little in tokens here because the bodies are
   short, but in Q3 they took the place of the two bodies that would have completed the answer.
3. **No notebook piece was scored in any question**, though three questions scored every place in
   the index. The 21 notebooks did not enter the answers.
4. **A question that names a thing that does not exist** (the Import annotation in Q10): the
   answer said it is not there and went on with the rest. No invented class.

## Nineteen repositories, all with the fill-up

| | sphinx | numba | pennylane | yt-dlp | checkov | frictionless-py | web3.py | sanic | seaborn | xarray | docker-py | tox | pint | jsonargparse | mkdocs | cekit | dwave-cloud-client | geopandas | pybryt |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Mean score | 45.3 | 44.8 | 45.5 | 45.8 | 38.9 | 45.6 | 42.8 | 43.8 | 43.2 | 42.9 | 45.0 | 43.6 | 45.1 | 44.8 | 42.3 | 42.7 | 42.7 | 44.8 | 45.2 |
| Questions with no seed over the line | 0 | 0 | 2 | 0 | 4 | 2 | 4 | 1 | 2 | 1 | 0 | 1 | 1 | 0 | 2 | 2 | 0 | 1 | 0 |
| Mean time | 14.5 s | 16.1 s | 14.5 s | 14.8 s | 11.4 s | 13.7 s | 12.6 s | 15.2 s | 13.1 s | 12.4 s | 9.0 s | 12.7 s | 10.5 s | 13.4 s | 18.4 s | 16.3 s | 12.2 s | 14.7 s | 10.6 s |
| Mean Jev cost | $0.069 | $0.043 | $0.030 | $0.037 | $0.0125 | $0.022 | $0.024 | $0.025 | $0.016 | $0.025 | $0.012 | $0.017 | $0.014 | $0.018 | $0.040 | $0.0132 | $0.0138 | $0.0250 | $0.0085 |
| Mean writer input (tokens) | 13,585 | 42,455 | 19,449 | 28,208 | 5,971 | 10,817 | 15,071 | 26,571 | 8,933 | 14,058 | 10,477 | 12,106 | 11,462 | 19,089 | 2,845 | 7,526 | 10,284 | 9,593 | 7,332 |

The yt-dlp time, cost and input figures are from its first run; only its Q8 was rerun with the fill-up.
The cekit figures count the second run of Q10.

One hundred and ninety questions, nineteen repositories, with the fill-up: 8,348 of 9,500, a mean of **43.9**.

| | Questions | Score | Mean |
|---|---|---|---|
| With at least one seed over the line | 167 | 7,448 of 8,350 | 44.6 |
| With no seed over the line (fill-up only) | 23 | 900 of 1,150 | 39.1 |