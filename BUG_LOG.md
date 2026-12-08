# Bug Log

PHYS 7440 — MuPix documentation assistant
Maintained from Assignment 10 onward. Newest entry first.

---

## BUG-001 — Cache and provenance were rewritten with fresh timestamps on every run

**Found:** 2026-11-19 (Week 10)
**Status:** Fixed
**Failure mode category:** **Non-reproducibility** (class taxonomy), with a
**silent failure** character — nothing raised, nothing was logged as wrong, and
every run reported the same record counts.

### Description

Running the pipeline twice over completely unchanged sources produced different
output files. This violates the stated reproducibility requirement that running
the pipeline twice produces identical output.

The symptom was invisible from the console. Both runs printed the same summary —
430 PDF records, 25 arXiv records, 23 missing-field substitutions — and both
exited successfully. The difference only appeared when the output files were
hashed:

```
$ python data_pipeline_niloy.py && md5sum provenance_niloy.json
33a730c560f8fd92bbd32064d60d75b3  provenance_niloy.json

$ python data_pipeline_niloy.py && md5sum provenance_niloy.json
79c8520aa0ab9832e00ce8424206e58a  provenance_niloy.json
```

There were two independent causes, both traced to wall-clock timestamps being
treated as data rather than as metadata.

**Cause 1 — the SQLite cache (the more serious of the two).**
`load_pdf_chunks` stamps every record it builds with `retrieved_at = utc_now()`.
Those records were then written with `INSERT OR REPLACE`, which deletes the
existing row and inserts a new one wholesale. So on every run, all 430 PDF rows
had their `retrieved_at` overwritten with the current time, even though the
source PDFs had not changed and no network access had occurred. The cache file
therefore differed byte-for-byte between runs, and `retrieved_at` no longer meant
"when this data was retrieved" — it meant "when the pipeline last happened to
run", which is a different and much less useful claim. Any downstream
reproducibility check comparing cache hashes would fail, and any provenance
claim resting on `retrieved_at` was quietly wrong.

**Cause 2 — the provenance document.**
`write_provenance` set `"generated_at": utc_now()` unconditionally, so
`provenance_niloy.json` changed on every run regardless of whether its content
had changed.

### Lines affected

In `assignments/week09/data_pipeline_niloy.py`:

| Location | Before | Issue |
|---|---|---|
| `write_records`, SQL statement (~line 455 of the Assignment 9 version) | `INSERT OR REPLACE INTO records (...) VALUES (...)` | Replaced whole rows, overwriting `retrieved_at` on unchanged records |
| `write_provenance`, document construction (~line 570 of the Assignment 9 version) | `"generated_at": utc_now(),` | Unconditional wall-clock stamp |

### Fix applied

**Cause 1.** `INSERT OR REPLACE` was replaced with an explicit upsert
(`ON CONFLICT(record_id) DO UPDATE SET ...`) that updates every content field
from the incoming record but conditions `retrieved_at` on the source version:

```sql
retrieved_at = CASE
                   WHEN records.version = excluded.version
                   THEN records.retrieved_at
                   ELSE excluded.retrieved_at
               END
```

`version` is the sha256 of the source PDF for PDF records and the arXiv version
string for abstracts. So if the underlying source is unchanged, the original
access time is preserved; if the source genuinely changed, a new access time is
recorded. This restores the intended meaning of the field and makes the cache
stable across re-runs.

**Cause 2.** `generated_at` now records when the provenance *content* last
changed rather than when the script last ran. Before writing, the new document
is compared against the existing file with the timestamp excluded; if they are
otherwise identical, the previous timestamp is carried forward.

### Verification

Two consecutive runs over unchanged sources now produce byte-identical output:

```
$ python data_pipeline_niloy.py && md5sum provenance_niloy.json cache_niloy.sqlite
84896cd9886abf776a6165cfeec3d7bd  provenance_niloy.json
a56ffd75e51aeedafc25e306a998c149  cache_niloy.sqlite

$ python data_pipeline_niloy.py && md5sum provenance_niloy.json cache_niloy.sqlite
84896cd9886abf776a6165cfeec3d7bd  provenance_niloy.json
a56ffd75e51aeedafc25e306a998c149  cache_niloy.sqlite
```

### What this cost, and what found it

The bug had been present since Assignment 9 and survived a full round of testing
because every observable signal — exit status, record counts, substitution
counts, log messages — was identical between runs. Only hashing the artifacts
exposed it. The lesson carried into `REPRODUCIBILITY.md` is that "the pipeline
ran successfully twice" and "the pipeline produced the same thing twice" are
different claims, and only the second one is reproducibility.

---

## Origin of recorded bugs — AI-generated code

**Added:** 2026-12-08, in response to Week 11 peer review.

The review noted that this log did not say whether any recorded bug originated
in AI-generated code. It should, and the answer is yes.

**BUG-001 originated in AI-generated code.** `data_pipeline_niloy.py` was
drafted with Claude's assistance, and the `INSERT OR REPLACE` statement that
rewrote `retrieved_at` on all 430 cached records every run came from that draft.
The unconditional `"generated_at": utc_now()` in `write_provenance` came from
the same draft.

**Failure-mode category: silent non-determinism.** Nothing raised, nothing was
logged as wrong, record counts and exit status were identical between runs, and
the defect was invisible until the output artifacts were hashed. This category
is worth naming separately because it is the one least likely to be caught by
reading generated code: `INSERT OR REPLACE` is correct in isolation and reads as
idiomatic SQL. It is wrong only in relation to a requirement — that re-running
over unchanged sources produce unchanged output — which is stated in
`REPRODUCIBILITY.md` and nowhere in the code itself.

The generalisable lesson is that reviewing AI-generated code line by line does
not surface this class of defect, because each line is defensible. Only
executing the code twice and comparing artifacts does.

No other bug in this log originated in AI-generated code.

---
