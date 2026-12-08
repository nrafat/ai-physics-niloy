# ai-physics-niloy
**PHYS 7440 — Generative AI in Physics Research**  
Nafis Niloy

---

## Quick start — reproduce the key result

**Tested on:** Python 3.12.3 (Linux Mint 22.2), and Python 3.13 — a reviewer
installed the pinned requirements unchanged on 3.13 on 2026-12-07 and the
pipeline ran to completion.

### 1. Install

```bash
git clone https://github.com/nrafat/ai-physics-niloy.git
cd ai-physics-niloy
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

`requirements.txt` pins only the packages needed to reproduce the result. The
complete frozen development environment is in `requirements-full.txt`.

**Which file you need.** Reproducing the headline result requires neither an API
key nor the `anthropic` package — `make reproduce` and `make paper` are entirely
offline. `anthropic` is pinned in `requirements-full.txt` only (`anthropic==1.5.0`),
and is needed solely to regenerate the model's answers with
`run_eval_niloy.py --run`. Install that file instead if you intend to re-run the
model calls.

### 2. Data

**There is no download step.** Everything `make reproduce` reads is committed:

| Input | Location |
|---|---|
| MuPix/Mu3e documentation chunk index (430 chunks) | `assignments/week07/index/chunks.jsonl` |
| arXiv abstracts (25 entries), cached | `assignments/week09/cache_niloy.sqlite` |

The pipeline is served entirely from the committed SQLite cache and makes no
network call. No API key is required.

**The source PDFs are not in this repository.** `chunks.jsonl` was built by the
Week 7 ingester from three MuPix/Mu3e documents, which are not redistributed
here. Nothing in `make reproduce` reads them — the chunk index is the input.
They matter for one thing only: provenance hashing. See section 5.

### 3. Reproduce

```bash
make reproduce
```

Run from the repository root. This runs the ingestion pipeline and executes the
Week 9 lab notebook in place, regenerating both figures.

**Runtime and cost.** About 7 seconds end to end on the development machine
(measured 6.8 s wall clock, Python 3.12.3 / Linux Mint 22.2, 2026-12-08). It
issues no network request and makes no API call, so it costs nothing and needs
no key. Notebook execution dominates that time; `nbconvert` is capped at a
600-second timeout, which leaves a slow machine ample headroom.

### 4. Expected outputs

**Week 12 paper result** (`make paper`, or
`python assignments/week12/run_eval_niloy.py --score`). No API key needed:

| Quantity | Expected |
|---|---|
| Questions scored | 11 |
| Full pipeline correct | 7/11 = 0.64, 95% Wilson [0.35, 0.85] |
| BM25 baseline correct | 7/11 = 0.64, 95% Wilson [0.35, 0.85] |
| Difference | 0.00 |
| Model | `claude-sonnet-5-5` |

Written to `assignments/week12/metrics_niloy.json` and
`assignments/week12/results_fig1_niloy.pdf`.

`make reproduce` rewrites `provenance_niloy.json`, `cache_niloy.sqlite` and
both figures.

**Do not verify these by checksum.** None of them are byte-reproducible across
machines. The provenance file records wall-clock timestamps;
the SQLite file's internal layout is rewritten on every run; matplotlib output
varies by version. A fresh clone will produce different hashes from the
committed copies, and that is expected rather than a failure. Section 5 says
what varies and why.

**Verify by value instead.** The pipeline's console output must report 430 pdf
records and 25 arXiv records, the arXiv source served from cache with no API
call, and 23 missing-field substitutions.

`rank_comparison_niloy.png` must show:

| Quantity | Expected |
|---|---|
| Hit rate at top-5, all three conditions | 90% |
| Mean gold-chunk rank, PDF only | 2.30 |
| Mean gold-chunk rank, PDF + arXiv | 2.60 |
| Questions whose gold rank fell | 3 (q01, q03, q09) |
| Questions whose gold rank improved | 0 |

To confirm the pipeline is deterministic across consecutive runs:

```bash
make verify-reproducible
```

Note the scope of that check. It runs the pipeline twice on one machine and
compares the two runs against each other. It does **not** compare a regenerated
artifact against the committed one — a weaker guarantee than it first appears,
and the reason the checksum claim above was removed.

### 5. Known failure modes

**Intel macOS: `pip install -r requirements.txt` fails building `cryptography`.**
`cryptography` has no prebuilt wheel for that platform and the source build needs
a Rust/OpenSSL toolchain. Install with a binary wheel instead:

```bash
 pip install --only-binary=cryptography -r requirements.txt
```

Reported by a reviewer on Darwin 24 / Intel x86_64, 2026-12-03.

- **`make reproduce` rewrites `provenance_niloy.json`, but no longer degrades
  it.** Every PDF `version` field is a sha256 of a source document, and those
  documents are not in this repository, so on any machine but the author's they
  cannot be hashed. The writer now carries the previously recorded digest
  forward when the file itself is absent, tagging the entry
  `"version_source": "previous run (file not present)"`, rather than overwriting
  the digest with the sentinel `UNKNOWN`. A PDF that *is* present and has
  changed still updates normally. The file's `generated_at` and `accessed_at`
  timestamps are still rewritten on every run, so the file does change — it no
  longer loses information. The previous workaround
  (`git checkout -- assignments/week09/provenance_niloy.json`) is withdrawn and
  is no longer needed. Fixed 2026-12-08 in response to peer review.
- **`make reproduce` fails when run from outside the repository root.** The
  Makefile uses paths relative to the root. Workaround: `cd` to the root first.
- **Notebook execution aborts on a slow machine.** `nbconvert` is capped at a
  600-second timeout. Workaround: raise `--ExecutePreprocessor.timeout` in the
  `result` target of the `Makefile`.
- **The pins assume Python 3.12 or newer.** `numpy==2.5.3` and `pandas==3.1.0`
  ship no wheels for older interpreters, so `pip install` falls back to a source
  build that usually fails. Python 3.13 was confirmed working by a reviewer on
  2026-12-07 with the pins unchanged. Workaround: use Python 3.12 or 3.13.
- **`assignments/week10/logs/pipeline_run.jsonl` grows on every run.** It is
  opened in append mode by design, so it holds all runs rather than the latest.
  Workaround: `make clean-logs`.

---

## Assignment 2 — First Contact: Querying an LLM API with Physics Questions

### What this notebook does

`assignments/week02/week02_niloy.ipynb` queries the Anthropic Claude API with three physics questions
that have independently verifiable answers: the muon rest mass, the inverse
fine-structure constant, and the ground-state binding energy of muonic hydrogen.
For each question, the notebook records the model's response verbatim, retrieves
the accepted value programmatically from `scipy.constants` (CODATA 2022), computes
the absolute and relative discrepancy, and classifies the response as correct,
approximately correct, or hallucinated. The notebook is self-contained and runs
top-to-bottom without manual intervention.

**Environment:** Python virtual environment managed with `venv` and `pip` (not conda). Dependencies are pinned in `requirements.txt`.

---

### Reproducing the results from scratch

1. **Clone the repository**
   ```bash
   git clone https://github.com/nrafat/ai-physics-niloy.git
   cd ai-physics-niloy
   ```

2. **Create and activate a virtual environment**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Set up your API key**  
   Copy `.env.example` to `.env` and fill in your Anthropic API key:
   ```bash
   cp .env.example .env
   # then edit .env and set ANTHROPIC_API_KEY=sk-ant-...
   ```
   The key is never committed — `.env` is listed in `.gitignore`.

5. **Run the notebook**
   ```bash
   jupyter notebook assignments/week02/week02_niloy.ipynb
   ```
   Run all cells top-to-bottom. Cells make live API calls; results will vary
   slightly across runs unless `temperature=0` is set in `query_llm`.

> **Note:** No API keys appear anywhere in the committed repository.
> Confirm with `git log --all --full-diff -p | grep -i api_key` — it should return nothing.

---

### Reflection on LLM reliability in physics

This assignment revealed three distinct failure modes. First, digit truncation:
the model returned the muon mass as 105.6583 MeV/c², silently dropping the last
two significant figures (the accepted value is 105.6583755). The leading digits
were correct — they are heavily constrained by training data — but the tail was
lost without warning. Second, stale data: for the inverse fine-structure constant,
the model returned the CODATA 2018 value (137.035999084) rather than the current
CODATA 2022 value (137.035999177), and did so with no hedging. For most purposes
this difference is negligible, but it illustrates that a model cannot self-update
and may confidently cite an outdated constant. Third, reasoning failure: the
muonic hydrogen ground-state energy query returned −2.53 eV, which is wrong by
three orders of magnitude. The correct answer (−2528.49 eV) requires applying
the reduced-mass correction to the Bohr energy formula; the model appears to have
neither recalled nor derived this. The practical lesson is that LLM outputs for
precision numerical constants must always be cross-checked against a primary
source (PDG, NIST, or `scipy.constants`), and that physics reasoning involving
multiple correction factors is the highest-risk category of query.

---

## Assignment 5 — Tool-Augmented Physics Agent with MCP

An MCP server exposing two physics-database tools to an LLM, and a notebook that
runs an agentic loop against it. The model decides which tools to call and with
what arguments; the notebook logs every call so the whole chain is visible.

### Files

| File | Contents |
|---|---|
| `assignments/week05/mcp_server_week05_niloy.py` | MCP server: `query_simbad` and `search_arxiv` |
| `assignments/week05/week05_niloy.ipynb` | Agentic loop, cross-checks, discrepancy audit |
| `assignments/week05/week05_failures_niloy.md` | Four documented failure modes |

### Reproducing from scratch

Clone the repository and create a virtual environment at its root, as in steps
1–4 above; the same `.venv`, `requirements.txt` and `.env` serve both assignments.
Assignment 5 needs `ANTHROPIC_API_KEY` in `.env`, read through `os.environ` rather
than appearing anywhere in the code or notebook. Then open
`assignments/week05/week05_niloy.ipynb`, select the virtual environment as the
kernel, and run all cells from top to bottom. **The MCP server does not need to be
started by hand**: the notebook launches it as a subprocess using `sys.executable`
and a path resolved relative to the notebook's own location, so no path editing is
required on a fresh clone. The server itself needs no API key, since SIMBAD and
arXiv are both open services. Both are queried live, so results will differ from
the committed output as new papers appear.

### Environment

Python 3.12.3 on Linux Mint 22.2.

| Package | Version |
|---|---|
| mcp | 2.2.0 |
| anthropic | 1.5.0 |
| astroquery | 0.4.11 |
| arxiv | 4.0.1 |
| astropy | 8.0.1 |
| python-dotenv | 1.2.3 |

**Note on the `mcp` SDK.** Version 2.0 renamed `FastMCP` to `MCPServer`
(`from mcp.server.mcpserver import MCPServer`) and switched the Python model
attributes to snake_case — `is_error` and `input_schema` where 1.x used `isError`
and `inputSchema`. The wire format is unchanged. Code written against `mcp` 1.x
will not run here, and vice versa, so the pinned version matters.

**Note on `astroquery`.** Version 0.4.11 serves SIMBAD over TAP, and the required
columns are `otype`, `sp_type`, `plx_value` and `rvz_radvel`. The pre-TAP aliases
(`sptype`, `plx`, `rv_value`) are still accepted by `add_votable_fields()` but at
least one of them resolves to a column that does not exist, failing only when the
query runs. See Failure Mode 1 in `week05_failures_niloy.md`.

### Model and version caveats

`claude-sonnet-4-6`, via the Anthropic Messages API.

**The model is not deterministic.** Two runs of the identical Betelgeuse query
produced different orderings and different wording. Any single run is one sample.

**It rewrites search terms.** Asked about Mira, it searched arXiv for
`"Mira variable star"` rather than `"Mira"` — in both runs, while using the bare
name for Betelgeuse both times. The substitution is reasonable but changes what is
retrieved, and it is visible only in the logged tool arguments, not in the answer.

**Its summaries mix retrieved text with prior knowledge.** Claims about
Betelgeuse's core-burning state, the 2019–2020 Great Dimming, and its supernova
timescale appear in the synthesis but in none of the retrieved abstracts. Nothing
in the output marks which is which. See §8.1 of the notebook.

### Known limitation of `query_simbad`

The tool returns parallax and radial velocity as bare values. SIMBAD publishes
both with uncertainties — Betelgeuse's parallax is 6.55 **[0.83]** mas — and the
tool discards them. The agent consequently reports a single distance with no error
bar, though ±0.83 mas spans roughly 135–176 pc. The information needed to hedge
exists upstream and is lost in the tool layer. Documented in §6.1 and §8.1 of the
notebook, and left in place rather than fixed so that the effect is visible.

### AI assistance acknowledgement

Claude (Anthropic) was used throughout this assignment: to identify the correct
SIMBAD TAP column names for astroquery 0.4.11, to draft the MCP server module and
the notebook, to diagnose the failures recorded in `week05_failures_niloy.md` —
several of which originated in AI-suggested code — and to help structure the
discrepancy audit. All code was executed and verified locally, the SIMBAD
cross-check was performed by hand against the web interface, and the physical
interpretation in §7 is my own.
---

## Assignment 9 — Project Data Pipeline

### What this pipeline does

`assignments/week09/data_pipeline_niloy.py` is the data ingestion layer of the
MuPix documentation assistant. It fetches from two sources, normalizes both into
a single internal schema, and caches the result in SQLite so that repeated runs
issue no redundant API calls.

**Source 1 — local PDF corpus.** The Week 7 chunk index built from the MuPix/Mu3e
documentation PDFs (`assignments/week07/index/chunks.jsonl`, 430 chunks). Each
source PDF is hashed with SHA-256 and the digest recorded as that record's
version.

**Source 2 — arXiv API.** Abstracts of Mu3e / MuPix / HV-MAPS papers, fetched over
HTTP from `http://export.arxiv.org/api/query` (25 entries). The arXiv version
string (`v1`, `v2`, …) is recorded as the record's version.

Every cached record carries the same nine fields regardless of origin:
`record_id`, `text`, `source_type`, `source_url`, `page`, `sensor_generation`,
`kind`, `version`, `retrieved_at`. Fields that do not apply to a source are
explicit — `page` is NULL for abstracts — rather than absent.

**Environment:** Python virtual environment managed with `venv` and `pip` (not
conda). Dependencies are pinned in `requirements.txt`.

### Running the pipeline end to end

From a fresh clone:

1. **Clone and enter the repository**
   ```bash
   git clone https://github.com/nrafat/ai-physics-niloy.git
   cd ai-physics-niloy
   ```

2. **Create and activate a virtual environment**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Run the pipeline**
   ```bash
   cd assignments/week09
   python data_pipeline_niloy.py
   ```

   On the first run this contacts the arXiv API and writes three files into
   `assignments/week09/`:

   | File | Contents |
   |---|---|
   | `cache_niloy.sqlite` | 455 normalized records (430 pdf + 25 arxiv) |
   | `arxiv_raw_sample.xml` | the verbatim Atom XML of the API response |
   | `provenance_niloy.json` | per-dataset provenance and the substitution log |

   Running it again serves arXiv from the cache and makes no network call. To
   force a re-fetch:

   ```bash
   python data_pipeline_niloy.py --refresh
   ```

   No API key is required; the arXiv API is open. No credentials of any kind are
   read or committed by this pipeline.

5. **Run the analysis notebook**

   Open `assignments/week09/lab_notebook_niloy.ipynb`, select the `.venv`
   interpreter as the kernel, and run all cells top to bottom. It reads the cache
   written in step 4 together with the Week 8 baseline in
   `assignments/week08/`, and writes two figures, `comparison_niloy.png` and
   `rank_comparison_niloy.png`.

### Error handling

Two failure modes are handled, as required by the assignment.

**API timeout or rate limit.** `fetch_arxiv_raw` is wrapped in a `tenacity` retry
decorator: three attempts, exponential backoff (2s, 4s, 8s, capped at 30s),
re-raising after the final failure. arXiv signals both timeouts and rate limiting
at the network layer, so one policy covers both.

**Missing or null fields.** `coalesce` logs any missing field together with the
source URL it came from, substitutes the documented sentinel `UNKNOWN`, and
returns rather than raising. Every substitution is written into
`provenance_niloy.json`. On the recorded run there were 23, all of them
`sensor_generation` on arXiv abstracts — 92% of the arXiv material names no
specific sensor generation.

Note that a cache-hit run performs no parsing and therefore logs no
substitutions. The provenance writer carries the previous run's log forward in
that case, so the record reflects what ingestion actually did rather than being
reset to zero by a cached re-run.

### Results

The notebook compares retrieval over the pipeline's cache against the Week 8
baseline, using the same BM25 implementation imported unchanged from the Week 7
MCP server, so that corpus composition is the only variable. Scored at top-5 on
10 questions:

| Condition | Hit rate |
|---|---|
| Week 8 baseline (recorded) | 90% |
| PDF only, via this pipeline | 90% |
| Full pipeline (PDF + arXiv) | 90% |

The middle row is a control: it confirms that ingestion, normalization, caching
and chunk-id adaptation preserve the baseline's behaviour exactly.

Hit rate alone understates what the second source did. Gold-chunk rank fell for
three questions (q01, q03, q09), rose for none, and was unchanged for seven;
mean gold rank moved from 2.30 to 2.60. The displacement is uniformly one rank
and never crosses the top-5 threshold, which is why the binary metric shows no
change. The effect is small but one-directional.

### Known limitations

- **The cut-off is load-bearing.** At top-3 the same comparison shows q09
  dropping out entirely. Only top-5 reproduces the Week 8 recorded rate, which is
  how that cut-off was identified (Cell 24 of the notebook). Any figure quoted
  from this work must state its `k`.
- **q11 is excluded from scoring.** Its answer-key entry names two pieces of gold
  evidence (`71;MuPix11 Table 5.2`) and the single-gold hit metric cannot score
  it. It is also the only cross-generation comparison question in the set —
  precisely the kind the arXiv source might help with — so excluding it biases
  this test against finding a benefit.
- **The evaluation set cannot demonstrate a benefit from source 2.** All ten
  scored questions ask about MuPix10 specifics documented in the local PDFs. No
  question requires external literature, so no gain from arXiv was possible even
  in principle.
- **q10 fails under every condition.** It asks for a threshold-DAC register
  address; BM25 scores on term overlap, and a numeric register address shares
  almost no discriminating terms with the chunk containing it. The failure is in
  the ranking method, not in corpus coverage.
- **Sensor-generation tags are not trustworthy.** No PDF chunk required a
  sentinel because the Week 7 ingester assigns a document-level default to every
  chunk, including front matter — chunk `id 0` is a dissertation title page
  tagged `MuPix10`. Retrieval filtered by `sensor_generation` inherits this.
- **Abstracts retain LaTeX markup.** arXiv summaries arrive containing fragments
  such as `$\mu\text{m}$`. BM25 tokenization discards them, but any future
  generation step over these records would see the markup.
- **No scored question depends on a substituted field.** All 23 sentinel
  substitutions are `sensor_generation` on arXiv abstracts; every entry in
  `provenance_niloy.json` under `missing_field_substitutions` carries an arXiv
  abs URL as its `source_url`, and no PDF chunk required a sentinel. The Week 12
  scoring run builds its context from `retrieved_chunk_ids` resolved against
  `assignments/week07/index/chunks.jsonl`, the PDF chunk index, so it never
  reads an arXiv record at all. The substituted field is therefore absent from
  the scored path twice over: a field the generation step does not read, on
  records it does not see. Raised in peer review, 2026-12-07.

### AI assistance acknowledgement

Claude (Anthropic) was used in this assignment to draft `data_pipeline_niloy.py`
and the structure of `lab_notebook_niloy.ipynb`, and to diagnose the top-3/top-5
discrepancy between this week's control condition and the Week 8 recorded hit
rate. All code was executed and verified locally against the real corpus and the
Week 8 answer key; the exclusion of q11, the choice of cut-off, and the
interpretation of the rank results are the author's own.

---

## Assignment 10 — Observability and Reproducibility

### What this adds

Up to Assignment 9 the pipeline ran and produced answers, but a run left no
durable record of what it actually did. This assignment instruments it: every
tool call now emits a structured JSON log entry, every source of randomness is
pinned and documented, a reproducibility defect that had been present since
Week 9 was found and fixed, and the project's key result is committed with a
one-command way to regenerate it.

**Structured logging.** `assignments/week09/obs_niloy.py` provides a
`JSONFormatter` and a `@logged_tool` decorator. Five functions in the pipeline
are instrumented as tool calls: `load_pdf_chunks`, `fetch_arxiv_raw`,
`parse_arxiv`, `write_records` and `load_cached`. Each call writes one JSON
object per line containing `timestamp`, `tool`, `arguments`, `output_summary`,
`elapsed_ms` and `status`. Arguments are sanitized before logging — any argument
whose name looks like a credential (`api_key`, `token`, `secret`) or whose value
matches a known credential shape is replaced with `<redacted>`. Large values are
summarized rather than dumped: strings are truncated to 200 characters, and
lists of records are reduced to their length and field names, so a log line stays
readable.

Logs are appended to `assignments/week10/logs/pipeline_run.jsonl`. A reader can
reconstruct a full execution from that file without running anything:

```json
{"timestamp": "2026-11-19T17:33:09.970765+00:00", "level": "INFO",
 "logger": "__main__", "message": "tool call: fetch_arxiv_raw",
 "tool": "fetch_arxiv_raw", "arguments": {},
 "output_summary": "<?xml version='1.0' encoding='UTF-8'?>... [53544 chars total]",
 "elapsed_ms": 1296.83, "status": "success"}
```

**A note on `python-json-logger`.** The assignment names this package and it is
installed and pinned in `requirements.txt`. The formatter actually in use is the
hand-written `JSONFormatter` in `obs_niloy.py`, which emits the same
one-object-per-line format but allows the argument redaction and output
summarization described above to be controlled directly. This was a deliberate
choice, not an oversight.

**Seeds and reproducibility.** `set_seeds()` pins `numpy.random` and Python's
`random` to 42 before any pipeline work begins, and logs that it did so. The
full inventory of randomness — including the parts a seed cannot control, such
as the live arXiv API — is documented in `REPRODUCIBILITY.md` at the repository
root.

**The bug.** `BUG_LOG.md` documents BUG-001: two runs over unchanged sources
produced different output files, because `INSERT OR REPLACE` rewrote
`retrieved_at` on all 430 cached records every run, and `generated_at` in the
provenance file was stamped with the wall clock unconditionally. Nothing ever
raised an error and every console signal was identical between runs; only
hashing the artifacts exposed it. Both causes are fixed and the write-up includes
the before-and-after hashes.

### Reproducing the key result

From a fresh clone, after steps 1–3 of the Assignment 9 instructions above:

```bash
make reproduce
```

This runs the pipeline (served from the committed cache, so no network call) and
executes the Week 9 lab notebook in place, regenerating both figures. The key
result is:

**`assignments/week09/rank_comparison_niloy.png`** — the rank of each question's
gold chunk with and without arXiv abstracts in the corpus. This is the project's
most important quantitative output so far because it shows an effect the hit-rate
metric cannot see: adding the second source pushed gold chunks down one rank for
three questions (q01, q03, q09), improved none, and left seven unchanged, moving
mean gold rank from 2.30 to 2.60. Measured at top-5 the hit rate is 90% in every
condition, so a binary metric reports "no change" for a change that is real and
one-directional.

The log file from the run that produced it is committed at
`assignments/week10/logs/pipeline_run.jsonl`.

To verify that the pipeline is reproducible:

```bash
make verify-reproducible
```

This runs the pipeline twice and compares MD5 hashes of `provenance_niloy.json`
and `cache_niloy.sqlite`. Both must match across the two runs. `make help` lists
the remaining targets.

### Known limitations

- **The log file accumulates.** It is opened in append mode, so it holds every
  run rather than only the most recent one. This is intended — the committed log
  shows both a cache-served run and a `--refresh` run, which together exercise
  all five instrumented tools — but a reader looking for a single run must select
  by timestamp. `make clean-logs` removes it.
- **A cache-served run logs three tools, not five.** `fetch_arxiv_raw` and
  `parse_arxiv` only execute when the cache is cold or `--refresh` is passed.
  This is correct behaviour, but it means "every tool call is logged" is a claim
  about calls that happen, not about the five decorated functions appearing in
  every run.
- **`elapsed_ms` on `fetch_arxiv_raw` includes retry backoff.** The decorator
  wraps the `tenacity` retry, so one log entry covers the whole retry sequence.
  A run that retried twice reports the total wall time including waits, not the
  duration of the successful attempt.
- **Timestamps in the log are genuinely non-reproducible** and are excluded from
  the byte-identity check, as documented in `REPRODUCIBILITY.md` §3.2.
- **The seeds are currently inert.** No sampling occurs in the ingestion path, so
  pinning them changes nothing today. They are set against the point at which a
  generation or sampling step is added.

### AI assistance acknowledgement

Claude (Anthropic) was used in this assignment to draft `obs_niloy.py`, to add
the decorators and seeding to `data_pipeline_niloy.py`, and to draft
`BUG_LOG.md`, `REPRODUCIBILITY.md` and the `Makefile`. BUG-001 was located by
hashing the pipeline's output artifacts across consecutive runs at Claude's
suggestion after an earlier hypothesis about the substitution log proved wrong;
the diagnosis of both causes and the upsert fix were developed in that
conversation. All code was executed and verified locally, and the
reproducibility verification was run by hand before being written up.
