"""Offline audit. Run from the repository root with python3 -B -m audit."""

import argparse
import json

from .replay import ROOT, SIZE, check_hashes, direct_payload, load, replay, summary
from .stages import reconstruct, request_bodies


def display(results):
    print(f"Replayed {results['episodes']:,} Qwen conversations. All transaction receipts agree.")
    print("Failures by cell (1A 1B 2A 2B)   Changed   Stable     D in points [95% interval]")
    for name in ("primary", "repeat", "mixed", "abbrev"):
        r = results["paired"][name]
        n = 2 * r["families"]
        a, b, c, d = (r["cells"][k] for k in ("1A", "1B", "2A", "2B"))
        low, high = r["ci"]
        print(
            f"{name:9} {a:3} {b:3} {c:3} {d:3}       {a + d:3}/{n:<3}   {b + c:3}/{n:<3}"
            f"    {100 * r['D']:+.4f} [{100 * low:+.4f}, {100 * high:+.4f}]"
        )
    print(
        "Primary from visible input and receipts alone:",
        results["paired"]["primary"]["exact_D"],
    )
    print("Primary and repeat share 16 families. Mixed and abbrev share another 64.")
    print("Separate weekday comparison (42 pairs, same saved model responses):")
    for key, label in [
        ("english", "English receiver"),
        ("bilingual", "Bilingual simulation"),
    ]:
        ft, par = (results["receivers"][key][m] for m in ("FT", "PAR"))
        print(
            f"  {label}: FT {ft['correct']}/42 correct, PAR {par['correct']}/42 correct,"
            f" {ft['wrong_change'] + par['wrong_change']} wrong changes."
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--show", metavar="KEY", help="Inspect a record, e.g. primary-0047")
    modes.add_argument(
        "--payload",
        metavar="KEY",
        help="Print a direct chat request without sending it",
    )
    modes.add_argument(
        "--stages", metavar="KEY", help="Inspect messages in order, e.g. methods-0000"
    )
    modes.add_argument(
        "--json", action="store_true", help="Print recomputed results in JSON format"
    )
    modes.add_argument(
        "--requests",
        metavar="KEY",
        help="Inspect all HTTP request bodies without sending them",
    )
    args = parser.parse_args()
    check_hashes()
    key = next(
        (s for s in (args.show, args.payload, args.stages, args.requests) if s is not None),
        None,
    )
    if key is not None:
        group = key.partition("-")[0]
        if group not in SIZE:
            parser.error("Unknown group. Choose from " + ", ".join(SIZE))
        row = next((r for r in load(group) if r["key"] == key), None)
        if row is None:
            parser.error("Unknown record, e.g. primary-0047")
        result = replay(row)
        if args.payload is not None and row["method"] != "direct":
            parser.error("Only direct calls have a payload export")
        data = direct_payload(row) if args.payload is not None else {"record": row, "score": result}
        if args.stages is not None:
            data = reconstruct(row)
        if args.requests is not None:
            data = request_bodies(row)
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return
    results = summary({k: load(k) for k in SIZE})
    if args.json:
        print(json.dumps(results, ensure_ascii=False, sort_keys=True, indent=2))
        return
    reference = json.loads((ROOT / "results/summary.json").read_text(encoding="utf-8"))
    if results != reference:
        raise SystemExit(
            "Calculated results differ from results/summary.json. Inspect with --json."
        )
    display(results)


if __name__ == "__main__":
    main()
