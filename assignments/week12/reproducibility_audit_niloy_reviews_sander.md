# Reproducibility audit — `pwn-sed-agent` (Sander)

## Reproducibility audit summary

- **Auditor:** Nafis Niloy
- **Author / repository:** Isabel Sander — `pwn-sed-agent` (GitHub: `isabel-sander2/ai-physics-sander`)
- **Commit audited (SHA):** *not available* — audited from `week12_Sander.zip`, which contains no `.git` directory. See "Scope and limitations" below.
- **Date:** 2026-12-03
- **Environment:** Ubuntu 24.04.5 LTS, Linux 6.18.44; Python 3.13.18; fresh venv **yes**; API key **not needed**
- **Reproduction wall-clock time:** `pip install -r requirements.txt` 15.4 s; `make reproduce` **3.7 s**

| # | Item | Rating | One-sentence justification | Evidence |
|---|---|---|---|---|
| 1 | Clone test | **PASS** | A fresh venv install and `make reproduce` completed with no edits in 3.7 s and reproduced the committed key result exactly. | `pip install -r requirements.txt` → exit 0, no error lines in `install.log`; `make reproduce` → exit 0, ends `reproduce: OK, outputs in results/repro_check/reproduce/ match the committed key result` |
| 2 | Figure provenance | **PARTIAL** | Every figure used in the write-up maps to a named script that `make reproduce` runs, but two PNGs are committed at the repo root with no generating script and no reference anywhere in the repo. | `grep -rnE "savefig\|write_image" --include='*.py' --include='*.ipynb' .` returns 9 calls, none writing `J1826_leptonic_vs_hadronic.png` or `J1826_sync_ic_fit.png`; `grep -rln "J1826_leptonic_vs_hadronic\|J1826_sync_ic_fit" .` returns nothing |
| 3 | Data provenance | **PASS** | `provenance_sander.json` covers all five datasets with source URLs, access timestamps, SHA-256 per request and pinned versions; all 27 local-file hashes I re-computed match, and the documented verify target rebuilds all three outputs to the recorded content hashes. | Re-hashed every `requests[].url` entry in `provenance_sander.json` → `matched=27 mismatched=0 missing=0`; `make data-verify` → `flux_points OK 08981fd8e80353d3 / sources OK 9f40b3538cfa9c00 / test_truth OK d28d20308be5ab50` |
| 4 | Secret hygiene | **PARTIAL** | No secrets anywhere in the tree, notebook outputs or logs and `.env` is correctly ignored, but `.env.example` names only 3 of the 11 environment variables the code reads, and a missing key in `run_agent_sander.py` produces a 104-line traceback rather than a clear message. | Key-pattern scan across all files returns no matches; `.gitignore:10` = `.env`; `.env.example` lists `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL`, `PWN_SED_LOG` against 11 read by the code; `run_agent_sander.py sed_01` with no key → 104 lines ending in `TypeError: "Could not resolve authentication method..."` from `anthropic/_client.py:397` |
| 5 | Output stability | **PASS** | The README documents SHA-256 for all three key outputs; both reference CSVs matched byte for byte, the PNG difference is explicitly covered by the README's own caveat, and the run left every committed file untouched. | `sha256sum results/repro_check/reproduce/*.csv` → `f7e248ce…` and `904caf44…`, identical to the README table; `diff -rq` against the pristine copy shows only `__pycache__` and the scratch output directory |

### Required fixes (every PARTIAL and FAIL)

1. **Item 2 — two committed figures have no generating script.** `J1826_leptonic_vs_hadronic.png` and `J1826_sync_ic_fit.png` sit at the repository root, are written by no `savefig` call in the repo, and are referenced by no file in it. *Fix:* either delete both, or add the script that produced them and name it in the README "Files" table alongside the other figure scripts.

2. **Item 4 — `.env.example` is incomplete.** The code reads `AGENT_BUDGET_HOURS`, `AGENT_EFFORT`, `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL`, `GAMMACAT_BASE_URL`, `GAMMACAT_LOCAL_DIR`, `GAMMACAT_TIMEOUT`, `PIPELINE_RUN_ID`, `PIPELINE_TIMEOUT`, `PWN_SED_LOG` and `SED_FIT_MAX_EVALUATIONS`; `.env.example` names three of them. *Fix:* add the remaining eight as commented lines with their defaults — six already have documented defaults in the README "Environment variables" table, so this is mostly a copy across; `AGENT_BUDGET_HOURS`, `AGENT_EFFORT`, `PIPELINE_RUN_ID` and `PIPELINE_TIMEOUT` are documented in neither place and need a one-line purpose each.

3. **Item 4 — a missing API key crashes instead of explaining.** `run_agent_sander.py` builds the Anthropic client without checking for the key first. *Fix:* copy the guard already used at `demo_llm_client.py:94-95` — `if not os.environ.get("ANTHROPIC_API_KEY"): sys.exit("Set ANTHROPIC_API_KEY first (see README).")` — into `main()` before the client is constructed.

### Item for the round-robin share-out

**Item 4, secret hygiene — PARTIAL.** No secrets anywhere and `.env` is properly ignored, but `.env.example` documents 3 of the 11 environment variables the code actually reads, and running the agent without a key produces a 104-line traceback instead of a one-line message. Fix: list the remaining eight variables with their defaults in `.env.example`, and reuse the existing guard from `demo_llm_client.py:94` in `run_agent_sander.py`.

---

## Scope and limitations of this audit

Three things I could not check. Recording them rather than guessing a rating:

1. **No commit SHA.** The zip contains no `.git` directory, so I cannot name the commit audited. The ratings above describe the contents of `week12_Sander.zip` as supplied on 2026-12-03.

2. **Git history was not searchable.** Item 4's history checks — whether a `.env` was ever committed, or a key added and later removed — need the `.git` directory. The *current tree* is clean; I make no claim about history. Re-run `git log --all -p -G "sk-ant-"` on the real repository to close this.

3. **The literal `git clone` step was not run.** `https://github.com/isabel-sander2/ai-physics-sander.git` is private or otherwise unreachable from my environment, so item 1 was tested from the zip using the author's own documented zip path.

**This third point needs the author's attention.** The README states at line 41: the GitHub copy *may be older than the zip and may not have `make reproduce`*. The audit rules say the repository is audited at the commit on the default branch at the start of class. If the default branch does not carry `make reproduce`, item 1 would be a FAIL there while being a clean PASS here. Confirm the default branch matches the zip before treating item 1 as settled.

---

## What this repository does well

Worth saying plainly, because several of these are things the checklist asks for and rarely gets:

- `make reproduce` writes to a **scratch directory** and then `cmp`s against the committed tables, so reproducing never overwrites the committed result. The reproduction and its verification are the same command.
- The figure writer passes `metadata={"Software": None}` (`make_key_result_sander.py:132`), a deliberate step toward byte-identical PNGs.
- Provenance hashes **dataframe content**, not file bytes (`frame_hash(df)`, `data_pipeline_sander.py:623`), which sidesteps parquet's internal nondeterminism. My first pass compared file bytes and looked like a mismatch; it was my error, not the repo's.
- `.env.example` says where to get the key *and* warns that the pilot run is billed and takes hours. That is better than the checklist asks for.
- `make test` passes 52 tests in 55 s with no network and no API key.
- The README names `REPRODUCIBILITY.md` for randomness sources and `BUG_LOG.md` for the bug found this week, and both exist.

---

## PR review comments

One per checklist item, for pasting as a GitHub PR review.

**Item 1 — Clone test: PASS.** Fresh venv on Python 3.13.18, `pip install -r requirements.txt` completed in 15.4 s with no errors, and `make reproduce` finished in 3.7 s ending `reproduce: OK, outputs in results/repro_check/reproduce/ match the committed key result`. No edits were needed. One observation, not a required fix: `requirements.txt` mostly sets lower bounds (`numpy>=1.26`, `astropy>=6.0`) rather than exact pins, so a future resolver could pick versions you have not tested — `naima==0.10.4` is the only exact pin. Separately, I could not run the literal `git clone` because the GitHub repo is unreachable from my environment, so this rating covers the zip; your own README warns the GitHub copy may lack `make reproduce`, which is worth resolving before the showcase.

**Item 2 — Figure provenance: PARTIAL.** Every figure used in the write-up maps to a script: `results/key_result/coverage_pilot.png` → `make_key_result_sander.py:132`, called by `make reproduce` and regenerated in my run; `architecture_sander.png/.pdf` → `make_architecture_sander.py:139-140`; `data/observed/observed_seds.png` → `build_observed_seds_sander.py:188`; `data/transcribed/*_check.png` → `digitize_sed_sander.py:120`; `results/test_set_v2_realism.png` → `make_test_set_sander.py:161`; `results/long_chain/*/{trace,corner,tau}.png` → `diagnostics/plot_long_chain_sander.py:73,84,97`. Two are not covered: `J1826_leptonic_vs_hadronic.png` and `J1826_sync_ic_fit.png` at the repo root are written by no `savefig` call in the repo and referenced by no file in it. Fix: delete both, or add the generating script and name it in the README "Files" table.

**Item 3 — Data provenance: PASS.** `provenance_sander.json` covers all five datasets — `gammacat_tev_seds`, `atnf_pulsars`, `project_sources_config`, `observed_broadband_seds`, `test_set_v2` — each with source URL or endpoint, access timestamp, SHA-256 per request, a pinned version (gamma-cat commit `e4d09c06…`, ATNF v2.9.0) and a named transformation list. I re-computed every local-file hash in the record: 27 of 27 match, none missing. `make data-verify` rebuilt from the HTTP cache and reported `flux_points OK`, `sources OK`, `test_truth OK` against the recorded content hashes. Nothing to fix.

**Item 4 — Secret hygiene: PARTIAL.** A key-pattern scan over every file, including notebook outputs and committed logs, returns no matches, and `.env` is ignored at `.gitignore:10`. Two gaps. First, `.env.example` names `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` and `PWN_SED_LOG`, but the code reads eleven variables — also `AGENT_BUDGET_HOURS`, `AGENT_EFFORT`, `GAMMACAT_BASE_URL`, `GAMMACAT_LOCAL_DIR`, `GAMMACAT_TIMEOUT`, `PIPELINE_RUN_ID`, `PIPELINE_TIMEOUT` and `SED_FIT_MAX_EVALUATIONS`. Six have defaults documented in the README table and can be copied across; four are documented nowhere. Second, running `run_agent_sander.py sed_01` with no key produces 104 lines of traceback ending in `TypeError: "Could not resolve authentication method..."` raised inside `anthropic/_client.py:397`, where `demo_llm_client.py:94-95` already does this properly with a one-line `sys.exit`. Fix: complete `.env.example`, and reuse that guard in `run_agent_sander.py`. Note that I could not check git history — the zip has no `.git` — so this rating covers the current tree only.

**Item 5 — Output stability: PASS.** The README documents SHA-256 for all three key outputs. My run produced `f7e248ced9b5f3156a621ed3892189274306720f141b267625328095d47945de` for `coverage_pilot.csv` and `904caf44deaf022d60c9519311fe56a757871ef1cd959e968ba05374c1f51861` for `per_sed_scores.csv`, both identical to the committed values, and the printed table matched the README row for row (agent 3/5 = 0.60; B0, B1, B2 all 0/5). The PNG differed — I got `f6316c0a1dbaa3c2…` against the documented `af1b05f80829d22f…` — which your README already covers by designating the CSVs as the reference. Worth noting that I was on matplotlib 3.11.2, the same version your caveat names, so the remaining difference is font rendering rather than the library; if you want byte-identical PNGs, setting `SOURCE_DATE_EPOCH` will not fix a font difference, but pinning the font family in the rcParams would. `diff -rq` against a pristine copy confirmed the run touched no committed file — only `__pycache__` and the scratch directory appeared.
