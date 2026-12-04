# Reproducibility

PHYS 7440 — MuPix documentation assistant
Last updated: 2026-11-19 (Assignment 10)

This document lists every source of randomness and non-determinism in the
project pipeline and states how each one is controlled. The standard it is
written to: **running the pipeline twice over unchanged sources must produce
byte-identical output.**

---

## 1. Seeds

All seeds are pinned to **42** in `set_seeds()` in
`assignments/week09/data_pipeline_niloy.py`, which is called from `main()`
before any pipeline work begins.

| Generator | Where set | Value |
|---|---|---|
| `numpy.random` | `set_seeds()` — `np.random.seed(42)` | 42 |
| Python `random` | `set_seeds()` — `random.seed(42)` | 42 |

The seeding is logged at the start of every run, so the log file itself records
that it happened:

```json
{"timestamp": "...", "level": "INFO", "logger": "data_pipeline",
 "message": "seeds pinned: numpy=42, random=42"}
```

Neither generator is currently load-bearing in the ingestion pipeline — the
retrieval and normalization paths are deterministic by construction. They are
pinned anyway because the evaluation notebook shares this process, and because
an unseeded generator that is harmless today becomes a reproducibility defect
the moment any sampling is introduced.

---

## 2. Language-model calls

**Temperature is set to 0 where the client library accepts it**, which is the
lowest setting both providers accept.

**Exception, Week 12.** The installed `anthropic` client (1.5.0) rejects the
`temperature` argument outright, so the Week 12 evaluation run was made at the
API default rather than at 0. `run_eval_niloy.py` detects this, falls back, and
records the outcome: `metrics_niloy.json` and every row of
`pipeline_answers_niloy.csv` carry `temperature_zero = False`. The reported
answers are therefore a single non-deterministic sample, not a deterministic
one. Upgrading the client is the fix; until then this is stated rather than
claimed away. The model name and version are recorded
with each call rather than relying on a provider alias.

Two caveats are stated honestly rather than claimed away:

- Temperature 0 gives **determinism in sampling, not identical output across
  time**. Providers update model weights behind a given name, so a call made
  today and the same call made in six months may differ even at temperature 0.
- Temperature 0 gives determinism, **not accuracy**. A reproducible wrong answer
  is still wrong.

For this reason, model outputs used in reported results are cached to disk
alongside the model identifier, so a reader reproducing the analysis reads the
recorded responses rather than re-issuing calls.

---

## 3. Non-deterministic components a seed cannot control

### 3.1 The arXiv API (the main one)

`fetch_arxiv_raw` queries the live arXiv API for the 25 most recent Mu3e /
MuPix / HV-MAPS papers, sorted by submission date descending. **This query
returns different results over time** — new papers are posted, and existing
papers gain new versions. No seed can control this.

**How it is controlled:** by caching, not by seeding. The first run writes all
25 abstracts into `cache_niloy.sqlite`, and every subsequent run is served from
that cache and issues no network call at all. The cache file is committed to the
repository, so a fresh clone reproduces the exact dataset used for the reported
results without contacting arXiv.

The network path is only taken when the cache is empty or when `--refresh` is
passed explicitly. Running with `--refresh` **will** change your data and is not
part of the reproduction procedure.

Each record also carries a `version` field (the arXiv `v1`/`v2` string), so the
exact revision of every abstract in the cache is recorded.

### 3.2 Wall-clock timestamps

Timestamps are inherently non-reproducible, and mishandling them was the subject
of BUG-001 (see `BUG_LOG.md`). The policy now in force:

- `retrieved_at` on a cached record is preserved across re-runs as long as the
  source `version` is unchanged. It records when the data was actually
  retrieved, not when the script last ran.
- `generated_at` in `provenance_niloy.json` records when the provenance content
  last *changed*. If a run produces otherwise-identical provenance, the previous
  timestamp is carried forward.
- Timestamps in the JSON log file (`week10/logs/pipeline_run.jsonl`) are
  genuinely per-run and are **expected** to differ between runs. The log is a
  record of execution, not an output artifact, and is excluded from
  byte-identity checks.

### 3.3 Source PDFs

The PDF corpus is local and static, but a changed file would silently change all
downstream results. Each source PDF is hashed with SHA-256 and the digest stored
as that record's `version`, and the hashes are listed in
`provenance_niloy.json`. A reader can verify they are working from the same
documents.

### 3.4 Elapsed times

`elapsed_ms` in the log varies run to run by machine load and network latency.
This is measurement data, not output, and is excluded from byte-identity checks.

---

## 4. Environment

| Item | Value |
|---|---|
| Python | 3.12.3 |
| OS | Linux Mint 22.2 |
| Environment manager | `venv` + `pip` (not conda) |
| Dependency pinning | `requirements.txt`, pinned via `pip freeze` |

---

## 5. Verifying reproducibility

From the repository root:

```bash
make verify-reproducible
```

This runs the pipeline twice and compares MD5 hashes of both output artifacts.
The expected result is that both hashes match on both files. Equivalently, by
hand:

```bash
cd assignments/week09
python data_pipeline_niloy.py && md5sum provenance_niloy.json cache_niloy.sqlite
python data_pipeline_niloy.py && md5sum provenance_niloy.json cache_niloy.sqlite
```

Verified 2026-11-19 — `make verify-reproducible` reported:

```
REPRODUCIBLE — both runs produced identical output:
657189fd29a26c99649969322bce993c  provenance_niloy.json
a56ffd75e51aeedafc25e306a998c149  cache_niloy.sqlite
```

**What to check, and what not to.** The claim being made is that the two runs
agree with *each other*, not that they match any particular hash printed here.
The cache hash is stable across sessions as long as the sources are unchanged.
The provenance hash legitimately changes whenever the provenance content
changes — for example after a `--refresh` run re-fetches arXiv and records new
access times for those records. A reader reproducing this should expect the two
runs to agree, and should not expect `provenance_niloy.json` to match the digest
above if any `--refresh` has happened since.

---

## 6. What is *not* reproducible, stated plainly

- A run with `--refresh` contacts arXiv and will generally produce a different
  dataset. This is intended behaviour, not a defect.
- The log file accumulates across runs and its timestamps and elapsed times
  differ every time.
- Results produced before the BUG-001 fix (commits prior to Week 10) were
  generated with a cache whose `retrieved_at` fields were rewritten on each run.
  The data content was unaffected; only the access timestamps were wrong.
