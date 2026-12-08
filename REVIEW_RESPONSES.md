# Responses to Peer Review

**Repository:** `nrafat/ai-physics-niloy`

This document answers two separate reviews of this repository:

- **Part 1** — the Week 11 peer code review by Noel Alberto Cruz Venegas,
  received 2026-12-07.
- **Part 2** — the Week 12 Meeting 2 reproducibility audit by Isabel Sander,
  received 2026-12-03.

**Correction to an earlier scope note.** Part 2 was written on 2026-12-04 and
stated that the Week 11 peer review had never been received. That was true when
written and is no longer true: the review arrived on 2026-12-07 and is answered
in Part 1 below. The two reviews overlap in places, and where Part 2 already
settled a question Part 1 says so rather than repeating the argument.

---

# Part 1 — Week 11 peer code review (N. A. Cruz Venegas)

**Review of:** commit `7be12a65`, dated 2026-12-07
**Code changes in this response:** commit `e1837a9`
**Documentation changes in this response:** the commit that adds this document

Sixteen items were raised: four passes requiring no action, two blocking, seven
major and three minor. Every item is answered below. Ten were implemented, four
were passes, one is answered with evidence rather than a code change, and one is
declined with a reason.

## Summary

| # | Location | Category | Severity | Action |
|---|---|---|---|---|
| 1.1 | `provenance_niloy.json:22–36` | Reproduction | **Blocking** | Implemented — `e1837a9` |
| 1.2 | `Makefile:40–41`, `write_provenance` | Reproduction | **Blocking** | Implemented — `e1837a9` |
| 1.3 | `README.md` quick start | Reproduction | Major | Implemented — README §3 |
| 1.4 | `README.md:9`, `:129–131` | Reproduction | Minor | Implemented — README §Quick start, §5 |
| 1.5 | `requirements.txt` | Reproduction | Minor | Implemented — README §1 |
| 2.1 | `.gitignore:1`, `.env.example` | Keys | Passes | Acknowledged; history check offered |
| 2.2 | `run_eval_niloy.py:103–113` | Determinism | Major | Implemented — `e1837a9`, with the error message verified |
| 2.3 | `run_eval_niloy.py:34` | Determinism | Major | Implemented — `e1837a9` |
| 2.4 | `data_pipeline_niloy.py:124–140` | Seeds | Passes | Acknowledged |
| 3.1 | `data_pipeline_niloy.py:160–190` | Traceability | Major | Answered with evidence; no change needed |
| 3.2 | `provenance_niloy.json:22–36` | Traceability | Major | Partly declined — no URL exists for two of three |
| 3.3 | `metrics_niloy.json` | Traceability | Passes | Acknowledged |
| 4.1 | `ethics_statement_niloy.md:25` | AI disclosure | Major | Implemented — `e1837a9` |
| 4.2 | `ethics_statement_niloy.md:8–13` | AI disclosure | Major | Implemented — `e1837a9` |
| 4.3 | `BUG_LOG.md` | AI disclosure | Minor | Implemented — `BUG_LOG.md` |
| 4.4 | `ethics_statement_niloy.md` | AI disclosure | Passes | Acknowledged |

---

## 1.1 — BLOCKING — absolute paths in the provenance record

> "The PDF `source_url` and `path` entries are absolute paths on the author's
> machine ... nobody else can locate or hash the documents the provenance file
> describes."

**Implemented in `e1837a9`.** The finding is correct and the consequence the
reviewer draws is the right one: a provenance record that no one else can read
is not provenance.

`data_pipeline_niloy.py` now defines `REPO_ROOT` and a `repo_relative()` helper,
and `write_provenance` passes every recorded location through it — `log_file`,
the dataset `source_url`, `chunk_index`, and each entry in `files`. Paths that
fall outside the repository are returned unchanged, since there is no portable
way to express those.

Before:

```json
"path": "/home/nrafat/Documents/PHYS 7440 AI In PhysRes/phys7440/assignments/week07/Documentation/DissertationAugustin.pdf"
```

After:

```json
"path": "assignments/week07/Documentation/DissertationAugustin.pdf"
```

The second half of the proposed fix — saying where the PDFs can be obtained — is
answered under 3.2, where it is raised again.

The README's "Known failure modes" section carried a bullet describing this
defect. That bullet has been removed, since describing a fixed problem as a
known failure is worse than not describing it at all.

## 1.2 — BLOCKING — `make reproduce` destroys the committed hashes

> "Without the PDFs, every PDF `version` becomes `UNKNOWN` ... A reader who
> follows the README and skips that step ends up with a modified provenance
> record."

**Implemented in `e1837a9`**, by the second of the reviewer's two proposed
fixes — keeping the existing `version` hashes when a source file is absent.

A new helper, `_preserved_pdf_versions`, reads the hashes already on record and
carries forward any whose source file cannot be hashed on this machine. Entries
restored that way are tagged
`"version_source": "previous run (file not present)"` so the record states
plainly which digests were recomputed and which were inherited. A PDF that *is*
present and has genuinely changed still produces a new digest, so the fix cannot
mask a real change. The behaviour is covered by three cases: absent files
inherit, changed files update, and a missing prior record leaves the sentinel in
place.

The reviewer's first option — writing regenerated provenance to a separate path
— was not taken, because it would leave two provenance files and no statement of
which one is authoritative.

**One thing this does not fix, stated plainly.** `make reproduce` still rewrites
`provenance_niloy.json`: `generated_at` and `accessed_at` are refreshed on every
run, so `git status` will still show the file as modified. What has changed is
that the run no longer destroys information. The README's workaround
(`git checkout -- assignments/week09/provenance_niloy.json`) is withdrawn, as it
was protecting against the destructive behaviour rather than the timestamp.

## 1.3 — Major — runtime and cost were not stated

> "The README does not say how long `make reproduce` takes, or whether it costs
> anything."

**Implemented.** A "Runtime and cost" paragraph has been added to README §3. The
measured figure is 6.8 seconds wall clock on the development machine
(Python 3.12.3 / Linux Mint 22.2, 2026-12-08), with no network request and no
API call, so the monetary cost is zero and no key is needed. The reviewer's
inference about both was correct; it simply was not written down.

## 1.4 — Minor — Python 3.13 also works

> "I installed the pinned requirements on Python 3.13 with no changes and the
> pipeline ran to completion."

**Implemented.** This is information I did not have, since I only had 3.12
available. Both places that discuss the interpreter now record it: the
"Tested on" line at the top, and the known-failure bullet, which previously said
"use Python 3.12" and now reads "3.12 or newer", crediting the reviewer's run.
The underlying constraint is unchanged — the `numpy` and `pandas` pins ship no
wheels for interpreters *older* than 3.12 — so the bullet is narrowed rather
than removed.

## 1.5 — Minor — the API-calling path is not in the documented requirements file

> "Anyone who wants to rerun the model calls will not find the pinned version in
> the file the README tells them to install."

**Implemented.** README §1 now carries a "Which file you need" note: the
headline result needs neither a key nor `anthropic`, and `anthropic==1.5.0` is
pinned in `requirements-full.txt`, needed only for `run_eval_niloy.py --run`.

I did not add a third `requirements-eval.txt`. Two requirements files already
invite the question of which to install; a third would make that worse, and the
distinction the reviewer is pointing at is one sentence of documentation rather
than a packaging problem.

## 2.1 — Passes — key handling

> "A search of the committed files for `sk-`, `api_key`, `Bearer` and `token`
> found only placeholders ... I could not check git history because the archive
> I was given contains no `.git` folder."

Noted with thanks, and the gap is worth closing. The archive was my choice of
delivery and it is what prevented the history check. The repository is now
shared directly, and the check the README suggests can be run against it:

```bash
git log --all --full-diff -p | grep -i -E 'sk-ant-[A-Za-z0-9]|api_key *= *["\x27]sk'
```

This returns nothing on the current history.

## 2.2 — Major — the temperature fallback swallows unrelated errors

> "The disclosure is good. The code is the problem, because an unrelated
> `TypeError` triggers the same silent retry. ... Please also show the exact
> error message from `anthropic==1.5.0` so the claim can be checked."

**Implemented in `e1837a9`, and the claim has been checked.** This is the best
finding in the review: the disclosure was accurate but the code behind it was
not defensible. A bare `except TypeError` would also catch a genuine programming
error — a malformed `messages` list, for instance — rerun the same bad call
without `temperature`, and report the result as a legitimate non-deterministic
sample.

`call_llm` now re-raises any `TypeError` whose message does not name
`temperature`, and records the exact SDK message when it does. `mode_run` prints
it verbatim alongside the existing note, so the claim is checkable from a run
rather than only from the documentation. Three cases were tested: the known SDK
rejection falls back and records the message, an unrelated `TypeError`
propagates, and an SDK that accepts the argument takes the deterministic path.

The message the reviewer asked for, from `anthropic==1.5.0`:

```
TypeError: Messages.create() got an unexpected keyword argument 'temperature'
```

This was confirmed directly against that version: `temperature` is absent from
the signature of `Messages.create`, so the rejection happens at call time rather
than being an API error. The claim in `REPRODUCIBILITY.md` stands, and it is now
supported by something a reader can reproduce in two lines.

## 2.3 — Major — the default model is not the one that produced the result

> "`DEFAULT_MODEL` is `claude-sonnet-4-5`, but `metrics_niloy.json` and the
> README expected-output table record `claude-sonnet-5-5`."

**Implemented in `e1837a9`.** `DEFAULT_MODEL` now falls back to
`claude-sonnet-5-5`, the model that produced the committed run, with a comment
recording why.

The consequence is worse than the reviewer states, and that is worth recording:
`claude-sonnet-4-5` was retired on 2026-11-30. A reader running with defaults
did not get a quietly different model — they got a 404. Isabel Sander raised the
same mismatch from the `.env.example` side (Part 2, item 5) and that file was
fixed then; the script's own default was missed, which is precisely why two
independent reviews are worth more than one.

## 2.4 — Passes — seeds

> "`set_seeds()` pins `numpy.random` and Python's `random` to 42 and logs the
> fact at the start of each run."

Noted. One caveat already in the README is worth repeating here: those seeds are
currently inert, because no sampling occurs in the ingestion path. They are set
against the point at which a sampling step is added, not because anything today
depends on them.

## 3.1 — Major — do any scored questions depend on a substituted value?

> "All 23 `sensor_generation` values were replaced with `UNKNOWN` ... The open
> question is whether any of the 11 scored questions depends on those chunks."

**Answered: none of them does.** No code change is needed, and here is the
reasoning, which is checkable against committed files.

All 23 substitutions are `sensor_generation` fields on arXiv abstracts — 92% of
the arXiv material names no specific sensor generation. This is recorded in
`provenance_niloy.json` under `missing_field_substitutions`, where every entry's
`source_url` is an arXiv abs URL, and summarised in README §Assignment 9. No PDF
chunk required a sentinel.

The scored evaluation never sees an arXiv record. `run_eval_niloy.py` builds
each question's context from `retrieved_chunk_ids` in `answer_key.csv`, resolved
against `assignments/week07/index/chunks.jsonl` — the PDF chunk index. The
arXiv records live only in `cache_niloy.sqlite` and are used by the Week 9
retrieval comparison, not by the Week 12 scoring run.

So the substituted field is absent from the scored path twice over: it is a
field the generation step does not read, on records the generation step does not
see. The reviewer's question was the right one to ask, since nothing in the
documentation ruled it out; this answer has been added to the README's
Assignment 9 limitations rather than left only in this document.

## 3.2 — Major — no source location for the PDFs (partly declined)

> "The provenance records each PDF by path and hash, but gives no publisher,
> repository or other source where a reader could obtain the file."

**Accepted in principle, and partly declined in practice.** The rubric's
requirement is real and I am not disputing it: an unverifiable hash is a weak
record.

The obstacle is that no URL exists for two of the three documents. They are Mu3e
collaboration internal notes, distributed within the collaboration and not
published. I cannot supply a link that does not exist, and inventing a plausible
one would be worse than the current gap. The third is a doctoral dissertation
and is a citable published work.

What I am doing instead is what Part 2 item 4 settled for the same finding: the
documents will be named by full formal citation in the paper's
data-availability statement, so a reader can identify exactly which document
each hash belongs to even without being able to download it. Identification is
achievable; redistribution is not.

This is a genuine limitation of the work rather than a defect that has been
repaired, and it is recorded as such.

## 3.3 — Passes — traceability of the headline number

> "I followed the result from `pipeline_answers_niloy.csv` through
> `run_eval_niloy.py --score` to `metrics_niloy.json`, and the 7/11 result and
> the Wilson interval reproduce exactly."

Noted, and the independent reproduction is appreciated — it is the strongest
evidence in either review that the pipeline does what it claims. Re-run after
the changes in `e1837a9`, the numbers are unchanged: 7/11 = 0.6364 with 95%
Wilson interval [0.3538, 0.8483] for both conditions, difference 0.00, model
`claude-sonnet-5-5`. No change in this response touches the result.

## 4.1 — Major — the question count is wrong

> "The ethics statement describes the answer key as covering a '15-question
> evaluation set.' `answer_key.csv` has 11 rows."

**Implemented in `e1837a9`. The reviewer is right and the error was mine.**

Fifteen was the size of the evaluation set as originally planned in Assignment
8. The set was reduced to 11 when the key was built, and the ethics statement —
written later — repeated the planning figure instead of the figure in the file.
Nobody could have reconciled the two from the repository, which is exactly the
reviewer's point.

The statement now says 11 and notes that all 11 are scored in the committed run.

## 4.2 — Major — the evaluation model is missing from the table

> "The table lists `claude-sonnet-4-6` for Assignments 5 and 8 but does not
> include `claude-sonnet-5-5`, which the committed evaluation records."

**Implemented in `e1837a9`.** A row for `claude-sonnet-5-5` has been added,
attributed to the Assignment 12 evaluation run and naming
`assignments/week12/run_eval_niloy.py`. The statement's description of where
generation happens has been corrected along with it: the previous wording said
the model is always supplied by the MCP client, which is true of interactive use
but not of the scored evaluation, where the script calls the model directly.

The second half of the finding is also implemented: the limitations section now
records that the committed evaluation ran at the API default temperature rather
than at 0, cross-references `metrics_niloy.json` (`temperature_zero = False`),
and notes the practical consequence — re-running `--run` will not necessarily
reproduce the same answers, though re-scoring the committed answers with
`make paper` reproduces the reported figures exactly.

## 4.3 — Minor — AI-introduced bugs are not classified

> "The log does not say whether any bug was introduced by AI-generated code."

**Implemented in `BUG_LOG.md`.** The answer is yes, and saying so is more useful
than a clean record would be.

BUG-001 was in AI-generated code. `data_pipeline_niloy.py` was drafted with
Claude's assistance, and the `INSERT OR REPLACE` statement that rewrote
`retrieved_at` on every run came from that draft. Its failure-mode category is
silent non-determinism: nothing raised an error, every console signal was
identical between runs, and the defect was invisible until the output artifacts
were hashed. That category is worth naming because it is the one least likely to
be caught by reading generated code — it looks correct, and only behaves
incorrectly across runs.

## 4.4 — Passes — disclosure of tools and verification

Noted. Two of the specific gaps the reviewer found in that statement are
addressed under 4.1 and 4.2.

## Section 5 — "What works well"

No action required. One point is worth answering directly: the reviewer
describes the honest reporting of a negative result as good science. The
negative result is that adding arXiv abstracts pushed gold chunks down one rank
for three questions and improved none. It remains the most informative finding
in the project, and the Week 12 result — a difference of 0.00 between the full
pipeline and the BM25 baseline — is a second one. Neither is flattering and
both are reported in the README's expected-output tables.

---

# Part 2 — Week 12 Meeting 2 reproducibility audit (I. Sander)

**Review of:** commit `63ca445`, dated 2026-12-03
**This response:** commit `09da000`, dated 2026-12-04

All five audited items were rated PARTIAL; none were rated FAIL. Six fixes were
requested.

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

**Update, 2026-12-08.** The relative-paths fix is no longer an open item: it was
implemented in `e1837a9` after the same defect was raised independently in the
Week 11 review. See Part 1, item 1.1.

## Item 5 — `.env.example` is incomplete

> "Add `EVAL_MODEL=claude-sonnet-5-5` ... Otherwise `run_eval_niloy.py --run` silently uses its default, `claude-sonnet-4-5`."

Fixed in `09da000`, and the reviewer has understated it: `claude-sonnet-4-5` was
retired on 2026-11-30, so the fallback does not silently produce different
results, it fails with a 404. The `.env.example` entry now says so explicitly.
This was the most useful finding in the audit.

**Update, 2026-12-08.** The script's own `DEFAULT_MODEL` still carried the
retired model and was corrected in `e1837a9`. See Part 1, item 2.3.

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

**Update, 2026-12-08.** The disclosure was accurate but the code behind it was
not: the fallback caught every `TypeError`, not only the one it described. Fixed
in `e1837a9`, and the SDK's exact error message is now quoted. See Part 1,
item 2.2.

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
