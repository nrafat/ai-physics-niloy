# Design Document — Project MCP Server

**Nafis Niloy · PHYS 7440 · Assignment 7**

## Purpose and data source

This server exposes a corpus of pixel-detector documentation to an LLM client as
callable tools. The corpus is the technical documentation for the MuPix sensor
family: a Mu3e internal note on MuPix10, an extract of the Mu3e spec book
covering MuPix11, and a doctoral thesis covering MuPix8 through MuPix11. These
are internal documents and are not redistributed with this repository; they can
be shared with individuals through the appropriate channels. A small synthetic
corpus is committed so that the server can be run and tested without them.

The documents are not queried live. An offline ingestion step (`ingest.py`)
extracts prose and tables from the PDFs, splits them into chunks, and tags each
chunk with its source document, page number, sensor generation and kind
(`prose` or `table`). Tables are kept whole so that a data row is never
separated from its header. The server reads the resulting chunk store; it does
not call any external API, so there is no rate limit or credential to manage.

## Tool 1 — `search_documentation`

Finds passages relevant to a question and returns them with their provenance.

```json
{
  "type": "object",
  "properties": {
    "query":  { "type": "string", "minLength": 3,
                "description": "Natural-language question or keywords." },
    "sensor_generation": { "type": "string",
                "description": "Restrict results to one sensor generation. Valid values are those present in the loaded index." },
    "top_k":  { "type": "integer", "minimum": 1, "maximum": 10, "default": 3,
                "description": "Number of passages to return." }
  },
  "required": ["query"],
  "additionalProperties": false
}
```

**Output.** A list of matches, each with `chunk_id`, `text`, `source`, `page`,
`sensor_generation` and `kind`. `chunk_id` is what Tool 2 consumes.

**Error case.** A `sensor_generation` that is not present in the loaded index. The
server returns a structured error listing the values that are available, rather
than silently searching the whole corpus and returning passages about the wrong
sensor. The valid set is read from the index at startup rather than hard-coded, so
the server is correct for whatever corpus it is pointed at.

## Tool 2 — `get_chunk_context`

Returns a chunk together with its neighbours, so the model can read around a hit
rather than infer what surrounded it. Search returns short passages, and the
sentence that gives a value its meaning — a table caption, the line defining a
register — often falls just outside the matched passage.

```json
{
  "type": "object",
  "properties": {
    "chunk_id": { "type": "integer", "minimum": 0,
                "description": "Identifier of a chunk returned by search_documentation." },
    "window":   { "type": "integer", "minimum": 1, "maximum": 5, "default": 1,
                "description": "How many chunks to return either side of the target." }
  },
  "required": ["chunk_id"],
  "additionalProperties": false
}
```

**Output.** The target chunk and its neighbours in document order, each with the
same fields as above, with the target flagged. Neighbours never cross a document
boundary: the chunk before the first chunk of one document is not the last chunk
of another, and splicing those together would present the model with a passage
that does not exist.

**Error case.** A `chunk_id` that is not in the index. Identifiers come from a
previous search, so a model that guesses one, or reuses one after the index has
been rebuilt, will land out of range. The server returns a structured error
naming the valid range.

## Design notes

The two tools compose: search locates, context expands. Keeping them separate
means a cheap, narrow search by default, with the cost of more text paid only
when the model decides it needs it.

`window` is capped at 5 and `top_k` at 10 deliberately. An uncapped window would
let a single call pull the entire corpus into the model's context, which is both
expensive and unhelpful.

Both schemas set `additionalProperties: false` so that a misspelled parameter
fails visibly instead of being ignored, which is the harder failure to diagnose.
