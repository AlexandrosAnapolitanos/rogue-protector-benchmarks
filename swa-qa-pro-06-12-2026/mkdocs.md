# SWE-QA-Pro: mkdocs/mkdocs

Run of 7 December 2026 on the rogue-protector QA.

## What was measured

- Benchmark: SWE-QA-Pro (`TIGER-Lab/SWE-QA-Pro-Bench`), 260 questions on 26 repositories.
- This file: the 10 questions of `mkdocs/mkdocs` at commit
  `74d3191e419b7cb79fe66f700119ead3365f70d0` (311 files, 23 of them Python; the rest is mostly 15
  themes of html, js and css).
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
commit: quoted code, line numbers, the CI files (`.travis.yml`, `.travis.sh`, `tox.ini`),
`setup.py`, `requirements.txt`, the theme templates. The repository is small (1,533 lines of
Python outside the tests), so most quoted code was compared line by line.

Found: 2 wrong facts and 2 slips.

| Q | What | Kind |
|---|---|---|
| 7 | Says the environments `requirements.txt` drives "are not the Python 2.6 case". `tox.ini` puts `-rrequirements.txt` in the shared `[testenv]`, so it applies to `py26-unittests` too | wrong fact |
| 8 | Says the nav model "supports depth" and deeper sections are "silently dropped" by the templates. `_generate_site_navigation` only ever builds two levels, and a config line with more than 3 items raises `ConfigurationError` | wrong fact |
| 9 | Puts `TOCParser` at line 55 of `toc.py`; the class is at line 53 (55 is its `__init__`) | slip |
| 10 | Lists `mkdocs.compat` among the imports of `utils.py`, then says it has "no MkDocs-internal imports" | slip |

## Settings

Semble 0.8.0 with one query (the question as asked); code, docs and config searched (219 files,
10,597 chunks; the lean index holds 311 files and 499 pieces); 40 places per round; seed line at Jev
score 1.9; go on until 5 seeds or 480 places (here the whole index is 393 places); the fill-up: when
the search ends under 5 seeds, the best-scored places under the line are taken as seeds, best
first, up to 5, no lower than 1.0 (`JEV_MIN_SCORE_LOW=1`); chains of 2 hops with triage; writer
DeepSeek v4.1 flash through OpenRouter.

## Result

| Q | Correctness | Completeness | Relevance | Clarity | Reasoning | Score | Seeds over the line | Seeds added |
|---|---|---|---|---|---|---|---|---|
| 1 | 10 | 8 | 9 | 9 | 9 | 45 | 0 | 3 |
| 2 | 10 | 8 | 9 | 9 | 10 | 46 | 3 | 2 |
| 3 | 9 | 6 | 8 | 8 | 8 | 39 | 2 | 1 |
| 4 | 10 | 8 | 7 | 7 | 8 | 40 | 0 | 5 |
| 5 | 10 | 8 | 9 | 9 | 9 | 45 | 7 | 0 |
| 6 | 10 | 8 | 9 | 8 | 9 | 44 | 1 | 4 |
| 7 | 8 | 7 | 9 | 8 | 8 | 40 | 1 | 2 |
| 8 | 7 | 5 | 7 | 8 | 7 | 34 | 6 | 0 |
| 9 | 10 | 10 | 9 | 8 | 10 | 47 | 8 | 0 |
| 10 | 9 | 8 | 9 | 8 | 9 | 43 | 1 | 4 |
| **Mean** | 9.3 | 7.6 | 8.5 | 8.2 | 8.7 | **42.3** | | |

Total: 423 of 500. All ten answers are presentable to an end user; Q8 is presentable but answers
only one of the reference's three points.

## What the fill-up did here

Seven of the ten questions ended under 5 seeds, and in all seven the whole index (393 places) was
scored. Bold = a place the reference answer uses that was not taken.

| Q | Seeds over the line | Seeds added (score) | Left just outside |
|---|---|---|---|
| 1 | 0 | `get_global_context` 1.59, `_build_page` 1.39, `build_pages` 1.02 | `get_page_context` 0.81 (under the floor) |
| 2 | 3 | `.travis.yml` `matrix.allow_failures` 1.80, `matrix` 1.79 | `python` 1.72, `install` 1.54, `script` 1.47; **`integration.py` `main` 0.52** |
| 3 | 2 | `PY26` 1.44 | **`compat.py` `PY2` 0.98**, **`convert_markdown` 0.98** (both 0.02 under the floor) |
| 4 | 0 | `_build_page` 1.58, `ensure_utf` (a test helper) 1.36, `compat.py` 1.23, `convert_markdown` 1.17, `toc.py` 1.12 | `handle_data` 0.97; **`load_config` 0.39**, **`write_file` 0.10** |
| 5 | 7 | – | `RelativePathExtension` 1.87, `Page` 1.83, **`get_global_context` 1.81** |
| 6 | 1 | `is_markdown_file` 1.23, `ConfigEventHandler.on_any_event` 1.20, `source_files` 1.18, `BuildEventHandler.on_any_event` 1.16 | `SiteNavigation.__init__` 1.13, **`load_config` 1.03**; **`copy_media_files` 0.63** |
| 7 | 1 | `setup.py` whole file 1.18, `PY26` 1.01 | `name` 0.78 (under the floor); **`tox.ini` 0.42** |
| 8 | 6 | – | 13 theme `nav.html` at 1.87, **`_generate_site_navigation` 1.85**, `SiteNavigation` 1.85, **`walk_pages` 1.81** |
| 9 | 8 | – | `TableOfContents` 1.89, `AnchorLink` 1.66 (attached by the chain) |
| 10 | 1 | `normalise_path` 1.89, `RelativePathTreeprocessor` 1.87, `relative_path_ext.py` whole file 1.86, `validate_config` 1.81 | `run` 1.80, `FileContext` 1.79, **`create_relative_media_url` 1.72**, **`get_url_path` 1.56** |

- Q1 and Q4 had no seed over the line and scored 45 and 40.
- Q1, Q3 and Q7 stopped at 3 seeds because the next place was under the floor of 1.0. In Q3 the two
  places the reference uses sat at 0.98.

## Cost and time

| Q | Seeds | Places scored | Chain verdicts | Bodies to the writer | Writer input (tokens) | Total time | Jev cost |
|---|---|---|---|---|---|---|---|
| 1 | 3 | 393 | 30 | 3 | 1,810 | 25.4 s | $0.0463 |
| 2 | 5 | 393 | 30 | 5 | 1,268 | 17.8 s | $0.0604 |
| 3 | 3 | 393 | 9 | 4 | 1,198 | 14.5 s | $0.0275 |
| 4 | 5 | 393 | 35 | 5 | 2,374 | 19.4 s | $0.0617 |
| 5 | 7 | 40 | 50 | 13 | 5,220 | 13.8 s | $0.0372 |
| 6 | 5 | 393 | 47 | 5 | 2,472 | 25.3 s | $0.0648 |
| 7 | 3 | 393 | 7 | 4 | 1,467 | 20.8 s | $0.0275 |
| 8 | 6 | 120 | 93 | 32 | 6,736 | 15.2 s | $0.0455 |
| 9 | 8 | 80 | 15 | 11 | 2,398 | 14.2 s | $0.0028 |
| 10 | 5 | 393 | 26 | 6 | 3,506 | 17.6 s | $0.0285 |
| **Mean** | | | | | **2,845** | **18.4 s** | **$0.040** |

Q1 includes building the index (cutting 3.5 s, index 2.17 s).

This is the smallest repository so far and the smallest writer input, but the second highest Jev
cost. Two reasons, both from the log:

- Seven questions scored the whole index (about $0.027 each).
- The chain cost up to $0.043 a question. The 15 themes hold copies of the same files, and the
  chain gave a verdict to each copy: in Q4, 15 copies of `highlight.pack.js` (33 parts each); in
  Q8, 13 `nav.html`, 15 `toc.html` and 15 `base.html`. The seed scoring folds identical bodies
  ("duplicates scored once"); the chain folds them only after the verdicts ("20 duplicate bodies
  folded" in Q8). The copies also got different verdicts for the same text: of the 13 identical
  `nav.html`, 8 were accepted and 5 rejected.

## Where the 77 lost marks went

| Blame | Marks | Where |
|---|---|---|
| Writer | 47 | Q1 3, Q2 2, Q3 7, Q4 7, Q5 3, Q6 4, Q7 6, Q8 7, Q9 3, Q10 5 |
| Judge | 30 | Q1 2, Q2 2, Q3 4, Q4 3, Q5 2, Q6 2, Q7 4, Q8 9, Q10 2 |
| Search | 0 | Every place the references use was offered and scored |
| Chain | 0 | |

- **Writer (47).** Lists of what was "reached but not read" close nine of the ten answers. Q3 and
  Q7 say the evidence does not state why Markdown is capped under 2.5 on Python 2.6, where the
  reference states it. Q4 is long, lists the line of every symbol in `toc.py` and counts a test
  helper as a core component. Q7 and Q10 carry "(evidence N)" labels. Q7 has the wrong claim about
  Python 2.6 and `requirements.txt`. Q8 spends two of its four sections on the page table of
  contents and on `_indent_print`, which are not the site navigation.
- **Judge (30).** In every case the place was offered by Semble and scored too low.
  - Q8 (9): `_generate_site_navigation` scored 1.85 and `walk_pages` 1.81, under the line, while
    `_iter` (1.92) and `_parse_html_table_of_contents` (1.91) were over it. With 6 seeds there was
    no fill-up. The chain then reached `_generate_site_navigation` and judged it "continue" with
    keep 0.49, so its body was not attached. The reference's first point (only two levels are ever
    built) and third point (`walk_pages` calling `set_active` for every page) are in those bodies.
  - Q3 (4): `compat.py` and `convert_markdown` at 0.98, under the fill-up floor.
  - Q7 (4): `tox.ini` scored 0.42 as a seed and keep 0.38 in the chain, so the writer wrote about
    it without its text.
  - Q1 (2), Q2 (2), Q4 (3), Q5 (2), Q6 (2), Q10 (2): one place each that completes the answer,
    scored under the places taken (see the fill-up table).

## Where the seeds sat in Semble's ranking

| Q | Places scored | Ranks of the seeds over the line | Ranks of the seeds added | Bodies added by the chain |
|---|---|---|---|---|
| 1 | 393 | – | 1, 4, 8 | 0 |
| 2 | 393 | 6, 22, 65 | 25, 26 | 0 |
| 3 | 393 | 11, 21 | 3 | 1 |
| 4 | 393 | – | 1, 2, 4, 158, 176 | 0 |
| 5 | 40 | 1, 3, 6, 15, 16, 27, 32 | – | 6 |
| 6 | 393 | 32 | 27, 63, 87, 102 | 0 |
| 7 | 393 | 9 | 1, 10 | 1 |
| 8 | 120 | 61, 64, 84, 88, 114, 115 | – | 26 |
| 9 | 80 | 4, 6, 7, 32, 57, 59, 60, 61 | – | 3 |
| 10 | 393 | 4 | 9, 14, 58, 59 | 1 |

## Observations

1. **Config files did well here.** Q2 is answered from `tox.ini` (2.96), `.travis.sh` (2.72) and
   `.travis.yml` (2.37) and scored 46, the second best of the ten. It also found that
   `allow_failures` says `TOXENV` where the rest says `TOX_ENV`, which the reference does not
   mention. `setup.py` `install_requires` scored 2.94 and 2.46 in Q3 and Q7. In earlier
   repositories config was scored low.
2. **The helper line kept out a needed body a fifth time.** `_generate_site_navigation` in Q8 had
   keep 0.49. Earlier cases: 0.49, 0.48, 0.49, 0.48.
3. **Copies of the same file cost chain calls.** See "Cost and time". This is a cost point, not an
   accuracy point: no mark was lost to it.
4. **Whole-file pieces were useful again.** `tox.ini`, `.travis.sh`, `compat.py` (Q4: the
   `text_type` and `binary_type` definitions are module-level code) and `toc.py` (Q9: the docstring
   with the four steps) were each the place that held the answer.
5. **"Why does X fail to scale" (Q6, Q8).** Q6 scored 44: the cause is in one function and the
   judge found it. Q8 scored 34: the cause is spread over three places and the two that matter
   were 0.05 and 0.09 under the line.

## Fifteen repositories, all with the fill-up

| | sphinx | numba | pennylane | yt-dlp | checkov | frictionless-py | web3.py | sanic | seaborn | xarray | docker-py | tox | pint | jsonargparse | mkdocs |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Mean score | 45.3 | 44.8 | 45.5 | 45.8 | 38.9 | 45.6 | 42.8 | 43.8 | 43.2 | 42.9 | 45.0 | 43.6 | 45.1 | 44.8 | 42.3 |
| Questions with no seed over the line | 0 | 0 | 2 | 0 | 4 | 2 | 4 | 1 | 2 | 1 | 0 | 1 | 1 | 0 | 2 |
| Mean time | 14.5 s | 16.1 s | 14.5 s | 14.8 s | 11.4 s | 13.7 s | 12.6 s | 15.2 s | 13.1 s | 12.4 s | 9.0 s | 12.7 s | 10.5 s | 13.4 s | 18.4 s |
| Mean Jev cost | $0.069 | $0.043 | $0.030 | $0.037 | $0.0125 | $0.022 | $0.024 | $0.025 | $0.016 | $0.025 | $0.012 | $0.017 | $0.014 | $0.018 | $0.040 |
| Mean writer input (tokens) | 13,585 | 42,455 | 19,449 | 28,208 | 5,971 | 10,817 | 15,071 | 26,571 | 8,933 | 14,058 | 10,477 | 12,106 | 11,462 | 19,089 | 2,845 |

The yt-dlp time, cost and input figures are from its first run; only its Q8 was rerun with the fill-up.

One hundred and fifty questions, fifteen repositories, with the fill-up: 6,594 of 7,500, a mean of **44.0**.

| | Questions | Score | Mean |
|---|---|---|---|
| With at least one seed over the line | 130 | 5,821 of 6,500 | 44.8 |
| With no seed over the line (fill-up only) | 20 | 773 of 1,000 | 38.65 |