#!/usr/bin/env python3
"""
MCP server over pixel-sensor documentation.

Exposes two tools to an LLM client:

    search_documentation(query, sensor_generation=None, top_k=3)
        Find passages relevant to a question, with their provenance.

    get_chunk_context(chunk_id, window=1)
        Return a passage together with its neighbours in the document.

The corpus is a chunk store produced offline by ingest.py. Its location is read
from the CHUNKS_PATH environment variable, defaulting to index/chunks.jsonl.

Ranking uses BM25 over the chunk text. That is deliberately dependency-free:
the server needs no model download and no network access, so it runs from a
fresh environment exactly as the README describes.

Run as an MCP server:
    python mcp_server_niloy.py

The search functions are importable and work without the server running, which
is how test_mcp_server_niloy.py exercises them.
"""

from __future__ import annotations

import sys
import json
import math
import os
import re
from collections import Counter
from pathlib import Path
from typing import Any

DEFAULT_CHUNKS_PATH = Path("index/chunks.jsonl")

MAX_TOP_K = 10
MAX_WINDOW = 5

# BM25 parameters. k1 controls how quickly repeated terms stop adding score;
# b controls how much a long passage is penalised for its length.
BM25_K1 = 1.5
BM25_B = 0.6

_WORD = re.compile(r"[a-z0-9_]+")


def tokenize(text: str) -> list[str]:
    """Split text into lowercase word tokens.

    Underscores are kept inside tokens so that register names such as
    `conf_res_n` survive as a single term rather than being split apart.
    """
    return _WORD.findall(text.lower())


class Corpus:
    """The chunk store, with a TF-IDF index over it."""

    def __init__(self, chunks: list[dict[str, Any]]):
        self.chunks = chunks
        self.by_id = {c["id"]: c for c in chunks}

        # Chunks grouped by source document, in document order. Used to find a
        # chunk's neighbours without crossing a document boundary.
        self.order_in_source: dict[str, list[int]] = {}
        for chunk in sorted(chunks, key=lambda c: (c["source"], c["page"], c["id"])):
            self.order_in_source.setdefault(chunk["source"], []).append(chunk["id"])

        self.sensor_generations = sorted(
            {c["sensor_generation"] for c in chunks if c.get("sensor_generation")}
        )

        self._build_index()

    @classmethod
    def load(cls, path: Path) -> "Corpus":
        if not path.exists():
            raise FileNotFoundError(
                f"No chunk store at {path}. Build one with ingest.py, or point "
                f"CHUNKS_PATH at an existing file such as sample_chunks.jsonl."
            )
        chunks = []
        with path.open(encoding="utf-8") as handle:
            for line_number, line in enumerate(handle, start=1):
                line = line.strip()
                if not line:
                    continue
                try:
                    chunks.append(json.loads(line))
                except json.JSONDecodeError as exc:
                    raise ValueError(
                        f"{path} line {line_number} is not valid JSON: {exc}"
                    ) from exc
        if not chunks:
            raise ValueError(f"{path} contains no chunks.")
        return cls(chunks)

    def _build_index(self) -> None:
        """Compute term frequencies and the statistics BM25 needs.

        BM25 rather than plain TF-IDF, because the corpus mixes short prose
        passages with long parameter tables. A length-normalised TF-IDF score
        penalises a long table so heavily that a query naming one register
        ranks generic prose above the table that actually holds the value.
        BM25 saturates term frequency and damps the length penalty, so a rare
        term such as a register name dominates as it should.
        """
        self.term_freqs: dict[int, Counter] = {}
        self.lengths: dict[int, int] = {}
        doc_freq: Counter = Counter()

        for chunk in self.chunks:
            terms = Counter(tokenize(chunk["text"]))
            self.term_freqs[chunk["id"]] = terms
            self.lengths[chunk["id"]] = sum(terms.values())
            doc_freq.update(terms.keys())

        total = len(self.chunks)
        self.avg_length = (sum(self.lengths.values()) / total) if total else 1.0

        # BM25 inverse document frequency. A term appearing in one chunk out of
        # hundreds scores far above one that appears everywhere.
        self.idf = {
            term: math.log(1 + (total - count + 0.5) / (count + 0.5))
            for term, count in doc_freq.items()
        }

    def score(self, query_terms: list[str], chunk_id: int) -> float:
        """BM25 score of one chunk against the query terms."""
        terms = self.term_freqs[chunk_id]
        length = self.lengths[chunk_id] or 1
        norm = 1 - BM25_B + BM25_B * (length / (self.avg_length or 1))

        score = 0.0
        for term in set(query_terms):
            freq = terms.get(term, 0)
            if not freq:
                continue
            score += self.idf.get(term, 0.0) * (
                freq * (BM25_K1 + 1) / (freq + BM25_K1 * norm)
            )
        return score

    def search(
        self,
        query: str,
        sensor_generation: str | None = None,
        top_k: int = 3,
    ) -> list[dict[str, Any]]:
        query_terms = tokenize(query)
        candidates = self.chunks
        if sensor_generation is not None:
            candidates = [
                c for c in candidates if c.get("sensor_generation") == sensor_generation
            ]

        scored = []
        for chunk in candidates:
            value = self.score(query_terms, chunk["id"])
            if value > 0:
                scored.append((value, chunk))
        scored.sort(key=lambda pair: (-pair[0], pair[1]["id"]))

        return [
            {
                "chunk_id": chunk["id"],
                "text": chunk["text"],
                "source": chunk["source"],
                "page": chunk["page"],
                "sensor_generation": chunk.get("sensor_generation"),
                "kind": chunk["kind"],
                "score": round(value, 4),
            }
            for value, chunk in scored[:top_k]
        ]

    def context(self, chunk_id: int, window: int = 1) -> list[dict[str, Any]]:
        target = self.by_id[chunk_id]
        siblings = self.order_in_source[target["source"]]
        position = siblings.index(chunk_id)

        start = max(0, position - window)
        end = min(len(siblings), position + window + 1)

        out = []
        for neighbour_id in siblings[start:end]:
            chunk = self.by_id[neighbour_id]
            out.append(
                {
                    "chunk_id": chunk["id"],
                    "text": chunk["text"],
                    "source": chunk["source"],
                    "page": chunk["page"],
                    "sensor_generation": chunk.get("sensor_generation"),
                    "kind": chunk["kind"],
                    "is_target": chunk["id"] == chunk_id,
                }
            )
        return out


def error(message: str, **details: Any) -> dict[str, Any]:
    """A structured error payload.

    Tools return this instead of raising, so that a malformed call gives the
    model something it can read and correct rather than a transport-level
    failure.
    """
    payload: dict[str, Any] = {"error": message}
    payload.update(details)
    return payload


def chunks_path() -> Path:
    return Path(os.environ.get("CHUNKS_PATH", DEFAULT_CHUNKS_PATH))


_corpus: Corpus | None = None


def get_corpus() -> Corpus:
    """Load the corpus once and reuse it."""
    global _corpus
    if _corpus is None:
        _corpus = Corpus.load(chunks_path())
    return _corpus


# --------------------------------------------------------------------------
# Tool implementations. These are plain functions so that the test suite can
# call them directly, without starting a server or speaking JSON-RPC.
# --------------------------------------------------------------------------


def search_documentation_impl(
    query: str,
    sensor_generation: str | None = None,
    top_k: int = 3,
) -> dict[str, Any]:
    corpus = get_corpus()

    if not isinstance(query, str) or len(query.strip()) < 3:
        return error(
            "query must be a string of at least 3 characters.",
            received=repr(query),
        )

    if not isinstance(top_k, int) or not 1 <= top_k <= MAX_TOP_K:
        return error(
            f"top_k must be an integer between 1 and {MAX_TOP_K}.",
            received=repr(top_k),
        )

    # The documented error case: a sensor generation the corpus does not hold.
    # Searching the whole corpus instead would quietly return passages about
    # the wrong sensor, which is worse than failing.
    if sensor_generation is not None:
        if sensor_generation not in corpus.sensor_generations:
            return error(
                f"Unknown sensor_generation {sensor_generation!r}.",
                available=corpus.sensor_generations,
            )

    results = corpus.search(query, sensor_generation, top_k)
    return {
        "query": query,
        "sensor_generation": sensor_generation,
        "result_count": len(results),
        "results": results,
    }


def get_chunk_context_impl(chunk_id: int, window: int = 1) -> dict[str, Any]:
    corpus = get_corpus()

    if isinstance(chunk_id, bool) or not isinstance(chunk_id, int):
        return error("chunk_id must be an integer.", received=repr(chunk_id))

    if not isinstance(window, int) or not 1 <= window <= MAX_WINDOW:
        return error(
            f"window must be an integer between 1 and {MAX_WINDOW}.",
            received=repr(window),
        )

    # The documented error case: an identifier that is not in the index.
    # Identifiers come from a previous search, so a guessed or stale one lands
    # here rather than returning the wrong passage.
    if chunk_id not in corpus.by_id:
        known = [c["id"] for c in corpus.chunks]
        return error(
            f"Unknown chunk_id {chunk_id}.",
            valid_range=[min(known), max(known)],
            hint="chunk_id values come from search_documentation results.",
        )

    chunks = corpus.context(chunk_id, window)
    return {
        "chunk_id": chunk_id,
        "window": window,
        "chunk_count": len(chunks),
        "chunks": chunks,
    }


def build_server():
    """Construct the MCP server. Imported lazily so the tool functions above
    can be tested without the mcp package installed."""
    # The SDK renamed FastMCP to MCPServer in version 2. Support both, so the
    # server runs whichever version pip resolves to.
    try:
        from mcp.server.mcpserver import MCPServer as ServerClass
    except ModuleNotFoundError:
        from mcp.server.fastmcp import FastMCP as ServerClass

    corpus = get_corpus()
    available = ", ".join(corpus.sensor_generations)

    mcp = ServerClass("pixel-sensor-docs")

    @mcp.tool()
    def search_documentation(
        query: str,
        sensor_generation: str | None = None,
        top_k: int = 3,
    ) -> dict[str, Any]:
        """Search the pixel-sensor documentation for passages matching a query.

        Args:
            query: A natural-language question or keywords. At least 3 characters.
            sensor_generation: Restrict results to one sensor generation.
                Available in this corpus: {available}.
            top_k: Number of passages to return, 1 to 10. Defaults to 3.

        Returns a list of matches, each with chunk_id, text, source document,
        page number, sensor generation and kind (prose or table). Pass a
        chunk_id to get_chunk_context to read the surrounding passages.
        """
        return search_documentation_impl(query, sensor_generation, top_k)

    # The docstring is the tool description the client sees, so the list of
    # available generations is substituted in from the corpus actually loaded.
    search_documentation.__doc__ = (search_documentation.__doc__ or "").format(
        available=available
    )

    @mcp.tool()
    def get_chunk_context(chunk_id: int, window: int = 1) -> dict[str, Any]:
        """Return a documentation passage together with its neighbours.

        Args:
            chunk_id: Identifier of a passage returned by search_documentation.
            window: How many passages to return either side, 1 to 5. Defaults to 1.

        Neighbours never cross a document boundary. Use this when a search hit
        looks relevant but is missing the surrounding explanation, such as a
        table whose caption or introducing sentence sits in the next passage.
        """
        return get_chunk_context_impl(chunk_id, window)

    return mcp


def main() -> None:
    try:
        corpus = get_corpus()
    except (FileNotFoundError, ValueError) as exc:
        raise SystemExit(str(exc))

    print(
        f"Loaded {len(corpus.chunks)} chunks from {chunks_path()} "
        f"({', '.join(corpus.sensor_generations)})",
        file=sys.stderr,
        flush=True,
    )
    build_server().run()


if __name__ == "__main__":
    main()
