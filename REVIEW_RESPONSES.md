# Responses to Peer Review

**Repository:** `nrafat/ai-physics-niloy`
**Reviewer:** Isabel Sander
**Review:** W12M2 reproducibility audit of commit `63ca445`, dated 2026-12-03
**This response:** commit `09da000`, dated 2026-12-04

**Scope note.** The Week 11 peer review assigned to my Week 11 partner was never
received; I was unable to obtain their repository details despite asking. This
document therefore responds to the reproducibility audit I did receive, which
covers the same repository against a more detailed checklist. All five audited
items were rated PARTIAL; none were rated FAIL. Six fixes were requested.

## Summary

| # | Reviewer's requested fix | Action | Where |
|---|---|---|---|
| 1 | `make reproduce` must regenerate the paper's figure | Implemented | `09da000` — `Makefile` |
| 2 | Document the Intel macOS install failure | Implemented | `09da000` — `README.md` §5 |
| 3 | Name the generating command in the figure caption | Implemented | `09da000` — `results_draft_niloy.tex` |
| 4 | Provenance must cover the actual committed inputs | Alternative proposed | see below |
| 5 | `.env.example` must document `EVAL_MODEL` | Implemented | `09da000` — `.env.example` |
| 6 | Publish the paper's expected values; fix the temperature claim | Implemented | `09da000` — `README.md` §4, `REPRODUCIBILITY.md` §2 |

## Item 1 — the paper's figure is not regenerated

> "`results_fig1_niloy.pdf`, the only figure in the results draft, comes from `run_eval_niloy.py --score`, which no target runs."

Fixed in `09da000`. A `paper` target now runs
`python assignments/week12/run_eval_niloy.py --score`, and `reproduce` depends on
both `result` and `paper`. The reviewer's observation that `--score` needs no API
key is correct and is why this is safe to put in the default reproduction path:
it re-scores committed answers against a committed key and draws no random
numbers. `make paper` was run before committing and regenerated the figure.

## Item 2 — install fails on Intel macOS

> "`cryptography` ... had to be compiled from source and failed."

Fixed in `09da000`. The README's known failure modes now carry the platform, the
symptom and the `--only-binary=cryptography` workaround, credited to the
reviewer's run on Darwin 24 / x86_64. I have not pinned `cryptography`: the
failure is a missing wheel for one platform rather than a version incompatibility,
and pinning a version that happened to work on the reviewer's machine would be
guessing at the general case.

## Item 3 — the figure is not named

> "the caption at `:40-44` names no script."

Fixed in `09da000`. The caption now names `run_eval_niloy.py --score` and
`make paper`.

## Item 4 — data provenance (alternative proposed)

> "Hash the files the pipeline reads: `chunks.jsonl` ... the Week 8 answer key and baseline. Add an entry for the LLM-generated `pipeline_answers_niloy.csv` ... Write all paths relative to the repository root."

I accept the finding and am implementing part of it differently, for one reason.
Every file the reviewer lists — `chunks.jsonl`, `answer_key.csv`,
`baseline_results.csv`, `pipeline_answers_niloy.csv` — is committed, and git
already content-addresses every committed blob. Recording a second hash for each
inside `provenance_niloy.json` creates two sources of truth for the same fact,
and because `make reproduce` rewrites that file on every run, the copy that
drifts first is the one in the JSON. The provenance file's job in this project is
to record what came from *outside* the repository and cannot be recovered from
it; for files git already tracks, the commit SHA is the stronger record.

What I accept without qualification is the rest of the finding: the file writes
absolute machine-specific paths (`/home/nrafat/...`), and the only hashes it does
carry belong to the three PDFs, which are not committed and therefore cannot be
checked by anyone. Those two together mean no reader can verify a single entry.
Writing paths relative to the repository root is the fix for the first and is
recorded as an open item in `self_audit_checklist_niloy.md`. For the second, the
PDFs are internal documents with no public URL, so a formal citation in the
paper's data-availability statement is the only substitute available — a URL
cannot be supplied.

## Item 5 — `.env.example` is incomplete

> "Add `EVAL_MODEL=claude-sonnet-5-5` ... Otherwise `run_eval_niloy.py --run` silently uses its default, `claude-sonnet-4-5`."

Fixed in `09da000`, and the reviewer has understated it: `claude-sonnet-4-5` was
retired on 2026-11-30, so the fallback does not silently produce different
results, it fails with a 404. The `.env.example` entry now says so explicitly.
This was the most useful finding in the audit.

## Item 6 — expected values and the temperature claim

> "`REPRODUCIBILITY.md:42` says 'Temperature is set to 0 for every model call in the project', but `metrics_niloy.json` and every row of `pipeline_answers_niloy.csv` record `temperature_zero = False`."

Both fixed in `09da000`. The README's expected outputs now carry the paper's
numbers (11 questions, 7/11 = 0.64 with 95% Wilson interval [0.35, 0.85] for both
conditions, difference 0.00, model `claude-sonnet-5-5`).
`REPRODUCIBILITY.md` now states that the installed client rejects the
`temperature` argument, that the Week 12 run therefore used the API default, and
that the reported answers are a single non-deterministic sample rather than a
deterministic one. The contradiction was real and the document claimed something
the code records as false.

## Reviewer's question — the grading rubric

> "Is the grading rubric written down anywhere, e.g. for q02, where the model answered 'about 410 mm²' against a gold answer of '20.48×20 mm² (or 400 mm²)'?"

It was not written down, which is a fair criticism of a hand-graded metric. The
rule actually applied, stated here and to be added to the evaluation protocol:

1. An answer is correct if it states the gold quantity with the right value and
   units. Additional correct commentary does not disqualify it.
2. Where the documentation itself gives two values, an answer matching either is
   correct.
3. Where an answer surfaces the gold value but its final stated conclusion
   contradicts it, it is incorrect.

Rule 1 is why q02 was marked correct: the dimensions match the key exactly, and
409.6 mm² is the product of those dimensions, with the documentation's 400 mm²
being a rounding the model flagged rather than reproduced. Rule 3 is why q03 was
marked incorrect: the answer displayed 100 µm and then concluded 50 µm. Three of
eleven answers were abstentions and scored as incorrect.
