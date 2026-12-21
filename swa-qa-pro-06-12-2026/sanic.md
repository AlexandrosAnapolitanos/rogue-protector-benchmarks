# SWE-QA-Pro: sanic-org/sanic

Run of 6 December 2026 on the rogue-protector QA.

## What was measured

- Benchmark: SWE-QA-Pro (`TIGER-Lab/SWE-QA-Pro-Bench`), 260 questions on 26 repositories.
- This file: the 10 questions of `sanic-org/sanic` at commit
  `57d44f263fa84bd5cd6f77b5565825640d85b1e2` (634 files, 311 of them Python).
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

About 150 concrete claims across the ten answers were checked in the source at the benchmark
commit: quoted code, class and function names, line numbers, test names, constants. Long answers
were not checked sentence by sentence; the claims that carry the answer were, plus a sample of the rest.

Found: 2 wrong facts and 2 unsupported steps of reasoning.

| Q | What | Kind |
|---|---|---|
| 2 | Places the `InterruptedError` handling in "`monitor` (line 89 region)"; it is at line 296 | wrong line |
| 4 | `HttpProtocol.quic_event_received`; the method is in `Http3Protocol`, a second class in the same file | wrong class name |
| 8 | "`_sync_states` can find no entry because the restart has not yet written it"; a restart never removes the entry and `set_state` writes to it at once | unsupported |
| 8 | A process can "transiently" look dead after the new one has started | unsupported |

## Settings

Semble 0.8.0 with one query (the question as asked); code, docs and config searched (461 files,
5,363 chunks); 40 places per round; seed line at Jev score 1.9; go on until 5 seeds or 480 places;
the fill-up: when the search ends under 5 seeds, the best-scored places under the line are taken as
seeds, best first, up to 5, no lower than 1.0 (`JEV_MIN_SCORE_LOW=1`); chains of 2 hops with triage;
writer DeepSeek v4.1 flash through OpenRouter.

## Result

**43.8 of 50** (438 of 500).

| Q | Correct | Complete | Relevant | Clear | Reasoning | Score | Seeds over the line | Seeds added |
|---|---|---|---|---|---|---|---|---|
| 1 | 10 | 9 | 9 | 7 | 10 | 45 | 11 | – |
| 2 | 9 | 9 | 9 | 9 | 10 | 46 | 5 | – |
| 3 | 10 | 7 | 8 | 7 | 8 | 40 | 0 | 5 |
| 4 | 9 | 10 | 10 | 8 | 10 | 47 | 7 | – |
| 5 | 10 | 8 | 9 | 8 | 9 | 44 | 1 | 4 |
| 6 | 10 | 9 | 10 | 9 | 10 | 48 | 4 | 1 |
| 7 | 10 | 9 | 10 | 9 | 9 | 47 | 5 | – |
| 8 | 8 | 9 | 9 | 7 | 8 | 41 | 10 | – |
| 9 | 10 | 7 | 7 | 8 | 9 | 41 | 1 | 4 |
| 10 | 9 | 6 | 9 | 8 | 7 | 39 | 1 | 4 |
| **Mean** | **9.5** | **8.3** | **9.0** | **8.0** | **9.0** | **43.8** | | |

No answer was written without evidence. All ten are presentable.

## What the fill-up did here

Five questions ended the search under 5 seeds.

| Q | Seeds over the line | Seeds added (score, place, rank) | Left just outside (score) |
|---|---|---|---|
| 3 | none | 1.52 `worker/serve.py`, whole-file piece (126); 1.47 `SanicProtocol.close` (163); 1.46 `HttpProtocol` (109); 1.41 `worker_serve` (73); 1.39 `HttpProtocol.close` (113) | 1.34 `HttpProtocolMixin`; **1.20 `check_timeouts`** |
| 5 | `authentication.md` | 1.57 `register_middleware` (38); 1.54 `_run_request_middleware` (57); 1.50 `register_named_middleware` (19); 1.46 `Request.token` (24) | 1.31 `MiddlewareMixin`; **1.30 `finalize_middleware`** |
| 6 | `http1_request_header`, `Http`, `_quoted`, `request_line` | 1.87 `Http.http1` (83) | – |
| 9 | `BasePage.css` | **1.79 `guide/public/assets/style.css` (4)**; 1.34 `guide/style/menu.scss` (20); 1.27 `BaseRenderer` in the guide (64); 1.27 `_extract_style` (195) | 1.18 `BasePage.style`; 1.10 `BasePage`; 0.99 `DirectoryPage`; 0.97 `ErrorPage`; **0.88 `DirectoryPage.css`; 0.87 `ErrorPage.css`** |
| 10 | `mixins/static.py`, whole-file piece | 1.67 `StaticHandleMixin` (9); 1.50 `StaticMixin` (1); 1.43 `_register_static` (21); 1.38 `_static_request_handler` (106) | 0.89 `BaseSanic`; 0.78 `BaseMixin`; **0.31 the `Sanic` class** |

In bold: the places the reference answer is built on that were not taken.

- **Q3** had no seed over the line. The answer reaches the reference's conclusion (the manager
  handles processes, each worker handles its own timeouts) but cannot say how the timeouts are
  enforced: `check_timeouts` scored 1.20, below the five that were taken.
- **Q10**: the answer to "how are the two mixins related" is in two class lines elsewhere
  (`class Sanic(…, StaticHandleMixin, BaseSanic, …)` and `class BaseSanic(…, StaticMixin, …)`). Both
  were offered in the first 25 places and scored 0.31 and 0.89. All five seeds are inside
  `static.py`, and the chain added nothing.
- **Q9, harm from the fill-up.** The place taken at 1.79 is the compiled style sheet of the
  documentation site: 490,903 characters. The writer was sent 160,921 tokens for this one question
  and spent a third of the answer on a framework it then calls unrelated. The two style sheets that
  the reference cites, in the same folder as the seed, scored 0.87 and 0.88.

## Cost and time

| Q | Seeds | Places scored | Bodies to the writer | Writer input (tokens) | Total time | Jev cost |
|---|---|---|---|---|---|---|
| 1 | 11 | 80 | 46 | 30,094 | 20.2 s | $0.028 |
| 2 | 5 | 240 | 13 | 8,328 | 12.4 s | $0.016 |
| 3 | 5 | 480 | 8 | 9,299 | 18.2 s | $0.029 |
| 4 | 7 | 40 | 28 | 21,947 | 11.6 s | $0.020 |
| 5 | 5 | 480 | 8 | 7,243 | 14.6 s | $0.029 |
| 6 | 5 | 480 | 6 | 3,322 | 13.7 s | $0.023 |
| 7 | 5 | 40 | 10 | 5,079 | 6.9 s | $0.016 |
| 8 | 10 | 80 | 43 | 16,475 | 17.2 s | $0.010 |
| 9 | 5 | 480 | 15 | 160,921 | 25.4 s | $0.048 |
| 10 | 5 | 480 | 5 | 3,005 | 11.9 s | $0.027 |
| **Sum** | 63 | 2,880 | | 265,713 | **152.1 s** | **$0.246** |
| **Mean** | | 288 | | 26,571 | **15.2 s** | **$0.025** |

Q9 alone is 61% of the writer input. Without it the mean is 11,644 tokens a question.
Q1 includes the first index build and cut of the repository (index 1.00 s, cutting 1.22 s for 634 files).
The writer's own cost is not in these figures; it was not recorded.

## Where the 62 lost marks went

| Cause | Marks | What it is |
|---|---|---|
| Writer | 36 | Length and "(evidence N)" labels (Q1, Q4, Q8); long passages on what the evidence does not show (Q3); guesses presented as hazards (Q8: 9); one wrong class name, one wrong line |
| Judge (Jev) | 17 | The place that completes the answer scored under the five taken or under the floor: the `Sanic` class at 0.31 (Q10: 8), `check_timeouts` at 1.20 (Q3: 4), the two page style sheets at 0.87 (Q9: 3), `finalize_middleware` at 1.30 (Q5: 2) |
| Fill-up | 4 | Q9: a 490,903-character compiled file taken as a seed |
| Search (Semble) | 4 | The import fallbacks (Q7), `connection_made` (Q6), small items in Q2 |
| Chain | 1 | The order inside `WorkerManager.run` (Q1) |

## Where the seeds sat in Semble's ranking

| Q | Places scored | Ranks of the seeds over the line | Ranks of the seeds added | Leads added by the chain |
|---|---|---|---|---|
| 1 | 80 | 1, 3, 11, 40, 42, 45, 48, 49, 52, 54, 64 | – | 35 |
| 2 | 240 | 3, 6, 77, 197, 221 | – | 8 |
| 3 | 480 | none | 73, 109, 113, 126, 163 | 3 |
| 4 | 40 | 7, 10, 20, 21, 25, 37, 39 | – | 21 |
| 5 | 480 | 1 | 19, 24, 38, 57 | 3 |
| 6 | 480 | 5, 8, 57, 104 | 83 | 1 |
| 7 | 40 | 1, 2, 3, 4, 10 | – | 5 |
| 8 | 80 | 2, 4, 23, 24, 42, 46, 62, 67, 75, 79 | – | 33 |
| 9 | 480 | 10 | 4, 20, 64, 195 | 10 |
| 10 | 480 | 17 | 1, 9, 21, 106 | 0 |

- Of the 45 seeds over the line, 27 sat in the first 40 places.
- Five of the 45 are whole-file pieces of files that are also present as their own classes and
  functions (`runners.py` twice, `startup.py`, `static.py`, and `serve.py` among the added ones).
  In Q10 the whole-file piece of `static.py` was the only place over the line.

## Observations

1. **The fill-up takes the best-scored places whatever their size.** One compiled style sheet cost
   more writer input than the other nine questions together (Q9).
2. **The missing piece was offered and scored low, four times** (Q3, Q5, Q9, Q10). In each case the
   place the reference is built on was among the scored places, between 0.31 and 1.34.
3. **A class is scored on its own body, not on who inherits from it.** Q10 asks how two mixins
   relate; the two class lines that answer it scored 0.31 and 0.89. This is the same gap as sphinx
   Q8 and numba Q3, seen here at the judge and not at the chain.
4. **Two answers are more exact than the reference.** Q1: the reference says the server events go
   through `trigger_events`; they go through `Sanic._server_event`, and `trigger_events` serves only
   the main-process events. Q8: the reference describes the restart and the state check as running
   at the same time; the restart is called from inside the monitor loop.
5. **Q8 shows the writer over-reaching on a "why" question.** Asked why a race exists, it lists
   seven hazards in 2,877 tokens. The code it quotes is right; two of the steps that link the
   hazards are not supported by that code.

## Eight repositories, all with the fill-up

| | sphinx | numba | pennylane | yt-dlp | checkov | frictionless-py | web3.py | sanic |
|---|---|---|---|---|---|---|---|---|
| Mean score | 45.3 | 44.8 | 45.5 | 45.8 | 38.9 | 45.6 | 42.8 | 43.8 |
| Questions with no seed over the line | 0 | 0 | 2 | 0 | 4 | 2 | 4 | 1 |
| Mean time | 14.5 s | 16.1 s | 14.5 s | 14.8 s | 11.4 s | 13.7 s | 12.6 s | 15.2 s |
| Mean Jev cost | $0.069 | $0.043 | $0.030 | $0.037 | $0.0125 | $0.022 | $0.024 | $0.025 |
| Mean writer input | 13,585 tokens | 42,455 tokens | 19,449 tokens | 28,208 tokens | 5,971 tokens | 10,817 tokens | 15,071 tokens | 26,571 tokens |

The yt-dlp time, cost and input figures are from its first run; only its Q8 was rerun with the fill-up.

Eighty questions, eight repositories, with the fill-up: 3,525 of 4,000, a mean of **44.1**.

| | Questions | Score | Mean |
|---|---|---|---|
| With at least one seed over the line | 67 | 3,028 of 3,350 | 45.2 |
| With no seed over the line (fill-up only) | 13 | 497 of 650 | 38.2 |