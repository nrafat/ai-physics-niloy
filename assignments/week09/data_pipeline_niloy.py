"""Data ingestion layer for the MuPix documentation assistant (PHYS 7440, Assignments 9-10).

This module fetches from two external sources, normalizes both into a single
internal record schema, and caches the result in a local SQLite database so that
repeated runs do not re-issue network calls.

Sources
-------
1. Local PDF corpus  : the Week 7 chunk index built from the MuPix/Mu3e
                       documentation PDFs (``assignments/week07/index/chunks.jsonl``).
2. arXiv API         : abstracts of Mu3e / MuPix / HV-MAPS papers, fetched over
                       HTTP from ``http://export.arxiv.org/api/query``.

Internal record schema
----------------------
Every cached record, regardless of origin, has exactly these fields:

    record_id          TEXT  stable unique key, used for cache de-duplication
    text               TEXT  the chunk or abstract text
    source_type        TEXT  'pdf' or 'arxiv'
    source_url         TEXT  file path (pdf) or abs URL (arxiv)
    page               INT   page number (pdf) or NULL (arxiv)
    sensor_generation  TEXT  normalized identifier, e.g. 'MuPix10'; SENTINEL if unknown
    kind               TEXT  'prose', 'table', 'abstract', ...
    version            TEXT  sha256 of the source file (pdf) or arXiv version (arxiv)
    retrieved_at       TEXT  UTC ISO-8601 timestamp of access

Failure modes handled
---------------------
(a) API timeout / rate limit : ``fetch_arxiv_raw`` retries 3 times with
    exponential backoff via ``tenacity``.
(b) Missing or null fields   : ``coalesce`` logs the missing field together with
    its source URL and substitutes the documented sentinel ``'UNKNOWN'`` rather
    than raising.

Observability (Assignment 10)
-----------------------------
Every tool call in this module is wrapped with ``@logged_tool`` from
``obs_niloy``, which emits one line of JSON per call recording the tool name,
sanitized input arguments, an output summary, elapsed milliseconds, and
success/failure status. Logs are appended to
``assignments/week10/logs/pipeline_run.jsonl``. All seeds are pinned in
:func:`set_seeds`; see ``REPRODUCIBILITY.md`` for the full inventory of
randomness in this pipeline.

Usage
-----
    python data_pipeline_niloy.py            # fetch, normalize, cache, write provenance
    python data_pipeline_niloy.py --refresh  # ignore the cache and re-fetch
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import random
import re
import sqlite3
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from obs_niloy import configure_logging, logged_tool

# --------------------------------------------------------------------------
# Configuration
# --------------------------------------------------------------------------

#: Documented sentinel substituted for any missing or null field (failure mode b).
SENTINEL = "UNKNOWN"

#: Global seed for every source of pseudo-randomness in this pipeline.
SEED = 42

#: Week 7 chunk index — source 1.
CHUNKS_PATH = Path(__file__).resolve().parents[1] / "week07" / "index" / "chunks.jsonl"

#: Directory holding the source PDFs, hashed for the ``version`` field.
PDF_DIR = Path(__file__).resolve().parents[1] / "week07" / "Documentation"

#: arXiv API endpoint — source 2.
ARXIV_ENDPOINT = "http://export.arxiv.org/api/query"

#: Search terms issued against the arXiv API.
ARXIV_QUERY = 'all:"Mu3e" OR all:"MuPix" OR all:"HV-MAPS"'

#: Number of arXiv results to request.
ARXIV_MAX_RESULTS = 25

#: Local cache.
DB_PATH = Path(__file__).resolve().parent / "cache_niloy.sqlite"

#: Provenance record.
PROVENANCE_PATH = Path(__file__).resolve().parent / "provenance_niloy.json"

#: Repository root. Provenance paths are recorded relative to this so that the
#: committed record is meaningful on a machine other than the author's.
REPO_ROOT = Path(__file__).resolve().parents[2]

#: Structured JSON log for this pipeline (Assignment 10 deliverable 1).
LOG_PATH = Path(__file__).resolve().parents[1] / "week10" / "logs" / "pipeline_run.jsonl"

#: Sensor generations recognised when normalizing free text.
KNOWN_GENERATIONS = ("MuPix11", "MuPix10", "MuPix8", "MuPix7")

ATOM = "{http://www.w3.org/2005/Atom}"

log = logging.getLogger("data_pipeline")


#: Every missing-field substitution made during a run, written into provenance.
MISSING_FIELD_LOG: list[dict] = []


def set_seeds(seed: int = SEED) -> None:
    """Pin every source of pseudo-randomness in this pipeline.

    Called once at the top of :func:`main` before any other work. Seeding both
    ``numpy`` and the standard-library ``random`` module covers the generators
    this pipeline and its downstream notebook use. Sources of non-determinism
    that a seed cannot control — notably the live arXiv API — are documented in
    ``REPRODUCIBILITY.md`` and are neutralized instead by the SQLite cache.

    Parameters
    ----------
    seed : int, optional
        The seed value. Defaults to ``SEED`` (42).
    """
    np.random.seed(seed)
    random.seed(seed)
    log.info("seeds pinned: numpy=%d, random=%d", seed, seed)


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------


def utc_now() -> str:
    """Return the current UTC time as an ISO-8601 string.

    Returns
    -------
    str
        Timestamp such as ``'2026-11-03T18:22:04+00:00'``, used for the
        ``retrieved_at`` field and for provenance access times.
    """
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def coalesce(value, field: str, source_url: str, sentinel: str = SENTINEL):
    """Return ``value``, or the sentinel if it is missing, logging the substitution.

    This implements required failure mode (b): a null or absent field must be
    logged together with its source URL and replaced with a documented sentinel
    rather than crashing the pipeline.

    Parameters
    ----------
    value
        The value as found in the source. May be ``None`` or an empty string.
    field : str
        Name of the field being filled, recorded in the log.
    source_url : str
        URL or path the record came from, recorded in the log.
    sentinel : str, optional
        Value substituted when ``value`` is missing. Defaults to ``SENTINEL``.

    Returns
    -------
    The original value, or ``sentinel`` when the value was missing.
    """
    if value is None or (isinstance(value, str) and not value.strip()):
        entry = {
            "field": field,
            "source_url": source_url,
            "substituted": sentinel,
            "logged_at": utc_now(),
        }
        MISSING_FIELD_LOG.append(entry)
        log.warning("missing field %r in %s -> substituting %r", field, source_url, sentinel)
        return sentinel
    return value


def sha256_of_file(path: Path) -> str:
    """Return the SHA-256 hex digest of a file, used as its ``version`` string.

    Parameters
    ----------
    path : Path
        File to hash.

    Returns
    -------
    str
        ``'sha256:<hexdigest>'``, or the sentinel if the file is absent.
    """
    if not path.exists():
        return SENTINEL
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(65536), b""):
            h.update(block)
    return f"sha256:{h.hexdigest()}"


def repo_relative(path) -> str:
    """Return *path* expressed relative to the repository root.

    Provenance is a record other people are meant to check. An absolute path
    such as ``/home/<user>/Documents/.../MuPix.pdf`` identifies a file on one
    machine only, so a reader cannot tell which file a recorded hash belongs
    to. Recording ``assignments/week07/Documentation/MuPix.pdf`` instead names
    the same file in any clone of this repository.

    Parameters
    ----------
    path : Path or str
        Absolute or relative path to express.

    Returns
    -------
    str
        The path relative to :data:`REPO_ROOT`, with forward slashes. Paths
        that fall outside the repository are returned unchanged, since there is
        no portable way to express them.
    """
    p = Path(path)
    try:
        return Path(p).resolve().relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return str(p)


def infer_sensor_generation(text: str) -> str | None:
    """Infer the MuPix sensor generation mentioned in a piece of text.

    Normalizing this identifier across both sources is what makes PDF chunks and
    arXiv abstracts comparable downstream.

    Parameters
    ----------
    text : str
        Text to scan.

    Returns
    -------
    str or None
        The first recognised generation (most recent first), or ``None`` when no
        generation is mentioned — which the caller passes to :func:`coalesce`.
    """
    for gen in KNOWN_GENERATIONS:
        if gen.lower() in (text or "").lower():
            return gen
    return None


# --------------------------------------------------------------------------
# Source 1 — local PDF chunk corpus
# --------------------------------------------------------------------------


@logged_tool
def load_pdf_chunks(chunks_path: Path = CHUNKS_PATH) -> list[dict]:
    """Load the Week 7 chunk index and normalize it into the internal schema.

    Parameters
    ----------
    chunks_path : Path, optional
        Path to ``chunks.jsonl``. Defaults to the Week 7 index.

    Returns
    -------
    list of dict
        Records conforming to the internal schema, one per chunk.

    Raises
    ------
    FileNotFoundError
        If the chunk index is missing — this is a setup error, not a runtime
        failure mode, so it is deliberately allowed to propagate.
    """
    if not chunks_path.exists():
        raise FileNotFoundError(f"chunk index not found: {chunks_path}")

    pdf_versions: dict[str, str] = {}
    records: list[dict] = []
    retrieved = utc_now()

    with chunks_path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            raw = json.loads(line)
            source_name = raw.get("source") or SENTINEL
            source_url = str(PDF_DIR / source_name)

            if source_name not in pdf_versions:
                pdf_versions[source_name] = sha256_of_file(PDF_DIR / source_name)

            text = coalesce(raw.get("text"), "text", source_url)
            generation = raw.get("sensor_generation") or infer_sensor_generation(text)

            records.append(
                {
                    "record_id": f"pdf:{source_name}:{raw.get('id')}",
                    "text": text,
                    "source_type": "pdf",
                    "source_url": source_url,
                    "page": raw.get("page"),
                    "sensor_generation": coalesce(
                        generation, "sensor_generation", source_url
                    ),
                    "kind": coalesce(raw.get("kind"), "kind", source_url),
                    "version": pdf_versions[source_name],
                    "retrieved_at": retrieved,
                }
            )

    log.info("loaded %d chunks from %s", len(records), chunks_path.name)
    return records


# --------------------------------------------------------------------------
# Source 2 — arXiv API
# --------------------------------------------------------------------------


@logged_tool
@retry(
    retry=retry_if_exception_type((urllib.error.URLError, TimeoutError, OSError)),
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=2, min=2, max=30),
    reraise=True,
)
def fetch_arxiv_raw(
    query: str = ARXIV_QUERY,
    max_results: int = ARXIV_MAX_RESULTS,
    timeout: int = 20,
) -> str:
    """Fetch raw Atom XML from the arXiv API, retrying on timeout or rate limit.

    This implements required failure mode (a). ``tenacity`` retries up to three
    attempts with exponential backoff (2s, 4s, 8s ... capped at 30s) whenever the
    request raises a network-level error, which is how arXiv surfaces both
    timeouts and rate limiting.

    The ``@logged_tool`` decorator sits *outside* ``@retry``, so the JSON log
    records one entry per logical tool call covering the whole retry sequence,
    with ``elapsed_ms`` including any backoff waits.

    Parameters
    ----------
    query : str, optional
        arXiv search query string.
    max_results : int, optional
        Number of entries to request.
    timeout : int, optional
        Per-attempt socket timeout in seconds.

    Returns
    -------
    str
        The raw Atom XML response body, stored verbatim in the lab notebook.

    Raises
    ------
    urllib.error.URLError
        Re-raised after the third failed attempt.
    """
    params = urllib.parse.urlencode(
        {
            "search_query": query,
            "start": 0,
            "max_results": max_results,
            "sortBy": "submittedDate",
            "sortOrder": "descending",
        }
    )
    url = f"{ARXIV_ENDPOINT}?{params}"
    log.info("GET %s", url)
    req = urllib.request.Request(url, headers={"User-Agent": "phys7440-niloy/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8")


@logged_tool
def parse_arxiv(xml_text: str) -> list[dict]:
    """Parse arXiv Atom XML into records conforming to the internal schema.

    Each abstract becomes one record whose fields line up with the PDF chunks:
    the abstract text goes in ``text``, the paper's abs URL in ``source_url``,
    the arXiv version string in ``version``, and ``page`` is ``None`` because
    abstracts have no page number.

    Parameters
    ----------
    xml_text : str
        Raw Atom XML as returned by :func:`fetch_arxiv_raw`.

    Returns
    -------
    list of dict
        Normalized records, one per arXiv entry.
    """
    root = ET.fromstring(xml_text)
    retrieved = utc_now()
    records: list[dict] = []

    for entry in root.findall(f"{ATOM}entry"):
        id_el = entry.find(f"{ATOM}id")
        abs_url = id_el.text.strip() if id_el is not None and id_el.text else SENTINEL

        summary_el = entry.find(f"{ATOM}summary")
        summary = summary_el.text if summary_el is not None else None
        summary = coalesce(summary, "summary", abs_url)
        if summary != SENTINEL:
            summary = " ".join(summary.split())

        title_el = entry.find(f"{ATOM}title")
        title = title_el.text if title_el is not None else None
        title = coalesce(title, "title", abs_url)
        if title != SENTINEL:
            title = " ".join(title.split())

        # arXiv encodes the version as the trailing 'vN' of the abs URL.
        match = re.search(r"(v\d+)$", abs_url)
        version = coalesce(match.group(1) if match else None, "version", abs_url)

        generation = infer_sensor_generation(f"{title} {summary}")

        records.append(
            {
                "record_id": f"arxiv:{abs_url}",
                "text": f"{title}. {summary}",
                "source_type": "arxiv",
                "source_url": abs_url,
                "page": None,
                "sensor_generation": coalesce(
                    generation, "sensor_generation", abs_url
                ),
                "kind": "abstract",
                "version": version,
                "retrieved_at": retrieved,
            }
        )

    log.info("parsed %d arXiv entries", len(records))
    return records


# --------------------------------------------------------------------------
# Cache
# --------------------------------------------------------------------------

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS records (
    record_id         TEXT PRIMARY KEY,
    text              TEXT NOT NULL,
    source_type       TEXT NOT NULL,
    source_url        TEXT NOT NULL,
    page              INTEGER,
    sensor_generation TEXT NOT NULL,
    kind              TEXT NOT NULL,
    version           TEXT NOT NULL,
    retrieved_at      TEXT NOT NULL
);
"""


def init_cache(db_path: Path = DB_PATH) -> sqlite3.Connection:
    """Open the SQLite cache, creating the ``records`` table if absent.

    Parameters
    ----------
    db_path : Path, optional
        Location of the cache database.

    Returns
    -------
    sqlite3.Connection
        An open connection with the schema applied.
    """
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA_SQL)
    conn.commit()
    return conn


def cache_is_populated(conn: sqlite3.Connection, source_type: str) -> bool:
    """Report whether the cache already holds records for a given source.

    Used to skip the network call on re-runs, which is what makes a second run
    of the pipeline produce identical cached data without touching arXiv.

    Parameters
    ----------
    conn : sqlite3.Connection
        Open cache connection.
    source_type : str
        ``'pdf'`` or ``'arxiv'``.

    Returns
    -------
    bool
        True when at least one record of that type is cached.
    """
    cur = conn.execute(
        "SELECT COUNT(*) AS n FROM records WHERE source_type = ?", (source_type,)
    )
    return cur.fetchone()["n"] > 0


@logged_tool
def write_records(conn: sqlite3.Connection, records: list[dict]) -> int:
    """Insert or replace records in the cache.

    Parameters
    ----------
    conn : sqlite3.Connection
        Open cache connection.
    records : list of dict
        Records conforming to the internal schema.

    Returns
    -------
    int
        Number of records written.
    """
    # BUGFIX (Assignment 10, BUG-001): the previous statement was
    # ``INSERT OR REPLACE``, which overwrote ``retrieved_at`` with a fresh
    # wall-clock stamp on every run even when the underlying source had not
    # changed. That silently made the cache non-reproducible. The upsert below
    # keeps the original ``retrieved_at`` whenever the source ``version``
    # (sha256 for PDFs, arXiv version string) is unchanged, so re-running the
    # pipeline over unchanged sources leaves the cache byte-identical, while a
    # genuinely changed source still gets a new access time.
    conn.executemany(
        """
        INSERT INTO records
            (record_id, text, source_type, source_url, page,
             sensor_generation, kind, version, retrieved_at)
        VALUES
            (:record_id, :text, :source_type, :source_url, :page,
             :sensor_generation, :kind, :version, :retrieved_at)
        ON CONFLICT(record_id) DO UPDATE SET
            text              = excluded.text,
            source_type       = excluded.source_type,
            source_url        = excluded.source_url,
            page              = excluded.page,
            sensor_generation = excluded.sensor_generation,
            kind              = excluded.kind,
            version           = excluded.version,
            retrieved_at      = CASE
                                    WHEN records.version = excluded.version
                                    THEN records.retrieved_at
                                    ELSE excluded.retrieved_at
                                END
        """,
        records,
    )
    conn.commit()
    return len(records)


@logged_tool
def load_cached(conn: sqlite3.Connection, source_type: str | None = None) -> list[dict]:
    """Read records back out of the cache.

    Parameters
    ----------
    conn : sqlite3.Connection
        Open cache connection.
    source_type : str, optional
        Restrict to one source type. ``None`` returns everything.

    Returns
    -------
    list of dict
        Cached records in insertion order.
    """
    if source_type:
        cur = conn.execute(
            "SELECT * FROM records WHERE source_type = ?", (source_type,)
        )
    else:
        cur = conn.execute("SELECT * FROM records")
    return [dict(row) for row in cur.fetchall()]


# --------------------------------------------------------------------------
# Provenance
# --------------------------------------------------------------------------


def _preserved_substitutions(path: Path = PROVENANCE_PATH) -> list[dict]:
    """Return this run's missing-field log, or the previous run's if nothing was logged.

    On a cache hit no parsing occurs, so no substitutions are recorded even though
    they did happen during the run that originally fetched the data. Carrying the
    previous log forward keeps the provenance record accurate rather than letting
    a cached re-run erase the history of substitutions.

    Parameters
    ----------
    path : Path, optional
        Existing provenance file to read the prior log from.

    Returns
    -------
    list of dict
        Substitution entries; this run's log when non-empty, else the prior one.
    """
    if MISSING_FIELD_LOG:
        return MISSING_FIELD_LOG
    if path.exists():
        try:
            prior = json.loads(path.read_text(encoding="utf-8"))
            return prior.get("missing_field_substitutions", [])
        except (json.JSONDecodeError, OSError):
            log.warning("could not read prior provenance at %s", path)
    return []


def _preserved_pdf_versions(files: list[dict], path: Path = PROVENANCE_PATH) -> list[dict]:
    """Carry forward hashes recorded by an earlier run when a source PDF is absent.

    The source PDFs are not committed to the repository, so on any machine but
    the author's :func:`sha256_of_file` returns the sentinel and every ``version``
    in a regenerated provenance record becomes ``'UNKNOWN'``. Because the
    documented reproduction path rewrites this file in place, a reader following
    the README would overwrite the only copy of those hashes with sentinels.

    Keeping the previously recorded hash when the file itself cannot be read
    preserves the record. A hash that *can* be recomputed always wins, so a
    genuinely changed PDF still updates its entry.

    Parameters
    ----------
    files : list of dict
        Entries of the form ``{"path": ..., "version": ...}`` for this run.
    path : Path, optional
        Existing provenance file to read prior hashes from.

    Returns
    -------
    list of dict
        The same entries, with sentinel versions replaced by prior hashes where
        one is on record.
    """
    if not any(f["version"] == SENTINEL for f in files):
        return files
    if not path.exists():
        return files
    try:
        prior = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        log.warning("could not read prior provenance at %s", path)
        return files

    prior_versions: dict[str, str] = {}
    for dataset in prior.get("datasets", []):
        for entry in dataset.get("files", []):
            if entry.get("version") and entry["version"] != SENTINEL:
                prior_versions[entry.get("path")] = entry["version"]

    restored = []
    for f in files:
        if f["version"] == SENTINEL and f["path"] in prior_versions:
            log.info(
                "source file absent; keeping previously recorded hash for %s",
                f["path"],
            )
            restored.append({**f, "version": prior_versions[f["path"]],
                             "version_source": "previous run (file not present)"})
        else:
            restored.append(f)
    return restored


def write_provenance(
    pdf_records: list[dict],
    arxiv_records: list[dict],
    arxiv_from_cache: bool,
    path: Path = PROVENANCE_PATH,
) -> dict:
    """Write the provenance record for this run.

    Records, for each dataset: the source URL or endpoint, the access timestamp,
    the version or hash of the source, and the transformations applied. Also
    embeds every missing-field substitution made during the run.

    Parameters
    ----------
    pdf_records, arxiv_records : list of dict
        The normalized records from each source.
    arxiv_from_cache : bool
        Whether arXiv was served from cache rather than re-fetched.
    path : Path, optional
        Where to write the JSON file.

    Returns
    -------
    dict
        The provenance document that was written.
    """
    pdf_versions = sorted(
        {(r["source_url"], r["version"]) for r in pdf_records}
    )
    pdf_files = _preserved_pdf_versions(
        [{"path": repo_relative(url), "version": ver} for url, ver in pdf_versions],
        path,
    )

    doc = {
        "generated_at": None,  # filled in below; see BUG-001 note
        "pipeline_module": Path(__file__).name,
        "internal_schema": [
            "record_id", "text", "source_type", "source_url", "page",
            "sensor_generation", "kind", "version", "retrieved_at",
        ],
        "sentinel_value": SENTINEL,
        "seed": SEED,
        "log_file": repo_relative(LOG_PATH),
        "datasets": [
            {
                "name": "mupix_pdf_corpus",
                "source_type": "pdf",
                "source_url": repo_relative(PDF_DIR),
                "chunk_index": repo_relative(CHUNKS_PATH),
                "accessed_at": pdf_records[0]["retrieved_at"] if pdf_records else None,
                "record_count": len(pdf_records),
                "files": pdf_files,
                "transformations": [
                    "loaded Week 7 chunk index (chunks.jsonl)",
                    "renamed 'source' -> 'source_url', resolved to absolute path",
                    "recorded provenance paths relative to the repository root",
                    "added source_type='pdf'",
                    "computed sha256 of each source PDF as 'version'",
                    "inferred sensor_generation from text where absent",
                    f"substituted '{SENTINEL}' for missing fields",
                ],
            },
            {
                "name": "arxiv_abstracts",
                "source_type": "arxiv",
                "source_url": ARXIV_ENDPOINT,
                "query": ARXIV_QUERY,
                "max_results": ARXIV_MAX_RESULTS,
                "accessed_at": arxiv_records[0]["retrieved_at"] if arxiv_records else None,
                "served_from_cache": arxiv_from_cache,
                "record_count": len(arxiv_records),
                "transformations": [
                    "fetched Atom XML from the arXiv API with 3-attempt exponential backoff",
                    "parsed <entry> elements; joined title and summary into 'text'",
                    "collapsed whitespace in title and summary",
                    "set page=None (abstracts have no page number)",
                    "extracted arXiv version string from the abs URL as 'version'",
                    "inferred sensor_generation from title+summary",
                    f"substituted '{SENTINEL}' for missing fields",
                ],
            },
        ],
        "missing_field_substitutions": _preserved_substitutions(path),
    }

    # BUGFIX (Assignment 10, BUG-001): 'generated_at' was previously stamped
    # with the wall clock on every run, so two runs over unchanged sources
    # produced different provenance files. It now records when the provenance
    # content last *changed*: if everything else in the document is identical
    # to the existing file, the previous timestamp is carried forward.
    doc["generated_at"] = utc_now()
    if path.exists():
        try:
            prior = json.loads(path.read_text(encoding="utf-8"))
            prior_ts = prior.pop("generated_at", None)
            comparable = dict(doc)
            comparable.pop("generated_at", None)
            if prior == comparable and prior_ts:
                doc["generated_at"] = prior_ts
        except (json.JSONDecodeError, OSError):
            log.warning("could not compare against prior provenance at %s", path)

    path.write_text(json.dumps(doc, indent=2), encoding="utf-8")
    log.info("wrote provenance -> %s", path.name)
    return doc


# --------------------------------------------------------------------------
# Entry point
# --------------------------------------------------------------------------


def run_pipeline(refresh: bool = False) -> dict:
    """Run the full ingestion pipeline end to end.

    Loads both sources, normalizes them into the internal schema, writes them to
    the SQLite cache, and emits the provenance record. On a second run the arXiv
    fetch is skipped unless ``refresh`` is set, so the cached data is identical
    and no redundant API call is made.

    Parameters
    ----------
    refresh : bool, optional
        Ignore the cache and re-fetch from arXiv.

    Returns
    -------
    dict
        Summary counts for the run.
    """
    conn = init_cache()

    pdf_records = load_pdf_chunks()
    write_records(conn, pdf_records)

    arxiv_from_cache = False
    if cache_is_populated(conn, "arxiv") and not refresh:
        arxiv_records = load_cached(conn, "arxiv")
        arxiv_from_cache = True
        log.info("arXiv served from cache (%d records); no API call made",
                 len(arxiv_records))
    else:
        xml_text = fetch_arxiv_raw()
        (Path(__file__).resolve().parent / "arxiv_raw_sample.xml").write_text(
            xml_text, encoding="utf-8"
        )
        arxiv_records = parse_arxiv(xml_text)
        write_records(conn, arxiv_records)

    doc = write_provenance(pdf_records, arxiv_records, arxiv_from_cache)

    summary = {
        "pdf_records": len(pdf_records),
        "arxiv_records": len(arxiv_records),
        "arxiv_from_cache": arxiv_from_cache,
        "missing_field_substitutions": len(doc["missing_field_substitutions"]),
        "cache": str(DB_PATH),
    }
    log.info("done: %s", summary)
    conn.close()
    return summary


def main() -> None:
    """Parse command-line arguments and run the pipeline.

    Installs the JSON log handler and pins all seeds before any pipeline work
    begins, so that every tool call in the run is captured and the run is
    reproducible.
    """
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--refresh",
        action="store_true",
        help="ignore the cache and re-fetch from the arXiv API",
    )
    args = parser.parse_args()

    resolved_log = configure_logging(LOG_PATH)
    set_seeds()
    log.info("logging to %s", resolved_log)

    run_pipeline(refresh=args.refresh)


if __name__ == "__main__":
    main()
