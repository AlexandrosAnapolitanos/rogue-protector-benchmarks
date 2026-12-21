# SWE-QA-Pro: yt-dlp/yt-dlp

Run of 6 December 2026 on the rogue-protector QA.

## What was measured

- Benchmark: SWE-QA-Pro (`TIGER-Lab/SWE-QA-Pro-Bench`), 260 questions on 26 repositories.
- This file: the 10 questions of `yt-dlp/yt-dlp` at commit
  `f2a4983df7a64c4e93b56f79dbd16a781bd90206` (1,232 files, 1,151 of them Python).
- Marking sheet: the benchmark's own. Five marks from 1 to 10 against the reference answer
  (correctness, completeness, relevance, clarity, reasoning), summed to a score out of 50.
- Each question was asked once, all ten on the same settings as the sphinx, numba and pennylane runs.

## Two limits on these figures

1. **The judge is not the benchmark's judge.** The benchmark marks with OpenAI `gpt-5-2025-08-07`.
   These answers were marked by Claude, using the same sheet, and the concrete claims of every answer
   were checked in the source at the benchmark commit.
2. **10 questions of 260, one repository of 26.** The published figure for the whole benchmark
   (40.67, Claude Sonnet 4.5 with the benchmark's agent) is not the same measurement.

## Settings

Same as `swe-qa-pro-sphinx.md`: Semble 0.8.0 with one query (the question as asked); code, docs and
config searched (1,188 files, 18,153 chunks); 40 places per round; seed line at Jev score 1.9; go on
until 5 seeds or 480 places; chains of 2 hops with triage; writer DeepSeek v4.1 flash through OpenRouter.

## Result

**45.7 of 50** (457 of 500).

| Q | Correct | Complete | Relevant | Clear | Reasoning | Score | False claims about the code |
|---|---|---|---|---|---|---|---|
| 1 | 9 | 9 | 9 | 8 | 10 | 45 | 1 (a class name) |
| 2 | 8 | 7 | 8 | 8 | 9 | 40 | 2 (class names) |
| 3 | 10 | 9 | 10 | 9 | 10 | 48 | 0 |
| 4 | 9 | 8 | 10 | 10 | 10 | 47 | 1 (a line number) |
| 5 | 10 | 9 | 10 | 8 | 10 | 47 | 0 |
| 6 | 9 | 10 | 9 | 8 | 10 | 46 | 1 (a package name) |
| 7 | 9 | 8 | 9 | 7 | 9 | 42 | 1 (a count) |
| 8 | 10 | 9 | 10 | 9 | 10 | 48 | 0 |
| 9 | 10 | 9 | 9 | 9 | 10 | 47 | 0 |
| 10 | 10 | 8 | 10 | 9 | 10 | 47 | 0 |
| **Mean** | **9.4** | **8.6** | **9.4** | **8.5** | **9.8** | **45.7** | |

- Every question got at least 3 seeds. No answer was written without evidence.
- The six false claims are all a wrong name or number beside correct content:
  - Q1: `YoutubeExtractor` for `YoutubeIE`.
  - Q2: `IqiyiIE._real_extract` for `IqIE._real_extract`; `VKIE._extract_formats` for
    `VKPlayBaseIE._extract_formats`. Both files hold several classes.
  - Q4: the message is put at line 58; it is on line 63.
  - Q6: the plugin finder is said to serve `yt_dlp.extractor`; the code says `yt_dlp_plugins.extractor`.
  - Q7: "~1800 extractor modules"; there are 996 modules and 1,846 classes.

## Cost and time

| Q | Seeds | Places scored | Bodies to the writer | Writer input (tokens) | Total time | Jev cost |
|---|---|---|---|---|---|---|
| 1 | 6 | 80 | 20 | 46,773 | 23.6 s | $0.041 |
| 2 | 10 | 40 | 15 | 25,133 | 14.2 s | $0.018 |
| 3 | 5 | 40 | 14 | 9,763 | 12.9 s | $0.056 |
| 4 | 5 | 440 | 9 | 5,762 | 10.4 s | $0.026 |
| 5 | 5 | 40 | 17 | 7,606 | 14.2 s | $0.012 |
| 6 | 8 | 40 | 30 | 59,443 | 18.2 s | $0.048 |
| 7 | 5 | 40 | 16 | 26,966 | 14.3 s | $0.048 |
| 8 | 3 | 480 | 4 | 3,435 | 10.3 s | $0.027 |
| 9 | 5 | 240 | 32 | 84,544 | 15.8 s | $0.073 |
| 10 | 8 | 80 | 21 | 12,650 | 13.6 s | $0.016 |
| **Sum** | 60 | 1,520 | | 282,075 | **147.5 s** | **$0.365** |
| **Mean** | | 152 | | 28,208 | **14.8 s** | **$0.037** |

Q1 includes the first index build and cut of the repository (index 2.37 s, cutting 3.72 s for 1,232 files).
The writer's own cost is not in these figures; it was not recorded.

## Where the 43 lost marks went

| Cause | Marks | What it is |
|---|---|---|
| Writer | 26 | Wrong class names and numbers, "(evidence N)" labels, lists of what was not read, length |
| Chain | 11 | `FormatSorter` not reached from the manifest parsers (Q2); a test and two more raise sites (Q4); the list of properties a lazy stub keeps (Q7) |
| Search (Semble) | 6 | `_extract_wowza_formats` (Q2); `--alias` (Q5); `--proxy`, `YoutubeDL.proxies`, the curl handler (Q10) |
| Judge (Jev) | 0 | |

## Where the seeds sat in Semble's ranking

| Q | Places scored | Ranks of the seeds that passed | Leads added by the chain |
|---|---|---|---|
| 1 | 80 | 6, 16, 35, 44, 51, 61 | 14 |
| 2 | 40 | 2, 3, 4, 11, 12, 14, 19, 20, 32, 33 | 5 |
| 3 | 40 | 5, 7, 11, 30, 31 | 9 |
| 4 | 440 | 24, 25, 27, 130, 410 | 4 |
| 5 | 40 | 6, 12, 13, 16, 26 | 12 |
| 6 | 40 | 1, 2, 9, 10, 14, 15, 16, 19 | 22 |
| 7 | 40 | 1, 2, 5, 13, 14 | 11 |
| 8 | 480 | 3, 11, 16 | 1 |
| 9 | 240 | 45, 58, 82, 202, 203 | 27 |
| 10 | 80 | 4, 5, 6, 45, 46, 62, 75, 76 | 13 |

Of the 60 seeds, 45 sat in the first 40 places.

## What going past the first 40 places did

Five questions went past 40. The effect was not the same in each.

| Q | Seeds in the first 40 | Seeds found after | What the later seeds were |
|---|---|---|---|
| 9 | 0 | 5 | The whole answer. Best seed (`_extract_formats_and_subtitles`, 2.42) at rank 202. Without the rule: no evidence. |
| 1 | 3 | 3 | `_default_format_spec`, `process_video_result`, `InfoExtractor`: the entry point of the answer. |
| 10 | 3 | 5 | `make_socks_proxy_opts`, `UrllibRH`, its `_send`: sections 5 and 6 of the answer. |
| 4 | 3 | 2 | Two `_send` methods that raise the error (ranks 130 and 410). Side matter: the first three seeds held the answer. 400 more places scored for them. |
| 8 | 3 | 0 | Nothing. 440 more places scored for no seed; the first seed (2.97) was the answer. |

Q4 and Q8 are the two "where is this one thing" questions. In both, the top seed scored 2.97 or more.

## Q8 again, with the fill-up

Later the same day one rule was added: when the search ends with fewer than 5 seeds, the best-scored
places under the line are taken as seeds, best first, up to 5, no lower than a score of 1.0
(`JEV_MIN_SCORE_LOW=1`). Q8 is the only yt-dlp question that had ended under 5 seeds, so it is the
only one the rule touches. It was asked again.

| | First run | With the fill-up |
|---|---|---|
| Score | 48 | 49 |
| Seeds | 3 | 5 |
| Bodies to the writer | 4 | 6 |
| Writer input | 3,435 tokens | 13,655 tokens |
| Total time | 10.3 s | 14.4 s |
| Jev cost | $0.027 | $0.048 |

| Place | First run | Second run |
|---|---|---|
| `teachable.py` `_real_extract` | 2.97, seed | 2.95, seed |
| `teachable.py` `TeachableIE` | 2.96, seed | 2.95, seed |
| `screencast.py` `_real_extract` | 2.05, seed | 1.92, seed |
| `common.py` `_search_regex` | 1.81, rejected | 1.73, seed |
| `common.py` `InfoExtractor` | 1.27, rejected | 1.25, seed |

The answer is the same in substance, with one addition the reference also has: where `ExtractorError`
is imported. The two added seeds are beside the question; the writer did not use them and wrote
nothing about them. They cost four times the reading and 4 seconds for 1 mark.

With this rerun in place, yt-dlp stands at 458 of 500, a mean of 45.8. All other figures in this
file are from the first run.

## Observations

1. **The wide repository did not break the search.** About a thousand files that look alike, and no
   question was left without a seed. Q9 is the only one Semble missed in the first 40, and the
   next-rounds rule recovered it.
2. **The judge held.** No right place was turned away by the 1.9 line. The pennylane failure did not repeat.
3. **The writer's new fault is naming.** When a file holds several classes (`iqiyi.py`, `vk.py`), the
   answer twice named the wrong one. The content attached to the name was right.
4. **Writer input is not tied to answer quality.** Q9 was fed 84,544 tokens for a 1,785-token answer;
   Q8 was fed 3,435 tokens. They scored 47 and 48.
5. **One error in the reference, not repeated by us.** The Q10 reference says `RequestDirector` is
   defined in `yt_dlp/networking/__init__.py`. It is only imported there; it is defined in
   `yt_dlp/networking/common.py`, as our answer says.

## Four repositories, same settings

| | sphinx | numba | pennylane | yt-dlp |
|---|---|---|---|---|
| Mean score | 43.9 | 44.1 | 40.7 | 45.7 |
| Questions with no seed | 0 | 0 | 2 | 0 |
| Mean of the questions that had a seed | 43.9 | 44.1 | 46.0 | 45.7 |
| Marks lost to the writer | 35 | 40 | 23 | 26 |
| Marks lost to the chain | 26 | 19 | 9 | 11 |
| Marks lost to the search (Semble) | 0 | 0 | 0 | 6 |
| Marks lost to the judge (Jev) | 0 | 0 | 61 | 0 |
| Mean time | 14.9 s | 16.5 s | 12.8 s | 14.8 s |
| Mean Jev cost | $0.069 | $0.040 | $0.028 | $0.037 |
| Mean writer input | 13,011 tokens | 41,991 tokens | 16,548 tokens | 28,208 tokens |

Forty questions, four repositories: 1,744 of 2,000, a mean of 43.6.