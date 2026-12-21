# SWE-bench Pro V2 — rogue-protector, Opus 5.5 xhigh

Harness: rogue-protector (benchmarks/test_check_run.py)
Writer: anthropic/claude-opus-5.5 through OpenRouter, reasoning effort xhigh
Graded by: the benchmark's own hidden tests, in the benchmark's own images
Time limit: 50 minutes a task (the benchmark's budget), enforced and logged

## The command

    python3 test_check_run.py --fresh --review --judge-turn1 --own-test \
      --test-evidence --drop-images --only <repository> \
      --model anthropic/claude-opus-5.5 --reasoning xhigh --think-limit 128000 \
      --work <results folder>

## What the flags do

| Flag | Meaning |
|---|---|
| --fresh | Every task starts from zero: copy of the repository, evidence, turn 1 |
| --review | Turn 2 is always asked (a second look), also when no check failed |
| --judge-turn1 | The patch of turn 1 is also graded, to report turn 1 alone |
| --own-test | After turn 1 the writer writes a test of its own; it is run as a check and is never part of the patch |
| --test-evidence | The engine gathers the repository's existing tests and fixtures for that test-writing call |
| --reasoning xhigh | Thinking level of the writer |
| --think-limit 128000 | Token limit of one writer call (thinking and answer together) |
| --drop-images | Each Docker image is removed after its task (disk space only) |

## How a task runs

1. The engine gathers evidence from the repository.
2. Turn 1: one writer call. No tools.
3. Checks: the repository's own tests that touch the changed files, a compile check, the writer's own test.
4. Turn 2, then turn 3 only if a check still fails. Three writer turns at most.
5. The final patch is graded by the hidden tests. The writer never sees them.

## Results

| Repository | Tasks | Turn 1 alone | At the end | Gained | Lost | Cost a task | Date |
|---|---|---|---|---|---|---|---|
| openlibrary | 82 | 80 (97.6%) | 82 (100.0%) | 2 | 0 | $0.6419 | 2026-12-14 |
| qutebrowser | 73 | 70 (95.9%) | 72 (98.6%) | 2 | 0 | $0.5664 | 2026-12-14 |
| ansible | 82 | 79 (96.3%) | 82 (100.0%) | 3 | 0 | $0.8612 | 2026-12-15 |
| **Python, all three** | **237** | **229 (96.6%)** | **236 (99.6%)** | **7** | **0** | **$0.6946** | |
| NodeBB (JavaScript) | 38 | 36 (94.7%) | 38 (100.0%) | 2 | 0 | $1.0366 | 2026-12-15 |
| element-web (TypeScript) | 52 | 49 (94.2%) | 51 (98.1%) | 2 | 0 | $1.1593 | 2026-12-16 |
| **All five** | **327** | **314 (96.0%)** | **325 (99.4%)** | **11** | **0** | **$0.8082** | |

openlibrary: 218.1s a task, longest 18m 49s, no task used the whole time budget.
Total cost $52.64 in 259 writer calls, evidence and searches included.

qutebrowser: 326.4s a task, longest 40m 59s, no task used the whole time budget.
Total cost $41.35 in 232 writer calls, evidence and searches included.
The qutebrowser times are too high: the machine slept for parts of the run
(14 Dec, 22:27 to 22:58). The verdicts are not affected.

ansible: 298.0s a task, longest 23m 25s, no task used the whole time budget.
Total cost $70.62 in 261 writer calls, evidence and searches included.
The run was stopped after 26 tasks (the engine had stopped answering) and
started again; finished tasks were kept, the three in progress started again.

NodeBB: 383.9s a task, longest 26m 06s, no task used the whole time budget.
Total cost $39.39 in 122 writer calls, evidence and searches included.
Two things differ from the Python runs:

1. It ran with a later version of the script and of the engine: new rules
   that cut JavaScript and TypeScript files into pieces, and test files in
   which no test passed on the original code are not run a second time.
2. The writer's own test gave a result in only 18 of the 38 tasks. We looked
   at 14 of the other 20: in 13 the test ran, but our reader did not
   recognise its results (mocha's test names do not carry the file), so the
   writer was told that the test gave no result; in 1 the benchmark's test
   script stopped the run after 120 seconds. The reader was fixed after
   this run.

element-web: 377.8s a task, longest 17m 56s, no task used the whole time
budget. Total cost $60.28 in 174 writer calls, evidence and searches
included. It ran with the reader fixed: the writer's own test gave a result
in 51 of the 52 tasks. After turn 1 the changes broke a test of the
repository in 24 tasks; no task that passed after turn 1 failed at the end.
The one failure (2760bfc) passed every check we ran: 146 of 146 of the
repository's tests, 11 of 11 of the writer's own test, and the compile
check. One of its 64 required hidden tests failed: it clicks the mute
button and, on the next line, without waiting, expects `stopUpdating` to
have been called. Our patch calls it after an `await`, so one step later.
The task text asks that every path clears the pending state; it does not
say when. The other hidden tests of the same kind wait for that call.

The three Python repositories: total cost $164.61. All five: $264.28.

The same 237 tasks in the earlier run of this repository (Opus 5.5 at low
reasoning, one writer call and one repair): 208 of 237 (87.8%).

## What these numbers show, and what they do not

### How a task is solved here

1. The evidence engine gathers code from the repository for the task. No
   model explores the repository.
2. Turn 1 is one call to the writer with that evidence. The writer has no
   tools: it cannot open a file, search or run anything.
3. Fixed checks run (the repository's own tests, a compile check, the
   writer's own test). At most two more writer calls follow.
4. Every call is one new message: the task, the evidence, the diff so far
   and the latest check report. No conversation history is sent, so the
   input of a task does not grow quadratically with the number of steps,
   as it does when every call sends the whole conversation again. It grows
   linearly, and only slightly: a later call can be somewhat larger than
   an earlier one, because the diff has grown or the writer asked for more
   code.

### What the numbers show

- Turn 1 alone solved 229 of 237 tasks (96.6%), in 104s and $0.2959 a task.
  In those tasks the writer saw only what the engine gathered. So the
  evidence was enough to solve the task in at least 96.6% of them.
- The checks and the later turns added 7 tasks and lost none: 236 of 237
  (99.6%).
- 3.2 writer calls a task (752 calls for 237 tasks). The writer read 62,872
  tokens a task, 31.6% of them from the provider's cache.
- For scale: the entries on Scale AI's public board for this benchmark run a
  coding agent for up to 250 turns a task. The best entry there solves 99.4%
  and Claude Fable 5.1 in Claude Code solves 99.1%, on all 642 tasks (read
  2026-12-15). Those figures are not like for like with ours: see below.

### What they do not show

- Not the whole benchmark. These are the 237 Python tasks of 642. The
  JavaScript, TypeScript and Go tasks have not been run with this setup.
- Not an independent result. We ran it ourselves, graded by the benchmark's
  own tests. Nobody else has repeated it.
- Not a lower cost than an agent. A solved task cost $0.6975 here. Anthropic
  reports $0.22 per solved task for the same model at medium effort in its
  own harness, at 92.8% solved, on a different set of 478 tasks.
- The later turns are expensive for what they add: $0.3987 of the $0.6946 a
  task, for 7 tasks of 237.
- The reasoning level matters as much as the method. The earlier run of this
  repository on the same 237 tasks, at low reasoning with one repair turn,
  solved 208 (87.8%).
- The one failed task (qutebrowser 0fc6d): the evidence did not contain a
  rule that lives in a parent class, the writer's own test caught the fault,
  and the writer judged its test wrong and changed nothing.
- The 8 tasks that failed after turn 1 have not all been analysed by cause.
- The times were measured on an ARM laptop that runs the benchmark's
  Intel/AMD images under emulation, three tasks at a time.