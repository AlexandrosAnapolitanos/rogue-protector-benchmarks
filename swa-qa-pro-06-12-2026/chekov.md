# SWE-QA-Pro: bridgecrewio/checkov

Runs of 6 December 2026 on the rogue-protector QA.

## What was measured

- Benchmark: SWE-QA-Pro (`TIGER-Lab/SWE-QA-Pro-Bench`), 260 questions on 26 repositories.
- This file: the 10 questions of `bridgecrewio/checkov` at commit
  `c2091482f54d5aca11969e7e7c1ddf96a5f49159` (725 files, 459 of them Python).
- Marking sheet: the benchmark's own. Five marks from 1 to 10 against the reference answer
  (correctness, completeness, relevance, clarity, reasoning), summed to a score out of 50.

## Two limits on these figures

1. **The judge is not the benchmark's judge.** The benchmark marks with OpenAI `gpt-5-2025-08-07`.
   These answers were marked by Claude, using the same sheet, and the concrete claims of every answer
   were checked in the source at the benchmark commit.
2. **10 questions of 260, one repository of 26.** The published figure for the whole benchmark
   (40.67, Claude Sonnet 4.5 with the benchmark's agent) is not the same measurement.

## Settings

Semble 0.8.0 with one query (the question as asked); code, docs and config searched (597 files,
2,454 chunks); 40 places per round; seed line at Jev score 1.9; go on until 5 seeds or 480 places;
chains of 2 hops with triage; writer DeepSeek v4.1 flash through OpenRouter.

**New in the second run: the fill-up.** When the search ends with fewer than 5 seeds, the
best-scored places under the line are taken as seeds, best first, until there are 5, and no lower
than a score of 1.0 (`JEV_MIN_SCORE_LOW=1`). It uses the scores already made; no new judge calls.

## Two runs

| | First run | With the fill-up |
|---|---|---|
| Score | 334 of 500, **33.4** | 389 of 500, **38.9** |
| Questions with no seed | 4 | 0 |
| Answers with invented content | 2 (Q2, Q4) | 0 |
| False claims about the code | 5 | 0 |

The first run asked all ten questions. The second asked the six that had ended with fewer than 5
seeds (Q2, Q3, Q4, Q5, Q7, Q10). The other four had 5 or more seeds, so the fill-up does not touch
them; they keep their first-run answers and scores.

## Result with the fill-up

**38.9 of 50** (389 of 500).

| Q | Correct | Complete | Relevant | Clear | Reasoning | Score | First run | False claims |
|---|---|---|---|---|---|---|---|---|
| 1 | 10 | 7 | 9 | 7 | 9 | 42 | 42 (not rerun) | 0 |
| 2 | 8 | 5 | 7 | 8 | 7 | 35 | 17 | 0 |
| 3 | 10 | 8 | 9 | 8 | 9 | 44 | 36 | 0 |
| 4 | 8 | 5 | 8 | 8 | 7 | 36 | 20 | 0 |
| 5 | 4 | 1 | 4 | 7 | 4 | 20 | 20 | 0 |
| 6 | 10 | 9 | 10 | 8 | 10 | 47 | 47 (not rerun) | 0 |
| 7 | 10 | 9 | 10 | 9 | 10 | 48 | 45 | 0 |
| 8 | 9 | 6 | 8 | 7 | 7 | 37 | 37 (not rerun) | 0 |
| 9 | 10 | 9 | 10 | 8 | 10 | 47 | 47 (not rerun) | 0 |
| 10 | 7 | 5 | 8 | 7 | 6 | 33 | 23 | 0 |
| **Mean** | **8.6** | **6.4** | **8.3** | **7.7** | **7.9** | **38.9** | **33.4** | |

The six rerun questions: 161 of 300 before, 216 of 300 after (+55). None got worse.

## What the fill-up added, question by question

| Q | Seeds over the line | Seeds added | Scores of the added seeds | Effect |
|---|---|---|---|---|
| 2 | 0 | 5 | 1.38, 1.03, 1.01, 1.01, 1.00 | The invented MkDocs system is gone. The answer describes the real pages, the numbered folders and the page headers. Jekyll and the generator are still missing: the search never offered those files |
| 3 | 2 | 3 | 1.33, 1.30, 1.12 | The answer no longer refuses the question. `main.py` led the chain to `RunnerRegistry.run`, the loop the reference opens with |
| 4 | 0 | 5 | 1.07, 1.04, 1.03, 1.00, 1.00 | No invented evidence. It shows that the IAM check reads one resource at a time. It still does not say flatly that there is no graph scanning |
| 5 | 0 | 1 | 1.05 | No gain. Only one place reached 1.0, and it is a whole-file piece that holds imports and names, no code (742 characters to the writer) |
| 7 | 3 | 2 | 1.82, 1.79 | `set_checks_whitelist` and `filter_runner_framework`: both are in the reference and were missing before |
| 10 | 0 | 2 | 1.30, 1.00 | It now says no guideline URL is assigned and shows the fields of a `Record`. It still will not rule it out, because `Record` itself was "reached but not read" |

Of the 50 seeds of this run, 18 came from under the line.

## Cost and time (with the fill-up)

| Q | Seeds | Places scored | Bodies to the writer | Writer input (tokens) | Total time | Jev cost |
|---|---|---|---|---|---|---|
| 1 | 5 | 80 | 25 | 11,229 | 14.3 s | $0.009 |
| 2 | 5 | 480 | 11 | 16,236 | 14.9 s | $0.019 |
| 3 | 5 | 480 | 15 | 8,086 | 13.4 s | $0.021 |
| 4 | 5 | 480 | 5 | 2,683 | 13.5 s | $0.017 |
| 5 | 1 | 480 | 1 | 383 | 7.9 s | $0.011 |
| 6 | 8 | 40 | 14 | 5,354 | 8.7 s | $0.005 |
| 7 | 5 | 480 | 5 | 2,301 | 12.2 s | $0.017 |
| 8 | 6 | 80 | 10 | 5,331 | 9.5 s | $0.005 |
| 9 | 8 | 40 | 10 | 5,096 | 9.0 s | $0.004 |
| 10 | 2 | 480 | 2 | 3,011 | 10.8 s | $0.017 |
| **Sum** | 50 | 3,120 | | 59,710 | **114.2 s** | **$0.125** |
| **Mean** | | 312 | | 5,971 | **11.4 s** | **$0.0125** |

First run: 106.4 s and $0.109 in total. The added seeds are followed by the chain, which is where
the extra time and cost come from. The writer's own cost is not in these figures; it was not recorded.

## Where the 111 lost marks went (with the fill-up)

| Cause | Marks | First run | What it is |
|---|---|---|---|
| Chain | 40 | 18 | A seed's own file not opened further: `Record` and `BaseCheckRegistry.scan` "reached but not read" (Q3, Q10), the code pieces of the Cloud SQL check (Q5), the Terraform parser (Q4, Q8) |
| Writer | 30 | 19 | "The evidence is insufficient" where the evidence shows the answer (Q4, Q10), refusing a "why" (Q8), "(evidence N)" labels |
| Judge (Jev) | 26 | 87 | Q5: the code pieces of the three Cloud SQL checks scored 0.69 to 0.90, under the floor of 1.0 |
| Search (Semble) | 15 | 42 | Q2: `docs/_config.yml`, `docs_generator.py` and the workflow never offered in 480 places |

The chain's and the writer's shares grew because questions that used to be lost whole at the judge
now reach them.

## What the first run's log showed about the four questions with no seed

| Q | What it asks for | Is it in the repository? | Best Jev score in 480 places | Were the right places offered? |
|---|---|---|---|---|
| 2 | The documentation system | Yes | 1.33 (`docs/documentation.md`, rank 1) | Partly. The Markdown pages yes; the Jekyll config, the generator and the workflow never |
| 4 | Graph-based detection across resources | No | 1.05 | Yes: the IAM checks, `BaseResourceCheck`, the Terraform runner (0.77 to 1.04) |
| 5 | A filter by database type | No | 1.06 | Yes: all three Cloud SQL checks, in the first 19 places (0.69 to 0.90) |
| 10 | Guideline URL assignment | No | 1.25 | Yes: `Record`, `Report.get_dict`, `BaseCheck`, `BaseCheckRegistry.scan` (0.79 to 0.87) |

Three of the four ask for a thing the repository does not have.

- **Q4 and Q10**: the reference answer itself says the thing does not exist, and proves it by
  describing what does exist.
- **Q5**: the reference answers as if the thing exists. It names
  `GoogleCloudPostgreSqlLogConnection.py` and a `database_version` test. That file is not in the
  repository at this commit, and no file under `checkov/` contains `database_version`, `POSTGRES`,
  `MYSQL` or `SQLSERVER`. The reference is wrong here; the true answer is "nowhere".
- **Q2** is a different failure: the thing exists and the search did not offer its key files.

## Where the seeds over the line sat in Semble's ranking (first run)

| Q | Places scored | Ranks of the seeds that passed | Leads added by the chain |
|---|---|---|---|
| 1 | 80 | 22, 26, 34, 56, 57 | 20 |
| 2 | 480 | none | – |
| 3 | 480 | 251, 466 | 3 |
| 4 | 480 | none | – |
| 5 | 480 | none | – |
| 6 | 40 | 2, 8, 10, 17, 20, 25, 26, 30 | 6 |
| 7 | 480 | 84, 122, 126 | 0 |
| 8 | 80 | 16, 18, 31, 33, 41, 50 | 4 |
| 9 | 40 | 6, 8, 10, 11, 13, 14, 18, 23 | 2 |
| 10 | 480 | none | – |

Of the 32 seeds over the line, 23 sat in the first 40 places. Q3 and Q7 had none in the first 40.

## Observations

1. **The fill-up turned invention into partial answers.** Two answers of the first run were made up
   (Q2, Q4). With evidence of score 1.0 to 1.4 the writer stayed with what it read.
2. **It did not hurt the questions that already had seeds.** Q3 (2 seeds) and Q7 (3 seeds) both rose.
3. **The floor of 1.0 stopped the fill-up early twice.** Q5 got 1 seed and Q10 got 2. On Q5 the next
   places sat at 0.97, 0.94, 0.94 and 0.90.
4. **A whole-file seed can be an empty shell.** When a file is cut into functions, its whole-file
   piece carries the imports and the names only (Q5).
5. **"Reached but not read" is now the largest loss here.** With weak seeds the chain opens little
   (Q4, Q5 and Q7: +0 bodies; Q10: +0).
6. **The reference is loose in this repository.** Q5 cites a file that does not exist; Q1 names
   Serverless, ARM and Dockerfile runners that are not at this commit; Q2 puts `docs_generator.py`
   in `checkov/` (it is in `checkov/common/util/`).

## Five repositories

| | sphinx | numba | pennylane | yt-dlp | checkov (first run) | checkov (fill-up) |
|---|---|---|---|---|---|---|
| Mean score | 43.9 | 44.1 | 40.7 | 45.7 | 33.4 | 38.9 |
| Questions with no seed | 0 | 0 | 2 | 0 | 4 | 0 |
| Marks lost to the writer | 35 | 40 | 23 | 26 | 19 | 30 |
| Marks lost to the chain | 26 | 19 | 9 | 11 | 18 | 40 |
| Marks lost to the search (Semble) | 0 | 0 | 0 | 6 | 42 | 15 |
| Marks lost to the judge (Jev) | 0 | 0 | 61 | 0 | 87 | 26 |
| Mean time | 14.9 s | 16.5 s | 12.8 s | 14.8 s | 10.6 s | 11.4 s |
| Mean Jev cost | $0.069 | $0.040 | $0.028 | $0.037 | $0.011 | $0.0125 |
| Mean writer input | 13,011 tokens | 41,991 tokens | 16,548 tokens | 28,208 tokens | 3,188 tokens | 5,971 tokens |

The sphinx, numba, pennylane and yt-dlp figures are from runs without the fill-up.

Fifty questions, all without the fill-up: 2,078 of 2,500, a mean of 41.6.
With the checkov fill-up run in place of the first checkov run: 2,133 of 2,500, a mean of 42.7.