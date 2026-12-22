#!/usr/bin/env python3
"""
Homework 12 evaluation runner — MuPix documentation assistant.

Two modes:

  python run_eval_niloy.py --run     generate LLM answers for each test question
  python run_eval_niloy.py --score   score them, print metrics, write the figures

Mode --run feeds the chunks that the retrieval layer ACTUALLY returned (recorded
in answer_key.csv as retrieved_chunk_ids) to the LLM, so the only difference
between this condition and the BM25 baseline is the generation step.

Mode --score reads the 'correct' column that you fill in by hand. Nothing is
auto-graded into the final number.
"""

import argparse
import csv
import json
import math
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CHUNKS = REPO / "assignments" / "week07" / "index" / "chunks.jsonl"
ANSWER_KEY = REPO / "assignments" / "week08" / "answer_key.csv"
BASELINE = REPO / "assignments" / "week08" / "baseline_results.csv"
OUT_ANSWERS = Path(__file__).resolve().parent / "pipeline_answers_niloy.csv"
OUT_FIG = Path(__file__).resolve().parent / "results_fig1_niloy.pdf"
OUT_FIG2 = Path(__file__).resolve().parent / "results_fig2_niloy.pdf"
OUT_METRICS = Path(__file__).resolve().parent / "metrics_niloy.json"

#: Model used for the committed evaluation run. The previous fallback,
#: 'claude-sonnet-4-5', was retired on 2026-11-30 and now returns 404, so a
#: reader running with defaults got an error rather than the committed result.
DEFAULT_MODEL = os.environ.get("EVAL_MODEL", "claude-sonnet-5-5")
TEMPERATURE_USED = None   # set on first API call
TEMPERATURE_ERROR = None  # verbatim SDK error when temperature=0 is rejected

#: Short labels for the per-question figure, in answer-key order.
QUESTION_LABELS = {
    "q01": "pitch",
    "q02": "area",
    "q03": "thickness",
    "q04": "bias V",
    "q05": "time res.",
    "q06": "power",
    "q07": "matrix",
    "q08": "resistivity",
    "q09": "link rate",
    "q10": "DAC addr.",
    "q11": "pitch 10/11",
}

PROMPT = """You are answering a question about silicon pixel sensor documentation.

Use ONLY the excerpts below. Do not use outside knowledge.
If the excerpts do not contain the answer, reply with exactly: NOT FOUND

Excerpts:
{context}

Question: {question}

Answer in one short sentence. Give the numeric value and its unit if there is one."""


def load_chunks():
    if not CHUNKS.exists():
        sys.exit(f"missing index: {CHUNKS}")
    by_id = {}
    with CHUNKS.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            by_id[str(rec["id"])] = rec
    return by_id


def load_key():
    if not ANSWER_KEY.exists():
        sys.exit(f"missing answer key: {ANSWER_KEY}")
    with ANSWER_KEY.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def build_context(chunk_ids, by_id):
    parts = []
    for cid in chunk_ids:
        rec = by_id.get(str(cid))
        if rec is None:
            continue
        head = f"[chunk {rec['id']} | {rec['source']} p.{rec['page']} | {rec['sensor_generation']} | {rec['kind']}]"
        parts.append(f"{head}\n{rec['text']}")
    return "\n\n".join(parts) if parts else "(no excerpts retrieved)"


def call_llm(prompt, model):
    try:
        import anthropic
    except ImportError:
        sys.exit("pip install anthropic")
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        try:
            from dotenv import load_dotenv
            load_dotenv(REPO / ".env")
            key = os.environ.get("ANTHROPIC_API_KEY")
        except ImportError:
            pass
    if not key:
        sys.exit("ANTHROPIC_API_KEY not set")
    client = anthropic.Anthropic(api_key=key)
    kwargs = dict(
        model=model,
        max_tokens=300,
        messages=[{"role": "user", "content": prompt}],
    )
    # Some SDK versions do not accept `temperature`. Prefer it (deterministic
    # sampling matters for reproducibility); fall back if it is rejected, and
    # record which path was taken.
    #
    # The fallback is deliberately narrow. A bare `except TypeError` would also
    # swallow a genuine programming error -- a malformed `messages` list, say --
    # and silently rerun the same bad call without temperature, reporting the
    # result as a legitimate non-deterministic sample. Only an error that names
    # `temperature` is treated as the known SDK limitation; anything else is
    # re-raised. On anthropic==1.5.0 the expected message is verbatim:
    #
    #     TypeError: Messages.create() got an unexpected keyword argument 'temperature'
    #
    # (confirmed against that version: `temperature` is absent from the
    # signature of `Messages.create`.)
    global TEMPERATURE_USED, TEMPERATURE_ERROR
    if TEMPERATURE_USED is not False:
        try:
            resp = client.messages.create(temperature=0, **kwargs)
            TEMPERATURE_USED = True
        except TypeError as exc:
            if "temperature" not in str(exc):
                raise
            TEMPERATURE_USED = False
            TEMPERATURE_ERROR = f"{type(exc).__name__}: {exc}"
            resp = client.messages.create(**kwargs)
    else:
        resp = client.messages.create(**kwargs)
    return "".join(b.text for b in resp.content if b.type == "text").strip()


def mode_run(model):
    by_id = load_chunks()
    rows = load_key()
    try:
        import anthropic as _a
        sdk = getattr(_a, "__version__", "unknown")
    except ImportError:
        sdk = "not installed"
    print(f"index: {len(by_id)} chunks | answer key: {len(rows)} questions | model: {model} | anthropic sdk: {sdk}")

    out = []
    for i, row in enumerate(rows, 1):
        qid = row["qid"]
        question = row["question"]
        chunk_ids = [c for c in (row.get("retrieved_chunk_ids") or "").split("|") if c]
        context = build_context(chunk_ids, by_id)
        answer = call_llm(PROMPT.format(context=context, question=question), model)
        print(f"  [{i}/{len(rows)}] {qid}: {answer[:70]}")
        out.append({
            "qid": qid,
            "question": question,
            "gold_answer": row.get("proposed_answer", ""),
            "gold_chunk_id": row.get("gold_chunk_id", ""),
            "retrieved_chunk_ids": row.get("retrieved_chunk_ids", ""),
            "gold_chunk_retrieved": str(str(row.get("gold_chunk_id", "")) in chunk_ids),
            "pipeline_answer": answer,
            "said_not_found": str(answer.strip().upper().startswith("NOT FOUND")),
            "model": model,
            "temperature_zero": str(TEMPERATURE_USED),
            "correct": "",           # <-- you fill this in: True / False
        })

    with OUT_ANSWERS.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0].keys()))
        w.writeheader()
        w.writerows(out)
    if TEMPERATURE_USED is False:
        print("\nNOTE: this SDK version rejected temperature=0; ran at the API default.")
        print(f"      SDK reported verbatim: {TEMPERATURE_ERROR}")
        print("      Answers below are therefore a single non-deterministic sample.")
    print(f"\nwrote {OUT_ANSWERS}")
    print("Now fill the 'correct' column with True/False, then run --score")


def wilson(k, n, z=1.96):
    """Wilson score interval for a binomial proportion. Returns (p, lo, hi)."""
    if n == 0:
        return (float("nan"),) * 3
    p = k / n
    d = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = (z / d) * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return p, max(0.0, centre - half), min(1.0, centre + half)


def read_bool(v):
    return str(v).strip().lower() in {"true", "1", "yes", "y"}


def gold_rank(row):
    """1-based rank of the gold chunk among the retrieved ids, or None.

    One answer key entry (q11) records its gold chunk as '71;MuPix11 Table 5.2',
    because part of that answer lives in a table the extractor never recovered.
    Only the leading id is a chunk id, so split on ';' before matching.
    """
    gold = str(row.get("gold_chunk_id", "")).split(";")[0].strip()
    ids = [c for c in str(row.get("retrieved_chunk_ids", "")).split("|") if c]
    return ids.index(gold) + 1 if gold in ids else None


def mode_score():
    if not OUT_ANSWERS.exists():
        sys.exit(f"run --run first (missing {OUT_ANSWERS})")
    with OUT_ANSWERS.open(encoding="utf-8", newline="") as fh:
        pipe = list(csv.DictReader(fh))
    unmarked = [r["qid"] for r in pipe if not str(r["correct"]).strip()]
    if unmarked:
        sys.exit(f"unmarked 'correct' for: {', '.join(unmarked)}")

    with BASELINE.open(encoding="utf-8", newline="") as fh:
        base = list(csv.DictReader(fh))

    base_by_qid = {r["qid"]: r for r in base}
    shared = [r for r in pipe if r["qid"] in base_by_qid]

    n_p = len(shared)
    k_p = sum(read_bool(r["correct"]) for r in shared)
    k_b = sum(read_bool(base_by_qid[r["qid"]]["baseline_correct"]) for r in shared)

    p_p, lo_p, hi_p = wilson(k_p, n_p)
    p_b, lo_b, hi_b = wilson(k_b, n_p)

    wrong_gen = sum(read_bool(base_by_qid[r["qid"]].get("wrong_generation", "")) for r in shared)
    gold_hit = sum(read_bool(r["gold_chunk_retrieved"]) for r in shared)
    not_found = sum(read_bool(r["said_not_found"]) for r in shared)

    metrics = {
        "n_questions_answer_key": len(pipe),
        "n_questions_scored": n_p,
        "n_questions_baseline_file": len(base),
        "pipeline_correct": k_p,
        "pipeline_accuracy": round(p_p, 4),
        "pipeline_ci95": [round(lo_p, 4), round(hi_p, 4)],
        "baseline_correct": k_b,
        "baseline_accuracy": round(p_b, 4),
        "baseline_ci95": [round(lo_b, 4), round(hi_b, 4)],
        "difference": round(p_p - p_b, 4),
        "gold_chunk_retrieved": gold_hit,
        "baseline_wrong_generation_label": wrong_gen,
        "pipeline_said_not_found": not_found,
        "model": shared[0]["model"] if shared else None,
        "temperature_zero": shared[0].get("temperature_zero") if shared else None,
    }
    OUT_METRICS.write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    print(json.dumps(metrics, indent=2))
    if len(base) != len(pipe):
        print(f"\nNOTE: answer key has {len(pipe)} questions, baseline file has {len(base)}. "
              f"Scored on the {n_p} they share.")
    make_figure(metrics)
    make_figure2(shared, base_by_qid)
    print(f"\nwrote {OUT_METRICS}\nwrote {OUT_FIG}\nwrote {OUT_FIG2}")


def _style():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({
        "font.family": "serif", "font.size": 10, "axes.labelsize": 10,
        "axes.titlesize": 10, "xtick.labelsize": 9, "ytick.labelsize": 9,
        "legend.fontsize": 9, "figure.dpi": 300, "savefig.bbox": "tight",
        "axes.spines.top": False, "axes.spines.right": False,
    })
    return plt


def make_figure(m):
    plt = _style()

    labels = ["BM25 baseline\n(retrieval only)", "Full pipeline\n(retrieval + LLM)"]
    vals = [m["baseline_accuracy"], m["pipeline_accuracy"]]
    los = [m["baseline_ci95"][0], m["pipeline_ci95"][0]]
    his = [m["baseline_ci95"][1], m["pipeline_ci95"][1]]
    err = [[v - lo for v, lo in zip(vals, los)], [hi - v for v, hi in zip(vals, his)]]

    fig, ax = plt.subplots(figsize=(3.4, 2.8))
    ax.bar(labels, vals, yerr=err, capsize=5, width=0.55,
           color=["#b0b0b0", "#3b6ea5"], edgecolor="black", linewidth=0.6)
    for i, v in enumerate(vals):
        ax.text(i, his[i] + 0.03, f"{v:.2f}", ha="center", fontsize=9)
    ax.set_ylabel("Fraction of questions answered correctly")
    ax.set_ylim(0, 1.15)
    ax.set_yticks([0, 0.25, 0.5, 0.75, 1.0])
    ax.set_title(f"MuPix documentation QA, $n={m['n_questions_scored']}$", pad=8)
    fig.savefig(OUT_FIG)
    plt.close(fig)


def make_figure2(shared, base_by_qid):
    """Per-question retrieval rank (left) and per-condition outcome (right).

    Left panel: where the answer-bearing passage ranked among the five returned,
    or 'none' when it was never retrieved. Everything beyond the dashed line is
    unanswerable by any generation step, which is what sets the ceiling.
    Right panel: filled marker = scored correct, open = incorrect.
    """
    plt = _style()
    grey, blue, meta = "#b0b0b0", "#3b6ea5", "#6b6b6b"

    n = len(shared)
    fig, (axr, axo) = plt.subplots(
        1, 2, figsize=(2.9, 3.1), sharey=True,
        gridspec_kw=dict(width_ratios=[2.4, 1.0], wspace=0.06))

    ys = list(range(n))[::-1]  # first question at the top

    for y, row in zip(ys, shared):
        rank = gold_rank(row)
        if rank is None:
            axr.plot(6, y, marker="x", color=meta, ms=5.5, mew=1.4, ls="none")
        else:
            axr.plot(rank, y, marker="o", color=blue, ms=5.5, ls="none")

    axr.axvline(5.5, color=meta, lw=0.8, ls="--")
    axr.set_xlim(0.4, 6.6)
    axr.set_xticks([1, 2, 3, 4, 5, 6])
    axr.set_xticklabels(["1", "2", "3", "4", "5", "none"])
    axr.set_xlabel("Rank of answer passage")
    axr.set_yticks(ys)
    axr.set_yticklabels([QUESTION_LABELS.get(r["qid"], r["qid"]) for r in shared])
    axr.set_ylim(-0.7, n - 0.3)

    for y, row in zip(ys, shared):
        outcomes = (
            (0, read_bool(base_by_qid[row["qid"]]["baseline_correct"]), grey),
            (1, read_bool(row["correct"]), blue),
        )
        for x, ok, colour in outcomes:
            axo.plot(x, y, marker="o", ms=5.5, ls="none",
                     mfc=colour if ok else "white",
                     mec=colour if ok else meta, mew=1.0)

    axo.set_xlim(-0.6, 1.6)
    axo.set_xticks([0, 1])
    axo.set_xticklabels(["BM25", "+LLM"])
    axo.set_xlabel("Correct")
    axo.spines["left"].set_visible(False)
    axo.tick_params(axis="y", length=0)

    fig.suptitle("Retrieval sets the ceiling; generation\n"
                 "only moves which questions sit under it",
                 x=0.015, ha="left", fontsize=9)
    fig.subplots_adjust(top=0.80)
    fig.savefig(OUT_FIG2)
    plt.close(fig)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--run", action="store_true", help="generate LLM answers")
    g.add_argument("--score", action="store_true", help="score and plot")
    ap.add_argument("--model", default=DEFAULT_MODEL)
    a = ap.parse_args()
    if a.run:
        mode_run(a.model)
    else:
        mode_score()