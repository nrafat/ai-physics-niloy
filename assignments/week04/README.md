# Assignment 4 — RAG over Physics Abstracts (HV-MAPS)

**Author:** Nafis Niloy
**Course:** PHYS 7440 — Generative AI in Physics Research

`week04_niloy.ipynb` builds and evaluates a retrieval-augmented generation pipeline over a
corpus of 50 arXiv abstracts on High-Voltage Monolithic Active Pixel Sensors (HV-MAPS). It
fetches the corpus from arXiv, embeds it with `all-MiniLM-L6-v2`, indexes it with FAISS,
measures retrieval precision@3 against a gold set fixed in advance, and compares LLM answers
generated with and without the retrieved abstracts in the system prompt.

## Reproducing from a fresh clone

Clone the repository and change into the assignment directory:

```bash
git clone https://github.com/nrafat/ai-physics-niloy.git
cd ai-physics-niloy/assignments/week04
```

Create and activate a virtual environment, then install the pinned dependencies from the
repository root. This project uses **pip + venv**, not conda; `requirements.txt` at the
repository root lists every package with a pinned version.

```bash
cd ../..
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Supply an Anthropic API key. Copy the template and edit it — `.env` is listed in
`.gitignore` and is never committed, so the key stays local:

```bash
cp .env.example .env
```

Open `.env` in an editor and replace the placeholder:

```
ANTHROPIC_API_KEY=your-key-here
```

The notebook reads this through `python-dotenv` (`load_dotenv()` followed by
`os.environ`); the key is never hardcoded and never appears in the notebook or its output.

Then launch Jupyter from `assignments/week04` and run the notebook top to bottom:

```bash
cd assignments/week04
jupyter notebook week04_niloy.ipynb
```

## Notes on reproducibility

`corpus.json` is committed, and the Step 1 cell loads it if present rather than re-querying
arXiv. This matters: arXiv relevance ordering is not guaranteed stable, and a fresh fetch
could return a different 50 papers, which would change every retrieval score and invalidate
the written analysis. Deleting `corpus.json` forces a fresh fetch.

`numpy.random.seed(42)` is set in the setup cell before any stochastic operation. The
embedding model and the FAISS index are deterministic, so the similarity check (0.829) and
all five retrievals reproduce exactly across kernel restarts.

The LLM calls are **not** deterministic — no temperature is fixed, so the wording of the ten
answers varies between runs. The substantive results were verified to reproduce across two
separate runs: the baseline fabricated a bias voltage and a pixel pitch for MuPix8 both
times, and the RAG condition declined both times. Numerical claims in the written cells are
phrased to hold across the variation observed.

Model used: `claude-sonnet-4-5` via the Anthropic Messages API, `max_tokens=500`.
Embedding model: `sentence-transformers/all-MiniLM-L6-v2` (384 dimensions).

## Files

| File | Description |
|---|---|
| `week04_niloy.ipynb` | The assignment notebook, all five steps |
| `corpus.json` | 50 arXiv abstracts, cached so no re-fetch is needed |
| `corpus.faiss` | The FAISS `IndexFlatIP` index, rebuilt by the notebook |
| `../../requirements.txt` | Pinned dependencies (repository root) |
| `../../.env.example` | Template showing required environment variable names |

## Reflection

Building this pipeline changed what I expected retrieval to be good at. The corpus is a
single family of HV-MAPS devices — MuPix7, MuPix8, MuPix10, MuPix11, ATLASPix, AstroPix —
all described in near-identical language, and a sentence embedding turned out to be unable
to reliably tell which device a paper is about, since device identity rests on a chip name
appearing once or twice against a large background of shared vocabulary. Every retrieval
failure in the evaluation was of this kind rather than a topic failure.

The more surprising result was that retrieval quality and answer quality came apart. The
question with the highest similarity score in the whole set was one the corpus cannot answer
at all, and the question whose gold paper ranked only second still produced a fully correct,
correctly attributed answer — because what mattered was that the right paper was present in
the context window, not that it ranked first. Grounding also helped in a way I had not
anticipated: on the two questions with no answer in the corpus, the ungrounded baseline
invented a bias voltage and a pixel pitch without hedging, while the grounded condition
stated plainly that the abstracts did not cover the device. Retrieval failed completely on
those questions by every mechanical measure, and still produced the best-calibrated output,
because it made the absence of an answer visible.

## AI assistance

This assignment was completed with substantial assistance from Claude (Anthropic), used
through the claude.ai web interface across several sessions.

Claude was used to:

- scaffold the notebook structure and write the pipeline code (`fetch_abstracts`,
  `load_or_fetch_corpus`, `embed_texts`, `build_index`, `retrieve`, `precision_at_k`,
  `call_llm`, `build_rag_system_prompt`)
- construct and refine the arXiv query
- check candidate evaluation questions against the corpus for answerability, and identify
  candidate gold abstracts
- interpret the retrieval and comparison output
- draft and revise the Markdown analysis cells, including the relevance judgments, the
  verdicts table, the discussion cell and the summary

I chose the subfield and the corpus query direction, selected the five evaluation questions,
verified the gold abstracts by reading them, and made the decision to exclude one candidate
gold ID (arXiv:1712.08338) on the grounds that it reports efficiency rather than depletion
depth. All results reported were produced by running the notebook.

Claude (`claude-sonnet-4-5`) is also the model under evaluation in Step 5 of the notebook
itself, via the Anthropic API.
