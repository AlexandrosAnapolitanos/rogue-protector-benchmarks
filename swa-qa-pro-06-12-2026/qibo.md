# SWE-QA-Pro: qiboteam/qibo

Run of 7 December 2026 on the rogue-protector QA.

## What was measured

- Benchmark: SWE-QA-Pro (`TIGER-Lab/SWE-QA-Pro-Bench`), 260 questions on 26 repositories.
- This file: the 10 questions of `qiboteam/qibo` at commit
  `2f98679c4a738d5a59de17eccd4712659d52a461` (606 files, 134 of them Python).
- Marking sheet: the benchmark's own. Five marks from 1 to 10 against the reference answer
  (correctness, completeness, relevance, clarity, reasoning), summed to a score out of 50.
- Each question was asked once. The change made after cekit Q10 (take places under the fill-up
  floor when there is no seed at all) was on; no question ended with 0 seeds, so it did not act.
  Q6 came closest: one place reached the floor (1.19).

## Two limits on these figures

1. **The judge is not the benchmark's judge.** The benchmark marks with OpenAI `gpt-5-2025-08-07`.
   These answers were marked by Claude, using the same sheet. The benchmark has no list of points an
   answer must contain: it is one free-text reference per question and a judge's five marks.
2. **10 questions of 260, one repository of 26.** The published figure for the whole benchmark
   (40.67, Claude Sonnet 4.5 with the benchmark's agent) is not the same measurement.

## How the claims were checked

About 170 concrete claims across the ten answers were checked in the source at the benchmark
commit: class declarations in `models/variational.py`, quoted code in `models/circuit.py`,
`gates/special.py`, `gates/measurements.py`, `backends/numpy.py`, `backends/tensorflow.py`,
`models/distcircuit.py`, `models/qft.py` and the classifier example, the `labels` table of
`Circuit.draw`, test names and their asserted values. Long answers were not checked sentence by
sentence; the claims that carry the answer were, plus a sample of the rest.

Found: 1 wrong fact and 1 slip.

| Q | What | Kind |
|---|---|---|
| 8 | Calls the sampling entry point "`State.samples` in `src/qibo/states.py`". The class in that file is `CircuitResult`; there is no `State` class | wrong fact |
| 10 | Opens with "does not reorder gates to reduce communication", then says further down that the remapping of the upper half of the qubits "is the 'order of gates optimized' the docstring refers to" | slip (contradicts itself) |

## Settings

Semble 0.8.0 with one query (the question as asked); code, docs and config searched (293 files,
2,612 chunks; the lean index holds 606 files and 2,237 pieces); 40 places per round; seed line at
Jev score 1.9; go on until 5 seeds or 480 places; the fill-up: when the search ends under 5 seeds,
the best-scored places under the line are taken as seeds, best first, up to 5, no lower than 1.0
(`JEV_MIN_SCORE_LOW=1`), and under 1.0 only when there is no seed at all; chains of 2 hops with
triage; writer DeepSeek v4.1 flash through OpenRouter.

## Result

| Q | Correctness | Completeness | Relevance | Clarity | Reasoning | Score | Seeds over the line | Seeds added |
|---|---|---|---|---|---|---|---|---|
| 1 | 10 | 10 | 9 | 9 | 10 | 48 | 2 | 3 |
| 2 | 10 | 8 | 8 | 7 | 9 | 42 | 5 | 0 |
| 3 | 10 | 10 | 9 | 8 | 10 | 47 | 6 | 0 |
| 4 | 10 | 9 | 8 | 8 | 10 | 45 | 4 | 1 |
| 5 | 10 | 8 | 9 | 8 | 9 | 44 | 1 | 1 |
| 6 | 9 | 6 | 6 | 8 | 7 | 36 | 0 | 1 |
| 7 | 10 | 9 | 9 | 8 | 10 | 46 | 11 | 0 |
| 8 | 9 | 7 | 8 | 9 | 8 | 41 | 5 | 0 |
| 9 | 10 | 10 | 9 | 9 | 10 | 48 | 2 | 3 |
| 10 | 9 | 9 | 8 | 7 | 8 | 41 | 2 | 3 |
| **Mean** | 9.7 | 8.6 | 8.3 | 8.1 | 9.1 | **43.8** | | |

Total: 438 of 500. All ten answers are presentable to an end user; Q6 is honest but half of it
describes a function that has nothing to do with the question.

## What the fill-up did here

Bold = a place the reference answer uses that was not taken.

| Q | Seeds over the line | Seeds added (score) | Left just outside |
|---|---|---|---|
| 1 | 2 | `QAOA` 1.39, `QAOA.minimize` 1.39, `QAOA.execute` 1.36 | `AAVQE.minimize` 1.35, `FALQON.minimize` 1.32 (inside the `FALQON` class body, which was a seed) |
| 2 | 5 | – | `Backend` 1.77; **`CircuitResult.frequencies` was not among the 40 scored** |
| 3 | 6 | – | `FusedGate.__init__` 1.84 |
| 4 | 4 | `symbols.py` `X` 1.85 | `M` 1.59 |
| 5 | 1 | `world_map_template` 1.58 | everything else under the floor: `CircuitResult.__array__` 0.87; **`quantum_info/metrics.py`** not in the top 8 |
| 6 | 0 | `get_theta` in an example 1.19 | `dloss` 0.68; nothing else over 0.35 |
| 7 | 11 | – | – |
| 8 | 5 | – | **`CircuitResult` 1.85, `NumpyBackend` 1.76** |
| 9 | 2 | three tests 1.28, 1.27, 1.23 | a doc page 1.00 |
| 10 | 2 | `transform` 1.56, `DistributedQueues` 1.52, `set` 1.47 | two tests 1.30, 1.23 |

- Q6 asks about Qibocal, a different project. 480 places were scored; one reached the floor. It is
  an amplitude-estimation helper in an example, unrelated to the question. The answer says the
  evidence shows no Rabi fitting or plotting, which agrees with the reference ("this repository
  does not contain the Qibocal implementation"), but it spends most of its length describing that
  one function.
- Q5 ended with 2 bodies and Q6 with 1: the floor of 1.0 stopped the fill-up in both.

## Cost and time

| Q | Seeds | Places scored | Chain verdicts | Bodies to the writer | Writer input (tokens) | Total time | Jev cost |
|---|---|---|---|---|---|---|---|
| 1 | 5 | 480 | 22 | 7 | 5,389 | 13.8 s | $0.0203 |
| 2 | 5 | 40 | 61 | 25 | 11,820 | 13.4 s | $0.0082 |
| 3 | 6 | 40 | 51 | 16 | 15,465 | 14.0 s | $0.0142 |
| 4 | 5 | 480 | 30 | 7 | 5,770 | 14.5 s | $0.0216 |
| 5 | 2 | 480 | 24 | 2 | 3,068 | 14.9 s | $0.0236 |
| 6 | 1 | 480 | 10 | 1 | 984 | 13.8 s | $0.0230 |
| 7 | 11 | 40 | 54 | 17 | 9,223 | 26.6 s | $0.0075 |
| 8 | 5 | 120 | 27 | 8 | 4,079 | 11.0 s | $0.0092 |
| 9 | 5 | 480 | 23 | 8 | 7,284 | 11.9 s | $0.0226 |
| 10 | 5 | 480 | 25 | 8 | 4,587 | 16.1 s | $0.0200 |
| **Mean** | | | | | **6,767** | **15.0 s** | **$0.0170** |

Q7: the writer took 23.5 s for 2,432 tokens (103 tokens per second, half its usual speed).

## Where the 62 lost marks went

| Blame | Marks | Where |
|---|---|---|
| Writer | 41 | Q1 2, Q2 5, Q3 3, Q4 3, Q5 4, Q6 7, Q7 4, Q8 3, Q9 2, Q10 8 |
| Judge | 21 | Q2 3, Q4 2, Q5 2, Q6 7, Q8 6, Q10 1 |
| Search | 0 | |
| Chain | 0 | |

- **Writer (41).**
  - Q10 (8): the self-contradicting opening, and 2,240 tokens for a function of 25 lines.
  - Q6 (7): given one unrelated body, it describes that body step by step before saying it is
    not what was asked.
  - Q2 (5): "(evidence N)" labels throughout.
  - The rest is length and the closing lists of what was not read.
- **Judge (21).**
  - Q6 (7): the only place over the floor was unrelated. Nothing that shows what the repository
    does hold for hardware calibration (the hardware backend, the plotting dependency) scored over
    0.7.
  - Q8 (6): four of the five seeds over the line are tests. `CircuitResult` (1.85) and
    `NumpyBackend` (1.76), where the seeding and sampling code is, were just under the line, and
    with 5 seeds there was no fill-up. The answer is built from the tests and misses the batch
    size, the frequency sampling and the global backend.
  - Q2 (3): the five seeds are about the measurement gate; `CircuitResult.frequencies`, the last
    step of the reference's flow, was not reached.
  - Q4 (2): three Pauli operator classes in `symbols.py` and `get_symbols` scored 2.10 to 2.33 for
    a question about drawing symbols. Same word, other meaning.

## Where the seeds sat in Semble's ranking

| Q | Places scored | Ranks of the seeds over the line | Ranks of the seeds added | Bodies added by the chain |
|---|---|---|---|---|
| 1 | 480 | 6, 339 | 3, 37, 178 | 2 |
| 2 | 40 | 8, 14, 15, 19, 23 | – | 20 |
| 3 | 40 | 1, 2, 3, 5, 12, 25 | – | 10 |
| 4 | 480 | 10, 293, 399, 400 | 398 | 2 |
| 5 | 480 | 1 | 2 | 0 |
| 6 | 480 | – | 380 | 0 |
| 7 | 40 | 1, 2, 7, 8, 9, 10, 16, 30, 36, 39, 40 | – | 6 |
| 8 | 120 | 1, 3, 7, 97, 109 | – | 3 |
| 9 | 480 | 57, 89 | 146, 147, 464 | 3 |
| 10 | 480 | 10, 131 | 7, 12, 16 | 3 |

## Observations

1. **"Who inherits from this class" worked here** (Q1, 48). The subclass `FALQON` says "It inherits
   the QAOA class" in its docstring and scored 2.94. In the earlier misses the subclasses did not
   name the parent in their text.
2. **One unrelated place over the floor** (Q6). The floor let through a single place at 1.19, and
   the writer had to make an answer out of it. With 0 places it would now get the five best under
   the floor; with one place it gets only that one. In this run that one place was noise.
3. **Tests as seeds** (Q8). Four tests scored 2.01 to 2.10 and filled the five places, so the code
   they test was not read.
4. **A word with two meanings** (Q4: "symbols"). The right place scored 2.99 and the answer is
   correct; the cost was three seeds of noise and a section explaining why they are not the answer.

## Twenty repositories, all with the fill-up

| | sphinx | numba | pennylane | yt-dlp | checkov | frictionless-py | web3.py | sanic | seaborn | xarray | docker-py | tox | pint | jsonargparse | mkdocs | cekit | dwave-cloud-client | geopandas | pybryt | qibo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Mean score | 45.3 | 44.8 | 45.5 | 45.8 | 38.9 | 45.6 | 42.8 | 43.8 | 43.2 | 42.9 | 45.0 | 43.6 | 45.1 | 44.8 | 42.3 | 42.7 | 42.7 | 44.8 | 45.2 | 43.8 |
| Questions with no seed over the line | 0 | 0 | 2 | 0 | 4 | 2 | 4 | 1 | 2 | 1 | 0 | 1 | 1 | 0 | 2 | 2 | 0 | 1 | 0 | 1 |
| Mean time | 14.5 s | 16.1 s | 14.5 s | 14.8 s | 11.4 s | 13.7 s | 12.6 s | 15.2 s | 13.1 s | 12.4 s | 9.0 s | 12.7 s | 10.5 s | 13.4 s | 18.4 s | 16.3 s | 12.2 s | 14.7 s | 10.6 s | 15.0 s |
| Mean Jev cost | $0.069 | $0.043 | $0.030 | $0.037 | $0.0125 | $0.022 | $0.024 | $0.025 | $0.016 | $0.025 | $0.012 | $0.017 | $0.014 | $0.018 | $0.040 | $0.0132 | $0.0138 | $0.0250 | $0.0085 | $0.0170 |
| Mean writer input (tokens) | 13,585 | 42,455 | 19,449 | 28,208 | 5,971 | 10,817 | 15,071 | 26,571 | 8,933 | 14,058 | 10,477 | 12,106 | 11,462 | 19,089 | 2,845 | 7,526 | 10,284 | 9,593 | 7,332 | 6,767 |

The yt-dlp time, cost and input figures are from its first run; only its Q8 was rerun with the fill-up.
The cekit figures count the second run of Q10.

Two hundred questions, twenty repositories, with the fill-up: 8,786 of 10,000, a mean of **43.9**.

| | Questions | Score | Mean |
|---|---|---|---|
| With at least one seed over the line | 176 | 7,850 of 8,800 | 44.6 |
| With no seed over the line (fill-up only) | 24 | 936 of 1,200 | 39.0 |