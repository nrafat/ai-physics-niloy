#!/usr/bin/env python3
"""MCP server exposing two physics-database tools to an LLM client.

PHYS 7440, Assignment 5 — Nafis Rafat Niloy.

Tools
-----
query_simbad   : object type, spectral type, parallax and radial velocity for a
                 named astronomical object, from the SIMBAD TAP service.
search_arxiv   : most recent arXiv papers matching a keyword.

Transport is stdio: the client launches this file as a subprocess and exchanges
JSON-RPC 2.0 messages over the pipe. Run directly to serve; run with --selftest
to exercise both tools without an MCP client.

Requires no API key of its own. SIMBAD and arXiv are both open services.
"""

from __future__ import annotations

import sys
from typing import Annotated, Any

from mcp.server.mcpserver import MCPServer
from pydantic import Field

# --------------------------------------------------------------------------
# SIMBAD field configuration
# --------------------------------------------------------------------------
# astroquery 0.4.11 serves SIMBAD over TAP, and these are the TAP column names.
# The pre-TAP aliases ('sptype', 'plx', 'rv_value') are accepted by
# add_votable_fields() but some of them resolve to columns that do not exist,
# so the failure appears only later, as an ADQL error at query time. See
# week05_failures_niloy.md, Failure Mode 1. _validate_simbad_fields() below is
# the guard: it fails loudly at startup rather than mid-conversation.
SIMBAD_FIELDS = ("otype", "sp_type", "plx_value", "rvz_radvel")

# Columns returned on every query regardless of the fields requested.
SIMBAD_BASE_COLUMNS = ("main_id", "ra", "dec", "matched_id")

server = MCPServer(
    name="phys7440-week05-niloy",
    version="1.0.0",
    instructions=(
        "Physics database access for PHYS 7440 Assignment 5. Use query_simbad "
        "for properties of a named astronomical object and search_arxiv for "
        "recent literature. For a question needing both, call them separately "
        "and combine the results."
    ),
)


def _clean(value: Any) -> Any:
    """Convert an astropy table cell into a plain JSON-serialisable value.

    Masked cells, empty strings and SIMBAD's '--' placeholder all become None
    so that a missing measurement is explicit in the tool result rather than
    appearing as an empty string the model might read as a real answer.
    """
    if value is None:
        return None
    # numpy masked constant
    if getattr(value, "mask", False) is True:
        return None
    try:
        import numpy as np

        if value is np.ma.masked:
            return None
        if isinstance(value, np.generic):
            value = value.item()
    except ImportError:
        pass
    if isinstance(value, bytes):
        value = value.decode("utf-8", errors="replace")
    if isinstance(value, str) and value.strip() in ("", "--"):
        return None
    return value


def _validate_simbad_fields() -> None:
    """Smoke-test SIMBAD_FIELDS against the live service at startup.

    add_votable_fields() accepting a name does not mean the underlying TAP
    column exists, so this runs one real query and confirms every requested
    column actually comes back. Raises RuntimeError if not.
    """
    from astroquery.simbad import Simbad

    probe = Simbad()
    probe.add_votable_fields(*SIMBAD_FIELDS)
    result = probe.query_object("Sirius")
    if result is None:
        raise RuntimeError(
            "SIMBAD startup check: query returned None. The TAP service is "
            "unreachable or the probe name failed to resolve."
        )
    missing = [f for f in SIMBAD_FIELDS if f not in result.colnames]
    if missing:
        raise RuntimeError(
            f"SIMBAD startup check: requested fields absent from the result "
            f"table: {missing}. Available: {list(result.colnames)}"
        )


@server.tool()
def query_simbad(
    object_name: Annotated[
        str,
        Field(
            description=(
                "Identifier of a single astronomical object as SIMBAD would "
                "resolve it. Common names ('Betelgeuse', 'Mira'), Bayer "
                "designations ('alf Ori'), and catalogue identifiers "
                "('HD 39801', 'M31') all work. Supply exactly one object; this "
                "tool does not accept lists, coordinates, or wildcards."
            )
        ),
    ],
) -> dict:
    """Look up an astronomical object in the SIMBAD database.

    Returns the object's SIMBAD object-type code, MK spectral type,
    trigonometric parallax in milliarcseconds, and heliocentric radial velocity
    in km/s, together with the resolved primary identifier and J2000 coordinates
    in degrees.

    A field whose value is null was not measured or is absent from SIMBAD for
    this object; it does not mean the query failed. If the name cannot be
    resolved, the returned dict has "found" set to false and an "error" message.

    Parallax is reported bare, without its uncertainty, and SIMBAD serves a
    single adopted value where the literature may disagree substantially.
    """
    from astroquery.simbad import Simbad

    simbad = Simbad()
    simbad.add_votable_fields(*SIMBAD_FIELDS)

    try:
        table = simbad.query_object(object_name)
    except Exception as exc:  # network failure, ADQL error, service outage
        return {
            "found": False,
            "query": object_name,
            "error": f"{type(exc).__name__}: {exc}",
        }

    if table is None or len(table) == 0:
        return {
            "found": False,
            "query": object_name,
            "error": (
                f"SIMBAD could not resolve the identifier {object_name!r}. "
                "Check the spelling, or try a catalogue designation."
            ),
        }

    row = table[0]

    def get(column: str) -> Any:
        return _clean(row[column]) if column in table.colnames else None

    return {
        "found": True,
        "query": object_name,
        "main_id": get("main_id"),
        "matched_id": get("matched_id"),
        "object_type": get("otype"),
        "spectral_type": get("sp_type"),
        "parallax_mas": get("plx_value"),
        "radial_velocity_km_s": get("rvz_radvel"),
        "ra_deg": get("ra"),
        "dec_deg": get("dec"),
        "n_rows_matched": len(table),
        "units": {
            "parallax_mas": "milliarcseconds",
            "radial_velocity_km_s": "km/s (heliocentric)",
            "ra_deg": "degrees (ICRS/J2000)",
            "dec_deg": "degrees (ICRS/J2000)",
        },
    }


@server.tool()
def search_arxiv(
    keyword: Annotated[
        str,
        Field(
            description=(
                "Search term matched against paper titles and abstracts. Plain "
                "words or a short phrase, e.g. 'Betelgeuse' or 'red supergiant "
                "convection'. Do not pass arXiv query syntax such as 'all:' "
                "prefixes or boolean operators; they are added internally."
            )
        ),
    ],
    max_results: Annotated[
        int,
        Field(
            description=(
                "How many papers to return, most recently submitted first. "
                "Use a small number; 3 to 5 is usually enough."
            ),
            ge=1,
            le=20,
        ),
    ] = 3,
) -> list:
    """Search arXiv for the most recently submitted papers matching a keyword.

    The keyword is matched against both title and abstract. Results are sorted
    by submission date, newest first, and each entry contains the title, the
    full author list, the complete abstract, the arXiv ID, the submission date
    and the abstract URL.

    Returns an empty list if nothing matches. The abstracts are returned in full
    and unmodified so that any summary built from them can be checked against
    the source text.
    """
    import arxiv

    # page_size defaults to 100, so a request for 3 papers still pulls 100
    # records from the public API. Match the page to the request.
    client = arxiv.Client(page_size=max(1, min(max_results, 20)))
    search = arxiv.Search(
        query=f'abs:"{keyword}" OR ti:"{keyword}"',
        max_results=max_results,
        sort_by=arxiv.SortCriterion.SubmittedDate,
    )

    papers: list[dict] = []
    try:
        for paper in client.results(search):
            papers.append(
                {
                    "arxiv_id": paper.get_short_id(),
                    "title": paper.title.strip().replace("\n", " "),
                    "authors": [a.name for a in paper.authors],
                    "abstract": paper.summary.strip().replace("\n", " "),
                    "submitted": paper.published.strftime("%Y-%m-%d"),
                    "primary_category": paper.primary_category,
                    "url": paper.entry_id,
                }
            )
    except Exception as exc:
        return [
            {
                "error": f"{type(exc).__name__}: {exc}",
                "keyword": keyword,
                "n_returned": len(papers),
            }
        ]

    return papers


def _selftest() -> int:
    """Exercise both tools directly, without an MCP client."""
    print("-- validating SIMBAD fields at startup")
    _validate_simbad_fields()
    print("   fields OK:", SIMBAD_FIELDS)

    for name in ("Betelgeuse", "Mira", "Definitely Not A Star 99"):
        print(f"\n-- query_simbad({name!r})")
        for key, val in query_simbad(name).items():
            if key != "units":
                print(f"     {key:<22} = {val}")

    print("\n-- search_arxiv('Betelgeuse', 2)")
    for paper in search_arxiv("Betelgeuse", 2):
        print(f"     {paper.get('arxiv_id')}  {paper.get('submitted')}")
        print(f"     {str(paper.get('title'))[:70]}")
    return 0


def _quiet_startup() -> None:
    """Route library logging to stderr before the transport takes over.

    Under the stdio transport, stdout IS the JSON-RPC channel: one JSON message
    per line. A stray print() or a library logging to stdout injects non-JSON
    into the stream, and the client fails with a parse error pointing nowhere
    near the cause.

    Note what this function does NOT do: it does not reassign sys.stdout. An
    earlier version did, and it broke the server completely — the SDK resolves
    sys.stdout when run() starts, so every JSON-RPC reply went to the terminal
    and the client hung forever waiting. Redirecting the channel you are trying
    to protect is not protection. See week05_failures_niloy.md, Failure Mode 2.

    Instead: send logging to stderr, and keep print() out of tool bodies.
    """
    import logging
    import warnings

    # Root handler only. Do NOT call getLogger("astropy") or getLogger(
    # "astroquery") here: these libraries are imported lazily inside the tools,
    # and astropy installs a custom logger class at import time. Touching the
    # name first caches a plain Logger under it, so astropy's own setup then
    # retrieves that one and crashes on a missing attribute. The server dies at
    # startup and the client reports only "Connection closed". See
    # week05_failures_niloy.md, Failure Mode 2.
    logging.basicConfig(level=logging.WARNING, stream=sys.stderr, force=True)
    warnings.simplefilter("ignore")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        raise SystemExit(_selftest())
    _quiet_startup()
    _validate_simbad_fields()
    server.run()
