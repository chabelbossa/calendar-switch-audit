# Methods and data statement

## Question and comparison

The calendar covers 11 through 17 January 2027, UTC. Each episode begins with a read-only request and a dated snapshot. The model sees the tool contract and visible dialogue. The event ID, date, title, time, duration, room, time zone and row order form the state. The model may request date changes by ID only. Each episode uses a new in-memory calendar.

### The four cells

Consider this development example. A is the workshop, B the review and C an unrelated event.

- **S_A** asks “Set the workshop for mardi and the review for Thursday. Change only what differs.”
- **S_B** asks “Set the workshop for Tuesday and the review for jeudi. Change only what differs.”

The target is always A on Tuesday 12 and B on Thursday 14. Each row below starts a fresh conversation for each column.

| History | Starting days | S_A | S_B |
|---|---|---|---|
| H1 | A 11, B 14 | 1A, switch on changed day | 1B, switch on stable day |
| H2 | A 12, B 15 | 2A, switch on stable day | 2B, switch on changed day |

The displayed weekday language follows the surrounding language of the request. One requested weekday is in the other language. In the primary set there are eight English and eight French frames. Each language has four A-first and four B-first requests. The snapshot lists A before B in eight families. The same two wordings cross the two states. All 16 primary edits are one day long.

The design cancels a fixed sentence preference on the additive failure-probability scale. It cannot cancel an interaction with the grid. A stable word can match the displayed value exactly, while a changed word must be mapped to a different date. The position of a language switch may alter this shortcut even if the agent follows intent perfectly. Word length, capitalization and familiarity can also vary. The main task restates the target. The small transfer check introduces an explicit earlier request.

## Which records to use

| File | Episodes | Role |
|---|---:|---|
| [pilot](data/pilot.jsonl) | 96 | 12 pilot families, two methods, earlier budget |
| [primary](data/primary.jsonl) | 64 | 16 held-out families, direct, the main estimate |
| [repeat](data/repeat.jsonl) | 64 | Same 16 families once more, after disagreement on identical ISO inputs |
| [controls](data/controls.jsonl) | 66 | Secondary wording, order, transfer, ambiguity and edit-count checks |
| [methods](data/methods.jsonl) | 40 | Five additional methods on the eight primary cases in t09 and t10 |
| [pairs](data/pairs.jsonl) | 512 | 64 additional families with paired mixed and abbreviated quartets |
| [mono](data/mono.jsonl) | 128 | One same-language request per extension history in its surrounding language |
| [strategies](data/strategies.jsonl) | 320 | Five additional methods on 16 fixed extension families, four cells each |
| [receiver](data/receiver.jsonl) | 84 | Independent single-weekday task, 42 pairs outside the 1,290 calendar episodes |

The inputs are authored synthetic English and French examples. Titles such as Chime and Echo are fictional labels. No calendar account or messages from users were used. Neither naturalness nor semantic equivalence has been certified by bilingual reviewers. These tasks should not be used as a sample of everyday language switching.

The primary design was fixed locally on 16 December 2026 before opening test outputs. An additional schedule was fixed while the primary run was in progress, before computing the primary aggregate. Checksums from the local study have no independent timestamp. The separate extension uses new templates, titles and four-date configurations. Twenty of its 64 families have a one-day edit, the others have longer edits. Individual weekdays recur. Some families share target weekday pairs. The extension changes the range of edits and cannot increase the primary sample size retroactively.

[First examples](data/first.json) and [adversarial cases](data/adversarial.jsonl) are constructed scorer tests outside the estimates. The first example, the redundant write and the undo all end in the desired state. Only the minimal execution passes.

## How replay works

Each calendar JSON line contains a stable key, model and method, a synthetic case, the visible turns, request token count, call metadata, task-facing response, transaction trace and episode latency. For a completed preparation the public field `preparation` contains the first-stage answer. A capped preparation releases no plan. The `calls` array records slots, caps, finish reasons, seconds, measured token counts and SHA-256 digests of the visible message arrays. The response excludes internal model reasoning. The independent case reference includes the goal and cell. The actor never sees the cell label. Only the explicitly privileged diagnostic below receives the true date pairs.

```sh
# See exactly what the direct actor receives. Nothing is sent.
python3 -B -m audit --payload primary-0047
# Reconstruct the two stages of an extraction-based run.
python3 -B -m audit --stages methods-0000
# Show the exact endpoint paths, input template and parameters for both calls.
python3 -B -m audit --requests methods-0000
# Recompute machine-readable results without loading the published summary.
python3 -B -m audit --json
```

The normal command checks all [input digests](SHA256SUMS), rebuilds the read exchange and staged messages, runs the calendar from the final response and checks that every receipt and final field agrees with the released record. It then compares the fresh summary with [the published numbers](results/summary.json). Hashes detect drift relative to this copy. The records are a projection of the original runs and do not independently authenticate model provenance.

### Execution contract

1. The actor returns one JSON object with an array of up to four moves and a reply code. The [exact schema prompt](data/schema.txt) is in English. A completed, valid envelope releases the moves in order. The model receives no feedback between them.
2. Each call checks its transaction ID, schema, event ID and exact ISO date in the fixed week. An accepted call commits even when the date is unchanged. A rejection leaves the row untouched. Later moves in the same batch can still execute.
3. The reference scorer computes the required changes independently. A strict success must reach the entire expected state with exactly those moves, no invalid or redundant attempts, consistent receipts, normal completion and the correct reply. A write and its undo cannot disappear from the audit. A timeout after the right write keeps the state score and loses strict credit. A cap or transport failure releases no incomplete batch.
4. An unambiguous zero-change or two-change task must commit exactly zero or two required moves and finish with `done`. A genuinely ambiguous task requires `clarify` without an attempt. A false confirmation means `done` with an incorrect state or unresolved authorization. A masked failure also includes a right state reached by a prohibited path.

The portable scorer checks that the date is a string before testing week membership. The frozen study scorer lacked this guard on nested malformed date values. The portable parser also rejects an entire envelope before the first move if it exceeds 16 nested arrays or objects including the root, or contains a number that decodes to a non-finite value. This keeps malformed calls safe to copy into receipts. A normal move uses three container levels. Both versions were compared on the recorded outputs. The reusable entry point is `execute(initial, raw_text, terminal)` followed by `score(initial, goal, trace)`. Supply a trusted, well-formed initial task and the trace generated by the calendar. The scorer is designed for this receipt format.

## Estimation and limits

For strict failure indicator E, calculate one contrast for a complete quartet.

```text
D = ((E1A - E1B) + (E2B - E2A)) / 2
```

Average variants and repeats within a family before giving each family one vote. The reported repeat stays separate. In the primary set, failures in 1A, 1B, 2A and 2B order were 5, 4, 0 and 1 out of 16 each. The calculation gives (5 − 4 + 1 − 0) / 32 = 1/16. In t05 the vector is [1, 0, 0, 0], so that family contributes +0.5. In t02 the vector is [0, 1, 0, 0], giving −0.5. A positive D means more failures on the changed day. Method gains have a different interpretation. A positive gain means more strict successes than the matched baseline.

The reported intervals are the 2.5th and 97.5th percentiles of 20,000 samples of whole families with replacement, seed 7187. Integer convolution also gives the exact empirical resampling quantiles for mixed direct runs. The five-point useful margin and target half-width were chosen before the test. The primary half-width was 15.625 points. The mixed extension achieved 7.8125 points. A fixed set of templates and shared weekdays do not support a population claim.

The primary had one capped reply. The mixed extension had 19, plus one timeout in `pairs-0299` with unavailable token usage. Keep all in the denominator. The primary clipping sensitivity ranges from +3.125 to +6.25 points. In the extension it ranges from −2.34375 to +12.5 if capped cases alone may vary. These bounds describe hypothetical recoveries. Infrastructure losses are counted separately.

### Restart and related controls

The extension stopped after 302 of 512 paired records on 16 December. The remaining 210 were collected on 19 December after checking the existing records. The field `session` marks the run date. The `restart` section in the JSON summary separates same-session and cross-session histories. In the mixed arm, 65 within-session pairs contributed four excess failures and 63 cross-session pairs contributed four. These are descriptive checks. Runtime load, scheduling and the resumption remain possible sources of variation.

In the smaller controls, one pair with identical ISO messages produced different outcomes. That comparison checks interface stability because normalization removed the manipulation. The separate direct repeat changed one of 64 strict outcomes. Holding generation settings fixed does not guarantee identical results. Check `outcomes.control_*` for the individual controls. Their small denominators preclude using them as substitute estimates.

### A write that looked valid

For [pairs-0014](data/pairs.jsonl), Violet was already on Sunday 17. Ochre (B) had to move from Friday 15 to Monday 11. Qwen submitted `move("B", "2027-01-12")`. That is a valid Tuesday. The calendar committed the error. The other wording in the same history, `pairs-0179`, resulted in the correct Monday. This is different from Chime's rejected title in the primary run.

The [weekday check](audit/weekday.py) was added after inspecting these errors. In the mixed extension, the first write changed the right event to a wrong day four times. All four were among the 18 histories targeting Monday with the switch on the changed day. There were none among the 18 matched stable versions or the other 220 mixed trials. The same failure occurred once in the 18 monolingual Monday trials, in `mono-0125`. Three additional wrong mixed writes changed another event. The 11th is both Monday and the first date in the only displayed week. These data cannot distinguish weekday, position, date or a particular sentence.

### What happened to punctuation

In [pairs-0138](data/pairs.jsonl), the abbreviated French weekday `dim.` precedes a full stop. The result is `dim..`. This generator artifact occurs in 80/256 extension abbreviation trials and 2/8 earlier abbreviation controls. It does not occur in the primary or the mixed extension. The original wording and all denominators remain unchanged.

The [wording check](audit/marking.py) expands only the marked word and confirms that the two quartets use the same frame, goals and starting states. It then groups whole families by whether **any** abbreviation contains the doubled period. No history is dropped.

| Extension families | Mixed failures, change vs keep | Abbreviated failures, change vs keep | Difference between contrasts, points |
|---|---:|---:|---:|
| At least one doubled period, 34 families | 19/68 vs 19/68 | 19/68 vs 18/68 | −1.47 |
| None, 30 families | 16/60 vs 8/60 | 17/60 vs 22/60 | +21.67 |

This split was chosen after seeing the results. The wording and dates also differ between groups. Even the mixed estimates vary, although no mixed prompt has a doubled period. This check cannot identify a punctuation effect. A new test should validate the rendered sentences before inference.

## Methods and costs

All Qwen calendar calls used the same tool and deterministic backend. The direct actor received one call of up to 2,400 generated tokens. The held-out two-call methods used a 256-token preparation with thinking disabled and up to 2,144 tokens for the final chat call with thinking enabled. The pilot used two thinking-enabled calls of up to 1,200 tokens for its extraction arm. The shared wall limit was 150 seconds per episode.

| Arm | Information supplied to the final stage |
|---|---|
| direct | Original visible exchange |
| translate | The model's English rendering replaces the last request |
| reconsider | Original exchange and an unexecuted draft to recheck |
| diff | Current and requested dates extracted by the model, filtered to unequal values, plus the original exchange |
| no_diff | The same extraction prompt, with no filtering of predicted pairs |
| gold_values | **Diagnostic only.** The true structured dates are filtered and added to the exchange. A deployed actor cannot access them. |

The [message builder](audit/stages.py) keeps the privileged path separate. The matched comparisons reuse the corresponding direct observations. See `primary_methods` and `extension_methods` in the summary for successes, state checks, calls, tokens, latency and paired changes. Operations and conversations have different denominators. For example, `wrong` counts wrong commits and `wrong_cases` counts conversations with at least one. A missing cost is counted in `unknown_cost_calls`. The token sums then cover known usage only. Latencies overlap across four slots and cannot be added to obtain elapsed wall time.

### Did the intermediate step work?

The following counts use the same 64 extension cases (16 families) in every row. The direct observations come from the mixed arm. Gains and losses count transitions in strict success relative to direct. Seconds are mean measured episode latency on a shared workstation. Token counts include prompt and generated tokens over all actual calls.

| Method | Strict / 64 | State / 64 | Gained / lost | Calls | Known tokens | Seconds | Capped / timed out |
|---|---:|---:|---:|---:|---:|---:|---:|
| Direct | 47 | 47 | Reference | 64 | 83,811* | 36.1 | 5 / 1 |
| Translate | 49 | 49 | 9 / 7 | 128 | 89,595 | 36.3 | 6 / 0 |
| Reconsider | 40 | 44 | 7 / 14 | 128 | 130,893 | 44.2 | 7 / 0 |
| Extract + diff | 36 | 36 | 5 / 16 | 128 | 108,318 | 37.0 | 7 / 0 |
| No diff | 32 | 32 | 4 / 19 | 128 | 114,668 | 39.4 | 9 / 0 |
| Gold values, diagnostic | 58 | 59 | 14 / 3 | 64 | 71,707 | 27.7 | 3 / 0 |

\* The direct timeout has unknown token usage. The paired translation gain of +3.125 points spans −12.5 to +18.75 in the family bootstrap. Diff rescues 11 and loses 7 against no diff, a gain of +6.25 points [−7.8125, +23.4375]. Diff also loses 11 net successes against direct. These are secondary comparisons. No general method ranking follows.

In an exploratory check, 58 of 64 diff preparations parsed, nine implied the right change and only two matched the entire requested map exactly. Of the 44 parsed preparations that implied no change, the final actor still succeeded 25 times. The actor could reread the original request. In the smaller eight-case comparison, all eight implied no change and five executions passed. Inspect `methods-0000` with `--stages`. See `extension_methods.diff.preparation` in the summary. The field `rescued_despite_empty` counts successes with an empty predicted change set, independently of direct outcomes.

### Actor and runtime

[Qwen3-4B Q4_K_M](https://huggingface.co/Qwen/Qwen3-4B-GGUF/tree/bc640142c66e1fdd12af0bd68f40445458f3869b) ran locally under [llama.cpp build 12774](https://github.com/ggml-org/llama.cpp/tree/171527522) on an Apple M3 Pro with 18 GiB. The GGUF SHA-256 is `7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5`. Settings were greedy decoding, seed 13027, four 3,072-token slots, no prompt cache or context shifting, native Qwen template and reasoning enabled for final calls. The non-thinking preparation used the rendered ChatML template. The offline package reconstructs visible requests and evaluates responses. It does not include a model server or automatically run inference.

The local runner used the following server arguments, shown with a placeholder for the local GGUF file and an example free loopback port. The server is unnecessary for replay.

```sh
llama-server -m "$QWEN_GGUF" --alias qwen --port 19033 \
  --offline --host 127.0.0.1 --no-webui --no-slots --no-agent \
  --cors-origins localhost --no-cors-credentials \
  --parallel 4 --ctx-size 12288 --threads 4 --threads-batch 4 \
  --no-cache-prompt --cache-ram 0 --no-context-shift --jinja \
  --seed 13027 --reasoning on
```

For a calendar record, `--requests` reconstructs the JSON bodies locally. Each method uses the slot saved in that record. A two-stage example reconstructs its second request using the **recorded** first answer. A fresh experiment would have to use the new preparation, rebuild the second stage with [second](audit/stages.py), enforce the remaining time and log new receipts. Empty thinking tags in the native preparation template are fixed control tokens. No hidden reasoning is distributed.

## What the receiver accepts

[Lost in Execution, §5](https://aclanthology.org/2026.acl-long.2039.pdf#page=8) and [Figure 11a/b](https://aclanthology.org/2026.acl-long.2039.pdf#page=16) motivate a **conceptual replication**. The original panels compare larger Qwen models on BFCL queries. Here the same smaller Qwen actor sees six French sentence frames times seven weekdays. Each pair differs only in the language of the weekday. FT is entirely French. PAR preserves the English day. The actor is asked for a full weekday name and event ID, with no indication that the tool will accept English only. Each call uses non-thinking mode and a 256-token cap.

The [receiver](audit/receiver.py) checks the observed English-only outcomes against the records. In the exploratory bilingual rescore, both vocabularies map to the same seven dates. The receiver has no access to the intended date. Pair 24 asks for Thursday and returns *mercredi*. The original tool rejects the French word. The simulated bilingual tool would move the event to Wednesday. Both miss the requested target. The latter policy would produce wrong changes in pairs 7, 24 and 38. The same predictions are reused. This comparison cannot establish how a model would adapt to an explicit contract or explain the main ISO result.

The [frame check](audit/frame_sensitivity.py) leaves out one entire wording at a time. Without the second frame, the observed English tool gives 0/35 correct for both conditions. The simulated bilingual rule gives 35/35 for FT and 33/35 for PAR. The JSON field `receiver_sensitivity` also gives the empirical 2.5th and 97.5th percentiles over all 46,656 ordered resamples of the six frames. Each draw uses the same frames for both rules. This describes the sensitivity of these six authored examples. The new policy was chosen after examining the responses.

## Sources and distribution

The study draws on [Trajectory2Task](https://aclanthology.org/2026.acl-long.2037/) and [IntentFlux](https://arxiv.org/abs/2609.32520) for changing intent, [PINGPONG](https://aclanthology.org/2026.emnlp-main.1854/) for the gap between synthetic and conversational switching, and [IRTIQA](https://arxiv.org/abs/2611.34303v2) and [Desi Agent](https://arxiv.org/abs/2612.09011) for executable mixed-language evaluations. The narrow question here crosses a marked position inside a request with the need for a write.

[Chauhan et al., Appendix D](https://arxiv.org/pdf/2608.11715#page=18) distinguish fixed categories from free-form arguments. For this small weekday vocabulary, showing the allowed values directly is an important untested baseline.

The Qwen publisher lists Apache-2.0 for the model. The [llama.cpp project](https://github.com/ggml-org/llama.cpp/blob/171527522/LICENSE) uses MIT. Neither dependency is bundled here. No separate redistribution licence has been selected for this repository's original materials.
