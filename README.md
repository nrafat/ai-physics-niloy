# ai-physics-niloy
**PHYS 7440 — Generative AI in Physics Research**  
Nafis Niloy

---

## Assignment 2 — First Contact: Querying an LLM API with Physics Questions

### What this notebook does

`week02_niloy.ipynb` queries the Anthropic Claude API with three physics questions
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
   jupyter notebook week02_niloy.ipynb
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
