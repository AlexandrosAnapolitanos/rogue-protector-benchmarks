# SWE-QA-Pro: ethereum/web3.py

Run of 6 December 2026 on the rogue-protector QA.

## What was measured

- Benchmark: SWE-QA-Pro (`TIGER-Lab/SWE-QA-Pro-Bench`), 260 questions on 26 repositories.
- This file: the 10 questions of `ethereum/web3.py` at commit
  `305b3c30812f516dce33537ec054a9c6c64a3603` (551 files, 410 of them Python).
- Marking sheet: the benchmark's own. Five marks from 1 to 10 against the reference answer
  (correctness, completeness, relevance, clarity, reasoning), summed to a score out of 50.
- Each question was asked once, with the fill-up on from the start.

## Two limits on these figures

1. **The judge is not the benchmark's judge.** The benchmark marks with OpenAI `gpt-5-2025-08-07`.
   These answers were marked by Claude, using the same sheet, and the concrete claims of every answer
   were checked in the source at the benchmark commit.
2. **10 questions of 260, one repository of 26.** The published figure for the whole benchmark
   (40.67, Claude Sonnet 4.5 with the benchmark's agent) is not the same measurement.

## Settings

Semble 0.8.0 with one query (the question as asked); code, docs and config searched (504 files,
5,044 chunks); 40 places per round; seed line at Jev score 1.9; go on until 5 seeds or 480 places;
the fill-up: when the search ends under 5 seeds, the best-scored places under the line are taken as
seeds, best first, up to 5, no lower than 1.0 (`JEV_MIN_SCORE_LOW=1`); chains of 2 hops with triage;
writer DeepSeek v4.1 flash through OpenRouter.

## Result

**42.8 of 50** (428 of 500). False claims about the code in the ten answers: 0.

| Q | Correct | Complete | Relevant | Clear | Reasoning | Score | Seeds over the line | Seeds added |
|---|---|---|---|---|---|---|---|---|
| 1 | 10 | 10 | 9 | 8 | 10 | 47 | 7 | – |
| 2 | 9 | 5 | 8 | 8 | 7 | 37 | 0 | 5 |
| 3 | 10 | 9 | 10 | 8 | 10 | 47 | 5 | – |
| 4 | 10 | 8 | 9 | 8 | 9 | 44 | 6 | – |
| 5 | 10 | 10 | 9 | 8 | 10 | 47 | 9 | – |
| 6 | 9 | 7 | 9 | 8 | 9 | 42 | 5 | – |
| 7 | 10 | 6 | 8 | 8 | 7 | 39 | 0 | 1 |
| 8 | 10 | 7 | 9 | 8 | 8 | 42 | 0 | 5 |
| 9 | 10 | 8 | 9 | 8 | 9 | 44 | 4 | 1 |
| 10 | 9 | 7 | 8 | 8 | 7 | 39 | 0 | 5 |
| **Mean** | **9.7** | **7.7** | **8.8** | **8.0** | **8.6** | **42.8** | | |

- The six questions with seeds over the line: mean 45.2 (271 of 300).
- The four with none (Q2, Q7, Q8, Q10): mean 39.3 (157 of 200). All four answers are built from
  fill-up seeds; none invents anything.

## The four questions with no seed over the line

What was taken as seeds, and what was left just outside.

**Q2** (EIP-712 typed data signing; the reference's point is that the real implementation is
`eth_account`, reached through `w3.eth.account`)

| Taken (score, rank in Semble's order) | Left out (score) |
|---|---|
| 1.72 `_utils/abi.py`, whole-file piece (232) | 1.27 and 1.25 `test_eth_sign_typed_data` (two tests) |
| 1.69 `abi_sub_tree` (146) | 1.18 `test_invalid_eth_sign_typed_data` (two tests) |
| 1.59 `abi_data_tree` (301) | 1.18 the `eth_signTypedData` endpoint constant |
| 1.53 `AsyncEth._sign_typed_data` (102) | 0.82 `docs/web3.eth.rst` |
| 1.53 `Eth.sign_typed_data` (178) | |

Three of the five seeds are generic ABI helpers, beside the question. The tests, which the reference
cites for the `EIP712Domain` structure, scored lower than those helpers.

**Q7** (why lower bounds for core dependencies and exact pins for tools)

| Taken | Left out |
|---|---|
| 1.83 `setup.py`, whole file (3) | 0.73 `tox.ini` |

Only one place in 480 reached 1.0. The release notes, where the reference finds the licence reason
for `lru-dict`, were not offered at 0.6 or more.

**Q8** (where the 'AF_UNIX path too long' check is; the reference says it is not in web3.py)

| Taken | Left out |
|---|---|
| 1.88 `providers/ipc.py`, whole-file piece (114) | 1.13 `PersistantSocket` |
| 1.52 `get_ipc_socket` (4) | 1.08 `PersistantSocket.__enter__` |
| 1.24 `IPCProvider._open` (32) | 1.04 `get_default_ipc_path` |
| 1.23 `get_dev_ipc_path` (7) | 1.02 `IPCProvider.make_request` |
| 1.19 `IPCProvider` (8) | 1.01 `load_provider_from_uri` in `auto.py` |

The answer agrees with the reference: no check in the code, the error comes from the operating
system at `sock.connect`.

**Q10** (where credentials meet the retry middleware)

| Taken | Left out |
|---|---|
| 1.54 `HTTPProvider` (11) | 1.35 and 1.28 the two `_middlewares` lines |
| 1.52 `AsyncHTTPProvider` (64) | 1.20 `http_retry_request_middleware` |
| 1.52 `async_rpc.py`, whole-file piece (140) | 1.15 `check_if_retry_on_failure` |
| 1.50 `combine_middlewares` (235) | 1.10 `async_http_retry_request_middleware` |
| 1.45 `async_combine_middlewares` (314) | 1.02 `exception_retry_middleware` |

The retry code is what answers the question: it calls `make_request` again on each try, so the
credentials go out again. It sat in sixth to tenth position under the line. The answer says the
retry code was "not read" and calls the result "no integration point".

**What the four have in common**

- In three of the four, one of the five seeds is a **whole-file piece** of a file that is also
  present as separate classes and functions (`abi.py`, `ipc.py`, `async_rpc.py`). It takes a place
  and adds little: its content is the imports and the names.
- In Q2 and Q10 the places that would have completed the answer scored 1.0 to 1.35, just below the
  five that were taken.

## Cost and time

| Q | Seeds | Places scored | Bodies to the writer | Writer input (tokens) | Total time | Jev cost |
|---|---|---|---|---|---|---|
| 1 | 7 | 80 | 40 | 39,860 | 18.7 s | $0.035 |
| 2 | 5 | 480 | 5 | 2,681 | 12.8 s | $0.028 |
| 3 | 5 | 40 | 51 | 34,058 | 10.5 s | $0.031 |
| 4 | 6 | 80 | 38 | 21,711 | 9.6 s | $0.021 |
| 5 | 9 | 40 | 45 | 22,600 | 10.9 s | $0.009 |
| 6 | 5 | 120 | 17 | 9,126 | 10.2 s | $0.010 |
| 7 | 1 | 480 | 2 | 1,778 | 12.8 s | $0.031 |
| 8 | 5 | 480 | 5 | 2,238 | 11.5 s | $0.022 |
| 9 | 5 | 480 | 13 | 6,288 | 14.4 s | $0.023 |
| 10 | 5 | 480 | 21 | 10,369 | 14.5 s | $0.028 |
| **Sum** | 53 | 2,760 | | 150,709 | **125.9 s** | **$0.238** |
| **Mean** | | 276 | | 15,071 | **12.6 s** | **$0.024** |

Q1 includes the first index build and cut of the repository (index 1.56 s, cutting 1.12 s for 552 files).
The writer's own cost is not in these figures; it was not recorded.

## Where the 72 lost marks went

| Cause | Marks | What it is |
|---|---|---|
| Writer | 35 | Length and "(evidence N)" labels; denying or declining a "why" where the reference answers (Q6, Q7); "no integration point" where the evidence shows one (Q10); "insufficient to confirm" on a correct answer (Q8) |
| Search (Semble) | 15 | `w3.eth.account` (Q2); the release notes (Q7); `AutoProvider` (Q6); the `AsyncWeb3` class (Q9); the test fixture (Q4); the `Web3` class (Q3) |
| Judge (Jev) | 14 | Generic ABI helpers scored above the typed-data tests and docs (Q2: 6); the retry middleware scored under the five taken (Q10: 5); `tox.ini` at 0.73 (Q7: 3) |
| Chain | 8 | `ipc.py` "reached but not read" (Q4: 3); where the socket error is caught (Q8: 4); `AutoProvider` (Q6: 1) |

## Where the seeds sat in Semble's ranking

| Q | Places scored | Ranks of the seeds over the line | Ranks of the seeds added | Leads added by the chain |
|---|---|---|---|---|
| 1 | 80 | 1, 4, 12, 13, 41, 46, 71 | – | 33 |
| 2 | 480 | none | 102, 146, 178, 232, 301 | 0 |
| 3 | 40 | 5, 6, 11, 24, 37 | – | 46 |
| 4 | 80 | 43, 46, 47, 56, 71, 73 | – | 32 |
| 5 | 40 | 1, 2, 4, 5, 10, 14, 15, 17, 27 | – | 36 |
| 6 | 120 | 23, 35, 40, 47, 115 | – | 12 |
| 7 | 480 | none | 3 | 1 |
| 8 | 480 | none | 4, 7, 8, 32, 114 | 0 |
| 9 | 480 | 17, 49, 80, 401 | 442 | 8 |
| 10 | 480 | none | 11, 64, 140, 235, 314 | 16 |

- Of the 36 seeds over the line, 22 sat in the first 40 places.
- With weak seeds the chain opens little: 0, 1, 0 and 16 leads on the four questions with no seed
  over the line, against 12 to 46 on the six others.

## Observations

1. **Four of ten questions had no seed over the line**, the highest share of the seven
   repositories. Before the fill-up, each would have been written from nothing.
2. **The fill-up gives an honest partial answer, not a full one.** The four average 39.3. What each
   lacks is a second file that scored between 1.0 and 1.35.
3. **Whole-file pieces take fill-up places.** See the three cases above. The same was seen on numba
   (Q3, Q10), checkov (Q5), pennylane (Q5) and frictionless-py (Q7).
4. **"Why" questions are declined or denied.** Q6 opens by saying the evidence does not show a
   bottleneck in the pipeline, then lists two real ones. Q7 reads `setup.py` correctly and says the
   reason is not documented. The reference answers both.
5. **Two "ghost" questions were answered correctly.** Q8 (the path check is not in the code) and
   the premise of Q7 (there are no upper bounds on the core dependencies). In both the reference
   agrees.

## Seven repositories, all with the fill-up

| | sphinx | numba | pennylane | yt-dlp | checkov | frictionless-py | web3.py |
|---|---|---|---|---|---|---|---|
| Mean score | 45.3 | 44.8 | 45.5 | 45.8 | 38.9 | 45.6 | 42.8 |
| Questions with no seed over the line | 0 | 0 | 2 | 0 | 4 | 2 | 4 |
| Mean time | 14.5 s | 16.1 s | 14.5 s | 14.8 s | 11.4 s | 13.7 s | 12.6 s |
| Mean Jev cost | $0.069 | $0.043 | $0.030 | $0.037 | $0.0125 | $0.022 | $0.024 |
| Mean writer input | 13,585 tokens | 42,455 tokens | 19,449 tokens | 28,208 tokens | 5,971 tokens | 10,817 tokens | 15,071 tokens |

The yt-dlp time, cost and input figures are from its first run; only its Q8 was rerun with the fill-up.

Seventy questions, seven repositories, with the fill-up: 3,087 of 3,500, a mean of **44.1**.

| | Questions | Score | Mean |
|---|---|---|---|
| With at least one seed over the line | 58 | 2,630 of 2,900 | 45.3 |
| With no seed over the line (fill-up only) | 12 | 457 of 600 | 38.1 |