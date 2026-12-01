"""Compare arms on the same tasks from saved scorecards (plan 09 E5, E6): pass rate, tokens, minutes, per task.

  python scripts/benchmark/compare.py baseline/261201-013221 baseline/261201-014605 kit/261201-023356 ...
  python scripts/benchmark/compare.py --since 261201 --tasks app_a5_missing_doc,app_a6_wrong_test

Each argument is a batch folder under benchmark/results/ (arm/timestamp); --since takes every batch of every
arm whose timestamp starts at or after the given prefix. Rows are grouped by (task, arm). Prints a Markdown
table: runs, passed, mean / min / max tokens, mean minutes. VOID batches (a VOID.md beside the scorecard) are
skipped. Reads only scorecard.json (the committed numbers), never the raw outputs.
"""
import argparse
import json
from pathlib import Path

RESULTS = Path(__file__).resolve().parents[2] / "benchmark/results"


def batches(args):
    if args.since:
        return sorted(d for arm in ("baseline", "kit") for d in (RESULTS / arm).glob("*")
                      if d.name >= args.since and (d / "scorecard.json").exists())
    return [RESULTS / b for b in args.batches]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("batches", nargs="*")
    ap.add_argument("--since")
    ap.add_argument("--tasks", help="comma list to keep")
    ap.add_argument("--model", help="keep only batches run with this model")
    a = ap.parse_args()
    keep = set(a.tasks.split(",")) if a.tasks else None
    rows = {}
    for b in batches(a):
        if (b / "VOID.md").exists():
            continue
        card = json.loads((b / "scorecard.json").read_text(encoding="utf-8"))
        meta = card.get("meta", {})
        if a.model and meta.get("model") != a.model:
            continue
        for r in card["runs"]:
            if keep and r["task"] not in keep:
                continue
            rows.setdefault((r["task"], meta.get("arm", b.parent.name)), []).append(r)
    print("| task | arm | runs | passed | tokens mean | min | max | minutes mean |")
    print("|---|---|---|---|---|---|---|---|")
    for (task, arm), rs in sorted(rows.items()):
        tok = [r["tokens"] for r in rs]
        mins = [r["minutes"] for r in rs]
        print(f"| {task} | {arm} | {len(rs)} | {sum(bool(r['pass']) for r in rs)} | {sum(tok) / len(tok):,.0f} | "
              f"{min(tok):,} | {max(tok):,} | {sum(mins) / len(mins):.1f} |")


if __name__ == "__main__":
    main()
