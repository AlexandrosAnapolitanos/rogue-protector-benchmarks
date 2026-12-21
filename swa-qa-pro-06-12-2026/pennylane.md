# SWE-QA-Pro: PennyLaneAI/pennylane

Runs of 6 December 2026 on the rogue-protector QA.

## What was measured

- Benchmark: SWE-QA-Pro (`TIGER-Lab/SWE-QA-Pro-Bench`), 260 questions on 26 repositories.
- This file: the 10 questions of `PennyLaneAI/pennylane` at commit
  `6fae4e77ab73a330cd28eb237cd3b7ed712f4dac` (1,195 files, 763 of them Python).
- Marking sheet: the benchmark's own. Five marks from 1 to 10 against the reference answer
  (correctness, completeness, relevance, clarity, reasoning), summed to a score out of 50.

## Two limits on these figures

1. **The judge is not the benchmark's judge.** The benchmark marks with OpenAI `gpt-5-2025-08-07`.
   These answers were marked by Claude, using the same sheet, and the concrete claims of every answer
   were checked in the source at the benchmark commit.
2. **10 questions of 260, one repository of 26.** The published figure for the whole benchmark
   (40.67, Claude Sonnet 4.5 with the benchmark's agent) is not the same measurement.

## Settings

Semble 0.8.0 with one query (the question as asked); code, docs and config searched (928 files,
24,354 chunks); 40 places per round; seed line at Jev score 1.9; go on until 5 seeds or 480 places;
chains of 2 hops with triage; writer DeepSeek v4.1 flash through OpenRouter.

**New in the second run: the fill-up.** When the search ends with fewer than 5 seeds, the
best-scored places under the line are taken as seeds, best first, until there are 5, and no lower
than a score of 1.0 (`JEV_MIN_SCORE_LOW=1`). It uses the scores already made; no new judge calls.

## Two runs

| | First run | With the fill-up |
|---|---|---|
| Score | 407 of 500, **40.7** | 455 of 500, **45.5** |
| Questions with no seed | 2 | 0 |
| Answers with invented content | 1 (Q9) | 0 |
| False claims about the code | 4 | 0 |

The first run asked all ten questions. The second asked the four that had ended with fewer than 5
seeds (Q5, Q6, Q7, Q9). The other six had 5 or more seeds, so the fill-up does not touch them; they
keep their first-run answers and scores.

## Result with the fill-up

**45.5 of 50** (455 of 500).

| Q | Correct | Complete | Relevant | Clear | Reasoning | Score | First run | False claims |
|---|---|---|---|---|---|---|---|---|
| 1 | 10 | 9 | 8 | 7 | 10 | 44 | 44 (not rerun) | 0 |
| 2 | 10 | 9 | 9 | 9 | 9 | 46 | 46 (not rerun) | 0 |
| 3 | 10 | 10 | 9 | 8 | 10 | 47 | 47 (not rerun) | 0 |
| 4 | 10 | 7 | 10 | 9 | 9 | 45 | 45 (not rerun) | 0 |
| 5 | 10 | 6 | 9 | 8 | 9 | 42 | 20 | 0 |
| 6 | 10 | 9 | 9 | 8 | 10 | 46 | 48 | 0 |
| 7 | 10 | 10 | 10 | 9 | 10 | 49 | 46 | 0 |
| 8 | 10 | 8 | 8 | 8 | 10 | 44 | 44 (not rerun) | 0 |
| 9 | 10 | 9 | 8 | 8 | 9 | 44 | 19 | 0 |
| 10 | 9 | 10 | 9 | 10 | 10 | 48 | 48 (not rerun) | 0 (1 imprecise) |
| **Mean** | **9.9** | **8.7** | **8.9** | **8.4** | **9.6** | **45.5** | **40.7** | |

The four rerun questions: 133 of 200 before, 181 of 200 after (+48). Three rose, one fell by 2.

## What the fill-up added, question by question

| Q | Seeds over the line | Seeds added | Scores of the added seeds | Effect |
|---|---|---|---|---|
| 5 | 0 | 5 | 1.55, 1.54, 1.28, 1.23, 1.09 | From "cannot answer" to the real mechanism: the condition-number check (`cond > 1e8`) in `_reconstruct_gen`, the docstring on the more stable equidistant path, and the test that proves the warning. It says correctly that the mechanism is not in any plotting code |
| 9 | 0 | 5 | 1.79, 1.63, 1.58, 1.58, 1.54 | From an invented hierarchy to the true one: a single edge (`MidMeasureMP` from `MeasurementProcess`) and two strategies chosen in `QNode.construct` by `supports_mid_measure`. Four of the five added seeds are in the reference's own list of places |
| 6 | 1 | 4 | 1.62, 1.62, 1.28, 1.27 | Same correct core. Two added seeds are the test for an unsupported gate (useful). The other two are unrelated, and the answer spends a paragraph saying why they do not apply (-2) |
| 7 | 1 | 2 | 1.38, 1.01 | The test file. It supplies the reason for the unused imports (the names must be in the namespace), which the reference also gives. The wrong line number of the first run is gone |

Of the 64 seeds of this run, 16 came from under the line.

### The seeds, before and after

Each place with its Jev score in the first run and in the second. "Seed" means it reached the writer.

**Q5** (first run: no seed; second run: 5)

| Place | First run | Second run |
|---|---|---|
| `test_reconstruct.py` `test_ill_conditioned` | 1.67, rejected | 1.55, seed |
| `reconstruct.py` `_reconstruct_gen` | 1.46, rejected | 1.54, seed |
| `reconstruct.py` `reconstruct` | 1.25, rejected | 1.28, seed |
| `test_reconstruct.py` `TestWarnings` | 1.17, rejected | 1.23, seed |
| `reconstruct.py`, whole-file piece | 1.08, rejected | 1.09, seed |

**Q9** (first run: no seed; second run: 5)

| Place | First run | Second run |
|---|---|---|
| `mid_measure.py` `MidMeasureMP` | 1.79, rejected | 1.79, seed |
| `condition.py` `Conditional` | 1.58, rejected | 1.63, seed |
| `qnode.py` `construct` | 1.60, rejected | 1.58, seed |
| `defer_measurements.py` `defer_measurements` | 1.58, rejected | 1.58, seed |
| `mid_measure.py` `measure` | 1.52, rejected | 1.54, seed |

**Q6** (first run: 1 seed; second run: 5)

| Place | First run | Second run |
|---|---|---|
| `qscript.py` `to_openqasm` | 2.97, seed | 2.96, seed |
| `test_qasm.py` `test_unsupported_gate` | 1.67, rejected | 1.62, seed |
| `test_qasm.py` `test_unsupported_gate` (a second test of that name) | 1.58, rejected | 1.62, seed |
| `measurements.py` `MeasurementShapeError` (unrelated) | 1.22, rejected | 1.28, seed |
| `test_operator.py` `test_value_init_not_supported` (unrelated) | 1.30, rejected | 1.27, seed |

**Q7** (first run: 1 seed; second run: 3)

| Place | First run | Second run |
|---|---|---|
| `numpy/random.py`, whole file | 2.85, seed | 2.88, seed |
| `test_numpy_random.py` `bit_generator_classes` | 1.36, rejected | 1.38, seed |
| `test_numpy_random.py` `Test_default_rng` | 0.95, rejected | 1.01, seed |

The same place scores within 0.12 of itself from one run to the next. `Test_default_rng` crossed the
floor of 1.0 only by that movement (0.95, then 1.01).

## Cost and time (with the fill-up)

| Q | Seeds | Places scored | Bodies to the writer | Writer input (tokens) | Total time | Jev cost |
|---|---|---|---|---|---|---|
| 1 | 15 | 40 | 54 | 61,055 | 30.7 s | $0.043 |
| 2 | 9 | 80 | 28 | 41,514 | 10.4 s | $0.042 |
| 3 | 5 | 80 | 24 | 30,265 | 13.4 s | $0.035 |
| 4 | 5 | 40 | 7 | 11,762 | 11.0 s | $0.012 |
| 5 | 5 | 480 | 6 | 8,244 | 13.4 s | $0.038 |
| 6 | 5 | 480 | 7 | 3,563 | 11.6 s | $0.024 |
| 7 | 3 | 480 | 3 | 1,916 | 10.2 s | $0.036 |
| 8 | 5 | 40 | 13 | 6,347 | 11.2 s | $0.014 |
| 9 | 5 | 480 | 16 | 19,116 | 23.1 s | $0.041 |
| 10 | 7 | 40 | 15 | 10,707 | 10.3 s | $0.015 |
| **Sum** | 64 | 2,240 | | 194,489 | **145.3 s** | **$0.300** |
| **Mean** | | 224 | | 19,449 | **14.5 s** | **$0.030** |

First run: 127.6 s and $0.275 in total. The added seeds are followed by the chain, which is where
the extra time and cost come from. Q1 includes the first index build and cut of the repository
(index 2.91 s, cutting 7.88 s for 1,195 files). The writer's own cost is not in these figures; it
was not recorded.

## Where the 45 lost marks went (with the fill-up)

| Cause | Marks | First run | What it is |
|---|---|---|---|
| Writer | 28 | 23 | Length, "(evidence N)" labels, sections beside the question (Q9 walks through device `execute` methods), lists of caveats |
| Chain | 13 | 9 | A helper in the seed's own file not opened (Q4; Q5: `_reconstruct_equ` "reached but not read"), users of a type not followed (Q8) |
| Judge (Jev) | 2 | 61 | Q5: `_validate_coefficients` scored 0.99 in the first run, just under the floor of 1.0 |
| Weak seeds from the fill-up | 2 | – | Q6: two unrelated places at 1.27 and 1.28 |
| Search (Semble) | 0 | 0 | |

## What the first run's log showed about the two questions with no seed

Semble did its part in both. The places the reference answer cites were among the first 40, and Jev
scored every one of them below 1.9.

**Q9** (hierarchy between "different MCM execution strategies"; the reference says there is none):

| Place | Jev score (first run) |
|---|---|
| `mid_measure.py` `MidMeasureMP` | 1.79 |
| `qnode.py` `construct` | 1.60 |
| `defer_measurements.py` `defer_measurements` | 1.58 |
| `mid_measure.py` `measure` | 1.52 |
| `measurements.py` `MeasurementProcess` | 1.43 |
| `mid_measure.py` `MeasurementValue` | 1.37 |

These six are the reference answer's own list of places.

**Q5** (stability of Fourier reconstructions "when rendered through visualization utilities"):

| Place | Jev score (first run) |
|---|---|
| `test_reconstruct.py` `test_ill_conditioned` | 1.67 |
| `reconstruct.py` `_reconstruct_gen` (the condition-number check) | 1.46 |
| `reconstruct.py` `reconstruct` | 1.25 |
| `reconstruct.py` `_reconstruct_equ` (the `sinc` kernel) | 1.03 |
| `visualize.py` `_validate_coefficients` | 0.99 |

Both questions ask about something the code does not have in the form asked: Q9 a hierarchy that
does not exist, Q5 a rendering step that does not exist. No place "answers" such a question as
worded, so every place scores low, including the ones a correct answer is built from. The fill-up
hands exactly those places to the writer.

## Where the seeds over the line sat in Semble's ranking (first run)

| Q | Places scored | Ranks of the seeds that passed | Leads added by the chain |
|---|---|---|---|
| 1 | 40 | 2, 4, 5, 6, 10, 13, 14, 15, 20, 22, 30, 31, 32, 33, 34 | 39 |
| 2 | 80 | 18, 19, 37, 41, 46, 48, 52, 65, 77 | 19 |
| 3 | 80 | 5, 8, 15, 30, 48 | 19 |
| 4 | 40 | 2, 6, 10, 11, 19 | 2 |
| 5 | 480 | none | – |
| 6 | 480 | 41 | 2 |
| 7 | 480 | 4 | 0 |
| 8 | 40 | 21, 25, 27, 29, 30 | 8 |
| 9 | 480 | none | – |
| 10 | 40 | 2, 17, 18, 19, 26, 27, 40 | 8 |

Of the 48 seeds over the line, 40 sat in the first 40 places.

## Observations

1. **The failure of the first run was the fixed line, and the fill-up answers it.** The right places
   were in the first 40 and scored 1.4 to 1.8. Taken as seeds, they gave two correct answers (42, 44)
   where there had been a refusal and an invention (20, 19).
2. **With evidence, the writer handles a wrong premise.** Q5 says the mechanism is not in the
   plotting code; Q9 shows one inheritance edge and two strategies instead of a hierarchy. Q4 did
   the same in the first run.
3. **The fill-up can add noise to a question that was already right.** Q6 had one seed and scored
   48. Four more seeds brought two useful places and two unrelated ones, and the answer lost 2 marks
   explaining the unrelated ones. The noise came in at 1.27 and 1.28, above the floor.
4. **The inheritance question went well.** Q3 opened three levels of base classes and scored 47.
5. **One error in the reference, not repeated by us.** The Q4 reference says the plotting functions
   default to `plt.gca()`; that call is not in `visualize.py`.

## Five repositories

| | sphinx | numba | pennylane (first run) | pennylane (fill-up) | yt-dlp | checkov (first run) | checkov (fill-up) |
|---|---|---|---|---|---|---|---|
| Mean score | 43.9 | 44.1 | 40.7 | 45.5 | 45.7 | 33.4 | 38.9 |
| Questions with no seed | 0 | 0 | 2 | 0 | 0 | 4 | 0 |
| Marks lost to the writer | 35 | 40 | 23 | 28 | 26 | 19 | 30 |
| Marks lost to the chain | 26 | 19 | 9 | 13 | 11 | 18 | 40 |
| Marks lost to the search (Semble) | 0 | 0 | 0 | 0 | 6 | 42 | 15 |
| Marks lost to the judge (Jev) | 0 | 0 | 61 | 2 | 0 | 87 | 26 |
| Mean time | 14.9 s | 16.5 s | 12.8 s | 14.5 s | 14.8 s | 10.6 s | 11.4 s |
| Mean Jev cost | $0.069 | $0.040 | $0.028 | $0.030 | $0.037 | $0.011 | $0.0125 |
| Mean writer input | 13,011 tokens | 41,991 tokens | 16,548 tokens | 19,449 tokens | 28,208 tokens | 3,188 tokens | 5,971 tokens |

The sphinx, numba and yt-dlp figures are from runs without the fill-up.

Fifty questions, all without the fill-up: 2,078 of 2,500, a mean of 41.6.
With the pennylane and checkov fill-up runs in place of their first runs: 2,181 of 2,500, a mean of 43.6.