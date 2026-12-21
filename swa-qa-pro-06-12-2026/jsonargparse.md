# SWE-QA-Pro: omni-us/jsonargparse

Run of 6 December 2026 on the rogue-protector QA.

## What was measured

- Benchmark: SWE-QA-Pro (`TIGER-Lab/SWE-QA-Pro-Bench`), 260 questions on 26 repositories.
- This file: the 10 questions of `omni-us/jsonargparse` at commit
  `dd0f9e3767fcf2168c183bb346db9d7324bf7c28` (77 files, 48 of them Python).
- Marking sheet: the benchmark's own. Five marks from 1 to 10 against the reference answer
  (correctness, completeness, relevance, clarity, reasoning), summed to a score out of 50.
- Each question was asked once, with the fill-up on from the start. Q1 was asked twice; see the
  next section.

## Q1 was first asked on the wrong repository

The first Q1 was sent while the QA still had the previous repository (`pint`) selected. This run is
recorded here and is **not** in the score.

- 480 places of `pint` were scored. The best was 0.78. Nothing reached the seed line (1.9) or the
  fill-up floor (1.0), so there were 0 seeds, no chain, and the log says
  `writing: 0 bodies, 0 chars of context`.
- The writer was still called, with 179 tokens of input, and wrote 1,438 tokens.
- The answer names `_parse_list` and `_parse_basic_type` as methods of `ActionTypeHint`. Neither
  exists in `jsonargparse/_typehints.py` (0 matches for `def _parse_`). It also says "the ingested
  index confirms" them.

The search, the judge and the fill-up floor did their job: a question about another library got no
evidence. The invented answer comes from calling the writer with nothing. This is the case the
failsafe edit (do not call the writer with 0 bodies) is for; it is not applied.

The repository was then switched and Q1 asked again. That second run is the one marked below.

## Two limits on these figures

1. **The judge is not the benchmark's judge.** The benchmark marks with OpenAI `gpt-5-2025-08-07`.
   These answers were marked by Claude, using the same sheet. The benchmark has no list of points an
   answer must contain: it is one free-text reference per question and a judge's five marks.
2. **10 questions of 260, one repository of 26.** The published figure for the whole benchmark
   (40.67, Claude Sonnet 4.5 with the benchmark's agent) is not the same measurement.

## How the claims were checked

About 200 concrete claims across the ten answers were checked in the source at the benchmark
commit: class declarations, quoted code, line numbers, the float regex, test names, two sentences
quoted from the documentation. Long answers were not checked sentence by sentence; the claims that
carry the answer were, plus a sample of the rest.

Found: 2 wrong facts.

| Q | What | Kind |
|---|---|---|
| 5 | Puts `_ActionHelpClassPath` at line 231 of `_actions.py`; the class is at line 339 (line 230 is `_ActionPrintConfig`). It also says the base class of `_ActionHelpClassPath` is "not shown"; it is `Action` | wrong line |
| 7 | "It keeps PyYAML's `DefaultLoader` and mutates its implicit resolver table"; `DefaultLoader` in this module is jsonargparse's own subclass of the safe loader (line 19) | wrong fact |

## Settings

Semble 0.8.0 with one query (the question as asked); code, docs and config searched (74 files,
1,640 chunks); 40 places per round; seed line at Jev score 1.9; go on until 5 seeds or 480 places;
the fill-up: when the search ends under 5 seeds, the best-scored places under the line are taken as
seeds, best first, up to 5, no lower than 1.0 (`JEV_MIN_SCORE_LOW=1`); chains of 2 hops with triage;
writer DeepSeek v4.1 flash through OpenRouter.

## Result

**44.8 of 50** (448 of 500).

| Q | Correct | Complete | Relevant | Clear | Reasoning | Score | Seeds over the line | Seeds added |
|---|---|---|---|---|---|---|---|---|
| 1 | 10 | 10 | 9 | 7 | 9 | 45 | 13 | – |
| 2 | 10 | 10 | 9 | 7 | 9 | 45 | 5 | – |
| 3 | 10 | 8 | 9 | 9 | 8 | 44 | 5 | – |
| 4 | 10 | 10 | 10 | 9 | 9 | 48 | 3 | 2 |
| 5 | 9 | 9 | 9 | 8 | 9 | 44 | 4 | 1 |
| 6 | 9 | 7 | 8 | 8 | 8 | 40 | 5 | – |
| 7 | 9 | 9 | 9 | 9 | 9 | 45 | 3 | 2 |
| 8 | 10 | 9 | 10 | 9 | 9 | 47 | 1 | 4 |
| 9 | 9 | 9 | 9 | 8 | 9 | 44 | 5 | – |
| 10 | 10 | 10 | 9 | 8 | 9 | 46 | 14 | – |
| **Mean** | **9.6** | **9.1** | **9.1** | **8.2** | **8.8** | **44.8** | | |

All ten are presentable (Q6 with a gap). Completeness is the highest of the fourteen repositories
(9.1); clarity is the lowest (8.2).

## What the fill-up did here

Four questions ended the search under 5 seeds. Every question had a seed over the line.

| Q | Seeds over the line | Seeds added (score, place, rank) | Left just outside (score) |
|---|---|---|---|
| 4 | `ActionsContainer`, `ArgumentParser`, `_ArgumentGroup` | 1.76 `ArgumentParser.__init__` (195); 1.73 `_core.py`, whole-file piece (187) | **1.70 `SignatureArguments`**; 1.54 `add_argument` |
| 5 | `ActionTypeHint`, `_typehints.py` whole-file piece, `_ActionHelpClassPath.__init__`, `ActionTypeHint.__init__` | 1.88 `_parse_optional` (30) | 1.83 `ActionTypeHint.__call__`; **1.83 `Action`**; 1.75 `prepare_add_argument` |
| 7 | `_loaders_dumpers.py` whole-file piece, `remove_implicit_resolver`, `DOCUMENTATION.rst` | 1.64 `set_loader` (3); 1.57 `test_yaml_implicit_null_disabled` (117) | **1.46 `load_value`**; **1.37 `DefaultLoader`**; 1.36 `test_yaml_implicit_mapping_values_disabled` |
| 8 | `_loaders_dumpers.py` whole-file piece | 1.19 `parse_value_or_config` (212); 1.19 `typing.py`, whole-file piece (333); 1.13 `restricted_string_type` (1); 1.09 `_check_value_key` (184) | 1.06 `_check_type`; 1.03 `test_float_scientific_notation` |

In bold: the places the reference answer is built on that were not taken.

- **Q4 and Q5**: the class left just outside (`SignatureArguments` at 1.70, `Action` at 1.83) was
  brought in by the chain, so both answers have the full inheritance line.
- **Q8**: the one seed over the line holds the regex. The added `parse_value_or_config` and
  `_check_value_key` give the path by which the regex reaches a string argument, which the
  reference does not have. Score 47.
- **Q7**: the two places that would have prevented the wrong fact (`DefaultLoader` at 1.37) and
  completed the answer (`load_value` at 1.46) were under the two taken.

## Cost and time

| Q | Seeds | Places scored | Bodies to the writer | Writer input (tokens) | Total time | Jev cost |
|---|---|---|---|---|---|---|
| 1 | 13 | 40 | 103 | 53,736 | 20.4 s | $0.0246 |
| 2 | 5 | 280 | 22 | 22,458 | 21.5 s | $0.0200 |
| 3 | 5 | 280 | 8 | 6,515 | 9.0 s | $0.0142 |
| 4 | 5 | 480 | 7 | 5,665 | 11.3 s | $0.0191 |
| 5 | 5 | 480 | 9 | 6,222 | 11.3 s | $0.0192 |
| 6 | 5 | 80 | 13 | 8,082 | 6.6 s | $0.0105 |
| 7 | 5 | 480 | 6 | 24,802 | 13.2 s | $0.0257 |
| 8 | 5 | 480 | 6 | 4,062 | 9.1 s | $0.0164 |
| 9 | 5 | 80 | 41 | 28,576 | 14.4 s | $0.0133 |
| 10 | 14 | 40 | 43 | 30,776 | 16.8 s | $0.0170 |
| **Sum** | 67 | 2,720 | 258 | 190,894 | **133.6 s** | **$0.180** |
| **Mean** | | 272 | | 19,089 | **13.4 s** | **$0.018** |

- Q1: the chain added 90 bodies to 13 seeds, the most of any question in the benchmark so far.
- Q7: 6 bodies cost 24,802 tokens, because `DOCUMENTATION.rst` is one piece of 89,685 characters.
  The answer uses three sentences of it.
- The writer wrote 19,788 tokens in all, the most of any repository. Q2 alone is 4,271.
- The first Q1 run (wrong repository) took 15.3 s and $0.015 and is not in these sums.
- The writer's own cost is not in these figures; it was not recorded.

## Where the 52 lost marks went

| Cause | Marks | What it is |
|---|---|---|
| Writer | 34 | Length and "(evidence N)" labels: Q1 3,110 tokens with labels up to 103 (5), Q2 4,271 tokens with two sections off the question (5), Q10 2,648 tokens (4), Q9 2,711 tokens (4); Q5 wrong line and a base class called "not shown" (4); Q6 names the two functions that hold the answer and stops (3); Q7 wrong fact (3); small items in Q3, Q4, Q8 (6) |
| Judge (Jev) | 11 | Q6: `_load_config_parser_mode`, which holds the handling of repeated keys (`cfg_dict.get(key, {})`), was reached by the chain with keep 0.48, under the 0.5 line (7); Q7: `DefaultLoader` at 1.37 and `load_value` at 1.46 (2); Q3: the field extractors at 1.78 and 1.74 (2) |
| Chain | 7 | `get_mro_parameters` (Q3: 2); the base of `_ActionHelpClassPath` (Q5: 2); where `default_env` is passed to the child parser (Q9: 2); `load_value` in Q8 (1) |

## Where the seeds sat in Semble's ranking

| Q | Places scored | Ranks of the seeds over the line | Ranks of the seeds added | Leads added by the chain |
|---|---|---|---|---|
| 1 | 40 | 5, 10, 11, 13, 21, 26, 27, 31, 32, 36, 37, 38, 40 | – | 90 |
| 2 | 280 | 2, 196, 198, 236, 260 | – | 17 |
| 3 | 280 | 2, 3, 14, 60, 278 | – | 3 |
| 4 | 480 | 3, 5, 8 | 187, 195 | 2 |
| 5 | 480 | 4, 31, 133, 305 | 30 | 4 |
| 6 | 80 | 11, 17, 23, 49, 70 | – | 8 |
| 7 | 480 | 1, 2, 29 | 3, 117 | 1 |
| 8 | 480 | 7 | 1, 184, 212, 333 | 1 |
| 9 | 80 | 9, 17, 21, 58, 69 | – | 36 |
| 10 | 40 | 1, 2, 8, 15, 18, 22, 23, 26, 28, 30, 34, 35, 39, 40 | – | 29 |

- Of the 58 seeds over the line, 46 sat in the first 40 places.
- Five seeds are whole-file pieces: `_loaders_dumpers.py` (Q7 at 2.87, Q8 at 2.98),
  `_typehints.py` (Q5 at 2.56), and two added by the fill-up (`_core.py` in Q4, `typing.py` in Q8).
  In Q7 and Q8 the whole-file piece **is** the answer: the float regex is module-level code, not
  inside any function. This is the second repository (after pint) where such a piece was the best seed.

## Observations

1. **With nothing to read, the writer invents.** See the section on the first Q1 run. In fourteen
   repositories this is the only answer with invented names, and the only one written from 0 bodies.
2. **The three "who inherits from this" questions went well: 44, 48, 44.** In Q4 the three class
   lines were the seeds themselves. In Q5 the base class was just under the line and the chain
   brought it in. This kind of question failed before (sphinx Q8, numba Q3, sanic Q10, seaborn Q2)
   when the subclasses sat in other files; here they are in one file.
3. **Two answers correct the reference.** Q4: the reference says `SignatureArguments` "inherits
   directly from object"; it inherits from `LoggerProperty`. Q5: the reference gives a straight
   line from `argparse.Action`; `Action` here is `Action(LoggerProperty, ArgparseAction)`.
4. **The helper line at 0.5 again.** Q6: `_load_config_parser_mode` at keep 0.48. This is the
   fourth time (web3.py Q10 at 0.49, docker-py Q2 at 0.48, tox Q8 at 0.49), and each time the body
   left out was the centre of the question.
5. **The more evidence, the longer the answer, not the better.** Q1 (103 bodies) and Q2 are
   complete and correct, and lose all their marks on length and labels. The four shortest answers
   (Q3, Q4, Q6, Q8: 785 to 1,228 tokens) average 44.8, the same as the rest.

## Fourteen repositories, all with the fill-up

| | sphinx | numba | pennylane | yt-dlp | checkov | frictionless-py | web3.py | sanic | seaborn | xarray | docker-py | tox | pint | jsonargparse |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Mean score | 45.3 | 44.8 | 45.5 | 45.8 | 38.9 | 45.6 | 42.8 | 43.8 | 43.2 | 42.9 | 45.0 | 43.6 | 45.1 | 44.8 |
| Questions with no seed over the line | 0 | 0 | 2 | 0 | 4 | 2 | 4 | 1 | 2 | 1 | 0 | 1 | 1 | 0 |
| Mean time | 14.5 s | 16.1 s | 14.5 s | 14.8 s | 11.4 s | 13.7 s | 12.6 s | 15.2 s | 13.1 s | 12.4 s | 9.0 s | 12.7 s | 10.5 s | 13.4 s |
| Mean Jev cost | $0.069 | $0.043 | $0.030 | $0.037 | $0.0125 | $0.022 | $0.024 | $0.025 | $0.016 | $0.025 | $0.012 | $0.017 | $0.014 | $0.018 |
| Mean writer input (tokens) | 13,585 | 42,455 | 19,449 | 28,208 | 5,971 | 10,817 | 15,071 | 26,571 | 8,933 | 14,058 | 10,477 | 12,106 | 11,462 | 19,089 |

The yt-dlp time, cost and input figures are from its first run; only its Q8 was rerun with the fill-up.

One hundred and forty questions, fourteen repositories, with the fill-up: 6,171 of 7,000, a mean of **44.1**.

| | Questions | Score | Mean |
|---|---|---|---|
| With at least one seed over the line | 122 | 5,483 of 6,100 | 44.9 |
| With no seed over the line (fill-up only) | 18 | 688 of 900 | 38.2 |