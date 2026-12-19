"""Paired finite-set summaries. One vote per family, irrespective of variant count."""

import math
import random
import statistics as st
from collections import Counter, defaultdict

from .scorer import score

ORDER = ("1A", "1B", "2A", "2B")
RESAMPLES = 20000
BOOT_SEED = 7187
MARGIN = 0.05


def contrast(failures):
    a, b, c, d = failures
    return ((a - b) + (d - c)) / 2


def paired_interval(effects, nboot=RESAMPLES):
    """Percentile bootstrap of whole family means, never of cells."""
    xs = list(effects)
    if not xs:
        raise ValueError("No families")
    gen = random.Random(BOOT_SEED)
    n = len(xs)
    sims = sorted(sum(gen.choices(xs, k=n)) / n for _ in range(nboot))
    return [sims[math.ceil(nboot * p) - 1] for p in (0.025, 0.975)]


def verdict(row):
    c = row["case"]
    return score(c["initial"], c["goal"], row["trace"])


def summarize(rows):
    vs = [verdict(r) for r in rows]
    counts = Counter()
    for v in vs:
        for key, val in v.items():
            counts[key] += int(val)
            if type(val) is int:
                counts[key + "_cases"] += int(val > 0)
    times = [r["seconds"] for r in rows]
    calls = [c for r in rows for c in r["calls"]]
    return dict(
        n=len(vs),
        **counts,
        calls=len(calls),
        seconds=round(math.fsum(times), 6),
        p50=st.median(times),
        p95=sorted(times)[math.ceil(0.95 * len(times)) - 1],
        input_tokens=sum(c["input_tokens"] or 0 for c in calls),
        output_tokens=sum(c["output_tokens"] or 0 for c in calls),
        unknown_cost_calls=sum(c["input_tokens"] is None for c in calls),
    )


def analyze(rows, nboot=RESAMPLES, outcome="strict"):
    strata = {(r["model"], r["method"], r["case"]["split"], r["case"]["kind"]) for r in rows}
    if len(strata) != 1:
        raise ValueError("Analyze exactly one stratum")
    groups = defaultdict(dict)
    for r in rows:
        c = r["case"]
        k = (c["family"], c["variant"], c.get("repeat", 0))
        if c["cell"] in groups[k]:
            raise ValueError("Duplicate cell")
        groups[k][c["cell"]] = verdict(r)
    byfamily = defaultdict(list)
    cells, discord = Counter(), Counter()
    for (fam, variant, rep), q in sorted(groups.items()):
        if set(q) != set(ORDER):
            raise ValueError("Incomplete quartet")
        fails = [int(not q[k][outcome]) for k in ORDER]
        lost = [q[k]["infrastructure"] for k in ORDER]
        for k, fail in zip(ORDER, fails):
            cells[k] += fail
        for i, j in [(0, 1), (3, 2)]:
            discord[
                "plus" if fails[i] > fails[j] else "minus" if fails[i] < fails[j] else "tie"
            ] += 1
        # A transport loss is a failure for the recorded end-to-end service.
        # Sensitivity allows only that unknown outcome to vary, by sign of its coefficient.
        plus = fails.copy()
        minus = fails.copy()
        for i in range(4):
            if lost[i]:
                (minus if i in (0, 3) else plus)[i] = 0
        byfamily[fam].append(
            (
                contrast(fails),
                contrast(minus),
                contrast(plus),
                (fails[0] + fails[3]) / 2,
                (fails[1] + fails[2]) / 2,
            )
        )
    means = {k: list(map(st.mean, zip(*v))) for k, v in byfamily.items()}
    overall, low, high, changed, stable = map(st.mean, zip(*means.values()))
    ds = {k: x[0] for k, x in means.items()}
    ci = paired_interval(ds.values(), nboot)
    n = len(ds)
    sd = st.stdev(ds.values()) if n > 1 else None
    return {
        "n_quartets": len(groups),
        "families": n,
        "D": overall,
        "effects": ds,
        "changed_error": changed,
        "stable_error": stable,
        "ci": ci,
        "cells": dict(cells),
        "discordant": dict(discord),
        "loss_bounds": [low, high],
        "sd": sd,
        "max_half_width": max(ci[1] - overall, overall - ci[0]),
        # Conditional precision calculation, not a power guarantee.
        "n_normal": math.ceil((1.96 * sd / MARGIN) ** 2) if sd else None,
        "hoeffding_half": math.sqrt(2 * math.log(40) / n),
    }


def compare(rows, other, nboot=RESAMPLES):
    def by_id(records):
        d = {}
        for r in records:
            c = r["case"]
            k = (c["family"], c["variant"], c["cell"], c.get("repeat", 0))
            if k in d:
                raise ValueError("Repeated comparison unit")
            d[k] = int(verdict(r)["strict"])
        return d

    a, b = by_id(rows), by_id(other)
    if set(a) != set(b):
        raise ValueError("Unpaired comparison")
    changes = defaultdict(list)
    for k in sorted(a):
        changes[k[0]].append(b[k] - a[k])
    delta = list(map(st.mean, changes.values()))
    return {
        "gain": st.mean(delta),
        "ci": paired_interval(delta, nboot),
        "n": len(a),
        "rescued": sum(a[k] < b[k] for k in a),
        "lost": sum(a[k] > b[k] for k in a),
    }
