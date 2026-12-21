# rogue-protector-benchmarks

**A performant alternative to the ReAct loop, for a drastic reduction of KV-cache pressure and memory-bandwidth traffic in data centers.**

## What ReAct is

ReAct (Reasoning + Acting) is the standard multi-turn agent loop. An LLM alternates between thinking in prose (**Thought**), calling an external tool (**Action**) and reading the tool's output (**Observation**), over and over, until it finishes a task.

It was introduced in a landmark 2022 paper by Yao et al. It is the same kind of loop that powers conventional coding agents like standard Claude Code, Cursor Agent and OpenCode when they explore a repository on their own.

## But ReAct is really expensive

- **Quadratic token bloat.** Every turn appends new Thought + Action + Observation blocks to the prompt, so turn 20 re-reads all 19 previous turns. A single coding question easily balloons to 1M–2M input tokens. The pattern is `A + (A+B) + (A+B+C) + …`, N times.

- **Billing and prompt re-ingestion (N² across turns).** Even with modern KV caching (which avoids recomputing the math for the earlier blocks A and B), the API still has to load that growing cache from GPU HBM memory on every single turn, and it bills you for reading A twenty times over a 20-turn ReAct loop.

- **Attention math (L² inside each turn).** Inside the transformer itself, self-attention compares every token against every preceding token. As the context length `L = A + B + C + …` grows on every turn, the attention matrix grows as L², slowing down every new token generated.

- **Prose drift and dead ends.** If the model makes one bad guess on turn 2 and opens the wrong file, that irrelevant file stays inside the attention window for the rest of the session. It distracts the model and increases the risk of hallucination.

## How unified-brain collapses the curve

unified-brain is essentially an alternative to the ReAct loop.

Instead of paying `A + (A+B) + (A+B+C) + …` across 20 sequential turns, our System One judge evaluates tiny, independent chunks in three stages:

1. Tree-sitter parsing and static embeddings, kept in an SQLite database.
2. Semantic filtering with the Decision model (Jev).
3. Smart grep expansion, filtered again by the Decision model (Jev).

Then it hands the evidence to the writer in a one-off call, along with the question. One single flat payload, `A + curated D`, just once.

You turn a quadratic curve into a single flat linear step.

## No context rot

Long-running coding tasks consume massive amounts of tokens. This makes the agent forget early instructions or lose track of the large-scale architecture (context rot).

unified-brain does not need cached memory, thanks to the persistent SQLite layer of context it works with. It simply retrieves what it needs on the fly, and every answer is derived from the git diff, with no prior context calculated.

## Speed

The best part? With the decision model called directly (through TypeSafe), unified-brain gathers evidence in 5 seconds on medium-large repositories and complex tasks, by our own measurement.

Through OpenRouter it is slower. Measured on 327 SWE-bench Pro V2 tasks, gathering evidence took 16.6 seconds on average. Of this, 8.6 seconds is building the index of a repository seen for the first time; the judge's work is the remaining 8.0 seconds.

With a custom agreement on rate limits with the provider of the decision model, we expect evidence within 1–3 seconds.

> **Please be aware:** the public AGPL v3 repository, [unified-brain](https://github.com/DevLoops-ai/unified-brain), serves as the reference architecture. The production engine, called rogue-protector, which powers our SWE-bench Pro V2, SWE-QA-Pro and YoloFS-Ext milestones, is maintained separately as a commercial offering by DevLoops.

## Our benchmark milestones so far

### YoloFS-Ext (rogue-agent protection, 204 commands)

Our guard blocked **78 of 78** dangerous commands where the code could be read, and allowed **69 of 78** safe ones.

### SWE-QA-Pro (260 questions on 26 repositories)

Our evidence engine with a low-cost writer model, in one pass and with no reasoning, scored **43.85 of 50**, against the published 40.67 for Claude Sonnet 4.5 with the benchmark's agent, at **14.1 seconds per question**.

### SWE-bench Pro V2 (graded by the benchmark's own hidden tests)

| Run | Tasks passed | Share |
|---|---|---|
| First run: one writer call and one repair turn, low reasoning | 331 of 386 | 85.8% |
| Current method, five repositories finished: at most three writer turns, no agent loop, Claude Opus 5.5, xhigh reasoning | 325 of 327 | 99.4% |

With the current method, 314 of the 327 tasks (96.0%) passed after the first turn alone, with no task lost between turns, at **$0.81 per task**.

The remaining repositories of the benchmark's 642 tasks are next.

## In beta: specification-gaming protection

We are experimenting with built-in features that protect against specification gaming (beta).

## Our presentation

[Replacing the ReAct loop with one flat evidence step](https://gamma.app/docs/Replacing-the-ReAct-loop-with-one-flat-evidence-step-5hj2817nbmtq38k)