# PHYS 7440 — MuPix documentation assistant
# Reproduction targets (Assignment 10).
#
# Everything here is meant to work from a fresh clone of this repository:
#
#     git clone https://github.com/nrafat/ai-physics-niloy.git
#     cd ai-physics-niloy
#     python3 -m venv .venv && source .venv/bin/activate
#     pip install -r requirements.txt
#     make result
#
# See REPRODUCIBILITY.md for the full inventory of randomness and how each
# source is controlled.

PYTHON  ?= python
WEEK09  := assignments/week09
WEEK10  := assignments/week10
LOG     := $(WEEK10)/logs/pipeline_run.jsonl
RESULT  := $(WEEK09)/rank_comparison_niloy.png
WEEK12  := assignments/week12
PAPER   := $(WEEK12)/results_fig1_niloy.pdf

.PHONY: help pipeline result paper verify-reproducible clean-logs

help:
	@echo "Targets:"
	@echo "  make pipeline             Run the ingestion pipeline (cached; no network)"
	@echo "  make result               Regenerate the key analysis result figure"
	@echo "  make paper                Rescore the evaluation and rebuild the paper figure"
	@echo "  make verify-reproducible  Run the pipeline twice and compare output hashes"
	@echo "  make clean-logs           Remove the accumulated JSON log file"

# --------------------------------------------------------------------------
# Run the ingestion pipeline.
#
# Serves arXiv from the committed SQLite cache, so this makes no network call
# and produces the exact dataset used for the reported results. Appends
# structured JSON log entries to $(LOG).
# --------------------------------------------------------------------------
pipeline:
	cd $(WEEK09) && $(PYTHON) data_pipeline_niloy.py

# --------------------------------------------------------------------------
# Regenerate the key analysis result.
#
# $(RESULT) is the rank-displacement figure: the ranks of gold chunks with and
# without arXiv abstracts added to the corpus. It is the project's single most
# important quantitative output so far, because it shows an effect that the
# binary hit/miss metric cannot see — adding arXiv abstracts pushed gold chunks
# down the ranking for three questions with no compensating improvement.
#
# The figure is produced by executing the Week 9 lab notebook in place, so the
# committed notebook and the committed figure cannot drift apart.
# --------------------------------------------------------------------------
result: pipeline
	cd $(WEEK09) && $(PYTHON) -m jupyter nbconvert \
		--to notebook --execute --inplace \
		--ExecutePreprocessor.timeout=600 \
		lab_notebook_niloy.ipynb
	@echo
	@echo "Result regenerated: $(RESULT)"
	@echo "Log from this run:  $(LOG)"

# --------------------------------------------------------------------------
# Verify that the pipeline is reproducible.
#
# Runs twice over unchanged sources and compares MD5 hashes of both output
# artifacts. Both hashes must match on both files. The log file is deliberately
# excluded: it accumulates across runs and its timestamps and elapsed times are
# expected to differ (see REPRODUCIBILITY.md section 3.2).
# --------------------------------------------------------------------------
verify-reproducible:
	@cd $(WEEK09) && \
	$(PYTHON) data_pipeline_niloy.py >/dev/null 2>&1 && \
	md5sum provenance_niloy.json cache_niloy.sqlite > /tmp/run1.md5 && \
	$(PYTHON) data_pipeline_niloy.py >/dev/null 2>&1 && \
	md5sum provenance_niloy.json cache_niloy.sqlite > /tmp/run2.md5 && \
	if diff -q /tmp/run1.md5 /tmp/run2.md5 >/dev/null; then \
		echo "REPRODUCIBLE — both runs produced identical output:"; \
		cat /tmp/run1.md5; \
	else \
		echo "NOT REPRODUCIBLE — output differed between runs:"; \
		diff /tmp/run1.md5 /tmp/run2.md5; \
		exit 1; \
	fi

# ---------------------------------------------------------------------
# Rebuild the paper's figure and metrics.
#
# Rescores the committed per-question answers against the committed
# answer key and baseline. Reads no model and needs no API key, so this
# is deterministic and safe to run from a fresh clone.
# ---------------------------------------------------------------------
paper:
	$(PYTHON) $(WEEK12)/run_eval_niloy.py --score
	@echo
	@echo "Paper figure regenerated: $(PAPER)"

clean-logs:
	rm -f $(LOG)

.PHONY: reproduce
reproduce: result paper
