#!/usr/bin/env python3
"""Measure run-to-run variation of the MuPix documentation assistant.

The Anthropic SDK in this environment exposes no `temperature` parameter, so
deterministic sampling cannot be requested through it. Rather than assume the
pipeline is reproducible, this script measures how much it actually varies: it
re-runs the same question set a few times and compares every answer with the
graded run already recorded in pipeline_answers_niloy.csv.

Only questions whose answer text differs from the graded run need new hand
grading. If every answer matches on every repeat, the committed single-run
result is reproducible in practice and that can be stated as a measurement.

Usage:
    python repeat_check_niloy.py                # 3 repeats
    python repeat_check_niloy.py --repeats 5

Writes repeat_runs_niloy.csv next to this script and prints a summary.
"""

import argparse
import csv
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
GRADED = HERE / "pipeline_answers_niloy.csv"
OUT = HERE / "repeat_runs_niloy.csv"

try:
    from run_eval_niloy import (
        DEFAULT_MODEL, PROMPT, build_context, call_llm, load_chunks, load_key,
    )
except ImportError as exc:
    sys.exit(f"run this from the folder containing run_eval_niloy.py ({exc})")


def load_graded():
    if not GRADED.exists():
        sys.exit(f"missing graded answers: {GRADED}")
    with GRADED.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    return {r["qid"]: r for r in rows}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repeats", type=int, default=3,
                    help="how many extra runs of the full question set")
    ap.add_argument("--model", default=DEFAULT_MODEL)
    args = ap.parse_args()

    graded = load_graded()
    by_id = load_chunks()
    rows = load_key()
    print(f"{len(rows)} questions x {args.repeats} repeats = "
          f"{len(rows) * args.repeats} calls | model: {args.model}\n")

    records = []
    for run_i in range(1, args.repeats + 1):
        print(f"run {run_i}/{args.repeats}")
        for row in rows:
            qid = row["qid"]
            chunk_ids = [c for c in (row.get("retrieved_chunk_ids") or "").split("|") if c]
            context = build_context(chunk_ids, by_id)
            answer = call_llm(
                PROMPT.format(context=context, question=row["question"]), args.model)
            ref = (graded.get(qid) or {}).get("pipeline_answer", "")
            same = answer.strip() == ref.strip()
            records.append({
                "qid": qid, "run": run_i, "answer": answer,
                "graded_answer": ref,
                "matches_graded": str(same),
                "graded_correct": (graded.get(qid) or {}).get("correct", ""),
            })
            print(f"   {qid}: {'same' if same else 'DIFFERS'}")

    with OUT.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(records[0].keys()))
        w.writeheader()
        w.writerows(records)

    qids = [r["qid"] for r in rows]
    stable, changed = [], []
    for qid in qids:
        runs = [r for r in records if r["qid"] == qid]
        (stable if all(r["matches_graded"] == "True" for r in runs) else changed).append(qid)

    print("\n" + "=" * 60)
    print(f"stable across all {args.repeats} repeats: {len(stable)} of {len(qids)}")
    if not changed:
        print("every answer reproduced the graded run exactly.")
        print("-> no new grading needed; report the pipeline as reproducible in practice.")
    else:
        print(f"answers that changed: {', '.join(changed)}")
        print("-> grade only these, in repeat_runs_niloy.csv, to get the accuracy range.")
        for qid in changed:
            print(f"\n  [{qid}]")
            print(f"    graded : {(graded.get(qid) or {}).get('pipeline_answer','')[:100]}")
            for r in [x for x in records if x["qid"] == qid and x["matches_graded"] == "False"]:
                print(f"    run {r['run']}  : {r['answer'][:100]}")
    print(f"\nwrote {OUT}")


if __name__ == "__main__":
    main()
