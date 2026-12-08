# AI Tools and Ethics Statement

## Tools used

**Claude (Anthropic)**, accessed through the claude.ai web interface, was used
throughout development. Model versions, by assignment:

| Model | Used in |
|---|---|
| `claude-haiku-4-5-20251001` | Assignment 2 |
| `claude-3-5-sonnet-20241022` | Assignment 3 |
| `claude-sonnet-4-5` | Assignments 4, 6 |
| `claude-sonnet-4-6` | Assignments 5, 8 |
| `claude-sonnet-5-5` | Assignment 12 evaluation run (`assignments/week12/run_eval_niloy.py`) |

**`sentence-transformers/all-MiniLM-L6-v2`** — local embedding model used for
document retrieval. It is not generative; no text it produced appears in this work.

**BM25** — the retrieval baseline. A ranking function with no model component.

## What each was used for

Claude was used for code generation and debugging across all assignments, for
drafting prose in READMEs and reports, and for one task that affects the results
directly: `assignments/week08/propose_keys.py` used `claude-sonnet-4-6` to
generate a draft answer key for the evaluation set over the three MuPix
documents. That set contains 11 questions, and all 11 are scored in the
committed evaluation run.

The Week 12 evaluation (`run_eval_niloy.py`) calls `claude-sonnet-5-5` directly
to answer the 11 scored questions. The MCP server itself contains no call to a
generative API: it exposes tools to an MCP client, and in interactive use the
generation model is supplied by that client rather than by this codebase, so the
model used at query time is not fixed by this repository.

## How outputs were verified

Draft answer-key entries were checked against the source documents by hand and
corrected before any scoring was run. Retrieval performance was measured against
a BM25 baseline on the same documents and the same questions, so improvements
attributable to the full system can be separated from what plain keyword search
already achieves. The pipeline is covered by a pytest suite. Factual claims drawn
from the MuPix documentation were traced back to the source documents.

## Limitations a reader should know

The answer key was AI-drafted before being hand-corrected, and correcting a draft
is not equivalent to writing one from scratch. A draft answer that was wrong in a
plausible-looking way is less likely to be caught by review than it would have
been by independent construction. Evaluation scores computed against this key
should be read with that in mind.

The committed evaluation did not run at `temperature=0`. The installed
`anthropic` client rejects the `temperature` argument, so the call fell back to
the API default, and the recorded answers are therefore a single
non-deterministic sample rather than a deterministic one. `metrics_niloy.json`
records this as `temperature_zero = False`. Re-running the evaluation will not
necessarily reproduce the same answers, though re-scoring the committed answers
with `make paper` reproduces the reported figures exactly.

Separately, in interactive use the generation model is supplied by the MCP
client, so results obtained that way are not reproducible to an exact model
version from this repository alone. A reader reproducing this work should record
which client and model they used.
