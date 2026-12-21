# SWE-QA-Pro: docker/docker-py

Run of 6 December 2026 on the rogue-protector QA.

## What was measured

- Benchmark: SWE-QA-Pro (`TIGER-Lab/SWE-QA-Pro-Bench`), 260 questions on 26 repositories.
- This file: the 10 questions of `docker/docker-py` at commit
  `b2a18d7209f827d83cc33acb80aa31bf404ffd4b` (200 files, 138 of them Python).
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

About 160 concrete claims across the ten answers were checked in the source at the benchmark
commit: quoted code, class and function names, line numbers, error texts, constants, test names,
two sentences quoted from the docs. Long answers were not checked sentence by sentence; the claims
that carry the answer were, plus a sample of the rest.

Found: no wrong fact. Three unsupported steps of reasoning, all in Q10.

| Q | What | Kind |
|---|---|---|
| 10 | "concurrent streams touching the same underlying socket can race on `settimeout`"; nothing in the code shows two streams sharing a socket | unsupported |
| 10 | The response is "never unpinned", so memory grows with closed streams; the code sets `sock._response`, the rest is a guess | unsupported |
| 10 | Transient `OSError`s "silently end streams" under load and "trigger cleanup more often" | unsupported |

## Settings

Semble 0.8.0 with one query (the question as asked); code, docs and config searched (161 files,
1,938 chunks); 40 places per round; seed line at Jev score 1.9; go on until 5 seeds or 480 places;
the fill-up: when the search ends under 5 seeds, the best-scored places under the line are taken as
seeds, best first, up to 5, no lower than 1.0 (`JEV_MIN_SCORE_LOW=1`); chains of 2 hops with triage;
writer DeepSeek v4.1 flash through OpenRouter.

## Result

**45.0 of 50** (450 of 500).

| Q | Correct | Complete | Relevant | Clear | Reasoning | Score | Seeds over the line | Seeds added |
|---|---|---|---|---|---|---|---|---|
| 1 | 10 | 9 | 9 | 9 | 9 | 46 | 5 | – |
| 2 | 9 | 7 | 8 | 7 | 8 | 39 | 14 | – |
| 3 | 10 | 9 | 10 | 10 | 9 | 48 | 3 | 2 |
| 4 | 10 | 9 | 10 | 9 | 9 | 47 | 10 | – |
| 5 | 10 | 9 | 9 | 8 | 9 | 45 | 6 | – |
| 6 | 10 | 9 | 10 | 9 | 9 | 47 | 5 | – |
| 7 | 10 | 9 | 9 | 9 | 9 | 46 | 5 | – |
| 8 | 10 | 10 | 10 | 9 | 9 | 48 | 8 | – |
| 9 | 10 | 10 | 10 | 9 | 9 | 48 | 6 | – |
| 10 | 8 | 6 | 8 | 7 | 7 | 36 | 4 | 1 |
| **Mean** | **9.7** | **8.7** | **9.3** | **8.6** | **8.7** | **45.0** | | |

No answer was written without evidence. Nine are presentable (Q2 with a gap). Q10 is half
presentable: the code it shows is right, three of its conclusions are guesses.

## What the fill-up did here

Two questions ended the search under 5 seeds. Every question had at least 3 seeds over the line.

| Q | Seeds over the line | Seeds added (score, place, rank) | Left just outside (score) |
|---|---|---|---|
| 3 | `DEFAULT_NUM_POOLS_SSH`, `APIClient.__init__`, `APIClient` | 1.82 `DEFAULT_NUM_POOLS` (3); 1.80 `SSHConnectionPool.__init__` (25) | 1.70 `api/client.py`, whole-file piece; 1.66 `SSHHTTPAdapter`; 1.60 `docs/change-log.md`; **1.57 `SSHHTTPAdapter.__init__`** |
| 10 | `CancellableStream.close`, `CancellableStream`, `_get_raw_response_socket`, `attach` | 1.88 `_stream_helper` (207) | 1.86 `_stream_raw_result`; 1.86 `_read_from_socket`; 1.82 `SSHSocket`; 1.57 `APIClient` |

In bold: the places the reference answer is built on that were not taken.

- **Q3**: the three seeds over the line already hold the whole answer. The added `DEFAULT_NUM_POOLS`
  gives the other constant (25). Score 48.
- **Q10**: the added seed is the 1-byte read loop the answer quotes. The file the reference starts
  from, `transport/basehttpadapter.py`, was not among the 480 places scored.

## Cost and time

| Q | Seeds | Places scored | Bodies to the writer | Writer input (tokens) | Total time | Jev cost |
|---|---|---|---|---|---|---|
| 1 | 5 | 80 | 24 | 12,854 | 10.4 s | $0.0096 |
| 2 | 14 | 40 | 37 | 18,394 | 8.0 s | $0.0168 |
| 3 | 5 | 480 | 5 | 4,067 | 11.0 s | $0.0193 |
| 4 | 10 | 40 | 24 | 8,954 | 5.9 s | $0.0061 |
| 5 | 6 | 40 | 26 | 14,001 | 8.5 s | $0.0111 |
| 6 | 5 | 40 | 6 | 6,543 | 8.2 s | $0.0078 |
| 7 | 5 | 40 | 19 | 12,686 | 7.0 s | $0.0106 |
| 8 | 8 | 40 | 17 | 11,658 | 6.6 s | $0.0109 |
| 9 | 6 | 80 | 9 | 7,748 | 8.4 s | $0.0088 |
| 10 | 5 | 480 | 17 | 7,863 | 16.0 s | $0.0211 |
| **Sum** | 69 | 1,360 | 184 | 104,768 | **90.0 s** | **$0.122** |
| **Mean** | | 136 | | 10,477 | **9.0 s** | **$0.012** |

The fastest and cheapest repository so far: eight questions had their 5 seeds within 80 places.
Q1 includes the first index build and cut of the repository (index 0.58 s, cutting 0.42 s for 200 files).
The writer's own cost is not in these figures; it was not recorded. The writer wrote 15,806 tokens in all.

## Where the 50 lost marks went

| Cause | Marks | What it is |
|---|---|---|
| Writer | 29 | Q10: eight points where the reference has three, three of them guesses (6); Q2: "(evidence N)" on almost every line, and `Swarm.__init__` shown as the model layer for a question about containers (5); Q7: 1,953 tokens (4); Q5: labels, and no word that `APIClient` is a `requests.Session` (3); paragraphs on what was not read and small items in Q1, Q3, Q4, Q6, Q8, Q9 (11) |
| Search (Semble) | 8 | Q10: `transport/basehttpadapter.py` (`close` clears the pools) was not among the 480 places scored |
| Chain | 7 | `version_gte` and `InvalidVersion` (Q1: 2); the OS credential stores in `credentials/constants.py` (Q4: 2); `SSHSocket` with `docker system dial-stdio` (Q5: 2); `BaseHTTPAdapter` (Q6: 1) |
| Judge (Jev) | 6 | Q2: `ContainerCollection.run`, where the container model catches `ImageNotFound` and raises `ContainerError`, was reached at hop 1 with keep 0.48. The line is 0.5, so it was not given to the writer |

## Where the seeds sat in Semble's ranking

| Q | Places scored | Ranks of the seeds over the line | Ranks of the seeds added | Leads added by the chain |
|---|---|---|---|---|
| 1 | 80 | 3, 18, 29, 43, 78 | – | 19 |
| 2 | 40 | 2, 4, 6, 8, 9, 10, 11, 13, 15, 18, 19, 23, 26, 27 | – | 23 |
| 3 | 480 | 4, 9, 10 | 3, 25 | 0 |
| 4 | 40 | 1, 2, 4, 13, 17, 18, 19, 28, 29, 38 | – | 14 |
| 5 | 40 | 1, 5, 7, 8, 30, 39 | – | 20 |
| 6 | 40 | 2, 3, 4, 5, 7 | – | 1 |
| 7 | 40 | 1, 10, 15, 17, 28 | – | 14 |
| 8 | 40 | 2, 9, 10, 12, 17, 18, 34, 35 | – | 9 |
| 9 | 80 | 1, 6, 7, 19, 42, 45 | – | 3 |
| 10 | 480 | 2, 206, 208, 213 | 207 | 12 |

- Of the 66 seeds over the line, 58 sat in the first 40 places.
- No seed is a whole-file piece.

## Observations

1. **Small, well-named code is where the method is strongest.** The questions name things that
   exist under those names (`AuthConfig`, `parse_host`, the adapters). Semble put the answer in the
   first 40 places for eight of ten questions, and no answer has a wrong fact.
2. **The 0.5 line for helpers cost the one real gap.** Q2 asks where errors reach the container
   model. `run` was found by the chain and scored keep 0.48. The writer then listed it as "reached
   but not read" and used the Swarm model instead. Same as web3.py Q10 (keep 0.49).
3. **The docs helped when they were a small file.** Q7's reason is two sentences in `docs/api.rst`
   (16 lines of text before the directives). It came in through the chain and the answer quotes it.
   Compare xarray Q5, where the reason was two lines in a 151,477-character file.
4. **"Why does X fail to scale" invites guesses.** Q10 is the only answer with unsupported steps.
   The writer was given no failure to explain, so it listed every blocking call it could see. Same
   as sanic Q8 and xarray Q9, in the other direction: there it refused, here it over-reached.
5. **Two answers are fuller than the reference.** Q5 adds the two urllib3 workarounds with their
   comments (`select()` on a named pipe, `fileno()` on an SSH channel). Q9 gives every validation
   step of `parse_host`.

## Eleven repositories, all with the fill-up

| | sphinx | numba | pennylane | yt-dlp | checkov | frictionless-py | web3.py | sanic | seaborn | xarray | docker-py |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Mean score | 45.3 | 44.8 | 45.5 | 45.8 | 38.9 | 45.6 | 42.8 | 43.8 | 43.2 | 42.9 | 45.0 |
| Questions with no seed over the line | 0 | 0 | 2 | 0 | 4 | 2 | 4 | 1 | 2 | 1 | 0 |
| Mean time | 14.5 s | 16.1 s | 14.5 s | 14.8 s | 11.4 s | 13.7 s | 12.6 s | 15.2 s | 13.1 s | 12.4 s | 9.0 s |
| Mean Jev cost | $0.069 | $0.043 | $0.030 | $0.037 | $0.0125 | $0.022 | $0.024 | $0.025 | $0.016 | $0.025 | $0.012 |
| Mean writer input | 13,585 tokens | 42,455 tokens | 19,449 tokens | 28,208 tokens | 5,971 tokens | 10,817 tokens | 15,071 tokens | 26,571 tokens | 8,933 tokens | 14,058 tokens | 10,477 tokens |

The yt-dlp time, cost and input figures are from its first run; only its Q8 was rerun with the fill-up.

One hundred and ten questions, eleven repositories, with the fill-up: 4,836 of 5,500, a mean of **44.0**.

| | Questions | Score | Mean |
|---|---|---|---|
| With at least one seed over the line | 94 | 4,225 of 4,700 | 44.9 |
| With no seed over the line (fill-up only) | 16 | 611 of 800 | 38.2 |