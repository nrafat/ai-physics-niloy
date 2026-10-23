#!/usr/bin/env python3
"""
Tests for the pixel-sensor documentation MCP server.

Run from the repository root:

    CHUNKS_PATH=sample_chunks.jsonl python -m pytest test_mcp_server_niloy.py -v

or simply `python -m pytest`, since the fixture below points the server at the
committed sample corpus if CHUNKS_PATH is not set. The sample corpus is small
and synthetic, so these tests pass on any machine without access to the
internal documents the real index is built from.

Coverage: two valid calls and two error calls per tool, plus checks on the
structure of what each tool returns.
"""

import os
from pathlib import Path

import pytest

import mcp_server_niloy as server

SAMPLE = Path(__file__).parent / "sample_chunks.jsonl"


@pytest.fixture(autouse=True)
def use_sample_corpus(monkeypatch):
    """Point the server at the sample corpus and reset its cache.

    The corpus is cached in a module-level global, so it has to be cleared
    between tests; otherwise the first test to run fixes the corpus for all
    the others.
    """
    monkeypatch.setenv("CHUNKS_PATH", os.environ.get("CHUNKS_PATH", str(SAMPLE)))
    monkeypatch.setattr(server, "_corpus", None)
    yield
    monkeypatch.setattr(server, "_corpus", None)


# --------------------------------------------------------------------------
# search_documentation — valid input
# --------------------------------------------------------------------------


def test_search_returns_results_with_provenance():
    """A plain query returns passages, each tagged with where it came from."""
    result = server.search_documentation_impl("readout buffer timestamp")

    assert "error" not in result
    assert result["result_count"] > 0
    assert len(result["results"]) <= 3  # default top_k

    for match in result["results"]:
        for field in ("chunk_id", "text", "source", "page", "kind", "score"):
            assert field in match, f"missing {field}"
        assert match["kind"] in ("prose", "table")
        assert match["page"] >= 1
        assert match["score"] > 0

    scores = [m["score"] for m in result["results"]]
    assert scores == sorted(scores, reverse=True), "results must be ranked"


def test_search_finds_a_register_value_in_a_table():
    """A query naming one register retrieves the table holding its value.

    This is the behaviour the ranking exists for. A register name appears in
    only one passage, and that passage is a long table; a scoring function
    that penalises length will rank chatty prose above it instead.
    """
    result = server.search_documentation_impl("default value for VNAmp register")

    assert "error" not in result
    top = result["results"][0]
    assert top["kind"] == "table"
    assert "VNAmp" in top["text"]
    assert "0xc" in top["text"]


def test_search_filter_restricts_to_one_sensor_generation():
    """Filtering returns only passages about the requested generation."""
    result = server.search_documentation_impl(
        "configuration register", sensor_generation="DemoPix2"
    )

    assert "error" not in result
    assert result["result_count"] > 0
    assert all(m["sensor_generation"] == "DemoPix2" for m in result["results"])


def test_search_respects_top_k():
    result = server.search_documentation_impl("sensor", top_k=2)
    assert "error" not in result
    assert len(result["results"]) <= 2


# --------------------------------------------------------------------------
# search_documentation — error input
# --------------------------------------------------------------------------


def test_search_rejects_unknown_sensor_generation():
    """The documented error case: a generation the corpus does not hold.

    This must fail rather than quietly fall back to the whole corpus, which
    would answer a question about one sensor with text about another.
    """
    result = server.search_documentation_impl(
        "configuration register", sensor_generation="MuPix99"
    )

    assert "error" in result
    assert "MuPix99" in result["error"]
    assert "available" in result
    assert "DemoPix3" in result["available"]
    assert "results" not in result


def test_search_rejects_short_query():
    result = server.search_documentation_impl("ab")
    assert "error" in result
    assert "3 characters" in result["error"]


def test_search_rejects_out_of_range_top_k():
    for bad in (0, -1, 50):
        result = server.search_documentation_impl("readout", top_k=bad)
        assert "error" in result, f"top_k={bad} should be rejected"
        assert "top_k" in result["error"]


def test_search_error_is_structured_not_an_exception():
    """Bad input returns a payload the model can read, rather than raising."""
    result = server.search_documentation_impl("x", sensor_generation="Nope")
    assert isinstance(result, dict)
    assert isinstance(result.get("error"), str)


# --------------------------------------------------------------------------
# get_chunk_context — valid input
# --------------------------------------------------------------------------


def test_context_returns_target_and_neighbours():
    """A chunk comes back flanked by the passages around it."""
    found = server.search_documentation_impl("bias block registers")
    chunk_id = found["results"][0]["chunk_id"]

    result = server.get_chunk_context_impl(chunk_id, window=1)

    assert "error" not in result
    targets = [c for c in result["chunks"] if c["is_target"]]
    assert len(targets) == 1
    assert targets[0]["chunk_id"] == chunk_id
    assert result["chunk_count"] >= 2

    ids = [c["chunk_id"] for c in result["chunks"]]
    assert ids == sorted(ids), "context must be in document order"


def test_context_window_widens_the_result():
    narrow = server.get_chunk_context_impl(5, window=1)
    wide = server.get_chunk_context_impl(5, window=3)
    assert wide["chunk_count"] > narrow["chunk_count"]


def test_context_never_crosses_a_document_boundary():
    """Neighbours must come from the same document as the target.

    Splicing the end of one document onto the start of another would hand the
    model a passage that does not exist in any source.
    """
    for chunk_id in (0, 5, 17):
        result = server.get_chunk_context_impl(chunk_id, window=5)
        sources = {c["source"] for c in result["chunks"]}
        assert len(sources) == 1


# --------------------------------------------------------------------------
# get_chunk_context — error input
# --------------------------------------------------------------------------


def test_context_rejects_unknown_chunk_id():
    """The documented error case: an identifier not present in the index."""
    result = server.get_chunk_context_impl(999999)

    assert "error" in result
    assert "999999" in result["error"]
    assert "valid_range" in result
    assert result["valid_range"][0] <= result["valid_range"][1]
    assert "chunks" not in result


def test_context_rejects_bad_window():
    for bad in (0, -2, 99):
        result = server.get_chunk_context_impl(5, window=bad)
        assert "error" in result, f"window={bad} should be rejected"
        assert "window" in result["error"]


def test_context_rejects_non_integer_chunk_id():
    result = server.get_chunk_context_impl("five")
    assert "error" in result
    assert "integer" in result["error"]


# --------------------------------------------------------------------------
# corpus loading
# --------------------------------------------------------------------------


def test_missing_corpus_reports_clearly(tmp_path, monkeypatch):
    """A missing chunk store fails with a message that says what to do."""
    monkeypatch.setenv("CHUNKS_PATH", str(tmp_path / "nothing.jsonl"))
    monkeypatch.setattr(server, "_corpus", None)

    with pytest.raises(FileNotFoundError) as excinfo:
        server.get_corpus()
    assert "ingest.py" in str(excinfo.value)


def test_sensor_generations_come_from_the_corpus():
    """The valid filter values are read from the data, not hard-coded."""
    corpus = server.get_corpus()
    assert "DemoPix3" in corpus.sensor_generations
    assert "DemoPix2" in corpus.sensor_generations
    assert corpus.sensor_generations == sorted(corpus.sensor_generations)
