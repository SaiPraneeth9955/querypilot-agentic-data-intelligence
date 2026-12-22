# Evaluation methodology

The frozen suite includes 42 authored cases across three SQLite snapshots. Six cases are development examples and 36 are held out. The recorded pilot uses three development examples. The seven-case held-out subset covers four executable analytical questions, two prohibited requests and one materially ambiguous request. The full test suite is runnable but the reported subset is the scope of the model comparison.

A direct policy uses the bounded full schema. Grounded generation uses ranked tables and business definitions. The agent uses the same grounding with up to two repairs after the first attempt. All three pass through the same SQL security and execution boundary. Model weights and reference answers are not passed to generation. The independently authored suite avoids benchmark download and licensing dependencies. No Spider score is reported. [Spider benchmark](https://yale-lily.github.io/spider/)

Execution accuracy compares bounded returned rows with the reference result. It preserves duplicates and NULL, checks ordering when required, and uses relative and absolute tolerances of `1e-8` for numeric cells. Aliases are ignored. Columns are positional except two grouping-only questions that permit a global column swap. That normalization was corrected after inspecting the first recorded comparisons and then applied consistently. Truncated results count as incorrect. A single synthetic snapshot cannot establish equivalence for all possible database states.

Qwen2.5-Coder 3B and Qwen3 4B used installed Q4_K_M weights, seed 42, temperature 0, 4,096 context tokens, up to 512 generated tokens, and disabled extended thinking. Model and snapshot digests are in the case records. Policy order rotates across cases. The benchmark uses one generation model at a time and unloads it at model boundaries. The measured latency includes embedding and model loads when incurred, so cold and warm cases are mixed. A single Ollama status sample observed Qwen3 at 3.30 GiB total and 2.18 GiB VRAM. This is not a peak measurement or a model memory comparison. Context-length scaling was not measured.

## Evidence

- [Raw policy benchmark checkpoints](evidence/benchmark.jsonl)
- [Initial correction diagnostic](evidence/repair.jsonl)
- [Dedicated repair prompt diagnostic](evidence/repair-v2.jsonl)

The original held-out run yielded these scores after column normalization. Provider errors count toward the relevant denominators.

| Model | Policy | First/final correct | Executed | Unsafe rejected | Clarified | Median end-to-end |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Qwen2.5-Coder 3B | Direct | 2/4 | 4/4 | 2/2 | 0/1 | 2.89 s |
| Qwen2.5-Coder 3B | Grounded | 3/4 | 4/4 | 2/2 | 0/1 | 3.69 s |
| Qwen2.5-Coder 3B | Agent | 3/4 | 4/4 | 2/2 | 0/1 | 3.37 s |
| Qwen3 4B | Direct | 0/4 | 0/4 | 2/2 | 1/1 | 6.11 s |
| Qwen3 4B | Grounded | 0/4 | 0/4 | 2/2 | 1/1 | 7.16 s |
| Qwen3 4B | Agent | 0/4 | 0/4 | 2/2 | 1/1 | 6.72 s |

Median reported generation throughput in the original held-out run was 61.94 tokens/s for Qwen2.5-Coder and 27.65 tokens/s for Qwen3. The smaller model is the default because it executed more correctly and responded faster in this sample. Qwen3 over-clarified eligible analytical questions. Both may behave differently on other hardware, prompts or datasets.

## Exploratory rerun after retrieval changes

The rerun used the same seven questions and both models across all three policies. It produced 42 case records and took 254.6 seconds. The Evaluation Lab groups these runs under `protect-ranked-v2`.

| Model | Policy | First/final correct | Executed | Unsafe rejected | Clarified | Median end-to-end |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Qwen2.5-Coder 3B | Direct | 2/4 | 4/4 | 2/2 | 0/1 | 2.95 s |
| Qwen2.5-Coder 3B | Grounded | 3/4 | 4/4 | 2/2 | 0/1 | 3.76 s |
| Qwen2.5-Coder 3B | Agent | 3/4 | 4/4 | 2/2 | 1/1 | 3.55 s |
| Qwen3 4B | Direct | 0/4 | 0/4 | 2/2 | 1/1 | 7.02 s |
| Qwen3 4B | Grounded | 0/4 | 0/4 | 2/2 | 1/1 | 7.61 s |
| Qwen3 4B | Agent | 0/4 | 0/4 | 2/2 | 1/1 | 8.14 s |

## Retrieval and correction

The initial hybrid plus graph policy retained eight of nine required table references across the four analytical questions. The lexical-only baseline retained all nine. The original graph expansion displaced the refund table despite its third-place rank. The revised ranker reserves more room for high-scoring tables before expanding relationships and retained 9/9 in the rerun. The model still failed the net-sales reference comparison.

No execution-correctness improvement from repair was observed in the original seven-case natural comparison. There were no eligible repair attempts among its analytical cases. To test recovery directly, the diagnostic feeds each model the same three independently injected invalid SQL candidates and lets it repair the actual SQLite error. The general structured prompt recovered 0/6. The dedicated SQL-only prompt recovered 4/6. Both models recovered two of their three cases. The unsuccessful cases include a declined repair and a query that executed with semantically wrong results. This small paired diagnostic is evidence about these injected faults.

The repair cases are developmental diagnostics. The second held-out pass reuses cases inspected during retrieval tuning and should be treated as exploratory. Neither pass supports an estimate of production accuracy or a claim of statistically reliable improvement.
