# SWE-QA-Pro: cekit/cekit

Run of 7 December 2026 on the rogue-protector QA.

## What was measured

- Benchmark: SWE-QA-Pro (`TIGER-Lab/SWE-QA-Pro-Bench`), 260 questions on 26 repositories.
- This file: the 10 questions of `cekit/cekit` at commit
  `6b82c4adc0e2e1d2ddda66305c1c9abe7b91f407` (177 files: 59 Python, 61 `.rst`, 22 YAML).
- Marking sheet: the benchmark's own. Five marks from 1 to 10 against the reference answer
  (correctness, completeness, relevance, clarity, reasoning), summed to a score out of 50.
- Each question was asked once, with the fill-up on from the start. Q10 was asked a second time
  after a change to the fill-up; the second run is the one in the score (see the Q10 section).

## Two limits on these figures

1. **The judge is not the benchmark's judge.** The benchmark marks with OpenAI `gpt-5-2025-08-07`.
   These answers were marked by Claude, using the same sheet. The benchmark has no list of points an
   answer must contain: it is one free-text reference per question and a judge's five marks.
2. **10 questions of 260, one repository of 26.** The published figure for the whole benchmark
   (40.67, Claude Sonnet 4.5 with the benchmark's agent) is not the same measurement.

## How the claims were checked

About 180 concrete claims across the ten answers were checked in the source at the benchmark
commit: quoted code, class declarations, `skip_merging` lists, the template lines, test bodies, two
sentences quoted from the handbook. Long answers were not checked sentence by sentence; the claims
that carry the answer were, plus a sample of the rest.

Found: 3 invented facts, all in the first run of Q10 (not in the score), and 1 slip. The second
run of Q10 has no wrong fact.

| Q | What | Kind |
|---|---|---|
| 10 | "Passing build arguments derived from the CEKit descriptor (`--build-arg`)". `_build_with_docker` passes only `path`, `pull` and `rm` | invented |
| 10 | "Copying secret files into the build context ... then relying on the image/context lifecycle to remove them". Nothing in `docker_builder.py` does this | invented |
| 10 | "Constructing and invoking the `docker build` command" and "registry-level `docker login`". The builder uses the Docker API client; no login code is there | invented |
| 5 | Explains `test_merging_description_override` by the skip list of the receiver; `Overrides` has an empty skip list, the description simply is already on the receiver | slip |

## Settings

Semble 0.8.0 with one query (the question as asked); code, docs and config searched (148 files,
759 chunks; the lean index holds 177 files and 907 pieces); 40 places per round; seed line at Jev
score 1.9; go on until 5 seeds or 480 places; the fill-up: when the search ends under 5 seeds, the
best-scored places under the line are taken as seeds, best first, up to 5, no lower than 1.0
(`JEV_MIN_SCORE_LOW=1`); chains of 2 hops with triage; writer DeepSeek v4.1 flash through
OpenRouter.

## Result

| Q | Correctness | Completeness | Relevance | Clarity | Reasoning | Score | Seeds over the line | Seeds added |
|---|---|---|---|---|---|---|---|---|
| 1 | 10 | 9 | 8 | 7 | 9 | 43 | 9 | 0 |
| 2 | 9 | 7 | 9 | 9 | 7 | 41 | 4 | 1 |
| 3 | 10 | 8 | 9 | 9 | 9 | 45 | 0 | 5 |
| 4 | 10 | 8 | 9 | 9 | 9 | 45 | 4 | 1 |
| 5 | 9 | 9 | 8 | 7 | 9 | 42 | 17 | 0 |
| 6 | 10 | 9 | 9 | 8 | 9 | 45 | 8 | 0 |
| 7 | 10 | 8 | 7 | 7 | 8 | 40 | 5 | 0 |
| 8 | 10 | 7 | 10 | 9 | 9 | 45 | 1 | 2 |
| 9 | 10 | 7 | 9 | 9 | 9 | 44 | 3 | 2 |
| 10 | 9 | 5 | 8 | 8 | 7 | 37 | 0 | 5 (under the floor) |
| **Mean** | 9.7 | 7.7 | 8.6 | 8.2 | 8.5 | **42.7** | | |

Total: 427 of 500. All ten answers are presentable to an end user. The first run of Q10 (23, not
in the score) was not: its conclusion was right, but what it said the builder does instead was
invented.

## Q10: an answer written from nothing, then asked again

- The question has a false premise: the builder has no integration with the buildkit secrets API.
  The reference says so, and points at `_build_with_docker`, which passes only `path`, `pull` and
  `rm`.
- 480 places were scored. The best were `DockerBuilder` at 0.99 and `_build_with_docker` at 0.93.
  The fill-up floor is 1.0, so there were 0 seeds, no chain, and the log says
  `writing: 0 bodies, 0 chars of context`.
- The writer was called with 174 tokens of input and wrote 498 tokens. It says "does not
  integrate", which is right, and then describes three mechanisms that are not in the code. It also
  says "the ingested index contains no references to `--secret`", which it could not know.

This is the second answer written from 0 bodies (the first was the jsonargparse question asked on
the wrong repository) and the first one inside the score. The failsafe edit (do not call the writer
with 0 bodies) is not applied. With it, this answer would be a fixed "nothing found" message: honest,
with no invented facts, but it would not score higher on this sheet than 23, and probably lower.

The place the reference uses missed the floor by 0.07, and the class that holds it by 0.01.

First run: correctness 4, completeness 3, relevance 6, clarity 7, reasoning 3 = 23.

**The change.** When a question ends with 0 seeds even at the floor, the best-scored places under
the floor are now taken, best first, up to 5. Nothing changes for a question that has at least one
seed.

**Second run (in the score): 37.** Five places were taken, scored 0.96, 0.96, 0.93, 0.90 and 0.90:
the `DockerBuilder` class, `render_dockerfile`, `Builder`, and `build_docker` and `run_build` in
`cli.py`; the chain added 2 bodies. The answer has no invented fact. It says the code read shows no
secrets handling in the builder's constructor or in the command-line options, and that the body of
`_build_with_docker` was not read, so it "cannot confirm or deny" what that method passes. The
reference is definite and names the three parameters of that method. The 13 lost marks: judge 9
(`_build_with_docker` was not among the five places taken, and the class piece lists its methods
without their bodies), writer 4 ("(evidence N)" labels, length). The log of this run was not
given; the figures are from the answer's footer.

## What the fill-up did here

Bold = a place the reference answer uses that was not taken.

| Q | Seeds over the line | Seeds added (score) | Left just outside |
|---|---|---|---|
| 1 | 9 | – | `test_module_override` 1.82 |
| 2 | 4 | `TYPE_TESTER` 1.79 (a constant) | `behave.rst` 1.76 (attached by the chain); **`BehaveTestCollector` 1.42, `_copy_tests` 1.37, `collect` 1.30** |
| 3 | 0 | `merging.rst` 1.64, two tests 1.35 and 1.31, `content_sets_file` 1.20, `content_sets` 1.18 | `packages_to_install` 0.95; `template.jinja` came through the chain |
| 4 | 4 | `print_test_name` 1.62 (a test helper) | `cli.py` 1.60; **`get_tags` was not among the 480 places scored** |
| 5 | 17 | – | `Generator.init` 1.78 |
| 6 | 8 | – | `Builder.prepare` 1.76 |
| 7 | 5 | – | **`test_default_package_manager` 1.87**; **`process_defaults` was not among the 40 places scored** |
| 8 | 1 | `DockerBuilder` 1.06, `get_tags` 1.06 | **`DockerBuilder.run` 0.98**, **`buildah.py` `run` 0.84**, **`podman.py` `run` 0.71** (all under the floor) |
| 9 | 3 | `OSBSBuilder` 1.81, `DockerBuilder.run` 1.62 | three tests 1.28 to 1.13; **`buildah.py` `run` 0.89, `podman.py` `run` 0.86** (under the floor) |
| 10 | 0 | first run: none (best 0.99). Second run, from under the floor: `DockerBuilder` 0.96, `render_dockerfile` 0.96, `Builder` 0.93, `build_docker` 0.90, `run_build` 0.90 | **`_build_with_docker`** (0.93 in the first run) |

- Q3 had no seed over the line and scored 45: the handbook page with the stated reason was the best
  place under the line (1.64), and the chain brought the Dockerfile template.
- In Q2 and Q4 the one place added was of no use (a constant, a test helper).

## Cost and time

| Q | Seeds | Places scored | Chain verdicts | Bodies to the writer | Writer input (tokens) | Total time | Jev cost |
|---|---|---|---|---|---|---|---|
| 1 | 9 | 40 | 62 | 26 | 12,262 | 25.4 s | $0.0070 |
| 2 | 5 | 480 | 46 | 8 | 7,666 | 21.8 s | $0.0178 |
| 3 | 5 | 480 | 31 | 9 | 6,971 | 14.8 s | $0.0173 |
| 4 | 5 | 480 | 35 | 9 | 7,114 | 17.5 s | $0.0170 |
| 5 | 17 | 40 | 84 | 28 | 15,174 | 14.6 s | $0.0087 |
| 6 | 8 | 40 | 42 | 16 | 6,398 | 12.0 s | $0.0049 |
| 7 | 5 | 40 | 71 | 14 | 11,901 | 16.4 s | $0.0112 |
| 8 | 3 | 480 | 13 | 4 | 1,672 | 11.5 s | $0.0143 |
| 9 | 5 | 480 | 28 | 5 | 2,709 | 15.1 s | $0.0159 |
| 10 | 5 | 480 | 35 | 7 | 3,391 | 13.9 s | $0.018 |
| **Mean** | | | | | **7,526** | **16.3 s** | **$0.0132** |

Q1 includes building the index and a writer turn of 21.3 s (3,335 tokens out).

## Where the 73 lost marks went

| Blame | Marks | Where |
|---|---|---|
| Writer | 43 | Q1 7, Q2 4, Q3 3, Q4 2, Q5 8, Q6 4, Q7 6, Q8 2, Q9 3, Q10 4 |
| Judge | 24 | Q2 5, Q3 2, Q7 2, Q8 3, Q9 3, Q10 9 |
| Chain | 4 | Q4 3, Q6 1 |
| Search | 2 | Q7 2 |

- **Writer (43).** Q1 and
  Q5: 3,335 and 2,145 tokens, "(evidence N)" labels in Q5, and a closing list that says bodies were
  not read which the answer had just quoted. Q7 spends a section on the host dependency checker
  and calls it unrelated itself. Lists of what was not read close eight answers.
- **Judge (24).**
  - Q10 (9): the place the reference uses was scored under the five taken.
  - Q2 (5): the reference's reason (tests are collected from three sources, so they must be
    filtered) is in `collect`, scored 1.30 as a seed and keep 0.38 in the chain.
  - Q8 (3), Q9 (3): the podman and buildah builders, which the references set against the Docker
    builder, scored 0.71 to 0.89.
  - Q7 (2): `DependencyHandler` scored 2.03 for a question about the package manager inside the
    image; it checks tools on the host. It brought four bodies that are off the question.
  - Q3 (2): the test for an image with no packages scored under the five taken.
- **Chain (4).** Q4 (3): `get_tags` is named in a seed; the triage skipped all 7 places for that
  name, so the answer says its body was not read. Q6 (1): the chain attached the whole-file piece
  of `generator/docker.py`, which lists `dependencies` without its body.
- **Search (2).** Q7: `process_defaults`, where `yum` is set as the default, was not in the first
  40 places, and with 5 seeds there was no second round.

## Where the seeds sat in Semble's ranking

| Q | Places scored | Ranks of the seeds over the line | Ranks of the seeds added | Bodies added by the chain |
|---|---|---|---|---|
| 1 | 40 | 1, 2, 4, 5, 8, 12, 14, 17, 34 | – | 17 |
| 2 | 480 | 3, 7, 8, 29 | 334 | 3 |
| 3 | 480 | – | 4, 15, 34, 200, 267 | 4 |
| 4 | 480 | 4, 5, 8, 121 | 59 | 4 |
| 5 | 40 | 1, 2, 3, 5, 6, 7, 9, 10, 14, 15, 23, 27, 29, 30, 31, 39, 40 | – | 11 |
| 6 | 40 | 1, 3, 4, 5, 8, 15, 16, 27 | – | 8 |
| 7 | 40 | 6, 13, 17, 23, 32 | – | 9 |
| 8 | 480 | 18 | 20, 387 | 1 |
| 9 | 480 | 2, 3, 46 | 40, 65 | 0 |
| 10 | 480 | – | not in the footer | 2 |

## Observations

1. **An answer from 0 bodies, and the fix.** See the Q10 section. The same question went from 23
   with three invented facts to 37 with none.
2. **The floor again.** Places the references use sat just under 1.0 in Q8 (0.98) and Q10 (0.99,
   0.93), as in mkdocs Q3 (0.98, 0.98).
3. **"Compare the builders" questions lose the builders that do nothing.** Q8 and Q9 ask about the
   Docker builder; the references also say what podman and buildah do not do. Those places score
   low because they hold no tag parsing and no timeout.
4. **The Dockerfile template (`.jinja`) is indexed** as one whole-file piece and was reached by the
   chain in Q3 and Q7. It was the centre of the Q3 answer.
5. **A doc page gave the "why" in Q3.** The sentence with the reason is in
   `docs/handbook/modules/merging.rst`, and the answer quotes it. Here the docs are small pages,
   not one large file.

## Sixteen repositories, all with the fill-up

| | sphinx | numba | pennylane | yt-dlp | checkov | frictionless-py | web3.py | sanic | seaborn | xarray | docker-py | tox | pint | jsonargparse | mkdocs | cekit |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Mean score | 45.3 | 44.8 | 45.5 | 45.8 | 38.9 | 45.6 | 42.8 | 43.8 | 43.2 | 42.9 | 45.0 | 43.6 | 45.1 | 44.8 | 42.3 | 42.7 |
| Questions with no seed over the line | 0 | 0 | 2 | 0 | 4 | 2 | 4 | 1 | 2 | 1 | 0 | 1 | 1 | 0 | 2 | 2 |
| Mean time | 14.5 s | 16.1 s | 14.5 s | 14.8 s | 11.4 s | 13.7 s | 12.6 s | 15.2 s | 13.1 s | 12.4 s | 9.0 s | 12.7 s | 10.5 s | 13.4 s | 18.4 s | 16.3 s |
| Mean Jev cost | $0.069 | $0.043 | $0.030 | $0.037 | $0.0125 | $0.022 | $0.024 | $0.025 | $0.016 | $0.025 | $0.012 | $0.017 | $0.014 | $0.018 | $0.040 | $0.0132 |
| Mean writer input (tokens) | 13,585 | 42,455 | 19,449 | 28,208 | 5,971 | 10,817 | 15,071 | 26,571 | 8,933 | 14,058 | 10,477 | 12,106 | 11,462 | 19,089 | 2,845 | 7,526 |

The yt-dlp time, cost and input figures are from its first run; only its Q8 was rerun with the fill-up.
The cekit figures count the second run of Q10.

One hundred and sixty questions, sixteen repositories, with the fill-up: 7,021 of 8,000, a mean of **43.9**.

| | Questions | Score | Mean |
|---|---|---|---|
| With at least one seed over the line | 138 | 6,166 of 6,900 | 44.7 |
| With no seed over the line (fill-up only) | 22 | 855 of 1,100 | 38.9 |