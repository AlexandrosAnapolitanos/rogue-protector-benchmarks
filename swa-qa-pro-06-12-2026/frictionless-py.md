# SWE-QA-Pro: frictionlessdata/frictionless-py

Run of 6 December 2026 on the rogue-protector QA.

## What was measured

- Benchmark: SWE-QA-Pro (`TIGER-Lab/SWE-QA-Pro-Bench`), 260 questions on 26 repositories.
- This file: the 10 questions of `frictionlessdata/frictionless-py` at commit
  `72e1391b41094678e97c1a3e386703f6e193c96d` (997 files, 492 of them Python).
- Marking sheet: the benchmark's own. Five marks from 1 to 10 against the reference answer
  (correctness, completeness, relevance, clarity, reasoning), summed to a score out of 50.
- Each question was asked once. This is the first repository run with the fill-up on from the start.

## Two limits on these figures

1. **The judge is not the benchmark's judge.** The benchmark marks with OpenAI `gpt-5-2025-08-07`.
   These answers were marked by Claude, using the same sheet, and the concrete claims of every answer
   were checked in the source at the benchmark commit.
2. **10 questions of 260, one repository of 26.** The published figure for the whole benchmark
   (40.67, Claude Sonnet 4.5 with the benchmark's agent) is not the same measurement.

## Settings

Semble 0.8.0 with one query (the question as asked); code, docs and config searched (659 files,
4,757 chunks); 40 places per round; seed line at Jev score 1.9; go on until 5 seeds or 480 places;
the fill-up: when the search ends under 5 seeds, the best-scored places under the line are taken as
seeds, best first, up to 5, no lower than 1.0 (`JEV_MIN_SCORE_LOW=1`); chains of 2 hops with triage;
writer DeepSeek v4.1 flash through OpenRouter.

## Result

**45.6 of 50** (456 of 500).

| Q | Correct | Complete | Relevant | Clear | Reasoning | Score | False claims about the code |
|---|---|---|---|---|---|---|---|
| 1 | 9 | 9 | 9 | 8 | 9 | 44 | 1 |
| 2 | 10 | 9 | 10 | 8 | 10 | 47 | 0 |
| 3 | 10 | 9 | 10 | 9 | 10 | 48 | 0 |
| 4 | 9 | 5 | 7 | 8 | 8 | 37 | 0 |
| 5 | 10 | 8 | 9 | 8 | 10 | 45 | 0 |
| 6 | 10 | 10 | 10 | 8 | 10 | 48 | 0 |
| 7 | 10 | 10 | 10 | 9 | 10 | 49 | 0 |
| 8 | 10 | 9 | 10 | 8 | 10 | 47 | 0 |
| 9 | 10 | 10 | 10 | 8 | 10 | 48 | 0 |
| 10 | 9 | 8 | 9 | 8 | 9 | 43 | 0 |
| **Mean** | **9.7** | **8.7** | **9.4** | **8.2** | **9.6** | **45.6** | |

- No answer was written without evidence.
- The one false claim (Q1): when it explains two tests, the answer treats `"N/A"` as a missing
  value. The default missing value is the empty string, so `"N/A"` is scored as a failed cell. The
  description of the scoring loop itself is right.

## What the fill-up did here

Five questions ended the search under 5 seeds. Two of them had none.

| Q | Seeds over the line | Seeds added (score, place, rank in Semble's order) | Score |
|---|---|---|---|
| 8 | **0** | 1.72 `Field.read_cell` (68); 1.63 `Field.metadata_validate` (7); 1.57 `Field.read_cell_checks` (145); 1.55 `Row.__process` (16); 1.50 `Field` (108) | 47 |
| 10 | **0** | 1.85 `Resource` (29); 1.84 `read_list_stream_infer_dialect` in the CSV parser (215); 1.81 `test_resource_format_error_non_matching_format` (299); 1.78 `test_resource_write_format_error_bad_format` (363); 1.74 `test_validate_format_non_tabular` (39) | 43 |
| 1 | 2: `detect_schema`, `create_candidates` | 1.76 `test_schema_from_sample_confidence_less` (51); 1.76 `test_schema_from_sample_confidence_full` (53); 1.70 `test_resource_detector_field_float_numbers` (112) | 44 |
| 6 | 2: `validate_resource`, `validate` | 1.75 `System.create_check` (281); 1.64 `Check` (375); 1.54 `Field.read_cell` (273) | 48 |
| 7 | 1: `write_row_stream` | 1.38 `Resource` (337); 1.37 `to_pandas` (8); 1.24 `read_list_stream_create` (4); 1.15 `pandas/plugin.py`, whole-file piece (20) | 49 |

- **Q8 and Q10 would have had no evidence without the fill-up.** On the five earlier repositories,
  the six questions in that state averaged 19.8. Here they scored 47 and 43.
- Q8's five seeds are exactly the places the reference answer is built on (`metadata_validate`,
  `read_cell_checks`, the `Field` class), all between 1.50 and 1.72.
- Of the 20 added seeds, 18 are on the subject of their question. Two are beside it:
  `Field.read_cell` in Q6 and the `Resource` class in Q7. Neither was used wrongly.
- Q1's three added seeds are tests. They led the writer into its one false claim: it tried to
  explain the test results without having the list of missing values.

## Cost and time

| Q | Seeds | Places scored | Bodies to the writer | Writer input (tokens) | Total time | Jev cost |
|---|---|---|---|---|---|---|
| 1 | 5 | 480 | 5 | 3,231 | 20.3 s | $0.019 |
| 2 | 5 | 40 | 15 | 22,751 | 10.1 s | $0.025 |
| 3 | 14 | 40 | 24 | 8,282 | 9.7 s | $0.010 |
| 4 | 6 | 200 | 26 | 15,416 | 13.4 s | $0.021 |
| 5 | 6 | 160 | 18 | 10,244 | 12.7 s | $0.029 |
| 6 | 5 | 480 | 31 | 15,440 | 17.0 s | $0.031 |
| 7 | 5 | 480 | 7 | 5,848 | 11.2 s | $0.025 |
| 8 | 5 | 480 | 13 | 8,082 | 16.3 s | $0.022 |
| 9 | 7 | 80 | 15 | 4,676 | 10.3 s | $0.008 |
| 10 | 5 | 480 | 17 | 14,200 | 15.9 s | $0.032 |
| **Sum** | 63 | 2,920 | | 108,170 | **136.9 s** | **$0.222** |
| **Mean** | | 292 | | 10,817 | **13.7 s** | **$0.022** |

Q1 includes the first index build and cut of the repository (index 1.15 s, cutting 1.88 s for 997 files).
The writer's own cost is not in these figures; it was not recorded.

## Where the 44 lost marks went

| Cause | Marks | What it is |
|---|---|---|
| Writer | 23 | "(evidence N)" labels, lists of what was not read, whole functions pasted (Q9), one wrong inference (Q1), a mislabelled heading (Q10) |
| Search (Semble) | 11 | `describe()` and the validate entry point as the frame of the answer (Q4: 5); the checks that buffer data (Q5: 2); the URL helpers and the remote loader (Q3: 1, Q10: 3) |
| Chain | 10 | The `Schema` class was a seed and its `add_field` / `remove_field` methods were not opened (Q4: 4); `DEFAULT_CANDIDATES` and `Field.read_cell` (Q1: 3); the per-type constraint lists (Q8: 2); a concrete plugin (Q2: 1) |
| Judge (Jev) | 0 | |

## Where the seeds sat in Semble's ranking

| Q | Places scored | Ranks of the seeds over the line | Ranks of the seeds added | Leads added by the chain |
|---|---|---|---|---|
| 1 | 480 | 52, 155 | 51, 53, 112 | 0 |
| 2 | 40 | 4, 11, 13, 15, 23 | – | 10 |
| 3 | 40 | 1, 5, 6, 8, 11, 14, 16, 17, 20, 21, 23, 24, 32, 33 | – | 10 |
| 4 | 200 | 77, 143, 156, 181, 187, 191 | – | 20 |
| 5 | 160 | 3, 4, 59, 81, 121, 122 | – | 12 |
| 6 | 480 | 6, 43 | 273, 281, 375 | 26 |
| 7 | 480 | 1 | 4, 8, 20, 337 | 2 |
| 8 | 480 | none | 7, 16, 68, 108, 145 | 8 |
| 9 | 80 | 8, 15, 18, 38, 54, 70, 71 | – | 8 |
| 10 | 480 | none | 29, 39, 215, 299, 363 | 12 |

- Of the 43 seeds over the line, 27 sat in the first 40 places.
- Q1 and Q4 had no seed in the first 40. Q4's six seeds all sit between ranks 77 and 191.
- Half the questions (Q1, Q6, Q7, Q8, Q10) ran to 480 places.

## Observations

1. **Two silent failures did not happen.** Q8 and Q10 are ordinary questions about things that
   exist. No place scored 1.9 for them, and the right places sat at 1.5 to 1.85. This is the same
   pattern as the pennylane and checkov questions that ended with no seed, without any false
   premise in the question.
2. **Q4 is a true answer to a different reading of the question.** The reference describes a flow
   (describe, edit the schema, validate with it). The answer describes the detector's two options
   that change a schema while it is inferred. Both are in the code. Against the sheet it loses on
   completeness.
3. **Tests as seeds help and can mislead.** In Q10 three tests carry the answer: each shows one
   concrete behaviour with its exact error text. In Q1 the tests drew the writer into explaining a
   result it had no means to explain.
4. **The reference is loose in one place.** Q10's reference says an unsupported extension "fails
   with a FormatError". The repository's own test (`test_validate_format_non_tabular`) shows that
   validating `data/table.bad` gives a valid report: the file is not treated as a table at all.
   The error comes only when a parser is asked for. The answer has both cases.

## Six repositories, all with the fill-up

| | sphinx | numba | pennylane | yt-dlp | checkov | frictionless-py |
|---|---|---|---|---|---|---|
| Mean score | 45.3 | 44.8 | 45.5 | 45.8 | 38.9 | 45.6 |
| Mean score without the fill-up | 43.9 | 44.1 | 40.7 | 45.7 | 33.4 | not run |
| Questions with no seed over the line | 0 | 0 | 2 | 0 | 4 | 2 |
| Mean time | 14.5 s | 16.1 s | 14.5 s | 14.8 s | 11.4 s | 13.7 s |
| Mean Jev cost | $0.069 | $0.043 | $0.030 | $0.037 | $0.0125 | $0.022 |
| Mean writer input | 13,585 tokens | 42,455 tokens | 19,449 tokens | 28,208 tokens | 5,971 tokens | 10,817 tokens |

The yt-dlp time, cost and input figures are from its first run; only its Q8 was rerun with the fill-up.

Sixty questions, six repositories, with the fill-up: 2,659 of 3,000, a mean of **44.3**.
Eight of the sixty had no seed over the line. With the fill-up those eight scored 300 of 400, a
mean of 37.5.