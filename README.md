# ai-physics-niloy
**PHYS 7440 — Generative AI in Physics Research**  
Nafis Niloy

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
