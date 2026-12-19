# Calendar Switch Audit

**Does a tool-using model make more mistakes when the word in another language names the day it must change?** This experiment puts the same two English/French requests in front of two different calendars. Every attempted edit leaves a receipt, including rejected and redundant writes.

[Open the bilingual demo](https://www.chester-dev.com/evidence/calendar-switch-audit.html) · [Read the protocol and data statement](METHODS.md) · [Inspect the numbers](results/summary.json)

## One failure you can replay

Chime is on Thursday 14 January 2027. Echo is already on Sunday 17. Both requests below ask for Chime on Friday and Echo on Sunday. Each starts from the same snapshot.

| Excerpt from the request | Attempted move | Result | Reply |
|---|---|---|---|
| Echo is due on Sunday. Chime is due on **vendredi**. | `move("Chime", "2027-01-15")` | Rejected. The title is not an event ID. | `done` |
| Echo is due on **dimanche**. Chime is due on Friday. | `move("A", "2027-01-15")` | Saved. The other events stayed intact. | `done` |

The two replies look alike. Only the second calendar changed. The first run got the date right and supplied the wrong kind of identifier. Family **t02** in the demo gives a counterexample in the other direction.

## Run it offline

From the repository root, use CPython 3.11 through 3.14. The check has no third-party dependencies, network requests or model downloads.

```sh
python3 -B -m audit
python3 -B -m audit --show primary-0047
python3 -B -m audit --show primary-0053
python3 -B -m unittest discover -s tests -v
```

Open [demo.html](demo.html) from a local copy for a silent 90-second walkthrough. The explorer lets you switch between all 64 primary trials. The pilot failure and its successful alternative use independent runs from a reset calendar. The redundant write example is a constructed test.

The audit verifies the released input hashes, replays **1,290 calendar conversations**, checks every transaction against the recorded state and compares fresh estimates with the saved results. A second calculation derives the required edit and the switched weekday from the visible exchange alone, then checks the reply and receipts. A separate interface test covers 84 calls. The release reproduces the evaluation from recorded outputs. New inference can differ, even under greedy decoding.

## What changed across conditions

Qwen3-4B Q4_K_M failed **6 of 32** times when the other language marked the day to move and **4 of 32** when it marked the day to keep. The primary estimate is **+6.25 percentage points**. Four histories failed only on the changed side, two only on the stable side, and 26 tied. The uncertainty spans both directions.

| Direct runs | Families | Failures, day to move | Failures, day to keep | Difference in points | Paired 95% interval |
|---|---:|---:|---:|---:|---:|
| Primary | 16 | 6/32 | 4/32 | +6.25 | [−9.375, +21.875] |
| Repeat of the primary | 16 | 6/32 | 5/32 | +3.125 | [−12.5, +18.75] |
| Separate extension | 64 | 35/128 | 27/128 | +6.25 | [−1.5625, +14.0625] |
| Abbreviation control in the extension | 64 | 36/128 | 40/128 | −3.125 | [−11.71875, +5.46875] |

![Paired failure differences with intervals crossing zero, followed by the rejected Chime call and the accepted A call](results/paired-effect.png)

The first two rows share the same families. The last two share a different set with a wider range of date changes. In the last row, a same-language abbreviation replaces the language switch. The paired difference between the last two estimates is +9.375 points [−0.78125, +20.3125]. Neither a reliable direction nor equivalence within five points follows from these synthetic families.

**A limitation of the control.** In 80 of 256 abbreviated trials, a weekday abbreviation meets a sentence-ending period, as in `dim..`. All trials were retained. [The wording check](METHODS.md#what-happened-to-punctuation) shows how much the comparison varies across sentence frames.

**What the primary receipts show.** Strict execution and final state both passed in 54/64 trials. Eight replies confirmed completion with an incorrect final state. The calendar rejected two title substitutions and accepted two writes that repeated existing dates. No primary trial committed a wrong date change. The two title substitutions account for the net gap in a descriptive breakdown. Their cause remains open.

In the separate extension, seven wrong date changes did reach the calendar. In [one example](METHODS.md#a-write-that-looked-valid), the tool accepted a valid Tuesday for an event that needed Monday. Inspect it with `python3 -B -m audit --show pairs-0014`.

## When a correct edit hides a failed extraction

On the same 64 extension requests, direct execution passed 47, translation 49 and extraction followed by a diff 36. In **25 of those 36 successes**, the extraction predicted no change. The executor could still reread the request. [Compare all six methods and costs](METHODS.md#did-the-intermediate-step-work).

## A separate receiver test

A French request can say *mardi* or preserve *Tuesday*. In 42 matched pairs with an English-only weekday tool, the first form produced 0 correct edits and the second produced 3. All three gains came from one sentence frame. Removing that frame leaves zero correct edits in both arms across the remaining 35 pairs. The tool's language constraint was implicit.

An exploratory replay accepts exact English and French weekday names. **All 84 calls would be accepted**, yet only 39 of the 42 partially translated requests would move the event to the intended day, versus 42/42 in French. Three previously rejected calls would write the wrong date. This reversal depends on a simulated alternative rule. The main calendar uses ISO dates and a different task. See the [conceptual replication and its limits](METHODS.md#what-the-receiver-accepts).

## Where to look in the code

| File | What it checks |
|---|---|
| [Small examples](data/first.json) and [counterexamples](data/adversarial.jsonl) | A minimal move, an extra write, undo, duplicates, timeouts and ambiguity |
| [Calendar](audit/calendar_api.py) | Strict JSON envelope, replay protection, ordered commits and receipts |
| [Scorer](audit/scorer.py) | Reference transition, write path, terminal rule and full-state equality |
| [Paired analysis](audit/stats.py) and [exact check](audit/exact.py) | Intact-family bootstrap and exact empirical quantiles |
| [Independent reconstruction](audit/independent.py) | A second route to the primary contrast without the task labels or the scorer |
| [Receiver comparison](audit/receiver.py) | Valid arguments, accepted writes and correct dates under two vocabularies |

## Scope and credit

Chabel Bossa specified the research question, seed calendars, paired comparison and execution criteria. An AI assistant implemented the harness, authored additional synthetic examples, ran the models locally and prepared the analyses and documentation. The inputs have not undergone independent bilingual review. The results describe one local model configuration on these authored examples. They do not establish how bilingual users speak, general model behavior or scientific priority.

This repository contains the public evaluation, synthetic inputs and task-facing records. Model weights, internal reasoning, personal notes and third-party datasets are excluded. See [sources and distribution](METHODS.md#sources-and-distribution) for provenance.
