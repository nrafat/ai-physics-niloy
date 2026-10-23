# Pixel-Sensor Documentation MCP Server

**Nafis Niloy · PHYS 7440 · Assignment 7**

An MCP server that exposes a corpus of pixel-sensor technical documentation to
an LLM client as two callable tools: one to search the documentation, one to
read the passages surrounding a search hit.

The documentation is the MuPix sensor family's technical record — a Mu3e
internal note covering MuPix10, an extract of the Mu3e spec book covering
MuPix11, and a doctoral thesis covering MuPix8 through MuPix11. Answers to
practical questions about these sensors are scattered across roughly 200 pages
of prose and parameter tables, which is the problem this server exists to
solve.

## Contents

| File | Purpose |
|---|---|
| `mcp_server_niloy.py` | The MCP server and its two tools |
| `test_mcp_server_niloy.py` | Test suite (16 tests) |
| `ingest.py` | Builds a chunk store from a folder of PDFs |
| `sample_chunks.jsonl` | Small synthetic corpus, committed so the server runs out of the box |
| `design_niloy.md` | Design document: tool schemas, outputs, error cases |

## Installation

Requires Python 3.10 or later.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Quick start

The repository ships with a small synthetic corpus, so the server runs
immediately with no documents of your own:

```bash
export CHUNKS_PATH=sample_chunks.jsonl
python mcp_server_niloy.py
```

It prints how many passages it loaded and which sensor generations they cover,
then waits for an MCP client on standard input.

To run the test suite:

```bash
python -m pytest test_mcp_server_niloy.py -v
```

## Environment variables

| Variable | Default | Meaning |
|---|---|---|
| `CHUNKS_PATH` | `index/chunks.jsonl` | Path to the chunk store the server reads |

No API keys or credentials are needed. The server reads a local file and makes
no network requests, so there is nothing to rate-limit and no secret to leak.

## Using the real documentation

The three source documents are internal Mu3e material and are not
redistributed here. They can be shared with individuals through the
appropriate channels. To build an index from your own copies:

```bash
mkdir -p Documentation
# place the PDFs in Documentation/
pip install pymupdf
python ingest.py                     # writes index/chunks.jsonl
unset CHUNKS_PATH                    # the server then uses the default path
python mcp_server_niloy.py
```

`ingest.py --docs <folder> --out <file>` ingests a different folder or writes
elsewhere. On the three real documents it takes about 40 seconds and produces
roughly 440 passages.

## The tools

### `search_documentation`

Find passages relevant to a question.

| Parameter | Type | Required | Notes |
|---|---|---|---|
| `query` | string | yes | At least 3 characters |
| `sensor_generation` | string | no | Restrict to one generation; valid values come from the loaded corpus |
| `top_k` | integer | no | 1 to 10, default 3 |

Example call and response, against the sample corpus:

```python
search_documentation(query="default value for VNAmp register")
```

```json
{
  "query": "default value for VNAmp register",
  "sensor_generation": null,
  "result_count": 3,
  "results": [
    {
      "chunk_id": 5,
      "text": "Number | Name | Bits | Default | Function\n0 | BandgapEnable | 1 | 0x1 | Select current reference\n...\n3 | VNAmp | 6 | 0xc | Amplifier current source\n...",
      "source": "DemoPix3_Documentation.pdf",
      "page": 3,
      "sensor_generation": "DemoPix3",
      "kind": "table",
      "score": 3.82
    }
  ]
}
```

Error case — a sensor generation the corpus does not contain:

```python
search_documentation(query="configuration register", sensor_generation="MuPix99")
```

```json
{
  "error": "Unknown sensor_generation 'MuPix99'.",
  "available": ["DemoPix2", "DemoPix3"]
}
```

The server fails here rather than falling back to searching everything. A
silent fallback would answer a question about one sensor with text about
another, which is the harder error to notice.

### `get_chunk_context`

Return a passage with its neighbours.

| Parameter | Type | Required | Notes |
|---|---|---|---|
| `chunk_id` | integer | yes | From a `search_documentation` result |
| `window` | integer | no | 1 to 5, default 1 |

```python
get_chunk_context(chunk_id=5, window=1)
```

Returns the target passage flanked by the ones before and after it, each
flagged with `is_target`. Searching returns short passages, and the sentence
that gives a value its meaning — a table's caption, the line introducing a
register — often sits just outside the matched passage.

Error case — an identifier not present in the index:

```json
{
  "error": "Unknown chunk_id 999999.",
  "valid_range": [0, 17],
  "hint": "chunk_id values come from search_documentation results."
}
```

Both tools return errors as ordinary result payloads rather than raising, so a
model that calls a tool wrongly gets something it can read and correct.

## How retrieval works

`ingest.py` extracts prose and tables from each PDF, splits the prose into
overlapping passages of about 220 words, and keeps each table whole so a data
row is never separated from its header. Every passage is tagged with its source
document, page number, sensor generation and kind.

The server ranks passages with BM25 over their text. This is deliberately
dependency-free: no embedding model to download, no network access, so the
server behaves identically on a fresh machine. BM25 rather than plain TF-IDF
because the corpus mixes short prose with long parameter tables, and a
length-normalised score buries the table that actually holds a register value
beneath chattier prose that merely mentions registers.

## Known failure modes

- **Retrieval is lexical, not semantic.** A question phrased with none of the
  words used in the documentation may retrieve nothing useful. Asking about
  "noise" will not find a passage that only says "hit rate fluctuation".
- **Sensor generation is inferred, not authoritative.** `ingest.py` tags each
  passage by which generation it names, falling back to the document's main
  subject when none is named. A passage comparing two generations is assigned
  to the one it mentions most, so a filtered search can miss it.
- **Table detection is skipped on figure-heavy pages.** Pages drawn with more
  than 300 vector elements are treated as figures rather than tables. A very
  heavily ruled table would be skipped; in the real corpus none is.
- **Scanned pages would yield nothing.** Extraction reads embedded text and
  does no OCR. All three real documents are text-based, so this does not arise
  for them.
- **Rotated pages depend on direction detection.** Several register tables are
  printed sideways and are rotated before extraction, detected from the text
  direction. A page mixing both orientations would be rotated by whichever
  dominates.
- **The index is a snapshot.** Rebuilding it renumbers passages, so a
  `chunk_id` from an earlier session may point elsewhere or be rejected.

## AI assistance

Claude (Anthropic) was used throughout the development of this assignment: to
diagnose PDF extraction problems, draft the ingestion and server code, design
the tool schemas, and write the test suite and this document. All code was
reviewed and tested before submission.
