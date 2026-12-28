# SWE-QA-Pro: what the evidence step adds

Runs and marking of 28 and 29 December 2026. All 260 questions, all 26 repositories.

## The question

The engine answers a code question in one pass: it gathers evidence from the repository, then one
writer call writes the answer. This test asks what the evidence is worth. The same questions were
asked twice, with one thing changed: once with the evidence, once without it.

## What was run

- Benchmark: SWE-QA-Pro (`TIGER-Lab/SWE-QA-Pro-Bench`, arXiv 2603.16124, MIT licence): 260
  questions on 26 repositories, each with one reference answer. The questions and the reference
  answers in this folder are the benchmark's.
- System: the rogue-protector engine, as rogue-mini asks it a question (`/ask/stream`). Semble
  search, seed scoring by the judge, chains of 2 hops, then one writer call. The engine's built-in
  settings: 5 seeds wanted, at most 480 places scored, seed line 1.9, fill-up down to 1.0.
- Writer, both runs: `deepseek/deepseek-v4.1-flash` through OpenRouter, without reasoning.
- **Run 1, with evidence.** Judge: `perplexity/pplx-decider-flash-v1.3:free` through OpenRouter
  (a 4B decision model, free on that route).
- **Run 2, no evidence.** The judge's name was set to one that has no endpoint
  (`pplx-decider-flash-v1.3`). Every call to the judge fails, the engine gathers nothing, and the
  writer gets the question alone, with the same instructions as in run 1. All 260 questions show
  0 pieces of evidence.

The two commands differ in the judge's name and the results folder, nothing else:

```
cd ~/Desktop/rogue-protector && JEV_MODEL=perplexity/pplx-decider-flash-v1.3:free JEV_TRIAGE_MODEL=perplexity/pplx-decider-flash-v1.3:free caffeinate -is .venv/bin/python -m rp_agent.frame.swe_qa_pro_run --work ~/swe-qa-pro-pplx-flash-v13

cd ~/Desktop/rogue-protector && JEV_MODEL=pplx-decider-flash-v1.3 JEV_TRIAGE_MODEL=pplx-decider-flash-v1.3 caffeinate -is .venv/bin/python -m rp_agent.frame.swe_qa_pro_run --work ~/swe-qa-pro-no-evidence
```

The runner is `tools/swe_qa_pro_run.py`. It fetches each repository at the benchmark's commit,
asks the questions one at a time and saves each answer with the engine's figures.

## Result

| | With evidence (pplx flash v1.3) | No evidence |
|---|---|---|
| **Score, of 50** | **41.62** (10,821 of 13,000) | **21.87** (5,686 of 13,000) |
| Correctness, of 10 | 9.02 | 2.87 |
| Completeness | 7.32 | 2.62 |
| Relevance | 9.16 | 6.65 |
| Clarity | 7.61 | 6.94 |
| Reasoning | 8.52 | 2.78 |
| Answers a user could be shown as they are | 237 of 260 | 7 of 260 |
| Wrong claims the graders found, with proof | 214 | 1,092 |
| Answers at 40 or more | 190 | 2 |
| Answers at 25 or less | 3 | 197 |

- The evidence adds **19.75 points of 50**. Per question the difference has a standard deviation
  of 8.66, so the mean is known to about ±1.05 (95%).
- The answer with evidence scores higher on 251 of the 260 questions, the same on 4, lower on 5.
- It holds in every repository: the smallest gap is 13.9, the largest 24.3.
- Without evidence the writer invents: files, classes and functions that are not in the
  repository, about 4 wrong claims an answer. It also writes "the evidence shows" although it was
  given none.

### The runs' own figures

| | With evidence | No evidence |
|---|---|---|
| Answered | 260 of 260 | 260 of 260 |
| Calls to the judge that failed | 0 | all, by design |
| Pieces of evidence, a question | 8.0 | 0 |
| Places scored by the judge, a question | 360 | 0 |
| Tokens the writer read, a question | 8,548 | 176 |
| Tokens the writer wrote, a question | 1,436 | 1,163 |
| Time, a question | 11.8 s | 7.6 s |
| Judge's cost | $0 | $0 |

The writer's own cost is not in the engine's figures and is not reported here.

### By repository (mean of 50 over its 10 questions)

| Repository | With evidence | No evidence | Gap |
|---|---|---|---|
| `geopandas/geopandas` | 45.1 | 20.8 | 24.3 |
| `sphinx-doc/sphinx` | 43.8 | 26.7 | 17.1 |
| `docker/docker-py` | 43.7 | 26.3 | 17.4 |
| `PennyLaneAI/pennylane` | 43.6 | 22.5 | 21.1 |
| `tox-dev/tox` | 43.5 | 22.6 | 20.9 |
| `qiboteam/qibo` | 43.2 | 20.5 | 22.7 |
| `microsoft/pybryt` | 43.1 | 19.8 | 23.3 |
| `hgrecco/pint` | 42.8 | 22.5 | 20.3 |
| `sqlfluff/sqlfluff` | 42.6 | 22.9 | 19.7 |
| `yt-dlp/yt-dlp` | 42.4 | 28.5 | 13.9 |
| `omni-us/jsonargparse` | 42.3 | 21.0 | 21.3 |
| `mwaskom/seaborn` | 42.2 | 21.0 | 21.2 |
| `numba/numba` | 42.2 | 23.5 | 18.7 |
| `dwavesystems/dwave-cloud-client` | 41.3 | 19.2 | 22.1 |
| `frictionlessdata/frictionless-py` | 41.3 | 20.3 | 21.0 |
| `stfc/PSyclone` | 40.6 | 19.9 | 20.7 |
| `mkdocs/mkdocs` | 40.5 | 21.9 | 18.6 |
| `fitbenchmarking/fitbenchmarking` | 40.4 | 16.2 | 24.2 |
| `python-pillow/Pillow` | 40.3 | 22.3 | 18.0 |
| `bridgecrewio/checkov` | 40.1 | 21.5 | 18.6 |
| `sanic-org/sanic` | 40.0 | 23.2 | 16.8 |
| `ethereum/web3.py` | 39.9 | 22.7 | 17.2 |
| `getsentry/responses` | 39.8 | 19.9 | 19.9 |
| `hylang/hy` | 39.5 | 20.4 | 19.1 |
| `cekit/cekit` | 39.4 | 20.8 | 18.6 |
| `pydata/xarray` | 38.5 | 21.7 | 16.8 |
| **All 260 questions** | **41.62** | **21.87** | **19.75** |

### Where the marks were lost

| Marks lost, of 13,000 | With evidence | No evidence |
|---|---|---|
| False or invented claims | 430 | 4,110 |
| Content of the reference that is absent | 847 | 2,232 |
| Form: length, noise, off-topic parts, hedging | 902 | 972 |
| **All** | **2,179** | **7,314** |

With evidence, the writer's own share (false claims and form) is 1,332 marks; 847 are content
that did not reach the answer.

## How the answers were marked

The marks are a model's, not a person's and not the benchmark's own judge.

1. **The sheet** is the benchmark's five marks, each from 1 to 10: correct, complete, relevant,
   clear, reasoning. The score is their sum. The wording the graders worked from is in
   `GRADER_INSTRUCTIONS.md`.
2. **One grader per repository**, each started fresh: Claude Opus 5.6 (`claude-opus-5-6`). The
   task each was given is in `grader_task.md`.
3. **Blind to the run.** For each question the two answers were given as A and B in an order
   drawn per question (`tools/prep_blind.py`), and the line with the run's figures was removed.
   What each grader saw is `grading/<repository>/answers_blind.md`; which run was A is in
   `key.json` beside it.
4. **Nothing from memory.** Each grader first fetched the repository at the benchmark's commit
   and had to look up every claim it judged in that source. A claim counts as wrong only with its
   proof: the file and line, or the search that finds nothing. The proofs are in each
   `marks.json` and, all together, in `marks_all.json`.
5. **The reference can be wrong.** Where a reference answer contradicts the source at the
   commit, correctness was marked on the source and the contradiction was noted. The graders noted
   91 such places. Completeness is still marked against the reference.
6. **Adding up** is `tools/aggregate.py`: it checks that each grader's repository is at the
   benchmark's commit, that all 10 questions have five whole marks from 1 to 10, and that the lost
   marks add up, then un-blinds and sums.

### Checks on the graders

- **A second marker on sphinx.** Before the other 25 repositories were marked, the 20 sphinx
  answers were also marked by another model (Claude Fable 5.2, in the working session, not
  blind), with the same source checks. Means of 50: 44.9 and 28.0 from that marker, 43.8 and 26.7
  from the Opus grader. Per answer they differ by 1.5 points on average, 4 at most
  (`calibration/sphinx_second_marker.json`). The totals above use the Opus grader for all 26.
- **The proofs.** Of the 857 wrong claims whose proof names a file and a line, 842 point at a file
  and line that exist in the fetched repository; the other 15 give a file name without its folder.
  16 findings were read against the source by the session's model; all 16 hold.

## Limits

1. **These marks do not compare with other figures.** The benchmark marks with OpenAI
   `gpt-5-2025-08-07` against the reference alone. Here another model marked, and it also checked
   the source. The published figures (40.67 for Claude Sonnet 4.5 with the benchmark's agent,
   27.69 for the same model answering directly) and our own run of 6 and 7 December (43.85, Jev
   as judge, another marker) are other measurements. What this folder supports is the comparison
   of its two runs with each other.
2. **The blinding hides the labels, not the content.** An answer that says it was shown no code
   gives itself away.
3. **The graders did not treat one case alike.** An answer that declines to answer got 5 for
   correctness from some graders and 10 from others. It concerns a few answers, up to 5 points
   each.
4. **One judge, one writer, one run each.** No second run to measure the spread between runs.
   Jev, the engine's usual judge, was not run on this code.
5. **"Claims checked" are the graders' own tallies** and are approximate. The counts of wrong
   claims are exact: one entry each, with its proof.
6. **The graders skipped one instruction**: they wrote their marks file once at the end, not after
   each question. It does not touch the marks.

## Cost of the marking

26 graders, about 5.35 million tokens in all, 2 to 3.5 minutes each.

## What is in this folder

| Path | What it is |
|---|---|
| `runs/pplx-flash-v13/` | Run 1: per repository, the questions, reference answers and our answers; `summary.json` |
| `runs/no-evidence/` | Run 2, the same |
| `grading/<repository>/answers_blind.md` | What the grader saw |
| `grading/<repository>/marks.json` | What the grader wrote: marks, wrong claims with proof, notes |
| `grading/<repository>/key.json` | Which run was shown as A and as B |
| `marks_all.json` | All 520 answers' marks in one file, un-blinded |
| `per_repository.csv` | The table by repository |
| `GRADER_INSTRUCTIONS.md`, `grader_task.md` | The sheet, the rules and the task |
| `tools/` | The runner, the blinding and the adding-up, as they were used |
| `calibration/` | The second marker's sphinx marks |

The fetched repositories are not included. Each is public; the commit is on the first line of
every sheet.
