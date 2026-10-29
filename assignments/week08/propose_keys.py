#!/usr/bin/env python3
"""
propose_keys.py  --  Assignment 8, step 1: draft the answer key.

Runs the 15 test questions through the existing BM25 retrieval over the
MuPix documentation index, asks a model to read the retrieved chunks and
state the answer, and writes a CSV you then correct by hand.

The CSV it writes is a DRAFT. You review every row, fix what is wrong,
and set status to ok / fixed / no-answer. Once reviewed, that file is the
frozen answer key for every metric in this assignment. Nothing is scored
until you have frozen it.

Usage, from assignments/week08/ with the venv active:

    export ANTHROPIC_API_KEY=...            # or rely on .env
    export CHUNKS_PATH=../week07/index/chunks.jsonl
    python3 propose_keys.py

Writes answer_key_draft.csv in the current directory.
"""

import csv
import json
import os
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# ADAPTER -- the only part you may need to touch.
#
# This imports the search function from your Assignment 7 server. If the
# names below do not match your module, change them here and nothing else.
# ---------------------------------------------------------------------------

WEEK07 = Path(__file__).resolve().parent.parent / "week07"
sys.path.insert(0, str(WEEK07))

try:
    import mcp_server_niloy as server
except ImportError as exc:
    sys.exit(f"Could not import mcp_server_niloy from {WEEK07}: {exc}")


def retrieve(query, top_k=5):
    """Return a list of chunk dicts for a query, best first.

    Tries a few plausible entry points in the Assignment 7 module so this
    works whether the BM25 search lives in a helper or only inside the
    registered tool. If none match, edit this function.
    """
    out = server.search_documentation_impl(
        query=query, sensor_generation=None, top_k=top_k
    )
    if isinstance(out, dict) and "error" in out:
        raise RuntimeError(f"server returned an error: {out}")
    return out.get("results", [])


def chunk_fields(chunk):
    """Pull the fields we need out of a chunk, tolerating naming differences."""
    text = chunk.get("text") or chunk.get("content") or ""
    doc = chunk.get("document") or chunk.get("source") or chunk.get("doc") or "?"
    page = chunk.get("page") or chunk.get("page_number") or "?"
    cid = chunk.get("chunk_id", chunk.get("id", "?"))
    return str(cid), doc, page, text


# ---------------------------------------------------------------------------
# The 15 questions.
# ---------------------------------------------------------------------------

QUESTIONS = [
    "What is the pixel pitch of MuPix10?",
    "What is the MuPix10 sensor's active area?",
    "What thickness is MuPix10 thinned to for the Mu3e detector?",
    "What is the nominal bias voltage applied to MuPix10?",
    "What time resolution does MuPix10 achieve?",
    "What is the power consumption per unit area of MuPix10?",
    "How many pixel columns and rows does the MuPix10 matrix have?",
    "What is the substrate resistivity used for MuPix10?",
    "What data rate does a single MuPix10 LVDS link run at?",
    "What is the address of the threshold DAC in the MuPix10 configuration registers?",
    "How does the pixel pitch of MuPix11 compare to MuPix10?",
    "What changed in the readout between MuPix8 and MuPix10?",
    "Why does MuPix use HV-CMOS rather than a standard CMOS process?",
    "How does the MuPix hit timestamp get assigned, and where does the time resolution come from?",
    "What is the purpose of the tune DAC in each pixel?",
]

TOP_K = 5
MODEL = "claude-sonnet-4-6"

PROMPT = """You are reading excerpts from technical documentation for the MuPix \
family of silicon pixel sensors.

Question: {question}

Excerpts, each labelled with its chunk id, document and page:

{excerpts}

Answer using ONLY these excerpts. Reply with a JSON object and nothing else:

{{"answer": "<the answer, with units, or null if the excerpts do not contain it>",
  "chunk_id": "<the chunk id the answer came from, or null>",
  "quote": "<the short span of text the answer rests on, or null>"}}

Do not guess. If the excerpts do not contain the answer, use null.
"""


def ask_model(client, question, chunks):
    excerpts = "\n\n".join(
        f"[{cid} | {doc} p.{page}]\n{text}"
        for cid, doc, page, text in (chunk_fields(c) for c in chunks)
    )
    msg = client.messages.create(
        model=MODEL,
        max_tokens=1000,
        messages=[{"role": "user",
                   "content": PROMPT.format(question=question, excerpts=excerpts)}],
    )
    raw = "".join(b.text for b in msg.content if b.type == "text").strip()
    raw = raw.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {"answer": None, "chunk_id": None, "quote": f"UNPARSEABLE: {raw[:200]}"}


def main():
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass

    if not os.environ.get("ANTHROPIC_API_KEY"):
        sys.exit("ANTHROPIC_API_KEY is not set.")

    import anthropic
    client = anthropic.Anthropic()

    rows = []
    for n, question in enumerate(QUESTIONS, start=1):
        print(f"[{n:2d}/15] {question}")
        chunks = retrieve(question, top_k=TOP_K)
        if not chunks:
            rows.append({
                "qid": f"q{n:02d}", "question": question, "proposed_answer": "",
                "gold_chunk_id": "", "document": "", "page": "",
                "quote": "", "retrieved_chunk_ids": "", "status": "REVIEW",
            })
            continue

        proposed = ask_model(client, question, chunks)
        by_id = {chunk_fields(c)[0]: chunk_fields(c) for c in chunks}
        pid = proposed.get("chunk_id")
        hit = by_id.get(str(pid) if pid is not None else None)

        rows.append({
            "qid": f"q{n:02d}",
            "question": question,
            "proposed_answer": proposed.get("answer") or "",
            "gold_chunk_id": proposed.get("chunk_id") or "",
            "document": hit[1] if hit else "",
            "page": hit[2] if hit else "",
            "quote": proposed.get("quote") or "",
            "retrieved_chunk_ids": "|".join(by_id),
            "status": "REVIEW",
        })

    out = Path("answer_key_draft.csv")
    with out.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    print(f"\nWrote {out} with {len(rows)} rows.")
    print("Review every row. Correct proposed_answer, gold_chunk_id, document and page.")
    print("Set status to: ok (model got it right) | fixed (you corrected it) | "
          "no-answer (not in the documents).")
    print("Then rename it to answer_key.csv. That file is frozen before any scoring.")


if __name__ == "__main__":
    main()
