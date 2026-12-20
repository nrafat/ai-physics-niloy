#!/usr/bin/env python3
"""
Apply the fixes requested in Isabel Sander's W12M2 reproducibility audit.
Run from the repository root:  python3 apply_review_fixes_niloy.py
Idempotent: running it twice changes nothing the second time.
"""
import sys
from pathlib import Path

ROOT = Path.cwd()
changed, skipped = [], []

def patch(path, anchor, insert, after=True, label=""):
    p = ROOT / path
    if not p.exists():
        sys.exit(f"MISSING FILE: {path}")
    s = p.read_text(encoding="utf-8")
    if insert.strip().splitlines()[0] in s:
        skipped.append(f"{path}: {label} (already present)")
        return
    if anchor not in s:
        sys.exit(f"ANCHOR NOT FOUND in {path}:\n  {anchor[:80]!r}")
    s = s.replace(anchor, anchor + insert if after else insert + anchor, 1)
    p.write_text(s, encoding="utf-8")
    changed.append(f"{path}: {label}")

# ---- Fix 1: make reproduce must regenerate the paper figure -----------------
mk = ROOT / "Makefile"
s = mk.read_text(encoding="utf-8")
if "paper:" not in s:
    s = s.replace("RESULT  := $(WEEK09)/rank_comparison_niloy.png",
                  "RESULT  := $(WEEK09)/rank_comparison_niloy.png\n"
                  "WEEK12  := assignments/week12\n"
                  "PAPER   := $(WEEK12)/results_fig1_niloy.pdf")
    s = s.replace(".PHONY: help pipeline result verify-reproducible clean-logs",
                  ".PHONY: help pipeline result paper verify-reproducible clean-logs")
    s = s.replace('\t@echo "  make result               Regenerate the key analysis result figure"',
                  '\t@echo "  make result               Regenerate the key analysis result figure"\n'
                  '\t@echo "  make paper                Rescore the evaluation and rebuild the paper figure"')
    s = s.replace("clean-logs:\n\trm -f $(LOG)",
        "# ---------------------------------------------------------------------\n"
        "# Rebuild the paper's figure and metrics.\n"
        "#\n"
        "# Rescores the committed per-question answers against the committed\n"
        "# answer key and baseline. Reads no model and needs no API key, so this\n"
        "# is deterministic and safe to run from a fresh clone.\n"
        "# ---------------------------------------------------------------------\n"
        "paper:\n"
        "\t$(PYTHON) $(WEEK12)/run_eval_niloy.py --score\n"
        "\t@echo\n"
        "\t@echo \"Paper figure regenerated: $(PAPER)\"\n\n"
        "clean-logs:\n\trm -f $(LOG)")
    s = s.replace(".PHONY: reproduce\nreproduce: result",
                  ".PHONY: reproduce\nreproduce: result paper")
    mk.write_text(s, encoding="utf-8")
    changed.append("Makefile: added 'paper' target; reproduce now depends on it")
else:
    skipped.append("Makefile: paper target (already present)")

# ---- Fix 2: EVAL_MODEL in .env.example -------------------------------------
env = ROOT / ".env.example"
s = env.read_text(encoding="utf-8")
if "EVAL_MODEL" not in s:
    s = s.rstrip("\n") + (
        "\n\n# Model used by the Week 12 evaluation (run_eval_niloy.py).\n"
        "# The results reported in the paper were produced with this model.\n"
        "# Leaving it unset falls back to the script default, which is a\n"
        "# RETIRED model and will fail with a 404.\n"
        "EVAL_MODEL=claude-sonnet-5-5\n")
    env.write_text(s, encoding="utf-8")
    changed.append(".env.example: documented EVAL_MODEL")
else:
    skipped.append(".env.example: EVAL_MODEL (already present)")

# ---- Fix 3: temperature contradiction in REPRODUCIBILITY.md ----------------
rp = ROOT / "REPRODUCIBILITY.md"
s = rp.read_text(encoding="utf-8")
old = "**Temperature is set to 0** for every model call in the project, which is the\nlowest setting both providers accept."
new = ("**Temperature is set to 0 where the client library accepts it**, which is the\n"
       "lowest setting both providers accept.\n\n"
       "**Exception, Week 12.** The installed `anthropic` client (1.5.0) rejects the\n"
       "`temperature` argument outright, so the Week 12 evaluation run was made at the\n"
       "API default rather than at 0. `run_eval_niloy.py` detects this, falls back, and\n"
       "records the outcome: `metrics_niloy.json` and every row of\n"
       "`pipeline_answers_niloy.csv` carry `temperature_zero = False`. The reported\n"
       "answers are therefore a single non-deterministic sample, not a deterministic\n"
       "one. Upgrading the client is the fix; until then this is stated rather than\n"
       "claimed away.")
if old in s:
    rp.write_text(s.replace(old, new, 1), encoding="utf-8")
    changed.append("REPRODUCIBILITY.md: corrected the temperature claim")
elif "Exception, Week 12" in s:
    skipped.append("REPRODUCIBILITY.md: temperature note (already present)")
else:
    sys.exit("ANCHOR NOT FOUND in REPRODUCIBILITY.md (temperature sentence)")

# ---- Fix 4: README — Intel Mac install + paper expected values -------------
patch("README.md", "### 5. Known failure modes\n",
      "\n**Intel macOS: `pip install -r requirements.txt` fails building `cryptography`.**\n"
      "`cryptography` has no prebuilt wheel for that platform and the source build needs\n"
      "a Rust/OpenSSL toolchain. Install with a binary wheel instead:\n\n"
      "```bash\n pip install --only-binary=cryptography -r requirements.txt\n```\n\n"
      "Reported by a reviewer on Darwin 24 / Intel x86_64, 2026-12-03.\n",
      label="Intel macOS install workaround")

patch("README.md", "### 4. Expected outputs\n",
      "\n**Week 12 paper result** (`make paper`, or\n"
      "`python assignments/week12/run_eval_niloy.py --score`). No API key needed:\n\n"
      "| Quantity | Expected |\n|---|---|\n"
      "| Questions scored | 11 |\n"
      "| Full pipeline correct | 7/11 = 0.64, 95% Wilson [0.35, 0.85] |\n"
      "| BM25 baseline correct | 7/11 = 0.64, 95% Wilson [0.35, 0.85] |\n"
      "| Difference | 0.00 |\n"
      "| Model | `claude-sonnet-5-5` |\n\n"
      "Written to `assignments/week12/metrics_niloy.json` and\n"
      "`assignments/week12/results_fig1_niloy.pdf`.\n",
      label="paper expected outputs")

# ---- Fix 5: name the generating command in the figure caption --------------
tex = ROOT / "assignments/week12/results_draft_niloy.tex"
s = tex.read_text(encoding="utf-8")
old_cap = "The\ntwo conditions are indistinguishable at this sample size.}"
new_cap = ("The\ntwo conditions are indistinguishable at this sample size. Generated by\n"
           "\\texttt{run\\_eval\\_niloy.py -{}-score} (\\texttt{make paper}).}")
if old_cap in s:
    tex.write_text(s.replace(old_cap, new_cap, 1), encoding="utf-8")
    changed.append("results_draft_niloy.tex: caption names the generating command")
elif "make paper" in s:
    skipped.append("results_draft_niloy.tex: caption (already present)")
else:
    sys.exit("ANCHOR NOT FOUND in results_draft_niloy.tex (figure caption)")

print("CHANGED:")
for c in changed: print("  +", c)
if skipped:
    print("SKIPPED:")
    for c in skipped: print("  -", c)
print("\nNext: make paper   (then commit)")
