# SWE-QA-Pro on the rogue-protector QA: synopsis

Runs of 6 and 7 December 2026. All 260 questions, all 26 repositories.

## What was measured

- Benchmark: SWE-QA-Pro (`TIGER-Lab/SWE-QA-Pro-Bench`, arXiv 2603.16124): 260 questions on 26
  repositories, each with one reference answer.
- System: the rogue-protector QA. Semble search (no ingest), Jev seed scoring, chains of 2 hops,
  then one writer call. Writer: DeepSeek v4.1 flash through OpenRouter, no reasoning.
- Marking: the benchmark's own sheet. Five marks from 1 to 10 (correctness, completeness,
  relevance, clarity, reasoning), summed to 50. Claims were checked in the source at the
  benchmark's commit.

## Limits

1. **The marks are Claude's, not gpt-5's.** The benchmark marks with OpenAI `gpt-5-2025-08-07`.
   Same sheet, different judge.
2. **The published run had different conditions.** Claude Sonnet 4.5 with the benchmark's agent:
   temperature 0, up to 25 turns, 32k context, three tools (keyword search, view, read-only
   commands). The paper does not state a reasoning setting. Our run is one pass with no turns, and
   was not held to 32k (some questions sent more).
3. **Three questions count a second run** (yt-dlp Q8, cekit Q10, fitbenchmarking Q7), each noted
   in its repository's record.

## Score

- **43.85 of 50** over all 260 questions (11,401 of 13,000). That is 87.7%.
- Published figure: 40.67 (Sonnet 4.5 with the agent). Sonnet 4.5 answering directly: 27.69.
  We are 3.18 above the agent figure.
- Best repository: yt-dlp 45.8. Worst: checkov 38.9. 24 of 26 repositories are above 42.
- With a seed over the line (232 questions): 44.4. Without (28 questions): 38.9.

## Score by mark

| Mark | Mean over 260 answers (of 10) |
|---|---|
| Correctness | **9.53** |
| Relevance | 8.90 |
| Reasoning | 8.87 |
| Completeness | 8.28 |
| Clarity | 8.26 |

- Correctness is the strongest line. 180 of the 260 answers got the full 10.
- Only 2 answers got 6 or less for correctness: checkov Q5 (4) and PSyclone Q6 (6).
- Correctness by repository: best numba 9.9 and pennylane 9.9; worst checkov 8.6 and seaborn 8.8;
  every other repository is 9.3 or higher.
- Marks lost per answer: 0.47 on correctness, 1.72 on completeness, 1.74 on clarity.
- In the last three repositories, 2 wrong facts were found in about 560 claims checked.
- The five means add up to 43.84, not 43.85: they are read from each record's main table, which
  for yt-dlp Q8 holds the first run and not the rerun that counts in the total.
- Where a reference contradicted the source (4 answers), correctness was marked on the source. A
  judge reading only the reference would mark those 4 lower.

## Speed

- **14.1 s per question** on average, from question to finished answer.
- **About half of that is evidence gathering.** In the 312 runs of the 37 logs at hand (these
  include reruns and a few trial runs, so they are not exactly the 260): gathering 7.1 s
  (index check, search, seed scoring, chains), writer 7.1 s, total 14.2 s.
- Fastest repository: docker-py 9.0 s. Slowest: PSyclone 18.7 s.
- All 260 questions together: 61 minutes of run time.
- No ingest: the largest repository (sqlfluff, 3,377 files) was ready in about 6 s.

## Cost

- Jev (seed scoring and chains): **$0.0228 per question**, $5.94 for all 260.
- Cheapest repository: pybryt $0.0085. Most expensive: sphinx $0.069.
- Writer input: 13,735 tokens per question on average, 3.57 million for all 260.
- The writer's own cost is not in these figures; the logs record the Jev cost only.

## Per repository

| Repository | Mean score | No-seed questions | Mean time | Mean Jev cost | Mean writer input |
|---|---|---|---|---|---|
| sphinx | 45.3 | 0 | 14.5 s | $0.069 | 13,585 |
| numba | 44.8 | 0 | 16.1 s | $0.043 | 42,455 |
| pennylane | 45.5 | 2 | 14.5 s | $0.030 | 19,449 |
| yt-dlp | 45.8 | 0 | 14.8 s | $0.037 | 28,208 |
| checkov | 38.9 | 4 | 11.4 s | $0.0125 | 5,971 |
| frictionless-py | 45.6 | 2 | 13.7 s | $0.022 | 10,817 |
| web3.py | 42.8 | 4 | 12.6 s | $0.024 | 15,071 |
| sanic | 43.8 | 1 | 15.2 s | $0.025 | 26,571 |
| seaborn | 43.2 | 2 | 13.1 s | $0.016 | 8,933 |
| xarray | 42.9 | 1 | 12.4 s | $0.025 | 14,058 |
| docker-py | 45.0 | 0 | 9.0 s | $0.012 | 10,477 |
| tox | 43.6 | 1 | 12.7 s | $0.017 | 12,106 |
| pint | 45.1 | 1 | 10.5 s | $0.014 | 11,462 |
| jsonargparse | 44.8 | 0 | 13.4 s | $0.018 | 19,089 |
| mkdocs | 42.3 | 2 | 18.4 s | $0.040 | 2,845 |
| cekit | 42.7 | 2 | 16.3 s | $0.0132 | 7,526 |
| dwave-cloud-client | 42.7 | 0 | 12.2 s | $0.0138 | 10,284 |
| geopandas | 44.8 | 1 | 14.7 s | $0.0250 | 9,593 |
| pybryt | 45.2 | 0 | 10.6 s | $0.0085 | 7,332 |
| qibo | 43.8 | 1 | 15.0 s | $0.0170 | 6,767 |
| fitbenchmarking | 44.7 | 1 | 15.4 s | $0.0166 | 10,358 |
| responses | 43.3 | 1 | 13.9 s | $0.0093 | 3,234 |
| Pillow | 42.0 | 0 | 16.1 s | $0.0224 | 9,994 |
| hy | 44.5 | 0 | 15.5 s | $0.0152 | 7,791 |
| sqlfluff | 43.9 | 1 | 15.3 s | $0.0162 | 13,006 |
| PSyclone | 43.1 | 1 | 18.7 s | $0.0318 | 30,131 |

## What was changed during the benchmark

1. Next rounds: when the first 40 places hold fewer than 5 seeds, go on in rounds of 40, up to
   480 places.
2. The fill-up: when the search ends under 5 seeds, take the best-scored places under the line,
   best first, up to 5, no lower than 1.0.
3. After cekit Q10 (an answer written from no bodies): when there is no seed even at 1.0, take the
   best-scored places under it. This rule did not need to act in the eleven repositories after it.

## Where the marks were lost

In the last 12 repositories (120 questions, 770 marks lost of 6,000):

| Blame | Marks | Share |
|---|---|---|
| Writer | 505 | 66% |
| Evidence gathering (judge, search, chain, piece label) | 265 | 34% |

The split for the first 14 repositories is in their record files and is not totalled here.

## Other languages

| Repository | Language | In Semble's search | Cut | Marks lost because of it |
|---|---|---|---|---|
| Pillow | C | yes | by function, macro, struct | 0 |
| hy | Hy (Lisp) | no | whole file | 8 |
| sqlfluff | SQL | yes | whole file | 0 |
| PSyclone | Fortran | yes | whole file | 0 |

JavaScript, shell, Dockerfile, YAML (cut by key), `.pyi`, Jinja and Makefiles were also searched
and used with no code change.

## What repeated

1. **No seed over the line: 38.9 against 44.4.** The 28 such questions are the weakest group.
2. **Absence questions** (the thing asked about is not in the code): five cases, all low. The
   place that proves the absence scores low.
3. **"Who inherits from this"**: three cases (hy Q6 39, sqlfluff Q1 37, PSyclone Q9 37). The
   whole-file piece lists classes without their base classes.
4. **The helper keep line 0.5** left out a needed body six times, at 0.48 or 0.49 each time.
5. **Premises**: the writer rejected premises the references accept more often than the reverse.
6. **Three reference answers contradict the source** (geopandas Q5 and Q10, hy Q10). Correctness
   was marked on the source there. The first 17 repositories were not checked for this.
7. **Jev scores move by up to about 0.1** between runs of the same question.

## Records

One file per repository, `swe-qa-pro-<repository>.md`, with the marks per question, the wrong
facts found, the seeds and their ranks, cost and time per question, and the blame for lost marks.